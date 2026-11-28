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

This is exactly the shape `_SupervisoryMirror` validates and the frozen
`sup_*` keys serialize; nothing new is invented for the wire. Vocabulary
ORDER is declaration order of the demo inductives (`SysState`, `SysAction`,
`SysObs`) — index `i` means the `i`-th constructor.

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

`supStateIdx`/`supObsIdx`/`supName`/`supAName`/`supOName`/`allSup*` (today
private helpers in `ExportVectors.lean`) move to
`TypedDecision/Supervise/Wire.lean` and gain decide-proven INJECTIVITY
(distinct constructors map to distinct indices/names) — the fact that makes
the index encoding faithful. The module also defines the table encoders and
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
keys. A named bridge theorem (per table, `rfl`/`decide` over the concrete
4×3×4 vocabulary) states `demoWire`'s table = the exported frozen table, so
the schema's sample, the frozen vectors and the mirror's tables are one
computation seen three times — no hand-maintained second source.

Domain/Safety/Exec are untouched (zero changes to core proofs; a NEW module
is the established pattern).

### D-S4 — The demo encoding's obligations are proven in Lean (named lemmas)

Over the CONCRETE demo vocabulary (all decidable, `decide`/`simp`-sized):
vocabulary non-empty + `Nodup` (follows from constructor injectivity);
per-state proposals non-empty/dup-free/in-range; transition cells dup-free/
in-range; `demoAdmissibleB s a = true → transition cell ≠ []` (the D4
obligation transported to indices); interpret entries in-range-or-null;
`safe = admissible ∧ all-successors-invariant` (already `demoSafe_iff`).
These are the Lean-side counterpart of `_SupervisoryMirror`'s validations —
the demo wire is provably the mirror of a legal system, not just a JSON
shape.

### D-S5 — Verdict shapes: only what actually crosses the bridge

* `SupervisedVerdict` = `{ action: integer|null }` — the `gatedInterpret`
  verdict (an action INDEX or the abstention `null`; frozen `saf_gated_*`
  semantics). Samples COMPUTED by the same `gateLoop` call sites as the
  frozen keys: a deciding sample (τ = conf of the pinned loop) and an
  abstaining sample (below-τ / wrong-loop → null).
* `BoundedRunStep` = a 2-item pair `[stateIndex, counterRemaining]`
  (prefixItems, both integers ≥ 0) — the `execPair` wire form of a
  `boundedRun` result (`exec_recovery_run` etc.).
* `BoundedRunTrace` = array of state indices ≥ 0 — `exec_runtrace`.

Table CELLS (admissible/invariant/successors) stay inside
`SupervisorySystem` — no `$defs` proliferation for fragments of tables.

### D-S6 — Generator extension (deterministic, append-only)

`gen_schema.py`: new `SUPERVISORY_DEFS = ["SupervisorySystem",
"SupervisedVerdict", "BoundedRunStep", "BoundedRunTrace"]` appended AFTER
the existing def groups (no reordering of existing keys — the drift
surface stays the new defs). New kinds, interpreted by the existing
`kind_schema`/`ts_prop` tables: `vocab` (unique non-empty string list),
`bool_vector`, `bool_matrix`, `option_index_matrix`
(array-of-array of `integer|null`), `proposal_lists` (array of unique
non-empty in-*vocabulary* int lists — vocabulary bound NOT expressible,
mirror-enforced), `successor_lists` (array-of-array of unique int lists),
`option_action_index` (`integer|null`), `run_step_pair` (prefixItems pair),
`state_index_list`. TypeScript interfaces mirror the same shapes
(`integer` → documented runtime-int note, as today).

The embedded sample of `SupervisorySystem` is the `demoWire` serialization
computed in Lean — never hand-transcribed tables.

### D-S7 — Conformance: what the schema can and cannot reject (honest
coverage)

`test_schema_artifacts_fresh` gains a supervisory section:

* POSITIVE: the frozen `sup_*` keys, assembled into the wire object by the
  mirror's own key order, validate against `#/$defs/SupervisorySystem`;
  AND the assembled object equals the Lean-embedded sample field-for-field
  (frozen == sample == mirror tables — the triangle closes on the schema
  side too). `safe` is additionally asserted equal to the mirror's
  independent recomputation (admissible ∧ all-successors-invariant), the
  `exact_num` pattern.
* NEGATIVE probes rejected BY THE SCHEMA (not only by the mirror): boolean
  where an index is expected (draft 2020-12 `integer` rejects bool), float,
  string-typed index, missing required table, extra field, non-unique
  vocabulary (`uniqueItems`), empty vocabulary (`minItems`), wrong nesting
  (a transition cell flattened from `[[int]]` to `[int]`), a duplicate
  state name.
