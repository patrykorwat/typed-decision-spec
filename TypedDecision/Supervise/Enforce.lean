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

end TypedDecision
