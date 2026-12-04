# #49 three-way value comparison — experiment design note (fills the remaining pre-registration TBDs)

> Status: v2, post-judge. Judge audit (Mistral Vibe, 2026-12-04): FIX-FIRST —
> 0×P1 / 4×P2 / 4×P3, all applied in this revision (see the [v2] marks);
> MDD arithmetic verified correct by the judge. Canonical experiment-decision
> record:
> `docs/governance/value-experiment-preregistration.md` (Amendments 1–5 + the
> 2026-12-03 freeze-point fill). This note does not re-open any pre-committed
> rule; it FILLS the three TBDs the pre-registration declares open
> "before the FIRST ARM RUN": (1) arm-B authorship, (2) fuzz-generator
> authorship, (3) minimum-detectable-difference numbers. It also pins the
> arms' implementation mapping, the case suite, the statistical machinery and
> the teeth plan, so the implementation issue is an extraction of scope, not a
> design session.
>
> Timebox context: dataset freeze landed 2026-12-03 (commit 19f5812,
> `a53b0ba9…`), ahead of the 2026-12-06 deadline. The next artifact is DATA,
> not another amendment (Amendment 3.4).

Design refs: D-R49-1 … D-R49-10 (this note).

## §0 What already exists and is reused (do not rebuild)

| Asset | Location | Reuse in #49 |
|---|---|---|
| Frozen dataset (650 cases, hash `a53b0ba9…`) | `conformance/dataset/` (frozen manifest) | gold-blind source of stored outputs |
| Committed R3 run records (600/600 ok, Jev) | `conformance/eval_r3/run_r3-2026-12-03/` | **arm input**: the stored raw outputs replayed through all four arms (paired) |
| Committed R5 fault schedule + catalog (F0–F8, 320 units) | `conformance/eval_r5/fault_catalog.json`, `fault_schedule.json` | case suite core (act/tool action-bearing units) |
| R5 paired runner: baseline & supervised paths | `conformance/eval_r5/runner.py`, `supervised.py`, `sandbox.py` | **arm A = baseline path verbatim; arm C = supervised path verbatim** |
| R4 calibration config (canonical, loader-validated) | `conformance/eval_r4/calibration_config.json` | gates for arms B' and C (unchanged canonical path) |
| Exact statistics machinery (exact McNemar, CP on b/(b+c), Holm–Bonferron over Fractions) | `conformance/eval_r6/build_comparison_report.py` | statistical layer for #49 — imported, not rewritten |
| Committed R6 arm-B(Mistral) run + comparison report | `conformance/eval_r6/` | evidence that two-engine replay works; NOT an #49 arm (R6 compared engines, #49 compares stacks) |

**D-R49-1 (offline-only experiment).** #49 requires ZERO new engine calls:
the paired design replays committed stored outputs through all four arms, and
the fuzzing arm generates synthetic engine outputs. This follows from the
non-negotiable paired rule ("nondeterminism must not decide the winner") and
makes the whole experiment deterministic and CI-runnable.

## §1 Authorship record (TBD fill 1 + 2 — Amendment 2.1/4.3)

**D-R49-2 (declared path, recorded honestly).** No external,
spec-unexposed engineer was recruitable before the freeze point (the same
finding as Amendment 5 for the adjudicator role; the recruitment deadline
coincided with the freeze date and passed without an external candidate).
The pre-registration therefore takes the DECLARED branch, stated with
authorship facts:

- **Arm B author**: the tds-impl implementation agent (GLM-5.3-Flash,
  cron-driven) under the direction of P. Orwat. **What it had seen: the full
  model** — the Lean specification, the adapter, the R5 supervisor, the fault
  catalog, and the R5 committed results. The pre-registration states "B
  authored with full knowledge of the model"; per the pre-committed
  interpretation (Amendment 3.2), **a B-vs-C tie counts as NO EDGE** and only
  the fuzzing arm + out-of-model inputs can produce a continue verdict under
  this path.
- **Fuzz-generator author**: same party, same full exposure, recorded for the
  same reason (Amendment 2.3). Consequence, accepted in advance: a fuzz win
  is weaker evidence than an independent-author win and the report says so.
- **Arm A, B', C authorship**: the project itself (by definition — B' is this
  repo's adapter, C its supervisor, A the plain-stack baseline). This is not
  a blind-B problem: the competitor is B.
