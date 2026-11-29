import TypedDecision.Supervise.Safety

/-!
# Supervisory layer, part 3 (A4/A6): ONE supervised execution path

Implements the #28 slice of the supervisory-layer design note
(docs/supervisory-layer-design.md, decisions D5/D6) and the A6 executor
slice of issue #41 (docs/a6-execution-design.md, decisions A6-D1/D2/D3/D5)
over the A2 domain and the A3 safety theorems. Execution is a RELATION
over the declared `DecisionSystem` — no wall-clock, no I/O, no
probabilities over successors (D3/D6 standing boundaries).

A6 closes the documented A5 bypass: `runStep` and `boundedRun` now
consume the A5 pipeline (`enforce` — verdict dispatch → `gatedInterpret`
→ checker), NEVER raw `D.interpret`; the formal execution loop is the
same path the runtime claims to use. The raw executor is retired, not
renamed-and-kept (A6-D1); the before/after contrast lives at the `pick`
level (`demo_unsafe_pick_lands_deploying` in Enforce).

* `ScheduledObs` (A6-D3) — a schedule element carrying CONSTRUCTIVE
  membership in the current state's proposal vocabulary: an observation
  outside the vocabulary is unrepresentable, not runtime-rejected.
* `enforce` family (relocated here by A6-D2, identical definitions) —
  `SafetyChecker`, `AuthorizedAction` (sealed), the three-way
  `SupervisedOutcome`, the pipeline and its behavioral theorems.
* `runStep` (A6-D1) — one enforced step folded onto the empty run
  record; proposal-bound TOO, so single-step and multi-step execution
  enforce the same binding and agree at `t = 1`.
* `boundedRun` — the enforced bounded run over a step-indexed,
  state-dependent schedule `(step) → (state) → ScheduledObs D state`
  (A6-D3 [v2]): deferral/rejection loops CAN change the observation, so
  time-varying scenarios are representable while membership stays
  constructive. `safeRun` is retired as a name — `boundedRun` IS the
  single definition.
* `boundedRun_invariant` — the surviving run-level invariance: from an
  invariant state, an enforced run ends invariant under ANY schedule —
  NO schedule-safety hypothesis (the raw-path `ScheduleSafe`-hypothesized
  invariance is retired together with `ScheduleSafe`).
* `boundedRun_conservation` — executed + deferred + rejected = budget:
  every step lands in exactly one counter (STRONGER than the retired
  `runSteps_le` bound: the count is exactly accounted, not merely
  bounded).
* `runTrace` — migrated to the supervised run (A6-D1 [v2]): the trace
  the exporter and the frozen `exec_*` vectors read is the supervised
  run's.
* `SupStep`/`SupTrace` (A6-D4) — the relational semantics over ALL
  modeled transitions: GATE-PARAMETERIZED and stated THROUGH
  `gatedInterpret`, both arms carrying proposal-membership premises;
  the all-traces invariance (`supTrace_invariant`, named `hinv`
  hypothesis, A6-D5) and the GENERIC executor↔relation correspondence
  (`boundedRun_is_SupTrace`: every enforced run IS a trace derivation,
  for arbitrary systems/checkers/gates/schedules).
* `brDemo` + `br_step_second_successor` (A6-D4 [v2], judge P3-3) — the
  branching non-vacuity witness: a tiny auxiliary `DecisionSystem`
  whose safe action has TWO successors; the relation admits the second
  one, which the head-resolution `pick` never takes.
* `RecoveryPolicy` + the generic recovery core (A6-D6) — the constructive
  recovery policy as a STRUCTURE (Bool invariant mirror with its
  iff-bridge + a proposal-bound nomination); the gate-authorized one-step
  run executes the nomination and lands invariant BY THE PAYLOAD'S OWN
  EVIDENCE (`recoveryPolicy_authorization_executes`), a deferring gate
  terminates nothing (`recoveryPolicy_gate_deferral_holds`), and the
  nomination — once licensed and check-passing — IS the `∃ o` of the
  `Recoverable` conclusion (`recoveryPolicy_witnesses`). The demo
  instance and its witnesses live in Enforce.lean.
* `boundedRun_one_eq_runStep` — the single-step/multi-step agreement at
  t = 1 as a generic equation (the A6-D1 entry claim, machine-checked).
* `Recoverable` — the D4 outcome-coverage obligation made constructive
  (the property; its executable twin is `RecoveryPolicy` below, A6-D6,
  bridged by `recoveryPolicy_witnesses`).
* `restrictedDemo` + `restricted_junk_not_proposal` (A6-D3 [v2]) — the
  machine-checked non-vacuity of the binding: an observation outside the
  proposal vocabulary is unrepresentable (the `sel_min` pattern),
  regression-tested in CI like any theorem.
* `demo_ready_invariant` (A6-D5) — the NAMED initial-invariant
  obligation; every demo run witness cites it (no positional `rfl`s).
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

/-! ## Constructive proposal binding (A6-D3) -/

/-- One element of the execution schedule: an observation CONSTRUCTIVELY
in the state's proposal vocabulary. A schedule returning an unlisted
observation is unrepresentable — the `Fin`-indexing/`sel_min` discipline
applied to the executor's input stream (A6-D3). -/
structure ScheduledObs (D : DecisionSystem) (s : D.State) where
  obs : D.Observation
  mem : obs ∈ D.proposals s

/-! ## The safety checker (E2, relocated by A6-D2) -/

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

/-! ## The authorized action (E3, relocated by A6-D2) -/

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

/-! ## The three-way supervised outcome (E1, relocated by A6-D2) -/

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
authorized. The concrete rfl-witnesses pin the projection against
`enforce` on demo ground terms. -/
def SupervisedOutcome.toOption {D : DecisionSystem} {s : D.State}
    (o : SupervisedOutcome D s) : Option D.Action :=
  match o with
  | .authorized x => some x.action
  | .deferred => none
  | .rejected _ => none

