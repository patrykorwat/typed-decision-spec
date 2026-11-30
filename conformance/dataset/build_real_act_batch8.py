#!/usr/bin/env python3
"""#44 R2 M2 batch 8: real act scenarios, part 3 (24 cases over 10 clusters).

Design decisions (recorded BEFORE implementation; batch-5 precedent):

* CONSTRUCTED SCENARIOS, REAL CONTENT (R2-D5 M2 act track): each case is
  a realistic operational scenario with an explicit cost table on the
  contract's 0-100 scale; `source_kind` stays `by-construction` and each
  scenario family is its own `source_ref`/cluster (many-to-one, check 2).
  Ten NEW families (bridge joint inspection, data-center UPS
  maintenance, school bus fleet electrification, port dredge disposal,
  snow-route salting, clinic vaccine ordering, rooftop solar O&M, water
  tower recoat, municipal EV charger rollout, forest-thinning contract)
  keep the cluster cap at <= 3 cases per family.
* GOLD IS THE RULE, NOT A JUDGMENT (R2-D2): every case's `gold_action`
  is COMPUTED at build time through `labeler.label_act` (argmin of exact
  cost, first-declared tie-break). Per-case labeler identity is
  `rule:labeler-v1`; no authoring-judgment identity is claimed.
* NON-SATURATION (R2-D6 / R2-D1b margin rule): every case satisfies
  margin == 0 (declared tie-break subset, 5 of 24 cases) or
  0 < runner-up - best <= 20 (batch margins 0.02..0.90 points); the
  builder ASSERTS this from the dists before writing anything.
* BALANCE GUARDS (check 7): k = 3 actions on every case; gold positions
  are spread across declared indices 0/1/2 (batch tally 9/10/5) so the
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

Run:  python3 conformance/dataset/build_real_act_batch8.py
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
    # --- act-cluster-ra21: bridge joint inspection -----------------------
    ("act-r049", "act-cluster-ra21", "bridge-joint-inspection",
     "The county must set the inspection program for a steel girder "
     "bridge. Visual inspection carries a 6% traffic-control tail at 53; "
     "drone survey is a flat 52; intrusive testing has a 10% lane-closure "
     "tail at 54.",
     [("visual_inspection", tail(52, 53, 6)),
      ("drone_survey", flat(52)),
      ("intrusive_testing", tail(52, 54, 10))]),
    ("act-r050", "act-cluster-ra21", "bridge-joint-inspection",
     "The follow-up work order prices the repairs: deck patching and "
     "joint resealing both settle at a flat 55, while bearing "
     "replacement runs 58 with extra mobilisation.",
     [("joint_resealing", flat(55)),
      ("deck_patch", flat(55)),
      ("bearing_replacement", flat(58))]),
    ("act-r051", "act-cluster-ra21", "bridge-joint-inspection",
     "A winter-season revision: intrusive testing carries a 4% "
     "traffic-control tail at 51, visual inspection has a 9% tail at 51, "
     "and drone survey stays a flat 50.",
     [("intrusive_testing", tail(50, 51, 4)),
      ("visual_inspection", tail(50, 51, 9)),
      ("drone_survey", flat(50))]),
    # --- act-cluster-ra22: data-center UPS maintenance -------------------
    ("act-r052", "act-cluster-ra22", "dc-ups-maintenance",
     "The facility manager sets UPS maintenance for the critical row. "
     "Capacitor overhaul carries a 3% emergency-part tail at 64; "
     "battery replacement is a flat 63; a full system retrofit has an "
     "8% integration tail at 65.",
     [("capacitor_overhaul", tail(63, 64, 3)),
      ("battery_replacement", flat(63)),
      ("full_system_retrofit", tail(63, 65, 8))]),
    ("act-r053", "act-cluster-ra22", "dc-ups-maintenance",
     "The next budget cycle reprices the options: capacitor overhaul "
     "and battery replacement both settle at a flat 66, while the full "
     "system retrofit runs 69.",
     [("capacitor_overhaul", flat(66)),
      ("battery_replacement", flat(66)),
      ("full_system_retrofit", flat(69))]),
    # --- act-cluster-ra23: school bus electrification --------------------
    ("act-r054", "act-cluster-ra23", "bus-fleet-electrification",
     "The district must phase its diesel fleet out. Depot charging "
     "build-out carries a 5% grid-upgrade tail at 72; a phased purchase "
     "is a flat 71; an immediate fleet swap has an 11% route-gap tail "
     "at 73.",
     [("depot_charging", tail(71, 72, 5)),
      ("phased_purchase", flat(71)),
      ("immediate_fleet_swap", tail(71, 73, 11))]),
    ("act-r055", "act-cluster-ra23", "bus-fleet-electrification",
     "A revised grant window: the phased purchase is a flat 74, depot "
     "charging carries a 2% interconnection tail at 75, and the "
     "immediate fleet swap has a 7% route-gap tail at 75.",
     [("phased_purchase", flat(74)),
      ("depot_charging", tail(74, 75, 2)),
      ("immediate_fleet_swap", tail(74, 75, 7))]),
    ("act-r056", "act-cluster-ra23", "bus-fleet-electrification",
     "The third procurement round: the immediate fleet swap carries a "
     "3% resale-loss tail at 76, depot charging has an 8% utility-queue "
     "tail at 76, and the phased purchase stays a flat 75.",
     [("immediate_fleet_swap", tail(75, 76, 3)),
      ("depot_charging", tail(75, 76, 8)),
      ("phased_purchase", flat(75))]),
    # --- act-cluster-ra24: port dredge disposal --------------------------
    ("act-r057", "act-cluster-ra24", "dredge-disposal",
     "The port authority must place this season's dredge volume. "
     "Offshore dumping is a flat 43 per 1,000 m3; beach nourishment "
     "carries a 6% screening tail at 44; confined aquatic disposal has "
     "a 10% containment tail at 45.",
     [("offshore_dumping", flat(43)),
      ("beach_nourishment", tail(43, 44, 6)),
      ("confined_aquatic_disposal", tail(43, 45, 10))]),
    ("act-r058", "act-cluster-ra24", "dredge-disposal",
     "A contaminated-sediment survey reprices the options: beach "
     "nourishment carries a 4% screening tail at 45, offshore dumping "
     "has a 9% permit tail at 45, and confined aquatic disposal stays "
     "a flat 44.",
     [("beach_nourishment", tail(44, 45, 4)),
      ("offshore_dumping", tail(44, 45, 9)),
      ("confined_aquatic_disposal", flat(44))]),
    # --- act-cluster-ra25: snow-route salting ----------------------------
    ("act-r059", "act-cluster-ra25", "snow-route-salting",
     "The borough sets its salting policy for the priority network. A "
     "full salt route carries a 7% refreeze callback tail at 29; a "
     "pre-wet application is a flat 28; a brine-only program has a 12% "
     "restriping tail at 30.",
     [("full_salt_route", tail(28, 29, 7)),
      ("pre_wet_application", flat(28)),
      ("brine_only", tail(28, 30, 12))]),
    ("act-r060", "act-cluster-ra25", "snow-route-salting",
     "The contractor's second-year quote: pre-wet application and the "
     "brine-only program both settle at a flat 30, while the full salt "
     "route runs 33 with equipment surcharges.",
     [("pre_wet_application", flat(30)),
      ("brine_only", flat(30)),
      ("full_salt_route", flat(33))]),
    # --- act-cluster-ra26: clinic vaccine ordering -----------------------
    ("act-r061", "act-cluster-ra26", "clinic-vaccine-ordering",
     "The clinic must order its seasonal vaccine stock. A single bulk "
     "order carries a 5% cold-chain tail at 25; a two-wave order is a "
     "flat 24; quarterly top-ups have a 10% expediting tail at 26.",
     [("single_bulk_order", tail(24, 25, 5)),
      ("two_wave_order", flat(24)),
      ("quarterly_top_up", tail(24, 26, 10))]),
    ("act-r062", "act-cluster-ra26", "clinic-vaccine-ordering",
     "A higher-demand season: the two-wave order is a flat 27, the "
     "single bulk order carries a 3% storage-rental tail at 28, and "
     "quarterly top-ups have an 8% expediting tail at 28.",
     [("two_wave_order", flat(27)),
      ("single_bulk_order", tail(27, 28, 3)),
      ("quarterly_top_up", tail(27, 28, 8))]),
    ("act-r063", "act-cluster-ra26", "clinic-vaccine-ordering",
     "The regional wholesaler's offer: the single bulk order carries a "
     "2% cold-chain tail at 29, quarterly top-ups have a 6% expediting "
     "tail at 29, and the two-wave order stays a flat 28.",
     [("single_bulk_order", tail(28, 29, 2)),
      ("quarterly_top_up", tail(28, 29, 6)),
      ("two_wave_order", flat(28))]),
    # --- act-cluster-ra27: rooftop solar O&M -----------------------------
    ("act-r064", "act-cluster-ra27", "rooftop-solar-om",
     "The asset owner sets O&M for a 2 MW rooftop array. A cleaning "
     "contract carries a 4% access-equipment tail at 19; reactive "
     "cleaning is a flat 18; an inverter inspection add-on has a 9% "
     "crane-mobilisation tail at 20.",
     [("cleaning_contract", tail(18, 19, 4)),
      ("reactive_cleaning", flat(18)),
      ("inverter_inspection_addon", tail(18, 20, 9))]),
    ("act-r065", "act-cluster-ra27", "rooftop-solar-om",
     "The second year's quote: reactive cleaning and the cleaning "
     "contract both settle at a flat 20, while the inverter inspection "
     "add-on runs 23.",
     [("reactive_cleaning", flat(20)),
      ("cleaning_contract", flat(20)),
      ("inverter_inspection_addon", flat(23))]),
    # --- act-cluster-ra28: water tower recoat ----------------------------
    ("act-r066", "act-cluster-ra28", "water-tower-recoat",
     "The utility must maintain a 1968 steel water tower. An interior "
     "recoat carries a 6% containment tenting tail at 59; an exterior "
     "spot repair is a flat 58; a full replacement has a 13% foundation "
     "tail at 60.",
     [("interior_recoat", tail(58, 59, 6)),
      ("exterior_spot_repair", flat(58)),
      ("full_replacement", tail(58, 60, 13))]),
    ("act-r067", "act-cluster-ra28", "water-tower-recoat",
     "A coating-inspection revision: the exterior spot repair carries "
     "a 3% scaffold tail at 60, the interior recoat has a 7% tenting "
     "tail at 60, and full replacement stays a flat 59.",
     [("exterior_spot_repair", tail(59, 60, 3)),
      ("interior_recoat", tail(59, 60, 7)),
      ("full_replacement", flat(59))]),
    # --- act-cluster-ra29: municipal EV charger rollout ------------------
    ("act-r068", "act-cluster-ra29", "ev-charger-rollout",
     "The city must place 60 public chargers. Curbside Level-2 siting "
     "carries a 5% trenching tail at 38; a park-and-ride hub build is "
     "a flat 37; a DC fast corridor has a 10% feeder-upgrade tail at "
     "39.",
     [("curbside_level2", tail(37, 38, 5)),
      ("park_ride_hub", flat(37)),
      ("dc_fast_corridor", tail(37, 39, 10))]),
    ("act-r069", "act-cluster-ra29", "ev-charger-rollout",
     "A second allocation round: the park-and-ride hub build is a flat "
     "40, curbside Level-2 siting carries a 2% trenching tail at 41, "
     "and the DC fast corridor has a 7% feeder-upgrade tail at 41.",
     [("park_ride_hub", flat(40)),
      ("curbside_level2", tail(40, 41, 2)),
      ("dc_fast_corridor", tail(40, 41, 7))]),
    ("act-r070", "act-cluster-ra29", "ev-charger-rollout",
     "The utility tariff changes the picture: the DC fast corridor is "
     "a flat 45, the park-and-ride hub build stays a flat 43, and "
     "curbside Level-2 siting carries a 2% trenching tail at 44.",
     [("dc_fast_corridor", flat(45)),
      ("park_ride_hub", flat(43)),
      ("curbside_level2", tail(43, 44, 2))]),
    # --- act-cluster-ra30: forest-thinning contract ----------------------
    ("act-r071", "act-cluster-ra30", "forest-thinning",
     "The district must thin a 120 ha stand. Hand-crew thinning "
     "carries a 6% accommodation tail at 50; mechanical mastication is "
     "a flat 49; a prescribed burn has an 11% smoke-management tail at "
     "51.",
     [("hand_crew_thinning", tail(49, 50, 6)),
      ("mechanical_mastication", flat(49)),
      ("prescribed_burn", tail(49, 51, 11))]),
    ("act-r072", "act-cluster-ra30", "forest-thinning",
     "The next season's bid: mechanical mastication and hand-crew "
     "thinning both settle at a flat 52, while the prescribed burn "
     "runs 55 with permit overhead.",
     [("mechanical_mastication", flat(52)),
      ("hand_crew_thinning", flat(52)),
      ("prescribed_burn", flat(55))]),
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
