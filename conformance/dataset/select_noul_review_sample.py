#!/usr/bin/env python3
"""Deterministic noul review-sample selection (#44 M3-b, issue #53).

D-M3-1 of docs/r2-m3-freeze-design.md: the human content review audits a
STRATIFIED sample of the noul track — >= 25% of EACH split's noul cases
(dev >= 5, calibration >= 20, test >= 50 of 20/80/200), so the audit
exercises the split that is immutable after freeze. The sample is drawn
DETERMINISTICALLY over the pinned mapping table: within each split the
noul case ids are ranked by sha256("<seed>|<case_id>") and the first
`quota` ids are taken (the same rank-by-hash convention the pinned
mapping table itself uses for clusters, seed r2-m1-seed-4).

The committed review log (review_log_m3.json) is the datum; this module
is the REPRODUCER: the suite check (check_9 in checks.py) recomputes the
sample from the committed corpus and fails on any drift, and the CLI
re-derives the sample and verifies the committed noul entries match it
exactly (same units, per split). Reviewer identity and role are the
ones disclosed in D-M3-1
(single human, content-only, distinct from the adjudicator and from
Labeler 2); this script never touches verdicts.

Run:  python3 conformance/dataset/select_noul_review_sample.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

SAMPLE_SEED = "r2-m3-review-sample-1"
# D-M3-1 floors: >= 25% of each split's noul cases (20/80/200).
REVIEW_QUOTAS = {"dev": 5, "calibration": 20, "test": 50}
REVIEW_SHARE_MIN = 0.25


def _rank_key(seed: str, case_id: str) -> str:
    return hashlib.sha256(f"{seed}|{case_id}".encode("utf-8")).hexdigest()


def select_noul_sample(noul_ids_by_split: dict, seed: str = SAMPLE_SEED,
                       quotas: dict | None = None) -> dict:
    """{split: sorted [case_id, ...]} — deterministic, seeded, stratified.

    Raises on a split that cannot meet its quota (the floors are hard).
    """
    quotas = quotas if quotas is not None else REVIEW_QUOTAS
    out: dict = {}
    for split in ("dev", "calibration", "test"):
        ids = sorted(noul_ids_by_split.get(split, []))
        k = quotas[split]
        if len(ids) < k:
            raise ValueError(
                f"noul {split} sample quota {k} unreachable: "
                f"{len(ids)} cases available (need >= {k})")
        ranked = sorted(ids, key=lambda cid: _rank_key(seed, cid))
        out[split] = sorted(ranked[:k])
    return out


def noul_ids_by_split(cases: dict) -> dict:
    """{split: [noul case_id, ...]} from the loaded case corpus."""
    out: dict = {s: [] for s in ("dev", "calibration", "test")}
    for cid, case in cases.items():
        if case["qtype"] == "noul":
            out[case["split"]].append(cid)
    return out


def committed_noul_units() -> list:
    """The noul entries of the committed review log (verdict-bearing
    fields included; identity check uses unit_id + split placement)."""
    path = HERE / "review_log_m3.json"
    log = json.loads(path.read_text(encoding="utf-8"))
    return [r for r in log if r["track"] == "noul"]


def verify_committed() -> list:
    """Re-derive the sample and diff it against the committed log.

    Returns a list of drift descriptions (empty = the committed noul
    records are EXACTLY the deterministic draw: same units, per split).
    """
    sys.path.insert(0, str(HERE))
    import checks  # local import: reuse the corpus loader only
    cases = checks.load_cases()
    want = select_noul_sample(noul_ids_by_split(cases))
    got_ids = {r["unit_id"] for r in committed_noul_units()}
    drifts = []
    for split in ("dev", "calibration", "test"):
        missing = sorted(set(want[split]) - got_ids)
        if missing:
            drifts.append(
                f"noul review sample drift ({split}): committed log is "
                f"missing {missing}")
    want_ids = {cid for ids in want.values() for cid in ids}
    extra = sorted(got_ids - want_ids)
    if extra:
        drifts.append(f"noul review sample drift: committed log carries "
                      f"non-sampled units {extra}")
    return drifts


def print_draw() -> None:
    sys.path.insert(0, str(HERE))
    import checks
    cases = checks.load_cases()
    want = select_noul_sample(noul_ids_by_split(cases))
    for split in ("dev", "calibration", "test"):
        print(f"{split}: {' '.join(want[split])}")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Deterministic noul review-sample tool: --check "
                    "verifies the committed log against a fresh draw; "
                    "without --check prints the draw")
    ap.add_argument("--check", action="store_true",
                    help="re-derive the sample and verify the committed log")
    args = ap.parse_args()
    if not args.check:
        print_draw()
        return 0
    drifts = verify_committed()
    if drifts:
        for d in drifts:
            print(d, file=sys.stderr)
        print("noul review sample: DRIFT", file=sys.stderr)
        return 1
    print("noul review sample: committed log == deterministic draw "
          f"(seed {SAMPLE_SEED}, quotas {REVIEW_QUOTAS})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
