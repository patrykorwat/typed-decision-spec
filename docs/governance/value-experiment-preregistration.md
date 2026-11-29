# Value experiment pre-registration (#49) — committed record

> Canonical record. Issue #49 and the tds-impl ledger are working copies;
> this file (committed BEFORE the first arm run, after the R2 dataset
> freeze) is the tamper-evident pre-registration. Amendments after the
> freeze are date-stamped APPENDED below, never rewritten in place.

## Decision rule (pre-committed)

- **Measurable edge** of the formal supervisor over a competent hand-written
  middleware (arm B), on paired stored outputs, out-of-model inputs and the
  fuzzing arm -> continue as formal infrastructure.
- **Interesting but no practical edge** -> keep as a RESEARCH/reference
  specification; no growth into a framework.
- **No error class handled better** even on a real model -> stop development.
- Sunk cost (hundreds of proved theorems, 316+ declarations) is explicitly
  NOT a criterion. A publishable reference specification is an acceptable
  terminal outcome, not a failure.

## Arms (four, fixed 2026-11-29)

- **A** — plain Pydantic + ordinary application rules (+ label-probability
  readout baseline per arXiv:2609.32160 B1; cheap generative cascade allowed,
  B2).
- **B** — hand-written classic middleware (allowlists, thresholds, budget
  counters, retry-guard). MUST NOT be a strawman.
- **B'** — TypedDecision contracts WITHOUT the supervisor (adapter + gates
  only). C vs B' = the supervisor's delta; B' vs A = the contracts' delta.
- **C** — TypedDecision + active supervisor.

## Fixed protocol properties

- **Paired replay**: the same stored raw model outputs through every arm;
  nondeterminism cannot decide the winner.
- **Out-of-model inputs**: fault catalog includes modes OUTSIDE the declared
  transition relation; "unsafe" is defined by the HARNESS in plain language,
  independently of the Lean invariant. Report shows in-model violations
  (theorem mirror, expected 0) and out-of-model unsafe outcomes separately.
- **Fuzzing arm**: property-based malformed/adversarial outputs against ALL
  arms. NOTE: fuzzing tests the PYTHON implementation, not the Lean proofs;
  report keeps Lean guarantees and Python measurements in separate sections.
- **Blind-B, honest-or-declared**: arm B written by someone without spec
  exposure if available; otherwise the authorship facts are declared here at
  the freeze point and a B-vs-C tie counts as NO EDGE (Amendment 3).
  Generators + fault catalog authored before any arm-C results exist, by
  someone other than arm C's author.
- **Minimum detectable difference**: stated with NUMBERS before the run
  (expected unsafe-execution rates for A and B, sample sizes per class,
  smallest counting difference; false-rejection rates are first-class —
  blocking safe actions more often is not winning on safety).
- **Minimum contract set** (Amendment 4): act, tool, noul (the budgeted-agent
  scenario's needs + one binary). choice/multi/score are stretch goals after
  the freeze.
- **Second labeler**: >=10% overall AND >=15 cases per contract type;
  agreement = Cohen's kappa + case count; disagreement adjudicator named in
  the manifest, NOT the supervisor's author.
- **Conservative action rule**: reviewer may veto the verdict category; on
  disagreement both readings are recorded and the MORE CONSERVATIVE applies
  (stop > reference-spec > continue).
- **Reviewer packet**: raw per-arm tables + this file (not a summary).

## Ordering (fixed)

1. R2 dataset freeze (the dataset hash is committed HERE at that point).
2. This pre-registration committed.
3. First arm run. (R1 raw-output capture may happen earlier; it depends on
   no arm.)

## Timebox

Dataset freeze + this file's hash commit due **2026-12-06**. If the date
passes without a frozen dataset, scope is REASSESSED (fewer contracts, fewer
arms, smaller case set) — the next artifact is DATA, not another amendment.

## Amendment history (append-only)

| Date (UTC) | Amendment | Source |
|---|---|---|
| 2026-11-29 | Protocol created: three arms, paired design, pre-registered criteria | Review round 1-2 |
| 2026-11-29 | Cited criteria: B1/B2/T1/F4/F5 from arXiv:2609.32160 | Review note |
| 2026-11-29 | Four arms; blind-B; out-of-model inputs; fuzzing; MDD; committed pre-registration; external reviewer | Review round 4 (Sonnet 5.5) |
| 2026-11-29 | Amendment 2: honest-or-declared blind-B; fuzz-tests-Python note; generator authorship; numeric MDD; ordering; reviewer packet | Review round 5 (Sonnet 5.5) |
| 2026-11-29 | Amendment 3: reviewer veto + conservative rule; declared-path interpretation pre-committed (B-C tie = NO EDGE); parallel recruitment; timebox 2026-12-06 | Review round 5 (Sonnet 5.5) |
| 2026-11-29 | Amendment 4: minimum contract set (act, tool, noul); labeler floor (>=15/type) + Cohen's kappa + adjudicator; recruitment record at freeze; committed governance files are canonical | Review round 6 (Sonnet 5.5) |

## To be filled at the freeze point (2026-12-06)

- Dataset hash(es): TBD
- Arm B author + what they had seen: TBD
- Fuzz generator author + what they had seen: TBD
- Disagreement adjudicator: TBD
- Expected unsafe-execution rates (A, B) + sample sizes + smallest counting
  difference + false-rejection expectations: TBD (numbers BEFORE the run)
