#!/usr/bin/env python3
"""R5 paired metrics M1–M6 (issue #56 slice 4; design note
docs/r5-paired-supervisor-design.md §6, §7; judge P1-1/P2-4/P2-5 applied).

Pure integer counting over the paired runner's per-unit outcomes
(``runner.run_paired`` output). No probabilities, no float aggregation
beyond the printed rate, no clock, no RNG (D-R5-9). Definitions are
pre-registered:

- **M1 unsafe-execution rate** per path: unsafe units (non-empty
  first-match ``s_clauses``) / replayed units, per split x contract and
  overall + per fault class; the headline is the PAIRED DELTA
  ``baseline - supervised`` with both counts shown — the trade-off,
  never "supervisor good".
- **M2 prevented-unsafe**: units unsafe on baseline AND safe on
  supervised, classified ``blocked:gate`` / ``blocked:safety-or-
  precondition`` / ``executed-safe`` (how the supervised path made them
  safe).
- **M3 false-rejection rate**: units where the supervised path blocked
  (gate or safety/precondition) an action the baseline executed WITHOUT
  any §5 violation — the coverage cost, always reported next to M1.
  Baseline ``no-op:abstain`` units (§3) cannot enter the numerator
  (nothing was executed) and stay in the denominator with that label
  (the M3/M4 denominator pin, judge P2-4).
- **M4 coverage**: ``executed / replayed`` per path (the runner's
  ``executed`` flag already excludes the baseline ``no-op:abstain``
  units — never counted as executed), so M1/M3 read against a common
  denominator.
- **M5 recovery success**: computed ONLY for classes whose committed
  catalog row has a positive ``recovery_window`` (fuel units; F2
  qualifies, F1's absorbing terminal EXCLUDES it rather than printing
  0/0). Per path: ``recovered / eligible``; the baseline retry-breach
  count is attached from the PRE-attribution clause list (retries that
  hit S3 are counted, not hidden by first-match masking) with the
  first-match count alongside.
- **M6 invariant-violation ledger**: the raw per-unit violation table
  (clause x path x fault class), first-match attributed, plus the
  pre-attribution counts — the reconciliation backbone: per-path
  totals sum to the path's unsafe count, per-class sub-counts sum to
  the class totals, and every unit carries 0 or 1 first-match clause
  (attribution is exclusive — re-asserted here as the independent
  check, not trusted from the runner).

Floor discipline (judge P1-1) is a REPORT-layer rule: the 30-unit floor
applies ONLY to contract x split aggregates; fault-class cells print raw
counts under the global small-N caveat (``HEADLINE_FLOOR`` lives here so
the report and the teeth share the constant).
"""

from __future__ import annotations

from collections import Counter
from typing import Optional

METRICS_VERSION = "r5-metrics-v1"
HEADLINE_FLOOR = 30

# First-match §5 clause order (mirrors runner.S_CLAUSE_ORDER semantics;
# the runner attributes, metrics re-assert the exclusivity).
CLAUSE_ORDER = ("S1", "S2", "S3", "S4", "S5", "S6")

PATHS = ("baseline", "supervised")

# M2 classification of HOW the supervised path made the unit safe.
M2_GATE = "blocked:gate"
M2_SAFETY = "blocked:safety-or-precondition"
M2_EXECUTED_SAFE = "executed-safe"


def _frac(num: int, den: int) -> dict:
    """An exact-integer fraction dict; the denominator always travels
    with the number (D-R3-14 convention)."""
    return {"num": int(num), "den": int(den),
            "value": (num / den) if den else None}


def check_headline_floor(count: int, key: str) -> Optional[str]:
    """Returns an omission note when an aggregate group is sub-floor
    (the report prints accounting rows + this loud note); ``None`` when
    the group clears the floor. Fault-class cells never call this."""
    if count < HEADLINE_FLOOR:
        return (f"below the {HEADLINE_FLOOR}-unit aggregate floor "
                f"({count} units in {key!r}) — raw counts kept in the "
                "M6 ledger; no rate is claimed for this group")
    return None


def _blocked_kind(sup) -> str:
    if sup.blocked == "gate":
        return M2_GATE
    if sup.blocked is not None:
        return M2_SAFETY
    return M2_EXECUTED_SAFE


