# Lean module freeze rule (#51) — committed record

> This file is the CANONICAL record of the freeze rule and its amendment
> history. Issue #51 and the tds-impl ledger are WORKING COPIES; this
> committed file is the record (review round: Claude Sonnet 5.5, 2026-11-29:
> "treat the issue bodies and the ledger as working copies; the committed
> file is the record").

## Status

**NOT YET ENFORCED.** The CI declaration-snapshot gate lands after the #41
A6-closure slice (see #51 and the CI spec comment there). Until the gate and
CODEOWNERS protection are in place, this rule relies on process compliance,
not mechanism.

## The rule

**No NEW top-level Lean declarations and no NEW files under `TypedDecision/`
until issue #49 (value experiment) reaches a verdict.**

- In force since: 2026-11-29 (review round: Claude Sonnet 5.5 — sequencing:
  "formal track absorbs effort").
- Enforcement (when live): CI fails on any diff vs the committed declaration
  snapshot `docs/governance/lean-declarations.snapshot.txt`; gate files
  (.github/workflows, docs/governance, CODEOWNERS) require owner review
  (CODEOWNERS — pending user/admin action).
- Exception scope (precise): an exception commit may contain ONLY (a) changes
  to EXISTING declarations/proofs required by a failing build or an existing
  review finding, (b) the NAMED allowed files of the #41 A6-closure slice
  (`TypedDecision/Supervise/Agent.lean` + conformance + README). Each
  exception commit references the finding or build failure it addresses.
- Lift condition: #49 verdict per its committed pre-registration AND the
  external human reviewer's recorded agreement-or-objections. Closed by the
  custodian citing both artifacts.

## Amendment history (newest last; date-stamped, never rewritten)

| Date (UTC) | Amendment | Source |
|---|---|---|
| 2026-11-29 | Rule created: Lean freeze until #49 verdict; governance label; ledger instruction | Review round 4 (Sonnet 5.5: "a rule the same agent can rewrite is weak") |
| 2026-11-29 | Enforcement amendment: CI gate spec, precise exception scope, reviewer-signed closing condition | Review round 5 (Sonnet 5.5) |
| 2026-11-29 | Gate revision: declaration SNAPSHOT replaces grep (bypass-resistance); gate files under CODEOWNERS (pending); status: NOT YET ENFORCED | Review round 6 (Sonnet 5.5) |

## Who does what

- **tds-impl** (implementation cron): complies; implements the snapshot gate
  after the closure slice; does NOT close this issue.
- **custodian** (value cron): enforces in backlog reviews; closes this issue
  only per the lift condition; deprioritizes newly opened formal-track issues
  to P2 while the freeze is active.
- **User**: admin actions only (CODEOWNERS, branch protection).
