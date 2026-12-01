#!/usr/bin/env python3
"""Labeler-2 run tool (#44 M3-c step 3, issue #54, D-M3-4).

Runs the second labeler over the committed 76-unit sample
(sample_r2_m3_c.json) against a locally served vLLM endpoint, producing
the replayable artifacts the freeze design requires under
conformance/dataset/labeler2/:

  rendered_prompts.jsonl  -- exactly what was served (one record per unit)
  raw_outputs.jsonl       -- raw completion + parsed answer per unit
  calculator_log.jsonl    -- arithmetic audit per act unit
  run_summary.json        -- counts, environment hash, integrity evidence

Design decisions (recorded BEFORE the run):

- GOLD-BLIND BY CONSTRUCTION: the runner reads only case_id, qtype,
  split, prompt, state, vocabulary, spec_id, question, excerpt_path and
  the act action list.  It never reads gold_action/gold_tool/gold; the
  tamper test in test_dataset.py proves gold values do not affect any
  output.  Kappa against gold is computed by a SEPARATE report step,
  never inside this tool.
- ENVIRONMENT LOADING: the run cannot start from an unchecked
  checkpoint -- validate_all() from labeler2_checkpoint.py must return
  [] before anything else happens.
- INTEGRITY GATE before any labeling output: the byte-sum of the local
  HF snapshot's *.safetensors files is compared against the expected
  sizes for the pinned revision (fetched live from the HF API, or from
  --expected-bytes-file for offline replay).  A short/extra shard is a
  loud exit, not a warning.
- NO CALCULATOR WIRING: the act template permits arithmetic helpers,
  but this run wires none; calculator_log records calculator_used=false
  per act unit plus an AUDIT-ONLY recomputation of exact expected costs
  (integers, cost*weight summed) clearly marked as post-hoc -- it is
  never fed to the model and never compared to gold here.
- PARSING IS RECORDING, NOT CORRECTION: an off-vocabulary answer is
  recorded as INVALID (with the raw text) and counts as a disagreement
  downstream; the runner never "fixes" it.
- TRANSPORTS (D-M3-3 v3 delta): the checkpoint's selection picks the
  transport.  local-vllm candidates (openai/gpt-oss-20b, Qwen3-32B-AWQ)
  go through the OpenAI-compatible endpoint under the checkpointed
  greedy decoding with the snapshot byte-sum integrity gate.  The
  harness candidate (gemini-4-hydrogen) goes through the Antigravity CLI
  (`agy -p` print mode, single-shot, effort high): a live auth probe
  (exact LABELER2_OK round-trip) gates the run, per-unit calls are
  subprocess invocations of --agy-bin, and the recorded identity is the
  checkpoint's run_revision (agy-<version>), never a greedy claim.

Usage:
  python3 run_labeler2.py --snapshot-dir <path> --out-dir <dir> \
      [--base-url http://127.0.0.1:8000/v1] [--dry-run] \
      [--expected-bytes-file <json>]
  python3 run_labeler2.py --out-dir <dir> [--agy-bin /path/to/agy] \
      [--dry-run]

--snapshot-dir is required for local-vLLM checkpoints and must be
omitted for the harness checkpoint.  --dry-run runs the full
environment gates, renders all prompts and writes
rendered_prompts.jsonl without calling the model.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET = HERE.parent
if str(DATASET) not in sys.path:
    sys.path.insert(0, str(DATASET))

SCHEMA_RUN = "labeler2-run-artifacts"

# Harness auth probe (single-shot, exact round-trip required).
PROBE_PROMPT = "Reply with exactly: LABELER2_OK"
PROBE_EXPECTED = "LABELER2_OK"


def _fail(msg: str) -> None:
    print(f"run_labeler2: FATAL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def load_environment() -> dict:
    """Validate the committed checkpoint + templates; loud on any failure."""
    import labeler2.labeler2_checkpoint as ck
    fails = ck.validate_all()
    if fails:
        _fail("environment checkpoint failed validation: "
              + "; ".join(fails))
    ckpt = json.loads((HERE / "environment_checkpoint.json")
                      .read_text(encoding="utf-8"))
    return ckpt


def load_sample() -> dict:
    """Committed sample ids per (type, split)."""
    sample = json.loads((HERE / "sample_r2_m3_c.json").read_text(
        encoding="utf-8"))["sample"]
    return sample


def load_units(sample: dict) -> list:
    """Read the committed case files for every sampled unit.

    Gold-blind: only the fields the prompts consume are copied out.
    """
    units = []
    for qtype, splits in sample.items():
        for split, ids in splits.items():
            for case_id in ids:
                path = DATASET / "cases" / qtype / f"{case_id}.json"
                if not path.exists():
                    _fail(f"sampled case file missing: {path}")
                case = json.loads(path.read_text(encoding="utf-8"))
                if case.get("qtype") != qtype or case.get("split") != split:
                    _fail(f"{case_id}: case file type/split mismatch "
                          f"({case.get('qtype')}/{case.get('split')})")
                unit = {"case_id": case_id, "qtype": qtype, "split": split}
                if qtype == "act":
                    unit["prompt"] = case["prompt"]
                    unit["actions"] = [a["name"] for a in case["actions"]]
                    unit["dists"] = case["actions"]
                elif qtype == "tool":
                    unit["spec_id"] = case["spec_id"]
                    unit["state"] = case["state"]
                    unit["vocabulary"] = case["vocabulary"]
                else:
                    unit["excerpt_path"] = case["excerpt_path"]
                    unit["question"] = case["question"]
                units.append(unit)
    return units


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        _fail(f"cannot read {path}: {exc}")
        raise  # unreachable


def render_instruction(t: dict, k: int) -> str:
    """Instruction text: resolve the doubled-brace JSON example and {k}.

    The committed act instruction is written str.format-style: {{...}} is
    a literal brace pair and {k} is the case's action count.  Collapsing
    happens on the STATIC template text only, never on case-file content
    filled into input_template.
    """
    text = t["instruction"].replace("{{", "{").replace("}}", "}")
    return text.replace("{k}", str(k))


def render_prompt(unit: dict, templates: dict) -> str:
    """Fill the committed per-type template from the committed case data."""
    t = templates[unit["qtype"]]
    body = t["input_template"]
    if unit["qtype"] == "act":
        lines = []
        for a in unit["dists"]:
            entries = ", ".join(
                '{"value": %d, "weight": %d}' % (e["cost"], e["weight"])
                for e in a["dist"])
            lines.append(f"{a['name']}: costs = [{entries}]")
        body = body.replace("{scenario}", unit["prompt"])
        body = body.replace("{actions}", "\n".join(lines))
    elif unit["qtype"] == "tool":
        spec = _read_text(DATASET / "specs" / f"{unit['spec_id']}.md")
        body = body.replace("{spec_excerpt}", spec)
        body = body.replace("{current_state}", unit["state"])
        body = body.replace("{steps}", "\n".join(unit["vocabulary"]))
    else:
        excerpt = _read_text(DATASET / unit["excerpt_path"])
        body = body.replace("{excerpt}", excerpt)
        body = body.replace("{question}", unit["question"])
    leftover = [w for w in ("{scenario}", "{actions}", "{spec_excerpt}",
                            "{current_state}", "{steps}", "{excerpt}",
                            "{question}") if w in body]
    if leftover:
        _fail(f"{unit['case_id']}: unfilled placeholders {leftover}")
    instruction = render_instruction(t, len(unit.get("actions", ())))
    return instruction + "\n\n" + body


def expected_sizes(repo: str, revision: str) -> dict:
    """Expected byte sizes of the revision's *.safetensors from the HF API."""
    url = (f"https://huggingface.co/api/models/{repo}/tree/{revision}")
    req = urllib.request.Request(url, headers={"User-Agent": "tds-labeler2"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        listing = json.loads(resp.read().decode("utf-8"))
    return {f["path"]: f["size"] for f in listing
            if f["path"].endswith(".safetensors")}


def integrity_gate(snapshot_dir: Path, repo: str, revision: str,
                   expected_file: Path | None) -> dict:
    """Byte-sum gate: local snapshot weights vs expected revision sizes."""
    local = {}
    for p in sorted(snapshot_dir.glob("*.safetensors")):
        local[p.name] = os_stat_size(p)
    if expected_file is not None:
        expected = json.loads(expected_file.read_text(encoding="utf-8"))
        expected = {k: v for k, v in expected.items()
                    if k.endswith(".safetensors")}
    else:
        expected = expected_sizes(repo, revision)
    problems = []
    for name, size in expected.items():
        if name not in local:
            problems.append(f"missing shard {name}")
        elif local[name] != size:
            problems.append(f"{name}: local {local[name]} != expected {size}")
    for name in local:
        if name not in expected:
            problems.append(f"unexpected local shard {name}")
    if problems:
        _fail("download integrity gate FAILED: " + "; ".join(problems))
    total = sum(local.values())
    return {"gate": "byte-sum-vs-hf-revision", "revision": revision,
            "shards": local, "total_bytes": total,
            "expected_total_bytes": sum(expected.values()),
            "verified_utc": _utcnow()}


def os_stat_size(path: Path) -> int:
    return path.stat().st_size  # follows symlinks (HF snapshot layout)


def _utcnow() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def call_endpoint(base_url: str, model_id: str, prompt: str,
                  decoding: dict) -> dict:
    """OpenAI-compatible chat completion under the checkpointed decoding."""
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": decoding["temperature"],
        "top_p": decoding["top_p"],
        "max_tokens": decoding["max_tokens"],
    }
    data = json.dumps(payload).encode("utf-8")
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                url, data=data,
                headers={"Content-Type": "application/json",
                         "User-Agent": "tds-labeler2"})
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # transport-level; retry then loud
            last = exc
            time.sleep(2 * (attempt + 1))
    _fail(f"endpoint {url} failed after retries: {last}")
    raise  # unreachable


