# Supervisory-layer schemas: the `DecisionSystem` index-table encoding

Design note for issue #33 ([Gen] Supervisory-layer schemas). Written before
any implementation code, per the spike discipline (design note → independent
judge audit → implementation issue). It completes the #30 contract-generator
coverage: the supervisory layer (A2–A4, landed in
`TypedDecision/Supervise/{Domain,Safety,Exec}.lean` and consumed on the
Python side by `_SupervisoryMirror`) gets generated schema/type artifacts
from the same single-source pipeline
(`conformance/ExportSchemas.lean` → `conformance/gen_schema.py` →
`schema/contracts.{schema.json,d.ts}`).

## 1. The problem

The six `ResponseFor` contract families are concrete Lean structures whose
field lists are pinned by NAMED-FIELD full-arity constructor matches in
`ExportSchemas.lean`. The supervisory wire form is different in kind:

* `DecisionSystem` is a DEPENDENT structure over abstract types
  (`State : Type`, `Action : Type`, `Observation : Type`) carrying
  functions (`proposals`, `interpret`, `admissible`, `transition`,
  `invariant`) — there is no constructor match that could pin a wire form
  directly, and a `Prop`-valued predicate (`admissible`, `invariant`) has
  no serialization at all.
* The Python mirror consumes an INDEX-TABLE encoding: name lists for the
  three vocabularies plus tables keyed by index
  (`SUP_STATES`/`SUP_ACTIONS`/`SUP_OBS` and the
  proposals/admissible/invariant/transition/interpret tables; `safe` is
  recomputed independently). The frozen `sup_*` keys pin the demo tables.
* Today nothing pins that index-table encoding from the Lean side: the
  encoding lives twice (the `supName`/`supStateIdx`/… helpers in
  `ExportVectors.lean` and the hand-written `SUP_*` tables in
  `conformance.py`), agreeing only because the frozen keys cross the bridge
  once. A second hand-maintained source of truth for the SCHEMA would make
  it three.

The question #33 poses: pin the index-table encoding from the Lean side
without a hand-maintained second source of truth — either by pinning against
the demo system's serialized tables plus the mirror's validation rules, or
by introducing a table-structure in Lean first. This note does BOTH, in the
roles set out below.

## 2. Current state this builds on

* Pipeline: `ExportSchemas.lean` emits one JSON descriptor (field lists
  `[name, kind]` from full-arity matches + samples COMPUTED from constructed
  demo objects); `gen_schema.py` deterministically renders JSON Schema
  (draft 2020-12) + TypeScript; the suite's `test_schema_artifacts_fresh`
  re-runs the export, regenerates, requires byte equality, and conforms
  every embedded sample and every production-adapter output with the
  stdlib subset validator (`js_validate`), plus negative probes.
* Supervisory exports: `ExportVectors.lean` emits the `sup_*` tables through
  the naming helpers (`supName`, `supAName`, `supOName`, `supStateIdx`,
  `supObsIdx`, `allSup*`) applied to the CONSTRUCTED `demoSystem`
  projections; the A3 `saf_*` keys go through `gatedInterpret`/`gateLoop`;
  the A4 `exec_*` keys go through `boundedRun`/`runTrace`. All are frozen
  (pin `ad5d039b…`) and mirrored by independently computed Python
  expectations (`_sup_expected_tables`, `test_supervise_golden`,
  `test_supervise_safety_golden`, `test_exec_golden`).
* The mirror `_SupervisoryMirror` validates a wire system's construction
  obligations (D1/D4: non-empty unique vocabularies, per-state non-empty
  duplicate-free proposals in range, transition cells nodup + in range,
  admitted ⇒ non-empty successor set, interpret results in the action
  vocabulary, invariant arity), strict-int everywhere.

## 3. Decisions

### D-S1 — The wire shape is the index-table encoding (pinned exactly)

A supervisory system on the wire is ONE object:

```
SupervisorySystem {
  states:       [string]   // unique, non-empty; declaration order
  actions:      [string]   // unique, non-empty; declaration order
  observations: [string]   // unique, non-empty; declaration order
  proposals:    [[int]]    // states.length rows; per row: non-empty,
                           // duplicate-free, each index < observations.length
  admissible:   [[bool]]   // states.length × actions.length
  invariant:    [bool]     // states.length
  transition:   [[[int]]]  // states.length × actions.length cells; each cell
                           // duplicate-free, indices < states.length;
                           // admissible[i][j] ⇒ transition[i][j] non-empty
  interpret:    [[int|null]] // states.length × observations.length;
                           // non-null index < actions.length
  safe:         [[bool]]   // states.length × actions.length — COMPUTED
}
```

