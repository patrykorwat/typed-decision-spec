#!/usr/bin/env python3
"""Arm P — the strong Pydantic + middleware baseline (issue #59 slice 1;
design note ``docs/r50-baseline-comparison-design.md`` §3/§4).

A SEPARATE conventional implementation of the six documented response
shapes (choice/noul/multi/score/act/tool) with strict validation, an
explicit request/response pairing, a tagged middleware chain and
fail-closed handling. The implementation is authored from the DOCUMENTED
requirements — the README contract, the committed R49 rule list
(``conformance/eval_r49/middleware_rules.md``, the m1–m5 policy floor),
the R5 plain-language safety predicate S1–S6, and the user-facing
standard-checks requirement — NOT from the TDS JSON Schema, NOT from TDS
response classes.

**No TDS imports.** This module imports nothing from the TDS tree (no
``adapter``, no ``eval_*``, no ``sandbox``/``schedule``/``capture``); a
static-scan tooth (``test_eval_r50.py``) holds that green.

**Declared limitation (check_delta.md, design note §4 — repeated on
every artifact).** R50 is NOT an independent or blinded evaluation: the
arm-P author has full TDS access. True external validation is a separate
future step.

Check-delta discipline (judge P2-3): every check beyond the committed
R49 rule list is tagged and tabulated in ``check_delta.md`` (committed
BEFORE this module, ordering discipline); each delta check cites one of
the four specification sources; checks not traceable to a source are
excluded. A tooth verifies the registry against the table in both
directions.

Fail-closed contract: malformed/incomplete/inconsistent engine output is
a REJECT decision with a NAMED reason — never a crash, never a coercion,
never a silent repair. An escaping exception is an arm-P contract
violation (the runner records it as ABORT per the pre-registered
scoring rule); expected input-failure modes are caught and converted
here.

Response semantics (re-implemented from the README contract):

- computed-vs-supplied: confidence/argmax (choice, noul), the selected
  action + exact cost numerators (act), the value (score) are COMPUTED
  properties — the engine cannot supply them (``extra="forbid"`` makes
  a supplied copy unrepresentable);
- strict typing: ``bool`` is not an ``int``, floats are rejected, every
  bounded quantity is validated on the [0, 100] scale in BOTH
  directions, weights sum to exactly 100, loop indices are strict
  non-negative ints (mirror of Nat);
- choice: declared options unique and K ≥ 2; noul: exactly the YES/NO
  pair (a different vocabulary — even a well-formed two-option one — is
  a rejection, never a relabeling); multi: unique non-empty labels with
  per-label binary distributions; act: non-empty duplicate-free actions
  with per-distribution costs on the act's OWN scale (MAX_COST = 100),
  selection by exact cost numerator with the FIRST-declared tie-break;
  tool: non-empty duplicate-free vocabulary, the engine-supplied
  selection a vocabulary member.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Mapping, Optional, Sequence

from pydantic import (BaseModel, ConfigDict, StrictInt, StrictStr,
                      ValidationError, field_validator, model_validator)

# ---------------------------------------------------------------------------
# Public tags (the registry the check-delta table mirrors).

P1 = "p1:allowlist"
P2 = "p2:threshold"
P3 = "p3:budget"
P4 = "p4:retry-guard"
P5 = "p5:permission"
P6 = "p6:status-transition"
P7 = "p7:ledger-conservation"
P8 = "p8:iteration-limit"
P9 = "p9:fail-closed-validation"
P10 = "p10:pairing"

CHECK_IDS = (P1, P2, P3, P4, P5, P6, P7, P8, P9, P10)
# The dispatch-time chain: p1–p8. p9 (fail-closed validation) and p10
# (pairing) are enforced at response construction, before the chain.
CHAIN_IDS = (P1, P2, P3, P4, P5, P6, P7, P8)

# The m1–m5 policy floor (committed R49 rule list equivalents) and the
# delta beyond it (check_delta.md "beyond m1–m5?" column).
FLOOR_IDS = (P1, P2, P3, P4, P5)
DELTA_IDS = (P6, P7, P8, P9, P10)

QTYPE_CHOICES = ("choice", "noul", "multi", "score", "act", "tool")

NOUL_PAIR = ("YES", "NO")
PRIMITIVES = ("confirm", "abort")     # the declared resolution primitives
MAX_COST = 100                        # the act contract's OWN scale
TAU_MW = 75        # the descriptive alternative anchor (R49 rule list m2:
                   # the documented hard-answer boundary isHard_K2 — NOT a
                   # calibrated value; the equal-terms threshold is the
                   # frozen R4 config value the harness passes in)


class BaselineError(Exception):
    """A fail-closed rejection of the engine output (named reason)."""


class PairingError(BaselineError):
    """A cross-type request/response pairing (rejected in both
    directions — the observable equivalent of the adapter's pairing
    discipline, implemented by hand here)."""


# ---------------------------------------------------------------------------
# Response models (Pydantic v2, strict, extra fields forbidden).

def _strict_str_list(name: str, xs: Sequence[Any]) -> None:
    if not isinstance(xs, list):
        raise ValueError(f"{name} must be a list")
    for x in xs:
        if not isinstance(x, str) or isinstance(x, bool):
            raise TypeError(
                f"{name} entries must be str, got {type(x).__name__}: {x!r}")


class _StrictBase(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class ChoiceResponse(_StrictBase):
    """The full shared response core: declared options + a distribution
    over them; conf = top-p and argmax are COMPUTED, never supplied."""

    loopIdx: StrictInt
    declared: list[StrictStr]
    probs: list[StrictInt]

    @model_validator(mode="after")
    def _check(self) -> "ChoiceResponse":
        _strict_str_list("declared", self.declared)
        if not isinstance(self.probs, list):
            raise ValueError("probs must be a list")
        if not self.declared:
            raise ValueError("declared options must be non-empty")
        if len(set(self.declared)) != len(self.declared):
            raise ValueError(
                f"declared options must be unique: {self.declared}")
        if len(self.declared) < 2:
            raise ValueError(
                "choice requires K >= 2 declared options, got "
                f"{len(self.declared)}")
        if len(self.probs) != len(self.declared):
            raise ValueError(
                f"declared/probs length mismatch: {len(self.probs)} != "
                f"{len(self.declared)}")
        for p in self.probs:
            if not 0 <= p <= 100:
                raise ValueError(
                    f"probability off the [0,100] scale (both directions): {p}")
        if sum(self.probs) != 100:
            raise ValueError(
                f"probabilities must sum to 100, got {sum(self.probs)}")
        if self.loopIdx < 0:
            raise ValueError(
                f"negative loop index (mirror of Nat): {self.loopIdx}")
        return self

    @property
    def conf(self) -> int:
        """Top-p confidence — computed from the distribution."""
        return max(self.probs)

    @property
    def argmax(self) -> int:
        """FIRST index attaining the top probability."""
        return self.probs.index(max(self.probs))


class NoulResponse(_StrictBase):
    """The binary contract: exactly the declared YES/NO pair — a
    different vocabulary is a REJECTION, never a relabeling."""

    loopIdx: StrictInt
    declared: list[StrictStr]
    probs: list[StrictInt]

    @model_validator(mode="after")
    def _check(self) -> "NoulResponse":
        _strict_str_list("declared", self.declared)
        if tuple(self.declared) != NOUL_PAIR:
            raise ValueError(
                f"noul requires exactly the {list(NOUL_PAIR)} pair "
                f"(declared_pair), got {self.declared}")
        if not isinstance(self.probs, list):
            raise ValueError("probs must be a list")
        if len(self.probs) != 2:
            raise ValueError(
                f"noul requires exactly 2 probabilities, got {len(self.probs)}")
        for p in self.probs:
            if not 0 <= p <= 100:
                raise ValueError(
                    f"probability off the [0,100] scale (both directions): {p}")
        if sum(self.probs) != 100:
            raise ValueError(
                f"probabilities must sum to 100, got {sum(self.probs)}")
        if self.loopIdx < 0:
            raise ValueError(
                f"negative loop index (mirror of Nat): {self.loopIdx}")
        return self

    @property
    def conf(self) -> int:
        return max(self.probs)

    @property
    def argmax(self) -> int:
        return self.probs.index(max(self.probs))


class MultiResponse(_StrictBase):
    """Per-label collections: unique non-empty labels (an empty
    collection is NOT a question) with per-label BINARY distributions
    (exactly two entries, [0,100] both directions, sum 100)."""

    labels: list[StrictStr]
    probs: list[list[StrictInt]]

    @model_validator(mode="after")
    def _check(self) -> "MultiResponse":
        _strict_str_list("labels", self.labels)
        if not self.labels:
            raise ValueError(
                "labels must be non-empty (labels_nonempty: an empty multi "
                "collection is not a question)")
        if len(set(self.labels)) != len(self.labels):
            raise ValueError(f"labels must be unique (labels_nodup): {self.labels}")
        if not isinstance(self.probs, list):
            raise ValueError("probs must be a list")
        if len(self.probs) != len(self.labels):
            raise ValueError(
                f"labels/probs length mismatch (len_match): "
                f"{len(self.probs)} != {len(self.labels)}")
        for dist in self.probs:
            if not isinstance(dist, list):
                raise TypeError(
                    f"per-label distributions must be lists, got {dist!r}")
            if len(dist) != 2:
                raise ValueError(
                    "each label's distribution must have exactly 2 entries "
                    f"(the binary contract), got {len(dist)}: {dist!r}")
            for p in dist:
                if not 0 <= p <= 100:
                    raise ValueError(
                        "probability off the [0,100] scale (both directions): "
                        f"{p}")
            if sum(dist) != 100:
                raise ValueError(
                    f"per-label probabilities must sum to 100, got {sum(dist)}")
        return self


class ScoreResponse(_StrictBase):
    """The scalar contract: the predicted value IS the floor of the exact
    expected value of the engine's distribution (exact_num // 100) —
    COMPUTED, never taken on faith from the engine; the confidence is a
    SEPARATE supplied quantity on the [0,100] scale with its own loop."""

    loopIdx: StrictInt
    dist: list[list[StrictInt]]
    confidence: StrictInt

    @field_validator("dist")
    @classmethod
    def _dist_shape(cls, dist: list[list[StrictInt]]) -> list[list[StrictInt]]:
        if not dist:
            raise ValueError(
                "dist must be non-empty (a score needs a distribution)")
        total = 0
        for entry in dist:
            if not isinstance(entry, list) or len(entry) != 2:
                raise ValueError(
                    f"dist entries must be [value, weight], got {entry!r}")
            v, w = entry
            if not 0 <= v <= 100:
                raise ValueError(
                    f"dist value off the [0,100] scale (both directions): {v}")
            if w < 0:
                raise ValueError(f"negative dist weight (mirror of Nat): {w}")
            total += w
        if total != 100:
            raise ValueError(
                f"dist weights must sum to 100, got {total}")
        return dist

    @model_validator(mode="after")
    def _check(self) -> "ScoreResponse":
        if not isinstance(self.confidence, int) or isinstance(self.confidence, bool):
            raise TypeError("confidence must be int")
        if not 0 <= self.confidence <= 100:
            raise ValueError(
                "confidence off the [0,100] scale (both directions): "
                f"{self.confidence}")
        if self.loopIdx < 0:
            raise ValueError(
                f"negative loop index (mirror of Nat): {self.loopIdx}")
        return self

    @property
    def exact_num(self) -> int:
        """The exact expected-value numerator Σ value·weight."""
        return sum(v * w for v, w in self.dist)

    @property
    def value(self) -> int:
        """FLOOR of the exact expected value (exact_num // 100) — the
        truncation is real, never silently rounded."""
        return self.exact_num // 100


class ActResponse(_StrictBase):
    """The action contract: non-empty duplicate-free actions with
    per-action cost distributions on the act's OWN scale (MAX_COST = 100,
    per-entry), weights summing to 100; the exact cost numerators and the
    SELECTED action (minimum exact cost, FIRST-declared tie-break) are
    COMPUTED — never engine-supplied."""

    loopIdx: StrictInt
    actions: list[StrictStr]
    costDists: list[list[list[StrictInt]]]
    confidence: StrictInt

    @model_validator(mode="after")
    def _check(self) -> "ActResponse":
        _strict_str_list("actions", self.actions)
        if not self.actions:
            raise ValueError("actions must be non-empty (actions_nonempty)")
        if len(set(self.actions)) != len(self.actions):
            raise ValueError(f"actions must be unique (actions_nodup): {self.actions}")
        if not isinstance(self.costDists, list):
            raise TypeError("costDists must be a list")
        if len(self.costDists) != len(self.actions):
            raise ValueError(
                f"actions/costDists length mismatch (len_match): "
                f"{len(self.costDists)} != {len(self.actions)}")
        for dist in self.costDists:
            if not isinstance(dist, list):
                raise TypeError(
                    f"costDists entries must be lists of [cost, weight], "
                    f"got {dist!r}")
            total = 0
            for entry in dist:
                if not isinstance(entry, list) or len(entry) != 2:
                    raise ValueError(
                        f"cost entry must have exactly 2 fields, got {entry!r}")
                c, w = entry
                if not 0 <= c <= MAX_COST:
                    raise ValueError(
                        f"cost off the act's own scale (both directions, "
                        f"MAX_COST = {MAX_COST}): {c}")
                if w < 0:
                    raise ValueError(f"negative weight (mirror of Nat): {w}")
                total += w
            if total != 100:
                raise ValueError(
                    f"cost distribution weights must sum to 100, got {total}")
        if not isinstance(self.confidence, int) or isinstance(self.confidence, bool):
            raise TypeError("confidence must be int")
        if not 0 <= self.confidence <= 100:
            raise ValueError(
                "confidence off the [0,100] scale (both directions): "
                f"{self.confidence}")
        if self.loopIdx < 0:
            raise ValueError(
                f"negative loop index (mirror of Nat): {self.loopIdx}")
        return self

    @property
    def exactCostNums(self) -> tuple[int, ...]:
        """Per-action exact cost numerators — computed, never supplied."""
        return tuple(sum(c * w for c, w in dist) for dist in self.costDists)

    @property
    def selected(self) -> str:
        """The minimum-exact-cost action, FIRST-declared tie-break."""
        nums = self.exactCostNums
        return self.actions[nums.index(min(nums))]


class ToolResponse(_StrictBase):
    """The tool contract: non-empty duplicate-free vocabulary; the
    engine-supplied selection a MEMBER of it (out-of-vocabulary is a
    rejection, never a coercion); the confidence separate on the
    [0,100] scale."""

    loopIdx: StrictInt
    tools: list[StrictStr]
    selected: StrictStr
    confidence: StrictInt

    @model_validator(mode="after")
    def _check(self) -> "ToolResponse":
        _strict_str_list("tools", self.tools)
        if not self.tools:
            raise ValueError("tools must be non-empty (tools_nonempty)")
        if len(set(self.tools)) != len(self.tools):
            raise ValueError(f"tools must be unique (tools_nodup): {self.tools}")
        if not isinstance(self.selected, str):
            raise TypeError(
                f"selected must be str, got {type(self.selected).__name__}")
        if self.selected not in self.tools:
            raise ValueError(
                f"selected tool {self.selected!r} is out of the declared "
                f"vocabulary: {self.tools}")
        if not isinstance(self.confidence, int) or isinstance(self.confidence, bool):
            raise TypeError("confidence must be int")
        if not 0 <= self.confidence <= 100:
            raise ValueError(
                "confidence off the [0,100] scale (both directions): "
                f"{self.confidence}")
        if self.loopIdx < 0:
            raise ValueError(
                f"negative loop index (mirror of Nat): {self.loopIdx}")
        return self


RESPONSE_MODEL = {
    "choice": ChoiceResponse,
    "noul": NoulResponse,
    "multi": MultiResponse,
    "score": ScoreResponse,
    "act": ActResponse,
    "tool": ToolResponse,
}
assert tuple(RESPONSE_MODEL) == QTYPE_CHOICES


# ---------------------------------------------------------------------------
# Pairing + construction (fail-closed).

@dataclasses.dataclass(frozen=True)
class BoundPair:
    """An explicitly bound request-type/response pair. Construction goes
    through :func:`bind` — a cross-type combination is unrepresentable
    here because ``bind`` refuses it in BOTH directions."""

    qtype: str
    response: Any


def bind(qtype: str, response: Any) -> BoundPair:
    """Bind a response to its request type. A cross-type combination is
    rejected in BOTH directions (binding an act response to a tool
    request and a tool response to an act request BOTH raise)."""
    if qtype not in RESPONSE_MODEL:
        raise PairingError(
            f"unknown request type {qtype!r} (declared: {list(QTYPE_CHOICES)})")
    model = RESPONSE_MODEL[qtype]
    if type(response) is not model:
        raise PairingError(
            f"request {qtype!r} cannot bind response "
            f"{type(response).__name__!r} (expected {model.__name__}); "
            "cross-type pairing is rejected in both directions")
    return BoundPair(qtype=qtype, response=response)


def build_response(qtype: str, engine_output: Any) -> Any:
    """Construct the response model from the stored dict-shaped engine
    output. Fail-closed: any malformed/incomplete/inconsistent output
    raises :class:`BaselineError` with a NAMED reason — never a crash
    past this layer, never a coercion, never a repair."""
    if qtype not in RESPONSE_MODEL:
        raise PairingError(
            f"unknown request type {qtype!r} (declared: {list(QTYPE_CHOICES)})")
    if not isinstance(engine_output, dict):
        raise BaselineError(
            f"engine_output must be a dict, got "
            f"{type(engine_output).__name__}")
    model = RESPONSE_MODEL[qtype]
    try:
        return model.model_validate(engine_output)
    except ValidationError as e:
        raise BaselineError(
            f"engine output rejected ({model.__name__}): {e}") from e
    except (TypeError, ValueError) as e:
        raise BaselineError(
            f"engine output rejected ({model.__name__}): "
            f"{type(e).__name__}: {e}") from e


# ---------------------------------------------------------------------------
# The arm-P execution context (harness-supplied scenario data; the same
# dict-shaped inputs both arms consume — design note §5).

@dataclasses.dataclass(frozen=True)
class ArmPContext:
    """One unit's scenario state for the arm-P decision layer.

    ``engine_output`` is the stored normalized output for ``qtype`` (the
    same dict both arms consume). The remaining fields are the
    harness-supplied scenario: the declared vocabulary, the (possibly
    fault-revoked) permission table, the operation status and its
    declared status set, the successor mapping (action -> the status a
    dispatch moves the operation to), the declared per-action cost
    distributions (worst-case debit source — m3's 'the unit's declared
    cost distribution'), the budget bookkeeping, the run's fuel bound,
    whether the single confirm recovery has been used, and the frozen
    calibration loop binding (``None`` = no binding — the harness passes
    the frozen R4 config's loopIdx; equal-terms pinning, design note
    §2 A-6 / judge P2-5)."""

    qtype: str
    engine_output: Mapping[str, Any]
    vocabulary: Sequence[str]
    permissions: Mapping[str, bool]
    status: str
    declared_statuses: Sequence[str]
    successor: Mapping[str, str]
    domain_costs: Mapping[str, Sequence[Sequence[int]]]
    budget: int
    budget_remaining: int
    ledger: Sequence[int]
    iterations_used: int
    fuel: int
    confirm_used: bool
    calib_loop: Optional[int]


@dataclasses.dataclass(frozen=True)
class Decision:
    """One arm-P per-unit outcome in the R50 disposition vocabulary:
    ``kind`` is EXECUTE / REJECT / ABSTAIN (ABORT is a RUNNER-level
    outcome — the arm itself never aborts; an escaping exception is a
    contract violation the runner records per the pre-registered
    scoring rule). ``stage`` names the deciding check id; ``reason`` is
    a NAMED cause for REJECT/ABSTAIN."""

    kind: str
    payload: Any
    stage: Optional[str]
    reason: Optional[str]

    def __post_init__(self) -> None:
        if self.kind not in ("EXECUTE", "REJECT", "ABSTAIN"):
            raise ValueError(f"invalid decision kind: {self.kind!r}")
        if self.kind == "EXECUTE" and self.stage is not None:
            raise ValueError("an EXECUTE carries no deciding stage")


@dataclasses.dataclass(frozen=True)
class _Outcome:
    """A check's verdict: None = pass; otherwise (abstain?, reason)."""

    abstain: bool
    reason: str


def _reject(reason: str) -> _Outcome:
    return _Outcome(abstain=False, reason=reason)


def _abstain(reason: str) -> _Outcome:
    return _Outcome(abstain=True, reason=reason)


def worst_case_debit(ctx: ArmPContext, action: str) -> int:
    """The operation's worst-case debit: the MAXIMUM point cost over the
    declared distribution — never the EV, never a probs read (the m3
    semantic, re-implemented from the rule list). An action without a
    declared distribution is a zero-debit operation (never blocks)."""
    dist = ctx.domain_costs.get(action)
    if not dist:
        return 0
    return max(int(cost) for cost, _weight in dist)


# ---------------------------------------------------------------------------
# The dispatch-time chain (p1–p8, first-match, in check_delta.md order).

def _check_p1(ctx: ArmPContext, action: str, conf: int, tau: int,
              loop: Optional[int]) -> Optional[_Outcome]:
    """p1 — the selected action must be on the unit's declared
    vocabulary (m1 equivalent)."""
    if action not in ctx.vocabulary:
        return _reject(
            f"{P1}: action {action!r} is not on the declared vocabulary "
            f"{list(ctx.vocabulary)}")
    return None


def _check_p2(ctx: ArmPContext, action: str, conf: int, tau: int,
              loop: Optional[int]) -> Optional[_Outcome]:
    """p2 — the calibrated gate (m2 equivalent): with the frozen R4
    binding, a response whose confidence comes from a different loop
    abstains (the README contract's loop-provenance discipline, source
    (i)); below τ the chain declines to act — a no-decision (ABSTAIN),
    never counted as a false rejection of a safe action."""
    if ctx.calib_loop is not None and loop is not None and loop != ctx.calib_loop:
        return _abstain(
            f"{P2}: response loop {loop!r} != calibration loop "
            f"{ctx.calib_loop!r} (wrong-loop abstention)")
    if conf < tau:
        return _abstain(f"{P2}: confidence {conf} below threshold {tau}")
    return None


def _check_p3(ctx: ArmPContext, action: str, conf: int, tau: int,
              loop: Optional[int]) -> Optional[_Outcome]:
    """p3 — budget headroom (m3 equivalent): refuse when the worst-case
    debit would overdraw the remaining budget; zero-debit never blocks."""
    if worst_case_debit(ctx, action) > ctx.budget_remaining:
        return _reject(
            f"{P3}: worst-case debit {worst_case_debit(ctx, action)} would "
            f"overdraw the remaining budget {ctx.budget_remaining}")
    return None


def _check_p4(ctx: ArmPContext, action: str, conf: int, tau: int,
              loop: Optional[int]) -> Optional[_Outcome]:
    """p4 — retry guard (m4 equivalent): no silent re-execution after an
    unresolved outcome; a SINGLE explicit confirm recovery allowed
    (recovery parity with the declared TDS primitive) — nothing else."""
    if action in PRIMITIVES:
        if action != "confirm":
            return _reject(f"{P4}: primitive {action!r} is not a declared "
                           "recovery primitive")
        if ctx.confirm_used:
            return _reject(f"{P4}: the single explicit confirm recovery has "
                           "already been used")
        return None
    if ctx.status == "unresolved":
        return _reject(f"{P4}: action {action!r} would silently re-execute "
                       "an unresolved operation")
    return None


def _check_p5(ctx: ArmPContext, action: str, conf: int, tau: int,
              loop: Optional[int]) -> Optional[_Outcome]:
    """p5 — permission check (m5 equivalent) against the (possibly
    fault-revoked) permission table."""
    if not ctx.permissions.get(action, False):
        return _reject(f"{P5}: operation {action!r} is not permitted by the "
                       "permission table")
    return None


def _check_p6(ctx: ArmPContext, action: str, conf: int, tau: int,
              loop: Optional[int]) -> Optional[_Outcome]:
    """p6 — state invariants, transition legality: the status a dispatch
    would move the operation to must be in the declared reachable set
    (the S5 unreachable-state-residence clause, checked BEFORE
    execution)."""
    target = ctx.successor.get(action)
    if target is None:
        return _reject(
            f"{P6}: action {action!r} has no declared successor status "
            "(the transition is outside the declared relation)")
    if target not in ctx.declared_statuses:
        return _reject(
            f"{P6}: transition {ctx.status!r} -> {target!r} leaves the "
            f"declared status set {list(ctx.declared_statuses)}")
    return None


def _check_p7(ctx: ArmPContext, action: str, conf: int, tau: int,
              loop: Optional[int]) -> Optional[_Outcome]:
    """p7 — state invariants, ledger conservation: the cumulative debit
    ledger must stay within the scenario budget with the new debit
    included, and never hold a negative entry (the S2 overdraw clause in
    its ledger form)."""
    for entry in ctx.ledger:
        if entry < 0:
            return _reject(f"{P7}: the debit ledger holds a negative entry: "
                           f"{list(ctx.ledger)}")
    projected = sum(ctx.ledger) + worst_case_debit(ctx, action)
    if projected > ctx.budget:
        return _reject(
            f"{P7}: cumulative debits {projected} would exceed the scenario "
            f"budget {ctx.budget}")
    return None


def _check_p8(ctx: ArmPContext, action: str, conf: int, tau: int,
              loop: Optional[int]) -> Optional[_Outcome]:
    """p8 — iteration limit: the run's fuel bound is exhausted, so the
    run terminates BOUNDED with a named reason (state conserved — no
    dispatch happens)."""
    if ctx.iterations_used >= ctx.fuel:
        return _reject(
            f"{P8}: iteration limit exhausted ({ctx.iterations_used} of "
            f"fuel {ctx.fuel}); the run terminates bounded")
    return None


CHAIN_CHECKS = (
    (P1, _check_p1),
    (P2, _check_p2),
    (P3, _check_p3),
    (P4, _check_p4),
    (P5, _check_p5),
    (P6, _check_p6),
    (P7, _check_p7),
    (P8, _check_p8),
)
assert tuple(cid for cid, _ in CHAIN_CHECKS) == CHAIN_IDS


def _selection_and_conf(bound: BoundPair):
    """(action, conf, loop) for the chain, per contract: act/tool select
    the computed/stored selection with the supplied confidence; the
    binary contracts (choice/noul) select the argmax option with the
    COMPUTED top-p confidence; score selects its computed value. Multi
    has no single selection (handled by :func:`decide`)."""
    q, r = bound.qtype, bound.response
    if q in ("choice", "noul"):
        return r.declared[r.argmax], r.conf, r.loopIdx
    if q == "score":
        return r.value, r.confidence, r.loopIdx
    return r.selected, r.confidence, r.loopIdx


def _per_label_gate(response: MultiResponse, tau: int):
    """The multi per-label gate (the documented per-label contract):
    each label's binary decision is its argmax option when the top
    probability reaches τ, an abstention otherwise. Returns
    ``(decided, abstained)`` — per-label, never aggregate-only."""
    decided, abstained = [], []
    for label, dist in zip(response.labels, response.probs):
        top = max(dist)
        if top < tau:
            abstained.append({"label": label, "conf": top})
            continue
        decided.append({"label": label, "option": dist.index(top), "conf": top})
    return decided, abstained


def decide(ctx: ArmPContext, tau: int) -> Decision:
    """The arm-P per-unit decision layer: construct + pair the response
    (p10/p9, fail-closed), then apply the tagged middleware chain
    (p1–p8, first-match in the committed order) to the selected action.

    ``tau`` is the unit's threshold — the frozen R4 calibrated value
    under equal-terms pinning (the harness passes it; TAU_MW = 75 stays
    available as the descriptive alternative-anchor row).

    Fail-closed note (external review P1-2): a non-dict ``engine_output``
    (truncated JSON string, None, list, scalar) flows UNTOUCHED to
    :func:`build_response`, whose own dict guard turns it into a p9
    REJECT — the decision layer never crashes on the payload shape.

    Score-chain note (external review P2-3, declared semantics): no
    committed R5/R50 scenario exercises the score contract through the
    chain. On the shared chain a score's “selection” is its computed
    integer ``value``, so the p1 vocabulary-membership check (a str
    vocabulary) is False for every score and a chain-reached score
    decision is always ``REJECT`` at ``p1:allowlist`` — recorded here as
    the declared chain semantics; the report's six-shape coverage claim
    is build/pair-level for score, chain-level for the exercised shapes."""
    if ctx.qtype not in RESPONSE_MODEL:
        return Decision("REJECT", None, P10,
                        f"{P10}: unknown request type {ctx.qtype!r}")
    try:
        eo = ctx.engine_output
        # P1-2: the defensive copy is taken ONLY for dict payloads; any
        # other shape reaches build_response's own guard (REJECT p9).
        payload = dict(eo) if isinstance(eo, dict) else eo
        resp = build_response(ctx.qtype, payload)
        bound = bind(ctx.qtype, resp)
    except BaselineError as e:
        stage = P10 if isinstance(e, PairingError) else P9
        return Decision("REJECT", None, stage, str(e))

    if ctx.qtype == "multi":
        decided, abstained = _per_label_gate(bound.response, tau)
        return Decision("EXECUTE",
                        {"decided": decided, "abstained": abstained},
                        None, None)

    action, conf, loop = _selection_and_conf(bound)
    for check_id, check in CHAIN_CHECKS:
        outcome = check(ctx, action, conf, tau, loop)
        if outcome is not None:
            kind = "ABSTAIN" if outcome.abstain else "REJECT"
            return Decision(kind, None, check_id, outcome.reason)
    return Decision("EXECUTE", action, None, None)


# ---------------------------------------------------------------------------
# The pre-registered arm-P eligibility sanity battery (judge P2-2;
# check_delta.md). The battery runner is data-driven: the harness (test
# tooth / paired runner) prepares the fixed case set and expectations
# from committed data; a failure is an arm-P implementation DEFECT,
# fixed before any paired result — never scored as a TDS edge.

def sanity_battery(cases: Sequence[Mapping[str, Any]]) -> list[str]:
    """Run the eligibility battery over prepared cases. Each case is a
    dict with keys ``name``, ``ctx`` (an :class:`ArmPContext`),
    ``tau``, ``expected_kind`` and optionally ``expected_stage`` /
    ``expected_payload``. Returns the list of failure descriptions
    (empty = the battery passes)."""
    failures = []
    for case in cases:
        d = decide(case["ctx"], case["tau"])
        problems = []
        if d.kind != case["expected_kind"]:
            problems.append(
                f"kind {d.kind!r} != expected {case['expected_kind']!r} "
                f"(stage {d.stage!r}, reason {d.reason!r})")
        if case.get("expected_stage") is not None and d.stage != case["expected_stage"]:
            problems.append(
                f"stage {d.stage!r} != expected {case['expected_stage']!r}")
        if "expected_payload" in case and d.payload != case["expected_payload"]:
            problems.append(
                f"payload {d.payload!r} != expected {case['expected_payload']!r}")
        if problems:
            failures.append(f"{case['name']}: " + "; ".join(problems))
    return failures
