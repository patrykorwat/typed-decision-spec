#!/usr/bin/env python3
"""Deterministic Labeler-2 sample selection (#44 M3-c, issue #54).

D-M3-3 of docs/r2-m3-freeze-design.md: Labeler 2 (an independent model
labeler) is evaluated on a STRATIFIED sample of the pinned corpus, sized
to BOTH readings of the Amendment-4 10% floor:

  - per type: the sample for a type is >= 10% of that type's corpus
    (act 23/175, tool 23/175, noul 30/300 = exactly 10%), and
  - corpus-wide: the total sample is >= 10% of the whole corpus
    (76/650), and >= 65 overall, and
  - every type's TEST split alone contributes >= 15 cases (the split
    that is immutable after freeze).

Per-(type, split) quotas (test/calibration/dev): act 15/5/3,
tool 15/5/3, noul 15/10/5 — 76 total. Within each cell the case ids are
ranked by sha256("<seed>|<case_id>") and the first `quota` ids are taken
(the same rank-by-hash convention the pinned mapping table uses for
clusters, seed r2-m1-seed-4).

The committed sample (labeler2/sample_r2_m3_c.json) is the datum; this
module is the REPRODUCER: check_10 in checks.py recomputes the sample
from the committed corpus and fails on any drift, and the CLI re-derives
the sample and verifies the committed file matches it exactly. The
sample is unit ids only — it never touches labels, verdicts, or the
Labeler-2 run outputs.

Run:  python3 conformance/dataset/select_labeler2_sample.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

SAMPLE_SEED = "r2-m3-l2-sample-1"
ALGORITHM_VERSION = "l2-rank-by-hash-v1"
# D-M3-3 quotas per (type, split): test / calibration / dev.
L2_QUOTAS = {
    "act": {"test": 15, "calibration": 5, "dev": 3},
    "tool": {"test": 15, "calibration": 5, "dev": 3},
    "noul": {"test": 15, "calibration": 10, "dev": 5},
}
# Amendment-4 floor readings, integer-only.
MIN_PER_TYPE = 15      # every type's total sample >= 15
MIN_TEST_PER_TYPE = 15  # every type's TEST split alone >= 15
MIN_OVERALL = 65       # whole sample >= 65
PCT_NUM, PCT_DEN = 10, 100  # >= 10% of the corpus (per type and overall)

SPLITS = ("dev", "calibration", "test")
QTYPES = ("act", "noul", "tool")


def _rank_key(seed: str, case_id: str) -> str:
    return hashlib.sha256(f"{seed}|{case_id}".encode("utf-8")).hexdigest()


def ids_by_cell(cases: dict) -> dict:
    """{(qtype, split): [case_id, ...]} from the loaded case corpus."""
    out: dict = {}
    for qtype in QTYPES:
        for split in SPLITS:
            out[(qtype, split)] = []
    for cid, case in cases.items():
        key = (case["qtype"], case["split"])
        if key in out:
            out[key].append(cid)
    return out


def select_l2_sample(cases: dict, seed: str = SAMPLE_SEED,
                     quotas: dict | None = None) -> dict:
    """{qtype: {split: sorted [case_id, ...]}} — deterministic, seeded.

    Raises on a cell that cannot meet its quota (the quotas are hard) and
    on any corpus that cannot meet the Amendment-4 floors (both readings).
    """
    quotas = quotas if quotas is not None else L2_QUOTAS
    cells = ids_by_cell(cases)
    out: dict = {}
    for qtype in QTYPES:
        out[qtype] = {}
        for split in SPLITS:
            k = quotas[qtype][split]
            ids = sorted(cells[(qtype, split)])
            if len(ids) < k:
                raise ValueError(
                    f"{qtype} {split} sample quota {k} unreachable: "
                    f"{len(ids)} cases available (need >= {k})")
            ranked = sorted(ids, key=lambda cid: _rank_key(seed, cid))
            out[qtype][split] = sorted(ranked[:k])
    corpus_counts = {
        (qtype, split): len(cells[(qtype, split)])
        for qtype in QTYPES for split in SPLITS}
    fails = sample_floors(out, corpus_counts)
    if fails:
        raise ValueError("Labeler-2 sample floors unmet: " + "; ".join(fails))
    return out


def sample_floors(sample: dict, corpus_counts: dict) -> list:
    """Both readings of the Amendment-4 floor, integer arithmetic only.

    `sample` maps qtype -> split -> ids; `corpus_counts` maps
    (qtype, split) -> corpus size. Returns a list of failure strings
    (empty = all floors met). Single-sourced here (P3-1, #53 precedent);
    checks.py imports it.
    """
    fails: list = []
    per_type_total = {}
    for qtype in QTYPES:
        total = sum(len(sample[qtype][split]) for split in SPLITS)
        per_type_total[qtype] = total
        corpus_total = sum(corpus_counts.get((qtype, split), 0)
                           for split in SPLITS)
        if total < MIN_PER_TYPE:
            fails.append(f"{qtype}: sample {total} < per-type floor "
                         f"{MIN_PER_TYPE}")
        n_test = len(sample[qtype]["test"])
        if n_test < MIN_TEST_PER_TYPE:
            fails.append(f"{qtype}: test-split sample {n_test} < floor "
                         f"{MIN_TEST_PER_TYPE}")
        # reading A: >= 10% of the type's own corpus
        if corpus_total and total * PCT_DEN < PCT_NUM * corpus_total:
            fails.append(f"{qtype}: sample {total}/{corpus_total} under the "
                         f"{PCT_NUM}% per-type floor")
    overall = sum(per_type_total.values())
    corpus_all = sum(corpus_counts.values())
    if overall < MIN_OVERALL:
        fails.append(f"overall sample {overall} < floor {MIN_OVERALL}")
    # reading B: the whole sample is >= 10% of the whole corpus
    if corpus_all and overall * PCT_DEN < PCT_NUM * corpus_all:
        fails.append(f"overall sample {overall}/{corpus_all} under the "
                     f"{PCT_NUM}% corpus-wide floor")
    return fails


def committed_sample(path: Path | None = None) -> dict:
    """The committed sample file (the datum), parsed."""
    path = path if path is not None else HERE / "labeler2" / "sample_r2_m3_c.json"
    return json.loads(path.read_text(encoding="utf-8"))


def verify_committed(sample_path: Path | None = None) -> list:
    """Re-derive the sample and diff it against the committed file.

    Returns a list of drift descriptions (empty = the committed sample IS
    the deterministic draw: same units, per (type, split)).
    """
    sys.path.insert(0, str(HERE))
    import checks  # local import: reuse the corpus loader only
    cases = checks.load_cases()
    want = select_l2_sample(cases)
    got = committed_sample(sample_path)["sample"]
    drifts = []
    for qtype in QTYPES:
        for split in SPLITS:
            want_ids = set(want[qtype][split])
            got_ids = set(got.get(qtype, {}).get(split, []))
            missing = sorted(want_ids - got_ids)
            extra = sorted(got_ids - want_ids)
            if missing:
                drifts.append(f"Labeler-2 sample drift ({qtype}/{split}): "
                              f"committed file is missing {missing}")
            if extra:
                drifts.append(f"Labeler-2 sample drift ({qtype}/{split}): "
                              f"committed file carries non-sampled units "
                              f"{extra}")
    return drifts


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Deterministic Labeler-2 sample tool: --check "
                    "verifies the committed file against a fresh draw")
    ap.add_argument("--check", action="store_true",
                    help="verify the committed sample; without it the "
                         "draw is printed")
    args = ap.parse_args()
    if not args.check:
        sys.path.insert(0, str(HERE))
        import checks
        want = select_l2_sample(checks.load_cases())
        for qtype in QTYPES:
            for split in SPLITS:
                print(f"{qtype}/{split}: {' '.join(want[qtype][split])}")
        return 0
    sys.path.insert(0, str(HERE))
    drifts = verify_committed()
    for d in drifts:
        print(d, file=sys.stderr)
    print(f"labeler2 sample: {len(drifts)} drift(s)")
    return 1 if drifts else 0


if __name__ == "__main__":
    sys.exit(main())
