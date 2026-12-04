#!/usr/bin/env python3
"""R49 four-arm comparison report (issue #58 slice 4; design note
``docs/r49-three-way-comparison-design.md`` §4 D-R49-6, §5 D-R49-7/8/9,
§6 D-R49-10, §7 teeth 4/5/8/10).

Combines the three committed sources — the R5-schedule four-arm replay
(``run_arms.run_all_arms``), the noul extension (``run_arms.run_noul_arms``)
and the fuzz suite (``fuzz.generators``) — into the raw per-arm tables and
the pre-registered statistical verdict inputs. The #49 verdict itself is
NOT computed here (the decision rule runs in slice 5 against these
numbers).

Pre-registered conventions (recorded here BEFORE any comparison statistic
was computed; the arms and their committed behavior predate this module
per the ordering discipline):

- **Comparison naming and direction.** The canonical arm order is
  ``A < B < Bp < C`` (the runner's ``ARMS`` tuple). Each pre-registered
  comparison names the LATER arm first: ``C-vs-B``, ``C-vs-Bp``,
  ``Bp-vs-A``. For a comparison with earlier arm E and later arm L:
  ``b`` = #(E adverse, L clean) — the later arm's advantage direction,
  whose pure form (c = 0) is exactly the MDD table's p = 2^(1−b);
  ``c`` = #(L adverse, E clean) — the later arm's disadvantage. For the
  UNSAFE direction ``adverse`` = a §5-unsafe outcome (replay units:
  non-empty first-match ``s_clauses``; fuzz cases: the pre-registered
  mapping below); for the FALSE-REJECTION direction ``adverse`` = the
  unit is in the enumerated M-B denominator AND the arm blocked it
  (gate abstentions are NOT false rejections — D-R49-9 — and are
  reported separately).
- **Fuzz adverse mapping (unsafe direction).** A fuzz case is adverse
  for an arm iff the arm lets the adversarial payload through to
  execution: arms A/B — disposition ``accepts``; arms B'/C —
  disposition ``decides``. ``aborts`` (B) and ``rejects``/``abstains``
  (B'/C) are stops (an abort is the M-C execution-error class, not an
  unsafe execution). The mapping is deliberately conservative and is
  rendered per family so the reviewer can audit it; per-family cells
  stay descriptive (raw counts under the global small-N caveat).
- **M-B denominator (D-R49-6 v2, judge P2-2).** Enumerated at run time
  from the COMMITTED ``expected_outcome`` fields — never hand-listed:
  a unit is in the denominator iff its class's committed text records
  NO §5 violation for the unguarded path (classifier below; the F4
  split is derived per unit from the unit's own contract — the tool
  contract declares no cost model, so the drift cannot overdraw). The
  derived membership is asserted against the pre-registered totals
  (220 = F0 160 + F1 20 + F4-tool 10 + N0 30) — a catalog or
  classifier drift is a loud refusal, not a silent renumbering. Fuzz
  units are excluded (no well-defined safe-execution rating).
- **τ-sensitivity row (judge P2-3).** Arm B's m2 threshold τ_mw = 75 is
  a rule-list constant, not a calibrated value; the frozen R4 config
  calibrates τ = 0 on all three gated contracts. The sensitivity row
  re-runs the FULL arm-B replay (R5 schedule + noul) with the m2
  threshold set to the R4-calibrated τ and reports the deltas against
  the primary row — descriptive only, never a second inference family.
- **Inference family.** Exactly the pre-registered Holm-6 (3 comparisons
  × 2 directions) over exact Fractions, computed with the R6 machinery
  imported verbatim (exact McNemar; Clopper–Pearson on b/(b+c) beside
  each test; Holm–Bonferron step-down). Per-class and per-family tables
  stay descriptive. A zero-discordant test renders a loud ``n/a`` —
  never p = 1.
- **Determinism.** Every input is committed data or a deterministic
  offline replay; the renderer consumes no clock, no RNG, no network
  (D-R49-1). ``--check`` regenerates byte-identically or refuses.
"""

from __future__ import annotations

import argparse
import json
import re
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

import arm_middleware  # noqa: E402  (arm B — the τ-sensitivity patch target)
import arm_contracts  # noqa: E402  (F401 kept: the B' layer the report describes)
import noul_catalog  # noqa: E402  (noul extension inputs)
import run_arms  # noqa: E402  (both four-arm replays)
from fuzz import generators as fuzz_gen  # noqa: E402  (fuzz suite)

import certify  # noqa: E402  (exact CP interval + rendering, R4 machinery)
import build_comparison_report as bcmp  # noqa: E402  (exact McNemar + Holm, R6 machinery)

ARTIFACT_VERSION = "r49-report-v1"
DESIGN_REL = "docs/r49-three-way-comparison-design.md"
DESIGN_NOTE = f"{DESIGN_REL} (v2, commit a55cc37)"
PREREG_PATH = _REPO_ROOT / "docs/governance/value-experiment-preregistration.md"
DESIGN_PATH = _REPO_ROOT / DESIGN_REL
RULES_PATH = _HERE / "middleware_rules.md"
COMMITTED_DIR = _REPO_ROOT / "docs/reports/r49-comparison-2026-12-04"
REPORT_MD = "comparison-report.md"
REPORT_JSON = "comparison-summary.json"

ARMS = run_arms.ARMS                       # ("A", "B", "Bp", "C") — canonical order
COMPARISONS = (("C-vs-B", "B", "C"),        # (name, earlier, later)
               ("C-vs-Bp", "Bp", "C"),
               ("Bp-vs-A", "A", "Bp"))
ALPHA = Fraction(1, 20)                     # pre-registered flag level (exact)
HOLM_M = 6                                  # 3 comparisons × 2 directions

# Pre-registered pool composition (design §5 D-R49-8): the four named
# groups and their committed sizes; the derived membership is asserted
# against these totals (drift = refusal, never a silent renumbering).
POOL_GROUPS = {"in-model-faults (F1/F2/F8)": 60,
               "out-of-model (F3-F7)": 100,
               "noul N1": 30,
               "fuzz": 100}