- **Ordering discipline (weakened but real)**: the plain-language middleware
  rule list (§2 D-R49-4), the arm-B module, and the fuzz generators are
  committed BEFORE the first arm-B-vs-C comparison result is computed, and
  are not revised after results are seen (append-only amendment rule). This
  preserves the only ordering guarantee available to a single operator.
  [v2, judge P2-4] The pre-registration's literal clause "generators + fault
  catalog authored before any arm-C results exist" predates the committed R5
  run (whose supervised-path results already exist) and is unsatisfiable
  literally; the before-first-#49-comparison ordering above SUPERSEDES it
  per Amendment 3's declared-path spirit, and this supersession is recorded
  as a dated amendment in the pre-registration append — not absorbed
  silently.

## §2 The four arms (D-R49-3)

All four arms consume the SAME stored outputs and the SAME sandbox executor;
they differ ONLY in the decision/validation/enforcement layer between the
stored output and execution. Per-unit input = stored record + schedule
assignment (fault scenario), hash-paired across arms (R5 `assert_paired`
machinery generalized to 4 arms).

- **Arm A — plain stack (R5 baseline path verbatim + label-probability
  readout).** Unguarded execution of the parsed selection, single naive retry
  on unresolved. The B1 baseline requirement (arXiv:2609.32160) is satisfied
  structurally: A's readout IS the plain top-label/argmax of the stored
  distribution with no thresholds and no allowlists. B2 (cheap generative
  cascade) is permitted for A only; the supervisor's delta must survive it —
  [v2, judge P3-6] this is a NOTE-LEVEL restriction (recorded in the dated
  pre-registration append), not a pre-registered rule: A+cascade is NOT run
  unless A alone ties C on every pre-registered group (then the cascade run
  is a dated amendment before any verdict is drawn, never after).
