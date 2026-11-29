import TypedDecision.Supervise.Exec

/-!
# Supervisory layer, part 4 (A5/A6): demo instantiation and witnesses

The demo face of the enforcement/execution stack, per
`docs/supervisory-enforcement-design.md` (decisions E1–E8) and the A6
executor slice (docs/a6-execution-design.md). Since A6-D2 relocated the
`enforce`-family generics INTO `Exec.lean` (which this module imports —
`Enforce` imports `Exec`, no cycle), this module keeps exactly the demo
instantiation and the demo witnesses.

The gap A5 closed, verified on the pre-A5 HEAD: `supervise` was
definitionally `D.interpret`, `gatedInterpret` consulted the gate but
never `SafeAction`, and `safe_actions_only` proved only ADMISSIBILITY —
so `ready + oDeploy` (interpretable, admissible, and UNSAFE: a failure
successor violates the invariant) executed on every path, and the
executor bypassed the supervisor entirely. A6 then removed the
documented executor bypass itself (A6-D1): the legacy raw `runStep` /
`boundedRun` (and the `safeRun` name) are RETIRED — `runStep` and
`boundedRun` in Exec.lean now consume the A5 pipeline (`enforce`:
verdict dispatch → `gatedInterpret` → checker), and the surviving
run-level invariance is the enforcement theorem with NO schedule-safety
hypothesis (the raw-path `ScheduleSafe`-hypothesized invariance is
retired with it). The before/after contrast survives WITHOUT the raw
executor, restated at the `pick` level (`demo_unsafe_pick_lands_deploying`
+ `demo_deploy_failure_successor`).

Standing boundaries (D3/D6, unchanged): `Response.probs` is never a
transition kernel; no probabilities over successors; theorems are about
the DECLARED model, not the world.
-/

namespace TypedDecision

/-! ## The demo instantiation (E2 discharge) -/

/-- Demo checker: the A2 Bool mirror with the iff-bridge as soundness —
no new demo predicate is written; the single-source discipline
(trace = export = theorems) is inherited from A2. The iff also makes
the demo checker COMPLETE: demo rejection is provably non-safety. -/
def demoSafetyChecker : SafetyChecker demoSystem where
  check := demoSafeB
  sound := fun s a h => (demoSafe_iff s a).mp h

/-- DECISIVE witness: `ready + oDeploy` under a decided gate is
REJECTED — the gate decided, `interpret` licenses deploy, deploy is
admissible, and the checker refuses it (a failure successor violates
the invariant, `demo_deploy_not_safe_ready`). -/
theorem demo_enforce_rejects_unsafe_deploy :
    enforce demoSystem demoSafetyChecker SysState.ready SysObs.oDeploy (some 0)
      = .rejected SysAction.deploy := rfl

/-- A REAL calibration gate composed in front: tau = 0 decides at its
own loop (the canonical `binLoopResponse` at loop 0 over the zero
readout). The pinned demo calibration the unified executor and the
frozen `exec_*` vectors compute their verdicts through (A6-D7). -/
def demoCalib : Calib := ⟨QType.choice, 0, 0, by decide⟩
def demoReadout : Readout :=
  ⟨(fun _ _ => 0), (fun _ _ => by decide)⟩
def demoLR : LoopResponse :=
  binLoopResponse demoReadout (fun _ => 0) 0 0 QType.choice

theorem demo_gateLoop_decides : (gateLoop demoCalib demoLR).isSome := rfl

/-- The demo gate: the REAL `gateLoop` on the pinned calibration above —
the one gate every demo run witness and every re-derived frozen `exec_*`
key computes its verdicts through (A6-D7). -/
def demoGate : SysObs → Decision := fun _ => gateLoop demoCalib demoLR

/-- An ALWAYS-ABSTAINING gate (below-tau uncertainty at scale). -/
def demoGateNone : SysObs → Decision := fun _ => (none : Decision)

/-- The decisive case through `enforceGated` with the REAL `gateLoop`
composed in front. -/
theorem demo_enforce_rejects_unsafe_deploy_gated :
    enforceGated demoSystem demoSafetyChecker demoGate
      SysState.ready SysObs.oDeploy
      = .rejected SysAction.deploy := rfl

/-- Junk under a decided gate defers (uncertainty, not refusal). -/
theorem demo_enforce_defers_junk :
    enforce demoSystem demoSafetyChecker SysState.ready SysObs.oJunk (some 0)
      = .deferred := rfl