def completion_text(response: dict) -> str:
    try:
        return response["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        return json.dumps(response)[:2000]


def agy_call(agy_bin: str, model_id: str, effort: str, prompt: str,
             timeout_s: int = 300) -> dict:
    """One single-shot Antigravity CLI print-mode call; JSON envelope.

    Transport-level failures (nonzero exit, unparsable stdout) retry 3x
    then fail loud; a SUCCESS status is asserted by agy_text at parse
    time, never retried into a different answer.
    """
    cmd = [agy_bin, "-p", prompt, "--model", model_id,
           "--effort", effort, "--output-format", "json"]
    last = None
    for attempt in range(3):
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=timeout_s)
            if proc.returncode != 0:
                raise RuntimeError(f"agy exit {proc.returncode}: "
                                   f"{proc.stderr.strip()[:300]}")
            return json.loads(proc.stdout)
        except Exception as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    _fail(f"agy call failed after retries: {last}")
    raise  # unreachable


def agy_text(envelope: dict) -> str:
    if envelope.get("status") != "SUCCESS":
        _fail(f"agy status {envelope.get('status')!r}: "
              f"{json.dumps(envelope)[:300]}")
    return str(envelope.get("response", ""))


def agy_usage(envelope: dict):
    usage = envelope.get("usage")
    if not isinstance(usage, dict):
        return None
    return {"total_tokens": usage.get("total_tokens")}


