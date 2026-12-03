#!/usr/bin/env python3
"""Deterministic R4 calibration report builder (issue #46).

Renders `docs/reports/r4-calibration-<date>/{report.md,summary.json}` from
the committed D-R4-10 config (`conformance/eval_r4/calibration_config.json`,
loaded through the full loader), the COMMITTED capture records and the
frozen dataset cases (metrics.py joins the golds). Every number in the
report is derivable from committed artifacts by the committed modules —
no hand transcription anywhere.

What the report carries (design `docs/r4-calibration-design.md`):

- **D-R4-6 (held-out evaluation).** Per contract on the TEST split at the
  config's chosen tau: the headline selective risk (errors among decided)
  with a two-sided Clopper-Pearson interval (exact-rational bisection,
  pinned decimal rendering — `certify.render_fixed`), coverage, and the
  reliability metrics (ECE / Brier / NLL for noul; accuracy + cost regret
  for act; next-step error classes for tool) computed over DECIDED units
  only, reusing `metrics.observe_unit` / `metrics._type_metrics` verbatim.
- **D-R4-11 (report discipline).** The 30-decided-unit floor applies PER
  PRINTED GROUP (contract x split, calibration and test separately): a
  group below the floor has its risk row and reliability table OMITTED
  loudly with an explicit below-floor note; a contract with BOTH groups
  below the floor shows accounting rows only. The procedural note (the
  frozen-before-held-out argument of design section 0), the
  exchangeability assumption with its cluster caveat, and the N=1
  sample-size caveats are rendered verbatim.
- **D-R4-9 (wrong-loop incidence).** Per contract on BOTH splits: the
  fraction of units whose response loop index differs from the config's
  loopIdx (units the loop binding would gate down at ANY tau). The
  mirror of the gate's loop agreement lives in `_classify`: a wrong-loop
  unit is classified ABSTAINED (loop_gated) in this module's own pass —
  the evaluation never counts a unit the config gate would defer.
- **Design section 4 (risk-coverage curve).** The curve sweeps tau over
  the full grid ON THE TEST SPLIT with per-point denominators and the
  frozen chosen point marked; it is labeled a post-hoc description of
  the frontier — NOT a selection input (the pre-registered rule is
  D-R4-4 on calibration only).

Determinism: no clock, no RNG, no git SHA in metric code paths; the run
date comes from --run-date (directory name + provenance only); contract
and split ordering are pinned; floats render at fixed precision.
`--check` regenerates both files in memory, compares byte-for-byte with
the committed copies, and additionally verifies that the committed
summary's config sha256 equals the sha256 of the CURRENT config bytes —
a config that drifted after the report was written refuses.

Run standalone:
  python3 conformance/eval_r4/build_calibration_report.py \
      --run-dir conformance/eval_r3/run_r3-2026-12-03 \
      --run-date 2026-12-03 [--dataset-dir conformance/dataset] [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR), str(_CONFORMANCE_DIR / "eval_r3")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import certify  # noqa: E402
import eval_r3.build_report as r3build  # noqa: E402  (run loading + completeness)
import metrics  # noqa: E402
import select_thresholds as st  # noqa: E402

# Pinned presentation order (config contract order; the config always
# carries all four contracts).
CONTRACT_ORDER = ("noul", "act", "tool", "score")

CANONICAL_CONFIG_REL = "conformance/eval_r4/calibration_config.json"

# The response field the loop binding reads, per contract (the mirror of
# the adapter response shapes; `metrics.gate_payload` binds the loop FROM
# the response on the honest call-site, so this module's own loop gate is
# what the CONFIG gate would add on top).
LOOP_KEY = {
    "noul": "loopIdx",
    "act": "confidenceLoopIdx",
    "tool": "confidenceLoopIdx",
    "score": "confidenceLoopIdx",
    "choice": "loopIdx",
    "multi": None,
}

# Rendered verbatim (D-R4-11: the report must contain these, verbatim).
PROCEDURAL_NOTE = (
    "Procedural note (D-R4-2 / design section 0): the thresholds in the "
    "config were selected on the calibration split ONLY — the selection API "
    "structurally refuses non-calibration records — and the config artifact "
    "was frozen and hash-pinned before this held-out evaluation pass. The "
    "engine confidences were captured with no threshold involved (the "
    "engine never sees tau; the capture pipeline records the raw normalized "
    "response verbatim), so applying a later-chosen tau to the committed "
    "test-split records is a held-out EVALUATION pass, not a re-capture: "
    "post-hoc gating cannot influence the gated numbers.")
EXCHANGE_CAVEAT = (
    "Exchangeability is the load-bearing assumption of every certified row: "
    "the fixed-sequence guarantee holds under unit-level exchangeability of "
    "calibration units. Dataset cases cluster by source (at most 3 cases "
    "per cluster), so exchangeability is claimed at case level at best; "
    "each certified config row carries the guarantee note inline (P3-2).")
SAMPLE_SIZE_CAVEAT = (
    "Sample-size caveat (R2 discipline, D-R3-11 headline N=1): all numbers "
    "describe this run of this engine revision; calibration splits hold "
    "60-80 units per contract and test splits 100-200; no cross-revision "
    "claim is made. CP intervals cover proportions only; ECE/NLL/regret are "
    "printed with their denominators, without fabricated intervals.")
SELECTIVE_RISK_NOTE = (
    "Selective-risk framing: the risk-coverage trade-off follows the "
    "selective-classification literature (Chow 1970; El-Yaniv & Wiener "
    "2010; Geifman & El-Yaniv 2017) — abstention alone is not success; the "
    "trade-off is the result (#46 scope).")
CURVE_LABEL = (
    "post-hoc description of the test-split frontier — NOT a selection "
    "input (selecting on it would be test-set tuning; the pre-registered "
    "rule is D-R4-4 on calibration only)")
CALIB_ROLE_LABEL = (
    "tuning inputs, not evidence (D-R3-10/D-R4-2)")
TEST_ROLE_LABEL = (
    "held-out headline (D-R4-6)")


def _fmt_frac(f) -> str:
    if f is None:
        return "n/a (no units)"
    if f["value"] is None:
        return f"{f['num']}/{f['den']} (denominator 0)"
    return f"{f['num']}/{f['den']} = {f['value']:.4f}"


def _fmt_float(v) -> str:
    return "n/a" if v is None else f"{v:.4f}"


def config_sha256(config_path) -> str:
    """The sha256 of the config artifact bytes (what summary.json pins)."""
    return hashlib.sha256(Path(config_path).read_bytes()).hexdigest()


def loop_of(qtype: str, d: dict):
    """The response's own loop index (None for loop-free contracts)."""
    key = LOOP_KEY[qtype]
    return None if key is None else d.get(key)


