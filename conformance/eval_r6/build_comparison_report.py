#!/usr/bin/env python3
"""R6 slice 4 — cross-arm comparison report (D-R6-6/D-R6-7, issue #57).

Consumes the two committed arm artifacts DIRECTLY (records.jsonl +
run_manifest.json + per-arm R4 configs; judge D1's artifact-input
contract) and renders the pre-registered regression view:

- unit join on the exact R3 key (case_id, sub_index, repeat_index); both
  arms must cover the SAME unit set — missing or duplicate keys refuse;
- paired correctness deltas per contract on the INTERSECTION of the two
  arms' decided sets (judge B2), with explicit accounting rows for the
  asymmetries (decided-A-only / decided-B-only, with reasons) — asymmetry
  units are never silently dropped;
- exact McNemar on the discordant pairs: two-sided p = min(1, 2 *
  P(X <= min(b, c))) for X ~ Bin(b+c, 1/2), exact Fractions via the R4
  certify machinery (no floats, no normal approximations);
- the uncertainty interval is an exact Clopper–Pearson interval on the
  DISCORDANT-PAIR PROPORTION b/(b+c) (judge B1 re-spec: CP is a
  single-proportion method, applied to that proportion and labeled as
  such — NOT an interval "on the delta");
- zero discordant pairs => the test is UNDEFINED: loud `n/a` row, never a
  silent p = 1 (tooth 1 degenerate case; exercised on committed data by
  act/tool — both arms select through the same adapter from the same
  case costs, so their selections agree by construction);
- invalid-output-rate delta: the SAME discordant-pair construction on
  (invalid, ok) membership per unit.  Design decision (recorded here,
  pre-implementation): invalid membership is defined for EVERY unit (both
  arms store a record per unit), so the pairing set is the full paired
  unit set; the decided-set INTERSECTION rule (judge B2) applies only
  where decided-ness matters (the correctness deltas);
- rejection vs invalid are DISTINCT events (judge B3): per-contract
  rejection counts render as their own comparison rows, never merged
  into the invalid-rate delta;
- flags F1/F2 form ONE pre-registered family, adjusted by
  Holm–Bonferron (exact Fractions, ascending step-down with enforced
  monotonicity); a flag fires on the ADJUSTED p < 1/20 AND the harmful
  direction (judge A2 sign convention: accuracy harmful = arm-B strictly
  worse on the discordant set, b > c; invalid-rate harmful = arm-B
  invalid > arm-A invalid).  Improvements are rendered as data rows,
  never flags.  The family size is printed with the adjustment;
- F3/F4 come from the calibration-drift artifact (D-R6-5 reuse): in the
  committed two-engines shape they render `structural (expected in
  two-engines shape)` and are NOT information-bearing;
- every flag is a ROW in the report, not a CI verdict; deltas are
  interpreted as engine-or-time (the arm-A/arm-B capture-time confound
  is disclosed in the header, judge A3);
- cross-arm comparison table per (qtype x split) group: metric rows per
  arm side by side with an exact delta column (delta = arm-B − arm-A);
  frac metrics subtract as exact rationals even when denominators
  differ; the only float metric (macro_f1) renders a float delta,
  labeled.

Zero changes to eval_r3/eval_r4/eval_r5 modules (D-R6-9); no engine
calls; no clock (the date is CLI-pinned); renderer determinism only
(judge B5/C1 — engine-level reproducibility is claimed for no arm,
D-R6-2); JSON canonical (sort_keys, indent=2).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_CONFORMANCE_DIR), str(_HERE), str(_CONFORMANCE_DIR / "eval_r3"),
           str(_CONFORMANCE_DIR / "eval_r4")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_report as br  # noqa: E402  (R3 report machinery, reused verbatim)
import certify  # noqa: E402  (R4 exact binomial/CP machinery, reused verbatim)
import metrics  # noqa: E402  (R3 gold join + taxonomy, reused verbatim)
import per_arm_calibration as pac  # noqa: E402  (drift artifact reuse)
import per_arm_cards as pcard  # noqa: E402  (arm cards, reused verbatim)
import pincheck  # noqa: E402  (tooth 11 pre-registration presence)

ARTIFACT_VERSION = "r6-comparison-v1"
DESIGN_NOTE = "docs/r6-multi-model-design.md section 6 (D-R6-6)"
ALPHA = Fraction(1, 20)          # pre-registered flag level (0.05, exact)
HALF = Fraction(1, 2)
REPORT_MD = "comparison-report.md"
REPORT_JSON = "comparison-summary.json"
F1_PREFIX = "F1_accuracy"
F2_NAME = "F2_invalid_rate"
MCNEMAR_LABEL = (
    "exact McNemar: two-sided p = min(1, 2 * P(X <= min(b, c))) for "
    "X ~ Bin(b+c, 1/2), exact Fractions (R4 certify machinery), no "
    "floats, no normal approximation")
CP_LABEL = (
    "exact Clopper-Pearson interval on the discordant-pair proportion "
    "b/(b+c) — a single-proportion method applied to that proportion and "
    "labeled as such (judge B1); NOT an interval on the delta")
ZERO_DISCORDANT_NOTE = (
    "zero discordant pairs on this contract's decided-set intersection — "
    "the exact McNemar test is undefined; rendered loud n/a, never a "
    "silent p = 1 (tooth 1 degenerate case)")
HARMFUL_NOTE = (
    "harmful direction (judge A2): accuracy harmful = arm-B strictly "
    "worse on the discordant set (b > c); invalid-rate harmful = arm-B "
    "invalid > arm-A invalid.  Improvements are data rows, never flags.")
# Which summary metric is the headline correctness number per qtype
# (tool's error_rate is error-direction: higher = worse — descriptive
# rows only; flags come from the discordant-pair machinery, which uses
# per-unit correctness, not this rate).
HEADLINE_METRIC = {"choice": "accuracy", "noul": "accuracy",
                   "act": "selection_accuracy", "tool": "error_rate",
                   "score": "mae", "multi": "macro_f1"}
FLOAT_METRICS = ("macro_f1",)   # rendered as floats with float deltas


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _key(r: dict) -> tuple:
    return (r["case_id"], r["sub_index"], r["repeat_index"])


def _frac_json(fr):
    if fr is None:
        return None
    fr = Fraction(fr)
    return {"num": fr.numerator, "den": fr.denominator,
            "display": f"{fr.numerator}/{fr.denominator}"}


def _fmt_p(fr) -> str:
    if fr is None:
        return "n/a (undefined)"
    if isinstance(fr, tuple):
        fr = Fraction(*fr)
    f = Fraction(fr)
    return f"{f.numerator}/{f.denominator} = {float(f):.4f}"


# --- arm loading (artifact-input contract, tooth 10) -----------------------------

def _require_record_fields(r: dict, run_id: str) -> None:
    """Tooth 10 (judge D1): the comparison layer consumes STORED per-unit
    fields only — a record lacking any of them is a loud refusal, never
    a re-derivation from raw."""
    for k in ("case_id", "sub_index", "repeat_index", "qtype", "outcome"):
        if k not in r:
            raise ValueError(
                f"{run_id}: record lacks stored field {k!r} — the "
                "comparison layer refuses rather than re-derive (tooth 10)")
    for k in ("normalized", "rejection"):
        if k not in r:
            raise ValueError(
                f"{run_id}: record {_key(r)} lacks stored field {k!r} — "
                "the comparison layer refuses rather than re-derive from "
                "raw (tooth 10, judge D1)")


def load_arm(run_dir, dataset_dir, label: str) -> dict:
    """One arm's committed artifacts: manifest + records (validated) +
    cases (dataset-hash cross-check inherited from the R3 loader) + the
    per-unit observations under the pinned tau + rejection accounting."""
    run_dir = Path(run_dir)
    manifest, records = br.load_run(run_dir)
    run_id = run_dir.name
    obs: dict[tuple, dict] = {}
    for r in records:
        _require_record_fields(r, run_id)
        k = _key(r)
        if k in obs:
            raise ValueError(
                f"{run_id}: duplicate unit key {k} — the comparison layer "
                "refuses duplicate units (D-R6-6 join discipline)")
        obs[k] = r
    cases = metrics.load_golds_dataset(Path(dataset_dir), manifest)
    units: dict[tuple, dict] = {}
    for k, r in obs.items():
        case = cases.get(r["case_id"])
        if case is None:
            raise ValueError(
                f"{run_id}: record {r['case_id']} has no case in the "
                "pinned corpus")
        units[k] = metrics.observe_unit(r, case, metrics.PINNED_TAU)
    rejections: dict[str, dict] = {}
    for r in records:
        if r.get("rejection"):
            code = r["rejection"].get("code", "unknown")
            per = rejections.setdefault(r["qtype"], {"total": 0, "by_code": {}})
            per["total"] += 1
            per["by_code"][code] = per["by_code"].get(code, 0) + 1
    return {
        "label": label, "run_id": run_id, "manifest": manifest,
        "records": records, "cases": cases, "units": units,
        "rejections": rejections,
        "dataset_sha256": manifest.get("dataset_sha256"),
    }


def check_same_dataset(arm_a: dict, arm_b: dict) -> str:
    """Cross-arm dataset drift refusal (tooth 4 at the comparison layer;
    each arm's own hash is already cross-checked against the frozen
    manifest by the R3 loader)."""
    sha_a, sha_b = arm_a["dataset_sha256"], arm_b["dataset_sha256"]
    if sha_a != sha_b:
        raise ValueError(
            "the two arms ran over DIFFERENT datasets "
            f"({sha_a} vs {sha_b}) — comparison is only defined over the "
            "same frozen dataset (D-R6-2, tooth 4)")
    return sha_a


# --- paired deltas ---------------------------------------------------------------

def _decided_reason(arm: dict, k: tuple) -> str:
    """Why a unit is NOT decided in `arm` (for the accounting rows)."""
    o = arm["units"][k]
    if o["cls"] == "invalid":
        rec = next(r for r in arm["records"] if _key(r) == k)
        rej = rec.get("rejection")
        if rej:
            return f"invalid (rejection: {rej.get('code', 'unknown')})"
        return f"invalid (transport outcome: {rec.get('outcome')!r})"
    if o["cls"] == "abstained":
        return f"abstained (conf {o['conf']} < tau {metrics.PINNED_TAU})"
    return f"other ({o['cls']!r})"


def correctness_delta(arm_a: dict, arm_b: dict, qtype: str) -> dict:
    """Paired correctness delta for ONE contract (judge B2): decided-set
    INTERSECTION + accounting rows + exact McNemar + CP on b/(b+c)."""
    keys = [k for k, o in arm_a["units"].items() if o["qtype"] == qtype]
    if not keys:
        return {"present": False}
    dec_a = {k for k in keys if arm_a["units"][k]["cls"] == "decided"}
    dec_b = {k for k in keys if arm_b["units"][k]["cls"] == "decided"}
    inter = dec_a & dec_b
    a_only, b_only = dec_a - dec_b, dec_b - dec_a

    def _account(mine, other):
        reasons: dict[str, int] = {}
        for k in sorted(mine):
            r = _decided_reason(other, k)
            reasons[r] = reasons.get(r, 0) + 1
        return {"count": len(mine), "reasons": reasons}

    b = sum(1 for k in inter
            if arm_a["units"][k]["correct"] and not arm_b["units"][k]["correct"])
    c = sum(1 for k in inter
            if not arm_a["units"][k]["correct"] and arm_b["units"][k]["correct"])
    n_disc = b + c
    p = mcnemar_p(b, c)
    if n_disc:
        lo, hi = certify.cp_interval(n_disc, b)
        cp = {"proportion": _frac_json(Fraction(b, n_disc)),
              "lower": certify.render_fixed(lo), "upper": certify.render_fixed(hi)}
    else:
        cp = None
    return {
        "present": True,
        "decided_a": len(dec_a), "decided_b": len(dec_b),
        "n_intersection": len(inter),
        "accounting": {"decided_A_only": _account(a_only, arm_b),
                       "decided_B_only": _account(b_only, arm_a)},
        "b_A_correct_B_wrong": b, "c_A_wrong_B_correct": c,
        "n_discordant": n_disc,
        "raw_delta": b - c,
        "zero_discordant": n_disc == 0,
        "mcnemar_p": _frac_json(p),
        "cp_on_discordant_proportion": cp,
        "labels": {"mcnemar": MCNEMAR_LABEL, "cp": CP_LABEL},
    }


def mcnemar_p(b: int, c: int):
    """Exact two-sided McNemar p on the discordant pairs, or None when
    b + c = 0 (undefined — loud n/a at the caller, never p = 1)."""
    for name, v in (("b", b), ("c", c)):
        if type(v) is not int:
            raise TypeError(f"{name} must be a strict int, got {v!r}")
    if b < 0 or c < 0:
        raise ValueError(f"negative discordant counts: b={b}, c={c}")
    n = b + c
    if n == 0:
        return None
    k = min(b, c)
    p = 2 * certify.binom_tail(n, k, HALF)
    return min(p, Fraction(1))


def invalid_delta(arm_a: dict, arm_b: dict, keys) -> dict:
    """Invalid-output-rate delta over the FULL paired unit set (invalid
    membership is defined for every unit; see module docstring)."""
    inv_a = {k for k in keys if arm_a["units"][k]["cls"] == "invalid"}
    inv_b = {k for k in keys if arm_b["units"][k]["cls"] == "invalid"}
    b = len((keys - inv_a) & inv_b)     # arm-A ok, arm-B invalid
    c = len(inv_a & (keys - inv_b))     # arm-A invalid, arm-B ok
    p = mcnemar_p(b, c)
    n_disc = b + c
    if n_disc:
        lo, hi = certify.cp_interval(n_disc, b)
        cp = {"proportion": _frac_json(Fraction(b, n_disc)),
              "lower": certify.render_fixed(lo), "upper": certify.render_fixed(hi)}
    else:
        cp = None
    return {
        "n_paired": len(keys),
        "invalid_a": len(inv_a), "invalid_b": len(inv_b),
        "b_A_ok_B_invalid": b, "c_A_invalid_B_ok": c,
        "n_discordant": n_disc,
        "raw_delta": len(inv_b) - len(inv_a),
        "zero_discordant": n_disc == 0,
        "mcnemar_p": _frac_json(p),
        "cp_on_discordant_proportion": cp,
        "labels": {"mcnemar": MCNEMAR_LABEL, "cp": CP_LABEL},
    }


def holm_adjust(named_p: list) -> list:
    """Holm–Bonferron adjusted p-values, EXACT Fractions (judge A2):
    ascending step-down, adjusted_i = max_{j<=i} (m - j) * p_(j) with
    factors m, m-1, ..., 1 (0-indexed i), capped at 1, monotonicity
    enforced.  Returns [(name, raw_p, adjusted_p)] ascending by raw p
    (ties broken by name — deterministic)."""
    m = len(named_p)
    if m == 0:
        return []
    for name, p in named_p:
        if not isinstance(p, Fraction):
            raise TypeError(f"{name}: Holm needs exact Fractions, got {p!r}")
    ordered = sorted(named_p, key=lambda t: (t[1], t[0]))
    out, running = [], Fraction(0)
    for i, (name, p) in enumerate(ordered):
        adj = min(Fraction(1), (m - i) * p)
        running = max(running, adj)
        out.append((name, p, running))
    return out


def build_flags(correct: dict, inv: dict, drift: dict) -> dict:
    """The pre-registered regression flag rows (D-R6-6).  F1 per contract
    with a defined test + F2 form ONE family (Holm–Bonferron); a flag
    fires on the ADJUSTED p < ALPHA AND the harmful direction.  F3/F4
    rows are copied from the drift artifact (structural in the
    two-engines shape, never information-bearing)."""
    family = []
    for qt in sorted(k for k, d in correct.items()
                     if d.get("present") and d["mcnemar_p"] is not None):
        family.append((f"{F1_PREFIX}:{qt}",
                       Fraction(*_pq(correct[qt]["mcnemar_p"]))))
    if inv["mcnemar_p"] is not None:
        family.append((F2_NAME, Fraction(*_pq(inv["mcnemar_p"]))))
    # contracts whose test is UNDEFINED (zero discordant pairs) are
    # EXCLUDED from the family — loudly, never silently (tooth 1)
    excluded = [
        {"test": f"{F1_PREFIX}:{qt}", "reason": ZERO_DISCORDANT_NOTE}
        for qt in sorted(k for k, d in correct.items()
                         if d.get("present") and d["mcnemar_p"] is None)]
    if inv["mcnemar_p"] is None:
        excluded.append({
            "test": F2_NAME,
            "reason": "zero discordant (invalid, ok) membership pairs "
                      "over the paired units — the exact test is "
                      "undefined; loud n/a, never a silent p = 1"})
    adjusted = holm_adjust(family)
    tests = []
    for name, raw, adj in adjusted:
        if name.startswith(F1_PREFIX + ":"):
            qt = name.split(":", 1)[1]
            d = correct[qt]
            b, c = d["b_A_correct_B_wrong"], d["c_A_wrong_B_correct"]
            harmful = b > c
            kind, surface = "accuracy", qt
        else:
            b, c = inv["b_A_ok_B_invalid"], inv["c_A_invalid_B_ok"]
            harmful = inv["invalid_b"] > inv["invalid_a"]
            kind, surface = "invalid_rate", "all paired units"
        tests.append({
            "test": name, "kind": kind, "surface": surface,
            "b": b, "c": c,
            "raw_p": _frac_json(raw), "adjusted_p": _frac_json(adj),
            "harmful_direction_met": harmful,
            "fires": bool(adj < ALPHA and harmful),
        })
    structural = [dict(f, information_bearing=False)
                  for f in drift.get("flags", [])
                  if not f.get("information_bearing", False)]
    info = [{"test": t["test"], "surface": t["surface"], "b": t["b"],
             "c": t["c"], "raw_p": t["raw_p"], "adjusted_p": t["adjusted_p"]}
            for t in tests if t["fires"]]
    return {
        "family_size": len(family),
        "alpha": _frac_json(ALPHA),
        "adjustment": "Holm-Bonferron, exact Fractions (judge A2)",
        "tests": tests,
        "excluded_tests": excluded,
        "information_bearing_flags": info,
        "structural_flags": structural,
        "information_bearing_flag_count": len(info),
        "notes": [HARMFUL_NOTE,
                  "flags are ROWS in the report, not CI verdicts; "
                  "engine-or-time confound disclosed in the header "
                  "(judge A3)"],
    }


def _pq(pj: dict) -> tuple:
    return (pj["num"], pj["den"])


# --- cross-arm comparison table --------------------------------------------------

def _delta_display(ma: str, fa, fb):
    """Exact delta display for a metric value pair (frac dicts or
    floats): delta = arm-B − arm-A."""
    if fa is None or fb is None:
        return "n/a (missing on one arm)"
    if ma in FLOAT_METRICS:
        return f"{fb - fa:+.4f} (float metric)"
    da = Fraction(fa["num"], fa["den"])
    db = Fraction(fb["num"], fb["den"])
    d = db - da
    return f"{d.numerator}/{d.denominator} = {float(d):+.4f}"


def _headline_of(qtype: str, m: dict):
    name = HEADLINE_METRIC[qtype]
    if qtype == "tool":
        return name, m["next_step_error"]["error_rate"]
    return name, m.get(name)


def cross_arm_table(summary_a: dict, run_id_a: str,
                    summary_b: dict, run_id_b: str) -> dict:
    """Per-group side-by-side rows from the two arms' R3 summaries
    (build_report.build_summary verbatim — the same output the committed
    cards pin byte-identically)."""
    ga = summary_a["by_type_split"]
    gb = summary_b["by_type_split"]
    out = {}
    for key in sorted(set(ga) | set(gb)):
        qtype, split = key.split("|", 1)
        sa, sb = ga.get(key), gb.get(key)
        rows = []

        def _counts(s):
            if s is None:
                return {k: None for k in
                        ("n", "decided", "abstained", "invalid",
                         "no_declared_distribution")}
            return {k: s["counts"][k] for k in
                    ("n", "decided", "abstained", "invalid",
                     "no_declared_distribution")}

        ca, cb = _counts(sa), _counts(sb)
        for k in ("n", "decided", "abstained", "invalid",
                  "no_declared_distribution"):
            va, vb = ca[k], cb[k]
            rows.append({"metric": k, "arm_A": va, "arm_B": vb,
                         "delta": (None if va is None or vb is None
                                   else vb - va),
                         "kind": "int"})
        for k in ("abstention_rate", "invalid_rate"):
            fa = sa["shared"][k] if sa else None
            fb = sb["shared"][k] if sb else None
            rows.append({"metric": k, "arm_A": fa, "arm_B": fb,
                         "delta": None, "kind": "frac",
                         "delta_display": _delta_display(k, fa, fb)})
        for k in ("p50", "p95"):
            va = sa["shared"]["latency_ms"][k] if sa else None
            vb = sb["shared"]["latency_ms"][k] if sb else None
            rows.append({"metric": f"latency_ms_{k}", "arm_A": va,
                         "arm_B": vb,
                         "delta": (None if va is None or vb is None
                                   else vb - va),
                         "kind": "int_ms"})
        # cost mode (display row — the two modes' units are not
        # commensurable, so no delta column value; D-R3-12 never-mixed)
        rows.append({"metric": "cost_mode",
                     "arm_A": sa["shared"]["cost"].get("mode") if sa else None,
                     "arm_B": sb["shared"]["cost"].get("mode") if sb else None,
                     "delta": None, "kind": "display",
                     "delta_display": "n/a (modes not commensurable, "
                                      "D-R3-12)"})
        name, fa = _headline_of(qtype, sa["metrics"]) if sa else (None, None)
        _, fb = _headline_of(qtype, sb["metrics"]) if sb else (None, None)
        rows.append({"metric": name, "arm_A": fa, "arm_B": fb,
                     "delta": None,
                     "kind": ("float" if name in FLOAT_METRICS else "frac"),
                     "delta_display": _delta_display(name or "", fa, fb)})
        out[key] = {"rows": rows,
                    "arm_A_run": run_id_a,
                    "arm_B_run": run_id_b}
    return out


# --- assembly --------------------------------------------------------------------

def build_comparison(run_a, config_a, basis_a, run_b, config_b, basis_b,
                     run_date: str, dataset_dir, out_dir=None,
                     write: bool = True) -> dict:
    """The comparison artifact: {out_dir, files} (R3/R6 file-map shape so
    a --check compares the same way).  Refuses loudly on: missing
    pre-registration fills (tooth 11), cross-arm dataset drift (tooth 4),
    join violations (tooth 3), artifact-input gaps (tooth 10)."""
    if not run_date:
        raise ValueError("run_date is required (CLI-pinned; no clock in "
                         "comparison code paths)")
    pincheck.assert_preregistration()   # tooth 11: fills BEFORE any run
    arm_a = load_arm(run_a, dataset_dir, "arm_A")
    arm_b = load_arm(run_b, dataset_dir, "arm_B")
    ds_sha = check_same_dataset(arm_a, arm_b)
    keys = set(arm_a["units"]) & set(arm_b["units"])
    missing_a = set(arm_b["units"]) - set(arm_a["units"])
    missing_b = set(arm_a["units"]) - set(arm_b["units"])
    if missing_a or missing_b:
        raise ValueError(
            "unit-set mismatch across arms: missing on arm-A "
            f"{sorted(missing_a)[:5]}... ({len(missing_a)}), missing on "
            f"arm-B {sorted(missing_b)[:5]}... ({len(missing_b)}) — both "
            "arms must cover the SAME units (D-R6-6 join discipline, "
            "tooth 3)")
    # per-group summaries: the R3 machinery verbatim (the SAME
    # build_report.build_summary output the committed cards pin
    # byte-identically in-suite); the comparison layer renders from it
    summary_a = br.build_summary(run_a, run_date, dataset_dir=Path(dataset_dir))
    summary_b = br.build_summary(run_b, run_date, dataset_dir=Path(dataset_dir))
    drift = pac.build_drift_from_paths(
        run_a=run_a, config_a=config_a, basis_a=basis_a,
        run_b=run_b, config_b=config_b, basis_b=basis_b,
        run_date=run_date)
    if drift["dataset_sha256"] != ds_sha:
        raise ValueError(
            "calibration-drift artifact disagrees with the arms' dataset "
            "hash — refusing to compose inconsistent inputs")
    contracts = sorted({o["qtype"] for o in arm_a["units"].values()}
                       | {o["qtype"] for o in arm_b["units"].values()})
    correct = {qt: correctness_delta(arm_a, arm_b, qt) for qt in contracts}
    inv = invalid_delta(arm_a, arm_b, keys)
    flags = build_flags(correct, inv, drift)
    table = cross_arm_table(summary_a, arm_a["run_id"],
                            summary_b, arm_b["run_id"])
    comp = {
        "artifact_version": ARTIFACT_VERSION,
        "design_note": DESIGN_NOTE,
        "recorded_at": run_date,
        "shape": drift["shape"],
        "dataset_sha256": ds_sha,
        "pinned_tau": metrics.PINNED_TAU,
        "unit_join": {
            "n_paired": len(keys),
            "discipline": "exact key (case_id, sub_index, repeat_index); "
                          "missing/duplicate keys refuse (tooth 3)",
        },
        "arms": {
            lbl: {
                "run_id": arm["run_id"],
                "confidence_basis": (basis_a if lbl == "arm_A" else basis_b),
                "dataset_sha256": arm["dataset_sha256"],
                "run_manifest_sha256": _sha256_file(
                    Path(run_a if lbl == "arm_A" else run_b)
                    / "run_manifest.json"),
                "records_sha256": _sha256_file(
                    Path(run_a if lbl == "arm_A" else run_b)
                    / "records.jsonl"),
                "config_sha256": _sha256_file(
                    Path(config_a if lbl == "arm_A" else config_b)),
            }
            for lbl, arm in (("arm_A", arm_a), ("arm_B", arm_b))
        },
        "paired_correctness": correct,
        "invalid_rate_delta": inv,
        "rejection_rows": {
            qt: {"arm_A": arm_a["rejections"].get(qt,
                                                 {"total": 0, "by_code": {}}),
                 "arm_B": arm_b["rejections"].get(qt,
                                                  {"total": 0, "by_code": {}})}
            for qt in contracts
        },
        "statistical_family": flags,
        "calibration_drift": drift,
        "cross_arm_table": table,
        "provenance": {
            "harness_sha256": {
                "eval_r6/build_comparison_report.py": _sha256_file(
                    Path(__file__)),
                **pcard._sha256_modules(),
                "eval_r4/certify.py": _sha256_file(Path(certify.__file__)),
            },
            "scope": ("dev split unexecuted (D-R3-10); arm-A never re-run "
                      "inside R6 (D-R6-1); R5 per-engine evaluation "
                      "optional, attaches after the paired runner as a "
                      "third view over the same schedule (D-R6-9)"),
        },
    }
    if out_dir is None:
        out_dir = (_CONFORMANCE_DIR.parent / "docs" / "reports"
                   / f"r6-comparison-{run_date}")
    out_dir = Path(out_dir)
    files = {REPORT_MD: render_report_md(comp).encode("utf-8"),
             REPORT_JSON: render_json(comp).encode("utf-8")}
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (out_dir / name).write_bytes(data)
    return {"out_dir": str(out_dir), "files": files}


def check_comparison(committed_dir, **kwargs) -> list[str]:
    """Tooth 7: regenerate the comparison artifact in memory and compare
    byte-for-byte with the committed copies."""
    committed_dir = Path(committed_dir)
    fresh = build_comparison(write=False, **kwargs)["files"]
    drift = []
    for name, data in fresh.items():
        path = committed_dir / name
        if not path.exists():
            drift.append(f"{name}: missing from {committed_dir}")
        elif path.read_bytes() != data:
            drift.append(f"{name}: regenerated bytes differ from {path} "
                         "(comparison-report drift — the committed report "
                         "is not reproducible from the committed arm "
                         "artifacts)")
    for name in (REPORT_MD, REPORT_JSON):
        if name not in fresh and (committed_dir / name).exists():
            drift.append(f"{name}: committed but not rendered (stale file?)")
    return drift


# --- rendering -------------------------------------------------------------------

def _fmt_frac(f) -> str:
    return br._fmt_frac(f)


def _render_delta_group(qt: str, d: dict) -> list[str]:
    if not d.get("present"):
        return [f"### {qt}",
                "- n/a (no units of this contract in the paired runs)"]
    L = [f"### {qt}",
         f"- decided sets: arm-A {d['decided_a']}, arm-B {d['decided_b']}, "
         f"intersection {d['n_intersection']} (judge B2: paired deltas "
         "live on the intersection only)"]
    for side in ("decided_A_only", "decided_B_only"):
        a = d["accounting"][side]
        reasons = ", ".join(f"{r} x{n}" for r, n in sorted(a["reasons"].items()))
        L.append(f"- accounting {side}: {a['count']}"
                 + (f" ({reasons})" if reasons else " (none)")
                 + " — never silently dropped")
    if d["zero_discordant"]:
        L.append(f"- discordant pairs: b={d['b_A_correct_B_wrong']}, "
                 f"c={d['c_A_wrong_B_correct']} — {ZERO_DISCORDANT_NOTE}")
        return L
    L += [
        f"- discordant pairs: b (arm-A correct, arm-B wrong) = "
        f"{d['b_A_correct_B_wrong']}; c (converse) = "
        f"{d['c_A_wrong_B_correct']}; raw delta b − c = {d['raw_delta']}",
        f"- exact McNemar two-sided p: {_fmt_p(_pq(d['mcnemar_p']))}",
        f"      rule: {MCNEMAR_LABEL}",
        f"- interval (judge B1): CP on b/(b+c) = "
        f"{d['cp_on_discordant_proportion']['proportion']['display']} → "
        f"[{d['cp_on_discordant_proportion']['lower']}, "
        f"{d['cp_on_discordant_proportion']['upper']}] (pinned 15-decimal "
        "rendering of irrational endpoints)",
        f"      rule: {CP_LABEL}",
    ]
    return L


def _render_group_table(key: str, g: dict) -> list[str]:
    L = [f"### {key}",
         "| metric | arm-A | arm-B | delta (arm-B − arm-A) |",
         "|---|---|---|---|"]
    for r in g["rows"]:
        kind = r.get("kind")
        if kind == "frac":
            va = _fmt_frac(r["arm_A"]) if r["arm_A"] is not None else "n/a"
            vb = _fmt_frac(r["arm_B"]) if r["arm_B"] is not None else "n/a"
            vd = r.get("delta_display", "n/a")
        elif kind == "float":
            va = br._fmt_float(r["arm_A"]) if r["arm_A"] is not None else "n/a"
            vb = br._fmt_float(r["arm_B"]) if r["arm_B"] is not None else "n/a"
            vd = r.get("delta_display", "n/a")
        else:
            va = "n/a" if r["arm_A"] is None else str(r["arm_A"])
            vb = "n/a" if r["arm_B"] is None else str(r["arm_B"])
            vd = "n/a" if r["delta"] is None else str(r["delta"])
        L.append(f"| {r['metric']} | {va} | {vb} | {vd} |")
    return L


def render_report_md(comp: dict) -> str:
    drift = comp["calibration_drift"]
    flags = comp["statistical_family"]
    inv = comp["invalid_rate_delta"]
    L: list[str] = []
    L.append("# R6 Cross-Arm Comparison Report "
             f"({comp['arms']['arm_A']['run_id']} vs "
             f"{comp['arms']['arm_B']['run_id']})")
    L.append("")
    L.append(f"Run date: {comp['recorded_at']} (CLI-pinned; no clock in "
             "comparison code paths)")
    L.append(f"Artifact: {comp['artifact_version']} ({comp['design_note']})")
    L.append(f"Shape: {comp['shape']} — {drift['shape_basis']}.  Every "
             "delta is an ENGINE-OR-TIME delta: arm-A was captured before "
             "arm-B, the confound is not removable inside R6 and only a "
             "same-clock revisions-shape arm would separate it (judge A3).")
    L.append("")
    L.append("## Arms and pins")
    L.append("")
    for lbl in ("arm_A", "arm_B"):
        a = comp["arms"][lbl]
        L.append(f"- {lbl}: run {a['run_id']}, confidence basis "
                 f"{a['confidence_basis']}, dataset {a['dataset_sha256'][:12]}…, "
                 f"manifest sha {a['run_manifest_sha256'][:12]}…, records sha "
                 f"{a['records_sha256'][:12]}…, config sha "
                 f"{a['config_sha256'][:12]}…")
    L.append(f"- paired units: {comp['unit_join']['n_paired']} over the "
             "exact R3 join key; missing/duplicate keys refuse")
    L.append(f"- pinned tau: {comp['pinned_tau']} (R3 taxonomy reused "
             "verbatim; arm-B is not gated per the R1 rule, its decided "
             "sets still follow the D-R3-8 classification)")
    L.append("")
    L.append("## Paired correctness deltas per contract "
             "(decided-set intersection, judge B2)")
    L.append("")
    for qt in sorted(comp["paired_correctness"]):
        L += _render_delta_group(qt, comp["paired_correctness"][qt])
        L.append("")
    L.append("## Invalid-output-rate delta (F2 basis; distinct from "
             "rejections, judge B3)")
    L.append("")
    L.append(f"- invalid units: arm-A {inv['invalid_a']}, arm-B "
             f"{inv['invalid_b']} over {inv['n_paired']} paired units "
             "(membership defined for EVERY unit — see the module "
             "docstring for the pairing-set decision)")
    if inv["zero_discordant"]:
        L.append(f"- discordant membership pairs: "
                 f"b={inv['b_A_ok_B_invalid']}, c={inv['c_A_invalid_B_ok']} "
                 f"— {ZERO_DISCORDANT_NOTE}")
    else:
        L += [
            f"- discordant membership pairs: b (arm-A ok, arm-B invalid) = "
            f"{inv['b_A_ok_B_invalid']}; c (converse) = "
            f"{inv['c_A_invalid_B_ok']}",
            f"- exact McNemar two-sided p: {_fmt_p(_pq(inv['mcnemar_p']))}",
        ]
    L.append("")
    L.append("## Rejection counts per contract (own rows, never merged "
             "with taxonomy-invalid)")
    L.append("")
    L.append("| contract | arm-A rejections | arm-B rejections |")
    L.append("|---|---|---|")
    for qt in sorted(comp["rejection_rows"]):
        ra, rb = comp["rejection_rows"][qt]["arm_A"], \
            comp["rejection_rows"][qt]["arm_B"]

        def _cell(x):
            if not x["total"]:
                return "0"
            codes = ", ".join(f"{c} x{n}"
                              for c, n in sorted(x["by_code"].items()))
            return f"{x['total']} ({codes})"

        L.append(f"| {qt} | {_cell(ra)} | {_cell(rb)} |")
    L.append("")
    L.append("## Statistical family (F1 + F2, Holm–Bonferron, judge A2)")
    L.append("")
    L.append(f"- family size: {flags['family_size']} tests "
             f"(F1 per contract with a defined test + F2); adjustment: "
             f"{flags['adjustment']}; flag level alpha = "
             f"{flags['alpha']['display']} — a flag fires on the ADJUSTED "
             "p below alpha AND the harmful direction")
    L.append("")
    L.append("| test | surface | b | c | raw p | adjusted p | harmful dir | fires |")
    L.append("|---|---|---|---|---|---|---|---|")
    for t in flags["tests"]:
        L.append(
            f"| {t['test']} | {t['surface']} | {t['b']} | {t['c']} | "
            f"{t['raw_p']['display']} | {t['adjusted_p']['display']} | "
            f"{'yes' if t['harmful_direction_met'] else 'no'} | "
            f"{'FLAG' if t['fires'] else 'no'} |")
    L.append("")
    for e in flags.get("excluded_tests", []):
        L.append(f"- excluded from the family (test UNDEFINED, loud): "
                 f"{e['test']} — {e['reason']}")
    for n in flags["notes"]:
        L.append(f"- {n}")
    L.append("")
    L.append("## Calibration drift (D-R6-5, reused verbatim)")
    L.append("")
    L.append(f"- shape: {drift['shape']}; information-bearing flags: "
             f"{drift['information_bearing_flag_count']}")
    L.append("")
    L.append("| contract | arm-A (tau/rule/cert) | arm-B (tau/rule/cert) | "
             "tau move | downgrade | eligibility A | eligibility B |")
    L.append("|---|---|---|---|---|---|---|")
    for row in drift["rows"]:
        a, b = row["arm_A"], row["arm_B"]
        ta = "not_selectable" if a.get("status") == "not_selectable" \
            else f"{a.get('tau')}/{a.get('rule_id')}/{a.get('certified')}"
        tb = "not_selectable" if b.get("status") == "not_selectable" \
            else f"{b.get('tau')}/{b.get('rule_id')}/{b.get('certified')}"
        tm = ("n/a" if row["tau_move"] is None
              else f"{row['tau_move']['from']}→{row['tau_move']['to']} "
                   f"(delta {row['tau_move']['delta']})")
        L.append(f"| {row['contract']} | {ta} | {tb} | {tm} | "
                 f"{row['certification_downgrade']} | "
                 f"{row['eligibility']['arm_A']} | "
                 f"{row['eligibility']['arm_B']} |")
    L.append("")
    for f in drift["flags"]:
        L.append(f"- {f['flag']}: {f['note']}; surface: "
                 f"{', '.join(f['surface']) or '∅'}; information-bearing: "
                 f"{f['information_bearing']}")
    L.append("")
    L.append("## Cross-arm comparison table per group")
    L.append("")
    for key in sorted(comp["cross_arm_table"]):
        L += _render_group_table(key, comp["cross_arm_table"][key])
        L.append("")
    L.append("## Regression flags (pre-registered rows, not CI verdicts)")
    L.append("")
    L.append(f"- information-bearing flags fired: "
             f"{flags['information_bearing_flag_count']}")
    for f in flags["information_bearing_flags"]:
        L.append(f"  - {f['test']} on {f['surface']}: b={f['b']}, c={f['c']}, "
                 f"raw p {f['raw_p']['display']}, adjusted p "
                 f"{f['adjusted_p']['display']}")
    for f in flags["structural_flags"]:
        L.append(f"- {f['flag']}: {f['note']} (surface: "
                 f"{', '.join(f['surface']) or '∅'}; not counted as "
                 "information-bearing)")
    L.append("")
    L.append("## Provenance")
    L.append("")
    L.append("- harness sha256: " + "; ".join(
        f"{k}={v[:12]}" for k, v in
        sorted(comp["provenance"]["harness_sha256"].items())))
    L.append(f"- {comp['provenance']['scope']}")
    L.append("- Two-reports convention (D-R3-15): this file belongs to the "
             "Real Model Evaluation Report family, computed by "
             "conformance/eval_r6 from committed capture artifacts; the "
             "Formal Conformance Report is a different artifact.  "
             "Conformance green says NOTHING about real-model quality, "
             "and vice versa.")
    L.append("")
    L.append("## Traceability (D-R6-7)")
    L.append("")
    L.append("- Every number above is derivable from the committed arm "
             "artifacts (records, manifests, configs, cards) by the "
             "committed modules; comparison-summary.json keeps the exact "
             "rational p-values beside every rendered decimal; "
             "`build_comparison_report.py --check` regenerates both files "
             "and compares byte-for-byte.")
    L.append("")
    return "\n".join(L)


def render_json(comp: dict) -> str:
    return json.dumps(comp, ensure_ascii=False, indent=2,
                      sort_keys=True) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(
        description="R6 cross-arm comparison report (issue #57 slice 4, "
                    "D-R6-6/D-R6-7): paired deltas + pre-registered flags "
                    "from the committed arm artifacts")
    ap.add_argument("--run-a", required=True)
    ap.add_argument("--config-a", required=True)
    ap.add_argument("--basis-a", required=True,
                    choices=list(pac.CONFIDENCE_BASES))
    ap.add_argument("--run-b", required=True)
    ap.add_argument("--config-b", required=True)
    ap.add_argument("--basis-b", required=True,
                    choices=list(pac.CONFIDENCE_BASES))
    ap.add_argument("--run-date", required=True)
    ap.add_argument("--dataset-dir", default="conformance/dataset")
    ap.add_argument("--out-dir", default=None,
                    help="default: docs/reports/r6-comparison-<run-date>")
    ap.add_argument("--check", action="store_true",
                    help="regenerate in memory and compare byte-for-byte "
                         "with the committed copies; exit 2 on drift")
    args = ap.parse_args()
    out_dir = Path(args.out_dir) if args.out_dir else None
    kwargs = dict(run_a=args.run_a, config_a=args.config_a,
                  basis_a=args.basis_a, run_b=args.run_b,
                  config_b=args.config_b, basis_b=args.basis_b,
                  run_date=args.run_date, dataset_dir=Path(args.dataset_dir))
    try:
        if args.check:
            target = out_dir or (_CONFORMANCE_DIR.parent / "docs" / "reports"
                                 / f"r6-comparison-{args.run_date}")
            drift = check_comparison(target, **kwargs)
            if drift:
                for d in drift:
                    print(f"DRIFT: {d}", file=sys.stderr)
                return 2
            print(f"CHECK OK: {target}/{REPORT_MD} + {REPORT_JSON} are "
                  "byte-identically reproducible from the committed arm "
                  "artifacts")
            return 0
        res = build_comparison(**kwargs, out_dir=out_dir)
        for name in sorted(res["files"]):
            print(f"wrote {res['out_dir']}/{name}")
        return 0
    except (ValueError, FileNotFoundError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
