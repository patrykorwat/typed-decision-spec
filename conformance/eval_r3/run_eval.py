#!/usr/bin/env python3
"""R3 evaluation runner (issue #55, parent #45): gold-blind production line.

Implements `docs/r3-eval-runner-design.md` (D-R3-1, D-R3-2, D-R3-11,
D-R3-12). The runner NEVER reads `gold` / `gold_action`: it iterates case
ids from the frozen dataset manifest, renders the R1-fixture-shaped case
through the normative D-R3-2 mapping, executes via the R1 capture
primitives (`capture.JevDriver`, `execute_request`, `normalize`,
`make_record`, `check_record_invariant`, `compile_summary` — no parallel
capture implementation) and appends capture records to
`run_<id>/records.jsonl`. Gold labels are joined ONLY by the metrics
module (metrics.py, next slice).

Key properties:

* Gold-blind: records depend on the cases' STRUCTURAL fields only.
  Authored task prose (`prompt`, `question`) is rendered VERBATIM as
  `instructions` (it is gold-independent); the option vocabulary is
  taken structurally, never parsed from prose (D-R3-2 mapping table).
* Manifest integrity: every executed case file's sha256 is re-asserted
  against the frozen manifest's `cases` entries (a drifted corpus refuses
  to run).
* Idempotent resume (D-R3-11): a unit is `(case_id, sub_index,
  repeat_index)`; a re-run over an existing run dir skips recorded units
  and appends nothing for them.
* `usage` block (D-R3-12): stored VERBATIM as an additive record field
  via the driver's `response_usage`; R1 records (without it) remain valid
  under the capture schema.
* Run manifest: `run_manifest.json` pins the engine block (the R1-D3
  manifest — the R3 runner reuses the SAME pin discipline: non-null
  revision / api_version / calibration_version, clean tree), the dataset
  sha256, the executed splits and the unit list. The dev split is NOT
  executed unless explicitly requested (D-R3-10).

Run:
  python3 conformance/eval_r3/run_eval.py \
    --dataset-dir conformance/dataset \
    --out-dir conformance/eval_r3/run_<id> \
    --base-url https://api.typesafe.ai/v1/systemone \
    --api-key-env JEV_API_KEY --revision jev-1.14.0 \
    --api-version v1 --calibration-version <pin>
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

_CONFORMANCE_DIR = Path(__file__).resolve().parent.parent.parent
for _p in (str(_CONFORMANCE_DIR / "conformance"),
           str(_CONFORMANCE_DIR / "conformance" / "capture")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import capture  # noqa: E402
from capture import (  # noqa: E402  (capture primitives, R1-D10 reuse)
    JsonlRecords, check_record_invariant, compile_summary,
    execute_request, effective_case, git_state, make_driver, make_record,
    normalize, sha256_hex,
)

DATASET_SPLITS = ("dev", "calibration", "test")
DEFAULT_SPLITS = ("calibration", "test")  # dev NOT executed (D-R3-10)
RECORD_FIELDS_IGNORED_AS_VOLATILE = (
    # transport-timing fields: two runs of the same unit legitimately differ
    "request_id", "timestamp", "latency_ms", "attempts",
)


# --- dataset loading (frozen manifest integrity) -----------------------------

def load_dataset(dataset_dir: Path) -> tuple[dict, dict[str, dict]]:
    """(manifest, cases by id). Re-asserts every case file's sha256 against
    the frozen manifest's `cases` entries — a drifted corpus refuses."""
    manifest = json.loads((dataset_dir / "manifest.json").read_text("utf-8"))
    if manifest.get("freeze_state") != "frozen":
        raise ValueError(
            f"dataset is not frozen (freeze_state="
            f"{manifest.get('freeze_state')!r}); R3 runs the FROZEN dataset")
    cases: dict[str, dict] = {}
    for entry in manifest["cases"]:
        path = dataset_dir / "cases" / entry["qtype"] / f"{entry['case_id']}.json"
        digest = sha256_hex(path.read_bytes())
        if digest != entry["file_sha256"]:
            raise ValueError(
                f"case file drift: {path.name} sha256 {digest} != manifest "
                f"{entry['file_sha256']} (frozen dataset touched?)")
        case = json.loads(path.read_text("utf-8"))
        case["_path"] = str(path)
        cases[case["case_id"]] = case
    if set(cases) != {e["case_id"] for e in manifest["cases"]}:
        raise ValueError("case id set drifted from the manifest")
    return manifest, cases


