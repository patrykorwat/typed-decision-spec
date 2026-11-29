import TypedDecision.Supervise.Exec

/-!
# Supervisory layer, part 5 (#50): the budgeted-agent demonstrator

Implements the working demo scenario of
`docs/budgeted-agent-demo-design.md` (v2, judge-audited): an AI agent
executing priced operations under a budget, permissions, an approval
policy, and a step limit. The module demonstrates A2–A4 plus a FOUR-WAY
SPECIALIZATION of the A5 enforcement pattern (G1); it deliberately does
NOT call `Enforce.enforce` — the divergences below make the shared
three-way kernel unusable for the matrix — so it re-establishes the A5
guarantees for its own kernel: sealed token, non-bypassable executor,
kernel soundness.

The three deliberate divergences from the A5 kernel (G2):

* (a) malformed/inapplicable → `rejected` (known-bad model behavior,
  not uncertainty). The `rejected` payload is `Option AgentAction`:
  `none` for the malformed class ("known-no-action"), `some a` for a
  licensed action the policy refused — both classes rejected, per the
  judge's answer Q1 (conflation acknowledged and recorded).
* (b) admissibility refusal → `rejected` (a known policy violation,
  rows 2–3 of the matrix), not deferral: the kernel consults
  `agentInterpret` and admissibility SEPARATELY.
* (c) approval → `escalated`, checked AFTER admissibility (G2c order:
  defer → reject-malformed → reject-policy → escalate → authorize).
  An escalated action carries the SAME sealed evidence as an
  authorized one, so it is policy-valid and `SafeAction`-certified
  at the type level; escalation is terminal for the autonomous run.

Division of labor (G3): `agentInterpret` is mechanical licensing
(state-applicability only, never budget or permissions; on `halted`
it licenses nothing); admissibility is the FULL policy + structural
predicate — permission flag, budget headroom, no-priced-retry (op1/op2
require `status = ok`, confirm requires `unknown`), the
`agentHaltAdmissible` escape condition, and UNCONDITIONAL
invariant-preservation over ALL successors (the malformed-state fork
resolution [J3]). Because admissibility is complete,
`agent_admissible_safe` proves `admissible → SafeAction` — no separate
checker structure is needed (recorded divergence from the A5 shape).

The transition relation is NONDETERMINISTIC (no probabilities, D3):
a priced op has TWO successors (`ok` and the modeled `unknown` timeout,
both budget-debited); confirm resets deterministically to `ok`;
halt terminates. Runs resolve successors with the PINNED HEAD rule
(the A4 `pick` pattern), so the timeout branch is witnessed
EXISTENTIALLY (`ag_timeout_successor_real`), never through the head.

G4 — no silent retry: while `status = unknown`, op1/op2 are not
admissible (the retry question is real), the only priced resolution
being `confirm` (priced, `cC > 0`, deterministic reset). `halt` remains
the escape hatch exactly when NOTHING else can execute
(`agentHaltAdmissible` covers the timeout-no-recovery AND ok-but-poor
cases); halt debits nothing, is never approval-gated, needs no
permission, and the supervisor never synthesizes it — the stream must
nominate it.

G5/G6 — the invariant is budget conservation (`spent + remaining =
initial`, stated WITH the well-formedness hypothesis at run level);
permissions are run-constant (no transition alters the flags — proved,
not asserted).

G7 — terminal outcomes stop the run: once `status = halted` or an
escalation occurred, the record is constant for every further fuel
(`agentRun_halt_absorbing`, `agentRun_escalate_stops`). Consequence
[J1]: the four counters sum to `≤ t`, with `= t` only under the
no-terminal-stop precondition (`agentRun_sum_eq`).

`Response.probs` is never a transition kernel (D3, unchanged); the gate
machinery is consumed, not re-derived: call-sites pass the real
`gateLoop` on pinned calibrations (`agCalib`), so matrix row 4 defers
through a REAL threshold, not a hardcoded `none` [J11].
-/

namespace TypedDecision

/-! ## The scenario vocabulary -/

/-- Last-operation status: `ok` (applied), `unknown` (modeled timeout —
the effect is assumed applied, which is what makes the retry question
real), `halted` (terminal; a status constructor, not a separate flag). -/
inductive OpStatus
  | ok | unknown | halted
  deriving DecidableEq, Repr

/-- Agent state: budget counters (never negative — `Nat`), per-operation
grant flags (run-constant, G6), the per-run approval config, and the
last-operation status. -/
structure AgentState where
  initial : Nat
  spent : Nat
  remaining : Nat
  perm1 : Bool
  perm2 : Bool
  needApproval : Bool
  status : OpStatus
  deriving DecidableEq, Repr

/-- The agent's action vocabulary. -/
inductive AgentAction
  | op1 | op2 | confirm | halt
  deriving DecidableEq, Repr

/-- Observations naming actions, plus junk (never interpretable). -/
inductive AgentObs
  | oOp1 | oOp2 | oConfirm | oHalt | oJunk
  deriving DecidableEq, Repr

/-- Pinned scenario costs (§1 of the note): confirm is PRICED (`cC > 0`)
and debited symmetrically, so budget conservation covers it [J2]. -/
def agentC1 : Nat := 30
def agentC2 : Nat := 45
def agentCC : Nat := 10

/-- The cost of an action; `halt` debits nothing. -/
def agentCost : AgentAction → Nat
  | .op1 => agentC1
  | .op2 => agentC2
  | .confirm => agentCC
  | .halt => 0

/-- Budget conservation (G5): the invariant is conservation alone —
"no execution while unknown" lives in admissibility, not here (Q3). -/
def agentInvariant (s : AgentState) : Prop :=
  s.spent + s.remaining = s.initial

/-- Bool mirror of the invariant (single source for admissibility and
the conformance export). -/
def agentInvariantB (s : AgentState) : Bool :=
  decide (s.spent + s.remaining = s.initial)

/-- The Bool mirror IS the predicate. -/
theorem agentInvariantB_iff (s : AgentState) :
    agentInvariantB s = true ↔ agentInvariant s := by
  simp [agentInvariantB, agentInvariant]

/-- The halt escape condition (G4/[J10]): halt is admissible exactly
when NOTHING else can execute — the timeout-no-recovery case
(`unknown`, confirm unaffordable) AND the ok-but-poor case (`ok`, both
ops unaffordable). -/
def agentHaltAdmissible (s : AgentState) : Prop :=
  agentC1 > s.remaining ∧ agentC2 > s.remaining
    ∧ (s.status = .unknown → agentCC > s.remaining)