All INDEX values are ≥ 0 (`Nat` on the Lean side; JSON Schema
`"minimum": 0` — draft 2020-12 `integer` alone accepts `-1`), and the
nullable index positions (`interpret` cells) are
`anyOf[integer ≥ 0, null]`, never `type: [integer, null]` without the
bound. This is exactly the shape `_SupervisoryMirror` validates and the
frozen `sup_*` keys serialize; nothing new is invented for the wire.
Vocabulary ORDER is declaration order of the demo inductives
(`SysState`, `SysAction`, `SysObs`) — index `i` means the `i`-th
constructor.

### D-S2 — The encoding descriptor is a plain data structure; obligations
live as NAMED lemmas, not as structure fields

New core-only Lean structure (new module `TypedDecision/Supervise/Wire.lean`):

```lean
structure SystemWire where
  states : List String
  actions : List String
  observations : List String
  proposals : List (List Nat)
  admissible : List (List Bool)
  invariant : List Bool
  transition : List (List (List Nat))
  interpret : List (List (Option Nat))
  safe : List (List Bool)
```

with the full-arity NAMED-FIELD constructor match in `ExportSchemas.lean`
pinning the field list (a rename or removal breaks the build — same
mechanism as every other contract).

Why DATA-ONLY (no proof fields, unlike `MultiResponse.len_match` or
`ActResponse.sel_min`): a wire object is a SERIALIZATION whose consumers —
the JSON Schema, the TS types and the Python mirror — re-validate every
obligation anyway; dependent length-matches across seven tables would need
`getElem` side-condition proofs for each (core-only Lean, no Mathlib) for
guarantees the consumers already enforce. The unrepresentable-at-construction
discipline stays where it is today: on the abstract side (`DecisionSystem`'s
four proof fields make a malformed demo unrepresentable) and on the wire side
(`_SupervisoryMirror` raises on every malformed table). The alternative —
proof-carrying `SystemWire` mirroring `MultiResponse` — is recorded as the
revisit option if a Lean-side consumer of the wire ever needs the obligations
as hypotheses; no such consumer exists.

The obligation LEMMAS are still proven in Lean over the demo encoding (D-S4),
so the demo's wire object is well-formed by proof, not by convention.

### D-S3 — Single source: the encoding functions move into the Lean module

`supStateIdx`/`supActionIdx`/`supObsIdx`/`supName`/`supAName`/`supOName`/
`allSup*` (today private helpers in `ExportVectors.lean`) move to
`TypedDecision/Supervise/Wire.lean` and gain the facts that make the index
encoding FAITHFUL — injectivity alone is too weak (an order-reversed or
offset injection would still be injective):

* EXHAUSTIVENESS: `∀ s : SysState, s ∈ allSupStates` (and likewise for
  actions/observations) — `allSup*` lists every constructor;
* INDEX-POSITION COHERENCE: `allSupStates.map supStateIdx =
  List.range allSupStates.length` (and likewise) — indices align with
  positions and cover exactly `0..n-1` (this subsumes injectivity of the
  index maps);
* NAME injectivity: distinct constructors map to distinct names (pins the
  frozen vocabulary bytes);
* IFF-BRIDGES to the Prop-valued predicates:
  `demoAdmissibleB s a = true ↔ demoSystem.admissible s a` and
  `demoInvariantB s = true ↔ demoSystem.invariant s` (both `Iff.rfl` —
  `demoAdmissible`/`demoInvariant` are DEFINED as the Bool mirrors being
  true; stating them pins that nothing parallel creeps in), plus semantic
  lookup lemmas tying each `demoWire` table cell to the `demoSystem`
  projection it encodes.
The module also defines the table encoders and
the constructed `demoWire : SystemWire`, built from the `demoSystem`
projections through the existing rfl-bridges
(`demoSystem_transition`, `demoSystem_interpret`, `demoSystem_proposals`,
`demoInvariantB`, `demoSafeB`):

```lean
def demoWire : SystemWire where
  states       := allSupStates.map supName
  actions      := allSupActions.map supAName
  observations := allSupObs.map supOName
  proposals    := allSupStates.map (fun s => (demoSystem.proposals s).map supObsIdx)
  admissible   := allSupStates.map (fun s => allSupActions.map (fun a => demoAdmissibleB s a))
  invariant    := allSupStates.map demoInvariantB
  transition   := allSupStates.map (fun s => allSupActions.map (fun a => (demoSystem.transition s a).map supStateIdx))
  interpret    := ... demoSystem.interpret ... (Option.map supActIdx)
  safe         := allSupStates.map (fun s => allSupActions.map (fun a => demoSafeB s a))
```