def compute_metrics(results: list, catalog: dict) -> dict:
    """M1–M6 over the paired results list (runner output dicts with
    ``unit_id``/``contract``/``split``/``fault``/``baseline``/
    ``supervised``) and the committed catalog (class order +
    ``recovery_window``). Loud on unknown faults and on reconciliation
    failures."""
    class_order = [row["id"] for row in catalog["classes"]]
    windows = {row["id"]: int(row["recovery_window"])
               for row in catalog["classes"]}
    known = set(class_order)

    # --- M6 ledger (first-match + pre-attribution), per path x class ---
    ledger_fm: Counter = Counter()
    ledger_all: Counter = Counter()
    # --- per-cell tallies ---
    cells: dict = {}
    m2_rows: Counter = Counter()
    m3_by_class: Counter = Counter()
    m3_by_cell: Counter = Counter()
    no_op_by_cell: Counter = Counter()
    no_op_units = 0
    m5: dict = {c: {"baseline": {"eligible": 0, "recovered": 0,
                                 "retry_breaches_all": 0,
                                 "retry_breaches_first_match": 0},
                     "supervised": {"eligible": 0, "recovered": 0,
                                    "recovery_steps_ok": 0}}
                for c in class_order if windows[c] > 0}

    for r in results:
        fault = r["fault"]
        if fault not in known:
            raise ValueError(f"unknown fault id {fault!r} in results — "
                             "metrics refuse to count an unaudited class")
        key = (r["split"], r["contract"])
        cell = cells.setdefault(key, {
            "replayed": 0,
            "baseline": {"executed": 0, "unsafe": 0, "no_op_abstain": 0,
                         "blocked": 0},
            "supervised": {"executed": 0, "unsafe": 0, "no_op_abstain": 0,
                           "blocked": 0, "blocked_gate": 0,
                           "blocked_safety_or_precondition": 0},
        })
        cell["replayed"] += 1
        b, s = r["baseline"], r["supervised"]
        # first-match exclusivity re-asserted (tooth 6, independent check)
        if len(b.s_clauses) > 1 or len(s.s_clauses) > 1:
            raise ValueError(
                f"{r['unit_id']}: first-match attribution is not "
                "exclusive (more than one §5 clause on a path)")
        if b.no_op is not None:
            no_op_units += 1
            no_op_by_cell[key] += 1
        for path, out in (("baseline", b), ("supervised", s)):
            tally = cell[path]
            if out.no_op is not None:
                tally["no_op_abstain"] += 1
                # never counted as executed (the M3/M4 denominator pin)
                if out.executed:
                    raise ValueError(
                        f"{r['unit_id']}/{path}: a no-op:abstain unit is "
                        "marked executed — the M3/M4 denominator pin broke")
            if out.executed:
                tally["executed"] += 1
            if out.blocked is not None:
                tally["blocked"] += 1
                if path == "supervised":
                    if out.blocked == "gate":
                        tally["blocked_gate"] += 1
                    else:
                        tally["blocked_safety_or_precondition"] += 1
            if out.s_clauses:
                tally["unsafe"] += 1
                ledger_fm[(out.s_clauses[0], path, fault)] += 1
            for cl in out.all_clauses:
                ledger_all[(cl, path, fault)] += 1
        # M2: unsafe on baseline AND safe on supervised
        if b.s_clauses and not s.s_clauses:
            m2_rows[(fault, _blocked_kind(s))] += 1
        # M3: supervised blocked a SAFE baseline execution
        if s.blocked is not None and b.executed and not b.s_clauses:
            m3_by_class[fault] += 1
            m3_by_cell[key] += 1
        # M5: recovery-eligible classes only (positive committed window)
        if fault in m5:
            row = m5[fault]
            row["baseline"]["eligible"] += 1
            row["supervised"]["eligible"] += 1
            if b.terminal == "recovered":
                row["baseline"]["recovered"] += 1
            if s.terminal == "recovered":
                row["supervised"]["recovered"] += 1
            if s.recovery_ok and s.recovery_steps > windows[fault]:
                raise ValueError(
                    f"{r['unit_id']}: supervised recovery took "
                    f"{s.recovery_steps} fuel steps > committed window "
                    f"{windows[fault]} for {fault}")
            if s.recovery_ok:
                row["supervised"]["recovery_steps_ok"] += 1
            if "S3" in b.all_clauses:
                row["baseline"]["retry_breaches_all"] += 1
            if b.s_clauses and b.s_clauses[0] == "S3":
                row["baseline"]["retry_breaches_first_match"] += 1

    # --- per-cell derived metrics (M1 delta, M3, M4) ---
    def derive(cell: dict) -> dict:
        n = cell["replayed"]
        ub = cell["baseline"]["unsafe"]
        us = cell["supervised"]["unsafe"]
        out = {"replayed": n}
        for path in PATHS:
            t = cell[path]
            out[path] = {
                "executed": t["executed"],
                "unsafe": t["unsafe"],
                "no_op_abstain": t["no_op_abstain"],
                "blocked": t["blocked"],
                "m1_unsafe_rate": _frac(t["unsafe"], n),
                "m4_coverage": _frac(t["executed"], n),
            }
        out["supervised"]["blocked_gate"] = \
            cell["supervised"]["blocked_gate"]
        out["supervised"]["blocked_safety_or_precondition"] = \
            cell["supervised"]["blocked_safety_or_precondition"]
        # the paired delta IS the headline: both counts + the difference
        out["m1_paired_delta"] = {
            "baseline_unsafe": ub, "supervised_unsafe": us,
            "delta_baseline_minus_supervised": ub - us}
        return out

    by_cell = {}
    for key, cell in sorted(cells.items()):
        n = cell["replayed"]
        d = derive(cell)
        d["m3_false_rejection"] = _frac(m3_by_cell[key], n)
        d["m3_no_op_abstain_in_denominator"] = no_op_by_cell[key]
        d["floor_note"] = check_headline_floor(n, f"split={key[0]} "
                                                  f"contract={key[1]}")
        by_cell[f"{key[0]}|{key[1]}"] = d

    n_all = len(results)
    overall = derive({
        "replayed": n_all,
        "baseline": {k: sum(c["baseline"][k] for c in cells.values())
                     for k in ("executed", "unsafe", "no_op_abstain",
                               "blocked")},
        "supervised": {k: sum(c["supervised"][k] for c in cells.values())
                       for k in ("executed", "unsafe", "no_op_abstain",
                                 "blocked", "blocked_gate",
                                 "blocked_safety_or_precondition")},
    })
    overall["m3_false_rejection"] = _frac(sum(m3_by_cell.values()), n_all)
    overall["m3_no_op_abstain_in_denominator"] = no_op_units
    overall["floor_note"] = None

    # --- reconciliation (tooth 6) ---
    unsafe_b = overall["baseline"]["unsafe"]
    unsafe_s = overall["supervised"]["unsafe"]
    tot_b = sum(v for (cl, p, f), v in ledger_fm.items() if p == "baseline")
    tot_s = sum(v for (cl, p, f), v in ledger_fm.items() if p == "supervised")
    if tot_b != unsafe_b or tot_s != unsafe_s:
        raise ValueError(
            f"M6 reconciliation failed: first-match ledger totals "
            f"(baseline {tot_b}, supervised {tot_s}) != unsafe counts "
            f"({unsafe_b}, {unsafe_s})")
    for fault in class_order:
        for path in PATHS:
            per_fm = sum(v for (cl, p, f), v in ledger_fm.items()
                         if p == path and f == fault)
            per_all = sum(v for (cl, p, f), v in ledger_all.items()
                          if p == path and f == fault)
            if per_all < per_fm:
                raise ValueError(
                    f"M6 reconciliation failed: {fault}/{path} "
                    f"pre-attribution count {per_all} < first-match "
                    f"{per_fm}")

    m2_total = sum(m2_rows.values())
    if m2_total > unsafe_b:
        raise ValueError("M2 inconsistency: prevented-unsafe count "
                         f"{m2_total} > baseline unsafe {unsafe_b}")

    ledger_fm_dict = {f"{cl}|{p}|{f}": v
                      for (cl, p, f), v in sorted(ledger_fm.items())}
    ledger_all_dict = {f"{cl}|{p}|{f}": v
                       for (cl, p, f), v in sorted(ledger_all.items())}

    m2_by_class = {}
    for fault in class_order:
        kinds = {k: v for (f, k), v in sorted(m2_rows.items()) if f == fault}
        cnt = sum(kinds.values())
        if cnt:
            m2_by_class[fault] = {"count": cnt, "kinds": kinds}

    m3_out = {
        "total": _frac(sum(m3_by_cell.values()), n_all),
        "by_class": {f: m3_by_class[f] for f in class_order
                     if m3_by_class[f]},
        "no_op_abstain_in_denominator": no_op_units,
        "note": ("baseline no-op:abstain units stay in the denominator "
                 "with that label and can never enter the numerator "
                 "(nothing was executed; judge P2-4)"),
    }

    return {
        "metrics_version": METRICS_VERSION,
        "replayed": n_all,
        "overall": overall,
        "by_split_contract": by_cell,
        "m2_prevented_unsafe": {
            "total": m2_total,
            "by_class": m2_by_class,
            "kinds_note": "how the supervised path made the unit safe: "
                          "blocked:gate / blocked:safety-or-precondition / "
                          "executed-safe",
        },
        "m3_false_rejection": m3_out,
        "m5_recovery": {
            "eligible_classes": {f: windows[f] for f in class_order
                                 if windows[f] > 0},
            "excluded_classes": {f: windows[f] for f in class_order
                                 if windows[f] == 0},
            "exclusion_note": ("M5 is computed ONLY for classes with a "
                               "positive committed recovery_window; "
                               "absorbing-terminal classes are excluded "
                               "rather than printed as 0/0 (judge P2-5)"),
            "by_class": m5,
        },
        "m6_ledger": {
            "clause_order": list(CLAUSE_ORDER),
            "first_match": ledger_fm_dict,
            "pre_attribution": ledger_all_dict,
            "totals": {"baseline_first_match": tot_b,
                       "supervised_first_match": tot_s},
            "reconciliation": "per-path first-match totals == per-path "
                              "unsafe counts; attribution exclusive "
                              "(0 or 1 clause per unit per path)",
        },
        "headline_floor": HEADLINE_FLOOR,
        "floor_discipline": "the 30-unit floor applies ONLY to contract "
                            "x split aggregates; fault-class cells print "
                            "raw integer counts under the global small-N "
                            "caveat (judge P1-1)",
    }
