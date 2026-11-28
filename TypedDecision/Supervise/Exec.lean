import TypedDecision.Supervise.Safety

/-!
# Supervisory layer, part 3 (A4): bounded multi-step execution and failure recovery

Implements the #28 slice of the supervisory-layer design note
(docs/supervisory-layer-design.md, decisions D5/D6) over the A2 domain and
the A3 safety theorems. Execution is a RELATION over the declared
`DecisionSystem` — no wall-clock, no I/O, no probabilities over
successors (D3/D6 standing boundaries).

The bounded-run discipline mirrors the `Loop` module's `iter`: structural
recursion on a pinned `Nat` budget, one gate-checked observation consumed
per step from the schedule (the only input stream between steps — no
re-injection of untyped data), and the bound holds BY CONSTRUCTION
(`runSteps_le`), not by convention.

* `pick` + `pick_mem` — the pinned head-resolution of the nondeterministic
  transition relation; for an ADMITTED action the resolved state is always
  a real successor (the hpick discipline).
* `runStep` — one supervised step: a DEFERRED observation holds the state
  in place and executes nothing (the action-layer mirror of
  `defer_on_uncertainty`); a decided action executes through `pick`.
* `boundedRun` + `runSteps_le` — the budget theorem: a bounded run
  executes at most `t` actions.
* `ScheduleSafe` + `boundedRun_invariant` — INVARIANCE: from an invariant
  state, a run whose schedule delivers only safely-licensable
  observations ends in an invariant state — the iteration of
  `all_successors_safe` over the budget.
* `Recoverable` — the D4 outcome-coverage obligation made constructive:
  from every non-invariant state reachable through an admitted action
  there is a LICENSED one-step path back to an invariant state.
* Demo witnesses, all computed through the REAL definitions (`rfl`, the
  `reinjection_differs` precedent): the recovery run from `failed` lands
  in `ready`; the retry schedule defers and cannot re-execute the failed
  deploy; the two runs DIFFER (`demo_recovery_differs_from_retry`); a run
  reaches its budget exactly (`demo_run_reaches_bound`).
-/

namespace TypedDecision

/-! ## The pinned resolution rule -/

/-- Deterministic resolution of the nondeterministic transition relation:
the HEAD of the successor list. A relation needs a resolution rule to run;
the head is the pinned, computed one (exported and mirrored as-is). For an
ADMITTED action the fallback branch is unreachable (the D4 obligation),
and the chosen state is always a real successor (`pick_mem`). -/
def pick (D : DecisionSystem) (s : D.State) (a : D.Action) : D.State :=
  match D.transition s a with
  | [] => s
  | s' :: _ => s'

/-- `pick` selects a REAL successor of an admitted action — the hpick
discipline (pick from a nonempty list is a member). -/
theorem pick_mem (D : DecisionSystem) (s : D.State) (a : D.Action)
    (h : D.admissible s a) : pick D s a ∈ D.transition s a := by
  have hne := D.admitted_transition_nonempty s a h
  unfold pick
  cases hl : D.transition s a with
  | nil => rw [hl] at hne; exact absurd rfl hne
  | cons s' tl => exact List.mem_cons_self ..

/-! ## One supervised step -/

/-- One supervised step over the gate-checked observation stream: a
DEFERRED observation (`interpret = none` — below τ, wrong loop, no calib,
or junk) HOLDS the state in place and executes nothing (count 0); a
decided action executes through the pinned `pick` resolution (count 1).
The step consumes exactly one observation — no re-injection of untyped
data between steps. -/
def runStep (D : DecisionSystem) (s : D.State) (o : D.Observation) :
    D.State × Nat :=
  match D.interpret s o with
  | none => (s, 0)
  | some a => (pick D s a, 1)

/-- A step executes at most one action. -/
theorem runStep_count_le (D : DecisionSystem) (s : D.State) (o : D.Observation) :
    (runStep D s o).2 ≤ 1 := by
  cases hh : D.interpret s o with
  | none => simp [runStep, hh]
  | some a => simp [runStep, hh]

