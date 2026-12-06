#!/usr/bin/env python3
"""Native-kernel latency measurement (#63 AC3, S3 part 3).

Produces `latency_native.json` — a COMMITTED MEASUREMENT of the end-to-end
per-case latency of the native `tds-kernel` path, where the timed window is
EVERYTHING a consumer pays: request serialization, handoff to the process
(file write + spawn, or pipe write on the live session), the kernel's own
JSON parse/decide/serialize, and response parse in the wrapper. A wall-clock
measurement is not byte-reproducible; that is a declared property of the
artifact (as in `eval_r50/measure_latency.py`), not a defect — every OTHER
conformance number is a deterministic offline replay.

Protocol (constants below are mirrored into the artifact header):

- **Cases**: exactly the shared `conformance._nk_cases()` set — the five
  frozen verify fixtures and the three run episodes the teeth pin. The
  latency artifact times the SAME requests the suite verifies, never a
  lookalike; each case's `expect_sha256` in the artifact is the canonical
  hash of the same expectation the teeth assert.
- **Modes**:
  - `cold` — one process per call via the file-mode wrapper
    (`native_kernel.verify_file` / `run_file`): the cold-start path
    including process spawn and Lean runtime init;
  - `persistent` — ONE `--stdio` process (`native_kernel.StdioSession`) held
    across the whole phase; per-request round-trip on the live session, the
    steady-state a long-lived supervisor would run (possible since the
    kernel flushes per response block).
- **Repeats**: `*_WARMUP` untimed reps (the FIRST warmup rep of each mode
  doubles as the parity guard: the measured answer must equal the case
  expectation, else the harness would be timing a wrong path), then
    `*_TIMED` timed reps, `time.perf_counter`; cases interleaved round-robin
    inside every rep so drift hits all cases alike. Per-case median and
    nearest-rank p95 over the sorted samples, milliseconds, 6 decimals.

Run:  python3 conformance/measure_latency_native.py   # rewrites the artifact
"""

from __future__ import annotations

import hashlib
import json
import math
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

import conformance as C

ARTIFACT = Path(__file__).resolve().parent / "latency_native.json"

COLD_WARMUP = 2
COLD_TIMED = 20
PERSIST_WARMUP = 50
PERSIST_TIMED = 200


def _call_cold(entry: dict):
    if entry["kind"] == "verify":
        return [C._nk.verify_file(entry["env"])]  # single-line block
    return C._nk.run_file(entry["env"])


def _call_persistent(sess: "C._nk.StdioSession", entry: dict):
    return sess.request(entry["env"], entry["nlines"])


def _round6(x: float) -> float:
    return round(x, 6)


def main() -> None:
    cases = C._nk_cases()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # ---- cold-start phase -------------------------------------------------
    for entry in cases:  # parity guard, untimed
        got = _call_cold(entry)
        assert got == entry["expect"], (
            f"{entry['name']}: cold-path answer != expectation")
    cold_samples = {c["name"]: [] for c in cases}
    for _ in range(COLD_WARMUP + COLD_TIMED):
        timed = _ >= COLD_WARMUP
        for entry in cases:
            t0 = time.perf_counter()
            got = _call_cold(entry)
            dt = time.perf_counter() - t0
            assert got == entry["expect"], (
                f"{entry['name']}: cold answer drifted mid-run")
            if timed:
                cold_samples[entry["name"]].append(_round6(dt * 1000.0))

    # ---- persistent phase -------------------------------------------------
    sess = C._nk.StdioSession()
    try:
        first = True
        for entry in cases:  # parity guard, untimed
            got = _call_persistent(sess, entry)
            assert got == entry["expect"], (
                f"{entry['name']}: persistent-path answer != expectation")
            first = False
        del first
        persist_samples = {c["name"]: [] for c in cases}
        for rep in range(PERSIST_WARMUP + PERSIST_TIMED):
            timed = rep >= PERSIST_WARMUP
            for entry in cases:
                t0 = time.perf_counter()
                got = _call_persistent(sess, entry)
                dt = time.perf_counter() - t0
                assert got == entry["expect"], (
                    f"{entry['name']}: persistent answer drifted mid-run")
                if timed:
                    persist_samples[entry["name"]].append(
                        _round6(dt * 1000.0))
    finally:
        sess.close()

    # ---- artifact ----------------------------------------------------------
    by_name = {c["name"]: c for c in cases}
    cells = []
    for entry in cases:
        name = entry["name"]
        cell = {"name": name, "kind": entry["kind"],
                "block_lines": entry["nlines"],
                "expect_sha256": hashlib.sha256(json.dumps(
                    entry["expect"], sort_keys=True,
                    separators=(",", ":")).encode()).hexdigest()}
        for mode, samp in (("cold", cold_samples[name]),
                           ("persistent", persist_samples[name])):
            cell[mode] = {
                "samples_ms": samp,
                "median_ms": _round6(statistics.median(samp)),
                "p95_ms": _round6(sorted(samp)[math.ceil(0.95 * len(samp)) - 1]),
            }
        assert cell["persistent"]["median_ms"] < cell["cold"]["median_ms"], (
            f"{name}: persistent steady-state did not beat cold-start — "
            "the modes are not separated, investigate before committing")
        cells.append(cell)
    del by_name

    artifact = {
        "artifact": "latency-native-v1",
        "generated": now,
        "units": "milliseconds",
        "window": ("end-to-end per case: request JSON serialize + IPC "
                   "(file write+spawn for cold, pipe round-trip on the live "
                   "session for persistent) + kernel JSON parse/decide/"
                   "serialize + wrapper-side response parse"),
        "cases_source": "conformance._nk_cases() (#63 shared case set)",
        "repeats": {
            "cold": {"warmup": COLD_WARMUP, "timed": COLD_TIMED},
            "persistent": {"warmup": PERSIST_WARMUP,
                           "timed": PERSIST_TIMED},
        },
        "stats": "median + nearest-rank p95 over the sorted samples",
        "cases": cells,
    }
    ARTIFACT.write_text(json.dumps(artifact, indent=2) + "\n")
    print(f"wrote {ARTIFACT}")
    for cell in cells:
        print(f"  {cell['name']:<9} {cell['kind']:<6} "
              f"cold med {cell['cold']['median_ms']:>9.3f} ms   "
              f"persist med {cell['persistent']['median_ms']:>8.3f} ms")


if __name__ == "__main__":
    main()
