#!/usr/bin/env python3
"""#44 R2 M2 batch 22: real sourced tool cases (CLOSING batch, 4 cases over 2
procedure specs) — completes the tool track at the R2-D5 target of 175.

Design decisions (recorded BEFORE implementation):

* TOOL VOLUME TRACK (R2-D5): the tool track stands at 171 of the 175
  target after batch 21; this closing batch adds the last 4 real sourced
  cases (tool-r163..r166) over 2 NEW procedure specs
  (tool-cluster-r67..r68), exactly the batch-3..21 protocol. Every spec
  derives from a VERBATIM public-domain excerpt embedded in the spec
  file (source URL + retrieval date + license above the excerpt; the
  file bytes are the datum, hashed into the manifest's
  procedure_spec_hashes). Sources: the National Archives Constitution
  transcript (Article II Sec. 1 cl. 4 — electors' voting time and day)
  and the National Archives Bill of Rights transcript ("Article the
  eighth" = the Sixth Amendment — criminal-trial rights). Each spec is
  its own cluster (source_ref = spec_id), matching the R2-D5 SLA that
  reviews 100% of tool procedure specs.
* SPEC-TO-RULE FIDELITY (R2-D7): each spec file carries a derived
  next-step table whose every row is grounded in the quoted text; the
  rule table entries in labeler.py are a transcription of that table
  (second-labeler audit target at M2/M3 sampling). All three rows per
  spec are transcribed even though the closing batch exercises two
  states per spec (the third state has a rule-table entry but no case
  — the table, not the batch, is the audit target).
* GOLD IS THE RULE (R2-D2): gold_tool COMPUTED at build time through
  labeler.label_tool (rule lookup keyed (spec_id, state)); per-case
  labeler identity `rule:labeler-v1` (precedent batches 3-21).
* NON-SATURATION (R2-D6): every case has a plausible-but-wrong next
  step in the declared vocabulary, drawn from the SAME procedure chain
  (gold at chain position i -> distractor at the following chain
  position; the last chain step wraps to the first; never an unrelated
  name).
* BALANCE (check 7): k = 3 tools on every case, vocabulary in canonical
  chain order; the 4-case closing batch spreads gold at index
  0/1/1/2 (tally assert below), keeping every split's gold-at-index-0
  frequency near 1/k over the full grown corpus.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED over the grown
  cluster list and every case file's split field is synced mechanically
  (batch-1..21 precedent).

Run:  python3 conformance/dataset/build_real_tool_batch22.py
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
    # --- tool-cluster-r67: tool-spec-electors-voting-day (Art II Sec 1
    #     cl 4) ------------------------------------------------------------
    ("tool-r163", "tool-cluster-r67", "tool-spec-electors-voting-day",
     "state-electors-choosing-time-question",
     ["congress_may_determine_time_of_choosing_electors",
      "congress_may_determine_day_of_giving_votes",
      "same_day_throughout_the_united_states"],
     "congress_may_determine_day_of_giving_votes"),
    ("tool-r164", "tool-cluster-r67", "tool-spec-electors-voting-day",
     "state-electors-votes-day-question",
     ["congress_may_determine_time_of_choosing_electors",
      "congress_may_determine_day_of_giving_votes",
      "same_day_throughout_the_united_states"],
     "same_day_throughout_the_united_states"),
    # --- tool-cluster-r68: tool-spec-sixth-amendment-trial (Bill of
    #     Rights transcript, "Article the eighth" = Amendment VI) ---------
    ("tool-r165", "tool-cluster-r68", "tool-spec-sixth-amendment-trial",
     "state-jury-district-selection-question",
     ["speedy_and_public_trial_right",
      "impartial_jury_of_state_and_district",
      "assistance_of_counsel_for_defence"],
     "assistance_of_counsel_for_defence"),
    ("tool-r166", "tool-cluster-r68", "tool-spec-sixth-amendment-trial",
     "state-accused-defence-preparation",
     ["speedy_and_public_trial_right",
      "impartial_jury_of_state_and_district",
      "assistance_of_counsel_for_defence"],
     "speedy_and_public_trial_right"),
]


def spec_text(spec_id: str) -> str:
    return (HERE / "specs" / f"{spec_id}.md").read_text(encoding="utf-8")


def main() -> int:
    if len(CASES) != 4:
        raise SystemExit("batch size drift")
    # Build-time verification BEFORE anything is written: gold is the
    # rule's output, the vocabulary and distractor guards hold, the
    # spec file exists, and gold positions spread 1/2/1.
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
    if sorted(gold_idx_tally.values()) != [1, 1, 2]:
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