/-- A DEFERRED step holds the state in place — abstention can never move
the system (the action-layer mirror of defer_on_uncertainty). -/
theorem runStep_defer_holds (D : DecisionSystem) (s : D.State) (o : D.Observation)
    (h : D.interpret s o = none) : (runStep D s o).1 = s := by
  rw [runStep, h]

/-- A DECIDED step executes through `pick`. -/
theorem runStep_exec_pick (D : DecisionSystem) (s : D.State) (o : D.Observation)
    (a : D.Action) (h : D.interpret s o = some a) :
    (runStep D s o).1 = pick D s a := by
  rw [runStep, h]

/-! ## Bounded execution -/

/-- Bounded execution: at most `t` supervised steps over the pinned
schedule (the observation stream `schedule : Nat → Observation` — the
only input between steps; no untyped re-injection). Structural recursion
on the Nat budget (mirror of `iter` in Loop). The pair carries the final
state and the number of EXECUTED actions (deferrals count no action). -/
def boundedRun (D : DecisionSystem) (s : D.State)
    (schedule : Nat → D.Observation) : Nat → D.State × Nat
  | 0 => (s, 0)
  | t + 1 =>
    let r := boundedRun D s schedule t
    let st := runStep D r.1 (schedule t)
    (st.1, r.2 + st.2)

/-- BUDGET THEOREM: a bounded run executes at most `t` actions — the
bound holds by construction, not by convention. -/
theorem runSteps_le (D : DecisionSystem) (s : D.State)
    (schedule : Nat → D.Observation) (t : Nat) :
    (boundedRun D s schedule t).2 ≤ t := by
  induction t with
  | zero => simp only [boundedRun]; omega
  | succ t ih =>
    have h1 := ih
    have h2 := runStep_count_le D (boundedRun D s schedule t).1 (schedule t)
    have heq : (boundedRun D s schedule (t + 1)).2
        = (boundedRun D s schedule t).2
          + (runStep D (boundedRun D s schedule t).1 (schedule t)).2 := rfl
    omega

/-- The step equations of `boundedRun` (rfl-pinned: the final state of
`t+1` steps is the one-step outcome of the `t`-step state — the mirror of
the loop discipline). -/
theorem boundedRun_state (D : DecisionSystem) (s : D.State)
    (schedule : Nat → D.Observation) (t : Nat) :
    (boundedRun D s schedule (t + 1)).1
      = (runStep D (boundedRun D s schedule t).1 (schedule t)).1 := rfl

theorem boundedRun_count (D : DecisionSystem) (s : D.State)
    (schedule : Nat → D.Observation) (t : Nat) :
    (boundedRun D s schedule (t + 1)).2
      = (boundedRun D s schedule t).2
        + (runStep D (boundedRun D s schedule t).1 (schedule t)).2 := rfl

/-! ## Invariance of bounded execution -/