/-- Concrete rfl-witness through `toOption`: the rejected proposal
yields no action. -/
theorem demo_enforce_toOption_deploy :
    (enforce demoSystem demoSafetyChecker SysState.ready SysObs.oDeploy (some 0)).toOption
      = none := rfl

/-- Safe-executed witness: hold under a decided gate is authorized —
the authorized ACTION travels through `toOption` (the payload itself is
sealed: the demo mints no `AuthorizedAction`, the pipeline does). -/
theorem demo_enforce_toOption_hold :
    (enforce demoSystem demoSafetyChecker SysState.ready SysObs.oHold (some 0)).toOption
      = some SysAction.hold := rfl

/-! ## The before/after contrast, restated at the `pick` level (A6-D1) -/

/-- The unenforced head resolution (the BEFORE of the contrast, at the
`pick` level after the raw executor's retirement): `deploying` — the
invariant-safe head; `failed` is the SECOND successor of the same
action. The refusal of the same proposal by `enforce`
(`demo_enforce_rejects_unsafe_deploy`) is warranted by the FAILURE
successor in the modeled relation (`demo_failure_outcome_reachable`),
not by the head — `SafeAction` quantifies over ALL successors. -/
theorem demo_unsafe_pick_lands_deploying :
    pick demoSystem SysState.ready SysAction.deploy = SysState.deploying := rfl

/-- The failure successor is real: `failed` is in the modeled relation
for deploy from `ready` (the ground for the refusal). -/
theorem demo_deploy_failure_successor :
    SysState.failed ∈ demoSystem.transition SysState.ready SysAction.deploy := by
  simp [demoTransition]

/-! ## Demo schedules (A6-D3): step-indexed, state-dependent, every
element carrying its constructive membership proof -/

/-- The constant hold schedule. -/
def demoHoldSched : (step : Nat) → (s : SysState) → ScheduledObs demoSystem s :=
  fun _ s => ⟨SysObs.oHold, by simp [demoProposals]⟩

/-- The constant rollback schedule. -/
def demoRollbackSched : (step : Nat) → (s : SysState) → ScheduledObs demoSystem s :=
  fun _ s => ⟨SysObs.oRollback, by simp [demoProposals]⟩

/-- The constant deploy schedule. -/
def demoDeploySched : (step : Nat) → (s : SysState) → ScheduledObs demoSystem s :=
  fun _ s => ⟨SysObs.oDeploy, by simp [demoProposals]⟩

/-- The MIXED schedule: deploy@0, hold@1, junk@2+ — one schedule
exercising all three enforcement arms AND the step indexing (the A5
step-indexed mixed schedule, representable unchanged under the
state-dependent type). -/
def demoMixedSched : (step : Nat) → (s : SysState) → ScheduledObs demoSystem s
  | 0, _ => ⟨SysObs.oDeploy, by simp [demoProposals]⟩
  | 1, _ => ⟨SysObs.oHold, by simp [demoProposals]⟩
  | _, _ => ⟨SysObs.oJunk, by simp [demoProposals]⟩

/-! ## Demo run witnesses (renamed `safeRun` spellings, identical
bodies — A6-D1 [v2], judge P1-4) -/

/-- Recovery run: from `failed`, one step on the rollback schedule
RECOVERS — lands in `ready` and executes exactly one action. -/
theorem demoRecoveryRun :
    boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoRollbackSched 1
      = SafeRunResult.mk SysState.ready 1 0 0 := rfl

/-- Retry run: from `failed`, the deploy schedule DEFERS — deploy is not
licensed from the failure state, the state is held and no action
executes (the counter records the deferral). -/
theorem demoRetryRun :
    boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoDeploySched 1
      = SafeRunResult.mk SysState.failed 0 1 0 := rfl

/-- NO-SILENT-RETRY witness (mirror of `reinjection_differs`): controlled
recovery and uncontrolled retry are DIFFERENT runs over the actual
definitions — the failure state cannot silently re-execute the action
that failed. -/
theorem demo_recovery_differs_from_retry :
    boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoRollbackSched 1
      ≠ boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoDeploySched 1 := by
  rw [demoRecoveryRun, demoRetryRun]
  simp

/-- A bounded run REACHING the bound: the hold schedule executes one
action per step, so the executed count hits the budget exactly (the
budget is real, not slack). -/
theorem demo_run_reaches_bound :
    (boundedRun demoSystem demoSafetyChecker demoGate
      SysState.ready demoHoldSched 5).executed = 5 := rfl

