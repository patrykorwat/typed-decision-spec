import TypedDecision.Supervise.Exec

/-!
# Supervisory layer, part 4: the index-table wire encoding (#34 step 1)

Implements the #33 design note (docs/supervisory-schema-design.md,
decisions D-S2/D-S3/D-S4). The supervisory wire encoding — name lists for
the three vocabularies plus index tables — is pinned from the Lean side:

* `SystemWire` — the DATA-ONLY wire shape (D-S2): a serialization whose
  consumers (the JSON Schema, the TS types, the Python mirror)
  re-validate every obligation; no proof fields. The obligation LEMMAS
  below are proven over the demo encoding, so the demo's wire object is
  well-formed by proof, not by convention.
* The name/index helpers MOVE here from `conformance/ExportVectors.lean`
  (single source; the exporter now imports them). Faithfulness facts
  (D-S3): exhaustiveness, index-position coherence, name injectivity,
  iff-bridges to the Prop-valued predicates.
* `demoWire` — the demo system's wire object, built from the CONSTRUCTED
  `demoSystem` projections; the per-state lookup lemmas tie each wire row
  (at its own index) to the `demoSystem` projection it encodes, so the
  bridges stay semantic once the exporter emits `demoWire` directly.

`native_decide` is FORBIDDEN in this module (it would introduce
`Lean.ofReduceBool` and break the axioms gate).
-/

namespace TypedDecision

/-! ## Name/index serializers (moved from `conformance/ExportVectors.lean`)

The INDEX ORDER is fixed here and mirrored (independently written) by the
Python side; the frozen tables pin the Lean side, so a vocab reorder
breaks conformance loudly. -/

def supStateIdx : SysState → Nat
  | .ready => 0 | .deploying => 1 | .live => 2 | .failed => 3

def supActionIdx : SysAction → Nat
  | .hold => 0 | .deploy => 1 | .rollback => 2

def supObsIdx : SysObs → Nat
  | .oHold => 0 | .oDeploy => 1 | .oRollback => 2 | .oJunk => 3

def allSupStates : List SysState :=
  [SysState.ready, SysState.deploying, SysState.live, SysState.failed]

def allSupActions : List SysAction :=
  [SysAction.hold, SysAction.deploy, SysAction.rollback]

def allSupObs : List SysObs :=
  [SysObs.oHold, SysObs.oDeploy, SysObs.oRollback, SysObs.oJunk]

def supName : SysState → String
  | .ready => "ready" | .deploying => "deploying" | .live => "live" | .failed => "failed"

def supAName : SysAction → String
  | .hold => "hold" | .deploy => "deploy" | .rollback => "rollback"

def supOName : SysObs → String
  | .oHold => "oHold" | .oDeploy => "oDeploy" | .oRollback => "oRollback" | .oJunk => "oJunk"

/-! ### Faithfulness facts (D-S3)

Injectivity alone is too weak (an order-reversed or offset injection
would still be injective), so the facts are: exhaustiveness (every
constructor is listed), index-position coherence (the index maps align
with list positions and cover exactly `0..n-1` — this subsumes
injectivity of the index maps), and NAME injectivity (distinct
constructors map to distinct names — pins the frozen vocabulary bytes). -/

theorem allSupStates_exhaustive : ∀ s : SysState, s ∈ allSupStates := by
  intro s; cases s <;> simp [allSupStates]

theorem allSupActions_exhaustive : ∀ a : SysAction, a ∈ allSupActions := by
  intro a; cases a <;> simp [allSupActions]

theorem allSupObs_exhaustive : ∀ o : SysObs, o ∈ allSupObs := by
  intro o; cases o <;> simp [allSupObs]

theorem allSupStates_idx_coherent :
    allSupStates.map supStateIdx = List.range allSupStates.length := rfl

theorem allSupActions_idx_coherent :
    allSupActions.map supActionIdx = List.range allSupActions.length := rfl

theorem allSupObs_idx_coherent :
    allSupObs.map supObsIdx = List.range allSupObs.length := rfl

theorem supName_injective : Function.Injective supName := by
  intro s s' h; cases s <;> cases s' <;> simp [supName] at h ⊢

theorem supAName_injective : Function.Injective supAName := by
  intro a a' h; cases a <;> cases a' <;> simp [supAName] at h ⊢

theorem supOName_injective : Function.Injective supOName := by
  intro o o' h; cases o <;> cases o' <;> simp [supOName] at h ⊢

