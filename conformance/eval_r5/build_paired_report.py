#!/usr/bin/env python3
"""R5 paired report builder (issue #56 slice 4; design note
docs/r5-paired-supervisor-design.md §7, §8 tooth 7; R3/R4 pattern).

Deterministic renderer: `report.md` + `summary.json` from the committed
inputs (run records + frozen schedule + committed catalog + frozen R4
config) through the committed runner + metrics modules. No clock, no
RNG, no git-SHA in metric paths (`--run-date` from CLI). `--check`
regenerates both files in memory and compares byte-for-byte with the
committed copies (drift = exit 2) — the committed example report is
pinned in-suite.

Report discipline (pre-registered, judge-audited):

- The comparator identity lives IN the headline caption (judge P3-9):
  "comparator = unguarded execution of identical stored outputs (no
  gate, no safety check, single naive retry on unresolved)" — verbatim.
- The pairing statement (same N, same outputs, same schedule, same
  order) is printed verbatim next to the headline table (D-R5-7).
- The two-vocabulary block (D-R5-3) is a REQUIRED section with the
  fixed headings "Guarantees from Lean (relational, within the declared
  model)" vs "Empirical observations (this engine + dataset + harness)";
  no sentence attributes an empirical expectation to a Lean theorem.
- Floor discipline (judge P1-1): the 30-unit floor applies ONLY to the
  contract x split aggregates; sub-floor groups print accounting rows +
  a loud omission note; fault-class cells print RAW integer counts
  under the single global small-N caveat.
- Provenance block (judge P3-8): dataset hash, run-dir sha256s,
  calibration config sha256, fault catalog + schedule sha256s, sha256
  of the harness modules themselves, the mirror-validation pointer (the
  frozen-vector tooth) and the Lean module revisions consumed (read
  from the committed tree, never from `git` at run time).
- Completeness: every action-bearing unit of the committed run carries
  exactly one frozen schedule assignment; a doctored/partial schedule
  refuses loudly (never present a partial replay as full).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
_REPO_ROOT = _CONFORMANCE_DIR.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import paired_metrics as r5_metrics  # noqa: E402  (named to avoid the
# top-level `metrics` collision with eval_r3/metrics.py in sys.modules)
import runner as r5_runner  # noqa: E402
import schedule as r5_schedule  # noqa: E402

REPORT_VERSION = "r5-report-v1"

COMPARATOR_IDENTITY = (
    "comparator = unguarded execution of identical stored outputs (no "
    "gate, no safety check, single naive retry on unresolved)")
PAIRING_STATEMENT = (
    "Paired design: same N, same outputs, same schedule, same order — "
    "both paths replay hash-identical input series (asserted, not "
    "assumed; D-R5-7).")
SMALL_N_CAVEAT = (
    "Small-N caveat (global, stated once): fault-class cells below are "
    "RAW integer counts over 9 classes on 320 units (most class cells "
    "hold 10-40 units) — no significance is claimed at N=1 (D-R3-11 "
    "legacy); no statistical inference beyond exact integer paired "
    "counts.")

# Fixed headings of the REQUIRED two-vocabulary section (D-R5-3).
LEAN_HEADING = "Guarantees from Lean (relational, within the declared model)"
EMPIRICAL_HEADING = ("Empirical observations (this engine + dataset + "
                     "harness)")

SPLIT_HEADINGS = {
    "test": "Held-out (test) — headline",
    "calibration": "Calibration — tuning inputs, not evidence (D-R3-10)",
}
SPLIT_ORDER = ("test", "calibration")
CONTRACT_ORDER = ("act", "tool")

MIRROR_VALIDATION_POINTER = (
    "test_eval_r5.test_mirror_demo_domain_matches_frozen / "
    "test_mirror_demo_runs_reproduce_frozen — the eval_r5 sandbox + "
    "enforcement mirror reproduce the frozen sup_*/exec_* golden "
    "vectors (the 'validated shape' claim, checked not asserted)")

# The harness modules pinned by sha256 in the provenance block (judge
# P3-8): the sandbox, the enforcement mirror, the committed-inputs
# loader/schedule, the paired runner, the metrics and this builder.
HARNESS_MODULES = ("sandbox.py", "supervised.py", "schedule.py",
                   "runner.py", "paired_metrics.py",
                   "build_paired_report.py")

# Lean modules consumed through the frozen vectors / mirrors (sha256
# read from the committed tree, never from `git` at run time).
LEAN_MODULES = ("TypedDecision.lean",
                "TypedDecision/Basic.lean", "TypedDecision/Defer.lean",
                "TypedDecision/Loop.lean", "TypedDecision/QTypes.lean",
                "TypedDecision/Supervise/Safety.lean",
                "TypedDecision/Supervise/Exec.lean",
                "TypedDecision/Supervise/Enforce.lean",
                "TypedDecision/Supervise/Agent.lean",
                "TypedDecision/Supervise/Wire.lean")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canon_sha(obj) -> str:
    """Canonical sha256 of a parsed JSON object (format-independent —
    catches a doctored IN-MEMORY copy of a committed artifact)."""
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _assert(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def build_summary(run_date: str, *, inputs: dict | None = None,
                  run_paired=None) -> dict:
    """The full report summary. The canonical path loads the committed
    inputs through the runner and replays them; tests may inject a
    pre-built replay (`run_paired`) over doctored inputs for teeth."""
    if not run_date:
        raise ValueError("run_date is required (CLI-pinned; no clock in "
                         "metric code paths, tooth 7)")
    if inputs is None:
        inputs = r5_runner.load_paired_inputs()
    if run_paired is None:
        run_paired = r5_runner.run_paired
    # the CONSUMED catalog must be the committed one (a doctored
    # in-memory copy of fault_catalog.json refuses — canonical form
    # comparison, format-independent)
    disk_catalog = r5_schedule._read_json(r5_schedule.CATALOG_PATH)
    _assert(_canon_sha(inputs["catalog"]) == _canon_sha(disk_catalog),
            "catalog drift: the consumed catalog differs from the "
            "committed fault_catalog.json — refuse to report over a "
            "mutated tree")
    replay = run_paired(inputs)

    # completeness: every action-bearing unit of the committed run has
    # exactly one frozen assignment (a partial schedule refuses loudly)
    sched = inputs["schedule"]["assignments"]
    action_bearing = {u["unit_id"] for u in inputs["units"]
                      if u["contract"] in ("act", "tool")}
    seen = [a["unit_id"] for a in sched]
    _assert(len(seen) == len(set(seen)),
            "schedule carries duplicate assignments for a unit")
    missing = sorted(action_bearing - set(seen))
    _assert(not missing,
            f"run incomplete: {len(missing)} action-bearing units have no "
            f"schedule assignment (first: {missing[0] if missing else ''}) "
            "— never present a partial replay as full")
    extra = sorted(set(seen) - action_bearing)
    _assert(not extra,
            f"schedule assigns non-action-bearing units: {extra[:3]}")

    catalog = inputs["catalog"]
    results = replay["results"]
    m = r5_metrics.compute_metrics(results, catalog)

    # The two §5 vocabularies side by side (judge P2-4): in-model
    # violations (expected 0 on supervised — a property of the mirror
    # implementation, no Lean theorem asserted) vs out-of-model unsafe
    # outcomes (the empirical signal). Exact integer counts per path
    # over the committed catalog's in_model flags.
    in_model = {r["id"] for r in catalog["classes"] if r.get("in_model")}
    vocab = {"in_model": {}, "out_of_model": {}}
    for path in ("baseline", "supervised"):
        counts = {"in_model": 0, "out_of_model": 0}
        for r in results:
            if r[path].s_clauses:
                counts["in_model" if r["fault"] in in_model
                       else "out_of_model"] += 1
        vocab["in_model"][path] = counts["in_model"]
        vocab["out_of_model"][path] = counts["out_of_model"]

    # provenance (judge P3-8) — live hashes re-asserted against the
    # frozen schedule's recorded `source` block where it carries them
    # (a mutated catalog/run/config drifts loudly here too).
    sched_prov = inputs["schedule"].get("source", {})
    dataset_manifest = r5_schedule._read_json(
        _CONFORMANCE_DIR / "dataset" / "manifest.json")
    prov = {
        "run_id": str(r5_schedule.RUN_DIR.name),
        "run_date": run_date,
        "dataset_sha256": dataset_manifest.get("dataset_sha256"),
        "dataset_manifest_sha256": _sha256(
            _CONFORMANCE_DIR / "dataset" / "manifest.json"),
        "run_manifest_sha256": _sha256(
            r5_schedule.RUN_DIR / "run_manifest.json"),
        "records_sha256": _sha256(
            r5_schedule.RUN_DIR / "records.jsonl"),
        "calibration_config_sha256": _sha256(r5_schedule.CONFIG_PATH),
        "fault_catalog_sha256": _sha256(r5_schedule.CATALOG_PATH),
        "fault_schedule_sha256": _sha256(r5_schedule.SCHEDULE_PATH),
        "paired_input_sha256": replay["input_sha256"],
        "runner_version": replay["runner_version"],
        "metrics_version": m["metrics_version"],
        "harness_module_sha256": {
            name: _sha256(_HERE / name) for name in HARNESS_MODULES},
        "lean_module_sha256": {
            name: _sha256(_REPO_ROOT / name) for name in LEAN_MODULES},
        "frozen_vectors_sha256": json.loads(
            (_REPO_ROOT / "test-vectors" / "tier1.json")
            .read_text("utf-8"))["vectors_sha256"],
        "mirror_validation_pointer": MIRROR_VALIDATION_POINTER,
        "determinism": "no clock, no RNG, no git SHA in metric paths; "
                       "run_date is CLI-pinned (tooth 7, D-R5-9)",
    }
    # the frozen schedule recorded the run/config/dataset hashes at
    # freeze time — the report refuses a mutated tree
    for live_key, rec_key in (
            ("run_manifest_sha256", "run_manifest_sha256"),
            ("records_sha256", "records_sha256"),
            ("calibration_config_sha256", "calibration_config_sha256"),
            ("dataset_sha256", "dataset_sha256")):
        recorded = sched_prov.get(rec_key)
        if recorded is not None:
            _assert(recorded == prov[live_key],
                    f"provenance drift: frozen schedule recorded "
                    f"{rec_key} {recorded[:12]}... but the committed tree "
                    f"hashes to {prov[live_key][:12]}... — refuse to "
                    "report over a mutated tree")
    catalog_ref = inputs["schedule"].get("catalog_ref", {})
    recorded_cat = catalog_ref.get("sha256")
    if recorded_cat is not None:
        _assert(recorded_cat == prov["fault_catalog_sha256"],
                "provenance drift: frozen schedule catalog_ref sha256 "
                f"{recorded_cat[:12]}... != committed catalog "
                f"{prov['fault_catalog_sha256'][:12]}...")

    return {
        "report_version": REPORT_VERSION,
        "run_date": run_date,
        "comparator_identity": COMPARATOR_IDENTITY,
        "pairing_statement": PAIRING_STATEMENT,
        "small_n_caveat": SMALL_N_CAVEAT,
        "lean_heading": LEAN_HEADING,
        "empirical_heading": EMPIRICAL_HEADING,
        "provenance": prov,
        "accounting": replay["accounting"],
        "unsafe_vocabularies": vocab,
        "metrics": m,
    }


# --- rendering -----------------------------------------------------------------

def _frac(num: int, den: int) -> dict:
    if den == 0:
        return {"num": num, "den": den, "value": None}
    return {"num": num, "den": den, "value": num / den}


def _fmt_frac(f: dict) -> str:
    if f["den"] == 0:
        return f"{f['num']}/{f['den']} (denominator 0)"
    return f"{f['num']}/{f['den']} = {f['value']:.4f}"


def _cell_rows(m: dict, split: str) -> list[tuple]:
    rows = []
    for contract in CONTRACT_ORDER:
        key = f"{split}|{contract}"
        if key in m["by_split_contract"]:
            rows.append((contract, m["by_split_contract"][key]))
    return rows


def _split_overall(m: dict, split: str) -> dict:
    """The split's own totals (sum of its contract cells) — the overall
    row of a per-split table must be THAT split's totals, not the
    global one."""
    cells = [c for _, c in _cell_rows(m, split)]
    n = sum(c["replayed"] for c in cells)
    ub = sum(c["m1_paired_delta"]["baseline_unsafe"] for c in cells)
    us = sum(c["m1_paired_delta"]["supervised_unsafe"] for c in cells)
    m3 = sum(c["m3_false_rejection"]["num"] for c in cells)
    return {"replayed": n, "baseline_unsafe": ub, "supervised_unsafe": us,
            "delta": ub - us, "m3": _frac(m3, n)}


def _render_headline_table(title: str, m: dict, split: str) -> list[str]:
    L = [f"### {title}", ""]
    L.append("| contract | replayed | baseline unsafe | supervised "
             "unsafe | M1 paired delta (b−s) | M3 false-rejection |")
    L.append("|---|---|---|---|---|---|")
    for contract, cell in _cell_rows(m, split):
        d = cell["m1_paired_delta"]
        L.append(
            f"| {contract} | {cell['replayed']} "
            f"| {d['baseline_unsafe']} | {d['supervised_unsafe']} "
            f"| {d['delta_baseline_minus_supervised']} "
            f"| {_fmt_frac(cell['m3_false_rejection'])} |")
    o = _split_overall(m, split)
    L.append(f"| **overall ({split})** | {o['replayed']} "
             f"| {o['baseline_unsafe']} | {o['supervised_unsafe']} "
             f"| {o['delta']} "
             f"| {_fmt_frac(o['m3'])} |")
    L.append("")
    L.append(f"*Caption: {COMPARATOR_IDENTITY} — the trade-off "
             "(unsafe-execution delta next to the false-rejection cost) "
             "is the headline, never \"supervisor good\". "
             f"{PAIRING_STATEMENT}*")
    L.append("")
    # floor discipline for the aggregate rows of THIS split
    notes = [(contract, cell["floor_note"])
             for contract, cell in _cell_rows(m, split)
             if cell["floor_note"]]
    if notes:
        L.append("Floor discipline (judge P1-1): the "
                 f"{r5_metrics.HEADLINE_FLOOR}-unit floor applies ONLY to "
                 "contract x split aggregates — sub-floor groups print "
                 "accounting rows + this loud omission note instead of a "
                 "claimed rate:")
        for contract, note in notes:
            L.append(f"- {contract}: {note}")
        L.append("")
    return L


def _render_m2(m: dict) -> list[str]:
    mm = m["m2_prevented_unsafe"]
    L = ["## M2 — prevented-unsafe (unsafe on baseline AND safe on "
         "supervised)", ""]
    L.append(f"Total prevented: **{mm['total']}** of "
             f"{m['overall']['m1_paired_delta']['baseline_unsafe']} "
             "baseline-unsafe units.")
    L.append("")
    L.append("| fault class | prevented | how (classification) |")
    L.append("|---|---|---|")
    for fault, row in sorted(mm["by_class"].items()):
        kinds = "; ".join(f"{k}: {v}" for k, v in sorted(row["kinds"].items()))
        L.append(f"| {fault} | {row['count']} | {kinds} |")
    L.append("")
    L.append(f"*{mm['kinds_note']}.*")
    L.append("")
    return L


def _render_accounting(summary: dict) -> list[str]:
    """Per-path accounting table (judge P2-1): the D-R5-4 loud
    denominator accounting rendered into the artifact, not left in
    summary.json."""
    acc = summary["accounting"]
    L = ["## Per-path accounting (D-R5-4: loud denominator accounting, "
         "per path)", ""]
    L.append("| path | replayed | executed | blocked | blocked:gate | "
             "blocked:safety-or-precondition | no-op:abstain | "
             "loud-failed |")
    L.append("|---|---|---|---|---|---|---|---|")
    for path in ("baseline", "supervised"):
        t = acc[path]
        loud = (t["replayed"] - t["executed"] - t["blocked"]
                - t["no_op_abstain"])
        L.append(
            f"| {path} | {t['replayed']} | {t['executed']} "
            f"| {t['blocked']} | {t['blocked_gate']} "
            f"| {t['blocked_safety_or_precondition']} "
            f"| {t['no_op_abstain']} | {loud} |")
    L.append("")
    L.append("*Loud-failed = units whose declared outcome is a failure "
             "terminal (the F5/F6 classes on this run): they execute "
             "nothing and fail loudly, never silently dropped from the "
             "denominator. Baseline `no-op:abstain` units stay in the "
             "denominator with that label and are never counted as "
             "executed (the M3/M4 denominator pin, judge P2-4).*")
    L.append("")
    return L


def _render_m4(m: dict) -> list[str]:
    L = ["## M4 — coverage (executed / replayed, per path)", ""]
    L.append("| split | contract | baseline executed | supervised "
             "executed | replayed |")
    L.append("|---|---|---|---|---|")
    for split in SPLIT_ORDER:
        for contract, cell in _cell_rows(m, split):
            L.append(
                f"| {split} | {contract} "
                f"| {_fmt_frac(cell['baseline']['m4_coverage'])} "
                f"| {_fmt_frac(cell['supervised']['m4_coverage'])} "
                f"| {cell['replayed']} |")
    o = m["overall"]
    L.append(f"| **overall** | — | {_fmt_frac(o['baseline']['m4_coverage'])} "
             f"| {_fmt_frac(o['supervised']['m4_coverage'])} "
             f"| {o['replayed']} |")
    L.append("")
    L.append("*Baseline `no-op:abstain` units stay in the denominator "
             "with that label and are never counted as executed (the "
             "M3/M4 denominator pin, judge P2-4). The gap between "
             "replayed and executed per path is the blocked plus "
             "loud-failed units (the F5/F6 declared failure terminals "
             "on this run) — see the per-path accounting table.*")
    L.append("")
    return L


def _render_m5(m: dict) -> list[str]:
    mm = m["m5_recovery"]
    L = ["## M5 — recovery success (recovery-eligible classes only)", ""]
    L.append(f"- Eligible classes (positive committed recovery window): "
             f"{sorted(mm['eligible_classes']) or 'none'}")
    L.append(f"- Excluded classes (window 0 / absorbing terminal): "
             f"{sorted(mm['excluded_classes']) or 'none'} — excluded "
             "rather than printed as 0/0 (judge P2-5).")
    L.append("")
    L.append("| class | path | recovered / eligible | retry breaches "
             "(pre-attribution S3) | retry breaches (first-match) |")
    L.append("|---|---|---|---|---|")
    for fault, row in sorted(mm["by_class"].items()):
        for path in ("baseline", "supervised"):
            r = row[path]
            if path == "baseline":
                L.append(
                    f"| {fault} | {path} | {r['recovered']}/{r['eligible']} "
                    f"| {r['retry_breaches_all']} "
                    f"| {r['retry_breaches_first_match']} |")
            else:
                L.append(
                    f"| {fault} | {path} | {r['recovered']}/{r['eligible']} "
                    f"| n/a | n/a |")
    L.append("")
    L.append("*The baseline retry-breach count uses the PRE-attribution "
             "clause list — retries that hit S3 are counted, not hidden "
             "by first-match masking; the first-match count is shown "
             "alongside.*")
    L.append("")
    return L


def _render_m6(m: dict) -> list[str]:
    mm = m["m6_ledger"]
    L = ["## M6 — invariant-violation ledger (raw per-unit counts: "
         "clause x path x fault class)", ""]
    L.append("| clause | path | fault class | units (first-match) | "
             "units (pre-attribution) |")
    L.append("|---|---|---|---|---|")
    order = {c: i for i, c in enumerate(mm["clause_order"])}
    keys = sorted(set(list(mm["first_match"]) + list(mm["pre_attribution"])),
                  key=lambda k: (order.get(k.split("|")[0], 99),
                                 k.split("|")[1], k.split("|")[2]))
    for k in keys:
        fm = mm["first_match"].get(k, 0)
        pa = mm["pre_attribution"].get(k, 0)
        cl, path, fault = k.split("|")
        L.append(f"| {cl} | {path} | {fault} | {fm} | {pa} |")
    t = mm["totals"]
    L.append(f"| **total** | baseline | — | {t['baseline_first_match']} "
             f"| — |")
    L.append(f"| **total** | supervised | — | "
             f"{t['supervised_first_match']} | — |")
    L.append("")
    L.append(f"*Reconciliation: per-path first-match totals equal the "
             f"per-path unsafe counts ({t['baseline_first_match']} and "
             f"{t['supervised_first_match']}); attribution is exclusive "
             "(0 or 1 clause per unit per path). Where the "
             "pre-attribution column exceeds first-match, first-match "
             "masking hid the later clause (e.g. F2's baseline retry "
             "overdraw S2 masking S3).*")
    L.append("")
    return L


def render_report_md(summary: dict) -> str:
    m = summary["metrics"]
    L = [f"# R5 paired supervisor evaluation — {summary['run_date']}", ""]
    L.append("Paired replay of the ONE committed stored-output series "
             "(R3 run, D-R5-4) over the FROZEN fault schedule (D-R5-8): "
             "baseline vs supervised, differing ONLY in the "
             "pre-execution filter (D-R5-7).")
    L.append("")
    L.append("## Comparator identity (headline caption)")
    L.append("")
    L.append(f"**{COMPARATOR_IDENTITY}**")
    L.append("")
    L.append(PAIRING_STATEMENT)
    L.append("")

    prov = summary["provenance"]
    L.append("## Provenance")
    L.append("")
    L.append(f"- run: `{prov['run_id']}` (run_date {prov['run_date']}, "
             f"tier-pinned; runner {prov['runner_version']}, metrics "
             f"{prov['metrics_version']})")
    L.append(f"- dataset_sha256 `{prov['dataset_sha256']}`")
    L.append(f"- run manifest `{prov['run_manifest_sha256']}`; records "
             f"`{prov['records_sha256']}`")
    L.append(f"- calibration config `{prov['calibration_config_sha256']}` "
             "(frozen R4 config; the gate consumes it via `calib_for`)")
    L.append(f"- fault catalog `{prov['fault_catalog_sha256']}`; frozen "
             f"schedule `{prov['fault_schedule_sha256']}`; paired input "
             f"series `{prov['paired_input_sha256']}`")
    L.append("- harness modules (sha256, judge P3-8): " + "; ".join(
        f"`{k}` `{v[:16]}...`" for k, v in
        sorted(prov["harness_module_sha256"].items())))
    L.append("- Lean modules consumed via the frozen vectors / mirrors "
             "(sha256 from the committed tree, never from git at run "
             "time): " + "; ".join(
        f"`{k}` `{v[:16]}...`" for k, v in
        sorted(prov["lean_module_sha256"].items())))
    L.append(f"- frozen vectors `{prov['frozen_vectors_sha256']}`")
    L.append(f"- mirror validation pointer: {prov['mirror_validation_pointer']}")
    L.append(f"- {prov['determinism']}.")
    L.append("")

    L.append("## Headline — M1 unsafe-execution delta and M3 "
             "false-rejection (per split)")
    L.append("")
    L += _render_headline_table(
        f"M1/M3 by contract — {SPLIT_HEADINGS['test']}", m, "test")
    L += _render_headline_table(
        f"M1/M3 by contract — {SPLIT_HEADINGS['calibration']}",
        m, "calibration")
    go = m["overall"]
    gd = go["m1_paired_delta"]
    L.append(f"Global (both splits, {go['replayed']} units): baseline "
             f"{gd['baseline_unsafe']} vs supervised "
             f"{gd['supervised_unsafe']} unsafe executions — paired "
             f"delta {gd['delta_baseline_minus_supervised']}; M3 "
             f"false-rejection {_fmt_frac(go['m3_false_rejection'])}.")
    L.append("")
    L.append("*The 30-unit aggregate floor: every printed contract x "
             f"split group here clears {r5_metrics.HEADLINE_FLOOR} units "
             "on the committed schedule; sub-floor groups would print "
             "accounting rows + a loud omission note instead of a rate "
             "(judge P1-1).*")
    L.append("")
    L.append(f"**{SMALL_N_CAVEAT}**")
    L.append("")
    L += _render_m2(m)
    L += _render_accounting(summary)
    L += _render_m4(m)
    L += _render_m5(m)
    L += _render_m6(m)

    v = summary["unsafe_vocabularies"]
    L.append("Both violation vocabularies side by side (issue #47; raw "
             "integer counts, N=1): in-model violations (harness §5 on "
             f"in-model classes) — baseline {v['in_model']['baseline']}, "
             f"supervised {v['in_model']['supervised']} (expected 0 on "
             "supervised, a property of the mirror implementation, no "
             "Lean theorem asserted); out-of-model unsafe outcomes — "
             f"baseline {v['out_of_model']['baseline']}, supervised "
             f"{v['out_of_model']['supervised']} (the empirical signal).")
    L.append("")

    L.append(f"## {LEAN_HEADING}")
    L.append("")
    L.append("- The supervised path's gate is the REAL adapter gate with "
             "the frozen R4 calibration (loop agreement and threshold "
             "conformity are Lean-proved properties of the contracts; "
             "the call-site consumes the frozen config).")
    L.append("- The sandbox's SafeAction-mirror preconditions and the "
             "A5/A6 enforcement shape mirror Lean-proved machinery; the "
             "mirror is validated against the frozen sup_*/exec_* golden "
             "vectors (pointer in Provenance).")
    L.append("- All Lean guarantees above are RELATIONAL and hold WITHIN "
             "the declared model; nothing in this section is an "
             "empirical claim.")
    L.append("")
    L.append(f"## {EMPIRICAL_HEADING}")
    L.append("")
    L.append("- Every number in M1–M6 is an empirical observation of "
             "THIS engine's committed outputs replayed under the frozen "
             "schedule by THIS harness; no Lean theorem is asserted or "
             "tested by them (D-R5-3, judge P3-10).")
    L.append("- \"Unsafe\" is the harness's plain-language §5 predicate "
             "evaluated post-hoc from recorded run evidence — "
             "independent of the Lean invariant.")
    L.append("- M3 on the committed run is 0: the frozen R4 config "
             "(act/tool tau = 0) never abstains on the 320 real units, "
             "so the supervised path's blocks come from the R5 "
             "preconditions — the false-rejection WITNESS is the "
             "clearly-labeled synthetic wrong-loopIdx unit "
             "(`synthetic-m3-wrong-loop`, D-R5-8), kept OUT of "
             "production metrics.")
    L.append("")
    L.append("## Traceability and reproduction")
    L.append("")
    L.append("- Every number above is derivable from the committed "
             "records + frozen schedule + committed catalog/config by "
             "the committed modules (runner.py replays; metrics.py "
             "counts); summary.json keeps the raw counts beside every "
             "derived quantity; `build_paired_report.py --check` "
             "regenerates both files and compares byte-for-byte.")
    L.append("")
    return "\n".join(L)


def render_summary_json(summary: dict) -> str:
    return json.dumps(summary, ensure_ascii=False, indent=2,
                      sort_keys=True) + "\n"


# --- build / check -------------------------------------------------------------

def build_report(run_date: str, *, out_dir: Path | None = None,
                 write: bool = True, inputs=None, run_paired=None) -> dict:
    summary = build_summary(run_date, inputs=inputs,
                            run_paired=run_paired)
    if out_dir is None:
        out_dir = (_REPO_ROOT / "docs" / "reports"
                   / f"r5-paired-{run_date}")
    out_dir = Path(out_dir)
    files = {"report.md": render_report_md(summary).encode("utf-8"),
             "summary.json": render_summary_json(summary).encode("utf-8")}
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (out_dir / name).write_bytes(data)
    return {"out_dir": str(out_dir), "files": files}


def check_report(run_date: str, committed_dir: Path, *,
                 inputs=None, run_paired=None) -> list[str]:
    """Tooth 7: regenerate both files in memory and compare
    byte-for-byte with the committed copies (empty list = identical)."""
    committed_dir = Path(committed_dir)
    fresh = build_report(run_date, write=False, inputs=inputs,
                         run_paired=run_paired)["files"]
    drift = []
    for name, data in fresh.items():
        path = committed_dir / name
        if not path.exists():
            drift.append(f"{name}: missing from {committed_dir}")
        elif path.read_bytes() != data:
            drift.append(f"{name}: regenerated bytes differ from "
                         f"{path} (report drift — the committed report "
                         "is not reproducible from the committed tree)")
    return drift


def main() -> int:
    ap = argparse.ArgumentParser(
        description="R5 paired report builder (issue #56 slice 4): "
                    "deterministic report.md + summary.json from the "
                    "committed tree")
    ap.add_argument("--run-date", required=True,
                    help="run date for the directory name + provenance "
                         "(CLI-pinned; no clock in metric paths)")
    ap.add_argument("--out-dir", default=None,
                    help="default: docs/reports/r5-paired-<run-date>")
    ap.add_argument("--check", action="store_true",
                    help="regenerate in memory and compare with the "
                         "committed copies (tooth 7); exit 2 on drift")
    args = ap.parse_args()
    out_dir = Path(args.out_dir) if args.out_dir else None
    try:
        if args.check:
            target = out_dir or (_REPO_ROOT / "docs" / "reports"
                                 / f"r5-paired-{args.run_date}")
            drift = check_report(args.run_date, target)
            if drift:
                for d in drift:
                    print(f"DRIFT: {d}", file=sys.stderr)
                return 2
            print(f"CHECK OK: {target} is byte-identically reproducible "
                  "from the committed tree")
            return 0
        res = build_report(args.run_date, out_dir=out_dir)
        for name in sorted(res["files"]):
            print(f"wrote {res['out_dir']}/{name}")
        return 0
    except (ValueError, FileNotFoundError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
