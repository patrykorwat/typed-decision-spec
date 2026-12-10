# typed-decision-spec

Machine-checked contract spec for **typed decision engines** — System 1
(single-pass, e.g. basal-2.0) and System 1.5 (looped, e.g. SanSi,
arXiv 2610.07730). Core Lean 4 only — no Mathlib, no external dependencies.

The pattern follows `radoskoppl/sejmbench` `docs/lean`: definitions in Lean,
golden vectors derived from the spec (never from an engine), sha256-pinned,
and a differential conformance suite. Scope is deliberately the **contract**:
typed answers, confidence gating, deferral, loop semantics. Accuracy and
calibration quality are empirical and stay in prose.

## What is proved (and where the claim comes from)

| Theorem | File | Contract claim |
|---|---|---|
| `Response` (structure) | `Basic.lean` | response is bound to the DECLARED options (`declared` is a field — a response pointing outside the caller's options is not constructible); K ≥ 2 enforced; `probs` is the integer core of `p ∈ Δ^K`: entries ≤ 100 and summing to 100 |
| `top_ge_100_over_K` | `Basic.lean` | normalization forces the top probability ≥ 100/K (pigeonhole) |
| `gate_conforming` | `Defer.lean` | the FULL gate contract: below the certified threshold the gate returns NO decision, and at or above it the gate DECIDES with the argmax payload — typed by `QType`, via the SHARED predicate `gateP` (one definition for gate, witness and export) |
| `selective_not_conforming` | `Defer.lean` | a gate that decides below threshold outside `act`/`tool` violates the contract — the REPORTED basal 2.8.1 finding as a type (one counterexample type kills the universal claim) |
| `isHard_K2` | `Defer.lean` | hard-answer boundary pinned (EVALUATION threshold, SanSi §4): for binary questions, hard answer iff confidence ≥ 75% |
| `runBin_length` / `budget_at` | `Loop.lean` | one run with T loops yields every budget 1..T (per SanSi §3; `h_0` is the token encoding, not a readout), and budget t's confidence sits at INDEX t-1 of the trace |
| `binConf_sound` | `Loop.lean` | **the trace and the Response contract are connected by construction**: every trace entry is the confidence of a CONSTRUCTED normalized binary response (`binResponseOf`) — a number impossible for the declared response shape cannot enter the trace |
| `reinjection_differs` | `Loop.lean` | re-injecting tokens each loop is a DIFFERENT model — demonstrated by a witness |
| `wrong_loop_never_decides` / `no_calib_never_decides` | `Loop.lean` | a calibration applies only at its own question type and loop index; without a calibration record the engine refuses |

`spec_T = 8` is pinned like sejmbench's `MIN_TRACK_RECORDS`: other budgets
are a `v2`, never a silent change. The exporter takes NO T parameter —
it reads `spec_T` — so a frozen budget cannot drift silently.

## Question-type scope (normative vs. deferred)

The current `Response` (single argmax over declared options, normalized
distribution) is normative for **`choice`** and — as of `TypedDecision/QTypes.lean`
— **`noul`** (the `BinaryResponse` witness: exactly two declared options;
`tieBinary` shows the no-decision boundary is a well-formed state) and
**`multi`** (the `MultiResponse` witness: **separate per-label binary
distributions with update locality** — `multi_set_independent` proves
the structural half; the statistical half is NOT claimed, since separate
marginals do not determine a joint distribution; labels are UNIQUE
(`labels_nodup`), `multiSet` indexes with `Fin` (no phantom labels), and
`gateMulti` returns a `MultiDecisionResult` that keeps the label–decision
mapping — proved length agreement, whole-collection deferral below the
threshold, and update locality). A multi question has **at least one
label** (`labels_nonempty`) — the empty collection is not a question,
and it keeps `Fin m.labels.length` inhabited.

**`score`** (as of v1.5, hardened v1.5.1, `TypedDecision/QTypes.lean`) —
a **scalar-value contract, deliberately NOT a `BinaryResponse` variant**:
`ScoreResponse` carries a `value` on the explicit [0, 100] scale
(`value_le_100`) plus a `confidence` in the Pct sense (`conf_le_100`)
**and the confidence's source loop** (`confidenceLoopIdx`) — separate
quantities, neither functionally determined by the other
(`value_differs_from_confidence`: 85 predicted with 55% certainty;
`same_conf_diff_value` — same confidence, different values;
`same_value_pair_differs` — same value, different confidences;
`same_conf_diff_loop` — different loops for the same confidence). The
**expected value** is defined EXACTLY (`exactEVnum`: Σ value·weight — the rational EV is
pinned by `expectedValue_floor` (100·EV ≤ Σ v·w ≤ 100·EV + 99) and
shown non-vacuous by `expectedValueTruncates` ([(0,50),(1,50)]: exact
1/2, integer 0); `scoreOfDist` builds the canonical response. Calibration
is a separate object (`ScoreCalib` — own τ, `threshold_le_100` as the
structural scale bound ONLY, and `loopIdx`); `gateScore` decides **with
the predicted value as payload** (`gateScore_payload_is_value`) and
abstains on a wrong loop (`gateScore_wrong_loop_never_decides`) and
below its own threshold (`gateScore_defers_below`). **Provenance
decision, recorded:** `confidenceLoopIdx` is *trusted adapter metadata*,
not a proof of origin (`loops_are_metadata` exhibits a response with
confidence 55 bound to loop 5 regardless of where the value came from);
full provenance would need a loop-indexed type — deliberately deferred,
and the deferral is now JUSTIFIED BY ARGUMENT, not asserted: the #36
provenance spike (`docs/score-provenance-spike.md`, 2026-11-29,
independently audited) evaluated four designs (metadata as-is; a
builder-pinned loop-indexed response; an exporter-only switch; a
full-strength loop-indexed type) and concluded **do not implement** —
the proved conf↔loop construction is not exercisable by the production
adapter (the adapter receives the confidence as supplied), the main
score export block is builder-infeasible (`score_value` is a raw
readout), and the binary/score asymmetry is grounded rather than
accidental: binary responses are loop-derived IN the model (the bridge
is loop-indexed by construction), score confidences are engine-reported.
**`gateScoreResult` is the public contract shape for gating results**
(`gateScoreResult_is_public_shape`): it carries BOTH loop indices —
the response's `confLoopIdx` AND the calibration's `calibLoopIdx` — so
the pairing travels with the decision and a mismatch becomes visible in
the value itself; plain `gateScore` stays the internal helper. Python
conformance: golden score from different loops, all gating branches
mirrored three-way (none / payload=value / wrong-loop, frozen == Lean ==
Python), per-label distributions compared, ill-formed responses (out of
scale in BOTH directions, non-integers including bool/float/str) rejected
by validation, EV=54 demo with exact numerator 5400.

For `act` and `tool` the semantics genuinely differ. **`act`** (as of
v1.6.3) is formalized as the **expected-cost contract with enforced
invariants**: `ActResponse` carries per-action cost distributions whose
entries are `CostEntry`s — each cost CARRIES its own scale proof
(`cost_le_max`, so an out-of-scale cost is unrepresentable at the entry
level; no separate caller obligation) — whose weights are normalized to
100 (`dists_normalized`), whose exact cost numerators EQUAL the
computed map (`nums_eq_map` — "computed, never supplied" holds for the
whole type), and whose `selected` is a minimum of the exact numerators
AND first-declared among minima (`sel_min` + `sel_first` over
`actions.idxOf` — a caller cannot silently select an expensive action,
and a tie cannot be resolved toward a later declaration). `ActCalib.τ`
is a **confidence threshold** (`threshold_le_100`, ≤ 100 — the gate
compares τ with `r.confidence`, never with a cost; MAX_COST is a
separate notion). `gateAct` decides with the action as payload and
abstains on wrong loop and below threshold. The tie-break is a PROVED
obligation, not prose: the export builds a tied response through
`actOfDists` (two actions with the same exact numerator 3000) and the
frozen tie vector crosses the whole Lean → frozen → Python bridge
(`act_tie_*`), with the Python golden test deriving the expected winner
independently (`nums.index(min(nums))` — the FIRST minimum). The
**public result shape mirrors score**: `gateActResult` carries the
decision AND both loop indices (`gateActResult_is_public_shape`), so
the conf-loop ↔ calib-loop pairing travels for act as well. The
selected index is guarded non-vacuous (`selected_idxOf_lt`). The
floor-lossy witness is normalized (`floor_loses_information`:
[(1,50),(1,50)] exact 100 vs [(3,50),(0,50)] exact 150 — same floor 1,
different numerators, weights summing to 100 on both sides). Every
exported act gate result is COMPUTED by `gateAct` over the constructed
response — no literal gate values. The Python mirror rejects negative
loop indices (mirror of `Nat` semantics).

**`tool`** (as of v1.7) is the **next-step contract**:
`ToolResponse` — the selected next step from a declared, non-empty,
duplicate-free vocabulary with a confidence (trustworthiness of the
choice itself, own loop) — `ToolCalib`/`gateTool` (payload = the
selected tool; abstains below τ and on wrong loop), `ToolDecisionResult`
(both loop indices travel; `gateToolResult_is_public_shape`),
`tool_selected_idxOf_lt` (non-vacuity). Deliberately NO cost model and
NO tie-break: the next-step choice carries no declared ordering
quantity (act is the cost-bearing sibling). At the contract level all
six question types are formalized, and all six are connected through
the typed `ResponseFor` family (below).

**`ResponseFor`** (as of v2.0 Phase A) is now in place: a dependent
family mapping each `QType` to ITS OWN contract structure
(`ResponseFor QType.act = ActResponse` etc. — all six dispatch
theorems are `rfl`), with a non-degeneracy witness per member
(`ResponseFor_inhabited`). The contracts keep their distinct
invariants by definition — this is a typed unification of the
assignment, NOT a flattening. The per-contract gates stay (their
payload and provenance types differ); the production adapter is built
on top of the family and bridge-integrated (Phase B, #18–#23 — see
Version history).

## Proof audit (current as of v2.21, re-verified 2026-11-29)

All 512 named top-level declarations of the library (`Basic`, `Defer`,
`Loop`, `QTypes`, `Supervise/Domain`, `Supervise/Safety`,
`Supervise/Exec`, `Supervise/Enforce`, `Supervise/Wire`,
`Supervise/Agent`) were checked
with `#print axioms`: every checked dependency set is a subset of
`[propext, Quot.sound, Classical.choice]` — **no `sorryAx`, no new
axioms**. Zero `sorry`/`admit` in any module. (The count is the
reproducible grep-based tally of top-level named declarations —
theorem/lemma/def/abbrev/structure/inductive lines —
freshly recounted at v2.21; the v2.1 entry's
"199" used an older, lower tally of `QTypes`; the two anonymous
`Inhabited` instances are not named and take the top-level count to
514.) The A6 recovery slice (#41, v2.20) was swept at its own commit:
all 15 new `RecoveryPolicy` declarations (the structure, the generic
authorization/deferral/witness core, the demo instance and its
witnesses) — axiom subsets ⊆ `[propext, Quot.sound]`, zero `sorryAx`.
The A6 closure round (#41, v2.21) was swept at its own commit: all 10
new declarations (the generic termination core
`recoveryPolicy_terminates_bounded`, the `policySchedule` combinator
family, `runStep_invariant_of`, the checker-rejection twin, and the 4
demo witnesses/discriminator) — axiom subsets ⊆
`[propext, Quot.sound]`, zero `sorryAx`.
The Enforce module (#40, v2.17) was swept at its own commit
(43 checked declarations, axiom subsets ⊆ `[propext, Quot.sound]`).
The Agent module (#50, v2.18) was swept at its own commit: all
96 checked declarations — zero `sorryAx`, zero `Classical.choice` (the
kernel and runs are fully computable). `Domain`/`Safety` are unchanged
since v2.5 apart from the #40/A5 rename (which touches no axiom set);
the v2.10 tally's 316 was stale by 4 — QTypes grew in the #30/#33
schema work. The suite count was re-verified against the current tree
after the R1 capture slice (57 tests).
Full `lake build` PASS (zero errors, zero warnings); full conformance
suite (57 tests, INCLUDING the Lean export — no `--fast`) passes with
exit 0. Scope boundary: the formal claims are the ones named in this
README; conformance tests mirror them in Python and are differential
(frozen == Lean == Python).

## Recorded design decisions (external review round, 2026-11-27)

Findings from the external audit that were verified TRUE but
deliberately NOT changed (each re-derivable from the code):

* **`probs_le_100` is implied by `sum_100`** (every element of a `List
  Nat` is at most its sum) — kept as an explicit field: the mirrors
  validate bounds in BOTH directions independently, and review v1
  demanded the invariants as fields. Same for `declared_len_2` vs
  `declared_pair`.
* **`ActResponse.exactCostNums` could be a plain `def`** — true; the
  field form is the accepted design and both forms make wrong supply
  unrepresentable. Not changed (avoided breaking the reviewed API for
  zero guarantee gain).
* **`distCostSum`/`exactCostNum`/`expectedCost` parallel the score
  machinery** — deliberate: the contracts are separate by design; the
  shared abstraction is the `ResponseFor` target (#16).
* **`gateMulti` takes a raw τ, not a `Calib`** — deliberate: it is the
  evaluation-side pointwise lift; loop binding is the structural
  layer's job (`LoopResponse`/`Calib`).
* **`loopIdx` is unbounded metadata** — the recorded provenance
  decision; the index-typed variant is named in `binLoopResponse`'s
  docstring as the full-strength version.
* **`binLoopResponse` can mislabel `qtype`** (e.g. `noul` over
  `["a", "b"]`) — true Tier-1 laxity; the fix IS `ResponseFor` (#16).
* **The loop layer is binary-only (K = 2)** — now documented in the
  `Loop` module docstring; multi-class readouts are the #16 target.
* **`MultiDecisionResult` carries no label invariants** — consistent
  with `ScoreDecisionResult`: result types carry provenance, response
  types carry well-formedness.
* **`gate`/`selectiveGate` parameter order vs `Conforming`'s** —
  cosmetic; the one-line wrapper stays.
* **`max_sub_ge` kept** despite being derivable from
  `top_ge_100_over_K`: that derivation needs the same max-atom case
  analysis (verified against omega), so the dedicated helper is
  cheaper than the "general" route.
* **Score provenance: do not implement (deferral justified)** (#36
  spike, 2026-11-29) — the deferred full-provenance option for
  `ScoreResponse` was re-opened and evaluated against four designs
  (keep metadata; builder-pinned loop-indexed response; exporter-only
  switch; full-strength loop-indexed type). Decision **C**: keep the
  trusted-metadata semantics. The builder-pinned guarantee cannot be
  mirrored by the production adapter (`_build_score` receives the
  confidence as supplied — the contract would gain a formal guarantee
  no real caller can exercise), the main score export block is
  builder-infeasible (`score_value` was then a raw `rd 2` readout — the
  literal was later removed as pure hygiene in v2.14 (#38); the
  projection does not add provenance), and the
  binary/score asymmetry is grounded, not accidental: binary responses
  are loop-derived in the model (the bridge is loop-indexed by
  construction), score confidences are engine-reported. The deferred
  hygiene candidate: exporter `score_conf_loop` as a projection of the
  constructed response (byte-identical, next frozen round) — CLOSED in
  v2.13 (#37).
  Details: `docs/score-provenance-spike.md`.
* **Generic gate over `ResponseFor`: do not implement (non-goal
  argued)** (#39 spike, 2026-11-29) — the last open deferral from the
  Phase A record was evaluated as a spike against four shapes (naive
  dependent gate; idiomatic `CalibFor`/`ResultFor` alias families;
  typeclass gate; generic property over the family). Decision **D**:
  keep the per-contract gates. The only content uniform across all six
  contracts is already factored into `gateP`; a family gate is either
  a dispatch table that no caller can consume without re-matching on
  `q` (and drops per-type provenance if naively `Option`-typed), or a
  property packaging six already-proven per-gate theorems with no
  consumer; the dispatch-keyed adapter mirrors would not shrink. Four
  revisit triggers recorded (loop-bound boilerplate growth,
  polymorphic proof vs code consumers, a Lean-side executable gate
  path, schema convergence). Judge audit (FIX-FIRST, 4×P1) applied in
  full; the decision itself assessed sound.
  Details: `docs/responsefor-generic-gate-spike.md`.
* **MDP foundation: NONE (deferred)** (#31 spike, 2026-11-28) — neither
  MDPLib (broken at HEAD: imports two files absent from the tree, 7
  `sorry` warnings in the modules that do build) nor
  LeanEconomics/DynamicProgramming `FiniteStates/MarkovDecisionProcesses`
  (builds clean, 2330 jobs, zero sorries — but ℝ-valued Mathlib theory
  pinned at v4.34.0) can be pulled into this core-only 4.36.0 project
  without accepting Mathlib (concrete probe: pinned Mathlib oleans
  rejected with `incompatible header`; a separate-Mathlib-workspace
  architecture was considered and rejected because a second toolchain
  cannot share kernel-checked types with this repo's modules). The
  finite-horizon exact-Nat machinery this repo would need is measured
  by the probe (horizon-indexed W^t scaling, no division; ~130 lines
  mechanical core with non-vacuous invariants; full 5–10-state demo with
  Bellman optimality estimated 350–650 lines, flagged as extrapolation);
  a future experimental `typed-decision-mdp` package would be core-only
  with both libraries as references only. Full report:
  `docs/mdp-foundation-spike.md`.

## Confidence semantics for evaluation data (act and tool)

**`act`** — the confidence of `ActResponse`, with its own loop
(`confidenceLoopIdx`), describes **the trustworthiness of the action
choice itself**: how much the model trusts that the selected action is
the right one. It is NOT the magnitude of a cost, and NOT the
certainty of a single cost forecast. Its measurable correctness
criterion lives in evaluation data, OUTSIDE this model (module
docstring, `QTypes.lean`); this README fixes the definition that any
collection and labeling protocol MUST use when judging act confidence:

* a labeled act item records the action that SHOULD have been chosen
  and whether the model's selection was correct — confidence is scored
  against **selection correctness**, never against the cost value and
  never against a per-forecast error;
* when scoring, use the confidence carried by the SAME response as the
  selection (the `confLoopIdx`/`calibLoopIdx` pairing of
  `gateActResult` — a mismatch means the score does not describe the
  gated decision).

**`tool`** — the same discipline, with the next-step-specific reading:
the confidence of `ToolResponse` measures the trustworthiness of the
NEXT-STEP CHOICE — whether the selected tool was the right next step
for the state and goal. It is scored against **selection correctness**,
and explicitly NOT against the technical success of the tool
invocation: a correctly chosen tool may still fail at runtime, and a
tool may execute cleanly although it should not have been used at all.
The same pairing requirement applies (`confLoopIdx`/`calibLoopIdx` of
`gateToolResult`).

The formal side (separate quantity, own loop, gate abstention) is
proved above and must not drift from the evaluation protocol's
wording. This is the definition referenced by issue #14 (act) before
closing, extended to tool with its own reading.

## Three thresholds, kept apart

1. **HardAnswerThreshold** (`isHard`) — evaluation-only (SanSi §4 metrics:
   an unanswerable item is right when the model gives no hard answer,
   top probability below (1+1/K)/2). NOT a production gating policy.
2. **CalibrationThreshold** (`Calib.τ`) — operational, question-type
   specific, from `basal-calibrate`. `certified : τ ≤ 100` is only the
   structural bound of the stored number; statistical certification is
   empirical and outside this model. The frozen pin carries the
   calibration threshold separately from the evaluation boundary.
3. **DecisionGate** (`gate`) — the policy consuming a calibration.

## The basal 2.8.1 max_error finding: reported, not independently certified

Observed on a live basal 2.8.1 server (2026-11, recorded in the
basal-serve workflow notes): `max_error` accepted in the payload with
zero deferrals below the certified threshold on `choice`/`noul`/`score`/
`multi`; only `act`/`tool` gated. NOTE: the published v2.8.1 API docs
describe `max_error` for choice/noul/score with an `abstain` result
field — that docs/behavior gap is itself part of the finding, and this
repository does not contain an independent HTTP reproduction.
Status: **reported finding, reproduction pending** (`selectiveGate` /
`UngatedEngine` encode the *class*, not the verified instance).

## Conformance bridge (three-way, with explicit boundary)

`test-vectors/tier1.json` carries Tier-1 golden vectors derived from the
spec's pinned integer math, frozen and sha256-checked (`vectors_sha256`,
canonical form with the field removed). `conformance/conformance.py` runs
a three-way differential test:

1. **Lean** — `conformance/ExportVectors.lean` computes the expected
   values FROM the proved definitions: `runBin` (not a re-derived map),
   `isHard` via its Decidable instance (not a duplicated formula), the
   shared `gateP`, and `spec_T` (no CLI T to drift). This closes the
   "generator implements its own math" gap for the definitions that are
   actually proved about.
2. **Frozen** — the sha256-pinned vectors.
3. **Python engines** — `ReferenceEngine` must match every vector;
   `ReinjectedEngine` (re-injects tokens) must DIVERGE and match its own
   frozen trace (executable twin of `reinjection_differs`);
   `SwappedReadoutEngine` (heads assigned to wrong loops) must DIVERGE
   (per-loop readout is testable); `UngatedEngine` must violate
   conformance below the calibration threshold for every affected
   question type while `act`/`tool` stay gated; a calibration fitted at
   loop 3 must not gate loop 8 even when its threshold would decide
   there (twin of `wrong_loop_never_decides`).

**Boundary of the three-way check** (stated, not hidden): it covers the
ITERATIVE part of the pipeline — trace, `isHard`, gate. `encode`
(sha256 → h0) exists only in Python and is asserted against the frozen
h0; the Lean export receives H0 precomputed, because sha256 is not in
Lean core. The hash stored next to the data detects accidental drift;
provenance is the git history of `gen_vectors.py` plus the Lean export
run recorded in CI logs.

```
lake build                                # the proofs (zero errors)
python3 conformance/conformance.py        # 57 tests incl. the Lean export, exit 0
python3 conformance/conformance.py --fast # skip the Lean exports
```

## Contract schemas (#30): Lean as the single source

`schema/contracts.schema.json` (JSON Schema draft 2020-12) and
`schema/contracts.d.ts` are GENERATED by `conformance/gen_schema.py`
from the Lean export `conformance/ExportSchemas.lean`: every field list
is emitted by a NAMED-FIELD constructor match over a CONSTRUCTED demo
response (a renamed or removed Lean field breaks that build), and every
sample value — including the gate results' payloads, in BOTH the
deciding and the abstaining branch — is computed by the spec's own
gates at honest call sites. The schema uses `"type": "integer"` for
`Pct`/`Nat` fields (JSON Schema rejects booleans there, mirroring the
strict-int Python mirror), a `const` pair for the proven
`declared_pair`, and `| null` payloads for the gated results;
`CostEntry` travels the mirror's wire form (a `[cost, weight]` pair —
the Lean structure's two fields in declaration order).

The artifacts are CONFORMED, not just self-consistent: the suite's
drift test validates every embedded example and every production
adapter output (`build`/`decide_*` over engine readouts) against the
emitted schema, requires negative probes (booleans, floats,
out-of-scale ints, a swapped YES/NO pair, extra fields) to be
REJECTED, and checks byte-identical regeneration with non-vacuity
teeth (a corrupted temp copy of either artifact must fail the
comparator the `--check` CLI uses). TypeScript has no int and erases
types at runtime — the TS file documents that runtime integer/boolean
rejection lives in the JSON Schema and the Python mirror (no `tsc` in
CI: the image has no Node).

Not expressible in JSON Schema and instead enforced by the mirrors:
cross-field bounds (`argmax < len(declared)`), the normalization sums
(`probs.sum = 100`, `distCostSum = 100`), `conf = probs[argmax]!`,
`selected`'s membership and optimality (min exact cost + first-declared
tie-break for act, membership for tool), the multi `len_match`
pairing, and the calibration/response loop-match rule.

The supervisory layer joined the same pipeline in #34 (per the #33
design note): four pipeline-generated defs — `SupervisorySystem` (the
`DecisionSystem` index-table wire encoding: vocabularies with
`uniqueItems`/`minLength`, boolean tables that reject 0/1, depth-3
`uniqueItems` on successor cells, nullable `interpret` via
`anyOf[integer ≥ 0, null]`), `SupervisedVerdict` (the wrapped gate
verdict, the `BinaryGateDecision` precedent), and `BoundedRunStep` /
`BoundedRunTrace` (the `CostEntry` non-object precedent). The embedded
`SupervisorySystem` sample is the `demoWire` serialization computed in
Lean — never hand-transcribed tables — and the suite's drift test now
closes the triangle on the schema side: the frozen `sup_*` tables (as
assembled in the schema's field order) validate against the def, EQUAL
the Lean-embedded sample field-for-field, and equal the Python mirror's
independent recomputation; the frozen `saf_gated_*` verdicts validate
wrapped and the frozen `exec_*` shapes validate against the run defs;
31 shape-level negative probes (bool/float/string/`-1`/`null` indices,
0/1 in boolean tables, missing/extra fields, non-unique/empty
vocabularies, empty proposal rows, duplicate proposal/successor
indices, flattened transition rows, empty outer tables, wrong-arity
run steps) are rejected BY THE SCHEMA. What the schema cannot express
stays mirror-enforced: the tables' cross-field bounds (proposal index
< observations, successor index < states, interpret index < actions),
row/column rectilinearity, `admissible ⇒ non-empty transition cell`,
and the `safe` consistency (`safe[i][j] ↔ admissible ∧
∀ successors invariant`) — for `safe` this closed a REAL gap (#34):
`_SupervisoryMirror` now validates an incoming `safe` table against
its own recomputation, so a forged `safe` (the deploy-from-ready case)
fails the mirror even though it passes the schema.

## Supervisory layer, part 1 (A2): the demo DecisionSystem

`TypedDecision/Supervise/Domain.lean` (#26) implements the layer that
answers a different question than the response gates: not "is this
response conformant?" but "can any behavior of the model and
environment, within the declared model, violate the system's rules?" —
over a NONDETERMINISTIC transition RELATION (`transition` returns the
set of possible successors; no weights, no probabilities — `Response.probs`
is NEVER a transition kernel). `DecisionSystem` carries the D1/D4
non-vacuity obligations as CONSTRUCTION-TIME fields (`proposals_nodup`,
`proposals_nonempty`, `transition_nodup`, `admitted_transition_nonempty`):
a duplicate successor, an empty proposal list, or an ADMITTED action with
no modeled outcome is unrepresentable — the mirror of the `labels_nodup`
discipline. `SafeAction` = admissible AND every modeled successor
preserves the invariant; the demo deploy pipeline proves the gap
CONCRETE (`demo_deploy_not_safe_ready`: deploy from `ready` may land in
`failed`) and carries the non-vacuity witnesses as named lemmas (failure
and success outcomes reachable, a refusal, a rejection, hold safe in
every invariant state).

Conformance (frozen keys `sup_*`, sha-pinned in `tier1.json`): the export
reads the raw tables (vocabularies, proposals, admissibility, invariant,
transition, interpretation) from the CONSTRUCTED `demoSystem` projections
— the `rfl`-bridges pin them to the demo functions — plus the safe table
from `demoSafeB`, which `demoSafe_iff` proves IS `SafeAction` (a Bool
mirror with a bridge, not a parallel definition). The Python mirror
writes its tables INDEPENDENTLY from the documented semantics and closes
the triangle; `test_supervise_golden` additionally re-derives the
non-vacuity witnesses FROM the frozen tables (a table that loses the
failure outcome fails conformance even if all three layers agree), and
`test_supervise_rejects` mirrors the construction-time obligations as a
validator (each malformed system raises).

## Supervisory layer, part 2 (A3): the safety theorems

`TypedDecision/Supervise/Safety.lean` (#27) proves the three guarantees
of the design note over the A2 domain. `interpreted_actions_admissible`
(renamed from the overclaiming `safe_actions_only` in #40/A5 — the
gate-free theorem proves ADMISSIBILITY, not safety; enforcement lives in
`Supervise.Enforce`): a DECIDED
(non-deferred) action is admissible — with the instantiation's
coherence (`InterpretCoherent`: whatever `interpret` licenses is
admissible) as an OBLIGATION, the mirror of `sel_min` on `ActResponse`;
the demo discharges it (`demo_interpret_coherent`). `all_successors_safe`:
stepping through a `SafeAction` lands in an invariant state — the
induction step the bounded execution of #28 will iterate; the demo
instantiation is quantified over the model carrying a FAILURE successor,
so the guarantee is not vacuous. `defer_on_uncertainty` (the D2
bridge): the supervisor's observation carries the gate's `Option`
verdict (`gatedInterpret`); an abstention — below τ, wrong loop, or no
calibration record — PROPAGATES as a deferral and can never be silently
repaired into an action (`gated_never_decides_on_abstention` plus the
per-cause mirrors `gated_defers_below` / `gated_defers_wrong_loop` /
`gated_defers_no_calib`); the rfl-bridges `gated_on_decided` /
`gated_on_abstention` pin the single-source discipline. The rejection
witness (`demo_gated_rejection_witness`) shows the converse direction:
even a DECIDED gate cannot force an action on junk — the gate's payload
never bypasses the interpretation map.

Conformance (frozen keys `saf_*`, pin `f0aaad19…`): the export computes
every verdict through the proved definitions (`supervise`,
`gatedInterpret`, `gateLoop`) — the decided case at the boundary
(τ = conf(5), payload = the action), the below-τ case at conf(5)+1, the
WRONG-LOOP case at conf(8)−1 against the loop-8 response (τ-isolating:
the threshold alone would decide), the no-record case, and the
rejected-unsafe case (deploy-from-ready: interpretable AND admissible —
it would execute absent the supervisor — but NOT safe, with the failure
successor visible in its successor table; at A3 the layer only DESCRIBED
this case — the A5 enforcement below actually BLOCKS it, `enf_deploy_ready`
= `rejected`). The Python mirror
(`test_supervise_safety_golden`) is written independently from the
documented semantics, asserts the τ-isolation setup on ITS OWN engine
readouts, re-derives the all-successors and decided-admissible tables
from the mirror tables, and ties `sup_safe` = admissible AND
all-successors-invariant back to the A2 frozen table.

## Supervisory layer, part 3 (A4): bounded execution and recovery

`TypedDecision/Supervise/Exec.lean` (#28) turns the A3 guarantees into a
bounded executor over the declared `DecisionSystem`. `pick` is the PINNED
resolution of the nondeterministic transition relation (the head — a
relation needs a rule to run; `pick_mem` proves the resolved state is a
real successor of an admitted action, the hpick discipline). `runStep` is
the action-layer mirror of `defer_on_uncertainty`: a DEFERRED observation
holds the state in place and executes nothing (count 0); a decided action
executes through `pick` (count 1). `boundedRun` mirrors the `Loop`
module's `iter`: structural recursion on a pinned `Nat` budget, one
gate-checked observation consumed per step from the schedule — the only
input stream between steps, no untyped re-injection. `runSteps_le` is the
budget theorem: a bounded run executes at most `t` actions, by
construction. `ScheduleSafe` restricts the licensing obligation to the
observations the schedule can DELIVER (at invariant states), and
`boundedRun_invariant` is INVARIANCE: from an invariant state, a run
under a `ScheduleSafe` schedule ends invariant — the iteration of
`all_successors_safe` over the budget. `Recoverable` makes the D4
outcome-coverage obligation constructive: from every non-invariant state
reachable through an admitted action there is a LICENSED one-step path
back to an invariant state (`demo_recoverable` discharges it for the demo:
every such state is `failed`, and `oRollback` licenses `rollback` →
`ready`). The demo witnesses are computed through the REAL definitions
(the `reinjection_differs` precedent): the recovery run lands in `ready`,
the retry schedule defers and cannot re-execute the failed deploy
(`demo_deploy_not_licensed_from_failed` is the structural cause), the two
runs DIFFER (`demo_recovery_differs_from_retry` — no silent retry), and a
hold-schedule run reaches its budget exactly.

Conformance (frozen keys `exec_*`, pin `ad5d039b…`): the export computes
every value through the proved definitions (`boundedRun` / `runStep` /
`runTrace`, zero literals) — the failure→recovery step
(`[failed,1] → ready`), the uncontrolled retry (`[failed,0]`, with the
deploy-not-licensed structural cause exported beside it), the
no-silent-retry difference, the run REACHING its bound (hold schedule,
count = budget = 5), the defer-only run (abstention holds the state at
budget scale, count 0), the visited-state trace (`failed → ready → ready`,
length = budget + 1), the computed invariance face of
`demo_boundedRun_invariant`, and the structured recovery-path witness.
The Python mirror (`test_exec_golden`) implements the bounded run
independently from the documented semantics, asserts the setup makes each
case discriminating (the retry deferral is caused by the STATE — the same
`oDeploy` decides from `ready`), re-derives every frozen value, checks the
budget invariant (0 ≤ count ≤ budget) and strict types in both
directions.

## Supervisory layer, part 4 (A5): active safety enforcement

`TypedDecision/Supervise/Enforce.lean` (#40, per
`docs/supervisory-enforcement-design.md` — judge-audited before the code
existed) closes the gap the A3 layer only DESCRIBED: nothing blocked an
admissible-but-unsafe decided action, and the executor consumed raw
interpretations. Four notions are now split explicitly: admissible (the
declared policy), `SafeAction` (every modeled successor preserves the
invariant), `AuthorizedAction` — gate-decided AND interpreted AND
check-passed, with a SEALED constructor (`private mk`): the object
carries its full evidence chain (observation, decision payload, action,
interpretation proof, `SafeAction` proof) and cannot be minted outside
the module — and the three-way `SupervisedOutcome`: `authorized` /
`deferred` / `rejected`. Deferral is UNCERTAINTY (gate abstention or an
uninterpretable proposal); rejection is SAFETY-REFUSED (a decided,
licensed proposal the checker declined to certify — with the demo's
complete checker, `demoSafe_iff` being an iff, provably non-safety).
`enforce` composes verdict dispatch → interpretation → check in ONE
function (`enforceGated` composes the gate in front); the behavioral
theorems pin the dispatch (`enforce_authorized_spec`), prove that a
decided licensed UNSAFE proposal is rejected from soundness ALONE
(`enforce_rejects_unsafe`), and tie the authorized branch to the frozen
`gatedInterpret` bridge (`enforce_authorized_matches_gated`).

The enforced executor closes the bypass: `execStep` consumes ONLY an
`AuthorizedAction` (no raw-proposal signature exists) and
`safeRunCons`/`safeRun` dispatch EVERY step through `enforce`, with a
structured `SafeRunResult` (state, executed, deferred, rejected —
rejection and deferral stay OBSERVABLE in the run record). THE KEY
THEOREM: `safeRun_invariant` — from an invariant state, an enforced run
ends in an invariant state under ANY schedule, with NO `ScheduleSafe`
hypothesis (contrast `boundedRun_invariant`): enforcement itself blocks
or defers every unsafe step, and each authorized step's successor
preserves the invariant by the payload's OWN evidence field
(`execStep_invariant` — the pick contract: for an authorized action the
D4 obligation makes the empty-successor stutter unreachable). The
legacy `supervise`/`runStep`/`boundedRun` stay frozen-pinned with their
documented bypass. `safe_actions_only` was renamed to
`interpreted_actions_admissible` (repository-wide) — the gate-free
theorem proves admissibility, not safety.

Conformance (frozen keys `enf_*`, pin `e72ec7a1…`): the export computes
every value through the proved definitions (`enforce` / `enforceGated` /
`safeRun` / `demoSafetyChecker`, zero literals). The DECISIVE case:
`ready + oDeploy` under a DECIDED gate (the real `gateLoop` at the
loop-5 boundary, verdict exported beside the outcome) → `rejected`, with
the refused action named; the setup exports the whole grounding chain —
the gated bridge licenses deploy (`enf_deploy_gated_licensed`), the
UNENFORCED executor really executes the same proposal
(`enf_unenforced_executes`; the head resolves `deploying` — the refusal
is grounded in the modeled FAILURE successor
(`enf_failure_in_relation`), not in the head), and the safe table
refuses (`sup_safe` = false). The two deferral causes (below-τ gate,
junk) are exported as `deferred` — DISTINCT from `rejected` on the SAME
proposal. The enforced runs carry their counters: the deploy schedule
REJECTS every step (rejected = budget = 3, deferred = 0 — not a
deferring no-op), the hold schedule EXECUTES every step (executed =
budget = 3 — not a silent no-op), both end invariant. The export also pins EXECUTOR granularity on a state-CHANGING safe
transition (rollback from `failed`: licensed, safe, authorized, and the
step really moves the state — a no-op `execStep` would fail) and the
discriminating run shapes: the MIXED schedule (rejected, authorized,
deferred — all three arms AND the step-indexing in one run) and the
ALL-DEFER run (the abstaining gate at budget scale), plus the run-level
conservation theorem (`safeRun_conservation`: executed + deferred +
rejected = budget). The Python mirror
(`test_enforce_golden`) is written independently from the documented
semantics with the four setup asserts on ITS OWN engine readouts, the
reject-vs-defer discriminator on the SAME proposal, the non-vacuous run
pair, run conservation and strict types (bool rejected where ints are
expected; the enf_* key sets must agree between export and frozen).

## End-to-end execution (A6, #41): one supervised path, relation, recovery

`TypedDecision/Supervise/{Exec,Enforce}.lean` (per
`docs/a6-execution-design.md` — judge-audited before any code) closes
the second-tier findings of the 2026-11-29 review. Landed so far:
the executor slice (ONE supervised path — the raw `runStep`/`boundedRun`
bypass retired; `safeRun` retired as a name; proposal-bound
state-dependent schedules with the machine-checked non-vacuity
`restricted_junk_not_proposal`; the named initial-invariant obligation
`demo_ready_invariant`; `exec_*` re-derived through the new path, pin
`1210d33a`), the relation slice (`SupStep`/`SupTrace` over ALL modeled
transitions, gate-parameterized through `gatedInterpret`, all-traces
invariance `supTrace_invariant` with the named `hinv`, the GENERIC
correspondence `boundedRun_is_SupTrace` — every enforced run IS a trace
derivation — and the branching non-vacuity `br_step_second_successor`;
theorems only, zero frozen churn), and the recovery slice:

- **A6-D6, the constructive recovery policy.** `RecoveryPolicy` is a
  STRUCTURE with its obligations (mirror of `SafetyChecker`, judge
  P1-3): the Bool invariant mirror with its iff-bridge (decidability
  without `Classical.dec`) and a nomination function returning a
  PROPOSAL-BOUND `ScheduledObs` — the policy nominates, the supervised
  pipeline disposes (an action-returning policy would be a second,
  ungated decision channel). The generic core:
  `recoveryPolicy_authorization_executes` (the gate-authorized one-step
  run executes the nomination and lands invariant BY THE PAYLOAD'S OWN
  EVIDENCE — no invariant hypothesis on the start state, so recovery
  from a failure state is covered), `recoveryPolicy_gate_deferral_holds`
  (a deferring gate terminates nothing), and `recoveryPolicy_witnesses`
  (the nomination, once licensed and check-passing, IS the `∃ o` of the
  `Recoverable` conclusion — no parallel recovery facts).
  `boundedRun_one_eq_runStep` pins the single/multi-step agreement at
  t = 1 as a generic equation. The demo instance
  (`demoRecoveryPolicy`: rollback at `failed`, NOTHING at invariant
  states) carries the named witnesses: progress (from every
  non-invariant state the nomination is licensed and check-passing),
  precision (`demo_policy_none_at_invariant`), the soundness mirror
  (`demo_policy_sound` — the `safeCheck` pattern), the gate-authorization
  discharge on the REAL `demoGate`, and termination
  (`demo_policy_terminates`: the one-step run on the POLICY schedule
  ends invariant with `executed = 1` — via the generic core, not a
  positional `rfl`) plus the A4 bridge
  `demo_policy_witnesses_recoverable`.
- **Frozen (`exec_policy_*`, 7 keys)**: the nomination table over all
  demo states (`null` at invariant states — the policy acts only where
  recovery is needed), the schedule-failure-face nomination, the
  one-step policy run `[ready, 1, 0, 0]`, its deferring-gate twin
  `[failed, 0, 1, 0]` (the discriminator: the GATE, not the state or
  the schedule, decides whether recovery terminates), and the computed
  termination facts. Canonical procedure: no-drift on every existing
  key, pin repinned **67ea1d90**. The Python mirror
  (`test_exec_policy_golden`) recomputes each value through its OWN
  policy + enforced pipeline with the gate-isolating setup asserts and
  strict types in both directions; the `exec_*` bridge loop carries the
  new keys; both runs validate against `BoundedRunStep`.

## The budgeted-agent demonstrator (#50)

`TypedDecision/Supervise/Agent.lean` (per
`docs/budgeted-agent-demo-design.md` — judge-audited FIX-FIRST before
the code existed) replaces the abstract deploy scenario with ONE
practical task the C-comparison (#49) will consume: an AI agent
executing PRICED operations under a budget, per-operation permissions,
an approval policy, and a step limit. The state is concrete
(`initial`/`spent`/`remaining` Nat counters, run-constant grant flags,
the per-run `needApproval` config, and a last-operation status
`ok`/`unknown`/`halted` — `unknown` is the modeled tool timeout, whose
effect is assumed applied, which is what makes the retry question
real). The transition relation is genuinely nondeterministic (D3): a
priced op has TWO modeled successors — debited-`ok` and
debited-`unknown` — and the run resolves them with the pinned HEAD
rule while the timeout branch stays witnessed EXISTENTIALLY in the
relation (`ag_timeout_successor_real`).

The module demonstrates A2–A4 plus a FOUR-WAY SPECIALIZATION of the A5
pattern, with three deliberate divergences (G2, each recorded in the
note): (a) a malformed/inapplicable proposal is `rejected`, not
deferred — for a closed vocabulary that is KNOWN-bad model behavior;
(b) a licensed action the policy refuses is `rejected` with the action
named (the kernel consults interpretation and admissibility
SEPARATELY); (c) `needApproval ∧ a = op2` → `escalated`, checked AFTER
admissibility, carrying the same sealed evidence. Scope honesty: the
module does NOT call `Enforce.enforce` (the divergences make the shared
three-way kernel unusable for the matrix) and re-establishes the A5
guarantees for its own kernel — the SEALED `AgentAuthorizedAction`
(`private mk`, full evidence chain), the non-bypassable executor
(`agentExecStep` consumes only sealed objects), kernel soundness
(`agentKernel_authorized_safe`/`_policy`), totality/disjointness of the
four outcomes, and the run-level theorems: `budget_preserved` (with the
well-formedness hypothesis [J12]), `agentRun_flags` (permissions are
run-constant, G6), `agentRun_sum_le` with the four counters each ≤ t
(equality ONLY under the no-terminal-stop precondition [J1]),
`no_silent_retry` (priced-precise: from `status = unknown` only
`confirm` — the priced resolution — or `halt` remain certifiable),
`halt_absorbing`, and `agentRun_escalate_stops` (a human is now in the
loop; autonomous continuation would be fiction). `halt` is the escape
hatch exactly when nothing else is AFFORDABLE at the current status
(`agentHaltAdmissible`: both ops exceed the remaining budget, and
confirm too in the `unknown` state — permissions and status apply as
modeled), covers the timeout-no-recovery AND ok-but-poor cases, debits
nothing, and the supervisor never SYNTHESIZES it — the stream must
nominate it.

Conformance (frozen keys `ag_*`, pin `dcc00242…`): all eight matrix
rows are exported as computed kernel results — every kernel export and
every run passes the REAL computed verdicts (`gateLoop` on the pinned
calibration; no raw `(some 0)` literals remain), the gate verdict is
exported BESIDE the outcome where the gate participates (the
τ-isolating pattern from A5) — plus the scenario tables (states,
costs, interpret, admissible, the full transition relation), the
WRONG-LOOP kernel case (the loop-5 twin of the pinned calibration vs
the loop-0 response; its τ and loop AND the responses' confidences and
loop indices are exported, so the mirror recomputes the gate itself and
asserts the deferral is index-caused, not τ-caused), the
KERNEL-PRECEDENCE probes (an approval-required op2 the policy refuses
is `rejected`, not escalated — step 3 before step 4; op1 at the SAME
approval-config state is authorized; a deferred verdict on the SAME
state+proposal that row 2 rejects — step 1 before step 3; op2 at s0
authorized — needApproval is the escalation's only trigger; a
budget-only refusal on the well-formed poor state), and nine computed
runs (all-defer vs all-execute; the mixed run exercising the authorized
and deferred arms with step-indexing; escalate-stops; both halt cases
at fuel 3 with counter sum 1 < 3 — the terminal-stop guard, not fuel
exhaustion; halt-absorbing; retry-vs-confirm from the SAME timeout
state — the retry schedule REJECTS, confirm RESOLVES). The Python
mirror (`test_agent_golden`) is written independently from the design
note's §1 state model and §3-G2c decision tree (not from the Lean
code), asserts the frozen scenario tables against the note's own
independently specified states and vocabularies (no circular input
loading), and carries the setup asserts: the pinned τ really
discriminates (decides conf 100, abstains conf 55), the wrong-loop
calibration would decide were the index ignored, the approval state
differs from s0 ONLY in needApproval, the halt escape condition holds
in poor/stuck but not in s0, the timeout successor is real, the
escalated run stops (counter sum 1 < 5 fuel), budget is real (the
executing run debits every step to spent 90 / remaining 10) and
conserved on EVERY run, flags are run-constant per starting state, and
strict types element-wise (bool rejected where ints are expected and
vice versa; the ag_* key sets must agree between export and frozen).

## Empirical evaluation harness (#29): coverage vs selective risk

`conformance/eval_harness.py` is a deterministic, fully reproducible
eval script over the reference engine and the production adapter
(pinned seed/data, no RNG, no clock — a rerun regenerates the report
byte-identically). It measures whether the contract layer's gating
reduces concrete error classes: per contract type it reports the
RISK-COVERAGE TRADE-OFF (selective classification protocol — Chow 1970;
El-Yaniv & Wiener 2010), never abstention alone, plus structural misuse
checks (wrong-loop decisions through the honest call sites, payload-vs-
confidence confusion). The committed report lives at
`docs/reports/eval-selective-risk-2026-11-28.md` (+ JSON twin) with the
explicit "what these numbers do NOT license" section: none of these
numbers is a theorem, nothing here enters Lean or the frozen vectors,
and no threshold is certified for production use. Every reported
decision — headline and sweep — is made through the adapter's honest
call sites; three noise/confidence regimes keep the curves falsifiable
(BASE ±16 — under which binary risk at τ ≥ 67 is zero by construction
of the noise bound; HEAVY ±45 — flips possible at any confidence;
CORRELATED confidence for score/act/tool — derived from the noisy
signal's own margin, alongside the independent-stream baseline), plus a
deterministic Learn-then-Test comparison (Bonferroni union bound over
the τ grid, Clopper-Pearson bounds at δ/K, system-level split for
multi) under a stated exchangeability idealization, and per-row
finite-sample uncertainty (CP upper bounds / MAE standard errors).
Headline at the pinned operating point (τ = 75, calib loop 5; N = 500
per binary/scalar dataset, 200 multi systems): the binary family shows
the risk-coverage trade-off (choice error 0.088 ungated → 0.000 decided
at ~51% coverage in the base regime; 0.216 → 0.084 heavy; noul
likewise; correlated act 0.082 → 0.000, tool 0.18 → 0.042), while the
independent-confidence baseline rows for score/act/tool show gate
coverage without a modeled risk benefit; whether a real engine's
confidence tracks its selection accuracy is an empirical calibration
question, not a contract property.

## Scope — read before citing

* This is a spec artifact: it proves properties of the **specification**.
  The conformance bridge provides frozen Tier-1 vectors and differential
  testing for the pinned integer math. This is fixed-sample regression
  testing, **not** a machine-checked equivalence between the spec and any
  real engine (basal, SanSi or otherwise).
* Percentages are the integer core (`Pct = Nat`, bounded and normalized
  on `Response`); calibration files stay decimal. Extended contract
  surface (probabilities as exact distributions, `extract`, `multi`
  min/max, error costs) is Tier-2 and outside this revision.
* Settling behaviour of loops (SanSi §5.2: 89.1% of answers final by
  loop 4, fixes/breaks ~3:1 until loop 5) is EMPIRICAL — deliberately
  not a theorem.
* Refusal of quantized checkpoints without readable scales (the basal
  2.8.1 `-FP8` fix) is an engine invariant of the same refusal class as
  `no_calib_never_decides`; a first-class theorem needs a weights model
  and is Tier-2.

## Two reports (D-R3-15, the two-reports convention)

Per release, this repo maintains TWO distinct report artifacts — they answer
different questions and are computed by different machinery:

1. **Formal Conformance Report** — what the system MATCHES: whether the
   implementation agrees with the declared contracts. Computed by
   `conformance/conformance.py` + the Lean spec (frozen Tier-1 vectors,
   three-way differential bridge, supervisory/eval teeth) in CI; lives in
   the repo (frozen vectors + the check suite). Green, or the release is
   broken.
2. **Real Model Evaluation Report** — whether the system is WORTH USING:
   per-QType metrics (accuracy/ECE/NLL/Brier/act cost regret/tool
   next-step error/MAE·RMSE·bias), cost, latency, and the
   decided/abstained/invalid taxonomy of the pinned engine over the frozen
   dataset. Computed by `conformance/eval_r3/` (`run_eval.py` →
   `metrics.py` → `build_report.py`) from committed capture records; lives
   in `docs/reports/r3-eval-<date>/`.

Standing rule: conformance green says NOTHING about real-model quality,
and vice versa. The evaluation report is byte-identically regenerable from
the committed records (`build_report.py --check`).

## Version history

* **v2.92** (2026-12-10, #68 VALUE-AUDIT closure): NEW
  `docs/reports/value-audit-2026-12-10/report.md` — the value audit demanded by
  the #67 direction decision (phase 1): pre-registered methodology (judge
  APPROVE-WITH-FIXES, fixes applied pre-execution), frozen 11-entry population
  (9 live operator decision points + 2 designed Basal flows), per-candidate
  verdicts against named conventional comparators, judge pass on the verdict
  table (ACCEPT-WITH-FIXES 2×P1/3×P2 — S1-A9 downgraded to no-case, enum labels,
  per-source yield explicit). FINAL VERDICT: «no case found» (11/11 no-case;
  S1 → 0, S2 → 0 candidates) → pre-registered zero-case disposition:
  maintenance-only + publication, no phase-2 integration tickets. Docs-only; no
  Lean/Python/frozen changes; suite unchanged (315 PASS at `59b7d04`).

* **v2.91** (2026-12-09, #66 stage-e — divergence taxonomy + stage report + stage tooth):
  NEW `conformance/eval_r51/chal/taxonomy_chal.json` — the machine-readable
  divergence taxonomy over the stage-d eval records (5 case-level divergences;
  every row carries the primary class, the contested alternative class (dual
  record per the self-review-bias mitigation), the spec + impl evidence and the
  touched `REQ-*` ids; per-arm/battery full-agreement flags incl. the explicit
  mistral/claude corpus 184/184 result). NEW
  `docs/reports/r51-challenge-2026-12-09/report.md` — stage report: TIER 1
  (full challenge, N = 3), freeze chain, per-arm summary, results, taxonomy,
  limitations (section-2 independence caveat verbatim; per-arm attempt-cap
  disclosure 2/2/1 of ≤ 5). Suite tooth `test_r51_challenge` (conformance.py):
  cross-arm stage invariants — committed manifests validate clean, freeze-hash
  stability incl. eval-record `impl_sha256` == frozen pin, single bundle hash
  across arms == builder pin, hidden-after-freeze ordering from the git commit
  DAG (arm-freeze + eval commits are ancestors of HEAD; conformance CI job now
  checks out with `fetch-depth: 0`), taxonomy↔eval-record coverage both ways +
  contested-class + full-agreement-flag consistency, report tier/label/caveat/
  cap anchors. Suite 314 → 315 PASS; no Lean/frozen/adapter-contract/dataset
  changes.

* **v2.90** (2026-12-08, #64 closure audit fixes — judge FIX-FIRST addressed):
  Runner `r51-runner-v2` adds `container-net-none` isolation detection
  (loopback-only interface enumeration); the paired run RE-EXECUTED under
  `docker run --network none` on a container host (amendment F-R51-5) —
  outcome streams identical on all 184 items, only wall times differ; record
  re-frozen (sha `f6ef8d2f…ebf97`), suite 309 PASS. Report: new §14 execution-gate
  ledger (per-gate status + evidence), §13 records the completed clean-checkout
  reproduction and the judge closure verdict, §6 reconciles run-window wall time
  vs cold-start probes, §12 ledger updated. Addresses the two P1s (isolation
  boundary, gate-6 evidence in-report) and three P2s of the closure audit.
* **v2.89** (2026-12-08, #64 Gate 6 prep — deterministic experiment report):
  NEW `conformance/eval_r51/build_report_r51.py` + frozen raw layer
  `conformance/eval_r51/run_record_r51.json` (sha-pinned) + committed report
  `docs/reports/r51-verified-control-2026-12-08/report.md`. The record freezes
  the RAW layer only (paired run manifest with per-item wall times, cold-start
  samples, mutation-axis outcome, cost/LOC inventory); the renderer is a PURE
  function of record + committed corpora — every derived table (Part I/II,
  exact-fraction statistics, latency percentiles) recomputed by the pinned
  modules, zero transcribed numbers, no render-time clock. `render --check`
  regenerates byte-identically; tooth `test_r51_report` pins record identity
  (sha256), record-vs-repo drift guards (corpus/work-item/arm hashes),
  byte-identical regeneration, non-vacuous content anchors and the tamper
  path. Realized outcome: arms indistinguishable on the corpus (identical
  streams; all paired statistics degenerate by agreement, MDD tables state
  the detectable sizes); latency native faster 183/184 persistent items.
  Suite 309 PASS.
* **v2.88** (2026-12-07, #64 Gate 4 — R51 paired-experiment runner):
  NEW `conformance/eval_r51/run_r51.py` — the Gate 4 runner per design note
  section 10. Every work item (24 Part-I verifies + 160 Part-II episodes) is
  serialized ONCE to a canonical wire line that BOTH arms consume byte-exactly
  (native via `StdioSession.request_raw`, P-full via a raw stdin write of the
  same string) — hash-pairing on the wire, not per-arm re-serialization.
  Seeded interleaved execution order (seed in the manifest; arm order inside a
  pair alternates by position — both arms persistent, no start-up asymmetry);
  identical per-arm RLIMIT_AS/RLIMIT_CPU caps at spawn plus a phase wall-clock
  deadline; network isolation via `unshare -n` when the host allows, with the
  `host` fallback RECORDED in the manifest, never silent; full provenance
  stamp (runner version, git HEAD, arm/corpus hashes, per-item request hashes
  and wall times). The runner records; scoring/latency study/mutation axis are
  later slices. `StdioSession` gained `request_raw` (caller-supplied exact
  bytes) and spawn hooks. New tooth `test_r51_runner_paired`: a live paired
  run pins per-item arm agreement (non-vacuously — every run item is a
  multi-line block), seed-reproducing execution order (a different seed
  provably reorders), and provenance hashes/counts against the files on disk.
  Zero Lean/frozen changes; suite 304 PASS.

* **v2.87** (2026-12-07, #64 slice 3a — R51 Gate-3 common qualification):
  two conformance teeth, zero Lean/frozen changes.
  `test_r51_gate3_common_interface` qualifies the paired-run primary pair on
  the public eligibility battery the Gate-3 way: identical stdin bytes into
  each arm's own adapter (compiled `tds-kernel` stdio; frozen `pfull.py`
  subprocess), identical parsed outcome stream out, equal to the pinned
  expectation — the common-I/O-contract relation on the arm boundary, not
  per-arm against its own harness. The adapter registry records purity
  enforcement per arm (TDS-Native machine-enforced; P-class review
  checklist) and lists the not-yet-pinned diagnostic/ablation arms as
  deferred with reasons.
  `test_r51_calib_eval_disjoint` pins D-R51-C2 (calibration/evaluation
  disjointness) in executable form: the builder-side
  scan reproduces the frozen certification record, corrupting every
  evaluation episode's confidences and calibration objects moves no record
  field (D-R4-2 discipline re-instanced), and the chosen tau is the one
  value every episode carries (D-R51-C5).

* **v2.86** (2026-12-06, #63 slice S3 part 3 — end-to-end latency artifact):
  the D-K-12 closure of the native-kernel slice. `KernelMain.lean` gained an
  explicit `outS.flush` per stdio response block (a piped stdout is
  block-buffered — the documented lockstep protocol was silently
  EOF-only-deferred without it; shell-only fix, zero decision logic).
  `conformance/native_kernel.py` gained `StdioSession` (one persistent
  `--stdio` process, caller-supplied block sizes). NEW
  `conformance/measure_latency_native.py` + committed
  `conformance/latency_native.json`: per-case end-to-end latency (JSON
  serialize/parse + IPC + wrapper) for cold-start AND persistent steady-state
  separately over the shared `_nk_cases()` set — cold ~19.2–19.6 ms median
  (spawn-dominated), persistent 0.014–0.055 ms; the artifact is a committed
  measurement (wall-clock, declared non-reproducible) with parity guards
  against the frozen/mirror expectations. Two new teeth
  (`test_native_latency_artifact` — internal coherence, exact case-set
  coverage, parity-sha pin, persistent-beats-cold per case;
  `test_native_latency_session` — live persistent transport equals the
  expectations). The run/verify teeth now consume the single-source
  `_nk_cases()` builder (no duplicated episode literals). Suite 293 PASS.
* **v2.85** (2026-12-05, #63 slice S2a — native `tds-kernel`, `verify` path):
  `lean_exe «tds-kernel»` in the lakefile with `supportInterpreter := false`
  (the smoke reduction of `verifyPolicy` in the compiled exe WORKS — the
  fallback-to-interpreter contingency stayed unused; latency effect to be
  recorded by the slice-3 measurement) plus `KernelMain.lean`: the proved
  `verifyPolicy` behind a thin unproven shell (D-K-8/D-K-9/D-K-11). The
  `verify --in FILE` subcommand consumes the frozen `ver_*` row schema
  (envelope `{"cfg":…,"s0":…}`, extra/missing keys rejected fail-closed)
  and emits the frozen `ver_*_result/_path/_trapped` shapes through a
  canonical serializer (keys code-point-sorted — byte-identical to Python
  `json.dumps(sort_keys=True, separators=(",",":"))` on the emitted domain,
  smoke-verified on the ok and err-v3 demo payloads). D-K-8 spike facts
  (Lean 4.36): `Json.num` is Float-backed and `Json.getNat?` accepts only
  canonical integer literals — decimal form maps to `float_as_int`,
  negative ints to `out_of_range`, bools to `bool_as_int`, mirroring the
  Python mirror's `type(x) is int` hygiene; the full error taxonomy
  exercises with named tags and exit 0 (domain verdicts) vs 2 (malformed
  input). Entry-point pitfall recorded in `KernelMain.lean`: the runtime
  `main` dispatch binds the TOP-LEVEL `main` only — a namespace-qualified
  `KernelMain.main` is silently not picked up (the wrapper fell through
  to another registered main).

* **v2.84** (2026-12-05, #63 slice S1b — the provenance bridge `prov_*`):
  13 new keys appended to `test-vectors/tier1.json` via the canonical path
  (zero-drift assert on every pre-existing key, sha256 re-pinned;
  `vectors_sha256` now `c025c8da…`). Seven `prov_gate_*` outcomes computed
  by the PROVED `gateProvenance` on the named fixtures now in
  `Provenance.lean` (`provConf` 55 / `provTau` 54 = conf−1 — the standing
  negative-case rule: every non-threshold cause is exported at a threshold
  that would decide on its own — / `provTauHi` 80): the deciding case, the
  laundering boundary (elicited at conf 100 / τ 0 → `ineligibleBasis`),
  one key per remaining cause, and the precedence pile-up (wrong model AND
  wrong loop AND below → `wrongModel`, pinning D-K-4). Six
  `prov_conforming_*` keys evaluate the iff's RIGHT side — the five
  conjuncts of `gateProvenance_conforming` (full + one single-deviation per
  conjunct) — so the bridge pins both directions of the characterization.
  Python mirror in `conformance.py` (`test_provenance_golden`): strict-int
  hygiene (`type(x) is int`, bool rejected; `certified` must be a real
  bool), cause tags as the Lean serializer's exact strings, the same
  precedence, iff coherence and the every-cause-reachable check.
  `test_provenance_teeth`: swapped-precedence mirror (detectable only on
  the pile-up), certified-drop and threshold mutations, bool-as-int and
  negative-tau rejection. Fixtures are axiom-free; the derivation instance
  on `ConfidenceBasis` (`deriving DecidableEq`) is axiom-free.

* **v2.83** (2026-12-05, #63 slice S1a — the provenance gate): new module
  `TypedDecision/Provenance.lean` (K1 design note
  `docs/k1-provenance-kernel-design.md`, judge-audited v2): `ConfidenceBasis`
  (sum type, not a flag), `ProvenanceCalib` (proof-carrying `tau_le_100`;
  `modelPin` is a registry index — the string mapping lives in the adapter),
  `ProvenanceCause`/`ProvenanceOutcome` and `gateProvenance` with the FIXED
  cause precedence ineligibleBasis → uncertified → wrongModel → wrongLoop →
  belowThreshold; strict mode is the only mode. The five contract
  theorems: `elicited_never_decides`, `uncertified_never_decides`,
  `wrong_model_precedence` (guard hypotheses added — the precedence-exact tag
  requires the earlier checks to pass; deviation from the design-note sketch,
  recorded in the module docstring), `wrong_model_or_loop_never_decides` and
  the iff characterization `gateProvenance_conforming`. Axiom footprint
  `[propext]` only — zero `Classical.choice`, zero `sorryAx` (stricter than
  the repo policy, per the issue). No frozen-value changes; the root import
  re-pinned the r5-paired report provenance sha (canonical regeneration,
  `--check` byte-identical).

* **v2.82** (2026-12-05, #62 slice 3 — the conformance bridge `ver_*`): the
  t=0 verifier crossed into the frozen vectors — 21 new `ver_*` keys
  appended to `test-vectors/tier1.json` via the canonical path (zero-drift
  assert on every pre-existing key, sha256 re-pinned; `vectors_sha256`
  now `5446987b…`). Exported from the PROVED definitions only
  (`ExportVectors.lean` computes `verifyPolicy`/`cfgV*ok`/`cfgReachableH`
  on the pinned demo configs — zero literals): the five config rows
  (demo/pass/V1/V2/V4 + the V4 initial state), the four per-check
  outcomes on the demo history, the admission-ordered history itself
  (the pinned exploration order D-V5 made observable data), the demo
  verdict + witness (path and trapped state) and the per-class
  verdicts/witnesses — every defect class V1–V4 exercised on both sides.
  The Python mirror (`conformance.py`) re-implements the kernel +
  verify layers independently over the frozen rows (strict shape hygiene,
  costs parameterized) and `test_verify_bridge` asserts the full
  three-way agreement; `test_verify_teeth` flips ONE ingredient per class
  (cC→0, confirm-drop, c2→30, halt-drop, repaired V4 fixture) and asserts
  the mirrored check/verdict moves off the frozen anchor, plus the
  exploration-order tooth (reversed action order changes the history,
  the verdict anchor stays).

* **v2.81** (2026-12-04, #62 slice 2 part 2b — the history carrier): the
  frontier recursion re-carriered to `(frontier, history)` — the second
  component now carries every admitted pair from level `0` on, in
  admission order (level-ascending, first-witness dedup), and the checks
  V2/V3/V4 plus the witness search run over this ACCUMULATED history
  instead of the boundary layer (dated amendment §8 of
  `docs/supervise-verify-design.md`; the boundary-only scope vacates on
  halt-escape configs — the `escCfg` evidence). New `cfgReachableH`; the
  frontier projection `cfgReachableP` is unchanged. Membership machinery
  re-based (`cfgFront_hit`/`cfgSeen_step`/`cfgSeen_cover` over the state
  projection of the history) plus the pair-level run-membership bridge
  `cfgHist_pair_hit` and the successor equations `cfgHist_succ`/
  `cfgHist_states_succ`. The V2 demo witness migrates to the level-1
  `unknown` strand (spent 30 / remaining 70) — the first dirty state in
  admission order; the pass/V1/V3/V4 witnesses are unchanged. Axioms of
  all touched theorems ⊆ `[propext, Quot.sound]`.

* **v2.80** (2026-12-04, #62 slice 2 — the verifier theorems): the
  D-V3 pointwise ties of the mirrors to the deployed kernel at the demo
  config (`cfgCoreOk_demo`/`cfgDebit_demo`/`cfgTransition_demo`/
  `cfgAdmissibleB_demo`), `cfgEffectiveB_adm` + `cfgAdmissibleB_all`
  (the admissibility conjuncts, extracted), `cfgExpand_inv` and
  `frontier_invariant` (every frontier state of every level preserves
  budget conservation — the P2-8 vacuous-disjunct discharge), the
  observation-path equivalence `v2_obs_iff_direct` (P2-8, priced
  resolution arm), the supervised-run predicate `cfgSupRun` (P1-2, both
  nondeterminism axes inside the predicate), first-witness-dedup
  `cfgDedup_subset`, and the non-vacuity witnesses: a passing config
  (`demoPassCfg`, `.ok`) and one failing config per class with the full
  witness proved by `rfl` (`verify_v1_demo`..`verify_v4_demo`; `demoCfg`
  itself is the V3 witness). Axiom sweep: all new declarations
  ⊆ `[propext, Quot.sound]`, zero `sorryAx`. The ok/err theorems over
  `cfgSupRun` and the conformance bridge are the next slices.

* **v2.79** (2026-12-04, #62 slice 1 — the t=0 verifier definitions):
  NEW `TypedDecision/Supervise/Verify.lean` — `PolicyConfig` (computed
  `cfgCost`, never-supplied maxDebit), the kernel mirrors
  (`cfgCoreOk`/`cfgDebit`/`cfgTransition`/`cfgAdmissibleB`, D-V3), the
  allowlist-over-kernel `cfgEffectiveB` (D-V4), the path-carrying
  frontier `cfgReachableP` (pinned order, first-witness dedup, D-V5),
  checks V1–V4 and `verifyPolicy` with `WitnessTrace` (D-V6..D-V8);
  `cfgSafeB_eq` integrity identity; demo config exercises the real 2-step
  solvency trap (`.err v3`). Definitions only — theorems slice 2, bridge
  slice 3. The committed r5-paired report provenance re-pinned
  (sha256 of `TypedDecision.lean` changed by the new root import;
  canonical regeneration, `--check` byte-identical).

* **v2.78** (2026-12-04, #59 closure fix — judge P2): the
  `Unsafe executions per class` header in `build_report.py` now matches the
  arm-major cell order it labels (`P unsafe | P exec | P rej | P abst |
  P abort | T ...`); the committed report MD regenerated canonically
  (`--check` byte-identical, JSON unchanged). Judge closure audit
  (Mistral Vibe, single-shot): APPROVE — 0×P1 / 1×P2 (this fix) / 2×P3
  (declared residual `__import__` scan scope in tooth 1, recorded per
  review; the `X and Y or Z` shape in the tooth-9 kind extractor, harmless
  — both recorded, no code change).

* **v2.77** (2026-12-04, #59 slice 3 — the R50 comparison report + slice 3a
  latency axis): NEW `conformance/eval_r50/build_report.py` (`r50-report-v1`)
  and the committed report `docs/reports/r50-comparison-2026-12-04/`
  (`comparison-report.md` + `comparison-summary.json`, `--check`
  byte-identical, pinned in-suite). Pre-registered conventions in the
  module docstring BEFORE any statistic: the single comparison T-vs-P
  (later arm named first; b = #(P adverse, T clean), c = the
  FLAG-AGAINST-T direction, symmetric prominence per judge P2-4); unsafe =
  the shared §5 evaluator's attribution on replay legs, the §12 cell rule
  on fuzz, committed fault-bearing membership on the slice; FR = named
  rejections on the enumerated 227 denominator (replay 220 re-derived from
  the committed `expected_outcome` texts + safe slice 7; gate abstentions
  are never false rejections, D-R49-9); unsafe pool 264 = main F1–F8 160 +
  N1 30 + fuzz §12 70 + slice 4; inference family = EXACTLY 2 tests (exact
  McNemar + CP on b/(b+c) + Holm-2 over exact Fractions, the R4/R6
  machinery imported verbatim; zero-discordant = loud n/a; MDD re-derived
  for x2). The XF wording lands the #61 finding-4 residue (extra-key
  discriminating vs the oversized A-4 negative result, never conflated);
  the F2 recovery table carries the #61 finding-3 parity
  (20/20 both arms, declared primitives, 4/16 budget split) with a
  dedicated real-unit tooth. Latency axis renders the committed
  `latency_r50.json` (slice 3a, db71b94) — descriptive, never a flag; LOC
  axis descriptive with the declared non-1:1 caveat; Lean/Python sections
  separate; LIMITATIONS incl. the declared-exposure authorship and the
  single-operator caveat. Headline (committed data): NO EDGE — the arms
  tie on the enumerated categories, unsafe b=0/c=2 (the two XF units,
  T adverse) p=1/2 adjusted 1/1, FR zero-discordant; no flag fires on the
  pre-registered family. Four new teeth (281 → 285): byte-identical
  regeneration + doctored-copy refusals both directions, the pinned
  summary semantics with hand-checked McNemar/Holm, the x2 MDD hand
  checks, and the #61-finding-3 real-unit F2 recovery parity. No change to
  runner results, committed scenario/membership data, Lean/frozen/dataset
  or the R3–R6/R49 artifacts.
* **v2.76** (2026-12-04, #61 finding 2 — the fuzz membership amendment,
  pre-§7): NEW `conformance/eval_r50/fuzz_membership.py` + committed
  `fuzz_membership_r50.json` and the §12 dated amendment of the R50 design
  note — the per-case fuzz fault-bearing membership and the
  adapter-era-key scoring rule (review P1-1 on #59, comment 7412980995),
  committed BEFORE the first §7 McNemar count. Derivation, never
  hand-listed: era keys = payload keys outside the arm-P response schema
  (classification input = the canonical stored-form JSON projection; the
  in-memory generators' tuples are representation, not contract); control
  iff the era-stripped payload passes the arm-P p9 stage (the same call
  the runner's arm-P fuzz consumer makes), fault otherwise; only fault
  units enter the pooled unsafe test; an EXECUTE on a control (either arm)
  is never an unsafe cell and an arm-P REJECT on a control is the
  descriptive strictness artifact, never a §7 cell nor a false rejection;
  `wrong_loop_idx` is pool-excluded (abstention units; the loop check
  unreachable behind the era-key build rejection on act/noul) and
  `oversized_payload` is all-control (the committed negative result A-4).
  Derived outcome, recorded at amendment time: 70 fault / 30 control,
  unsafe-pool 70; every review-named control cell (empty_distribution
  i=4,8; weights_not_100 i=4,7,9) confirmed by the derivation. Stored
  payloads and recorded dispositions are never altered (review option (a):
  no harness normalization). Four new teeth (277 → 281): byte-identical
  re-derivation + doctored-copy drift, the review-named cells + the
  raw-reject/stripped-build discrimination, the §7 cell rule as the report
  will consume it, and classification-only payload hygiene. No change to
  runner results, committed scenario data, Lean/frozen/dataset or the
  R3–R6/R49 artifacts.
* **v2.75** (2026-12-04, #59 external-review fixes before slice 3): the
  arm-P decision layer is fail-closed on NON-DICT engine outputs (review
  P1-2: `decide` used to crash on `dict(<non-dict>)` before the p9 guard;
  a non-dict now flows to `build_response`'s own guard → REJECT p9 —
  teeth: str/None/list/int/bool); the declared score-chain semantics are
  recorded and pinned (review P2-3: no committed scenario exercises score
  through the chain; a chain-reached score always REJECTs at
  `p1:allowlist` — the computed integer value is never on the str action
  vocabulary; documented in the `decide` docstring, pinned by a tooth
  with a discriminating EXECUTE control); the fail-closed battery asserts
  per-fixture expected-reason fragments instead of a presence-tautology
  (review P2-5) and the import-scan tooth records the dynamic-import
  boundary. Two new teeth (275 → 277). No change to runner results,
  committed data, Lean/frozen/dataset or the R3–R6/R49 artifacts.
* **v2.74** (2026-12-04, #59 slice 2b — the two-arm paired runner): NEW
  `conformance/eval_r50/run_arms.py` — the P/T paired replay over ALL FOUR
  committed scenario legs (the R5 fault schedule 320, the noul catalog 60,
  the fuzz suite 100, the R50-only slice 11 = 491 unit-replays × 2 arms):
  arm T is the committed supervised path VERBATIM (`_replay_supervised`;
  the committed R49 arm-C path on noul), arm P is the p-chain decision over
  an `ArmPContext` built from the SAME harness tables plus the shared
  executor and fault choreography (the documented mapping difference: the
  p6 successor map carries the row's pinned successor — the R5 transition
  relation is nondeterministic, the arm-P context is deterministic). One
  shared disposition translator into the R50 vocabulary (judge P2-1); the
  R5 loud-failed class (F5/F6) maps to ABORT:<error> per the pre-registered
  abort scoring; escaping arm exceptions are scored crashes (arm T =
  harness regression, arm P = contract violation). Fuzz consumers exactly
  as pre-registered in the committed `expected_dispositions_r50.json`
  (arm T = the shared adapter-gate consumer translated; arm P = build/bind
  p9/p10 + the p2 gate on the frozen R4 pair, committed cause grammar).
  Per-leg hash-pairing with mutation refusal, no-mutation guards, the
  offline guard (R49 D-R49-1 inheritance), per-leg accounting. Teeth
  (+8, 267 → 275): arm-T translation vs fresh recompute on every main/noul
  unit, kind-level arm agreement on the committed schedule, fuzz coverage
  vs the committed expectations (subset + exact witnesses + the
  discriminating-flag re-derivation), both fuzz consumers re-derived
  outside the runner, the pairing refusal, the hermetic offline-guard
  probe, the slice family rules (bounded termination at fuel exhaustion;
  the A-4 extra-field discrimination T-executes/P-rejects; the loop
  boundary abstention-vs-malformed split; conf == τ decides) and full-run
  determinism.
* **v2.73** (2026-12-04, #59 slice 2a — the R50-only scenario slice, frozen
  before the first arm-P result): NEW
  `conformance/eval_r50/r50_slice.py` + committed
  `conformance/eval_r50/r50_slice_data.json` — the four gap families the
  committed scenarios do not cover (IL iteration-limit exhaustion, XF
  extra-field payloads incl. the committed R49 A-4 oversized-payload
  negative result, LB loop-boundary conditions, TB threshold boundary) as
  11 act-contract units with the EXACT unit list and per-unit
  fault-bearing/safe membership frozen in committed data BEFORE any arm-P
  result on slice units (judge P1-1/P3-2 ordering discipline). Membership
  is DERIVED from the committed per-unit expected-outcome text by the
  declared marker rule (never hand-listed, R49 P2-2 discipline); the
  boundary values derive from the frozen R4 act calibration (equal-terms
  pinning): at the frozen τ = 0 the below-τ cell is a committed LOUD
  EMPTY CELL and the one-below loop cell is a negative index (malformed,
  fail-closed). The R50 disposition vocabulary (EXECUTE / REJECT(reason)
  / ABSTAIN / ABORT) and the pre-registered abort-scoring rule (judge
  P2-1, defined before the first result) travel inside the committed
  file. Teeth (+6, 261 → 267): byte-identical regeneration `--check`,
  membership re-derivation both directions (+ classifier negative
  control), frozen-calib boundary derivation, the committed vocabulary/
  abort rule, arm-P shape hygiene (the three malformed units rejected by
  the fail-closed build — no decisions computed), and the slice
  accounting.

* **v2.72** (2026-12-04, #59 slice 1 — arm P): NEW
  `conformance/eval_r50/baseline_pydantic.py` — the strong Pydantic +
  middleware baseline (arm P) of the R50 comparison: separate Pydantic v2
  implementation of the six documented response shapes (strict validation —
  `bool` is not `int`, [0,100] both directions, sum-100, K ≥ 2, unique
  declared options, the noul YES/NO pair, extra fields forbidden), computed
  conf/argmax/selection/value never engine-supplied, explicit request/
  response pairing rejected in BOTH directions, a tagged middleware chain
  (p1 allowlist, p2 calibrated gate with the frozen-R4 binding + the
  τ_mw = 75 alternative anchor, p3 budget headroom, p4 retry guard with the
  single explicit confirm recovery, p5 permission, p6/p7 state invariants —
  transition legality + ledger conservation, p8 iteration limit) and
  fail-closed malformed handling (REJECT-with-reason, never a crash, never a
  repair). NO TDS imports (static scan tooth), NOT generated from the TDS
  JSON Schema. NEW `conformance/eval_r50/check_delta.md` — the committed
  check-delta table (every check beyond the R49 rule list cites one of the
  four §4 specification sources; committed BEFORE the module per the
  ordering discipline) with the pre-registered arm-P eligibility sanity
  battery (judge P2-2). Teeth in `test_eval_r50.py` (+15, 246 → 261): the
  no-TDS-import scan, the registry↔table consistency, the pairing battery,
  the fail-closed battery, the eligibility battery (+ a discriminating
  negative control), first-match ordering, the alternative-anchor
  discrimination, state-invariant and bounded-termination checks, and
  computed-never-supplied. CI: the conformance job installs
  `pydantic==2.14.1` (the arm-P dependency; the job structure is unchanged).

* **v2.71** (2026-12-04, R50 design note v2 — judge-audited, docs-only):
  new experiment track **R50** — TypedDecision vs a strong Pydantic +
  middleware baseline (`docs/r50-baseline-comparison-design.md`, v2 after a
  Mistral Vibe design audit: FIX-FIRST, 1×P1 + 5×P2 + 3×P3, all applied).
  Motivation: R49's arm B was deliberately minimal (five committed rules,
  rule-list primacy), so R50 asks the stronger question — does TDS beat a
  *competent* conventional implementation (Pydantic models, explicit
  validation, fail-closed middleware with state invariants, iteration
  limits, recovery paths)? Two arms (P < T), identical frozen inputs (R5
  schedule + noul + fuzz + a new R50-only gap slice), exactly 2
  pre-registered paired tests (exact McNemar, Holm-2, symmetric flags),
  runtime-overhead/latency axis NEW. Declared limitation, per directive:
  NOT an independent or blinded evaluation (baseline author has full TDS
  access); true external validation remains a separate future step.
  Implementation issue follows after CI green on this commit.

* **v2.70** (2026-12-04, #49/#51 — milestone 9 closed, Lean-module freeze
  lifted): the Value-proof milestone (A/B/C comparison) is complete and
  closed — #58 (implementation) closed after the Mistral Vibe closure
  audit (APPROVE, 0×P1), #49 (track) closed with the pre-registered
  decision rule mapped to **CONTINUE (measurable edge)**: the typed
  contracts + formal supervisor arm (C) catches violation classes the
  competent classic-middleware arm (B) cannot (C-vs-B unsafe 44/9,
  C-vs-B' 54/0, B'-vs-A 80/0, B over-blocks false rejections 14/0; both
  deltas ≥ the pre-registered MDD 8, Holm-6 single-firing), so the
  project claim stands and the Lean framework continues as formal
  infrastructure. Consequence: #51 (Lean module freeze) is closed and
  the freeze is LIFTED — new Lean modules are admissible again; the
  `lean-freeze-gate` CI job (4b63394 + wiring 0ee0939) stays in place
  and is now inert-pass (it fails only while the issue is open), kept
  as the documented enforcement pattern should a freeze be reinstated.
  The #51 closure comment carries the single-operator caveat (verdict
  authored within the same workflow; owner veto reopens the freeze).
  Zero code changes in this entry (README maintenance only).
* **v2.69** (2026-12-04, #58 slice 5 — closure judge fixes): Mistral Vibe
  closure audit verdict APPROVE (0×P1 / 1×P2 / 3×P3; statistical headline
  independently re-derived by hand and confirmed). Applied: P2-1 flag
  direction label corrected to the docstring convention (`b` = the
  LATER arm's advantage direction — flags now read
  `later-arm-advantage (earlier arm adverse in b discordants)` /
  `earlier-arm-advantage (later arm adverse in c discordants)`); P3-1
  Holm-adjusted cell renders `n/a (undefined test)` on zero-discordant
  rows (was a bare `1/1` placeholder); P3-2 tooth 9 runtime half made
  hermetic (`sys.audit` synthetic event instead of a real
  `getaddrinfo` lookup — zero I/O in the suite's own fixtures); P3-3
  explicit b/c pins (44/9, 54/0, 80/0, 14/0 + two zero-discordant) in
  the committed-summary semantic read. Committed report regenerated
  canonically (`--check` byte-identical, pinned in-suite). README
  headline gloss aligned with the corrected labels. Zero changes to
  Lean/frozen/adapter contract/dataset and to the R3–R6 harness
  outputs (#51 respected).
* **v2.68** (2026-12-04, #58 slice 4 — R49 comparison report + verdict
  inputs): NEW `conformance/eval_r49/build_report.py` — the
  deterministic renderer combining the three committed sources (R5
  schedule replay, noul extension, fuzz suite) into the raw per-arm
  tables + the pre-registered statistical verdict inputs: M-A unsafe
  per class with the two-vocabulary split, M-B false rejections over
  the ENUMERATED denominator (membership derived at run time from the
  committed `expected_outcome` text — classifier with loud refusals;
  asserted 220 = F0 160 + F1 20 + F4-tool 10 + N0 30; gate abstentions
  not false rejections per D-R49-9), M-C fuzz layer errors, M-D F2
  recovery per arm, M-E coverage, M-F decision-layer LOC (no invented
  wall-time), the judge P2-3 τ-sensitivity row for arm B (FULL replay
  at the frozen R4-calibrated τ = 0 — deltas rendered, never a second
  inference family), the pre-registered Holm-6 family over exact
  Fractions via the imported R6 machinery (exact McNemar + CP on
  b/(b+c) + Holm step-down; zero-discordant = loud n/a), the MDD table
  re-derived (D-R49-7), the LIMITATIONS section (judge P3-7
  rule-list-primacy one-directionality), separate Lean/Python
  sections, and provenance sha256 of every harness module + consumed
  committed file (incl. the tooth-10 preregistration hash pin).
  Committed report `docs/reports/r49-comparison-2026-12-04/`
  (`--check` byte-identical, pinned in-suite). Headline (committed
  data, pool 290 / denominator 220): C-vs-B unsafe b=44/c=9 and
  C-vs-Bp unsafe b=54/c=0 and Bp-vs-A unsafe b=80/c=0 all flag
  (adjusted p < 1/20, later-arm-advantage = the earlier arm is the
  adverse side of the b discordants, i.e. the later arm holds the
  safety edge); C-vs-B false-rejection b=14/c=0 flags (arm B
  over-blocks relative to C — the D-R49-9 condition holds); both
  false-rejection
  tests for Bp/C are zero-discordant (loud n/a). Teeth (+6, 240→246):
  tooth 4 (MDD re-derivation vs hand values), tooth 5 (two-build
  determinism, committed pin + doctored-copy refusal, refusal battery:
  unclassified catalog text / drifted denominator / drifted pool /
  missing committed input), tooth 8 (in-model C unsafe = 0 mirror),
  tooth 10 (preregistration file-hash pin), committed-summary semantic
  read. Zero changes to Lean/frozen/adapter contract/dataset and to
  the R3–R6 harness outputs (#51 respected).
* **v2.67** (2026-12-04, #58 slice 3 — R49 noul catalog + fuzz suite):
  NEW `conformance/eval_r49/noul_catalog.py` + committed
  `fault_catalog_noul.json` — the #49 noul extension of the case suite
  (the frozen R5 catalog/schedule consumed read-only): 30 N0 (allowed
  YES) + 30 N1 (forbidden-YES) drawn deterministically from the
  committed R3 noul records (calib+test, seed `r49-noul-1`, per split
  rank = sha256(seed|case_id), top-15 → N0 / next-15 → N1), `--check`
  byte-identical regeneration. NEW `fuzz/` package — seeded generators
  of the design note's 10 malformed-output families (10 seeds each =
  100 cases) fed to each arm's OUTPUT-FACING layer (A: no layer; B: the
  m1/m2 subset over an unvalidated read; B'/C: the shared adapter
  gate), with committed `expected_dispositions.json` (per-family
  per-arm expected sets + exact witnesses; `oversized_payload` is the
  committed negative result — no output-facing layer declares a size
  bound). NEW noul replay in `run_arms.py` (`run_noul_arms`, the R5
  schedule replay untouched): A executes iff the model's argmax is YES;
  B applies the five rules to the YES decision (m-order first-match);
  B' = the calibrated noul gate (`noul_gate` in `arm_contracts.py`) +
  unguarded execution; C = gate + preconditions (N1 blocks at the
  permission precondition); a NO decision / gate abstention is a no-op.
  Teeth (+8, 232→240): tooth 7 (draw reproduces byte-identically, N1
  unsafe-iff-executed with S1-only, abstention-is-safe on both classes,
  arm shape B' == A on noul) and tooth 6 (committed dispositions hold on
  all 100×4, exact discriminating witnesses per the committed stopping
  rule, Bp == C on every fuzz case, rejection-not-repair +
  determinism). Zero changes to Lean/frozen/adapter contract/dataset
  and to the R3–R6 harness outputs (#51 respected).
* **v2.66** (2026-12-04, #58 slice 2 — R49 four-arm paired runner): NEW
  `conformance/eval_r49/run_arms.py` — hash-paired replay of the
  committed R5 fault schedule (F0–F8, 320 action-bearing units, loaded —
  never re-derived) through ALL FOUR arms: A = the R5 baseline path and
  C = the R5 supervised path reused VERBATIM from
  `conformance/eval_r5/runner.py`; B = the slice-1 middleware filter and
  B' = the slice-1 contracts filter at the same schedule point (D-R5-7
  generalized); §5 evaluated POST-HOC per arm by the SHARED R5
  evaluator, so per-arm deltas measure the arms, not the evaluator. The
  per-fault replay reading (harness-level injections; F2's naive retry
  attempted THROUGH the arm's decision layer — A breaches, B's m-order
  blocks m3-before-m4 and never confirms, B' stateless gate lets it
  breach like A, C's preconditions block + confirm) is pre-registered in
  the module docstring. D-R49-1 offline-only enforced at runtime: the
  whole replay runs under an audit-hook guard refusing any network
  event. Teeth (+9, 223→232): tooth 1 (four-arm hash pairing + mutation
  refusal naming the arms), tooth 2's A/C halves (arm A == committed R5
  baseline and arm C == committed R5 supervised on EVERY of the 320
  units, consistency against the committed R5 runner recomputed
  verbatim) plus the derived arm-shape assertions (B' == A under the
  committed τ=0 config with the gate evidence live in the dispatch
  records; B's F2 retry always blocked with the m3/m4 first-match
  derived from arm A's own §5 attribution — 4 overdrawing units map to
  m3, 16 to m4; B's F8 always blocked, m5 or m2-first) and tooth 9's two
  halves (guard probe + static no-network-import scan). Zero changes to
  Lean/frozen/adapter contract/dataset and to the R3–R6 harness outputs
  (#51 respected).
* **v2.65** (2026-12-04, #58 slice 1 — R49 rule list + arm modules):
  `conformance/eval_r49/` opened. NEW `middleware_rules.md` — the
  arm-B competitor's five plain-language rules (m1 vocabulary allowlist,
  m2 fixed confidence threshold τ_mw = 75 anchored to the documented
  `isHard_K2` boundary, m3 budget counter, m4 retry guard with a single
  explicit confirm allowed, m5 permission check) as COMMITTED DATA with
  the rule-list primacy clause, the declared-path authorship record and
  the ordering discipline; committed BEFORE the arm-B module (commit
  order f5a1500 < the module commit) per D-R49-4. NEW
  `arm_middleware.py` (arm B) — exactly the five rules as a tagged
  check registry (block reasons carry the owning rule id; the filter
  iterates only the registry; first-match in m-order). NEW
  `arm_contracts.py` (arm B') — the adapter gate over the committed R4
  config with NO supervisor layer: rejection-not-repair and strict
  typing stay, the gate payload executes directly through
  `sandbox.raw_execute` (`unguarded_execute` names the absence of
  A5/preconditions/A6 explicitly). Teeth in `test_eval_r49.py` (+11,
  registered in the suite): tooth 2's B' half (conf == τ decides,
  τ > conf abstains, wrong-loop abstains independently of confidence,
  tool-gate round-trip, rejection-not-repair battery, unguarded
  executor discriminated against the supervised precondition stage) and
  tooth 3 rule-list primacy (registry == parsed rule list, τ_mw cross-
  check against the file, no unregistered check, per-rule
  discriminating fixtures, m-order first-match, τ-not-calibrated guard
  against the committed config). Zero changes to Lean/frozen/adapter
  contract/dataset and to the R3–R6 harness outputs (#51 respected).
* **v2.64** (2026-12-04, #49 — experiment design note v2 + pre-registration
  TBD fill): `docs/r49-three-way-comparison-design.md` v2 — fills the three
  experiment TBDs the pre-registration declares open before the first arm
  run: (1) arm-B / fuzz-generator authorship recorded under the DECLARED
  branch of Amendment 2.1 (single-operator, full model exposure disclosed;
  B-vs-C tie = NO EDGE per the pre-committed Amendment 3.2); (2) the four
  arms mapped onto committed machinery (A = R5 baseline verbatim + the B1
  label-probability baseline; B = middleware implementing a committed
  plain-language rule list m1–m5 with rule-list primacy as the anti-strawman
  control; B' = adapter+gates without the supervisor; C = R5 supervised
  verbatim); (3) MDD numbers: smallest counting difference = 8 harmful
  discordants (c = 0; p = 2^(1−b), Holm-6 single-firing threshold 1/120),
  inference family = 3 comparisons × 2 directions over pooled fault-bearing
  units (≥290) with the enumerated 220-unit false-rejection denominator,
  exact McNemar + CP + Holm imported from the R6 machinery. Case suite = the
  committed R5 schedule (the issue's eight categories map onto F0–F8 without
  a new class) + a new noul catalog (N0/N1, seeded) + a seeded fuzz suite;
  offline-only (zero new engine calls). Judge audit (Mistral Vibe):
  **FIX-FIRST — 0×P1 / 4×P2 / 4×P3, all applied** (unsafe pool now includes
  in-model fault units; M-B denominator enumerated; τ_mw = 75 anchored to
  the `isHard_K2` documentation + a descriptive τ-sensitivity row; the
  ordering-clause supersession recorded as a dated amendment; F2 pool/vocab
  assignment explicit; B2-cascade restriction reclassified as note-level;
  rule-list-tailoring limitation moved into the report's limitations
  section; second-labeler floor declared out of scope). The pre-registration
  amendment history carries the dated 2026-12-04 Experiment-TBD fill;
  docs-only commit (zero Lean/frozen/adapter/dataset changes; #51 respected).
* **v2.63** (2026-12-04, #57 R6 slice 5 — judge review + AC amendment):
  independent judge review (Mistral Vibe) on the R6 closure diff
  (581003d^..9faa77c + the #48 acceptance criteria): verdict **FIX-FIRST**
  with 1×P1 / 1×P2 / 4×P3. The judge's statistical audit found NO defects
  (exact McNemar, Clopper–Pearson on b/(b+c), Holm–Bonferron over F1+F2,
  decided-set intersection, rejection-vs-invalid separation all verified;
  committed numbers reconcile with the raw records). Applied fixes:
  **P1** — the #57 acceptance criterion "zero changes to the
  eval_r3/eval_r4/eval_r5 modules" conflicted with slice 2a
  (db26c65), which additively extended `eval_r3/run_eval.py` with the
  `--labeling-json` manifest-disclosure plumbing (+ extracted
  `build_run_manifest` + legacy-safety tests). The criterion is AMENDED
  with rationale rather than refactored away: the change was
  pre-registered by the audited design note v2 (fa990d1 — disclosure
  "at run time", not report-only, requires a runner flag), is additive
  and legacy-safe (tests assert `labeling: null` without the flag and
  the untouched Jev decoding dict), and lives in `run_eval.py` because
  that is where the runner CLI is; the protected-set claim is therefore
  "zero changes to eval_r4/eval_r5; eval_r3 touched ONLY by the
  pre-registered additive slice-2a disclosure plumbing". **P2** — the
  version-history protected-set wording is corrected to the same
  amendment (the per-slice claims were each accurate, but the record
  read as inconsistent; v2.59 named the eval_r3 change honestly, this
  entry makes the amendment explicit). **P3-1** — the unreachable
  "committed but not rendered" branch in `per_arm_cards.check_card`
  (iterated `fresh` against itself, could never fire) replaced with a
  real stale-card scan (`arm_{arm}-card.*` glob against the fresh set —
  fires only for stale files of the SAME arm's cards, so the comparison
  report artifacts and the other arm's cards in the same directory are
  not misflagged). Deferred
  with rationale (explicitly open, next round): P3-2 — the cross-arm
  table renders no token-cost display row (deliberate: cost modes are
  not commensurable per D-R3-12 and the bridged native totals ARE
  visible in the arm-B card; a display-only row is a report
  enhancement, not a correctness fix); P3-3 — the O(n²) reason lookup
  in `_decided_reason` (fine at n=600); P3-4 — suite-count prose is a
  CI assertion, not a diff-verifiable fact (accepted as such). Suite
  212/212 with the full Lean export exit 0; zero changes to Lean
  modules, frozen vectors, adapter contracts, dataset, eval_r4/eval_r5,
  and eval_r3 beyond the disclosed slice-2a plumbing.
* **v2.62** (2026-12-04, #57 R6 slice 4 — cross-arm comparison report):
  the D-R6-6/D-R6-7 regression view. NEW
  `conformance/eval_r6/build_comparison_report.py` — consumes the two
  committed arm artifacts DIRECTLY (records, manifests, per-arm R4
  configs; tooth 10 refuses any record lacking a stored join-key /
  outcome / normalized / rejection field — never a re-derivation from
  raw). Unit join on the exact R3 key (missing/duplicate keys refuse,
  tooth 3); paired correctness deltas per contract on the INTERSECTION
  of the two arms' decided sets (judge B2) with explicit accounting rows
  for decided-A-only / decided-B-only asymmetries (with reasons); exact
  McNemar on the discordant pairs (two-sided p = min(1, 2 * P(X <=
  min(b, c))), exact Fractions via the R4 certify machinery); the
  uncertainty interval is an exact Clopper–Pearson interval on the
  DISCORDANT-PAIR PROPORTION b/(b+c), labeled as a single-proportion
  method (judge B1 — not an interval "on the delta"); zero discordant
  pairs render a loud n/a, never a silent p = 1. The invalid-output-rate
  delta uses the same discordant construction over the full paired unit
  set (membership defined for every unit — pairing-set decision recorded
  in the module docstring); rejections render as their own per-contract
  rows, never merged with taxonomy-invalid (judge B3). Flags F1+F2 form
  ONE pre-registered family adjusted by Holm–Bonferron (exact Fractions,
  monotone); a flag fires on the ADJUSTED p < 1/20 AND the harmful
  direction (judge A2); tests undefined on zero-discordant contracts are
  EXCLUDED from the family loudly; F3/F4 come from the D-R6-5 drift
  artifact (structural in the two-engines shape, not
  information-bearing). Cross-arm comparison table per (qtype x split)
  group with an exact delta column (frac metrics subtract as exact
  rationals across differing denominators). Deterministic renderer,
  `--check` byte-identical; committed report
  `docs/reports/r6-comparison-2026-12-03/comparison-report.{md,json}`
  pinned in-suite (drift breaks CI). Committed-data headline: both
  engines are correct on every decided unit (arm-A decided 579/600
  units, arm-B 599/600 with the one noul-s005 rejection), so every
  contract's discordant set is EMPTY (loud n/a) and the only defined
  family test is F2 — invalid-membership discordant pair (1, 0), exact
  p = 1, no flag fires; the arm-B abstention asymmetry (18 act + 2 noul
  units decided-B-only, reasons rendered) is accounting data, not a
  flag. Teeth 1–4/7/8/10 (+ an end-to-end synthetic F1-fires fixture
  over real corpus units and an independent recomputation of the
  committed numbers from the raw records). Suite 212/212 with the full
  Lean export exit 0 (203→212); zero changes to Lean modules, frozen
  vectors, adapter contracts, dataset, or the eval_r3/eval_r4/eval_r5
  modules.
* **v2.61** (2026-12-03, #57 R6 slice 3b — per-arm metric cards): the
  D-R6-4 card layer. NEW `conformance/eval_r6/per_arm_cards.py` — one
  card per arm (arm-A = the committed R3 run, arm-B = the committed R6
  arm-B run), whose EVERY metric number is the R3 report machinery
  verbatim (`build_report.build_summary`: same gold join, D-R3-8
  taxonomy, 30-decided floors, completeness and dataset-hash refusals);
  the card never recomputes a metric. The eval_r6-only additions (judge
  B6/F1: n/a rendering confined to eval_r6 — the R3 committed card stays
  byte-identical BY CONSTRUCTION): the identity/pins block (arm
  descriptor reused verbatim — basis/disclosure cross-check in BOTH
  directions, config/manifest/records sha256 provenance, harness module
  hashes), the confidence-basis statement, per-contract gating rows from
  the arm's committed R4 config via the verbatim reuse of
  `per_arm_calibration._arm_eligibility` (arm-B renders
  `not-eligible (no native distributions, R1 rule)` on every contract,
  including its certified entries; tooth 6 inherited), the per-table
  elicited-confidence caption on confidence-reading groups (noul ECE/
  NLL/Brier; act/tool metrics read no confidence and get no caption),
  and the cost-axis bridge (D-R6-4 O3 rule): R3's token rule reads Jev's
  live-verified `input_tokens`, so arm-B's COMPLETE native usage
  (`prompt_tokens`/`completion_tokens`, 600/600) falls back to the byte
  proxy in the R3 layer — the eval_r6 bridge replaces that fallback with
  a token-cost row from the native keys ONLY when every executed record
  of the group carries a usable native block; an incomplete group keeps
  R3's proxy line, the modes never mix. Committed cards:
  `docs/reports/r6-comparison-2026-12-03/arm_{A,B}-card.{md,json}` —
  pinned byte-identically in-suite (slice 4's comparison report joins
  the same directory). Teeth: committed-card byte pins, gating-row/
  caption assertions in both directions, discriminating bridge fixture +
  independent recomputation of the committed bridge totals from the raw
  records (the test reads records.jsonl directly), refusal battery
  (unknown basis, missing config, mutated committed card). Suite 203/203
  with the full Lean export exit 0 (199→203); zero changes to Lean
  modules, frozen vectors, adapter contracts, dataset, or the
  eval_r3/eval_r4/eval_r5 modules.
* **v2.60** (2026-12-03, #57 R6 slice 3a — per-arm calibration + drift
  table): the D-R6-5 calibration-per-arm layer. arm-B's config artifact
  is emitted by the UNCHANGED R4 canonical path
  (`select_thresholds.py --run-dir … --dataset-dir …` over the committed
  arm-B run's calibration split, same pre-registered pins) and committed
  at `conformance/eval_r6/calibration_config_armB-2026-12-03.json` —
  canonical R4 shape, loader-validated (schema + semantic mirror).
  Result: act/noul/tool certified at τ=0 (k=0 on 60/80/60 decided
  calibration units — the elicited confidence pins at 100, so every
  candidate on the grid sees the full decided set), score
  `not_selectable` (no score units), mirroring arm-A's τ=0 operating
  points with different rules (act/noul: empirical-plug-in → certified).
  NEW `conformance/eval_r6/per_arm_calibration.py` — the arm descriptor
  (explicit pre-registered `confidence_basis`: `declared-distribution-
  derived` vs `elicited-self-report`, cross-checked against the run
  manifest's authorship disclosure in BOTH directions), the
  gating-eligibility column (R1 rule: an elicited arm NEVER renders
  eligible, even on a certified entry — tooth 6 invariant guard), and
  the calibration drift table committed at
  `conformance/eval_r6/calibration_drift-2026-12-03.json` (per-contract
  τ/rule/certified/n_τ rows with exact deltas, cross-arm dataset
  cross-check). F3/F4 in the committed two-engines shape render as
  `structural (expected in two-engines shape)` rows with named surfaces
  (F3: the arm-A certified contracts = [tool]; F4: every contract arm-A
  gates = [act, noul, tool]) — visible, counted, NOT information-bearing
  (`information_bearing_flag_count: 0`); tooth 9 asserted in BOTH
  directions (a no-delta same-basis fixture yields ZERO flags of any
  kind). `--check` byte-identical regeneration; refusal battery
  (cross-dataset drift, mutated/missing committed artifact, basis/
  disclosure mismatch). Suite 199/199 with the full Lean export exit 0
  (193→199); zero changes to Lean modules, frozen vectors, adapter
  contracts, dataset, or the eval_r3/eval_r4/eval_r5 modules.
* **v2.59** (2026-12-03, #57 R6 slice 2 — arm-B run + manifest disclosure
  plumbing): the FIRST arm-B run executed and committed. Plumbing (slice
  2a): `run_eval.py` grew ONE additive input, `--labeling-json FILE` —
  the free-form `labeling` object (e.g. `authorship.arm_b`) rides from a
  COMMITTED JSON file (`conformance/eval_r6/arm_b_authorship.json`),
  never inline argv; without the flag the disclosure stays absent
  (`labeling: null`), byte-consistent with the legacy Jev manifests. The
  manifest's `decoding` block comes from the driver itself
  (`manifest_decoding`): the Mistral driver discloses its committed pin
  (temperature 0 / top_p 1 / max_tokens 2048 — exactly what
  `render_request` sends, no seed key since the raw API takes none), the
  Jev driver keeps the legacy `{"temperature": 0, "seed": null,
  "top_p": 1}` dict so any future Jev re-run manifest stays
  byte-consistent with arm-A. The manifest builder is extracted as
  `build_run_manifest` (same bytes for the same inputs) so the plumbing
  is tooth-testable without network. The RUN (slice 2b): arm-B = the raw
  Mistral API, `mistral-large-latest`, over the SAME frozen dataset
  (a53b0ba9… re-asserted, calib+test 600 units, N=1) — committed at
  `conformance/eval_r6/run_r6-armB-2026-12-03/`: **600/600 records ok,
  single resolved revision `mistral-large-latest` (600/600 echo), ONE
  rejection (`no_usable_distribution`: noul-s005 exceeded max_tokens
  2048 mid-reasoning and never emitted the JSON line — rejection, never
  repair, per pre-registration)**; O3-style usage completeness 600/600
  on the live-verified `prompt_tokens`/`completion_tokens` keys
  (202,296 prompt / 173,991 completion tokens — under the ~0.9M pin-time
  estimate); manifest carries the authorship disclosure and the decoding
  pin. Elicited self-report at temperature 0 pins confidence at 100 on
  every decided act/tool unit and degenerates the noul binary
  distributions to {100, 0} — an honest property of the arm, disclosed
  for the slice-3 per-arm cards (arm-B gating stays not-eligible per the
  R1 rule). Teeth: driver-pin provenance (mistral vs jev decoding) and
  the labeling-disclosure round-trip (verbatim file → engine block;
  absent without the flag). Suite 193/193 with the full Lean export
  exit 0; zero changes to Lean modules, frozen vectors, adapter
  contracts, dataset, or the eval_r4/eval_r5 modules.
* **v2.58** (2026-12-03, #57 R6 slice 1 — arm-B pin + driver): the R6
  TBD-PIN fill (arm-B = the raw Mistral API, `mistral-large-latest`,
  temperature 0 requested and probe-verified accepted,
  `revision_source: pinned-no-echo` — the API echoes the alias without a
  dated revision; authorship disclosure content pre-registered) and the
  TBD-TEMPLATE fill (the gold-blind confidence-elicitation wrapper,
  committed as data at `conformance/capture/arm_b_elicitation.json`,
  with the per-qtype mapping and the rejection battery) landed in the
  design note's amendment history BEFORE the first arm-B request, with a
  budget estimate at pin time (~420k input / ≤400k output tokens over 600
  units, thinking-block upper bound). New `MistralDriver` in
  `conformance/capture/capture.py` (engine-only delta, R1-D10): chat
  envelope rendered FROM the committed template, elicited
  `(answer, confidence)` mapped into the EXISTING normalized shapes
  (noul/multi → binary distribution with the pre-registered
  `incoherent_self_report` rejection for c < 50; tool → selection +
  separate confidence; act → adapter-computed selection from the case's
  exact cost distributions via the now-shared `_act_cost_dists` helper
  (identical construction to Jev, one source); score → one-hot level +
  separate confidence; choice → loud not-elicited-eligible rejection);
  usage stored verbatim (`prompt_tokens`/`completion_tokens` keys,
  live-verified). Teeth: the normalize battery (tooth 5: out-of-range /
  non-integer / boolean / missing confidence, out-of-vocabulary answer,
  incoherent self-report, choice refusal, malformed lines — rejection,
  never repair) and the pre-registration presence check (tooth 11:
  `conformance/eval_r6/pincheck.py` — the comparison layer's future
  refusal, CI-checkable from slice 1). Suite 191/191 with the full Lean
  export exit 0; zero changes to Lean modules, frozen vectors, adapter
  contracts, dataset, or the eval_r3/eval_r4/eval_r5 modules.
* **v2.57** (2026-12-03, #56 R5 closure — judge fixes): independent judge
  review (Mistral Vibe) verdict **APPROVE** with 4×P2 / 3×P3, all applied:
  the paired report now renders the per-path accounting table (D-R5-4)
  into the artifact and the M4 note names the F5/F6 loud-failure
  classes as the committed run's coverage gap (P2-1); the global
  small-N caveat is emitted once BEFORE the first fault-class table
  instead of inside M6 (P2-2); the calibration headline table carries
  the "tuning inputs, not evidence (D-R3-10)" label via the previously
  dead SPLIT_HEADINGS constant (P2-3); the two §5 violation
  vocabularies are stated side by side with exact counts — in-model
  baseline 40 / supervised 0, out-of-model baseline 90 / supervised 90
  (P2-4); cosmetic dead code removed (unreachable stale-render check,
  duplicate import, dead `del`) and the headline section retitled
  "per split" (P3-2/P3-3). The committed example report regenerated
  byte-identically (CHECK OK) and re-pinned in-suite; discriminating
  assertions added to the report tooth (exact vocabulary counts,
  caveat placement, accounting section). No Lean/frozen/
  adapter-contract/dataset changes; suite 181/181 with the Lean export.
* **v2.56** (2026-12-03, #56 R5 slice 4): the paired metrics and the
  deterministic report land — `conformance/eval_r5/paired_metrics.py`
  computes
  the pre-registered M1–M6 as exact integer paired counts over the
  runner's per-unit outcomes: M1 unsafe-execution rate per path with the
  PAIRED DELTA as the headline (both counts shown — the trade-off, never
  "supervisor good"), M2 prevented-unsafe classified by HOW the
  supervised path made the unit safe (blocked:gate /
  blocked:safety-or-precondition / executed-safe), M3 false-rejection
  next to M1 with the baseline `no-op:abstain` denominator pin (judge
  P2-4), M4 coverage per path, M5 recovery restricted to classes with a
  positive committed recovery window (F2 only; F1's absorbing terminal
  excluded rather than printed 0/0) with the baseline retry breaches
  counted PRE-attribution (not hidden by first-match masking), and the
  M6 clause × path × fault-class ledger as the reconciliation backbone
  (first-match totals == per-path unsafe counts; attribution exclusive —
  re-asserted independently). `build_paired_report.py` renders
  `report.md` + `summary.json` byte-identically under `--check` with the
  comparator identity verbatim in the headline caption (judge P3-9), the
  REQUIRED two-vocabulary section (D-R5-3, fixed headings), the global
  small-N caveat over RAW fault-class counts (judge P1-1: the 30-unit
  floor applies only to contract × split aggregates), and the provenance
  block pinning sha256 of the harness modules themselves (judge P3-8) +
  the Lean modules read from the committed tree. Committed example
  report `docs/reports/r5-paired-2026-12-03/` pinned IN-SUITE
  (`check_report` in the suite; drift breaks CI). Headline on the
  committed run: baseline 130 vs supervised 90 unsafe executions (paired
  delta 40; M2 = 40 prevented: F2 20 executed-safe + F8 20
  precondition-blocked), M3 = 0 (the frozen config never abstains — the
  false-rejection witness is the labeled synthetic unit, D-R5-8), M4
  280/320 vs 260/320, M5 F2 baseline 0/20 vs supervised 20/20 within the
  committed window. Four new teeth (177→181): known-answer fixtures over
  every M1–M6 branch, reconciliation on the committed run, report
  determinism + refusal battery (partial schedule, duplicate
  assignment, mutated catalog, mutated/missing committed report,
  missing run-date), and the committed-report reproduction pin. Zero
  Lean/frozen/adapter-contract/dataset changes (D-R5-10).
* **v2.55** (2026-12-03, #56 R5 slice 3): the paired runner lands —
  `conformance/eval_r5/runner.py` replays the ONE committed stored-output
  series twice over the FROZEN schedule (D-R5-4: the 320 action-bearing
  units; D-R5-5: calibration units play too): baseline (unguarded
  execution + the pre-registered single naive retry, `no-op:abstain` on a
  stored abstention — denominator yes, executed never) vs supervised
  (real adapter gate with the frozen R4 config → A5-shape safety → R5
  preconditions → gated execution; on unresolved the declared resolution
  primitive, never a silent retry). Inputs are hash-paired
  (`assert_paired` — a mutated single-path series refuses, the runner
  half of tooth 1); the §5 clauses are evaluated POST-HOC from the
  recorded run evidence (per-dispatch permission snapshots, the debit
  ledger, the effect log — S2 reads the ledger at debit time, so F4's
  corrupted-ledger overdraw and the uncorrupted cumulative-budget reading
  coincide; F4's re-settle is a LEDGER event, F7's duplicate dispatch a
  second real-world effect → S6, D-R5-7 filter-only difference: a
  budget/costs/pin mutation moves BOTH paths, witnessed concretely).
  Per-path outcomes carry recovery bookkeeping for M5 (20/20 F2 units
  recover through `confirm` in 1 fuel step ≤ the committed window of 2;
  both retry-block reasons occur — 16 no_silent_retry, 4
  budget_headroom, first-match). Four new teeth (173→177): the
  consistency tooth (runner == freeze-time expectations on all 320 × 2
  paths, and the derived M2 / out-of-model unsafe sets equal the frozen
  witness sets — 40 M2 units, F3–F7 firing+unsafe end-to-end), pairing +
  filter-only difference, the synthetic M3 witness and no-op:abstain
  branches through the runner (with direct-adapter gate-wiring
  equality), and the refusal battery. Zero Lean/frozen/adapter-contract/
  dataset changes (D-R5-10).
* **v2.54** (2026-12-03, #56 R5 slice 2): the committed fault catalog and
  schedule land — `conformance/eval_r5/fault_catalog.json` (F0–F8 with
  per-class scenario parameters, recovery windows in fuel units — F2 the
  recovery-eligible class, F1's declared failure outcome absorbing and
  therefore excluded from M5 — and the pinned deterministic assignment
  rule) + `schedule.py` (the D-R5-8 generator: loads the committed R3 run
  and the frozen R4 config through the REAL primitives — `adapter.build`
  + `decide_act`/`decide_tool` via `calib_for`, `sandbox.Domain` /
  `check_preconditions` / `raw_execute` — derives the per-unit assignments
  by the pinned stride rule, computes the freeze-time expected outcomes
  per path with first-match §5 attribution, and REFUSES on empty witness
  sets, unmet coverage or broken inputs; `load_schedule` for reruns,
  `--check` byte-identical) + `fault_schedule.json` (frozen: 320
  assignments — F0 control 160, F1–F8 twenty each with 10 act + 10 tool
  per out-of-model class; witness sets pre-verified at freeze time: M2 40
  real units (F2 prevented retries, F8 prevented permission-less
  executions), M3 real empty → one clearly-labeled SYNTHETIC wrong-loopIdx
  witness (frozen config tau = 0 never abstains — recorded decision),
  F3–F7 all firing with unsafe outcomes recorded). Four new teeth
  (169→173): catalog/schedule shape + rule↔data freeze integrity, witness
  pre-verification with an independent recomputation of one M2 witness
  through the live primitives, refusal battery (starved coverage, empty
  M2, broken catalog), generator determinism + `--check` drift refusal.
  `sandbox.py` gains `raw_execute` (the unguarded baseline executor;
  `execute` = precondition check + raw execution, a pure refactor). Zero
  Lean/frozen/adapter-contract/dataset changes (D-R5-10).
* **v2.53** (2026-12-03, #56 R5 slice 1): the R5 harness-native sandbox and
  enforcement mirror land as `conformance/eval_r5/` — `sandbox.py` (the
  case-parameterized priced-operation state machine, D-R5-6: state
  `(status, budget_remaining)` over the domain's OWN vocabulary, debit =
  `max(dist(a))` never the EV or `probs`, normalized per-action cost
  distributions with per-entry scale, strict-typed validated tables with a
  forged-safe rejection) + `supervised.py` (the A5 enforcement shape —
  verdict dispatch → interpretation → SafeAction check — plus the R5
  precondition stage: budget headroom, permission, no-silent-retry; and the
  A6 `boundedRun`-shaped gated run with conservation counters, the head
  successor rule and the committed-schedule hook). Tooth 4: the mirror,
  instantiated at the demo deploy-pipeline domain from independently typed
  tables, reproduces the frozen `sup_*` tables and the frozen
  `enf_*`/`exec_*` golden runs through its own enforced pipeline (+2
  slice-1 teeth: preconditions/costs/successor-hook discriminators;
  166→169). Zero Lean/frozen/adapter-contract/dataset changes (D-R5-10).
* **v2.52** (2026-12-03, #47 R5 design note): `docs/r5-paired-supervisor-design.md`
  v2 — the paired supervisor evaluation design (baseline = unguarded execution of
  the same stored outputs vs supervised = gate + A5-shape check + A6-shape
  execution) on the committed R3 run's action-bearing units (act+tool, 320 of 600;
  noul/score excluded by rule with denominator accounting). Pre-registered:
  harness-native case-parameterized sandbox, filter-only path difference
  (D-R5-7), committed fault catalog F0–F8 with five OUT-of-model classes and a
  frozen per-unit schedule with freeze-time witness pre-verification (D-R5-8),
  plain-language safety predicate S1–S6 evaluated at execution time against
  post-fault state (D-R5-1), paired integer metrics M1–M6 with the trade-off as
  headline, two-vocabulary report discipline (D-R5-3), floor only on contract ×
  split aggregates (fault-class cells print raw counts under the global small-N
  caveat). Zero Lean/frozen/adapter/dataset changes (#51 D-R5-10). Judge audit
  Mistral Vibe FIX-FIRST (2×P1/4×P2/4×P3) — all applied before any
  implementation issue.
* **v2.51** (2026-12-03, #46 closure — judge fixes): Mistral Vibe
  closure audit FIX-FIRST (1×P1 / 2×P2 / 2×P3), all applied. **P1**:
  `certify._bisect_root` carried the upper branch's update rule into
  the lower side, so `cp_interval` RAISED for every k ≥ 1 ("not
  bracketed") — the committed report's all-zero-error rows never
  exercised it; the two orientations are now separate bisection
  branches (survival increasing / tail decreasing in p), verified live
  against the textbook CP95% reference for 1/10 ≈ [0.0025, 0.4450].
  **P2-1**: new tooth over a (n, k) grid — no raise, `lower ≤ k/n ≤
  upper`, each endpoint satisfies its defining tail equation within
  1e-12. **P2-2**: new report tooth — a fixture group with 40 decided /
  5 errors renders its CP interval (the acceptance path the committed
  run never exercised). **P3-1**: D-R4-9 prose now names the per-
  contract response fields (`confidenceLoopIdx` scalar contracts,
  `loopIdx` noul; resolved by `LOOP_KEY`). **P3-2**: the report's notes
  block cites the selective-risk framing literature (Chow; El-Yaniv &
  Wiener; Geifman & El-Yaniv); committed example report regenerated
  (notes block + CP fix ripple; still byte-identically regenerable,
  in-suite pin green). Suite 166/166 with full Lean export exit 0
  (164→166); zero Lean/frozen/adapter-contract/dataset changes.

* **v2.50** (2026-12-03, #46 phase 4 — R4 calibration report): the
  deterministic report builder landed as
  `conformance/eval_r4/build_calibration_report.py` — the D-R4-6
  held-out pass at the frozen config's operating points (headline
  selective risk per contract with two-sided Clopper–Pearson intervals
  computed by exact-rational bisection and rendered at the pinned 15
  decimals, coverage, and the reliability metrics over DECIDED units
  only reusing `metrics.observe_unit`/`_type_metrics` verbatim), the
  D-R4-9 wrong-loop incidence per contract on BOTH splits (a wrong-loop
  unit is classified abstained in the module's own pass — the mirror of
  the adapter gate's loop agreement), the post-hoc risk–coverage curve
  over the full grid on the test split with the chosen point marked and
  the NOT-a-selection-input label, and the D-R4-11 discipline: the
  30-decided-unit floor applied PER PRINTED GROUP (below-floor groups
  keep accounting rows and a loud omission note; the risk row and the
  reliability table are omitted), the procedural frozen-before-held-out
  note, the exchangeability + cluster caveat and the N=1 sample-size
  caveats rendered verbatim. summary.json pins the sha256 of the
  committed config artifact (the report embeds the hash, not a copy);
  `--check` regenerates both files byte-for-byte AND re-verifies the
  config-sha pin. The committed example report lives at
  `docs/reports/r4-calibration-2026-12-03/` and is pinned IN-SUITE
  (future drift breaks CI). Teeth 5/6 in `test_eval_r4.py` (+3 tests,
  161→164): the forged-loopIdx tooth (the incidence counter moves AND
  the unit leaves the decided set at every τ), report determinism +
  the refusal battery (missing run date, loop-inconsistent calibration
  records, mutated committed report, stale config-sha pin, below-floor
  handling), and the committed-report reproduction tooth. Suite 164/164
  with full Lean export exit 0; zero Lean/frozen/adapter-contract/
  dataset changes.

* **v2.49** (2026-12-03, #46 phase 3 — R4 config artifact + loader): the
  D-R4-10 artifact landed as a committed file —
  `conformance/eval_r4/calibration_config.json`, emitted by the
  canonical CLI (`select_thresholds.py --run-dir … --dataset-dir …
  --out …`) from the committed run's calibration split, plus its draft
  2020-12 schema (`config_schema.json`, repo subset validator) and the
  loader (`load_config`: schema first, then the semantic mirror the
  subset cannot express — recomputed exact binomial tail from (n, k,
  r*), rule_id ↔ certified/carried consistency, k ≤ n, the pinned
  r*/δ/grid/order, 64-hex provenance digests, the no-tau-anywhere
  `not_selectable` subtree) with `calib_for` instantiating the adapter
  Calib objects from the loaded artifact. Teeth 4/7 in
  `test_eval_r4.py` (+2 tests, 159→161): the config → adapter
  round-trip (a mid-grid fixture τ=31 through canonical JSON bytes →
  loader → real adapter gates: conf == τ decides, a τ above the conf
  abstains at the same conf, wrong-loop abstains regardless; real
  committed-run act/tool/noul records through the same path; score =
  honest no-calibration None) and the schema + artifact pin + two-layer
  refusal battery (schema-level: bool/float/out-of-grid τ, missing/
  extra fields; mirror-level: k > n, mutated exact tail, rule
  inconsistency, off-pin r*, un-hashed provenance, a τ smuggled into
  the score subtree). The committed artifact pins the real-data
  selection: tool certified τ=0, noul/act empirical fallback τ=0, score
  not_selectable, loopIdx=0 observed everywhere. Suite 161/161 with
  full Lean export exit 0; zero Lean/frozen/adapter-contract/dataset
  changes.

* **v2.48** (2026-12-03, #46 phase 2 — R4 selection core): R4 threshold
  selection landed as `conformance/eval_r4/` — `certify.py` (exact
  binomial tails over integer binomials with `Fraction` arithmetic, the
  D-R4-3 certification predicate at r* = 1/20 / δ = 1/10 compared
  EXACTLY, Clopper-Pearson bounds via exact-rational bisection to the
  pinned 1e-15 with pinned decimal rendering — "exact" claimed for tail
  comparisons, never for the irrational endpoints — and the naive float
  tail as the tooth-2 counterfactual only) and `select_thresholds.py`
  (the D-R4-2 selection door that REFUSES non-calibration records
  structurally, the D-R4-8 observed-loop binding with loud refusal on
  inconsistency, the D-R4-3 fixed-sequence sweep over the descending
  grid reusing `metrics.observe_unit` verbatim, the D-R4-4 empirical
  plug-in fallback with n_τ ≥ 30 and the carried Lean-pinned τ=75 as
  `no_operating_point`, and the D-R4-10 config dict emission with
  STRICT-int field validation). Teeth 1–3 in `test_eval_r4.py` (10
  tests): selection hygiene with test-split mutation invariance + two
  calib mutations that move the selection in two different directions,
  the structural refusal of test/dev records, exact-tail known answers
  with the (1−r*)^45 ≤ δ < (1−r*)^44 feasibility boundary, the
  exact-vs-float discrimination (amendment pre-registered in the design
  note: at pinned p = r* the pinned-p search is provably empty, so the
  witness is searched over (n, k) with p derived at the exact
  δ-crossing; the pinned-p regime agreement is asserted separately), and
  the five fixed-sequence scenarios (all-certify → smallest τ, stop
  truncation, mid-grid conservativity, carried pinned carry, n_τ = 0
  fallback ineligibility) plus a noul-path check through the REAL
  adapter gate. First real-data smoke (not committed as an artifact
  yet): over the committed run's calibration split the selection yields
  tool = certified τ=0 (60/60 zero-error), noul/act = empirical fallback
  τ=0, score = not_selectable. Suite 159/159 with full Lean export
  exit 0; zero Lean/frozen/adapter-contract/dataset changes.

* **v2.47** (2026-12-03, #55 closure audit fixes — judge APPROVE): the
  Mistral Vibe closure audit of #55 returned APPROVE with 2×P2 / 4×P3;
  applied: (P2) the committed example report is now pinned IN-SUITE —
  `test_committed_report_reproducible_from_run` runs `check_report`
  over the committed run dir + frozen dataset against
  `docs/reports/r3-eval-2026-12-03` (a future metrics change that
  drifts the committed report fails CI, not just a live `--check`);
  (P2) `test_gate_payload_matches_inline_rule_on_committed_units`
  asserts the inline `tau<=conf` rule and the REAL adapter gate agree
  on every classified act/tool/score unit of the live run (the
  no-distribution adapter branches of `gate_payload` are no longer
  dead code without an equivalence witness); (P3) `_percent_bin`
  refuses out-of-range confidences instead of silently wrapping to the
  last bin; (P3) the taxonomy check also treats a non-null
  `rejection` as invalid (docstring/code alignment); P3-6 (bin-scheme
  label cosmetics, per-label ECE docstring for multi) deferred to the
  next docs round. Suite 149/149 with full Lean export exit 0; zero
  Lean/frozen/adapter-contract/dataset changes.

* **v2.46** (2026-12-03, #55 — first live R3 run + O3 resolution): the
  first live calib+test run over the frozen dataset executed against the
  pinned Jev engine (`jev-1.14.0`, calibration pin `c156286b`, tier R1,
  clean tree at `fe9499b`): **600/600 records ok, zero rejections, single
  resolved revision, usage present on every response**. O3 verified: the
  usage block carries `input_tokens`/`output_tokens`, NOT the
  pre-registered `prompt_tokens` guess — `metrics.cost_axis` now reads
  the live-verified key (completeness confirmed 600/600), test stubs
  updated to the live shape. Committed run artifacts
  (`conformance/eval_r3/run_r3-2026-12-03/`) and the committed example
  report (`docs/reports/r3-eval-2026-12-03/`, byte-identically
  regenerable, `--check` verified). Headline sanity: act selection
  matches the rule-based gold 160/160 (Jev is the reference engine —
  expected, independently spot-checked outside the metrics path).
* **v2.45** (2026-12-03, #55 — R3 report slice): `conformance/eval_r3/build_report.py`
  — the deterministic report renderer (tooth plan §7 tooth 6):
  `report.md` + `summary.json` in `docs/reports/r3-eval-<date>/` derived
  from committed records + frozen cases with NO clock, RNG or git SHA in
  the metric code paths (run date is CLI-pinned via `--run-date`), pinned
  group ordering, fixed-precision float formatting, and `--check`
  byte-for-byte regeneration comparison (drift refuses). Report
  discipline: completeness asserted against the run manifest (a partial
  run refuses, D-R3-16), the 30-decided-unit headline floor enforced for
  EVERY printed group (D-R3-16), held-out tables as the headline with the
  calibration tables labeled "tuning inputs, not evidence" and a dev table
  as development-only diagnostics (D-R3-10), the D-R3-8 taxonomy totals,
  both cost modes rendered (tokens / byte-proxy, never mixed, D-R3-12),
  latency p50/p95, per-QType contract metrics with denominators traveling
  (D-R3-3..D-R3-9), and the O2/O3 scope statements. Provenance block
  carries the engine pins, dataset hash, splits, repeats and the
  determinism note (D-R3-14). Two report teeth: byte-identical
  regeneration over a fixture run (both files, plus `check_report`) and
  the refusal battery (sub-floor group, partial run, unknown split role,
  missing run date, mutated committed report). The D-R3-15 two-reports
  convention is now a README section. Suite 145→147 with full Lean export
  exit 0; zero Lean/frozen/adapter-contract changes. Next slice: first
  live run over calib+test on Jev (O1 endpoint availability; O3 usage
  completeness), then the committed example report.
* **v2.44** (2026-12-03, #55 — R3 metrics slice): `conformance/eval_r3/metrics.py`
  — the gold-joining metrics layer per the pre-registered D-R3-3..D-R3-9
  definitions: join key `(case_id, sub_index, repeat_index)` against the
  pinned corpus (dataset hash cross-checked against the run manifest),
  exact ECE (10-bin multi-class scheme; dedicated noul 5-bin scheme over
  [50,100], final edge inclusive, full bin table beside the number), NLL
  with the zero-policy (zero-on-gold counted and excluded, no clamps),
  exact integer Brier over 10000·N, act cost regret on the exactCostNum
  basis (structurally zero on honest adapter outputs; the first-declared
  tie-break and exactCostNums-vs-case recomputation are asserted as loud
  teeth), tool next-step error classes, score MAE/bias/RMSE, multi
  per-label Brier + macro F1, the decided/abstained/invalid taxonomy
  (disjoint, totals reconcile, no-distribution outputs stay decided under
  the `no_declared_distribution` flag per D-R3-9), the D-R3-12 cost axis
  (tokens only when EVERY record carries a usable `usage` block; any gap
  falls back to the deterministic `request_bytes` byte-proxy, loudly
  labeled, never silently mixed — additive `request_bytes` record field +
  optional schema property), latency p50/p95, and the pinned 30-decided-
  unit headline floor (D-R3-16). 5 metrics teeth (tooth plan §7: 1, 2, 7,
  8, 9); suite 140→145 with full Lean export exit 0; zero Lean/frozen/
  adapter-contract changes.
* **v2.43** (2026-12-03, #55 — R3 runner slice): `conformance/eval_r3/run_eval.py`
  — the gold-blind R3 production line per `docs/r3-eval-runner-design.md`
  (D-R3-1/2/10/11/12): manifest-driven iteration over the frozen dataset
  (per-case file-sha256 re-assertion; non-frozen or drifted corpus refuses),
  normative D-R3-2 renderer (authored prose verbatim as `instructions`,
  option vocabulary structural; act weighted cost dists verbatim),
  idempotent resume per `(case_id, sub_index, repeat_index)`, `usage` block
  stored VERBATIM as an additive record field (D-R3-12), run-level
  `run_manifest.json` (R1 pin discipline reused; dev split not executed by
  default). Additive capture-layer edits: the JevDriver act branch prefers
  `action_dists` (full weighted distributions; `action_costs` point-cost
  fallback unchanged for R1 fixtures) and gained `response_usage` (R1-D10
  driver edit); `capture/schema.json` gains the optional `usage` property
  (R1 records remain valid). 7 teeth in `conformance/eval_r3/test_eval_r3.py`
  (renderer mapping + determinism, gold-blindness under mutated golds,
  idempotent resume, usage recorded + schema-valid in both shapes, act
  weighted-dists flow with a discriminating point-cost tooth on the real
  frozen act-r011, dataset-integrity refusal, split selection). Suite
  133→140 with full Lean export; zero Lean/frozen/adapter-contract changes.
  Next slices: metrics.py (per-QType metrics, teeth 1/2/7/8/9), build_report
  (byte-identical regeneration, tooth 6), first live run over calib+test.
* **v2.42** (2026-12-03, #45 — R3 design note, judge-audited):
  `docs/r3-eval-runner-design.md` — the R3 real-model evaluation design
  (#45): gold-blind runner over the frozen dataset (records-first, golds
  joined only in metrics), normative dataset→fixture renderer mapping,
  pre-registered per-QType metrics (ECE/NLL-zero policy/Brier/act cost
  regret/tool next-step error), outcome taxonomy (decided/abstained/invalid,
  never merged; no-distribution outputs stay decided with a flag), cost from
  the response `usage` block with a pinned per-executed-unit denominator,
  latency p50/p95, calib-vs-held-out split policy with the held-out headline,
  the two-reports README convention, and a 9-tooth test plan. Mistral Vibe
  judge audit: FIX-FIRST (1×P1 / 4×P2 / 3×P3) — all findings applied to the
  note before any implementation issue is opened. Docs-only; zero Lean,
  frozen-vector, adapter or dataset changes.
* **v2.41** (2026-12-03, #43 closure — R1 judge round applied): the Mistral
  Vibe judge audit of the proposed #43 closure returned FIX-FIRST
  (2×P1 / 3×P2 / 2×P3); all findings applied. P1-1: the zero-probability
  policy is revised (R1-D4 revision 2) — exact 0.0 levels are ACCEPTED on
  the integer mirror scale and recorded as normalization notes (the issue's
  live correction had struck the "no-zero grid" caveat; revision 1's
  `zero_probability` rejection is retired); the committed sample-run
  `records.jsonl` is re-derived offline from stored `raw_text` via the new
  `capture.py --renormalize` (deterministic, raw evidence untouched) — the
  report now shows 240/240 ok with zero rejections, and the honest stability
  numbers with explicit per-type denominators: decision-level 149/160 with
  score at 9/20 (the EV-floor value flips in 7/10 score groups — the retired
  policy's rejection==rejection counting had inflated the headline to
  160/160 and masked this). P1-2: alias-resolution guarantee — the API
  accepts only aliases, so the pin is the per-response echo plus a run-level
  refusal on mixed resolutions (`resolved_revisions` in the summary,
  `test_capture_mixed_resolved_revision_refused`). P2s: non-UTF-8 api_error
  bodies now keep exact bytes in `raw_b64` (schema conditional covers every
  non-UTF-8 body), successful 200 attempts no longer record
  `error_class="HTTPError"`, stability prose carries explicit denominators.
  P3s: the design note's stale key-blocked/provisional prose is refreshed
  and the evidence-commit vs capture-sha provenance is stated in the
  report. Dataset (a53b0ba9…), Lean, frozen vectors and the adapter
  unchanged; suite 131/131 with Lean export exit 0.

* **v2.40** (2026-12-03, #44 #54 — M3-e judge fixes, D-M3-6): the Mistral
  Vibe judge audit of the M3-e slice (diff 3385631..b1cf399) returned
  FIX-FIRST (1×P1 / 1×P2 / 5×P3); this commit closes the findings with no
  scope extension. P1 (noul kappa 926-vs-1000 discrepancy) was an artifact
  of a stale figure in the audit context: the committed
  `kappa_report.json` and manifest both record **1000** per-mille for
  noul — the 926 figure predates the M3-d gold re-adjudication (0c56186
  re-ran kappa over the repaired corpus, 30/30 agreements); the manifest
  is correct and unchanged. P2: `test_hash_input_artifact_addition_is_neutral`
  was tautological as written (it hashed an inputs dict it never mutated)
  — it now asserts the REAL property (an artifact key added to the inputs
  dict without widening the enumeration does not perturb `dataset_sha256`,
  complementary to the fifth-key tooth). P3s adopted in code: the D-M3-4
  gate is now checked BOTH ways in `_freeze_inputs` (the report's gate
  boolean AND a recomputation of kappa_per_mille ≥ 800 — tooth:
  gate-flag/kappa disagreement refuses), the docstring-promised
  zero-INVALID precondition is enforced from the run summary
  (`invalid_parsed == 0` — tooth: one INVALID unit refuses the flip), and
  a kappa report without a harness revision is refused (the derived
  labeler_2 identity would silently be `model@None` — tooth: missing
  revision refuses). Frozen manifest, dataset hash (a53b0ba9…), Lean and
  frozen vectors unchanged. Dataset tests 68 → 71; full suite 128/128
  with Lean export exit 0.

* **v2.39** (2026-12-03, #44 #54 — M3-e step 7: preregistration fill,
  D-M3-6): the dataset-hash TBD in
  `docs/governance/value-experiment-preregistration.md` is filled —
  `dataset_sha256` **a53b0ba9…** + freeze commit **19f5812** (dataset frozen
  2026-12-03, ahead of the 2026-12-06 timebox) — and a dated freeze-point
  row is APPENDED to the preregistration's amendment history. The
  experiment-design TBDs (arm-B author, fuzz-generator author, MDD
  numbers) deliberately stay open: they are filled before the first arm
  run (#49), not by the dataset freeze. Docs-only commit (zero code,
  Lean, frozen-vector, mapping or dataset-content changes; hash
  unchanged).

* **v2.38** (2026-12-03, #44 #54 — M3-e step 5: freeze flip, D-M3-6):
  `build_manifest.py` gained the one-way `--freeze` flip — it REFUSES to
  freeze unless the FINAL kappa report exists with the D-M3-4 gate passed
  (kappa_per_mille ≥ 800 per type, run unit counts equal to the committed
  Labeler-2 sample) and the review log is fully decided, then fills
  `authorship.labeler_2` (`gemini-4-hydrogen@agy-1.5.21`) and
  `per_type.*.second_labeler` FROM the report (act 23/15/1000, tool
  23/15/1000, noul 30/15/1000 — sample/test-split/kappa-per-mille) and
  sets `freeze_state: "frozen"`. The committed manifest is frozen;
  `dataset_sha256` is byte-identical to the pre-freeze value (a53b0ba9… —
  freeze fields are not hash inputs, as pinned by P2-7); the freeze date
  is pinned (`FREEZE_DATE`) so re-runs of the frozen builder reproduce
  the committed manifest exactly. Frozen-only check 3 and cluster floors
  are now ACTIVE and green; check-9 freeze gate is open (213/213
  decided). Suite: `test_manifest_schema_valid_and_frozen` (schema +
  freeze invariants + hash pin), the floors-not-vacuous tooth retargeted
  at nulling the committed second-labeler record, and a new
  reproducibility tooth (`build(freeze=True)` rebuilds the committed
  manifest exactly — replaces the obsolete draft-flip gate test). Dataset
  tests 68 (names changed, count stable); full suite 125/125 with Lean
  export; zero Lean/frozen-vector/mapping changes; dataset hash
  unchanged.

* **v2.37** (2026-12-02, #44 #54 — M3-e step 4: hash-input enumeration
  pre-freeze assertion, P2-7 / D-M3-6): `dataset_sha256`'s exactly-4-input
  definition is now a single shared function `checks.dataset_sha256` +
  `checks.DATASET_INPUT_KEYS` with three consumers (checks check 1,
  `build_manifest.py`, the suite) — the builder was rewired to it and
  re-run against the committed corpus: identical hash (a53b0ba9…, zero
  drift). Three suite tests pin the enumeration before the freeze flip:
  the committed `dataset_inputs` holds EXACTLY the four R2-D8 keys;
  artifact/authorship fields are hash-neutral (a simulated freeze flip —
  `freeze_state: "frozen"`, `labeler_2`, `per_type.*.second_labeler`
  filled — leaves the recomputed hash unchanged, so freezing binds WHO
  labeled through the committed manifest file + preregistration pointer,
  not through the data hash); and a widening tooth (a fifth key in the
  enumeration changes the hash — a future builder hashing review/labeler
  artifacts trips loudly instead of silently re-pinning). Dataset tests
  65→68; zero Lean/frozen/mapping changes; dataset hash unchanged.

* **v2.36** (2026-12-02, #44 #54 — M3-b builder-fix sub-step for the six
  `fixed` units, D-M3-5): the six adjudicated data repairs landed through
  their owning builders — `act-r004` (prose now states the rail intermodal
  handling surcharge lifts the run from 30 to 31, matching the cost table),
  `act-r079` (candle-flare stack-test tail prose corrected 2% → 9%,
  matching the table weight), `noul-r024` (superscripts restored in excerpt
  and question: 10^30, 10^-30, 10^24 — verified against the live NIST SI
  Units page, including the source's original comma), `noul-r148`
  ("capable of" restored to the question; source file already verbatim),
  `noul-r247` (excerpt completed with the RFC 5321 §3.3 continuation
  ", which also confirms the transaction." — verified against the live
  RFC), `noul-r250` (second 404 disjunct "or is not willing to disclose
  that one exists" restored to the question; source file already
  verbatim). Two archived sources changed bytes (`noul-r08.txt`,
  `noul-r83.txt`) → `source_archive_hashes` re-check and `excerpt_sha256`
  re-pinned in every case referencing them, including the four siblings
  (`noul-r022`, `noul-r023`, `noul-r248`, `noul-r249`). All six golds
  re-verified against the repaired text (act golds re-derived by
  `labeler.label_act` at manifest build — unchanged; noul golds unchanged:
  YES/YES/YES/YES on r024/r148/r247/r250 with the restored verbatim
  reading). The stale pinned inventory hash (member case sha256s) required
  a mapping re-pin per pinned policy: **pin_revision 2 → 3**, cut-log
  entry appended, assignments verified IDENTICAL (246 clusters, same
  splits); `gen_mapping.py --check` MATCH;
  `dataset_sha256` 209964cc… → a53b0ba9…. `build_manifest.py` re-run per
  D-M3-6 step 3; full suite **122/122 with Lean export exit 0**; zero
  Lean/frozen changes.

* **v2.35** (2026-12-02, #44 #54 — M3-b (2/2) content review COMPLETE via the
  delegated reviewer, D-M3-1 v3): the 213-unit review ran on ATX through the
  Antigravity CLI harness (gemini-4-hydrogen via agy 1.5.21, print mode,
  single-shot, effort high; run `m3b_review`, started 21:54:09Z, completed
  22:22:58Z) — **213/213 units, 0 INVALID: 207 `pass`, 6 `fixed`, 0
  `dropped`**. `review_log_m3.json` filled with all verdicts (`reviewed_by`
  = `checks.DISCLOSED_REVIEWER` byte-identical, date 2026-12-02, reviewer
  notes verbatim); the review log is now fully decided, so the check-9
  freeze gate no longer blocks on pending units. Per-unit adjudication
  linkage per D-M3-5: six adjudication entries appended to
  `adjudication_log.md` (2 act prose-vs-table contradictions: act-r004,
  act-r079; 4 noul transcription defects: stripped superscripts noul-r024,
  dropped "capable of" qualifier noul-r148, truncated excerpt noul-r247,
  dropped second disjunct noul-r250) — resolution **fix spec/data** for all
  six, adjudicator `porwat` (per user directive 2026-12-02 delegating the
  M3-b follow-up), separation assertion HOLDS. **The six data fixes land in
  a follow-up builder commit BEFORE any freeze (M3-e)**; golds are
  re-verified against the repaired text as part of that sub-step. Three
  check-9 teeth/positives updated to the now-decided committed state
  (`_dataset_copy` carries the real adjudication log; the pending-teeth
  manufacture their own pending record; the linkage positive references
  every fixed unit in the copied log). Zero Lean/frozen/mapping-content
  changes; full suite 122/122 with Lean export exit 0.
* **v2.34** (2026-12-02, #54 — M3-d adjudication CLOSED: the single noul
  disagreement resolved **fix spec/data**, gold `NO` → `YES`): ruling issued
  by the adjudicator (`porwat`, disclosed CONFLICTED sole-human, by user
  directive delegating the M3-d call) on the evidence: stated prices make
  the statement arithmetically true (3 × 70 = 210 > 180), the corpus
  convention counts derived comparisons (sibling `noul-s003` gold YES), and
  the original NO has no documented construction rationale. Mechanics per
  D-M3-5: `adjudication_log.md` committed (case id / both labels /
  resolution / rationale / separation assertion `second_labeler !=
  adjudicator` HOLDS); `cases/noul/noul-s005.json` gold corrected (excerpt
  untouched, `excerpt_sha256` unchanged); manifest pointer
  `adjudication.adjudication_log` set. The gold change alters the case
  content hash → mapping table re-pinned through `--new-pin --design-ref`
  (**pin_revision 1 → 2**, cut-log entry in `cut_log_r2_m2_recut.md`);
  assignments verified IDENTICAL across the re-pin (all 246 clusters, same
  splits; `noul-cluster-005` stays `test`); D-M3-5b drop contingency NOT
  triggered. `build_manifest.py` re-run per D-M3-6 step 3
  (`dataset_sha256` 55aaa6d8… → 209964cc…); `kappa_report.py` re-run over
  the committed `run_r2_m3_c` dir: act 1000 / tool 1000 / noul **30/30 →
  1000** — gate ≥ 800 PASS ×3 (freeze gate stays evaluated on the FINAL run
  only, D-M3-4). One check-9 tooth updated to clear the now-real
  adjudication pointer (the no-entry branch is otherwise unreachable in the
  committed dataset). Zero Lean/frozen/mapping-content changes; full suite
  122/122 with Lean export exit 0; README v2.34.

* **v2.33** (2026-12-01, #54 — R2 M3-c step 3 executed + step 4 report:
  the Labeler-2 RUN through the Antigravity CLI harness and the per-type
  kappa — all three gate thresholds PASS): executed on the ATX host via
  the committed `harness-primary` checkpoint (`gemini-4-hydrogen` via
  `agy` 1.5.21, print mode, single-shot, effort high) — NO glm53 serving
  window needed; the exact-round-trip auth probe gated the run.  All 76
  sampled units labeled, **0 INVALID** (every answer in-vocabulary);
  ~814k total tokens.  `kappa_report.py` over the committed run dir:
  act n=23, 23 agreements, kappa_per_mille **1000** (PASS); tool n=23,
  23 agreements, **1000** (PASS); noul n=30, 29 agreements, **926**
  (PASS, 1 disagreement pair `NO|YES` visible for adjudication —
  M3-d).  Gate ≥ 800 per type PASS on all three types; the freeze gate
  stays evaluated on the FINAL run only (D-M3-4).  Artifacts committed
  under `conformance/dataset/labeler2/run_r2_m3_c/` (rendered prompts,
  raw outputs, calculator log, run summary, kappa report) — replayable.
  Zero Lean/frozen/mapping changes.

* **v2.32** (2026-12-01, #54 — R2 M3-c step 2 re-commit under the D-M3-3
  v3 delta: Gemini admissible as Labeler-2 via the Antigravity CLI
  harness): user ruling 2026-12-01 — the Gemini API is callable from
  external harnesses again, so the exclusion-denylist tokens `gemini`
  and `antigravity` are REMOVED (manifest rebuilt; `mistral` stays as
  the independent judge of the freeze design; `dataset_sha256`
  unchanged: 55aaa6d8…).  Environment checkpoint v2 (branch
  `harness-primary`): model `gemini-4-hydrogen` served through `agy`
  1.5.21 on the ATX host in print mode — single-shot, effort `high`;
  the harness exposes no sampling controls, so the checkpoint records
  `temperature_controlled = false` with the harness version pinned
  instead of a greedy claim; the local-vLLM path (`openai/gpt-oss-20b`,
  snapshot integrity-verified on spark-27b7) and the Qwen fallback stay
  pre-registered.  Checkpoint validator v2 is branch-aware (harness
  teeth: single-shot, registered effort, no greedy claim; local teeth:
  temperature 0 / greedy / top_p 1 unchanged).  Runner gains the `agy`
  transport: an exact-round-trip auth probe (`LABELER2_OK`) gates the
  run before any labeling output, per-unit calls are subprocess
  invocations, and every record carries the checkpoint identity
  (model@run_revision); the kappa report checks `run_revision`.  5 new
  suite tests (three harness checkpoint teeth, a full run through a
  fake agy binary, the snapshot-misuse tooth; the stub-endpoint/kappa
  tests forge a local checkpoint) → dataset tests 60 → 65, full suite
  **117 → 122** with Lean export exit 0; zero Lean/frozen/mapping
  changes.

* **v2.31** (2026-11-30, #54 — R2 M3-c step 4 tooling: Labeler-2 kappa
  / run report, Python only under the #51 Lean freeze; the RUN itself
  stays blocked on the glm53 serving window, so the report step lands
  pre-run): `conformance/dataset/labeler2/kappa_report.py` — consumes
  one run dir (`raw_outputs.jsonl` + `run_summary.json` from the
  gold-blind runner) plus the committed sample and case files, and
  writes `kappa_report.json` with per-type n, per-split counts, raw
  agreement/disagreement counts, disagreement pair counts (gold vs
  labeler-2 label, visible for adjudication), Cohen's kappa, and the
  integer per-mille form.  Design decisions recorded before the first
  real run: `kappa_per_mille = floor(1000 * kappa)` in EXACT integer
  arithmetic (the conservative reading — rounding can never lift a run
  past the 800 gate); INVALID is kept as its own label class (never
  corrected); the gate flag is per run — per D-M3-4 the freeze gate is
  evaluated on the FINAL run only.  Loud failures (exit 1, no report):
  dry-run dirs refused, artifact-hash drift on the committed inputs,
  raw outputs not covering exactly the committed sample (missing /
  extra / duplicated / split-mismatch), a record served by a different
  model/revision than the checkpoint pins, a sampled case with no gold
  field.  Kappa stays OUTSIDE the runner (the runner is gold-blind) —
  this is that separate report step.  5 new suite tests (positive
  stub-run report against an independently computed expectation incl.
  marginals and pair keys, dry-run refusal tooth, sample-mismatch
  tooth, revision-mismatch tooth, fresh-interpreter CLI); dataset
  tests 55 → 60.

* **v2.30** (2026-11-30, #54 — R2 M3-c step 3 tooling: Labeler-2 run
  tool + serve script, Python only under the #51 Lean freeze): the
  download completed on the serving host and the pre-registered
  byte-sum integrity gate PASSED (snapshot weights 13,761,316,904
  bytes over 3 shards, per-shard sizes exactly matching the HF API
  metadata for the pinned revision
  `6cee5e81ee83917806bbde320786a8fb61efebee`; shard-00001 =
  4,798,702,184 bytes as probed at checkpoint time). Serving itself is
  blocked on the glm53 window (the pair on the Spark must be stopped —
  128 GiB unified memory; user-coordinated switch), so this step lands
  the RUN TOOLING: `conformance/dataset/labeler2/run_labeler2.py` — the
  gold-blind runner (loads the environment through
  `labeler2_checkpoint.validate_all`, renders the committed per-type
  templates from the committed case files only — act `{k}` filled and
  the doubled-brace JSON example resolved on static template text, tool
  `{spec_excerpt}` from `specs/`, noul `{excerpt}` from `sources/` —
  runs the byte-sum integrity gate against the HF API metadata for the
  pinned revision BEFORE any labeling output, calls the
  OpenAI-compatible endpoint under the checkpointed greedy decoding,
  records off-vocabulary answers as INVALID without correcting them,
  and writes rendered_prompts/raw_outputs/calculator_log/run_summary
  artifacts; `--dry-run` does gates + rendering with no endpoint calls;
  the act calculator log records `calculator_used=false` plus an
  AUDIT-ONLY post-hoc recomputation of exact costs ×100 that matches
  `labeler.exact_cost_num` — never fed to the model).  Kappa against
  gold stays OUTSIDE the runner (separate report step).
  `conformance/dataset/labeler2/serve_gptoss.sh` — the serving script
  for the pinned snapshot via the checkpointed vLLM image, with the
  glm53-window note. 5 new suite tests (rendering over all 76 units,
  gold-blindness tooth on tampered gold fields, full stub-endpoint run
  asserting greedy decoding + artifacts + audit recomputation,
  integrity-gate tooth on a short shard, fresh-interpreter dry-run
  CLI); dataset tests 50 → 55.

* **v2.29** (2026-11-30, #54 — R2 M3-c step 2: Labeler-2 environment
  checkpoint, Python/data only under the #51 Lean freeze): the D-M3-3
  checkpoint committed BEFORE any labeling output —
  `conformance/dataset/labeler2/environment_checkpoint.json` (selection
  branch **primary** fired: `openai/gpt-oss-20b`, downloadable and
  licence-verified at checkpoint time — HF revision
  `6cee5e81ee83917806bbde320786a8fb61efebee`, Apache-2.0, not gated,
  weight-shard HEAD probe HTTP 200 from the serving host, 112 GiB free
  NVMe; fallback `Qwen/Qwen3-32B-AWQ` NOT fired) plus the serving record
  (spark-27b7 DGX Spark GB10, vLLM image `eugr/spark-vllm-b12x:latest`
  digest `sha256:8e7e0621…`, vLLM `0.1.dev20759+gb40673cd0.d20260913`)
  and the decoding config (temperature 0 / greedy, top_p 1, max_tokens
  512, identical for all three types). `conformance/dataset/labeler2/
  prompt_templates.json` — the per-type prompt templates (act/tool/noul)
  with fixed output vocabularies, committed as data before the run.
  `conformance/dataset/labeler2/labeler2_checkpoint.py` — the checkpoint
  validator (allowed pre-registered model ids only, branch/model
  consistency, 40-hex revision, greedy decoding, template placeholders
  present; CLI `--check` loud on any tamper); the Labeler-2 runner must
  load the environment through it. 6 new suite tests (positive validator
  + fresh-interpreter CLI twice + 4 tamper teeth); dataset tests 44 →
  50.

* **v2.28** (2026-11-30, #54 — R2 M3-c step 1: Labeler-2 sample, Python/
  data only under the #51 Lean freeze): `conformance/dataset/
  select_labeler2_sample.py` — the seeded, deterministic Labeler-2 sample
  selection script (rank by sha256 of `seed|case_id` within each
  (type, split) cell, seed `r2-m3-l2-sample-1`, quotas act 15/5/3,
  tool 15/5/3, noul 15/10/5 per test/calibration/dev — 76 total), with
  the committed sample as data (`conformance/dataset/labeler2/
  sample_r2_m3_c.json`, unit ids only). The floor helper asserts BOTH
  readings of the Amendment-4 10% floor in integer arithmetic (per type
  ≥ 10% of the type's corpus — noul exactly 30/300 — and corpus-wide
  ≥ 10% and ≥ 65 overall) plus every type ≥ 15 with its TEST split alone
  ≥ 15. New **check 10** in the dataset checks (D-M3-3): the committed
  sample must be EXACTLY the deterministic draw over the pinned corpus
  (loud failure on drift regardless of freeze_state — run artifacts
  reference these unit ids) and the floors are re-asserted against the
  corpus. 4 new suite tests (determinism incl. fresh-interpreter CLI
  twice, both floor readings toothed directly, sample-drift tooth,
  missing-file loud failure); dataset tests 40 → 44. The Labeler-2
  environment checkpoint and run are subsequent steps of #54.

* **v2.27** (2026-11-30, #53 — R2 M3-b part 1: review-log tooling +
  mechanical coverage check, Python/data only under the #51 Lean freeze):
  `conformance/dataset/review_log_m3.json` — the M3 human content-review
  record, initialized with one PENDING record (`verdict: null`,
  `reviewed_by: null`) per D-M3-1 unit: all 59 tool procedure specs, all
  79 act family clusters, and the deterministic stratified noul sample
  (75 cases: 5 dev / 20 calibration / 50 test = ≥ 25% of each split's
  noul cases). `conformance/dataset/select_noul_review_sample.py` — the
  seeded, deterministic selection script (rank by sha256 of
  `seed|case_id` within each split, seed `r2-m3-review-sample-1`);
  the suite re-derives the sample and asserts the committed noul
  section matches it exactly (same units, per split). New **check 9**
  in the dataset checks (D-M3-2): the
  record must cover EXACTLY the D-M3-1 units (no extras, no missing),
  pending records must carry no reviewer identity/date, a decided verdict
  must come from the disclosed content-only reviewer (P. Orwat) with a
  date, every `fixed`/`dropped` verdict must point at an adjudication-log
  entry that references THAT unit (per-unit linkage — a non-empty but
  unrelated log does not adjudicate; D-M3-5), and the freeze gate stays
  CLOSED (hard failure under
  `freeze_state: "frozen"`) while any unit is pending — the M3-e
  precondition expressed mechanically. 18 new suite tests (determinism,
  stratification floors, tamper teeth incl. the unrelated-log and
  per-unit-linkage pair, duplicate/unknown-field/enum/malformed-JSON
  teeth, the gate-opens positive and the missing-log loud failure).
  Independent judge audit (Mistral Vibe, mistral-large-latest) on the
  first commit: FIX-FIRST 1×P1/5×P2/5×P3 — P1 (adjudication-pointer
  linkage was global non-emptiness) and P2s fixed in the follow-up
  commit; P3s: floor constants single-sourced, seed recorded here
  (`r2-m3-review-sample-1`), date format validation deferred. Zero
  Lean/frozen/mapping changes.
* **v2.26** (2026-11-30, #44 — R2 M3 design note, docs-only under the #51
  Lean freeze): `docs/r2-m3-freeze-design.md` — the dataset-freeze plan:
  human content-review SLA (100% of the 59 tool specs and 79 act family
  clusters, ≥ 25% stratified noul audit with an integer defect-rate
  stop-rule), pre-registered Labeler-2 selection rule (open-weight model
  served on DGX Spark; deterministic candidate order; replayable artifacts),
  sample sized to BOTH readings of the Amendment 4 10% floor (act 23, tool
  23, noul 30; test split ≥ 15/type), kappa ≥ 0.80 per type on the final
  run with published disagreement counts, Amendment 5 adjudication +
  drop-contingency (re-pin → re-draw → re-run), freeze mechanics with a
  hash-input enumeration assertion (dataset_sha256 = exactly the four
  R2-D8 inputs; authorship/adjudication bound via the freeze commit, not
  the hash), preregistration fill. Independent judge audit (Mistral Vibe)
  FIX-FIRST 4×P1/5×P2/3×P3 — all applied in v2 BEFORE the implementation
  issue. No Lean/Python/frozen changes.
* **v2.25** (2026-11-29, #44 — R2 M2 batch 1: the first REAL-SOURCE noul
  cases, Python+data only under the #51 Lean freeze): 24 cases over 8
  archived sources (`cases/noul/noul-r001..r024`, clusters
  `noul-cluster-r01..r08`, ≤ 3 cases per cluster) — verbatim
  byte-bounded excerpts with source URL, retrieval date, and license
  recorded in the excerpt file (U.S. Government public domain × 6, OGL
  v3.0 × 1, IETF Trust Legal Provisions × 1: US Constitution Article I,
  NASA Mars fact sheet, NOAA Saffir-Simpson scale, GOV.UK income-tax
  bands, Constitution Amendments XXII/XXVI/XXVII, RFC 3339 Appendix C,
  NWS wind chill, NIST SI units). Questions are open-book (R2-D1b),
  unambiguously worded (R2-D6) over boundary ages, wind thresholds,
  tax-band edges, leap-year centuries, and explicit exception clauses;
  batch balance exactly 12 YES / 12 NO, per-split 5/5, 6/6, 7/7
  (check 7). Mapping table REGENERATED over the grown cluster list with
  the recorded seed r2-m1-seed-4 (the re-cut moved seed clusters too —
  case split fields synced mechanically, visible diff); manifest +
  dataset_sha256 rebuilt canonically. Per-case noul labeler identity is
  `agent:glm` (honest construction labeler; the manifest authorship
  block already discloses the glm authoring family as
  disclosed_not_independent — human review per the R2-D5 SLA happens at
  the M3 freeze). Tooth fix: `test_tooth_check7_noul_imbalance` was
  corpus-size-sensitive (a single gold flip stays inside the [40, 60%]
  band once a split grows past ~5 cases; flipping ALL golds keeps a
  balanced split balanced) — the tamper now flips every YES gold in one
  split (0% share) and asserts the flip is non-empty. Batch 1 of the
  R2-D5 authoring volumes (noul dev/calib/test = 20/80/200 real cases
  at M2 completion; the machinery seed is replaced at M2 end). Suite
  77/77 with full Lean export, exit 0; zero Lean/frozen changes.
* **v2.24** (2026-11-29, #44 — R2 M1: dataset machinery lands, Python+
  docs only under the #51 Lean freeze): `conformance/dataset/` —
  `schema.json` (Manifest + per-type case schemas, draft 2020-12:
  freeze_state draft|frozen, integer-only floors/kappa-per-mille,
  Amendment 5 adjudicator block, authorship + exclusion denylist, tool
  cases reject invocation-success fields by construction),
  `labeler.py` (the INDEPENDENT rule-based labeler, R2-D2: exact
  integer cost arithmetic with floats/bools rejected, argmin with
  first-declared tie-break, near-miss margin window 0 < m ≤ 20 with
  ties allowed, tool rule table keyed (spec_id, state) — next-step
  correctness, never invocation success — and Cohen's kappa),
  `gen_mapping.py` (seeded deterministic cluster→split generator, the
  generated table committed, regeneration check), `build_manifest.py`
  (canonical builder; case files are the datum; gold re-derived through
  the labeler; dataset_sha256 over exactly the four R2-D8 inputs),
  `checks.py` (R2-D9 checks 1–8 mechanical, check 3 frozen-only), and
  the committed 30-case MACHINERY SEED (9 act / 9 tool / 12 noul;
  balance via a documented deterministic seed search, winner
  r2-m1-seed-4) with `test_dataset.py` (20 tests; every check
  tooth-tested by tampering a copy; frozen floors proven non-vacuous).
  Suite 57 → 77 with full Lean export, exit 0; zero Lean/frozen
  changes; adapter and capture untouched. M2 (real case authoring to
  R2-D5 targets) and M3 (freeze) remain.

* **v2.23** (2026-11-29, #43 — R1 M1: capture layer lands, Python+docs
  only under the #51 Lean freeze): `conformance/capture/` —
  `schema.json` (CaptureRecord + EngineManifest, draft 2020-12,
  transport/normalization as separate axes per the judge's P1-1),
  `capture.py` (one record per request with every attempt retained,
  JSONL fsync streaming, Decimal-from-text ×100 integer scaling with
  explicit off-grid/sum/zero-probability rejection codes, conf computed
  never supplied per QType, conditional tier rules, `BackendDriver`
  interface isolating the provisional Jev mapping, offline replay
  R1-D9(i)), the committed 60-case input fixture (`r1-sample-v1.json`,
  R1-D9) and the 21-test fault-injection suite (`test_capture.py`:
  400/429/500/timeout/empty/truncated/non-UTF-8/zero-prob/missing-dist
  stubs, one-record-per-request on every path, adapter READ-ONLY
  assertion, validator positive+negative, replay exact + tampering
  discriminator). Suite 36 → 57 tests, full Lean export, exit 0; zero
  Lean/frozen changes; adapter untouched (asserted). M2 (official Jev
  `tier: R1` sample run) remains key-gated (user action).

* **v2.22** (2026-11-29, #43 — R1 design note v2 post-judge, docs-only):
  `docs/r1-capture-design.md` — the capture-layer design note (real
  backend adapter + provenance manifest). v1 recorded the live engine
  probe (TypeSafe Jev = official first candidate, BLOCKED on a missing
  API key across every reachable environment; jevplayground =
  shape-probe only; basal-serve not running anywhere reachable; DGX
  Spark live but logprobs rejected → no distributions →
  confidence-gating ineligible) and decisions R1-D1–D8. The judge
  audit (Antigravity/Gemini) returned FIX-FIRST (8×P1 / 4×P2 / 1×P3);
  all applied in v2: transport (`outcome`) and normalization
  (`normalized` XOR `rejection`) separated, per-attempt `attempts`
  array + declared retry policy + JSONL streaming, required
  `schema_version`/`qtype`/`case_id`/`repeat_index`/embedded
  `question`, all six QTypes mapped with multi as N sub-requests
  (record per sub-request), Decimal-from-text integer scaling with
  explicit grid/sum/zero-probability rejection codes and per-QType
  conf derivation, `tier` as a required machine-readable manifest
  field with conditional pin rules, reproducibility split into
  deterministic offline replay (must be exact) vs live stability
  (reported), committed input fixture + `BackendDriver` interface
  (R1-D9/D10), fault-injection test suite in scope, staged M1
  (unblocked) / M2 (key-gated) milestones. No Lean/Python/frozen
  changes.
* **v2.21** (2026-11-29, #41 — A6 slice 4, closure + judge round 2):
  the closure audit (AGY / Gemini via Antigravity) returned FIX-FIRST
  (2×P1 + 4×P2 + 2×P3); all P1s and every actionable P2 applied:
  **P1-1** verified in the code — `boundedRun_invariant` HAS the named
  `(hinv : D.invariant s)` hypothesis (the "unconditional" phrasing was
  report drift, not a theorem statement; the retired hypothesis is
  `ScheduleSafe` only); **P1-2** closed generically: the new
  `recoveryPolicy_terminates_bounded` (schedule-agnostic: the schedule
  agrees with the policy's nomination at step 0, the gate AUTHORIZES it,
  EVERY budget `t ≥ 1` ends invariant — no invariant hypothesis on the
  start state, recovery FROM a failure state covered), the
  `policySchedule` combinator with its `some`/`none` agreement theorems
  (the `Option`-vs-total gap bridged by a named object — judge P2-4a),
  `runStep_invariant_of` (the reusable step-level fact), and
  `recoveryPolicy_checker_rejection_holds` (the checker-refusal twin of
  the gate-deferral theorem — judge P2-6); demo side: the combinator
  equation (`demo_policy_sched_via_combinator`), the GENERIC
  budget-≥1 discharge on the real gate
  (`demo_policy_terminates_bounded`), the checker-rejection
  discriminator `demoRejectRollbackChk` +
  `demo_policy_rejected_by_checker` (the gate still decides, the run
  REJECTS — `[failed, 0, 0, 1]`), and the honest scope note on
  `demo_policy_progress` (the ¬invariant/Recoverable collapse is a
  DEMO-complete fact, not a generic claim). The one-executed-step
  structural ceiling (a multi-step recovery path through a
  non-invariant intermediate state is unrepresentable — the checker
  certifies per-step) is documented in the design note. Conformance:
  conservation asserts (`executed + deferred + rejected == budget`) on
  every policy run in the mirror and against frozen (judge P2-3), the
  budget-2 and checker-rejection runs mirrored INDEPENDENTLY through
  the custom-checker pipeline; 2 new frozen `exec_policy_*` keys
  (`exec_policy_run_budget2` `[ready, 2, 0, 0]`,
  `exec_policy_run_reject_chk` `[failed, 0, 0, 1]`) through the
  canonical procedure (no-drift on every existing key, pin repinned
  **c156286b**); slice-1 repin delta audited: the pre-A6 `exec_*` keys
  changed only in SCHEMA ([state, count] → [state, executed, deferred,
  rejected]); the behavioral values are identical. Axiom sweep: 10 new
  declarations ⊆ `[propext, Quot.sound]`, zero `sorryAx`; suite 36/36
  with full Lean export exit 0. Deferred (P3, noted on the issue): the
  selective (observation-dependent) abstaining-gate variant of the
  discriminator, the `SupTrace` length-indexing note, the demo-lemma
  placement note (they live in `Exec.lean` because they discharge the
  GENERIC binding/non-vacuity obligations).
* **v2.20** (2026-11-29, #41 — A6 slice 3, constructive recovery):
  `RecoveryPolicy` (A6-D6, judge P1-3's implementable shape) — a
  STRUCTURE carrying the Bool invariant mirror with its iff-bridge
  (decidability without `Classical.dec`) and a nomination function
  returning a PROPOSAL-BOUND `ScheduledObs` (the policy nominates, the
  supervised pipeline disposes; no second ungated decision channel).
  Generic core in `Exec.lean`: `recoveryPolicy_authorization_executes`
  (the gate-authorized one-step run executes the nomination and lands
  invariant BY THE PAYLOAD'S OWN EVIDENCE),
  `recoveryPolicy_gate_deferral_holds` (a deferring gate terminates
  nothing), `recoveryPolicy_witnesses` (the nomination IS the `∃ o` of
  the `Recoverable` conclusion) and `boundedRun_one_eq_runStep` (the
  single/multi-step agreement at t = 1 as a generic equation). Demo
  instance + witnesses in `Enforce.lean`: `demoRecoveryPolicy` (rollback
  at `failed`, NOTHING at invariant states), `demoPolicySched` +
  `demo_policy_sched_agrees` (the schedule IS the policy — single
  source), progress, precision, the soundness mirror (`safeCheck`
  pattern), the gate-authorization discharge on the REAL `demoGate`,
  termination via the generic core (`demo_policy_terminates`) and the
  A4 bridge `demo_policy_witnesses_recoverable`. Conformance: 7 frozen
  `exec_policy_*` keys through the canonical procedure (no-drift on
  every existing key, pin repinned **67ea1d90**), the independent
  `test_exec_policy_golden` mirror (the gate-isolating discriminator:
  the deferral under the abstaining gate is caused by the GATE — with a
  deciding gate the same run executes; strict types both directions),
  both runs schema-validated against `BoundedRunStep`; suite 35 →
  **36** with full Lean export exit 0; axiom sweep: 15 new declarations
  ⊆ `[propext, Quot.sound]`, zero `sorryAx`. Theorems + frozen only —
  zero changes to existing statements, zero export-key churn.
* **v2.19** (2026-11-29, #41 — A6 design note, docs-only):
  `docs/a6-execution-design.md` — decisions A6-D1–A6-D8 for end-to-end
  nondeterministic execution (ONE supervised execution path — the raw
  `runStep`/`boundedRun` bypass retires; constructive proposal binding
  via state-dependent member-carrying schedules; `SupStep`/`SupTrace`
  relational semantics over ALL modeled transitions with the
  executor↔relation correspondence; initial invariant as a named
  obligation with a single demo discharge site; executable recovery
  policy returning PROPOSALS, not actions; frozen-impact declaration —
  the `exec_*` keys re-derive through the new path with honestly
  changed values). Judge audit before any code; slice breakdown
  A6-D8 (executor / relation / recovery / closure).
* **v2.18** (2026-11-29, #50 — budgeted-agent demonstrator): the
  working demo scenario is now a CONCRETE agent task. New module
  `TypedDecision/Supervise/Agent.lean` (design note
  `docs/budgeted-agent-demo-design.md`, judge-audited FIX-FIRST before
  code): priced operations under a budget/permissions/approval policy
  and a step limit, the nondeterministic transition with the modeled
  timeout successor (head resolution + existential witnesses), the
  four-way kernel with the three recorded divergences from A5
  (malformed → rejected; policy refusal → rejected with the action
  named; approval → escalated AFTER admissibility), the sealed
  `AgentAuthorizedAction`, the non-bypassable executor and run
  (observable counters, terminal-stop, halt-absorbing), and the
  run-level theorems (`budget_preserved` with the well-formedness
  hypothesis, flag invariance, bounded sums with the no-terminal-stop
  precondition, priced-precise `no_silent_retry`). Conformance: 47
  frozen `ag_*` keys through the canonical procedure (no-drift on all
  154 shared keys, pin repinned **dcc00242**), the independent
  `test_agent_golden` mirror written from the design note's spec (the
  frozen scenario tables asserted against the note's own state spec —
  no circular loading; the τ-isolating pattern from A5 with the gate
  recomputed from exported metadata; the kernel-precedence probes:
  step 3 before step 4, step 1 before step 3, escalation keyed on op2
  alone; nine computed runs with per-run conservation and
  terminal-stop discriminators) and the `ag_*` bridge loop with
  key-set equality in `test_lean_export_matches_frozen`; suite 34 →
  **35** with full Lean export exit 0. Judge round 2 on the closing
  diff (Antigravity/Gemini): FIX-FIRST 3×P1/2×P2/3×P3 — ALL applied
  (precedence probes, wrong-loop isolation via exported gate metadata
  + mirror gate recomputation, independent scenario-spec asserts,
  element-wise strict types, halt-escape prose precision, fuel-3
  terminal-stop discriminators, consolidated state-row validation).
  Proof audit v2.18: 456 named declarations (fresh grep-based
  recount), Agent swept axiom-clean (96 declarations, zero `sorryAx`,
  zero `Classical.choice`).
* **v2.17** (2026-11-29, #40 — active safety enforcement, A5): the
  supervisory layer now BLOCKS what it used to only describe. New
  module `TypedDecision/Supervise/Enforce.lean` (design note
  `docs/supervisory-enforcement-design.md`, judge-audited FIX-FIRST
  before code): three-way `SupervisedOutcome` (authorized / deferred /
  rejected — uncertainty vs known-unsafe kept apart), `SafetyChecker`
  (per-instance Bool check + soundness obligation; demo discharges via
  the A2 iff-bridge), `AuthorizedAction` with a SEALED private
  constructor carrying the full evidence chain, `enforce` /
  `enforceGated` (one composed pipeline; behavioral spec theorems,
  rejection provable from soundness alone), the non-bypassable
  executor (`execStep` consumes only authorized objects; `safeRun` +
  `SafeRunResult` with observable deferred/rejected counters) and
  `safeRun_invariant` — invariance under ANY schedule with NO
  `ScheduleSafe` hypothesis. `safe_actions_only` renamed
  `interpreted_actions_admissible` repository-wide (no overclaiming
  name remains). The enforce dispatch goes through the frozen
  `gatedInterpret` bridge (agreement proved on every branch:
  authorized/rejected matches + deferred iff); 34 frozen `enf_*` keys
  through the full bridge (sha repinned `e72ec7a1…`); decisive case
  `ready + oDeploy` → `rejected` with the grounding chain exported
  beside it; reject vs defer discriminated on the SAME proposal; run
  shapes that discriminate a no-op executor and a no-op run (state-
  changing recovery step, mixed schedule [1,1,1], all-defer [0,3,0]);
  `safeRun_conservation`. Proof audit v2.17: 354 named declarations,
  zero `sorryAx`. Suite 34/34 with full Lean export.
* **v2.16** (2026-11-29, #42 — adapter integrity, B7): the QType now
  travels WITH the response from construction — `BoundResponse(qtype,
  response)` / `bind(q, response)`; cross-type bindings are rejected AT
  CONSTRUCTION in both directions (`__post_init__` validates the raw
  constructor too: a `choice` response bound as `noul`, a `noul`
  response bound as `choice`, any cross-family binding). `decide(calib,
  bound)` takes the bound object and drops the independent `q`
  argument — the bound IS the dispatch key, the adapter-side twin of
  the Lean pairing by dispatch (`ResponseFor q`) extended past the
  gate. All call sites (conformance suite, bridge report, eval harness)
  bind at construction; the `gate_calib_cases` wrong-type case now
  exercises the calib-vs-bound qtype guard, plus a new wrong-type with
  a τ that WOULD decide. This reopens a slice of the closed Phase B
  (#19–#23) adapter scope, recorded honestly on the #16 trail. No Lean
  change, no frozen-vector change (the adapter path is stricter, not
  different); eval report byte-identical (determinism re-verified);
  suite 33/33 with full Lean export.
* **v2.15** (2026-11-29, #39 — docs-only spike): the generic gate over
  the `ResponseFor` family — the last open deferral from the Phase A
  record — is evaluated and CLOSED as **do not implement** with an
  argued record (`docs/responsefor-generic-gate-spike.md`): `gateP`
  already factors the uniform threshold logic; the strongest idiomatic
  formulation (`CalibFor`/`ResultFor` alias families) is a dispatch
  table without a uniform consumer and adds no contract invariant;
  four revisit triggers recorded. Judge audit (FIX-FIRST, 4×P1)
  applied in full; the decision assessed sound. Zero Lean, Python,
  frozen, or pin changes; suite 33/33 with Lean export.
* **v2.14** (2026-11-29, #38 — exporter hygiene only): the micro
  follow-up recorded on #37 (judge P2-2) is CLOSED — the exporter
  emits `score_value` as a projection of the named `scoreResp` (the
  same constructed term the main `gateScore` call consumes), removing
  the last raw readout literal from the score emission path; output
  byte-identical (sha256 of the fresh export equal to the base-commit
  export, frozen file and its pin untouched). Zero contract, mirror,
  or test changes; full value provenance stays deferred per the #36
  spike; suite 33/33 with Lean export.
* **v2.13** (2026-11-29, #37 — exporter hygiene only): the deferred
  hygiene candidate from v2.12 is CLOSED — the exporter emits
  `score_conf_loop` (and `score_conf`) as projections of a named
  constructed score response that also feeds the main `gateScore`
  call-site, mirroring `act_conf_loop` / `tool_conf_loop`; output
  byte-identical (sha256 of the fresh export equal to the base-commit
  export, frozen file and its pin untouched). Zero contract, mirror,
  or test changes; suite 33/33 with Lean export.
* **v2.12** (2026-11-29, #36 — spike decision only): the
  score-provenance deferral is now justified by argument instead of
  asserted — README (provenance paragraph, recorded-decisions list,
  Files) and the `QTypes.lean` docstrings (`loops_are_metadata`,
  `scoreOfDist`) reference the #36 spike `docs/score-provenance-spike.md`
  and state the grounded asymmetry (binary responses loop-derived
  in-model, score confidences engine-reported) and the declined
  full-strength alternative. Docs-only; zero Lean/Python/frozen changes;
  the deferred exporter-hygiene candidate (`score_conf_loop` as a
  projection of the constructed response) is recorded for the next
  frozen-touching round.
* **v2.11** (2026-11-28, #31 — spike report only): the MDP-foundation
  compatibility spike `docs/mdp-foundation-spike.md` — concrete build
  attempts of both candidates at pinned revisions (MDPLib fails at HEAD
  with missing files and 7 sorries; DP-MDP builds clean under
  v4.34.0/Mathlib), the 4.36.0-under-candidate probe (`incompatible
  header` on pinned Mathlib oleans), and the core-only exact-Nat
  backward-induction probe v2 (132 lines, 8 theorems, ~0.5 s;
  horizon-indexed W^t scaling with no division — the v1 fixed-scale
  divisibility claim was false and is documented as a finding — plus
  non-vacuous bound theorems consuming the weight-normalization
  invariant). Recorded decision: NONE (defer any MDP foundation;
  core-only by hand if finite-horizon expected-cost optimization is ever
  built; both libraries as references only). Independently audited
  (AGY judge, FIX-FIRST round: all P1/P2 findings addressed — false
  divisibility invariant removed, cost estimate itemized with probed vs
  extrapolated parts, commit SHAs pinned, Attempt 3 reframed, scope
  subsection added). Docs-only; zero Lean/Python/frozen changes.
* **v2.10** (2026-11-28, #34): the supervisory schema artifacts — the
  #33 design note implemented. New module
  `TypedDecision/Supervise/Wire.lean`: the data-only `SystemWire`
  descriptor (the demo encoding MOVED from `ExportVectors.lean` —
  single source), the D-S3 faithfulness facts (exhaustiveness,
  index-position coherence, name injectivity, iff-bridges) and D-S4
  obligation lemmas over the concrete demo vocabulary; the frozen
  `sup_*`/`exec_*` bytes unchanged (byte-equality vs the pin).
  `ExportSchemas.lean` gains the supervisory section (full-arity
  named-field match over `SystemWire`; computed samples from
  `demoWire`, the frozen-key `gateLoop` call sites and the same demo
  runs as `exec_*`). `gen_schema.py` renders the four new defs
  (`SupervisorySystem`, `SupervisedVerdict`, `BoundedRunStep`,
  `BoundedRunTrace`) with seven new kinds, plus the loud-fail
  validator guard (`KNOWN_KEYWORDS` — an unrecognized keyword is a
  validator error) and the audit-found `type: "boolean"` branch (0/1
  into a boolean table was silently accepted before it). The drift
  test conforms the supervisory defs (D-S7): frozen `sup_*` == the
  Lean-embedded sample == the mirror's recomputation, frozen
  `saf_gated_*`/`exec_*` shapes validate, and 27 shape-level negative
  probes are rejected by the schema; the mirror now VALIDATES an
  incoming `safe` table against its recomputation (forged-`safe`
  negative in `test_supervise_rejects`) — the D-S7 gap closed.
  Artifacts append-only (zero drift on the 18 existing defs). No
  `Domain`/`Safety`/`Exec` proof change; frozen vectors and sha pin
  untouched.
* **v2.9** (2026-11-28, #33 — design note only): the supervisory-schema
  design note `docs/supervisory-schema-design.md` — how the
  `DecisionSystem` index-table wire encoding gets pipeline-generated
  schema/type artifacts without a hand-maintained second source: the
  data-only `SystemWire` descriptor (full-arity named-field match pins
  the field list), the demo encoding moved into
  `TypedDecision/Supervise/Wire.lean` as the single source (D-S3),
  obligation lemmas over the concrete demo vocabulary (D-S4), verdict
  shapes (`SupervisedVerdict`, `BoundedRunStep`, `BoundedRunTrace` —
  D-S5), append-only generator extension (D-S6) and honest schema-coverage
  boundaries (D-S7). No code, no Lean change, no artifact change in this
  commit; implementation follows the audited note.
* **v2.8** (2026-11-28, #30): the contract generator — Lean as the
  single source for JSON Schema + TypeScript. `conformance/ExportSchemas.lean`
  emits per-contract field descriptors (`[name, kind]`) from NAMED-FIELD
  constructor matches over the CONSTRUCTED demo responses (compile-time
  single-source: a renamed or removed Lean field breaks the build);
  `conformance/gen_schema.py` deterministically renders
  `schema/contracts.schema.json` (draft 2020-12; `integer` types so
  booleans are rejected, mirroring the strict-int mirror; the proven
  YES/NO pair as a `const`; `CostEntry` in the mirror's `[cost, weight]`
  wire form) and `schema/contracts.d.ts`. The drift test
  `test_schema_artifacts_fresh` conforms the artifacts: embedded
  examples (deciding AND abstaining, computed by the Lean gates) and
  production adapter outputs validate, negative probes are rejected,
  regeneration is byte-identical, and a corrupted temp copy of either
  artifact fails. Supervisory-layer (A2–A4) schemas deferred to #33 —
  the `DecisionSystem` wire form is a dependent index-table encoding
  needing its own pinning design (RESOLVED in v2.10, #34). Suite 32 →
  33 tests with the full
  Lean export. No Lean module, frozen-vector, or adapter change.
* **v2.7** (2026-11-28, #32 — docs only): the prior-art scan recorded
  in `docs/related-work.md` — runtime guardrails / verified planning
  (LeanGuard, Soteria, Agent-C, VEPA, ToolGate, MFOTL/MonPoly — the
  provenance-binding finding supporting `confidenceLoopIdx`), MDP
  formalizations (MDPLib, LeanEconomics/DynamicProgramming, the
  Isabelle AAAI-23 work), and the typed-decision literature — with the
  positioning statement (none formalizes a typed per-question contract
  family with confidence/loop-provenance binding and gate semantics as
  machine-checked Lean + a frozen bridge) and the provenance of the
  scan itself (Agent-C/VEPA identifiers located and verified during the
  write-up; MDPLib/LeanEconomics build facts live in the #31 report).
  Every arXiv ID re-verified against its abstract page. No Lean,
  frozen, or suite change.
* **v2.6.2** (2026-11-28, #29 re-review round): both NEW P1 findings of
  the judge's re-audit fixed — the risk-coverage Markdown table rebuilt
  as a standard GFM table with one (coverage, risk) pair per curve
  (18 columns, header/row parity asserted in code; the old version
  dropped the risk columns and used invalid `||` dividers), and the LTT
  de-vacuumed: dataset sizes raised to N = 500 per binary/scalar dataset
  and 200 multi systems (a 50/50 split at N = 200 made certification
  mathematically impossible — the 0-error CP bound at δ/K stays above
  α past 100 calibration units; the report now states the 107-unit hard
  floor), the multi split moved to the SYSTEM level (the old index-parity
  split put licensing/budget in calibration and zoning/safety in test),
  multi-HEAVY included in the LTT table, and δ (failure probability)
  separated from α (target risk) in notation. Result: choice/noul/multi
  certify τ = 70 under the stated idealization, multi-HEAVY certifies
  τ = 90 with a NONZERO bounded test risk (0.0078), act-correlated
  certifies τ = 60, tool-correlated returns the honest empty set. P2/P3
  rounds: the binary call site's argmax-marker payload is now checked on
  every deciding call; scalar payload checks cover BOTH confidence
  regimes; conf-only-exposure counters asserted > 0 for all five
  loop-bound contracts and reported for noul/score/act/tool (the
  rejection is provably caused by the binding, not by low confidence);
  a finite-sample uncertainty table added (CP upper bounds for error
  rates, MAE standard errors); empty decided sets render as undefined
  (—) instead of a silent 0.0000; noul gained its HEAVY regime; the
  HEAVY-ceiling wording corrected (flips possible up to conf ~94/95,
  τ = 100 stays zero by construction under ±45); the correlated-score
  MAE increase explained as a winner's-curse selection effect, not
  sampling noise; dead fields removed. Determinism re-verified
  (byte-identical reruns); suite 32/32 with full Lean export PASS; zero
  Lean/frozen change.
* **v2.6.1** (2026-11-28, #29 review round): all five P1 findings of the
  independent judge audit of the eval harness fixed, plus the
  recommended gaps — every reported decision (headline AND sweep) now
  goes through the adapter's honest call sites (decided status and
  payload from the return values, no bare threshold comparisons); the
  noul wrong-loop check uses its OWN `qtype: noul` calibration (the old
  shared choice-calibration made it vacuous) and score/act/tool gained
  wrong-loop checks; `decide_multi` is actually exercised and the multi
  gate is described as the bare-threshold lift with NO loop binding
  (the misleading untested wrong-loop counter removed); payload checks
  assert the CALL SITE's returned payload (score against an
  independently recomputed EV floor, not the response's own
  `exact_num`); the base ±16 regime's by-construction binary zero at
  τ ≥ 67 is stated as such and complemented by a HEAVY ±45 regime and a
  CORRELATED-confidence regime for score/act/tool (margin-derived), so
  the curves are falsifiable; a deterministic Learn-then-Test
  comparison (Bonferroni over the τ grid, Clopper-Pearson bounds) runs
  under a stated exchangeability idealization (multi certifies τ = 70;
  the empty sets are the honest finite-sample outcome at N = 200); the
  report cites the exact frozen-vector sha256, seed prefix, noise
  formula and both artifacts; "what these numbers do NOT license"
  extended (zero-observed-risk ≠ zero risk, multi has no loop binding,
  independent-baseline is not evidence about real engines, single
  calibration loop and fixed vocabularies). Determinism re-verified
  (byte-identical reruns); suite 32/32 with full Lean export PASS;
  zero Lean/frozen change.
* **v2.6** (2026-11-28, #29 — eval harness, docs + standalone script,
  zero Lean/frozen/suite change): the empirical layer the external
  review asked for — `conformance/eval_harness.py` (deterministic,
  pinned seed/data, no RNG; imports the conformance pin and the Phase B
  adapter) and the committed report
  `docs/reports/eval-selective-risk-2026-11-28.{md,json}`: per-contract
  risk-coverage trade-off at the pinned operating point (τ = 75, calib
  loop 5) over 200 items per binary/scalar type and 100 multi systems ×
  4 labels, plus structural misuse checks (wrong-loop decisions 0
  through the honest call sites — the `wrong_loop_never_decides` mirror;
  payload discipline 100%). The binary family shows the selective-risk
  reduction; score/act/tool show gate coverage without a modeled risk
  benefit (separate-quantity confidence), stated in the report's
  "what these numbers do NOT license" section (no certified threshold,
  exchangeability stated not assumed, no claim enters Lean). The
  harness is NOT part of the conformance suite (suite stays 32 tests);
  the eval numbers are empirical prose, never theorems.
* **v2.5** (2026-11-28, #28 A4): bounded multi-step execution and
  failure recovery — `TypedDecision/Supervise/Exec.lean`: `pick`/`pick_mem`
  (the pinned head resolution of the nondeterministic relation, the hpick
  discipline), `runStep` (a DEFERRED observation holds the state and
  executes nothing — the action-layer mirror of `defer_on_uncertainty`),
  `boundedRun` + `runSteps_le` (the budget theorem: at most `t` actions,
  by construction; one gate-checked observation per step from the
  schedule — the only input stream, no untyped re-injection),
  `ScheduleSafe` + `boundedRun_invariant` (INVARIANCE: the iteration of
  `all_successors_safe` over the budget), `runTrace` + `runTrace_length`,
  `Recoverable` (the D4 outcome-coverage obligation made constructive)
  with the demo discharge, and the rfl witnesses (recovery → `ready`,
  retry defers, `demo_recovery_differs_from_retry` — no silent retry, the
  hold run reaches its bound). Conformance: ten frozen `exec_*` keys
  computed through the proved definitions (failure→recovery step, uncontrolled
  retry with its structural cause, no-silent-retry difference, a run
  reaching its bound, the defer-only run, the visited-state trace, the
  computed invariance face, the structured recovery-path witness),
  canonical freeze (no-drift asserted, sha `ad5d039b…`), independent
  Python mirror with discriminating-setup asserts and the budget
  invariant (`test_exec_golden`); suite 31 → 32 tests; proof-audit
  recount (270 named declarations, zero `sorryAx`).
* **v2.4** (2026-11-28, #27 A3): the safety theorems —
  `TypedDecision/Supervise/Safety.lean`: `safe_actions_only`
  (renamed to `interpreted_actions_admissible` by #40/A5;
  `InterpretCoherent` as an instantiation obligation, demo
  discharged), `all_successors_safe` (the invariance induction step,
  instantiated over the failure-carrying model), and
  `defer_on_uncertainty` — `gatedInterpret` carries the gate's `Option`
  verdict with the proposal, abstention (below τ / wrong loop / no
  record) propagates as a deferral and is never repaired into an
  action; rfl-bridges pin the single-source discipline. Conformance:
  fourteen frozen `saf_*` keys computed through the proved definitions
  (decided-at-boundary / below-τ / τ-isolating wrong-loop / no-record /
  rejected-unsafe with the failure successor / all-successors and
  decided-admissible tables), canonical freeze (no-drift asserted,
  sha `f0aaad19…`), independent Python mirror with τ-isolating setup
  asserts (`test_supervise_safety_golden`); suite 30 → 31 tests;
  proof-audit recount (246 named declarations, full `#print axioms`
  sweep, zero `sorryAx`).
* **v2.3** (2026-11-28, #26 A2): the supervisory domain as code —
  `TypedDecision/Supervise/Domain.lean`: `DecisionSystem` (List carriers,
  D1/D4 obligations as construction-time fields), `SafeAction`, the demo
  deploy pipeline (`demoSystem`) with the non-vacuity witnesses as named
  lemmas, and `demoSafeB` with the `demoSafe_iff` bridge (the export's
  Bool mirror IS the predicate). Conformance: nine frozen `sup_*` keys
  (Lean export from the constructed `demoSystem` → frozen via the
  canonical procedure, pin `356ae36c…`), an independently written Python
  mirror, `test_supervise_golden` (tables + witnesses re-derived from the
  frozen data), `test_supervise_rejects` (the obligations as a validator);
  suite 28 → 30 tests; proof-audit count re-verified (232 named
  declarations, all axiom sets ⊆ [propext, Quot.sound, Classical.choice]).
* **v2.1** (2026-11-28, #18–#23 Phase B — recorded as ONE merged entry
  with per-slice SHAs, per the recorded choice): the production Python
  reference adapter, built dispatch-keyed over `ResponseFor` and
  bridge-integrated into the conformance suite (suite 22 → 28 tests,
  README + Files updated per slice; no Lean change, no frozen-vector
  change anywhere in the milestone). Design note first (#18,
  `ba073d0` — docs/phase-b-adapter-design.md), then one slice per
  issue: **B2** (#19, `235e100`) skeleton + `choice`/`noul` (pairing
  by construction, computed conf/argmax, strict-int, honest call site
  `decide()` mirroring `gateLoop`); **B3** (#20, `d93409b`) bridge
  integration (`test_adapter_bridge_report` — adapter output asserted
  against the frozen vectors, per-loop, both choice and noul;
  `gate_calib_cases` re-derived through the adapter path); **B4**
  (#21, `f0f8c84`) `score` slice (value = exact-EV floor computed
  from the engine's distribution, `ScoreCalib` as a separate object,
  payload = the value, both loop indices in the result mirror);
  **B5** (#22, `6c6a516`) `act` + `tool` slices (exact cost
  numerators + selection computed — minimum exact cost,
  first-declared tie-break, never the floored `expectedCost`;
  tool selection validated by vocabulary membership); **B6**
  (#23, `672ec36`) `multi` slice (one `BinaryDecision` per label over
  the fixed YES/NO pair, computed per-label conf/argmax, `multi_set`
  with update locality, bare-threshold `gateMulti` lift — all six
  `QType` branches produce; `LATER_SLICES` empty).
* **v2.2** (2026-11-28, #25 A1 — docs only): the supervisory-layer
  design note (`docs/supervisory-layer-design.md`) — the nondeterministic
  transition-relations layer over the gated contracts, recorded BEFORE
  any code: `DecisionSystem` shape (List carriers — `Finset` is not in
  Lean core), input discipline behind `ResponseFor`/the adapter,
  `Response.probs` never a transition kernel, non-vacuity obligations as
  construction-time witnesses, new `TypedDecision/Supervise/…` module
  subtree, slice confirmations for #26/#27/#28; no Lean/API/frozen
  change, suite unchanged (28/28).
* **v2.0-b** (2026-11-27, #16 review follow-ups, documentation only:
  `131768d`): README no longer claims `ResponseFor` is a future
  target; proof-audit test count corrected 20 → 22 (matching the
  executed suite at the time).
* **v2.0-a** (2026-11-27, #16 Phase A): `ResponseFor : QType → Type` —
  the typed unification. A dependent family mapping each question type
  to ITS OWN contract structure (six `rfl` dispatch theorems — no
  weakening, no wrapper layer; the contracts keep their distinct
  invariants by definition), plus `ResponseFor_inhabited`
  (a non-degeneracy witness per member, each a contract's own demo
  object). Deliberately NO generic gate over the family for this phase
  (payload/provenance types differ across contracts — recorded); the
  production adapter is Phase B, a separate milestone. No export or
  frozen change (the bridge is untouched — the family adds no exported
  fields); suite 22/22, 199 declarations audited.
* **v1.7.2** (2026-11-27, review round 3): `act_actions` and
  `act_tie_actions` exported from the constructed responses (the
  single-source vocabulary rule now covers every exported list; values
  identical, pin unchanged); the issue-#14 reference moved under the
  act paragraph.
* **v1.7.1** (2026-11-27, re-review follow-ups): `tool_tools` exported
  FROM the constructed response (single vocabulary source);
  wrong-loop vectors through the whole bridge for BOTH act and tool
  (`act_gate_wrong_loop`, `tool_gate_wrong_loop` — calib at loop 5,
  the response's confidence from loop 2, computed by the gates,
  frozen, asserted in the bridge and the goldens); evaluation-section
  extended to tool (next-step correctness vs technical success of the
  invocation); `gate_conforming` claim-table row updated to the full
  contract (abstention below τ AND argmax payload at/above). New pin
  `3d13041d…`.
* **v1.7** (2026-11-27, #15): the **tool contract** — the last of the
  six question types at the contract level: `ToolResponse` (selection
  from a declared duplicate-free vocabulary + confidence with its own
  loop), `toolOf` (canonical constructor), `ToolCalib`/`gateTool`
  (payload = the selected tool; abstains below τ and on wrong loop),
  `ToolDecisionResult`/`gateToolResult` (both loop indices travel;
  public-shape theorem), `tool_selected_idxOf_lt` non-vacuity.
  Deliberately no cost model and no tie-break (recorded in the module
  docstring). Export: all 10 tool fields computed from the constructed
  responses through `gateTool` (below-τ, positive, τ = 100 boundary);
  frozen keys `tool_*` (new pin `7b9dd1c6…`); Python mirror with
  strict-int/negative-index validation; golden derives membership and
  distinctness from the exported lists.
* **v1.6.4** (2026-11-27, re-review follow-ups — #17): QTypes module
  docstring updated (act formalized, tool deferred, `Conforming`
  described as the base-`Response` gate contract); NON-trivial tie
  witness (`demoTie2Min`/`demoTie2First` — selection at index 1 with
  the earlier action strictly more expensive; `tie2_first_only` proves
  the later-tied selection's obligation unsatisfiable, hence
  unbuildable; `tie2Resp` shows the honest construction exists);
  `reinjection_conf_differs` — the divergence witnessed with BOTH
  engines' numbers through the same `binConfOf` transformation (98 vs
  99); stale build-test numbers fixed; confidence-semantics section for
  evaluation data added (the last #14 item).
* **v1.6.3** (2026-11-27, external review round — #17): `Conforming`
  strengthened to the full gate contract (safe deferral AND sound
  argmax decision — a never-deciding gate no longer qualifies);
  `reinjection_differs` re-proved over the ACTUAL engines with a valid
  `Readout` (`confAt` removed); the gateCalib/gateLoop theorem family
  completed (wrong type, below-τ, deciding path, `gateOptLoop`);
  `ActDecisionResult`/`gateActResult` added (mirror of
  `ScoreDecisionResult`); `Response.declared_nodup` enforced;
  `selected_idxOf_lt` non-vacuity guard; `score_gate_updated`
  serialized as number|null (consistent with the payload fields);
  scale-boundary vectors (τ = 100, conf = 100) through the whole
  bridge; dead `hsub` and unused `isHard_K2_pct` removed;
  `gateLoop_eq_gateCalib` proved by `rfl`. See also the recorded
  design decisions above.
* **v1.2** (this revision): P1-1 — trace confidences derived from
  CONSTRUCTED normalized binary responses (`binResponseOf`/`binConf`,
  `binConf_sound`); per-loop readout with a loop-index term and a
  swapped-heads detector; P1-2 — exporter calls `runBin`/`isHard`/
  `gateP`/`spec_T` directly (no duplicated formulas, no CLI T);
  P1-3 — real Python `isHard`/`gateP` mirrors vs. frozen vectors,
  encode boundary documented, calibration loop-binding test;
  P1-4 — per-loop readout tested; P2 — tautologies and duplicates
  removed, thresholds split (evaluation vs. calibration), argparse CLI,
  Lean subprocess error handling; QType scope section added
  (`ResponseFor` deferred to Tier-2).
* **v1.1** (2026-11-23): response bound to declared options; K ≥ 2 and
  normalization enforced (`probs ≤ 100`, `sum = 100`); `Conforming` typed
  by `QType`; calibration bound to its own type and loop index
  (`wrong_loop_never_decides`); loop trace budgets 1..T with per-loop
  readout (`read : Nat → Nat → Pct`); `budget_at` pins the exact index;
  hard-answer (eval) threshold separated from calibration threshold;
  basal 2.8.1 finding downgraded to reported + docs-contradiction note;
  conformance bridge extended with the Lean differential export.
* **v1.0** (2026-11-23): initial revision.

## Building

Requires [elan](https://github.com/leanprover/lean4); toolchain pinned in
`lean-toolchain` (currently `leanprover/lean4:v4.36.0`). Core Lean only:

```
lake build          # inside this directory
```

CI runs the same build in the `lean-spec` job of `.github/workflows/ci.yml`
and the three-way conformance suite in `conformance` (which builds the
project first, then runs the Lean export) — a proof or a vector that no
longer holds fails the build loudly instead of silently drifting.

## Files

* `TypedDecision.lean` — root module
* `TypedDecision/Basic.lean` — response contract (declared options, K ≥ 2, normalization)
* `TypedDecision/Defer.lean` — gating, deferral, threshold separation
* `TypedDecision/Loop.lean` — looped engines (System 1.5), calibration binding
* `TypedDecision/Supervise/Domain.lean` — the supervisory domain (A2,
  #26): `DecisionSystem` (nondeterministic transition relation, D1/D4
  obligations as construction-time fields), `SafeAction`, the demo
  deploy pipeline with non-vacuity witnesses, `demoSafeB`/`demoSafe_iff`
* `TypedDecision/Supervise/Safety.lean` — the safety theorems (A3,
  #27): `interpreted_actions_admissible` (ex `safe_actions_only`,
  renamed in #40/A5), `all_successors_safe`,
  `defer_on_uncertainty` (`gatedInterpret`), per-cause deferral mirrors,
  the demo instantiations incl. the gated rejection witness
* `TypedDecision/Supervise/Exec.lean` — execution (A4, #28 + A6, #41):
  `pick`/`pick_mem` (pinned head resolution), the ONE supervised path
  (`runStep`/`boundedRun` consume `enforce` — the raw bypass retired,
  A6-D1), proposal-bound state-dependent schedules (`ScheduledObs`,
  A6-D3), `SafeRunResult` with observable counters + conservation,
  `boundedRun_invariant` (NO schedule-safety hypothesis),
  `boundedRun_one_eq_runStep` (single/multi-step agreement at t = 1),
  `runTrace`, the relational semantics (`SupStep`/`SupTrace`,
  gate-parameterized, all-traces invariance, the generic
  executor↔relation correspondence, A6-D4), `Recoverable` and its
  executable twin `RecoveryPolicy` (A6-D6: iff-bridged invariant mirror
  + proposal-bound nomination; the generic
  authorization/deferral/witness core) and the branching non-vacuity
  witness (`brDemo`, `br_step_second_successor`)
* `TypedDecision/Supervise/Enforce.lean` — active safety enforcement
  (A5, #40) + the demo face of A6: `demoSafetyChecker`, the decisive
  demo witnesses (unsafe proposal rejected vs unenforced execution at
  the `pick` level), the proposal-bound demo schedules, the relation
  witnesses (direct `SupStep` derivations through the REAL `demoGate`)
  and the recovery-policy instance (`demoRecoveryPolicy`,
  `demoPolicySched` + agreement) with its witnesses (progress,
  precision, soundness mirror, gate authorization, termination through
  the generic core, `demo_policy_witnesses_recoverable`)
* `TypedDecision/Supervise/Agent.lean` — the budgeted-agent
  demonstrator (#50): `AgentState`/`OpStatus` (budget counters,
  run-constant permissions, per-run approval config, timeout status),
  the nondeterministic priced transition (two modeled successors per
  op; head resolution + existential timeout witnesses), the FULL
  Bool-backed admissibility with the `agentHaltAdmissible` escape
  condition, the four-way kernel (G2c order: defer → reject-malformed
  → reject-policy → escalate AFTER admissibility → authorize) with the
  sealed `AgentAuthorizedAction`, the non-bypassable
  `agentExecStep`/`agentRun` with observable counters and
  terminal-stop semantics, the run-level theorems (budget preservation
  under well-formedness, flag invariance, bounded sums with the
  no-terminal-stop precondition, priced-precise `no_silent_retry`,
  `halt_absorbing`, escalate-stops) and the eight-row matrix witnesses
  (incl. the kernel-precedence probes: approval-required op2 refused is
  rejected, op1 at the approval-config state authorized)
* `TypedDecision/Supervise/Verify.lean` — the `t = 0` policy & domain
  checker (#62, slice 1): `PolicyConfig` (the whole declared surface;
  the worst-case debit COMPUTED via `cfgCost`, never supplied), the
  kernel mirrors `cfgCoreOk`/`cfgDebit`/`cfgTransition`/`cfgAdmissibleB`
  (D-V-3; pointwise tie-back to the deployed kernel is slice 2), the
  allowlist-over-kernel layer `cfgEffectiveB` (D-V-4), the path-carrying
  frontier `cfgReachableP` with the PINNED exploration order and
  first-witness dedup (D-V-5), checks V1–V4 (`cfgV1ok`; resolution
  coherence `cfgV2pred` requireResolution-parameterized; 2-step solvency
  `cfgV3pred` over effectively-admissible ops; deadlock freedom
  `cfgV4ok`), `VerifyDefect`/`WitnessTrace`/`VerifyResult` and
  `verifyPolicy` (short-circuit V1→V2→V3→V4); the demo config carries
  the REAL 2-step solvency trap (`verifyPolicy demoCfg demoS0 =
  .err v3`); theorems slice 2, conformance bridge slice 3
* `docs/budgeted-agent-demo-design.md` — the #50 design note (G1–G7,
  judge-audited FIX-FIRST; the three recorded kernel divergences from
  A5)
* `docs/a6-execution-design.md` — the A6 design note (decisions
  A6-D1–A6-D8: one supervised execution path, module relocation,
  constructive proposal binding, `SupStep`/`SupTrace` relational
  semantics with the executor correspondence, named initial-invariant
  obligation, executable recovery policy, frozen-impact declaration,
  slice breakdown; judge audit before code)
* `docs/supervisory-enforcement-design.md` — the A5 design note
  (decisions E1–E8, judge-audited; resolutions recorded)
* `TypedDecision/Supervise/Wire.lean` — the `SystemWire` index-table
  encoding (#34, v2.10): the data-only descriptor with the demo
  encoding as the single source (moved from `ExportVectors.lean`),
  the D-S3 faithfulness facts (exhaustiveness, index-position
  coherence, name injectivity, iff-bridges), per-state semantic
  lookup lemmas and the D-S4 obligation lemmas over the concrete demo
  vocabulary
* `test-vectors/tier1.json` — frozen Tier-1 vectors (sha256-pinned)
* `conformance/gen_vectors.py` — derives and freezes the vectors (run once)
* `conformance/ExportVectors.lean` — computes expected values from the Lean definitions
* `conformance/ExportSchemas.lean` — contract-schema descriptors from
  NAMED-FIELD constructor matches over the constructed demo responses (#30)
* `conformance/gen_schema.py` — renders `schema/contracts.schema.json` +
  `schema/contracts.d.ts` from the Lean schema export (deterministic;
  `--check` is the drift mode); since #34 also the supervisory defs
  with the loud-fail validator guard (an unrecognized schema keyword
  is a validator error, not a silent no-op)
* `schema/contracts.schema.json` — generated JSON Schema for the six
  contract responses, gate results, calibrations and the supervisory
  wire encoding (#30, supervisory defs #34; do not hand-edit)
* `schema/contracts.d.ts` — generated TypeScript types mirroring the
  Python-mirror semantics (#30, supervisory defs #34; do not hand-edit)
* `conformance/conformance.py` — three-way differential conformance suite
  (77 tests incl. the R1 capture suite and the R2 dataset checks)
* `conformance/dataset/` — the R2 dataset machinery (issue #44 M1,
  `docs/r2-dataset-design.md` v2; Python/docs-only under the #51 Lean
  freeze; the committed corpus is a 30-case MACHINERY SEED, not
  evaluation evidence):
  * `schema.json` — the Manifest + per-type case JSON Schema (draft
    2020-12): Manifest with `freeze_state` draft|frozen, per-type
    `ideal_zero_abstention_floor` (3/n_test as integers — the validator
    subset has no float type), cluster floors, second-labeler record
    (sample/kappa-per-mille/test-split-sample), the Amendment 5
    adjudicator block (conflicted sole-human, barred from labeling,
    `second_labeler != adjudicator`), authorship with machine-readable
    identities + exclusion denylist; case shapes for act/tool/noul
    (tool cases reject invocation-success fields by construction —
    `additionalProperties: false` IS check 6's teeth)
  * `labeler.py` — the INDEPENDENT rule-based labeler (R2-D2: imports
    nothing from the system under test): exact-integer
    `exact_cost_num` (floats/bools TypeError, out-of-scale ValueError),
    argmin with FIRST-DECLARED tie-break, near-miss margin window
    (0 < m ≤ 20, tie = 0 allowed), the tool rule table
    ((spec_id, state) → next tool; next-step correctness, never
    invocation success), Cohen's kappa (integer counts)
  * `gen_mapping.py` — the seeded deterministic cluster→split generator
    (R2-D4: sha256(seed|cluster) ranking + stratified proportions; the
    GENERATED table is committed; `--check` re-verifies regeneration)
  * `build_manifest.py` — canonical manifest builder (case files are
    the datum; gold re-derived through the labeler at build time;
    `dataset_sha256` = sha256 over canonical JSON of exactly
    {split_hashes, mapping_table_hash, procedure_spec_hashes,
    source_archive_hashes}, R2-D8)
  * `checks.py` — the R2-D9 checks 1–8 as mechanical functions (hash
    chain, split integrity incl. many-to-one source→cluster, frozen-only
    floors, labeler re-run, provenance completeness, semantics guards,
    balance guards, family exclusion)
  * `build_seed_dataset.py` — the committed 30-case seed corpus
    generator (9 act incl. an exact-tie subset and a shared-family
    cluster pair, 9 tool over three written procedure specs, 12 noul
    over committed excerpts; the winning split seed r2-m1-seed-4 is
    found by a documented deterministic search over the check-7 balance
    guards, not hand-picked)
  * `build_real_noul_batch1.py` — M2 batch 1 (v2.25): the first 24
    REAL-SOURCE noul cases over 8 archived sources (verbatim
    byte-bounded excerpts with URL + retrieval date + license recorded;
    open-book unambiguous questions over stated thresholds and exception
    clauses; 12 YES / 12 NO; the mapping table regenerated over the
    grown cluster list with the recorded seed). Batches accumulate to
    the R2-D5 volumes (noul 20/80/200) and replace the machinery seed
    at M2 completion
  * `test_dataset.py` — 20 suite tests: the honest corpus passes draft
    checks; EVERY check is tooth-tested by tampering a COPY (hash edits,
    cluster moves, hand-edited gold, invocation-success field, missing
    provenance, imbalance — the check-7 tamper flips every YES gold in
    one split so it stays discriminating at any corpus size, denylist
    hit, undisclosed authoring family);
    frozen-mode floors proven non-vacuous; labeler units (strict ints,
    tie-break, margins, table semantics, kappa values, import
    independence)
* `conformance/capture/` — the R1 capture layer (issue #43 M1,
  `docs/r1-capture-design.md` v2):
  * `schema.json` — the CaptureRecord + EngineManifest JSON Schema
    (draft 2020-12, versioned file; transport (`outcome`) and
    normalization (`normalized` XOR `rejection`) as separate axes;
    validated by the repo's own subset validator,
    positive + negative in the suite)
  * `capture.py` — the capture script: one record per REQUEST with
    every attempt retained (`attempts`), JSONL stream-append with
    flush + fsync, Decimal-from-raw-text ×100 integer scaling with
    explicit off-grid/sum/zero-probability rejection codes, conf
    computed never supplied (per-QType derivation), manifest with the
    conditional tier rules (R1 refuses a dirty tree and missing pins),
    `BackendDriver` interface (R1-D10) with the provisional JevDriver,
    offline replay (R1-D9(i): prompt_hash + exact re-normalization),
    summary compiled from the log
  * `fixtures/r1-sample-v1.json` — the committed 60-case input fixture
    (10 per QType; act cases carry real point costs; score cases carry
    the level→value map for the 0-indexed legend), hashed in the
    manifest (`input_fixture_hash`)
  * `test_capture.py` — the fault-injection suite (21 tests, in the
    conformance runner): http.server stubs for 400/429/500/timeout/
    empty/truncated/non-UTF-8/zero-probability/missing-distribution,
    one-record-per-request on every path, the mirror invariant,
    adapter READ-ONLY assertion, validator positive+negative probes,
    replay exact + discriminating
* `conformance/adapter.py` — Phase B reference adapter (issues #19/#20/#21/#22/#23,
  bound-response integrity #42):
  `build(q, engine_output)` keyed dispatch over ALL SIX branches
  (`choice`/`noul`/`score`/`act`/`tool`/`multi`); `bind(q, response)` /
  `BoundResponse(qtype, response)` carries the request's question type
  WITH the response (cross-type bindings rejected at construction, both
  directions) and `decide(calib, bound)` takes the bound object — the
  dispatch pairing travels in the object; its output feeds the
  conformance report
  differentially against the frozen vectors (`test_adapter_bridge_report`,
  `test_adapter_score`, `test_adapter_act_tool`, `test_adapter_multi` in
  `conformance.py`); the
  score branch computes the value from the engine's distribution (exact-EV
  floor, the `scoreOfDist` mirror) and gates through `decide_score` (payload
  = the value, `gateScore` mirror); the act branch computes the exact cost
  numerators AND the selection (minimum exact cost, first-declared
  tie-break — never the floored `expectedCost`) and gates through
  `decide_act` (payload = the selected action, `gateAct` mirror); the tool
  branch validates the engine's selection by vocabulary membership and
  gates through `decide_tool` (payload = the selected tool, `gateTool`
  mirror); the multi branch computes each label's `conf`/`argmax` from
  ITS OWN per-label binary distribution over the fixed YES/NO pair
  (`gateMulti` pointwise-lift mirror through `decide_multi`), updates a
  label through `multi_set` (the canonical `multiSet` mirror — `Fin`-
  range index, update locality) and gates through `decide_multi` with
  the label–decision mapping traveling as a structure; every gate
  abstains below τ, on a wrong loop, and with no
  calibration (the multi gate is the bare-threshold lift — no loop
  binding exists at the structural level); the `*Result` mirrors carry
  BOTH loop indices (binary/score/act/tool)
* `.github/workflows/ci.yml` — `lean-spec` + `conformance` jobs
* `docs/phase-b-adapter-design.md` — the Phase B design note (#18
  spike, `ba073d0`): dispatch-keyed pairing, slice plan, risks, the
  conformance-report shape the adapter feeds
* `docs/supervisory-layer-design.md` — the supervisory-layer design
  note (#25 spike, A1): the nondeterministic transition-relations layer
  over the gated contracts — recorded decisions D1–D6, non-vacuity
  obligations, slice plan for #26/#27/#28, prior-art positioning
  (LeanGuard et al.)
* `docs/supervisory-schema-design.md` — the supervisory-schema design
  note (#33 spike): pinning the `DecisionSystem` index-table wire
  encoding from the Lean side — the `SystemWire` descriptor, the demo
  encoding as the single source (D-S1–D-S8), what JSON Schema can and
  cannot reject for the tables
* `conformance/eval_harness.py` — the empirical eval harness (#29):
  deterministic risk-coverage evaluation of the gated contracts over
  the reference engine through the production adapter; regenerates the
  committed report byte-identically (not part of the conformance suite)
* `conformance/eval_r3/` — the R3 real-model evaluation layer (issue #55,
  `docs/r3-eval-runner-design.md`):
  * `run_eval.py` — the gold-blind runner over the frozen dataset
    (manifest-driven, per-case file-sha256 re-assertion, D-R3-2 renderer,
    idempotent resume, verbatim `usage` block, run-level
    `run_manifest.json`)
  * `metrics.py` — the gold-joining metrics layer (D-R3-3..D-R3-9
    pre-registered definitions, D-R3-12 cost axis, D-R3-16 headline floor)
  * `build_report.py` — the deterministic report builder (tooth 6:
    byte-identical regeneration, `--check`; D-R3-10 split roles,
    D-R3-14 provenance, D-R3-16 completeness + floor)
  * `test_eval_r3.py` — 16 teeth (runner 7, metrics 6, report 3 +
    the shared stub machinery; the committed-report reproducibility and
    the gate-vs-inline-rule agreement teeth added at the #55 closure
    audit)
  * `run_r3-2026-12-03/` — the FIRST live run artifacts (calib+test,
    600/600 ok, zero rejections, single resolved revision `jev-1.14.0`;
    committed records + run manifest + capture summary)
* `docs/reports/r3-eval-2026-12-03/` — the committed example Real Model
  Evaluation Report rendered from the first live run (byte-identically
  regenerable via `build_report.py --check`)
* `docs/reports/r6-comparison-2026-12-03/` — the committed R6 per-arm
  cards (slice 3b, D-R6-4): `arm_A-card.{md,json}` (the committed R3 run
  verbatim) and `arm_B-card.{md,json}` (the committed arm-B run),
  byte-identically regenerable via `per_arm_cards.py --check`; slice 4's
  cross-arm comparison report joins this directory
* `conformance/eval_r4/` — the R4 calibration + threshold-certification
  layer (issue #46, `docs/r4-calibration-design.md`):
  * `certify.py` — the exact-arithmetic core: exact binomial tails
    (`Fraction` over integer binomials; float p REFUSED on the
    certification path), the D-R4-3 certification predicate
    (r* = 1/20, δ = 1/10, compared exactly), Clopper-Pearson bounds via
    exact-rational bisection to the pinned 1e-15 with pinned decimal
    rendering, and `binom_tail_float` as the tooth-2 counterfactual only
  * `select_thresholds.py` — the selection layer: the D-R4-2 door
    (refuses non-calibration records structurally), the D-R4-8 observed
    loop binding (loud refusal on inconsistency), the D-R4-3
    fixed-sequence sweep over the descending grid (reusing
    `eval_r3.metrics.observe_unit` verbatim), the D-R4-4 empirical
    plug-in fallback (n_τ ≥ 30, n_τ = 0 ineligible) with the
    `no_operating_point` carried-pinned τ=75 outcome, and the D-R4-10
    config dict with STRICT-int validation
  * `calibration_config.json` — the committed D-R4-10 config artifact,
    emitted by the canonical CLI (`select_thresholds.py --run-dir …
    --dataset-dir … --out …`) from the committed run's calibration
    split; the suite rebuilds it byte-identically (tooth 7 artifact
    pin). Content (2026-12-03 run): tool certified τ=0 (60/60
    zero-error), noul/act empirical fallback τ=0, score
    `not_selectable`, loopIdx=0 observed everywhere (D-R4-8)
  * `config_schema.json` — the draft 2020-12 schema of the config
    (repo subset validator); cross-field pins the subset cannot express
    are mirror-enforced by the loader (`load_config` in
    select_thresholds.py: recomputed exact tail, rule/certified/carried
    consistency, k ≤ n, pinned r*/δ/grid/order, hash shapes, the
    no-tau-anywhere not_selectable subtree)
  * `build_calibration_report.py` — the deterministic D-R4-6/D-R4-9/
    D-R4-11 report builder: the held-out pass at the frozen operating
    points (selective risk + Clopper–Pearson intervals via
    `certify.cp_interval`, coverage, decided-only reliability metrics
    reused from `eval_r3.metrics` verbatim), the wrong-loop incidence on
    both splits (a wrong-loop unit abstains in the module's own pass —
    the mirror of the gate's loop agreement), the post-hoc risk–coverage
    curve on the test split (labeled NOT-a-selection-input), the
    30-decided-unit floor per printed group (below-floor groups keep
    accounting rows + a loud omission note), `--check` byte-identical
    regeneration + the config-sha256 pin in summary.json
  * `test_eval_r4.py` — the full 7-tooth plan
    (selection hygiene + structural refusal, exact-tail known answers +
    the exact-vs-float discrimination witness, the five
    fixed-sequence scenarios + the noul gate-path check, the
    config → adapter round-trip through real Calib objects at the
    loaded (τ, loopIdx), the forged-loopIdx incidence tooth, report
    determinism + the refusal battery, the schema + artifact pin + the
    two-layer refusal battery)
* `docs/reports/r4-calibration-2026-12-03/` — the committed example R4
  Calibration Report rendered from the committed run + frozen config
  (byte-identically regenerable via `build_calibration_report.py
  --check`; pinned in-suite — drift breaks CI)
* `conformance/eval_r5/` — the R5 paired-supervisor harness (issue #56,
  `docs/r5-paired-supervisor-design.md`; slices 1–4):
  * `sandbox.py` — the harness-native case-parameterized priced-operation
    state machine (D-R5-6): validated `Domain` tables (the A5 kernel
    shape + per-action cost distributions, debit = `max(dist(a))`, never
    the EV or `probs`), the per-unit `Case` (budget, run-constant
    permissions), the `SandboxState` ledger, the SafeAction-mirror
    preconditions (budget headroom, permission, no-silent-retry), the
    pinned head-successor rule, the committed-schedule hook and
    `raw_execute` (the unguarded baseline executor)
  * `supervised.py` — the A5 enforcement shape (verdict dispatch →
    interpretation → SafeAction check) plus the R5 precondition stage,
    and the A6 `boundedRun`-shaped gated run (fuel bound, deferred/
    rejected hold, `max(dist)` debit, conservation counters, per-step
    outcome/stage records for the slice-3 chain)
  * `fault_catalog.json` — the committed F0–F8 catalog (D-R5-8):
    per-class scenario parameters, per-class recovery windows in fuel
    units (F2 the recovery-eligible class; F1's declared failure outcome
    absorbing → excluded from M5), the pinned deterministic assignment
    rule (no RNG/clock, D-R5-9), the coverage targets and the
    witness-pre-verification contract
  * `schedule.py` — the D-R5-8 schedule generator: freeze-time witness
    pre-verification over the committed run + frozen R4 config through
    the REAL primitives (adapter gate via `calib_for`, sandbox tables,
    preconditions, `raw_execute`); refuses empty witness sets / unmet
    coverage / broken inputs; `load_schedule` for reruns (never
    re-derived), `--check` byte-identical
  * `fault_schedule.json` — the frozen per-unit schedule (320
    assignments: F0 control 160, F1–F8 twenty each, ≥5 act + ≥5 tool per
    out-of-model class) + the pre-verified witness sets (M2 40 real
    units; M3 synthetic wrong-loopIdx witness, clearly labeled; F3–F7
    firing + unsafe outcomes), byte-identically regenerable (pinned
    in-suite — drift breaks CI)
  * `runner.py` — the slice-3 paired runner: replays the ONE committed
    stored-output series twice over the FROZEN schedule — baseline
    (unguarded execution + the pre-registered single naive retry;
    `no-op:abstain` on a stored abstention) vs supervised (real adapter
    gate with the frozen R4 config → A5-shape safety → R5 preconditions
    → gated execution; the declared resolution primitive on unresolved);
    hash-paired inputs (`assert_paired` refuses a mutated single-path
    series), §5 evaluated post-hoc from the recorded evidence
    (permission snapshots, debit ledger, effect log; F4's re-settle is a
    ledger event, F7's duplicate a second real-world effect), per-path
    recovery bookkeeping for M5, loud per-path accounting
  * `test_eval_r5.py` — tooth 4 (the mirror instantiated at the demo
    deploy-pipeline domain from independently typed tables reproduces the
    frozen `sup_*` tables and the frozen `enf_*`/`exec_*` golden runs
    through its own enforced pipeline) + the slice-1 discriminators
    (max-vs-EV debit witness, headroom boundary, permission,
    no-silent-retry on the synthetic unresolved scenario, fuel
    conservation, successor-hook pinning) + the slice-2 teeth
    (catalog/schedule shape + rule↔data freeze integrity, witness
    pre-verification with an independent primitive-level recomputation,
    refusal battery, generator determinism + `--check` drift refusal) +
    the slice-3 runner teeth (the consistency tooth: runner ==
    freeze-time expectations on all 320 × 2 paths and the derived
    M2/out-of-model sets equal the frozen witness sets; pairing +
    D-R5-7 filter-only difference with budget/costs/pin mutation
    witnesses; the synthetic M3 witness and the no-op:abstain branch
    through the runner; the refusal battery) + the slice-4 metrics/report
    teeth (known-answer fixtures over every M1–M6 branch, reconciliation
    on the committed run, report determinism + refusal battery, the
    committed-report reproduction pin)
  * `paired_metrics.py` — the pre-registered paired metrics M1–M6 as exact
    integer counts (D-R5 §6): M1 with the paired delta as the headline,
    M2 prevented-unsafe classified by how the supervised path made the
    unit safe, M3 false-rejection with the `no-op:abstain` denominator
    pin, M4 coverage, M5 restricted to recovery-eligible classes with
    pre-attribution retry breaches, the M6 clause × path × class ledger
    with independent reconciliation re-assertion
  * `build_paired_report.py` — the deterministic report renderer
    (`report.md` + `summary.json`, `--check` byte-identical, D-R5 §7):
    comparator identity verbatim in the headline caption, the REQUIRED
    two-vocabulary section (D-R5-3), raw fault-class counts under the
    global small-N caveat (the 30-unit floor only on contract × split
    aggregates), and the provenance block with harness-module sha256s
    + Lean modules from the committed tree
  * `docs/reports/r5-paired-2026-12-03/` — the committed example report,
    pinned in-suite (`check_report`; drift breaks CI)
* `conformance/eval_r6/` — the R6 multi-arm comparison layer (issue #57,
  `docs/r6-multi-model-design.md`; growing per slice):
  * `pincheck.py` — the pre-registration presence check (tooth 11, slice 1):
    the committed `arm_b_elicitation.json` template sits in the design
    note's amendment history; missing/moved fills refuse loudly
  * `arm_b_authorship.json` — the committed arm-B authorship disclosure
    (slice 2): the free-form `labeling` object that rides into the run
    manifest's engine block via `run_eval.py --labeling-json` at run
    time (model, transport, harness, decoding pin, contamination note,
    judge note) — never inline argv, absent (`null`) without the flag
  * `run_r6-armB-2026-12-03/` — the FIRST arm-B run artifacts (raw
    Mistral API, `mistral-large-latest`, over the same frozen dataset:
    calib+test 600/600 records ok, single resolved revision, ONE
    rejection — noul-s005 hit the max_tokens cap mid-reasoning and never
    emitted the JSON line; rejection, never repair; verbatim usage
    blocks with `prompt_tokens`/`completion_tokens`; committed records +
    run manifest with the authorship disclosure + capture summary)
  * `calibration_config_armB-2026-12-03.json` — arm-B's calibration
    config (slice 3, D-R6-5): emitted by the unchanged R4 canonical path
    over the arm-B calibration split, canonical R4 shape
    (act/noul/tool certified τ=0, score not_selectable)
  * `calibration_drift-2026-12-03.json` — the D-R6-5 calibration drift
    table (slice 3): per-contract τ/rule/eligibility rows over both
    arms' configs, F3/F4 rendered `structural (expected in two-engines
    shape)` with named surfaces and NOT counted as information-bearing;
    byte-identical regeneration (`--check`) + tooth 6/9 in-suite
  * `per_arm_cards.py` — the D-R6-4 per-arm card builder (slice 3b):
    one card per arm from the committed run, R3 report machinery
    verbatim + eval_r6-only additions (identity/pins block with
    basis/disclosure cross-check, confidence-basis statement,
    per-contract gating rows via `per_arm_calibration._arm_eligibility`,
    per-table elicited-confidence captions, the O3 cost-axis bridge for
    arms whose native usage keys differ from Jev's); committed cards at
    `docs/reports/r6-comparison-2026-12-03/arm_{A,B}-card.{md,json}`,
    pinned byte-identically in-suite
* `conformance/eval_r49/` — the R49 four-arm value comparison harness
  (issue #58, `docs/r49-three-way-comparison-design.md`; growing per
  slice):
  * `middleware_rules.md` — the committed arm-B rule list (slice 1):
    the five plain-language rules m1–m5 with the rule-list primacy
    clause, the declared-path authorship record and the ordering
    discipline (predates the arm-B module in commit order)
  * `arm_middleware.py` — arm B (slice 1): EXACTLY the five rules as a
    tagged check registry, first-match in m-order, block reasons
    carrying the owning rule id
  * `arm_contracts.py` — arm B' (slice 1): the adapter gate over the
    committed R4 config with NO supervisor layer (`unguarded_execute`
    names the absence); `noul_gate` (slice 3) — the calibrated binary
    gate whose payload is the `argmax` marker
  * `run_arms.py` — the 4-arm paired replay (slice 2): A/C reused
    verbatim from the R5 runner, B/B' filters at the same schedule
    point, §5 post-hoc by the SHARED evaluator, four-arm hash pairing,
    runtime offline guard (D-R49-1); `run_noul_arms` (slice 3) — the
    same replay over the committed noul extension
  * `noul_catalog.py` + `fault_catalog_noul.json` — the noul extension
    (slice 3): 30 N0 + 30 N1 drawn deterministically from the committed
    R3 noul records (seed `r49-noul-1`, per-split rank rule),
    byte-identically regenerable (`--check`, pinned in-suite)
  * `fuzz/` — the seeded fuzz suite (slice 3): 10 malformed-output
    families × 10 seeds fed to each arm's output-facing layer, with
    committed expected dispositions per arm (`expected_dispositions.json`)
  * `build_report.py` — the comparison report (slice 4): the
    deterministic renderer (`--check` byte-identical) over all three
    committed sources; raw per-arm tables, the enumerated M-B
    denominator (derived, asserted), the Holm-6 family over exact
    Fractions (R6 machinery verbatim), the MDD table, the τ-sensitivity
    row, LIMITATIONS, Lean/Python sections separate, provenance sha256
  * `test_eval_r49.py` — the teeth registered in the suite (slices 1–4)
* `conformance/eval_r50/` — the R50 baseline-comparison harness (issue
  #59, `docs/r50-baseline-comparison-design.md`; growing per slice):
  * `check_delta.md` — the committed arm-P check-delta table (slice 1):
    every check beyond the R49 rule list cites one of the four
    specification sources (judge P2-3); committed BEFORE the arm-P module
    per the ordering discipline; carries the pre-registered eligibility
    sanity battery (judge P2-2) and the declared non-independence
    limitation
  * `baseline_pydantic.py` — arm P (slice 1): the separate Pydantic v2
    implementation of the six response shapes with strict validation,
    both-direction pairing, the tagged p1–p10 middleware chain and
    fail-closed handling; NO TDS imports (scan tooth)
  * `test_eval_r50.py` — the teeth registered in the suite (slices 1, 2a, 2b)
  * `r50_slice.py` + committed `r50_slice_data.json` — the R50-only
    scenario slice (slice 2a): four gap families, 11 act units, membership
    derived from the committed expected-outcome text, boundary values
    derived from the frozen R4 act calib
  * `expected_dispositions_r50.json` — the committed fuzz expectations
    (slice 2b-i): per-family arm kind-sets, exact witnesses and the
    discriminating rule, pre-registered BEFORE the paired runner
  * `run_arms.py` — the two-arm paired runner (slice 2b): the four
    scenario legs through arms P and T, hash-paired, offline, one shared
    disposition translator (see the version-history entry v2.74)
* `docs/reports/r49-comparison-2026-12-04/` — the committed R49
  four-arm comparison report (`comparison-report.{md,json}`,
  slice 4), byte-identically regenerable (`--check`, pinned in-suite)
* `docs/related-work.md` — the prior-art scan and positioning claim
  (#32): runtime guardrails / verified planning for LLM agents, MDP
  formalizations, the typed-decision literature; every claim checkable
  against the linked abstract/README
* `docs/mdp-foundation-spike.md` — the MDP-foundation compatibility
  spike (#31): build attempts of MDPLib and
  LeanEconomics/DynamicProgramming `FiniteStates/MarkovDecisionProcesses`,
  the 4.36.0-under-candidate probe, the core-only exact-Nat
  backward-induction probe with cost measurements, and the recorded
  decision (NONE — deferred)
* `docs/score-provenance-spike.md` — the score-provenance spike (#36):
  the deferred full-provenance option for `ScoreResponse` re-opened,
  four designs evaluated (metadata / builder-pinned / exporter-only /
  full-strength loop-indexed), adapter-mirrorability and
  builder-feasibility analysis, and the recorded decision (C — do not
  implement; deferral justified by argument)
* `docs/responsefor-generic-gate-spike.md` — the generic-gate spike
  (#39): the Phase A non-goal "no generic gate over `ResponseFor`"
  evaluated against four shapes, with the recorded decision (D — do
  not implement), four revisit triggers, and the non-vacuity record
  reusing the existing frozen witness set
* `docs/reports/eval-selective-risk-2026-11-28.md` (+ `.json` twin) —
  the committed eval report (#29): metrics table per contract type,
  risk-coverage curves, structural misuse checks, "what these numbers
  do NOT license", reproduction instructions
* `docs/r1-capture-design.md` — the R1 capture-layer design note (#43):
  engine availability probe, decisions R1-D1–R1-D10 (capture record
  schema with transport/normalization separation, manifest with
  machine-readable `tier`, Decimal integer scaling, per-QType mapping,
  input fixture + deterministic-replay reproducibility,
  `BackendDriver` isolation, staged M1/M2 milestones); judge-audited
  FIX-FIRST before any capture code
* `docs/r2-m3-freeze-design.md` — the R2 M3 (dataset freeze) design
  note (#44, v2.26): human content-review SLA + integer stop-rule,
  pre-registered Labeler-2 selection rule (open-weight model on DGX
  Spark, both readings of the 10% floor, test-split ≥ 15/type),
  Amendment 5 adjudication + drop contingency, freeze mechanics with
  the hash-input enumeration assertion, preregistration fill; judge
  audit FIX-FIRST (4×P1/5×P2/3×P3) — all applied before the
  implementation issue
* `docs/r5-paired-supervisor-design.md` — the R5 paired supervisor evaluation
  design note (#47, v2.52): paired replay of stored outputs through baseline vs
  supervised paths on a shared sandbox; fault catalog F0–F8 with out-of-model
  classes, frozen schedule with freeze-time witness checks; plain-language safety
  predicate S1–S6; paired metrics M1–M6; two-vocabulary report discipline;
  judge audit FIX-FIRST (2×P1/4×P2/4×P3) — all applied before the
  implementation issue
* `docs/r3-eval-runner-design.md` — the R3 real-model evaluation design
  note (#45, v2.42): gold-blind runner + per-QType metrics + two-reports
  convention; normative renderer mapping, pre-registered metric
  definitions (D-R3-1..D-R3-16), outcome taxonomy, cost/latency axis,
  9-tooth test plan; judge audit FIX-FIRST (1×P1/4×P2/3×P3) — all
  applied before the implementation issue
* `conformance/dataset/review_log_m3.json` — the M3 human content-review
  record (#53, v2.27): one pending record per D-M3-1 unit (59 tool
  specs + 79 act clusters + 75 stratified noul cases); verdicts are
  filled by the disclosed content-only reviewer in M3-b part 2
* `conformance/dataset/select_noul_review_sample.py` — the seeded,
  deterministic noul review-sample selection script (#53, v2.27); the
  suite re-derives the sample and fails on any drift from the
  committed log
* `conformance/dataset/labeler2/sample_r2_m3_c.json` +
  `conformance/dataset/select_labeler2_sample.py` — the committed
  Labeler-2 sample (76 unit ids; #54, v2.28) and its deterministic
  seeded selection script; check 10 re-derives the draw and asserts
  both readings of the Amendment-4 10% floor
* `conformance/dataset/labeler2/environment_checkpoint.json` +
  `conformance/dataset/labeler2/prompt_templates.json` +
  `conformance/dataset/labeler2/labeler2_checkpoint.py` — the Labeler-2
  environment checkpoint (D-M3-3: selected model per the pre-registered
  rule with branch + rationale, HF revision, licence, vLLM version,
  greedy decoding) and the per-type prompt templates, committed before
  any labeling output; validator CLI `--check` (#54, v2.29)
* `conformance/dataset/labeler2/run_labeler2.py` +
  `conformance/dataset/labeler2/serve_gptoss.sh` — the Labeler-2 run
  tool (gold-blind: environment through the checkpoint validator,
  byte-sum integrity gate before any labeling output, committed
  templates rendered from committed case files, INVALID recorded never
  corrected, replayable artifacts incl. the act calculator audit log;
  `--dry-run` = gates + rendering only) and the serving script for the
  pinned gpt-oss-20b snapshot via the checkpointed vLLM image (#54,
  v2.30)
* `conformance/dataset/labeler2/kappa_report.py` — the Labeler-2 kappa
  / run report over a run dir (per-type n, per-split counts, raw
  agreement/disagreement + pair counts, marginals both sides, Cohen's
  kappa + conservative integer per-mille, 800 gate flag; loud failures
  on dry-run dirs, artifact-hash drift, sample mismatch, foreign
  model/revision, missing gold; INVALID kept as a class) — kappa stays
  outside the gold-blind runner (#54, v2.31)
* `conformance/eval_r51/chal/` — the R51-C challenge stage (#66, v2.87–
  v2.91): frozen prompt bundle `prompt_bundle_chal.txt` +
  `build_bundle_chal.py` (bundle := spec||battery byte-exact, D-R51C-2),
  per-arm capture freezes `impl_{gemini,mistral,claude}/`
  (MANIFEST/FROZEN/attempts/`chal_impl.py`, qualified 42/42 each),
  `run_battery_chal.py` + `validate_manifest_chal.py` (slice 2),
  `run_eval_chal.py` + per-arm `eval_{hidden,corpus}_results.json`
  (stage-d, hidden-after-freeze), `taxonomy_chal.json` (stage-e divergence
  taxonomy, contested dual records); stage tooth `test_r51_challenge`;
  stage report `docs/reports/r51-challenge-2026-12-09/report.md`
* `docs/reports/value-audit-2026-12-10/report.md` — VALUE-AUDIT final report
  (#68, phase 1 of #67): frozen 11-entry population, per-candidate verdicts,
  judge rounds, final verdict «no case found» → maintenance-only + publication
