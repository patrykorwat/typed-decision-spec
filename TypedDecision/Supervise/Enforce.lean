import TypedDecision.Supervise.Exec

/-!
# Supervisory layer, part 4 (A5): active safety enforcement

Implements the #40 slice over the A2 domain and the A3/A4 safety and
execution layers, per `docs/supervisory-enforcement-design.md`
(decisions E1–E8; the note was judge-audited before this code existed).
The gap it closes, verified on the pre-A5 HEAD: `supervise` is
definitionally `D.interpret`, `gatedInterpret` consults the gate but
never `SafeAction`, and `safe_actions_only` proved only ADMISSIBILITY —
so `ready + oDeploy` (interpretable, admissible, and UNSAFE: a failure
successor violates the invariant) executed on every path, and the
executor (`runStep`) bypassed the supervisor entirely.

Four notions now split explicitly:

* admissible — the declared policy (`D.admissible`, unchanged);
* `SafeAction` — every modeled successor preserves the invariant
  (A2, unchanged);
* `AuthorizedAction` — gate-decided AND interpreted AND check-passed,
  with a SEALED constructor (private `mk`): the object carries its full
  evidence chain (observation, decision payload, action, interpretation
  proof, `SafeAction` proof) and cannot be minted outside this module;
* the three-way `SupervisedOutcome`: `authorized` / `deferred` /
  `rejected` — deferral is UNCERTAINTY (gate abstention or an
  uninterpretable proposal), rejection is SAFETY-REFUSED (a decided,
  licensed proposal the checker declined to certify; with the demo's
  complete checker — `demoSafe_iff` is an iff — refusal is provably
  `¬ SafeAction`).

The runtime pipeline is ONE function (`enforce`: verdict dispatch
through the frozen `gatedInterpret` bridge → interpretation → check;
`enforceGated` composes the gate in front). The legacy `supervise`,
`runStep`, `boundedRun` stay frozen-pinned with their documented
bypass; the enforced path is `execStep` (consumes ONLY an
`AuthorizedAction` — no raw-proposal signature exists) and `safeRun`.
The point of the slice is `safeRun_invariant`: from an invariant state,
an enforced run ends in an invariant state under ANY schedule — no
`ScheduleSafe` hypothesis (contrast `boundedRun_invariant`), because
enforcement itself blocks or defers every unsafe step.

Standing boundaries (D3/D6, unchanged): `Response.probs` is never a
transition kernel; no probabilities over successors; theorems are about
the DECLARED model, not the world.
-/

namespace TypedDecision

/-! ## The safety checker (E2) -/

/-- A per-instance Bool safety checker with its SOUNDNESS obligation.
`SafeAction D s a` is `Prop`-valued over a nondeterministic relation and
not computable in general, so the checker is a separate structure the
instantiation must supply with the proof that its Bool verdict is
sound. Soundness only: a checker may refuse to certify a safe action
(declining is not a safety claim); the demo checker is additionally
complete (`demoSafe_iff` is an iff). -/
structure SafetyChecker (D : DecisionSystem) where
  check : D.State → D.Action → Bool
  sound : ∀ s a, check s a = true → SafeAction D s a

/-! ## The authorized action (E3) -/

/-- The object the enforced executor accepts: TYPED by the state it was
authorized in and carrying its full evidence chain. The constructor is
PRIVATE — no external module can mint one from a bare action or a
hand-proved `SafeAction`; the only public minter is `enforce`, which
requires a decided verdict, a licensed interpretation, and a passing
check. Scope note: this certifies gate-passage AT THE KERNEL (a decided
verdict was consumed), not statistical calibration of the gate —
calibration provenance is enforced at the call-site, where the verdict
is computed by the real `gateLoop`. -/
structure AuthorizedAction (D : DecisionSystem) (s : D.State) where
  private mk ::
    obs : D.Observation
    decision : Nat
    action : D.Action
    interpreted : D.interpret s obs = some action
    safe : SafeAction D s action

/-! ## The three-way supervised outcome (E1) -/

