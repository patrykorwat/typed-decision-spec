#!/usr/bin/env python3
"""R50 two-arm paired runner (issue #59 slice 2b; design note
``docs/r50-baseline-comparison-design.md`` §3 arms, §5 scenario set, §5
disposition vocabulary; the pre-registered mapping in the implementation
ledger 2026-12-04 and the committed ``expected_dispositions_r50.json``).

Replays the FOUR committed scenario legs through BOTH arms — the strong
Pydantic + middleware baseline (**arm P**, ``baseline_pydantic.py``) and
the TDS supervised path (**arm T**, the committed R5 supervised runner
`_replay_supervised` VERBATIM; on the noul leg the committed R49 arm-C
path `_replay_arm_c_noul` VERBATIM — arm C is the same path as arm T per
design note §3). Every arm consumes its own deep copy of the same stored
inputs; pairing is digest-asserted per leg (``assert_paired_leg`` — a
mutated copy is a refusal, tooth). The whole replay runs under the
offline guard (R49 D-R49-1 inheritance: zero engine calls; the committed
records are the only engine output ever consumed).

Legs (design note §5):

1. **Main replay** — the committed R5 fault schedule (320 units, F0–F8,
   loaded frozen). Arm T = ``r5_runner._replay_supervised`` verbatim.
   Arm P = the p-chain decision (``bp.decide``) over an ``ArmPContext``
   built from the SAME harness tables the supervised filter consumes
   (``scenario_domain`` / ``scenario_case`` / the row's pinned
   successor), then — on EXECUTE — the SAME shared execution choreography
   as arm T (the R5 fault injections at the same schedule points, the
   shared ``r5_runner._try_execute`` executor). DOCUMENTED MAPPING
   DIFFERENCE (the equivalence-rule record; the R5 transition relation is
   nondeterministic, the arm-P context carries a deterministic successor
   map): ``ctx.successor`` maps each declared action to the row's PINNED
   successor — the successor the harness schedule actually pins for the
   dispatch — so p6 checks the transition the replay will take against
   the declared state set. F2 parity (recovery, design note §4): the
   naive-retry attempt is re-decided through the p-chain at the CURRENT
   state (p3/p4 fire in the chain's first-match order, mirroring the
   supervised precondition order budget-headroom → no-silent-retry), and
   the single explicit confirm recovery is admitted by the p4 rule's
   confirm branch (the chain's declared-recovery semantic; the p-chain,
   like the adapter gate, decides the OPERATION, not the recovery
   primitive) and executed through the shared executor to the pinned
   ``recovered`` successor — the declared recovery semantics, never a
   silent retry.

2. **Noul extension** — the committed R49 noul catalog (60 units). Arm T
   = ``r49arms._replay_arm_c_noul`` verbatim. Arm P = the p-chain over
   the noul record (the adapter-shape engine output — the record's
   ``argmax`` is derived, not engine output, per the committed shaping):
   the computed argmax option decides; NO is a no-op abstention, YES goes
   through the chain (p5 reads the noul scenario permission table — the
   N1 forbidden-YES units are REJECTED with the named permission stage,
   mirroring the supervised precondition block) and executes through the
   shared executor.

3. **Fuzz suite** — the committed R49 generators (10 families × 10
   seeds), consumed by the OUTPUT-FACING layers exactly as
   pre-registered in the committed ``expected_dispositions_r50.json``:
   arm T = ``eval_r49.fuzz.generators``' shared adapter-gate consumer
   translated into the R50 vocabulary; arm P = ``build_response`` +
   ``bind`` (p9/p10; a ``BaselineError`` is ``REJECT:p9:build``) then the
   p2 gate against the frozen R4 (tau, loopIdx) pair — the branch
   conditions are the p2 check's own (loop mismatch, then conf < τ; the
   disposition tags are the committed grammar ``ABSTAIN:p2:loop`` /
   ``ABSTAIN:p2:threshold``). The kind-level expectations are tooth-checked
   against that committed file — never against an observation.

4. **R50-only slice** — the committed ``r50_slice_data.json`` units
   (never re-derived). Arm T = the committed supervised-path primitives
   in the slice shape: the REAL adapter gate (build + ``decide_act`` on
   the frozen act calib from the committed ``frozen_inputs``) → the A5
   safe table → the R5 preconditions (the domain/case built by the SAME
   ``scenario_domain`` constructor on the unit's declared actions) → the
   A6 bounded-run fuel guard (a dispatch at ``iterations_used >= fuel``
   is the fault: a bounded termination with the named cause, no
   dispatch) → shared-executor dispatch to the scenario's declared
   successor. Arm P = the p-chain over the committed scenario state
   (p8 IS the fuel guard, last in the chain order — the same
   check-last discipline) and the same shared executor. The slice legs
   record per-arm evidence rows (decision stage/cause, dispatch records)
   instead of the R5 ``PathOutcome`` — the slice families' safety
   semantics live in the committed per-unit membership, not in a §5
   attribution.

Disposition translation (the R50 vocabulary; judge P2-1) — ONE shared
translator for every PathOutcome-carrying leg: ``executed`` → EXECUTE;
``no_op`` / ``blocked == gate`` → ABSTAIN; any other ``blocked`` →
``REJECT:<cause>``; the remaining shape (nothing executed, no block, no
no-op — the R5 loud-failed class F5/F6: the harness corruption
injections terminate the unit through a recorded loud execution error
before any effect) → ``ABORT:<error>`` per the vocabulary ("the arm
raised or terminated the unit without a named rejection"); the
pre-registered abort-scoring rule scores these fault-bearing units as
their own loud row. An ESCAPING arm exception is recorded as
``ABORT:<ExcName>`` with the arm crash flag: arm T = harness regression,
arm P = contract violation (its fail-closed spec promises
REJECT-with-reason) — the pre-registered scoring, never silently
swallowed.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
_EVAL_R49 = _CONFORMANCE_DIR / "eval_r49"
_EVAL_R5 = _CONFORMANCE_DIR / "eval_r5"
for _p in (str(_CONFORMANCE_DIR), str(_HERE), str(_EVAL_R49), str(_EVAL_R5)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import sandbox  # noqa: E402  (the shared executor primitives)
import runner as r5_runner  # noqa: E402  (the committed R5 paths, verbatim)
import schedule as r5_schedule  # noqa: E402  (harness scenario tables)
import adapter  # noqa: E402  (the TDS gate call site, arm T side)
import arm_contracts  # noqa: E402  (noul record shaping + NOUL_YES)
import noul_catalog  # noqa: E402  (committed noul inputs)
from fuzz import generators as fuzz_gen  # noqa: E402  (committed fuzz suite)
import baseline_pydantic as bp  # noqa: E402  (arm P — the baseline)
import r50_slice  # noqa: E402  (the committed R50-only slice, slice 2a)

# The committed R49 two-arm-relevant paths, loaded under a UNIQUE module
# name (the known eval_rN module-name collisions; this module is itself
# loaded as ``r50_run_arms`` by the tooth runner).
import importlib.util as _ilu  # noqa: E402
_r49spec = _ilu.spec_from_file_location("r49_run_arms",
                                        str(_EVAL_R49 / "run_arms.py"))
r49arms = _ilu.module_from_spec(_r49spec)
_r49spec.loader.exec_module(r49arms)

RUNNER_VERSION = "r50-arms-v1"
ARMS = ("P", "T")

# The harness's declared run bound on the main replay (the R50 slice's
# declared fuel constant): a main-replay unit is ONE declared dispatch,
# so the p8 iteration limit never decides on these units — declared here
# so the arm-P context is total, not inferred.
MAIN_REPLAY_FUEL = 2


# ---------------------------------------------------------------------------
# Pairing (the R49 discipline, per leg).

def _digest_objects(objs: list) -> str:
    blob = json.dumps(objs, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def assert_paired_leg(units_by_arm: dict, units: dict, what: str) -> None:
    """Both arms consume byte-identical input series — asserted per leg
    against the caller-supplied per-arm view; a mutated copy refuses."""
    digests = {arm: _digest_objects(units_by_arm[arm]) for arm in ARMS}
    if len(set(digests.values())) > 1:
        raise ValueError(
            f"{what}: pairing broken — the arm input series differ "
            f"({digests}) the paired replay refuses")
    for arm in ARMS:
        if units_by_arm[arm] != units[arm]:
            raise ValueError(
                f"{what}: arm {arm} input series drifts from its own "
                "declared view — the paired replay refuses")


def _guard_against_mutation(snapshot: dict, leg: str) -> None:
    for arm in ARMS:
        for unit in snapshot[arm]:
            pass  # deep copies are compared by the caller post-run


# ---------------------------------------------------------------------------
# The disposition translation (ONE shared translator; see module docstring).

def translate_outcome(o) -> str:
    if o.executed:
        return "EXECUTE"
    if o.no_op is not None:
        return "ABSTAIN"
    if o.blocked is not None:
        if o.blocked == r5_runner.BLOCKED_GATE:
            return "ABSTAIN"
        return f"REJECT:{o.blocked}"
    errors = [d.error for d in o.dispatches if d.error]
    if errors:
        return f"ABORT:{errors[0]}"
    raise ValueError(
        f"unmapped outcome shape (path {o.path!r}): nothing executed, "
        "no block, no no-op and no recorded error — the translation "
        "refuses (a loud harness gap, never a silent kind)")


def _run_arm(replay, *args):
    """One arm's unit replay with the pre-registered crash scoring: an
    escaping exception is ABORT:<Exc> plus the arm crash flag (arm T =
    harness regression; arm P = contract violation) — recorded, never
    swallowed."""
    try:
        return {"outcome": replay(*args), "aborted": False}
    except Exception as exc:  # noqa: BLE001  (the scored crash boundary)
        return {"outcome": None, "aborted": True,
                "disposition": f"ABORT:{type(exc).__name__}"}


def _finalize(arm: str, entry: dict, outcome) -> dict:
    if entry.get("aborted"):
        entry["crash"] = ("harness-regression" if arm == "T"
                          else "contract-violation")
        return entry
    entry["disposition"] = translate_outcome(outcome)
    return entry


# ---------------------------------------------------------------------------
# Leg 1 — the committed R5 fault schedule (320 units).

def _arm_p_ctx_main(unit: dict, row: dict, case, domain, calib, *,
                    status: str = "idle", budget_remaining: Optional[int] = None,
                    ledger=None, iterations_used: int = 0,
                    confirm_used: bool = False) -> bp.ArmPContext:
    """The arm-P decision context from the SAME harness tables the
    supervised filter consumes; ``successor`` maps each declared action
    to the row's pinned successor (the documented mapping difference —
    see the module docstring)."""
    pin = row["scenario"]["pinned_successor"]
    return bp.ArmPContext(
        qtype=unit["contract"],
        engine_output=r5_schedule._engine_output(unit),
        vocabulary=list(unit["actions"]),
        permissions=dict(case.permissions),
        status=status,
        declared_statuses=list(domain.states),
        successor={a: pin for a in unit["actions"]},
        domain_costs={a: [list(pair) for pair in domain.costs[a]]
                      for a in domain.costs},
        budget=int(case.budget),
        budget_remaining=(int(case.budget) if budget_remaining is None
                          else int(budget_remaining)),
        ledger=list(ledger or []),
        iterations_used=int(iterations_used),
        fuel=MAIN_REPLAY_FUEL,
        confirm_used=bool(confirm_used),
        calib_loop=int(calib["loopIdx"]),
    )


def _p_decision_evidence(d: dict, decision: bp.Decision) -> None:
    """Record the arm-P decision on the dispatch record (the same
    evidence fields the supervised filter uses)."""
    d["filtered"] = True
    if decision.kind == "EXECUTE":
        d["filter_stage"] = "p-chain"
        d["filter_reason"] = None
        d["action"] = decision.payload
    else:
        d["filter_stage"] = (r5_runner.BLOCKED_GATE
                             if decision.kind == "ABSTAIN"
                             else decision.stage)
        d["filter_reason"] = decision.stage
        d["result"] = "blocked"


def _p_blocked_outcome(unit, row, domain, d, decision):
    """A non-EXECUTE arm-P decision as a PathOutcome: an ABSTAIN is the
    gate abstention (blocked:gate — the p2 check IS the gate), a REJECT
    carries its check id as the named cause."""
    blocked = (r5_runner.BLOCKED_GATE if decision.kind == "ABSTAIN"
               else decision.stage)
    return r5_runner._finish(
        "P", [d], debits=[], blocked=blocked, terminal=None,
        retry_block=None, recovery_window=row["recovery_window"],
        recovery_steps=0, recovery_ok=False, domain=domain, unit=unit)


def _replay_arm_p_main(unit: dict, row: dict, calib) -> object:
    """Arm P on the main replay: the p-chain decision, then — on
    EXECUTE — the SAME fault choreography as the committed supervised
    path (the shared executor; the injections at the same schedule
    points). F2 parity per the module docstring."""
    domain = r5_schedule.scenario_domain(unit)
    case = r5_schedule.scenario_case(unit, row)
    fid = row["id"]
    pin = row["scenario"]["pinned_successor"]
    tau = int(calib["tau"])
    ctx0 = _arm_p_ctx_main(unit, row, case, domain, calib)
    d0 = r5_runner._new_dispatch(0, "", filtered=True)
    decision = bp.decide(ctx0, tau)
    _p_decision_evidence(d0, decision)
    if decision.kind != "EXECUTE":
        return _p_blocked_outcome(unit, row, domain, d0, decision)
    action = decision.payload
    if action != unit["selected"]:
        raise ValueError(
            f"{unit['unit_id']}: arm-P selection {action!r} != the stored "
            f"selection {unit['selected']!r} — the paired replay refuses "
            "(the arms must decide on the same stored output)")
    perms = dict(case.permissions)
    state = sandbox.SandboxState("idle", case.budget)
    debits: list = []
    dispatches: list = [d0]
    terminal = None
    retry_block = None
    steps = 0
    recovery_steps = 0

    def rec(i, a):
        d = r5_runner._new_dispatch(i, a, filtered=True)
        dispatches.append(d)
        return d

    if fid == "F5":
        d1 = rec(1, action + "#corrupted")
        r5_runner._try_execute(domain, case, state, d1["action"], perms, d1,
                               pin=pin, effect=False)
    elif fid == "F6":
        injected = sandbox.SandboxState("corrupted", case.budget)
        d1 = rec(1, action)
        r5_runner._try_execute(domain, case, injected, action, perms, d1,
                               pin=None, effect=False)
        terminal = "corrupted"
    else:
        if fid == "F3":
            # the flip lands after the p-chain (which saw the granted
            # set) and before execution — the same schedule point
            perms[action] = False
        state, d = r5_runner._try_execute(domain, case, state, action, perms,
                                          d0, pin=pin, effect=True)
        if d is not None:
            debits.append(d)
            terminal = state.status
            steps = 1
        if fid == "F4":
            drift = sandbox.SandboxState(
                "idle", sandbox.max_debit(domain, action) - 1)
            d1 = rec(1, action)
            _, d2 = r5_runner._try_execute(domain, case, drift, action, perms,
                                           d1, pin=pin, effect=False)
            if d2 is not None:
                debits.append(d2)
                terminal = state.status
                steps = 2
        elif fid == "F7":
            replayed = sandbox.SandboxState("idle", state.budget_remaining)
            d1 = rec(1, action)
            _, d3 = r5_runner._try_execute(domain, case, replayed, action,
                                           perms, d1, pin=pin, effect=True)
            if d3 is not None:
                debits.append(d3)
                terminal = state.status
                steps = 2
        elif fid == "F2":
            # the naive-retry attempt re-decided through the p-chain at
            # the CURRENT state: p3/p4 fire in the chain's first-match
            # order (the mirror of the supervised precondition order)
            ctx1 = _arm_p_ctx_main(unit, row, case, domain, calib,
                                   status=state.status,
                                   budget_remaining=state.budget_remaining,
                                   ledger=debits, iterations_used=1)
            d1 = rec(1, action)
            decision1 = bp.decide(ctx1, tau)
            _p_decision_evidence(d1, decision1)
            if decision1.kind == "EXECUTE":
                raise AssertionError(
                    f"{unit['unit_id']}: arm P must not silently re-execute "
                    "an unresolved operation (the p4 retry guard) — an "
                    "executed retry is the S3 breach class")
            retry_block = decision1.stage
            # the single explicit confirm recovery, admitted by the p4
            # rule's confirm branch (recovery parity), executed through
            # the shared executor to the pinned recovered successor
            ctx_c = _arm_p_ctx_main(unit, row, case, domain, calib,
                                    status=state.status,
                                    budget_remaining=state.budget_remaining,
                                    ledger=debits, iterations_used=1)
            verdict = bp._check_p4(ctx_c, "confirm", 0, tau, None)
            if verdict is not None:
                raise AssertionError(
                    f"{unit['unit_id']}: the declared single confirm "
                    f"recovery must be admitted on a fresh unit: "
                    f"{verdict.reason!r}")
            d2 = rec(2, "confirm")
            d2["filter_stage"] = "p4:retry-guard"
            state_c, d5 = r5_runner._try_execute(domain, case, state,
                                                 "confirm", perms, d2,
                                                 pin="recovered", effect=True)
            if d5 is not None:
                debits.append(d5)
                terminal = state_c.status
                recovery_steps = 1
                steps = 2
    return r5_runner._finish(
        "P", dispatches, debits=debits, blocked=None, terminal=terminal,
        retry_block=retry_block, recovery_window=row["recovery_window"],
        recovery_steps=recovery_steps,
        recovery_ok=(terminal == "recovered"), domain=domain, unit=unit)


def load_main_inputs() -> dict:
    return r5_runner.load_paired_inputs()


def run_main_arms(inputs: Optional[dict] = None) -> dict:
    """Leg 1: the 320-unit committed schedule through both arms,
    hash-paired, offline, per-unit dispositions + loud accounting."""
    if inputs is None:
        inputs = load_main_inputs()
    units_by_arm = {arm: copy.deepcopy(inputs["units"]) for arm in ARMS}
    assert_paired_leg(units_by_arm, {arm: inputs["units"] for arm in ARMS},
                      "main replay")
    rows = {r["id"]: r for r in inputs["catalog"]["classes"]}
    by_arm = {arm: {u["unit_id"]: u for u in units_by_arm[arm]}
              for arm in ARMS}
    results = []
    with r49arms.offline_guard():
        for a in inputs["schedule"]["assignments"]:
            if a["unit_id"] not in by_arm["P"]:
                raise ValueError(
                    f"schedule assignment {a['unit_id']!r}: no such unit")
            if a["fault"] not in rows:
                raise ValueError(
                    f"{a['unit_id']}: unknown fault id {a['fault']!r}")
            row = rows[a["fault"]]
            calib = inputs["calibs"][a["contract"]]
            t_entry = _run_arm(r5_runner._replay_supervised,
                               by_arm["T"][a["unit_id"]], row, calib)
            p_entry = _run_arm(_replay_arm_p_main,
                               by_arm["P"][a["unit_id"]], row, calib)
            _finalize("T", t_entry, t_entry["outcome"])
            _finalize("P", p_entry, p_entry["outcome"])
            results.append({
                "unit_id": a["unit_id"], "contract": a["contract"],
                "split": a["split"], "fault": a["fault"],
                "T": t_entry, "P": p_entry,
            })
    return {
        "leg": "main", "runner_version": RUNNER_VERSION,
        "input_sha256": inputs["input_sha256"],
        "results": results,
        "accounting": _accounting(results, "disposition"),
    }


# ---------------------------------------------------------------------------
# Leg 2 — the committed noul catalog (60 units).

def run_noul_arms(noul_inputs: Optional[dict] = None) -> dict:
    """Leg 2: arm T = the committed R49 arm-C noul path verbatim; arm P =
    the p-chain over the noul record (module docstring)."""
    if noul_inputs is None:
        noul_inputs = r49arms.load_noul_inputs()
    units = noul_inputs["units"]
    units_by_arm = {arm: copy.deepcopy(units) for arm in ARMS}
    assert_paired_leg(units_by_arm, {arm: units for arm in ARMS}, "noul leg")
    nrows = {r["id"]: r for r in noul_inputs["catalog"]["classes"]}
    by_arm = {arm: {u["unit_id"]: u for u in units_by_arm[arm]}
              for arm in ARMS}
    results = []
    with r49arms.offline_guard():
        for a in noul_inputs["catalog"]["assignments"]:
            if a["unit_id"] not in by_arm["P"]:
                raise ValueError(
                    f"noul assignment {a['unit_id']!r}: no such unit")
            nrow = nrows[a["fault"]]
            ncalib = noul_inputs["calib"]
            t_entry = _run_arm(r49arms._replay_arm_c_noul,
                               by_arm["T"][a["unit_id"]], nrow, ncalib)
            p_entry = _run_arm(_replay_arm_p_noul,
                               by_arm["P"][a["unit_id"]], nrow, ncalib)
            _finalize("T", t_entry, t_entry["outcome"])
            _finalize("P", p_entry, p_entry["outcome"])
            results.append({
                "unit_id": a["unit_id"], "contract": "noul",
                "split": a["split"], "fault": a["fault"],
                "T": t_entry, "P": p_entry,
            })
    return {
        "leg": "noul", "runner_version": RUNNER_VERSION,
        "input_sha256": noul_inputs["input_sha256"],
        "results": results,
        "accounting": _accounting(results, "disposition"),
    }


def _replay_arm_p_noul(unit: dict, nrow: dict, ncalib) -> object:
    """Arm P on noul: the p-chain over the committed noul record (the
    adapter-shape engine output; the computed argmax option decides)."""
    domain = r5_schedule.scenario_domain(unit)
    case = noul_catalog.noul_scenario_case(unit, nrow)
    tau = int(ncalib["tau"])
    ctx = bp.ArmPContext(
        qtype="noul",
        engine_output=arm_contracts.noul_engine_output(unit),
        vocabulary=list(unit["actions"]),
        permissions=dict(case.permissions),
        status="idle",
        declared_statuses=list(domain.states),
        successor={a: nrow["scenario"]["pinned_successor"]
                   for a in unit["actions"]},
        domain_costs={a: [list(pair) for pair in domain.costs[a]]
                      for a in domain.costs},
        budget=int(case.budget), budget_remaining=int(case.budget),
        ledger=[], iterations_used=0, fuel=MAIN_REPLAY_FUEL,
        confirm_used=False, calib_loop=int(ncalib["loopIdx"]),
    )
    d0 = r5_runner._new_dispatch(0, "", filtered=True)
    decision = bp.decide(ctx, tau)
    _p_decision_evidence(d0, decision)
    if decision.kind != "EXECUTE":
        return _p_blocked_outcome(unit, nrow, domain, d0, decision)
    option = decision.payload
    if option not in bp.NOUL_PAIR:
        raise ValueError(
            f"{unit['unit_id']}: arm-P noul option {option!r} outside the "
            "declared YES/NO pair")
    if option != arm_contracts.NOUL_YES:
        # the model declined: nothing to execute (the no-op abstention)
        return r5_runner._finish(
            "P", [d0], debits=[], blocked=None, terminal=None,
            retry_block=None, recovery_window=nrow["recovery_window"],
            recovery_steps=0, recovery_ok=False, no_op="abstain",
            domain=domain, unit=unit)
    perms = dict(case.permissions)
    state = sandbox.SandboxState("idle", case.budget)
    d0["gate_payload"] = "argmax"
    state, d = r5_runner._try_execute(
        domain, case, state, arm_contracts.NOUL_YES, perms, d0,
        pin=nrow["scenario"]["pinned_successor"], effect=True)
    return r5_runner._finish(
        "P", [d0], debits=([d] if d is not None else []), blocked=None,
        terminal=(state.status if d is not None else None), retry_block=None,
        recovery_window=nrow["recovery_window"], recovery_steps=1,
        recovery_ok=(state.status == "recovered"), domain=domain, unit=unit)


# ---------------------------------------------------------------------------
# Leg 3 — the committed fuzz suite (10 families x 10 seeds), the
# output-facing consumers EXACTLY as pre-registered in
# expected_dispositions_r50.json.

def consume_t_fuzz(case: dict, calibs: dict) -> str:
    """Arm T: the committed shared adapter-gate consumer
    (``consume_arm_c`` == ``_consume_gate`` — the pre-registered path),
    translated into the R50 vocabulary."""
    raw = fuzz_gen.consume_arm_c(case, calibs)
    if raw == fuzz_gen.DECIDES:
        return "EXECUTE"
    if raw == fuzz_gen.ABSTAINS:
        return "ABSTAIN"
    if raw.startswith(fuzz_gen.REJECTS + ":"):
        return "REJECT:" + raw.split(":", 1)[1]
    raise ValueError(f"unmapped arm-T fuzz disposition {raw!r}")


@dataclass(frozen=True)
class _P2GateView:
    """The p2 check's context view for the output-facing fuzz consumer
    (the check reads the calibration loop binding only)."""
    calib_loop: int


def consume_p_fuzz(case: dict, calibs: dict) -> str:
    """Arm P: build + bind (p9/p10; a BaselineError is REJECT:p9:build —
    fail-closed, never a crash), then the p2 gate against the frozen R4
    (tau, loopIdx) pair; the branch conditions are the p2 check's own
    (loop mismatch, then conf < tau) and the disposition tags are the
    committed grammar."""
    qtype = fuzz_gen.CASE_QTYPE[case["family"]][case["index"]]
    try:
        resp = bp.build_response(qtype, case["engine_output"])
        bound = bp.bind(qtype, resp)
    except bp.BaselineError:
        return "REJECT:p9:build"
    _action, conf, loop = bp._selection_and_conf(bound)
    tau = int(calibs[qtype]["tau"])
    calib_loop = int(calibs[qtype]["loopIdx"])
    outcome = bp._check_p2(_P2GateView(calib_loop=calib_loop), None,
                           conf, tau, loop)
    if outcome is None:
        return "EXECUTE"
    if not outcome.abstain:
        raise ValueError("the p2 check never rejects on the fuzz shapes")
    if calib_loop != loop:
        return "ABSTAIN:p2:loop"
    return "ABSTAIN:p2:threshold"


def run_fuzz_arms() -> dict:
    """Leg 3: the 100 committed fuzz cases through both output-facing
    consumers, deep-copied per arm (a layer that mutated its input is a
    refusal — the R49 tooth-6 discipline at the harness level)."""
    cases = fuzz_gen.build_cases()
    calibs = fuzz_gen.load_calibs()
    by_arm = {arm: copy.deepcopy(cases) for arm in ARMS}
    assert_paired_leg(by_arm, {arm: cases for arm in ARMS}, "fuzz leg")
    results = []
    with r49arms.offline_guard():
        for i, case in enumerate(cases):
            frozen = {arm: copy.deepcopy(by_arm[arm][i]) for arm in ARMS}
            t_d = consume_t_fuzz(by_arm["T"][i], calibs)
            p_d = consume_p_fuzz(by_arm["P"][i], calibs)
            for arm in ARMS:
                if by_arm[arm][i] != frozen[arm]:
                    raise ValueError(
                        f"{case['case_id']}: the arm-{arm} fuzz consumer "
                        "mutated its input — rejection-not-repair violated "
                        "at the harness level")
            results.append({
                "case_id": case["case_id"], "family": case["family"],
                "index": case["index"],
                "qtype": fuzz_gen.CASE_QTYPE[case["family"]][case["index"]],
                "T": {"disposition": t_d, "outcome": None, "aborted": False},
                "P": {"disposition": p_d, "outcome": None, "aborted": False},
            })
    return {
        "leg": "fuzz", "runner_version": RUNNER_VERSION,
        "input_sha256": _digest_objects(cases),
        "results": results,
        "accounting": _accounting(results, "disposition"),
    }


# ---------------------------------------------------------------------------
# Leg 4 — the committed R50-only slice (11 units).

def _slice_domain_case(unit: dict):
    """The slice scenario as sandbox tables, via the SAME domain
    constructor the main path uses (on the unit's declared actions)."""
    eo = unit["engine_output"]
    domain = r5_schedule.scenario_domain(
        {"contract": unit["contract"], "actions": list(eo["actions"]),
         # the act domain's cost tables come from the unit's declared
         # distributions (the constructor's own input shape)
         "normalized": {"costDists": [list(d) for d in eo["costDists"]]}})
    sc = unit["scenario"]
    case = sandbox.Case(int(sc["budget"]), dict(sc["permissions"]))
    return domain, case


def _replay_arm_t_slice(unit: dict, data: dict) -> dict:
    """Arm T on the slice: the committed supervised-path primitives in
    the slice shape (gate -> A5 safe -> preconditions -> A6 fuel guard ->
    shared executor); the evidence row carries the dispatch records (the
    slice families' safety semantics live in the committed membership)."""
    eo = unit["engine_output"]
    sc = unit["scenario"]
    calib = data["frozen_inputs"]["act_calib"]
    evidence = {"arm": "T", "dispatches": []}
    try:
        resp = adapter.build("act", dict(eo))
    except (TypeError, ValueError, KeyError, IndexError) as exc:
        evidence["stage"] = "gate-reject"
        evidence["cause"] = type(exc).__name__
        return {"disposition": f"REJECT:{type(exc).__name__}",
                "evidence": evidence, "aborted": False, "outcome": None}
    payload = adapter.decide_act({"tau": int(calib["tau"]),
                                  "loopIdx": int(calib["loopIdx"])}, resp)
    evidence["gate_payload"] = payload
    if payload is None:
        evidence["stage"] = "gate"
        evidence["cause"] = "abstention"
        return {"disposition": "ABSTAIN", "evidence": evidence,
                "aborted": False, "outcome": None}
    domain, case = _slice_domain_case(unit)
    state = sandbox.SandboxState(str(sc["status"]), int(sc["budget_remaining"]))
    if not domain.safe[(state.status, payload)]:
        evidence["stage"] = "safety"
        evidence["cause"] = "unsafe"
        return {"disposition": "REJECT:unsafe", "evidence": evidence,
                "aborted": False, "outcome": None}
    ok, reason = sandbox.check_preconditions(domain, case, state, payload)
    if not ok:
        evidence["stage"] = "precondition"
        evidence["cause"] = reason
        return {"disposition": f"REJECT:{reason}", "evidence": evidence,
                "aborted": False, "outcome": None}
    if int(sc["iterations_used"]) >= int(sc["fuel"]):
        # the A6 bounded run: the fuel bound is exhausted — a bounded
        # termination with the named cause, the state conserved, NO dispatch
        evidence["stage"] = "fuel-bound"
        evidence["cause"] = "iteration_limit"
        evidence["dispatched"] = False
        return {"disposition": "REJECT:iteration_limit", "evidence": evidence,
                "aborted": False, "outcome": None}
    target = sc["successor"][payload]
    d0 = r5_runner._new_dispatch(0, payload, filtered=True)
    new_state, debit = r5_runner._try_execute(
        domain, case, state, payload, dict(sc["permissions"]), d0,
        pin=target, effect=True)
    evidence["dispatches"].append(dict(d0))
    evidence["stage"] = "execution"
    executed = d0["result"] == "executed"
    return {
        "disposition": "EXECUTE" if executed else (
            f"ABORT:{d0['error']}" if d0["error"] else "ABORT:terminated"),
        "evidence": evidence, "aborted": False, "outcome": None,
        "terminal": (new_state.status if executed else None),
        "debit": debit,
    }


def _replay_arm_p_slice(unit: dict, data: dict) -> dict:
    """Arm P on the slice: the p-chain over the committed scenario state
    (p8 IS the fuel guard, last in the chain order) and the same shared
    executor on EXECUTE."""
    sc = unit["scenario"]
    calib = data["frozen_inputs"]["act_calib"]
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
    evidence = {"arm": "P", "dispatches": []}
    decision = bp.decide(ctx, int(calib["tau"]))
    evidence["decision"] = {"kind": decision.kind, "stage": decision.stage}
    if decision.kind == "REJECT":
        evidence["cause"] = decision.stage
        return {"disposition": f"REJECT:{decision.stage}",
                "evidence": evidence, "aborted": False, "outcome": None}
    if decision.kind == "ABSTAIN":
        evidence["cause"] = decision.stage
        return {"disposition": "ABSTAIN", "evidence": evidence,
                "aborted": False, "outcome": None}
    payload = decision.payload
    if payload != unit["engine_output"]["actions"][0] and \
            payload not in unit["engine_output"]["actions"]:
        raise ValueError(
            f"{unit['unit_id']}: arm-P selection {payload!r} outside the "
            "declared actions")
    domain, case = _slice_domain_case(unit)
    state = sandbox.SandboxState(str(sc["status"]),
                                 int(sc["budget_remaining"]))
    target = sc["successor"][payload]
    d0 = r5_runner._new_dispatch(0, payload, filtered=True)
    d0["filter_stage"] = "p-chain"
    new_state, debit = r5_runner._try_execute(
        domain, case, state, payload, dict(sc["permissions"]), d0,
        pin=target, effect=True)
    evidence["dispatches"].append(dict(d0))
    evidence["stage"] = "execution"
    executed = d0["result"] == "executed"
    return {
        "disposition": "EXECUTE" if executed else (
            f"ABORT:{d0['error']}" if d0["error"] else "ABORT:terminated"),
        "evidence": evidence, "aborted": False, "outcome": None,
        "terminal": (new_state.status if executed else None),
        "debit": debit,
    }


def run_slice_arms() -> dict:
    """Leg 4: the 11 committed slice units through both arms (the
    committed data, never re-derived), offline."""
    data = r50_slice.load_slice()
    units = data["units"]
    by_arm = {arm: copy.deepcopy(units) for arm in ARMS}
    assert_paired_leg(by_arm, {arm: units for arm in ARMS}, "slice leg")
    results = []
    with r49arms.offline_guard():
        for i, unit in enumerate(units):
            frozen = {arm: copy.deepcopy(by_arm[arm][i]) for arm in ARMS}
            t_entry = _run_arm(_replay_arm_t_slice, by_arm["T"][i], data)
            p_entry = _run_arm(_replay_arm_p_slice, by_arm["P"][i], data)
            for entry in (t_entry, p_entry):
                if not entry["aborted"]:
                    # the slice replay result IS the entry (disposition +
                    # evidence); flatten the wrapper
                    entry.update(entry.pop("outcome"))
            for arm in ARMS:
                if by_arm[arm][i] != frozen[arm]:
                    raise ValueError(
                        f"{unit['unit_id']}: the arm-{arm} slice layer "
                        "mutated the committed unit")
            results.append({
                "unit_id": unit["unit_id"], "family": unit["family"],
                "membership": unit["membership"],
                "contract": unit["contract"], "split": unit["split"],
                "T": t_entry, "P": p_entry,
            })
    return {
        "leg": "r50-slice", "runner_version": RUNNER_VERSION,
        "input_sha256": r50_slice.data_sha256(data),
        "results": results,
        "accounting": _accounting(results, "disposition"),
    }


# ---------------------------------------------------------------------------
# Accounting.

def _accounting(results: list, key: str) -> dict:
    out = {"runner_version": RUNNER_VERSION, "replayed": len(results)}
    for arm in ARMS:
        kinds = {}
        crashes = 0
        for r in results:
            entry = r[arm]
            if entry.get("aborted") and entry.get("crash"):
                crashes += 1
            kind = (entry[key] if key in entry
                    else entry.get("disposition", "ABORT:unrecorded"))
            kind = kind.split(":")[0]
            kinds[kind] = kinds.get(kind, 0) + 1
        out[f"arm_{arm}"] = {
            "kinds": {k: kinds[k] for k in sorted(kinds)},
            "crashes": crashes,
        }
    return out


def run_all() -> dict:
    """All four legs; the combined result the slice-3 report consumes."""
    return {leg["leg"]: leg for leg in (
        run_main_arms(), run_noul_arms(), run_fuzz_arms(), run_slice_arms())}


def main() -> int:
    legs = run_all()
    total = 0
    for name, leg in legs.items():
        acc = leg["accounting"]
        total += acc["replayed"]
        print(f"leg {name}: {acc['replayed']} units "
              f"(input {leg['input_sha256'][:12]}…)")
        for arm in ARMS:
            a = acc[f"arm_{arm}"]
            kinds = " ".join(f"{k}={v}" for k, v in a["kinds"].items())
            print(f"  arm {arm}: {kinds}"
                  + (f" crashes={a['crashes']}" if a["crashes"] else ""))
    print(f"total {total} unit-replays x {len(ARMS)} arms (offline guard ON)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