def select_units(cases: dict[str, dict], splits: list[str]) -> list[dict]:
    """The executed units: all cases in the requested splits, ordered
    deterministically (type, then case_id). Dev is excluded by default
    (D-R3-10)."""
    bad = [s for s in splits if s not in DATASET_SPLITS]
    if bad:
        raise ValueError(f"unknown splits: {bad} (expected {DATASET_SPLITS})")
    selected = [c for c in cases.values() if c["split"] in splits]
    return sorted(selected, key=lambda c: (c["qtype"], c["case_id"]))


# --- D-R3-2 renderer: dataset case -> R1 fixture-shaped case -------------------

def render_fixture_case(case: dict) -> dict:
    """Normative D-R3-2 mapping. Authored prose is VERBATIM (gold-
    independent task text); the option VOCABULARY is structural, never
    parsed from prose. Returns the R1-fixture-shaped case the JevDriver
    consumes: {"case_id", "qtype", "question": {...}}.

    act:    `prompt` -> instructions; `actions[*].name` -> options (the
            driver builds `criteria` = {name: name}); `actions[*].dist`
            -> action_dists (weighted cost distributions verbatim — the
            adapter computes exactCostNum on them, D-R3-6).
    tool:   `prompt` -> instructions; `vocabulary` -> options.
    noul:   excerpt source file bytes + "\\n\\n" + `question` ->
            instructions (the excerpt hash is already pinned by the
            dataset's excerpt_sha256; re-asserted here).
    choice: declared `options` -> criteria; authored text -> instructions
            (fixture-only until a dataset with choice exists).
    score:  declared `options` -> criteria; authored text -> instructions
            (fixture-only).
    multi:  declared `labels` -> per-label sub-requests (fixture-only).
    """
    t = case["qtype"]
    if t == "act":
        names = [a["name"] for a in case["actions"]]
        # case files carry dist entries as {"cost", "weight"} objects; the
        # adapter consumes [cost, weight] pairs — converted here, verbatim
        dists = {a["name"]: [[e["cost"], e["weight"]] for e in a["dist"]]
                 for a in case["actions"]}
        if len(set(names)) != len(names):
            raise ValueError(f"{case['case_id']}: duplicate action names")
        return {"case_id": case["case_id"], "qtype": t,
                "question": {"instructions": case["prompt"],
                             "options": names, "action_dists": dists}}
    if t == "tool":
        return {"case_id": case["case_id"], "qtype": t,
                "question": {"instructions": case["prompt"],
                             "options": list(case["vocabulary"])}}
    if t == "noul":
        dataset_dir = Path(case["_path"]).parent.parent.parent
        path = dataset_dir / case["excerpt_path"]
        excerpt = path.read_text("utf-8")
        digest = sha256_hex(path.read_bytes())
        if digest != case["excerpt_sha256"]:
            raise ValueError(
                f"{case['case_id']}: excerpt drift {digest} != pinned "
                f"{case['excerpt_sha256']}")
        return {"case_id": case["case_id"], "qtype": t,
                "question": {"instructions":
                             excerpt + "\n\n" + case["question"]}}
    if t == "choice":
        return {"case_id": case["case_id"], "qtype": t,
                "question": {"instructions": case["prompt"],
                             "options": list(case["options"])}}
    if t == "score":
        return {"case_id": case["case_id"], "qtype": t,
                "question": {"instructions": case["prompt"],
                             "options": list(case["options"]),
                             "level_values": list(case["level_values"])}}
    if t == "multi":
        return {"case_id": case["case_id"], "qtype": t,
                "question": {"instructions": case["prompt"],
                             "labels": list(case["labels"])}}
    raise ValueError(f"unknown qtype: {t!r}")


# --- the capture loop (gold-blind, resumable) ---------------------------------