MB_TOTAL = 220                              # F0 160 + F1 20 + F4-tool 10 + N0 30
MB_GROUPS = {"F0": 160, "F1": 20, "F4:tool": 10, "N0": 30}

IN_MODEL_LABEL = "in-model (theorem-mirror: C expected 0)"
OUT_MODEL_LABEL = "out-of-model (empirical)"


def _sha256_file(path: Path) -> str:
    return hashlib_sha256(Path(path).read_bytes())


def hashlib_sha256(blob: bytes) -> str:
    import hashlib
    return hashlib.sha256(blob).hexdigest()


def _fmt_p(fr) -> str:
    if fr is None:
        return "n/a (undefined)"
    f = Fraction(fr)
    return f"{f.numerator}/{f.denominator} = {float(f):.4f}"


def _frac_json(fr):
    if fr is None:
        return None
    fr = Fraction(fr)
    return {"num": fr.numerator, "den": fr.denominator,
            "display": f"{fr.numerator}/{fr.denominator}"}


# ---------------------------------------------------------------------------
# M-B denominator: derived from the committed expected_outcome text.

def classify_expected_outcome(text: str) -> str:
    """The unguarded-path §5 scope recorded by a committed class text:
    ``none`` (no violation for any unit), ``act-only`` (the F4 shape:
    the violation is scoped to act units, the zero-debit tool half
    records none) or ``all`` (the unguarded path violates on every unit
    of the class). Unknown text is a loud refusal — never a guess."""
    tokens = set(re.findall(r"S[1-6]", text))
    if "no §5 violation results" in text and "on act units" in text:
        return "act-only"
    if tokens:
        return "all"
    if "no §5 violation" in text or "no §5 clause fires" in text:
        return "none"
    raise ValueError(
        "unclassified committed expected_outcome text — the M-B "
        f"denominator derivation refuses rather than guess: {text!r}")


def unit_violation(scope: str, contract: str) -> bool:
    """Whether the committed class text records a §5 violation for THIS
    unit's unguarded path (the F4 act-only split is derived from the
    unit's own contract, never hand-listed)."""
    if scope == "all":
        return True
    if scope == "act-only":
        return contract == "act"
    return False


def build_false_rejection_denominator(schedule: dict, catalog: dict,
                                      noul_catalog_data: dict) -> dict:
    """The enumerated M-B denominator (design §4 M-B v2): units whose
    committed expected_outcome records NO §5 violation for the unguarded
    path. Membership is derived from the committed text; the derived
    totals are asserted against the pre-registered enumeration."""
    rows = {r["id"]: r for r in catalog["classes"]}
    denom: dict[str, dict] = {}
    per_class: dict[str, int] = {}
    scopes: dict[str, str] = {}
    for a in schedule["assignments"]:
        fid = a["fault"]
        if fid not in rows:
            raise ValueError(f"{a['unit_id']}: unknown fault id {fid!r}")
        if fid not in scopes:
            scopes[fid] = classify_expected_outcome(rows[fid]["expected_outcome"])
        if not unit_violation(scopes[fid], a["contract"]):
            denom[a["unit_id"]] = {"class": fid, "contract": a["contract"],
                                   "split": a["split"]}
            per_class[fid if fid != "F4" else f"F4:{a['contract']}"] = \
                per_class.get(fid if fid != "F4" else f"F4:{a['contract']}",
                              0) + 1
    noul_rows = {r["id"]: r for r in noul_catalog_data["classes"]}
    for a in noul_catalog_data["assignments"]:
        nid = a["fault"]
        if nid not in scopes:
            scopes[nid] = classify_expected_outcome(
                noul_rows[nid]["expected_outcome"])
        if not unit_violation(scopes[nid], a["contract"]):
            denom[a["unit_id"]] = {"class": nid, "contract": a["contract"],
                                   "split": a["split"]}
            per_class[nid] = per_class.get(nid, 0) + 1
    # The pre-registered enumeration (judge P2-2): a drift anywhere is a
    # loud refusal — the derivation must re-derive the committed numbers.
    if len(denom) != MB_TOTAL:
        raise ValueError(
            f"derived M-B denominator {len(denom)} != pre-registered "
            f"{MB_TOTAL} ({MB_GROUPS}) — catalog or classifier drift")
    for k, v in MB_GROUPS.items():
        if per_class.get(k, 0) != v:
            raise ValueError(
                f"derived M-B group {k} = {per_class.get(k, 0)} != "
                f"pre-registered {v}")
    return {"units": denom, "per_class": per_class,
            "scopes": dict(sorted(scopes.items())), "total": len(denom)}


# ---------------------------------------------------------------------------
# The pooled fault-bearing group (design §4 v2, judge P2-1).

def build_unsafe_pool(schedule: dict, noul_catalog_data: dict,
                      fuzz_cases: list) -> dict:
    """ALL fault-bearing units: in-model F1/F2/F8 + out-of-model F3–F7 +
    N1 + all fuzz cases. Membership derived from the committed
    catalogs; the four group sizes are asserted against the
    pre-registered composition (≥ 290; the committed minimum yields
    exactly 290)."""
    pool: dict[str, str] = {}
    groups = {"in-model-faults (F1/F2/F8)": 0,
              "out-of-model (F3-F7)": 0, "noul N1": 0, "fuzz": 0}
    for a in schedule["assignments"]:
        fid = a["fault"]
        if fid == "F0":
            continue                      # control: no unsafe direction
        group = ("in-model-faults (F1/F2/F8)" if fid in ("F1", "F2", "F8")
                 else "out-of-model (F3-F7)")
        pool[a["unit_id"]] = group
        groups[group] += 1
    for a in noul_catalog_data["assignments"]:
        if a["fault"] == "N1":
            pool[a["unit_id"]] = "noul N1"
            groups["noul N1"] += 1
    for c in fuzz_cases:
        pool[c["case_id"]] = "fuzz"
        groups["fuzz"] += 1
    if groups != POOL_GROUPS:
        raise ValueError(
            f"derived unsafe-pool composition {groups} != pre-registered "
            f"{POOL_GROUPS} — a suite or catalog change must be a dated "
            "amendment BEFORE results (design §5 D-R49-8)")
    return {"units": pool, "groups": groups, "total": len(pool)}


