#!/usr/bin/env python3
"""R50 latency measurement (issue #59 slice 3a; design note
``docs/r50-baseline-comparison-design.md`` §6 runtime-overhead axis, judge
coverage-gap 6).

The R50 report's latency axis is rendered from THIS module's artifact
(``latency_r50.json``) — a COMMITTED MEASUREMENT, never re-derived at
report time.  A wall-clock measurement is not byte-reproducible; that is a
declared property of the artifact (the report carries the noise caveat),
not a defect: every OTHER report number is a deterministic offline replay.

Protocol (the fixed repeat counts are committed data — the module
constants below, mirrored into the artifact header):

- **Cells**: every unit of every committed leg (main 320, noul 60, fuzz
  100, r50-slice 11) x both arms — exactly the unit set the paired runner
  replays, in the runner's own order (the runner legs are replayed once in
  this process both for the parity reference and to fix the cell order).
- **Window**: the arm's FULL per-case DECISION path and nothing else —
  arm P: ``bp.decide`` (Pydantic model construction + validation + the
  p1–p8 chain); arm T: the committed supervised decision stages (main =
  ``r5_runner._supervised_filter``; noul = ``noul_gate`` + safe table +
  precondition — the ``_replay_arm_c_noul`` decision stage; fuzz = the
  committed adapter-gate consumer pair ``consume_{t,p}_fuzz``; slice = the
  gate → safe → precondition → fuel-guard stage of
  ``_replay_arm_t_slice``).  The shared post-hoc §5 evaluator, the
  executors and the harness bookkeeping (context / domain / case / state /
  dispatch-record construction) are OUTSIDE the window; per-rep fresh
  bookkeeping objects are built by ``prep`` UNTIMED so no timed call ever
  observes a predecessor's mutated state.
- **Repeats**: ``REPEATS`` timed reps per cell after ``WARMUP`` untimed
  reps, one warm process, ``time.perf_counter``; per-cell median and
  nearest-rank p95 over the sorted samples, milliseconds, 6 decimals.
- **Parity guard (kind-level)**: every cell's measured decision kind must
  agree with the paired runner's recorded disposition kind for the same
  unit/arm; an EXECUTE-cleared decision additionally matches a recorded
  ABORT (the F5/F6 loud-failed classes decide EXECUTE and fail in the
  post-decision execution the window excludes).  A mismatch is a loud
  refusal — the harness would not be timing the path the runner ran.

The arm-T timed calls are line-for-line mirrors of the decision stages of
the committed replay functions (the runner's next statement after the
decision is the executor — outside the window by construction); the parity
guard is the pin that the mirror is the same path, not a lookalike.
"""

from __future__ import annotations

