#!/usr/bin/env python3
"""#44 R2 M2 batch 5: real act scenarios (24 cases over 10 scenario clusters).

Design decisions (recorded BEFORE implementation):

* CONSTRUCTED SCENARIOS, REAL CONTENT (R2-D5 M2 act track, batch-2
  precedent): each case is a realistic operational scenario with an
  explicit cost table on the contract's 0-100 scale; `source_kind` stays
  `by-construction` and each scenario family is its own
  `source_ref`/cluster (many-to-one, check 2). Ten NEW families
  (water-main leak repair, wildfire staging, rail possession windows,
  hospital oxygen supply, airport deicing, municipal waste contract,
  telecom tower battery policy, orchard frost protection, submarine
  cable repair, elevator modernization) keep the cluster cap at <= 3
  cases per family.
* GOLD IS THE RULE, NOT A JUDGMENT (R2-D2): every case's `gold_action`
  is COMPUTED at build time through `labeler.label_act` (argmin of exact
  cost, first-declared tie-break). Per-case labeler identity is
  `rule:labeler-v1`; no authoring-judgment identity is claimed.
* NON-SATURATION (R2-D6 / R2-D1b margin rule): every case satisfies
  margin == 0 (declared tie-break subset, 5 of 24 cases) or
  0 < runner-up - best <= 20 (batch margins 2..8); the builder ASSERTS
  this from the dists before writing anything.
* BALANCE GUARDS (check 7): k = 3 actions on every case; gold positions
  are spread 8/8/8 across declared indices 0/1/2 across the batch so
  the per-split gold-at-index-0 frequency stays near 1/3 after the
  seeded re-cut. (First-declared tie-break means an exact tie can only
  put gold at the EARLIER of the tied pair — tie pairs are therefore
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

Run:  python3 conformance/dataset/build_real_act_batch5.py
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
    # --- act-cluster-ra11: water-main leak repair ------------------------
    ("act-r025", "act-cluster-ra11", "water-main-leak",
     "The utility must respond to a leak on a 1960s cast-iron main. "
     "Pressure-zone isolation is a flat 48 points; a targeted repair "
     "carries a 2% tail at 49 (collateral pavement cuts); a full "
     "replacement has a 17% tail at 49 (unscheduled extension).",
     [("pressure_zone_isolation", flat(48)),
      ("targeted_repair", tail(48, 49, 2)),
      ("full_replacement", tail(48, 49, 17))]),
    ("act-r026", "act-cluster-ra11", "water-main-leak",
     "A second segment survey reprices the options: full replacement "
     "and the targeted repair both settle at a flat 52, while pressure-"
     "zone isolation alone runs 58 (residual leak risk billed back).",
     [("zone_isolation", flat(58)),
      ("full_replacement", flat(52)),
      ("targeted_repair", flat(52))]),
    ("act-r027", "act-cluster-ra11", "water-main-leak",
     "Night-work rates for a third segment: pressure-zone isolation is "
     "a flat 50; the targeted repair carries a 3% tail at 51; full "
     "replacement has a 9% tail at 51.",
     [("targeted_repair", tail(50, 51, 3)),
      ("full_replacement", tail(50, 51, 9)),
      ("zone_isolation", flat(50))]),
    # --- act-cluster-ra12: wildfire staging ------------------------------
    ("act-r028", "act-cluster-ra12", "wildfire-staging",
     "A district must set its response posture for a red-flag week. "
     "Standby-only carries a 5% call-out tail at 41; pre-positioning "
     "crews is a flat 40; aerial patrol has a 12% surge tail at 42.",
     [("standby_only", tail(40, 41, 5)),
      ("pre_position_crews", flat(40)),
      ("aerial_patrol", tail(40, 42, 12))]),
    ("act-r029", "act-cluster-ra12", "wildfire-staging",
     "A second red-flag week: pre-positioning crews and standby-only "
     "both settle at a flat 41, while sustained aerial patrol runs 44.",
     [("aerial_patrol", flat(44)),
      ("standby_only", flat(41)),
      ("pre_position_crews", flat(41))]),
    # --- act-cluster-ra13: rail possession windows -----------------------
    ("act-r030", "act-cluster-ra13", "rail-possession",
     "The operator must schedule track renewal under one possession "
     "type. A weekend possession carries a 2% overrun tail at 61; a "
     "night possession has a 6% tail at 61; a full blockade is a flat "
     "60 with bus substitution included.",
     [("weekend_possession", tail(60, 61, 2)),
      ("night_possession", tail(60, 61, 6)),
      ("full_blockade", flat(60))]),
    ("act-r031", "act-cluster-ra13", "rail-possession",
     "A shorter renewal job: the night possession is a flat 63; the "
     "weekend possession carries a 4% tail at 64 (crew premium); the "
     "full blockade has an 8% tail at 65 (extra mobilisation).",
     [("night_possession", flat(63)),
      ("weekend_possession", tail(63, 64, 4)),
      ("full_blockade", tail(63, 65, 8))]),
    ("act-r032", "act-cluster-ra13", "rail-possession",
     "Revised crew rates for the renewal: the weekend possession "
     "carries a 3% overrun tail at 62, the night possession an 8% tail "
     "at 62, and a full blockade is a flat 61 with bus substitution.",
     [("weekend_possession", tail(61, 62, 3)),
      ("night_possession", tail(61, 62, 8)),
      ("full_blockade", flat(61))]),
    # --- act-cluster-ra14: hospital oxygen supply ------------------------
    ("act-r033", "act-cluster-ra14", "hospital-oxygen",
     "The hospital must contract its oxygen supply for the year. Bulk "
     "contract supply carries a 3% surcharge tail at 31; dual sourcing "
     "is a flat 30; on-demand top-ups have a 10% tail at 32.",
     [("bulk_contract", tail(30, 31, 3)),
      ("dual_sourcing", flat(30)),
      ("on_demand", tail(30, 32, 10))]),
    ("act-r034", "act-cluster-ra14", "hospital-oxygen",
     "A peak-season rider reprices the contract: on-demand supply is a "
     "flat 33; dual sourcing carries a 2% tail at 34; the bulk contract "
     "has a 6% tail at 34.",
     [("dual_sourcing", tail(33, 34, 2)),
      ("bulk_contract", tail(33, 34, 6)),
      ("on_demand", flat(33))]),
    # --- act-cluster-ra15: airport deicing -------------------------------
    ("act-r035", "act-cluster-ra15", "airport-deicing",
     "The airport operator sets a deicing protocol for the season. "
     "Type-IV fluid carries a 5% reapplication tail at 26; plain Type-I "
     "fluid is a flat 25; the hybrid protocol has a 3% tail at 27.",
     [("type_iv_fluid", tail(25, 26, 5)),
      ("type_i_fluid", flat(25)),
      ("hybrid_protocol", tail(25, 27, 3))]),
    ("act-r036", "act-cluster-ra15", "airport-deicing",
     "A milder-season quote: Type-IV and Type-I fluids both settle at a "
     "flat 28 per operation, while the hybrid protocol runs 31.",
     [("type_iv_fluid", flat(28)),
      ("type_i_fluid", flat(28)),
      ("hybrid_protocol", flat(31))]),
    # --- act-cluster-ra16: municipal waste contract ----------------------
    ("act-r037", "act-cluster-ra16", "municipal-waste",
     "The municipality must award one collection model. Weekly "
     "collection is a flat 35; biweekly collection carries a 7% "
     "missed-collection tail at 36; pay-as-you-throw has a 12% "
     "enforcement tail at 36.",
     [("weekly_collection", flat(35)),
      ("biweekly_collection", tail(35, 36, 7)),
      ("pay_as_you_throw", tail(35, 36, 12))]),
    ("act-r038", "act-cluster-ra16", "municipal-waste",
     "A denser district reprices the models: pay-as-you-throw carries "
     "a 2% audit tail at 39; weekly collection has a 9% holiday "
     "overtime tail at 39; biweekly collection is a flat 38.",
     [("pay_as_you_throw", tail(38, 39, 2)),
      ("weekly_collection", tail(38, 39, 9)),
      ("biweekly_collection", flat(38))]),
    ("act-r039", "act-cluster-ra16", "municipal-waste",
     "The regional benchmark bid: weekly and biweekly collection both "
     "settle at a flat 36, while pay-as-you-throw runs 39 with "
     "bin-tagging overhead.",
     [("weekly_collection", flat(36)),
      ("biweekly_collection", flat(36)),
      ("pay_as_you_throw", flat(39))]),
    # --- act-cluster-ra17: telecom tower battery -------------------------
    ("act-r040", "act-cluster-ra17", "tower-battery",
     "The tower operator sets a battery policy for 400 sites. A "
     "condition-based swap carries a 4% emergency-dispatch tail at 46; "
     "reactive-only replacement has an 8% tail at 47; a preventive "
     "fixed-interval swap is a flat 45.",
     [("condition_based", tail(45, 46, 4)),
      ("reactive_only", tail(45, 47, 8)),
      ("preventive_swap", flat(45))]),
    ("act-r041", "act-cluster-ra17", "tower-battery",
     "Remote monitoring changes the picture: reactive-only replacement "
     "is a flat 49; condition-based swapping is a flat 47; preventive "
     "swapping carries a 3% truck-roll tail at 48.",
     [("reactive_only", flat(49)),
      ("condition_based", flat(47)),
      ("preventive_swap", tail(47, 48, 3))]),
    # --- act-cluster-ra18: orchard frost protection ----------------------
    ("act-r042", "act-cluster-ra18", "orchard-frost",
     "The cooperative protects one apple block against spring frost. "
     "Wind machines carry a 6% fuel-price tail at 56; overhead "
     "sprinklers are a flat 55; smudge heaters have a 10% permit tail "
     "at 57.",
     [("wind_machine", tail(55, 56, 6)),
      ("overhead_sprinklers", flat(55)),
      ("smudge_heaters", tail(55, 57, 10))]),
    ("act-r043", "act-cluster-ra18", "orchard-frost",
     "A colder valley block: smudge heaters are a flat 58 with fuel "
     "handling; overhead sprinklers carry a 2% re-freeze tail at 59; "
     "wind machines have a 6% fuel-price tail at 59.",
     [("wind_machine", tail(58, 59, 6)),
      ("overhead_sprinklers", tail(58, 59, 2)),
      ("smudge_heaters", flat(58))]),
    # --- act-cluster-ra19: submarine cable repair ------------------------
    ("act-r044", "act-cluster-ra19", "submarine-cable",
     "The cable consortium sets a repair posture for one sea segment. "
     "A standby repair ship is a flat 70 per quarter; a scheduled repair "
     "ship carries a 3% weather-window tail at 71; shared-capacity "
     "chartering has a 12% contention tail at 72.",
     [("standby_repair_ship", flat(70)),
      ("scheduled_repair_ship", tail(70, 71, 3)),
      ("shared_capacity", tail(70, 72, 12))]),
    ("act-r045", "act-cluster-ra19", "submarine-cable",
     "A storm-season rider: the standby repair ship is a flat 73; the "
     "scheduled ship carries a 5% delay tail at 74; shared capacity has "
     "a 9% tail at 74.",
     [("standby_repair_ship", flat(73)),
      ("scheduled_repair_ship", tail(73, 74, 5)),
      ("shared_capacity", tail(73, 74, 9))]),
    ("act-r046", "act-cluster-ra19", "submarine-cable",
     "Consortium renegotiation for a quieter segment: shared-capacity "
     "chartering carries a 3% contention tail at 72; the standby repair "
     "ship has a 9% retention-fee tail at 72; the scheduled repair ship "
     "is a flat 71.",
     [("shared_capacity", tail(71, 72, 3)),
      ("standby_repair_ship", tail(71, 72, 9)),
      ("scheduled_repair_ship", flat(71))]),
    # --- act-cluster-ra20: elevator modernization ------------------------
    ("act-r047", "act-cluster-ra20", "elevator-modernization",
     "The building board must modernize a 1994 elevator. A controller "
     "upgrade is a flat 80; a full modernization carries a 2% scope "
     "tail at 81; a targeted refurbishment has a 15% callback tail at "
     "82.",
     [("controller_upgrade", flat(80)),
      ("full_modernization", tail(80, 81, 2)),
      ("targeted_refurb", tail(80, 82, 15))]),
    ("act-r048", "act-cluster-ra20", "elevator-modernization",
     "A second car in the same shaft: full modernization and the "
     "controller upgrade both settle at a flat 83, while targeted "
     "refurbishment runs 86 with duplicate mobilisation.",
     [("targeted_refurb", flat(86)),
      ("full_modernization", flat(83)),
      ("controller_upgrade", flat(83))]),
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
