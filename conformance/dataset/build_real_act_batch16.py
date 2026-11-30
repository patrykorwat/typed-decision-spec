#!/usr/bin/env python3
"""#44 R2 M2 batch 16: real act scenarios, part 6 (24 cases over 10 clusters).

Design decisions (recorded BEFORE implementation; batch-13 precedent):

* CONSTRUCTED SCENARIOS, REAL CONTENT (R2-D5 M2 act track): each case is
  a realistic operational scenario with an explicit cost table on the
  contract's 0-100 scale; `source_kind` stays `by-construction` and each
  scenario family is its own `source_ref`/cluster (one-to-one, check 2).
  Ten NEW families (parking garage deck reseal, marina breakwater
  repair, courthouse boiler replacement, playground surfacing, fire
  station hose tower restoration, tennis court resurfacing, landfill
  gas flare replacement, transit farebox retrofit, greenhouse glazing
  replacement, well field pump rehabilitation) keep the cluster cap at
  <= 3 cases per family (four 3-case and six 2-case families).
* GOLD IS THE RULE, NOT A JUDGMENT (R2-D2): every case's `gold_action`
  is COMPUTED at build time through `labeler.label_act` (argmin of exact
  cost, first-declared tie-break). Per-case labeler identity is
  `rule:labeler-v1`; no authoring-judgment identity is claimed.
* NON-SATURATION (R2-D6 / R2-D1b margin rule): every case satisfies
  margin == 0 (declared tie-break subset, 5 of 24 cases) or
  0 < runner-up - best <= 20 (batch margins 3..15 exact-num points);
  the builder ASSERTS this from the dists before writing anything.
* BALANCE GUARDS (check 7): k = 3 actions on every case; gold positions
  are spread across declared indices 0/1/2 (batch tally 8/8/8) so the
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

Run:  python3 conformance/dataset/build_real_act_batch16.py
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
    # --- act-cluster-ra51: parking garage deck reseal ---------------------
    ("act-r121", "act-cluster-ra51", "parking-garage-deck-reseal",
     "The parking authority reseals the Level 2 deck. A penetrating "
     "silane treatment is a flat 29; a traffic-grade overlay coat "
     "carries a 5% delamination tail at 30; a membrane-and-wear-course "
     "system has an 11% joint-detailing tail at 30.",
     [("silane_treatment", flat(29)),
      ("traffic_grade_overlay", tail(29, 30, 5)),
      ("membrane_wear_course", tail(29, 30, 11))]),
    ("act-r122", "act-cluster-ra51", "parking-garage-deck-reseal",
     "The Level 4 deck reprices the same work: the traffic-grade "
     "overlay coat carries an 8% delamination tail at 32, the "
     "penetrating silane treatment is a flat 31, and the "
     "membrane-and-wear-course system has a 3% joint-detailing tail "
     "at 32.",
     [("traffic_grade_overlay", tail(31, 32, 8)),
      ("silane_treatment", flat(31)),
      ("membrane_wear_course", tail(31, 32, 3))]),
    ("act-r123", "act-cluster-ra51", "parking-garage-deck-reseal",
     "A phased closure revises the bid: the membrane-and-wear-course "
     "system carries a 9% joint-detailing tail at 28 over a 27 base; "
     "the traffic-grade overlay coat has a 4% delamination tail at 28; "
     "the penetrating silane treatment is a flat 27.",
     [("membrane_wear_course", tail(27, 28, 9)),
      ("traffic_grade_overlay", tail(27, 28, 4)),
      ("silane_treatment", flat(27))]),
    # --- act-cluster-ra52: marina breakwater repair -----------------------
    ("act-r124", "act-cluster-ra52", "marina-breakwater-repair",
     "The marina district repairs the outer breakwater. Armor stone "
     "replenishment carries a 12% barge-mobilization tail at 42 over a "
     "41 base; a concrete armor unit cast has a 7% curing-delivery "
     "tail at 42; a geotextile-and-stone mattress is a flat 41.",
     [("armor_stone_replenishment", tail(41, 42, 12)),
      ("concrete_armor_unit_cast", tail(41, 42, 7)),
      ("geotextile_stone_mattress", flat(41))]),
    ("act-r125", "act-cluster-ra52", "marina-breakwater-repair",
     "The inner channel section reprices: the concrete armor unit cast "
     "carries a 13% curing-delivery tail at 44 over a 43 base; the "
     "geotextile-and-stone mattress has a 5% fabric-lot tail at 44; "
     "the armor stone replenishment is a flat 43.",
     [("concrete_armor_unit_cast", tail(43, 44, 13)),
      ("geotextile_stone_mattress", tail(43, 44, 5)),
      ("armor_stone_replenishment", flat(43))]),
    # --- act-cluster-ra53: courthouse boiler replacement ------------------
    ("act-r126", "act-cluster-ra53", "courthouse-boiler-replacement",
     "Facilities replaces the courthouse boilers. A condensing-boiler "
     "swap is a flat 58; a dual-fuel retrofit prices at 50% gas-train "
     "inspection risk of 57 and 50% of 59; a high-temp hot-water "
     "conversion runs a flat 60.",
     [("condensing_boiler_swap", flat(58)),
      ("dual_fuel_retrofit", tail(57, 59, 50)),
      ("hthw_conversion", flat(60))]),
    ("act-r127", "act-cluster-ra53", "courthouse-boiler-replacement",
     "The annex plant reprices the same replacement: a high-temp "
     "hot-water conversion runs a flat 62; the condensing-boiler swap "
     "is a flat 60; the dual-fuel retrofit prices at 50% gas-train "
     "inspection risk of 59 and 50% of 61.",
     [("hthw_conversion", flat(62)),
      ("condensing_boiler_swap", flat(60)),
      ("dual_fuel_retrofit", tail(59, 61, 50))]),
    ("act-r128", "act-cluster-ra53", "courthouse-boiler-replacement",
     "An emergency procurement narrows the scope: the condensing-boiler "
     "swap is a flat 56; the dual-fuel retrofit carries a 4% "
     "inspection-scheduling tail at 57; the high-temp hot-water "
     "conversion has a 14% piping-replacement tail at 57.",
     [("condensing_boiler_swap", flat(56)),
      ("dual_fuel_retrofit", tail(56, 57, 4)),
      ("hthw_conversion", tail(56, 57, 14))]),
    # --- act-cluster-ra54: playground surfacing ---------------------------
    ("act-r129", "act-cluster-ra54", "playground-surfacing",
     "Parks resurfaces the central playground. Poured-in-place rubber "
     "carries a 10% sub-base correction tail at 17 over a 16 base; "
     "engineered wood fiber chips have a 6% moisture-settling tail at "
     "17; bonded gravel surfacing is a flat 16.",
     [("poured_in_place_rubber", tail(16, 17, 10)),
      ("engineered_wood_fiber", tail(16, 17, 6)),
      ("bonded_gravel", flat(16))]),
    ("act-r130", "act-cluster-ra54", "playground-surfacing",
     "The tot-lot reprices the same surfacing: bonded gravel "
     "surfacing is a flat 15; the poured-in-place rubber carries a 5% "
     "sub-base correction tail at 16; the engineered wood fiber chips "
     "have a 9% moisture-settling tail at 16.",
     [("bonded_gravel", flat(15)),
      ("poured_in_place_rubber", tail(15, 16, 5)),
      ("engineered_wood_fiber", tail(15, 16, 9))]),
    # --- act-cluster-ra55: fire station hose tower restoration ------------
    ("act-r131", "act-cluster-ra55", "hose-tower-restoration",
     "The fire district restores the hose-drying tower. A full masonry "
     "rebuild runs a flat 41; a repoint-and-anchor program is a flat "
     "39; a steel liner retrofit prices at 50% hidden-damage risk of "
     "38 and 50% of 40.",
     [("full_masonry_rebuild", flat(41)),
      ("repoint_anchor_program", flat(39)),
      ("steel_liner_retrofit", tail(38, 40, 50))]),
    ("act-r132", "act-cluster-ra55", "hose-tower-restoration",
     "The ladder company's tower reprices the work: the steel liner "
     "retrofit carries an 8% hidden-damage tail at 38 over a 37 base; "
     "the repoint-and-anchor program has a 3% mortar-lot tail at 38; "
     "the full masonry rebuild is a flat 37.",
     [("steel_liner_retrofit", tail(37, 38, 8)),
      ("repoint_anchor_program", tail(37, 38, 3)),
      ("full_masonry_rebuild", flat(37))]),
    # --- act-cluster-ra56: tennis court resurfacing -----------------------
    ("act-r133", "act-cluster-ra56", "tennis-court-resurfacing",
     "The recreation department resurfaces the tennis complex. An "
     "acrylic color-coat system carries a 7% rain-delay tail at 25; a "
     "cushioned acrylic system is a flat 24; a post-tension concrete "
     "recoat has a 12% crack-repair tail at 25.",
     [("acrylic_color_coat", tail(24, 25, 7)),
      ("cushioned_acrylic_system", flat(24)),
      ("post_tension_concrete_recoat", tail(24, 25, 12))]),
    ("act-r134", "act-cluster-ra56", "tennis-court-resurfacing",
     "The practice courts reprice: the cushioned acrylic system is a "
     "flat 26; the acrylic color-coat system carries a 3% rain-delay "
     "tail at 27; the post-tension concrete recoat has a 9% "
     "crack-repair tail at 27.",
     [("cushioned_acrylic_system", flat(26)),
      ("acrylic_color_coat", tail(26, 27, 3)),
      ("post_tension_concrete_recoat", tail(26, 27, 9))]),
    # --- act-cluster-ra57: landfill gas flare replacement -----------------
    ("act-r135", "act-cluster-ra57", "gas-flare-replacement",
     "The solid waste authority replaces the landfill gas flare. An "
     "enclosed ground flare swap carries a 6% stack-permit tail at 50 "
     "over a 49 base; a candlestick flare refurbishment has a 4% "
     "shroud-fabrication tail at 50; a low-profile flare replacement "
     "is a flat 49.",
     [("enclosed_ground_flare", tail(49, 50, 6)),
      ("candlestick_refurb", tail(49, 50, 4)),
      ("low_profile_flare", flat(49))]),
    ("act-r136", "act-cluster-ra57", "gas-flare-replacement",
     "The second cell reprices: the candlestick flare refurbishment "
     "carries an 11% shroud-fabrication tail at 48 over a 47 base; the "
     "low-profile flare replacement is a flat 47; the enclosed ground "
     "flare swap has a 5% stack-permit tail at 48.",
     [("candlestick_refurb", tail(47, 48, 11)),
      ("low_profile_flare", flat(47)),
      ("enclosed_ground_flare", tail(47, 48, 5))]),
    # --- act-cluster-ra58: transit farebox retrofit -----------------------
    ("act-r137", "act-cluster-ra58", "transit-farebox-retrofit",
     "The transit agency retrofits its fareboxes. A fleet-standard "
     "retrofit kit is a flat 66; a validator-upgrade module prices at "
     "50% firmware-certification risk of 65 and 50% of 67; a full "
     "door-harness replacement runs a flat 68.",
     [("fleet_standard_retrofit", flat(66)),
      ("validator_upgrade_module", tail(65, 67, 50)),
      ("door_harness_replacement", flat(68))]),
    ("act-r138", "act-cluster-ra58", "transit-farebox-retrofit",
     "The paratransit fleet reprices the retrofit: a full "
     "door-harness replacement runs a flat 70; the fleet-standard "
     "retrofit kit is a flat 68; the validator-upgrade module prices "
     "at 50% firmware-certification risk of 67 and 50% of 69.",
     [("door_harness_replacement", flat(70)),
      ("fleet_standard_retrofit", flat(68)),
      ("validator_upgrade_module", tail(67, 69, 50))]),
    ("act-r139", "act-cluster-ra58", "transit-farebox-retrofit",
     "A depot-level batch revises the bid: the validator-upgrade "
     "module carries a 9% firmware-certification tail at 65 over a 64 "
     "base; the door-harness replacement has a 3% connector-shortage "
     "tail at 65; the fleet-standard retrofit kit is a flat 64.",
     [("validator_upgrade_module", tail(64, 65, 9)),
      ("door_harness_replacement", tail(64, 65, 3)),
      ("fleet_standard_retrofit", flat(64))]),
    # --- act-cluster-ra59: greenhouse glazing replacement -----------------
    ("act-r140", "act-cluster-ra59", "greenhouse-glazing-replacement",
     "The parks conservancy reglazes the display greenhouse. A "
     "double-poly film system is a flat 22; a twin-wall polycarbonate "
     "retrofit carries a 5% gasket-recall tail at 23; a tempered glass "
     "reglaze has a 13% glazing-bar replacement tail at 23.",
     [("double_poly_film", flat(22)),
      ("twinwall_polycarbonate", tail(22, 23, 5)),
      ("tempered_glass_reglaze", tail(22, 23, 13))]),
    ("act-r141", "act-cluster-ra59", "greenhouse-glazing-replacement",
     "The propagation house reprices: the tempered glass reglaze "
     "carries a 6% glazing-bar replacement tail at 22 over a 21 base; "
     "the double-poly film system is a flat 21; the twin-wall "
     "polycarbonate retrofit has a 4% gasket-recall tail at 22.",
     [("tempered_glass_reglaze", tail(21, 22, 6)),
      ("double_poly_film", flat(21)),
      ("twinwall_polycarbonate", tail(21, 22, 4))]),
    # --- act-cluster-ra60: well field pump rehabilitation -----------------
    ("act-r142", "act-cluster-ra60", "well-pump-rehabilitation",
     "The water utility rehabilitates its well field. A bowl-and-"
     "line-shaft overhaul carries an 8% drawdown-retest tail at 46 "
     "over a 45 base; a submersible conversion is a flat 45; a "
     "well-screen redevelopment has a 15% screen-fishing tail at 46.",
     [("bowl_shaft_overhaul", tail(45, 46, 8)),
      ("submersible_conversion", flat(45)),
      ("screen_redevelopment", tail(45, 46, 15))]),
    ("act-r143", "act-cluster-ra60", "well-pump-rehabilitation",
     "The north battery reprices: the submersible conversion is a "
     "flat 48; the bowl-and-line-shaft overhaul carries a 7% "
     "drawdown-retest tail at 49; the well-screen redevelopment has a "
     "10% screen-fishing tail at 49.",
     [("submersible_conversion", flat(48)),
      ("bowl_shaft_overhaul", tail(48, 49, 7)),
      ("screen_redevelopment", tail(48, 49, 10))]),
    ("act-r144", "act-cluster-ra60", "well-pump-rehabilitation",
     "The standby well closes the program: the well-screen "
     "redevelopment carries a 12% screen-fishing tail at 47 over a 46 "
     "base; the bowl-and-line-shaft overhaul has a 3% pump-vendor tail "
     "at 47; the submersible conversion is a flat 46.",
     [("screen_redevelopment", tail(46, 47, 12)),
      ("bowl_shaft_overhaul", tail(46, 47, 3)),
      ("submersible_conversion", flat(46))]),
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
    if len(CASES) != 24:
        raise SystemExit("batch size drift")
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
    if ties != 5:
        raise SystemExit(f"tie-subset drift: {ties} tie cases (want 5)")
    if sum(gold_idx_tally.values()) != 24:
        raise SystemExit("gold tally drift")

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