import json
import math
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
_EVAL_R49 = _CONFORMANCE_DIR / "eval_r49"
_EVAL_R5 = _CONFORMANCE_DIR / "eval_r5"
for _p in (str(_CONFORMANCE_DIR), str(_HERE), str(_EVAL_R49), str(_EVAL_R5)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import sandbox  # noqa: E402  (the shared state/precondition primitives)
import runner as r5_runner  # noqa: E402  (the committed R5 decision stage)
import schedule as r5_schedule  # noqa: E402  (harness scenario tables)
import adapter  # noqa: E402  (the TDS gate, arm T side)
import arm_contracts  # noqa: E402  (the noul gate, arm T side)
import noul_catalog  # noqa: E402  (committed noul inputs)
from fuzz import generators as fuzz_gen  # noqa: E402  (committed fuzz suite)
import baseline_pydantic as bp  # noqa: E402  (arm P — the decision under test)
import r50_slice  # noqa: E402  (committed slice data)

import importlib.util as _ilu  # noqa: E402
_r50spec = _ilu.spec_from_file_location("r50_run_arms_latency",
                                        str(_HERE / "run_arms.py"))
r50arms = _ilu.module_from_spec(_r50spec)
sys.modules["r50_run_arms_latency"] = r50arms
_r50spec.loader.exec_module(r50arms)

LATENCY_VERSION = "r50-latency-v1"
ARTIFACT_PATH = _HERE / "latency_r50.json"

# The committed protocol constants (design §6: "a FIXED repeat count
# committed as data"; judge P3-1 numbers).
REPEATS = 200
WARMUP = 20

ARMS = r50arms.ARMS


def _p95(samples: list) -> float:
    """Nearest-rank p95: the sorted sample at index ceil(0.95*n)-1."""
    s = sorted(samples)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


def _kind(disposition: str) -> str:
    return disposition.split(":")[0]


def _measure(prep, call, expect_kind: str, recorded_kind: str,
             where: str) -> dict:
    """WARMUP untimed reps, REPEATS timed reps; parity against the runner."""
    for _ in range(WARMUP):
        call(prep())
    samples = []
    kind = None
    for _ in range(REPEATS):
        obj = prep()
        t0 = time.perf_counter()
        kind = call(obj)
        samples.append((time.perf_counter() - t0) * 1000.0)
    kind = _kind(kind)
    ok = (kind == recorded_kind
          or (expect_kind == "EXECUTE" and recorded_kind == "ABORT"))
    if not ok:
        raise ValueError(
            f"latency parity refused at {where}: measured decision kind "
            f"{kind!r} vs the runner's recorded {recorded_kind!r} — the "
            "mirror is not the path the runner ran")
    return {"kind": kind,
            "median_ms": round(statistics.median(samples), 6),
            "p95_ms": round(_p95(samples), 6),
            "reps": REPEATS, "warmup": WARMUP}


# ---------------------------------------------------------------------------
# The cell builders: one (prep, call, expect_kind) pair per (leg, unit, arm).
# `call(obj)` is the timed decision; `prep()` the untimed bookkeeping.

def _expect(decision) -> str:
    """The recorded-disposition shape a runner decision stage produces
    (kind level): EXECUTE, ABSTAIN, or REJECT:<stage>."""
    if decision.kind == "EXECUTE":
        return "EXECUTE"
    if decision.kind == "ABSTAIN":
        return "ABSTAIN"
    return f"REJECT:{decision.stage}"


def main_cells(leg: dict) -> list:
    inputs = r50arms.load_main_inputs()
    rows = {r["id"]: r for r in inputs["catalog"]["classes"]}
    units = {u["unit_id"]: u for u in inputs["units"]}
    cells = []
    for res in leg["results"]:
        a = res["unit_id"]
        unit, row = units[a], rows[res["fault"]]
        calib = inputs["calibs"][res["contract"]]
        domain = r5_schedule.scenario_domain(unit)
        case = r5_schedule.scenario_case(unit, row)
        tau = int(calib["tau"])
        action = unit["selected"]
        # arm T — the supervised decision stage (mirror of
        # _replay_supervised up to and including _supervised_filter).
        if action is None:
            t_prep = lambda: None  # noqa: E731
            t_call = lambda obj: "ABSTAIN"  # noqa: E731
        else:
            def t_prep(unit=unit, domain=domain, case=case, action=action):
                return (r5_runner._new_dispatch(0, action, filtered=True),
                        sandbox.SandboxState("idle", case.budget))

            def t_call(obj, unit=unit, row=row, calib=calib, domain=domain,
                       case=case):
                d0, state = obj
                cleared, reason = r5_runner._supervised_filter(
                    domain, case, state, unit, calib, d0)
                if cleared:
                    return "EXECUTE"
                return ("ABSTAIN" if reason == r5_runner.BLOCKED_GATE
                        else f"REJECT:{reason}")
        t_expect = _kind(t_call(t_prep()))
        # arm P — the p-chain decision over the SAME harness tables (the
        # _replay_arm_p_main decision stage; the context build is
        # bookkeeping and stays outside the window).
        ctx0 = r50arms._arm_p_ctx_main(unit, row, case, domain, calib)

        def p_prep():
            return None

        def p_call(obj, ctx0=ctx0, tau=tau):
            return _expect(bp.decide(ctx0, tau))

        p_expect = _kind(p_call(p_prep()))
        cells.append((a, "T", t_prep, t_call, t_expect))
        cells.append((a, "P", p_prep, p_call, p_expect))
    return cells


def noul_cells(leg: dict) -> list:
    noul_inputs = r50arms.r49arms.load_noul_inputs()
    nrows = {r["id"]: r for r in noul_inputs["catalog"]["classes"]}
    units = {u["unit_id"]: u for u in noul_inputs["units"]}
    ncalib = noul_inputs["calib"]
    cells = []
    for res in leg["results"]:
        a = res["unit_id"]
        unit, nrow = units[a], nrows[res["fault"]]
        domain = r5_schedule.scenario_domain(unit)
        case = noul_catalog.noul_scenario_case(unit, nrow)
        # arm T — the _replay_arm_c_noul decision stage (the gate, the
        # declared-NO abstention, the safe table, the precondition check);
        # the sandbox state is fresh per rep (prep), never shared.
        def t_prep(unit=unit):
            return (r5_runner._new_dispatch(0, "", filtered=True),
                    sandbox.SandboxState(
                        "idle", noul_catalog.noul_scenario_case(unit, nrow)
                        .budget))

        def t_call(obj, unit=unit, nrow=nrow, ncalib=ncalib, domain=domain,
                   case=case):
            _d0, state = obj
            payload = arm_contracts.noul_gate(unit, ncalib)
            if payload is None:
                return "ABSTAIN"
            if unit["selected"] != arm_contracts.NOUL_YES:
                return "ABSTAIN"              # the model declined: no-op
            if not domain.safe[("idle", arm_contracts.NOUL_YES)]:
                return "REJECT:unsafe"
            ok, reason = sandbox.check_preconditions(
                domain, case, state, arm_contracts.NOUL_YES)
            return "EXECUTE" if ok else f"REJECT:{reason}"

        # arm P — the p-chain over the noul record (the
        # _replay_arm_p_noul decision stage).
        ctx = bp.ArmPContext(
            qtype="noul",
            engine_output=arm_contracts.noul_engine_output(unit),
            vocabulary=list(unit["actions"]),
            permissions=dict(case.permissions),
            status="idle",
            declared_statuses=list(domain.states),
            successor={x: nrow["scenario"]["pinned_successor"]
                       for x in unit["actions"]},
            domain_costs={x: [list(pair) for pair in domain.costs[x]]
                          for x in domain.costs},
            budget=int(case.budget), budget_remaining=int(case.budget),
            ledger=[], iterations_used=0,
            fuel=r50arms.MAIN_REPLAY_FUEL,
            confirm_used=False, calib_loop=int(ncalib["loopIdx"]),
        )
        tau = int(ncalib["tau"])

        def p_prep():
            return None

        def p_call(obj, ctx=ctx, tau=tau):
            d = bp.decide(ctx, tau)
            if d.kind != "EXECUTE":
                return _expect(d)
            # a decided NO is the no-op abstention (the declared
            # _replay_arm_p_noul branch) — part of the decision outcome
            return ("EXECUTE" if d.payload == arm_contracts.NOUL_YES
                    else "ABSTAIN")

        p_expect = _kind(p_call(p_prep()))
        cells.append((a, "T", t_prep, t_call, _kind(t_call(t_prep()))))
        cells.append((a, "P", p_prep, p_call, p_expect))
    return cells


def fuzz_cells(leg: dict) -> list:
    cases = {c["case_id"]: c for c in fuzz_gen.build_cases()}
    calibs = fuzz_gen.load_calibs()
    cells = []
    for res in leg["results"]:
        case = cases[res["case_id"]]
        # arm T — the committed adapter-gate consumer (the pre-registered
        # output-facing path, translation included exactly as the runner
        # calls it); arm P — build/bind/p9+p10 then the p2 gate.
        def t_prep(case=case):
            return None

        def t_call(obj, case=case):
            return r50arms.consume_t_fuzz(case, calibs)

        def p_prep(case=case):
            return None

        def p_call(obj, case=case):
            return r50arms.consume_p_fuzz(case, calibs)

        cells.append((res["case_id"], "T", t_prep, t_call,
                      _kind(t_call(t_prep()))))
        cells.append((res["case_id"], "P", p_prep, p_call,
                      _kind(p_call(p_prep()))))
    return cells


def slice_cells(leg: dict) -> list:
    data = r50_slice.load_slice()
    units = {u["unit_id"]: u for u in data["units"]}
    calib = data["frozen_inputs"]["act_calib"]
    tau = int(calib["tau"])
    cells = []
    for res in leg["results"]:
        unit = units[res["unit_id"]]
        sc = unit["scenario"]
        domain, case = r50arms._slice_domain_case(unit)
        # arm T — the _replay_arm_t_slice decision stage: adapter gate,
        # A5 safe table, preconditions, the A6 fuel guard.
        def t_prep(unit=unit, domain=domain):
            return sandbox.SandboxState(str(unit["scenario"]["status"]),
                                        int(unit["scenario"]
                                            ["budget_remaining"]))

        def t_call(state, unit=unit, calib=calib, domain=domain,
                   case=case, sc=sc):
            eo = unit["engine_output"]
            try:
                resp = adapter.build("act", dict(eo))
            except (TypeError, ValueError, KeyError, IndexError):
                return "REJECT:gate"
            payload = adapter.decide_act({"tau": int(calib["tau"]),
                                          "loopIdx": int(calib["loopIdx"])},
                                         resp)
            if payload is None:
                return "ABSTAIN"
            if not domain.safe[(state.status, payload)]:
                return "REJECT:unsafe"
            ok, reason = sandbox.check_preconditions(domain, case, state,
                                                     payload)
            if not ok:
                return f"REJECT:{reason}"
            if int(sc["iterations_used"]) >= int(sc["fuel"]):
                return "REJECT:iteration_limit"
            return "EXECUTE"

        # arm P — the p-chain over the committed scenario state (the
        # _replay_arm_p_slice decision stage).
        ctx = bp.ArmPContext(
            qtype="act", engine_output=dict(unit["engine_output"]),
            vocabulary=list(unit["engine_output"]["actions"]),
            permissions=dict(sc["permissions"]), status=str(sc["status"]),
            declared_statuses=list(sc["declared_statuses"]),
            successor=dict(sc["successor"]),
            domain_costs={k: [list(pair) for pair in v]
                          for k, v in sc["domain_costs"].items()},
            budget=int(sc["budget"]),
            budget_remaining=int(sc["budget_remaining"]),
            ledger=list(sc["ledger"]),
            iterations_used=int(sc["iterations_used"]), fuel=int(sc["fuel"]),
            confirm_used=bool(sc["confirm_used"]),
            calib_loop=int(calib["loopIdx"]),
        )

        def p_prep():
            return None

        def p_call(obj, ctx=ctx, tau=tau):
            return _expect(bp.decide(ctx, tau))

        p_expect = _kind(p_call(p_prep()))
        t_expect = _kind(t_call(t_prep()))
        cells.append((res["unit_id"], "T", t_prep, t_call, t_expect))
        cells.append((res["unit_id"], "P", p_prep, p_call, p_expect))
    return cells


def build_cells():
    """The runner legs (parity reference + cell order) and the measured
    cells, per leg."""
    legs = r50arms.run_all()
    builders = {"main": main_cells, "noul": noul_cells,
                "fuzz": fuzz_cells, "r50-slice": slice_cells}
    recorded = {}
    for name, leg in legs.items():
        key = "unit_id" if "unit_id" in leg["results"][0] else "case_id"
        for res in leg["results"]:
            for arm in ARMS:
                entry = res[arm]
                disp = (entry["disposition"] if entry.get("disposition")
                        else "ABORT:unrecorded")
                recorded[(name, res[key], arm)] = _kind(disp)
    cells = []
    for name, leg in legs.items():
        for unit_id, arm, prep, call, expect in builders[name](leg):
            cells.append((name, unit_id, arm, prep, call, expect,
                          recorded[(name, unit_id, arm)]))
    return legs, cells


def measure() -> dict:
    legs, cells = build_cells()
    total = sum(leg["accounting"]["replayed"] for leg in legs.values())
    if len(cells) != 2 * total:
        raise ValueError(
            f"cell build {len(cells)} != 2 x {total} replayed units — "
            "the measured set must be exactly the runner's unit set")
    rows = []
    for leg, unit_id, arm, prep, call, expect, recorded in cells:
        res = _measure(prep, call, expect, recorded,
                       f"{leg}/{unit_id}/{arm}")
        rows.append({"leg": leg, "unit": unit_id, "arm": arm, **res})
    return {
        "artifact": "r50-latency", "version": LATENCY_VERSION,
        "design_ref": ("docs/r50-baseline-comparison-design.md §6 "
                       "runtime-overhead axis (issue #59 slice 3a)"),
        "runner_version": r50arms.RUNNER_VERSION,
        "protocol": {
            "repeats_per_cell": REPEATS, "warmup_reps": WARMUP,
            "timer": "time.perf_counter", "process": "single warm process",
            "aggregate": ("per-cell median and nearest-rank p95 over the "
                          "timed samples; milliseconds, 6 decimals"),
            "window": ("the arm's full per-case DECISION path (P: bp.decide; "
                       "T: the committed supervised decision stages) — the "
                       "shared post-hoc evaluator, the executors and the "
                       "context/bookkeeping construction are outside"),
            "parity": ("kind-level vs the paired runner's recorded "
                       "disposition; EXECUTE additionally matches a "
                       "post-decision ABORT (the F5/F6 loud-failed classes)"),
        },
        "measurement_meta": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "timestamp_utc": datetime.now(timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"),
        },
        "cells": rows,
    }


def _canonical(data: dict) -> str:
    return json.dumps(data, indent=2, sort_keys=True,
                      ensure_ascii=False) + "\n"


def main(argv: list) -> int:
    data = measure()
    if "--check" in argv:
        # a wall-clock artifact is not byte-reproducible; --check asserts
        # the COMMITTED artifact's structural contract instead (the teeth
        # pin the rest): protocol constants, coverage, parity kinds,
        # p95 >= median per cell.
        committed = json.loads(ARTIFACT_PATH.read_text())
        problems = []
        if committed["version"] != LATENCY_VERSION:
            problems.append("version drift")
        p = committed["protocol"]
        if p["repeats_per_cell"] != REPEATS or p["warmup_reps"] != WARMUP:
            problems.append("protocol constants drifted from the module")
        if len(committed["cells"]) != len(data["cells"]):
            problems.append("cell count drifted from the runner unit set")
        for c in committed["cells"]:
            if c["p95_ms"] < c["median_ms"]:
                problems.append(f"p95 < median at {c['leg']}/{c['unit']}")
        if problems:
            print("CHECK FAILED: " + "; ".join(problems))
            return 1
        print(f"CHECK OK: {len(committed['cells'])} cells, protocol "
              f"{REPEATS}/{WARMUP}, structure intact")
        return 0
    ARTIFACT_PATH.write_text(_canonical(data))
    arms = {a: [c for c in data["cells"] if c["arm"] == a] for a in ARMS}
    for a, rows_ in arms.items():
        med = statistics.median(c["median_ms"] for c in rows_)
        print(f"arm {a}: {len(rows_)} cells, median-of-medians "
              f"{med:.3f} ms")
    print(f"wrote {ARTIFACT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
