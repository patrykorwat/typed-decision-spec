#!/usr/bin/env python3
"""#44 R2 M2 batch 9: real act scenarios, part 4 (24 cases over 10 clusters).

Design decisions (recorded BEFORE implementation; batch-8 precedent):

* CONSTRUCTED SCENARIOS, REAL CONTENT (R2-D5 M2 act track): each case is
  a realistic operational scenario with an explicit cost table on the
  contract's 0-100 scale; `source_kind` stays `by-construction` and each
  scenario family is its own `source_ref`/cluster (many-to-one, check 2).
  Ten NEW families (flood-barrier deployment, ambulance fleet
  maintenance, landfill gas capture, streetlight LED conversion,
  swimming-pool winterization, archive digitization, harbor pilot
  scheduling, park irrigation control, fare-gate retrofit, fuel-break
  grazing) keep the cluster cap at <= 3 cases per family.
* GOLD IS THE RULE, NOT A JUDGMENT (R2-D2): every case's `gold_action`
  is COMPUTED at build time through `labeler.label_act` (argmin of exact
  cost, first-declared tie-break). Per-case labeler identity is
  `rule:labeler-v1`; no authoring-judgment identity is claimed.
* NON-SATURATION (R2-D6 / R2-D1b margin rule): every case satisfies
  margin == 0 (declared tie-break subset, 5 of 24 cases) or
  0 < runner-up - best <= 20 (batch margins 2..6 exact-num points);
  the builder ASSERTS this from the dists before writing anything.
* BALANCE GUARDS (check 7): k = 3 actions on every case; gold positions
  are spread across declared indices 0/1/2 (batch tally 8/10/6) so the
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

Run:  python3 conformance/dataset/build_real_act_batch9.py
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
    # --- act-cluster-ra31: flood-barrier deployment ----------------------
    ("act-r073", "act-cluster-ra31", "flood-barrier-deployment",
     "The drainage district stages its spring flood response. A fixed "
     "wall is a flat 46; a demountable barrier carries a 5% staging-labor "
     "tail at 47; an elevated berm has a 9% easement tail at 48.",
     [("demountable_barrier", tail(46, 47, 5)),
      ("fixed_wall", flat(46)),
      ("elevated_berm", tail(46, 48, 9))]),
    ("act-r074", "act-cluster-ra31", "flood-barrier-deployment",
     "A second deployment site reprices the options: the fixed wall and "
     "the demountable barrier both settle at a flat 49, while the "
     "elevated berm runs 53 with haulage overhead.",
     [("fixed_wall", flat(49)),
      ("demountable_barrier", flat(49)),
      ("elevated_berm", flat(53))]),
    ("act-r075", "act-cluster-ra31", "flood-barrier-deployment",
     "A short-notice revision: the fixed wall is a flat 44, the "
     "sandbag line carries a 3% volunteer-scheduling tail at 45, and the "
     "demountable barrier has a 7% staging-labor tail at 45.",
     [("sandbag_line", tail(44, 45, 3)),
      ("demountable_barrier", tail(44, 45, 7)),
      ("fixed_wall", flat(44))]),
    # --- act-cluster-ra32: ambulance fleet maintenance -------------------
    ("act-r076", "act-cluster-ra32", "ambulance-fleet-maintenance",
     "The ambulance service sets its mid-life maintenance program. A "
     "preventive module swap is a flat 61; an engine overhaul carries a "
     "4% parts-delay tail at 62; a chassis refit has a 10% "
     "out-of-service tail at 63.",
     [("engine_overhaul", tail(61, 62, 4)),
      ("preventive_module_swap", flat(61)),
      ("chassis_refit", tail(61, 63, 10))]),
    ("act-r077", "act-cluster-ra32", "ambulance-fleet-maintenance",
     "The following season's contract: the preventive module swap is a "
     "flat 64, the engine overhaul carries a 2% parts-delay tail at 65, "
     "and the chassis refit has an 8% out-of-service tail at 66.",
     [("preventive_module_swap", flat(64)),
      ("engine_overhaul", tail(64, 65, 2)),
      ("chassis_refit", tail(64, 66, 8))]),
    ("act-r078", "act-cluster-ra32", "ambulance-fleet-maintenance",
     "A budget cap reprices the fleet plan: the preventive module swap "
     "and the engine overhaul both settle at a flat 65, while the "
     "chassis refit runs 67 with lifting-gear certification.",
     [("chassis_refit", flat(67)),
      ("preventive_module_swap", flat(65)),
      ("engine_overhaul", flat(65))]),
    # --- act-cluster-ra33: landfill gas capture --------------------------
    ("act-r079", "act-cluster-ra33", "landfill-gas-capture",
     "The waste authority sets its gas-control program. A flare-only "
     "setup is a flat 30; a candle-flare upgrade carries a 2% stack-test "
     "tail at 32; a gas-field expansion has a 4% collector-well tail at "
     "31.",
     [("gas_field_expansion", tail(30, 31, 4)),
      ("candle_flare_upgrade", tail(30, 32, 9)),
      ("flare_only", flat(30))]),
    ("act-r080", "act-cluster-ra33", "landfill-gas-capture",
     "An energy-buyer offer changes the economics: the high-Btu upgrade "
     "is a flat 33, the flare-only setup carries a 5% permit-renewal "
     "tail at 34, and the candle-flare upgrade has an 11% stack-test "
     "tail at 35.",
     [("flare_only", tail(33, 34, 5)),
      ("high_btu_upgrade", flat(33)),
      ("candle_flare_upgrade", tail(33, 35, 11))]),
    # --- act-cluster-ra34: streetlight LED conversion --------------------
    ("act-r081", "act-cluster-ra34", "streetlight-led-conversion",
     "The borough converts its streetlight stock. A phased conversion "
     "is a flat 27; a district-wide retrofit carries a 3% crew-overtime "
     "tail at 28; an overnight swap program has a 10% traffic-control "
     "tail at 29.",
     [("phased_conversion", flat(27)),
      ("district_retrofit", tail(27, 28, 3)),
      ("overnight_swap", tail(27, 29, 10))]),
    ("act-r082", "act-cluster-ra34", "streetlight-led-conversion",
     "A second funding tranche reprices the program: the phased "
     "conversion and the district-wide retrofit both settle at a flat "
     "29, while the overnight swap runs 33 with premium-rate crews.",
     [("phased_conversion", flat(29)),
      ("district_retrofit", flat(29)),
      ("overnight_swap", flat(33))]),
    ("act-r083", "act-cluster-ra34", "streetlight-led-conversion",
     "A utility rebate revision: the phased conversion is a flat 30, "
     "the overnight swap carries a 6% traffic-control tail at 31, and "
     "the district-wide retrofit has a 12% crew-overtime tail at 32.",
     [("overnight_swap", tail(30, 31, 6)),
      ("phased_conversion", flat(30)),
      ("district_retrofit", tail(30, 32, 12))]),
    # --- act-cluster-ra35: swimming-pool winterization -------------------
    ("act-r084", "act-cluster-ra35", "pool-winterization",
     "The recreation department winterizes its outdoor pool. A partial "
     "drain is a flat 14; a full drain carries a 3% restart-treatment "
     "tail at 15; a cover-only program has a 7% liner-stress tail at "
     "16.",
     [("full_drain", tail(14, 15, 3)),
      ("partial_drain", flat(14)),
      ("cover_only", tail(14, 16, 7))]),
    ("act-r085", "act-cluster-ra35", "pool-winterization",
     "A milder-winter revision: the partial drain is a flat 17, the "
     "cover-only program carries a 2% liner-stress tail at 18, and the "
     "full drain has a 5% restart-treatment tail at 18.",
     [("cover_only", tail(17, 18, 2)),
      ("full_drain", tail(17, 18, 5)),
      ("partial_drain", flat(17))]),
    # --- act-cluster-ra36: archive digitization --------------------------
    ("act-r086", "act-cluster-ra36", "archive-digitization",
     "The county archive digitizes its deed books. An in-house scan "
     "station is a flat 42; a vendor contract carries a 4% "
     "shipment-insurance tail at 43; a hybrid batch program has a 9% "
     "handoff-audit tail at 44.",
     [("in_house_scan", flat(42)),
      ("vendor_contract", tail(42, 43, 4)),
      ("hybrid_batch", tail(42, 44, 9))]),
    ("act-r087", "act-cluster-ra36", "archive-digitization",
     "A grant-cycle repricing: the in-house scan station and the hybrid "
     "batch program both settle at a flat 43, while the vendor contract "
     "runs 45 with insured-courier fees.",
     [("vendor_contract", flat(45)),
      ("in_house_scan", flat(43)),
      ("hybrid_batch", flat(43))]),
    ("act-r088", "act-cluster-ra36", "archive-digitization",
     "A fragile-collection revision: the in-house scan station is a "
     "flat 41, the hybrid batch program carries a 2% handoff-audit tail "
     "at 42, and the vendor contract has a 6% shipment-insurance tail "
     "at 42.",
     [("hybrid_batch", tail(41, 42, 2)),
      ("vendor_contract", tail(41, 42, 6)),
      ("in_house_scan", flat(41))]),
    # --- act-cluster-ra37: harbor pilot scheduling -----------------------
    ("act-r089", "act-cluster-ra37", "harbor-pilot-scheduling",
     "The port sets its pilot coverage policy. A station watch is a "
     "flat 52; an on-call rotation carries a 5% response-time penalty "
     "tail at 53; double crewing has a 10% standby-roster tail at 54.",
     [("on_call_rotation", tail(52, 53, 5)),
      ("station_watch", flat(52)),
      ("double_crewing", tail(52, 54, 10))]),
    ("act-r090", "act-cluster-ra37", "harbor-pilot-scheduling",
     "A traffic-growth revision: the station watch is a flat 55, the "
     "on-call rotation carries a 3% response-time penalty tail at 56, "
     "and double crewing has a 9% standby-roster tail at 57.",
     [("station_watch", flat(55)),
      ("on_call_rotation", tail(55, 56, 3)),
      ("double_crewing", tail(55, 57, 9))]),
    # --- act-cluster-ra38: park irrigation control -----------------------
    ("act-r091", "act-cluster-ra38", "park-irrigation-control",
     "The parks crew upgrades irrigation control across its sites. A "
     "timer reprogramming is a flat 21; a central controller carries a "
     "3% wiring-retrofit tail at 22; a soil-probe sensor upgrade has a "
     "6% calibration tail at 22.",
     [("central_controller", tail(21, 22, 3)),
      ("soil_probe_upgrade", tail(21, 22, 6)),
      ("timer_reprogramming", flat(21))]),
    ("act-r092", "act-cluster-ra38", "park-irrigation-control",
     "The parks budget caps the program: the timer reprogramming and "
     "the central controller both settle at a flat 24, while the "
     "soil-probe sensor upgrade runs 28 with per-unit licensing.",
     [("timer_reprogramming", flat(24)),
      ("central_controller", flat(24)),
      ("soil_probe_upgrade", flat(28))]),
    # --- act-cluster-ra39: fare-gate retrofit ----------------------------
    ("act-r093", "act-cluster-ra39", "fare-gate-retrofit",
     "The transit agency modernizes its fare gates. A retrofit of the "
     "existing gates is a flat 58; a full replacement carries a 5% "
     "installation-window tail at 59; a hybrid gate mix has a 10% "
     "integration tail at 60.",
     [("retrofit_existing", flat(58)),
      ("full_replacement", tail(58, 59, 5)),
      ("hybrid_gate_mix", tail(58, 60, 10))]),
    ("act-r094", "act-cluster-ra39", "fare-gate-retrofit",
     "A platform-closure constraint reprices the options: the retrofit "
     "of the existing gates is a flat 60, the full replacement carries "
     "a 2% installation-window tail at 61, and the hybrid gate mix has "
     "an 8% integration tail at 62.",
     [("full_replacement", tail(60, 61, 2)),
      ("retrofit_existing", flat(60)),
      ("hybrid_gate_mix", tail(60, 62, 8))]),
    # --- act-cluster-ra40: fuel-break grazing ----------------------------
    ("act-r095", "act-cluster-ra40", "fuel-break-grazing",
     "The fire district maintains its fuel break. A prescribed "
     "herbicide application is a flat 37; targeted goat grazing "
     "carries a 3% herding-contract tail at 38; mechanical mulching "
     "has a 7% access-road tail at 38.",
     [("targeted_goat_grazing", tail(37, 38, 3)),
      ("mechanical_mulching", tail(37, 38, 7)),
      ("prescribed_herbicide", flat(37))]),
    ("act-r096", "act-cluster-ra40", "fuel-break-grazing",
     "A second contract year: the goat grazing is a flat 40, the "
     "prescribed herbicide application carries a 4% buffer-notification "
     "tail at 41, and mechanical mulching has a 9% access-road tail at "
     "42.",
     [("prescribed_herbicide", tail(40, 41, 4)),
      ("targeted_goat_grazing", flat(40)),
      ("mechanical_mulching", tail(40, 42, 9))]),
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
