#!/usr/bin/env python3
"""#44 R2 M2 batch 12: real sourced tool cases (18 cases over 6 procedure specs).

Design decisions (recorded BEFORE implementation):

* TOOL VOLUME TRACK (R2-D5): the tool track stays the thinnest of the
  three (63 of the 175 target after batch 10/11); batch 12 adds 18 real
  sourced cases (tool-r055..r072) over 6 NEW procedure specs
  (tool-cluster-r31..r36), exactly the batch-3/6/10 protocol. Every spec
  derives from a VERBATIM public-domain excerpt embedded in the spec
  file (source URL + retrieval date + license above the excerpt; the
  file bytes are the datum, hashed into the manifest's
  procedure_spec_hashes). Source: the National Archives transcription
  of the Constitution (Article II Sec. 2 cl. 1; Article III Sec. 2
  cl. 1-2; Article I Sec. 6 cl. 1; Article II Sec. 1 cl. 2-3 with the
  superseded voting procedure omitted by note; Article VI cl. 2-3;
  Article I Sec. 8 cl. 5-6). Each spec is its own cluster
  (source_ref = spec_id), matching the R2-D5 SLA that reviews 100% of
  tool procedure specs.
* SPEC-TO-RULE FIDELITY (R2-D7): each spec file carries a derived
  next-step table whose every row is grounded in the quoted text; the
  rule table entries in labeler.py are a transcription of that table
  (second-labeler audit target at M2/M3 sampling).
* GOLD IS THE RULE (R2-D2): gold_tool COMPUTED at build time through
  labeler.label_tool (rule lookup keyed (spec_id, state)); per-case
  labeler identity `rule:labeler-v1` (batch-3/6/10 precedent).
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
  (batch-1/2/3/5/6/7/8/9/10/11 precedent).

Run:  python3 conformance/dataset/build_real_tool_batch12.py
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
    # --- tool-cluster-r31: tool-spec-commander-pardons (Art II Sec 2 cl 1)
    ("tool-r055", "tool-cluster-r31", "tool-spec-commander-pardons",
     "state-campaign-direction-needed",
     ["act_as_commander_in_chief", "require_written_opinion_of_principal_officer",
      "grant_reprieve_or_pardon_except_impeachment"],
     "require_written_opinion_of_principal_officer"),
    ("tool-r056", "tool-cluster-r31", "tool-spec-commander-pardons",
     "state-departmental-opinion-needed",
     ["act_as_commander_in_chief", "require_written_opinion_of_principal_officer",
      "grant_reprieve_or_pardon_except_impeachment"],
     "grant_reprieve_or_pardon_except_impeachment"),
    ("tool-r057", "tool-cluster-r31", "tool-spec-commander-pardons",
     "state-federal-offence-clemency",
     ["act_as_commander_in_chief", "require_written_opinion_of_principal_officer",
      "grant_reprieve_or_pardon_except_impeachment"],
     "act_as_commander_in_chief"),
    # --- tool-cluster-r32: tool-spec-jurisdiction (Art III Sec 2 cl 1-2) --
    ("tool-r058", "tool-cluster-r32", "tool-spec-jurisdiction",
     "state-case-arising-under-constitution",
     ["judicial_power_extends", "supreme_court_original_jurisdiction",
      "supreme_court_appellate_jurisdiction_with_exceptions"],
     "supreme_court_original_jurisdiction"),
    ("tool-r059", "tool-cluster-r32", "tool-spec-jurisdiction",
     "state-case-affecting-ambassador-or-state",
     ["judicial_power_extends", "supreme_court_original_jurisdiction",
      "supreme_court_appellate_jurisdiction_with_exceptions"],
     "supreme_court_appellate_jurisdiction_with_exceptions"),
    ("tool-r060", "tool-cluster-r32", "tool-spec-jurisdiction",
     "state-other-case-on-appeal",
     ["judicial_power_extends", "supreme_court_original_jurisdiction",
      "supreme_court_appellate_jurisdiction_with_exceptions"],
     "judicial_power_extends"),
    # --- tool-cluster-r33: tool-spec-compensation-privilege (Art I Sec 6
    #     cl 1) ------------------------------------------------------------
    ("tool-r061", "tool-cluster-r33", "tool-spec-compensation-privilege",
     "state-compensation-being-set",
     ["compensation_by_law_from_treasury",
      "privileged_from_arrest_except_high_crimes",
      "not_questioned_in_any_other_place"],
     "privileged_from_arrest_except_high_crimes"),
    ("tool-r062", "tool-cluster-r33", "tool-spec-compensation-privilege",
     "state-member-arrested-during-attendance",
     ["compensation_by_law_from_treasury",
      "privileged_from_arrest_except_high_crimes",
      "not_questioned_in_any_other_place"],
     "not_questioned_in_any_other_place"),
    ("tool-r063", "tool-cluster-r33", "tool-spec-compensation-privilege",
     "state-speech-debate-questioned-elsewhere",
     ["compensation_by_law_from_treasury",
      "privileged_from_arrest_except_high_crimes",
      "not_questioned_in_any_other_place"],
     "compensation_by_law_from_treasury"),
    # --- tool-cluster-r34: tool-spec-electors (Art II Sec 1 cl 2-3) -------
    ("tool-r064", "tool-cluster-r34", "tool-spec-electors",
     "state-legislature-directing-appointment",
     ["appoint_electors_as_legislature_directs",
      "electors_equal_senators_and_representatives",
      "officeholders_ineligible_as_electors"],
     "electors_equal_senators_and_representatives"),
    ("tool-r065", "tool-cluster-r34", "tool-spec-electors",
     "state-electors-number-question",
     ["appoint_electors_as_legislature_directs",
      "electors_equal_senators_and_representatives",
      "officeholders_ineligible_as_electors"],
     "officeholders_ineligible_as_electors"),
    ("tool-r066", "tool-cluster-r34", "tool-spec-electors",
     "state-officeholder-proposed-as-elector",
     ["appoint_electors_as_legislature_directs",
      "electors_equal_senators_and_representatives",
      "officeholders_ineligible_as_electors"],
     "appoint_electors_as_legislature_directs"),
    # --- tool-cluster-r35: tool-spec-oath-supremacy (Art VI cl 2-3) -------
    ("tool-r067", "tool-cluster-r35", "tool-spec-oath-supremacy",
     "state-officer-assuming-office",
     ["be_bound_by_oath_to_support_constitution",
      "no_religious_test_ever_required", "constitution_is_supreme_law_of_land"],
     "no_religious_test_ever_required"),
    ("tool-r068", "tool-cluster-r35", "tool-spec-oath-supremacy",
     "state-religious-qualification-demanded",
     ["be_bound_by_oath_to_support_constitution",
      "no_religious_test_ever_required", "constitution_is_supreme_law_of_land"],
     "constitution_is_supreme_law_of_land"),
    ("tool-r069", "tool-cluster-r35", "tool-spec-oath-supremacy",
     "state-state-law-conflicts-with-federal",
     ["be_bound_by_oath_to_support_constitution",
      "no_religious_test_ever_required", "constitution_is_supreme_law_of_land"],
     "be_bound_by_oath_to_support_constitution"),
    # --- tool-cluster-r36: tool-spec-coinage-counterfeiting (Art I Sec 8
    #     cl 5-6) -----------------------------------------------------------
    ("tool-r070", "tool-cluster-r36", "tool-spec-coinage-counterfeiting",
     "state-domestic-currency-being-established",
     ["coin_money_and_regulate_value", "regulate_value_of_foreign_coin",
      "provide_punishment_of_counterfeiting"],
     "regulate_value_of_foreign_coin"),
    ("tool-r071", "tool-cluster-r36", "tool-spec-coinage-counterfeiting",
     "state-foreign-coin-value-question",
     ["coin_money_and_regulate_value", "regulate_value_of_foreign_coin",
      "provide_punishment_of_counterfeiting"],
     "provide_punishment_of_counterfeiting"),
    ("tool-r072", "tool-cluster-r36", "tool-spec-coinage-counterfeiting",
     "state-counterfeiting-detected",
     ["coin_money_and_regulate_value", "regulate_value_of_foreign_coin",
      "provide_punishment_of_counterfeiting"],
     "coin_money_and_regulate_value"),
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
