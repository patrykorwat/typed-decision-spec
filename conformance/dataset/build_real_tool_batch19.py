#!/usr/bin/env python3
"""#44 R2 M2 batch 19: real sourced tool cases (18 cases over 6 procedure specs).

Design decisions (recorded BEFORE implementation):

* TOOL VOLUME TRACK (R2-D5): the tool track stands at 117 of the 175
  target after batch 18; batch 19 adds 18 real sourced cases
  (tool-r109..r126) over 6 NEW procedure specs (tool-cluster-r49..r54),
  exactly the batch-3/6/10/12/14/18 protocol. Every spec derives from a
  VERBATIM public-domain excerpt embedded in the spec file (source URL
  + retrieval date + license above the excerpt; the file bytes are the
  datum, hashed into the manifest's procedure_spec_hashes). Source: the
  National Archives transcription of the Constitution (Article I Sec. 4
  cl. 1-2; Article II Sec. 4; Article III Sec. 1; Article III Sec. 3;
  Article IV Sec. 3; Article IV Sec. 4). Each spec is its own cluster
  (source_ref = spec_id), matching the R2-D5 SLA that reviews 100% of
  tool procedure specs.
* SPEC-TO-RULE FIDELITY (R2-D7): each spec file carries a derived
  next-step table whose every row is grounded in the quoted text; the
  rule table entries in labeler.py are a transcription of that table
  (second-labeler audit target at M2/M3 sampling).
* GOLD IS THE RULE (R2-D2): gold_tool COMPUTED at build time through
  labeler.label_tool (rule lookup keyed (spec_id, state)); per-case
  labeler identity `rule:labeler-v1` (batch-3/6/10/12/14/18 precedent).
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
  (batch-1..18 precedent).

Run:  python3 conformance/dataset/build_real_tool_batch19.py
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
    # --- tool-cluster-r49: tool-spec-elections-time-manner (Art I Sec 4
    #     cl 1-2) ----------------------------------------------------------
    ("tool-r109", "tool-cluster-r49", "tool-spec-elections-time-manner",
     "state-election-regulations-question",
     ["prescribe_election_regulations_in_each_state",
      "congress_may_make_or_alter_regulations",
      "assemble_at_least_once_every_year"],
     "congress_may_make_or_alter_regulations"),
    ("tool-r110", "tool-cluster-r49", "tool-spec-elections-time-manner",
     "state-congress-alteration-question",
     ["prescribe_election_regulations_in_each_state",
      "congress_may_make_or_alter_regulations",
      "assemble_at_least_once_every_year"],
     "assemble_at_least_once_every_year"),
    ("tool-r111", "tool-cluster-r49", "tool-spec-elections-time-manner",
     "state-congressional-meeting-scheduling",
     ["prescribe_election_regulations_in_each_state",
      "congress_may_make_or_alter_regulations",
      "assemble_at_least_once_every_year"],
     "prescribe_election_regulations_in_each_state"),
    # --- tool-cluster-r50: tool-spec-impeachment-removal (Art II Sec 4)
    ("tool-r112", "tool-cluster-r50", "tool-spec-impeachment-removal",
     "state-conviction-treason",
     ["remove_on_impeachment_conviction_treason",
      "remove_on_impeachment_conviction_bribery",
      "remove_on_impeachment_conviction_high_crimes_misdemeanors"],
     "remove_on_impeachment_conviction_bribery"),
    ("tool-r113", "tool-cluster-r50", "tool-spec-impeachment-removal",
     "state-conviction-bribery",
     ["remove_on_impeachment_conviction_treason",
      "remove_on_impeachment_conviction_bribery",
      "remove_on_impeachment_conviction_high_crimes_misdemeanors"],
     "remove_on_impeachment_conviction_high_crimes_misdemeanors"),
    ("tool-r114", "tool-cluster-r50", "tool-spec-impeachment-removal",
     "state-conviction-other-high-crimes",
     ["remove_on_impeachment_conviction_treason",
      "remove_on_impeachment_conviction_bribery",
      "remove_on_impeachment_conviction_high_crimes_misdemeanors"],
     "remove_on_impeachment_conviction_treason"),
    # --- tool-cluster-r51: tool-spec-judicial-power-tenure (Art III
    #     Sec 1) ------------------------------------------------------------
    ("tool-r115", "tool-cluster-r51", "tool-spec-judicial-power-tenure",
     "state-court-establishment-question",
     ["vest_judicial_power_one_supreme_and_inferior_courts",
      "hold_office_during_good_behaviour",
      "not_diminish_compensation_during_tenure"],
     "hold_office_during_good_behaviour"),
    ("tool-r116", "tool-cluster-r51", "tool-spec-judicial-power-tenure",
     "state-judge-tenure-question",
     ["vest_judicial_power_one_supreme_and_inferior_courts",
      "hold_office_during_good_behaviour",
      "not_diminish_compensation_during_tenure"],
     "not_diminish_compensation_during_tenure"),
    ("tool-r117", "tool-cluster-r51", "tool-spec-judicial-power-tenure",
     "state-judge-compensation-cut-proposed",
     ["vest_judicial_power_one_supreme_and_inferior_courts",
      "hold_office_during_good_behaviour",
      "not_diminish_compensation_during_tenure"],
     "vest_judicial_power_one_supreme_and_inferior_courts"),
    # --- tool-cluster-r52: tool-spec-treason (Art III Sec 3) --------------
    ("tool-r118", "tool-cluster-r52", "tool-spec-treason",
     "state-treason-definition-question",
     ["treason_only_levying_war_or_aiding_enemies",
      "convict_only_two_witnesses_same_overt_act",
      "no_corruption_of_blood_forfeiture_except_life"],
     "convict_only_two_witnesses_same_overt_act"),
    ("tool-r119", "tool-cluster-r52", "tool-spec-treason",
     "state-treason-conviction-pending",
     ["treason_only_levying_war_or_aiding_enemies",
      "convict_only_two_witnesses_same_overt_act",
      "no_corruption_of_blood_forfeiture_except_life"],
     "no_corruption_of_blood_forfeiture_except_life"),
    ("tool-r120", "tool-cluster-r52", "tool-spec-treason",
     "state-treason-punishment-bill",
     ["treason_only_levying_war_or_aiding_enemies",
      "convict_only_two_witnesses_same_overt_act",
      "no_corruption_of_blood_forfeiture_except_life"],
     "treason_only_levying_war_or_aiding_enemies"),
    # --- tool-cluster-r53: tool-spec-new-states-territory (Art IV
    #     Sec 3) ------------------------------------------------------------
    ("tool-r121", "tool-cluster-r53", "tool-spec-new-states-territory",
     "state-new-state-admission-proposed",
     ["admit_new_states_by_congress",
      "no_new_state_within_jurisdiction_without_consent",
      "dispose_and_make_needful_rules_for_territory"],
     "no_new_state_within_jurisdiction_without_consent"),
    ("tool-r122", "tool-cluster-r53", "tool-spec-new-states-territory",
     "state-intra-jurisdiction-formation",
     ["admit_new_states_by_congress",
      "no_new_state_within_jurisdiction_without_consent",
      "dispose_and_make_needful_rules_for_territory"],
     "dispose_and_make_needful_rules_for_territory"),
    ("tool-r123", "tool-cluster-r53", "tool-spec-new-states-territory",
     "state-territory-rules-question",
     ["admit_new_states_by_congress",
      "no_new_state_within_jurisdiction_without_consent",
      "dispose_and_make_needful_rules_for_territory"],
     "admit_new_states_by_congress"),
    # --- tool-cluster-r54: tool-spec-guarantee-protection (Art IV
    #     Sec 4) ------------------------------------------------------------
    ("tool-r124", "tool-cluster-r54", "tool-spec-guarantee-protection",
     "state-republican-form-question",
     ["guarantee_republican_form_of_government",
      "protect_state_against_invasion",
      "suppress_domestic_violence_on_application"],
     "protect_state_against_invasion"),
    ("tool-r125", "tool-cluster-r54", "tool-spec-guarantee-protection",
     "state-invasion-threat",
     ["guarantee_republican_form_of_government",
      "protect_state_against_invasion",
      "suppress_domestic_violence_on_application"],
     "suppress_domestic_violence_on_application"),
    ("tool-r126", "tool-cluster-r54", "tool-spec-guarantee-protection",
     "state-domestic-violence-application",
     ["guarantee_republican_form_of_government",
      "protect_state_against_invasion",
      "suppress_domestic_violence_on_application"],
     "guarantee_republican_form_of_government"),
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
        if gold is None:
            raise SystemExit(f"{cid}: rule table miss for "
                             f"({spec_id}, {state}) — add the entries to "
                             f"TOOL_RULE_TABLE first")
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