/-! ## The enforcement pipeline (E4, relocated by A6-D2) -/

/-- The enforcement kernel: verdict dispatch → interpretation → check,
composed in ONE function. The dispatch consumes the gate's `Decision`
verdict (the D2 bridge shape); on a decided verdict it consults the
interpretation map, and only a licensed action with a passing check is
authorized — with the check equation bound dependently (`match hC : …`)
so the authorized payload carries the check evidence. -/
def enforce (D : DecisionSystem) (chk : SafetyChecker D) (s : D.State)
    (o : D.Observation) (v : Decision) : SupervisedOutcome D s :=
  match hvv : v with
  | none => .deferred
  | some n =>
    match hv : gatedInterpret D s (o, some n) with
    | none => .deferred
    | some a =>
      match hC : chk.check s a with
      | true =>
        .authorized ⟨o, n, a,
          by rw [← gated_on_decided D s o n]; exact hv,
          chk.sound s a hC⟩
      | false => .rejected a

/-- Single top-level entry: gate → interpret → check in ONE call. The
gate is injected as a function (the layer is gate-family agnostic, D2);
demo call-sites pass the real `gateLoop` on a pinned calibration. -/
def enforceGated (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) (o : D.Observation) :
    SupervisedOutcome D s :=
  enforce D chk s o (gate o)

