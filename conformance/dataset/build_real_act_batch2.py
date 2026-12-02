#!/usr/bin/env python3
"""#44 R2 M2 batch 2: real act scenarios (24 cases over 10 scenario clusters).

Design decisions (recorded BEFORE implementation):

* CONSTRUCTED SCENARIOS, REAL CONTENT (R2-D5 M2 act track): unlike noul,
  act cases do not quote an external source — each case is a realistic
  operational scenario with an explicit cost table on the contract's
  0-100 scale. `source_kind` stays `by-construction` and each scenario
  family is its own `source_ref`/cluster (many-to-one, check 2).
* GOLD IS THE RULE, NOT A JUDGMENT (R2-D2): every case's `gold_action`
  is COMPUTED at build time through `labeler.label_act` (argmin of exact
  cost, first-declared tie-break) — the same independent rule the suite
  re-runs in check 4. Per-case labeler identity is `rule:labeler-v1`
  (machinery-seed precedent); no authoring-judgment identity is claimed.
* NON-SATURATION (R2-D6 / R2-D1b margin rule): every case satisfies
  margin == 0 (declared tie-break subset, 6 of 24 cases) or
  0 < runner-up - best <= 20; the builder ASSERTS this from the dists
  before writing anything (no hand-trusted margins).
* BALANCE GUARDS (check 7): k = 3 actions on every case; gold positions
  are spread across declared indices (9/8/7 over 0/1/2 across the
  batch) so the per-split gold-at-index-0 frequency stays near 1/3
  after the seeded re-cut.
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

Run:  python3 conformance/dataset/build_real_act_batch2.py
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
    # --- act-cluster-ra01: warehouse forklift maintenance ----------------
    ("act-r001", "act-cluster-ra01", "forklift-maintenance",
     "The depot must pick one maintenance strategy for a 2016 reach "
     "truck. Engineering estimates put both a planned overhaul and "
     "running to failure at a flat 45 points of expected cost, with a "
     "contract service plan at 52.",
     [("planned_overhaul", flat(45)),
      ("run_to_failure", flat(45)),
      ("contract_service", flat(52))]),
    ("act-r002", "act-cluster-ra01", "forklift-maintenance",
     "Same reach truck after the warranty lapse: running to failure "
     "now carries a small tail (3% of scenarios at 46), the contract "
     "plan spreads to 49 in 40% of scenarios, and a planned overhaul "
     "stays flat at 45.",
     [("run_to_failure", tail(45, 46, 3)),
      ("contract_service", tail(45, 49, 40)),
      ("planned_overhaul", flat(45))]),
    ("act-r003", "act-cluster-ra01", "forklift-maintenance",
     "Fleet data from the last quarter: the overhaul carries a 20% "
     "parts-inflation tail at 48, running to failure a 10% tail at 47, "
     "and the contract plan a 6% tail at 46 — the tails sit within a "
     "few points of each other.",
     [("planned_overhaul", tail(45, 48, 20)),
      ("run_to_failure", tail(45, 47, 10)),
      ("contract_service", tail(45, 46, 6))]),
    # --- act-cluster-ra02: cold-chain routing ----------------------------
    ("act-r004", "act-cluster-ra02", "coldchain-route",
     "A distributor must route 12 tonnes of chilled produce. Rail "
     "intermodal normally runs 30 points, with a 4% risk of a "
     "handling surcharge lifting the run to 31; the direct reefer "
     "run is a flat 30; sea freight runs 33 points in a fifth of "
     "scenarios.",
     [("rail_intermodal", tail(30, 31, 4)),
      ("direct_reefer", flat(30)),
      ("sea_freight", tail(30, 33, 20))]),
    ("act-r005", "act-cluster-ra02", "coldchain-route",
     "A smaller 4-tonne lot: the direct reefer run reprices to a flat "
     "38 (fixed handling dominates), while rail intermodal and sea "
     "freight both settle at a flat 34.",
     [("direct_reefer", flat(38)),
      ("rail_intermodal", flat(34)),
      ("sea_freight", flat(34))]),
    ("act-r006", "act-cluster-ra02", "coldchain-route",
     "Cross-checking quotes: the direct reefer run splits 70/30 "
     "between 30 and 32 points, rail sits at 30 with a 15% chance of "
     "31, and sea comes in at 30 with only a 3% tail at 31.",
     [("direct_reefer", tail(30, 32, 30)),
      ("rail_intermodal", tail(30, 31, 15)),
      ("sea_freight", tail(30, 31, 3))]),
    # --- act-cluster-ra03: datacenter cooling ----------------------------
    ("act-r007", "act-cluster-ra03", "server-cooling",
     "The site must pick one cooling intervention before summer. The "
     "adiabatic upgrade is a flat 55; the chiller refit carries a 2% "
     "tail at 56; raising the setpoint plus staged fans runs 57 in a "
     "tenth of scenarios.",
     [("adiabatic_upgrade", flat(55)),
      ("chiller_refit", tail(55, 56, 2)),
      ("raise_setpoint", tail(55, 57, 10))]),
    ("act-r008", "act-cluster-ra03", "server-cooling",
     "Procurement refreshes the quotes: the adiabatic upgrade now "
     "carries an 8% tail at 56, the chiller refit is flat at 55, and "
     "the setpoint change runs 57 in 15% of summers.",
     [("adiabatic_upgrade", tail(55, 56, 8)),
      ("chiller_refit", flat(55)),
      ("raise_setpoint", tail(55, 57, 15))]),
    # --- act-cluster-ra04: clinic weekend staffing -----------------------
    ("act-r009", "act-cluster-ra04", "clinic-staffing",
     "The clinic must cover a weekend shift with one plan. The staffed "
     "agency pool is a flat 40; the overtime rota has a 5% chance of "
     "costing 41; a locum tenens booking runs 42 in a quarter of "
     "weekends.",
     [("agency_pool", flat(40)),
      ("overtime_rota", tail(40, 41, 5)),
      ("locum_tenens", tail(40, 42, 25))]),
    ("act-r010", "act-cluster-ra04", "clinic-staffing",
     "A holiday-weekend premium reprices the agency pool to a flat 43; "
     "the overtime rota and the locum booking both land at a flat 41.",
     [("agency_pool", flat(43)),
      ("overtime_rota", flat(41)),
      ("locum_tenens", flat(41))]),
    ("act-r011", "act-cluster-ra04", "clinic-staffing",
     "The final roster: the agency pool carries a 12% tail at 42, the "
     "overtime rota a 7% tail at 41, and the locum booking a 1% tail "
     "at 41.",
     [("agency_pool", tail(40, 42, 12)),
      ("overtime_rota", tail(40, 41, 7)),
      ("locum_tenens", tail(40, 41, 1))]),
    # --- act-cluster-ra05: bridge inspection cadence ---------------------
    ("act-r012", "act-cluster-ra05", "bridge-inspection",
     "The county must set an inspection cadence for a river bridge. "
     "The annual cycle runs 50 with a 10% chance of 51 (traffic "
     "control); the biennial cycle is a flat 50; the triennial cycle "
     "runs 52 in 15% of years (emergency mobilisation).",
     [("annual_cycle", tail(50, 51, 10)),
      ("biennial_cycle", flat(50)),
      ("triennial_cycle", tail(50, 52, 15))]),
    ("act-r013", "act-cluster-ra05", "bridge-inspection",
     "Revised mobilisation rates: the annual cycle carries a 16% tail "
     "at 52, the biennial cycle a 5% tail at 51, and the triennial "
     "cycle is flat at 50.",
     [("annual_cycle", tail(50, 52, 16)),
      ("biennial_cycle", tail(50, 51, 5)),
      ("triennial_cycle", flat(50))]),
    # --- act-cluster-ra06: seed storage ----------------------------------
    ("act-r014", "act-cluster-ra06", "seed-storage",
     "A seed cooperative must store a foundation lot through one "
     "season. A cold room and a controlled-atmosphere chamber both "
     "price at a flat 25; a hermetic seal kit prices at 29.",
     [("cold_room", flat(25)),
      ("controlled_atmosphere", flat(25)),
      ("hermetic_seal", flat(29))]),
    ("act-r015", "act-cluster-ra06", "seed-storage",
     "Quote refresh: the cold room runs 28 in a fifth of seasons "
     "(power spikes), the controlled-atmosphere chamber runs 27 in a "
     "tenth, and the hermetic seal has a 3% tail at 26.",
     [("cold_room", tail(25, 28, 20)),
      ("controlled_atmosphere", tail(25, 27, 10)),
      ("hermetic_seal", tail(25, 26, 3))]),
    # --- act-cluster-ra07: fleet tire policy -----------------------------
    ("act-r016", "act-cluster-ra07", "fleet-tires",
     "A haulage firm sets a tire policy for its long-haul fleet. "
     "Replacing on wear carries a 6% roadside-service tail at 36; "
     "retreading only runs 38 in a fifth of cases; replacing early at "
     "a set tread depth is a flat 35.",
     [("replace_on_wear", tail(35, 36, 6)),
      ("retread_only", tail(35, 38, 20)),
      ("replace_early", flat(35))]),
    ("act-r017", "act-cluster-ra07", "fleet-tires",
     "Roadside data update: early replacement carries a 10% "
     "disposal-surcharge tail at 36; replacement on wear is flat at "
     "35; retreading has a 15% tail at 37.",
     [("replace_early", tail(35, 36, 10)),
      ("replace_on_wear", flat(35)),
      ("retread_only", tail(35, 37, 15))]),
    ("act-r018", "act-cluster-ra07", "fleet-tires",
     "A winter-tender repricing: early replacement is flat at 37, "
     "while replacement on wear and retreading both settle at a flat "
     "36.",
     [("replace_early", flat(37)),
      ("replace_on_wear", flat(36)),
      ("retread_only", flat(36))]),
    # --- act-cluster-ra08: boiler retrofit -------------------------------
    ("act-r019", "act-cluster-ra08", "boiler-retrofit",
     "A housing cooperative must retrofit heating in one building. The "
     "heat-pump retrofit is a flat 60; the condenser swap carries a 3% "
     "tail at 61; a controls-only package runs 63 in 15% of winters.",
     [("heat_pump_retrofit", flat(60)),
      ("condenser_swap", tail(60, 61, 3)),
      ("controls_only", tail(60, 63, 15))]),
    ("act-r020", "act-cluster-ra08", "boiler-retrofit",
     "The final tender: the heat-pump retrofit carries a 12% grid-fee "
     "tail at 62, the condenser swap a 6% tail at 61, and the controls "
     "package is flat at 60.",
     [("heat_pump_retrofit", tail(60, 62, 12)),
      ("condenser_swap", tail(60, 61, 6)),
      ("controls_only", flat(60))]),
    # --- act-cluster-ra09: backup power ----------------------------------
    ("act-r021", "act-cluster-ra09", "backup-power",
     "A hospital must pick one bridging strategy for its server room. "
     "The diesel genset runs 65 with a 10% fuel-escalation tail at 66; "
     "the battery bridge has a 4% tail at 66; the dual-feed UPS is a "
     "flat 65.",
     [("diesel_genset", tail(65, 66, 10)),
      ("battery_bridge", tail(65, 66, 4)),
      ("dual_feed_ups", flat(65))]),
    ("act-r022", "act-cluster-ra09", "backup-power",
     "Capacity replanning: the genset runs 67 in 15% of outage "
     "scenarios, the battery bridge is flat at 65, and the dual-feed "
     "UPS has a 7% tail at 66.",
     [("diesel_genset", tail(65, 67, 15)),
      ("battery_bridge", flat(65)),
      ("dual_feed_ups", tail(65, 66, 7))]),
    # --- act-cluster-ra10: port dredging ---------------------------------
    ("act-r023", "act-cluster-ra10", "port-dredging",
     "A port authority must schedule channel dredging. The routine "
     "campaign is a flat 70; deferring it one quarter carries a 5% "
     "shoaling tail at 71; waiting for an emergency mobilisation runs "
     "74 in a quarter of seasons.",
     [("routine_campaign", flat(70)),
      ("deferred_campaign", tail(70, 71, 5)),
      ("emergency_dredge", tail(70, 74, 25))]),
    ("act-r024", "act-cluster-ra10", "port-dredging",
     "Budget-cycle quotes: the routine campaign and a deferred "
     "campaign both settle at a flat 72, while the emergency option is "
     "flat at 76.",
     [("routine_campaign", flat(72)),
      ("deferred_campaign", flat(72)),
      ("emergency_dredge", flat(76))]),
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
    if ties != 6:
        raise SystemExit(f"tie-subset drift: {ties} tie cases (want 6)")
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