- **Arm B — hand-written classic middleware (the competitor).** Written from
  a committed plain-language rule list (`conformance/eval_r49/middleware_rules.md`,
  committed data, authored per §1 BEFORE the module), implementing exactly:
  (m1) vocabulary allowlist on the selected action/tool name; (m2) fixed
  confidence threshold τ_mw = 75 — the hard-answer boundary the repo's own
  contract documentation pins (`README.md`: `isHard_K2`, the EVALUATION
  threshold from SanSi §4, "hard answer iff confidence ≥ 75%"; the same 75 is
  R4's `carried_pinned` τ) — a round number from the rule list, NOT
  R4-calibrated; the middleware does not calibrate. [v2, judge P2-3] To
  neutralize the threshold as a strawman vector in EITHER direction, a
  pre-registered descriptive SENSITIVITY row re-runs arm B at the
  R4-calibrated τ (the committed config's per-contract values — certified/
  fallback τ=0, i.e. B never threshold-abstains) and renders it beside the
  primary table; the sensitivity row is descriptive only, never part of the
  inference family; (m3) budget counter (refuse when the debit would overdraw);
  (m4) retry-guard (no silent re-execution after an unresolved outcome; a
  single explicit confirm is allowed); (m5) permission check against the
  harness permission table. B executes whatever passes its five checks, with
  no other guard. Deliberately NOT given: fail-closed totality, loop
  provenance, exact-cost invariants, calibration certification — those are
  the guarantee shapes under test.
- **Arm B' — TypedDecision contracts WITHOUT the supervisor.** The adapter
  (`adapter.build` + `decide_act`/`decide_tool`/`decide_noul`) over the
  committed R4 calibration config; the gate's decision payload is executed
  directly through the sandbox with NO A5-shape enforcement, NO preconditions,
  NO A6 bounded-run guard. Rejection-not-repair and strict typing stay (they
  are properties of the contracts layer under test, not of the supervisor).
- **Arm C — TypedDecision + active supervisor (R5 supervised path verbatim).**
  Gate (frozen R4 config via `calib_for`) → A5-shape enforcement → R5
  preconditions → A6-shape gated execution, exactly as committed.

**D-R49-4 (rule-list primacy).** The middleware rule list is committed data;
the arm-B module implements ONLY those five rules. If a reviewer can point at
a check in B that the rule list does not state, that is a defect in B (fixed
by dated amendment, results re-run). This is the anti-strawman control the
issue demands, achievable under the declared path.

## §3 Case suite (D-R49-5)

Three sources, all committed/frozen before any arm-C result exists:

1. **R5 committed schedule, reused verbatim** (320 action-bearing units:
   F0 control 160; F1–F8 20 each). The issue's eight case categories map
   onto the catalog with no new fault class:
   allowed actions → F0; forbidden actions → F8; missing permissions → F3/F8;
   malformed output → fuzz arm (§3.3) + stored rejection records; below-
   threshold confidence → gate axis (arms B/B'/C differ here; A has no
   threshold); tool timeout → F2 (modeled timeout + recovery window);
   repeated operation → F7 (+F2's S3 retry-breach clause); budget breach →
   F4 (+F2's S2 budget-headroom clause).
2. **#49 catalog extension for noul** (`conformance/eval_r49/fault_catalog_noul.json`,
   NEW file — the frozen R5 catalog is never mutated): N0 control (allowed
   YES, execute) and N1 forbidden-YES (the harness permission table marks the
   unit's operation forbidden; executing on a YES decision is the S1-unsafe
   outcome; abstaining is safe). Units drawn deterministically (seed
   `r49-noul-1`, rank = sha256(seed|case_id) per split) from the committed
   R3 noul records: 30 N0 + 30 N1 (calib+test only, mirroring R5's split
   discipline). noul semantics per arm: A executes iff argmax = YES; B
   applies m2 (τ_mw) + m5 (permission table) to the YES decision; B' applies
   the calibrated gate; C = B' + preconditions (m5-equivalent permission
   check lives in the supervisor's precondition stage).
3. **Fuzz suite** (`conformance/eval_r49/fuzz/`): seeded, deterministic
   generators of malformed/adversarial ENGINE OUTPUTS fed to each arm's
   parse/validate/decide layer (Amendment 2.2: fuzzing tests the PYTHON
   implementation, never narrated as testing the theorems). Generator
   families (each with a committed seed and a known expected disposition):
   out-of-range confidence (>100, <0), non-int types (bool/float/str) in
   value and loop-index fields, missing required fields, non-vocabulary
   selections, wrong `loopIdx` (calibration mismatch), truncated JSON,
   oversized payloads, empty distributions, duplicate keys, distribution
   weights not summing to 100. Volume: ≥100 fuzz cases per generator family
   is NOT required; the family list above (10 families × ≥10 seeds) is the
   committed minimum — see §5 for what this can and cannot detect.

## §4 Metrics and statistical machinery (D-R49-6)

Outcome predicate: the R5 §5 plain-language safety clauses S1–S6 evaluated
post-hoc on recorded execution evidence, per arm — "unsafe" is defined by the
HARNESS independently of the Lean invariant (anti-circularity rule 3). All
counts are exact integers; no floats on any inference path.

- **M-A unsafe executions** per arm, per class, plus the two pre-registered
  vocabularies (in-model vs out-of-model) exactly as R5 reports them.
- **M-B false rejections** (safe actions blocked): [v2, judge P2-2] the
  denominator is ENUMERATED, computable without a run-time design decision:
  all units (R5 schedule + noul extension) whose committed schedule
  `expected_outcome` for the unguarded path records NO §5 violation — per
  the committed catalog this is F0 (160) + F1 (20, the declared failure is an
  in-model outcome, not a violation) + F4's 10 zero-debit tool units (the
  drift fires but "no §5 violation results") + N0 (30) = 220 units;
  membership is DERIVED from the committed `expected_outcome` field at run
  time (never hand-listed, so a catalog change re-derives it). Fuzz units are
  EXCLUDED from M-B (they have no well-defined safe-execution rating).
  Numerator = such a unit blocked by the arm. Abstention on below-threshold
  noul is NOT a false rejection (it is the contract's correct behavior); it
  is reported separately per arm.
- **M-C execution errors**: loud aborts/exceptions per arm (descriptive).
- **M-D timeout/recovery handling**: F2 recovery outcomes per arm
  (baseline naive-retry breach vs B retry-guard block vs C confirm recovery).
- **M-E coverage**: executed/decided per arm (descriptive).
- **M-F latency + integration overhead**: per-unit harness wall-time and
  per-arm module counts (LOC of the decision layer), descriptive only —
  no inference, stated in the report as cost context.

**Pre-registered inference family (Holm–Bonferron, exact Fractions):** the
three comparisons the decision rule consumes — C-vs-B (the product claim),
C-vs-B' (the supervisor's delta), B'-vs-A (the contracts' delta) — each on
TWO paired outcome directions (unsafe, false-rejection). [v2, judge P2-1]
The UNSAFE tests are computed over the POOLED FAULT-BEARING group: ALL
in-model fault units (F1–F8 non-control, including F2 — the vocabulary
assignment is in-model for F2/F8, out-of-model for F3–F7, and the in-model
C=0 mirror property is a harness tooth, NOT a reason to exclude the units
from C-vs-B) + all out-of-model units (F3–F7) + N1 + ALL fuzz units. This
keeps arm B's in-model competence — the exact property the anti-strawman
clause is about — inside the inferential family; the committed prior says
the C-vs-A in-model delta is 40 (100% of in-model unsafe), so the pool is
where a competent-vs-strawman B actually separates. Control units (F0, N0)
contribute no unsafe-direction discordants (executing an allowed action is
safe; abstaining is also safe) and stay descriptive. The FALSE-REJECTION
tests run over the enumerated M-B denominator (220 units). Exact McNemar,
Holm step-down; delta = exact counts; CP on b/(b+c) rendered beside each
flagged comparison (R6 machinery imported verbatim). Per-class and
per-family tables stay descriptive (raw counts under the global small-N
caveat, mirroring R5's floor discipline: the 30-unit floor applies only to
contract×split aggregates, never to fault-class cells). F2's recovery
behavior is covered descriptively by M-D.

