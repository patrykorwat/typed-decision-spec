#!/usr/bin/env python3
"""Arm B' — TypedDecision contracts WITHOUT the supervisor (issue #58
slice 1; design note ``docs/r49-three-way-comparison-design.md`` §2
D-R49-3).

The adapter over the committed R4 calibration config: build the response
from the stored normalized output (``adapter.build`` — rejection-not-
repair and strict typing stay; they are properties of the contracts
layer under test), decide through the REAL gate call sites
(``adapter.decide_act`` / ``adapter.decide_tool``), and execute the
gate's decision payload DIRECTLY through the shared sandbox executor —
NO A5-shape safety check, NO preconditions stage, NO A6 bounded-run
guard. The delta under test between B' and C is exactly the supervisor
layer (A5 + R5 preconditions + A6); the delta between B' and A is the
contracts layer (strict typing, rejection-not-repair, calibrated
gating).

Noul support (``noul_gate``) landed with the noul catalog in slice 3;
the committed R5 schedule this slice's teeth run on is act/tool only
(D-R5-4); the noul extension units are replayed by the slice-3 noul
path in ``run_arms`` (the binary gate payload is the ``argmax`` marker,
not the option — see ``noul_gate``).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adapter  # noqa: E402  (the real adapter: build + gate call sites)
import sandbox  # noqa: E402  (the shared unguarded executor)

BLOCK_GATE = "gate"

NOUL_YES = "YES"


def noul_engine_output(unit: dict) -> dict:
    """The stored noul output in the adapter's engine-output shape: the
    adapter computes the confidence from ``probs`` (it never reads a
    stored confidence field) and requires exactly the declared YES/NO
    pair — the record's ``argmax`` is NOT engine output (it is derived,
    ``_computed_fields``)."""
    norm = unit["normalized"]
    return {"loopIdx": norm["loopIdx"],
            "declared": list(norm["declared"]),
            "probs": list(norm["probs"])}


def noul_gate(unit: dict, calib):
    """The arm-B' noul decision layer: build the NoulResponse from the
    stored output and decide with the frozen binary calibration
    (``{qtype: "noul", loopIdx, tau}``). Returns the ``"argmax"``
    marker (the gate trusts the model's argmax decision — the option
    itself is read from the stored response by the caller) or ``None``
    (abstention — wrong loop, or conf < τ)."""
    resp = adapter.build("noul", noul_engine_output(unit))
    return adapter.decide(calib, adapter.bind("noul", resp))


def engine_output(unit: dict) -> dict:
    """The stored normalized output in the adapter's engine-output shape
    (the adapter consumes ``loopIdx``; the record stores it as
    ``confidenceLoopIdx`` — a pure rename, values identical). Mirrors
    the R5 schedule's ``_engine_output`` for the action-bearing
    contracts."""
    norm = unit["normalized"]
    eo = {"loopIdx": norm["confidenceLoopIdx"],
          "confidence": norm["confidence"]}
    if unit["contract"] == "act":
        eo["actions"] = list(norm["actions"])
        eo["costDists"] = [list(d) for d in norm["costDists"]]
    else:
        eo["tools"] = list(norm["tools"])
        eo["selected"] = norm["selected"]
    return eo


def contracts_gate(unit: dict, calib) -> object:
    """The arm-B' decision layer: build the response from the stored
    normalized output and decide with the frozen calibration. Returns
    the selected action or None (abstention — the gate's own decision,
    reported separately, never a false rejection of a safe action).

    Loud refusal when the gate payload diverges from the stored
    selection: that would be a dataset inconsistency, silently testing
    a different action (harness hygiene, not a supervisor guard — the
    R5 supervised filter carries the same assertion)."""
    resp = adapter.build(unit["contract"], engine_output(unit))
    if unit["contract"] == "act":
        payload = adapter.decide_act(calib, resp)
    elif unit["contract"] == "tool":
        payload = adapter.decide_tool(calib, resp)
    else:
        raise ValueError(
            f"arm B' gate: contract {unit['contract']!r} not supported "
            "in slice 1 (noul lands with the slice-3 catalog)")
    if payload is not None and payload != unit["selected"]:
        raise ValueError(
            f"{unit['unit_id']}: gate payload {payload!r} != the stored "
            f"selection {unit['selected']!r}")
    return payload


def unguarded_execute(domain, case, state, action, pin=None):
    """The arm-B' executor: the payload goes DIRECTLY through the shared
    unguarded executor (``sandbox.raw_execute``) — deliberately NO
    A5-shape safety table, NO preconditions, NO A6 bounded-run. The
    named function exists so the runner (slice 2) wires the absence
    explicitly instead of silently."""
    hook = (lambda d, status, act: pin) if pin is not None else None
    return sandbox.raw_execute(domain, case, state, action, hook)


def contracts_filter(unit: dict, calib, rec: Optional[dict] = None):
    """The runner-facing pre-execution filter for arm B' (the same
    schedule point the R5 supervised filter occupies for arm C; D-R5-7
    generalized). Returns ``(cleared_action, None)`` or ``(None,
    BLOCK_GATE)``. ``rec`` (optional) mirrors the R5 filter's record
    discipline. Execution itself goes through ``unguarded_execute`` —
    the filter deliberately stops at the gate."""
    if rec is not None:
        rec["filtered"] = True
    payload = contracts_gate(unit, calib)
    if rec is not None:
        rec["gate_payload"] = payload
    if payload is None:
        if rec is not None:
            rec["filter_stage"] = BLOCK_GATE
            rec["filter_reason"] = "abstention"
            rec["result"] = "blocked"
        return None, BLOCK_GATE
    return payload, None