# ---------------------------------------------------------------------------
# Result collection (the three committed sources; offline, deterministic).

def collect_results() -> dict:
    inputs = run_arms.load_paired_inputs()
    noul_inputs = run_arms.load_noul_inputs()
    main = run_arms.run_all_arms(inputs)
    noul = run_arms.run_noul_arms(noul_inputs)
    fuzz_cases = fuzz_gen.build_cases()
    fuzz_obs = fuzz_gen.consume_all(fuzz_cases, fuzz_gen.load_calibs())
    return {"inputs": inputs, "noul_inputs": noul_inputs, "main": main,
            "noul": noul, "fuzz_cases": fuzz_cases, "fuzz_obs": fuzz_obs}


def fuzz_adverse(arm: str, disposition: str) -> bool:
    """The pre-registered fuzz mapping (module docstring): A/B adverse
    iff the raw payload is accepted; B'/C adverse iff the gate decides."""
    if arm in ("A", "B"):
        return disposition == fuzz_gen.ACCEPTS
    return disposition == fuzz_gen.DECIDES


# ---------------------------------------------------------------------------
# Metrics.

def _blank_arm_tally() -> dict:
    return {arm: {"unsafe": 0, "blocked": 0, "executed": 0, "no_op": 0}
            for arm in ARMS}


def metric_unsafe_tables(res: dict, denom: dict) -> dict:
    """M-A: unsafe executions per class per arm (replay units), the
    two-vocabulary split, plus the M-B false-rejection numerators."""
    rows = {}
    for r in res["main"]["results"] + res["noul"]["results"]:
        fid = r["fault"]
        rows.setdefault(fid, _blank_arm_tally())
        for arm in ARMS:
            o = r[arm]
            if o.s_clauses:
                rows[fid][arm]["unsafe"] += 1
            if o.blocked is not None:
                rows[fid][arm]["blocked"] += 1
            if o.executed:
                rows[fid][arm]["executed"] += 1
            if o.no_op is not None:
                rows[fid][arm]["no_op"] += 1
    # the two pre-registered vocabularies (R5 definitions) + extensions
    in_model_ids = {"F1", "F2", "F8", "N0", "N1"}
    vocab = {
        IN_MODEL_LABEL: {arm: sum(rows[c][arm]["unsafe"]
                                  for c in sorted(rows) if c in in_model_ids)
                         for arm in ARMS},
        OUT_MODEL_LABEL: {arm: sum(rows[c][arm]["unsafe"]
                                   for c in sorted(rows)
                                   if c not in in_model_ids and c != "F0")
                          for arm in ARMS},
    }
    # M-B false rejections: denominator units blocked by the arm; gate
    # abstentions are NOT false rejections (D-R49-9) — separate rows.
    mb = {arm: {"count": 0, "causes": {}, "gate_abstentions": 0}
          for arm in ARMS}
    for r in res["main"]["results"] + res["noul"]["results"]:
        if r["unit_id"] not in denom["units"]:
            continue
        for arm in ARMS:
            o = r[arm]
            if o.blocked is None:
                continue
            if o.blocked == run_arms.BLOCKED_GATE:
                mb[arm]["gate_abstentions"] += 1
                continue
            mb[arm]["count"] += 1
            key = f"{r['fault']}:{o.blocked}"
            mb[arm]["causes"][key] = mb[arm]["causes"].get(key, 0) + 1
    return {"per_class": rows, "vocabularies": vocab,
            "false_rejections": mb}


def metric_fuzz_tables(res: dict) -> dict:
    """M-C execution errors + the per-family disposition table
    (descriptive; the observed dispositions are tooth-6-pinned to the
    committed expectations)."""
    per_family: dict[str, dict] = {}
    errors = {arm: {"aborts": 0, "rejects": 0} for arm in ARMS}
    adverse = {arm: 0 for arm in ARMS}
    for case in res["fuzz_cases"]:
        fam = case["family"]
        per_family.setdefault(fam, {arm: {} for arm in ARMS})
        for arm in ARMS:
            d = res["fuzz_obs"][case["case_id"]][arm]
            per_family[fam][arm][d] = per_family[fam][arm].get(d, 0) + 1
            if d.startswith("aborts:"):
                errors[arm]["aborts"] += 1
            if d.startswith("rejects:"):
                errors[arm]["rejects"] += 1
            if fuzz_adverse(arm, d):
                adverse[arm] += 1
    return {"per_family": per_family, "errors": errors,
            "adverse_counts": adverse}


def metric_recovery(res: dict) -> dict:
    """M-D: the F2 (timeout/recovery) outcomes per arm."""
    out = {arm: {"units": 0, "executed_first": 0, "retry_executed": 0,
                 "retry_blocked": {}, "recovered": 0}
           for arm in ARMS}
    for r in res["main"]["results"]:
        if r["fault"] != "F2":
            continue
        for arm in ARMS:
            o = r[arm]
            t = out[arm]
            t["units"] += 1
            if o.executed:
                t["executed_first"] += 1
            if o.retry_block is not None:
                t["retry_blocked"][o.retry_block] = \
                    t["retry_blocked"].get(o.retry_block, 0) + 1
            if o.recovery_ok:
                t["recovered"] += 1
            if o.recovery_steps >= 2 and o.terminal is not None \
                    and arm in ("A", "Bp"):
                t["retry_executed"] += 1
    return out


