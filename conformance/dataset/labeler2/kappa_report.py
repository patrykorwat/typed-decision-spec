#!/usr/bin/env python3
"""Labeler-2 kappa / run report (#44 M3-c step 4, issue #54, D-M3-4).

Consumes the artifacts of one Labeler-2 run directory (raw_outputs.jsonl,
run_summary.json produced by run_labeler2.py) plus the committed sample and
the committed case files, and writes kappa_report.json into the run dir:

  per type (act / tool / noul):
    n + per-split counts
    raw agreement / disagreement counts
    disagreement pair counts (gold vs labeler-2 label)
    Cohen's kappa (labeler.cohens_kappa) and the integer per-mille form
    gate flag: kappa_per_mille >= 800 (pre-registered; see below)
    observed marginals for BOTH sides (gold and labeler-2)

Design decisions (recorded BEFORE the first real run):

- SEPARATE FROM THE RUNNER: this report reads gold; the runner is
  gold-blind.  Kappa is never computed inside run_labeler2.py.
- INTEGER PER-MILLE, FLOOR: kappa_per_mille = floor(1000 * kappa)
  computed in exact integer arithmetic from the paired counts
  (kappa = (A*n - S) / (n^2 - S) with A agreements, S = sum over classes
  of gold-count * labeler2-count).  Floor is the CONSERVATIVE reading:
  rounding can never lift a run past the 800 gate.
- INVALID IS A LABEL CLASS: an off-vocabulary answer recorded as INVALID
  by the runner counts as a disagreement downstream (never corrected);
  it enters kappa as its own class.
- GATE APPLIES TO THE FINAL RUN: the flag in this report is computed per
  run; per D-M3-4 the freeze gate is evaluated on the FINAL run only
  (after any re-draw / fix), never on an intermediate one.

Loud failures (exit 1, no report):
  - run_summary.json missing or mode != "run" (dry-run dirs are refused)
  - artifact hashes of the committed inputs differ from the run summary
  - raw_outputs units do not match the committed sample exactly
    (missing / extra / duplicated ids, or a split mismatch)
  - a raw record's model_id / revision differs from the committed
    environment checkpoint
  - a sampled case file has no gold field

Usage:
  python3 kappa_report.py --run-dir <dir> [--report-out <path>]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET = HERE.parent
if str(DATASET) not in sys.path:
    sys.path.insert(0, str(DATASET))

SCHEMA_REPORT = "labeler2-kappa-report"
KAPPA_GATE_PER_MILLE = 800

GOLD_FIELDS = {"act": "gold_action", "tool": "gold_tool", "noul": "gold"}


def _fail(msg: str) -> None:
    print(f"kappa_report: FATAL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def kappa_per_mille(gold: list, other: list) -> int:
    """floor(1000 * Cohen's kappa) in exact integer arithmetic.

    kappa = (A*n - S) / (n^2 - S) with A = agreements,
    S = sum over classes of (gold count * other count).  The integer
    per-mille is floor(1000 * kappa) exactly: no float rounding ever
    inflates the reported value.
    """
    import labeler  # dataset root, path inserted above

    if len(gold) != len(other):
        raise ValueError("paired label lists must have equal length")
    if not gold:
        raise ValueError("kappa needs at least one paired label")
    labeler.cohens_kappa(gold, other)  # sanity: same domain rules
    n = len(gold)
    classes = set(gold) | set(other)
    agreements = sum(1 for a, b in zip(gold, other) if a == b)
    s = sum(gold.count(c) * other.count(c) for c in classes)
    num, den = n * agreements - s, n * n - s
    if den == 0:
        return 1000  # degenerate unanimous single class: perfect agreement
    return (1000 * num) // den


def load_run(run_dir: Path) -> tuple:
    """Read and gate-check the run artifacts; return (records, summary)."""
    import labeler2.labeler2_checkpoint as ck

    summary_path = run_dir / "run_summary.json"
    if not summary_path.exists():
        _fail(f"missing {summary_path} (not a completed run dir?)")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if summary.get("mode") != "run":
        _fail(f"run mode is {summary.get('mode')!r}; kappa needs a real run")
    if not (run_dir / "raw_outputs.jsonl").exists():
        _fail(f"missing {run_dir / 'raw_outputs.jsonl'}")

    committed = {}
    for name in ("environment_checkpoint.json", "prompt_templates.json",
                 "sample_r2_m3_c.json"):
        committed[name] = hashlib.sha256(
            (HERE / name).read_bytes()).hexdigest()
    for name, digest in committed.items():
        if summary.get("artifact_hashes", {}).get(name) != digest:
            _fail(f"committed input {name} changed since the run "
                  "(artifact hash drift)")

    records = [json.loads(line) for line in
               (run_dir / "raw_outputs.jsonl").read_text(
                   encoding="utf-8").splitlines() if line.strip()]

    ckpt = json.loads((HERE / "environment_checkpoint.json")
                      .read_text(encoding="utf-8"))
    want_model = ckpt["selection"]["model_id"]
    # v3 delta: the run identity is run_revision (40-hex HF revision for
    # the local-vLLM branches, agy-<version> for the harness branch).
    want_rev = ckpt["model"].get("run_revision") \
        or ckpt["model"].get("hf_revision_sha")
    for rec in records:
        if rec.get("model_id") != want_model or \
                rec.get("revision") != want_rev:
            _fail(f"{rec.get('case_id')}: record came from "
                  f"{rec.get('model_id')}@{rec.get('revision')}, "
                  f"checkpoint pins {want_model}@{want_rev}")
    return records, summary, ckpt


def check_sample(records: list) -> dict:
    """raw_outputs must cover exactly the committed sample ids."""
    sample = json.loads((HERE / "sample_r2_m3_c.json").read_text(
        encoding="utf-8"))["sample"]
    want = {}
    for qtype, splits in sample.items():
        for split, ids in splits.items():
            for cid in ids:
                want[(qtype, split, cid)] = want.get(
                    (qtype, split, cid), 0) + 1
    got = {}
    for rec in records:
        key = (rec["qtype"], rec["split"], rec["case_id"])
        got[key] = got.get(key, 0) + 1
    missing = sorted(set(want) - set(got))
    extra = sorted(set(got) - set(want))
    dupes = sorted(k for k, v in got.items() if v > 1)
    if missing or extra or dupes:
        parts = []
        if missing:
            parts.append(f"missing {missing[:5]}{'...' if len(missing) > 5 else ''}")
        if extra:
            parts.append(f"extra {extra[:5]}{'...' if len(extra) > 5 else ''}")
        if dupes:
            parts.append(f"duplicated {dupes[:5]}")
        _fail("raw_outputs do not match the committed sample: "
              + "; ".join(parts))
    by_type_split = {}
    for qtype, split, cid in want:
        by_type_split.setdefault(qtype, {}).setdefault(split, 0)
        by_type_split[qtype][split] += 1
    return by_type_split


def gold_labels(records: list) -> dict:
    """Gold label per case from the committed case file (loud on missing)."""
    out = {}
    for rec in records:
        path = DATASET / "cases" / rec["qtype"] / f"{rec['case_id']}.json"
        case = json.loads(path.read_text(encoding="utf-8"))
        field = GOLD_FIELDS[rec["qtype"]]
        if field not in case:
            _fail(f"{rec['case_id']}: case file has no {field}")
        out[rec["case_id"]] = str(case[field])
    return out


def build_report(run_dir: Path) -> dict:
    records, summary, ckpt = load_run(run_dir)
    by_type_split = check_sample(records)
    gold = gold_labels(records)

    per_type = {}
    for qtype in ("act", "tool", "noul"):
        recs = [r for r in records if r["qtype"] == qtype]
        g = [gold[r["case_id"]] for r in recs]
        l2 = [str(r["parsed_answer"]) for r in recs]
        n = len(recs)
        agreements = sum(1 for a, b in zip(g, l2) if a == b)
        pairs = {}
        for a, b in zip(g, l2):
            if a != b:
                key = f"{a}|{b}"
                pairs[key] = pairs.get(key, 0) + 1
        import labeler
        pm = kappa_per_mille(g, l2)
        per_type[qtype] = {
            "n": n,
            "per_split": dict(sorted(
                by_type_split.get(qtype, {}).items())),
            "agreements": agreements,
            "disagreements": n - agreements,
            "disagreement_pairs": dict(sorted(pairs.items())),
            "kappa": labeler.cohens_kappa(g, l2),
            "kappa_per_mille": pm,
            "gate_per_mille_800": pm >= KAPPA_GATE_PER_MILLE,
            "marginals": {
                "gold": {c: g.count(c) for c in sorted(set(g))},
                "labeler2": {c: l2.count(c) for c in sorted(set(l2))},
            },
        }
    return {
        "schema": SCHEMA_REPORT,
        "run_dir": str(run_dir),
        "mode": summary.get("mode"),
        "model_id": ckpt["selection"]["model_id"],
        "revision": ckpt["model"].get("run_revision")
                    or ckpt["model"].get("hf_revision_sha"),
        "units": summary.get("units"),
        "gate_rule": f"per type kappa_per_mille >= {KAPPA_GATE_PER_MILLE} "
                     "(evaluated on the FINAL run only, D-M3-4)",
        "per_type": per_type,
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Labeler-2 kappa / run report over a run dir")
    ap.add_argument("--run-dir", required=True,
                    help="run directory with raw_outputs.jsonl + "
                         "run_summary.json from run_labeler2.py")
    ap.add_argument("--report-out", default=None,
                    help="output path (default <run-dir>/kappa_report.json)")
    args = ap.parse_args()

    run_dir = Path(args.run_dir)
    report = build_report(run_dir)
    out = Path(args.report_out) if args.report_out \
        else run_dir / "kappa_report.json"
    out.write_text(json.dumps(report, indent=2, sort_keys=True,
                              ensure_ascii=False) + "\n", encoding="utf-8")
    flags = ", ".join(
        f"{t}: {r['kappa_per_mille']}/1000 "
        f"({'PASS' if r['gate_per_mille_800'] else 'FAIL'})"
        for t, r in report["per_type"].items())
    print(f"kappa report -> {out}")
    print(f"  {flags}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