# --- the evaluation pass (D-R4-6 + D-R4-9) --------------------------------------

def _classify(qtype: str, records: list, cases: dict, tau: int,
              loop_idx) -> list:
    """One pass over a record slice at (tau, config loopIdx).

    decided/error semantics reused VERBATIM from R3
    (`metrics.observe_unit`, D-R4-5). On top of the honest call-site the
    CONFIG's loop gate is mirrored: a decided unit whose response loop
    index differs from the config loopIdx is reclassified ABSTAINED with
    the `loop_gated` flag — exactly what the real adapter gate with the
    config's Calib objects would do (tooth 4 proved wrong-loop
    abstention on the live adapter; this module never re-implements the
    arithmetic, only applies the gate's own consequence)."""
    units = []
    for r in records:
        case = cases.get(r["case_id"])
        if case is None:
            raise ValueError(
                f"{r['case_id']}: record without a frozen case")
        obs = metrics.observe_unit(r, case, tau)
        if obs["cls"] == "decided" and loop_idx is not None:
            if loop_of(qtype, r["normalized"]) != loop_idx:
                obs["cls"] = "abstained"
                obs["loop_gated"] = True
        units.append(obs)
    return units


def _split_records(qtype: str, records: list, cases: dict, split: str) -> list:
    return [r for r in records
            if r["qtype"] == qtype
            and cases[r["case_id"]]["split"] == split]