def harness_auth_probe(agy_bin: str, model_id: str, effort: str) -> dict:
    """Exact-round-trip auth probe BEFORE any labeling output (loud)."""
    env = agy_call(agy_bin, model_id, effort, PROBE_PROMPT)
    text = agy_text(env).strip()
    if text != PROBE_EXPECTED:
        _fail(f"harness auth probe FAILED: expected {PROBE_EXPECTED!r}, "
              f"got {text[:120]!r}")
    return {"gate": "agy-auth-probe", "probe": PROBE_PROMPT,
            "expected": PROBE_EXPECTED, "status": "PASS",
            "verified_utc": _utcnow()}


def parse_answer(qtype: str, raw: str, unit: dict) -> str:
    """Record, never correct: off-vocabulary answers become INVALID."""
    text = raw.strip()
    if qtype == "noul":
        token = text.strip(".*` \n\t").upper()
        return token if token in ("YES", "NO") else "INVALID"
    if qtype == "tool":
        token = text.strip(".*` \n\t")
        allowed = set(unit["vocabulary"]) | {"NONE"}
        return token if token in allowed else "INVALID"
    token = text.strip(".*` \n\t")
    return token if token in set(unit["actions"]) else "INVALID"


def exact_costs_x100(dists: list) -> list:
    """Audit-only recomputation: exact expected cost * 100 per action."""
    return [sum(e["cost"] * e["weight"] for e in a["dist"])
            for a in dists]


def write_jsonl(path: Path, records: list) -> None:
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False,
                                sort_keys=True) + "\n")


