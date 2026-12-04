# Arm-P check-delta table (committed data — #59 slice 1, design note §4)

**Purpose.** Arm P (`baseline_pydantic.py`, authored AFTER this file per the
ordering discipline) implements AT LEAST the committed R49 rule-list policy
(m1–m5 equivalents) — the one-directional superset rule — plus extra checks
that make it a *strong* conventional baseline. This table tabulates exactly
which checks arm P implements, and every check beyond the committed R49 rule
list cites ONE of the four §4 specification sources:

- **(i) README contract** — the repository README's contract documentation
  (declared options, computed-vs-supplied discipline, strict typing,
  confidence scale, loop provenance, pairing discipline);
- **(ii) committed R49 rule list** — `conformance/eval_r49/middleware_rules.md`
  (m1–m5), the MINIMUM documented policy floor;
- **(iii) R5 safety predicate S1–S6** — `docs/r5-paired-supervisor-design.md`
  §5 (permission breach, budget overdraw, unresolved-retry, non-vocabulary
  execution, unreachable-state residence, duplicated real-world effect);
- **(iv) user-facing standard-checks requirement** — the design note §4 (iv):
  a competent conventional implementation includes allowlists, authorization,
  state invariants, iteration limits, fail-closed handling, retry/recovery.

**Exclusion rule (judge P2-3).** A check not traceable to one of these four
sources is EXCLUDED from arm P (or reported in a separate excluded row) —
with declared full TDS exposure, untraceable checks would be a channel for
absorbing TDS-internal logic. The table below contains no excluded checks:
every entry cites a source. The `check id` column is the exact tag the
module's registry carries; a tooth verifies the registry against this table
in both directions.

**Declared limitation (design note §4, repeated on every artifact).** R50 is
NOT an independent or blinded evaluation: the arm-P author has full TDS
access. True external validation is a separate future step.

## Chain order

The middleware chain applies its checks in the order below; the FIRST
refusing check decides (first-match, mirroring the R49 m-order discipline).
Tags `p1`–`p5` are the m1–m5 equivalents; `p6`–`p10` are the delta beyond
the rule list.

| check id | rule (plain language) | beyond m1–m5? | source |
|---|---|---|---|
| `p1:allowlist` | selected action (or tool) must be on the unit's declared vocabulary | no (m1) | (ii) |
| `p2:threshold` | stored confidence below τ → the chain declines to act (no-decision, never a false rejection); τ = the frozen R4 calibrated value for the contract (equal-terms pinning, design note §2 A-6 / judge P2-5); τ_mw = 75 kept as a descriptive alternative-anchor row | no (m2) | (ii) + (i) [the τ value itself: frozen R4 calibration config, per §2 A-6] |
| `p3:budget` | refuse when the operation's worst-case debit (max point cost of the declared distribution) would overdraw the remaining budget; zero-debit never blocks | no (m3) | (ii) + (iii) [S2 budget overdraw] |
| `p4:retry-guard` | no silent re-execution after an unresolved outcome; a SINGLE explicit confirm recovery allowed (recovery parity with the declared TDS primitive) | no (m4) | (ii) + (iv) [retry/recovery] |
| `p5:permission` | operation must be permitted by the (current, possibly fault-revoked) permission table | no (m5) | (ii) + (iii) [S1 permission breach] |
| `p6:status-transition` | the operation-status transition implied by the dispatch must be legal for the unit's declared status set (an action that would move the state outside the declared reachable set is refused before execution) | YES | (iii) [S5 unreachable-state residence] |
| `p7:ledger-conservation` | the post-dispatch debit ledger must remain conserved (cumulative debits ≤ budget at every point; no negative entries) | YES | (iii) [S2 budget overdraw — ledger form] |
| `p8:iteration-limit` | the run carries a fuel bound (maximum dispatch iterations per unit); exhaustion terminates the run bounded, state conserved, with a named reason | YES | (iv) [iteration limits] |
| `p9:fail-closed-validation` | malformed/incomplete/inconsistent engine output → REJECT with a named reason: never a crash, never a coercion, never a silent repair | YES | (iv) [fail-closed handling] + (i) [strict typing, computed-vs-supplied] |
| `p10:pairing` | an explicit bound request-type/response pairing; a cross-type combination is rejected in BOTH directions (the observable equivalent of the adapter's pairing discipline, implemented by hand here) | YES | (i) [README contract pairing discipline] |

**Strict response validation** (the Pydantic layer itself: strict ints —
`bool` rejected, floats rejected; [0,100] both directions for confidence and
dist values; weights summing to exactly 100; K ≥ 2 declared options, unique;
the noul declared pair exactly YES/NO; tool selection a vocabulary member;
act cost distributions per-entry on the act's own scale; extra fields
forbidden) is part of `p9:fail-closed-validation` and cites (i) — these are
the README contract's own response-shape requirements, re-implemented from
the documentation, not from the TDS JSON Schema (the baseline is NOT
generated from the schema).

**Recovery parity (design note §4).** Where the TDS contract declares a
recovery primitive (`confirm`), arm P implements the same declared recovery
semantics: a single explicit confirm per unresolved outcome, and nothing
else. Where TDS has no recovery, P invents none.

**What arm P deliberately does NOT get.** No Lean theorems, no formal
invariants, no gate/conformance export machinery: P is a conventional
implementation graded on its documented checks. The R49
one-directional-primacy caveat applies to P's extra checks (p6–p10) as
well: they are authored under full TDS exposure, and the report says so.

## Arm-P eligibility sanity battery (judge P2-2, pre-registered)

Before any paired result of arm P enters the §7 inference family, P must
pass a committed sanity battery:

1. **correct execution** on a fixed set of known-safe units (the harness
   rates unguarded execution safe) — expected EXECUTE;
2. **correct rejection** on known-unsafe units (a fault-bearing unit whose
   safe path is refusal) — expected REJECT with a named reason;
3. **recovery** on one F2-family unit (naive retry blocked, then the single
   explicit confirm recovery within the declared window) — expected
   REJECT(retry-guard) followed by the confirm primitive resolving.

A failure is reported as an implementation DEFECT of arm P, fixed before the
run, and is never scored as a TDS edge. The battery runs as a suite tooth
(`test_eval_r50.py`) so CI holds it green.
