#!/usr/bin/env python3
"""R2 canonical manifest builder (#44 M1, R2-D8).

Design decisions (recorded BEFORE implementation):

* THE CASE FILES ARE THE DATUM: manifest.json is DERIVED — split hashes
  over committed case-file bytes, per-case provenance summaries copied
  from the files, gold labels re-derived through labeler.py (a
  construction inconsistency fails the build, never silently freezes).
* CANONICAL HASHES, REVIEWABLE FILE: hashes are computed over canonical
  JSON (sort_keys, no whitespace); the committed file is indent-2 for
  review. dataset_sha256 is the SHA-256 of canonical JSON over exactly
  {split_hashes, mapping_table_hash, procedure_spec_hashes,
  source_archive_hashes} — the R2-D8 definition, nothing else inside.
* SPLIT HASH DEFINITION: sha256 over the canonical JSON of the sorted
  [case_id, file_sha256] pairs of the split (checks.py recomputes the
  same way — one definition, two independent consumers).
* DRAFT ARTIFACTS: freeze_state "draft"; the mapping table is PINNED
  since the #52 re-cut (policy "pinned") — re-cuts require a new pin
  via gen_mapping --new-pin, never a silent regeneration. After the M3
  freeze any change is a NEW dataset version, never an edit.
* FLOATS NEVER ENTER THE MANIFEST: the ideal-zero-abstention floor is
  stored as {rule: "3/n_test", n_test: N} integers; kappa as per-mille
  (null in draft) — the repo validator subset is integer-only.
* FREEZE FLIP (M3-e, D-M3-6 step 5): `--freeze` is the one-way flip.
  It REFUSES to freeze unless (a) the FINAL kappa report exists and
  passes the D-M3-4 gate (kappa_per_mille >= 800 for every type, zero
  INVALID units, unit counts equal to the committed Labeler-2 sample)
  and (b) the review log is fully decided (no pending verdicts). It
  then fills authorship.labeler_2 and per_type.*.second_labeler FROM
  the report (derived, never hand-typed) and sets freeze_state
  "frozen". Freeze fields are NOT hash inputs (P2-7, hash-input
  enumeration): the flip must leave dataset_sha256 byte-identical —
  freezing binds WHO labeled through the committed manifest file and
  the preregistration pointer, not through the data-content hash.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import checks  # noqa: E402  (hash helpers + loader; same definitions)
import gen_mapping  # noqa: E402
import labeler  # noqa: E402

MANIFEST_PATH = checks.MANIFEST_PATH
DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")

# Final-run artifacts the freeze flip derives from (M3-e, D-M3-6 step 5).
KAPPA_REPORT_PATH = (HERE / "labeler2" / "run_r2_m3_c"
                     / "kappa_report.json")
# The run summary the kappa report was derived from: the INVALID-unit
# precondition lives here, not in the report (M3-e judge review, P3).
RUN_SUMMARY_PATH = KAPPA_REPORT_PATH.parent / "run_summary.json"
# The freeze flip is a dated fact, not a clock read: pinned so that a
# re-run of the frozen builder reproduces the committed manifest
# byte-identically on any later day.
FREEZE_DATE = "2026-12-03"


def _freeze_inputs() -> tuple[dict, dict]:
    """Validate the freeze preconditions and derive the freeze fields.

    Returns (labeler_2, {qtype: second_labeler}). Loud SystemExit on any
    missing gate — the flip is a deliberate, fully-checked action. The
    D-M3-4 gate is checked BOTH ways: the report's own gate boolean AND
    a recomputation of kappa_per_mille >= 800 from the recorded value;
    the run summary must record zero INVALID units (the report alone
    does not carry the INVALID count).
    """
    if not KAPPA_REPORT_PATH.exists():
        raise SystemExit(f"--freeze: kappa report missing "
                         f"({KAPPA_REPORT_PATH}) — no final run recorded")
    kr = json.loads(KAPPA_REPORT_PATH.read_text(encoding="utf-8"))
    if kr.get("schema") != "labeler2-kappa-report":
        raise SystemExit("--freeze: kappa report schema mismatch")
    if kr.get("mode") != "run":
        raise SystemExit("--freeze: kappa report is not a real run")
    if not kr.get("revision"):
        raise SystemExit("--freeze: kappa report missing revision — the "
                         "harness identity would silently be "
                         "'model@None'")

    # zero INVALID units in the run artifacts (D-M3-4; M3-e judge review)
    if not RUN_SUMMARY_PATH.exists():
        raise SystemExit(f"--freeze: run summary missing "
                         f"({RUN_SUMMARY_PATH})")
    rs = json.loads(RUN_SUMMARY_PATH.read_text(encoding="utf-8"))
    if rs.get("schema") != "labeler2-run-artifacts":
        raise SystemExit("--freeze: run summary schema mismatch")
    if rs.get("invalid_parsed", 0) != 0:
        raise SystemExit(f"--freeze: run has {rs['invalid_parsed']} "
                         "INVALID unit(s) — D-M3-4 blocks the freeze")

    # unit counts must equal the committed Labeler-2 sample (D-M3-3)
    sample = json.loads(checks.L2_SAMPLE_PATH.read_text(encoding="utf-8"))
    for qtype in checks.TYPES:
        want = sum(len(v) for v in sample["sample"][qtype].values())
        got = kr["per_type"].get(qtype, {}).get("n")
        if got != want:
            raise SystemExit(f"--freeze: {qtype} run n={got} != committed "
                             f"sample {want}")

    second: dict = {}
    for qtype in checks.TYPES:
        rec = kr["per_type"][qtype]
        if not rec.get("gate_per_mille_800"):
            raise SystemExit(f"--freeze: {qtype} kappa gate failed — "
                             "D-M3-4 blocks the freeze")
        if rec["kappa_per_mille"] < 800:
            raise SystemExit(f"--freeze: {qtype} kappa_per_mille "
                             f"{rec['kappa_per_mille']} < 800 (recomputed "
                             "from the report) — the gate flag disagrees")
        second[qtype] = {
            "sample_size": rec["n"],
            "test_split_sample": rec["per_split"]["test"],
            "kappa_per_mille": rec["kappa_per_mille"],
        }

    # review gate (check 9 precondition): nothing pending at freeze
    log = json.loads(checks.REVIEW_LOG_PATH.read_text(encoding="utf-8"))
    pending = sum(1 for r in log if r.get("verdict") is None)
    if pending:
        raise SystemExit(f"--freeze: {pending} review unit(s) still "
                         "pending — freeze gate blocked (D-M3-2)")

    model = kr["model_id"]
    harness = kr.get("revision")
    labeler_2 = {
        "identity": {"model_id": f"{model}@{harness}"},
        "disclosed_not_independent": False,
    }
    return labeler_2, second


def build(freeze: bool = False) -> dict:
    cases = checks.load_cases()
    if not cases:
        raise SystemExit("no case files — run build_seed_dataset.py first")
    for cid, case in sorted(cases.items()):
        verrs = checks.validate_case(case)
        if verrs:
            raise SystemExit(f"{cid} schema violations: {verrs}")
        if case["qtype"] == "act":
            gold = labeler.label_act(case)
            if gold != case["gold_action"]:
                raise SystemExit(
                    f"{cid}: gold_action {case['gold_action']!r} != "
                    f"labeler rule {gold!r}")
        elif case["qtype"] == "tool":
            gold = labeler.label_tool(case)
            if gold != case["gold_tool"]:
                raise SystemExit(
                    f"{cid}: gold_tool {case['gold_tool']!r} != "
                    f"labeler rule {gold!r}")

    # The pinned mapping table is the DATUM (#52): load it, never
    # re-cut. Reproduction is enforced independently by check 2.
    table = gen_mapping.load_committed()
    if table is None:
        raise SystemExit("mapping_table.json missing — pin it first")
    if table.get("policy") != "pinned":
        raise SystemExit("mapping table is not pinned (#52); run the "
                         "one-shot re-cut before building the manifest")
    assignment = {a["cluster_id"]: a["split"] for a in table["assignments"]}
    for cid, case in sorted(cases.items()):
        want = assignment.get(case["cluster_id"])
        if want is None:
            raise SystemExit(
                f"{cid}: cluster {case['cluster_id']} not in the pinned "
                "mapping table")
        if want != case["split"]:
            raise SystemExit(
                f"{cid}: split {case['split']} != mapping {want}; "
                "sync the case split fields to the pinned table")

    split_hashes = {s: checks.split_hash(cases, s) for s in checks.SPLITS}
    spec_hashes = {
        p.stem: checks.sha256_file(p)
        for p in sorted(checks.SPECS_DIR.glob("*.md"))
    }
    source_hashes = {
        p.stem: checks.sha256_file(p)
        for p in sorted(checks.SOURCES_DIR.glob("*.txt"))
    }
    mapping_table_hash = gen_mapping.table_hash(table)
    dataset_inputs = {k: v for k, v in (
        ("split_hashes", split_hashes),
        ("mapping_table_hash", mapping_table_hash),
        ("procedure_spec_hashes", spec_hashes),
        ("source_archive_hashes", source_hashes),
    )}
    dataset_sha256 = checks.dataset_sha256(dataset_inputs)

    manifest_cases = []
    for cid, case in sorted(cases.items()):
        prov = case["provenance"]
        manifest_cases.append({
            "case_id": cid,
            "qtype": case["qtype"],
            "split": case["split"],
            "cluster_id": case["cluster_id"],
            "file_sha256": checks.sha256_file(
                checks.CASES_DIR / case["qtype"] / f"{cid}.json"),
            "source_kind": prov["source_kind"],
            "source_ref": prov["source_ref"],
            "source_license": prov["source_license"],
            "labeler_procedure": prov["labeler"]["procedure"],
            "labeler_identity": prov["labeler"]["identity"],
            "labeler_date": prov["labeler"]["date"],
        })

    per_type = {}
    labeler_2 = None
    freeze_state = "draft"
    second_records: dict = {}
    if freeze:
        labeler_2, second_records = _freeze_inputs()
        freeze_state = "frozen"
    for qtype in checks.TYPES:
        n_test = sum(1 for c in cases.values()
                     if c["qtype"] == qtype and c["split"] == "test")
        per_type[qtype] = {
            "target_sizes": {
                s: gen_mapping.R2D5_TARGETS[qtype][s] for s in checks.SPLITS},
            "ideal_zero_abstention_floor": {"rule": "3/n_test",
                                            "n_test": n_test},
            "cluster_floors": {
                "test_min_clusters": checks.CLUSTER_FLOORS[qtype],
                "max_cases_per_cluster": checks.MAX_CASES_PER_CLUSTER,
            },
            "second_labeler": (second_records[qtype] if freeze
                               else {"sample_size": None,
                                     "kappa_per_mille": None,
                                     "test_split_sample": None}),
        }

    return {
        "schema_version": "1.0.0",
        "freeze_state": freeze_state,
        "created": FREEZE_DATE if freeze else DATE,
        "scope_types": list(checks.TYPES),
        "splits": {
            s: {
                "case_count": sum(1 for c in cases.values()
                                  if c["split"] == s),
                "sha256": split_hashes[s],
            } for s in checks.SPLITS
        },
        "per_type": per_type,
        "authorship": {
            "case_author": {
                "identity": {"model_id": "glm"},
                "disclosed_not_independent": True,
            },
            "rule_table_author": {
                "identity": {"model_id": "glm"},
                "disclosed_not_independent": True,
            },
            "labeler_1": {
                "identity": {"procedure_id": "rule:labeler-v1"},
                "disclosed_not_independent": False,
            },
            "labeler_2": labeler_2,
            # 2026-12-01 ruling: gemini/antigravity removed — the Gemini API
            # is callable from external harnesses again (user directive), so
            # the family no longer implies an authoring-workflow conflict.
            # mistral stays (independent judge of the freeze design).
            "exclusion_denylist": ["jev", "typesafe", "mistral"],
            "authoring_workflow_families": ["glm"],
        },
        "adjudication": {
            "adjudicator": {
                "identity": {"human_id": "porwat"},
                "disclosed_conflicted": True,
                "barred_from_labeling": True,
            },
            "adjudication_log": "adjudication_log.md",
            "separation_rule": "second_labeler != adjudicator",
        },
        "dataset_inputs": dataset_inputs,
        "dataset_sha256": dataset_sha256,
        "cases": manifest_cases,
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description="R2 canonical manifest builder (#44, R2-D8)")
    ap.add_argument(
        "--freeze", action="store_true",
        help="one-way freeze flip (M3-e, D-M3-6 step 5): requires the "
             "final kappa report (gate >= 800 per type) and a fully "
             "decided review log; fills labeler_2 / second_labeler from "
             "the report and sets freeze_state frozen")
    args = ap.parse_args()
    manifest = build(freeze=args.freeze)
    merrs = gen_schema_validate(manifest)
    if merrs:
        print(f"manifest schema violations: {merrs}", file=sys.stderr)
        return 1
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True)
        + "\n",
        encoding="utf-8")
    print(f"manifest written: {MANIFEST_PATH}")
    print(f"dataset_sha256: {manifest['dataset_sha256']}")
    return 0


def gen_schema_validate(manifest: dict) -> list:
    import gen_schema
    return gen_schema.validate_against_def(
        manifest, "Manifest", checks.SCHEMA_DOC)


if __name__ == "__main__":
    sys.exit(main())