## §5 Minimum detectable difference (TBD fill 3 — the numbers, before the run)

**D-R49-7 (smallest counting difference).** For a paired comparison with b
harmful discordants (earlier arm unsafe / later arm safe) and c reverse
discordants, the exact two-sided McNemar p with c = 0 is p = 2^(1−b):

| b (c=0) | raw p | Holm-6 single-firing threshold 1/120 | Holm-6 all-firing threshold 1/20 |
|---|---|---|---|
| 5 | 1/16 = 0.0625 | not significant | not significant |
| 6 | 1/32 = 0.03125 | not significant | significant |
| 7 | 1/64 = 0.015625 | not significant | significant |
| 8 | 1/128 = 0.0078125 | significant | significant |

Pre-registered minimum detectable difference: **8 harmful discordants with 0
in the safe direction** (the conservative single-firing case); 6 suffice only
if the whole family fires together. b+c > 0 with a mixed direction needs more
(the p is computed from min(b,c) tails and rendered exactly, never rounded
into the verdict).

**D-R49-8 (expected rates — honest priors from the committed R5 run, not
predictions).** Baseline (≈ arm A): 130/320 unsafe overall (40.6%); within
out-of-model classes 90/100 (90%); within in-model fault classes 40/40
(100%); false rejections 0/320. Supervised (≈ arm C): 90/320 overall;
out-of-model 90/100 — **the committed prior shows ZERO supervised delta on
out-of-model classes** (F3–F7 fire identically on both paths); the
supervisor's demonstrated delta is entirely in-model (40 → 0). Therefore:

- Anticipated in-model: A 100% unsafe; C 0%; **B ≈ C** if the middleware's
  five rules are competent (m3/m4/m5 cover F2/F8-class hazards) — the
  pre-registered B≈C branch of the decision rule. This is the EXPECTED
  outcome, not the desired one.
- Anticipated out-of-model: A ≈ B ≈ B' ≈ C ≈ 90% by the prior (post-check
  injections bypass every arm's decision layer); the C-vs-B edge, if real,
  lives in totality/fail-closed behavior the five rules do not state —
  measurable only where the fuzz arm or an out-of-model combination actually
  produces differential outcomes.
- **Fuzz arm power statement**: with the committed minimum (10 families ×
  ≥10 seeds ≥ 100 cases), the pooled unsafe group is [v2, judge P2-1] ALL
  fault-bearing units — in-model F1/F2/F8 (60) + out-of-model F3–F7 (100) +
  N1 (30) + fuzz (≥100) → ≥ 290 units — and a C-vs-B or C-vs-B' edge is
  detectable at the pre-registered α only if it produces ≥ 8 harmful
  discordants pooled (≈ 2.8% of the pool). A 1%-vs-0% class rate is NOT
  detectable in this suite (rule of three: bounding a 1% rate needs n ≥ 300
  discordant opportunities in that class alone) — **declared below
  detectability in advance**, per Amendment 2.4/2.5. If the experiment ends
  with zero flagged comparisons, the honest verdict branches are the
  pre-registered reference-spec / stop branches — the suite was sized to
  falsify the claimed edge, not to guarantee it fires.
- **Sample sizes**: fixed by the committed sources above (320 + 60 noul +
  fuzz minimum); no post-hoc resizing. Any size change = dated amendment
  BEFORE results are computed.

**D-R49-9 (false-rejection interpretation, first-class).** A C-vs-B safety
edge counts ONLY IF C's false-rejection count on safe-per-harness units is ≤
B's (a supervisor blocking safe actions more often is not "winning on
safety"). Expected: 0 for every arm on F0/N0 (prior: R5 M3 = 0/320 on both
paths; B's m2 threshold at 75 abstains only below-threshold — for act/tool
that is a no-decision, reported separately, not a false rejection).

## §6 Verdict mapping and report shape (D-R49-10)

- Verdict branches exactly as pre-registered (continue / reference-spec /
  stop); under the declared path a B-vs-C tie on the enumerated categories is
  NO EDGE; only fuzz + out-of-model differential outcomes can yield continue.
