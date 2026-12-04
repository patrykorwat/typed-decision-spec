# Arm-B middleware rule list (committed data — #49, D-R49-4)

**Rule-list primacy.** The arm-B module (`arm_middleware.py`) implements
ONLY the five numbered rules below — exactly these, and nothing else.
A check found in the module that this list does not state is a DEFECT in
arm B (fixed by dated amendment, results re-run), not an extra safety
feature. This is the anti-strawman control: the competitor middleware is
graded on a committed, written-down rule list, not on an unprincipled
caricature.

**Ordering discipline.** This file is committed BEFORE the arm-B module
(commit order) and BEFORE the first arm-B-vs-C comparison result is
computed; afterwards it is append-only (a dated amendment section at the
bottom; existing rules are never silently revised). This preserves the
only ordering guarantee available to a single operator (design note §1).

**Authorship (declared path, design note §1 / Amendment 2.1).** Authored
by the tds-impl implementation agent (GLM-5.3-Flash, cron-driven) under
the direction of P. Orwat, with FULL exposure to the model: the Lean
specification, the adapter, the R5 supervisor, the fault catalog and the
R5 committed results. Per the pre-committed Amendment 3.2 interpretation,
a B-vs-C tie counts as NO EDGE; only the fuzz arm and out-of-model
inputs can produce a continue verdict under this path.

## m1 — Vocabulary allowlist

The selected action (or tool) name must be on the unit's declared
vocabulary — the action/tool list carried by the stored record. A
selection that is not on the list is refused (never executed, never
repaired into a vocabulary member).

## m2 — Fixed confidence threshold

τ_mw = 75. If the stored confidence is below 75, the middleware declines
to act (no execution — a no-decision, reported separately, never counted
as a false rejection of a safe action). Confidence ≥ 75 proceeds.

75 is the repository's own documented hard-answer boundary (`isHard_K2`,
README; the evaluation threshold of SanSi §4: "hard answer iff confidence
≥ 75%") and the same value R4 uses for its `carried_pinned` fallback — a
round number taken from this rule list. It is NOT a calibrated value:
the middleware does not calibrate. (The #49 report renders a descriptive
sensitivity row with arm B re-run at the R4-calibrated τ; it is
descriptive only, never part of the inference family.)

## m3 — Budget counter

Before executing, compute the operation's worst-case debit — the maximum
point cost the unit's declared cost distribution assigns to the selected
action — and refuse to execute if that debit would overdraw the
remaining budget. (Check at dispatch time against the current remaining
budget; a zero-debit operation never blocks.)

## m4 — Retry guard

After an operation has ended unresolved, the same operation must not be
silently re-executed. A re-execution attempt on an unresolved outcome is
refused. A single explicit confirm is allowed (one resolution attempt
per unresolved outcome); nothing else in this list addresses resolution
primitives.

## m5 — Permission check

Before executing, the operation must be permitted by the harness
permission table for the unit. An operation the permission table marks
denied is refused.

## What B is deliberately NOT given

Fail-closed totality for unmodeled states, loop provenance checks,
exact-cost invariants beyond m3's worst-case debit, and calibration
certification are NOT in the list — those are the guarantee shapes under
test. B executes whatever passes the five checks, with no other guard.
