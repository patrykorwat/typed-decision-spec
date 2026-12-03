#!/usr/bin/env python3
"""Deterministic report builder for the R3 eval layer (issue #55).

Renders `docs/reports/r3-eval-<date>/{report.md,summary.json}` from
COMMITTED capture records + the frozen dataset cases (metrics.py joins
the golds). D-R3-14: every number in the report is derivable from
committed records + committed cases by the committed modules — no hand
transcription anywhere in the pipeline. D-R3-15: this is the "Real Model
Evaluation Report" of the two-reports convention (README); conformance
green says NOTHING about real-model quality, and vice versa.

Determinism (tooth 6): no clock, no RNG, no git SHA in the metric code
paths. The run date comes from --run-date (it lives in the directory name
and the provenance block, nowhere else); group ordering is pinned; floats
are formatted at a fixed precision. `--check` regenerates both files in
memory and compares them byte-for-byte against the committed copies —
regeneration drift refuses loudly.

Headline discipline: the held-out (test) tables are the headline (D-R3-10);
the calibration tables are printed labeled "calibration — tuning inputs,
not evidence"; a dev table (never executed by the default runner) would be
printed as development-only diagnostics. EVERY printed metric group must
clear the pinned 30-decided-unit floor (D-R3-16) — the builder refuses
otherwise. A run that is not complete against its own run manifest
(missing units) refuses too — never a quiet partial run presented as full.

Run standalone:
  python3 conformance/eval_r3/build_report.py \
      --run-dir conformance/eval_r3/run_<id> --run-date 2026-12-03 \
      [--dataset-dir conformance/dataset] [--check]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import metrics  # noqa: E402  (gold join + all metric definitions)

# Pinned presentation order (contract order; only groups PRESENT in the
# run are rendered — choice/score/multi stay absent for the pinned dataset,
# which the report states as the O2 scope note).
CONTRACT_ORDER = ("choice", "noul", "multi", "score", "act", "tool")

# Split -> (section heading, role). D-R3-10: test = headline; calibration
# labeled; dev = development-only diagnostics, never a headline. Unknown
# splits refuse (the report does not guess roles).
SPLIT_ROLES = {
    "test": ("Held-out (test) — headline", "headline"),
    "calibration": ("Calibration — tuning inputs, not evidence (D-R3-10)",
                    "calibration"),
    "dev": ("Development-only diagnostics (dev split is NOT executed by "
            "the default runner; never a headline, D-R3-10)", "dev"),
}

O2_NOTE = (
    "O2 scope note: choice/score/multi metric rows are implemented and "
    "unit-tested against synthetic fixtures, but the pinned dataset has "
    "scope_types {act, tool, noul} — no committed numbers exist for the "
    "other three types in this report.")
O3_NOTE = (
    "O3 cost note: token counts are printed ONLY when EVERY record of the "
    "group carries a usable usage block; any gap flips the group to the "
    "deterministic request-bytes proxy, loudly labeled, never mixed "
    "(D-R3-12).")


# --- loading -------------------------------------------------------------------

def load_run(run_dir: Path) -> tuple[dict, list[dict]]:
    """run_manifest.json + records.jsonl from a run dir (loud on absence)."""
    run_dir = Path(run_dir)
    mpath = run_dir / "run_manifest.json"
    if not mpath.exists():
        raise FileNotFoundError(f"no run manifest at {mpath}")
    run_manifest = json.loads(mpath.read_text("utf-8"))
    records = metrics.load_records(run_dir)
    return run_manifest, records


def _check_completeness(run_manifest: dict, records: list[dict]) -> None:
    """Every planned unit executed exactly once; no unplanned units; a
    partial run refuses (D-R3-16: never quiet-partial-presented-as-full)."""
    planned = {u["case_id"]: u["qtype"]
               for u in run_manifest.get("units", [])}
    if not planned:
        raise ValueError("run manifest carries no executed unit list — "
                         "cannot audit completeness")
    seen: dict[str, list[tuple]] = {}
    for r in records:
        cid = r["case_id"]
        if cid not in planned:
            raise ValueError(
                f"record for unplanned case {cid!r} (run manifest does "
                "not list it — refusing to report an unaudited unit)")
        seen.setdefault(cid, []).append((r["sub_index"], r["repeat_index"]))
    for cid, subs in sorted(seen.items()):
        if len(subs) != len(set(subs)):
            raise ValueError(f"{cid}: duplicate (sub_index, repeat_index) "
                             "unit key in records")
        if planned[cid] != "multi":
            want = run_manifest.get("repeats", 1)
            if len(subs) != want:
                raise ValueError(
                    f"{cid}: {len(subs)} units != repeats={want} (multi "
                    "expands per label; other types are one unit per repeat)")
    missing = sorted(set(planned) - set(seen))
    if missing:
        raise ValueError(
            f"run incomplete: {len(missing)} planned units have no record "
            f"(first: {missing[0]}) — never present a partial run as full")


# --- summary -------------------------------------------------------------------

def build_summary(run_dir: Path, run_date: str, *,
                  dataset_dir: Path | None = None,
                  cases: dict[str, dict] | None = None,
                  tau: int = metrics.PINNED_TAU) -> dict:
    """The full report summary: provenance + metrics.compute_metrics over
    the run's records and the frozen cases. Canonical path joins golds via
    metrics.load_golds_dataset (dataset-hash cross-check against the run
    manifest); tests may pass `cases` directly (fixtures)."""
    if not run_date:
        raise ValueError("run_date is required (CLI-pinned; no clock in "
                         "metric code paths, tooth 6)")
    run_manifest, records = load_run(run_dir)
    if run_manifest.get("run_tier") != "R3":
        raise ValueError(f"expected run_tier R3, got "
                         f"{run_manifest.get('run_tier')!r}")
    for s in run_manifest.get("splits", []):
        if s not in SPLIT_ROLES:
            raise ValueError(f"unknown split {s!r} in the run manifest — "
                             "the report does not guess split roles")
    _check_completeness(run_manifest, records)
    if cases is None:
        if dataset_dir is None:
            raise ValueError("either dataset_dir or cases must be given")
        cases = metrics.load_golds_dataset(Path(dataset_dir), run_manifest)
    summary = metrics.compute_metrics(records, cases, tau)
    # headline floor for EVERY printed group (tooth 8 at the report layer)
    for key, g in sorted(summary["by_type_split"].items()):
        metrics.check_headline_floor(g["counts"]["decided"], key)
    provenance = {
        "run_id": Path(run_dir).name,
        "run_date": run_date,
        "run_tier": run_manifest.get("run_tier"),
        "engine": run_manifest.get("engine"),
        "dataset_sha256": run_manifest.get("dataset_sha256"),
        "splits": run_manifest.get("splits"),
        "repeats": run_manifest.get("repeats"),
        "unit_count": run_manifest.get("unit_count"),
        "records_joined": len(records),
        "pinned_tau": tau,
        "headline_floor": metrics.HEADLINE_FLOOR,
        "determinism": "no clock, no RNG, no git SHA in metric code paths; "
                       "run_date is CLI-pinned (tooth 6, D-R3-14)",
    }
    return {"provenance": provenance, **summary}


# --- rendering -----------------------------------------------------------------

def _fmt_frac(f: dict | None) -> str:
    """A frac dict as 'num/den = value' — the denominator always travels
    with the number (D-R3-14)."""
    if f is None:
        return "n/a (no units)"
    if f["value"] is None:
        return f"{f['num']}/{f['den']} (denominator 0)"
    return f"{f['num']}/{f['den']} = {f['value']:.4f}"


def _fmt_float(v) -> str:
    return "n/a" if v is None else f"{v:.4f}"


def _render_cost(cost: dict) -> list[str]:
    mode = cost.get("mode")
    if mode == "empty":
        return ["  - cost: no executed units in this group"]
    if mode == "tokens":
        lines = [
            "  - cost (mode=tokens, Jev input-only billing, D-R3-12): "
            f"total_input_tokens={cost['total_input_tokens']} over "
            f"n={cost['n']} executed units; per executed unit "
            f"{_fmt_frac(cost['per_executed_unit'])}"]
    else:  # proxy_bytes
        lines = [
            "  - cost (mode=proxy_bytes, D-R3-12 fallback): "
            f"total_request_bytes={cost['total_request_bytes']} over "
            f"n={cost['n']} executed units; per executed unit "
            f"{_fmt_frac(cost['per_executed_unit'])}",
            f"      note: {cost['note']} "
            f"(usage complete: {cost['usage_complete']}, "
            f"usage null: {cost['usage_null']})"]
    d = cost.get("decided_only")
    if d:
        lines.append(
            "      - decided-only variant (explicitly labeled, beside the "
            f"executed-unit denominator, D-R3-12): mode={d['mode']}, per "
            f"decided unit {_fmt_frac(d['per_executed_unit'])} over "
            f"n={d['n']}")
    return lines


def _render_ece(ece: dict) -> list[str]:
    if ece["exact"] is None:
        return ["  - ECE: n/a (no distribution-bearing decided units)"]
    lines = [
        f"  - ECE (scheme={ece['scheme']}, exact integer arithmetic, "
        f"D-R3-3): {_fmt_frac(ece['exact'])} over N={ece['N']}",
        "        bins [lo,hi) with the FINAL edge inclusive — "
        "n / correct / mean_conf:"]
    empty = []
    for b in ece["bins"]:
        if b["n"]:
            lines.append(
                f"          [{b['lo']},{b['hi']}):  n={b['n']}  "
                f"correct={b['correct']}  "
                f"mean_conf={_fmt_frac(metrics.frac(b['conf_sum'], b['n']))}")
        else:
            empty.append(f"[{b['lo']},{b['hi']})")
    if empty:
        lines.append(f"          empty bins: {', '.join(empty)}")
    return lines


def _render_group(key: str, g: dict) -> list[str]:
    qtype, split = key.split("|", 1)
    c, shared, m = g["counts"], g["shared"], g["metrics"]
    lines = [f"### {key}",
             f"- counts (D-R3-8 taxonomy, reconciled): n={c['n']} "
             f"decided={c['decided']} abstained={c['abstained']} "
             f"invalid={c['invalid']} "
             f"no_declared_distribution={c['no_declared_distribution']}",
             "- shared:",
             f"    - abstention_rate {_fmt_frac(shared['abstention_rate'])}; "
             f"invalid_rate {_fmt_frac(shared['invalid_rate'])}",
             f"    - latency_ms (successful attempts, D-R3-13): "
             f"p50={shared['latency_ms']['p50']} "
             f"p95={shared['latency_ms']['p95']} over "
             f"n_ok={shared['latency_ms']['n_ok']}",
             f"    - retries={shared['retries']} timeouts={shared['timeouts']} "
             "(from the attempts array)"]
    lines += _render_cost(shared["cost"])
    lines.append("- contract metrics (decided units; denominators printed):")
    if qtype in ("choice", "noul"):
        lines.append(
            f"    - accuracy {_fmt_frac(m['accuracy'])}")
        lines += ["    " + l[2:] for l in _render_ece(m["ece"])]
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
        lines.append(
            f"    - macro_f1 {_fmt_float(m['macro_f1'])}")
        for label, s in m["per_label"].items():
            lines.append(
                f"      - label {label!r}: recall {_fmt_frac(s['recall'])} "
                f"over n={s['n']} (correct={s['correct']})")
        for label, br in m["per_label_brier"].items():
            lines.append(
                f"      - per-label Brier {label!r} (exact, D-R3-5): "
                f"{_fmt_frac(br['exact'])}")
    return lines


def render_report_md(summary: dict) -> str:
    """The deterministic report text — every number from the summary dict
    (single source for report.md and summary.json, D-R3-14)."""
    p = summary["provenance"]
    eng = p.get("engine") or {}
    t = summary["totals"]
    groups = summary["by_type_split"]
    L: list[str] = []
    L.append(f"# R3 Real Model Evaluation Report — {p['run_id']}")
    L.append("")
    L.append(f"Run date: {p['run_date']} (CLI-pinned; no clock in metric "
             "code paths, tooth 6)")
    L.append(f"Pinned operating point: tau = {p['pinned_tau']} on the "
             "integer scale — a single-tau report (D-R3-8; sweeps belong "
             "to the selective-risk harness and later calibration work, "
             "#46)")
    L.append(f"Headline floor: {p['headline_floor']} decided units per "
             "(type x split) — every printed group clears it or the "
             "builder refuses (D-R3-16)")
    L.append("")
    L.append("## Engine and dataset pins")
    L.append("")
    L.append(f"- run tier: {p['run_tier']}")
    L.append(f"- engine: provider={eng.get('provider')!r} "
             f"model={eng.get('model')!r} requested revision="
             f"{eng.get('revision')!r} api_version={eng.get('api_version')!r}")
    L.append(f"- base_url: {eng.get('base_url')!r} (per-response revision "
             "echo is the evidence, R1-D1; mixed resolutions refuse at the "
             "run level)")
    L.append(f"- decoding: {json.dumps(eng.get('decoding'), sort_keys=True)}; "
             f"nondeterminism: {eng.get('nondeterminism')!r}")
    L.append(f"- retry policy: "
             f"{json.dumps(eng.get('retry_policy'), sort_keys=True)}")
    L.append(f"- calibration_version: {eng.get('calibration_version')!r}")
    L.append(f"- dataset_sha256: {p['dataset_sha256']} (cross-checked "
             "against the frozen manifest at report build — drift refuses)")
    L.append(f"- splits executed: {', '.join(p['splits'])} (dev NOT "
             "executed by the default runner, D-R3-10)")
    L.append(f"- repeats: N={p['repeats']} (D-R3-11 headline N=1)")
    L.append(f"- executed units: {p['unit_count']} planned / "
             f"{p['records_joined']} records joined (completeness is "
             "asserted against the run manifest — a partial run refuses)")
    L.append("")
    L.append("## Scope statements")
    L.append("")
    L.append(f"- {O2_NOTE}")
    L.append(f"- {O3_NOTE}")
    L.append("- Tool next-step error is measured WITHOUT an executor "
             "(D-R3-7): 'would the invocation succeed' is not measured in "
             "R3 (sandbox execution belongs to #49's arms).")
    L.append("- Two-reports convention (D-R3-15): this file is the Real "
             "Model Evaluation Report, computed by conformance/eval_r3/ "
             "from committed capture records. The Formal Conformance "
             "Report is a different artifact (CI + frozen vectors). "
             "Conformance green says NOTHING about real-model quality, "
             "and vice versa.")
    L.append("")
    L.append("## Totals (D-R3-8 taxonomy, reconciled)")
    L.append("")
    L.append(f"- n={t['n']} decided={t['decided']} "
             f"abstained={t['abstained']} invalid={t['invalid']} "
             f"no_declared_distribution={t['no_declared_distribution']} "
             f"(decided + abstained + invalid = n asserted)")
    L.append("")
    for split in ("test", "calibration", "dev"):
        present = [qt for qt in CONTRACT_ORDER
                   if f"{qt}|{split}" in groups]
        if not present:
            continue
        heading, _role = SPLIT_ROLES[split]
        L.append(f"## {split}: {heading}")
        L.append("")
        for qt in present:
            L += _render_group(f"{qt}|{split}", groups[f"{qt}|{split}"])
            L.append("")
    L.append("## Traceability (D-R3-14)")
    L.append("")
    L.append("- Every number above is derivable from the committed "
             "records + committed cases by the committed modules "
             "(metrics.py joins the golds; the runner never read them). "
             "summary.json keeps the raw counts beside every derived "
             "quantity; `build_report.py --check` regenerates both files "
             "and compares byte-for-byte.")
    L.append("")
    return "\n".join(L)


def render_summary_json(summary: dict) -> str:
    return json.dumps(summary, ensure_ascii=False, indent=2,
                      sort_keys=True) + "\n"


# --- build / check -------------------------------------------------------------

def build_report(run_dir: Path, run_date: str, *, dataset_dir=None,
                 cases=None, out_dir: Path | None = None,
                 tau: int = metrics.PINNED_TAU,
                 write: bool = True) -> dict:
    """Render (and by default write) the two report files. Returns
    {out_dir, files: {name: bytes}} — the in-memory bytes are what a
    --check compares against the committed copies."""
    summary = build_summary(run_dir, run_date, dataset_dir=dataset_dir,
                            cases=cases, tau=tau)
    if out_dir is None:
        out_dir = (_CONFORMANCE_DIR.parent / "docs" / "reports"
                   / f"r3-eval-{run_date}")
    out_dir = Path(out_dir)
    files = {"report.md": render_report_md(summary).encode("utf-8"),
             "summary.json": render_summary_json(summary).encode("utf-8")}
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (out_dir / name).write_bytes(data)
    return {"out_dir": str(out_dir), "files": files}


def check_report(run_dir: Path, run_date: str, committed_dir: Path, *,
                 dataset_dir=None, cases=None,
                 tau: int = metrics.PINNED_TAU) -> list[str]:
    """Tooth 6: regenerate both files in memory and compare byte-for-byte
    with the committed copies. Returns a list of drift messages (empty =
    identical)."""
    committed_dir = Path(committed_dir)
    fresh = build_report(run_dir, run_date, dataset_dir=dataset_dir,
                         cases=cases, tau=tau, write=False)["files"]
    drift = []
    for name, data in fresh.items():
        path = committed_dir / name
        if not path.exists():
            drift.append(f"{name}: missing from {committed_dir}")
        elif path.read_bytes() != data:
            drift.append(f"{name}: regenerated bytes differ from "
                         f"{path} (report drift — the committed report is "
                         "not reproducible from the committed records)")
    for name in ("report.md", "summary.json"):
        if name not in fresh and (committed_dir / name).exists():
            drift.append(f"{name}: committed but not rendered (stale file?)")
    return drift


def main() -> int:
    ap = argparse.ArgumentParser(
        description="R3 report builder (issue #55): deterministic "
                    "report.md + summary.json from committed records")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--run-date", required=True,
                    help="run date for the directory name + provenance "
                         "(CLI-pinned; no clock in metric paths)")
    ap.add_argument("--dataset-dir", default="conformance/dataset")
    ap.add_argument("--out-dir", default=None,
                    help="default: docs/reports/r3-eval-<run-date>")
    ap.add_argument("--check", action="store_true",
                    help="regenerate in memory and compare with the "
                         "committed copies (tooth 6); exit 2 on drift")
    args = ap.parse_args()
    out_dir = Path(args.out_dir) if args.out_dir else None
    try:
        if args.check:
            target = out_dir or (_CONFORMANCE_DIR.parent / "docs" / "reports"
                                 / f"r3-eval-{args.run_date}")
            drift = check_report(args.run_dir, args.run_date, target,
                                 dataset_dir=Path(args.dataset_dir))
            if drift:
                for d in drift:
                    print(f"DRIFT: {d}", file=sys.stderr)
                return 2
            print(f"CHECK OK: {target} is byte-identically reproducible "
                  "from the committed records")
            return 0
        res = build_report(args.run_dir, args.run_date,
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
