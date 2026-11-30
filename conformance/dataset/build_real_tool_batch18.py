#!/usr/bin/env python3
"""#44 R2 M2 batch 18: real sourced tool cases (18 cases over 6 procedure specs).

Design decisions (recorded BEFORE implementation):

* TOOL VOLUME TRACK (R2-D5): the tool track stands at 99 of the 175
  target after batch 14; batch 18 adds 18 real sourced cases
  (tool-r091..r108) over 6 NEW procedure specs (tool-cluster-r43..r48),
  exactly the batch-3/6/10/12/14 protocol. Every spec derives from a
  VERBATIM public-domain excerpt embedded in the spec file (source URL
  + retrieval date + license above the excerpt; the file bytes are the
  datum, hashed into the manifest's procedure_spec_hashes). Source: the
  National Archives transcription of the Constitution (Article I Sec. 8
  cl. 15-16; cl. 17-18; Article I Sec. 9 cl. 4-6; cl. 7-8; Article I
  Sec. 10 cl. 1; cl. 2-3). Each spec is its own cluster
  (source_ref = spec_id), matching the R2-D5 SLA that reviews 100% of
  tool procedure specs.
* SPEC-TO-RULE FIDELITY (R2-D7): each spec file carries a derived
  next-step table whose every row is grounded in the quoted text; the
  rule table entries in labeler.py are a transcription of that table
  (second-labeler audit target at M2/M3 sampling).
* GOLD IS THE RULE (R2-D2): gold_tool COMPUTED at build time through
  labeler.label_tool (rule lookup keyed (spec_id, state)); per-case
  labeler identity `rule:labeler-v1` (batch-3/6/10/12/14 precedent).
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
  (batch-1..14 precedent).

Run:  python3 conformance/dataset/build_real_tool_batch18.py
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
    # --- tool-cluster-r43: tool-spec-militia-organization (Art I Sec 8
    #     cl 15-16) --------------------------------------------------------
    ("tool-r091", "tool-cluster-r43", "tool-spec-militia-organization",
     "state-insurrection-or-invasion",
     ["provide_for_calling_forth_militia",
      "provide_for_organizing_arming_disciplining_militia",
      "reserve_officer_appointments_to_states"],
     "provide_for_organizing_arming_disciplining_militia"),
    ("tool-r092", "tool-cluster-r43", "tool-spec-militia-organization",
     "state-militia-organization-needed",
     ["provide_for_calling_forth_militia",
      "provide_for_organizing_arming_disciplining_militia",
      "reserve_officer_appointments_to_states"],
     "reserve_officer_appointments_to_states"),
    ("tool-r093", "tool-cluster-r43", "tool-spec-militia-organization",
     "state-officer-appointment-reserved",
     ["provide_for_calling_forth_militia",
      "provide_for_organizing_arming_disciplining_militia",
      "reserve_officer_appointments_to_states"],
     "provide_for_calling_forth_militia"),
    # --- tool-cluster-r44: tool-spec-district-necessary-proper (Art I
    #     Sec 8 cl 17-18) ---------------------------------------------------
    ("tool-r094", "tool-cluster-r44", "tool-spec-district-necessary-proper",
     "state-seat-of-government-question",
     ["exercise_exclusive_legislation_over_district",
      "exercise_like_authority_over_purchased_places",
      "make_all_laws_necessary_and_proper"],
     "exercise_like_authority_over_purchased_places"),
    ("tool-r095", "tool-cluster-r44", "tool-spec-district-necessary-proper",
     "state-purchased-place-erection",
     ["exercise_exclusive_legislation_over_district",
      "exercise_like_authority_over_purchased_places",
      "make_all_laws_necessary_and_proper"],
     "make_all_laws_necessary_and_proper"),
    ("tool-r096", "tool-cluster-r44", "tool-spec-district-necessary-proper",
     "state-implied-powers-question",
     ["exercise_exclusive_legislation_over_district",
      "exercise_like_authority_over_purchased_places",
      "make_all_laws_necessary_and_proper"],
     "exercise_exclusive_legislation_over_district"),
    # --- tool-cluster-r45: tool-spec-capitation-exports-preference (Art
    #     I Sec 9 cl 4-6) ----------------------------------------------------
    ("tool-r097", "tool-cluster-r45",
     "tool-spec-capitation-exports-preference",
     "state-capitation-tax-proposed",
     ["lay_capitation_only_in_proportion_to_census",
      "lay_no_tax_or_duty_on_exports",
      "give_no_port_preference_in_commerce_regulation"],
     "lay_no_tax_or_duty_on_exports"),
    ("tool-r098", "tool-cluster-r45",
     "tool-spec-capitation-exports-preference",
     "state-export-duty-proposed",
     ["lay_capitation_only_in_proportion_to_census",
      "lay_no_tax_or_duty_on_exports",
      "give_no_port_preference_in_commerce_regulation"],
     "give_no_port_preference_in_commerce_regulation"),
    ("tool-r099", "tool-cluster-r45",
     "tool-spec-capitation-exports-preference",
     "state-port-preference-question",
     ["lay_capitation_only_in_proportion_to_census",
      "lay_no_tax_or_duty_on_exports",
      "give_no_port_preference_in_commerce_regulation"],
     "lay_capitation_only_in_proportion_to_census"),
    # --- tool-cluster-r46: tool-spec-appropriations-titles (Art I Sec 9
    #     cl 7-8) ------------------------------------------------------------
    ("tool-r100", "tool-cluster-r46", "tool-spec-appropriations-titles",
     "state-treasury-drawal-pending",
     ["draw_money_only_by_appropriation",
      "publish_statement_of_receipts_and_expenditures",
      "accept_no_foreign_present_without_consent"],
     "publish_statement_of_receipts_and_expenditures"),
    ("tool-r101", "tool-cluster-r46", "tool-spec-appropriations-titles",
     "state-expenditure-account-question",
     ["draw_money_only_by_appropriation",
      "publish_statement_of_receipts_and_expenditures",
      "accept_no_foreign_present_without_consent"],
     "accept_no_foreign_present_without_consent"),
    ("tool-r102", "tool-cluster-r46", "tool-spec-appropriations-titles",
     "state-foreign-gift-offered",
     ["draw_money_only_by_appropriation",
      "publish_statement_of_receipts_and_expenditures",
      "accept_no_foreign_present_without_consent"],
     "draw_money_only_by_appropriation"),
    # --- tool-cluster-r47: tool-spec-state-treaties-coinage (Art I Sec
    #     10 cl 1) ------------------------------------------------------------
    ("tool-r103", "tool-cluster-r47", "tool-spec-state-treaties-coinage",
     "state-state-treaty-proposed",
     ["no_state_treaty_alliance_or_confederation",
      "no_state_coin_money_or_bills_of_credit",
      "no_law_impairing_obligation_of_contracts"],
     "no_state_coin_money_or_bills_of_credit"),
    ("tool-r104", "tool-cluster-r47", "tool-spec-state-treaties-coinage",
     "state-state-coinage-proposal",
     ["no_state_treaty_alliance_or_confederation",
      "no_state_coin_money_or_bills_of_credit",
      "no_law_impairing_obligation_of_contracts"],
     "no_law_impairing_obligation_of_contracts"),
    ("tool-r105", "tool-cluster-r47", "tool-spec-state-treaties-coinage",
     "state-contract-impairment-proposed",
     ["no_state_treaty_alliance_or_confederation",
      "no_state_coin_money_or_bills_of_credit",
      "no_law_impairing_obligation_of_contracts"],
     "no_state_treaty_alliance_or_confederation"),
    # --- tool-cluster-r48: tool-spec-state-tonnage-compacts (Art I Sec
    #     10 cl 2-3) -----------------------------------------------------------
    ("tool-r106", "tool-cluster-r48", "tool-spec-state-tonnage-compacts",
     "state-import-duty-without-consent",
     ["lay_no_imposts_or_duties_without_congress_consent",
      "no_duty_of_tonnage_without_congress_consent",
      "no_agreement_or_compact_without_congress_consent"],
     "no_duty_of_tonnage_without_congress_consent"),
    ("tool-r107", "tool-cluster-r48", "tool-spec-state-tonnage-compacts",
     "state-tonnage-duty-question",
     ["lay_no_imposts_or_duties_without_congress_consent",
      "no_duty_of_tonnage_without_congress_consent",
      "no_agreement_or_compact_without_congress_consent"],
     "no_agreement_or_compact_without_congress_consent"),
    ("tool-r108", "tool-cluster-r48", "tool-spec-state-tonnage-compacts",
     "state-interstate-compact-proposed",
     ["lay_no_imposts_or_duties_without_congress_consent",
      "no_duty_of_tonnage_without_congress_consent",
      "no_agreement_or_compact_without_congress_consent"],
     "lay_no_imposts_or_duties_without_congress_consent"),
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
