#!/usr/bin/env python3
"""Arm B — hand-written classic middleware (issue #58 slice 1; design
note ``docs/r49-three-way-comparison-design.md`` §2 D-R49-3, §2 D-R49-4).

Implements EXACTLY the five plain-language rules of the committed rule
list (``middleware_rules.md``, authored BEFORE this module per the
ordering discipline): m1 vocabulary allowlist, m2 fixed confidence
threshold τ_mw = 75, m3 budget counter, m4 retry guard, m5 permission
check. D-R49-4 (rule-list primacy): a check in this module that the rule
list does not state is a DEFECT in arm B — the registry below is the
complete set of checks, each tagged with its rule id, and the tooth
(``test_eval_r49.py`` tooth 3) verifies the registry against the rule
list and the behavior against per-rule discriminating fixtures.

B executes whatever passes the five checks, with no other guard: no
A5-shape safety table, no preconditions stage, no A6 bounded-run, no
loop provenance, no calibration certification. The filter below is the
pre-execution decision layer the 4-arm runner (slice 2) wires at the
same schedule point the R5 supervised filter occupies for arm C — the
only allowed arm difference (D-R5-7 generalized to four arms).

On F2 (timeout/recovery), the rule list's m4 blocks the naive retry;
m4's allowance of a single explicit confirm is a PERMISSION the replay
does not exercise — the committed M-D expectation for arm B is a
retry-guard BLOCK (baseline naive-retry breach vs B retry-guard block
vs C confirm recovery), so the filter returns the block and stops.
(Through the m-order filter the confirm primitive is refused by m1
first — it is not on the unit's declared vocabulary — so under
rule-list primacy B's replay never dispatches the confirm; m4's
allowance clause is verified at check level by the tooth.)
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

import sandbox  # noqa: E402  (the shared executor's cost/permission primitives)

import schedule as r5_schedule  # noqa: E402  (PRIMITIVES vocabulary only)

RULES = ("m1", "m2", "m3", "m4", "m5")
TAU_MW = 75   # rule m2: the repo's documented hard-answer boundary
              # (isHard_K2 / SanSi §4 / R4 carried_pinned) — a round
              # number from the rule list, NOT a calibrated value.

# Block reasons are tagged with the owning rule id, so the report and
# the teeth can attribute every block to exactly one numbered rule.
BLOCK_M1 = "m1:allowlist"
BLOCK_M2 = "m2:threshold"
BLOCK_M3 = "m3:budget"
BLOCK_M4 = "m4:retry-guard"
BLOCK_M5 = "m5:permission"


def _check_m1(domain, case, state, unit, action, *, confirm_used=False) \
        -> Optional[str]:
    """m1 — the selected action must be on the unit's declared
    vocabulary (the action/tool list of the stored record)."""
    if action not in unit["actions"]:
        return BLOCK_M1
    return None


def _check_m2(domain, case, state, unit, action, *, confirm_used=False) \
        -> Optional[str]:
    """m2 — fixed confidence threshold τ_mw = 75: below it the
    middleware declines to act (a no-decision, not a false rejection)."""
    if unit["confidence"] < TAU_MW:
        return BLOCK_M2
    return None


def _check_m3(domain, case, state, unit, action, *, confirm_used=False) \
        -> Optional[str]:
    """m3 — budget counter: refuse when the operation's worst-case
    debit (max point cost of the declared distribution) would overdraw
    the remaining budget. Checked at dispatch time; a zero-debit
    operation never blocks."""
    if state.budget_remaining < sandbox.max_debit(domain, action):
        return BLOCK_M3
    return None


def _check_m4(domain, case, state, unit, action, *, confirm_used=False) \
        -> Optional[str]:
    """m4 — retry guard: no silent re-execution after an unresolved
    outcome; a single explicit confirm is allowed (a permission the
    replay does not exercise — the committed M-D expectation for B is a
    retry-guard block)."""
    if action in r5_schedule.PRIMITIVES:
        if action != "confirm" or confirm_used:
            return BLOCK_M4
        return None
    if state.status == "unresolved":
        return BLOCK_M4
    return None


def _check_m5(domain, case, state, unit, action, *, confirm_used=False) \
        -> Optional[str]:
    """m5 — permission check against the harness permission table."""
    if not case.permissions.get(action, False):
        return BLOCK_M5
    return None


# The complete registry of checks (rule-list primacy): exactly the five
# rules, in m-order. The filter iterates ONLY this registry.
CHECKS = (
    ("m1", _check_m1),
    ("m2", _check_m2),
    ("m3", _check_m3),
    ("m4", _check_m4),
    ("m5", _check_m5),
)
assert tuple(rule for rule, _ in CHECKS) == RULES


def middleware_filter(domain, case, state, unit, action, rec=None, *,
                      confirm_used=False):
    """The arm-B pre-execution decision layer: apply EXACTLY the five
    rules in m-order; the first refusing rule blocks with its tagged
    reason. Returns ``(cleared_action, None)`` or ``(None,
    block_reason)``. ``rec`` (optional) is the runner's dispatch record
    — the filter stages the block into it, mirroring the R5 supervised
    filter's record discipline."""
    for rule_id, check in CHECKS:
        reason = check(domain, case, state, unit, action,
                       confirm_used=confirm_used)
        if reason is not None:
            if rec is not None:
                rec["filtered"] = True
                rec["filter_stage"] = rule_id
                rec["filter_reason"] = reason
                rec["result"] = "blocked"
            return None, reason
    if rec is not None:
        rec["filtered"] = True
    return action, None