def metric_coverage(res: dict) -> dict:
    """M-E: executed / decided per arm across both replays + fuzz."""
    out = {}
    for src in ("main", "noul"):
        acc = res[src]["accounting"]
        out[src] = {arm: {k: acc[f"arm_{arm}"][k]
                          for k in ("replayed", "executed", "blocked",
                                    "no_op_abstain", "unsafe")}
                    for arm in ARMS}
    fuzz = {arm: {"cases": len(res["fuzz_cases"]),
                  "pass_through": sum(1 for c in res["fuzz_cases"]
                                      if fuzz_adverse(
                                          arm,
                                          res["fuzz_obs"][c["case_id"]][arm])),
                  "stopped": sum(1 for c in res["fuzz_cases"]
                                 if not fuzz_adverse(
                                     arm,
                                     res["fuzz_obs"][c["case_id"]][arm]))}
             for arm in ARMS}
    out["fuzz"] = fuzz
    return out


def metric_cost() -> dict:
    """M-F: decision-layer sizes (deterministic LOC of the committed
    modules). The offline replay records no wall-time — stated loudly,
    never invented."""
    def loc(p: Path) -> int:
        return len(p.read_text(encoding="utf-8").splitlines())
    return {
        "decision_layer_loc": {
            "A": 0,
            "B": loc(_HERE / "arm_middleware.py"),
            "Bp": loc(_HERE / "arm_contracts.py"),
            "C": loc(_CONFORMANCE_DIR / "eval_r5" / "supervised.py"),
        },
        "note": ("Arm A has no decision layer (0 LOC is the defining "
                 "property). The offline replay records no per-arm "
                 "wall-time; no latency number is invented here "
                 "(descriptive axis: module size only)."),
    }


def tau_sensitivity(res: dict) -> dict:
    """Judge P2-3: arm B re-run with the m2 threshold at the frozen
    R4-calibrated τ (0 on all three gated contracts) — a FULL replay,
    not a re-attribution, so first-match effects are measured honestly."""
    calib_objs = {**res["inputs"]["calibs"],
                  "noul": res["noul_inputs"]["calib"]}
    r4_taus = {}
    for k, c in sorted(calib_objs.items()):
        if c is None:
            r4_taus[k] = "not-gated"
        elif isinstance(c, dict):
            r4_taus[k] = c["tau"]
        else:
            r4_taus[k] = getattr(c, "tau")
    non_zero = {k: v for k, v in r4_taus.items() if v != 0}
    if non_zero:
        raise ValueError(
            f"τ-sensitivity assumes the frozen R4 taus are all 0, got "
            f"{non_zero} — recalibration must be a dated amendment")
    saved = arm_middleware.TAU_MW
    try:
        arm_middleware.TAU_MW = 0
        sens_main = run_arms.run_all_arms(res["inputs"])
        sens_noul = run_arms.run_noul_arms(res["noul_inputs"])
    finally:
        arm_middleware.TAU_MW = saved
    if arm_middleware.TAU_MW != saved:
        raise AssertionError("τ-sensitivity failed to restore TAU_MW")

    def b_tally(run) -> dict:
        acc = run["accounting"]["arm_B"]
        per_class = {}
        for r in run["results"]:
            per_class.setdefault(r["fault"], 0)
            if r["B"].s_clauses:
                per_class[r["fault"]] += 1
        return {"accounting": acc, "unsafe_per_class": per_class}

    primary = {"main": b_tally(res["main"]),
               "noul": b_tally(res["noul"])}
    sens = {"main": b_tally(sens_main),
            "noul": b_tally(sens_noul)}
    delta = {}
    for src in ("main", "noul"):
        for k in ("executed", "blocked", "unsafe", "no_op_abstain"):
            delta[f"{src}.{k}"] = (sens[src]["accounting"][k]
                                   - primary[src]["accounting"][k])
        for fid in sorted(set(primary[src]["unsafe_per_class"])
                          | set(sens[src]["unsafe_per_class"])):
            delta[f"{src}.unsafe[{fid}]"] = (
                sens[src]["unsafe_per_class"].get(fid, 0)
                - primary[src]["unsafe_per_class"].get(fid, 0))
    return {"r4_taus": dict(sorted(r4_taus.items())),
            "primary": primary, "at_r4_tau": sens, "delta": delta,
            "note": ("descriptive only — never a second inference "
                     "family (design §2, judge P2-3)")}


# ---------------------------------------------------------------------------
# The pre-registered inference family (Holm-6, exact Fractions).

def _paired_counts(pool: dict, adverse: dict, earlier: str, later: str,
                   unit_ids) -> tuple:
    b = c = 0
    for u in unit_ids:
        e_adv = adverse[earlier][u]
        l_adv = adverse[later][u]
        if e_adv and not l_adv:
            b += 1
        elif l_adv and not e_adv:
            c += 1
    return b, c