/-- AFTER (the enforced run): three steps on the all-deploy schedule —
EVERY step rejected, nothing executes, the state is held at `ready`.
The counter distinguishes this from a deferring run (`deferred = 0`). -/
theorem demo_boundedRun_deploy_holds :
    boundedRun demoSystem demoSafetyChecker demoGate SysState.ready
        demoDeploySched 3
      = SafeRunResult.mk SysState.ready 0 0 3 := rfl

/-- The non-vacuous counterpart: the enforced run on the all-hold
schedule EXECUTES every step (budget reached, zero deferrals, zero
rejections) — a boundedRun that ignored `enforce` and always held would
fail this witness. -/
theorem demo_boundedRun_hold_executes :
    boundedRun demoSystem demoSafetyChecker demoGate SysState.ready
        demoHoldSched 3
      = SafeRunResult.mk SysState.ready 3 0 0 := rfl

/-- MIXED-schedule run: rejected, authorized, deferred — one run
exercising ALL THREE arms of `safeRunCons` AND the step-indexing (the
schedule varies by step; a run that always read `schedule 0` would
reject twice and defer once instead of `[1, 1, 1]`). -/
theorem demo_boundedRun_mixed :
    boundedRun demoSystem demoSafetyChecker demoGate SysState.ready
        demoMixedSched 3
      = SafeRunResult.mk SysState.ready 1 1 1 := rfl

/-- ALL-DEFER run: the deferred arm at budget scale (the gate abstains
on every step — below-tau uncertainty, not refusal). -/
theorem demo_boundedRun_all_defer :
    boundedRun demoSystem demoSafetyChecker demoGateNone SysState.ready
        demoDeploySched 3
      = SafeRunResult.mk SysState.ready 0 3 0 := rfl

/-- Demo invariance of bounded execution (RE-DERIVED, A6-D1 [v2] /
judge P2-1): from `ready` (the named obligation `demo_ready_invariant`,
A6-D5), five steps on the hold schedule end in an invariant state —
the ENFORCEMENT theorem instantiated; no schedule-safety hypothesis,
no positional `rfl`. -/
theorem demo_boundedRun_invariant :
    demoSystem.invariant
      (boundedRun demoSystem demoSafetyChecker demoGate
        SysState.ready demoHoldSched 5).state :=
  boundedRun_invariant demoSystem demoSafetyChecker demoGate SysState.ready
    demoHoldSched 5 demo_ready_invariant

/-! ## Executor witnesses on the state-CHANGING safe step -/

/-- EXECUTOR witness on a state-CHANGING safe transition: rollback from
`failed` is licensed, safe (`demoSafeB failed rollback` — the single
successor `ready` preserves the invariant), and the REAL pipeline
authorizes it; the step really moves the state (`ready`, not a stutter)
— a broken `execStep` that ignored `pick` would fail this witness. The
authorized object is the pipeline's OWN output (`enforce_authorized_forward`),
never demo-minted (the constructor is sealed in Exec.lean). -/
theorem demo_execStep_changes_state :
    ∃ x : AuthorizedAction demoSystem SysState.failed,
      execStep demoSystem SysState.failed x = (SysState.ready, 1) := by
  have hx := enforce_authorized_forward demoSystem demoSafetyChecker
    SysState.failed SysObs.oRollback 0 SysAction.rollback rfl rfl
  rcases hx with ⟨x, _, hxact⟩
  refine ⟨x, ?_⟩
  show (pick demoSystem SysState.failed x.action, 1) = (SysState.ready, 1)
  rw [hxact]
  rfl

theorem demo_execStep_recovery_explicit :
    (enforce demoSystem demoSafetyChecker SysState.failed SysObs.oRollback
        (demoGate SysObs.oRollback)).toOption
      = some SysAction.rollback := rfl

/-! ## Relation witnesses (A6-D4): the demo's steps ARE derivations -/

/-- EXEC non-vacuity (A6-D4 [v2], judge P3-4): the DIRECT one-step
`oRollback` derivation from `failed` — rollback is in the proposal
vocabulary, the REAL `demoGate` decides, `gatedInterpret` licenses the
action, the check passes, and `ready` is a real successor. No
dependency on the recovery slice. -/
theorem demo_supstep_rollback :
    SupStep demoSystem demoSafetyChecker demoGate SysState.failed
      SysObs.oRollback SysState.ready := by
  refine SupStep.exec _ SysAction.rollback (by simp [demoProposals]) ?_ ?_ _ ?_
  · rfl
  · rfl
  · simp [demoTransition]

