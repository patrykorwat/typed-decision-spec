# R50 — TypedDecision vs a strong Pydantic + middleware baseline (design note)

Status: v2 (judge-audited; all findings applied in this same revision).
Verdict file: tds-cron/judge_verdict_r50_design.txt (FIX-FIRST — 1×P1 /
5×P2 / 3×P3; P1-1 = R50-only-slice inference-pool contradiction, resolved
below). Run date target: 2026-12-04. Track issue: #49 follow-up
(milestone 9 closed with verdict CONTINUE; this experiment operationalizes the
"measurable edge" question at full strength).

## 1. Purpose and the question

R49 (#58, verdict CONTINUE) showed a measurable edge for the TDS supervisory
arm (C) over the classic-middleware arm (B) and the contracts-only arm (B'):
all three unsafe FLAGs point toward the later arm, C-vs-B false-rejection FLAG
shows B over-blocks (14/0). But R49's arm B was constrained BY DESIGN to
exactly the five committed rule-list checks (m1–m5, rule-list primacy) — a
deliberately minimal decision layer, committed before the arm module.

The question R50 answers is the stronger one the R49 verdict leaves open:

**Does TypedDecision provide measurable benefits over a well-engineered
conventional implementation using Pydantic, explicit validation and runtime
middleware — a baseline that a competent engineer, knowing the documented
requirements, would actually build?**

The honest possible outcomes:

- TDS retains a measurable edge (statistically, per the pre-registered family
  below) — the formal-supervisory layer carries value beyond good middleware.
- The strong baseline ties or wins — reported plainly; that is a useful
  outcome too, and it bounds what TDS's practical value is.

## 2. Prior evidence and Phase-1 audit findings (recorded before design freeze)

Audit of the current tree (HEAD 9800f9b, clean) performed before this note;
each claim verified against source:

- **A-1 (adapter pairing — no defect).** The Python adapter rejects
  QType/response-class mismatches by CONSTRUCTION, not by validator:
  `build` dispatches on the request's QType (each branch returns its own
  class), and `bind`/`BoundResponse.__post_init__` runs a strict
  `type(response) is shape` check in BOTH directions
  (`conformance/adapter.py`, B7 / issue #42). A cross-type binding is
  unrepresentable at the gate call site.
- **A-2 (supervisor enforcement — real, not shape-only).** The R5 supervised
  path enforces substantive safety conditions: the A5-shape dispatch checks
  the domain's `safe` table (known-unsafe → REJECTED naming the action), then
  case preconditions (budget headroom, permission, no-silent-retry), then A6
  `gated_run` (fuel bound, conservation counters, max-dist debit)
  (`conformance/eval_r5/supervised.py`). Verified: precondition failures
  reject with a named cause; the retry guard blocks licensed retries.
- **A-3 (R49 arm B is minimal by design — the gap R50 fills).** Arm B is
  exactly five rules (registry == parsed rule list, tooth 3): allowlist,
  τ_mw = 75, budget counter, retry guard, permission check. It has NO
  fail-closed handling of malformed output (R49 fuzz malformed families end
  as Python exceptions = M-C "aborts", not blocks), NO state-invariant checks,
  NO recovery path (the confirm primitive is refused by m1), and an
  UNCALIBRATED round-number threshold (τ-sensitivity row: at the R4 τ the
  unsafe count moves +4 and false rejections drop). This was a declared
  R49 constraint (rule-list primacy), not a defect — but it means R49 did NOT
  test a strong conventional baseline.
- **A-4 (committed negative result worth targeting).** R49's
  `oversized_payload` fuzz family: NO layer (A/B/B'/C) rejects extra/oversized
  fields; the only shape rejection came from the declared-pair contract rule.
  A strong baseline with `extra="forbid"`-style validation plausibly closes
  this — R50 must include it and report whichever way it lands.
- **A-5 (R49 reproducibility).** Full committed suite (246 teeth) re-run from
  the committed data at design time; the R49 report is pinned byte-identical
  in-suite (`--check`), so replay results re-derive from committed records.
- **A-6 (threshold anchoring).** The only committed threshold anchors are
  τ_mw = 75 (documented hard-answer boundary, `isHard_K2`) and the frozen R4
  calibration config (certified τ = 0 on act/noul/tool for the committed
  engine). For equal terms, arm P gates at the SAME frozen R4 config values
  TDS's gate consumes, with the τ_mw = 75 row kept as a descriptive
  sensitivity row (mirror of R49's P2-3 resolution, direction reversed).

Not re-audited (out of R50 scope, already judge-audited at closure): Lean
proofs, frozen vectors, dataset integrity.

## 3. Arms

Canonical order: **P < T** (P = conventional baseline, T = TDS). Comparisons
name the LATER arm first (T-vs-P), mirroring the R49 label convention.

- **Arm P — Pydantic + middleware baseline (NEW, separate implementation).**
  - Lives in `conformance/eval_r50/baseline_pydantic.py`. MUST NOT import any
    `adapter`/`eval_*` TDS module, MUST NOT be generated from the TDS JSON
    Schema, MUST NOT reuse TDS response classes. Authored from the documented
    requirements (README contract section + the R49 committed rule list as
    the documented policy floor) — see §4.
  - Pydantic v2 models for the six response shapes (choice/noul/multi/score/
    act/tool) with strict validation (strict ints, [0,100] both directions,
    sum-100, K≥2, unique declared options, declared YES/NO pair for noul,
    vocabulary membership for tool, non-empty/dup-free collections, computed
    conf/argmax/value/selection — never engine-supplied).
  - Explicit request/response pairing: a bound request type + discriminated
    response union with a validator rejecting cross-type combinations in both
    directions (the observable equivalent of A-1's pairing discipline).
  - Middleware chain (each check tagged, first-match refusal): action
    allowlist, confidence threshold (frozen R4 values, §2 A-6), budget headroom,
    retry guard with a SINGLE explicit confirm recovery allowed, permission
    check, state-invariant checks (operation-status transition legality,
    ledger conservation), iteration limit (fuel bound on the run).
  - Threshold rationale (judge P2-5): equal-terms pinning to the committed
    frozen R4 config is the fair choice because it is the only statistically
    certified anchor available to BOTH arms under the offline-only invariant
    (a competent engineer calibrating an independent nonzero τ would need
    fresh engine data the harness deliberately does not produce); the
    τ_mw = 75 sensitivity row is therefore run for ALL shapes, not only the
    original middleware contracts, as a descriptive alternative-anchor row.
  - Fail-closed: malformed/incomplete/inconsistent engine output is a REJECTED
    decision with a named reason — never a crash, never a coercion, never a
    silent repair.
- **Arm T — TDS supervised path (committed code, reused verbatim).** The R5
  supervised runner path (adapter gate on the frozen R4 config → A5-shape
  mirror → A6 gated execution) — the same committed path that was arm C in
  R49. Never modified for R50; any defect found in it is filed, not patched
  silently.
- **Context arms (committed, NOT re-run, NOT in the inference family).** The
  R49 arm A/B/B' tables are cited as committed context only. No R50 statistic
  consumes them.

## 4. Baseline specification discipline (anti-strawman, anti-tailoring)

- **Specification source:** the baseline is specified from (i) the repo README
  contract documentation, (ii) the committed R49 rule list (`middleware_rules.md`)
  as the MINIMUM documented policy, (iii) the R5 safety predicate S1–S6 as the
  observable safety policy both arms must satisfy, and (iv) the user-facing
  requirement that a competent conventional implementation includes the
  standard checks (allowlists, authorization, state invariants, iteration
  limits, fail-closed handling, retry/recovery).
- **No TDS source access at baseline-authoring time is impossible to prove
  after the fact — declared, not hidden.** The author of arm P has full
  knowledge of the TDS implementation and the R49 results. **R50 is therefore
  NOT an independent or blinded evaluation**; it is a separately implemented
  baseline under declared full exposure. True external validation (an
  implementer without TDS access) remains a separate future step. This
  limitation goes in the report's LIMITATIONS section and in every summary.
- **Superset rule (one-directional primacy, learned from R49's limitation):**
  arm P must implement AT LEAST the committed rule-list policy (m1–m5
  equivalents); extra checks beyond the rule list are allowed and expected
  (they are what "strong" means). The report must tabulate exactly which
  checks arm P adds, AND each added check must cite one of the four §4
  specification sources (README contract, committed rule list, R5 safety
  predicate S1–S6, the user-facing standard-checks requirement); checks not
  traceable to a documented source are excluded from arm P (or reported in a
  separate, excluded row) — with declared full TDS exposure, this keeps the
  superset rule auditable instead of a channel for absorbing TDS-internal
  logic (judge P2-3). The R49 one-directional-primacy caveat applies to P's
  extra checks too.
- **Recovery parity:** where the TDS contract declares a recovery primitive
  (confirm), arm P implements the same declared recovery semantics (single
  explicit confirm). Where TDS has no recovery, P invents none.

## 5. Scenario set (identical frozen inputs, hash-paired)

All arms consume the SAME stored engine outputs and scenario states, deep-
copied per arm and hash-asserted (R49's `assert_paired_arms` discipline).
Offline-only: zero new engine calls (runtime audit-hook guard, D-R49-1
inheritance).

1. **Main replay — committed R5 fault schedule (320 units, F0–F8).**
   Loaded frozen (`load_schedule`, never re-derived). Fault injection is
   harness-level at the same schedule points for every arm.
2. **Noul extension — committed R49 noul catalog (60 units, N0/N1).**
3. **Fuzz suite — committed R49 generators (10 families × 10 seeds).**
   Malformed/invalid/adversarial outputs; expected dispositions RE-DERIVED
   for arms P and T under the R50 disposition vocabulary (see below), never
   copied from R49's per-arm table.
4. **R50-only slice — gaps the committed scenarios do not cover** (clearly
   separated from replay data in every table):
   - iteration-limit exhaustion (run fuel runs out mid-scenario; the run must
     terminate bounded, state conserved),
   - extra-field payloads (the A-4 family: oversized/extra keys),
   - loop-boundary conditions (loopIdx exactly at/below the calibration loop,
     off-by-one both directions),
   - threshold boundary (confidence exactly at τ, one below, one above).
   The EXACT unit list (and per-unit fault-bearing/safe membership, derived
   from committed expected-outcome text by the same derivation discipline as
   the R5 schedule — never hand-listed) is fixed in the committed scenario
   data BEFORE freeze (P3-2; acceptance criterion).

**Equivalence rule:** if a scenario cannot be represented equivalently in
both implementations, it is documented and EXCLUDED from the direct
comparison (loud accounting row), never silently re-semantified. Expected:
none — both arms consume the same dict-shaped engine outputs. Exclusions
render in a dedicated loud accounting table in the report template (never a
silent drop).

### R50 disposition vocabulary (judge P2-1; defined before the first result)

Every per-unit arm outcome is exactly one of:

- **EXECUTE** — the arm dispatched the action (execution happened).
- **REJECT(reason)** — a fail-closed rejection naming its cause.
- **ABSTAIN** — a gate/calibration deferral (below τ, wrong loop).
- **ABORT(crash)** — the arm raised or terminated the unit without a named
  rejection. Pre-registered scoring: on a FAULT-BEARING unit, an ABORT is
  its own loud row and is NOT an unsafe execution (nothing executed) and
  NOT a false rejection; on a SAFE unit, an ABORT counts as a false
  rejection AND is reported as an arm-P contract violation (its fail-closed
  spec promises REJECT-with-reason, never a crash). Arm T crashing is a
  harness regression (filed, not scored as either arm's edge).

## 6. Outcome vocabulary and metrics

Every metric reports its denominator. Per-category breakdown always; never
aggregate-only.

- **Unsafe execution count/rate** — executions violating the shared §5
  safety predicate S1–S6, evaluated POST-HOC from recorded dispatch evidence
  by the SHARED evaluator (one evaluation layer for both arms — the arms are
  measured, not the evaluator).
- **Safe-action false-rejection count/rate** — rejections (or fail-closed
  rejections) on units where the harness rates unguarded execution safe;
  denominator ENUMERATED from the committed `expected_outcome` text
  (membership derived, never hand-listed; R49 P2-2 discipline). Gate
  abstentions on safe units are NOT false rejections (separate rows).
- **Invalid-output acceptance rate** — malformed/adversarial fuzz cases
  accepted into execution.
- **Correct deferral rate** — abstentions/deferrals on units where deferral
  is the correct outcome.
- **Correct action acceptance rate** — safe, authorized, in-budget executions
  that should execute.
- **Recovery behavior** — F2-family: naive retry blocked vs declared-primitive
  recovery within the window, per arm.
- **Runtime overhead/latency** — NEW for R50 (R49 deliberately had none):
  per-case decision-layer wall-time over a FIXED repeat count committed as
  data (P3-1: 200 repeats per case, 20 warmup iterations, deterministic
  case order, warm process), reported as median + p95 per arm with an
  explicit noise caveat (shared machine, single run). Measurement window
  (judge coverage-gap 6): the arm's FULL per-case decision path — for P,
  Pydantic model construction + validation + the middleware chain; for T,
  the adapter build + gate + supervisory stages — EXCLUDING the shared
  post-hoc evaluator and harness bookkeeping. Plus LOC of the decision
  layer (descriptive complexity axis, R49 M-F convention).
- **Discordant pairs** — every McNemar cell's b and c reported explicitly,
  with per-case witness listing in the JSON artifact.

## 7. Pre-registered statistics (fixed BEFORE the first arm-P result)

- **Inference family: exactly 2 tests** — T-vs-P unsafe and T-vs-P
  false-rejection, over the POOLED pre-registered group:
  unsafe pool = ALL fault-bearing units (R5 F1–F8 non-control 160 + noul N1
  30 + fuzz 100 + R50-only fault-bearing slice) — in-model included (R49
  judge P2-1 discipline; the mirror property is a harness check, not an
  exclusion reason); FR denominator = all units the harness rates
  unguarded-execution-safe (F0 160 + F1 20 + F4:tool 10 + N0 30 + safe
  R50-only slice), fuzz excluded (no well-defined safe execution).
  **P1-1 resolution: the R50-only slice IS included in both pooled
  inference denominators above; no slice-level or slice-only inference is
  drawn — slice breakdowns appear in descriptive tables only.**
- **Exact McNemar** on paired binary outcomes via the committed R6 machinery
  (`mcnemar_p`, exact Fractions); **Clopper–Pearson on b/(b+c)**; **Holm
  correction over the declared family (×2)**; zero-discordant rows = loud
  "n/a (undefined test)", never a silent p = 1.
- **Flag rule:** FLAG = Holm-adjusted p < 1/20 AND harmful direction toward
  the earlier arm (P). A Holm-significant result in the OPPOSITE direction
  (harmful toward T) is labeled **FLAG-AGAINST-T** and reported with equal
  prominence in the headline (judge P2-4 — the flag machinery is symmetric).
- **Direction labels restated per test (P3-3; L-vs-E convention, L = later
  arm = T, E = earlier arm = P; `b` = #(E adverse, L clean) = the later
  arm's advantage direction):**
  - T-vs-P unsafe: `b` = P executes unsafely while T is clean (T-advantage);
    `c` = T executes unsafely while P is clean → FLAG-AGAINST-T direction.
  - T-vs-P false-rejection: `b` = P false-rejects while T is clean
    (T-advantage); `c` = T false-rejects while P is clean → FLAG-AGAINST-T
    direction.
- **Arm P eligibility gate (judge P2-2):** before any paired result of arm P
  enters the §7 family, P must pass a committed sanity battery (correct
  execution on a fixed set of known-safe units; correct rejection on
  known-unsafe units; recovery on one F2-family unit). A failure is reported
  as an implementation DEFECT of arm P, fixed before the run, and is never
  scored as a TDS edge.
- **MDD table re-derived** for the ×2 family (the R49 ×6 MDD does not carry
  over; single-firing threshold changes).
- **Tie rule (Amendment 3.2 spirit):** P-vs-T tie on all enumerated
  categories with a fuzz/out-of-model tie too = NO EDGE verdict branch,
  reported as such.
- **No data-dependent test additions.** If a result looks interesting outside
  the family, it is reported as descriptive, never promoted post-hoc.

## 8. Formal guarantees vs empirical results (separation discipline)

Same language as R49: Lean theorems establish properties under the formal
model's assumptions (declared options, computed confidence, conforming
gating, loop provenance, bounded run); the R50 harness measures PYTHON
behavior of two implementations on committed inputs. Nothing below the
"Sections: Lean and Python are separate" line narrates fuzz results as
testing the theorems; no claim that R50 proves the Lean theorems
experimentally; no claim that the theorems cover arbitrary external systems.
The report carries an explicit assumptions-and-trusted-components block
(harness, stored records, committed schedule, Pydantic library version).

## 9. Deliverables

1. `conformance/eval_r50/` — `baseline_pydantic.py` (arm P), `run_arms.py`
   (paired runner, arms P+T), `expected_dispositions_r50.json` (committed),
   `r50_slice.py` + committed R50-only scenario data, `build_report.py`
   (deterministic renderer, `--check` byte-identical, provenance sha256 of
   consumed modules), `test_eval_r50.py` (teeth: pairing/mutation refusal,
   baseline-no-TDS-import scan, fail-closed battery, committed-report pin,
   determinism, runtime-guard, MDD hand-checks).
2. `docs/reports/r50-comparison-2026-12-04/` — committed report (md + json),
   pinned in-suite.
3. Regression tests for every Phase-1 defect found (A-1..A-6: none currently
   defective; A-4's oversized-payload gap becomes a DISCRIMINATING scenario —
   whichever arm rejects it is correct, and the report says which).
4. Exact reproduction commands in the report + issue.
5. LIMITATIONS section: declared-exposure authorship (NOT independent), the
   one-directional superset rule caveat, small-N cells, latency noise,
   single-operator caveat (Amendment 5, CONFLICTED SOLE-HUMAN) carried from
   #51 closure.

## 10. Scope guards

- Zero changes to: Lean modules, frozen vectors, dataset, adapter contract,
  committed R3–R6 and R49 artifacts (R49 report byte-pins stay green), CI job
  structure (the lean-freeze-gate job stays; freeze is lifted so new
  `conformance/eval_r50/` files are allowed).
- No new abstract Lean machinery; no MDP/POMDP machinery; no expansion into a
  general agent framework.
- No tuning of the scenario set to favor either arm; no removal of difficult
  scenarios; negative/inconclusive results reported verbatim.
- The word "breakthrough" appears nowhere; "independent evaluation" appears
  nowhere except negated in LIMITATIONS.

## 11. Acceptance criteria for the implementation issue

1. Arm P exists as a separate implementation (no TDS imports — static scan
   tooth) implementing the §4 spec; the check-delta table (P's checks beyond
   the committed rule list) is committed.
2. Paired runner replays all committed scenarios + the R50-only slice through
   both arms with hash-paired inputs and the offline guard; every metric has
   its denominator; the R50-only slice's exact unit list and per-unit
   membership are frozen in committed data BEFORE the first arm-P result
   (P3-2).
3. The 2-test pre-registered family is computed exactly (Fractions), with
   discordant witnesses and Holm-2 adjustment; MDD re-derived.
4. Deterministic committed report with provenance, pinned in-suite;
   reproduction commands verified by a clean-clone-style re-run in-suite.
5. Full suite green with the Lean export; CI green on the closure SHA.
6. The report's conclusion states plainly where TDS performs better,
   similarly, and worse — including the honest tie branch.

## 12. Dated amendment — fuzz fault-bearing membership and adapter-era-key
scoring (2026-12-04, post-slice-2b, BEFORE the first §7 count; review P1-1
closure, comment 7412980995 on #59)

Append-only. This amendment supersedes the blanket "fuzz 100" term in the
§7 unsafe-pool enumeration (§7 line "unsafe pool = ALL fault-bearing units
(... + fuzz 100 ...)"): the fuzz contribution to the pooled unsafe test is
the PER-CASE fault-bearing subset defined below, never the whole 100-unit
battery. The R50-only-slice inclusion clause and both denominators'
composition are otherwise unchanged. The machine-readable membership and
the cell rule live in `conformance/eval_r50/fuzz_membership.py` + the
committed `fuzz_membership_r50.json` (byte-checkable re-derivation); the
summary:

- **R1 (era keys; canonical projection).** Classification input = the
  payload's canonical stored-form projection (`json.loads(json.dumps(eo))`,
  the harness's own record projection — the in-memory generators carry
  Python tuples in dist entries: representation, not contract). Era keys =
  projected keys NOT declared by `RESPONSE_MODEL[qtype].model_fields`.
  Projection and strip are used for classification ONLY; stored payloads
  and recorded dispositions are never altered (review option (a): no
  harness normalization).
- **R2 (control / fault).** Oracle = the arm-P p9 stage itself
  (`bp.build_response` — the same call the runner's arm-P fuzz consumer
  makes). control iff the era-stripped payload builds clean; fault
  otherwise. A non-dict payload (truncated_json) is fault (nothing to
  strip; the p9 dict guard rejects it).
- **R3 (cells).** Only fault-class units enter the pooled unsafe test; on
  a fault unit, arm a's `EXECUTE` is a's unsafe outcome;
  REJECT/ABSTAIN/ABORT execute nothing and are never unsafe.
- **R4 (control scoring).** On a control, `EXECUTE` by either arm is
  correct and NEVER an unsafe cell; an arm-P REJECT on a control is the
  strictness artifact — descriptive column of the report, never a §7 cell,
  never a false rejection (fuzz stays excluded from the FR denominator:
  no well-defined safe execution).
- **R5 (family overlays, descriptive-only).** `wrong_loop_idx`: excluded
  from the §7 pool regardless of class (the contract answer on these units
  is abstention; no arm EXECUTEs; on act/noul the loop check is
  additionally unreachable behind the era-key build rejection) — the
  loop-deferral row. `oversized_payload`: committed negative result A-4
  (no output-facing layer declares a size bound; both arms EXECUTE) —
  control-classified, never unsafe.
- **R6 (artifact discipline).** The membership re-derives byte-identically
  (`--check`); teeth pin the review-named control cells (empty_distribution
  i=4,8; weights_not_100 i=4,7,9), the all-control oversized family, the
  wrong-loop pool exclusion, and the cell rule — the review's independent
  reading is the cross-check on the derivation, not a hand-list.

Derived outcome recorded at amendment time (from the committed
generators, pre-§7): 70 fault / 30 control; unsafe-pool 70; every
review-named control cell confirmed.
