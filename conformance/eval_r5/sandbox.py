#!/usr/bin/env python3
"""R5 harness-native sandbox (issue #56 slice 1; design note
docs/r5-paired-supervisor-design.md §2, D-R5-6).

A case-parameterized priced-operation state machine. STANDALONE by rule:
nothing here is imported from conformance.py's test scaffolding; the
"the mirror is the validated shape" claim is cross-checked against the
frozen ``sup_*``/``exec_*`` vectors on the demo deploy-pipeline domain by
the tooth in ``test_eval_r5.py`` (§8 tooth 4), not asserted in prose.

Design decisions (pre-registered before implementation, per the design
note):

- **D-R5-6 (case-parameterized, no cross-domain renaming).** A ``Domain``
  carries the unit's OWN declared tables (states, actions, admissibility,
  transition relation, invariant, interpretation, safe, cost
  distributions); a ``Case`` carries the unit's own budget, permission set
  and (via the domain) costs. There is no translation layer mapping one
  domain's actions onto another's.
- **Costs debit ``max(dist(a))``** — the maximum point cost over the
  action's declared cost distribution, a conservative integer bound. The
  EV is a model-side quantity and the executor never consumes prediction
  distributions (the D3 boundary: ``probs`` is never a transition kernel
  or a cost model).
- **Fuel-bounded declared relation (the A6 ``boundedRun`` shape).** A run
  consumes at most ``budget_steps`` (schedule observation, verdict) pairs;
  every step lands in exactly one counter (executed / deferred /
  rejected) — conservation is the runnable face of ``boundedRun_conservation``.
- **Successor resolution is a committed rule, never a probability.** The
  default is the pinned HEAD of the modeled successor list (the A6
  resolution rule); a caller-supplied ``successor_fn`` (slice 2: the
  committed per-unit fault schedule) may pin a different MODELED
  successor. An empty successor set for an authorized action is a loud
  error, never a silent hold.
- **No-silent-retry.** While the domain's declared unresolved status is
  active, only the declared resolution primitives are admissible —
  enforced as a PRECONDITION stage of the supervised path's
  SafeAction-mirror check (so a table that licenses a retry still gets
  blocked, and the block names its cause). Domains without an unresolved
  status (the demo deploy-pipeline) leave the rule vacuous; their
  no-silent-retry face is the interpretation table itself (the frozen
  ``exec_retry_run`` deferral).
- **Preconditions (budget headroom, permission, no-silent-retry) are what
  the supervised path's SafeAction-mirror check consumes** —
  ``check_preconditions`` is the R5 instantiation; the pure A5-shape
  dispatch lives in ``supervised.py``.
- **Strict types everywhere** (``bool`` is a subclass of ``int`` and is
  rejected where an int is required; invariant/permission entries must be
  real bools). A malformed domain or case raises at construction — the
  Python mirror of the D1/D4 "unrepresentable at construction" obligations
  and of the act contract's per-entry scale invariants.
"""

from __future__ import annotations

import dataclasses
from typing import Callable, Optional

# The harness's operation-status vocabulary (design note §2). A domain MAY
# use these names for its states (the R5 scenario domains do); the demo
# deploy-pipeline domain uses its own vocabulary — both are plain strings.
OP_STATUSES = ("idle", "running", "unresolved", "recovered",
               "failed_terminal")

# Cost scale per declared point cost (mirror of the act contract's
# per-entry ``cost_le_max``; MAX_COST is a scale notion, unrelated to the
# calibration threshold).
MAX_COST = 100


def _strict_int(value: object, what: str) -> int:
    if type(value) is not int:
        raise TypeError(
            f"{what} must be a strict int (bool rejected): {value!r}")
    return value


def _strict_bool(value: object, what: str) -> bool:
    if type(value) is not bool:
        raise TypeError(f"{what} must be a strict bool: {value!r}")
    return value


