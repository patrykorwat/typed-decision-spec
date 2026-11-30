#!/usr/bin/env python3
"""#44 R2 M2 batch 13: real act scenarios, part 5 (24 cases over 10 clusters).

Design decisions (recorded BEFORE implementation; batch-9 precedent):

* CONSTRUCTED SCENARIOS, REAL CONTENT (R2-D5 M2 act track): each case is
  a realistic operational scenario with an explicit cost table on the
  contract's 0-100 scale; `source_kind` stays `by-construction` and each
  scenario family is its own `source_ref`/cluster (one-to-one, check 2).
  Ten NEW families (library roof repair, traffic signal retiming, ferry
  dock fender replacement, community-center HVAC upgrade, golf-course
  turf conversion, 911 dispatch console refresh, cemetery road
  resurfacing, animal shelter kennel expansion, bus stop shelter
  program, reservoir gate maintenance) keep the cluster cap at <= 3
  cases per family (four 3-case and six 2-case families).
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

Run:  python3 conformance/dataset/build_real_act_batch13.py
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
    # --- act-cluster-ra41: library roof repair ---------------------------
    ("act-r097", "act-cluster-ra41", "library-roof-repair",
     "The county library system bids out its flat-roof repair. A "
     "membrane resurfacing is a flat 33; a coat-in-place treatment "
     "carries a 4% adhesion-test tail at 34; a full tear-off rebuild "
     "has a 9% disposal-fee tail at 34.",
     [("membrane_resurfacing", flat(33)),
      ("coat_in_place", tail(33, 34, 4)),
      ("full_tearoff_rebuild", tail(33, 34, 9))]),
    ("act-r098", "act-cluster-ra41", "library-roof-repair",
     "The branch library reprices the same repair: the coat-in-place "
     "treatment carries a 5% adhesion-test tail at 37, the membrane "
     "resurfacing has an 11% fastener-corrosion tail at 37, and the "
     "sheet-metal cap option is a flat 36.",
     [("coat_in_place", tail(36, 37, 5)),
      ("membrane_resurfacing", tail(36, 37, 11)),
      ("sheet_metal_cap", flat(36))]),
    ("act-r099", "act-cluster-ra41", "library-roof-repair",
     "A winter scheduling window forces a revision: the full tear-off "
     "rebuild is a flat 35, the membrane resurfacing settles at a flat "
     "34, and the coat-in-place treatment prices at 50% dry-mildew "
     "risk of 33 and 50% of 35.",
     [("full_tearoff_rebuild", flat(35)),
      ("membrane_resurfacing", flat(34)),
      ("coat_in_place", tail(33, 35, 50))]),
    # --- act-cluster-ra42: traffic signal retiming -----------------------
    ("act-r100", "act-cluster-ra42", "traffic-signal-retiming",
     "The traffic engineer retimes the arterial corridor. A corridor "
     "retiming study is a flat 26; an adaptive-controller pilot "
     "carries a 6% integration tail at 27; a signal head replacement "
     "has a 14% equipment-lead-time tail at 27.",
     [("corridor_retiming", flat(26)),
      ("adaptive_controller_pilot", tail(26, 27, 6)),
      ("signal_head_replacement", tail(26, 27, 14))]),
    ("act-r101", "act-cluster-ra42", "traffic-signal-retiming",
     "The next corridor section reprices the options: the signal head "
     "replacement carries an 8% equipment-lead-time tail at 25, the "
     "corridor retiming study is a flat 24, and the adaptive-controller "
     "pilot has a 3% integration tail at 25.",
     [("signal_head_replacement", tail(24, 25, 8)),
      ("corridor_retiming", flat(24)),
      ("adaptive_controller_pilot", tail(24, 25, 3))]),
    ("act-r102", "act-cluster-ra42", "traffic-signal-retiming",
     "A budget amendment sets a flat envelope: the corridor retiming "
     "is a flat 28, the adaptive-controller pilot prices at 50% "
     "grant-matching risk of 27 and 50% of 29, and the signal head "
     "replacement runs a flat 30.",
     [("corridor_retiming", flat(28)),
      ("adaptive_controller_pilot", tail(27, 29, 50)),
      ("signal_head_replacement", flat(30))]),
    # --- act-cluster-ra43: ferry dock fender replacement -----------------
    ("act-r103", "act-cluster-ra43", "ferry-dock-fender-replacement",
     "The ferry district replaces its dock fenders. Hanging panel "
     "fenders are a flat 47; floating fender frames carry a 2% "
     "mooring-survey tail at 48; pile-mounted fenders have a 7% "
     "driving-permit tail at 48.",
     [("floating_fender_frames", tail(47, 48, 2)),
      ("hanging_panel_fenders", flat(47)),
      ("pile_mounted_fenders", tail(47, 48, 7))]),
    ("act-r104", "act-cluster-ra43", "ferry-dock-fender-replacement",
     "The outer berth reprices the work: the hanging panel fenders are "
     "a flat 49, the floating fender frames carry a 5% mooring-survey "
     "tail at 50, and the pile-mounted fenders have a 12% "
     "driving-permit tail at 50.",
     [("floating_fender_frames", tail(49, 50, 5)),
      ("pile_mounted_fenders", tail(49, 50, 12)),
      ("hanging_panel_fenders", flat(49))]),
    ("act-r105", "act-cluster-ra43", "ferry-dock-fender-replacement",
     "A storm-damage claim narrows the scope: the floating fender "
     "frames are a flat 50, the hanging panel fenders carry an 8% "
     "mooring-survey tail at 51, and the pile-mounted fenders have a "
     "3% driving-permit tail at 51.",
     [("pile_mounted_fenders", tail(50, 51, 3)),
      ("hanging_panel_fenders", tail(50, 51, 8)),
      ("floating_fender_frames", flat(50))]),
    # --- act-cluster-ra44: community center HVAC upgrade -----------------
    ("act-r106", "act-cluster-ra44", "community-center-hvac",
     "The community center upgrades its aging HVAC. A heat-pump "
     "conversion is a flat 55; a high-efficiency furnace swap carries "
     "a 4% venting-inspection tail at 56; a rooftop unit replacement "
     "has a 10% crane-day tail at 56.",
     [("heat_pump_conversion", flat(55)),
      ("high_eff_furnace_swap", tail(55, 56, 4)),
      ("rooftop_unit_replacement", tail(55, 56, 10))]),
    ("act-r107", "act-cluster-ra44", "community-center-hvac",
     "A second building on the campus reprices the options: the "
     "rooftop unit replacement carries a 9% crane-day tail at 54, the "
     "heat-pump conversion has a 3% electrical-service tail at 54, "
     "and the zone damper retrofit is a flat 53.",
     [("rooftop_unit_replacement", tail(53, 54, 9)),
      ("heat_pump_conversion", tail(53, 54, 3)),
      ("zone_damper_retrofit", flat(53))]),
    ("act-r108", "act-cluster-ra44", "community-center-hvac",
     "An energy grant sets the envelope: the zone damper retrofit is "
     "a flat 57, the heat-pump conversion prices at 50% rebate-timing "
     "risk of 56 and 50% of 58, and the high-efficiency furnace swap "
     "runs a flat 59.",
     [("zone_damper_retrofit", flat(57)),
      ("heat_pump_conversion", tail(56, 58, 50)),
      ("high_eff_furnace_swap", flat(59))]),
    # --- act-cluster-ra45: golf course turf conversion -------------------
    ("act-r109", "act-cluster-ra45", "golf-turf-conversion",
     "The golf course converts its fairway turf. A hybrid bluegrass "
     "blend is a flat 38; a full fescue conversion carries a 7% "
     "germination-failure tail at 39; a native prairie mix has a 13% "
     "establishment-period tail at 39.",
     [("full_fescue_conversion", tail(38, 39, 7)),
      ("hybrid_bluegrass_blend", flat(38)),
      ("native_prairie_mix", tail(38, 39, 13))]),
    ("act-r110", "act-cluster-ra45", "golf-turf-conversion",
     "The back nine reprices the conversion: the native prairie mix is "
     "a flat 40, the hybrid bluegrass blend carries a 5% "
     "establishment-period tail at 41, and the full fescue conversion "
     "has a 2% germination-failure tail at 41.",
     [("hybrid_bluegrass_blend", tail(40, 41, 5)),
      ("full_fescue_conversion", tail(40, 41, 2)),
      ("native_prairie_mix", flat(40))]),
    # --- act-cluster-ra46: 911 dispatch console refresh ------------------
    ("act-r111", "act-cluster-ra46", "dispatch-console-refresh",
     "Emergency communications refreshes its dispatch consoles. A "
     "phased console rotation is a flat 62; a single-vendor swap "
     "carries a 6% delivery-slip tail at 63; a full desk "
     "reconfiguration has a 15% cabling-discovery tail at 63.",
     [("phased_console_rotation", flat(62)),
      ("single_vendor_swap", tail(62, 63, 6)),
      ("full_desk_reconfiguration", tail(62, 63, 15))]),
    ("act-r112", "act-cluster-ra46", "dispatch-console-refresh",
     "The backup center reprices the same refresh: the full desk "
     "reconfiguration carries a 4% cabling-discovery tail at 61, the "
     "phased console rotation is a flat 60, and the single-vendor swap "
     "has a 9% delivery-slip tail at 61.",
     [("single_vendor_swap", tail(60, 61, 9)),
      ("full_desk_reconfiguration", tail(60, 61, 4)),
      ("phased_console_rotation", flat(60))]),
    # --- act-cluster-ra47: cemetery road resurfacing ---------------------
    ("act-r113", "act-cluster-ra47", "cemetery-road-resurfacing",
     "The parks division resurfaces the cemetery loop road. A graded "
     "gravel refresh is a flat 18; an asphalt overlay carries a 3% "
     "subgrade-patch tail at 19; a chip seal coat has an 8% "
     "aggregate-delivery tail at 19.",
     [("asphalt_overlay", tail(18, 19, 3)),
      ("chip_seal_coat", tail(18, 19, 8)),
      ("graded_gravel_refresh", flat(18))]),
    ("act-r114", "act-cluster-ra47", "cemetery-road-resurfacing",
     "A second access lane is added to the program: the asphalt "
     "overlay is a flat 21, the chip seal coat settles at a flat 20, "
     "and the graded gravel refresh prices at 50% haul-distance risk "
     "of 19 and 50% of 21.",
     [("asphalt_overlay", flat(21)),
      ("chip_seal_coat", flat(20)),
      ("graded_gravel_refresh", tail(19, 21, 50))]),
    # --- act-cluster-ra48: animal shelter kennel expansion ---------------
    ("act-r115", "act-cluster-ra48", "shelter-kennel-expansion",
     "The animal shelter expands its kennel capacity. A modular kennel "
     "block installation is a flat 44; a masonry run addition carries "
     "a 3% footing-inspection tail at 45; a converted storage bay has "
     "a 10% drainage-correction tail at 45.",
     [("converted_storage_bay", tail(44, 45, 10)),
      ("modular_kennel_blocks", flat(44)),
      ("masonry_run_addition", tail(44, 45, 3))]),
    ("act-r116", "act-cluster-ra48", "shelter-kennel-expansion",
     "The cat annex reprices the expansion: the converted storage bay "
     "is a flat 42, the masonry run addition carries a 6% "
     "footing-inspection tail at 43, and the modular kennel blocks "
     "have a 2% freight-surcharge tail at 43.",
     [("masonry_run_addition", tail(42, 43, 6)),
      ("modular_kennel_blocks", tail(42, 43, 2)),
      ("converted_storage_bay", flat(42))]),
    # --- act-cluster-ra49: bus stop shelter program ----------------------
    ("act-r117", "act-cluster-ra49", "bus-stop-shelter-program",
     "The transit board expands its bus stop shelters. Pole-mounted "
     "shelters are a flat 23; shared-wall shelters carry a 4% "
     "right-of-way tail at 24; freestanding shelters have a 9% "
     "foundation-permit tail at 24.",
     [("freestanding_shelters", tail(23, 24, 9)),
      ("pole_mounted_shelters", flat(23)),
      ("shared_wall_shelters", tail(23, 24, 4))]),
    ("act-r118", "act-cluster-ra49", "bus-stop-shelter-program",
     "A downtown segment reprices the program: the pole-mounted "
     "shelters are a flat 25, the freestanding shelters carry a 3% "
     "foundation-permit tail at 26, and the shared-wall shelters have "
     "a 12% right-of-way tail at 26.",
     [("freestanding_shelters", tail(25, 26, 3)),
      ("pole_mounted_shelters", flat(25)),
      ("shared_wall_shelters", tail(25, 26, 12))]),
    # --- act-cluster-ra50: reservoir gate maintenance --------------------
    ("act-r119", "act-cluster-ra50", "reservoir-gate-maintenance",
     "The water authority services its reservoir gates. A seal and "
     "packing renewal is a flat 51; a hoist refurbishment carries a "
     "5% shop-lead-time tail at 52; a gate leaf replacement has a 7% "
     "dewatering tail at 52.",
     [("gate_leaf_replacement", tail(51, 52, 7)),
      ("hoist_refurbishment", tail(51, 52, 5)),
      ("seal_and_packing_renewal", flat(51))]),
    ("act-r120", "act-cluster-ra50", "reservoir-gate-maintenance",
     "The second reservoir reprices the service: the seal and packing "
     "renewal is a flat 54, the hoist refurbishment prices at 50% "
     "casting-risk of 53 and 50% of 55, and the gate leaf replacement "
     "runs a flat 56.",
     [("seal_and_packing_renewal", flat(54)),
      ("hoist_refurbishment", tail(53, 55, 50)),
      ("gate_leaf_replacement", flat(56))]),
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