— the same computations `ExportVectors.lean` emits into the frozen `sup_*`
keys. The bridge theorems are framed SEMANTICALLY (each `demoWire` table
cell ↔ the `demoSystem` projection, D-S3's lookup lemmas), so they do not
collapse to `x = x` once `ExportVectors.lean` emits `demoWire` directly.
A per-table byte-level check stays the CONFORMANCE test's job: re-running
the export must reproduce the frozen `sup_*` keys byte-for-byte (pin
`ad5d039b…`), asserted at the END of implementation step 1 — before any
new schema surface is added — so a refactor of `ExportVectors.lean`
(whitespace, key order, `Option` formatting) cannot silently drift the
frozen bytes.

Domain/Safety/Exec are untouched (zero changes to core proofs; a NEW module
is the established pattern; `TypedDecision/Supervise/Wire.lean` must be
added to the root library imports (`TypedDecision.lean` / the Lake target)
or `lake build` never compiles it).

### D-S4 — The demo encoding's obligations are proven in Lean (named lemmas)

Over the CONCRETE demo vocabulary, stated with BOUNDED quantifiers
(`∀ i < demoWire.states.length, …` / `List.all` forms — an unbounded
`∀ i : Nat` is not `decide`-able): vocabulary non-empty + `Nodup`
(`List.Nodup` is core Lean 4.36 — `Domain.lean` already uses it); per-state
proposals non-empty/dup-free/in-range; transition cells dup-free/in-range;
`demoAdmissibleB s a = true → transition cell ≠ []` (the D4 obligation
transported to indices); interpret entries in-range-or-null;
`safe = admissible ∧ all-successors-invariant` (already `demoSafe_iff`).
These are the Lean-side counterpart of `_SupervisoryMirror`'s validations —
the demo wire is provably the mirror of a legal system, not just a JSON
shape. Concrete `def`s reduce under `decide` directly (`simp only
[demoWire, …]; decide` or `decide` after the definitional unfold) — no
hand-transcribed table literals inside the proofs. `native_decide` is
FORBIDDEN: it would introduce `Lean.ofReduceBool` and fail the
`#print axioms ⊆ [propext, Quot.sound, Classical.choice]` gate.

### D-S5 — Verdict shapes: only what actually crosses the bridge, each with
an explicit wire-shape precedent

* `SupervisedVerdict` = `{ action: integer|null }` (OBJECT def) — the
  `gatedInterpret` verdict: an action index (≥ 0) or the abstention
  `null`. WIRE-SHAPE DECISION, recorded: the frozen `saf_gated_*` keys
  carry the BARE payload (`1` / `null` — verified against the frozen
  vectors); the def wraps it in a named field exactly the way the
  existing `BinaryGateDecision` def wraps the bare binary gate readout
  (`{"decision": "argmax"|null}` object in the schema, bare value in the
  frozen keys). The wrapper is the adapter's wire object, not a new
  encoding; the conformance test validates the WRAPPED frozen values.
  Samples COMPUTED by the same `gateLoop` call sites as the frozen keys:
  a deciding sample (τ = conf of the pinned loop) and an abstaining
  sample (below-τ / wrong-loop → null).
* `BoundedRunStep` = the bare 2-item pair `[stateIndex, counterRemaining]`
  (NON-OBJECT def) — the `execPair` wire form of a `boundedRun` result
  (`exec_recovery_run` = `[0, 1]` in the frozen vectors). Tuple arity is
  closed EXPLICITLY: `prefixItems` + `minItems: 2` + `maxItems: 2` +
  `items: false` — `prefixItems` alone accepts `[]`, `[0]` and longer
  arrays. Both items `integer ≥ 0`. NON-OBJECT-def precedent: `CostEntry`
  (already a bare `[cost, weight]` pair def shaped in `gen_schema.py`,
  conformed by validating real adapter outputs); same treatment here, so
  "no hand-written schema" is honored the way #30 honored it for
  `CostEntry` — the shape lives in the generator, its CONTENT is
  conformed against frozen values.
* `BoundedRunTrace` = bare array of state indices ≥ 0 (`exec_runtrace`);
  `minItems: 1` — `runTrace` always includes the initial state (frozen
  `exec_runtrace_length = budget + 1 ≥ 1`).

Table CELLS (admissible/invariant/successors) stay inside
`SupervisorySystem` — no `$defs` proliferation for fragments of tables.
For the non-object defs TypeScript renders `export type` (the `CostEntry`
precedent), not `interface`.

### D-S6 — Generator extension (deterministic, append-only)

`gen_schema.py`: new `SUPERVISORY_DEFS = ["SupervisorySystem",
"SupervisedVerdict", "BoundedRunStep", "BoundedRunTrace"]` appended AFTER
the existing def groups (no reordering of existing keys — the drift
surface stays the new defs). New kinds, interpreted by the existing
`kind_schema`/`ts_prop` tables:

* `vocab` — unique non-empty string list with NON-EMPTY NAMES:
  `minItems: 1`, `uniqueItems: true`, `items: {type: string,
  minLength: 1}` (an empty string is not a state name);
* `index_lists` (proposals) — array (minItems 1) of unique non-empty
  arrays of `integer ≥ 0` (`uniqueItems` and `minItems: 1` at the ROW
  level; the vocabulary bound is NOT expressible, mirror-enforced);
* `successor_lists` (transition) — array (minItems 1) of arrays (minItems
  1, one row per action) of CELLS that each carry `uniqueItems: true` —
  per-cell duplicate-freeness IS expressible in draft 2020-12
  (`uniqueItems` attaches to the array schema it is on, at any nesting
  depth; the cell schema is `{"type": "array", "items": {"type":
  "integer", "minimum": 0}, "uniqueItems": true}`);
* `bool_matrix` / `bool_vector` / `option_index_matrix` (rows `minItems`
  per the non-empty vocabularies; nullable cells via
  `anyOf[integer ≥ 0, null]`);
* `option_action_index` (`anyOf[integer ≥ 0, null]`),
  `run_step_pair` (prefixItems + the arity closure of D-S5),
  `state_index_list` (integers ≥ 0, `minItems: 1`).

TypeScript interfaces mirror the same shapes (`integer` → documented
runtime-int note, as today).

The embedded sample of `SupervisorySystem` is the `demoWire` serialization
computed in Lean — never hand-transcribed tables.

### D-S7 — Conformance: what the schema can and cannot reject (honest
coverage)

