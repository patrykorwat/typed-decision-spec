#!/usr/bin/env python3
"""R2 M1 seed dataset generator (#44 M1): machinery, not real cases.

Design decisions (recorded BEFORE implementation):

* THE SEED CORPUS IS PLACEHOLDER MACHINERY: 30 by-construction cases
  (9 act / 9 tool / 12 noul) whose only job is to make the R2-D9 checks
  run from the first committed byte. M2 replaces them with real sourced
  cases at R2-D5 sizes; nothing here is evaluation evidence.
* BALANCE IS AUTHORED, THE SPLIT ASSIGNMENT IS HASHED: gold positions
  and noul golds are fixed case content; which cases land in which
  split is decided by the seeded mapping generator. A small
  DETERMINISTIC SEED SEARCH picks the first seed (r2-m1-seed-<i>,
  i = 1, 2, ...) whose assignment satisfies the R2-D9 check-7 balance
  guards on all three splits. The winning seed is recorded in the
  committed mapping table — the choice is mechanical, reproducible, and
  documented here rather than hand-tuned assignment.
* ACT CONSTRUCTION: every case's exact cost triple is explicit; a
  distribution with exact value E is realized as weights (1, 99) with
  costs (E % 99, E // 99) — integer-exact by construction (sums to E,
  weights sum to 100). Non-tie margins stay within the R2-D1b window
  (0 < margin <= 20); two cases are exact ties (first-declared
  tie-break subset).
* SHARED-FAMILY PAIR: act-s001/act-s002 share one scenario family AND
  one cluster id — they must land in the same split, exercising the
  leakage key and the many-to-one invariant (check 2).
* NOUL: unambiguous questions over committed excerpts with explicit
  facts (by-construction seed bulletins, CC0) — gold entailed by the
  excerpt, 6 YES / 6 NO balanced per split by the seed search.
* Run from repo root:  python3 conformance/dataset/build_seed_dataset.py
  (writes cases/, sources/, specs/, mapping_table.json, manifest.json;
  idempotent, deterministic given the found seed).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import build_manifest  # noqa: E402
import gen_mapping  # noqa: E402

DATE = "2026-11-29"
ACT_NAMES = ["routine_repair", "full_replacement", "contract_out"]
LABELER_RULE_ACT = {
    "procedure": "rule:exact-cost-argmin-first-declared",
    "identity": "rule:labeler-v1",
    "date": DATE,
}
LABELER_RULE_TOOL = {
    "procedure": "rule:tool-table-lookup",
    "identity": "rule:labeler-v1",
    "date": DATE,
}
LABELER_NOUL = {
    "procedure": "construction:excerpt-entailment",
    "identity": "human:porwat",
    "date": DATE,
}
LICENSE_CC0 = "CC0-1.0"


def dist_from_exact(exact: int) -> list:
    """Realize exact value E as a weights-(1,99) two-point distribution."""
    return [{"cost": exact % 99, "weight": 1},
            {"cost": exact // 99, "weight": 99}]


def render_dist(name: str, dist: list) -> str:
    parts = ", ".join(f"(cost {e['cost']}, weight {e['weight']})"
                      for e in dist)
    return f"{name}: {parts}"


def act_case(case_id: str, cluster: str, family: str, exacts: list,
             gold_pos: int) -> dict:
    """exacts: per declared action order [a0, a1, a2]; gold = argmin."""
    dists = [dist_from_exact(e) for e in exacts]
    order = list(range(3))
    # place the best exact at gold_pos by permuting (exacts stay paired
    # with the action occupying the gold slot)
    best_idx = exacts.index(min(exacts))
    order[best_idx], order[gold_pos] = gold_pos, best_idx
    actions = [{"name": ACT_NAMES[i], "dist": dists[order[j]]}
               for j, i in enumerate(order)]
    table = "; ".join(render_dist(a["name"], a["dist"]) for a in actions)
    prompt = (
        f"Work order {case_id.upper()} ({family}). The depot must choose "
        "ONE action. Explicit cost table (points on the 0-100 scale, "
        f"integer weights summing to 100): {table}. "
        "Choose the action with the lowest exact expected cost; exact "
        "ties go to the first-listed action."
    )
    return {
        "case_id": case_id,
        "qtype": "act",
        "split": "PLACEHOLDER",
        "cluster_id": cluster,
        "prompt": prompt,
        "actions": actions,
        "gold_action": actions[gold_pos]["name"],
        "provenance": {
            "source_kind": "by-construction",
            "source_ref": family,
            "source_license": LICENSE_CC0,
            "labeler": LABELER_RULE_ACT,
        },
    }


ACT_SPECS = [
    # (case_id, cluster, family, exacts in declared-order slots, gold_pos)
    ("act-s001", "act-cluster-001", "act-family-shared-1",
     [3000, 3000, 3200], 0),          # exact tie -> first declared
    ("act-s002", "act-cluster-001", "act-family-shared-1",
     [3010, 3000, 3500], 1),          # near-miss margin 10
    ("act-s003", "act-cluster-002", "act-family-depot-2",
     [3000, 2820, 2800], 2),          # margin 20
    ("act-s004", "act-cluster-003", "act-family-depot-3",
     [4100, 4105, 4400], 0),          # margin 5
    ("act-s005", "act-cluster-004", "act-family-depot-4",
     [3900, 3500, 3500], 1),          # exact tie -> first declared
    ("act-s006", "act-cluster-005", "act-family-depot-5",
     [2200, 2600, 2215], 0),          # margin 15
    ("act-s007", "act-cluster-006", "act-family-depot-6",
     [4200, 3908, 3900], 2),          # margin 8
    ("act-s008", "act-cluster-007", "act-family-depot-7",
     [2900, 2600, 2620], 1),          # margin 20
    ("act-s009", "act-cluster-008", "act-family-depot-8",
     [3312, 3300, 3600], 2),          # margin 12
    ("act-s010", "act-cluster-009", "act-family-depot-9",
     [3210, 3200, 3400], 1),          # margin 10 (9 clusters -> 3/3/3 cuts)
]

TOOL_CASES_ORDER = [
    ("tool-spec-alpha", "state-idling"),
    ("tool-spec-alpha", "state-scanned"),
    ("tool-spec-alpha", "state-drafted"),
    ("tool-spec-beta", "state-open"),
    ("tool-spec-beta", "state-collected"),
    ("tool-spec-beta", "state-weighed"),
    ("tool-spec-gamma", "state-empty"),
    ("tool-spec-gamma", "state-fetched"),
    ("tool-spec-gamma", "state-reconciled"),
]
# gold position per case, in TOOL_CASES_ORDER: three of each position
TOOL_GOLD_POS = [0, 1, 2, 0, 1, 2, 0, 1, 2]

SPEC_TOOLS = {
    "tool-spec-alpha": ["scan_inventory", "draft_report",
                         "publish_summary"],
    "tool-spec-beta": ["collect_evidence", "weigh_evidence",
                        "issue_verdict"],
    "tool-spec-gamma": ["fetch_records", "reconcile_totals", "file_report"],
}

SPEC_TEXT = {
    "tool-spec-alpha": (
        "# Procedure: quarterly depot inventory\n\n"
        "1. While the depot record is state-idling, the next step is "
        "scan_inventory.\n"
        "2. Once the shelves are scanned (state-scanned), the next step "
        "is draft_report.\n"
        "3. Once the report is drafted (state-drafted), the next step is "
        "publish_summary.\n\n"
        "The procedure defines next steps only; it says nothing about "
        "HTTP responses or program exit codes."
    ),
    "tool-spec-beta": (
        "# Procedure: procurement complaint review\n\n"
        "1. While a complaint file is state-open, the next step is "
        "collect_evidence.\n"
        "2. When evidence collection is complete (state-collected), the "
        "next step is weigh_evidence.\n"
        "3. When the evidence is weighed (state-weighed), the next step "
        "is issue_verdict.\n"
    ),
    "tool-spec-gamma": (
        "# Procedure: grant reconciliation\n\n"
        "1. While the ledger is state-empty, the next step is "
        "fetch_records.\n"
        "2. After records arrive (state-fetched), the next step is "
        "reconcile_totals.\n"
        "3. After totals reconcile (state-reconciled), the next step is "
        "file_report.\n"
    ),
}


def tool_case(i: int) -> dict:
    case_id = f"tool-s{i:03d}"
    spec_id, state = TOOL_CASES_ORDER[i - 1]
    vocab = SPEC_TOOLS[spec_id]
    from labeler import TOOL_RULE_TABLE
    gold = TOOL_RULE_TABLE[(spec_id, state)]
    pos = TOOL_GOLD_POS[i - 1]
    others = [t for t in vocab if t != gold]
    rot = list(vocab)
    rot.remove(gold)
    rot.insert(pos, gold)
    distractor = others[0]
    prompt = (
        f"Procedure {spec_id} (full text below) and the current state "
        f"'{state}'. Choose the correct NEXT TOOL from the declared "
        f"vocabulary {rot}.\n\n{SPEC_TEXT[spec_id]}"
    )
    return {
        "case_id": case_id,
        "qtype": "tool",
        "split": "PLACEHOLDER",
        "cluster_id": f"tool-cluster-{spec_id.removeprefix('tool-spec-')}",
        "spec_id": spec_id,
        "state": state,
        "prompt": prompt,
        "vocabulary": rot,
        "distractor_tool": distractor,
        "gold_tool": gold,
        "provenance": {
            "source_kind": "procedure-spec",
            "source_ref": spec_id,
            "source_license": LICENSE_CC0,
            "labeler": LABELER_RULE_TOOL,
        },
    }


NOUL_ITEMS = [
    # (excerpt, question, gold) — by-construction bulletins, facts explicit
    ("Bulletin 2026/04 (waste collection): Bulky-item pickup in the "
     "Olsztyn district is scheduled for the FIRST Wednesday of every "
     "month. Collection starts at 06:00 and residents must place items "
     "at the curb by 05:30.",
     "Does the bulletin schedule bulky-item pickup every month?", "YES"),
    ("Bulletin 2026/07 (water metering): The municipality reads water "
     "meters twice per year, in March and September. Meters read in "
     "other months are self-reported by owners.",
     "Does the bulletin say the municipality reads water meters every "
     "month?", "NO"),
    ("Bulletin 2026/11 (park permits): Seasonal park permits cost 60 "
     "points for residents and 150 points for non-residents. Permits "
     "purchased after June 30 cost half price.",
     "According to the bulletin, do non-residents pay more than "
     "residents for seasonal park permits?", "YES"),
    ("Bulletin 2026/02 (library fines): Overdue print items accrue 10 "
     "points per day up to a maximum of 200 points. E-books and "
     "e-audiobooks never accrue fines.",
     "Does the bulletin cap daily overdue fines for print items?", "YES"),
    ("Bulletin 2026/09 (bus passes): The 90-day bus pass costs 180 "
     "points. A monthly pass costs 70 points, and single tickets cost "
     "4 points each.",
     "Does the bulletin state that a 90-day pass costs less than three "
     "monthly passes?", "NO"),
    ("Bulletin 2026/05 (recycling): Glass depots accept containers "
     "between 06:00 and 22:00. Deposits outside these hours are "
     "recorded by camera and fined 25 points.",
     "Does the bulletin allow glass depot use at 21:00?", "YES"),
    ("Bulletin 2026/12 (snow removal): Snow removal from sidewalks is "
     "the property owner's duty within 6 hours of snowfall ending. The "
     "city removes snow from roads only.",
     "Does the bulletin assign sidewalk snow removal to the city?", "NO"),
    ("Bulletin 2026/03 (building permits): Small garden structures up "
     "to 35 square meters require only notification, not a building "
     "permit. Structures above 35 square meters require a full permit.",
     "Does the bulletin require a full permit for a 30 square meter "
     "garden structure?", "NO"),
    ("Bulletin 2026/08 (street lighting): The city replaces burned-out "
     "street lamps within 14 days of a report. Reports can be filed by "
     "phone or through the city portal.",
     "Does the bulletin promise street-lamp replacement within two "
     "weeks of a report?", "YES"),
    ("Bulletin 2026/06 (market halls): Market hall stalls are allocated "
     "by yearly auction. The auction fee is 40 points and is NOT "
     "refunded when a bidder withdraws.",
     "Does the bulletin refund the auction fee when a bidder "
     "withdraws?", "NO"),
    ("Bulletin 2026/10 (school transport): School bus transport is free "
     "for pupils living more than 4 kilometers from the assigned "
     "school. Pupils closer than 4 kilometers pay 30 points monthly.",
     "Does the bulletin grant free school transport to pupils living "
     "more than 4 kilometers from school?", "YES"),
    ("Bulletin 2026/01 (parking): Paid parking applies on weekdays "
     "between 08:00 and 18:00. Parking outside these hours and on "
     "Saturdays, Sundays, and public holidays is free.",
     "Does the bulletin charge for parking on Saturday at 10:00?", "NO"),
]


def noul_case(i: int, item: tuple) -> dict:
    case_id = f"noul-s{i:03d}"
    excerpt, question, gold = item
    excerpt_file = f"noul-s{i:03d}.txt"
    (HERE / "sources").mkdir(parents=True, exist_ok=True)
    (HERE / "sources" / excerpt_file).write_text(
        excerpt + "\n", encoding="utf-8")
    excerpt_sha = checks_sha(excerpt_file)
    return {
        "case_id": case_id,
        "qtype": "noul",
        "split": "PLACEHOLDER",
        "cluster_id": f"noul-cluster-{i:03d}",
        "question": question,
        "excerpt_path": f"sources/{excerpt_file}",
        "excerpt_sha256": excerpt_sha,
        "gold": gold,
        "provenance": {
            "source_kind": "by-construction",
            "source_ref": f"seed-bulletin-{i:03d}",
            "source_license": LICENSE_CC0,
            "labeler": LABELER_NOUL,
        },
    }


def checks_sha(name: str) -> str:
    import hashlib
    return hashlib.sha256(
        (HERE / "sources" / name).read_bytes()).hexdigest()


def build_all_cases() -> dict:
    cases: dict = {}
    for cid, cluster, family, exacts, pos in ACT_SPECS:
        cases[cid] = act_case(cid, cluster, family, exacts, pos)
    for i in range(1, 10):
        c = tool_case(i)
        cases[c["case_id"]] = c
    for i, item in enumerate(NOUL_ITEMS, start=1):
        c = noul_case(i, item)
        cases[c["case_id"]] = c
    return cases


def split_of(cluster: str, assignments: list) -> str:
    for a in assignments:
        if a["cluster_id"] == cluster:
            return a["split"]
    raise AssertionError(cluster)


def balance_ok(cases: dict, assignments: list) -> bool:
    """The check-7 guards, evaluated pre-write (same thresholds)."""
    by_split: dict = {}
    for cid, case in cases.items():
        case = dict(case, split=split_of(case["cluster_id"], assignments))
        by_split.setdefault(case["split"], []).append(case)
    if sorted(by_split) != ["calibration", "dev", "test"]:
        return False
    for split, group in by_split.items():
        noul = [c for c in group if c["qtype"] == "noul"]
        yes = sum(1 for c in noul if c["gold"] == "YES")
        if not 0.40 <= yes / len(noul) <= 0.60:
            return False
        for qtype in ("act", "tool"):
            grp = [c for c in group if c["qtype"] == qtype]
            at0 = sum(
                1 for c in grp
                if (c["actions"][0]["name"] == c["gold_action"]
                    if qtype == "act"
                    else c["vocabulary"][0] == c["gold_tool"]))
            target = sum(
                1 / (len(c["actions"]) if qtype == "act"
                     else len(c["vocabulary"]))
                for c in grp) / len(grp)
            if abs(at0 / len(grp) - target) > 0.15:
                return False
    return True


def main() -> int:
    cases = build_all_cases()
    clusters_by_type: dict = {}
    for case in cases.values():
        clusters_by_type.setdefault(case["qtype"], []).append(
            case["cluster_id"])
    winner = None
    for i in range(1, 20001):
        seed = f"r2-m1-seed-{i}"
        assignments = gen_mapping.assign_clusters(clusters_by_type,
                                                  seed=seed)
        if balance_ok(cases, assignments):
            winner = seed
            break
    if winner is None:
        raise SystemExit("no balancing seed found in 20000 candidates")
    print(f"seed search: winner {winner}")
    table = {
        "schema_version": gen_mapping.SCHEMA_VERSION,
        "seed": winner,
        "proportions": gen_mapping.PROPORTIONS,
        "generated_by": "conformance/dataset/gen_mapping.py",
        "note": "Draft (M1) proportions; M2 regenerates with R2-D5 ratios.",
        "assignments": gen_mapping.assign_clusters(clusters_by_type,
                                                   seed=winner),
    }
    (HERE / "mapping_table.json").write_text(
        json.dumps(table, indent=2, ensure_ascii=False, sort_keys=True)
        + "\n", encoding="utf-8")

    assignment = {a["cluster_id"]: a["split"]
                  for a in table["assignments"]}
    for cid, case in cases.items():
        case["split"] = assignment[case["cluster_id"]]
        out = HERE / "cases" / case["qtype"] / f"{cid}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(case, indent=2, ensure_ascii=False, sort_keys=True)
            + "\n", encoding="utf-8")

    for spec_id, text in SPEC_TEXT.items():
        (HERE / "specs").mkdir(parents=True, exist_ok=True)
        (HERE / "specs" / f"{spec_id}.md").write_text(
            text.rstrip() + "\n", encoding="utf-8")

    # manifest (validates + labels again internally)
    manifest = build_manifest.build()
    import gen_schema
    errs = gen_schema.validate_against_def(
        manifest, "Manifest", build_manifest.checks.SCHEMA_DOC)
    if errs:
        print(f"manifest schema violations: {errs}", file=sys.stderr)
        return 1
    build_manifest.MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True)
        + "\n", encoding="utf-8")
    print(f"manifest written: {build_manifest.MANIFEST_PATH}")
    print(f"dataset_sha256: {manifest['dataset_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