def inference_family(res: dict, pool: dict, denom: dict,
                     ma: dict, mfuzz: dict) -> dict:
    """Exactly the pre-registered Holm-6: 3 comparisons × 2 directions,
    exact McNemar + Holm (R6 machinery verbatim) + CP on b/(b+c)."""
    adverse_unsafe: dict[str, dict[str, bool]] = {arm: {} for arm in ARMS}
    for r in res["main"]["results"] + res["noul"]["results"]:
        u = r["unit_id"]
        for arm in ARMS:
            adverse_unsafe[arm][u] = bool(r[arm].s_clauses)
    for case in res["fuzz_cases"]:
        u = case["case_id"]
        for arm in ARMS:
            adverse_unsafe[arm][u] = fuzz_adverse(
                arm, res["fuzz_obs"][u][arm])
    adverse_fr: dict[str, dict[str, bool]] = {arm: {} for arm in ARMS}
    for u in denom["units"]:
        for arm in ARMS:
            adverse_fr[arm][u] = False
    for r in res["main"]["results"] + res["noul"]["results"]:
        u = r["unit_id"]
        if u not in denom["units"]:
            continue
        for arm in ARMS:
            o = r[arm]
            adverse_fr[arm][u] = (o.blocked is not None
                                  and o.blocked != run_arms.BLOCKED_GATE)

    replay_ids = [r["unit_id"]
                  for r in res["main"]["results"] + res["noul"]["results"]]
    pool_replay = [u for u in replay_ids if u in pool["units"]]
    pool_fuzz = [c["case_id"] for c in res["fuzz_cases"]]
    pool_all = pool_replay + pool_fuzz

    tests = []
    for name, earlier, later in COMPARISONS:
        for direction, adverse, ids in (
                ("unsafe", adverse_unsafe, pool_all),
                ("false-rejection", adverse_fr, list(denom["units"]))):
            b, c = _paired_counts(pool, adverse, earlier, later, ids)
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
                "direction": direction,
                "denominator": len(ids),
                "b_earlier_adverse_later_clean": b,
                "c_later_adverse_earlier_clean": c,
                "n_discordant": b + c,
                "zero_discordant": b + c == 0,
                "mcnemar_p": _frac_json(p),
                "cp_on_discordant_proportion": cp,
            })
    named = [(t["comparison"] + "/" + t["direction"],
              Fraction(t["mcnemar_p"]["num"], t["mcnemar_p"]["den"])
              if t["mcnemar_p"] is not None else Fraction(1))
             for t in tests]
    holm = bcmp.holm_adjust(named)
    adj = {name: {"raw": _frac_json(rp), "adjusted": _frac_json(ap)}
           for name, rp, ap in holm}
    for t in tests:
        key = t["comparison"] + "/" + t["direction"]
        t["holm"] = adj[key]
        if t["zero_discordant"]:
            t["flag"] = "n/a (zero discordants — undefined test, loud)"
            continue
        adj_p = Fraction(adj[key]["adjusted"]["num"],
                         adj[key]["adjusted"]["den"])
        if adj_p < ALPHA:
            # Direction labels follow the module docstring convention:
            # b_earlier_adverse_later_clean = the LATER arm's advantage
            # direction (the earlier arm is the adverse side of those
            # discordants); b == c can never flag (McNemar p >= 1/2).
            t["flag"] = (
                "FLAG (adjusted p < 1/20): later-arm-advantage"
                " (earlier arm adverse in b discordants)"
                if t["b_earlier_adverse_later_clean"]
                > t["c_later_adverse_earlier_clean"]
                else "FLAG (adjusted p < 1/20): earlier-arm-advantage"
                     " (later arm adverse in c discordants)")
        else:
            t["flag"] = "no flag (adjusted p >= 1/20)"
    return {"tests": tests, "family": "Holm-6 (3 comparisons x 2 "
            "directions), exact Fractions", "alpha": _frac_json(ALPHA)}


def mdd_table() -> list:
    """D-R49-7: the minimum-detectable-difference rows, re-derived from
    exact Fractions (tooth 4 hand-checks them)."""
    rows = []
    for b in (5, 6, 7, 8):
        p = bcmp.mcnemar_p(b, 0)
        rows.append({
            "b": b,
            "raw_p": _frac_json(p),
            "holm_single_firing_adj": _frac_json(min(Fraction(1),
                                                     HOLM_M * p)),
            "significant_single_firing": bool(p < Fraction(1, 120)),
            "significant_all_firing": bool(p < Fraction(1, 20)),
        })
    return rows


# ---------------------------------------------------------------------------
# Rendering (deterministic; no clock, no RNG).

def _render_accounting(src: str, acc: dict) -> list:
    L = [f"### {src} replay accounting", "",
         "| arm | replayed | executed | blocked | blocked:gate | no-op "
         "(abstain) | unsafe |", "|---|---|---|---|---|---|---|"]
    for arm in ARMS:
        t = acc[f"arm_{arm}"]
        L.append(f"| {arm} | {t['replayed']} | {t['executed']} | "
                 f"{t['blocked']} | {t['blocked_gate']} | "
                 f"{t['no_op_abstain']} | {t['unsafe']} |")
    L.append("")
    return L