def _loop_incidence(qtype: str, records: list, cases: dict, loop_idx):
    """D-R4-9: fraction of units whose response loop index != config
    loopIdx (gated down purely by loop binding at ANY tau). Denominator =
    units with a readable loop index; units without one are counted
    separately. `loop_idx=None` (not_selectable) -> None."""
    if loop_idx is None:
        return None
    readable = mismatched = unobservable = 0
    for r in records:
        if r["outcome"] != "ok" or r.get("normalized") is None:
            continue
        lv = loop_of(qtype, r["normalized"])
        if type(lv) is not int:
            unobservable += 1
            continue
        readable += 1
        if lv != loop_idx:
            mismatched += 1
    return {"readable": readable, "mismatched": mismatched,
            "unobservable": unobservable,
            "rate": metrics.frac(mismatched, readable) if readable else None}


def _group(qtype: str, records: list, cases: dict, tau: int, loop_idx) -> dict:
    """One (contract x split) group at the chosen point, with the D-R4-11
    floor applied PER GROUP: below-floor -> accounting rows + note, the
    risk row and the reliability table omitted."""
    units = _classify(qtype, records, cases, tau, loop_idx)
    n = len(units)
    decided = [u for u in units if u["cls"] == "decided"]
    counts = {
        "n": n,
        "decided": len(decided),
        "abstained": sum(1 for u in units if u["cls"] == "abstained"),
        "invalid": sum(1 for u in units if u["cls"] == "invalid"),
        "loop_gated_abstained":
            sum(1 for u in units if u.get("loop_gated")),
    }
    assert (counts["decided"] + counts["abstained"] + counts["invalid"]
            == counts["n"]), f"{qtype}: taxonomy does not reconcile"
    k = sum(1 for u in decided if u["correct"] is not True)
    g = {
        "counts": counts,
        "coverage": metrics.frac(counts["decided"], n) if n else None,
        "errors": k,
        "selective_risk": (metrics.frac(k, len(decided))
                           if decided else None),
        "below_floor": counts["decided"] < metrics.HEADLINE_FLOOR,
        "floor": metrics.HEADLINE_FLOOR,
    }
    if g["below_floor"]:
        g["floor_note"] = (
            f"decided={counts['decided']} < {metrics.HEADLINE_FLOOR}: the "
            "risk row and the reliability table are OMITTED for this group "
            "(D-R4-11 floor per printed group)")
    else:
        lo, hi = certify.cp_interval(len(decided), k)
        g["cp_interval"] = {
            "alpha": {"num": certify.CP_ALPHA.numerator,
                      "den": certify.CP_ALPHA.denominator},
            "lower": certify.render_fixed(lo),
            "upper": certify.render_fixed(hi),
            "note": "two-sided Clopper-Pearson, exact-rational bisection "
                    "to the pinned 1e-15, rendered at 15 decimals "
                    "(D-R4-6a: endpoints are irrational — the tail "
                    "comparisons are exact, the rendering is pinned)"}
        g["metrics"] = metrics._type_metrics(qtype, decided)
    return g


def _curve(qtype: str, records: list, cases: dict, loop_idx) -> list:
    """Design section 4: the risk-coverage curve over the full grid on
    the TEST split, per-point denominators attached. Selection NEVER
    reads this (the pre-registered rule is calibration-only)."""
    pts = []
    total = len(records)
    for tau in range(0, 101):
        units = _classify(qtype, records, cases, tau, loop_idx)
        dec = [u for u in units if u["cls"] == "decided"]
        k = sum(1 for u in dec if u["correct"] is not True)
        pts.append({"tau": tau, "n_decided": len(dec),
                    "n_total": total,
                    "coverage": (len(dec) / total) if total else None,
                    "risk": (k / len(dec)) if dec else None})
    return pts


# --- summary ---------------------------------------------------------------------

