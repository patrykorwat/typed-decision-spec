#!/usr/bin/env python3
"""#44 R2 M2 batch 10: real sourced tool cases (18 cases over 6 procedure specs).

Design decisions (recorded BEFORE implementation):

* TOOL VOLUME TRACK (R2-D5): the tool track remains the thinnest of the
  three (45 of the 175 target after batch 9); batch 10 adds 18 real
  sourced cases (tool-r037..r054) over 6 NEW procedure specs
  (tool-cluster-r25..r30), exactly the batch-3/6 protocol. Every spec
  derives from a VERBATIM public-domain excerpt embedded in the spec
  file (source URL + retrieval date + license above the excerpt; the
  file bytes are the datum, hashed into the manifest's
  procedure_spec_hashes). Source: the National Archives transcription
  of the Constitution (Article I Sec. 2 cl. 5, Article I Sec. 3 cl. 2
  first sentence, Article I Sec. 3 cl. 6-7, Article I Sec. 5 cl. 1,
  Article II Sec. 2 cl. 2, Article II Sec. 3). Each spec is its own
  cluster (source_ref = spec_id), matching the R2-D5 SLA that reviews
  100% of tool procedure specs.
* SPEC-TO-RULE FIDELITY (R2-D7): each spec file carries a derived
  next-step table whose every row is grounded in the quoted text; the
  rule table entries in labeler.py are a transcription of that table
  (second-labeler audit target at M2/M3 sampling).
* GOLD IS THE RULE (R2-D2): gold_tool COMPUTED at build time through
  labeler.label_tool (rule lookup keyed (spec_id, state)); per-case
  labeler identity `rule:labeler-v1` (batch-3/6 precedent).
* NON-SATURATION (R2-D6): every case has a plausible-but-wrong next
  step in the declared vocabulary, drawn from the SAME procedure chain
  (state-1 -> the following chain step, state-2 -> the following chain
  step, state-3 -> the first chain step; never an unrelated name).
* BALANCE (check 7): k = 3 tools on every case, vocabulary in canonical
  chain order, so each spec contributes one gold at index 0/1/2 — 6/6/6
  across the batch (an exact tally assert runs before anything is
  written).
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED over the grown
  cluster list and every case file's split field is synced mechanically
  (batch-1/2/3/5/6/7/8/9 precedent).

Run:  python3 conformance/dataset/build_real_tool_batch10.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))  # gen_schema sibling import path

import build_manifest  # noqa: E402
import gen_mapping  # noqa: E402
import gen_schema  # noqa: E402
import labeler  # noqa: E402

DATE = "2026-11-30"
LABELER = {
    "procedure": "rule:tool-table-lookup",
    "identity": "rule:labeler-v1",
    "date": DATE,
}
LICENSE = "Public domain (U.S. Government work)"

# (case_id, cluster, spec_id, state, vocabulary, distractor)
CASES = [
    # --- tool-cluster-r25: tool-spec-house-officers (Art I Sec 2 cl 5) ----
    ("tool-r037", "tool-cluster-r25", "tool-spec-house-officers",
     "state-house-convening-organizing",
     ["chuse_speaker", "chuse_other_officers", "prefer_impeachments"],
     "chuse_other_officers"),
    ("tool-r038", "tool-cluster-r25", "tool-spec-house-officers",
     "state-speaker-chosen",
     ["chuse_speaker", "chuse_other_officers", "prefer_impeachments"],
     "prefer_impeachments"),
    ("tool-r039", "tool-cluster-r25", "tool-spec-house-officers",
     "state-officers-chosen",
     ["chuse_speaker", "chuse_other_officers", "prefer_impeachments"],
     "chuse_speaker"),
    # --- tool-cluster-r26: tool-spec-impeachment-trial (Art I Sec 3 cl 6-7)
    ("tool-r040", "tool-cluster-r26", "tool-spec-impeachment-trial",
     "state-impeachment-trial-scheduled",
     ["sit_on_oath_or_affirmation", "chief_justice_preside",
      "convict_two_thirds_concurrence"],
     "chief_justice_preside"),
    ("tool-r041", "tool-cluster-r26", "tool-spec-impeachment-trial",
     "state-president-of-us-on-trial",
     ["sit_on_oath_or_affirmation", "chief_justice_preside",
      "convict_two_thirds_concurrence"],
     "convict_two_thirds_concurrence"),
    ("tool-r042", "tool-cluster-r26", "tool-spec-impeachment-trial",
     "state-verdict-question-before-senate",
     ["sit_on_oath_or_affirmation", "chief_justice_preside",
      "convict_two_thirds_concurrence"],
     "sit_on_oath_or_affirmation"),
    # --- tool-cluster-r27: tool-spec-senate-classes (Art I Sec 3 cl 2) ----
    ("tool-r043", "tool-cluster-r27", "tool-spec-senate-classes",
     "state-senate-first-assembled",
     ["divide_into_three_classes", "vacate_seats_per_class_schedule",
      "choose_one_third_every_second_year"],
     "vacate_seats_per_class_schedule"),
    ("tool-r044", "tool-cluster-r27", "tool-spec-senate-classes",
     "state-classes-divided",
     ["divide_into_three_classes", "vacate_seats_per_class_schedule",
      "choose_one_third_every_second_year"],
     "choose_one_third_every_second_year"),
    ("tool-r045", "tool-cluster-r27", "tool-spec-senate-classes",
     "state-rotation-schedule-in-place",
     ["divide_into_three_classes", "vacate_seats_per_class_schedule",
      "choose_one_third_every_second_year"],
     "divide_into_three_classes"),
    # --- tool-cluster-r28: tool-spec-executive-duties (Art II Sec 3) ------
    ("tool-r046", "tool-cluster-r28", "tool-spec-executive-duties",
     "state-periodic-reporting-time",
     ["give_state_of_union_information", "convene_both_or_either_house",
      "adjourn_to_proper_time"],
     "convene_both_or_either_house"),
    ("tool-r047", "tool-cluster-r28", "tool-spec-executive-duties",
     "state-extraordinary-occasion",
     ["give_state_of_union_information", "convene_both_or_either_house",
      "adjourn_to_proper_time"],
     "adjourn_to_proper_time"),
    ("tool-r048", "tool-cluster-r28", "tool-spec-executive-duties",
     "state-disagreement-on-adjournment",
     ["give_state_of_union_information", "convene_both_or_either_house",
      "adjourn_to_proper_time"],
     "give_state_of_union_information"),
    # --- tool-cluster-r29: tool-spec-treaties-appointments (Art II Sec 2
    #     cl 2) ------------------------------------------------------------
    ("tool-r049", "tool-cluster-r29", "tool-spec-treaties-appointments",
     "state-treaty-negotiated",
     ["submit_treaty_two_thirds_concurrence",
      "senate_advice_and_consent_nomination", "appoint_officer_with_consent"],
     "senate_advice_and_consent_nomination"),
    ("tool-r050", "tool-cluster-r29", "tool-spec-treaties-appointments",
     "state-nomination-made",
     ["submit_treaty_two_thirds_concurrence",
      "senate_advice_and_consent_nomination", "appoint_officer_with_consent"],
     "appoint_officer_with_consent"),
    ("tool-r051", "tool-cluster-r29", "tool-spec-treaties-appointments",
     "state-senate-consent-granted",
     ["submit_treaty_two_thirds_concurrence",
      "senate_advice_and_consent_nomination", "appoint_officer_with_consent"],
     "submit_treaty_two_thirds_concurrence"),
    # --- tool-cluster-r30: tool-spec-quorum (Art I Sec 5 cl 1) ------------
    ("tool-r052", "tool-cluster-r30", "tool-spec-quorum",
     "state-house-judging-member-questions",
     ["judge_elections_returns_qualifications", "adjourn_day_to_day",
      "compel_attendance_of_absent_members"],
     "adjourn_day_to_day"),
    ("tool-r053", "tool-cluster-r30", "tool-spec-quorum",
     "state-quorum-lacking",
     ["judge_elections_returns_qualifications", "adjourn_day_to_day",
      "compel_attendance_of_absent_members"],
     "compel_attendance_of_absent_members"),
    ("tool-r054", "tool-cluster-r30", "tool-spec-quorum",
     "state-absent-members-persistent",
     ["judge_elections_returns_qualifications", "adjourn_day_to_day",
      "compel_attendance_of_absent_members"],
     "judge_elections_returns_qualifications"),
]


def spec_text(spec_id: str) -> str:
    return (HERE / "specs" / f"{spec_id}.md").read_text(encoding="utf-8")


def main() -> int:
    if len(CASES) != 18:
        raise SystemExit("batch size drift")
    # Build-time verification BEFORE anything is written: gold is the
    # rule's output, the vocabulary and distractor guards hold, the
    # spec file exists, and gold positions spread 6/6/6.
    cases: dict[str, dict] = {}
    gold_idx_tally = {0: 0, 1: 0, 2: 0}
    for cid, cluster, spec_id, state, vocab, distractor in CASES:
        case = {
            "case_id": cid,
            "qtype": "tool",
            "split": "PLACEHOLDER",
            "cluster_id": cluster,
            "spec_id": spec_id,
            "state": state,
            "prompt": (
                f"Procedure {spec_id} (full text below) and the current "
                f"state '{state}'. Choose the correct NEXT TOOL from the "
                f"declared vocabulary {vocab}.\n\n{spec_text(spec_id)}"),
            "vocabulary": vocab,
            "distractor_tool": distractor,
            "gold_tool": None,  # computed below
            "provenance": {
                "source_kind": "procedure-spec",
                "source_ref": spec_id,
                "source_license": LICENSE,
                "labeler": dict(LABELER),
            },
        }
        gold = labeler.label_tool(case)
        case["gold_tool"] = gold
        idx = vocab.index(gold)
        gold_idx_tally[idx] += 1
        cases[cid] = case
    if sorted(gold_idx_tally.values()) != [6, 6, 6]:
        raise SystemExit(f"gold position drift: {gold_idx_tally}")

    # 1. Regenerate the seeded mapping over the GROWN cluster list (the
    #    recorded seed is preserved; hand edits are a visible diff).
    clusters_by_type: dict[str, list] = {}
    existing = build_manifest.checks.load_cases()
    for c in list(existing.values()) + list(cases.values()):
        clusters_by_type.setdefault(c["qtype"], []).append(c["cluster_id"])
    recorded = json.loads((HERE / "mapping_table.json").read_text(
        encoding="utf-8"))
    seed = recorded["seed"]
    assignments = gen_mapping.assign_clusters(clusters_by_type, seed=seed)
    table = {
        "schema_version": gen_mapping.SCHEMA_VERSION,
        "seed": seed,
        "proportions": gen_mapping.PROPORTIONS,
        "generated_by": "conformance/dataset/gen_mapping.py",
        "note": "Draft (M1) proportions; M2 regenerates with R2-D5 ratios.",
        "assignments": assignments,
    }
    (HERE / "mapping_table.json").write_text(
        json.dumps(table, indent=2, ensure_ascii=False, sort_keys=True)
        + "\n", encoding="utf-8")
    assignment = {a["cluster_id"]: a["split"] for a in assignments}

    # 2. Write the new case files with the assigned split.
    for cid, case in cases.items():
        case["split"] = assignment[case["cluster_id"]]
        out = HERE / "cases" / "tool" / f"{cid}.json"
        out.write_text(
            json.dumps(case, indent=2, ensure_ascii=False, sort_keys=True)
            + "\n", encoding="utf-8")

    # 2b. Sync EVERY case file's split field to the regenerated cut.
    for cid, case in sorted(existing.items()):
        want = assignment[case["cluster_id"]]
        if case["split"] == want:
            continue
        case["split"] = want
        out = HERE / "cases" / case["qtype"] / f"{cid}.json"
        out.write_text(
            json.dumps(case, indent=2, ensure_ascii=False, sort_keys=True)
            + "\n", encoding="utf-8")

    # 3. Canonical manifest rebuild + schema validation.
    manifest = build_manifest.build()
    errs = gen_schema.validate_against_def(
        manifest, "Manifest", build_manifest.checks.SCHEMA_DOC)
    if errs:
        print(f"manifest schema violations: {errs}", file=sys.stderr)
        return 1
    build_manifest.MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True)
        + "\n", encoding="utf-8")

    # 4. Suite checks over the grown corpus (draft mode: 1, 2, 4-8).
    fails = build_manifest.checks.run_all()
    for f in fails:
        print(f"CHECK FAIL: {f}", file=sys.stderr)
    per_split: dict[str, int] = {}
    idx0: dict[str, int] = {}
    for cid, case in sorted(build_manifest.checks.load_cases().items()):
        if case["qtype"] != "tool":
            continue
        per_split[case["split"]] = per_split.get(case["split"], 0) + 1
        if case["vocabulary"][0] == case["gold_tool"]:
            idx0[case["split"]] = idx0.get(case["split"], 0) + 1
    print(f"dataset_sha256: {manifest['dataset_sha256']}")
    print(f"batch gold-at-index tally: {gold_idx_tally}")
    for split in ("dev", "calibration", "test"):
        n = per_split.get(split, 0)
        i0 = idx0.get(split, 0)
        print(f"tool {split}: {n} cases, gold-at-index-0 {i0} "
              f"(target ~{n / 3:.1f})")
    print("checks:", "PASS" if not fails else f"{len(fails)} FAILURES")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