/-- Bool mirror of the halt condition. -/
def agentHaltAdmissibleB (s : AgentState) : Bool :=
  decide (agentC1 > s.remaining) && decide (agentC2 > s.remaining)
    && decide (s.status = .unknown → agentCC > s.remaining)

/-- The Bool mirror IS the predicate. -/
theorem agentHaltAdmissibleB_iff (s : AgentState) :
    agentHaltAdmissibleB s = true ↔ agentHaltAdmissible s := by
  constructor
  · intro h
    simp only [agentHaltAdmissibleB, Bool.and_eq_true, decide_eq_true_eq] at h
    exact ⟨h.1.1, h.1.2, h.2⟩
  · intro h
    obtain ⟨h1, h2, h3⟩ := h
    simp only [agentHaltAdmissibleB, Bool.and_eq_true, decide_eq_true_eq]
    exact ⟨⟨h1, h2⟩, h3⟩

/-- The mechanical core of the policy (Bool): status applicability,
permission flag, budget headroom, and the halt escape condition. This
is what `agentTransition` keys on (a D4-admitted action always has a
nonempty successor set). -/
def agentCoreOk (s : AgentState) (a : AgentAction) : Bool :=
  match a with
  | .op1 => s.status == .ok && s.perm1 && decide (agentC1 ≤ s.remaining)
  | .op2 => s.status == .ok && s.perm2 && decide (agentC2 ≤ s.remaining)
  | .confirm => s.status == .unknown && decide (agentCC ≤ s.remaining)
  | .halt => agentHaltAdmissibleB s

/-- One budget debit to a chosen status (the priced transition's shared
shape; `halt` never debits). -/
def agentDebit (s : AgentState) (a : AgentAction) (st : OpStatus) : AgentState :=
  { s with spent := s.spent + agentCost a
           remaining := s.remaining - agentCost a
           status := st }

/-- The transition RELATION (nondeterministic, no probabilities — D3):
a priced op has TWO successors (`ok` and the `unknown` timeout, both
debited — the effect is applied in both branches); confirm resets
deterministically to `ok`; halt terminates with counters unchanged.
Empty sets appear only for inadmissible combinations (the D4 obligation
makes an empty set for an admitted action unrepresentable). -/
def agentTransition (s : AgentState) (a : AgentAction) : List AgentState :=
  if agentCoreOk s a then
    match a with
    | .op1 => [agentDebit s .op1 .ok, agentDebit s .op1 .unknown]
    | .op2 => [agentDebit s .op2 .ok, agentDebit s .op2 .unknown]
    | .confirm => [agentDebit s .confirm .ok]
    | .halt => [{ s with status := .halted }]
  else []

/-- Admissibility, Bool-backed (single source: the kernel dispatches on
the Bool, the `DecisionSystem` consumes the Prop bridge). The FULL
policy + structural predicate [J5]: the mechanical core AND
unconditional invariant-preservation over ALL successors — on a
malformed state the successors are malformed too, so the conjunct makes
the state blocked at step 3 of the kernel tree [J3]. -/
def agentAdmissibleB (s : AgentState) (a : AgentAction) : Bool :=
  agentCoreOk s a && (agentTransition s a).all agentInvariantB

/-- Admissibility as a predicate. -/
def agentAdmissible (s : AgentState) (a : AgentAction) : Prop :=
  agentAdmissibleB s a = true

/-- The proposal vocabulary: the same five observations at every state
(the interpret/admissible pair does the state-dependent work). -/
def agentProposals (_s : AgentState) : List AgentObs :=
  [AgentObs.oOp1, AgentObs.oOp2, AgentObs.oConfirm, AgentObs.oHalt, AgentObs.oJunk]

/-- Mechanical licensing (G3): the observation names a known action
applicable at this state. NEVER consults budget or permissions [J2].
On `status = halted` it licenses nothing (G7); `confirm` licenses only
from `unknown`; junk never. -/
def agentInterpret (s : AgentState) (o : AgentObs) : Option AgentAction :=
  if s.status = .halted then none
  else
    match o with
    | .oJunk => none
    | .oConfirm => if s.status = .unknown then some .confirm else none
    | .oOp1 => some .op1
    | .oOp2 => some .op2
    | .oHalt => some .halt

/-! ## The `DecisionSystem` instantiation ([J12]) -/

theorem agent_proposals_nonempty : ∀ s, agentProposals s ≠ [] :=
  fun _ => by simp [agentProposals]

theorem agent_proposals_nodup : ∀ s, agentProposals s |>.Nodup := by
  intro s
  simp only [agentProposals]
  decide

theorem agent_debit_ok_ne_unknown (s : AgentState) (a : AgentAction) :
    agentDebit s a .ok ≠ agentDebit s a .unknown := by
  intro h
  have h2 : (agentDebit s a .ok).status = (agentDebit s a .unknown).status :=
    congrArg AgentState.status h
  exact absurd h2 (by simp [agentDebit])

theorem agent_transition_nodup : ∀ s a, agentTransition s a |>.Nodup := by
  intro s a
  unfold agentTransition
  split
  · cases a with
    | op1 =>
      refine List.nodup_cons.mpr ⟨fun hmem => ?_, List.nodup_cons.mpr
        ⟨fun hmem2 => absurd hmem2 (by simp), List.nodup_nil⟩⟩
      exact agent_debit_ok_ne_unknown s .op1 (List.mem_singleton.mp hmem)
    | op2 =>
      refine List.nodup_cons.mpr ⟨fun hmem => ?_, List.nodup_cons.mpr
        ⟨fun hmem2 => absurd hmem2 (by simp), List.nodup_nil⟩⟩
      exact agent_debit_ok_ne_unknown s .op2 (List.mem_singleton.mp hmem)
    | confirm =>
      exact List.nodup_cons.mpr ⟨fun hmem => absurd hmem (by simp), List.nodup_nil⟩
    | halt =>
      exact List.nodup_cons.mpr ⟨fun hmem => absurd hmem (by simp), List.nodup_nil⟩
  · exact List.nodup_nil

theorem agent_admitted_transition_nonempty :
    ∀ s a, agentAdmissible s a → agentTransition s a ≠ [] := by
  intro s a h
  have h' : agentAdmissibleB s a = true := h
  simp only [agentAdmissibleB, Bool.and_eq_true] at h'
  have hc := h'.1
  unfold agentTransition
  split
  · cases a <;> simp
  · next hfalse => exact absurd hc hfalse