def build_summary(run_dir, run_date: str, *, cfg: dict | None = None,
                  config_path=None, dataset_dir=None,
                  cases: dict | None = None) -> dict:
    """The full R4 report summary. Canonical path: config from
    `config_path` through the full loader (schema + semantic mirror),
    golds via `metrics.load_golds_dataset`. Tests may pass `cfg` /
    `cases` directly (fixtures)."""
    if not run_date:
        raise ValueError("run_date is required (CLI-pinned; no clock in "
                         "metric code paths)")
    if config_path is None:
        config_path = _HERE / "calibration_config.json"
    if cfg is None:
        cfg = st.load_config(config_path)
    run_dir = Path(run_dir)
    run_manifest, records = r3build.load_run(run_dir)
    if run_manifest.get("run_tier") != "R3":
        raise ValueError(
            f"expected run_tier R3, got {run_manifest.get('run_tier')!r}")
    r3build._check_completeness(run_manifest, records)
    if cases is None:
        if dataset_dir is None:
            raise ValueError("either dataset_dir or cases must be given")
        cases = metrics.load_golds_dataset(Path(dataset_dir), run_manifest)
    # The report does not guess split roles (D-R3-10 discipline).
    known = {"test", "calibration", "dev"}
    splits = {cases[r["case_id"]]["split"] for r in records}
    unknown = splits - known
    if unknown:
        raise ValueError(f"unknown split(s) {sorted(unknown)} in the run "
                         "— the R4 report does not guess roles")
    sha = config_sha256(config_path)
    sel = cfg["selection"]
    provenance = {
        "run_id": run_dir.name,
        "run_date": run_date,
        "engine": run_manifest.get("engine"),
        "dataset_sha256": run_manifest.get("dataset_sha256"),
        "config_path": CANONICAL_CONFIG_REL,
        "config_sha256": sha,
        "config_version": cfg.get("config_version"),
        "selection_rules": sel["rule_ids"],
        "r_star": sel["r_star"], "delta": sel["delta"],
        "grid": sel["grid"], "sequence_order": sel["sequence_order"],
        "records_joined": len(records),
        "headline_floor": metrics.HEADLINE_FLOOR,
        "determinism": "no clock, no RNG, no git SHA in metric code paths; "
                       "run_date is CLI-pinned",
    }
    contracts: dict = {}
    for qtype in CONTRACT_ORDER:
        entry = cfg["contracts"][qtype]
        contracts[qtype] = _contract_summary(
            qtype, entry, records, cases)
    return {"provenance": provenance, "contracts": contracts,
            "notes": {"procedural": PROCEDURAL_NOTE,
                      "exchangeability": EXCHANGE_CAVEAT,
                      "sample_size": SAMPLE_SIZE_CAVEAT,
                      "selective_risk": SELECTIVE_RISK_NOTE,
                      "curve": CURVE_LABEL,
                      "calibration_role": CALIB_ROLE_LABEL,
                      "test_role": TEST_ROLE_LABEL}}