`test_schema_artifacts_fresh` gains a supervisory section:

* POSITIVE: the frozen `sup_*` keys, assembled into the wire object by the
  mirror's own key order, validate against `#/$defs/SupervisorySystem`;
  AND the assembled object equals the Lean-embedded sample field-for-field
  (frozen == sample == mirror tables — the triangle closes on the schema
  side too). The frozen `saf_gated_*` values validate (wrapped) against
  `SupervisedVerdict`; the frozen `exec_*` run/trace values validate
  against `BoundedRunStep`/`BoundedRunTrace`. `safe` is additionally
  asserted equal to the mirror's independent recomputation
  (admissible ∧ all-successors-invariant), the `exact_num` pattern.
* NEGATIVE probes rejected BY THE SCHEMA (not only by the mirror):
  boolean where an index is expected (draft 2020-12 `integer` rejects
  bool), float, string-typed index, NEGATIVE index (`-1`), `null` in a
  non-nullable index position, `0`/`1` in a boolean table
  (admissible/invariant/safe), missing required table, extra field,
  non-unique vocabulary, EMPTY vocabulary (`minItems`), empty proposals
  row, duplicate proposal index in a row (depth-2 `uniqueItems`),
  duplicate successor index in a cell (depth-3 `uniqueItems`),
  wrong nesting (a transition ROW flattened from `[[int]]` to `[int]`),
  empty outer table (`[]`), wrong-arity run step (`[0]`, `[0, 1, 2]`),
  and a negative index in a verdict/step/trace.
* NOT EXPRESSIBLE in JSON Schema, stated in the generator's docstring and
  README (same honesty as `probs.sum = 100` today): cross-field bounds
  (proposal index < `observations.length`, successor index <
  `states.length`, interpret index < `actions.length`), table length
  matches (rows = `states.length`) and COLUMN rectilinearity
  (row length = `actions.length` / `observations.length` per table),
  `admissible ⇒ non-empty transition cell`, the `safe` consistency
  (`safe[i][j] ↔ admissible[i][j] ∧ ∀ s' ∈ transition[i][j],
  invariant[s']`), and the vocabulary-relative bounds of the standalone
  defs (`SupervisedVerdict.action < actions.length`,
  `BoundedRunStep[0] < states.length`, `BoundedRunTrace[*] <
  states.length`). These stay mirror-enforced — which for `safe` means a
  REAL gap to close: today `_SupervisoryMirror` does not receive the
  `safe` table at all, so a forged `safe` would pass both schema and
  mirror; the implementation extends the mirror to validate an incoming
  `safe` against its recomputation, and `test_supervise_rejects` gains a
  forged-`safe` negative case. The drift test keeps the mirror's negative
  battery as the teeth for everything not expressible.
