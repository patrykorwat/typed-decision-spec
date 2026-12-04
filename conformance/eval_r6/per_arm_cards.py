#!/usr/bin/env python3
"""R6 slice 3b — per-arm metric cards (D-R6-4, issue #57).

Each arm gets a report card built by the R3 `metrics.py`/`build_report.py`
machinery VERBATIM: the card's every metric number comes from
`build_report.build_summary` over that arm's committed run (same gold
join, same D-R3-8 taxonomy, same 30-decided floors, same completeness and
dataset-hash refusals).  The card NEVER recomputes a metric; the one
number it adds (the bridged token-cost axis, below) comes from a named,
tooth-tested helper over the SAME records R3 consumed.

The n/a / caption / eligibility rendering is implemented ONLY in this
eval_r6 layer (judge B6/F1): eval_r3 modules are untouched by
construction — the committed R3 card stays byte-identical BY CONSTRUCTION,
and the R3 `--check` pin in eval_r3 tests keeps enforcing it.

Design decisions (pre-registered here BEFORE the implementation):

1.  RENDERING.  The card has its own deterministic renderer that reuses
    R3's format helpers (`build_report._fmt_frac`, `_fmt_float`,
    `_render_ece`, `_render_cost`) but adds eval_r6 sections.  Rendering
    drift is caught by the in-suite byte-identical pin (tooth), never by
    hope.
2.  ELICITED-CONFIDENCE CAPTION.  When the arm's confidence basis is
    `elicited-self-report`, every rendered group whose contract metrics
    read confidence (choice/noul/multi: ECE, NLL, Brier) carries a
    per-table caption stating the elicitation (self-reported ≠
    calibrated).  act/tool contract metrics do NOT read confidence
    (selection is adapter-computed from the case's exact costs; next-step
    error is vocabulary membership) — those groups render no caption:
    a caption on a table that reads no confidence would be noise.
3.  GATING ROWS.  Per contract, from the arm's committed R4 calibration
    config (loader-validated) + the basis, via the VERBATIM reuse of
    `per_arm_calibration._arm_eligibility` — the tooth-6 invariant guard
    (an elicited arm never renders eligible, whatever its config says)
    is inherited, not re-implemented.  `per_arm_calibration.
    arm_descriptor` is reused verbatim for the basis/disclosure
    cross-check and the config/manifest sha256 provenance.
4.  COST-AXIS BRIDGE (O3).  R3's `cost_axis` reads Jev's live-verified
    `input_tokens`; an arm whose usage blocks carry the native Mistral
    keys (`prompt_tokens`/`completion_tokens`) but are otherwise COMPLETE
    falls back to the byte-proxy in the R3 layer.  The eval_r6 bridge
    replaces that fallback with a token-cost row computed from the arm's
    native keys — ONLY when EVERY executed record of the group carries a
    usable native block (O3-style completeness, D-R6-4: "token-cost axis
    renders only if arm-B usage is complete").  An incomplete group keeps
    R3's proxy line untouched; the two modes are never mixed (D-R3-12).
    Both totals are reported (prompt headline, completion beside — no
    input-only billing claim is inherited from Jev), plus the R3-parity
    decided-only variant over the same decided set R3 computed.
5.  N/A RENDERING.  A contract type absent from the run renders no metric
    rows and is listed loudly in the card's scope statement (same content
    discipline as R3's O2 note); a zero-unit denominator renders n/a
    through R3's own helpers.
6.  COMMITTED ARTIFACTS.  Cards live in the committed cross-arm report
    directory (`docs/reports/r6-comparison-<date>/arm_<L>-card.{md,json}`);
    slice 4's comparison report joins the same directory.  Both committed
    cards are pinned byte-identically in-suite (`--check`).

Zero changes to eval_r3/eval_r4/eval_r5 modules (D-R6-9); no engine
calls; no clock (the date is CLI-pinned); JSON canonical (sort_keys,
indent=2).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_CONFORMANCE_DIR), str(_HERE), str(_CONFORMANCE_DIR / "eval_r3"),
           str(_CONFORMANCE_DIR / "eval_r4")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_report as br  # noqa: E402  (R3 report machinery, reused verbatim)
import metrics  # noqa: E402  (R3 gold join + metric definitions, reused verbatim)
import per_arm_calibration as pac  # noqa: E402  (descriptor + eligibility reuse)
import select_thresholds  # noqa: E402  (R4 config loader, reused verbatim)

ARTIFACT_VERSION = "r6-arm-card-v1"
DESIGN_NOTE = "docs/r6-multi-model-design.md section 4 (D-R6-4)"
ELICITED_CAPTION = (
    "caption (elicited arm, D-R6-4): the confidence-dependent tables in "
    "this group (ECE, NLL, Brier) compute over ELICITED self-reported "
    "confidence — self-reported ≠ calibrated; the arm is NOT gated "
    "(R1 rule, no native distributions)")
NO_DIST_NOTE = (
    "no_declared_distribution counts decided units whose normalized shape "
    "carries no native distribution (act/tool on an elicited arm) — they "
    "stay decided under the D-R3-9 flag and are never gated (R1 rule).")
BRIDGE_NOTE = (
    "R3's token rule reads Jev's live-verified input_tokens; this arm's "
    "usage blocks carry the native prompt_tokens/completion_tokens keys — "
    "the eval_r6 bridge (D-R6-4) renders the token axis ONLY because "
    "usage is O3-complete in this group; an incomplete group would keep "
    "R3's byte-proxy line.  The two modes are never mixed (D-R3-12).")
CONF_TYPES = ("choice", "noul", "multi")  # contract metrics that read confidence
USAGE_KEY = "prompt_tokens"       # native (Mistral) usage keys
USAGE_SIDECAR = "completion_tokens"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _sha256_modules() -> dict:
    return {
        "eval_r6/per_arm_cards.py": _sha256_file(Path(__file__)),
        "eval_r6/per_arm_calibration.py": _sha256_file(
            Path(pac.__file__)),
        "eval_r3/metrics.py": _sha256_file(Path(metrics.__file__)),
        "eval_r3/build_report.py": _sha256_file(Path(br.__file__)),
    }


# --- cost-axis bridge (O3; eval_r6-only, D-R6-4) --------------------------------

def _usable_native(record: dict) -> bool:
    u = record.get("usage")
    return (isinstance(u, dict) and u.get(USAGE_KEY) is not None
            and u.get(USAGE_SIDECAR) is not None)


def bridge_cost_axis(group_records: list[dict], r3_cost: dict,
                     decided_records: list[dict]) -> dict | None:
    """The bridged token-cost row for ONE group, or None when the bridge
    does not apply.

    Applies ONLY when (a) the R3 layer fell back to the byte-proxy
    (`mode == "proxy_bytes"`) — a Jev-shaped complete usage never lands
    there — and (b) EVERY executed record of the group carries a usable
    native usage block (O3 completeness).  Both totals are exact integer
    sums over the same records R3 consumed; the decided-only variant is
    computed over the SAME decided set R3 used (parity with the R3 cost
    shape, executed-unit denominators, D-R3-12).
    """
    if r3_cost.get("mode") != "proxy_bytes":
        return None
    n = len(group_records)
    if not n or not all(_usable_native(r) for r in group_records):
        return None
    total_prompt = sum(r["usage"][USAGE_KEY] for r in group_records)
    total_completion = sum(r["usage"][USAGE_SIDECAR] for r in group_records)
    out = {
        "mode": "tokens",
        "usage_keys": [USAGE_KEY],
        "sidecar_keys": [USAGE_SIDECAR],
        "total_prompt_tokens": total_prompt,
        "total_completion_tokens": total_completion,
        "per_executed_unit": metrics.frac(total_prompt, n),
        "n": n,
        "note": BRIDGE_NOTE,
        "decided_only": None,
    }
    dn = len(decided_records)
    if dn:
        dp = sum(r["usage"][USAGE_KEY] for r in decided_records)
        dc = sum(r["usage"][USAGE_SIDECAR] for r in decided_records)
        out["decided_only"] = {
            "mode": "tokens", "n": dn,
            "total_prompt_tokens": dp, "total_completion_tokens": dc,
            "per_executed_unit": metrics.frac(dp, dn),
            "labeled": "decided-only variant, beside the executed-unit "
                       "denominator (D-R3-12)",
        }
    return out


# --- card assembly ---------------------------------------------------------------

def _gating_rows(cfg: dict, basis: str) -> list[dict]:
    """Per-contract gating rows from the arm's committed R4 config +
    the basis (reuse of `per_arm_calibration._arm_eligibility` verbatim
    — the tooth-6 guard is inherited)."""
    rows = []
    for qt in br.CONTRACT_ORDER:
        entry = cfg["contracts"].get(qt)
        if entry is None:
            continue
        rows.append({
            "contract": qt,
            "rule_id": entry.get("rule_id"),
            "tau": entry.get("tau"),
            "certified": entry.get("certified"),
            "gating_eligibility": pac._arm_eligibility(basis, entry),
        })
    return rows


def _usage_shape(records: list[dict]) -> str:
    """The observed usage-key shape across the run's records (loud label;
    the bridge keys off it implicitly via the proxy fallback)."""
    with_usage = [r for r in records if isinstance(r.get("usage"), dict)]
    if not with_usage:
        return "none (no usage blocks in the run)"
    keys = sorted(set().union(*(set(r["usage"]) for r in with_usage)))
    if "input_tokens" in keys:
        shape = "jev (input_tokens/output_tokens)"
    elif USAGE_KEY in keys:
        shape = f"mistral ({USAGE_KEY}/{USAGE_SIDECAR})"
    else:
        shape = "unknown keys: " + ", ".join(keys)
    return f"{shape}; blocks present on {len(with_usage)}/{len(records)} records"


def build_arm_card(run_dir, run_date: str, *, arm_label: str,
                   confidence_basis: str, config_path,
                   dataset_dir=None, cases=None,
                   out_dir=None, write: bool = True) -> dict:
    """One arm's card: {out_dir, files: {name: bytes}} (R3 build_report
    shape, so a --check compares the same way).  Every metric number is
    `build_report.build_summary` verbatim; the eval_r6 additions are the
    identity/pins block, the basis statement, the gating rows, the
    per-group elicited captions and the bridged cost axis."""
    if not run_date:
        raise ValueError("run_date is required (CLI-pinned; no clock in "
                         "card code paths)")
    run_dir = Path(run_dir)
    config_path = Path(config_path)
    # reuse the drift-table descriptor verbatim: basis/disclosure
    # cross-check (both directions refuse) + sha256 provenance
    desc = pac.arm_descriptor(arm_label, run_dir, config_path,
                              confidence_basis)
    run_manifest, records = br.load_run(run_dir)
    if cases is None:
        if dataset_dir is None:
            raise ValueError("either dataset_dir or cases must be given")
        cases = metrics.load_golds_dataset(Path(dataset_dir), run_manifest)
    # the R3 machinery, verbatim (completeness + floors + taxonomy all
    # enforced inside; a refusal here refuses the card)
    base = br.build_summary(run_dir, run_date, cases=cases)
    cfg = select_thresholds.load_config(config_path)

    # group records per (qtype, split) EXACTLY as compute_metrics does
    groups_records: dict[tuple, list[dict]] = {}
    for r in records:
        case = cases.get(r["case_id"])
        if case is None:
            raise ValueError(
                f"record {r['case_id']} has no case in the pinned corpus")
        groups_records.setdefault((r["qtype"], case["split"]), []).append(r)
    for key, g in base["by_type_split"].items():
        qtype, split = key.split("|", 1)
        if len(groups_records.get((qtype, split), [])) != g["counts"]["n"]:
            raise AssertionError(
                f"{key}: card group-record reconstruction disagrees with "
                "the R3 summary (internal consistency)")

    tau = base["pinned_tau"]
    bridged: dict[str, dict] = {}
    for key, g in base["by_type_split"].items():
        qtype, split = key.split("|", 1)
        grecs = groups_records[(qtype, split)]
        if g["shared"]["cost"].get("mode") != "proxy_bytes":
            continue
        obs = [metrics.observe_unit(r, cases[r["case_id"]], tau) for r in grecs]
        dec_ids = {(o["case_id"], o["sub_index"], o["repeat_index"])
                   for o in obs if o["cls"] == "decided"}
        dec_recs = [r for r in grecs
                    if (r["case_id"], r["sub_index"], r["repeat_index"])
                    in dec_ids]
        b = bridge_cost_axis(grecs, g["shared"]["cost"], dec_recs)
        if b is not None:
            bridged[key] = b

    card = {
        "card_version": ARTIFACT_VERSION,
        "design_note": DESIGN_NOTE,
        "recorded_at": run_date,
        "arm": {
            "label": arm_label,
            "run_id": Path(run_dir).name,
            "confidence_basis": confidence_basis,
            "gating_eligibility": desc["gating_eligibility"],
            "engine_revision": desc["engine_revision"],
            "engine_calibration_version": desc["engine_calibration_version"],
            "config_sha256": desc["config_sha256"],
            "run_manifest_sha256": desc["run_manifest_sha256"],
            "records_sha256": _sha256_file(run_dir / "records.jsonl"),
            "usage_shape": _usage_shape(records),
            "authorship_disclosure": (run_manifest.get("engine", {})
                                      .get("labeling") or None),
        },
        "gating_rows": _gating_rows(cfg, confidence_basis),
        "harness_sha256": _sha256_modules(),
        "summary": base,
        "bridged_cost": bridged,
    }
    if out_dir is None:
        out_dir = (_CONFORMANCE_DIR.parent / "docs" / "reports"
                   / f"r6-comparison-{run_date}")
    out_dir = Path(out_dir)
    files = {f"arm_{arm_label}-card.md":
             render_card_md(card).encode("utf-8"),
             f"arm_{arm_label}-card.json":
             render_card_json(card).encode("utf-8")}
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (out_dir / name).write_bytes(data)
    return {"out_dir": str(out_dir), "files": files}


def check_card(run_dir, run_date: str, committed_dir, *, arm_label: str,
               confidence_basis: str, config_path, dataset_dir=None,
               cases=None) -> list[str]:
    """Tooth: regenerate the card in memory and compare byte-for-byte
    with the committed copies (R3 check_report pattern)."""
    committed_dir = Path(committed_dir)
    fresh = build_arm_card(run_dir, run_date, arm_label=arm_label,
                           confidence_basis=confidence_basis,
                           config_path=config_path, dataset_dir=dataset_dir,
                           cases=cases, write=False)["files"]
    drift = []
    for name, data in fresh.items():
        path = committed_dir / name
        if not path.exists():
            drift.append(f"{name}: missing from {committed_dir}")
        elif path.read_bytes() != data:
            drift.append(f"{name}: regenerated bytes differ from {path} "
                         "(card drift — the committed card is not "
                         "reproducible from the committed run)")
    for path in sorted(committed_dir.glob(f"arm_{arm_label}-card.*")):
        if path.name not in fresh:
            drift.append(f"{path.name}: committed but not rendered "
                         "(stale card file?)")
    return drift


# --- rendering -------------------------------------------------------------------

def _fmt_frac(f: dict | None) -> str:
    return br._fmt_frac(f)


def _fmt_float(v) -> str:
    return br._fmt_float(v)


def _render_cost_card(cost: dict, bridged: dict | None) -> list[str]:
    if bridged is not None:
        lines = [
            "  - cost (mode=tokens, arm native usage keys "
            f"{','.join(bridged['usage_keys'])}/"
            f"{','.join(bridged['sidecar_keys'])}, O3-complete, D-R6-4 "
            f"bridge): total_prompt_tokens={bridged['total_prompt_tokens']} "
            f"total_completion_tokens={bridged['total_completion_tokens']} "
            f"over n={bridged['n']} executed units; per executed unit "
            f"(prompt) {_fmt_frac(bridged['per_executed_unit'])}"]
        d = bridged.get("decided_only")
        if d:
            lines.append(
                "      - decided-only variant (explicitly labeled, beside "
                "the executed-unit denominator, D-R3-12): mode=tokens, per "
                f"decided unit (prompt) {_fmt_frac(d['per_executed_unit'])} "
                f"over n={d['n']}")
        lines.append(f"      note: {bridged['note']}")
        return lines
    return br._render_cost(cost)


def _render_group_card(key: str, g: dict, bridged: dict | None,
                       caption: bool) -> list[str]:
    qtype = key.split("|", 1)[0]
    c, shared, m = g["counts"], g["shared"], g["metrics"]
    lines = [f"### {key}",
             f"- counts (D-R3-8 taxonomy, reconciled): n={c['n']} "
             f"decided={c['decided']} abstained={c['abstained']} "
             f"invalid={c['invalid']} "
             f"no_declared_distribution={c['no_declared_distribution']}"]
    if caption:
        lines.append(f"- {ELICITED_CAPTION}")
    lines += [
        "- shared:",
        f"    - abstention_rate {_fmt_frac(shared['abstention_rate'])}; "
        f"invalid_rate {_fmt_frac(shared['invalid_rate'])}",
        f"    - latency_ms (successful attempts, D-R3-13): "
        f"p50={shared['latency_ms']['p50']} "
        f"p95={shared['latency_ms']['p95']} over "
        f"n_ok={shared['latency_ms']['n_ok']}",
        f"    - retries={shared['retries']} timeouts={shared['timeouts']} "
        "(from the attempts array)"]
    lines += _render_cost_card(shared["cost"], bridged)
    lines.append("- contract metrics (decided units; denominators printed):")
    if qtype in ("choice", "noul"):
        lines.append(f"    - accuracy {_fmt_frac(m['accuracy'])}")
        lines += ["    " + l[2:] for l in br._render_ece(m["ece"])]
        nll = m["nll"]
        lines.append(
            f"    - NLL (only over p(gold) > 0, zero-policy WITHOUT clamps, "
            f"D-R3-4): mean {_fmt_float(nll['mean'])} over n={nll['n']} "
            f"units; zero-probability-on-gold hard failures: "
            f"{nll['zero_gold_on_probs']} (counted separately, prominent)")
        lines.append(
            f"    - Brier (exact, D-R3-5): {_fmt_frac(m['brier']['exact'])} "
            f"(sum_k (p_k - 100*y_k)^2 / (10000*N))")
    elif qtype == "act":
        lines.append(
            f"    - selection_accuracy {_fmt_frac(m['selection_accuracy'])}")
        r = m["cost_regret"]
        lines.append(
            f"    - cost_regret (exactCostNum basis, D-R3-6): "
            f"sum_exact_num={r['sum_exact_num']} hundredths over n={r['n']} "
            f"decided; mean {_fmt_frac(r['mean_exact_num'])} "
            f"(= {r['mean_display']} on the /100 display scale); selection "
            "comes from the adapter's act call site, never re-argmin'ed")
    elif qtype == "tool":
        e = m["next_step_error"]
        lines.append(
            f"    - next_step_error (D-R3-7): correct={e['correct']} "
            f"wrong_step={e['wrong_step']} unlisted={e['unlisted']} over "
            f"n={e['n']}; error_rate {_fmt_frac(e['error_rate'])}")
        lines.append(f"        note: {e['note']}")
    elif qtype == "score":
        lines.append(
            f"    - MAE {_fmt_frac(m['mae'])}; bias {_fmt_frac(m['bias'])}; "
            f"RMSE {_fmt_float(m['rmse'])} (score responses declare NO "
            "distribution — they stay decided under the D-R3-9 flag)")
    elif qtype == "multi":
        lines.append(f"    - macro_f1 {_fmt_float(m['macro_f1'])}")
        for label, s in m["per_label"].items():
            lines.append(
                f"      - label {label!r}: recall {_fmt_frac(s['recall'])} "
                f"over n={s['n']} (correct={s['correct']})")
        for label, b in m["per_label_brier"].items():
            lines.append(
                f"      - per-label Brier {label!r} (exact, D-R3-5): "
                f"{_fmt_frac(b['exact'])}")
    return lines


def render_card_md(card: dict) -> str:
    """The deterministic card text — every number from the card dict
    (whose `summary` IS the R3 build_summary output, verbatim)."""
    arm = card["arm"]
    s = card["summary"]
    p = s["provenance"]
    eng = p.get("engine") or {}
    t = s["totals"]
    groups = s["by_type_split"]
    basis = arm["confidence_basis"]
    elicited = basis == pac.BASIS_ELICITED
    L: list[str] = []
    L.append(f"# R6 per-arm card — {arm['label']} ({arm['run_id']})")
    L.append("")
    L.append(f"Run date: {card['recorded_at']} (CLI-pinned; no clock in "
             "card code paths)")
    L.append(f"Card: {card['card_version']} ({card['design_note']}); every "
             "metric number is the R3 report machinery verbatim "
             "(build_report.build_summary) — the card adds NO recomputed "
             "metric; the eval_r6 additions are the identity/pins block, "
             "the basis statement, the gating rows, the per-group elicited "
             "captions and the bridged cost axis (n/a rendering lives in "
             "eval_r6 ONLY, judge B6/F1)")
    L.append("")
    L.append("## Arm identity and pins")
    L.append("")
    L.append(f"- arm label: {arm['label']}; confidence basis: {basis} "
             "(pre-registered; cross-checked against the run manifest's "
             "authorship disclosure — a mismatch refuses)")
    L.append(f"- gating eligibility: {arm['gating_eligibility']}")
    L.append(f"- run tier: {p['run_tier']}")
    L.append(f"- engine: provider={eng.get('provider')!r} "
             f"model={eng.get('model')!r} requested revision="
             f"{eng.get('revision')!r} api_version={eng.get('api_version')!r} "
             f"(resolved revision: {arm['engine_revision']!r})")
    L.append(f"- base_url: {eng.get('base_url')!r}")
    L.append(f"- decoding: {json.dumps(eng.get('decoding'), sort_keys=True)}; "
             f"nondeterminism: {eng.get('nondeterminism')!r}")
    L.append(f"- retry policy: "
             f"{json.dumps(eng.get('retry_policy'), sort_keys=True)}")
    L.append(f"- calibration_version: {eng.get('calibration_version')!r} "
             f"(config source echo: "
             f"{arm['engine_calibration_version']!r})")
    if arm.get("authorship_disclosure"):
        L.append("- authorship disclosure (engine.labeling): "
                 f"{json.dumps(arm['authorship_disclosure'], sort_keys=True)}")
    L.append(f"- dataset_sha256: {p['dataset_sha256']} (cross-checked "
             "against the frozen manifest at card build — drift refuses)")
    L.append(f"- splits executed: {', '.join(p['splits'])} (dev NOT "
             "executed by the default runner, D-R3-10)")
    L.append(f"- repeats: N={p['repeats']} (D-R3-11 headline N=1)")
    L.append(f"- executed units: {p['unit_count']} planned / "
             f"{p['records_joined']} records joined (completeness asserted "
             "against the run manifest — a partial run refuses)")
    L.append(f"- calibration config: R4 canonical artifact, sha256="
             f"{arm['config_sha256']} (loader-validated)")
    L.append(f"- run manifest sha256={arm['run_manifest_sha256']}; "
             f"records sha256={arm['records_sha256']}")
    L.append(f"- usage shape: {arm['usage_shape']}")
    L.append("- harness sha256: "
             + "; ".join(f"{k}={v[:12]}" for k, v
                         in sorted(card["harness_sha256"].items())))
    L.append("")
    L.append("## Confidence basis statement")
    L.append("")
    if elicited:
        L.append(f"- basis: {pac.BASIS_ELICITED} — the confidence is the "
                 "model's own elicited number mapped into the normalized "
                 "shapes (temperature 0 pins it; self-reported ≠ "
                 "calibrated); the arm is NOT gated (R1 rule) whatever its "
                 "calibration entries say")
        L.append(f"- {NO_DIST_NOTE}")
    else:
        L.append(f"- basis: {pac.BASIS_DECLARED} — the confidence derives "
                 "from the engine's native declared distributions "
                 "(Jev); no elicited caption is rendered on any table")
    L.append("")
    L.append("## Gating eligibility (R1 rule; from the arm's committed "
             "R4 config)")
    L.append("")
    L.append("| contract | rule | tau | certified | gating eligibility |")
    L.append("|---|---|---|---|---|")
    for row in card["gating_rows"]:
        L.append(f"| {row['contract']} | {row['rule_id']} | "
                 f"{row['tau'] if row['tau'] is not None else 'n/a'} | "
                 f"{row['certified']} | {row['gating_eligibility']} |")
    L.append("")
    L.append("## Totals (D-R3-8 taxonomy, reconciled)")
    L.append("")
    L.append(f"- n={t['n']} decided={t['decided']} "
             f"abstained={t['abstained']} invalid={t['invalid']} "
             f"no_declared_distribution={t['no_declared_distribution']} "
             f"(decided + abstained + invalid = n asserted)")
    if elicited and t["no_declared_distribution"]:
        L.append(f"- {NO_DIST_NOTE}")
    L.append("")
    for split in ("test", "calibration", "dev"):
        present = [qt for qt in br.CONTRACT_ORDER
                   if f"{qt}|{split}" in groups]
        if not present:
            continue
        heading, _role = br.SPLIT_ROLES[split]
        L.append(f"## {split}: {heading}")
        L.append("")
        for qt in present:
            key = f"{qt}|{split}"
            L += _render_group_card(
                key, groups[key], card["bridged_cost"].get(key),
                caption=elicited and qt in CONF_TYPES)
            L.append("")
    L.append("## Scope statements")
    L.append("")
    absent = [qt for qt in br.CONTRACT_ORDER
              if not any(k.startswith(f"{qt}|") for k in groups)]
    if absent:
        L.append(f"- contract types with NO rows in this run (loudly "
                 f"listed, never silently dropped): {', '.join(absent)} — "
                 "the pinned dataset has no units of these types in the "
                 "executed splits (O2 scope note, D-R3-14)")
    L.append(f"- {br.O3_NOTE}")
    L.append("- Two-reports convention (D-R3-15): this card is part of the "
             "Real Model Evaluation Report family, computed by "
             "conformance/eval_r6 from committed capture records; the "
             "Formal Conformance Report is a different artifact.")
    L.append("")
    L.append("## Traceability (D-R3-14)")
    L.append("")
    L.append("- Every number above is derivable from the committed "
             "records + committed cases by the committed modules (the R3 "
             "machinery, reused verbatim; the runner never read the "
             "golds).  arm_<label>-card.json keeps the raw counts beside "
             "every derived quantity; `per_arm_cards.py --check` "
             "regenerates both files and compares byte-for-byte.")
    L.append("")
    return "\n".join(L)


def render_card_json(card: dict) -> str:
    return json.dumps(card, ensure_ascii=False, indent=2,
                      sort_keys=True) + "\n"


# --- CLI --------------------------------------------------------------------------

def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(
        description="R6 per-arm card (issue #57 slice 3b, D-R6-4): one "
                    "arm's metric card from the committed run, R3 "
                    "machinery verbatim + eval_r6-only captions/eligibility")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--arm-label", required=True)
    ap.add_argument("--confidence-basis", required=True,
                    choices=list(pac.CONFIDENCE_BASES))
    ap.add_argument("--config", required=True,
                    help="the arm's committed R4 calibration config")
    ap.add_argument("--run-date", required=True)
    ap.add_argument("--dataset-dir", default="conformance/dataset")
    ap.add_argument("--out-dir", default=None,
                    help="default: docs/reports/r6-comparison-<run-date>")
    ap.add_argument("--check", action="store_true",
                    help="regenerate in memory and compare byte-for-byte "
                         "with the committed copies; exit 2 on drift")
    args = ap.parse_args()
    out_dir = Path(args.out_dir) if args.out_dir else None
    try:
        if args.check:
            target = out_dir or (_CONFORMANCE_DIR.parent / "docs" / "reports"
                                 / f"r6-comparison-{args.run_date}")
            drift = check_card(args.run_dir, args.run_date, target,
                               arm_label=args.arm_label,
                               confidence_basis=args.confidence_basis,
                               config_path=args.config,
                               dataset_dir=Path(args.dataset_dir))
            if drift:
                for d in drift:
                    print(f"DRIFT: {d}", file=sys.stderr)
                return 2
            print(f"CHECK OK: {target}/arm_{args.arm_label}-card.* is "
                  "byte-identically reproducible from the committed run")
            return 0
        res = build_arm_card(args.run_dir, args.run_date,
                             arm_label=args.arm_label,
                             confidence_basis=args.confidence_basis,
                             config_path=args.config,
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
