#!/usr/bin/env python3
"""#44 R2 M2 batch 21: real sourced tool cases (18 cases over 6 procedure specs).

Design decisions (recorded BEFORE implementation):

* TOOL VOLUME TRACK (R2-D5): the tool track stands at 153 of the 175
  target after batch 20; batch 21 adds 18 real sourced cases
  (tool-r145..r162) over 6 NEW procedure specs (tool-cluster-r61..r66),
  exactly the batch-3/6/10/12/14/18/19/20 protocol. Every spec derives
  from a VERBATIM public-domain excerpt embedded in the spec file
  (source URL + retrieval date + license above the excerpt; the file
  bytes are the datum, hashed into the manifest's
  procedure_spec_hashes). Sources: the National Archives transcription
  of the Constitution (Article II Sec. 2 cl. 3; Article III Sec. 2
  cl. 3; Article III Sec. 3 cl. 2; Article IV Sec. 2 cl. 1; Article
  VII) and the National Archives Bill of Rights transcript ("Article
  the seventh" = the Fifth Amendment). Each spec is its own cluster
  (source_ref = spec_id), matching the R2-D5 SLA that reviews 100% of
  tool procedure specs.
* SPEC-TO-RULE FIDELITY (R2-D7): each spec file carries a derived
  next-step table whose every row is grounded in the quoted text; the
  rule table entries in labeler.py are a transcription of that table
  (second-labeler audit target at M2/M3 sampling).
* GOLD IS THE RULE (R2-D2): gold_tool COMPUTED at build time through
  labeler.label_tool (rule lookup keyed (spec_id, state)); per-case
  labeler identity `rule:labeler-v1` (precedent batches 3-20).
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
  (batch-1..20 precedent).

Run:  python3 conformance/dataset/build_real_tool_batch21.py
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
    # --- tool-cluster-r61: tool-spec-recess-appointments (Art II Sec 2
    #     cl 3) ------------------------------------------------------------
    ("tool-r145", "tool-cluster-r61", "tool-spec-recess-appointments",
     "state-recess-vacancy-open",
     ["fill_up_vacancies_during_recess",
      "grant_commissions",
      "expire_at_end_of_next_session"],
     "grant_commissions"),
    ("tool-r146", "tool-cluster-r61", "tool-spec-recess-appointments",
     "state-recess-commission-to-issue",
     ["fill_up_vacancies_during_recess",
      "grant_commissions",
      "expire_at_end_of_next_session"],
     "expire_at_end_of_next_session"),
    ("tool-r147", "tool-cluster-r61", "tool-spec-recess-appointments",
     "state-commission-term-question",
     ["fill_up_vacancies_during_recess",
      "grant_commissions",
      "expire_at_end_of_next_session"],
     "fill_up_vacancies_during_recess"),
    # --- tool-cluster-r62: tool-spec-jury-trial-venue (Art III Sec 2
    #     cl 3) --------------------------------------------------------------
    ("tool-r148", "tool-cluster-r62", "tool-spec-jury-trial-venue",
     "state-criminal-trial-mode-question",
     ["trial_by_jury_except_impeachment",
      "hold_trial_in_state_where_committed",
      "trial_at_place_congress_directed"],
     "hold_trial_in_state_where_committed"),
    ("tool-r149", "tool-cluster-r62", "tool-spec-jury-trial-venue",
     "state-trial-venue-question",
     ["trial_by_jury_except_impeachment",
      "hold_trial_in_state_where_committed",
      "trial_at_place_congress_directed"],
     "trial_at_place_congress_directed"),
    ("tool-r150", "tool-cluster-r62", "tool-spec-jury-trial-venue",
     "state-crime-outside-any-state",
     ["trial_by_jury_except_impeachment",
      "hold_trial_in_state_where_committed",
      "trial_at_place_congress_directed"],
     "trial_by_jury_except_impeachment"),
    # --- tool-cluster-r63: tool-spec-treason-punishment (Art III Sec 3
    #     cl 2) ---------------------------------------------------------------
    ("tool-r151", "tool-cluster-r63", "tool-spec-treason-punishment",
     "state-treason-convicted-punishment",
     ["congress_declares_punishment_of_treason",
      "attainder_no_corruption_of_blood",
      "forfeiture_only_during_life_of_person_attainted"],
     "attainder_no_corruption_of_blood"),
    ("tool-r152", "tool-cluster-r63", "tool-spec-treason-punishment",
     "state-attainder-consequences",
     ["congress_declares_punishment_of_treason",
      "attainder_no_corruption_of_blood",
      "forfeiture_only_during_life_of_person_attainted"],
     "forfeiture_only_during_life_of_person_attainted"),
    ("tool-r153", "tool-cluster-r63", "tool-spec-treason-punishment",
     "state-forfeiture-scope-question",
     ["congress_declares_punishment_of_treason",
      "attainder_no_corruption_of_blood",
      "forfeiture_only_during_life_of_person_attainted"],
     "congress_declares_punishment_of_treason"),
    # --- tool-cluster-r64: tool-spec-privileges-immunities (Art IV Sec 2
    #     cl 1) -----------------------------------------------------------------
    ("tool-r154", "tool-cluster-r64", "tool-spec-privileges-immunities",
     "state-citizen-entering-another-state",
     ["entitled_to_all_privileges_and_immunities",
      "citizens_of_each_state_entitled",
      "privileges_of_citizens_in_several_states"],
     "citizens_of_each_state_entitled"),
    ("tool-r155", "tool-cluster-r64", "tool-spec-privileges-immunities",
     "state-entitlement-holder-question",
     ["entitled_to_all_privileges_and_immunities",
      "citizens_of_each_state_entitled",
      "privileges_of_citizens_in_several_states"],
     "privileges_of_citizens_in_several_states"),
    ("tool-r156", "tool-cluster-r64", "tool-spec-privileges-immunities",
     "state-several-states-treatment-question",
     ["entitled_to_all_privileges_and_immunities",
      "citizens_of_each_state_entitled",
      "privileges_of_citizens_in_several_states"],
     "entitled_to_all_privileges_and_immunities"),
    # --- tool-cluster-r65: tool-spec-ratification (Art VII) ---------------
    ("tool-r157", "tool-cluster-r65", "tool-spec-ratification",
     "state-ratification-underway",
     ["ratification_by_conventions_of_states",
      "nine_states_sufficient",
      "establishment_between_ratifying_states"],
     "nine_states_sufficient"),
    ("tool-r158", "tool-cluster-r65", "tool-spec-ratification",
     "state-establishment-threshold-question",
     ["ratification_by_conventions_of_states",
      "nine_states_sufficient",
      "establishment_between_ratifying_states"],
     "establishment_between_ratifying_states"),
    ("tool-r159", "tool-cluster-r65", "tool-spec-ratification",
     "state-establishment-scope-question",
     ["ratification_by_conventions_of_states",
      "nine_states_sufficient",
      "establishment_between_ratifying_states"],
     "ratification_by_conventions_of_states"),
    # --- tool-cluster-r66: tool-spec-fifth-amendment-process (Bill of
    #     Rights transcript, "Article the seventh" = Amendment V) -------------
    ("tool-r160", "tool-cluster-r66", "tool-spec-fifth-amendment-process",
     "state-capital-crime-charged",
     ["answer_only_on_grand_jury_indictment",
      "no_twice_in_jeopardy",
      "just_compensation_required"],
     "no_twice_in_jeopardy"),
    ("tool-r161", "tool-cluster-r66", "tool-spec-fifth-amendment-process",
     "state-second-prosecution-same-offence",
     ["answer_only_on_grand_jury_indictment",
      "no_twice_in_jeopardy",
      "just_compensation_required"],
     "just_compensation_required"),
    ("tool-r162", "tool-cluster-r66", "tool-spec-fifth-amendment-process",
     "state-property-taken-for-public-use",
     ["answer_only_on_grand_jury_indictment",
      "no_twice_in_jeopardy",
      "just_compensation_required"],
     "answer_only_on_grand_jury_indictment"),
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