/-- HOLD non-vacuity: `oDeploy` from `failed` under the REAL `demoGate`
holds the state — the gate decides, but `interpret` does not license
deploy from the failure state, so the relation admits no step. -/
theorem demo_supstep_hold_unlicensed :
    SupStep demoSystem demoSafetyChecker demoGate SysState.failed
      SysObs.oDeploy SysState.failed := by
  refine SupStep.hold _ (by simp [demoProposals]) ?_
  have hn : gatedInterpret demoSystem SysState.failed
      (SysObs.oDeploy, demoGate SysObs.oDeploy) = none := rfl
  intro hex
  obtain ⟨a, h1, -⟩ := hex
  rw [hn] at h1
  simp at h1

/-- The recovery run IS a one-step trace derivation: the generic
correspondence instantiated on the demo's rollback schedule. -/
theorem demo_suptrace_recovery :
    SupTrace demoSystem demoSafetyChecker demoGate SysState.failed 1
      (boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoRollbackSched 1).state :=
  boundedRun_is_SupTrace demoSystem demoSafetyChecker demoGate
    SysState.failed demoRollbackSched 1

/-! ## The recovery policy (A6-D6): demo instance and witnesses -/

/-- The demo recovery policy: the Bool invariant mirror is the demo's OWN
(`demoInvariantB`, iff-bridged by `demoSystem_invariantB`); the policy
nominates `oRollback` at the failure state and NOTHING at invariant
states. Execution stays behind the supervised pipeline — the policy only
nominates. -/
def demoRecoveryPolicy :
    RecoveryPolicy demoSystem demoSafetyChecker demoInvariantB where
  inv_iff := fun s => demoSystem_invariantB s
  pick := fun s =>
    match s with
    | SysState.failed => some ⟨SysObs.oRollback, by simp [demoProposals]⟩
    | _ => none

/-- PROGRESS: from every NON-invariant state (the Recoverable-reachable
ones) the policy returns a nomination, and the nomination is licensed
and check-passing — the named demo chain of A6-D6 (`interpret failed
oRollback = some rollback`, `demoSafeB failed rollback = true`).
SCOPE (judge P1-2, #41 closure round): this is a DEMO-COMPLETE fact —
the demo has exactly one non-invariant state (`failed`), and `Recoverable`
covers it, so the collapse of ¬invariant with Recoverable is a demo
fact, NOT a generic claim (a policy may abstain at an unrecoverable
non-invariant state; the generic constructive content lives in
`recoveryPolicy_witnesses` and `recoveryPolicy_terminates_bounded`). -/
theorem demo_policy_progress (s : SysState) (hninv : ¬ demoSystem.invariant s) :
    ∃ so, demoRecoveryPolicy.pick s = some so
      ∧ ∃ a, demoSystem.interpret s so.obs = some a
        ∧ demoSafetyChecker.check s a = true := by
  cases s with
  | ready => simp [demoInvariant, demoInvariantB] at hninv
  | deploying => simp [demoInvariant, demoInvariantB] at hninv
  | live => simp [demoInvariant, demoInvariantB] at hninv
  | failed =>
    refine ⟨⟨SysObs.oRollback, by simp [demoProposals]⟩, rfl,
      ⟨SysAction.rollback, rfl, rfl⟩⟩

/-- PRECISION: the policy nominates NOTHING at an invariant state — no
spurious recovery actions (the mirror of progress). -/
theorem demo_policy_none_at_invariant (s : SysState) (h : demoSystem.invariant s) :
    demoRecoveryPolicy.pick s = none := by
  cases s with
  | ready => rfl
  | deploying => rfl
  | live => rfl
  | failed => simp [demoInvariant, demoInvariantB] at h

/-- SOUNDNESS MIRROR (the `safeCheck` pattern, demo-complete): the policy
NEVER nominates a proposal whose interpretation fails the checker. -/
theorem demo_policy_sound (s : SysState) (so : ScheduledObs demoSystem s)
    (hpick : demoRecoveryPolicy.pick s = some so) :
    ∃ a, demoSystem.interpret s so.obs = some a
      ∧ demoSafetyChecker.check s a = true := by
  cases s with
  | ready => simp [demoRecoveryPolicy] at hpick
  | deploying => simp [demoRecoveryPolicy] at hpick
  | live => simp [demoRecoveryPolicy] at hpick
  | failed =>
    have hred : demoRecoveryPolicy.pick SysState.failed
        = some (ScheduledObs.mk SysObs.oRollback
          (by simp [demoProposals])) := rfl
    rw [hred] at hpick
    injection hpick with h1
    have hobs : so.obs = SysObs.oRollback :=
      (congrArg ScheduledObs.obs h1).symm
    rw [hobs]
    exact ⟨SysAction.rollback, rfl, rfl⟩

/-- The policy schedule's total face: the policy's nomination at
`failed`, hold elsewhere (hold is licensed and safe at every invariant
demo state). -/
def demoPolicySched : (step : Nat) → (s : SysState) → ScheduledObs demoSystem s
  | _, SysState.failed => ⟨SysObs.oRollback, by simp [demoProposals]⟩
  | _, s => ⟨SysObs.oHold, by simp [demoProposals]⟩

/-- SINGLE-SOURCE: the schedule IS the policy — at the failure state the
run consumes exactly the policy's nomination (not a parallel
definition). -/
theorem demo_policy_sched_agrees :
    demoRecoveryPolicy.pick SysState.failed
      = some (demoPolicySched 0 SysState.failed) := rfl