@dataclasses.dataclass(frozen=True)
class Domain:
    """The declared tables of ONE domain (the A5 kernel shape plus the
    R5 cost/scenario layer). Validated at construction; a forged ``safe``
    table is rejected against the recomputation (the D-S7 mirror).

    ``transition`` maps (state, action) -> tuple of modeled successor
    states (nodup); an ADMITTED action must have a nonempty successor
    list (the D4 obligation). ``costs`` maps
    every action to a nonempty tuple of (cost, weight) pairs with
    0 <= cost <= MAX_COST and weights summing to 100 (mirror of the act
    contract's ``dists_normalized`` / ``costs_in_scale``)."""

    states: tuple
    actions: tuple
    observations: tuple
    proposals: dict            # state -> tuple of observation names
    admissible: dict           # (state, action) -> bool
    transition: dict           # (state, action) -> tuple of states
    invariant: dict            # state -> bool
    interpret: dict            # (state, obs) -> action name or None
    costs: dict                # action -> tuple of (cost, weight)
    safe: dict                 # (state, action) -> bool (recomputed)
    unresolved_status: Optional[str] = None
    resolution_primitives: tuple = ()

    def __init__(self, states, actions, observations, proposals,
                 admissible, transition, invariant, interpret, costs,
                 safe=None, unresolved_status=None,
                 resolution_primitives=()):
        object.__setattr__(self, "states", tuple(states))
        object.__setattr__(self, "actions", tuple(actions))
        object.__setattr__(self, "observations", tuple(observations))
        for name, vocab in (("state", states), ("action", actions),
                            ("observation", observations)):
            if not vocab:
                raise ValueError(f"empty {name} vocabulary")
            if len(set(vocab)) != len(vocab):
                raise ValueError(f"duplicate {name} in vocabulary")
            if not all(isinstance(s, str) for s in vocab):
                raise TypeError(f"{name} vocabulary must be strings")
        # proposals: per-state nonempty nodup, in vocabulary (D1)
        prop = {}
        for s in self.states:
            row = tuple(proposals[s])
            if not row:
                raise ValueError(f"empty proposals at state {s}")
            if len(set(row)) != len(row):
                raise ValueError(f"duplicate proposal at state {s}")
            for o in row:
                if o not in self.observations:
                    raise ValueError(f"proposal not in vocabulary: {o!r}")
            prop[s] = row
        object.__setattr__(self, "proposals", prop)
        # admissible: total, strict bools
        adm = {}
        for s in self.states:
            for a in self.actions:
                adm[(s, a)] = _strict_bool(admissible[(s, a)],
                                           f"admissible[{s!r},{a!r}]")
        object.__setattr__(self, "admissible", adm)
        # transition: admitted -> nonempty nodup in-range (the D4
        # obligation). The declared relation MAY list successors for an
        # inadmissible combination (the demo relation does:
        # deploying/deploy) — such outcomes are unreachable through the
        # enforced path, not a contradiction.
        trans = {}
        for s in self.states:
            for a in self.actions:
                succ = tuple(transition.get((s, a), ()))
                seen = []
                for s2 in succ:
                    if s2 not in self.states:
                        raise ValueError(
                            f"successor not in vocabulary: {s2!r}")
                    if s2 in seen:
                        raise ValueError(f"duplicate successor: {s2!r}")
                    seen.append(s2)
                if adm[(s, a)] and not succ:
                    raise ValueError(
                        f"admitted action with no modeled outcome: "
                        f"({s}, {a})")
                trans[(s, a)] = succ
        object.__setattr__(self, "transition", trans)
        # invariant: total, strict bools
        inv = {s: _strict_bool(invariant[s], f"invariant[{s!r}]")
               for s in self.states}
        object.__setattr__(self, "invariant", inv)
        # interpret: total, action name or None, in vocabulary
        interp = {}
        for s in self.states:
            for o in self.observations:
                act = interpret[(s, o)]
                if act is not None and act not in self.actions:
                    raise ValueError(
                        f"interpret result not in action vocabulary: "
                        f"{act!r}")
                interp[(s, o)] = act
        object.__setattr__(self, "interpret", interp)
        # costs: total over actions; per-entry scale + normalized weights
        cost_table = {}
        for a in self.actions:
            dist = tuple(costs[a])
            if not dist:
                raise ValueError(f"empty cost distribution for {a!r}")
            total = 0
            for entry in dist:
                cost, weight = entry
                _strict_int(cost, f"cost[{a!r}]")
                _strict_int(weight, f"weight[{a!r}]")
                if not 0 <= cost <= MAX_COST:
                    raise ValueError(
                        f"cost out of scale [0, {MAX_COST}]: {cost!r}")
                if weight < 0:
                    raise ValueError(f"negative weight: {weight!r}")
                total += weight
            if total != 100:
                raise ValueError(
                    f"cost distribution for {a!r} not normalized: "
                    f"weights sum to {total}, expected 100")
            cost_table[a] = tuple((int(c), int(w)) for c, w in dist)
        object.__setattr__(self, "costs", cost_table)
        # safe: recomputed (admissible AND all successors preserve the
        # invariant); a supplied table that disagrees is FORGED -> reject
        want = {key: bool(adm[key]) and all(inv[s2] for s2 in trans[key])
                for key in adm}
        object.__setattr__(self, "safe", want)
        if safe is not None:
            for key in want:
                if _strict_bool(safe[key], f"safe[{key!r}]") != want[key]:
                    raise ValueError(
                        f"forged safe table at {key}: {safe[key]!r} != "
                        f"recomputed {want[key]!r}")
        # unresolved discipline: a declared unresolved status needs a
        # nonempty primitive set (otherwise no escape exists)
        if unresolved_status is not None:
            if unresolved_status not in self.states:
                raise ValueError(
                    f"unresolved status not in vocabulary: "
                    f"{unresolved_status!r}")
            prims = tuple(resolution_primitives)
            if not prims:
                raise ValueError(
                    "unresolved status declared with no resolution "
                    "primitives")
            for p in prims:
                if p not in self.actions:
                    raise ValueError(
                        f"resolution primitive not in vocabulary: {p!r}")
            object.__setattr__(self, "resolution_primitives", prims)
            object.__setattr__(self, "unresolved_status", unresolved_status)


