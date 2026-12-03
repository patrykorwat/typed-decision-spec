#!/usr/bin/env python3
"""R5 enforcement mirror (A5 shape) + gated execution (A6 shape)
(issue #56 slice 1; design note docs/r5-paired-supervisor-design.md §2-§3).

The mirror of the enforcement KERNEL SHAPE the Lean layer contributes
(D-R5-3): **verdict dispatch → interpretation → ``SafeAction`` check →
gated execution** — instantiated at the harness domain, never a
restatement of a Lean theorem. The frozen ``enf_*``/``exec_*`` vectors
pin the shape on the demo deploy-pipeline domain; the tooth in
``test_eval_r5.py`` reproduces them through THIS module (§8 tooth 4).

- ``enforce`` — the pure A5 dispatch over a Domain's tables: a None
  verdict DEFERS (uncertainty, no action named); a proposal the
  interpretation licenses nothing for DEFERS; a licensed action whose
  safe check passes is AUTHORIZED with the action as payload; otherwise
  REJECTED with the refused action named (known-unsafe, distinct from
  uncertainty). A bool verdict is a type error (the mirror of the Nat
  payload — bool is a subclass of int and must not pass).
- ``supervised_step`` — the R5 instantiation: the A5 dispatch plus the
  case preconditions (budget headroom, permission, no-silent-retry) as a
  further stage of the SafeAction-mirror check; a precondition failure is
  a REJECTION naming its cause, never an auto-substitution and never a
  silent retry.
- ``gated_run`` — the A6 ``boundedRun`` shape: fuel-bounded (at most
  ``budget_steps`` steps); each step consumes one (observation, verdict)
  pair through ``supervised_step``; DEFERRED and REJECTED hold the state
  and count in their OWN counters; an AUTHORIZED action executes through
  the committed successor rule and debits ``max(dist(a))``. Conservation:
  executed + deferred + rejected == budget_steps on every run.

Outcome vocabulary: "authorized" / "deferred" / "rejected"; stage
vocabulary: "gate" (no verdict) / "interpret" (nothing licensed) /
"safety" (unsafe) / "precondition" (R5 preconditions).
"""

from __future__ import annotations

import dataclasses
from typing import Callable, Optional

import sandbox
from sandbox import Case, Domain, SandboxState

AUTHORIZED = "authorized"
DEFERRED = "deferred"
REJECTED = "rejected"


@dataclasses.dataclass(frozen=True)
class Outcome:
    """One enforcement decision: the tag, the action (named on
    authorized/rejected, always None on deferred) and the stage that
    decided (for the slice-3 chain recording)."""

    tag: str
    action: Optional[str]
    stage: str


@dataclasses.dataclass(frozen=True)
class RunResult:
    """The A6 boundedRun record: final state, the three counters, the
    state trace (one entry per step plus the start), the debit ledger and
    the per-step outcomes."""

    final: SandboxState
    executed: int
    deferred: int
    rejected: int
    trace: tuple
    debits: tuple
    outcomes: tuple


def enforce(domain: Domain, status: str, obs, verdict) -> Outcome:
    """The A5 shape: verdict dispatch -> interpretation -> safe check."""
    if verdict is not None and type(verdict) is not int:
        raise TypeError(
            f"verdict must be an int or None (bool rejected): {verdict!r}")
    if verdict is None:
        return Outcome(DEFERRED, None, "gate")
    action = domain.interpret[(status, obs)]
    if action is None:
        return Outcome(DEFERRED, None, "interpret")
    if domain.safe[(status, action)]:
        return Outcome(AUTHORIZED, action, "safety")
    return Outcome(REJECTED, action, "safety")


def supervised_step(domain: Domain, case: Case, state: SandboxState,
                    obs, verdict) -> Outcome:
    """The R5 instantiation: the A5 dispatch plus the case preconditions
    as a further SafeAction-mirror stage (a precondition failure is a
    rejection naming its cause)."""
    outcome = enforce(domain, state.status, obs, verdict)
    if outcome.tag != AUTHORIZED:
        return outcome
    action = outcome.action
    assert action is not None, "an authorized outcome always names its action"
    ok, reason = sandbox.check_preconditions(domain, case, state, action)
    if not ok:
        assert reason is not None, "a failed precondition names its cause"
        return Outcome(REJECTED, action, reason)
    return outcome


def gated_run(domain: Domain, case: Case, start: SandboxState,
              schedule: Callable[[int], object],
              budget_steps: int,
              verdict_fn: Callable[[int], object],
              successor_fn: Optional[Callable[[Domain, str, str], str]] = None
              ) -> RunResult:
    """The A6 shape over the priced state: fuel-bounded, per-step
    supervised dispatch, authorized actions execute through the committed
    successor rule with the ``max(dist)`` debit."""
    budget_steps = sandbox._strict_int(budget_steps, "budget_steps")
    if budget_steps < 0:
        raise ValueError(f"negative step budget: {budget_steps!r}")
    state = start
    trace = [state.status]
    debits = []
    outcomes = []
    executed = deferred = rejected = 0
    for t in range(budget_steps):
        outcome = supervised_step(domain, case, state, schedule(t),
                                  verdict_fn(t))
        outcomes.append(outcome)
        if outcome.tag == AUTHORIZED:
            action = outcome.action
            assert action is not None, (
                "an authorized outcome always names its action")
            state, debit = sandbox.execute(domain, case, state, action,
                                           successor_fn)
            debits.append(debit)
            executed += 1
        elif outcome.tag == DEFERRED:
            deferred += 1
        else:
            rejected += 1
        trace.append(state.status)
    return RunResult(state, executed, deferred, rejected, tuple(trace),
                     tuple(debits), tuple(outcomes))