/-- TERMINATION HYPOTHESIS on the REAL gate: `demoGate` decides on the
pinned A5 calibration and the pipeline AUTHORIZES the nomination — the
hypothesis the generic termination core
(`recoveryPolicy_authorization_executes`) needs, discharged on the real
gate (the authorized object is the pipeline's own, never demo-minted). -/
theorem demo_policy_gate_authorizes :
    ∃ x : AuthorizedAction demoSystem SysState.failed,
      enforce demoSystem demoSafetyChecker SysState.failed
          SysObs.oRollback (demoGate SysObs.oRollback) = .authorized x
      ∧ x.action = SysAction.rollback := by
  have h2 := demo_execStep_recovery_explicit
  cases hh : enforce demoSystem demoSafetyChecker SysState.failed
      SysObs.oRollback (demoGate SysObs.oRollback) with
  | authorized x =>
    refine ⟨x, rfl, ?_⟩
    rw [hh] at h2
    simp only [SupervisedOutcome.toOption] at h2
    exact Option.some.inj h2
  | deferred =>
    rw [hh] at h2
    simp only [SupervisedOutcome.toOption] at h2
    exact absurd h2 (by simp)
  | rejected a =>
    rw [hh] at h2
    simp only [SupervisedOutcome.toOption] at h2
    exact absurd h2 (by simp)

/-- TERMINATION (A6-D6): the one-step bounded run on the POLICY schedule
from the failure state ends in the invariant `ready` with `executed = 1`
— via the generic authorization core
(`recoveryPolicy_authorization_executes`) and the 1-step run/entry
agreement (`boundedRun_one_eq_runStep`), NOT a positional `rfl`. -/
theorem demo_policy_terminates :
    (boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoPolicySched 1).executed = 1
      ∧ demoSystem.invariant
          (boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
            demoPolicySched 1).state := by
  rw [boundedRun_one_eq_runStep]
  obtain ⟨x, hauth, _⟩ := demo_policy_gate_authorizes
  have hcore := recoveryPolicy_authorization_executes demoSystem
    demoSafetyChecker demoGate SysState.failed
    (demoPolicySched 0 SysState.failed) x hauth
  exact ⟨hcore.1, hcore.2.2⟩

/-- The demo policy schedule IS the generic combinator over the hold
fallback (`policySchedule demoRecoveryPolicy demoHoldSched`, Exec.lean):
at the failure state the nomination speaks, at the invariant states the
policy abstains and the fallback holds — the `Option`-vs-total gap is
bridged by a NAMED per-point equation, not prose (judge P2-4, closure
round). -/
theorem demo_policy_sched_via_combinator (k : Nat) (s : SysState) :
    demoPolicySched k s
      = policySchedule demoRecoveryPolicy demoHoldSched k s := by
  cases s <;>
    simp [demoPolicySched, demoRecoveryPolicy, policySchedule, demoHoldSched]

/-- GENERIC discharge of the multi-step termination core on the REAL
demo gate: EVERY budget `t ≥ 1` from the failure state ends in an
invariant state — the rollback step recovers, every later step is
enforcement-preserved (the executable face of
`recoveryPolicy_terminates_bounded`; the one-step `demo_policy_terminates`
is its `t = 1` instance). -/
theorem demo_policy_terminates_bounded (t : Nat) (ht : 0 < t) :
    demoSystem.invariant
      (boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoPolicySched t).state := by
  obtain ⟨x, hauth, _⟩ := demo_policy_gate_authorizes
  exact recoveryPolicy_terminates_bounded demoSystem demoSafetyChecker demoGate
    SysState.failed demoPolicySched (demoPolicySched 0 SysState.failed) x rfl
    hauth t ht

/-- BRIDGE (the executable twin of A4's property): from a non-invariant
state reachable through an admitted action, the POLICY's nomination IS
the `∃ o` of the `Recoverable` conclusion — via the generic witness core
(`recoveryPolicy_witnesses`), discharging A4's property from the
executable side; no parallel recovery facts. -/
theorem demo_policy_witnesses_recoverable (s : SysState) (a : SysAction)
    (s' : SysState) (_hadm : demoSystem.admissible s a)
    (_hmem : s' ∈ demoSystem.transition s a)
    (hninv : ¬ demoSystem.invariant s') :
    ∃ o, o ∈ demoSystem.proposals s' ∧ ∃ a', demoSystem.interpret s' o = some a' ∧
      ∃ s'', s'' ∈ demoSystem.transition s' a' ∧ demoSystem.invariant s'' := by
  have hf : s' = SysState.failed := by
    cases s' with
    | ready => simp [demoInvariant, demoInvariantB] at hninv
    | deploying => simp [demoInvariant, demoInvariantB] at hninv
    | live => simp [demoInvariant, demoInvariantB] at hninv
    | failed => rfl
  subst hf
  exact recoveryPolicy_witnesses demoSystem demoSafetyChecker demoInvariantB
    demoRecoveryPolicy SysState.failed (demoPolicySched 0 SysState.failed)
    demo_policy_sched_agrees SysAction.rollback rfl rfl

/-! ## Checker-rejection discriminator on the recovery path (judge P2-6,
#41 closure round) -/

/-- A checker that declines EXACTLY the recovery rollback (at `failed`)
and inherits the demo verdict everywhere else — soundness is inherited
from `demoSafe_iff`: wherever it certifies, the demo checker certifies
too. With this checker the recovery nomination is REFUSED while the
gate still decides. -/
def demoRejectRollbackChk : SafetyChecker demoSystem where
  check s a :=
    match s, a with
    | SysState.failed, SysAction.rollback => false
    | _, _ => demoSafeB s a
  sound := by
    intro s a h
    cases s with
    | failed =>
      cases a with
      | hold => exact (demoSafe_iff _ _).mp h
      | deploy => exact (demoSafe_iff _ _).mp h
      | rollback => exact absurd h (by simp)
    | ready =>
      cases a with
      | hold => exact (demoSafe_iff _ _).mp h
      | deploy => exact (demoSafe_iff _ _).mp h
      | rollback => exact (demoSafe_iff _ _).mp h
    | deploying =>
      cases a with
      | hold => exact (demoSafe_iff _ _).mp h
      | deploy => exact (demoSafe_iff _ _).mp h
      | rollback => exact (demoSafe_iff _ _).mp h
    | live =>
      cases a with
      | hold => exact (demoSafe_iff _ _).mp h
      | deploy => exact (demoSafe_iff _ _).mp h
      | rollback => exact (demoSafe_iff _ _).mp h

/-- The symmetric discriminator: the REAL gate still AUTHORIZES the
nomination (the verdict is decided), yet the run REJECTS — one step,
state held, `rejected = 1`. A checker refusal on the recovery path is
caused by the CHECKER, not the gate and not the state (the mirror of
the `exec_policy_run_defer_gate` gate-isolating case). -/
theorem demo_policy_rejected_by_checker :
    (boundedRun demoSystem demoRejectRollbackChk demoGate SysState.failed
        demoPolicySched 1)
      = SafeRunResult.mk SysState.failed 0 0 1 := by
  rw [boundedRun_one_eq_runStep]
  simp only [runStep, safeRunCons]
  have hobs : (demoPolicySched 0 SysState.failed).obs = SysObs.oRollback := rfl
  rw [hobs]
  have hr : enforce demoSystem demoRejectRollbackChk SysState.failed
      SysObs.oRollback (demoGate SysObs.oRollback)
      = .rejected SysAction.rollback := rfl
  simp [hr]

end TypedDecision
