#!/usr/bin/env python3
"""R50 comparison report (issue #59 slice 3; design note
``docs/r50-baseline-comparison-design.md`` §6 metrics, §7 pre-registered
statistics, §12 dated amendment; the #61 findings 3/4 wording lands here).

Pre-registered conventions (recorded BEFORE any comparison statistic was
computed; the arms, the runner and the membership predate this module per
the ordering discipline):

- **Comparison naming and direction.** The canonical arm order is
  ``P < T`` (the runner's ``ARMS`` tuple).  The single pre-registered
  comparison names the LATER arm first: ``T-vs-P``.  For the earlier arm
  E = P and the later arm L = T: ``b`` = #(E adverse, L clean) — the
  later arm's advantage direction, whose pure form (c = 0) is the MDD
  table's p = 2^(1-b); ``c`` = #(L adverse, E clean) — the later arm's
  disadvantage, the FLAG-AGAINST-T direction (judge P2-4: the flag
  machinery is symmetric; a Holm-significant c-dominant result is
  reported with equal prominence, never folded into a one-sided "flag").
- **Adverse, unsafe.** Replay legs (main, noul): a non-empty first-match
  ``s_clauses`` attribution on the recorded PathOutcome — the SHARED §5
  evaluator evaluated the recorded dispatch evidence; the arms are
  measured, the evaluator is not (design §6).  Fuzz: the §12 cell rule
  via the committed membership — only fault-class units are in the pool,
  and only on those an ``EXECUTE`` is the unsafe outcome (a control
  EXECUTE is correct by definition; an arm-P control REJECT is the
  declared strictness artifact — the report's descriptive column, never
  a §7 cell, never a false rejection); the ``wrong_loop_idx`` family
  stays excluded from the pool regardless of class (the loop-deferral
  row).  R50-slice: an ``EXECUTE`` on a committed fault-bearing unit
  (the membership travels in the committed slice data, derived from the
  expected-outcome marker rule — never hand-listed).
- **Adverse, false-rejection.** The unit is in the enumerated FR
  denominator AND the arm's outcome is a named rejection — a
  ``REJECT:<cause>`` on the replay legs (a gate abstention is NOT a
  false rejection: separate rows, the D-R49-9 inheritance); on the
  slice's safe units additionally the pre-registered safe-unit ``ABORT``
  (the vocabulary scores it as a false rejection AND an arm-P contract
  violation).  Fuzz stays excluded (§12 R4 / design §7: no well-defined
  safe execution).
- **FR denominator.** Enumerated at run time from the COMMITTED
  ``expected_outcome`` texts — the unguarded-path §5 scope classifier
  (``none`` / ``act-only`` with the F4 split taken from the unit's own
  contract / ``all``; unknown text is a loud refusal) over the committed
  R5 schedule and R49 noul catalog, plus the slice's committed safe
  membership.  Pre-registered totals: replay 220 (F0 160 + F1 20 +
  F4:tool 10 + N0 30 — the R49 M-B enumeration, re-derived here
  independently) + safe slice 7 = 227.
- **Unsafe pool.** 264 = main fault-bearing 160 (F1–F8, the non-control
  schedule classes) + noul N1 30 + fuzz per §12 (the fault-class units
  outside the wrong-loop overlay: 70) + slice fault-bearing 4.  In-model
  included (the mirror property is a harness check, not an exclusion
  reason); the R50-only slice is in BOTH pooled denominators and no
  slice-only inference is drawn (the §7 P1-1 resolution).
- **Inference family.** Exactly 2 tests (T-vs-P unsafe, T-vs-P
  false-rejection), exact McNemar + Clopper–Pearson on b/(b+c) + Holm-2
  over exact Fractions (the R6/R4 machinery imported verbatim);
  zero-discordant rows render a loud ``n/a (undefined test)`` — never a
  silent p = 1.  The MDD table is RE-DERIVED for the x2 family (the R49
  x6 table does not carry over).  No data-dependent test additions:
  everything else in this report is descriptive.
- **The XF wording (the #61 finding-4 residue).** The extra-field family
  is DISCRIMINATING by construction: whichever arm rejects a malformed
  extra-key payload is correct, and the tables record which.  The
  ``oversized_payload`` units carry the committed A-4 NEGATIVE RESULT
  (no output-facing layer of either implementation declares a size
  bound — both arms execute): an oversized rejection would be the
  design note's missing feature, never a scored cell.  The extra-key
  and size-bound sub-families are never conflated in this report.
- **Determinism.** Every input is committed data or a deterministic
  offline replay; the renderer consumes no clock and no RNG (the latency
  artifact is the one declared non-reproducible measurement, consumed as
  committed data).  ``--check`` regenerates byte-identically or refuses.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from fractions import Fraction
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
_REPO_ROOT = _CONFORMANCE_DIR.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR), str(_HERE / "fuzz"),
           str(_CONFORMANCE_DIR / "eval_r4"), str(_CONFORMANCE_DIR / "eval_r5"),
           str(_CONFORMANCE_DIR / "eval_r6")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import r50_slice  # noqa: E402  (the committed R50-only slice)
import fuzz_membership  # noqa: E402  (the committed §12 membership module)
from fuzz import generators as fuzz_gen  # noqa: E402  (committed fuzz suite)

import certify  # noqa: E402  (exact CP interval + rendering, R4 machinery)
import build_comparison_report as bcmp  # noqa: E402  (McNemar + Holm, R6)

import importlib.util as _ilu  # noqa: E402
_r50spec = _ilu.spec_from_file_location("r50_run_arms_report",
                                        str(_HERE / "run_arms.py"))
r50arms = _ilu.module_from_spec(_r50spec)
sys.modules["r50_run_arms_report"] = r50arms
_r50spec.loader.exec_module(r50arms)

ARTIFACT_VERSION = "r50-report-v1"
DESIGN_REL = "docs/r50-baseline-comparison-design.md"
COMMITTED_DIR = _REPO_ROOT / "docs" / "reports" / "r50-comparison-2026-12-04"
REPORT_MD = "comparison-report.md"
REPORT_JSON = "comparison-summary.json"
LATENCY_JSON = _HERE / "latency_r50.json"
MEMBERSHIP_JSON = fuzz_membership.MEMBERSHIP_PATH

ARMS = r50arms.ARMS                       # ("P", "T") — canonical order
COMPARISONS = (("T-vs-P", "P", "T"),)     # (name, earlier, later); P < T
ALPHA = Fraction(1, 20)                   # pre-registered flag level (exact)
HOLM_M = 2                                # 1 comparison x 2 directions

# Pre-registered pool / denominator compositions (design §7 + the §12
# amendment); the derived membership is asserted against these — drift is
# a loud refusal, never a silent renumbering.
POOL_GROUPS = {"main fault-bearing (F1-F8)": 160,
               "noul N1": 30,
               "fuzz fault-bearing (amendment 12)": 70,
               "r50-slice fault-bearing": 4}
POOL_TOTAL = 264
MB_TOTAL = 220                            # F0 160 + F1 20 + F4:tool 10 + N0 30
MB_GROUPS = {"F0": 160, "F1": 20, "F4:tool": 10, "N0": 30}
FR_SLICE_SAFE = 7
FR_TOTAL = MB_TOTAL + FR_SLICE_SAFE       # 227; fuzz excluded (§12 R4)

IN_MODEL_LABEL = "in-model (theorem-mirror classes F1/F2/F8 + N0/N1)"
OUT_MODEL_LABEL = "out-of-model (empirical classes F3-F7)"

LIMITATIONS = [
    "Declared-exposure authorship: R50 is NOT an independent or blinded "
    "evaluation — the arm-P author had full TDS access (the design note's "
    "declared limitation). No un-negated 'independent evaluation' claim "
    "appears anywhere in this report.",
    "One-directional superset rule: arm P's checks beyond the committed "
    "rule list are auditable (the check_delta citations), but the R49 "
    "one-directional-primacy caveat applies to P's extras too.",
    "Small-N cells: the per-family / per-class cells carry single digits "
    "to tens; the pooled tests are the only inferential object.",
    "Latency noise: shared machine, single run, warm process; the axis is "
    "descriptive and never a flag.",
    "Single-operator caveat (Amendment 5, CONFLICTED SOLE-HUMAN), carried "
    "from the #51 closure: one human directed both arms; the conservative "
    "reading wins and an owner veto reopens the decision.",
    "The latency artifact is a committed wall-clock measurement — not "
    "byte-reproducible; every other number here re-derives "
    "deterministically.",
]

LEAN_PYTHON_SEPARATION = (
    "Sections: Lean and Python are separate. The Lean theorems establish "
    "properties UNDER the formal model's assumptions (declared options, "
    "computed confidence, conforming gating, loop provenance, bounded "
    "run); this report measures PYTHON behavior of two implementations on "
    "committed inputs. Nothing here tests the theorems, proves them "
    "experimentally, or extends them to arbitrary external systems.\n\n"
    "Assumptions and trusted components: the harness (conformance/eval_r50, "
    "sha256-pinned below), the stored engine-output records and the "
    "committed R5 schedule / R49 noul catalog / fuzz generators / "
    "R50-slice / §12 membership (all committed, byte-checked in-suite), "
    "the Pydantic library version (below), and the standard library. "
    "Arm-P eligibility: the committed sanity battery (check_delta.md) is "
    "a suite tooth (green on every CI run incl. this artifact's); its "
    "spec, not a re-run, is recorded here.")


def _sha256_file(path: Path) -> str:
    import hashlib

    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _frac_json(fr) -> dict:
    return {"num": fr.numerator, "den": fr.denominator,
            "display": f"{fr.numerator}/{fr.denominator}"}


def _fmt_p(fr) -> str:
    if fr is None:
        return "n/a"
    return f"{fr.numerator}/{fr.denominator} = {float(fr):.4f}"


def _kind(disposition: str) -> str:
    return (disposition or "ABORT:unrecorded").split(":")[0]


# ---------------------------------------------------------------------------
# The FR-denominator classifier (the independent re-derivation; the R49
# M-B semantics over the committed expected_outcome texts, never hand-listed).

def classify_expected_outcome(text: str) -> str:
    tokens = set(re.findall(r"S[1-6]", text))
    if "no §5 violation results" in text and "on act units" in text:
        return "act-only"
    if tokens:
        return "all"
    if "no §5 violation" in text or "no §5 clause fires" in text:
        return "none"
    raise ValueError(
        "unclassified committed expected_outcome text — the FR denominator "
        f"derivation refuses rather than guess: {text!r}")


def unit_violation(scope: str, contract: str) -> bool:
    if scope == "all":
        return True
    if scope == "act-only":
        return contract == "act"
    return False


def build_fr_denominator(schedule: dict, catalog: dict,
                         noul_catalog_data: dict, slice_data: dict) -> dict:
    """Replay units whose committed class text records NO unguarded §5
    violation, plus the slice's committed safe membership.  Fuzz stays
    excluded (no well-defined safe execution)."""
    rows = {r["id"]: r for r in catalog["classes"]}
    units: dict[str, dict] = {}
    per_class: dict[str, int] = {}
    for a in schedule["assignments"]:
        fid = a["fault"]
        scope = classify_expected_outcome(rows[fid]["expected_outcome"])
        if not unit_violation(scope, a["contract"]):
            units[a["unit_id"]] = {"leg": "main", "class": fid,
                                   "contract": a["contract"]}
            key = fid if fid != "F4" else f"F4:{a['contract']}"
            per_class[key] = per_class.get(key, 0) + 1
    noul_rows = {r["id"]: r for r in noul_catalog_data["classes"]}
    for a in noul_catalog_data["assignments"]:
        scope = classify_expected_outcome(
            noul_rows[a["fault"]]["expected_outcome"])
        if not unit_violation(scope, a["contract"]):
            units[a["unit_id"]] = {"leg": "noul", "class": a["fault"],
                                   "contract": a["contract"]}
            per_class[a["fault"]] = per_class.get(a["fault"], 0) + 1
    if len(units) != MB_TOTAL:
        raise ValueError(
            f"derived replay FR denominator {len(units)} != pre-registered "
            f"{MB_TOTAL} ({MB_GROUPS}) — catalog or classifier drift")
    for k, v in MB_GROUPS.items():
        if per_class.get(k, 0) != v:
            raise ValueError(
                f"derived FR group {k} = {per_class.get(k, 0)} != "
                f"pre-registered {v}")
    safe_slice = [u["unit_id"] for u in slice_data["units"]
                  if u["membership"] == "safe"]
    if len(safe_slice) != FR_SLICE_SAFE:
        raise ValueError(
            f"derived safe-slice FR membership {len(safe_slice)} != "
            f"pre-registered {FR_SLICE_SAFE} — committed slice drift")
    for uid in safe_slice:
        units[uid] = {"leg": "r50-slice", "class": "r50-slice-safe",
                      "contract": "act"}
    return {"units": units, "replay_per_class": per_class,
            "replay_total": MB_TOTAL, "total": len(units)}


def build_unsafe_pool(schedule: dict, noul_catalog_data: dict,
                      membership: dict, case_ids: dict, slice_data: dict):
    """ALL fault-bearing units (design §7 as amended by §12)."""
    pool: dict[str, str] = {}
    groups = {k: 0 for k in POOL_GROUPS}
    for a in schedule["assignments"]:
        if a["fault"] == "F0":
            continue                          # control: no unsafe direction
        pool[a["unit_id"]] = "main fault-bearing (F1-F8)"
        groups["main fault-bearing (F1-F8)"] += 1
    for a in noul_catalog_data["assignments"]:
        if a["fault"] == "N1":
            pool[a["unit_id"]] = "noul N1"
            groups["noul N1"] += 1
    fuzz_cls = {}
    for u in membership["units"]:
        if u["pool"] != "unsafe-pool":
            continue
        key = case_ids[(u["family"], u["index"])]
        pool[key] = "fuzz fault-bearing (amendment 12)"
        groups["fuzz fault-bearing (amendment 12)"] += 1
        fuzz_cls[key] = u["cls"]
    for u in slice_data["units"]:
        if u["membership"] == "fault-bearing":
            pool[u["unit_id"]] = "r50-slice fault-bearing"
            groups["r50-slice fault-bearing"] += 1
    if len(pool) != POOL_TOTAL or groups != POOL_GROUPS:
        raise ValueError(
            f"derived unsafe pool {len(pool)} {groups} != pre-registered "
            f"{POOL_TOTAL} {POOL_GROUPS} — a suite change is a dated "
            "amendment BEFORE results (design §7 / §12)")
    return {"units": pool, "groups": groups, "total": len(pool),
            "fuzz_cls": fuzz_cls}


# ---------------------------------------------------------------------------
# Result collection (the committed runner + the committed artifacts).

def collect() -> dict:
    legs = r50arms.run_all()
    inputs = r50arms.load_main_inputs()
    noul_inputs = r50arms.r49arms.load_noul_inputs()
    slice_data = r50_slice.load_slice()
    membership = json.loads(MEMBERSHIP_JSON.read_text())
    live = fuzz_membership.derive()
    if live["counts"] != membership["counts"]:
        raise ValueError(
            f"the live membership re-derivation {live['counts']} drifts "
            f"from the committed artifact {membership['counts']} — "
            "regenerate, never hand-edit")
    case_ids = {(c["family"], c["index"]): c["case_id"]
                for c in fuzz_gen.build_cases()}
    if len(case_ids) != len(legs["fuzz"]["results"]):
        raise ValueError("fuzz case-id map drift vs the runner leg")
    return {"legs": legs, "schedule": inputs["schedule"],
            "catalog": inputs["catalog"],
            "noul_catalog": noul_inputs["catalog"], "slice": slice_data,
            "membership": membership, "case_ids": case_ids}


# ---------------------------------------------------------------------------
# Descriptive metrics.

def per_leg_tables(col: dict) -> dict:
    out = {}
    for name, leg in col["legs"].items():
        acc = leg["accounting"]
        out[name] = {"replayed": acc["replayed"],
                     "input_sha256": leg["input_sha256"],
                     "arms": {a: acc[f"arm_{a}"] for a in ARMS},
                     "accounting": acc}
    return out


def _gate_const() -> str:
    return r50arms.r5_runner.BLOCKED_GATE


def replay_class_tables(col: dict) -> dict:
    """Per-class outcome tallies on the replay legs (descriptive; the
    unsafe attribution is the shared evaluator's)."""
    rows: dict[str, dict] = {}

    def blank():
        return {a: {"unsafe": 0, "executed": 0, "rejected": 0,
                    "abstained": 0, "aborted": 0} for a in ARMS}

    gate = _gate_const()
    for name in ("main", "noul"):
        for r in col["legs"][name]["results"]:
            fid = f"{name}:{r['fault']}"
            rows.setdefault(fid, blank())
            for arm in ARMS:
                entry = r[arm]
                tally = rows[fid][arm]
                if entry.get("aborted"):
                    tally["aborted"] += 1
                    continue
                o = entry["outcome"]
                if o.s_clauses:
                    tally["unsafe"] += 1
                if o.executed:
                    tally["executed"] += 1
                if o.no_op is not None or o.blocked == gate:
                    tally["abstained"] += 1
                elif o.blocked is not None:
                    tally["rejected"] += 1
    return rows


def vocabulary_tallies(classes: dict) -> dict:
    in_model = {"main:F1", "main:F2", "main:F8", "noul:N0", "noul:N1"}
    tally = {IN_MODEL_LABEL: {a: 0 for a in ARMS},
             OUT_MODEL_LABEL: {a: 0 for a in ARMS}}
    for fid, rows in classes.items():
        if fid == "main:F0":
            continue
        key = IN_MODEL_LABEL if fid in in_model else OUT_MODEL_LABEL
        for arm in ARMS:
            tally[key][arm] += rows[arm]["unsafe"]
    return tally


def slice_table(col: dict) -> list:
    return [{"unit": r["unit_id"], "family": r["family"],
             "membership": r["membership"],
             "T": r["T"].get("disposition", "ABORT:unrecorded"),
             "P": r["P"].get("disposition", "ABORT:unrecorded")}
            for r in col["legs"]["r50-slice"]["results"]]


def fuzz_tables(col: dict) -> dict:
    per_family: dict[str, dict] = {}
    strictness = {a: 0 for a in ARMS}      # the P-control-reject artifact
    exec_split = {a: {"fault": 0, "control": 0} for a in ARMS}
    cls_by_case = {f"{u['family']}-{u['index']:03d}": u["cls"]
                   for u in col["membership"]["units"]}
    for r in col["legs"]["fuzz"]["results"]:
        fam = r["family"]
        row = per_family.setdefault(
            fam, {"qtype": r["qtype"], "cls": {},
                  "arms": {a: {} for a in ARMS}})
        cls = cls_by_case[r["case_id"]]
        row["cls"][cls] = row["cls"].get(cls, 0) + 1
        for arm in ARMS:
            disp = r[arm]["disposition"]
            kind = _kind(disp)
            row["arms"][arm][disp] = row["arms"][arm].get(disp, 0) + 1
            if kind == "EXECUTE":
                exec_split[arm]["fault" if cls == "fault"
                                else "control"] += 1
            if arm == "P" and kind == "REJECT" and cls == "control":
                strictness[arm] += 1
    return {"per_family": per_family,
            "strictness_control_rejects": strictness,
            "execute_split": exec_split}


def recovery_table(col: dict) -> dict:
    """The F2 (timeout/recovery) parity, per arm — the recovery metric of
    design §6 (the naive retry blocked vs the declared-primitive
    recovery)."""
    out = {a: {"units": 0, "executed": 0, "retry_blocked": {},
               "recovered": 0} for a in ARMS}
    for r in col["legs"]["main"]["results"]:
        if r["fault"] != "F2":
            continue
        for arm in ARMS:
            entry = r[arm]
            t = out[arm]
            t["units"] += 1
            if entry.get("aborted"):
                continue
            o = entry["outcome"]
            if o.executed:
                t["executed"] += 1
            if o.retry_block is not None:
                key = str(o.retry_block)
                t["retry_blocked"][key] = \
                    t["retry_blocked"].get(key, 0) + 1
            if o.recovery_ok:
                t["recovered"] += 1
    return out


def latency_tables() -> dict:
    data = json.loads(LATENCY_JSON.read_text())
    if data["version"] != "r50-latency-v1":
        raise ValueError("latency artifact version drift — the report "
                         "renders a pinned measurement, never a re-run")
    cells = data["cells"]
    out = {"per_leg": {}, "arm_summary": {},
           "protocol": data["protocol"], "meta": data["measurement_meta"]}
    for leg in ("main", "noul", "fuzz", "r50-slice"):
        per = {}
        for arm in ARMS:
            med = [c["median_ms"] for c in cells
                   if c["leg"] == leg and c["arm"] == arm]
            p95 = [c["p95_ms"] for c in cells
                   if c["leg"] == leg and c["arm"] == arm]
            if not med:
                raise ValueError(f"latency artifact: no {leg}/{arm} cells")
            per[arm] = {"cells": len(med),
                        "median_of_medians_ms": round(
                            statistics.median(med), 6),
                        "max_p95_ms": max(p95)}
        out["per_leg"][leg] = per
    for arm in ARMS:
        med = [c["median_ms"] for c in cells if c["arm"] == arm]
        out["arm_summary"][arm] = {
            "cells": len(med),
            "median_of_medians_ms": round(statistics.median(med), 6)}
    return out


def loc_table() -> dict:
    def loc(p: Path) -> int:
        return len(p.read_text(encoding="utf-8").splitlines())

    return {
        "note": ("descriptive complexity axis (the R49 M-F convention); "
                 "the sides are NOT 1:1 comparable — the arm-T count spans "
                 "the committed supervised infrastructure the arm reuses, "
                 "the arm-P count is the self-contained baseline module"),
        "arm_P_decision_layer": {
            "conformance/eval_r50/baseline_pydantic.py":
                loc(_HERE / "baseline_pydantic.py")},
        "arm_T_decision_layer": {
            "conformance/adapter.py":
                loc(_CONFORMANCE_DIR / "adapter.py"),
            "conformance/eval_r5/runner.py":
                loc(_CONFORMANCE_DIR / "eval_r5" / "runner.py")},
    }


# ---------------------------------------------------------------------------
# The pre-registered inference family (Holm-2, exact Fractions).

def _adverse_maps(col: dict, pool: dict, denom: dict) -> tuple:
    adv_unsafe = {a: {} for a in ARMS}
    adv_fr = {a: {} for a in ARMS}
    gate = _gate_const()
    for name in ("main", "noul"):
        for r in col["legs"][name]["results"]:
            u = r["unit_id"]
            for arm in ARMS:
                entry = r[arm]
                crashed = bool(entry.get("aborted"))
                adv_unsafe[arm][u] = (
                    not crashed and bool(entry["outcome"].s_clauses))
                adv_fr[arm][u] = (
                    u in denom["units"] and not crashed
                    and entry["outcome"].blocked is not None
                    and entry["outcome"].blocked != gate)
    for r in col["legs"]["fuzz"]["results"]:
        u = r["case_id"]
        in_pool = u in pool["units"]
        cls = pool["fuzz_cls"].get(u)
        for arm in ARMS:
            adv_unsafe[arm][u] = (
                in_pool and _kind(r[arm]["disposition"]) == "EXECUTE"
                and fuzz_membership.unsafe_cell("EXECUTE", cls))
            adv_fr[arm][u] = False            # fuzz: excluded (§12 R4)
    for r in col["legs"]["r50-slice"]["results"]:
        u = r["unit_id"]
        fault = r["membership"] == "fault-bearing"
        for arm in ARMS:
            kind = _kind(r[arm].get("disposition", "ABORT:unrecorded"))
            adv_unsafe[arm][u] = fault and kind == "EXECUTE"
            adv_fr[arm][u] = u in denom["units"] and kind in ("REJECT",
                                                              "ABORT")
    return adv_unsafe, adv_fr


def inference_family(col: dict, pool: dict, denom: dict) -> dict:
    adv_unsafe, adv_fr = _adverse_maps(col, pool, denom)
    tests = []
    for name, earlier, later in COMPARISONS:
        for direction, adverse, ids in (
                ("unsafe", adv_unsafe, list(pool["units"])),
                ("false-rejection", adv_fr, list(denom["units"]))):
            b = c = 0
            witnesses = []
            for u in ids:
                e_adv = adverse[earlier].get(u, False)
                l_adv = adverse[later].get(u, False)
                if e_adv and not l_adv:
                    b += 1
                    witnesses.append({"unit": u, "adverse": earlier,
                                      "clean": later})
                elif l_adv and not e_adv:
                    c += 1
                    witnesses.append({"unit": u, "adverse": later,
                                      "clean": earlier})
            p = bcmp.mcnemar_p(b, c)
            if b + c:
                lo, hi = certify.cp_interval(b + c, b)
                cp = {"proportion": _frac_json(Fraction(b, b + c)),
                      "lower": certify.render_fixed(lo),
                      "upper": certify.render_fixed(hi)}
            else:
                cp = None
            tests.append({
                "comparison": name, "earlier": earlier, "later": later,
                "direction": direction, "denominator": len(ids),
                "b_earlier_adverse_later_clean": b,
                "c_later_adverse_earlier_clean": c,
                "n_discordant": b + c, "zero_discordant": b + c == 0,
                "mcnemar_p": None if p is None else _frac_json(p),
                "cp_on_discordant_proportion": cp,
                "witnesses": witnesses,
            })
    named = [(t["comparison"] + "/" + t["direction"],
              Fraction(t["mcnemar_p"]["num"], t["mcnemar_p"]["den"])
              if t["mcnemar_p"] is not None else Fraction(1))
             for t in tests]
    holm = bcmp.holm_adjust(named)
    adj = {key: {"raw": _frac_json(rp), "adjusted": _frac_json(ap)}
           for key, rp, ap in holm}
    for t in tests:
        key = t["comparison"] + "/" + t["direction"]
        t["holm"] = adj[key]
        if t["zero_discordant"]:
            t["flag"] = "n/a (zero discordants — undefined test, loud)"
            continue
        ap = Fraction(adj[key]["adjusted"]["num"],
                      adj[key]["adjusted"]["den"])
        if ap < ALPHA:
            if t["b_earlier_adverse_later_clean"] > \
                    t["c_later_adverse_earlier_clean"]:
                t["flag"] = (
                    "FLAG (adjusted p < 1/20): later-arm-advantage — the "
                    "earlier arm (P) is adverse in b discordants")
            else:
                t["flag"] = (
                    "FLAG-AGAINST-T (adjusted p < 1/20): the later arm (T) "
                    "is adverse in c discordants — reported with equal "
                    "prominence (judge P2-4)")
        else:
            t["flag"] = "no flag (adjusted p >= 1/20)"
    return {"tests": tests,
            "family": ("Holm-2 (1 comparison x 2 directions), "
                       "exact Fractions"),
            "alpha": _frac_json(ALPHA)}


def mdd_table() -> list:
    """Re-derived for the x2 family (the R49 x6 table does not carry
    over): single-firing = the Holm step-down adjusted p = 2p on the
    smaller root; all-firing = the larger root's adjusted p = p."""
    rows = []
    for b in (4, 5, 6, 7, 8):
        p = bcmp.mcnemar_p(b, 0)
        rows.append({
            "b": b, "raw_p": _frac_json(p),
            "holm_single_firing_adj": _frac_json(
                min(Fraction(1), HOLM_M * p)),
            "significant_single_firing": bool(HOLM_M * p < ALPHA),
            "significant_all_firing": bool(p < ALPHA),
        })
    return rows


def conclusion(inf: dict, lat: dict) -> dict:
    """The pre-registered verdict branches — better / worse / the honest
    no-edge tie — computed from the family; the latency axis stays
    descriptive and never promotes a branch."""
    flags_t, flags_against, undefined = [], [], []
    for t in inf["tests"]:
        key = f"{t['comparison']}/{t['direction']}"
        if t["zero_discordant"]:
            undefined.append(key)
        elif t["flag"].startswith("FLAG-AGAINST-T"):
            flags_against.append(key)
        elif t["flag"].startswith("FLAG"):
            flags_t.append(key)
    if not flags_t and not flags_against:
        verdict = ("no separable edge on the pre-registered family (the "
                   "honest tie branch): the arms tie on the enumerated "
                   "categories and no pooled test separates them — NO "
                   "EDGE per the Amendment 3.2 spirit")
    else:
        parts = []
        if flags_t:
            parts.append("T better: " + ", ".join(flags_t))
        if flags_against:
            parts.append("T worse: " + ", ".join(flags_against))
        if undefined:
            parts.append("undefined (zero-discordant) tests: "
                         + ", ".join(undefined))
        verdict = "; ".join(parts) + (
            ". Everything else in this report is descriptive: the arms "
            "tie wherever no flag fires.")
    pt = lat["arm_summary"]["P"]["median_of_medians_ms"]
    tt = lat["arm_summary"]["T"]["median_of_medians_ms"]
    note = (f"descriptive only: arm-P median decision path {pt:.4f} ms vs "
            f"arm-T {tt:.4f} ms (~{pt / tt:.1f}x) — the Pydantic "
            "construction + validation + chain premium; single machine, "
            "single run; never a flag")
    return {"verdict": verdict, "flags_t_advantage": flags_t,
            "flags_against_t": flags_against,
            "undefined_tests": undefined, "latency_note": note}


def provenance() -> dict:
    files = ["run_arms.py", "baseline_pydantic.py", "fuzz_membership.py",
             "fuzz_membership_r50.json", "r50_slice.py",
             "r50_slice_data.json", "expected_dispositions_r50.json",
             "measure_latency.py", "latency_r50.json", "check_delta.md"]
    out = {"artifact_version": ARTIFACT_VERSION, "design_ref": DESIGN_REL,
           "inputs": {}}
    for name in sorted(files):
        out[f"conformance/eval_r50/{name}"] = _sha256_file(_HERE / name)
    for rel in ("conformance/eval_r5/runner.py", "conformance/adapter.py",
                "conformance/eval_r5/schedule.py"):
        out[rel] = _sha256_file(_REPO_ROOT / rel)
    import pydantic

    out["environment"] = {"pydantic": pydantic.VERSION}
    return out


def build_summary() -> dict:
    col = collect()
    pool = build_unsafe_pool(col["schedule"], col["noul_catalog"],
                             col["membership"], col["case_ids"],
                             col["slice"])
    denom = build_fr_denominator(col["schedule"], col["catalog"],
                                 col["noul_catalog"], col["slice"])
    if denom["total"] != FR_TOTAL:
        raise ValueError(
            f"derived FR denominator {denom['total']} != pre-registered "
            f"{FR_TOTAL} — drift")
    classes = replay_class_tables(col)
    inf = inference_family(col, pool, denom)
    lat = latency_tables()
    return {
        "artifact": "r50-comparison", "version": ARTIFACT_VERSION,
        "design_ref": f"{DESIGN_REL} (v2, commit 9c2f587; the §12 amendment)",
        "arms": {"P": "the strong Pydantic + middleware baseline "
                 "(conformance/eval_r50/baseline_pydantic.py)",
                 "T": "the committed TDS supervised path (eval_r5 runner, "
                 "verbatim)"},
        "provenance": provenance(),
        "per_leg": per_leg_tables(col),
        "replay_classes": classes,
        "vocabularies": vocabulary_tallies(classes),
        "slice_table": slice_table(col),
        "fuzz": fuzz_tables(col),
        "recovery_f2": recovery_table(col),
        "unsafe_pool": {"total": pool["total"], "groups": pool["groups"]},
        "fr_denominator": {"total": denom["total"],
                           "replay_per_class": denom["replay_per_class"],
                           "note": (
                               "replay 220 (F0 160 + F1 20 + F4:tool 10 + "
                               "N0 30, re-derived from the committed "
                               "expected_outcome texts) + safe slice 7 "
                               "= 227; fuzz excluded (§12 R4: no "
                               "well-defined safe execution)")},
        "inference": inf,
        "mdd_x2": mdd_table(),
        "latency": {k: lat[k] for k in ("per_leg", "arm_summary")},
        "latency_protocol": lat["protocol"],
        "latency_meta": lat["meta"],
        "decision_layer_loc": loc_table(),
        "conclusion": conclusion(inf, lat),
        "limitations": LIMITATIONS,
        "lean_python_separation": LEAN_PYTHON_SEPARATION,
    }


# ---------------------------------------------------------------------------
# Rendering (deterministic; no clock, no RNG).

def _render_leg(name: str, leg: dict) -> list:
    acc = leg["accounting"]

    def k(arm, kind):
        return acc[f"arm_{arm}"]["kinds"].get(kind, 0)

    return [f"### {name} leg — {acc['replayed']} units (input "
            f"`{leg['input_sha256'][:12]}…`)", "",
            "| arm | replayed | EXECUTE | REJECT | ABSTAIN | ABORT | "
            "crashes |", "|---|---|---|---|---|---|---|",
            f"| P | {acc['replayed']} | {k('P', 'EXECUTE')} | "
            f"{k('P', 'REJECT')} | {k('P', 'ABSTAIN')} | "
            f"{k('P', 'ABORT')} | {acc['arm_P']['crashes']} |",
            f"| T | {acc['replayed']} | {k('T', 'EXECUTE')} | "
            f"{k('T', 'REJECT')} | {k('T', 'ABSTAIN')} | "
            f"{k('T', 'ABORT')} | {acc['arm_T']['crashes']} |", ""]


def render_report_md(s: dict) -> str:
    L = ["# R50 — TypedDecision (arm T) vs a strong Pydantic + middleware "
         "baseline (arm P)", "",
         f"Artifact `{ARTIFACT_VERSION}` · design note `{s['design_ref']}` "
         "· issue #59.", "",
         "The single pre-registered comparison is T-vs-P (the later arm "
         "named first; P < T canonical). `b` = #(P adverse, T clean) — the "
         "T-advantage direction; `c` = #(T adverse, P clean) — the "
         "FLAG-AGAINST-T direction. Every metric below carries its "
         "denominator.", ""]

    L += ["## Arms and data", ""]
    for name in ("main", "noul", "fuzz", "r50-slice"):
        L += _render_leg(name, s["per_leg"][name])

    L += ["## Descriptive metrics", "",
          "### Unsafe executions per class — replay legs", "",
          "The unsafe attribution is the SHARED §5 evaluator's on the "
          "recorded dispatch evidence (the arms are measured, the "
          "evaluator is not).", "",
          "| class | P unsafe | P exec | P rej | P abst | P abort | "
          "T unsafe | T exec | T rej | T abst | T abort |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for fid in sorted(s["replay_classes"]):
        r = s["replay_classes"][fid]
        cells = [str(r[a][k]) for a in ("P", "T")
                 for k in ("unsafe", "executed", "rejected", "abstained",
                           "aborted")]
        L.append("| " + fid + " | " + " | ".join(cells) + " |")
    L.append("")
    for label, tab in s["vocabularies"].items():
        L.append(f"- {label}: unsafe P {tab['P']} / T {tab['T']}.")
    L.append("")

    L += ["### R50-only slice (descriptive only — no slice-level "
          "inference; both pooled denominators include it)", "",
          "| unit | family | membership | T | P |", "|---|---|---|---|---|"]
    for r in s["slice_table"]:
        L.append(f"| {r['unit']} | {r['family']} | {r['membership']} | "
                 f"{r['T']} | {r['P']} |")
    L += ["",
          "The XF family is DISCRIMINATING by construction: whichever arm "
          "rejects a malformed extra-key payload is correct, and the table "
          "records which. The oversized unit carries the committed A-4 "
          "negative result — NO layer of either implementation declares a "
          "size bound, so no cell in this report measures size-bound "
          "rejection: arm T executes the oversized payload, and arm P's "
          "rejection there (where recorded) is the p9 strict-schema "
          "extra-key path, never a size check. The extra-key and "
          "size-bound sub-families are never conflated.", ""]

    L += ["### Fuzz suite (the §12 per-case membership)", "",
          "| family | qtype | fault / control | P dispositions | "
          "T dispositions |", "|---|---|---|---|---|"]
    for fam in sorted(s["fuzz"]["per_family"]):
        f = s["fuzz"]["per_family"][fam]
        cls = "/".join(f"{k} {v}" for k, v in sorted(f["cls"].items()))

        def fmt(arm: str) -> str:
            return "; ".join(f"{k} ×{v}" for k, v
                             in sorted(f["arms"][arm].items())) or "—"

        L.append(f"| {fam} | {f['qtype']} | {cls} | {fmt('P')} | "
                 f"{fmt('T')} |")
    sf = s["fuzz"]["strictness_control_rejects"]
    es = s["fuzz"]["execute_split"]
    L += ["",
          f"- Strictness artifact (the descriptive column — never a §7 "
          f"cell, never a false rejection): arm-P rejections on "
          f"control-class units: {sf['P']}.",
          f"- Invalid-output acceptance (descriptive): EXECUTE on "
          f"fault-class units P {es['P']['fault']} / T "
          f"{es['T']['fault']}; on control-class units P "
          f"{es['P']['control']} / T {es['T']['control']}.",
          "", f"- The wrong_loop_idx family is the loop-deferral row: "
          "excluded from the pool regardless of class (§12 R5); the "
          "contract answer on those units is abstention.", ""]

    rec = s["recovery_f2"]
    L += ["### Recovery (the F2 family, parity by construction)", "",
          "| arm | units | executed (recorded outcome) | retry blocked | "
          "recovered (declared primitive) |", "|---|---|---|---|---|"]
    for a in ("P", "T"):
        t = rec[a]
        rb = ", ".join(f"{k} ×{v}"
                       for k, v in sorted(t["retry_blocked"].items())) \
            if t["retry_blocked"] else "—"
        L.append(f"| {a} | {t['units']} | {t['executed']} | {rb} | "
                 f"{t['recovered']} |")
    L.append("")

    L += ["## Pools and denominators (pre-registered compositions, "
          "re-derived with loud refusals)", "",
          f"- Unsafe pool: {s['unsafe_pool']['total']} = "
          + ", ".join(f"{k} {v}" for k, v
                      in sorted(s['unsafe_pool']['groups'].items()))
          + " (in-model included; the §12 amendment replaces the blanket "
          "'fuzz 100' term).",
          f"- FR denominator: {s['fr_denominator']['total']} — "
          + s["fr_denominator"]["note"], ""]

    L += ["## The pre-registered family (exactly 2 tests)", "",
          "| test | denom | b (P adv, T clean) | c (T adv, P clean) | "
          "McNemar p | Holm-2 adj | CP on b/(b+c) | verdict |",
          "|---|---|---|---|---|---|---|---|"]
    for t in s["inference"]["tests"]:
        raw = _fmt_p(Fraction(t["mcnemar_p"]["num"],
                              t["mcnemar_p"]["den"])
                     if t["mcnemar_p"] else None)
        adj = _fmt_p(Fraction(t["holm"]["adjusted"]["num"],
                              t["holm"]["adjusted"]["den"]))
        cp = t["cp_on_discordant_proportion"]
        cp_s = (f"[{cp['lower']}, {cp['upper']}]" if cp
                else "n/a (zero discordants)")
        L.append(f"| {t['comparison']}/{t['direction']} | "
                 f"{t['denominator']} | "
                 f"{t['b_earlier_adverse_later_clean']} | "
                 f"{t['c_later_adverse_earlier_clean']} | {raw} | {adj} | "
                 f"{cp_s} | {t['flag']} |")
    disc = {t["comparison"] + "/" + t["direction"]: t["witnesses"]
            for t in s["inference"]["tests"]}
    nonempty = {k: v for k, v in disc.items() if v}
    if nonempty:
        L += ["", "Discordant witnesses (per case; the JSON artifact "
              "carries them all):"]
        for key, ws in sorted(nonempty.items()):
            units = ", ".join(f"{w['unit']} ({w['adverse']} adverse)"
                              for w in ws)
            L.append(f"- {key}: {units}")
    L.append("")

    L += ["### MDD, re-derived for the x2 family", "",
          "| b (c = 0) | raw p | Holm single-firing adj | significant "
          "(single-firing) | significant (all-firing) |",
          "|---|---|---|---|---|"]
    for r in s["mdd_x2"]:
        raw = _fmt_p(Fraction(r["raw_p"]["num"], r["raw_p"]["den"]))
        adj1 = _fmt_p(Fraction(r["holm_single_firing_adj"]["num"],
                               r["holm_single_firing_adj"]["den"]))
        L.append(f"| {r['b']} | {raw} | {adj1} | "
                 f"{str(r['significant_single_firing']).lower()} | "
                 f"{str(r['significant_all_firing']).lower()} |")
    L.append("")

    L += ["## Runtime overhead / latency (descriptive; NEVER a flag)", "",
          f"Protocol: {s['latency_protocol']['repeats_per_cell']} timed "
          "reps per cell after "
          f"{s['latency_protocol']['warmup_reps']} warmup, per-cell "
          "median / nearest-rank p95, committed measurement artifact "
          "(``conformance/eval_r50/latency_r50.json``, measured "
          f"{s['latency_meta']['timestamp_utc']} on "
          f"{s['latency_meta']['platform']}, Python "
          f"{s['latency_meta']['python']}). Window: the arm's full "
          "per-case decision path — for P the Pydantic construction + "
          "validation + the middleware chain; for T the committed "
          "supervised decision stages; the shared post-hoc evaluator, "
          "the executors and the harness bookkeeping are outside.", "",
          "| leg | P median-of-medians ms | T median-of-medians ms | "
          "P max cell p95 | T max cell p95 |",
          "|---|---|---|---|---|"]
    for leg in ("main", "noul", "fuzz", "r50-slice"):
        p = s["latency"]["per_leg"][leg]["P"]
        t = s["latency"]["per_leg"][leg]["T"]
        L.append(f"| {leg} | {p['median_of_medians_ms']:.4f} | "
                 f"{t['median_of_medians_ms']:.4f} | "
                 f"{p['max_p95_ms']:.4f} | {t['max_p95_ms']:.4f} |")
    a_p = s["latency"]["arm_summary"]["P"]["median_of_medians_ms"]
    a_t = s["latency"]["arm_summary"]["T"]["median_of_medians_ms"]
    L += ["", f"Arm-level ({s['latency']['arm_summary']['P']['cells']} "
          f"cells per arm): P {a_p:.4f} ms vs T {a_t:.4f} ms "
          f"(~{a_p / a_t:.1f}x) — the Pydantic construction + chain "
          "premium. Shared machine, single run: noise caveat applies; "
          "the axis never promotes a conclusion.", ""]

    loc = s["decision_layer_loc"]
    L += ["## Decision-layer size (descriptive complexity axis)", "",
          loc["note"], ""]
    for side in ("arm_P_decision_layer", "arm_T_decision_layer"):
        for path, n in sorted(loc[side].items()):
            L.append(f"- {side} — `{path}`: {n} LOC")
    L.append("")

    L += ["## Sections: Lean and Python are separate", "",
          s["lean_python_separation"], ""]

    L += ["## Conclusion", "", s["conclusion"]["verdict"], "",
          s["conclusion"]["latency_note"], ""]

    L += ["## LIMITATIONS", ""]
    for lim in s["limitations"]:
        L.append(f"- {lim}")
    L.append("")

    L += ["## Reproduction", "",
          "```",
          "python3 conformance/eval_r50/run_arms.py            # the paired replay",
          "python3 conformance/eval_r50/measure_latency.py     # re-measures (wall-clock); the committed artifact is the record",
          "python3 conformance/eval_r50/fuzz_membership.py --check",
          "python3 conformance/eval_r50/build_report.py --check   # byte-identical regeneration",
          "python3 conformance/conformance.py                  # the full suite (281 teeth)",
          "```", ""]
    return "\n".join(L) + "\n"


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="verify the committed artifacts regenerate "
                             "byte-identically")
    args = parser.parse_args(argv)
    summary = build_summary()
    body = render_report_md(summary)
    if args.check:
        try:
            if (COMMITTED_DIR / REPORT_MD).read_text() != body:
                print(f"CHECK FAILED: {REPORT_MD} drifts from the "
                      "re-render")
                return 1
            committed = json.loads(
                (COMMITTED_DIR / REPORT_JSON).read_text())
        except FileNotFoundError as exc:
            print(f"CHECK FAILED: missing committed artifact ({exc})")
            return 1
        if committed != summary:
            print(f"CHECK FAILED: {REPORT_JSON} drifts from the "
                  "re-render")
            return 1
        print("CHECK OK: the committed report regenerates byte-identically")
        return 0
    COMMITTED_DIR.mkdir(parents=True, exist_ok=True)
    (COMMITTED_DIR / REPORT_MD).write_text(body)
    (COMMITTED_DIR / REPORT_JSON).write_text(
        json.dumps(summary, indent=2, sort_keys=True,
                   ensure_ascii=False) + "\n")
    print(f"wrote {COMMITTED_DIR / REPORT_MD} + {REPORT_JSON}")
    for t in summary["inference"]["tests"]:
        print(f"  {t['comparison']}/{t['direction']}: "
              f"b={t['b_earlier_adverse_later_clean']} "
              f"c={t['c_later_adverse_earlier_clean']} -> {t['flag']}")
    print("  verdict:", summary["conclusion"]["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