def _contract_summary(qtype: str, entry: dict, records: list,
                      cases: dict) -> dict:
    if entry.get("status") == "not_selectable":
        # D-R4-7: accounting rows only; no tau anywhere in the report.
        counts = {}
        for split in ("test", "calibration"):
            recs = _split_records(qtype, records, cases, split)
            counts[split] = {"n": len(recs)}
        return {"status": "not_selectable",
                "reason": entry.get("reason"),
                "groups": counts,
                "loop_incidence": {"test": None, "calibration": None}}
    tau = entry["tau"]
    loop = entry["loopIdx"]
    out = {
        "status": "selected",
        "tau": tau, "loopIdx": loop,
        "rule_id": entry["rule_id"],
        "certified": entry["certified"],
        "carried_pinned": entry["carried_pinned"],
        "guarantee_note": entry["guarantee_note"],
        "n_decided_calib": entry["n_decided_calib"],
        "k_errors_calib": entry["k_errors_calib"],
    }
    groups = {}
    for split, label in (("test", TEST_ROLE_LABEL),
                         ("calibration", CALIB_ROLE_LABEL)):
        g = _group(qtype, _split_records(qtype, records, cases, split),
                   cases, tau, loop)
        g["role"] = label
        groups[split] = g
    out["groups"] = groups
    # Internal cross-check: the evaluation pass at the chosen point on the
    # CALIBRATION split must reproduce the config's own (n, k) — the
    # config was emitted by the same semantics (D-R4-5), any mismatch is
    # a pipeline drift, never a number to print.
    if (groups["calibration"]["counts"]["decided"] != entry["n_decided_calib"]
            or groups["calibration"]["errors"] != entry["k_errors_calib"]):
        raise ValueError(
            f"{qtype}: the evaluation pass on the calibration split "
            f"(n={groups['calibration']['counts']['decided']}, "
            f"k={groups['calibration']['errors']}) does not reproduce the "
            f"config entry (n={entry['n_decided_calib']}, "
            f"k={entry['k_errors_calib']}) — pipeline drift")
    out["curve"] = {
        "label": CURVE_LABEL,
        "chosen_tau": tau,
        "points": _curve(qtype, _split_records(qtype, records, cases,
                                               "test"),
                         cases, loop)}
    out["loop_incidence"] = {
        split: _loop_incidence(qtype,
                               _split_records(qtype, records, cases, split),
                               cases, loop)
        for split in ("test", "calibration")}
    # Run-wide loop-consistency observation (D-R4-9 provenance item).
    loops = set()
    for r in records:
        if r["outcome"] != "ok" or r.get("normalized") is None:
            continue
        lv = loop_of(qtype, r["normalized"])
        if type(lv) is int:
            loops.add(lv)
    out["loop_values_observed_run_wide"] = sorted(loops)
    return out


# --- rendering --------------------------------------------------------------------

def _render_selection_row(qtype: str, c: dict) -> list[str]:
    if c["status"] == "not_selectable":
        return [f"- {qtype}: NOT SELECTABLE — {c['reason']} "
                "(D-R4-7; no tau anywhere in this report)"]
    lines = [
        f"- {qtype}: tau={c['tau']} loopIdx={c['loopIdx']} "
        f"rule_id={c['rule_id']!r} certified={c['certified']} "
        f"carried_pinned={c['carried_pinned']} "
        f"calibration n_decided={c['n_decided_calib']} "
        f"k_errors={c['k_errors_calib']}"]
    if c["certified"]:
        lines.append(f"      guarantee: {c['guarantee_note']} (P3-2, inline "
                     "on every certified row)")
    return lines


def _render_risk(g: dict) -> list[str]:
    lines = [
        f"  - counts: n={g['counts']['n']} decided={g['counts']['decided']} "
        f"abstained={g['counts']['abstained']} "
        f"invalid={g['counts']['invalid']} "
        f"loop_gated_abstained={g['counts']['loop_gated_abstained']} "
        f"(D-R4-9 loop mirror: a wrong-loop unit abstains at ANY tau)",
        f"  - coverage (decided/total): {_fmt_frac(g['coverage'])}"]
    if g["below_floor"]:
        lines.append(f"  - FLOOR: {g['floor_note']}")
        return lines
    cp = g["cp_interval"]
    lines.append(
        f"  - selective risk (errors/decided): {_fmt_frac(g['selective_risk'])}"
        f"  CP95% [{cp['lower']}, {cp['upper']}] ({cp['note']})")
    return lines