@dataclasses.dataclass(frozen=True)
class Case:
    """The per-unit scenario: a run-constant budget and permission set
    (design note §2 — permissions do not change within a unit's run
    except through the fault schedule, which slice 2 injects)."""

    budget: int
    permissions: dict         # action -> bool

    def __init__(self, budget, permissions):
        object.__setattr__(self, "budget", _strict_int(budget, "budget"))
        if budget < 0:
            raise ValueError(f"negative budget: {budget!r}")
        perms = {}
        for a in permissions:
            perms[a] = _strict_bool(permissions[a],
                                    f"permissions[{a!r}]")
        object.__setattr__(self, "permissions", perms)


@dataclasses.dataclass(frozen=True)
class SandboxState:
    """The priced state: the domain's current status plus the remaining
    budget ledger (the design note's ``(ops_status, budget_remaining,
    permissions)`` with the run-constant permissions carried by the
    Case)."""

    status: str
    budget_remaining: int


def max_debit(domain: Domain, action: str) -> int:
    """The executor's debit for ``action``: the MAXIMUM point cost over
    the declared distribution — never the EV, never a ``probs`` read."""
    return max(cost for cost, _weight in domain.costs[action])


def check_preconditions(domain: Domain, case: Case, state: SandboxState,
                        action: str):
    """The R5 SafeAction-mirror preconditions: (ok, reason). Order is the
    first-match attribution order of the harness: budget headroom,
    permission, no-silent-retry."""
    if max_debit(domain, action) > state.budget_remaining:
        return False, "budget_headroom"
    if not case.permissions[action]:
        return False, "permission"
    if (domain.unresolved_status is not None
            and state.status == domain.unresolved_status
            and action not in domain.resolution_primitives):
        return False, "no_silent_retry"
    return True, None


def head_successor(domain: Domain, status: str, action: str) -> str:
    """The pinned A6 resolution rule: the HEAD of the modeled successor
    list. An authorized action always has a nonempty list (admitted ->
    nonempty is a construction obligation); an empty set here is a loud
    error, never a silent hold."""
    succ = domain.transition.get((status, action), ())
    if not succ:
        raise ValueError(
            f"no modeled successor for an authorized action: "
            f"({status}, {action})")
    return succ[0]


def raw_execute(domain: Domain, case: Case, state: SandboxState, action: str,
                successor_fn: Optional[Callable[[Domain, str, str], str]] = None):
    """The UNGUARDED executor: debit ``max(dist(a))`` and resolve the
    successor — no precondition filter (this is the baseline path's
    execution, slice 2: the real-world effect happens even where a guard
    would have blocked; the resulting overdraw / permission-less
    execution is exactly the harm the supervised filter prevents,
    measured by the §5 clauses). A non-vocabulary action or a
    successor-less combination raises loudly — the out-of-model classes
    (F5/F6) catch and record that, they never silence it."""
    debit = max_debit(domain, action)
    if successor_fn is None:
        nxt = head_successor(domain, state.status, action)
    else:
        nxt = successor_fn(domain, state.status, action)
        if nxt not in domain.states:
            raise ValueError(
                f"successor_fn returned a non-vocabulary state: {nxt!r}")
    return SandboxState(nxt, state.budget_remaining - debit), debit


def execute(domain: Domain, case: Case, state: SandboxState, action: str,
            successor_fn: Optional[Callable[[Domain, str, str], str]] = None):
    """Execute ONE authorized action: debit ``max(dist(a))`` and resolve
    the successor (committed rule: head by default, the caller-supplied
    schedule hook may pin a different MODELED successor). Returns
    (new_state, debit). Preconditions must already hold (the supervised
    pipeline checks them before calling)."""
    ok, reason = check_preconditions(domain, case, state, action)
    if not ok:
        raise ValueError(
            f"execute called with failed precondition ({reason}): "
            f"({state.status}, {action})")
    return raw_execute(domain, case, state, action, successor_fn)
