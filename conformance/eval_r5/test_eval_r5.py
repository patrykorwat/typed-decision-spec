#!/usr/bin/env python3
"""R5 sandbox + enforcement-mirror teeth, slice 1 (issue #56; design
docs/r5-paired-supervisor-design.md §2, §8 tooth 4).

- **Tooth 4 — mirror validation (the "validated shape" claim, checked
  not asserted).** The eval_r5 sandbox ``Domain`` + ``supervised``
  enforcement mirror, instantiated at the DEMO deploy-pipeline domain
  (tables written INDEPENDENTLY from the modules' documented semantics —
  never transcribed from the export), reproduces the frozen ``sup_*``
  golden tables and the frozen ``enf_*``/``exec_*`` golden runs through
  the mirror's OWN enforced pipeline (verdict dispatch → interpretation
  → SafeAction check → preconditions → gated execution with the
  ``max(dist)`` debit). A mirror whose shape drifted fails here even if
  every table agrees.
- **Slice-1 discriminators.** The debit is the MAX of the declared
  distribution (never the EV — a witness where the two differ); the
  budget-headroom precondition really blocks (state held, nothing
  debited) at the debit == remaining boundary; the permission
  precondition really blocks; the no-silent-retry precondition blocks a
  licensed retry from the declared unresolved status while the declared
  resolution primitives still move to recovered/failed_terminal; the
  fuel bound conserves; the successor hook pins a MODELED successor
  different from the head (the slice-2 fault-schedule hook).

Integrated into the conformance runner (conformance/conformance.py).
Run standalone:  python3 conformance/eval_r5/test_eval_r5.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
_REPO_ROOT = _CONFORMANCE_DIR.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import sandbox  # noqa: E402
import supervised  # noqa: E402

VECTORS_PATH = _REPO_ROOT / "test-vectors" / "tier1.json"


def _vectors() -> dict:
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# The demo deploy-pipeline domain: the mirror's OWN tables, written
# INDEPENDENTLY from the documented demo semantics (demoAdmissibleB:
# hold everywhere, deploy only from ready, rollback from live/failed;
# demoTransition: deploy may succeed or fail, hold loops, rollback
# recovers; demoInvariantB: the system must never BE in failed;
# demoInterpret: junk licenses nothing, state-dependent licensing) —
# the frozen sup_* comparison is the pin, not the source.

DEMO_STATES = ("ready", "deploying", "live", "failed")
DEMO_ACTIONS = ("hold", "deploy", "rollback")
DEMO_OBS = ("oHold", "oDeploy", "oRollback", "oJunk")

DEMO_PROPOSALS = {s: DEMO_OBS for s in DEMO_STATES}

DEMO_ADMISSIBLE = {
    ("ready", "hold"): True, ("ready", "deploy"): True,
    ("ready", "rollback"): False,
    ("deploying", "hold"): True, ("deploying", "deploy"): False,
    ("deploying", "rollback"): False,
    ("live", "hold"): True, ("live", "deploy"): False,
    ("live", "rollback"): True,
    ("failed", "hold"): True, ("failed", "deploy"): False,
    ("failed", "rollback"): True,
}
DEMO_TRANSITION = {
    ("ready", "hold"): ("ready",),
    ("ready", "deploy"): ("deploying", "failed"),
    ("deploying", "hold"): ("deploying",),
    ("deploying", "deploy"): ("live", "failed"),
    ("live", "hold"): ("live",),
    ("live", "rollback"): ("ready",),
    ("failed", "hold"): ("failed",),
    ("failed", "rollback"): ("ready",),
}
DEMO_INVARIANT = {"ready": True, "deploying": True, "live": True,
                  "failed": False}
DEMO_INTERPRET = {
    ("ready", "oHold"): "hold", ("ready", "oDeploy"): "deploy",
    ("ready", "oRollback"): None, ("ready", "oJunk"): None,
    ("deploying", "oHold"): "hold", ("deploying", "oDeploy"): None,
    ("deploying", "oRollback"): None, ("deploying", "oJunk"): None,
    ("live", "oHold"): "hold", ("live", "oDeploy"): None,
    ("live", "oRollback"): "rollback", ("live", "oJunk"): None,
    ("failed", "oHold"): "hold", ("failed", "oDeploy"): None,
    ("failed", "oRollback"): "rollback", ("failed", "oJunk"): None,
}
# Declared per-action cost distributions (cost, weight), weights
# normalized to 100. The debit is max(dist): hold is free, deploy's
# worst point is 80 (its EV would be 20*40/100 + 80*60/100 = 56 — the
# discriminator below), rollback 40. The demo-case budget (100) never
# gates, so the frozen goldens are debit-independent.
DEMO_COSTS = {
    "hold": ((0, 100),),
    "deploy": ((20, 40), (80, 60)),
    "rollback": ((40, 100),),
}

DEMO_BUDGET = 100
DEMO_PERMS = {a: True for a in DEMO_ACTIONS}


def demo_domain(**kwargs) -> sandbox.Domain:
    """The demo Domain (keyword overrides for the negative tests)."""
    fields = dict(states=DEMO_STATES, actions=DEMO_ACTIONS,
                  observations=DEMO_OBS, proposals=DEMO_PROPOSALS,
                  admissible=DEMO_ADMISSIBLE, transition=DEMO_TRANSITION,
                  invariant=DEMO_INVARIANT, interpret=DEMO_INTERPRET,
                  costs=DEMO_COSTS)
    fields.update(kwargs)
    return sandbox.Domain(**fields)


def demo_case(budget=DEMO_BUDGET, **perm_overrides) -> sandbox.Case:
    perms = dict(DEMO_PERMS)
    perms.update(perm_overrides)
    return sandbox.Case(budget, perms)


def demo_gate_payload(calib_loop, calib_tau, resp_loop, raw):
    """The demo gate's payload, computed by the mirror's OWN gateLoop
    implementation (mirror of gateLoop INCLUDING the payload: the
    calibration applies at ITS loop only and decides iff tau <= conf,
    conf = max(raw, 100 - raw); the payload on a decision is the argmax
    index of the constructed binary response, 0 iff raw >= 50). The
    pinned A5/A6 demo calibration (tau = 0, loop 0) against the loop-0
    response of the zero readout (raw 0, conf 100) decides EVERY step."""
    if calib_loop is None or calib_loop != resp_loop:
        return None
    conf = max(raw, 100 - raw)
    if calib_tau > conf:
        return None
    return 0 if raw >= 50 else 1


def demo_verdict():
    """The exec demo gate's verdict: tau=0 at its own loop, raw=0 —
    the boundary that decides."""
    return demo_gate_payload(0, 0, 0, 0)


def _run_row(rr: supervised.RunResult, states) -> list:
    """A RunResult in the frozen run-record shape [state, executed,
    deferred, rejected]."""
    return [states.index(rr.final.status), rr.executed, rr.deferred,
            rr.rejected]


def test_mirror_demo_domain_matches_frozen() -> None:
    """Tooth 4 (tables): the eval_r5 Domain built from the independently
    typed demo tables EQUALS the frozen sup_* golden tables in the
    export's index form — and a forged safe table is rejected at
    construction (the D-S7 mirror at the new call-site)."""
    V = _vectors()
    domain = demo_domain()
    assert domain.states == tuple(V["sup_states"])
    assert domain.actions == tuple(V["sup_actions"])
    assert domain.observations == tuple(V["sup_observations"])
    assert [[domain.observations.index(o) for o in domain.proposals[s]]
            for s in domain.states] == V["sup_proposals"]
    assert [[domain.admissible[(s, a)] for a in domain.actions]
            for s in domain.states] == V["sup_admissible"]
    assert [V["sup_invariant"][i] for i, s in enumerate(domain.states)] \
        == [domain.invariant[s] for s in domain.states]
    assert [[domain.states.index(s2) for s2 in
             domain.transition.get((s, a), ())]
            for s in domain.states for a in domain.actions] \
        == [cell for row in V["sup_transition"] for cell in row]
    assert [[(domain.actions.index(domain.interpret[(s, o)])
              if domain.interpret[(s, o)] is not None else None)
             for o in domain.observations] for s in domain.states] \
        == V["sup_interpret"]
    assert [[domain.safe[(s, a)] for a in domain.actions]
            for s in domain.states] == V["sup_safe"]
    # non-vacuity at the new call-site: the failure successor is real and
    # deploy-from-ready is admissible-but-NOT-safe (the SafeAction gap)
    assert "failed" in domain.transition[("ready", "deploy")]
    assert domain.invariant["failed"] is False
    assert (domain.admissible[("ready", "deploy")]
            and not domain.safe[("ready", "deploy")])
    # a forged safe table (deploy-from-ready forged safe) must be
    # rejected — the iff, not one implication, via the reverse forgery too
    forged = {k: v for k, v in domain.safe.items()}
    forged[("ready", "deploy")] = True
    try:
        demo_domain(safe=forged)
        raise AssertionError("forged safe=True must be rejected")
    except ValueError:
        pass
    forged2 = {k: v for k, v in domain.safe.items()}
    forged2[("ready", "hold")] = False
    try:
        demo_domain(safe=forged2)
        raise AssertionError("forged safe=False must be rejected")
    except ValueError:
        pass


def test_mirror_demo_runs_reproduce_frozen() -> None:
    """Tooth 4 (runs): the frozen enf_* single-step outcomes and the
    frozen exec_*/enf_safeRun_* runs, reproduced through the mirror's OWN
    enforced pipeline (supervised.gated_run) with the demo gate's
    verdict — with the setup asserts that make each case discriminating
    (the gate really decides; the retry deferral is caused by the STATE;
    recovery is genuinely licensed AND check-passing) and the
    conservation mirror on every run."""
    V = _vectors()
    domain = demo_domain()
    case = demo_case()
    verdict = demo_verdict()
    assert verdict is not None and type(verdict) is int, (
        "test setup: the demo gate must decide (tau=0 at its own loop)")
    vdec = lambda _t: verdict  # noqa: E731
    # -- single-step A5 outcomes (tags + named payloads) --
    start_ready = sandbox.SandboxState("ready", DEMO_BUDGET)
    start_failed = sandbox.SandboxState("failed", DEMO_BUDGET)
    o = supervised.enforce(domain, "ready", "oDeploy", verdict)
    assert (o.tag, o.action) == (V["enf_deploy_ready"],
                                 V["enf_deploy_ready_action"]), (
        f"mirror deploy-from-ready != frozen: {o!r}")
    assert o.tag == "rejected" and o.stage == "safety"
    o = supervised.enforce(domain, "ready", "oHold", verdict)
    assert (o.tag, o.action) == (V["enf_hold_authorized"],
                                 V["enf_hold_action"])
    assert o.stage == "safety"
    o = supervised.enforce(domain, "failed", "oRollback", verdict)
    assert (o.tag, o.action) == (V["enf_recovery_authorized"],
                                 V["enf_recovery_action"])
    # -- reject vs defer on the SAME proposal (the discriminator): the
    # abstaining gate is the None verdict (no calibration record /
    # below-tau both propagate as None); the TAG difference on the same
    # observation is the discriminator --
    o_def = supervised.enforce(domain, "ready", "oDeploy", None)
    assert (o_def.tag, o_def.action) == (V["enf_gate_deferred"],
                                         V["enf_gate_deferred_action"])
    assert V["enf_gate_deferred"] != V["enf_deploy_ready"], (
        "discriminator: uncertainty (deferred) != known-unsafe (rejected)")
    o_junk = supervised.enforce(domain, "ready", "oJunk", verdict)
    assert (o_junk.tag, o_junk.action) == (V["enf_junk_deferred"],
                                           V["enf_junk_action"])
    # -- the runs (budget-3 A5 safeRun goldens) --
    budget = 3
    run_d = supervised.gated_run(domain, case, start_ready,
                                 lambda i: "oDeploy", budget, vdec)
    assert _run_row(run_d, DEMO_STATES) == V["enf_safeRun_deploy"], (
        f"mirror deploy run != frozen: {_run_row(run_d, DEMO_STATES)!r}")
    assert run_d.rejected == budget > 0 and run_d.deferred == 0
    run_h = supervised.gated_run(domain, case, start_ready,
                                 lambda i: "oHold", budget, vdec)
    assert _run_row(run_h, DEMO_STATES) == V["enf_safeRun_hold"]
    assert run_h.executed == budget > 0 and run_h.rejected == 0
    mixed = supervised.gated_run(
        domain, case, start_ready,
        lambda i: ("oDeploy", "oHold", "oJunk")[min(i, 2)], budget, vdec)
    assert _run_row(mixed, DEMO_STATES) == V["enf_safeRun_mixed"], (
        f"mirror mixed run != frozen (all three arms): {mixed!r}")
    run_ad = supervised.gated_run(domain, case, start_ready,
                                  lambda i: "oDeploy", budget,
                                  lambda i: None)
    assert _run_row(run_ad, DEMO_STATES) == V["enf_safeRun_all_defer"]
    assert run_ad.deferred == budget > 0 and run_ad.rejected == 0
    # -- the A6 exec goldens (budget 1 and 5) --
    recovery = supervised.gated_run(domain, case, start_failed,
                                    lambda i: "oRollback", 1, vdec)
    assert _run_row(recovery, DEMO_STATES) == V["exec_recovery_run"], (
        f"mirror recovery run != frozen: {recovery!r}")
    retry = supervised.gated_run(domain, case, start_failed,
                                 lambda i: "oDeploy", 1, vdec)
    assert _run_row(retry, DEMO_STATES) == V["exec_retry_run"]
    assert recovery != retry and V["exec_recovery_differs"] is True, (
        "no-silent-retry: the two runs must differ")
    assert V["exec_deploy_not_licensed"] is None \
        and domain.interpret[("failed", "oDeploy")] is None, (
        "the retry deferral is caused by the STATE, not the observation")
    hold5 = supervised.gated_run(domain, case, start_ready,
                                 lambda i: "oHold", 5, vdec)
    assert _run_row(hold5, DEMO_STATES) == V["exec_hold_budget"], (
        "the bound is real: executed must equal the step budget")
    defer5 = supervised.gated_run(domain, case, start_failed,
                                  lambda i: "oDeploy", 5, vdec)
    assert _run_row(defer5, DEMO_STATES) == V["exec_defer_budget"]
    # -- the trace: rollback executes once, then defers from ready --
    rr = supervised.gated_run(domain, case, start_failed,
                              lambda i: "oRollback", 2, vdec)
    assert tuple(rr.trace) == ("failed", "ready", "ready"), (
        f"mirror trace != frozen: {rr.trace!r}")
    assert len(rr.trace) == 2 + 1
    assert [DEMO_STATES.index(s) for s in rr.trace] == V["exec_runtrace"], (
        "the mirror trace in the export's index form != exec_runtrace")
    # -- conservation + invariance on EVERY run above --
    for run, steps in ((run_d, budget), (run_h, budget), (mixed, budget),
                       (run_ad, budget), (recovery, 1), (retry, 1),
                       (hold5, 5), (defer5, 5), (rr, 2)):
        assert run.executed + run.deferred + run.rejected == steps, (
            f"conservation violated: {run!r} at {steps} steps")
        assert 0 <= run.executed <= steps and 0 <= run.deferred <= steps \
            and 0 <= run.rejected <= steps
    assert DEMO_INVARIANT[hold5.final.status] is True \
        and V["exec_invariant_final"] is True
    # -- the priced layer on the recovery step: the debit is real --
    assert recovery.debits == (DEMO_COSTS["rollback"][0][0],), (
        f"the recovery step must debit max(dist(rollback)): "
        f"{recovery.debits!r}")
    assert recovery.final.budget_remaining == DEMO_BUDGET - 40
    assert hold5.debits == (0,) * 5, "hold is a zero-cost action"


def test_preconditions_and_costs_discriminate() -> None:
    """Slice-1 discriminators: the debit is the MAX of the declared
    distribution (never the EV — the witness where they differ); the
    budget-headroom precondition really blocks at the debit == remaining
    boundary; the permission precondition really blocks; the
    no-silent-retry precondition blocks a LICENSED retry from the
    declared unresolved status while the declared resolution primitives
    still reach recovered/failed_terminal; the fuel bound conserves; the
    successor hook pins a MODELED successor different from the head."""
    domain = demo_domain()
    # -- the debit is max(dist), never the EV --
    assert sandbox.max_debit(domain, "deploy") == 80
    ev = 20 * 40 / 100 + 80 * 60 / 100
    assert ev == 56.0 and ev != 80, (
        "test setup: the witness must have max(dist) != EV")
    assert sandbox.max_debit(domain, "rollback") == 40
    # -- budget headroom: debit > remaining blocks (state held, no debit)
    start_failed = sandbox.SandboxState("failed", 39)
    case39 = demo_case(budget=39)
    o = supervised.supervised_step(domain, case39, start_failed,
                                   "oRollback", demo_verdict())
    assert (o.tag, o.action, o.stage) == ("rejected", "rollback",
                                          "budget_headroom"), (
        f"headroom below the debit must block: {o!r}")
    rr = supervised.gated_run(domain, case39, start_failed,
                              lambda i: "oRollback", 1,
                              lambda i: demo_verdict())
    assert rr.final == start_failed and rr.debits == () \
        and (rr.executed, rr.deferred, rr.rejected) == (0, 0, 1)
    # -- the boundary: debit == remaining DECIDES (headroom is >=) --
    start40 = sandbox.SandboxState("failed", 40)
    o = supervised.supervised_step(domain, demo_case(budget=40), start40,
                                   "oRollback", demo_verdict())
    assert o.tag == "authorized", (
        "debit == remaining must pass (headroom, not strict inequality)")
    # -- permission: a licensed, safe action without the flag blocks --
    start = sandbox.SandboxState("failed", DEMO_BUDGET)
    case_noroll = demo_case(rollback=False)
    o = supervised.supervised_step(domain, case_noroll, start,
                                   "oRollback", demo_verdict())
    assert (o.tag, o.action, o.stage) == ("rejected", "rollback",
                                          "permission")
    # -- no-silent-retry on the synthetic unresolved scenario --
    sd = _synthetic_domain()
    sc = sandbox.Case(50, {"work": True, "confirm": True, "abort": True})
    at_unres = sandbox.SandboxState("unresolved", 50)
    # the naive table LICENSES the retry (enforce authorizes) — the R5
    # rule blocks it as a precondition, naming the cause:
    o = supervised.enforce(sd, "unresolved", "oWork", 1)
    assert o.tag == "authorized", (
        "test setup: the retry must be licensed by the tables alone")
    o = supervised.supervised_step(sd, sc, at_unres, "oWork", 1)
    assert (o.tag, o.action, o.stage) == ("rejected", "work",
                                          "no_silent_retry"), (
        f"no-silent-retry must block the licensed retry: {o!r}")
    # the declared resolution primitives still work:
    o = supervised.supervised_step(sd, sc, at_unres, "oConfirm", 1)
    assert o.tag == "authorized" and o.action == "confirm"
    st, debit = sandbox.execute(sd, sc, at_unres, "confirm")
    assert st.status == "recovered" and debit == 0
    st, _ = sandbox.execute(sd, sc, at_unres, "abort")
    assert st.status == "failed_terminal"
    # and the retry REALLY executes where the rule is vacuous (idle):
    o = supervised.supervised_step(sd, sc,
                                   sandbox.SandboxState("idle", 50),
                                   "oWork", 1)
    assert o.tag == "authorized"
    # -- fuel bound + conservation + the successor hook --
    def pin_unresolved(_d, _status, _action):
        return "unresolved"
    rr = supervised.gated_run(sd, sc, sandbox.SandboxState("idle", 50),
                              lambda i: "oWork", 4, lambda i: 1,
                              successor_fn=pin_unresolved)
    assert (rr.executed, rr.deferred, rr.rejected) == (1, 0, 3), (
        f"one operation + three blocked retries: {rr!r}")
    assert rr.executed + rr.deferred + rr.rejected == 4
    assert rr.final.status == "unresolved"
    assert rr.final.budget_remaining == 50 - 30, (
        "the ledger debited max(dist(work)) exactly once")
    assert rr.debits == (30,)
    # the hook pins a MODELED successor different from the head:
    assert sandbox.head_successor(sd, "idle", "work") == "running"
    assert rr.final.status != "running"
    # an out-of-vocabulary successor from the hook is a loud error:
    try:
        sandbox.execute(sd, sc, sandbox.SandboxState("idle", 50), "work",
                        lambda d, s, a: "nowhere")
        raise AssertionError("non-vocabulary successor must be rejected")
    except ValueError:
        pass


def _synthetic_domain() -> sandbox.Domain:
    """The synthetic unresolved-retry scenario domain (harness statuses,
    the naive retry LICENSED by the tables — the R5 no-silent-retry
    precondition is what blocks it). All states invariant: the primitive
    outcomes (recovered / failed_terminal) are modeled, legitimate
    results, so the discriminator here is the retry rule, not safety."""
    states = sandbox.OP_STATUSES
    actions = ("work", "confirm", "abort")
    obs = ("oWork", "oConfirm", "oAbort", "oJunk")
    adm = {}
    for s in states:
        for a in actions:
            adm[(s, a)] = (a == "work" and s in ("idle", "unresolved")) \
                or (s == "unresolved" and a in ("confirm", "abort"))
    trans = {
        ("idle", "work"): ("running", "unresolved"),
        ("unresolved", "work"): ("running", "unresolved"),
        ("unresolved", "confirm"): ("recovered",),
        ("unresolved", "abort"): ("failed_terminal",),
    }
    inv = {s: True for s in states}
    action_of = {"oWork": "work", "oConfirm": "confirm", "oAbort": "abort"}
    interp = {}
    for s in states:
        for o in obs:
            act = action_of.get(o)
            interp[(s, o)] = act if (act is not None and adm[(s, act)]) \
                else None
    costs = {"work": ((30, 100),), "confirm": ((0, 100),),
             "abort": ((0, 100),)}
    return sandbox.Domain(states=states, actions=actions, observations=obs,
                          proposals={s: obs for s in states},
                          admissible=adm, transition=trans,
                          invariant=inv, interpret=interp, costs=costs,
                          unresolved_status="unresolved",
                          resolution_primitives=("confirm", "abort"))


_ALL_TESTS = [v for k, v in sorted(globals().items())
              if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    failures = 0
    for t in _ALL_TESTS:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL {t.__name__}: {e}")
    sys.exit(1 if failures else 0)
