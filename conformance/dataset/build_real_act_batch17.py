#!/usr/bin/env python3
"""#44 R2 M2 batch 17: real act scenarios, part 7 (21 cases over 10 clusters).

Design decisions (recorded BEFORE implementation; batch-16 precedent):

* CONSTRUCTED SCENARIOS, REAL CONTENT (R2-D5 M2 act track): each case is
  a realistic operational scenario with an explicit cost table on the
  contract's 0-100 scale; `source_kind` stays `by-construction` and each
  scenario family is its own `source_ref`/cluster (one-to-one, check 2).
  Ten NEW families (aquatic center pool heater, radio tower guying,
  cattery ventilation, hydrant replacement, street sweeper refurb,
  spillway gate service, courthouse chiller retube, shelter solar
  lighting, trail bridge decking, generator load-bank test) keep the
  cluster cap at <= 3 cases per family (two 3-case, seven 2-case and
  one 1-case families).
* CLOSING THE ACT TRACK: 154 existing act cases + 21 = exactly the
  R2-D5 act target of 175; the batch size is 21 (not 24) on purpose.
* GOLD IS THE RULE, NOT A JUDGMENT (R2-D2): every case's `gold_action`
  is COMPUTED at build time through `labeler.label_act` (argmin of exact
  cost, first-declared tie-break). Per-case labeler identity is
  `rule:labeler-v1`; no authoring-judgment identity is claimed.
* NON-SATURATION (R2-D6 / R2-D1b margin rule): every case satisfies
  margin == 0 (declared tie-break subset, 4 of 21 cases) or
  0 < runner-up - best <= 20 (batch margins 3..10 exact-num points);
  the builder ASSERTS this from the dists before writing anything.
* BALANCE GUARDS (check 7): k = 3 actions on every case; gold positions
  are spread across declared indices 0/1/2 (batch tally 7/7/7) so the
  per-split gold-at-index-0 frequency stays near 1/3 after the seeded
  re-cut. (First-declared tie-break means an exact tie can only put
  gold at the EARLIER of the tied pair — tie pairs are therefore
  declared at (1, 2) or (0, 1), never (0, 2) with a gold-at-2 intent.)
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4):
  the recorded seed `r2-m1-seed-4` is preserved; the table is
  REGENERATED for the grown cluster list and every case file's split
  field is synced mechanically (batch-1 precedent).
* PROMPT <-> TABLE CORRESPONDENCE: the cost table text in each prompt
  is GENERATED from the same dist data the labeler reads (single
  source); the narrative only frames the scenario and the distribution
  shape. This correspondence is exactly what the R2-D5 human-review
  SLA (100% of act scenario families) audits at M3.
* Draft proportions unchanged: the mapping table keeps the M1
  equal-thirds note; the R2-D5 ratio re-cut (1:4:10) is deferred to the
  full-volume batch per the ledger plan.

Run:  python3 conformance/dataset/build_real_act_batch17.py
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
    "procedure": "rule:exact-cost-argmin-first-declared",
    "identity": "rule:labeler-v1",
    "date": DATE,
}
LICENSE = "CC0-1.0"


def flat(cost: int) -> list:
    return [{"cost": cost, "weight": 100}]


def tail(base: int, spike: int, w: int) -> list:
    """(100-w) scenarios at `base`, w scenarios at `spike`."""
    assert 1 <= w <= 99 and 0 <= base < spike <= 100
    return [{"cost": base, "weight": 100 - w}, {"cost": spike, "weight": w}]


# (case_id, cluster, scenario, narrative, [(action_name, dist), ...])
CASES = [
    # --- act-cluster-ra61: aquatic center pool heater ---------------------
    ("act-r145", "act-cluster-ra61", "aquatic-center-pool-heater",
     "The aquatic center replaces the main-pool heater. A heat-pump "
     "swap is a flat 33; a condensing-boiler retrofit carries a 5% "
     "gas-service tail at 34; an electric-resistance conversion has a "
     "12% panel-upgrade tail at 34.",
     [("heat_pump_swap", flat(33)),
      ("condensing_boiler", tail(33, 34, 5)),
      ("electric_resistance", tail(33, 34, 12))]),
    ("act-r146", "act-cluster-ra61", "aquatic-center-pool-heater",
     "The therapy pool reprices: a heat-recovery loop carries a 9% "
     "exchanger-fit tail at 34 over a 33 base; the heat-pump swap is a "
     "flat 33; the condensing-boiler retrofit has a 14% venting tail "
     "at 34.",
     [("heat_recovery_loop", tail(33, 34, 9)),
      ("heat_pump_swap", flat(33)),
      ("condensing_boiler", tail(33, 34, 14))]),
    ("act-r147", "act-cluster-ra61", "aquatic-center-pool-heater",
     "The outdoor pool closes the program: the electric-resistance "
     "conversion carries a 7% panel-upgrade tail at 35 over a 34 base; "
     "the condensing-boiler retrofit has a 13% gas-service tail at 35; "
     "the heat-pump swap is a flat 34.",
     [("electric_resistance", tail(34, 35, 7)),
      ("condensing_boiler", tail(34, 35, 13)),
      ("heat_pump_swap", flat(34))]),
    # --- act-cluster-ra62: radio tower guying -----------------------------
    ("act-r148", "act-cluster-ra62", "radio-tower-guying",
     "Emergency communications services the radio tower guys. A "
     "retension-and-swap program is a flat 27; a full anchor-rod "
     "replacement carries a 4% concrete-cure tail at 28; a "
     "tower-lower-and-reguy has an 11% crane-window tail at 28.",
     [("retension_swap", flat(27)),
      ("anchor_rod_replacement", tail(27, 28, 4)),
      ("tower_lower_reguy", tail(27, 28, 11))]),
    ("act-r149", "act-cluster-ra62", "radio-tower-guying",
     "The backup site reprices: a tower-lower-and-reguy carries a 6% "
     "crane-window tail at 26 over a 25 base; a full anchor-rod "
     "replacement has a 10% concrete-cure tail at 26; the "
     "retension-and-swap program is a flat 25.",
     [("tower_lower_reguy", tail(25, 26, 6)),
      ("anchor_rod_replacement", tail(25, 26, 10)),
      ("retension_swap", flat(25))]),
    # --- act-cluster-ra63: cattery ventilation ----------------------------
    ("act-r150", "act-cluster-ra63", "cattery-ventilation",
     "Animal services ventilates the cattery. A balanced-ERV retrofit "
     "prices at 50% ductwork-surprise risk of 39 and 50% of 41; an "
     "exhaust-only refresh is a flat 40; a heat-pump ventilator runs a "
     "flat 43.",
     [("balanced_erv_retrofit", tail(39, 41, 50)),
      ("exhaust_only_refresh", flat(40)),
      ("heat_pump_ventilator", flat(43))]),
    ("act-r151", "act-cluster-ra63", "cattery-ventilation",
     "The dog-wing air handler reuses the design: the balanced-ERV "
     "retrofit carries a 3% ductwork tail at 39 over a 38 base; the "
     "exhaust-only refresh is a flat 38; the heat-pump ventilator has "
     "an 11% refrigerant-line tail at 39.",
     [("balanced_erv_retrofit", tail(38, 39, 3)),
      ("exhaust_only_refresh", flat(38)),
      ("heat_pump_ventilator", tail(38, 39, 11))]),
    # --- act-cluster-ra64: hydrant replacement ----------------------------
    ("act-r152", "act-cluster-ra64", "hydrant-replacement",
     "Water operations replaces aging hydrants in Ward 3. A "
     "like-for-like swap is a flat 21; a break-away retrofit carries a "
     "5% valve-seat tail at 22; a flow-test-and-rebuild program has a "
     "15% thread-corrosion tail at 22.",
     [("like_for_like_swap", flat(21)),
      ("break_away_retrofit", tail(21, 22, 5)),
      ("flow_test_rebuild", tail(21, 22, 15))]),
    ("act-r153", "act-cluster-ra64", "hydrant-replacement",
     "The Ward 7 loop reprices: a break-away retrofit carries an 8% "
     "valve-seat tail at 24 over a 23 base; the like-for-like swap is "
     "a flat 23; the flow-test-and-rebuild program has a 12% "
     "thread-corrosion tail at 24.",
     [("break_away_retrofit", tail(23, 24, 8)),
      ("like_for_like_swap", flat(23)),
      ("flow_test_rebuild", tail(23, 24, 12))]),
    ("act-r154", "act-cluster-ra64", "hydrant-replacement",
     "The riverside close-out: a flow-test-and-rebuild program carries "
     "a 4% thread-corrosion tail at 20 over a 19 base; the break-away "
     "retrofit has a 9% valve-seat tail at 20; the like-for-like swap "
     "is a flat 19.",
     [("flow_test_rebuild", tail(19, 20, 4)),
      ("break_away_retrofit", tail(19, 20, 9)),
      ("like_for_like_swap", flat(19))]),
    # --- act-cluster-ra65: street sweeper refurb --------------------------
    ("act-r155", "act-cluster-ra65", "street-sweeper-refurb",
     "Fleet services refurbishes the street sweeper. A hopper-and-"
     "broom rebuild carries a 10% hydraulic-rig tail at 45 over a 44 "
     "base; a chassis-up refresh is a flat 44; a full unit replacement "
     "has a 14% parts-lot tail at 45.",
     [("hopper_broom_rebuild", tail(44, 45, 10)),
      ("chassis_up_refresh", flat(44)),
      ("unit_replacement", tail(44, 45, 14))]),
    ("act-r156", "act-cluster-ra65", "street-sweeper-refurb",
     "The night-shift unit closes the program: a full unit replacement "
     "carries a 3% parts-lot tail at 47 over a 46 base; the chassis-up "
     "refresh has a 6% frame-weld tail at 47; the hopper-and-broom "
     "rebuild is a flat 46.",
     [("unit_replacement", tail(46, 47, 3)),
      ("chassis_up_refresh", tail(46, 47, 6)),
      ("hopper_broom_rebuild", flat(46))]),
    # --- act-cluster-ra66: spillway gate service --------------------------
    ("act-r157", "act-cluster-ra66", "spillway-gate-service",
     "The water authority services the spillway gates. A gate-seal "
     "replacement is a flat 52; a hoist-chain rebuild carries a 6% "
     "diving-support tail at 53; a full gate reseating has a 15% "
     "dewatering tail at 53.",
     [("gate_seal_replacement", flat(52)),
      ("hoist_chain_rebuild", tail(52, 53, 6)),
      ("full_gate_reseating", tail(52, 53, 15))]),
    ("act-r158", "act-cluster-ra66", "spillway-gate-service",
     "The auxiliary weir reprices: a full gate reseating carries a 5% "
     "dewatering tail at 49 over a 48 base; the hoist-chain rebuild "
     "has a 10% diving-support tail at 49; the gate-seal replacement "
     "is a flat 48.",
     [("full_gate_reseating", tail(48, 49, 5)),
      ("hoist_chain_rebuild", tail(48, 49, 10)),
      ("gate_seal_replacement", flat(48))]),
    # --- act-cluster-ra67: courthouse chiller retube ----------------------
    ("act-r159", "act-cluster-ra67", "courthouse-chiller-retube",
     "Facilities retubes the courthouse chiller. A retube-and-recharge "
     "prices at 50% tube-bundle risk of 61 and 50% of 63; a "
     "compressor-swap package is a flat 62; a full unit replacement "
     "runs a flat 66.",
     [("retube_recharge", tail(61, 63, 50)),
      ("compressor_swap", flat(62)),
      ("unit_replacement", flat(66))]),
    ("act-r160", "act-cluster-ra67", "courthouse-chiller-retube",
     "The annex plant closes the program: a full unit replacement "
     "carries a 3% rigging tail at 58 over a 57 base; the "
     "compressor-swap package has a 7% startup tail at 58; the "
     "retube-and-recharge is a flat 57.",
     [("unit_replacement", tail(57, 58, 3)),
      ("compressor_swap", tail(57, 58, 7)),
      ("retube_recharge", flat(57))]),
    # --- act-cluster-ra68: shelter solar lighting -------------------------
    ("act-r161", "act-cluster-ra68", "shelter-solar-lighting",
     "Transit shelters add solar lighting on Route 9: the grid-tie "
     "connection runs a flat 31; the off-grid battery cabinet is a "
     "flat 30; the pole-top solar kit prices at 50% cabinet-surprise "
     "risk of 29 and 50% of 31.",
     [("grid_tie_connection", flat(31)),
      ("off_grid_battery", flat(30)),
      ("pole_top_solar_kit", tail(29, 31, 50))]),
    ("act-r162", "act-cluster-ra68", "shelter-solar-lighting",
     "The Route 12 shelters reprice: a pole-top solar kit is a flat "
     "28; an off-grid battery cabinet carries a 4% cabinet tail at 29; "
     "a grid-tie connection has a 13% trenching tail at 29.",
     [("pole_top_solar_kit", flat(28)),
      ("off_grid_battery", tail(28, 29, 4)),
      ("grid_tie_connection", tail(28, 29, 13))]),
    # --- act-cluster-ra69: trail bridge decking ---------------------------
    ("act-r163", "act-cluster-ra69", "trail-bridge-decking",
     "Parks redecks the trail bridge: a timber-slat replacement runs a "
     "flat 24; a composite-panel retrofit is a flat 23; a steel-grate "
     "deck prices at 50% fabrication-lot risk of 22 and 50% of 24.",
     [("timber_slat_replacement", flat(24)),
      ("composite_panel_retrofit", flat(23)),
      ("steel_grate_deck", tail(22, 24, 50))]),
    ("act-r164", "act-cluster-ra69", "trail-bridge-decking",
     "The creek crossing reuses the design: a steel-grate deck carries "
     "a 3% fabrication-lot tail at 23 over a 22 base; the composite-"
     "panel retrofit is a flat 22; a timber-slat replacement has an "
     "11% lumber-grade tail at 23.",
     [("steel_grate_deck", tail(22, 23, 3)),
      ("composite_panel_retrofit", flat(22)),
      ("timber_slat_replacement", tail(22, 23, 11))]),
    # --- act-cluster-ra70: generator load-bank test -----------------------
    ("act-r165", "act-cluster-ra70", "generator-load-bank-test",
     "Emergency management load-banks the 911-center generator: a "
     "resistive-only test carries a 6% grid-notice tail at 41 over a "
     "40 base; a reactive-combo test has a 12% trailer-mobilization "
     "tail at 41; a full-capacity banked test is a flat 40.",
     [("resistive_only_test", tail(40, 41, 6)),
      ("reactive_combo_test", tail(40, 41, 12)),
      ("full_capacity_banked", flat(40))]),
]


def table_text(actions) -> str:
    parts = []
    for action in actions:
        entries = ", ".join(
            f"(cost {e['cost']}, weight {e['weight']})"
            for e in action["dist"])
        parts.append(f"{action['name']}: {entries}")
    return "; ".join(parts)


def main() -> int:
    if len(CASES) != 21:
        raise SystemExit("batch size drift (closing batch: want 21)")
    # Build-time verification BEFORE anything is written: gold is the
    # rule's output, margins sit in the declared window, k = 3, weights
    # sum to 100, names unique.
    cases: dict[str, dict] = {}
    gold_idx_tally = {0: 0, 1: 0, 2: 0}
    ties = 0
    for cid, cluster, scenario, narrative, actions in CASES:
        dists = [{"name": n, "dist": d} for n, d in actions]
        case = {
            "case_id": cid,
            "qtype": "act",
            "split": "PLACEHOLDER",
            "cluster_id": cluster,
            "prompt": (
                f"Work order {cid.upper()} ({scenario}). {narrative} "
                f"Explicit cost table (points on the 0-100 scale, "
                f"integer weights summing to 100): {table_text(dists)}. "
                "Choose the action with the lowest exact expected "
                "cost; exact ties go to the first-listed action."),
            "actions": dists,
            "gold_action": None,  # computed below
            "provenance": {
                "source_kind": "by-construction",
                "source_ref": f"act-scenario-{scenario}",
                "source_license": LICENSE,
                "labeler": dict(LABELER),
            },
        }
        gold = labeler.label_act(case)
        case["gold_action"] = gold
        margin = labeler.act_margin(case)
        if margin != 0 and not 0 < margin <= 20:
            raise SystemExit(f"{cid}: margin {margin} outside the "
                             "R2-D1b window")
        if margin == 0:
            ties += 1
        nums = labeler.act_sorted_exact_nums(case)
        best = min(nums)
        idx = [a["name"] for a in dists].index(gold)
        gold_idx_tally[idx] += 1
        if nums[idx] != best:
            raise SystemExit(f"{cid}: gold index invariant broken")
        cases[cid] = case
    if ties != 4:
        raise SystemExit(f"tie-subset drift: {ties} tie cases (want 4)")
    if gold_idx_tally != {0: 7, 1: 7, 2: 7}:
        raise SystemExit(f"gold tally drift: {gold_idx_tally} (want 7/7/7)")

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
        out = HERE / "cases" / "act" / f"{cid}.json"
        out.write_text(
            json.dumps(case, indent=2, ensure_ascii=False, sort_keys=True)
            + "\n", encoding="utf-8")

    # 2b. Sync EVERY case file's split field to the regenerated cut —
    #     the re-cut moves seed clusters too (mechanical, visible diff).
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
        if case["qtype"] != "act":
            continue
        per_split[case["split"]] = per_split.get(case["split"], 0) + 1
        names = [a["name"] for a in case["actions"]]
        if names[0] == case["gold_action"]:
            idx0[case["split"]] = idx0.get(case["split"], 0) + 1
    print(f"dataset_sha256: {manifest['dataset_sha256']}")
    print(f"batch gold-at-index tally: {gold_idx_tally} "
          f"(tie subset: {ties})")
    for split in ("dev", "calibration", "test"):
        n = per_split.get(split, 0)
        i0 = idx0.get(split, 0)
        print(f"act {split}: {n} cases, gold-at-index-0 {i0} "
              f"(target ~{n / 3:.1f})")
    print("checks:", "PASS" if not fails else f"{len(fails)} FAILURES")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
