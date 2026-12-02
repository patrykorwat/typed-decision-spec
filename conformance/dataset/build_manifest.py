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
"""

from __future__ import annotations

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


def build() -> dict:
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
    dataset_inputs = {
        "split_hashes": split_hashes,
        "mapping_table_hash": mapping_table_hash,
        "procedure_spec_hashes": spec_hashes,
        "source_archive_hashes": source_hashes,
    }
    dataset_sha256 = checks.sha256_bytes(
        checks.canonical({
            "split_hashes": split_hashes,
            "mapping_table_hash": mapping_table_hash,
            "procedure_spec_hashes": spec_hashes,
            "source_archive_hashes": source_hashes,
        }))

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
            "second_labeler": {"sample_size": None, "kappa_per_mille": None,
                                "test_split_sample": None},
        }

    return {
        "schema_version": "1.0.0",
        "freeze_state": "draft",
        "created": DATE,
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
            "labeler_2": None,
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
    manifest = build()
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