* VALIDATOR TEETH: the new defs exercise the subset validator
  (`js_validate`) on keywords at nesting depths the flat contracts never
  hit (depth-3 `uniqueItems`, `prefixItems` + `items: false` closures,
  `anyOf`-nullable bounds). Step 3 of the plan audits `js_validate` for
  every emitted keyword (its `uniqueItems` already uses `json.dumps`
  equality, so `true` and `1` are distinct) and ADDS a loud-fail guard:
  an unrecognized schema keyword in an emitted def is a validator error,
  not a silent no-op.

### D-S8 — Scope guard

* ZERO changes to `Domain.lean`/`Safety.lean`/`Exec.lean` proofs; the frozen
  vectors and their sha pin are untouched (no frozen regeneration this
  slice — the schema consumes the frozen keys as-is).
* README: schema section gains the supervisory defs; recorded decisions /
  version history patched; the #30 deferral note ("supervisory deferral
  tracked as #33") resolved.
* Issue discipline: implementation runs under a NEW issue (opened after this
  note's judge audit), comments per iteration, CI green before close.

## 4. Implementation plan (the follow-up issue's steps)

1. `TypedDecision/Supervise/Wire.lean`: index/name functions (moved from
   `ExportVectors.lean`, which then imports them — no duplicate), the
   faithfulness facts (D-S3: exhaustiveness, index-position coherence,
   name injectivity, iff-bridges), table encoders, `demoWire`, semantic
   bridges to the `demoSystem` projections, obligation lemmas (D-S4).
   Add the module to the root library imports. `lake build` to zero
   errors; `#print axioms` sweep (⊆ [propext, Quot.sound,
   Classical.choice], no sorryAx; `native_decide` forbidden) in a probe
   before commit; AT THE END of this step, re-run `ExportVectors.lean`
   and assert the emitted `sup_*`/`exec_*` bytes equal the frozen pin
   (`ad5d039b…`) byte-for-byte.
2. `ExportSchemas.lean`: supervisory section — full-arity named-field match
   over `SystemWire` (fields list), computed samples (`demoWire` tables;
   `SupervisedVerdict` from the frozen-key `gateLoop` call sites; exec shapes
   from the same demo runs as the `exec_*` keys).
3. `gen_schema.py`: new kinds + `SUPERVISORY_DEFS` + TS rendering (export
   type for the non-object defs); AUDIT `js_validate` for every keyword the
   new kinds emit and add the loud-fail guard for unrecognized keywords
   (D-S7 validator teeth); regenerate both artifacts through the canonical
   procedure (Lean export → drift assert on existing defs → new defs
   appended → artifacts rewritten by the generator — never hand-edited).
4. `conformance.py`: supervisory schema-conformance section (D-S7,
   including the mirror extension validating an incoming `safe` table and
   the forged-`safe` negative case); README; full suite with the Lean
   export (never `--fast` at verification); push; CI check-runs; issue
   comment; close per acceptance criteria.

## 5. Acceptance criteria (from #33) → how this design meets them

| Criterion | How |
|---|---|
| Design note committed and audited before implementation code | this note; AGY judge audit precedes the implementation issue |
| `SupervisorySystem` (+ verdict shapes) in both artifacts, pipeline-generated, drift-tested | D-S5/D-S6; step 3; the drift test byte-compares regenerated vs committed |
| Demo system's frozen-pinned tables validate against the schema; hand-corrupted table shape rejected | D-S7 (frozen-assembled instance validates; negative probes rejected by the schema) |
| No hand-written schema for the supervisory encoding anywhere | the defs come from the Lean descriptor; the Python side keeps only the mirror (validation, not schema) |
| README schema section + recorded decisions updated; #30 deferral resolved | D-S8 |

## 6. Risks / known pitfalls carried into implementation

* Core-only list indexing: state obligation lemmas with BOUNDED
  quantifiers / `List.all` forms (D-S4); `getElem` side conditions on
  nested lists (`transition[i][j]`) are the likeliest proof friction —
  prefer `l[i]? = some x` and membership forms; concrete `def`s reduce
  under `decide`/`simp only [demoWire, …]` directly (no hand-transcribed
  literals), and `native_decide` is off-limits (axioms gate).
* `Option Nat` serialization in the exporter: `toString (some 2)` prints
  `(some 2)` — serialize with a match (`some v => toString v | none =>
  "null"`), the established pattern.
* `ExportVectors.lean` refactor (helpers moving to Wire.lean) must keep the
  frozen `sup_*`/`exec_*` bytes IDENTICAL — the frozen keys are pinned; any
  byte drift there is a bug, caught by the byte-equality assert at the end
  of step 1 (before anything new is added).
* gen_schema.py renders deterministically; new defs append AFTER existing
  ones so the committed diff is additive only.
* `demoWire`'s `interpret` maps through `Option.map supActionIdx`; the
  semantic bridge must match the exporter's exact term (same map, same
  order) or the `rfl` fails — write bridge and exporter cell from one
  shared encoder.

