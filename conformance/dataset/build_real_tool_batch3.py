#!/usr/bin/env python3
"""#44 R2 M2 batch 3: real sourced tool cases (18 cases over 6 procedure specs).

Design decisions (recorded BEFORE implementation):

* REAL SOURCED SPECS (R2-D5 M2 tool track): unlike the machinery seed
  (by-construction specs alpha/beta/gamma), every new spec is derived
  from a VERBATIM public-domain excerpt embedded in the spec file
  (source URL + retrieval date + license above the excerpt; the file
  bytes are the datum, hashed into the manifest's
  procedure_spec_hashes). Five specs derive from the U.S. Constitution
  transcription (National Archives; Article I Sec. 7 cl. 1, Article V,
  Article I Sec. 2 cl. 5 + Sec. 3 cl. 6, Amendment XXV Sec. 3-4,
  Amendment XII, Article I Sec. 7 cl. 2 ten-Days rule) — document-level
  overlap is shared provenance; the PROCEDURE SPEC is the tool track's
  source unit (source_ref = spec_id) and each spec is its own cluster,
  matching the R2-D5 SLA that reviews 100% of tool procedure specs.
* SPEC-TO-RULE FIDELITY: each spec file carries a derived next-step
  table whose every row is grounded in the quoted text; the rule table
  entries in labeler.py are a transcription of that table (the R2-D7
  second-labeler protocol for tool — spec-only derivation blind to the
  rule table — audits exactly this fidelity at M2/M3 sampling).
* GOLD IS THE RULE, NOT A JUDGMENT (R2-D2): gold_tool is COMPUTED at
  build time through labeler.label_tool (rule lookup keyed
  (spec_id, state)); per-case labeler identity is `rule:labeler-v1`
  (seed/batch-2 precedent); no authoring-judgment identity claimed.
* NON-SATURATION (R2-D6): every case has a plausible-but-wrong next
  step in the declared vocabulary (the designated distractor is another
  tool of the SAME procedure chain — a step ahead, a step behind, or
  the sibling branch — never an unrelated name).
* BALANCE (check 7): k = 3 tools on every case, vocabulary in canonical
  chain order, so each spec contributes one gold at index 0/1/2 —
  6/6/6 across the batch and the per-split gold-at-index-0 frequency
  stays near 1/3 after the seeded re-cut.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4):
  the recorded seed is preserved; the table is REGENERATED for the
  grown cluster list and every case file's split field is synced
  mechanically (batch-1/2 precedent).
* Distractor choice: state-1 -> the following chain step (skipping
  ahead), state-2 -> the following chain step, state-3 -> the first
  chain step (backtracking); both wrong-next-step readings are
  plausible against the spec text.

Run:  python3 conformance/dataset/build_real_tool_batch3.py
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

DATE = "2026-11-29"
LABELER = {
    "procedure": "rule:tool-table-lookup",
    "identity": "rule:labeler-v1",
    "date": DATE,
}
LICENSE = "Public domain (U.S. Government work)"

# (case_id, cluster, spec_id, state, vocabulary, distractor)
CASES = [
    # --- tool-cluster-r01: tool-spec-bill-reconsideration ----------------
    ("tool-r001", "tool-cluster-r01", "tool-spec-bill-reconsideration",
     "state-presented-to-president",
     ["sign_or_return_bill", "proceed_to_reconsider", "send_to_other_house"],
     "proceed_to_reconsider"),
    ("tool-r002", "tool-cluster-r01", "tool-spec-bill-reconsideration",
     "state-objections-entered",
     ["sign_or_return_bill", "proceed_to_reconsider", "send_to_other_house"],
     "send_to_other_house"),
    ("tool-r003", "tool-cluster-r01", "tool-spec-bill-reconsideration",
     "state-reconsidered-two-thirds",
     ["sign_or_return_bill", "proceed_to_reconsider", "send_to_other_house"],
     "sign_or_return_bill"),
    # --- tool-cluster-r02: tool-spec-amendment ---------------------------
    ("tool-r004", "tool-cluster-r02", "tool-spec-amendment",
     "state-two-thirds-deem-necessary",
     ["propose_amendments", "call_proposing_convention",
      "ratify_three_fourths"],
     "call_proposing_convention"),
    ("tool-r005", "tool-cluster-r02", "tool-spec-amendment",
     "state-two-thirds-state-applications",
     ["propose_amendments", "call_proposing_convention",
      "ratify_three_fourths"],
     "ratify_three_fourths"),
    ("tool-r006", "tool-cluster-r02", "tool-spec-amendment",
     "state-amendment-proposed",
     ["propose_amendments", "call_proposing_convention",
      "ratify_three_fourths"],
     "propose_amendments"),
    # --- tool-cluster-r03: tool-spec-impeachment -------------------------
    ("tool-r007", "tool-cluster-r03", "tool-spec-impeachment",
     "state-house-considering-impeachment",
     ["house_impeachment_vote", "senate_try_impeachment",
      "convict_two_thirds_present"],
     "senate_try_impeachment"),
    ("tool-r008", "tool-cluster-r03", "tool-spec-impeachment",
     "state-house-impeached",
     ["house_impeachment_vote", "senate_try_impeachment",
      "convict_two_thirds_present"],
     "convict_two_thirds_present"),
    ("tool-r009", "tool-cluster-r03", "tool-spec-impeachment",
     "state-senate-sitting-for-trial",
     ["house_impeachment_vote", "senate_try_impeachment",
      "convict_two_thirds_present"],
     "house_impeachment_vote"),
    # --- tool-cluster-r04: tool-spec-inability ---------------------------
    ("tool-r010", "tool-cluster-r04", "tool-spec-inability",
     "state-president-transmits-inability",
     ["vice_president_discharges", "vice_president_assumes_immediately",
      "congress_decides_within_21_days"],
     "vice_president_assumes_immediately"),
    ("tool-r011", "tool-cluster-r04", "tool-spec-inability",
     "state-vp-and-officers-transmit",
     ["vice_president_discharges", "vice_president_assumes_immediately",
      "congress_decides_within_21_days"],
     "congress_decides_within_21_days"),
    ("tool-r012", "tool-cluster-r04", "tool-spec-inability",
     "state-conflict-before-congress",
     ["vice_president_discharges", "vice_president_assumes_immediately",
      "congress_decides_within_21_days"],
     "vice_president_discharges"),
    # --- tool-cluster-r05: tool-spec-contingent-election ------------------
    ("tool-r013", "tool-cluster-r05", "tool-spec-contingent-election",
     "state-no-electoral-majority-president",
     ["house_choose_immediately", "votes_by_states",
      "senate_choose_from_two"],
     "votes_by_states"),
    ("tool-r014", "tool-cluster-r05", "tool-spec-contingent-election",
     "state-house-choosing-president",
     ["house_choose_immediately", "votes_by_states",
      "senate_choose_from_two"],
     "senate_choose_from_two"),
    ("tool-r015", "tool-cluster-r05", "tool-spec-contingent-election",
     "state-no-electoral-majority-vice",
     ["house_choose_immediately", "votes_by_states",
      "senate_choose_from_two"],
     "house_choose_immediately"),
    # --- tool-cluster-r06: tool-spec-bill-ten-days ------------------------
    ("tool-r016", "tool-cluster-r06", "tool-spec-bill-ten-days",
     "state-bill-presented",
     ["await_return_within_ten_days", "record_law_as_if_signed",
      "record_not_a_law"],
     "record_law_as_if_signed"),
    ("tool-r017", "tool-cluster-r06", "tool-spec-bill-ten-days",
     "state-ten-days-elapsed-no-return",
     ["await_return_within_ten_days", "record_law_as_if_signed",
      "record_not_a_law"],
     "record_not_a_law"),
    ("tool-r018", "tool-cluster-r06", "tool-spec-bill-ten-days",
     "state-return-prevented-by-adjournment",
     ["await_return_within_ten_days", "record_law_as_if_signed",
      "record_not_a_law"],
     "await_return_within_ten_days"),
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