def artifact_hash() -> dict:
    """sha256 of the committed inputs the run consumed (evidence)."""
    out = {}
    for name in ("environment_checkpoint.json", "prompt_templates.json",
                 "sample_r2_m3_c.json"):
        data = (HERE / name).read_bytes()
        out[name] = hashlib.sha256(data).hexdigest()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Labeler-2 run tool over the committed sample")
    ap.add_argument("--snapshot-dir", default=None,
                    help="path to the HF snapshot dir of the pinned "
                         "revision (local-vLLM branches only)")
    ap.add_argument("--out-dir", required=True,
                    help="directory for the run artifacts")
    ap.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    ap.add_argument("--agy-bin", default="agy",
                    help="Antigravity CLI binary (harness branch)")
    ap.add_argument("--dry-run", action="store_true",
                    help="gates + prompt rendering only, no model calls")
    ap.add_argument("--expected-bytes-file", default=None,
                    help="offline replay: JSON of expected shard sizes "
                         "instead of a live HF API fetch")
    args = ap.parse_args()

    ckpt = load_environment()
    templates = json.loads((HERE / "prompt_templates.json")
                           .read_text(encoding="utf-8"))
    sample = load_sample()
    units = load_units(sample)
    model_id = ckpt["selection"]["model_id"]
    revision = ckpt["model"]["run_revision"]
    import labeler2.labeler2_checkpoint as ck
    transport = ck.CANDIDATE_TRANSPORT.get(model_id)
    effort = ckpt["decoding"].get("effort", "high")

    if transport == "harness":
        if args.snapshot_dir is not None:
            _fail("--snapshot-dir applies to the local-vLLM branches "
                  "only; the harness checkpoint takes none")
        gate = ({"gate": "agy-auth-probe", "status": "SKIPPED_DRY_RUN"}
                if args.dry_run
                else harness_auth_probe(args.agy_bin, model_id, effort))
        endpoint = (f"agy-cli:{ckpt['serving'].get('harness_version', '?')}"
                    f":{model_id}:effort-{effort}")
        print(f"harness auth probe PASS ({model_id} via {args.agy_bin})")
    else:
        if args.snapshot_dir is None:
            _fail("--snapshot-dir is required for local-vLLM checkpoints")
        repo = ckpt["model"].get("hf_repo")
        if not repo:
            _fail("local-vLLM checkpoint lacks model.hf_repo")
        gate = integrity_gate(
            Path(args.snapshot_dir or ""), repo,
            ckpt["model"]["hf_revision_sha"],
            Path(args.expected_bytes_file) if args.expected_bytes_file
            else None)
        endpoint = args.base_url
        print(f"integrity gate PASS: {gate['total_bytes']} bytes "
              f"({len(gate['shards'])} shards, revision {revision[:12]}...)")

    prompts = []
    for unit in units:
        prompt = render_prompt(unit, templates)
        prompts.append({"case_id": unit["case_id"], "qtype": unit["qtype"],
                        "split": unit["split"], "prompt": prompt})

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "rendered_prompts.jsonl", prompts)

    if args.dry_run:
        summary = {"schema": SCHEMA_RUN, "mode": "dry-run",
                   "units": len(prompts), "model_id": model_id,
                   "revision": revision, "transport": transport,
                   "integrity": gate,
                   "artifact_hashes": artifact_hash(),
                   "completed_utc": _utcnow()}
        (out / "run_summary.json").write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        print(f"dry-run complete: {len(prompts)} prompts rendered "
              f"-> {out}")
        return 0

    raw_records, calc_records = [], []
    for unit, rec in zip(units, prompts):
        if transport == "harness":
            envelope = agy_call(args.agy_bin, model_id, effort,
                                rec["prompt"])
            text = agy_text(envelope)
            usage = agy_usage(envelope)
        else:
            response = call_endpoint(args.base_url, model_id, rec["prompt"],
                                     ckpt["decoding"])
            text = completion_text(response)
            usage = response.get("usage")
        answer = parse_answer(unit["qtype"], text, unit)
        raw_records.append({
            "case_id": unit["case_id"], "qtype": unit["qtype"],
            "split": unit["split"], "model_id": model_id,
            "revision": revision, "transport": transport,
            "endpoint": endpoint,
            "decoding": ckpt["decoding"], "prompt": rec["prompt"],
            "raw_response": text, "parsed_answer": answer,
            "usage": usage, "utc": _utcnow(),
        })
        if unit["qtype"] == "act":
            calc_records.append({
                "case_id": unit["case_id"],
                "calculator_used": False,
                "note": "no calculator wired in this run; "
                        "exact costs below are an AUDIT-ONLY post-hoc "
                        "recomputation, never fed to the model",
                "exact_cost_x100_per_action": exact_costs_x100(
                    unit["dists"]),
                "action_order": unit["actions"],
            })
        print(f"  {unit['case_id']}: {answer}")

    write_jsonl(out / "raw_outputs.jsonl", raw_records)
    write_jsonl(out / "calculator_log.jsonl", calc_records)
    invalid = sum(1 for r in raw_records if r["parsed_answer"] == "INVALID")
    summary = {"schema": SCHEMA_RUN, "mode": "run",
               "units": len(raw_records), "invalid_parsed": invalid,
               "model_id": model_id, "revision": revision,
               "transport": transport, "endpoint": endpoint,
               "decoding": ckpt["decoding"],
               "integrity": gate, "artifact_hashes": artifact_hash(),
               "completed_utc": _utcnow()}
    (out / "run_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    print(f"run complete: {len(raw_records)} units "
          f"({invalid} INVALID) -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