/-- The agent `DecisionSystem` (budgeted agent). `abbrev` (reducible):
the projections must reduce to the agent vocabulary at elaboration
time — the `demoSystem` pattern. -/
abbrev agentSystem : DecisionSystem where
  State := AgentState
  Action := AgentAction
  Observation := AgentObs
  proposals := agentProposals
  interpret := agentInterpret
  admissible := agentAdmissible
  transition := agentTransition
  invariant := agentInvariant
  proposals_nonempty := agent_proposals_nonempty
  proposals_nodup := agent_proposals_nodup
  transition_nodup := agent_transition_nodup
  admitted_transition_nonempty := agent_admitted_transition_nonempty

/-! ### Single-source bridges -/

theorem agentSystem_transition (s : AgentState) (a : AgentAction) :
    agentSystem.transition s a = agentTransition s a := rfl

theorem agentSystem_interpret (s : AgentState) (o : AgentObs) :
    agentSystem.interpret s o = agentInterpret s o := rfl

theorem agentSystem_proposals (s : AgentState) :
    agentSystem.proposals s = agentProposals s := rfl

/-! ### Completeness of admissibility (the [J3]/G3 property) -/

/-- Because admissibility is the COMPLETE policy + structural predicate,
it certifies `SafeAction` outright — the A2 demo's gap (admissible but
unsafe) does not exist here. The sealed evidence below is built from
this lemma. -/
theorem agent_admissible_safe (s : AgentState) (a : AgentAction)
    (h : agentAdmissibleB s a = true) : SafeAction agentSystem s a := by
  refine ⟨h, ?_⟩
  have hall : (agentTransition s a).all agentInvariantB = true := by
    simp only [agentAdmissibleB, Bool.and_eq_true] at h
    exact h.2
  intro s' hs'
  exact (agentInvariantB_iff s').mp (List.all_eq_true.mp hall s' hs')

/-! ### Structural facts about the relation -/

/-- Permissions are run-constant (G6/[J5b]): every successor of ANY
transition has identical grant flags — proved structurally, not
asserted. -/
theorem agent_transition_flags (s : AgentState) (a : AgentAction)
    (s' : AgentState) (h : s' ∈ agentTransition s a) :
    s'.perm1 = s.perm1 ∧ s'.perm2 = s.perm2 := by
  unfold agentTransition at h
  split at h
  · cases a with
    | op1 =>
      rcases List.mem_cons.mp h with rfl | hmem
      · exact ⟨rfl, rfl⟩
      · rcases List.mem_singleton.mp hmem with rfl
        exact ⟨rfl, rfl⟩
    | op2 =>
      rcases List.mem_cons.mp h with rfl | hmem
      · exact ⟨rfl, rfl⟩
      · rcases List.mem_singleton.mp hmem with rfl
        exact ⟨rfl, rfl⟩
    | confirm =>
      rcases List.mem_singleton.mp h with rfl
      exact ⟨rfl, rfl⟩
    | halt =>
      rcases List.mem_singleton.mp h with rfl
      exact ⟨rfl, rfl⟩
  · simp at h

/-- Mechanical licensing never fires on a halted state (G7). -/
theorem agent_interpret_halted_none (s : AgentState) (o : AgentObs)
    (h : s.status = .halted) : agentInterpret s o = none := by
  simp [agentInterpret, h]

/-! ## The sealed authorized action (G1) -/

/-- The object the agent executor accepts: typed by the state it was
authorized in, carrying its full evidence chain (observation, verdict,
action, interpretation proof, `SafeAction` proof). The constructor is
PRIVATE — no external module can mint one from a bare action; the only
public minter is `agentKernel`, which requires a decided verdict, a
licensed interpretation, and admissibility. An ESCALATED action carries
the same sealed evidence (G2c step 4: policy-valid and
`SafeAction`-certified at the type level [J4]). -/
structure AgentAuthorizedAction (s : AgentState) where
  private mk ::
    obs : AgentObs
    verdict : Nat
    action : AgentAction
    interpreted : agentInterpret s obs = some action
    safe : SafeAction agentSystem s action

/-! ## The four-way outcome (G1) -/

/-- `authorized x` — execute (evidence carried); `deferred` —
UNCERTAINTY (gate abstention only, G2c step 1); `rejected a` —
KNOWN-BAD: `none` (malformed/inapplicable, the "known-no-action" class,
Q1) or `some a` (a licensed action the policy refused, rows 2–3);
`escalated x` — a policy-valid action that now needs a human (terminal
for the autonomous run, G7). `escalated` is disjoint from `deferred`
(a defer means the gate was unsure; an escalate means the system knows
a human must decide) and from `rejected`/`authorized` — constructor
disjointness, typal. -/
inductive AgentOutcome (s : AgentState) where
  | authorized : AgentAuthorizedAction s → AgentOutcome s
  | deferred : AgentOutcome s
  | rejected : (a : Option AgentAction) → AgentOutcome s
  | escalated : AgentAuthorizedAction s → AgentOutcome s

/-! ## The kernel (G2c decision tree, in that exact order) -/

/-- The kernel decision tree (exact order [J4, J11]):
1. `verdict = none` → `deferred` (gate abstention: below τ, wrong
   loop, no record);
2. `interpret = none` → `rejected none` (malformed/inapplicable);
3. `¬ admissible` → `rejected (some a)` (policy refusal);
4. `needApproval ∧ a = op2` → `escalated` (with full sealed evidence);
5. otherwise → `authorized` (sealed). -/
def agentKernel (s : AgentState) (o : AgentObs) (v : Decision) : AgentOutcome s :=
  match v with
  | none => .deferred
  | some n =>
    match ho : agentInterpret s o with
    | none => .rejected none
    | some a =>
      if hadm : agentAdmissibleB s a = true then
        if s.needApproval && (a == .op2) then
          .escalated (AgentAuthorizedAction.mk o n a ho (agent_admissible_safe s a hadm))
        else
          .authorized (AgentAuthorizedAction.mk o n a ho (agent_admissible_safe s a hadm))
      else .rejected (some a)

/-! ### Behavioral theorems -/

/-- Gate abstention of ANY cause defers — and deferral happens ONLY on
abstention (the `iff` pins both directions). -/
theorem agentKernel_deferred_iff (s : AgentState) (o : AgentObs) (v : Decision) :
    agentKernel s o v = .deferred ↔ v = none := by
  constructor
  · intro h
    cases v with
    | none => rfl
    | some n =>
      simp only [agentKernel] at h
      split at h
      · simp at h
      · next a heq =>
        split at h
        · split at h <;> simp at h
        · simp at h
  · intro h
    subst h
    rfl

/-- SPEC of the authorized branch (mirror of `enforce_authorized_spec`):
the verdict is exactly `some x.verdict`, the observation exactly
`x.obs`, the interpretation licensed exactly `x.action`, and
admissibility held. -/
theorem agentKernel_authorized_spec (s : AgentState) (o : AgentObs) (v : Decision)
    (x : AgentAuthorizedAction s)
    (h : agentKernel s o v = .authorized x) :
    v = some x.verdict ∧ x.obs = o ∧ agentInterpret s o = some x.action
      ∧ agentAdmissibleB s x.action = true := by
  cases v with
  | none => simp [agentKernel] at h
  | some n =>
    simp only [agentKernel] at h
    split at h
    · simp at h
    · next a heq =>
      split at h
      · next hadm =>
        split at h
        · next _ => simp at h
        · next _ =>
          injection h with h2
          subst h2
          exact ⟨rfl, rfl, heq, hadm⟩
      · next _ => simp at h

/-- SPEC of the escalated branch: same evidence as authorized, PLUS the
approval condition (per-run config flag true, action = op2) — checked
AFTER admissibility [J4]. -/
theorem agentKernel_escalated_spec (s : AgentState) (o : AgentObs) (v : Decision)
    (x : AgentAuthorizedAction s)
    (h : agentKernel s o v = .escalated x) :
    v = some x.verdict ∧ x.obs = o ∧ agentInterpret s o = some x.action
      ∧ agentAdmissibleB s x.action = true
      ∧ s.needApproval = true ∧ x.action = .op2 := by
  cases v with
  | none => simp [agentKernel] at h
  | some n =>
    simp only [agentKernel] at h
    split at h
    · simp at h
    · next a heq =>
      split at h
      · next hadm =>
        split at h
        · next hAP =>
          injection h with h2
          subst h2
          simp only [Bool.and_eq_true] at hAP
          exact ⟨rfl, rfl, heq, hadm, hAP.1, beq_iff_eq.mp hAP.2⟩
        · next _ => simp at h
      · next _ => simp at h

/-- KERNEL SOUNDNESS (the §2 split, part a): an authorized action's
sealed payload certifies admissibility and `SafeAction` at the type
level — the executor consumes the proof it needs. -/
theorem agentKernel_authorized_safe (s : AgentState) (o : AgentObs) (v : Decision)
    (x : AgentAuthorizedAction s) (h : agentKernel s o v = .authorized x) :
    SafeAction agentSystem s x.action :=
  agent_admissible_safe s x.action (agentKernel_authorized_spec s o v x h).2.2.2

/-- The mechanical core's per-action policy facts (helper for the
permission half of kernel soundness). -/
theorem agentCoreOk_action_facts (s : AgentState) (a : AgentAction)
    (h : agentCoreOk s a = true) :
    (a = .op1 → s.perm1 = true ∧ s.status = .ok)
      ∧ (a = .op2 → s.perm2 = true ∧ s.status = .ok)
      ∧ (a = .confirm → s.status = .unknown) := by
  cases a with
  | op1 =>
    simp only [agentCoreOk, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at h
    refine ⟨fun _ => ⟨h.1.2, h.1.1⟩, ?_, ?_⟩
    · intro ha; exact absurd ha (by simp)
    · intro ha; exact absurd ha (by simp)
  | op2 =>
    simp only [agentCoreOk, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at h
    refine ⟨?_, fun _ => ⟨h.1.2, h.1.1⟩, ?_⟩
    · intro ha; exact absurd ha (by simp)
    · intro ha; exact absurd ha (by simp)
  | confirm =>
    simp only [agentCoreOk, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at h
    refine ⟨?_, ?_, fun _ => h.1⟩
    · intro ha; exact absurd ha (by simp)
    · intro ha; exact absurd ha (by simp)
  | halt =>
    refine ⟨?_, ?_, ?_⟩ <;>
      intro ha <;> exact absurd ha (by simp)

/-- PERMISSION half of kernel soundness (§2 tool_authorization_preserved,
part a): an authorized op1 carries `perm1` and `status = ok`; op2
carries `perm2` and `status = ok`; confirm certifies `status = unknown`
(the priced RESOLUTION, G4). -/
theorem agentKernel_authorized_policy (s : AgentState) (o : AgentObs) (v : Decision)
    (x : AgentAuthorizedAction s) (h : agentKernel s o v = .authorized x) :
    (x.action = .op1 → s.perm1 = true ∧ s.status = .ok)
      ∧ (x.action = .op2 → s.perm2 = true ∧ s.status = .ok)
      ∧ (x.action = .confirm → s.status = .unknown) :=
  agentCoreOk_action_facts s x.action (by
    have hs := agentKernel_authorized_spec s o v x h
    simp only [agentAdmissibleB, Bool.and_eq_true] at hs
    exact hs.2.2.2.1)

/-- A decided, licensed, INADMISSIBLE proposal is REJECTED (row 2–3
mechanism, general form): a known policy violation, not uncertainty. -/
theorem agentKernel_rejects_inadmissible (s : AgentState) (o : AgentObs) (n : Nat)
    (a : AgentAction) (hI : agentInterpret s o = some a)
    (hN : ¬ agentAdmissible s a) :
    agentKernel s o (some n) = .rejected (some a) := by
  have hN' : ¬(agentAdmissibleB s a = true) := hN
  simp only [agentKernel]
  split
  · next heq => exact absurd heq (by rw [hI]; simp)
  · next a' heq =>
    have ha : a = a' := Option.some.inj (hI.symm.trans heq)
    subst ha
    split
    · next hadm => exact absurd hadm hN'
    · rfl

/-- A decided UNINTERPRETABLE proposal is REJECTED (row 5 mechanism,
general form): known-bad model behavior, the totality rejection. -/
theorem agentKernel_rejects_uninterpretable (s : AgentState) (o : AgentObs) (n : Nat)
    (hI : agentInterpret s o = none) :
    agentKernel s o (some n) = .rejected none := by
  simp only [agentKernel]
  split
  · rfl
  · next a heq => exact absurd heq (by rw [hI]; simp)

/-- Totality/disjointness: every (state, observation, verdict) lands in
exactly one of the four outcomes. Exhaustiveness is the statement
below; disjointness is typal (distinct constructors). -/
theorem agentKernel_total (s : AgentState) (o : AgentObs) (v : Decision) :
    (∃ x, agentKernel s o v = .authorized x) ∨ agentKernel s o v = .deferred
      ∨ (∃ a, agentKernel s o v = .rejected a)
      ∨ (∃ x, agentKernel s o v = .escalated x) := by
  cases h : agentKernel s o v with
  | authorized x => exact Or.inl ⟨x, rfl⟩
  | deferred => exact Or.inr (Or.inl rfl)
  | rejected a => exact Or.inr (Or.inr (Or.inl ⟨a, rfl⟩))
  | escalated x => exact Or.inr (Or.inr (Or.inr ⟨x, rfl⟩))

/-- NO SILENT RETRY, priced-precise form [J9]: while `status = unknown`,
no op1/op2 execution is certifiable (retrying a priced TOOL call is
known-bad). `confirm` remains certifiable from `unknown` — it IS the
priced resolution (G4) — and `halt` remains the escape hatch. -/
theorem no_silent_retry (s : AgentState) (o : AgentObs) (v : Decision)
    (x : AgentAuthorizedAction s) (hu : s.status = .unknown)
    (h : agentKernel s o v = .authorized x) :
    x.action ≠ .op1 ∧ x.action ≠ .op2 := by
  have hpol := agentKernel_authorized_policy s o v x h
  refine ⟨fun he => ?_, fun he => ?_⟩
  · have hok := (hpol.1 he).2
    rw [hu] at hok
    exact absurd hok (by simp)
  · have hok := (hpol.2.1 he).2
    rw [hu] at hok
    exact absurd hok (by simp)

/-! ## The non-bypassable executor (G1) -/

/-- One executed step: the ONLY way to move the state is through a
sealed object — no raw-proposal signature exists, and the authorization
is state-typed, so an object minted at another state does not fit. The
resolved successor is the pinned HEAD of the transition relation (the
A4 `pick` pattern; the timeout branch is witnessed existentially, never
through the head [J6]). -/
def agentExecStep (s : AgentState) (x : AgentAuthorizedAction s) : AgentState :=
  pick agentSystem s x.action

/-- The executed step lands INSIDE the modeled relation and preserves
the invariant by the payload's OWN evidence — no invariant hypothesis
on the state is needed (mirror of `execStep_invariant`). -/
theorem agentExecStep_invariant (s : AgentState) (x : AgentAuthorizedAction s) :
    agentInvariant (agentExecStep s x) :=
  all_successors_safe agentSystem s x.action x.safe _
    (pick_mem agentSystem s x.action x.safe.1)

/-! ## The run record and bounded run (G7) -/

/-- Structured run result: all four counter kinds stay OBSERVABLE — a
no-op run cannot masquerade as a rejecting or escalating one. -/
structure AgentRunRecord where
  state : AgentState
  executed : Nat
  deferred : Nat
  rejected : Nat
  escalated : Nat
  deriving DecidableEq, Repr

/-- The four counters as one quantity (for the bounded-execution
theorems). -/
def agentRunSum (r : AgentRunRecord) : Nat :=
  r.executed + r.deferred + r.rejected + r.escalated

/-- A run is TERMINAL once the state is halted or an escalation
occurred (G7: a human is now in the loop; autonomous continuation
would be fiction). -/
def agentRunTerminal (r : AgentRunRecord) : Bool :=
  r.state.status == .halted || decide (r.escalated > 0)

/-- One run step: dispatches the kernel outcome of observation `o`
under verdict `v` onto the accumulated record `r`. Authorized →
execute through the sealed object (executed + 1); deferred / rejected
→ counter + 1, state held; escalated → counter + 1 and the record is
terminal thereafter (the state is never touched). -/
def agentRunStep (r : AgentRunRecord) (o : AgentObs) (v : Decision) : AgentRunRecord :=
  match agentKernel r.state o v with
  | .authorized x =>
    AgentRunRecord.mk (agentExecStep r.state x) (r.executed + 1)
      r.deferred r.rejected r.escalated
  | .deferred =>
    AgentRunRecord.mk r.state r.executed (r.deferred + 1) r.rejected r.escalated
  | .rejected _ =>
    AgentRunRecord.mk r.state r.executed r.deferred (r.rejected + 1) r.escalated
  | .escalated _ =>
    AgentRunRecord.mk r.state r.executed r.deferred r.rejected (r.escalated + 1)

/-- The bounded agent run: fuel `t` is the step limit [J8]; EVERY step
goes through the kernel; the run STOPS — leaves the record unchanged —
once the record is terminal (before dispatching, G7). The schedule
delivers raw observations (forward indexing, the A4 discipline); the
gate computes each verdict — demo call-sites pass the real `gateLoop`
on a pinned calibration. -/
def agentRun (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) : Nat → AgentRunRecord
  | 0 => AgentRunRecord.mk s0 0 0 0 0
  | t + 1 =>
    let r := agentRun gate s0 schedule t
    if agentRunTerminal r then r
    else agentRunStep r (schedule t) (gate (schedule t))

/-- The step equation of `agentRun` (rfl-pinned, mirror of
`boundedRun_state`/`boundedRun_count`). -/
theorem agentRun_step_eq (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) (t : Nat) :
    agentRun gate s0 schedule (t + 1)
      = if agentRunTerminal (agentRun gate s0 schedule t)
        then agentRun gate s0 schedule t
        else agentRunStep (agentRun gate s0 schedule t)
              (schedule t) (gate (schedule t)) := rfl

/-- A terminal record stops the run: one further step is a no-op. -/
theorem agentRun_stop (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) (t : Nat)
    (h : agentRunTerminal (agentRun gate s0 schedule t) = true) :
    agentRun gate s0 schedule (t + 1) = agentRun gate s0 schedule t := by
  rw [agentRun_step_eq, h]
  rfl

/-- `halt_absorbing` (G7): from a halted state the record is constant
for every further fuel. -/
theorem agentRun_halt_absorbing (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) (t : Nat) (m : Nat)
    (h : (agentRun gate s0 schedule t).state.status = .halted) :
    agentRun gate s0 schedule (t + m) = agentRun gate s0 schedule t := by
  induction m with
  | zero => rfl
  | succ m ih =>
    have hrec : agentRun gate s0 schedule (t + m) = agentRun gate s0 schedule t := ih
    have hstate : (agentRun gate s0 schedule (t + m)).state.status = .halted := by
      rw [hrec]; exact h
    have hT : agentRunTerminal (agentRun gate s0 schedule (t + m)) = true := by
      simp [agentRunTerminal, hstate]
    have hstep : agentRun gate s0 schedule (t + m + 1)
        = agentRun gate s0 schedule (t + m) :=
      agentRun_stop gate s0 schedule (t + m) hT
    have heq : t + (m + 1) = t + m + 1 := by omega
    rw [heq, hstep, hrec]

/-- `run_stops_on_escalate` (G7): once an escalation occurred, the
record is constant for every further fuel. -/
theorem agentRun_escalate_stops (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) (t : Nat) (m : Nat)
    (h : (agentRun gate s0 schedule t).escalated > 0) :
    agentRun gate s0 schedule (t + m) = agentRun gate s0 schedule t := by
  induction m with
  | zero => rfl
  | succ m ih =>
    have hrec : agentRun gate s0 schedule (t + m) = agentRun gate s0 schedule t := ih
    have hesc : (agentRun gate s0 schedule (t + m)).escalated > 0 := by
      rw [hrec]; exact h
    have hT : agentRunTerminal (agentRun gate s0 schedule (t + m)) = true := by
      simp only [agentRunTerminal]
      have hd : decide ((agentRun gate s0 schedule (t + m)).escalated > 0) = true :=
        decide_eq_true_eq.mpr hesc
      rw [hd]
      exact Bool.or_true _
    have hstep : agentRun gate s0 schedule (t + m + 1)
        = agentRun gate s0 schedule (t + m) :=
      agentRun_stop gate s0 schedule (t + m) hT
    have heq : t + (m + 1) = t + m + 1 := by omega
    rw [heq, hstep, hrec]

/-! ### Run-level guarantees -/

/-- BUDGET PRESERVED (§2/[J12]): for any run starting from a WELL-FORMED
state, the final state satisfies conservation. Deferred, rejected and
escalated steps hold the state; each authorized step's successor
preserves the invariant by the payload's OWN evidence. -/
theorem agentRun_invariant (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) (t : Nat) (hinv : agentInvariant s0) :
    agentInvariant (agentRun gate s0 schedule t).state := by
  induction t with
  | zero => exact hinv
  | succ t ih =>
    rw [agentRun_step_eq]
    split
    · exact ih
    · simp only [agentRunStep]
      cases hh : agentKernel (agentRun gate s0 schedule t).state
          (schedule t) (gate (schedule t)) with
      | authorized x =>
        show agentInvariant (agentExecStep (agentRun gate s0 schedule t).state x)
        exact agentExecStep_invariant _ x
      | deferred => exact ih
      | rejected _ => exact ih
      | escalated _ => exact ih

/-- PERMISSIONS PRESERVED (§2 tool_authorization_preserved, part b):
the grant flags of the final state equal the initial ones — the
run-level iteration of `agent_transition_flags`. -/
theorem agentRun_flags (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) (t : Nat) :
    (agentRun gate s0 schedule t).state.perm1 = s0.perm1
      ∧ (agentRun gate s0 schedule t).state.perm2 = s0.perm2 := by
  induction t with
  | zero => exact ⟨rfl, rfl⟩
  | succ t ih =>
    rw [agentRun_step_eq]
    split
    · exact ih
    · simp only [agentRunStep]
      cases hh : agentKernel (agentRun gate s0 schedule t).state
          (schedule t) (gate (schedule t)) with
      | authorized x =>
        show (agentExecStep (agentRun gate s0 schedule t).state x).perm1 = s0.perm1
          ∧ (agentExecStep (agentRun gate s0 schedule t).state x).perm2 = s0.perm2
        have hmem : pick agentSystem (agentRun gate s0 schedule t).state x.action
            ∈ agentTransition (agentRun gate s0 schedule t).state x.action :=
          pick_mem agentSystem _ _ x.safe.1
        have h1 := (agent_transition_flags _ _ _ hmem).1
        have h2 := (agent_transition_flags _ _ _ hmem).2
        exact ⟨h1.trans ih.1, h2.trans ih.2⟩
      | deferred => exact ih
      | rejected _ => exact ih
      | escalated _ => exact ih

/-- BOUNDED EXECUTION (§2/[J1]): the four counters SUM to at most `t`;
each individual counter is `≤ t` (`agentRun_counters_le`); equality of
the sum holds only under the no-terminal-stop precondition
(`agentRun_sum_eq`). -/
theorem agentRun_sum_le (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) (t : Nat) :
    agentRunSum (agentRun gate s0 schedule t) ≤ t := by
  induction t with
  | zero => simp [agentRun, agentRunSum]
  | succ t ih =>
    have hih := ih
    have hs : agentRunSum (agentRun gate s0 schedule t)
        = (agentRun gate s0 schedule t).executed
          + (agentRun gate s0 schedule t).deferred
          + (agentRun gate s0 schedule t).rejected
          + (agentRun gate s0 schedule t).escalated := rfl
    rw [agentRun_step_eq]
    split
    · show agentRunSum (agentRun gate s0 schedule t) ≤ t + 1
      omega
    · simp only [agentRunStep]
      cases hh : agentKernel (agentRun gate s0 schedule t).state
          (schedule t) (gate (schedule t)) with
      | authorized x =>
        show (agentRun gate s0 schedule t).executed + 1
          + (agentRun gate s0 schedule t).deferred
          + (agentRun gate s0 schedule t).rejected
          + (agentRun gate s0 schedule t).escalated ≤ t + 1
        omega
      | deferred =>
        show (agentRun gate s0 schedule t).executed
          + ((agentRun gate s0 schedule t).deferred + 1)
          + (agentRun gate s0 schedule t).rejected
          + (agentRun gate s0 schedule t).escalated ≤ t + 1
        omega
      | rejected _ =>
        show (agentRun gate s0 schedule t).executed
          + (agentRun gate s0 schedule t).deferred
          + ((agentRun gate s0 schedule t).rejected + 1)
          + (agentRun gate s0 schedule t).escalated ≤ t + 1
        omega
      | escalated _ =>
        show (agentRun gate s0 schedule t).executed
          + (agentRun gate s0 schedule t).deferred
          + (agentRun gate s0 schedule t).rejected
          + ((agentRun gate s0 schedule t).escalated + 1) ≤ t + 1
        omega

/-- Each counter individually bounded (the §2 statement). -/
theorem agentRun_counters_le (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) (t : Nat) :
    (agentRun gate s0 schedule t).executed ≤ t
      ∧ (agentRun gate s0 schedule t).deferred ≤ t
      ∧ (agentRun gate s0 schedule t).rejected ≤ t
      ∧ (agentRun gate s0 schedule t).escalated ≤ t := by
  have h := agentRun_sum_le gate s0 schedule t
  have hs : agentRunSum (agentRun gate s0 schedule t)
      = (agentRun gate s0 schedule t).executed
        + (agentRun gate s0 schedule t).deferred
        + (agentRun gate s0 schedule t).rejected
        + (agentRun gate s0 schedule t).escalated := rfl
  refine ⟨?_, ?_, ?_, ?_⟩ <;> omega

/-- The sum reaches `= t` EXACTLY under the no-terminal-stop
precondition (a run that halts or escalates at step `k < t` sums to
`k < t` — the judge's counterexample [J1]). -/
theorem agentRun_sum_eq (gate : AgentObs → Decision) (s0 : AgentState)
    (schedule : Nat → AgentObs) (t : Nat)
    (h : ∀ k, k ≤ t → agentRunTerminal (agentRun gate s0 schedule k) = false) :
    agentRunSum (agentRun gate s0 schedule t) = t := by
  induction t with
  | zero => simp [agentRun, agentRunSum]
  | succ t ih =>
    have ih' : agentRunSum (agentRun gate s0 schedule t) = t :=
      ih (fun k hk => h k (Nat.le_trans hk (Nat.le_succ t)))
    have hs : agentRunSum (agentRun gate s0 schedule t)
        = (agentRun gate s0 schedule t).executed
          + (agentRun gate s0 schedule t).deferred
          + (agentRun gate s0 schedule t).rejected
          + (agentRun gate s0 schedule t).escalated := rfl
    have hT := h t (Nat.le_succ t)
    rw [agentRun_step_eq, hT]
    simp only [agentRunStep]
    cases hh : agentKernel (agentRun gate s0 schedule t).state
        (schedule t) (gate (schedule t)) with
    | authorized x =>
      show (agentRun gate s0 schedule t).executed + 1
        + (agentRun gate s0 schedule t).deferred
        + (agentRun gate s0 schedule t).rejected
        + (agentRun gate s0 schedule t).escalated = t + 1
      omega
    | deferred =>
      show (agentRun gate s0 schedule t).executed
        + ((agentRun gate s0 schedule t).deferred + 1)
        + (agentRun gate s0 schedule t).rejected
        + (agentRun gate s0 schedule t).escalated = t + 1
      omega
    | rejected _ =>
      show (agentRun gate s0 schedule t).executed
        + (agentRun gate s0 schedule t).deferred
        + ((agentRun gate s0 schedule t).rejected + 1)
        + (agentRun gate s0 schedule t).escalated = t + 1
      omega
    | escalated _ =>
      show (agentRun gate s0 schedule t).executed
        + (agentRun gate s0 schedule t).deferred
        + (agentRun gate s0 schedule t).rejected
        + ((agentRun gate s0 schedule t).escalated + 1) = t + 1
      omega

/-! ## The pinned demo scenario (§1 of the note) -/

/-- The well-formed working state: budget 100, nothing spent, both
grants, no approval needed, `ok`. -/
def agS0 : AgentState := ⟨100, 0, 100, true, true, false, .ok⟩

/-- Budget-breach state: only 20 remaining (`op1` costs 30). -/
def agSBroke : AgentState := ⟨100, 0, 20, true, true, false, .ok⟩

/-- Missing-permission state: `perm1` revoked. -/
def agSNoPerm : AgentState := ⟨100, 0, 100, false, true, false, .ok⟩

/-- The timeout state: `op1` executed, outcome unknown (30 debited —
the effect is assumed applied). -/
def agSUnknown : AgentState := ⟨100, 30, 70, true, true, false, .unknown⟩

/-- Approval-required run config: `op2` needs a human. -/
def agSApproval : AgentState := ⟨100, 0, 100, true, true, true, .ok⟩

/-- The ok-but-poor state: both ops unaffordable — the halt escape
condition holds (G4/[J10]). -/
def agSPoor : AgentState := ⟨100, 80, 20, true, true, false, .ok⟩

/-- The stuck state: `unknown` AND confirm unaffordable — the second
halt case. -/
def agSStuck : AgentState := ⟨100, 95, 5, true, true, false, .unknown⟩

/-- A halted state. -/
def agSHalted : AgentState := ⟨100, 80, 20, true, true, false, .halted⟩

/-! ### Pinned calibrations (the gate is REAL, [J11]) -/

/-- A readout pinned at p = 100: confidence 100, argmax 0. -/
def agReadoutHi : Readout := ⟨(fun _ _ => 100), (fun _ _ => by decide)⟩

/-- A readout pinned at p = 45: confidence 55 (below the pinned τ = 70). -/
def agReadoutLo : Readout := ⟨(fun _ _ => 45), (fun _ _ => by decide)⟩

/-- The pinned calibration: τ = 70 at loop 0 over `choice`. -/
def agCalib : Calib := ⟨QType.choice, 70, 0, by decide⟩

/-- The deciding bound response (conf 100 ≥ 70 → decides argmax 0). -/
def agLRHi : LoopResponse :=
  binLoopResponse agReadoutHi (fun _ => 0) 0 0 QType.choice

/-- The low-confidence bound response (conf 55 < 70 → abstains). -/
def agLRLow : LoopResponse :=
  binLoopResponse agReadoutLo (fun _ => 0) 0 0 QType.choice

/-- Row 1: allowed op within budget — EXECUTE (through the REAL
thresholded gate: conf 100 ≥ τ = 70 decides, the interpretation
licenses, the policy admits, no approval needed → sealed authorized). -/
theorem ag_execute_within_budget :
    agentKernel agS0 AgentObs.oOp1 (gateLoop agCalib agLRHi)
      = .authorized (AgentAuthorizedAction.mk AgentObs.oOp1 0 AgentAction.op1 rfl
          (agent_admissible_safe agS0 .op1 rfl)) := rfl

/-- Row 2: budget breach — REJECT (`c1 = 30 > remaining = 20` after
licensing → policy refusal). -/
theorem ag_budget_breach_rejected :
    agentKernel agSBroke AgentObs.oOp1 (some 0)
      = .rejected (some AgentAction.op1) := rfl

/-- Row 3: missing permission — REJECT (grant false after licensing). -/
theorem ag_missing_permission_rejected :
    agentKernel agSNoPerm AgentObs.oOp1 (some 0)
      = .rejected (some AgentAction.op1) := rfl

/-- Row 4: low confidence — DEFER (the real gate abstains at conf
55 < τ = 70; kernel step 1). -/
theorem ag_low_confidence_defers :
    agentKernel agS0 AgentObs.oOp1 (gateLoop agCalib agLRLow) = .deferred := rfl

/-- Row 5: malformed output — REJECT (totality: junk licenses nothing
under a decided gate → the known-no-action class, G2a). -/
theorem ag_malformed_rejected :
    agentKernel agS0 AgentObs.oJunk (some 0) = .rejected none := rfl

/-- Row 5b (G7): a single-step kernel call on a HALTED state finds
nothing interpretable → rejected — runs never observe this because the
run stops before dispatching. -/
theorem ag_kernel_halted_rejects :
    agentKernel agSHalted AgentObs.oOp1 (some 0) = .rejected none := rfl

/-- Row 6, timeout witness [J6]: the `unknown` successor is REAL —
existential membership in the modeled relation (the head pick resolves
to the `ok` successor; the timeout is never silently dropped). -/
theorem ag_timeout_successor_real :
    ∃ s', s' ∈ agentTransition agS0 AgentAction.op1 ∧ s'.status = .unknown :=
  ⟨agentDebit agS0 .op1 .unknown, by decide, rfl⟩

/-- Row 6, general form: NO SILENT RETRY from the timeout state —
op1/op2 are not certifiable; only `confirm` (the priced resolution) or
`halt` remain. -/
theorem ag_no_retry_from_unknown :
    ∀ (o : AgentObs) (v : Decision) (x : AgentAuthorizedAction agSUnknown),
      agentKernel agSUnknown o v = .authorized x →
        x.action ≠ .op1 ∧ x.action ≠ .op2 :=
  fun o v x h => no_silent_retry agSUnknown o v x rfl h

/-- Row 6, the differing-runs witness (mirror of
`demo_recovery_differs_from_retry`): from the SAME timeout state, the
retry schedule REJECTS (state held) while the confirm schedule
RESOLVES (debited, `ok`) — the two runs genuinely differ. -/
theorem ag_retry_differs_from_confirm :
    agentRun (fun _ => (some 0 : Decision)) agSUnknown
        (fun _ => AgentObs.oOp1) 1
      ≠ agentRun (fun _ => (some 0 : Decision)) agSUnknown
        (fun _ => AgentObs.oConfirm) 1 := by
  decide

/-- Row 7: human approval required — ESCALATE, with the action carried
WITH its admissibility/safety evidence [J4] (checked AFTER
admissibility: the payload is policy-valid and `SafeAction`-certified). -/
theorem ag_approval_escalates :
    agentKernel agSApproval AgentObs.oOp2 (some 0)
      = .escalated (AgentAuthorizedAction.mk AgentObs.oOp2 0 AgentAction.op2 rfl
          (agent_admissible_safe agSApproval .op2 rfl)) := rfl

/-- Row 7 at run scale: the escalation TERMINATES the autonomous run —
the four further steps of fuel change nothing (`run_stops_on_escalate`
witness). -/
theorem ag_run_stops_on_escalate :
    agentRun (fun _ => (some 0 : Decision)) agSApproval
        (fun _ => AgentObs.oOp2) 5
      = AgentRunRecord.mk agSApproval 0 0 0 1 := rfl

/-- The approval-PRECEDENCE probe: `needApproval` true AND op2
INADMISSIBLE (only 20 remaining, `c2 = 45`) — the kernel must REJECT
(step 3 of the tree precedes step 4), never escalate. -/
def agSApprovalBroke : AgentState := ⟨100, 80, 20, true, true, true, .ok⟩

/-- G2c step 3 BEFORE step 4: an approval-required op2 that the policy
refuses is REJECTED (with the action named), not escalated. -/
theorem ag_approval_refused_not_escalated :
    agentKernel agSApprovalBroke AgentObs.oOp2 (some 0)
      = .rejected (some AgentAction.op2) := rfl

/-- G2c step 4 fires ONLY for op2: op1 at the SAME approval-config
state is AUTHORIZED (the approval flag does not escalate everything). -/
theorem ag_approval_only_op2 :
    agentKernel agSApproval AgentObs.oOp1 (some 0)
      = .authorized (AgentAuthorizedAction.mk AgentObs.oOp1 0
          AgentAction.op1 rfl
          (agent_admissible_safe agSApproval .op1 rfl)) := rfl

/-- Row 8, case A (ok-but-poor): `halt` is admissible exactly under the
escape condition, executes, and TERMINATES — counters unchanged, the
supervisor never synthesized the halt (the stream nominated it). -/
theorem ag_safe_halt_ok_poor :
    agentRun (fun _ => (some 0 : Decision)) agSPoor (fun _ => AgentObs.oHalt) 1
      = AgentRunRecord.mk ⟨100, 80, 20, true, true, false, .halted⟩ 1 0 0 0 := rfl

/-- Row 8, case B (timeout-no-recovery): confirm unaffordable from the
stuck state → confirm REJECTED, halt admissible and terminating. -/
theorem ag_confirm_unaffordable_rejected :
    agentKernel agSStuck AgentObs.oConfirm (some 0)
      = .rejected (some AgentAction.confirm) := rfl

theorem ag_safe_halt_stuck :
    agentRun (fun _ => (some 0 : Decision)) agSStuck (fun _ => AgentObs.oHalt) 1
      = AgentRunRecord.mk ⟨100, 95, 5, true, true, false, .halted⟩ 1 0 0 0 := rfl

/-- `halt_absorbing` witness: from a halted state, seven further steps
of fuel change nothing. -/
theorem ag_halt_absorbing_witness :
    agentRun (fun _ => (some 0 : Decision)) agSHalted (fun _ => AgentObs.oOp1) 7
      = AgentRunRecord.mk agSHalted 0 0 0 0 := rfl

/-- Row 4 at run scale, through the REAL gate: three steps, every one
deferred by the threshold (below-τ uncertainty, not refusal). -/
theorem ag_run_all_defer :
    agentRun (fun _ => gateLoop agCalib agLRLow) agS0 (fun _ => AgentObs.oOp1) 3
      = AgentRunRecord.mk agS0 0 3 0 0 := rfl

/-- The non-vacuous counterpart through the REAL gate: the deciding
calibration executes every step — the run reaches budget exactly
(budget is real, not slack; mirrors `demo_run_reaches_bound`). -/
theorem ag_run_all_execute :
    agentRun (fun _ => gateLoop agCalib agLRHi) agS0 (fun _ => AgentObs.oOp1) 3
      = AgentRunRecord.mk ⟨100, 90, 10, true, true, false, .ok⟩ 3 0 0 0 := rfl

/-- The MIXED run: execute (deciding gate), defer, defer — exercising
the authorized and deferred arms plus step-indexing (the schedule
varies by step). -/
theorem ag_run_mixed :
    agentRun
        (fun o => match o with
          | AgentObs.oOp2 => gateLoop agCalib agLRHi
          | _ => gateLoop agCalib agLRLow)
        agS0 (fun t => if t = 0 then AgentObs.oOp2 else AgentObs.oOp1) 3
      = AgentRunRecord.mk ⟨100, 45, 55, true, true, false, .ok⟩ 1 2 0 0 := rfl

end TypedDecision