/-- Run-level safety obligation: every action the interpretation licenses
ON AN OBSERVATION THE SCHEDULE CAN DELIVER is a SafeAction FROM EVERY
INVARIANT STATE. Weaker than a global licensing obligation — only the
values the pinned schedule actually delivers matter, and execution only
ever happens at invariant states (the invariance induction keeps the
current state invariant). -/
def ScheduleSafe (D : DecisionSystem) (schedule : Nat → D.Observation)
    (t : Nat) : Prop :=
  ∀ o, (∃ t', t' < t ∧ schedule t' = o) →
    ∀ s' : D.State, D.invariant s' → ∀ a, D.interpret s' o = some a →
      SafeAction D s' a

/-- Delivered-set monotonicity: a schedule safe for a larger budget is
safe for a smaller one. -/
theorem ScheduleSafe_mono (D : DecisionSystem) (schedule : Nat → D.Observation)
    (t u : Nat) (hle : t ≤ u) (h : ScheduleSafe D schedule u) :
    ScheduleSafe D schedule t := by
  intro o ⟨t', ht', heq⟩ s' hs' a hlic
  exact h o ⟨t', Nat.lt_of_lt_of_le ht' hle, heq⟩ s' hs' a hlic

/-- INVARIANCE of bounded execution: from an invariant state, a run whose
schedule delivers only safely-licensable observations ends in an
invariant state — the iteration of `all_successors_safe` over the bounded
budget (deferral holds the state; execution steps through a SafeAction,
and `pick_mem` keeps the successor inside the modeled relation). -/
theorem boundedRun_invariant (D : DecisionSystem) (s : D.State)
    (schedule : Nat → D.Observation) (t : Nat)
    (hinv : D.invariant s) (hsafe : ScheduleSafe D schedule t) :
    D.invariant (boundedRun D s schedule t).1 := by
  induction t with
  | zero => exact hinv
  | succ t ih =>
    have hs' : D.invariant (boundedRun D s schedule t).1 :=
      ih (ScheduleSafe_mono D schedule t (t + 1) (Nat.le_succ t) hsafe)
    have hdel : ∃ t', t' < t + 1 ∧ schedule t' = schedule t :=
      ⟨t, Nat.lt_succ_self t, rfl⟩
    rw [boundedRun_state]
    cases hh : D.interpret (boundedRun D s schedule t).1 (schedule t) with
    | none =>
      rw [runStep_defer_holds _ _ _ hh]; exact hs'
    | some a =>
      rw [runStep_exec_pick _ _ _ a hh]
      have hsaf : SafeAction D (boundedRun D s schedule t).1 a :=
        hsafe (schedule t) hdel (boundedRun D s schedule t).1 hs' a hh
      exact all_successors_safe D _ a hsaf _ (pick_mem D _ _ (hsaf.1))

/-! ## The trace of visited states -/

/-- The trace of visited states, start included: one entry per step plus
the initial state; each new entry is the bounded run's state at that
budget. No untyped data re-enters between steps — the schedule is the
only stream. -/
def runTrace (D : DecisionSystem) (s : D.State)
    (schedule : Nat → D.Observation) : Nat → List D.State
  | 0 => [s]
  | t + 1 => runTrace D s schedule t ++ [(boundedRun D s schedule (t + 1)).1]

/-- The trace has one state per step, plus the start. -/
theorem runTrace_length (D : DecisionSystem) (s : D.State)
    (schedule : Nat → D.Observation) (t : Nat) :
    (runTrace D s schedule t).length = t + 1 := by
  induction t generalizing s with
  | zero => simp [runTrace]
  | succ t ih => simp [runTrace, ih]

/-! ## Recovery -/

/-- RECOVERY obligation: from every NON-invariant state the relation can
reach through an admitted action, there is a LICENSED one-step path back
to an invariant state — an observation in the failure state's proposal
vocabulary whose interpretation licenses an action whose transition set
reaches an invariant state. The D4 outcome-coverage consequence made
constructive: modeled failures are not dead ends. -/
def Recoverable (D : DecisionSystem) : Prop :=
  ∀ s a s', D.admissible s a → s' ∈ D.transition s a → ¬ D.invariant s' →
    ∃ o, o ∈ D.proposals s' ∧ ∃ a', D.interpret s' o = some a' ∧
      ∃ s'', s'' ∈ D.transition s' a' ∧ D.invariant s''

/-! ## Demo witnesses (all computed through the REAL definitions) -/

/-- Recovery run: from `failed`, one step on the rollback schedule
RECOVERS — lands in `ready` and executes exactly one action. -/
theorem demoRecoveryRun :
    boundedRun demoSystem SysState.failed (fun _ => SysObs.oRollback) 1
      = (SysState.ready, 1) := rfl

/-- Retry run: from `failed`, the deploy schedule DEFERS — deploy is not
licensed from the failure state, the state is held and no action
executes. -/
theorem demoRetryRun :
    boundedRun demoSystem SysState.failed (fun _ => SysObs.oDeploy) 1
      = (SysState.failed, 0) := rfl

/-- NO-SILENT-RETRY witness (mirror of `reinjection_differs`): controlled
recovery and uncontrolled retry are DIFFERENT runs over the actual
definitions — the failure state cannot silently re-execute the action
that failed. -/
theorem demo_recovery_differs_from_retry :
    boundedRun demoSystem SysState.failed (fun _ => SysObs.oRollback) 1 ≠
      boundedRun demoSystem SysState.failed (fun _ => SysObs.oDeploy) 1 := by
  rw [demoRecoveryRun, demoRetryRun]
  decide

/-- The deploy action is NOT licensed from the failure state — the failed
step cannot re-execute itself (the structural no-retry fact behind the
witness above). -/
theorem demo_deploy_not_licensed_from_failed :
    demoSystem.interpret SysState.failed SysObs.oDeploy = none := rfl

/-- A bounded run REACHING the bound: the hold schedule executes one
action per step, so the action count hits the budget exactly (the
budget is real, not slack). -/
theorem demo_run_reaches_bound :
    (boundedRun demoSystem SysState.ready (fun _ => SysObs.oHold) 5).2 = 5 := rfl

/-! ### Demo recovery discharge -/

/-- The demo's licensed one-step recovery path from `failed`:
`oRollback` is in the failure state's proposal vocabulary, licenses
`rollback`, and rollback's transition set reaches the invariant state
`ready`. -/
theorem demo_recovery_path :
    ∃ o, o ∈ demoSystem.proposals SysState.failed ∧
      ∃ a', demoSystem.interpret SysState.failed o = some a' ∧
        ∃ s'', s'' ∈ demoSystem.transition SysState.failed a' ∧
          demoSystem.invariant s'' :=
  ⟨SysObs.oRollback, by simp [demoProposals], SysAction.rollback, rfl,
    SysState.ready, by simp [demoTransition],
    by simp [demoInvariant, demoInvariantB]⟩

/-- Demo recovery discharge: every non-invariant state reachable through
an admitted action is `failed`, and `failed` carries the licensed
one-step recovery path (`demo_recovery_path`). -/
theorem demo_recoverable : Recoverable demoSystem := by
  intro s a s' hadm hmem hninv
  have hf : s' = SysState.failed := by
    cases s' with
    | ready => simp [demoInvariant, demoInvariantB] at hninv
    | deploying => simp [demoInvariant, demoInvariantB] at hninv
    | live => simp [demoInvariant, demoInvariantB] at hninv
    | failed => rfl
  subst hf
  cases s with
  | ready =>
    cases a with
    | hold => simp [demoTransition] at hmem
    | deploy => exact demo_recovery_path
    | rollback => simp [demoTransition] at hmem
  | deploying =>
    cases a with
    | hold => simp [demoTransition] at hmem
    | deploy => exact demo_recovery_path
    | rollback => simp [demoTransition] at hmem
  | live =>
    cases a <;> simp [demoTransition] at hmem
  | failed =>
    cases a with
    | hold => exact demo_recovery_path
    | deploy => simp [demoTransition] at hmem
    | rollback => simp [demoTransition] at hmem

/-- Demo invariance of bounded execution: from `ready`, five steps on the
hold schedule end in an invariant state — the generic theorem
instantiated with the schedule-restricted safety obligation (hold is
safe at every INVARIANT state; `failed` never occurs, because the run
starts invariant and stays invariant by the theorem itself). -/
theorem demo_boundedRun_invariant :
    demoSystem.invariant
      (boundedRun demoSystem SysState.ready (fun _ => SysObs.oHold) 5).1 := by
  refine boundedRun_invariant demoSystem SysState.ready _ 5 rfl ?_
  intro o ⟨t', _, heq⟩ s' hs' a hlic
  have he' : SysObs.oHold = o := heq
  subst he'
  cases s' with
  | failed => exact absurd hs' (by simp [demoInvariant, demoInvariantB])
  | ready =>
    simp only [demoInterpret, Option.some.injEq] at hlic
    subst hlic
    exact demo_hold_safe_invariant SysState.ready hs'
  | deploying =>
    simp only [demoInterpret, Option.some.injEq] at hlic
    subst hlic
    exact demo_hold_safe_invariant SysState.deploying hs'
  | live =>
    simp only [demoInterpret, Option.some.injEq] at hlic
    subst hlic
    exact demo_hold_safe_invariant SysState.live hs'

end TypedDecision