## 7. Judge round (AGY audit, 2026-11-28) — resolutions

Independent judge verdict on this note: **FIX-FIRST** (5×P1, 3×P2, 2×P3).
All findings verified against the code/frozen vectors and applied to this
note as follows:

* P1-1 (uniqueItems at depth 3 IS expressible — the note's D-S7 claim was
  wrong and contradicted D-S6): fixed — cells carry `uniqueItems: true`,
  removed from the not-expressible list, duplicate-successor probe added.
* P1-2 (missing `minimum: 0` on index kinds; `prefixItems` without arity
  closure accepts `[]`/`[0]`/longer): fixed — every index kind bounded
  (nullable via `anyOf[integer ≥ 0, null]`), `BoundedRunStep` arity closed
  (`minItems/maxItems: 2`, `items: false`), `-1` and wrong-arity probes
  added.
* P1-3 (pipeline path of the three non-`SystemWire` defs unpinned; frozen
  `saf_gated_*` is a BARE value — verified): fixed — `SupervisedVerdict`
  follows the `BinaryGateDecision` object-wrapper precedent (documented in
  D-S5, wrapped frozen values validated), `BoundedRunStep`/`BoundedRunTrace`
  follow the `CostEntry` non-object precedent (shape in the generator,
  content conformed against frozen values; TS `export type`).
* P1-4 (subset-validator coverage unstated): fixed — D-S7 validator-teeth
  bullet + step-3 audit and loud-fail guard (verified: the current
  `js_validate` already covers depth-N `uniqueItems`, `prefixItems` +
  `items: false`, `anyOf`-nullable bounds, and its `uniqueItems` equality
  distinguishes `true` from `1`).
* P1-5 (injectivity too weak for faithfulness; `supActionIdx` missing from
  the inventory — verified it exists in `ExportVectors.lean` and
  `sup_interpret` IS `[[int|null]]`): fixed — D-S3 replaced with
  exhaustiveness + index-position coherence + name injectivity +
  iff-bridges and semantic lookup lemmas.
* P2-6 (unbounded `∀ i : Nat` not decide-able; native_decide hazard; root
  import wiring): fixed in D-S4/step 1. The judge's `List.Nodup`-is-Mathlib
  claim is WRONG (core Lean 4.36 — `Domain.lean` uses it in the built
  library); noted here so the implementation does not "fix" it.
* P2-7 (not-expressible list incomplete; forged `safe` passes mirror —
  verified `_SupervisoryMirror` takes no `safe` argument): fixed — added
  safe-consistency, column rectilinearity and standalone-def bounds;
  mirror extension + forged-`safe` negative case in step 4.
* P2-8 (probe battery: duplicate entry, nesting wording, missing probes,
  missing `minItems` on outer tables/rows): fixed in D-S6/D-S7.
* P3-9 (bridge framed semantically; frozen byte check early): fixed —
  D-S3/step 1.
* P3-10 (`vocab` empty-string ambiguity; `BoundedRunTrace` emptiness):
  fixed — `minLength: 1` on names; `minItems: 1` on the trace.

The four open questions of the previous revision were answered by the
judge: data-only `SystemWire` CONFIRMED (given the D-S3/D-S4
strengthening); `safe` as a computed wire field ACCEPTED (given the
mirror-side consistency check); the original probe battery judged
INSUFFICIENT (rebuilt per P1-1/P1-2/P2-8); the helper-move couplings
identified and folded into steps 1/4.