/-- Iff-bridge to the Prop-valued admissibility the structure consumes
(`demoAdmissible` is DEFINED as the Bool mirror being true; stating the
bridge pins that nothing parallel creeps in). -/
theorem demoWire_admissible_iff (s : SysState) (a : SysAction) :
    demoAdmissibleB s a = true ↔ demoSystem.admissible s a := Iff.rfl

/-- Iff-bridge to the Prop-valued invariant (re-exported from Domain,
where it is `demoSystem_invariant`). -/
theorem demoWire_invariant_iff (s : SysState) :
    demoInvariantB s = true ↔ demoSystem.invariant s := Iff.rfl

/-! ## The wire shape (D-S1/D-S2) -/

/-- The index-table wire encoding of a supervisory system (D-S1): name
lists in declaration order plus index tables. DATA-ONLY by decision
D-S2 — consumers re-validate; obligations live as the lemmas below, not
as structure fields. -/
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

/-! ## Table encoders (single source for the exporter and the schema
sample; the same computations the frozen `sup_*` keys serialize) -/

def wireStates : List String := allSupStates.map supName

def wireActions : List String := allSupActions.map supAName

def wireObservations : List String := allSupObs.map supOName

def wireProposals : List (List Nat) :=
  allSupStates.map (fun s => (demoSystem.proposals s).map supObsIdx)

def wireAdmissible : List (List Bool) :=
  allSupStates.map (fun s => allSupActions.map (fun a => demoAdmissibleB s a))

def wireInvariant : List Bool := allSupStates.map demoInvariantB

def wireTransition : List (List (List Nat)) :=
  allSupStates.map (fun s => allSupActions.map (fun a =>
    (demoSystem.transition s a).map supStateIdx))

def wireInterpret : List (List (Option Nat)) :=
  allSupStates.map (fun s => allSupObs.map (fun o =>
    Option.map supActionIdx (demoSystem.interpret s o)))

def wireSafe : List (List Bool) :=
  allSupStates.map (fun s => allSupActions.map (fun a => demoSafeB s a))

/-- The demo system's wire object (D-S3): every field computed from the
CONSTRUCTED `demoSystem` projections (through the Domain rfl-bridges),
never hand-transcribed tables. -/
def demoWire : SystemWire where
  states := wireStates
  actions := wireActions
  observations := wireObservations
  proposals := wireProposals
  admissible := wireAdmissible
  invariant := wireInvariant
  transition := wireTransition
  interpret := wireInterpret
  safe := wireSafe

/-! ### Semantic lookup lemmas (D-S3)