/-- The supervised outcome is THREE-way, not a two-way `Option`:
`authorized x` — execute (evidence carried); `deferred` — UNCERTAINTY
(gate abstention: below τ, wrong loop, no calibration record; or an
uninterpretable proposal); `rejected a` — SAFETY-REFUSED: the gate
decided and `interpret` licensed `a`, but the checker declined to
certify it. With a soundness-only checker rejection means "uncertified";
it means provably `¬ SafeAction D s a` whenever the checker is also
complete (as the demo's is). Conflating deferral with rejection would
hide the difference between "not sure" and "known unsafe". -/
inductive SupervisedOutcome (D : DecisionSystem) (s : D.State) where
  | authorized : AuthorizedAction D s → SupervisedOutcome D s
  | deferred : SupervisedOutcome D s
  | rejected : (a : D.Action) → SupervisedOutcome D s

/-- Option-shaped view of an outcome: the action exactly when one was
authorized. The concrete rfl-witnesses below pin the projection against
`enforce` on demo ground terms. -/
def SupervisedOutcome.toOption {D : DecisionSystem} {s : D.State}
    (o : SupervisedOutcome D s) : Option D.Action :=
  match o with
  | .authorized x => some x.action
  | .deferred => none
  | .rejected _ => none

/-! ## The enforcement pipeline (E4) -/

/-- The enforcement kernel: verdict dispatch → interpretation → check,
composed in ONE function. The dispatch consumes the gate's `Decision`
verdict (the D2 bridge shape); on a decided verdict it consults the
interpretation map, and only a licensed action with a passing check is
authorized — with the check equation bound dependently (`match hC : …`)
so the authorized payload carries the check evidence. -/
def enforce (D : DecisionSystem) (chk : SafetyChecker D) (s : D.State)
    (o : D.Observation) (v : Decision) : SupervisedOutcome D s :=
  match v with
  | none => .deferred
  | some n =>
    match hI : D.interpret s o with
    | none => .deferred
    | some a =>
      match hC : chk.check s a with
      | true => .authorized ⟨o, n, a, hI, chk.sound s a hC⟩
      | false => .rejected a

/-- Single top-level entry: gate → interpret → check in ONE call. The
gate is injected as a function (the layer is gate-family agnostic, D2);
demo call-sites pass the real `gateLoop` on a pinned calibration. -/
def enforceGated (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) (o : D.Observation) :
    SupervisedOutcome D s :=
  enforce D chk s o (gate o)

/-! ### Behavioral theorems (E5) -/

/-- On gate abstention the outcome is deferral (uncertainty). -/
theorem enforce_deferred_on_abstention (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) (o : D.Observation) :
    enforce D chk s o none = .deferred := rfl

/-- An uninterpretable proposal defers even under a decided gate — the
D2 refusal propagates as uncertainty, never as safety evidence. -/
theorem enforce_deferred_on_unlicensed (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) (o : D.Observation) (n : Nat)
    (h : D.interpret s o = none) :
    enforce D chk s o (some n) = .deferred := by
  unfold enforce
  split
  · rfl
  · split
    · rfl
    · next a hI' => exact absurd hI' (by rw [h]; simp)

/-- SPEC of the authorized branch: if the outcome authorizes `x`, the
verdict was decided, the interpretation licensed exactly `x.action`,
and the check passed. Pins the dispatch itself, not just the payload. -/
theorem enforce_authorized_spec (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) (o : D.Observation) (v : Decision)
    (x : AuthorizedAction D s)
    (h : enforce D chk s o v = .authorized x) :
    v.isSome ∧ D.interpret s o = some x.action ∧ chk.check s x.action = true := by
  cases v with
  | none =>
    have h2 : SupervisedOutcome.deferred (D := D) (s := s)
        = SupervisedOutcome.authorized x := h
    exact absurd h2 (by simp)
  | some n =>
    unfold enforce at h
    split at h
    · simp at h
    · split at h
      · simp at h
      · next a hI' =>
        split at h
        · next hC' =>
          injection h with h2
          subst h2
          exact ⟨rfl, hI', hC'⟩
        · simp at h

/-- A decided, licensed, UNSAFE proposal is REJECTED — soundness alone
suffices (no completeness needed): a passing check would contradict the
unsafety hypothesis, so the check must refuse. -/
theorem enforce_rejects_unsafe (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) (o : D.Observation) (n : Nat) (a : D.Action)
    (hI : D.interpret s o = some a) (huns : ¬ SafeAction D s a) :
    enforce D chk s o (some n) = .rejected a := by
  unfold enforce
  split
  · simp_all
  · split
    · next hI' => exact absurd hI' (by rw [hI]; simp)
    · next a' hI' =>
      have ha : a = a' := Option.some.inj (hI.symm.trans hI')
      subst ha
      split
      · next hC => exact absurd (chk.sound s a hC) huns
      · rfl