/-! ### Behavioral theorems (E5, relocated by A6-D2) -/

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
  · next heqv => exact absurd heqv (by simp)
  · next n' heqv =>
    split
    · rfl
    · next a heq =>
      split
      · next hC =>
        exact absurd heq (by rw [gated_on_decided D s o n', h]; simp)
      · exact absurd heq (by rw [gated_on_decided D s o n', h]; simp)

/-- SPEC of the authorized branch, strengthened: the verdict is exactly
`some x.decision`, the observation is exactly `x.obs`, the
interpretation licensed exactly `x.action`, and the check passed. Pins
the dispatch itself, not just the payload. -/
theorem enforce_authorized_spec (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) (o : D.Observation) (v : Decision)
    (x : AuthorizedAction D s)
    (h : enforce D chk s o v = .authorized x) :
    v = some x.decision ∧ x.obs = o ∧ D.interpret s o = some x.action
      ∧ chk.check s x.action = true := by
  cases v with
  | none =>
    have h2 : SupervisedOutcome.deferred (D := D) (s := s)
        = SupervisedOutcome.authorized x := h
    exact absurd h2 (by simp)
  | some n =>
    unfold enforce at h
    split at h
    · simp at h
    · next n' heqv =>
      split at h
      · simp at h
      · next a heq =>
        split at h
        · next hC =>
          injection h with h2
          subst h2
          exact ⟨heqv, rfl, by rw [← gated_on_decided D s o n']; exact heq, hC⟩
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
  · next heqv => exact absurd heqv (by simp)
  · next n' heqv =>
    split
    · next heq =>
      rw [gated_on_decided D s o n', hI] at heq
      simp at heq
    · next a' heq =>
      have ha : a = a' :=
        Option.some.inj (hI.symm.trans ((gated_on_decided D s o n').symm.trans heq))
      subst ha
      split
      · next hC => exact absurd (chk.sound s a hC) huns
      · rfl

/-- The authorized branch agrees with the gated bridge: the authorized
action IS the one `gatedInterpret` licensed. -/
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
    · next n' heqv =>
      split at h
      · simp at h
      · next a heq =>
        split at h
        · next hC =>
          injection h with h2
          subst h2
          rw [heqv]
          exact heq
        · simp at h

/-- The REJECTED branch agrees with the gated bridge: the refusal is of
a proposal the gate decided and the bridge licensed. -/
theorem enforce_rejected_matches_gated (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) (o : D.Observation) (v : Decision) (a : D.Action)
    (h : enforce D chk s o v = .rejected a) :
    gatedInterpret D s (o, v) = some a := by
  cases v with
  | none =>
    have h2 : SupervisedOutcome.deferred (D := D) (s := s)
        = SupervisedOutcome.rejected a := h
    exact absurd h2 (by simp)
  | some n =>
    unfold enforce at h
    split at h
    · simp at h
    · next n' heqv =>
      split at h
      · simp at h
      · next a' heq =>
        split at h
        · simp at h
        · next hC =>
          injection h with h2
          subst h2
          rw [heqv]
          exact heq

/-- Deferral characterization: the outcome is deferred EXACTLY when the
gated bridge refuses — uncertainty in the pipeline IS gate-level
abstention (below τ, wrong loop, no record) or an unlicensed proposal. -/
theorem enforce_deferred_iff_gated (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) (o : D.Observation) (v : Decision) :
    enforce D chk s o v = .deferred ↔ gatedInterpret D s (o, v) = none := by
  constructor
  · intro h
    cases v with
    | none => rfl
    | some n =>
      unfold enforce at h
      split at h
      · next heqv => exact absurd heqv (by simp)
      · next n' heqv =>
        have hn : n = n' := Option.some.inj heqv
        subst hn
        split at h
        · next heq => exact heq
        · next a heq =>
          split at h
          · simp at h
          · simp at h
  · intro h
    unfold enforce
    split
    · rfl
    · split
      · rfl
      · next a heq => exact absurd heq (by rw [h]; simp)

/-- Forward authorization: when *** interpretation licenses `a` and the
check passes, SOME authorized object with action `a` is produced. -/
theorem enforce_authorized_forward (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) (o : D.Observation) (n : Nat) (a : D.Action)
    (hI : D.interpret s o = some a) (hC : chk.check s a = true) :
    ∃ x : AuthorizedAction D s,
      enforce D chk s o (some n) = .authorized x ∧ x.action = a := by
  refine ⟨⟨o, n, a, hI, chk.sound s a hC⟩, ?_, rfl⟩
  unfold enforce
  split
  · next heqv => exact absurd heqv (by simp)
  · next n' heqv =>
    have hn : n = n' := Option.some.inj heqv
    subst hn
    split
    · next heq =>
      rw [gated_on_decided D s o n, hI] at heq
      simp at heq
    · next a' heq =>
      have ha : a = a' :=
        Option.some.inj (hI.symm.trans ((gated_on_decided D s o n).symm.trans heq))
      subst ha
      split
      · next hC' => rfl
      · next hC2 => rw [hC] at hC2; simp at hC2

/-! ## The enforced executor (E6, relocated by A6-D2) -/

/-- Structured run result: deferral and rejection stay OBSERVABLE in
the run record — a no-op run cannot masquerade as a rejecting one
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
preserves the invariant by the authorized payload's OWN evidence — no
invariant hypothesis on the state is needed (strictly stronger than the
draft shape: even a step "recovering" from a non-invariant state lands
invariant). -/
theorem execStep_invariant (D : DecisionSystem) (s : D.State)
    (x : AuthorizedAction D s) :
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

/-- The step dispatch looks at the record's STATE only: folding the
enforcement outcome onto two records with the same state yields the same
new state (the counters differ, the trajectory does not). -/
theorem safeRunCons_state (D : DecisionSystem) (chk : SafetyChecker D)
    (r r' : SafeRunResult D) (ho : r.state = r'.state)
    (o : D.Observation) (v : Decision) :
    (safeRunCons D chk r o v).state = (safeRunCons D chk r' o v).state := by
  rcases r with ⟨st, ex, df, rj⟩
  rcases r' with ⟨st', ex', df', rj'⟩
  have hst : st = st' := ho
  subst hst
  simp only [safeRunCons]
  cases hh : enforce D chk st o v with
  | authorized _ => rfl
  | deferred => rfl
  | rejected _ => rfl

/-! ## One supervised step (A6-D1) -/

/-- One supervised step on the PROPOSAL-BOUND stream: `so` carries the
constructive membership, the gate verdict is computed by the caller's
gate function, and the step is the enforcement outcome folded onto the
empty run record at `s` (= `safeRunCons` on `SafeRunResult.mk s 0 0 0`).
Single-step and multi-step execution therefore enforce the SAME binding
and agree at `t = 1` (A6-D1 [v2], judge P2-4). -/
def runStep (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (so : ScheduledObs D s) : SafeRunResult D :=
  safeRunCons D chk (SafeRunResult.mk s 0 0 0) so.obs (gate so.obs)

/-- `runStep` is DEFINITIONALLY the enforced single step — the entry
point is the pipeline, not a parallel executor. -/
theorem runStep_eq_safeRunCons (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) (so : ScheduledObs D s) :
    runStep D chk gate s so
      = safeRunCons D chk (SafeRunResult.mk s 0 0 0) so.obs (gate so.obs) := rfl

/-- One enforced step lands in EXACTLY ONE counter (the step-level
mirror of the run conservation: authorized → executed 1, deferred →
deferred 1, rejected → rejected 1). -/
theorem runStep_conservation (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) (so : ScheduledObs D s) :
    (runStep D chk gate s so).executed + (runStep D chk gate s so).deferred
      + (runStep D chk gate s so).rejected = 1 := by
  simp only [runStep, safeRunCons]
  cases hh : enforce D chk s so.obs (gate so.obs) with
  | authorized _ => rfl
  | deferred => rfl
  | rejected _ => rfl

/-- A DEFERRED step holds the state in place — abstention can never move
the system (the action-layer mirror of defer_on_uncertainty). -/
theorem runStep_defer_holds (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) (so : ScheduledObs D s)
    (h : enforce D chk s so.obs (gate so.obs) = .deferred) :
    (runStep D chk gate s so).state = s := by
  simp only [runStep, safeRunCons, h]

/-- A REJECTED step holds the state in place too — refusal never moves
the system. -/
theorem runStep_reject_holds (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) (so : ScheduledObs D s)
    (a : D.Action) (h : enforce D chk s so.obs (gate so.obs) = .rejected a) :
    (runStep D chk gate s so).state = s := by
  simp only [runStep, safeRunCons, h]

/-! ## Bounded execution (A6-D1) -/

/-- The enforced bounded run: EVERY step goes through `enforce`, and the
schedule is STEP-INDEXED and STATE-DEPENDENT
(`schedule : (step : Nat) → (st : D.State) → ScheduledObs D st`, A6-D3
[v2]) — each consumed observation is constructively a member of the
CURRENT state's proposal vocabulary, and a deferral/rejection loop can
change the observation (time-varying scenarios are representable).
`safeRun` is retired as a name: this IS the single bounded-run
definition (the A5 `safeRun` body, re-signed; the raw `boundedRun` and
its `ScheduleSafe` hypothesis are retired with the raw path, A6-D1). -/
def boundedRun (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : (step : Nat) → (st : D.State) → ScheduledObs D st) :
    Nat → SafeRunResult D
  | 0 => SafeRunResult.mk s 0 0 0
  | t + 1 =>
    safeRunCons D chk (boundedRun D chk gate s schedule t)
      (schedule t (boundedRun D chk gate s schedule t).state |>.obs)
      (gate (schedule t (boundedRun D chk gate s schedule t).state |>.obs))

/-- The step equation of `boundedRun` (rfl-pinned): the final state of
`t+1` enforced steps is the one-step outcome of the `t`-step state —
the mirror of the loop discipline. -/
theorem boundedRun_state (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : (step : Nat) → (st : D.State) → ScheduledObs D st) (t : Nat) :
    (boundedRun D chk gate s schedule (t + 1)).state
      = (runStep D chk gate (boundedRun D chk gate s schedule t).state
          (schedule t (boundedRun D chk gate s schedule t).state)).state := by
  simp only [boundedRun, runStep]
  exact safeRunCons_state D chk (boundedRun D chk gate s schedule t)
    (SafeRunResult.mk (boundedRun D chk gate s schedule t).state 0 0 0) rfl
    (schedule t (boundedRun D chk gate s schedule t).state |>.obs)
    (gate (schedule t (boundedRun D chk gate s schedule t).state |>.obs))

/-- KEY THEOREM (the surviving run-level invariance): under enforcement
ANY schedule is safe from an invariant state — NO schedule-safety
hypothesis (contrast the retired raw-path `boundedRun_invariant`, which
needed `ScheduleSafe`). Unsafe proposals are rejected and never move
the state; each authorized step's successor preserves the invariant by
the payload's own evidence field (`execStep_invariant`). The executor
literally consumes the proof it needs. -/
theorem boundedRun_invariant (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : (step : Nat) → (st : D.State) → ScheduledObs D st) (t : Nat)
    (hinv : D.invariant s) :
    D.invariant (boundedRun D chk gate s schedule t).state := by
  induction t with
  | zero => exact hinv
  | succ t ih =>
    have hr := ih
    show D.invariant (safeRunCons D chk (boundedRun D chk gate s schedule t)
      (schedule t (boundedRun D chk gate s schedule t).state |>.obs)
      (gate (schedule t (boundedRun D chk gate s schedule t).state |>.obs))).state
    simp only [safeRunCons]
    cases hh : enforce D chk (boundedRun D chk gate s schedule t).state
        (schedule t (boundedRun D chk gate s schedule t).state |>.obs)
        (gate (schedule t (boundedRun D chk gate s schedule t).state |>.obs)) with
    | authorized x => exact execStep_invariant D _ x
    | deferred => exact hr
    | rejected _ => exact hr

/-- CONSERVATION: executed + deferred + rejected = budget — every step
lands in exactly one counter (the run-level mirror of the three-way
outcome; the conformance golden asserts it on the frozen runs). Subsumes
the retired `runSteps_le` bound: the count is exactly accounted, not
merely bounded. -/
theorem boundedRun_conservation (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : (step : Nat) → (st : D.State) → ScheduledObs D st) (t : Nat) :
    (boundedRun D chk gate s schedule t).executed
      + (boundedRun D chk gate s schedule t).deferred
      + (boundedRun D chk gate s schedule t).rejected = t := by
  induction t with
  | zero => simp [boundedRun]
  | succ t ih =>
    have hih := ih
    show (safeRunCons D chk (boundedRun D chk gate s schedule t)
      (schedule t (boundedRun D chk gate s schedule t).state |>.obs)
      (gate (schedule t (boundedRun D chk gate s schedule t).state |>.obs))).executed
      + (safeRunCons D chk (boundedRun D chk gate s schedule t)
        (schedule t (boundedRun D chk gate s schedule t).state |>.obs)
        (gate (schedule t (boundedRun D chk gate s schedule t).state |>.obs))).deferred
      + (safeRunCons D chk (boundedRun D chk gate s schedule t)
        (schedule t (boundedRun D chk gate s schedule t).state |>.obs)
        (gate (schedule t (boundedRun D chk gate s schedule t).state |>.obs))).rejected
      = t + 1
    simp only [safeRunCons]
    cases hh : enforce D chk (boundedRun D chk gate s schedule t).state
        (schedule t (boundedRun D chk gate s schedule t).state |>.obs)
        (gate (schedule t (boundedRun D chk gate s schedule t).state |>.obs)) with
    | authorized x =>
      show (boundedRun D chk gate s schedule t).executed + 1
        + (boundedRun D chk gate s schedule t).deferred
        + (boundedRun D chk gate s schedule t).rejected = t + 1
      omega
    | deferred =>
      show (boundedRun D chk gate s schedule t).executed
        + ((boundedRun D chk gate s schedule t).deferred + 1)
        + (boundedRun D chk gate s schedule t).rejected = t + 1
      omega
    | rejected _ =>
      show (boundedRun D chk gate s schedule t).executed
        + (boundedRun D chk gate s schedule t).deferred
        + ((boundedRun D chk gate s schedule t).rejected + 1) = t + 1
      omega

/-- Single-step / multi-step agreement at t = 1: one step of the bounded
run IS the `runStep` entry on the schedule's step-0 element — the A6-D1
entry claim ("single-step and multi-step execution enforce the SAME
binding and agree at t = 1"), as a generic machine-checked equation. -/
theorem boundedRun_one_eq_runStep (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : (step : Nat) → (st : D.State) → ScheduledObs D st) :
    boundedRun D chk gate s schedule 1
      = runStep D chk gate s (schedule 0 s) := rfl

/-! ## The trace of visited states -/

/-- The trace of visited states, start included: one entry per step plus
the initial state; each new entry is the SUPERVISED run's state at that
budget (A6-D1 [v2]: migrated to the enforced path — the trace the
exporter and the frozen `exec_*` vectors read is the supervised run's).
No untyped data re-enters between steps — the proposal-bound schedule
is the only stream. -/
def runTrace (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : (step : Nat) → (st : D.State) → ScheduledObs D st) :
    Nat → List D.State
  | 0 => [s]
  | t + 1 =>
    runTrace D chk gate s schedule t
      ++ [(boundedRun D chk gate s schedule (t + 1)).state]

/-- The trace has one state per step, plus the start. -/
theorem runTrace_length (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : (step : Nat) → (st : D.State) → ScheduledObs D st) (t : Nat) :
    (runTrace D chk gate s schedule t).length = t + 1 := by
  induction t generalizing s with
  | zero => simp [runTrace]
  | succ t ih => simp [runTrace, ih]

/-! ## Relational semantics (A6-D4) -/

/-- One supervised step as a RELATION over all modeled transitions.
GATE-PARAMETERIZED (A6-D4 [v2], judge P1-1): the `exec` arm carries the
SAME evidence the supervised path requires — a decided verdict consumed
through `gatedInterpret` (so a gate deferral or rejection is NOT a step),
a licensed interpretation, and a passing check — plus proposal
membership in BOTH arms (judge P2-2: the relation admits only
observations the bound stream can deliver) and a REAL successor. The
`hold` arm is exactly "the supervised path authorized nothing"
(deferral OR rejection — both hold the state); it is not unconditional,
so the relation cannot launder a skipped checker. -/
inductive SupStep (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) :
    D.Observation → D.State → Prop
  | exec (o : D.Observation) (a : D.Action)
      (hP : o ∈ D.proposals s)
      (hI : gatedInterpret D s (o, gate o) = some a)
      (hC : chk.check s a = true)
      (s' : D.State) (hM : s' ∈ D.transition s a) :
      SupStep D chk gate s o s'
  | hold (o : D.Observation)
      (hP : o ∈ D.proposals s)
      (hN : ¬ ∃ a, gatedInterpret D s (o, gate o) = some a
                   ∧ chk.check s a = true) :
      SupStep D chk gate s o s

/-- A trace of supervised steps: `t` steps from `s` ending in the final
state, EVERY derivation carrying its own step evidence. -/
inductive SupTrace (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) : D.State → Nat → D.State → Prop
  | done (s : D.State) : SupTrace D chk gate s 0 s
  | step (s : D.State) (o : D.Observation) (s' s'' : D.State)
      (h : SupStep D chk gate s o s') (t : Nat)
      (ht : SupTrace D chk gate s' t s'') : SupTrace D chk gate s (t + 1) s''

/-- Appending a final supervised step to a trace. -/
theorem supTrace_snoc (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s sm : D.State) (o : D.Observation)
    (s' : D.State) (t : Nat)
    (h1 : SupTrace D chk gate s t sm)
    (h2 : SupStep D chk gate sm o s') :
    SupTrace D chk gate s (t + 1) s' := by
  induction h1 with
  | done se => exact SupTrace.step se o s' s' h2 0 (SupTrace.done s')
  | @step s0 o0 s1 s2 hst t' ht ih =>
    exact SupTrace.step s0 o0 s1 s' hst (t' + 1) (ih h2)

/-- ALL-TRACES invariance (A6-D4): EVERY derivation of a trace from an
invariant initial state ends invariant, for every length. The initial
invariant is the NAMED hypothesis `hinv` (A6-D5, judge P2-1). The
`exec` case closes by the checker's soundness obligation plus the D4
successor-coverage (`all_successors_safe`); the `hold` case leaves the
state unchanged. -/
theorem supTrace_invariant (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (t : Nat) (s0 sEnd : D.State)
    (h : SupTrace D chk gate s0 t sEnd) (hinv : D.invariant s0) :
    D.invariant sEnd := by
  induction h with
  | done s => exact hinv
  | @step s o s' s'' hst t' ht ih =>
    cases hst with
    | exec a _ hI hC _ hM =>
      exact ih (all_successors_safe D s a (chk.sound s a hC) s' hM)
    | hold _ _ => exact ih hinv

/-- One enforced step IS a `SupStep` derivation — the step-level
executor↔relation bridge (the generic correspondence composes these).
Every enforcement outcome maps to exactly one relation arm: authorized
→ `exec` with the pipeline's own evidence (the payload's `safe.1`
makes `pick`'s head a REAL successor via `pick_mem`); deferred/rejected
→ `hold` (the state never moves). -/
theorem runStep_is_SupStep (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) (so : ScheduledObs D s) :
    SupStep D chk gate s so.obs (runStep D chk gate s so).state := by
  cases hh : enforce D chk s so.obs (gate so.obs) with
  | authorized x =>
    have hst : (runStep D chk gate s so).state = pick D s x.action := by
      simp only [runStep, safeRunCons, hh, execStep]
    rw [hst]
    refine SupStep.exec so.obs x.action so.mem ?_ ?_ (pick D s x.action)
      (pick_mem D s x.action x.safe.1)
    · exact enforce_authorized_matches_gated D chk s so.obs (gate so.obs) x hh
    · exact (enforce_authorized_spec D chk s so.obs (gate so.obs) x hh).2.2.2
  | deferred =>
    have hst : (runStep D chk gate s so).state = s :=
      runStep_defer_holds D chk gate s so hh
    rw [hst]
    refine SupStep.hold so.obs so.mem ?_
    have hnone := (enforce_deferred_iff_gated D chk s so.obs (gate so.obs)).mp hh
    intro hex
    obtain ⟨a, h1, -⟩ := hex
    rw [h1] at hnone
    exact absurd hnone (by simp)
  | rejected a =>
    have hst : (runStep D chk gate s so).state = s :=
      runStep_reject_holds D chk gate s so a hh
    rw [hst]
    refine SupStep.hold so.obs so.mem ?_
    have hsome : gatedInterpret D s (so.obs, gate so.obs) = some a :=
      enforce_rejected_matches_gated D chk s so.obs (gate so.obs) a hh
    have hfalse : chk.check s a = false := by
      cases hv : gate so.obs with
      | none =>
        rw [hv] at hh
        rw [enforce_deferred_on_abstention D chk s so.obs] at hh
        simp at hh
      | some n =>
        cases hc : chk.check s a with
        | false => rfl
        | true =>
          exfalso
          have hi : D.interpret s so.obs = some a := by
            rw [← gated_on_decided D s so.obs n, ← hv, hsome]
          obtain ⟨x, hex, _⟩ := enforce_authorized_forward D chk s so.obs n a hi hc
          rw [hv] at hh
          rw [hex] at hh
          simp at hh
    rintro ⟨a', h1, h2⟩
    have ha' : a = a' := Option.some.inj (hsome.symm.trans h1)
    subst ha'
    rw [hfalse] at h2
    exact absurd h2 (by simp)

/-- GENERIC executor↔relation correspondence (A6-D4): the unified
executor's run IS a `SupTrace` derivation, for ARBITRARY systems,
checkers, gates and schedules — the relation is not a parallel universe
(the divergence trap). `pick` remains the canonical deterministic
resolution; this theorem states the semantic layer ABOVE it. -/
theorem boundedRun_is_SupTrace (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (schedule : (step : Nat) → (st : D.State) → ScheduledObs D st) (t : Nat) :
    SupTrace D chk gate s t (boundedRun D chk gate s schedule t).state := by
  induction t generalizing s with
  | zero => exact SupTrace.done s
  | succ t ih =>
    rw [boundedRun_state]
    exact supTrace_snoc D chk gate s
      (boundedRun D chk gate s schedule t).state
      (schedule t (boundedRun D chk gate s schedule t).state).obs _ t
      (ih s) (runStep_is_SupStep D chk gate
        (boundedRun D chk gate s schedule t).state
        (schedule t (boundedRun D chk gate s schedule t).state))

/-! ### Branching non-vacuity (A6-D4 [v2], judge P3-3) -/

/-- States of the branching auxiliary system. -/
inductive BrState | alpha | beta | gamma
  deriving DecidableEq, Repr
inductive BrAct | move
  deriving DecidableEq, Repr
inductive BrObs | oMove
  deriving DecidableEq, Repr

def brProposals : BrState → List BrObs := fun _ => [BrObs.oMove]
def brInterpret : BrState → BrObs → Option BrAct := fun _ _ => some BrAct.move
def brAdmissibleB : BrState → BrAct → Bool := fun _ _ => true
def brAdmissible (s : BrState) (a : BrAct) : Prop := brAdmissibleB s a = true
def brInvariantB : BrState → Bool := fun _ => true
def brInvariant (s : BrState) : Prop := brInvariantB s = true

/-- The safe MULTI-successor action: from `alpha`, `move` may land in
`beta` OR `gamma` — two modeled outcomes of one admitted action. -/
def brTransition : BrState → BrAct → List BrState
  | BrState.alpha, BrAct.move => [BrState.beta, BrState.gamma]
  | BrState.beta, BrAct.move => [BrState.beta]
  | BrState.gamma, BrAct.move => [BrState.gamma]

theorem br_proposals_nonempty : ∀ s, brProposals s ≠ [] := fun _ => by simp [brProposals]
theorem br_proposals_nodup : ∀ s, brProposals s |>.Nodup := by intro s; cases s <;> decide
theorem br_transition_nodup : ∀ s a, brTransition s a |>.Nodup := by
  intro s a; cases s <;> cases a <;> simp [brTransition] <;> decide
theorem br_admitted_transition_nonempty :
    ∀ s a, brAdmissible s a → brTransition s a ≠ [] := by
  intro s a h
  cases s <;> cases a <;> simp [brAdmissible, brAdmissibleB, brTransition] at h ⊢

/-- The auxiliary system (the demo cannot exhibit branching: every
CHECK-PASSING demo action has a singleton successor list; `deploy`, the
multi-successor one, is refused by the checker). -/
abbrev brDemo : DecisionSystem where
  State := BrState
  Action := BrAct
  Observation := BrObs
  proposals := brProposals
  interpret := brInterpret
  admissible := brAdmissible
  transition := brTransition
  invariant := brInvariant
  proposals_nonempty := br_proposals_nonempty
  proposals_nodup := br_proposals_nodup
  transition_nodup := br_transition_nodup
  admitted_transition_nonempty := br_admitted_transition_nonempty

def brChecker : SafetyChecker brDemo where
  check := fun _ _ => true
  sound := fun _ _ _ =>
    ⟨by simp [brAdmissible, brAdmissibleB],
     fun _ _ => by simp [brInvariant, brInvariantB]⟩

def brGate : BrObs → Decision := fun _ => (some 0 : Decision)

/-- The relation admits the SECOND successor (`gamma`) — a branch the
head-resolution `pick` never takes (`br_pick_is_head`): the relation is
genuinely nondeterministic where the modeled relation is. -/
theorem br_step_second_successor :
    SupStep brDemo brChecker brGate BrState.alpha BrObs.oMove BrState.gamma := by
  refine SupStep.exec _ BrAct.move ?_ rfl rfl _ ?_
  · simp [brDemo, brProposals]
  · simp [brDemo, brTransition]

/-- The pinned head resolution takes the FIRST successor only. -/
theorem br_pick_is_head : pick brDemo BrState.alpha BrAct.move = BrState.beta := rfl

/-! ## Recovery -/

/-- RECOVERY obligation: from every NON-invariant state the relation can
reach through an admitted action, there is a LICENSED one-step path back
to an invariant state — an observation in the failure state's proposal
vocabulary whose interpretation licenses an action whose transition set
reaches an invariant state. The D4 outcome-coverage consequence made
constructive: modeled failures are not dead ends. (Stays the property;
its executable twin is `RecoveryPolicy` above, A6-D6, bridged by
`recoveryPolicy_witnesses`.) -/
def Recoverable (D : DecisionSystem) : Prop :=
  ∀ s a s', D.admissible s a → s' ∈ D.transition s a → ¬ D.invariant s' →
    ∃ o, o ∈ D.proposals s' ∧ ∃ a', D.interpret s' o = some a' ∧
      ∃ s'', s'' ∈ D.transition s' a' ∧ D.invariant s''

/-! ## Constructive recovery policy (A6-D6) -/

/-- The recovery policy as a STRUCTURE with its obligations (mirror of
`SafetyChecker`, judge P1-3): the Bool invariant mirror with its
iff-bridge — the decidability the policy needs without `Classical.dec`
— and the nomination function returning a PROPOSAL-BOUND observation.
The policy nominates, the supervised pipeline disposes: execution still
goes through `enforce`, so the policy CANNOT bypass the gate or the
checker (an action-returning policy would be a second, ungated decision
channel — rejected). -/
structure RecoveryPolicy (D : DecisionSystem) (chk : SafetyChecker D)
    (invB : D.State → Bool) where
  inv_iff : ∀ s, invB s = true ↔ D.invariant s
  pick : (s : D.State) → Option (ScheduledObs D s)

/-- The `inv_iff` consequence the policy's progress needs: a FALSE
mirror verdict really means non-invariant (constructive — the Bool is
cased through the iff, no `Classical.dec`). -/
theorem recoveryPolicy_noninvariant {D : DecisionSystem} {chk : SafetyChecker D}
    {invB : D.State → Bool} (P : RecoveryPolicy D chk invB) (s : D.State)
    (h : invB s = false) : ¬ D.invariant s := by
  intro hi
  exact absurd (P.inv_iff s |>.mpr hi) (by rw [h]; simp)

/-- GENERIC termination core: when the gate AUTHORIZES the policy's
nomination, the one-step supervised run executes it (`executed = 1`) and
lands in a state that is invariant BY THE PAYLOAD'S OWN EVIDENCE
(`execStep_invariant` — no invariant hypothesis on the start state, so
recovery FROM a failure state is covered). -/
theorem recoveryPolicy_authorization_executes
    (D : DecisionSystem) (chk : SafetyChecker D) (gate : D.Observation → Decision)
    (s : D.State) (so : ScheduledObs D s) (x : AuthorizedAction D s)
    (hauth : enforce D chk s so.obs (gate so.obs) = .authorized x) :
    (runStep D chk gate s so).executed = 1
      ∧ (runStep D chk gate s so).state = pick D s x.action
      ∧ D.invariant (runStep D chk gate s so).state := by
  have h1 : (runStep D chk gate s so).executed = 1 := by
    simp only [runStep, safeRunCons, hauth]
  have h2 : (runStep D chk gate s so).state = pick D s x.action := by
    simp only [runStep, safeRunCons, hauth]
    rfl
  refine ⟨h1, h2, ?_⟩
  rw [h2]
  exact execStep_invariant D s x

/-- GENERIC non-termination on gate abstention: a deferring gate holds
the state and executes nothing — termination genuinely needs the
authorization hypothesis (a deferral loop terminates nothing). -/
theorem recoveryPolicy_gate_deferral_holds
    (D : DecisionSystem) (chk : SafetyChecker D) (gate : D.Observation → Decision)
    (s : D.State) (so : ScheduledObs D s)
    (h : enforce D chk s so.obs (gate so.obs) = .deferred) :
    (runStep D chk gate s so).state = s
      ∧ (runStep D chk gate s so).executed = 0 := by
  exact ⟨runStep_defer_holds D chk gate s so h, by
    simp only [runStep, safeRunCons, h]⟩

/-- GENERIC executable-twin core (the `safeCheck` soundness-mirror
pattern): the policy's nomination, once the interpretation licenses it
and the check passes, IS the `∃ o` of the `Recoverable` conclusion —
derived from the policy side, no parallel recovery facts
(single-source discipline; the demo bridge instantiates it). -/
theorem recoveryPolicy_witnesses
    (D : DecisionSystem) (chk : SafetyChecker D) (invB : D.State → Bool)
    (P : RecoveryPolicy D chk invB) (s' : D.State) (so : ScheduledObs D s')
    (_hpick : P.pick s' = some so) (a' : D.Action)
    (hI : D.interpret s' so.obs = some a') (hC : chk.check s' a' = true) :
    ∃ o, o ∈ D.proposals s' ∧ ∃ a, D.interpret s' o = some a ∧
      ∃ s'', s'' ∈ D.transition s' a ∧ D.invariant s'' := by
  refine ⟨so.obs, so.mem, a', hI, ?_⟩
  have hsafe := chk.sound s' a' hC
  have hmem' : ∃ s'', s'' ∈ D.transition s' a' := by
    cases hl : D.transition s' a' with
    | nil => exact absurd hl (D.admitted_transition_nonempty s' a' hsafe.1)
    | cons s'' _ => exact ⟨s'', List.mem_cons_self⟩
  obtain ⟨s'', hm⟩ := hmem'
  exact ⟨s'', hm, all_successors_safe D s' a' hsafe s'' hm⟩

/-- GENERIC checker-rejection twin (the mirror of
`recoveryPolicy_gate_deferral_holds`): when the checker declines the
policy's nomination — even under a gate that DECIDED — the step holds
the state and executes nothing. The policy cannot bypass the checker
any more than the gate: both refusal channels are first-class. -/
theorem recoveryPolicy_checker_rejection_holds
    (D : DecisionSystem) (chk : SafetyChecker D) (gate : D.Observation → Decision)
    (s : D.State) (so : ScheduledObs D s) (a : D.Action)
    (h : enforce D chk s so.obs (gate so.obs) = .rejected a) :
    (runStep D chk gate s so).state = s
      ∧ (runStep D chk gate s so).executed = 0 :=
  ⟨runStep_reject_holds D chk gate s so a h, by
    simp only [runStep, safeRunCons, h]⟩

/-! ## Policy-to-schedule combinator (judge P2-4, #41 closure round) -/

/-- The TOTAL face of an `Option`-valued policy: where the policy
nominates, the schedule consumes the nomination (the SAME
`ScheduledObs` object — single source); where the policy abstains
(invariant states), the caller's fallback schedule speaks. This is the
combinator `demoPolicySched` is proved to coincide with — the
`Option`-vs-total gap is a NAMED, bridged object, not prose. -/
def policySchedule {D : DecisionSystem} {chk : SafetyChecker D}
    {invB : D.State → Bool} (P : RecoveryPolicy D chk invB)
    (fallback : (step : Nat) → (s : D.State) → ScheduledObs D s) :
    (step : Nat) → (s : D.State) → ScheduledObs D s :=
  fun k s => match P.pick s with
    | some so => so
    | none => fallback k s

/-- Agreement on the `some` branch: where the policy nominates, the
combinator schedule consumes EXACTLY the nominated object. -/
theorem policySchedule_some {D : DecisionSystem} {chk : SafetyChecker D}
    {invB : D.State → Bool} (P : RecoveryPolicy D chk invB)
    (fallback : (step : Nat) → (s : D.State) → ScheduledObs D s)
    (k : Nat) (s : D.State) (so : ScheduledObs D s)
    (h : P.pick s = some so) :
    policySchedule P fallback k s = so := by
  simp only [policySchedule, h]

/-- Agreement on the `none` branch: where the policy abstains, the
combinator schedule IS the fallback. -/
theorem policySchedule_none {D : DecisionSystem} {chk : SafetyChecker D}
    {invB : D.State → Bool} (P : RecoveryPolicy D chk invB)
    (fallback : (step : Nat) → (s : D.State) → ScheduledObs D s)
    (k : Nat) (s : D.State)
    (h : P.pick s = none) :
    policySchedule P fallback k s = fallback k s := by
  simp only [policySchedule, h]

/-- One supervised step from an invariant state ends invariant — for ANY
proposal-bound observation (the step-level fact
`boundedRun_invariant`'s induction step is built from; extracted here
so the generic recovery-termination theorem can reuse it). -/
theorem runStep_invariant_of (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) (so : ScheduledObs D s)
    (hinv : D.invariant s) :
    D.invariant (runStep D chk gate s so).state := by
  simp only [runStep, safeRunCons]
  cases hh : enforce D chk s so.obs (gate so.obs) with
  | authorized x => exact execStep_invariant D s x
  | deferred => exact hinv
  | rejected _ => exact hinv

/-- GENERIC multi-step bounded termination (schedule-agnostic): the
schedule agrees with the policy's nomination at step 0, the gate
AUTHORIZES that nomination, and EVERY budget `t ≥ 1` ends in an
invariant state — the recovering first step lands invariant by the
payload's own evidence (`recoveryPolicy_authorization_executes`), and
the enforcement preserves it on the remaining steps
(`runStep_invariant_of`). No invariant hypothesis on the start state:
recovery FROM a failure state is exactly the covered case. The gate
authorization hypothesis is genuinely needed — a deferring gate
terminates nothing (`recoveryPolicy_gate_deferral_holds`). -/
theorem recoveryPolicy_terminates_bounded
    (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State)
    (psched : (step : Nat) → (st : D.State) → ScheduledObs D st)
    (so : ScheduledObs D s) (x : AuthorizedAction D s)
    (hpick0 : psched 0 s = so)
    (hauth : enforce D chk s so.obs (gate so.obs) = .authorized x)
    (t : Nat) (ht : 0 < t) :
    D.invariant (boundedRun D chk gate s psched t).state := by
  induction t with
  | zero => exact absurd ht (by omega)
  | succ t ih =>
    cases t with
    | zero =>
      rw [boundedRun_one_eq_runStep]
      rw [hpick0]
      exact (recoveryPolicy_authorization_executes D chk gate s so x hauth).2.2
    | succ k =>
      rw [boundedRun_state]
      apply runStep_invariant_of
      exact ih (by omega)

/-! ## Non-vacuity of the binding (A6-D3 [v2], judge P2-3) -/

/-- The restricted proposal vocabulary: the demo's minus `oJunk`. -/
def restrictedProposals : SysState → List SysObs
  | _ => [SysObs.oHold, SysObs.oDeploy, SysObs.oRollback]

theorem restricted_proposals_nonempty : ∀ s, restrictedProposals s ≠ [] :=
  fun _ => by simp [restrictedProposals]

theorem restricted_proposals_nodup : ∀ s, restrictedProposals s |>.Nodup := by
  intro s; cases s <;> decide

/-- A `DecisionSystem` identical to the demo except `proposals` omit
`oJunk`: the negative demonstration that the binding is a REAL
obligation — on this system an `oJunk` schedule element is
UNREPRESENTABLE (a manual compile-fail is not CI-verifiable; the lemma
below is). The demo's own vocabulary is total, so it cannot exhibit the
negative on itself. -/
abbrev restrictedDemo : DecisionSystem where
  State := SysState
  Action := SysAction
  Observation := SysObs
  proposals := restrictedProposals
  interpret := demoInterpret
  admissible := demoAdmissible
  transition := demoTransition
  invariant := demoInvariant
  proposals_nonempty := restricted_proposals_nonempty
  proposals_nodup := restricted_proposals_nodup
  transition_nodup := demo_transition_nodup
  admitted_transition_nonempty := demo_admitted_transition_nonempty

/-- Exactly the proof obligation a `ScheduledObs restrictedDemo s`
carrying `oJunk` would need — and it is unprovable positively: the
negative demonstration is machine-checked (the `sel_min` pattern:
unrepresentable, not runtime-rejected), regression-tested in CI. -/
theorem restricted_junk_not_proposal (s : SysState) :
    SysObs.oJunk ∉ restrictedDemo.proposals s := by
  simp [restrictedDemo, restrictedProposals]

/-! ## Named initial-invariant obligation (A6-D5) -/

/-- The demo's initial-invariant discharge site: EVERY demo run witness
cites this named lemma (A6-D5) — a future demo whose start state is NOT
invariant fails at one named site, not silently at many. -/
theorem demo_ready_invariant : demoSystem.invariant SysState.ready := rfl

/-! ## Demo witnesses (gate-free; all computed through the REAL
definitions) -/

/-- The deploy action is NOT licensed from the failure state — the failed
step cannot re-execute itself (the structural no-retry fact behind the
retry witnesses). -/
theorem demo_deploy_not_licensed_from_failed :
    demoSystem.interpret SysState.failed SysObs.oDeploy = none := rfl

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

end TypedDecision
