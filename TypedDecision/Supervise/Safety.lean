import TypedDecision.Loop
import TypedDecision.Supervise.Domain

/-!
# Supervisory layer, part 2 (A3): the safety theorems

Implements the #27 slice of the supervisory-layer design note
(docs/supervisory-layer-design.md, D2/D4/D5) over the A2 domain
(`TypedDecision.Supervise.Domain`). Three guarantees, each the mirror of
an existing gate-family shape:

* `interpreted_actions_admissible` (formerly `safe_actions_only`) —
  a DECIDED (non-deferred) action is admissible in
  the current state. The generic statement takes the instantiation's
  coherence as an obligation (`InterpretCoherent`, the mirror of
  `sel_min` on `ActResponse`): a system whose interpretation licenses an
  inadmissible action breaks its own declared vocabulary, and nothing in
  the generic structure rules that out. The demo discharge is
  `demo_interpret_coherent`.
* `all_successors_safe` — invariance: stepping through a `SafeAction`
  lands in an invariant state (the induction step of the safety
  argument; bounded multi-step execution iterates it in #28). The demo
  instantiation is quantified over a model that carries a FAILURE
  successor (`demo_failure_outcome_reachable`), so the guarantee is not
  vacuous.
* `defer_on_uncertainty` — the D2 bridge: the supervisor's observation
  carries the gate's `Option`-shaped verdict (`Decision`); an
  abstention — below τ, wrong loop, or no calibration record —
  PROPAGATES to the action layer as a deferral and can never be
  silently repaired into an action (`gated_never_decides_on_abstention`
  and the per-cause mirrors of `gateLoop_defers_below`,
  `wrong_loop_structural`, `no_calib_structural_never_decides`). The
  rfl-bridges `gated_on_decided` / `gated_on_abstention` pin the
  single-source discipline (precedent `gateLoop_eq_gateCalib := rfl`):
  on a decided gate the supervisory decision IS the base interpretation.

Standing boundaries (D3/D6): `Response.probs` is never a transition
kernel; no probabilities over successors; the layer's theorems are
about the DECLARED model, not about the world.
-/

namespace TypedDecision

/-! ## The supervisory decision procedure -/

/-- The supervisor's move on an observation: `some a` = execute `a`,
`none` = DEFER (hold/abstain). Definitionally the interpretation map —
the supervisor adds no decision channel of its own. -/
def supervise (D : DecisionSystem) (s : D.State) (o : D.Observation) :
    Option D.Action :=
  D.interpret s o

/-! ## Theorem 1: `interpreted_actions_admissible` -/

/-- Coherence of an instantiation: whatever `interpret` licenses is
admissible. This is an OBLIGATION on the instantiation (the mirror of
`sel_min` on `ActResponse`), not a theorem about arbitrary systems. The
demo system discharges it below (`demo_interpret_coherent`). -/
def InterpretCoherent (D : DecisionSystem) : Prop :=
  ∀ s o a, D.interpret s o = some a → D.admissible s a

/-- `interpreted_actions_admissible` (renamed from the overclaiming
`safe_actions_only` in #40/A5 — the subject is the gate-free
`supervise = D.interpret`, so the theorem proves ADMISSIBILITY of
licensed actions, not safety; safety enforcement lives in
`Supervise.Enforce`): a DECIDED (non-deferred) action is admissible in
the current state. -/
theorem interpreted_actions_admissible (D : DecisionSystem) (s : D.State) (o : D.Observation)
    (a : D.Action) (hc : InterpretCoherent D) (h : supervise D s o = some a) :
    D.admissible s a := hc s o a h

/-! ## Theorem 2: `all_successors_safe` -/

/-- `all_successors_safe` (invariance): stepping through a safe action
lands in an invariant state — the induction step of the safety argument
(bounded multi-step execution iterates it, #28). -/
theorem all_successors_safe (D : DecisionSystem) (s : D.State) (a : D.Action)
    (hs : SafeAction D s a) (s' : D.State) (hmem : s' ∈ D.transition s a) :
    D.invariant s' := hs.2 s' hmem

/-! ## Theorem 3: `defer_on_uncertainty` -/

/-- The supervisor's observation when it sits BEHIND the gate family
(D2): the gate's `Option`-shaped verdict travels WITH the proposal;
`none` is UNCERTAINTY (below τ, wrong loop, no calibration record),
never evidence for an action. The wrapper interpretation consults the
base `interpret` only through a gate that decided — a gate abstention
PROPAGATES to the action layer instead of being silently repaired. -/
def gatedInterpret (D : DecisionSystem) (s : D.State)
    (p : D.Observation × Decision) : Option D.Action :=
  match p.2 with
  | none => none
  | some _ => D.interpret s p.1

/-- Gate abstention of ANY cause defers — the supervisor never turns a
`none` verdict into an action. -/
theorem gated_never_decides_on_abstention (D : DecisionSystem) (s : D.State)
    (o : D.Observation) (v : Decision) (h : v = none) (a : D.Action) :
    gatedInterpret D s (o, v) ≠ some a := by
  subst h; simp [gatedInterpret]

/-- Bridge, part 1 (rfl, precedent `gateLoop_eq_gateCalib := rfl`): on a
DECIDED gate the supervisory decision is exactly the base interpretation
of the proposal — the layer adds nothing of its own. -/
theorem gated_on_decided (D : DecisionSystem) (s : D.State)
    (o : D.Observation) (n : Nat) :
    gatedInterpret D s (o, some n) = D.interpret s o := rfl

/-- Bridge, part 2 (rfl): on a gate ABSTENTION the supervisor defers. -/
theorem gated_on_abstention (D : DecisionSystem) (s : D.State)
    (o : D.Observation) :
    gatedInterpret D s (o, none) = none := rfl

/-- Below the calibration's τ: the gate abstains, so the supervisor
defers — the `gateLoop_defers_below` refusal propagates to the action
layer. -/
theorem gated_defers_below (D : DecisionSystem) (s : D.State)
    (o : D.Observation) (c : Calib) (lr : LoopResponse)
    (h : lr.response.conf < c.τ) :
    gatedInterpret D s (o, gateLoop c lr) = none := by
  rw [gateLoop_defers_below c lr h]
  exact gated_on_abstention D s o

/-- Wrong loop: the calibration does not apply, the supervisor defers
(mirror of `wrong_loop_structural`). -/
theorem gated_defers_wrong_loop (D : DecisionSystem) (s : D.State)
    (o : D.Observation) (c : Calib) (lr : LoopResponse)
    (h : c.loopIdx ≠ lr.loopIdx) :
    gatedInterpret D s (o, gateLoop c lr) = none := by
  rw [wrong_loop_structural c lr h]
  exact gated_on_abstention D s o

/-- No calibration record: the supervisor defers (mirror of
`no_calib_structural_never_decides`). -/
theorem gated_defers_no_calib (D : DecisionSystem) (s : D.State)
    (o : D.Observation) (lr : LoopResponse) :
    gatedInterpret D s (o, gateOptLoop none lr) = none := by
  rw [no_calib_structural_never_decides lr]
  exact gated_on_abstention D s o

/-! ## The demo instantiations -/

/-- Demo coherence discharge: every action the demo `interpret` licenses
is admissible (hold everywhere, deploy only from `ready`, rollback only
from `live`/`failed`, junk never licensed). -/
theorem demo_interpret_coherent : InterpretCoherent demoSystem := by
  intro s o a h
  cases s <;> cases o <;>
    simp only [demoInterpret, Option.some.injEq] at h
  all_goals
    first
      | contradiction
      | (subst h; simp [demoAdmissible, demoAdmissibleB])

/-- Demo `interpreted_actions_admissible`: a decided demo action is
admissible. -/
theorem demo_interpreted_actions_admissible (s : SysState) (o : SysObs) (a : SysAction)
    (h : supervise demoSystem s o = some a) :
    demoSystem.admissible s a :=
  interpreted_actions_admissible demoSystem s o a demo_interpret_coherent h

/-- Demo refusal witness: an uninterpretable proposal defers — the
supervisor never fabricates an action from junk. -/
theorem demo_defer_on_junk (s : SysState) :
    supervise demoSystem s SysObs.oJunk = none := by
  cases s <;> rfl

/-- Demo defer-on-uncertainty at the gated layer: even a gate that
DECIDED does not force an action — the wrapper still consults
`interpret`, which refuses junk. The gate's payload can never bypass the
interpretation map. -/
theorem demo_gated_rejection_witness :
    ∃ s o, gatedInterpret demoSystem s (o, some 0) = none :=
  ⟨SysState.ready, SysObs.oJunk, rfl⟩

/-- Demo `all_successors_safe`, instantiated over the model that carries
a FAILURE successor (`demo_failure_outcome_reachable`): the guarantee is
quantified over a non-vacuous relation. -/
theorem demo_all_successors_safe (s : SysState) (a : SysAction)
    (hs : SafeAction demoSystem s a) (s' : SysState)
    (hmem : s' ∈ demoSystem.transition s a) :
    demoSystem.invariant s' :=
  all_successors_safe demoSystem s a hs s' hmem

end TypedDecision