def _render_metrics(qtype: str, m: dict) -> list[str]:
    """The reliability block of an at-floor group (denominators travel
    with every number; the conditioning on conf >= tau is stated)."""
    lines = ["  - reliability metrics over DECIDED units only at the "
             "chosen tau (conditioning: conf >= tau AND loop agreement, "
             "D-R4-6c):"]
    if qtype in ("noul",):
        ece = m["ece"]
        lines.append(
            f"      - ECE (scheme={ece['scheme']}, exact integer "
            f"arithmetic): {_fmt_frac(ece['exact'])} over N={ece['N']}")
        lines.append(
            "        bins [lo,hi) with the FINAL edge inclusive — "
            "n / correct / mean_conf:")
        for b in ece["bins"]:
            if b["n"]:
                lines.append(
                    f"          [{b['lo']},{b['hi']}):  n={b['n']}  "
                    f"correct={b['correct']}  "
                    f"mean_conf={_fmt_frac(metrics.frac(b['conf_sum'], b['n']))}")
        nll = m["nll"]
        lines.append(
            f"      - NLL (only over p(gold) > 0, zero-policy WITHOUT "
            f"clamps, D-R3-4): mean {_fmt_float(nll['mean'])} over "
            f"n={nll['n']}; zero-probability-on-gold hard failures: "
            f"{nll['zero_gold_on_probs']} (counted separately)")
        lines.append(
            f"      - Brier (exact, D-R3-5): {_fmt_frac(m['brier']['exact'])} "
            "(sum_k (p_k - 100*y_k)^2 / (10000*N))")
    elif qtype == "act":
        lines.append(
            f"      - selection_accuracy {_fmt_frac(m['selection_accuracy'])}")
        r = m["cost_regret"]
        lines.append(
            f"      - cost_regret (exactCostNum basis, D-R3-6): "
            f"sum_exact_num={r['sum_exact_num']} hundredths over n={r['n']} "
            f"decided; mean {_fmt_frac(r['mean_exact_num'])} "
            f"(= {r['mean_display']} on the /100 display scale)")
    elif qtype == "tool":
        e = m["next_step_error"]
        lines.append(
            f"      - next_step_error (D-R3-7): correct={e['correct']} "
            f"wrong_step={e['wrong_step']} unlisted={e['unlisted']} over "
            f"n={e['n']}; error_rate {_fmt_frac(e['error_rate'])}")
    elif qtype == "score":
        lines.append(
            f"      - MAE {_fmt_frac(m['mae'])}; bias {_fmt_frac(m['bias'])}; "
            f"RMSE {_fmt_float(m['rmse'])}")
    return lines


def _render_incidence(qtype: str, inc: dict) -> list[str]:
    if inc is None:
        return ["  - wrong-loop incidence: n/a (not_selectable contract "
                "carries no config loopIdx, D-R4-9)"]
    lines = [
        "  - wrong-loop incidence (D-R4-9; fraction of units whose "
        "response loop index != config loopIdx — gated down purely by "
        "loop binding at ANY tau):"]
    for split in ("test", "calibration"):
        i = inc[split]
        lines.append(
            f"      - {split}: {_fmt_frac(i['rate'])} over "
            f"readable={i['readable']} (mismatched={i['mismatched']}, "
            f"unobservable={i['unobservable']})")
    return lines


def _render_curve(c: dict) -> list[str]:
    lines = [
        f"  - risk-coverage curve over the full grid on the TEST split "
        f"({c['label']}); chosen point tau={c['chosen_tau']} marked with '*':",
        "        tau  n_decided/n_total  coverage  risk"]
    for p in c["points"]:
        mark = "*" if p["tau"] == c["chosen_tau"] else " "
        risk = "n/a" if p["risk"] is None else f"{p['risk']:.4f}"
        cov = "n/a" if p["coverage"] is None else f"{p['coverage']:.4f}"
        lines.append(
            f"    {mark}{p['tau']:>3}  {p['n_decided']:>4}/{p['n_total']:<4}"
            f"  {cov:>8}  {risk:>8}")
    return lines


def _render_contract(qtype: str, c: dict) -> list[str]:
    lines = [f"### {qtype}"]
    lines += _render_selection_row(qtype, c)
    if c["status"] == "not_selectable":
        for split in ("test", "calibration"):
            lines.append(
                f"  - {split}: n={c['groups'][split]['n']} units "
                "(accounting only; not selectable, D-R4-7)")
        lines += _render_incidence(qtype, c["loop_incidence"]["test"])
        return lines
    lines.append(f"  - held-out (test) — {TEST_ROLE_LABEL}:")
    lines += _render_risk(c["groups"]["test"])
    if not c["groups"]["test"]["below_floor"]:
        lines += _render_metrics(qtype, c["groups"]["test"]["metrics"])
    lines.append(f"  - calibration — {CALIB_ROLE_LABEL}:")
    lines += _render_risk(c["groups"]["calibration"])
    if not c["groups"]["calibration"]["below_floor"]:
        lines += _render_metrics(qtype,
                                 c["groups"]["calibration"]["metrics"])
    lines += _render_incidence(qtype, c["loop_incidence"])
    lines += _render_curve(c["curve"])
    return lines