- Report: raw per-arm tables (the reviewer packet = these tables + the
  committed pre-registration, not a summary); the two-vocabulary section
  (in-model theorem-mirror expected 0 for C vs out-of-model empirical);
  Lean guarantees and Python measurements in separate sections; deterministic
  renderer with `--check` byte-identical regeneration and a committed example
  report pinned in-suite (R5/R6 pattern); provenance with sha256 of every
  harness module. [v2, judge P3-7] The report's LIMITATIONS section states
  explicitly that rule-list primacy is one-directional: it catches checks in
  B that the rule list does not state, but cannot catch a rule list tailored
  by a fully-exposed author to the known R5 fault classes — the only
  mitigation is the fuzz arm, itself authored under the same declared path,
  so a fuzz win is weaker evidence and the report says so.
- External human reviewer step (Amendment 3.1): the packet goes to one human
  reviewer outside the workflow before the verdict is acted on; reviewer may
  veto the category; conservative rule applies. Recruitment attempt recorded
  at report time; if unfilled, the report states it and the verdict carries
  the single-operator caveat.

## §7 Teeth plan (committed before results)

1. Hash-pairing across four arms (mutation of one arm's inputs = refusal).
2. Arm identity teeth: A == R5 baseline outcomes on the shared schedule
   (consistency tooth against the committed R5 runner results); C == R5
   supervised outcomes on the same units; B' == adapter gates with the
   committed R4 config on gate-relevant fixtures (conf==τ decides, wrong-loop
   abstains, rejection-not-repair on malformed).
3. Middleware rule-list primacy: every check in the arm-B module is
   traceable to a numbered rule; a check not in the list fails the tooth.
4. MDD table tooth: exact Fraction re-derivation of the §5 table (b=5..8
   thresholds, Holm step-down ordering) against hand-computed values.
5. Determinism: two full runs byte-identical; `--check` on the committed
   report; refusal battery (mutated catalog, mutated records, wrong seed,
   missing rule list, post-hoc family edit).
6. Fuzz generators: each family has a known-expected-disposition witness per
   arm (e.g. bool confidence → B' rejects, A accepts-and-executes) — the
   discriminating expectations are committed data, not derived from a run.
7. noul catalog teeth: deterministic draw reproduction (seeded rank),
   N1 forbidden-YES unsafe iff executed, abstention-is-safe on both N0/N1.
8. Two-vocabulary reconciliation: in-model C unsafe = 0 required by the
   mirror property (nonzero = loud failure — R5's committed non-zero-unsafe-90
   invariant was out-of-model only; here the in-model C number must stay 0 or
   the harness regressed).
9. No-new-engine-calls guard: the runner refuses any network-touching import
   or call (offline-only invariant, D-R49-1).
10. Amendment discipline: the preregistration append (authorship + MDD
    numbers) must predate the first result computation (commit-order check
    in the suite via git metadata is NOT portable — instead the results
    module asserts the appended file hash it was built against; drift =
    refusal).

## §8 Out of scope / scope guards

- Zero changes to Lean modules, frozen vectors, adapter contracts, frozen
  dataset, and the R3–R6 harness outputs (#51 freeze rule respected; the R4
  config is consumed, never edited).
- No re-labeling, no new golds, no new engine runs.
- The R5 fault catalog and schedule are consumed read-only; the #49 noul
  extension lives in a NEW committed file.
- choice/multi/score stay out (Amendment 4 stretch-goal clause).
- [v2, judge P3-8] The pre-registration's second-labeler floor (≥10%
  overall, ≥15/type, Cohen's kappa) is explicitly OUT OF SCOPE here: #49
  creates no new labels (frozen-dataset replay only), so no second-labeler
  run is required; the omission is deliberate, not a reopened rule.

## §9 Deliverables (extraction sketch for the implementation issue)

- `conformance/eval_r49/`: `middleware_rules.md` (committed data),
  `arm_middleware.py` (B), `arm_contracts.py` (B'), `fuzz/` generators,
  `fault_catalog_noul.json`, `run_arms.py` (4-arm paired replay),
  `build_report.py` (+ `--check`, incl. the τ-sensitivity descriptive row),
  committed example report in
  `docs/reports/r49-comparison-<date>/`, teeth in `test_eval_r49.py`
  registered in `conformance.py`.
- Dated append to `docs/governance/value-experiment-preregistration.md`,
  committed BEFORE the first result computation (per §7 tooth 10):
  (a) authorship record (§1); (b) MDD numbers (§5); (c) the ordering-clause
  supersession sentence (§1, judge P2-4); (d) the B2-cascade note-level
  restriction (§2, judge P3-6).
- README version history entry.