Each wire row, at the index the vocabulary assigns its state, IS the
encoded `demoSystem` projection table for that state. Framed per-state
(with the state's own index in the statement) so they do not collapse to
`x = x` once the exporter emits `demoWire` fields directly. -/

theorem wireProposals_row (s : SysState) :
    demoWire.proposals[supStateIdx s]? =
      some ((demoSystem.proposals s).map supObsIdx) := by
  cases s <;> simp [demoWire, wireProposals, allSupStates, supStateIdx]

theorem wireAdmissible_row (s : SysState) :
    demoWire.admissible[supStateIdx s]? =
      some (allSupActions.map (fun a => demoAdmissibleB s a)) := by
  cases s <;> simp [demoWire, wireAdmissible, allSupStates, supStateIdx]

theorem wireInvariant_row (s : SysState) :
    demoWire.invariant[supStateIdx s]? = some (demoInvariantB s) := by
  cases s <;> simp [demoWire, wireInvariant, allSupStates, supStateIdx]

theorem wireTransition_row (s : SysState) :
    demoWire.transition[supStateIdx s]? =
      some (allSupActions.map (fun a =>
        (demoSystem.transition s a).map supStateIdx)) := by
  cases s <;> simp [demoWire, wireTransition, allSupStates, supStateIdx]

theorem wireInterpret_row (s : SysState) :
    demoWire.interpret[supStateIdx s]? =
      some (allSupObs.map (fun o =>
        Option.map supActionIdx (demoSystem.interpret s o))) := by
  cases s <;> simp [demoWire, wireInterpret, allSupStates, supStateIdx]

theorem wireSafe_row (s : SysState) :
    demoWire.safe[supStateIdx s]? =
      some (allSupActions.map (fun a => demoSafeB s a)) := by
  cases s <;> simp [demoWire, wireSafe, allSupStates, supStateIdx]

/-! ## Obligation lemmas over the demo encoding (D-S4)

The Lean-side counterpart of `_SupervisoryMirror`'s validations: the demo
wire is provably the mirror of a legal system. Bounded quantifiers /
`List.all` forms (an unbounded `∀ i : Nat` is not `decide`-able); no
hand-transcribed table literals inside the proofs — every statement
reduces through the definitions. -/

/-- Vocabulary obligations: the three name lists are non-empty and
duplicate-free. -/
theorem demoWire_vocab_wellformed :
    demoWire.states ≠ [] ∧ demoWire.states.Nodup ∧
    demoWire.actions ≠ [] ∧ demoWire.actions.Nodup ∧
    demoWire.observations ≠ [] ∧ demoWire.observations.Nodup := by
  have es : demoWire.states = ["ready", "deploying", "live", "failed"] := rfl
  have ea : demoWire.actions = ["hold", "deploy", "rollback"] := rfl
  have eo : demoWire.observations = ["oHold", "oDeploy", "oRollback", "oJunk"] := rfl
  exact ⟨by rw [es]; decide, by rw [es]; decide, by rw [ea]; decide,
         by rw [ea]; decide, by rw [eo]; decide, by rw [eo]; decide⟩

/-- Proposal obligations: every proposals row is non-empty, duplicate-free
and in range of the observations vocabulary (bounded `List.all` form). -/
theorem demoWire_proposals_wellformed :
    (demoWire.proposals.all fun row =>
      row ≠ [] ∧ row.Nodup ∧ row.all (· < demoWire.observations.length)) = true := by
  have e1 : demoWire.proposals = [[0, 1, 2, 3], [0, 1, 2, 3], [0, 1, 2, 3], [0, 1, 2, 3]] := rfl
  have e2 : demoWire.observations.length = 4 := rfl
  rw [e1, e2]
  decide

/-- Transition obligations: every successor cell is duplicate-free and in
range of the states vocabulary. -/
theorem demoWire_transition_wellformed :
    (demoWire.transition.all fun row =>
      row.all fun cell => cell.Nodup ∧ cell.all (· < demoWire.states.length)) = true := by
  have e1 : demoWire.transition =
      [[[0], [1, 3], []], [[1], [2, 3], []], [[2], [], [0]], [[3], [], [0]]] := rfl
  have e2 : demoWire.states.length = 4 := rfl
  rw [e1, e2]
  decide

/-- The D4 obligation transported to indices: an ADMISSIBLE cell's
successor set is non-empty (admissible ⇒ transition cell ≠ []). -/
theorem demoWire_admitted_cell_nonempty :
    ((demoWire.admissible.zip demoWire.transition).all fun p =>
      (p.1.zip p.2).all fun q => q.1 = true → q.2 ≠ []) = true := by
  have e1 : demoWire.admissible =
      [[true, true, false], [true, false, false], [true, false, true], [true, false, true]] := rfl
  have e2 : demoWire.transition =
      [[[0], [1, 3], []], [[1], [2, 3], []], [[2], [], [0]], [[3], [], [0]]] := rfl
  rw [e1, e2]
  decide

/-- Interpret obligations: every entry is in range of the actions
vocabulary or null. -/
theorem demoWire_interpret_wellformed :
    (demoWire.interpret.all fun row =>
      row.all fun c =>
        match c with
        | some i => i < demoWire.actions.length
        | none => true) = true := by
  have e1 : demoWire.interpret =
      [[some 0, some 1, none, none], [some 0, none, none, none],
        [some 0, none, some 2, none], [some 0, none, some 2, none]] := rfl
  have e2 : demoWire.actions.length = 3 := rfl
  rw [e1, e2]
  decide

/-- The `safe` consistency (D-S7): the wire's `safe` table equals the
recomputation `admissible[i][j] ∧ ∀ s' ∈ transition[i][j], invariant[s']`
reading ONLY the wire's own tables — a forged `safe` would break this
identity (the Python mirror gains the matching check in step 4). -/
def recomputeSafe (w : SystemWire) : List (List Bool) :=
  (w.admissible.zip w.transition).map
    (fun p => (p.1.zip p.2).map
      (fun q => q.1 && (q.2.all fun i => w.invariant.getD i false)))

theorem demoWire_safe_recomputed : demoWire.safe = recomputeSafe demoWire := rfl

/-- The semantic tie of the recomputation to the Prop-valued safety
predicate: each wire `safe` cell is the Bool mirror of `SafeAction`
(re-exported from Domain, where it is `demoSafe_iff`). -/
theorem demoWire_safe_iff (s : SysState) (a : SysAction) :
    demoSafeB s a = true ↔ SafeAction demoSystem s a := demoSafe_iff s a

end TypedDecision