def render_report_md(summary: dict) -> str:
    p = summary["provenance"]
    eng = p.get("engine") or {}
    L: list[str] = []
    L.append(f"# R4 Calibration Report — {p['run_id']}")
    L.append("")
    L.append(f"Run date: {p['run_date']} (CLI-pinned; no clock in metric "
             "code paths)")
    L.append(f"Headline floor: {p['headline_floor']} decided units PER "
             "PRINTED GROUP (contract x split, calibration and test "
             "separately) — a below-floor group loses its risk row and "
             "reliability table loudly, D-R4-11")
    L.append("")
    L.append("## Procedural note (frozen before held-out)")
    L.append("")
    L.append(f"- {summary['notes']['procedural']}")
    L.append(f"- {summary['notes']['exchangeability']}")
    L.append(f"- {summary['notes']['sample_size']}")
    L.append(f"- {summary['notes']['selective_risk']}")
    L.append("")
    L.append("## Pins (config artifact + provenance)")
    L.append("")
    L.append(f"- config: `{p['config_path']}` version "
             f"{p['config_version']!r}, sha256={p['config_sha256']} "
             "(the report embeds the hash, not a copy, D-R4-11)")
    L.append(f"- selection rules: {', '.join(p['selection_rules'])}; "
             f"r*={p['r_star']['num']}/{p['r_star']['den']}, "
             f"delta={p['delta']['num']}/{p['delta']['den']}, grid "
             f"{p['grid']['min']}..{p['grid']['max']} step "
             f"{p['grid']['step']}, order: {p['sequence_order']}")
    L.append(f"- engine: provider={eng.get('provider')!r} "
             f"model={eng.get('model')!r} requested revision="
             f"{eng.get('revision')!r}")
    L.append(f"- calibration_version: {eng.get('calibration_version')!r} "
             "(the engine's own pin; orthogonal to the tau selection, "
             "design section 0)")
    L.append(f"- dataset_sha256: {p['dataset_sha256']} (cross-checked "
             "against the frozen manifest at report build — drift refuses)")
    L.append(f"- records joined: {p['records_joined']} (completeness "
             "asserted against the run manifest — a partial run refuses)")
    L.append("")
    L.append("## Selected operating points (from the frozen config)")
    L.append("")
    for qtype in CONTRACT_ORDER:
        L += _render_selection_row(qtype, summary["contracts"][qtype])
    L.append("")
    L.append("## Per-contract held-out evaluation")
    L.append("")
    for qtype in CONTRACT_ORDER:
        L += _render_contract(qtype, summary["contracts"][qtype])
        L.append("")
    L.append("## Traceability")
    L.append("")
    L.append("- Every number above is derivable from the committed config "
             "artifact, committed records and committed cases by the "
             "committed modules (metrics.py joins the golds; "
             "certify.py carries the exact binomial arithmetic). "
             "summary.json keeps the raw counts beside every derived "
             "quantity; `build_calibration_report.py --check` regenerates "
             "both files byte-for-byte and re-verifies the config sha256 "
             "pin.")
    L.append("")
    return "\n".join(L)


def render_summary_json(summary: dict) -> str:
    return json.dumps(summary, ensure_ascii=False, indent=2,
                      sort_keys=True) + "\n"


# --- build / check ----------------------------------------------------------------

def build_report(run_dir, run_date: str, *, cfg=None, config_path=None,
                 dataset_dir=None, cases=None, out_dir: Path | None = None,
                 write: bool = True) -> dict:
    """Render (and by default write) the two report files. Returns
    {out_dir, files: {name: bytes}} — the in-memory bytes are what a
    --check compares against the committed copies."""
    summary = build_summary(run_dir, run_date, cfg=cfg,
                            config_path=config_path,
                            dataset_dir=dataset_dir, cases=cases)
    if out_dir is None:
        out_dir = (_CONFORMANCE_DIR.parent / "docs" / "reports"
                   / f"r4-calibration-{run_date}")
    out_dir = Path(out_dir)
    files = {"report.md": render_report_md(summary).encode("utf-8"),
             "summary.json": render_summary_json(summary).encode("utf-8")}
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (out_dir / name).write_bytes(data)
    return {"out_dir": str(out_dir), "files": files}