def run_eval(fixtures: list[dict], manifest: dict, driver,
             out_dir: Path, *, base_url: str, api_key: str | None,
             repeats: int = 1, client_timeout_s: float = 30.0,
             records_filename: str = "records.jsonl") -> dict:
    """The R3 capture loop: reuse of the R1 loop with (a) fixture cases
    built by `render_fixture_case`, (b) idempotent resume per unit, (c)
    the `usage` additive record field (D-R3-12). Returns the compiled
    summary (mixed resolved revisions refuse loudly, R1-D1)."""
    if repeats < 1:
        raise ValueError("repeats must be >= 1 (D-R3-11 headline N=1)")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    records_path = out_dir / records_filename
    done: set[tuple] = set()
    if records_path.exists():
        for line in records_path.read_text("utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["case_id"], r["sub_index"], r["repeat_index"]))
    writer = JsonlRecords(records_path)
    try:
        for fixture in fixtures:
            if fixture["qtype"] not in capture.QTYPES:
                raise ValueError(f"unknown qtype: {fixture['qtype']!r}")
            # gold labels must never reach the production line: strip any
            # gold-bearing key the fixture may carry (belt over braces)
            case = {k: v for k, v in fixture.items() if not
                    k.startswith("gold")}
            n_sub = (len(case["question"]["labels"])
                     if case["qtype"] == "multi" else 1)
            for rep in range(repeats):
                for sub in range(n_sub):
                    if (case["case_id"], sub, rep) in done:
                        continue  # idempotent resume (D-R3-11)
                    body = driver.render_request(case, sub)
                    eff = effective_case(case, sub)
                    transport, attempts, payload = execute_request(
                        base_url, api_key, body, manifest["retry_policy"],
                        client_timeout_s)
                    raw_text, raw_b64 = "", None
                    normalized = rejection = None
                    notes: list[str] = []
                    usage = None
                    if transport == "timeout":
                        raw_text = "timeout"
                    elif transport == "api_error":
                        try:
                            raw_text = payload.decode("utf-8")
                        except UnicodeDecodeError:
                            raw_text = payload.decode("utf-8",
                                                      errors="replace")
                            raw_b64 = base64.b64encode(
                                payload).decode("ascii")
                    elif len(payload) == 0:
                        transport = "empty"
                    else:
                        try:
                            payload.decode("utf-8")
                            raw_text = payload.decode("utf-8")
                        except UnicodeDecodeError:
                            transport = "malformed"
                            raw_text = payload.decode("utf-8",
                                                      errors="replace")
                            raw_b64 = base64.b64encode(
                                payload).decode("ascii")
                        else:
                            try:
                                normalized, rejection, notes = normalize(
                                    eff, body, raw_text, driver)
                                transport = "ok"
                                usage = driver.response_usage(raw_text)
                            except ValueError:
                                transport = "malformed"
                    record = make_record(
                        manifest, eff, sub, rep, body, transport, attempts,
                        raw_text, raw_b64, normalized, rejection, notes)
                    record["usage"] = usage  # additive field (D-R3-12)
                    # deterministic byte-proxy basis for the cost axis when
                    # the usage block is missing (D-R3-12); rendered request
                    # body size, canonical serialization
                    record["request_bytes"] = len(json.dumps(
                        body, ensure_ascii=False, sort_keys=True,
                        separators=(",", ":")).encode("utf-8"))
                    check_record_invariant(record)
                    writer.append(record)
    finally:
        writer.close()
    return compile_summary(records_path, driver)


def deterministic_record_view(record: dict) -> dict:
    """The gold-blind, engine-volatile-free projection of a record — the
    fields a re-run must reproduce identically (gold-blindness tooth)."""
    return {k: v for k, v in record.items()
            if k not in RECORD_FIELDS_IGNORED_AS_VOLATILE}


# --- run manifest ----------------------------------------------------------------

def build_run_manifest(args, ds_manifest: dict, sha: str, dirty: bool,
                       fixtures: list[dict], driver,
                       splits: list[str]) -> dict:
    """The R3 run manifest (engine block + executed unit list). The
    `labeling` free-form disclosure (authorship.arm_b for R6 arm-B) rides
    from an optional JSON FILE (--labeling-json), and the decoding block
    comes from the driver's own pin (manifest_decoding) — what is
    disclosed is what the driver actually sends."""
    labeling = None
    if args.labeling_json:
        labeling = json.loads(
            Path(args.labeling_json).read_text(encoding="utf-8"))
    manifest = capture.build_manifest(
        provider=args.provider, model=args.model, revision=args.revision,
        api_version=args.api_version, base_url=args.base_url,
        decoding=driver.manifest_decoding(),
        nondeterminism=(f"declared deterministic (temperature 0); headline "
                        f"N={args.repeats} per case (D-R3-11)"),
        retry_policy={"retryable_status_codes": [429, 500, 502, 503, 504],
                      "max_retries": args.max_retries, "backoff_s": 1},
        calibration_version=args.calibration_version,
        dataset_hash=ds_manifest["dataset_sha256"],
        input_fixture_hash=sha256_hex(
            json.dumps([f["question"] for f in fixtures],
                       ensure_ascii=False, sort_keys=True).encode("utf-8")),
        tier=args.tier,
        capture_git_sha=sha,
        capture_git_dirty=dirty,
        labeling=labeling,
    )
    return {
        "run_tier": "R3",
        "engine": manifest,
        "dataset_sha256": ds_manifest["dataset_sha256"],
        "splits": list(splits),
        "repeats": args.repeats,
        "units": [{"case_id": f["case_id"], "qtype": f["qtype"]}
                  for f in fixtures],
        "unit_count": len(fixtures),
    }


# --- CLI ------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="R3 eval runner (issue #55): gold-blind capture over "
                    "the frozen dataset")
    parser.add_argument("--dataset-dir", type=str, default="conformance/dataset")
    parser.add_argument("--out-dir", type=str, required=True)
    parser.add_argument("--base-url", type=str, required=True)
    parser.add_argument("--api-key-env", type=str, default=None,
                        help="env var NAME holding the API key (never argv)")
    parser.add_argument("--splits", type=str,
                        default=",".join(DEFAULT_SPLITS),
                        help=f"comma-separated; default {DEFAULT_SPLITS} "
                             "(dev NOT executed, D-R3-10)")
    parser.add_argument("--driver", choices=capture.DRIVERS, default="jev")
    parser.add_argument("--provider", type=str, default="typesafe")
    parser.add_argument("--model", type=str, default="jev-latest")
    parser.add_argument("--revision", type=str, required=True,
                        help="requested alias pin (the response echo is the "
                             "evidence, R1-D1)")
    parser.add_argument("--api-version", type=str, required=True)
    parser.add_argument("--calibration-version", type=str, required=True)
    parser.add_argument("--repeats", type=int, default=1,
                        help="headline run N=1 (D-R3-11)")
    parser.add_argument("--labeling-json", type=str, default=None,
                        help="optional JSON file with the free-form "
                             "`labeling` disclosure (e.g. authorship.arm_b) "
                             "written into the engine block of the run "
                             "manifest; never inline via argv")
    parser.add_argument("--client-timeout", type=float, default=30.0)
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--tier", choices=("R1", "bring-up"), default="R1",
                        help="the R3 runner reuses the R1 manifest block and "
                             "its pin discipline (see run_manifest.json)")
    args = parser.parse_args()

    api_key = None
    if args.api_key_env:
        import os
        api_key = os.environ.get(args.api_key_env)
        if not api_key:
            print(f"ERROR: env var {args.api_key_env!r} is not set",
                  file=sys.stderr)
            return 2

    dataset_dir = Path(args.dataset_dir)
    ds_manifest, cases = load_dataset(dataset_dir)
    splits = [s.strip() for s in args.splits.split(",") if s.strip()]
    units = select_units(cases, splits)
    fixtures = [render_fixture_case(c) for c in units]
    if not fixtures:
        print("ERROR: no units selected", file=sys.stderr)
        return 2

    sha, dirty = git_state()
    if dirty and args.tier == "R1":
        print("ERROR: tier R1 refuses a dirty tree (R1-D3); commit first "
              "or run --tier bring-up", file=sys.stderr)
        return 2
    driver = make_driver(args.driver)
    run_manifest = build_run_manifest(args, ds_manifest, sha, dirty,
                                      fixtures, driver, splits)
    out_dir = Path(args.out_dir)
    (out_dir / "run_manifest.json").write_text(
        json.dumps(run_manifest, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n", encoding="utf-8")

    summary = run_eval(fixtures, run_manifest["engine"], driver, out_dir,
                       base_url=args.base_url, api_key=api_key,
                       repeats=args.repeats,
                       client_timeout_s=args.client_timeout)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
