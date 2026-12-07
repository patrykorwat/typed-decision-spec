#!/usr/bin/env python3
"""R51 Gate 5 latency study (#64, design note section 10).

Aggregates the per-item wall times the Gate 4 runner already records
(`t_native_ms` / `t_pfull_ms` per work item, end to end: wire write,
compute, parse) into the pre-registered latency picture:

- persistent-vs-persistent: both arms are equally persistent processes,
  so per-item times are directly comparable; the table splits them by
  work kind (verify / run) and reports n / min / mean / p50 / p95 / p99
  / max per arm and kind, plus the paired per-item delta
  (native - pfull) with a native-faster tally;
- cold start, reported SEPARATELY (never pooled into the persistent
  table): one FULL process lifecycle per sample -- spawn with the same
  isolation prefix and resource limits as the paired run, one verify
  request, first complete response block -- because the steady-state
  numbers above never pay process start-up, and mixing the two would
  flatter whichever arm is quoted first.

Percentile convention (fixed, tooth-pinned): nearest rank on the sorted
sample, rank = ceil(q/100 * n) clamped into [1, n]; ties keep the lower
order-statistic.  Latency numbers are wall-clock measurements declared
non-reproducible beyond distribution shape (R50 convention) -- the teeth
pin the aggregation math and the live shape, never exact milliseconds.

The module computes; the conformance tooth `test_r51_latency` pins it.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
REPO = EVAL_DIR.parent.parent
PFULL_PATH = EVAL_DIR / "pfull" / "implementation" / "pfull.py"

PERCENTILES = (50, 95, 99)
COLD_REPS_DEFAULT = 5


def pct(xs, q):
    """Nearest-rank percentile: sorted sample, rank ceil(q*n/100)
    (integer arithmetic), clamped into [1, n]."""
    assert xs, "percentile of an empty sample"
    assert 0 < q <= 100, "quantile out of range"
    s = sorted(xs)
    rank = (q * len(s) + 99) // 100
    rank = max(1, min(rank, len(s)))
    return s[rank - 1]


def _stats(xs):
    """Distribution shape of one sample (ms)."""
    return {"n": len(xs), "min": min(xs), "mean": sum(xs) / len(xs),
            **{f"p{q}": pct(xs, q) for q in PERCENTILES}, "max": max(xs)}


def latency_table(manifest, items):
    """Persistent-arm latency table from a Gate 4 run manifest.

    `items` is the runner's work list (kind/id per item); the join is by
    id and a mismatch is loud -- a silent drop would shrink a denominator
    nobody announced.  Every result entry must carry both arm timings.
    """
    kind_of = {i["id"]: i["kind"] for i in items}
    per = {arm: {k: [] for k in ("verify", "run")}
           for arm in ("native", "pfull")}
    deltas = []
    native_faster = 0
    for iid, res in manifest["results"].items():
        assert iid in kind_of, f"manifest result {iid} not in the work list"
        kind = kind_of[iid]
        for arm in ("native", "pfull"):
            key = f"t_{arm}_ms"
            assert key in res, f"result {iid}: missing arm timing {key}"
            per[arm][kind].append(res[key])
        d = res["t_native_ms"] - res["t_pfull_ms"]
        deltas.append(d)
        native_faster += 1 if d < 0 else 0
    total = sum(len(v) for arm in per.values() for v in arm.values())
    assert total == 2 * len(manifest["results"]), "item split lost entries"
    return {
        "units": "ms",
        "clock": "wall, end to end (wire + compute + parse), per item",
        "persistent": {arm: {k: _stats(v) if v else None
                             for k, v in kinds.items()}
                       for arm, kinds in per.items()},
        "paired_delta": {**_stats(deltas), "native_faster": native_faster},
    }


def cold_start(reps=COLD_REPS_DEFAULT, iso=None):
    """Cold-start probe: `reps` FULL process lifecycles per arm, same
    isolation prefix and resource limits as the paired run, one verify
    request each.  The measured span is spawn -> first COMPLETE response
    block (teardown excluded, after the clock stops).  Both arms answer
    the SAME pre-serialized verify request; the parsed responses must
    agree -- a cold-start sample that is fast but wrong is discarded
    loudly, not averaged in.  Returns raw per-arm samples; summary via
    `cold_summary`."""
    assert reps >= 1, "cold start needs at least one sample"
    import run_r51 as _rr          # repo-local: arm spawn parity
    import native_kernel as _nk    # repo-local: the native arm session

    if iso is None:
        iso = _rr.isolation()
    prefix = iso["wrapper"]
    verifies = sorted((i for i in _rr.work() if i["kind"] == "verify"),
                      key=lambda i: i["id"])
    item = verifies[0]
    samples = {"native": [], "pfull": []}
    ref_out = None
    for _ in range(reps):
        # native: full session lifecycle around ONE request
        t0 = time.monotonic()
        sess = _nk.StdioSession(prefix=prefix, preexec=_rr._limits)
        out_n = sess.request_raw(item["req"], item["nlines"])
        t_n = (time.monotonic() - t0) * 1000
        sess.close()
        # pfull: spawn -> one request -> first complete block
        t0 = time.monotonic()
        p = subprocess.Popen(
            prefix + [sys.executable, str(PFULL_PATH)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, bufsize=1, preexec_fn=_rr._limits)
        assert p.stdin is not None and p.stdout is not None
        p.stdin.write(item["req"])
        p.stdin.flush()
        out_p = [json.loads(p.stdout.readline())]
        t_p = (time.monotonic() - t0) * 1000
        p.stdin.close()
        p.wait(timeout=60)
        assert out_n == out_p, "cold-start arms disagree on the probe item"
        if ref_out is None:
            ref_out = out_n
        assert out_n == ref_out, "cold-start response drifted between reps"
        samples["native"].append(t_n)
        samples["pfull"].append(t_p)
    return {"reps": reps, "request_id": item["id"], "samples": samples,
            "definition": "spawn -> first complete response block, ms",
            "isolation_mode": iso["mode"]}


def cold_summary(cold):
    """Distribution shape per arm; a SEPARATE object by contract -- the
    report never pools these with the persistent table."""
    return {arm: _stats(xs) for arm, xs in cold["samples"].items()}