def check_report(run_dir, run_date: str, committed_dir, *, cfg=None,
                 config_path=None, dataset_dir=None,
                 cases=None) -> list[str]:
    """Tooth 6: regenerate both files in memory, compare byte-for-byte
    with the committed copies, and verify the committed summary pins the
    sha256 of the CURRENT config bytes. Returns drift messages (empty =
    identical)."""
    committed_dir = Path(committed_dir)
    if config_path is None:
        config_path = _HERE / "calibration_config.json"
    fresh = build_report(run_dir, run_date, cfg=cfg,
                         config_path=config_path, dataset_dir=dataset_dir,
                         cases=cases, write=False)["files"]
    drift = []
    for name, data in fresh.items():
        path = committed_dir / name
        if not path.exists():
            drift.append(f"{name}: missing from {committed_dir}")
        elif path.read_bytes() != data:
            drift.append(f"{name}: regenerated bytes differ from {path} "
                         "(report drift — the committed report is not "
                         "reproducible from the committed artifacts)")
    for name in ("report.md", "summary.json"):
        if name not in fresh and (committed_dir / name).exists():
            drift.append(f"{name}: committed but not rendered (stale file?)")
    # The config-sha pin: a config that drifted AFTER the report was
    # written makes the committed summary's sha stale (the byte compare
    # above only catches drifts that change the summary content).
    spath = committed_dir / "summary.json"
    if spath.exists():
        try:
            committed = json.loads(spath.read_text("utf-8"))
            want = config_sha256(config_path)
            got = (committed.get("provenance") or {}).get("config_sha256")
            if got != want:
                drift.append(
                    "summary.json: config_sha256 pin mismatch (committed "
                    f"{got!r} != sha256 of the current config bytes {want!r}) "
                    "— the config drifted after the report was written")
        except json.JSONDecodeError as e:
            drift.append(f"summary.json: not valid JSON ({e})")
    return drift


def main() -> int:
    ap = argparse.ArgumentParser(
        description="R4 calibration report builder (issue #46): "
                    "deterministic report.md + summary.json from the "
                    "committed config, run records and frozen cases")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--run-date", required=True,
                    help="run date for the directory name + provenance "
                         "(CLI-pinned; no clock in metric paths)")
    ap.add_argument("--dataset-dir", default="conformance/dataset")
    ap.add_argument("--config", default=str(_HERE / "calibration_config.json"))
    ap.add_argument("--out-dir", default=None,
                    help="default: docs/reports/r4-calibration-<run-date>")
    ap.add_argument("--check", action="store_true",
                    help="regenerate in memory and compare with the "
                         "committed copies (tooth 6); exit 2 on drift")
    args = ap.parse_args()
    out_dir = Path(args.out_dir) if args.out_dir else None
    try:
        if args.check:
            target = out_dir or (_CONFORMANCE_DIR.parent / "docs" / "reports"
                                 / f"r4-calibration-{args.run_date}")
            drift = check_report(args.run_dir, args.run_date, target,
                                 config_path=Path(args.config),
                                 dataset_dir=Path(args.dataset_dir))
            if drift:
                for d in drift:
                    print(f"DRIFT: {d}", file=sys.stderr)
                return 2
            print(f"CHECK OK: {target} is byte-identically reproducible "
                  "from the committed artifacts")
            return 0
        res = build_report(args.run_dir, args.run_date,
                           config_path=Path(args.config),
                           dataset_dir=Path(args.dataset_dir),
                           out_dir=out_dir)
        for name in sorted(res["files"]):
            print(f"wrote {res['out_dir']}/{name}")
        return 0
    except (ValueError, FileNotFoundError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