/-- The authorized branch agrees with the gated bridge: the authorized
action IS the one `gatedInterpret` licensed (general propositional form;
concrete rfl-witnesses below pin it on demo ground terms). -/
theorem enforce_authorized_matches_gated (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) (o : D.Observation) (v : Decision) (x : AuthorizedAction D s)
    (h : enforce D chk s o v = .authorized x) :
    gatedInterpret D s (o, v) = some x.action := by
  cases v with
  | none =>
    have h2 : SupervisedOutcome.deferred (D := D) (s := s)
        = SupervisedOutcome.authorized x := h
    exact absurd h2 (by simp)
  | some n =>
    unfold enforce at h
    split at h
    · simp at h
    · split at h
      · simp at h
      · next a hI' =>
        split at h
        · next hC' =>
          injection h with h2
          subst h2
          show gatedInterpret D s (o, some n) = some a
          rw [gated_on_decided, hI']
        · simp at h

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

/-- The decisive case through `enforceGated` (gate composed in front). -/
theorem demo_enforce_rejects_unsafe_deploy_gated :
    enforceGated demoSystem demoSafetyChecker
      (fun _ => (some 0 : Decision)) SysState.ready SysObs.oDeploy
      = .rejected SysAction.deploy := rfl

/-- Safe-executed witness: hold under a decided gate is authorized —
the payload carries the full evidence chain. -/
theorem demo_enforce_authorizes_hold :
    enforce demoSystem demoSafetyChecker SysState.ready SysObs.oHold (some 0)
      = .authorized ⟨SysObs.oHold, 0, SysAction.hold, rfl,
          demoSafetyChecker.sound _ _ rfl⟩ := rfl

/-- Junk under a decided gate defers (uncertainty, not refusal). -/
theorem demo_enforce_defers_junk :
    enforce demoSystem demoSafetyChecker SysState.ready SysObs.oJunk (some 0)
      = .deferred := rfl

/-- Concrete rfl-witness through `toOption`: the rejected proposal
yields no action. -/
theorem demo_enforce_toOption_deploy :
    (enforce demoSystem demoSafetyChecker SysState.ready SysObs.oDeploy (some 0)).toOption
      = none := rfl

/-- Concrete rfl-witness through `toOption`: the authorized action
travels. -/
theorem demo_enforce_toOption_hold :
    (enforce demoSystem demoSafetyChecker SysState.ready SysObs.oHold (some 0)).toOption
      = some SysAction.hold := rfl

/-! ## The enforced executor (E6) -/

/-- Structured run result: deferral and rejection stay OBSERVABLE in
the run record — a no-op `safeRun` cannot masquerade as a rejecting one
(the counters are exported and mirrored separately). -/
structure SafeRunResult (D : DecisionSystem) where
  state : D.State
  executed : Nat
  deferred : Nat
  rejected : Nat

/-- One enforced step: the ONLY way to execute is through an authorized
object — the signature has no raw-proposal form, and the authorization
is state-typed, so an object minted at another state does not fit. -/
def execStep (D : DecisionSystem) (s : D.State) (x : AuthorizedAction D s) :
    D.State × Nat :=
  (pick D s x.action, 1)

/-- The pick contract: for an AUTHORIZED action the D4 obligation makes
the empty-successor stutter unreachable (`x.safe.1` is admissibility,
so `D.admitted_transition_nonempty` applies and `pick_mem` puts the
resolved state INSIDE the modeled successor set) — the executed
transition is real, never a dead-end stutter. The step's successor
preserves the invariant by the authorized payload's own evidence. -/
theorem execStep_invariant (D : DecisionSystem) (s : D.State)
    (x : AuthorizedAction D s) (_hinv : D.invariant s) :
    D.invariant (execStep D s x).1 :=
  all_successors_safe D s x.action x.safe _ (pick_mem D s x.action x.safe.1)

/-- One run step: dispatches the enforcement outcome of observation `o`
under verdict `v` onto the accumulated run record `r`. An authorized
step executes through `pick` (executed + 1); a deferred or rejected
step holds the state and counts in its OWN counter. -/
def safeRunCons (D : DecisionSystem) (chk : SafetyChecker D)
    (r : SafeRunResult D) (o : D.Observation) (v : Decision) : SafeRunResult D :=
  match enforce D chk r.state o v with
  | .authorized x =>
    SafeRunResult.mk (execStep D r.state x).1 (r.executed + 1) r.deferred r.rejected
  | .deferred =>
    SafeRunResult.mk r.state r.executed (r.deferred + 1) r.rejected
  | .rejected _ =>
    SafeRunResult.mk r.state r.executed r.deferred (r.rejected + 1)

/-- The enforced bounded run: EVERY step goes through `enforce`. The
schedule delivers raw observations (forward indexing `0..t-1`, mirroring
`boundedRun`'s consumption); the gate function computes each verdict —
demo call-sites pass the real `gateLoop` on a pinned calibration. -/
def safeRun (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : Nat → D.Observation) : Nat → SafeRunResult D
  | 0 => SafeRunResult.mk s 0 0 0
  | t + 1 =>
    safeRunCons D chk (safeRun D chk gate s schedule t) (schedule t)
      (gate (schedule t))

/-- KEY THEOREM: under enforcement ANY schedule is safe from an
invariant state — NO `ScheduleSafe` hypothesis (contrast
`boundedRun_invariant`, which needs one). Unsafe proposals are rejected
and never move the state; each authorized step's successor preserves
the invariant by the payload's own evidence field (`execStep_invariant`).
The executor literally consumes the proof it needs. -/
theorem safeRun_invariant (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : Nat → D.Observation) (t : Nat)
    (hinv : D.invariant s) :
    D.invariant (safeRun D chk gate s schedule t).state := by
  induction t with
  | zero => exact hinv
  | succ t ih =>
    have hr := ih
    show D.invariant (safeRunCons D chk (safeRun D chk gate s schedule t)
      (schedule t) (gate (schedule t))).state
    simp only [safeRunCons]
    cases hh : enforce D chk (safeRun D chk gate s schedule t).state
        (schedule t) (gate (schedule t)) with
    | authorized x => exact execStep_invariant D _ x hr
    | deferred => exact hr
    | rejected _ => exact hr

/-! ## Demo witnesses: the before/after pair (E6) -/

/-- BEFORE (the unenforced executor): the raw `runStep` RUNS the unsafe
deploy proposal — the bypass the enforced path closes. The resolved
head is `deploying` (the safe successor); the refusal is warranted by
the FAILURE successor in the modeled relation
(`demo_failure_outcome_reachable`), not by the head — `SafeAction`
quantifies over ALL successors. -/
theorem demo_unsafe_executes_unenforced :
    runStep demoSystem SysState.ready SysObs.oDeploy
      = (pick demoSystem SysState.ready SysAction.deploy, 1) := rfl

/-- The unenforced head resolution (for contrast with the rejection
above): `deploying` — the invariant-safe head; `failed` is the SECOND
successor of the same action. -/
theorem demo_unsafe_pick_lands_deploying :
    pick demoSystem SysState.ready SysAction.deploy = SysState.deploying := rfl

/-- The failure successor is real: `failed` is in the modeled relation
for deploy from `ready` (the ground for the refusal). -/
theorem demo_deploy_failure_successor :
    SysState.failed ∈ demoSystem.transition SysState.ready SysAction.deploy := by
  simp [demoTransition]

/-- AFTER (the enforced run): three steps on the all-deploy schedule —
EVERY step rejected, nothing executes, the state is held at `ready`.
Both counters distinguish this from a deferring run (`deferred = 0`). -/
theorem demo_safeRun_deploy_holds :
    safeRun demoSystem demoSafetyChecker (fun _ => (some 0 : Decision))
      SysState.ready (fun _ => SysObs.oDeploy) 3
      = SafeRunResult.mk SysState.ready 0 0 3 := rfl

/-- The non-vacuous counterpart: the enforced run on the all-hold
schedule EXECUTES every step (budget reached, zero deferrals, zero
rejections) — a `safeRun` that ignored `enforce` and always held would
fail this witness. -/
theorem demo_safeRun_hold_executes :
    safeRun demoSystem demoSafetyChecker (fun _ => (some 0 : Decision))
      SysState.ready (fun _ => SysObs.oHold) 3
      = SafeRunResult.mk SysState.ready 3 0 0 := rfl

end TypedDecision