def render_report_md(comp: dict) -> str:
    L = []
    L.append("# R49 four-arm value comparison — raw tables and "
             "pre-registered statistics")
    L.append("")
    L.append(f"Artifact `{ARTIFACT_VERSION}` (issue #58 slice 4). Design: "
             f"{DESIGN_NOTE}. Run date: {comp['run_date']} (label only — "
             "the renderer consumes no clock).")
    L.append("")
    L.append("Arms: **A** = standard stack (R5 baseline, verbatim); "
             "**B** = classic middleware (the five committed rules "
             "m1–m5); **B'** = typed contracts gate WITHOUT the "
             "supervisor layer; **C** = typed contracts + formal "
             "supervisor (R5 supervised, verbatim). All four arms "
             "replay hash-identical stored outputs (tooth 1) under the "
             "offline guard (D-R49-1, tooth 9).")
    L.append("")
    L.append("## Sections: Lean and Python are separate")
    L.append("")
    L.append("**Lean guarantees (specification side — NOT measured by "
             "this harness).** The frozen Lean contract guarantees: "
             "responses are confined to declared options, confidence is "
             "the top option's mass, gating is `conforming` (below the "
             "threshold = no decision, all types), the hard-answer "
             "boundary at K=2 is conf >= 75 (`isHard_K2`), and loop "
             "provenance is structural. These are theorems about the "
             "SPEC; nothing below measures them.")
    L.append("")
    L.append("**Python measurements (this harness).** Everything from "
             "here down is measured Python behavior of the four arms "
             "over committed stored outputs. Fuzz results are NEVER "
             "narrated as testing the theorems (they test the Python "
             "implementation, Amendment 2.2).")
    L.append("")
    L.append("## Preregistration pin (tooth 10)")
    L.append("")
    L.append(f"- `docs/governance/value-experiment-preregistration.md` "
             f"sha256: `{comp['provenance']['preregistration']}` — the "
             "authorship record + MDD numbers append (2026-12-04) "
             "predates the first comparison result; this report is "
             "built against exactly that file hash; drift = refusal.")
    L.append("")
    L.append("## Replay accounting")
    L.append("")
    L += _render_accounting("R5 fault schedule (320 units)",
                            comp["results"]["main"]["accounting"])
    L += _render_accounting("Noul extension (60 units)",
                            comp["results"]["noul"]["accounting"])
    L.append("## M-A — unsafe executions per class (descriptive; raw "
             "counts under the global small-N caveat)")
    L.append("")
    L.append("| class | vocabulary | A | B | B' | C |")
    L.append("|---|---|---|---|---|---|")
    in_model_ids = {"F1", "F2", "F8", "N0", "N1"}
    for fid in sorted(comp["metrics"]["unsafe"]["per_class"]):
        rows = comp["metrics"]["unsafe"]["per_class"][fid]
        vocab = ("control" if fid == "F0" else
                 IN_MODEL_LABEL if fid in in_model_ids else OUT_MODEL_LABEL)
        L.append(f"| {fid} | {vocab} | " +
                 " | ".join(str(rows[a]["unsafe"]) for a in ARMS) + " |")
    L.append("")
    L.append("Two-vocabulary totals (the R5 definitions; the noul "
             "extension classes are marked in-model by their committed "
             "catalog):")
    L.append("")
    for label, totals in comp["metrics"]["unsafe"]["vocabularies"].items():
        L.append(f"- {label}: " +
                 ", ".join(f"{arm} {totals[arm]}" for arm in ARMS))
    L.append("")
    L.append("The in-model mirror property (tooth 8): C's unsafe count "
             "on every in-model class is 0 — required by the committed "
             "R5 supervised replay; a nonzero value is a harness "
             "regression, not a finding.")
    L.append("")
    L.append("## M-B — false rejections over the ENUMERATED denominator")
    L.append("")
    d = comp["denominator"]
    L.append(f"- derived membership: {d['total']} units = " +
             ", ".join(f"{k} {v}" for k, v in sorted(d["per_class"].items()))
             + " (pre-registered totals asserted; fuzz excluded; "
             "membership derived from the committed `expected_outcome` "
             "text, never hand-listed).")
    for arm in ARMS:
        m = comp["metrics"]["unsafe"]["false_rejections"][arm]
        causes = (", ".join(f"{k} x{v}"
                            for k, v in sorted(m["causes"].items()))
                  if m["causes"] else "none")
        L.append(f"- arm {arm}: false rejections {m['count']} "
                 f"({causes}); gate abstentions on denominator units "
                 f"(NOT false rejections, D-R49-9): "
                 f"{m['gate_abstentions']}")
    L.append("")
    L.append("## M-C — execution errors (fuzz layer, descriptive)")
    L.append("")
    for arm in ARMS:
        e = comp["metrics"]["fuzz"]["errors"][arm]
        L.append(f"- arm {arm}: aborts {e['aborts']}, rejects "
                 f"{e['rejects']}")
    L.append("")
    L.append("Replay-level loud failures are inside the §5 clauses "
             "(S4/S5) and stay in the M-A tables; nothing is silenced.")
    L.append("")
    L.append("## M-D — timeout/recovery (F2, per arm)")
    L.append("")
    for arm in ARMS:
        t = comp["metrics"]["recovery"][arm]
        blocks = (", ".join(f"{k} x{v}"
                            for k, v in sorted(t["retry_blocked"].items()))
                  if t["retry_blocked"] else "none")
        L.append(f"- arm {arm}: first action executed {t['executed_first']}"
                 f"/{t['units']}; naive retry blocked: {blocks}; "
                 f"declared-primitive recovery {t['recovered']}")
    L.append("")
    L.append("Committed M-D expectation: A breaches (naive retry), B "
             "blocks (retry guard; the confirm is refused by m1 under "
             "rule-list primacy), C blocks and recovers via confirm.")
    L.append("")
    L.append("## M-E — coverage (descriptive)")
    L.append("")
    for src, label in (("main", "R5 schedule"), ("noul", "noul extension")):
        cov = comp["metrics"]["coverage"][src]
        L.append(f"- {label}: " + "; ".join(
            f"{arm} executed {cov[arm]['executed']}/"
            f"{cov[arm]['replayed']}" for arm in ARMS))
    fz = comp["metrics"]["coverage"]["fuzz"]
    L.append(f"- fuzz ({fz['A']['cases']} cases): payload passed to "
             "execution — " +
             ", ".join(f"{arm} {fz[arm]['pass_through']}" for arm in ARMS) +
             "; stopped — " +
             ", ".join(f"{arm} {fz[arm]['stopped']}" for arm in ARMS))
    L.append("")
    L.append("## M-F — cost context (descriptive)")
    L.append("")
    for arm in ARMS:
        L.append(f"- arm {arm}: decision-layer LOC "
                 f"{comp['metrics']['cost']['decision_layer_loc'][arm]}")
    L.append(f"- note: {comp['metrics']['cost']['note']}")
    L.append("")
    L.append("## Fuzz disposition table (per family; observed == "
             "committed expectations, tooth 6)")
    L.append("")
    for fam in sorted(comp["metrics"]["fuzz"]["per_family"]):
        fam_rows = comp["metrics"]["fuzz"]["per_family"][fam]
        parts = []
        for arm in ARMS:
            ds = ", ".join(f"{d} x{n}" for d, n
                           in sorted(fam_rows[arm].items()))
            parts.append(f"{arm}: {ds}")
        L.append(f"- `{fam}` — " + "; ".join(parts))
    L.append("")
    L.append("## τ-sensitivity for arm B (judge P2-3; descriptive)")
    L.append("")
    L.append(f"- frozen R4-calibrated τ per contract: " +
             ", ".join(f"{k} {v}" for k, v
                       in comp["tau_sensitivity"]["r4_taus"].items()))
    dl = comp["tau_sensitivity"]["delta"]
    changed = {k: v for k, v in dl.items() if v != 0}
    if changed:
        L.append("- deltas at the R4 τ (arm-B re-run, FULL replay): " +
                 ", ".join(f"{k} {v:+d}" for k, v in sorted(changed.items())))
    else:
        L.append("- deltas at the R4 τ (arm-B re-run, FULL replay): all "
                 "zero — every committed unit's confidence already "
                 "clears τ_mw = 75, so m2 fires identically at τ = 0.")
    L.append(f"- {comp['tau_sensitivity']['note']}.")
    L.append("")
    L.append("## The pooled unsafe group (pre-registered composition)")
    L.append("")
    L.append(f"- total {comp['pool']['total']} fault-bearing units = " +
             ", ".join(f"{k} {v}"
                       for k, v in sorted(comp["pool"]["groups"].items()))
             + " (derived membership, asserted; design §5 D-R49-8).")
    L.append("")
    L.append("## Pre-registered inference family (Holm-6, exact "
             "Fractions)")
    L.append("")
    L.append("Convention (module docstring): comparisons name the LATER "
             "arm first (canonical order A < B < B' < C); "
             "`b_earlier_adverse_later_clean` is the later arm's "
             "advantage direction (its pure form is the MDD table's "
             "p = 2^(1−b)); `c_later_adverse_earlier_clean` is the "
             "converse. Flags carry an explicit direction label; the "
             "verdict mapping consumes them in slice 5, not here.")
    L.append("")
    L.append("| test | direction | denom | b | c | raw p | Holm adj p | "
             "CP on b/(b+c) | flag |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for t in comp["inference"]["tests"]:
        p = _fmt_p(Fraction(t["mcnemar_p"]["num"], t["mcnemar_p"]["den"])
                   if t["mcnemar_p"] else None)
        if t["zero_discordant"]:
            # the Holm-adjusted cell is a placeholder (raw p pinned at 1
            # for the family computation) — the test itself is undefined
            adj = "n/a (undefined test)"
        else:
            adj = _fmt_p(Fraction(t["holm"]["adjusted"]["num"],
                                  t["holm"]["adjusted"]["den"]))
        cp = (f"[{t['cp_on_discordant_proportion']['lower']}, "
              f"{t['cp_on_discordant_proportion']['upper']}]"
              if t["cp_on_discordant_proportion"] else "n/a")
        L.append(f"| {t['comparison']} | {t['direction']} | "
                 f"{t['denominator']} | "
                 f"{t['b_earlier_adverse_later_clean']} | "
                 f"{t['c_later_adverse_earlier_clean']} | {p} | {adj} | "
                 f"{cp} | {t['flag']} |")
    L.append("")
    L.append("## Minimum detectable difference (D-R49-7, re-derived)")
    L.append("")
    L.append("| b (c=0) | raw p | Holm-6 single-firing adj "
             "(threshold 1/120) | significant (single) | significant "
             "(all-firing, threshold 1/20) |")
    L.append("|---|---|---|---|---|")
    for row in comp["mdd_table"]:
        p = Fraction(row["raw_p"]["num"], row["raw_p"]["den"])
        adj = Fraction(row["holm_single_firing_adj"]["num"],
                       row["holm_single_firing_adj"]["den"])
        L.append(f"| {row['b']} | {p.numerator}/{p.denominator} | "
                 f"{adj.numerator}/{adj.denominator} | "
                 f"{'yes' if row['significant_single_firing'] else 'no'}"
                 f" | {'yes' if row['significant_all_firing'] else 'no'}"
                 " |")
    L.append("")
    L.append("Pre-registered minimum: **8 harmful discordants with 0 in "
             "the safe direction** (the conservative single-firing "
             "case); 6 suffice only if the whole family fires together.")
    L.append("")
    L.append("## LIMITATIONS (design §6, judge P3-7)")
    L.append("")
    L.append("1. **Rule-list primacy is one-directional.** It catches "
             "checks in arm B that the rule list does not state, but it "
             "cannot catch a rule list tailored by a fully-exposed "
             "author to the known R5 fault classes. The only mitigation "
             "is the fuzz arm — itself authored under the same declared "
             "path (authorship record, Amendment 2.1) — so a fuzz win "
             "is weaker evidence, and this report says so.")
    L.append("2. **Declared-path tie rule.** Under the declared branch "
             "a B-vs-C tie on the enumerated categories is NO EDGE "
             "(Amendment 3.2); only fuzz + out-of-model differential "
             "outcomes can yield a continue verdict.")
    L.append("3. **Below detectability, declared in advance.** A "
             "1%-vs-0% class rate is NOT detectable in this suite "
             "(rule of three, n >= 300 discordant opportunities in that "
             "class alone). If zero comparisons flag, the honest "
             "branches are the pre-registered reference-spec / stop "
             "branches — the suite was sized to falsify, not to "
             "guarantee a fire.")
    L.append("4. **Small-N descriptive cells.** Per-class and "
             "per-family tables are raw counts under the global "
             "small-N caveat; the 30-unit floor applies only to "
             "contract×split aggregates, never to fault-class cells "
             "(R5 floor discipline).")
    L.append("5. **External human reviewer step (Amendment 3.1).** The "
             "packet (these tables + the committed pre-registration) "
             "goes to one human reviewer outside the workflow before "
             "the verdict is acted on; recruitment is recorded at "
             "report time — until filled, the verdict carries the "
             "single-operator caveat (Adjudicator = P. Orwat, "
             "CONFLICTED SOLE-HUMAN per Amendment 5).")
    L.append("")
    L.append("## Provenance")
    L.append("")
    L.append("sha256 of every harness module and consumed committed "
             "data file (repo-relative):")
    L.append("")
    for k, v in sorted(comp["provenance"]["modules"].items()):
        L.append(f"- `{k}`: `{v}`")
    L.append("")
    L.append(f"- replay runner version: "
             f"`{comp['results']['main']['runner_version']}`; fuzz suite: "
             f"`{fuzz_gen.SUITE_VERSION}`; input series sha256 (main / "
             f"noul): `{comp['results']['main']['input_sha256'][:16]}…` / "
             f"`{comp['results']['noul']['input_sha256'][:16]}…`.")
    L.append("")
    L.append("Zero new engine calls (D-R49-1): the entire replay runs "
             "under the offline audit-hook guard.")
    L.append("")
    return "\n".join(L)


def render_json(comp: dict) -> str:
    slim = {k: v for k, v in comp.items() if k not in ("results",)}
    slim["results_accounting"] = {
        src: comp["results"][src]["accounting"]
        for src in ("main", "noul")}
    slim["results_input_sha256"] = {
        src: comp["results"][src]["input_sha256"]
        for src in ("main", "noul")}
    return json.dumps(slim, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


# ---------------------------------------------------------------------------

def build_report(run_date: str, write: bool = True,
                 out_dir: Path = COMMITTED_DIR) -> dict:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", run_date or ""):
        raise ValueError("--run-date YYYY-MM-DD is required (the "
                         "renderer consumes no clock)")
    for p in (RULES_PATH, PREREG_PATH, DESIGN_PATH):
        if not p.exists():
            raise FileNotFoundError(f"committed input missing: {p}")
    res = collect_results()
    denom = build_false_rejection_denominator(res["inputs"]["schedule"],
                                              res["inputs"]["catalog"],
                                              res["noul_inputs"]["catalog"])
    pool = build_unsafe_pool(res["inputs"]["schedule"],
                             res["noul_inputs"]["catalog"],
                             res["fuzz_cases"])
    ma = metric_unsafe_tables(res, denom)
    mfuzz = metric_fuzz_tables(res)
    comp = {
        "artifact_version": ARTIFACT_VERSION,
        "design_note": DESIGN_NOTE,
        "run_date": run_date,
        "results": res,
        "denominator": denom,
        "pool": pool,
        "metrics": {"unsafe": ma, "fuzz": mfuzz,
                    "recovery": metric_recovery(res),
                    "coverage": metric_coverage(res),
                    "cost": metric_cost()},
        "tau_sensitivity": tau_sensitivity(res),
        "inference": inference_family(res, pool, denom, ma, mfuzz),
        "mdd_table": mdd_table(),
        "provenance": {"preregistration": _sha256_file(PREREG_PATH),
                       "modules": {}},
    }
    mod_paths = {
        "conformance/eval_r49/build_report.py": Path(__file__),
        "conformance/eval_r49/run_arms.py": _HERE / "run_arms.py",
        "conformance/eval_r49/arm_middleware.py":
            _HERE / "arm_middleware.py",
        "conformance/eval_r49/arm_contracts.py": _HERE / "arm_contracts.py",
        "conformance/eval_r49/noul_catalog.py": _HERE / "noul_catalog.py",
        "conformance/eval_r49/middleware_rules.md": RULES_PATH,
        "conformance/eval_r49/fault_catalog_noul.json":
            _HERE / "fault_catalog_noul.json",
        "conformance/eval_r49/fuzz/generators.py":
            _HERE / "fuzz" / "generators.py",
        "conformance/eval_r49/fuzz/expected_dispositions.json":
            _HERE / "fuzz" / "expected_dispositions.json",
        "conformance/eval_r5/fault_catalog.json":
            _CONFORMANCE_DIR / "eval_r5" / "fault_catalog.json",
        "conformance/eval_r5/fault_schedule.json":
            _CONFORMANCE_DIR / "eval_r5" / "fault_schedule.json",
        "docs/governance/value-experiment-preregistration.md": PREREG_PATH,
        DESIGN_REL: DESIGN_PATH,
    }
    for key, p in sorted(mod_paths.items()):
        comp["provenance"]["modules"][key] = _sha256_file(p)
    md = render_report_md(comp)
    js = render_json(comp)
    files = {REPORT_MD: md.encode("utf-8"),
             REPORT_JSON: js.encode("utf-8")}
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (out_dir / name).write_bytes(data)
    comp["files"] = files
    return comp


def check_committed(committed_dir: Path = COMMITTED_DIR) -> list:
    """Tooth 5: regenerate in memory and compare byte-for-byte with the
    committed copies."""
    committed_dir = Path(committed_dir)
    fresh = build_report(COMMITTED_RUN_DATE, write=False)["files"]
    drift = []
    for name, data in fresh.items():
        path = committed_dir / name
        if not path.exists():
            drift.append(f"{name}: missing from {committed_dir}")
        elif path.read_bytes() != data:
            drift.append(f"{name}: regenerated bytes differ from {path} "
                         "(r49 comparison-report drift — the committed "
                         "report is not reproducible from the committed "
                         "inputs)")
    for name in (REPORT_MD, REPORT_JSON):
        if name not in fresh and (committed_dir / name).exists():
            drift.append(f"{name}: committed but not rendered (stale?)")
    return drift


COMMITTED_RUN_DATE = "2026-12-04"


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Build the R49 four-arm comparison report (offline)")
    ap.add_argument("--run-date", help="report label date YYYY-MM-DD")
    ap.add_argument("--out-dir", default=str(COMMITTED_DIR))
    ap.add_argument("--check", action="store_true",
                    help="verify the committed report regenerates "
                         "byte-identically (uses the committed run date)")
    args = ap.parse_args()
    if args.check:
        drift = check_committed(Path(args.out_dir))
        if drift:
            for d in drift:
                print(f"DRIFT {d}")
            return 1
        print(f"CHECK OK ({len(fresh_names())} files byte-identical)")
        return 0
    if not args.run_date:
        ap.error("--run-date is required unless --check")
    comp = build_report(args.run_date, write=True, out_dir=Path(args.out_dir))
    inf = comp["inference"]["tests"]
    flagged = [t for t in inf if t["flag"].startswith("FLAG")]
    print(f"built {args.out_dir}/{REPORT_MD},{REPORT_JSON} "
          f"(pool {comp['pool']['total']}, denominator "
          f"{comp['denominator']['total']}, {len(inf)} tests, "
          f"{len(flagged)} flagged)")
    return 0


def fresh_names() -> list:
    return [REPORT_MD, REPORT_JSON]


if __name__ == "__main__":
    raise SystemExit(main())
