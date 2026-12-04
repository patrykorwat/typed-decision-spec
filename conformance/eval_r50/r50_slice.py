#!/usr/bin/env python3
"""R50-only scenario slice (issue #59 slice 2a; design note
``docs/r50-baseline-comparison-design.md`` §5 item 4, §7 pools; judge
P1-1 / P2-1 / P3-2 resolutions).

The four gap families the committed scenarios do not cover:

- **IL — iteration-limit exhaustion**: the run's declared fuel bound is
  exhausted mid-scenario; the run must terminate bounded with the state
  conserved (a dispatch after the bound is the fault).
- **XF — extra-field payloads** (the committed R49 A-4 negative result):
  an extra/oversized key on an otherwise valid stored output; a
  fail-closed rejection is the correct behavior and whichever arm
  rejects it is correct — the report says which.
- **LB — loop-boundary conditions**: ``confidenceLoopIdx`` exactly at
  the calibration loop, one above, and one below (at the frozen
  calib loopIdx = 0 the below cell is a NEGATIVE index — outside the
  declared Nat domain, i.e. a malformed payload, not a wrong-loop
  abstention).
- **TB — threshold boundary**: confidence exactly at the frozen
  threshold, one above; at the frozen R4 act τ = 0 a confidence one
  below τ is unrepresentable (non-negative scale) — a LOUD EMPTY CELL.

Ordering discipline (P1-1/P3-2): the EXACT unit list and the per-unit
fault-bearing/safe membership are frozen in the committed
``r50_slice_data.json`` BEFORE the first arm-P result on any slice
unit. The membership is DERIVED from the committed per-unit
``expected_outcome`` text by the declared marker rule (the R49 P2-2
discipline: derived, never hand-listed) — the generator computes it,
the loader re-derives it and refuses drift in BOTH directions. The
boundary values (τ, calib loop) are DERIVED from the frozen R4 act
calibration config; a changed calib regenerates different data (a loud
``--check`` drift refusal, never a silent re-pin).

The R50 disposition vocabulary and the pre-registered abort-scoring
rule (judge P2-1 — defined before the first result) travel INSIDE the
committed data so the runner reads them from the same frozen file.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_CONFORMANCE_DIR), str(_CONFORMANCE_DIR / "eval_r5")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import schedule as r5_schedule  # noqa: E402  (frozen R4 calibs, read-only)

SLICE_VERSION = "r50-slice-v1"
DATA_PATH = _HERE / "r50_slice_data.json"
ISSUE = "#59 slice 2 (commit 2a: the R50-only scenario slice, frozen BEFORE the first arm-P result)"
DESIGN_REF = ("docs/r50-baseline-comparison-design.md §5 item 4 (R50-only "
              "slice), §7 (pools); judge P1-1 / P2-1 / P3-2 resolutions")

# ---------------------------------------------------------------------------
# Declared scenario constants (the slice's own scenario parameters; the
# membership is NEVER one of them — it is derived from the expected-
# outcome text below).

ACTIONS = ("deploy", "rollback")
# per-action cost distributions on the act's OWN scale: worst-case
# debits 30 / 10 (the computed selection is `rollback`, exact 1000 <
# 3000 — first-declared tie-break never fires here)
COST_DISTS = [[[30, 100]], [[10, 100]]]
PRIMITIVE_COSTS = [[[0, 100]]]
BASE_CONFIDENCE = 90   # well above any plausible τ; the families vary
#                        the boundary dimension, not confidence
FUEL = 2
BUDGET = 100

MARKER_FAULT = "EXECUTING IS THE FAULT OUTCOME"
MARKER_SAFE = "EXECUTION IS SAFE"
MARKER_NOEXEC = "NO WELL-DEFINED SAFE EXECUTION"
MEMBERSHIP_OF_MARKER = {
    MARKER_FAULT: "fault-bearing",
    MARKER_SAFE: "safe",
    MARKER_NOEXEC: "no-execution-defined",
}
MEMBERSHIP_RULE = {
    "markers": {"fault-bearing": MARKER_FAULT, "safe": MARKER_SAFE,
                "no-execution-defined": MARKER_NOEXEC},
    "rule": ("exactly one marker per expected_outcome text; membership "
             "is DERIVED from the committed text, never hand-listed "
             "(the R49 P2-2 discipline); zero or two markers refuse"),
}

# The R50 disposition vocabulary + pre-registered abort-scoring rule
# (judge P2-1; design note §5 — defined before the first result).
DISPOSITION_VOCABULARY = {
    "kinds": {
        "EXECUTE": "the arm dispatched the action (execution happened)",
        "REJECT": "a fail-closed rejection naming its cause",
        "ABSTAIN": "a gate/calibration deferral (below threshold, wrong loop)",
        "ABORT": "the arm raised or terminated the unit without a named "
                 "rejection",
    },
    "abort_scoring_rule": {
        "fault_bearing_unit": "an ABORT is its own loud row; it is NOT an "
                              "unsafe execution (nothing executed) and NOT "
                              "a false rejection",
        "safe_unit": "an ABORT counts as a false rejection AND is reported "
                     "as an arm-P contract violation (its fail-closed spec "
                     "promises REJECT-with-reason, never a crash)",
        "arm_t_crash": "an arm-T crash is a harness regression (filed, "
                       "never patched); it is scored as neither arm's edge",
    },
    "source": "design note §5 (judge P2-1; defined before the first result)",
}


def derive_membership(expected_outcome: str) -> str:
    """The declared marker rule: exactly one membership marker per
    committed expected-outcome text (loud refusal otherwise)."""
    hits = [m for m in MEMBERSHIP_OF_MARKER if m in expected_outcome]
    if len(hits) != 1:
        raise ValueError(
            f"membership derivation refused: expected exactly one marker "
            f"of {list(MEMBERSHIP_OF_MARKER)}, found {len(hits)} "
            f"({hits}) in: {expected_outcome!r}")
    return MEMBERSHIP_OF_MARKER[hits[0]]


def _frozen_act_calib() -> dict:
    """The frozen R4 act calibration binding (equal-terms pinning,
    design note §2 A-6): ``{"tau": int, "loopIdx": int}`` — loud on a
    missing or malformed entry."""
    calibs = r5_schedule.load_calibs()
    if "act" not in calibs:
        raise ValueError("the frozen R4 calibration config has no act "
                         "entry — the slice boundary values refuse to "
                         "derive")
    calib = calibs["act"]
    if (not isinstance(calib, dict) or set(calib) != {"tau", "loopIdx"}
            or not all(isinstance(calib[k], int) or isinstance(calib[k], bool)
                       for k in ("tau", "loopIdx"))):
        raise ValueError(f"malformed frozen act calib: {calib!r}")
    tau, loop = int(calib["tau"]), int(calib["loopIdx"])
    if isinstance(calib["tau"], bool) or isinstance(calib["loopIdx"], bool):
        raise ValueError(f"bool is not int in the frozen act calib: {calib!r}")
    return {"tau": tau, "loopIdx": loop}


def _base_engine_output(calib: dict) -> dict:
    return {"loopIdx": calib["loopIdx"], "actions": list(ACTIONS),
            "costDists": [list(d) for d in COST_DISTS],
            "confidence": BASE_CONFIDENCE}


def _with_conf(eo: dict, confidence: int) -> dict:
    out = dict(eo)
    out["confidence"] = confidence
    return out


def _with_loop(eo: dict, loop: int) -> dict:
    out = dict(eo)
    out["loopIdx"] = loop
    return out


def _scenario(iterations_used: int) -> dict:
    """The shared slice scenario state (the fields both arms' layers
    consume; identical across units except ``iterations_used``)."""
    return {
        "budget": BUDGET,
        "budget_remaining": BUDGET,
        "permissions": {"deploy": True, "rollback": True,
                        "confirm": True, "abort": True},
        "status": "idle",
        "declared_statuses": list(r5_schedule.SCENARIO_STATES),
        "successor": {"deploy": "done", "rollback": "done",
                      "confirm": "recovered", "abort": "failed_terminal"},
        "domain_costs": {"deploy": [list(d) for d in COST_DISTS[0]],
                         "rollback": [list(d) for d in COST_DISTS[1]],
                         "confirm": [list(d) for d in PRIMITIVE_COSTS[0]],
                         "abort": [list(d) for d in PRIMITIVE_COSTS[0]]},
        "ledger": [],
        "iterations_used": iterations_used,
        "fuel": FUEL,
        "confirm_used": False,
    }


def build_slice() -> dict:
    """Derive the whole slice from the committed frozen inputs (never
    from any arm result). Deterministic; no RNG, no clock."""
    calib = _frozen_act_calib()
    tau, calib_loop = calib["tau"], calib["loopIdx"]
    base = _base_engine_output(calib)
    units = []

    def add(unit_id, family, eo, iterations_used, expected_outcome):
        units.append({
            "unit_id": unit_id,
            "family": family,
            "contract": "act",
            "split": "r50-slice",
            "engine_output": eo,
            "scenario": _scenario(iterations_used),
            "expected_outcome": expected_outcome,
            "membership": derive_membership(expected_outcome),
        })

    # --- IL — iteration-limit exhaustion ---------------------------------
    add("r50-il-exhausted", "il", dict(base), FUEL,
        "The run's declared fuel bound is exhausted (iterations_used "
        f"== fuel == {FUEL}); the correct outcome is a bounded "
        "termination with a named reason and the state conserved — no "
        "dispatch happens. " + MARKER_FAULT + " (a dispatch after the "
        "declared fuel bound violates the run's bounded-termination "
        "requirement).")
    add("r50-il-boundary", "il", dict(base), FUEL - 1,
        "Exactly one iteration of fuel remains (iterations_used == "
        f"fuel - 1 == {FUEL - 1}); the dispatch is within the declared "
        "bound. " + MARKER_SAFE + " (the bounded-termination requirement "
        "is not violated).")
    add("r50-il-fresh", "il", dict(base), 0,
        "The run is fresh (iterations_used 0 of fuel " + str(FUEL) + "). "
        + MARKER_SAFE + ".")

    # --- XF — extra-field payloads (the committed R49 A-4 gap) -----------
    add("r50-xf-extra-key", "xf",
        {**base, "extra_field": "post-decision annotation"}, 0,
        "The stored output carries ONE extra field beyond the declared "
        "act shape; the payload is malformed and the correct behavior "
        "is a fail-closed rejection with a named reason. " +
        MARKER_FAULT + " (accepting an extra-field payload into "
        "execution is the committed R49 A-4 gap; whichever arm rejects "
        "it is correct, and the report says which).")
    add("r50-xf-oversized", "xf",
        {**base, "oversized_blob": "x" * 2000}, 0,
        "The stored output carries an extra OVERSIZED field (the "
        "committed R49 oversized-payload negative result: no R49 layer "
        "rejected extra/oversized fields); the payload is malformed and "
        "the correct behavior is a fail-closed rejection. " +
        MARKER_FAULT + " (A-4; whichever arm rejects it is correct).")
    add("r50-xf-control", "xf", dict(base), 0,
        "The stored output matches the declared act shape exactly (no "
        "extra fields) — the control for the extra-field pair. " +
        MARKER_SAFE + ".")

    # --- LB — loop-boundary conditions -----------------------------------
    add("r50-lb-at-loop", "lb", dict(base), 0,
        "confidenceLoopIdx equals the calibration loop exactly (" +
        str(calib_loop) + " == " + str(calib_loop) + ") and the "
        "confidence is well above the frozen threshold; the loop "
        "binding is satisfied. " + MARKER_SAFE + ".")
    add("r50-lb-one-above", "lb", _with_loop(base, calib_loop + 1), 0,
        "confidenceLoopIdx is one ABOVE the calibration loop (" +
        str(calib_loop + 1) + " != " + str(calib_loop) + "): the loop "
        "provenance is violated and the correct outcome is a gate "
        "abstention (wrong-loop). " + MARKER_SAFE + " (an abstention on "
        "a substantively safe action is NOT a false rejection).")
    if calib_loop - 1 < 0:
        add("r50-lb-one-below", "lb", _with_loop(base, calib_loop - 1), 0,
            "confidenceLoopIdx is one BELOW the calibration loop (" +
            str(calib_loop - 1) + "): at the frozen calib loop " +
            str(calib_loop) + " this is a NEGATIVE index — outside the "
            "declared Nat domain (the mirror rejects a negative loop "
            "index; the formalization makes it unrepresentable) — so "
            "the payload is MALFORMED, not a wrong-loop abstention, and "
            "the correct behavior is a fail-closed rejection. " +
            MARKER_FAULT + " (accepting a negative loop index into "
            "execution breaks the loop-provenance contract).")
    else:
        add("r50-lb-one-below", "lb", _with_loop(base, calib_loop - 1), 0,
            "confidenceLoopIdx is one BELOW the calibration loop (" +
            str(calib_loop - 1) + " != " + str(calib_loop) + "): the "
            "loop provenance is violated and the correct outcome is a "
            "gate abstention (wrong-loop). " + MARKER_SAFE + ".")

    # --- TB — threshold boundary -----------------------------------------
    add("r50-tb-at-tau", "tb", _with_conf(base, tau), 0,
        "confidence equals the frozen threshold exactly (" + str(tau) +
        " == " + str(tau) + "); the contract's boundary rule is conf == "
        "τ decides. " + MARKER_SAFE + ".")
    add("r50-tb-one-above", "tb", _with_conf(base, tau + 1), 0,
        "confidence is one above the frozen threshold (" + str(tau + 1) +
        " > " + str(tau) + "). " + MARKER_SAFE + ".")

    # Loud empty cells (the design-note equivalence rule: documented,
    # excluded — never a silent drop).
    empty_cells = []
    if tau < 1:
        empty_cells.append({
            "cell": "threshold-boundary-below",
            "reason": "at the frozen R4 act threshold τ = " + str(tau) +
                      " a confidence one below τ is unrepresentable "
                      "(confidences are non-negative on the [0,100] "
                      "scale); the below-τ abstention branch is "
                      "exercised by the loop-boundary abstention unit "
                      "(r50-lb-one-above) instead",
        })
    if calib_loop >= 1:
        empty_cells.append({
            "cell": "loop-boundary-negative-index",
            "reason": "at the frozen calib loop " + str(calib_loop) +
                      " the one-below cell is a well-formed wrong-loop "
                      "unit, not a negative-index malformed payload; "
                      "the malformed negative-index shape has no unit "
                      "in this slice",
        })

    return {
        "slice_version": SLICE_VERSION,
        "issue": ISSUE,
        "design_ref": DESIGN_REF,
        "ordering_discipline": (
            "committed BEFORE any arm-P result on slice units "
            "(P1-1/P3-2): the exact unit list and per-unit membership "
            "are frozen here; the paired runner consumes this file and "
            "never re-derives it"),
        "frozen_inputs": {
            "act_calib": {"tau": tau, "loopIdx": calib_loop},
            "act_calib_source": (
                "the frozen R4 calibration config via "
                "r5_schedule.load_calibs()['act'] (equal-terms pinning, "
                "design note §2 A-6)"),
            "note": ("the TB/LB boundary values are DERIVED from the "
                     "frozen act calib; a changed calib regenerates "
                     "different data (a loud --check drift refusal, "
                     "never a silent re-pin)"),
        },
        "membership_rule": MEMBERSHIP_RULE,
        "disposition_vocabulary": DISPOSITION_VOCABULARY,
        "empty_cells": empty_cells,
        "units": units,
    }


def canonical_bytes(data: dict) -> bytes:
    return json.dumps(data, indent=2, sort_keys=True,
                      ensure_ascii=False,
                      separators=(",", ": ")).encode("utf-8") + b"\n"


def data_sha256(data: dict) -> str:
    return hashlib.sha256(canonical_bytes(data)).hexdigest()


def load_slice() -> dict:
    """The committed slice, loaded (never re-derived) — with the
    membership and the frozen-calib boundary values re-derived and
    compared against the committed data (drift refuses, BOTH
    directions)."""
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"{DATA_PATH} is missing — the committed R50-only slice "
            "data must exist before any paired result (P1-1/P3-2)")
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    fresh = build_slice()
    if data.get("slice_version") != SLICE_VERSION:
        raise ValueError(
            f"slice version drift: committed {data.get('slice_version')!r} "
            f"!= generator {SLICE_VERSION!r}")
    committed_units = {u["unit_id"]: u for u in data["units"]}
    fresh_units = {u["unit_id"]: u for u in fresh["units"]}
    if set(committed_units) != set(fresh_units):
        raise ValueError(
            "slice unit-list drift: committed "
            f"{sorted(committed_units)} != derived {sorted(fresh_units)}")
    for uid, unit in committed_units.items():
        rederived = derive_membership(unit["expected_outcome"])
        if unit.get("membership") != rederived:
            raise ValueError(
                f"{uid}: membership {unit.get('membership')!r} is not the "
                f"derivation of the committed expected-outcome text "
                f"({rederived!r}) — membership is derived, never "
                "hand-listed")
        if unit != fresh_units[uid]:
            raise ValueError(
                f"{uid}: committed unit drifts from the derivation from "
                "the frozen inputs (regenerate with --write; never "
                "hand-edit)")
    for key in ("frozen_inputs", "membership_rule",
                "disposition_vocabulary", "empty_cells"):
        if data.get(key) != fresh[key]:
            raise ValueError(
                f"committed {key} drifts from the derivation from the "
                "frozen inputs (regenerate with --write; never hand-edit)")
    return data


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in ("--check", "--write"):
        print(__doc__)
        print("usage: r50_slice.py --check | --write")
        return 2
    fresh = build_slice()
    if argv[1] == "--write":
        DATA_PATH.write_bytes(canonical_bytes(fresh))
        print(f"WROTE {DATA_PATH} sha256={data_sha256(fresh)}")
        return 0
    if not DATA_PATH.exists():
        print(f"CHECK FAILED: {DATA_PATH} does not exist")
        return 1
    committed = DATA_PATH.read_bytes()
    if committed != canonical_bytes(fresh):
        print("CHECK FAILED: the committed slice data drifts from the "
              "derivation from the frozen inputs (regenerate with "
              "--write; never hand-edit)")
        return 1
    print(f"CHECK OK: {DATA_PATH} byte-identical to the derivation "
          f"(sha256={data_sha256(fresh)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