* NOT EXPRESSIBLE in JSON Schema, stated in the generator's docstring and
  README (same honesty as `probs.sum = 100` today): cross-field bounds
  (proposal index < `observations.length`, successor index <
  `states.length`, interpret index < `actions.length`), table length
  matches (rows = `states.length`), per-cell duplicate-freeness of the
  successor lists (`uniqueItems` does not reach one nesting level deeper),
  and `admissible ⇒ non-empty transition cell`. These stay
  `_SupervisoryMirror`-enforced; the drift test keeps the mirror's negative
  battery (`test_supervise_rejects`) as the teeth for them.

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
   `ExportVectors.lean`, which then imports them — no duplicate), injectivity
   lemmas, table encoders, `demoWire`, per-table bridges to the exported
   computations, obligation lemmas (D-S4). `lake build` to zero errors;
   `#print axioms` sweep (⊆ [propext, Quot.sound, Classical.choice], no
   sorryAx) in a probe before commit.
2. `ExportSchemas.lean`: supervisory section — full-arity named-field match
   over `SystemWire` (fields list), computed samples (`demoWire` tables;
   `SupervisedVerdict` from the frozen-key `gateLoop` call sites; exec shapes
   from the same demo runs as the `exec_*` keys).
3. `gen_schema.py`: new kinds + `SUPERVISORY_DEFS` + TS rendering;
   regenerate both artifacts through the canonical procedure (Lean export →
   drift assert on existing defs → new defs appended → artifacts rewritten by
   the generator — never hand-edited).
4. `conformance.py`: supervisory schema-conformance section (D-S7);
   README; full suite with the Lean export (never `--fast` at verification);
   push; CI check-runs; issue comment; close per acceptance criteria.

## 5. Acceptance criteria (from #33) → how this design meets them

| Criterion | How |
|---|---|
| Design note committed and audited before implementation code | this note; AGY judge audit precedes the implementation issue |
| `SupervisorySystem` (+ verdict shapes) in both artifacts, pipeline-generated, drift-tested | D-S5/D-S6; step 3; the drift test byte-compares regenerated vs committed |
| Demo system's frozen-pinned tables validate against the schema; hand-corrupted table shape rejected | D-S7 (frozen-assembled instance validates; negative probes rejected by the schema) |
| No hand-written schema for the supervisory encoding anywhere | the defs come from the Lean descriptor; the Python side keeps only the mirror (validation, not schema) |
| README schema section + recorded decisions updated; #30 deferral resolved | D-S8 |

## 6. Risks / known pitfalls carried into implementation

* Core-only list indexing: prefer `l[i]? = some x` / membership forms;
  `getElem` side conditions on nested lists (`transition[i][j]`) are the
  likeliest proof friction — obligation lemmas over the CONCRETE demo
  vocabulary close with `decide` after unfolding to literals, so bind the
  unfolding first (`have h : demoWire.transition = … := rfl`) before
  deciding.
* `Option Nat` serialization in the exporter: `toString (some 2)` prints
  `(some 2)` — serialize with a match (`some v => toString v | none =>
  "null"`), the established pattern.
* `ExportVectors.lean` refactor (helpers moving to Wire.lean) must keep the
  frozen `sup_*`/`exec_*` bytes IDENTICAL — the frozen keys are pinned; any
  byte drift there is a bug, caught by the no-drift assert on the existing
  frozen keys before anything new is added.
* gen_schema.py renders deterministically; new defs append AFTER existing
  ones so the committed diff is additive only.
* `demoWire`'s `interpret` maps through `Option.map supActIdx`; the bridge
  lemma must match the exporter's exact term (same map, same order) or the
  `rfl` fails — write bridge and exporter cell from one shared encoder.

## 7. Open questions for the judge

1. Is the data-only `SystemWire` (D-S2) the right call versus a
   proof-carrying structure, given the repo's unrepresentable-at-construction
   philosophy? (The consumers re-validate; the demo encoding is provably
   well-formed; the obligations-as-hypotheses use case does not exist yet.)
2. Is `safe`'s inclusion as a COMPUTED wire field right, or should the wire
   carry only the four primitive tables and let consumers derive `safe`?
   (Frozen `sup_safe` already travels; the `exact_num` precedent says
   computed-but-traveling is acceptable when its derivation is proven —
   `demoSafe_iff`.)
3. Are the negative probes of D-S7 sufficient schema-level teeth, given the
   documented not-expressible list, or is there a shape corruption the schema
   should reject that the list misses?
4. Any hidden coupling between moving the index helpers into the Lean module
   and the frozen-key stability that this note underestimates?
