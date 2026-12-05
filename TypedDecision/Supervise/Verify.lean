import TypedDecision.Supervise.Agent

/-!
# Supervise/Verify — the `t = 0` policy and domain checker

Configuration-time checker (issue #62; design note
`docs/supervise-verify-design.md`, judge-audited v2): given a
`PolicyConfig` and the initial agent state, decide — before the first
model call — whether the bounded closed world the policy induces is free
of the compositional defects per-call runtime middleware is structurally
blind to (the R49 allowlist-blocks-confirm deadlock; the 2-step solvency
trap). `verifyPolicy` returns `.ok`, or `.err` with a CONCRETE reachable
`WitnessTrace` (defect class, step-by-step path from `s0`, trapped
state).

Slice 1: the declared surface, the kernel mirrors, the
path-carrying frontier, checks V1–V4 and the witness-carrying result.
Slice 2 (theorems): the D-V-3 pointwise ties to the deployed kernel at
the demo config, the frontier invariant, the observation-path
equivalence for V2, the supervised-run predicate `cfgSupRun`, and the
non-vacuity witnesses (one passing config, one failing config per
class V1–V4, each verdict proved by `rfl` — the witnesses are real
checker outputs, not staged). The conformance bridge is slice 3.

Binding design decisions (D-V-1..D-V-8 in the design note):

* D-V-1 — the EXISTING `AgentState` / `AgentAction` / `OpStatus`
  vocabulary is reused verbatim; no second wire layer. The reachable
  state space is finite by construction (frontier expansion under
  `fuel`), so no state-enumeration table exists.
* D-V-2 — `PolicyConfig` is the whole declared surface; the worst-case
  debit is COMPUTED (`cfgCost`), never supplied. `allowlist.Nodup` is
  checked at t=0 as sanity only (duplicates are semantically inert).
  Zero-cost ops are harmless under a fuel bound and not checked; only
  `cC > 0` is load-bearing.
* D-V-3 — the kernel functions are parameterized mirrors of the
  `Agent.lean` shapes (`cfgCoreOk` / `cfgDebit` / `cfgTransition` /
  `cfgAdmissibleB`); slice 2 pins pointwise equalities at the demo
  config, so the certificate covers the DEPLOYED kernel.
* D-V-4 — the allowlist is a middleware layer OVER the kernel
  (`cfgEffectiveB = cfgAdmissibleB && allowlisted`), the arm-B `m1`
  placement; the layer whose compositional faults V2/V4 catch.
* D-V-5 — reachability is a path-carrying frontier with a PINNED
  exploration order (actions in declaration order; successors in
  transition order, `ok` first) and first-witness dedup by state —
  deterministic and export-stable; the Python mirror replicates the
  order literally.
* D-V-6 — no stored `safe` table exists, so the forged-table surface
  does not either: `cfgSafeB` is the integrity twin of `cfgAdmissibleB`
  (proved equal by `cfgSafeB_eq`). Runtime-checked at t=0: allowlist
  nodup, `cC > 0`, `s0` well-formed. D4 (`admitted → successors ≠ []`)
  is a theorem of the transition shape, not a check.
* D-V-7 — V2 (resolution coherence, `requireResolution`-parameterized:
  priced-confirm vs any-exit), V3 (worst-case 2-step timeout solvency,
  quantified over EFFECTIVELY-admissible ops only), V4 (bounded
  deadlock freedom, halt escape included only when halt survives the
  allowlist); `verifyPolicy` short-circuits V1 → V2 → V3 → V4.
* D-V-8 — `WitnessTrace`; the v3 trap lives at the decision-point state
  (one step BEFORE the `unknown` successor); a `v1` witness carries the
  empty path and `trapped = s0` (config defects are pre-run).
-/

namespace TypedDecision

/-- The pinned exploration order: declaration order of `AgentAction`
(D-V-5; replicated identically by the conformance mirror). -/
def verifyActions : List AgentAction := [.op1, .op2, .confirm, .halt]

/-- D-V-2: the declared policy surface — the whole configuration the
`t = 0` checker reasons about. -/
structure PolicyConfig where
  /-- cost of `op1` -/
  c1 : Nat
  /-- cost of `op2` -/
  c2 : Nat
  /-- cost of `confirm` (the priced resolution; `> 0` is load-bearing) -/
  cC : Nat
  /-- permission flag for `op1` (run-constant, G6) -/
  perm1 : Bool
  /-- permission flag for `op2` (run-constant, G6) -/
  perm2 : Bool
  /-- carried for the record; escalation is terminal (G2c), out of t=0 scope -/
  needApproval : Bool
  /-- the middleware layer's licenses (D-V-4) -/
  allowlist : List AgentAction
  /-- an `unknown` strand must be PRICED-resolved (confirm); when false,
  any exit — halt included — counts as resolved -/
  requireResolution : Bool
  /-- declared initial budget -/
  initial : Nat
  /-- step bound of the verified horizon -/
  fuel : Nat
  deriving DecidableEq, Repr

/-- The worst-case debit of an action: COMPUTED, never supplied (D-V-2)
— the debit is deterministic in amount; the nondeterminism lives in the
successor STATUS, not the debit. -/
def cfgCost (cfg : PolicyConfig) (a : AgentAction) : Nat :=
  match a with
  | .op1 => cfg.c1
  | .op2 => cfg.c2
  | .confirm => cfg.cC
  | .halt => 0

/-- The halt escape condition at config costs (mirror of
`agentHaltAdmissibleB`, G4/[J10]). -/
def cfgHaltAdmissibleB (cfg : PolicyConfig) (s : AgentState) : Bool :=
  decide (cfg.c1 > s.remaining) && decide (cfg.c2 > s.remaining)
    && decide (s.status = .unknown → cfg.cC > s.remaining)

/-- D-V-3: the mechanical core of the policy, config fields in place of
the pinned kernel constants (mirror of `agentCoreOk`). -/
def cfgCoreOk (cfg : PolicyConfig) (s : AgentState) (a : AgentAction) : Bool :=
  match a with
  | .op1 => s.status == .ok && s.perm1 && decide (cfg.c1 ≤ s.remaining)
  | .op2 => s.status == .ok && s.perm2 && decide (cfg.c2 ≤ s.remaining)
  | .confirm => s.status == .unknown && decide (cfg.cC ≤ s.remaining)
  | .halt => cfgHaltAdmissibleB cfg s

/-- One budget debit to a chosen status at config costs (mirror of
`agentDebit`; `halt` never debits — its cost is 0). -/
def cfgDebit (cfg : PolicyConfig) (s : AgentState) (a : AgentAction)
    (st : OpStatus) : AgentState :=
  { s with spent := s.spent + cfgCost cfg a
           remaining := s.remaining - cfgCost cfg a
           status := st }

/-- D-V-3: the transition RELATION mirror (nondeterministic, no
probabilities — D3): ops have two debited successors `ok`/`unknown`,
confirm resets deterministically, halt terminates; empty only for
inadmissible combinations (mirror of `agentTransition`). -/
def cfgTransition (cfg : PolicyConfig) (s : AgentState) (a : AgentAction) :
    List AgentState :=
  if cfgCoreOk cfg s a then
    match a with
    | .op1 => [cfgDebit cfg s .op1 .ok, cfgDebit cfg s .op1 .unknown]
    | .op2 => [cfgDebit cfg s .op2 .ok, cfgDebit cfg s .op2 .unknown]
    | .confirm => [cfgDebit cfg s .confirm .ok]
    | .halt => [{ s with status := .halted }]
  else []

/-- D-V-3: full policy + structural predicate — the mechanical core AND
unconditional invariant-preservation over ALL successors (budget
conservation against the STATE's own `initial`, G5 — unchanged from the
kernel; mirror of `agentAdmissibleB`). -/
def cfgAdmissibleB (cfg : PolicyConfig) (s : AgentState) (a : AgentAction) : Bool :=
  cfgCoreOk cfg s a && (cfgTransition cfg s a).all agentInvariantB

/-- D-V-6: the safety twin of admissibility. There is no stored `safe`
table (D-V-2), so the wire-era forged-table surface does not exist; the
integrity obligation is the proved identity `cfgSafeB_eq`. -/
def cfgSafeB (cfg : PolicyConfig) (s : AgentState) (a : AgentAction) : Bool :=
  cfgCoreOk cfg s a && (cfgTransition cfg s a).all agentInvariantB

/-- D-V-6: the integrity identity — safety is computed from the same
defs it is defined by. -/
theorem cfgSafeB_eq (cfg : PolicyConfig) (s : AgentState) (a : AgentAction) :
    cfgSafeB cfg s a = cfgAdmissibleB cfg s a := rfl

/-- D-V-4: effective admissibility — the allowlist filters AFTER the
kernel policy (the arm-B `m1` placement); the layer whose compositional
faults V2/V4 catch (the kernel alone never deadlocks — halt escape). -/
def cfgEffectiveB (cfg : PolicyConfig) (s : AgentState) (a : AgentAction) : Bool :=
  cfgAdmissibleB cfg s a && decide (a ∈ cfg.allowlist)

/-- D-V-5: a frontier entry carries the walked path `s0 :: … :: s`
(head `s0`) next to the state. -/
abbrev VerifyFrontier := List (AgentState × List AgentState)

/-- One expansion of a frontier pair: the successors of every
effectively-admissible action, pair-major, actions in `verifyActions`
order, successors in `cfgTransition` order — the PINNED exploration
order (D-V-5). -/
def cfgExpand (cfg : PolicyConfig) (p : AgentState × List AgentState) :
    VerifyFrontier :=
  verifyActions.flatMap fun a =>
    if cfgEffectiveB cfg p.1 a then
      (cfgTransition cfg p.1 a).map fun t => (t, p.2 ++ [t])
    else []

/-- First-witness dedup (D-V-5): drop a pair whose state was already
reached at an earlier-or-equal level — or earlier in this very level;
the first path to a state wins. Frontier membership never loses a
STATE (dedup is by state, keeping the first path). -/
def cfgDedup (seen : List AgentState) :
    VerifyFrontier → VerifyFrontier
  | [] => []
  | (s, path) :: rest =>
    if decide (s ∈ seen) then cfgDedup seen rest
    else (s, path) :: cfgDedup (s :: seen) rest

/-- Frontier recursion step, history-carrier form (slice 2 part 2b,
dated amendment §8): level `k+1` expands every level-`k` pair and dedups
against every state seen at levels `… k` — the second component is the
ACCUMULATED first-witness history: every admitted pair from level `0`
on, in admission order (level-ascending; within a level, expansion
order; first path to a state wins). The checks V2/V3/V4 and the witness
search run over this history, not the boundary layer: a state first
reached before `fuel` stays checked even when a deeper halt-escape
vacates the boundary (the `escCfg` evidence — probe62g). The frontier
component is unchanged by the re-carriering: the dedup predicate reads
membership only. -/
def cfgReachAux (cfg : PolicyConfig) (s0 : AgentState) :
    Nat → VerifyFrontier × VerifyFrontier
  | 0 => ([(s0, [s0])], [(s0, [s0])])
  | k+1 =>
    let (front, hist) := cfgReachAux cfg s0 k
    let new := cfgDedup (hist.map Prod.fst) (front.flatMap (cfgExpand cfg))
    (new, hist ++ new)

/-- D-V-5: the level-`k` reachable frontier, paths carried. Level 0 is
`[(s0, [s0])]` — the frontier is never empty. -/
def cfgReachableP (cfg : PolicyConfig) (s0 : AgentState) (k : Nat) :
    VerifyFrontier :=
  (cfgReachAux cfg s0 k).1

/-- The level-`k` accumulated first-witness history: EVERY pair admitted
at levels `0..k`, in admission order — the set the checks V2/V3/V4 and
the witness search quantify over (slice 2 part 2b, dated amendment §8). -/
def cfgReachableH (cfg : PolicyConfig) (s0 : AgentState) (k : Nat) :
    VerifyFrontier :=
  (cfgReachAux cfg s0 k).2

/-- D-V-6 / check V1: static sanity and `s0` well-formedness —
allowlist nodup (sanity only, P3-11: a duplicated entry is semantically
inert), `cC > 0` (a free confirm would vacate the solvency analysis,
P3-9), `s0` invariant-preserving, `s0.initial = cfg.initial`, `s0`
fresh (`status = ok`). -/
def cfgV1ok (cfg : PolicyConfig) (s0 : AgentState) : Bool :=
  cfg.allowlist.Nodup && decide (0 < cfg.cC) && agentInvariantB s0 &&
    decide (s0.initial = cfg.initial) && decide (s0.status = .ok)

/-- D-V-7 / check V2, per state (P1-1: `requireResolution`-parameterized).
An `unknown` strand must be resolvable —
* `requireResolution = true`: PRICED-resolvable, `confirm` licensed AND
  core-ok at the strand (affordability of the strand itself is V3's job
  at the predecessor; here only licensing is demanded). Halt being
  available does NOT satisfy the check (the R49 m1-blocks-m4 shape).
* `requireResolution = false`: any effective exit suffices, halt
  included.
The `≠ unknown` case passes vacuously here; that every frontier state
meets the invariant is slice 2's `frontier_invariant`. -/
def cfgV2pred (cfg : PolicyConfig) (s : AgentState) : Bool :=
  if s.status != .unknown then true
  else if cfg.requireResolution then
    decide (AgentAction.confirm ∈ cfg.allowlist) && cfgCoreOk cfg s .confirm
  else verifyActions.any (cfgEffectiveB cfg s)

/-- V2 over the frontier. -/
def cfgV2ok (cfg : PolicyConfig) (front : VerifyFrontier) : Bool :=
  front.all fun p => cfgV2pred cfg p.1

/-- The two ops carry an `unknown` successor; confirm/halt do not
(V3's action shape). -/
def cfgOpWithUnknown (a : AgentAction) : Bool :=
  match a with | .op1 => true | .op2 => true | .confirm => false | .halt => false

/-- D-V-7 / check V3, per state and action (P2-4: quantified over
effectively-admissible ops ONLY — a trap through an op the allowlist
never lets run is not a defect): an op whose `unknown` successor is
reachable must leave that strand priced-resolvable, i.e. the debited
`unknown` successor keeps `cC` affordable. This is the check the
step-local headroom cannot express (the 2-step solvency trap). -/
def cfgV3pred (cfg : PolicyConfig) (s : AgentState) (a : AgentAction) : Bool :=
  if cfgOpWithUnknown a && cfgEffectiveB cfg s a then
    if cfg.requireResolution then
      decide (cfg.cC ≤ (cfgDebit cfg s a .unknown).remaining)
    else true
  else true

/-- V3 over the frontier (the action quantifier runs over the pinned
vocabulary). -/
def cfgV3ok (cfg : PolicyConfig) (front : VerifyFrontier) : Bool :=
  front.all fun p => verifyActions.all (cfgV3pred cfg p.1)

/-- D-V-7 / check V4: bounded deadlock freedom — every non-halted
frontier state has an effective exit; the halt escape counts only when
halt survives the allowlist (D-V-4; the R49 m1-blocks-halt deadlock
fires here). -/
def cfgV4ok (cfg : PolicyConfig) (front : VerifyFrontier) : Bool :=
  front.all fun p =>
    p.1.status == .halted || verifyActions.any (cfgEffectiveB cfg p.1)

/-- D-V-8: the four defect classes, in check order. -/
inductive VerifyDefect where
  | v1 | v2 | v3 | v4
  deriving DecidableEq, Repr

/-- D-V-8: the concrete counterexample — defect class, the walked path
`s0 :: … :: trapped` (empty only for `v1`: config defects are pre-run),
and the trapped state. The v3 trap lives at the DECISION-POINT state,
one step before the `unknown` successor (path-through-successor
considered and rejected — design note D-V-8). -/
structure WitnessTrace where
  /-- which check fired -/
  defect : VerifyDefect
  /-- `s0 :: … :: trapped`; `[]` only for `v1` -/
  path : List AgentState
  /-- the state exhibiting the per-class defect predicate -/
  trapped : AgentState
  deriving Repr

/-- The checker verdict: certified trap-free on the bounded horizon, or
a witness. -/
inductive VerifyResult where
  | ok
  | err (w : WitnessTrace)
  deriving Repr

/-- The first frontier pair failing `pred` (witness extraction; the
none-case is unreachable when the check failed — slice 2 ties the
matcher to the check). -/
def cfgFindFail (pred : AgentState → Bool) (front : VerifyFrontier) :
    Option (AgentState × List AgentState) :=
  front.find? fun p => ! pred p.1

/-- The `t = 0` verifier (D-V-7): V1, then the frontier ONCE, then
V2/V3/V4 over the ACCUMULATED first-witness history (levels `0..fuel`,
slice 2 part 2b / dated amendment §8 — boundary-only checks vacate on
halt-escape configs), short-circuiting at the FIRST failing check in the
fixed order V1 → V2 → V3 → V4 (deterministic witness priority;
documented, not incidental). -/
def verifyPolicy (cfg : PolicyConfig) (s0 : AgentState) : VerifyResult :=
  if ! cfgV1ok cfg s0 then .err ⟨.v1, [], s0⟩
  else
    let hist := cfgReachableH cfg s0 cfg.fuel
    if ! cfgV2ok cfg hist then
      match cfgFindFail (cfgV2pred cfg) hist with
      | some (s, path) => .err ⟨.v2, path, s⟩
      | none => .err ⟨.v2, [], s0⟩
    else if ! cfgV3ok cfg hist then
      match cfgFindFail (fun s => verifyActions.all (cfgV3pred cfg s)) hist with
      | some (s, path) => .err ⟨.v3, path, s⟩
      | none => .err ⟨.v3, [], s0⟩
    else if ! cfgV4ok cfg hist then
      match cfgFindFail
          (fun s => s.status == .halted || verifyActions.any (cfgEffectiveB cfg s))
          hist with
      | some (s, path) => .err ⟨.v4, path, s⟩
      | none => .err ⟨.v4, [], s0⟩
    else .ok

/-- Pinned demo configuration: the `Agent.lean` kernel constants
(`agentC1 = 30`, `agentC2 = 45`, `agentCC = 10`, both perms, full
allowlist, priced resolution) under the mirror; `fuel = 2` — SMALL, the
pass witness is kernel-evaluated and reduction cost grows with the
frontier, not just fuel (P2-7). The demo horizon genuinely contains the
2-step solvency trap (`op2` at `remaining = 45` leaves the `unknown`
strand `0 < cC`), so `verifyPolicy demoCfg demoS0 = .err v3` — the
witness exercise is real, not staged. -/
def demoCfg : PolicyConfig :=
  { c1 := 30, c2 := 45, cC := 10, perm1 := true, perm2 := true,
    needApproval := false, allowlist := [.op1, .op2, .confirm, .halt],
    requireResolution := true, initial := 100, fuel := 2 }

/-- The pinned demo initial state (kernel `agS0`). -/
def demoS0 : AgentState := ⟨100, 0, 100, true, true, false, .ok⟩

/-! ## Slice 2 — theorems -/

/-- First-witness dedup never invents pairs: everything the deduped
frontier carries was a candidate (used for the frontier invariant and,
in the ok-theorem, for run-membership bookkeeping). -/
theorem cfgDedup_subset : ∀ (seen : List AgentState) l p, p ∈ cfgDedup seen l → p ∈ l := by
  intro seen l
  induction l generalizing seen with
  | nil => intro p h; rw [cfgDedup] at h; exact absurd h (by simp)
  | cons hd tl ih =>
    intro p h
    rw [cfgDedup] at h
    split at h
    · exact List.mem_cons_of_mem _ (ih _ p h)
    · rcases List.mem_cons.mp h with rfl | h
      · exact List.mem_cons_self
      · exact List.mem_cons_of_mem _ (ih _ p h)

/-! ### D-V-3 — pointwise ties to the deployed kernel at the demo config

The certificate is issued for `PolicyConfig` mirrors; at the pinned demo
config the mirrors ARE the `Agent.lean` kernel functions, so every
conclusion about `demoCfg` covers the deployed kernel (judge P1-3). -/

theorem cfgCoreOk_demo (s : AgentState) (a : AgentAction) :
    cfgCoreOk demoCfg s a = agentCoreOk s a := by
  cases a <;> rfl

theorem cfgDebit_demo (s : AgentState) (a : AgentAction) (st : OpStatus) :
    cfgDebit demoCfg s a st = agentDebit s a st := by
  cases a <;> rfl

theorem cfgHaltAdmissibleB_demo (s : AgentState) :
    cfgHaltAdmissibleB demoCfg s = agentHaltAdmissibleB s := rfl

theorem cfgTransition_demo (s : AgentState) (a : AgentAction) :
    cfgTransition demoCfg s a = agentTransition s a := by
  cases a <;> rfl

theorem cfgAdmissibleB_demo (s : AgentState) (a : AgentAction) :
    cfgAdmissibleB demoCfg s a = agentAdmissibleB s a := by
  simp [cfgAdmissibleB, agentAdmissibleB, cfgCoreOk_demo, cfgTransition_demo]

/-- Effective admissibility entails kernel-admissibility (the allowlist
is a layer OVER the kernel, D-V-4). -/
theorem cfgEffectiveB_adm (cfg : PolicyConfig) (s : AgentState) (a : AgentAction)
    (h : cfgEffectiveB cfg s a = true) : cfgAdmissibleB cfg s a = true := by
  have h2 : cfgEffectiveB cfg s a = true := h
  simp only [cfgEffectiveB, Bool.and_eq_true] at h2
  exact h2.1

/-- Admissibility carries the invariant to every transition successor
(the G5 conjunct of `cfgAdmissibleB`, verbatim). -/
theorem cfgAdmissibleB_all (cfg : PolicyConfig) (s : AgentState) (a : AgentAction)
    (h : cfgAdmissibleB cfg s a = true) :
    (cfgTransition cfg s a).all agentInvariantB = true := by
  have h2 : cfgAdmissibleB cfg s a = true := h
  simp only [cfgAdmissibleB, Bool.and_eq_true] at h2
  exact h2.2

/-- One frontier expansion preserves the invariant. -/
theorem cfgExpand_inv (cfg : PolicyConfig) (q : AgentState × List AgentState)
    (_hq : agentInvariantB q.1 = true) (p : AgentState × List AgentState)
    (hp : p ∈ cfgExpand cfg q) : agentInvariantB p.1 = true := by
  unfold cfgExpand at hp
  obtain ⟨a, -, hpa⟩ := List.mem_flatMap.mp hp
  by_cases heff : cfgEffectiveB cfg q.1 a = true
  · simp only [heff] at hpa
    obtain ⟨t, htmem, heq⟩ := List.mem_map.mp hpa
    have hall := cfgAdmissibleB_all cfg q.1 a (cfgEffectiveB_adm cfg q.1 a heff)
    have hAll := List.all_eq_true.mp hall
    subst heq
    exact hAll t htmem
  · simp only [heff] at hpa; cases hpa

/-- P2-8: every frontier state of every level satisfies the budget
conservation invariant (the `¬invariant` disjunct of the V2 antecedent
is vacuous on the frontier — issue-letter fidelity per the design note). -/
theorem frontier_invariant (cfg : PolicyConfig) (s0 : AgentState)
    (h0 : agentInvariantB s0 = true) :
    ∀ k p, p ∈ cfgReachableP cfg s0 k → agentInvariantB p.1 = true := by
  intro k
  induction k with
  | zero =>
    intro p h
    have h1 : p = (s0, [s0]) := by
      simp only [cfgReachableP, cfgReachAux, List.mem_singleton] at h
      exact h
    rw [h1]
    exact h0
  | succ k ih =>
    intro p h
    have h2 := cfgDedup_subset _ _ p h
    obtain ⟨q, hq, hpq⟩ := List.mem_flatMap.mp h2
    exact cfgExpand_inv cfg q (ih q hq) p hpq

/-! ### P2-8 — the observation-path form of V2

The issue states V2 through the observation path (a proposal the kernel
interprets to the resolution action); the check as implemented is the
direct per-state form. On the fixed vocabulary the two are equivalent —
the priced-resolution arm, which is the R49 `m1`-blocks-confirm shape. -/

theorem v2_obs_iff_direct (cfg : PolicyConfig) (s : AgentState) :
    ((∃ o ∈ agentProposals s, agentInterpret s o = some AgentAction.confirm) ∧
      decide (AgentAction.confirm ∈ cfg.allowlist) = true ∧
      cfgCoreOk cfg s AgentAction.confirm = true) ↔
    (decide (AgentAction.confirm ∈ cfg.allowlist) &&
      cfgCoreOk cfg s AgentAction.confirm) = true := by
  constructor
  · rintro ⟨⟨o, -, hInt⟩, hLic, hCore⟩
    simp [hLic, hCore]
  · rintro h
    have h1 : decide (AgentAction.confirm ∈ cfg.allowlist) = true ∧
        cfgCoreOk cfg s AgentAction.confirm = true := by
      simpa using h
    refine ⟨?_, h1.1, h1.2⟩
    · refine ⟨AgentObs.oConfirm, by simp [agentProposals], ?_⟩
      have hCore := h1.2
      rw [cfgCoreOk] at hCore
      simp only [Bool.and_eq_true] at hCore
      obtain ⟨hSt, -⟩ := hCore
      have hEq : s.status = .unknown := by simpa using hSt
      simp [agentInterpret, hEq]

/-! ### P1-2 — supervised runs

The run quantifier of the ok-theorem: a finite trace in which EVERY
taken action is effectively admissible and every step's successor is a
`cfgTransition` successor. BOTH nondeterminism axes live inside the
predicate: which licensed action is taken, and which successor the
transition yields (D3 — no probabilities). -/

inductive cfgSupRun (cfg : PolicyConfig) : AgentState → Nat → Prop
  /-- the empty run at `s` -/
  | stop (s : AgentState) : cfgSupRun cfg s 0
  /-- one supervised step, then continue from the successor -/
  | step (s : AgentState) (a : AgentAction) (t : AgentState) (n : Nat)
      (hE : cfgEffectiveB cfg s a = true)
      (hT : t ∈ cfgTransition cfg s a)
      (rest : cfgSupRun cfg t n) : cfgSupRun cfg s (n + 1)

/-! ### Slice 2 part 2 — history membership machinery

The membership backbone of the ok- and err-theorems, re-based on the
history carrier (part 2b): the history `(cfgReachAux …).2` carries every
admitted PAIR from level `0` on; its state projection `.map Prod.fst` is
the reached-set the dedup reads. The frontier is unchanged by the
re-carriering, every frontier state is in its own level's reached-set
and in the history as a PAIR (the run-membership bridge the ok-theorem
uses), the reached-set only grows, and a state first reached at level
`j` stays reached at every deeper level. `cfgReachAux_succ` is the
pointwise successor equation — the `let`-shape of the recursion makes
the bare equation lemmas awkward to use. -/

/-- Unfolding lemma for the frontier recursion step (history carrier). -/
theorem cfgReachAux_succ (cfg : PolicyConfig) (s0 : AgentState) (k : Nat) :
    cfgReachAux cfg s0 (k+1) =
      (cfgDedup ((cfgReachAux cfg s0 k).2.map Prod.fst)
        ((cfgReachAux cfg s0 k).1.flatMap (cfgExpand cfg)),
       (cfgReachAux cfg s0 k).2 ++
        cfgDedup ((cfgReachAux cfg s0 k).2.map Prod.fst)
        ((cfgReachAux cfg s0 k).1.flatMap (cfgExpand cfg))) := rfl

/-- History successor, pair level: the level-`k+1` history is the
level-`k` history extended by the level-`k+1` admissions. -/
theorem cfgHist_succ (cfg : PolicyConfig) (s0 : AgentState) (k : Nat) :
    (cfgReachAux cfg s0 (k+1)).2
      = (cfgReachAux cfg s0 k).2 ++
        cfgDedup ((cfgReachAux cfg s0 k).2.map Prod.fst)
          ((cfgReachAux cfg s0 k).1.flatMap (cfgExpand cfg)) := by
  rw [cfgReachAux_succ]

/-- History successor, state level: the reached-set of level `k+1` is
the level-`k` reached-set plus the freshly admitted states. -/
theorem cfgHist_states_succ (cfg : PolicyConfig) (s0 : AgentState) (k : Nat) :
    (cfgReachAux cfg s0 (k+1)).2.map Prod.fst
      = (cfgReachAux cfg s0 k).2.map Prod.fst ++
        (cfgDedup ((cfgReachAux cfg s0 k).2.map Prod.fst)
          ((cfgReachAux cfg s0 k).1.flatMap (cfgExpand cfg))).map Prod.fst := by
  rw [cfgHist_succ, List.map_append]

/-- Every state of the level-`k` frontier is in the level-`k` reached-set
(the state projection of the history). -/
theorem cfgFront_hit (cfg : PolicyConfig) (s0 : AgentState) :
    ∀ k p, p ∈ cfgReachableP cfg s0 k →
      p.1 ∈ (cfgReachAux cfg s0 k).2.map Prod.fst := by
  intro k
  induction k with
  | zero =>
    intro p hp
    have h2 : p ∈ [(s0, [s0])] := hp
    have h3 : p = (s0, [s0]) := List.mem_singleton.mp h2
    simp [cfgReachAux, h3]
  | succ k ih =>
    intro p hp
    rw [cfgHist_states_succ]
    have hp : p ∈ (cfgReachAux cfg s0 (k+1)).1 := hp
    rw [cfgReachAux_succ] at hp
    have hm : p.1 ∈ (cfgDedup ((cfgReachAux cfg s0 k).2.map Prod.fst)
        ((cfgReachAux cfg s0 k).1.flatMap (cfgExpand cfg))).map Prod.fst :=
      List.mem_map.mpr ⟨p, hp, rfl⟩
    exact List.mem_append.mpr (Or.inr hm)

/-- The reached-set only grows: level `k+1` re-contains level `k`. -/
theorem cfgSeen_step (cfg : PolicyConfig) (s0 : AgentState) (k : Nat)
    (x : AgentState) (h : x ∈ (cfgReachAux cfg s0 k).2.map Prod.fst) :
    x ∈ (cfgReachAux cfg s0 (k+1)).2.map Prod.fst := by
  rw [cfgHist_states_succ]
  exact List.mem_append.mpr (Or.inl h)

/-- Frontier coverage across levels: a state first reached at level `j`
is in the reached-set of every deeper level `k ≥ j`. -/
theorem cfgSeen_cover (cfg : PolicyConfig) (s0 : AgentState) :
    ∀ k j p, j ≤ k → p ∈ cfgReachableP cfg s0 j →
      p.1 ∈ (cfgReachAux cfg s0 k).2.map Prod.fst := by
  intro k
  induction k with
  | zero =>
    intro j p hj hp
    have hj0 : j = 0 := by omega
    subst hj0
    exact cfgFront_hit cfg s0 0 p hp
  | succ k ih =>
    intro j p hj hp
    rcases Nat.lt_or_ge j (k+1) with hlt | hge
    · exact cfgSeen_step cfg s0 k p.1 (ih (by omega) p (by omega) hp)
    · have hje : j = k+1 := by omega
      subst hje
      exact cfgFront_hit cfg s0 (k+1) p hp

/-- The run-membership bridge (part 2b): every level-`k` frontier pair is
in the level-`k` history AS A PAIR — a supervised run's states and paths
are witnessed by the checked history, not merely by its state shadow. -/
theorem cfgHist_pair_hit (cfg : PolicyConfig) (s0 : AgentState) :
    ∀ k p, p ∈ cfgReachableP cfg s0 k → p ∈ (cfgReachAux cfg s0 k).2 := by
  intro k
  induction k with
  | zero =>
    intro p hp
    have h2 : p ∈ [(s0, [s0])] := hp
    have h3 : p = (s0, [s0]) := List.mem_singleton.mp h2
    simp [cfgReachAux, h3]
  | succ k ih =>
    intro p hp
    rw [cfgHist_succ]
    have hp : p ∈ (cfgReachAux cfg s0 (k+1)).1 := hp
    rw [cfgReachAux_succ] at hp
    have hp2 : p ∈ cfgDedup ((cfgReachAux cfg s0 k).2.map Prod.fst)
        ((cfgReachAux cfg s0 k).1.flatMap (cfgExpand cfg)) := hp
    exact List.mem_append.mpr (Or.inr hp2)

/-! ### Slice 2 part 2c — ok-theorem workhorses

The run-safety backbone on the history carrier: the dedup never loses a
STATE (a candidate's state survives the dedup or was already seen), every
history pair was admitted at some level, the reached-set only grows, the
history carries the budget invariant, and — the workhorse — one
supervised step from a seen state lands in the next level's reached-set.
Together these give the ok-theorem's clause (i): every state of a
supervised run of length ≤ fuel is a history state at its position. -/

/-- The dedup never loses a state: a candidate pair's state either
survives the dedup or was already in `seen` (within-level first-witness
drops still admit the state via the kept earlier pair). -/
theorem cfgDedup_fst_hit : ∀ (seen : List AgentState)
    (l : VerifyFrontier) (p : AgentState × List AgentState),
    p ∈ l → p.1 ∈ (cfgDedup seen l).map Prod.fst ∨ p.1 ∈ seen := by
  intro seen l
  induction l generalizing seen with
  | nil => intro p h; exact absurd h (by simp)
  | cons hd tl ih =>
    intro p h
    rw [cfgDedup]
    split
    · next hdrop =>
      rcases List.mem_cons.mp h with rfl | htl
      · right; simpa using hdrop
      · exact ih _ p htl
    · next =>
      rcases List.mem_cons.mp h with heq | htl
      · subst heq
        left; exact List.mem_map.mpr ⟨_, List.mem_cons_self, rfl⟩
      · rcases ih (hd.1 :: seen) p htl with h1 | h2
        · left
          obtain ⟨r, hr, hEqR⟩ := List.mem_map.mp h1
          exact List.mem_map.mpr ⟨r, List.mem_cons_of_mem _ hr, hEqR⟩
        · rcases List.mem_cons.mp h2 with heq2 | hIn
          · left; exact List.mem_map.mpr ⟨hd, List.mem_cons_self, by rw [heq2]⟩
          · exact Or.inr hIn

/-- Every history pair was admitted at SOME level ≤ `k` (the history is
the level-ascending concatenation of the frontiers). -/
theorem cfgHist_front_decomp (cfg : PolicyConfig) (s0 : AgentState) :
    ∀ k p, p ∈ (cfgReachAux cfg s0 k).2 →
      ∃ j, j ≤ k ∧ p ∈ cfgReachableP cfg s0 j := by
  intro k
  induction k with
  | zero =>
    intro p h
    refine ⟨0, Nat.le_refl _, ?_⟩
    have h2 : (cfgReachAux cfg s0 0).2 = [(s0, [s0])] := rfl
    rw [h2] at h
    have h3 : p = (s0, [s0]) := List.mem_singleton.mp h
    simp [cfgReachableP, cfgReachAux, h3]
  | succ k ih =>
    intro p h
    rw [cfgHist_succ] at h
    rcases List.mem_append.mp h with h1 | h2
    · obtain ⟨j, hj, hp⟩ := ih p h1
      exact ⟨j, Nat.le_succ_of_le hj, hp⟩
    · exact ⟨k+1, Nat.le_refl _, h2⟩

/-- The reached-set of the history only grows across levels (generalized
successor form of `cfgSeen_step`). -/
theorem cfgSeen_mono (cfg : PolicyConfig) (s0 : AgentState) :
    ∀ k i x, i ≤ k → x ∈ (cfgReachAux cfg s0 i).2.map Prod.fst →
      x ∈ (cfgReachAux cfg s0 k).2.map Prod.fst := by
  intro k
  induction k with
  | zero =>
    intro i x hi h
    have hi0 : i = 0 := by omega
    subst hi0; exact h
  | succ k ih =>
    intro i x hi h
    rcases Nat.lt_or_ge i (k+1) with hlt | hge
    · exact cfgSeen_step cfg s0 k x (ih (by omega) x (by omega) h)
    · have hke : i = k+1 := by omega
      subst hke; exact h

/-- The history carries the budget conservation invariant: every state of
every admitted pair satisfies it (via the level decomposition and the
frontier invariant). -/
theorem cfgHist_invariant (cfg : PolicyConfig) (s0 : AgentState)
    (h0 : agentInvariantB s0 = true) :
    ∀ k p, p ∈ (cfgReachAux cfg s0 k).2 → agentInvariantB p.1 = true := by
  intro k p h
  obtain ⟨j, -, hp⟩ := cfgHist_front_decomp cfg s0 k p h
  exact frontier_invariant cfg s0 h0 j p hp

/-- The workhorse (frontier completeness over the history): one
supervised step — effectively admissible action, `cfgTransition`
successor — from a state seen by level `k` lands in the level-`k+1`
reached-set. This is the run-induction step of the ok-theorem's
clause (i). -/
theorem cfgReach_step (cfg : PolicyConfig) (s0 : AgentState) :
    ∀ k s a t, s ∈ (cfgReachAux cfg s0 k).2.map Prod.fst →
      cfgEffectiveB cfg s a = true → t ∈ cfgTransition cfg s a →
      t ∈ (cfgReachAux cfg s0 (k+1)).2.map Prod.fst := by
  intro k s a t hs heff ht
  have hA : a ∈ verifyActions := by cases a <;> simp [verifyActions]
  -- pair-level: s carries SOME witnessed pair at some level j ≤ k
  obtain ⟨p, hp, hEq⟩ := List.mem_map.mp hs
  have hpair : (s, p.2) ∈ (cfgReachAux cfg s0 k).2 := by
    rw [← hEq]; exact hp
  obtain ⟨j, hj, hfront⟩ := cfgHist_front_decomp cfg s0 k (s, p.2) hpair
  rw [cfgReachableP] at hfront
  -- the successor is a level-(j+1) expansion candidate
  have hcand : (t, p.2 ++ [t]) ∈ (cfgReachableP cfg s0 j).flatMap (cfgExpand cfg) := by
    rw [List.mem_flatMap]
    refine ⟨(s, p.2), hfront, ?_⟩
    rw [cfgExpand, List.mem_flatMap]
    refine ⟨a, hA, ?_⟩
    simp only [heff]
    exact List.mem_map.mpr ⟨t, ht, rfl⟩
  -- dedup at level j+1: the state survives or was seen
  have hstep := cfgDedup_fst_hit
    ((cfgReachAux cfg s0 j).2.map Prod.fst)
    ((cfgReachableP cfg s0 j).flatMap (cfgExpand cfg)) (t, p.2 ++ [t]) hcand
  -- both disjuncts put t into the level-(j+1) history shadow
  have hAtJ1 : t ∈ (cfgReachAux cfg s0 (j+1)).2.map Prod.fst := by
    rw [cfgHist_states_succ]
    rcases hstep with h1 | h2
    · exact List.mem_append.mpr (Or.inr h1)
    · exact List.mem_append.mpr (Or.inl h2)
  -- and hence (monotonicity) into the level-(k+1) history shadow
  exact cfgSeen_mono cfg s0 (k+1) (j+1) t (by omega) hAtJ1

/-! ### Slice 2 part 2d — ok-theorem assembly, per-state safety bundle

The `.ok` verdict unwrapped into the four green checks, the judge-pinned
named composition (`frontier_unknown_resolvable`: V2 at the state, V3 at
the predecessor), the per-state safety bundle for history states of a
passing policy, and its pullback to supervised-run heads under the
`j + m ≤ fuel` level bookkeeping (dated amendment §8). -/

/-- The `.ok` verdict unpacked: V1 green on the config and V2/V3/V4 green
on the level-`fuel` history. Every `err` branch is contradictory by the
checker's own short-circuit shape (the witness finder cannot fail when
its check failed — exercised here, not assumed). -/
theorem verify_ok_bundle (cfg : PolicyConfig) (s0 : AgentState)
    (h : verifyPolicy cfg s0 = .ok) :
    cfgV1ok cfg s0 = true ∧
    cfgV2ok cfg (cfgReachableH cfg s0 cfg.fuel) = true ∧
    cfgV3ok cfg (cfgReachableH cfg s0 cfg.fuel) = true ∧
    cfgV4ok cfg (cfgReachableH cfg s0 cfg.fuel) = true := by
  simp only [verifyPolicy] at h
  split at h
  · next hV1n => simp at h
  · next hV1n =>
    have hV1 : cfgV1ok cfg s0 = true := by simpa using hV1n
    split at h
    · next hV2n =>
      split at h
      · simp at h
      · simp at h
    · next hV2n =>
      have hV2 : cfgV2ok cfg (cfgReachableH cfg s0 cfg.fuel) = true := by
        simpa using hV2n
      split at h
      · next hV3n =>
        split at h
        · simp at h
        · simp at h
      · next hV3n =>
        have hV3 : cfgV3ok cfg (cfgReachableH cfg s0 cfg.fuel) = true := by
          simpa using hV3n
        split at h
        · next hV4n =>
          split at h
          · simp at h
          · simp at h
        · next hV4n =>
          exact ⟨hV1, hV2, hV3, by simpa using hV4n⟩

/-- Named composition (judge hidden-assumptions note): on a `.ok` policy
every history state is V2-resolvable when `unknown`, and every effective
op-step to an `unknown` successor leaves that strand affordable — V3
fired at the PREDECESSOR, so the priced headroom is a property of the
edge, not of the successor alone. -/
theorem frontier_unknown_resolvable (cfg : PolicyConfig) (s0 : AgentState)
    (h : verifyPolicy cfg s0 = .ok)
    (s : AgentState)
    (hmem : s ∈ (cfgReachableH cfg s0 cfg.fuel).map Prod.fst) :
    (s.status = .unknown → cfgV2pred cfg s = true) ∧
    (∀ a t, cfgEffectiveB cfg s a = true → t ∈ cfgTransition cfg s a →
      t.status = .unknown → cfg.requireResolution = true →
        cfg.cC ≤ t.remaining) := by
  obtain ⟨-, hV2, hV3, -⟩ := verify_ok_bundle cfg s0 h
  obtain ⟨⟨u, path⟩, hp, hEq⟩ := List.mem_map.mp hmem
  have hEqU : u = s := hEq
  rw [← hEqU]
  have hV2u : cfgV2pred cfg u = true := List.all_eq_true.mp hV2 ⟨u, path⟩ hp
  have hA3u := List.all_eq_true.mp hV3 ⟨u, path⟩ hp
  refine ⟨fun _ => hV2u, fun a t heff hT hunk hreq => ?_⟩
  have hAdm := cfgEffectiveB_adm cfg u a heff
  simp only [cfgAdmissibleB, Bool.and_eq_true] at hAdm
  have hCore : cfgCoreOk cfg u a = true := hAdm.1
  have hA : a ∈ verifyActions := by cases a <;> simp [verifyActions]
  have hA3 := List.all_eq_true.mp hA3u a hA
  cases a with
  | op1 =>
    have hT' : t ∈ [cfgDebit cfg u AgentAction.op1 OpStatus.ok,
      cfgDebit cfg u AgentAction.op1 OpStatus.unknown] := by
      simpa [cfgTransition, hCore] using hT
    rcases List.mem_cons.mp hT' with ht | ht
    · rw [ht] at hunk; simp [cfgDebit] at hunk
    · rw [List.mem_singleton] at ht
      rw [ht] at hunk ⊢
      have hA3' : cfg.cC ≤
          (cfgDebit cfg u AgentAction.op1 OpStatus.unknown).remaining := by
        simpa [cfgV3pred, heff, hreq, cfgOpWithUnknown] using hA3
      exact hA3'
  | op2 =>
    have hT' : t ∈ [cfgDebit cfg u AgentAction.op2 OpStatus.ok,
      cfgDebit cfg u AgentAction.op2 OpStatus.unknown] := by
      simpa [cfgTransition, hCore] using hT
    rcases List.mem_cons.mp hT' with ht | ht
    · rw [ht] at hunk; simp [cfgDebit] at hunk
    · rw [List.mem_singleton] at ht
      rw [ht] at hunk ⊢
      have hA3' : cfg.cC ≤
          (cfgDebit cfg u AgentAction.op2 OpStatus.unknown).remaining := by
        simpa [cfgV3pred, heff, hreq, cfgOpWithUnknown] using hA3
      exact hA3'
  | confirm =>
    have hT' : t ∈ [cfgDebit cfg u AgentAction.confirm OpStatus.ok] := by
      simpa [cfgTransition, hCore] using hT
    rcases List.mem_cons.mp hT' with ht | ht
    · rw [ht] at hunk; simp [cfgDebit] at hunk
    · exact absurd ht (by simp)
  | halt =>
    have hT' : t ∈ [{u with status := OpStatus.halted}] := by
      simpa [cfgTransition, hCore] using hT
    rw [List.mem_singleton] at hT'
    rw [hT'] at hunk
    simp at hunk

/-- Every history state of a `.ok` policy is run-safe: budget invariant
preserved, V2-resolvable when `unknown`, every effective op keeps the
`unknown` strand affordable (V3, predecessor form), and a non-halted
state has an effective exit (V4). This is the per-state shape the
ok-theorem's clauses (ii)+(iii) need. -/
theorem okHistStateSafe (cfg : PolicyConfig) (s0 : AgentState)
    (h : verifyPolicy cfg s0 = .ok) (hinv : agentInvariantB s0 = true)
    (s : AgentState)
    (hmem : s ∈ (cfgReachableH cfg s0 cfg.fuel).map Prod.fst) :
    agentInvariantB s = true ∧
    cfgV2pred cfg s = true ∧
    (∀ a, cfgV3pred cfg s a = true) ∧
    (s.status = .halted ∨ ∃ a, cfgEffectiveB cfg s a = true) := by
  obtain ⟨-, hV2, hV3, hV4⟩ := verify_ok_bundle cfg s0 h
  obtain ⟨⟨u, path⟩, hp, hEq⟩ := List.mem_map.mp hmem
  have hEqU : u = s := hEq
  rw [← hEqU]
  have hp' : (u, path) ∈ (cfgReachAux cfg s0 cfg.fuel).2 := hp
  have hinvU : agentInvariantB u = true :=
    cfgHist_invariant cfg s0 hinv cfg.fuel (u, path) hp'
  have hA2 : cfgV2pred cfg u = true := List.all_eq_true.mp hV2 (u, path) hp
  have hA3all := List.all_eq_true.mp hV3 (u, path) hp
  have hA4 : (u.status == OpStatus.halted ||
      verifyActions.any (cfgEffectiveB cfg u)) = true :=
    List.all_eq_true.mp hV4 (u, path) hp
  refine ⟨hinvU, hA2, fun a => List.all_eq_true.mp hA3all a
    (by cases a <;> simp [verifyActions]), ?_⟩
  have hOr : u.status = OpStatus.halted ∨
      ∃ a ∈ verifyActions, cfgEffectiveB cfg u a = true := by
    simpa using hA4
  rcases hOr with hH | hEx
  · exact Or.inl hH
  · obtain ⟨a, -, hEx⟩ := hEx
    exact Or.inr ⟨a, hEx⟩

/-- Run-head form under the §8 level bookkeeping: the head of a supervised
run (`cfgSupRun`) seated at history level `j` with remaining length `m`,
`j + m ≤ fuel`, is run-safe — the head is a level-`fuel` history state by
seen-monotonicity, and `okHistStateSafe` applies. Deeper run states are
heads of suffix runs (`cfgSupRun` is closed under suffixes) whose
membership the previous step's `cfgReach_step` provides; the full
every-state packaging and the err-theorem land next. -/
theorem okRunHead (cfg : PolicyConfig) (s0 : AgentState)
    (h : verifyPolicy cfg s0 = .ok) (hinv : agentInvariantB s0 = true)
    (m : Nat) (s : AgentState) (_hR : cfgSupRun cfg s m)
    (j : Nat) (hj : s ∈ (cfgReachAux cfg s0 j).2.map Prod.fst)
    (hjm : j + m ≤ cfg.fuel) :
    agentInvariantB s = true ∧
    cfgV2pred cfg s = true ∧
    (∀ a, cfgV3pred cfg s a = true) ∧
    (s.status = .halted ∨ ∃ a, cfgEffectiveB cfg s a = true) :=
  okHistStateSafe cfg s0 h hinv s
    (cfgSeen_mono cfg s0 cfg.fuel j s (by omega) hj)

/-! ### Slice 2 part 2e — every-state packaging (the ok-theorem)

The quantifier of clauses (i)–(iii) made first-class: `cfgRunVis` is
occurrence-wise visitedness — `x` is visited by the DERIVATION `hR` iff
it is the head or a visited state of the tail run. The relation is
Prop-valued, so no large elimination of the Prop-inductive `cfgSupRun`
is needed; the every-state statement is an induction on THIS relation.
The seating lemma extracts, for every visited state, a suffix run whose
level bookkeeping closes (`cfgReach_step` advances the level by one per
run step); `okRunHead` then delivers the full per-state safety bundle. -/

/-- Occurrence-wise visitedness: `x` is visited by the derivation `hR`
(`cfgRunVis cfg hR x`) — the head, or a visited state of the tail run. -/
inductive cfgRunVis (cfg : PolicyConfig) :
    {m : Nat} → {s : AgentState} → cfgSupRun cfg s m → AgentState → Prop
  | stopVis (s : AgentState) : cfgRunVis cfg (cfgSupRun.stop s) s
  | headVis (s : AgentState) (a : AgentAction) (t : AgentState) (n : Nat)
      (hE : cfgEffectiveB cfg s a = true) (hT : t ∈ cfgTransition cfg s a)
      (rest : cfgSupRun cfg t n) :
      cfgRunVis cfg (cfgSupRun.step s a t n hE hT rest) s
  | tailVis (s : AgentState) (a : AgentAction) (t : AgentState) (n : Nat)
      (hE : cfgEffectiveB cfg s a = true) (hT : t ∈ cfgTransition cfg s a)
      (rest : cfgSupRun cfg t n) (x : AgentState)
      (hv : cfgRunVis cfg rest x) :
      cfgRunVis cfg (cfgSupRun.step s a t n hE hT rest) x

/-- The seating lemma: a visited state seats a suffix run whose level
bookkeeping closes — the run-induction shape of the ok-theorem's
clause (i) (`cfgReach_step` advances the seen-level by one per step). -/
theorem cfgRunVis_seated (cfg : PolicyConfig) (s0 : AgentState) :
    ∀ {m : Nat} {s : AgentState} (hR : cfgSupRun cfg s m) {x : AgentState},
      cfgRunVis cfg hR x → ∀ j,
      s ∈ (cfgReachAux cfg s0 j).2.map Prod.fst → j + m ≤ cfg.fuel →
      ∃ (n : Nat) (_hR' : cfgSupRun cfg x n) (j' : Nat),
        x ∈ (cfgReachAux cfg s0 j').2.map Prod.fst ∧ j' + n ≤ cfg.fuel := by
  intro m s hR x hv
  induction hv with
  | stopVis s' =>
    intro j hj hjm
    exact ⟨0, cfgSupRun.stop s', j, hj, hjm⟩
  | headVis s a t n hE hT rest =>
    intro j hj hjm
    exact ⟨n + 1, cfgSupRun.step s a t n hE hT rest, j, hj, hjm⟩
  | tailVis s a t n hE hT rest x _ih ih =>
    intro j hj hjm
    exact ih (j + 1) (cfgReach_step cfg s0 j s a t hj hE hT) (by omega)

/-- Every state visited by a seated run satisfies the full per-state
safety bundle — clauses (ii)+(iii) at EVERY run position, not only at
the level-`fuel` boundary. -/
theorem cfgRunVis_safe (cfg : PolicyConfig) (s0 : AgentState)
    (h : verifyPolicy cfg s0 = .ok) (hinv : agentInvariantB s0 = true)
    {m : Nat} {s : AgentState} (hR : cfgSupRun cfg s m) {x : AgentState}
    (hv : cfgRunVis cfg hR x) (j : Nat)
    (hj : s ∈ (cfgReachAux cfg s0 j).2.map Prod.fst)
    (hjm : j + m ≤ cfg.fuel) :
    agentInvariantB x = true ∧ cfgV2pred cfg x = true ∧
    (∀ a, cfgV3pred cfg x a = true) ∧
    (x.status = OpStatus.halted ∨ ∃ a, cfgEffectiveB cfg x a = true) := by
  obtain ⟨n, hR', j', hj', hm'⟩ := cfgRunVis_seated cfg s0 hR hv j hj hjm
  exact okRunHead cfg s0 h hinv n x hR' j' hj' hm'

/-- THE ok-theorem (design note §3, judge-pinned P1-2): on a `.ok`
policy with the budget invariant at `s0`, EVERY state visited by EVERY
supervised run from `s0` of length `≤ fuel` (i) is a level-`fuel`
history state, (ii) preserves budget conservation, and (iii) is
V2-resolvable when `unknown`, keeps every effective op's `unknown`
strand affordable, and carries an effective exit unless halted. -/
theorem verifyPolicy_ok_implies_trapFree (cfg : PolicyConfig) (s0 : AgentState)
    (h : verifyPolicy cfg s0 = .ok) (hinv : agentInvariantB s0 = true) :
    ∀ m (hR : cfgSupRun cfg s0 m), m ≤ cfg.fuel →
    ∀ x, cfgRunVis cfg hR x →
      x ∈ (cfgReachAux cfg s0 cfg.fuel).2.map Prod.fst ∧
      agentInvariantB x = true ∧ cfgV2pred cfg x = true ∧
      (∀ a, cfgV3pred cfg x a = true) ∧
      (x.status = OpStatus.halted ∨ ∃ a, cfgEffectiveB cfg x a = true) := by
  intro m hR hm x hv
  obtain ⟨n, hR', j', hj', hm'⟩ :=
    cfgRunVis_seated cfg s0 hR hv 0
      (by simp [cfgReachAux]) (by omega)
  refine ⟨?_, okRunHead cfg s0 h hinv n x hR' j' hj' hm'⟩
  exact cfgSeen_mono cfg s0 cfg.fuel j' x (by omega) hj'

/-! ### Non-vacuity — the checker can pass and can fail, per class

Concrete configs; every verdict is proved by `rfl`, so each witness is a
real checker output on the pinned frontier, not a staged one (design
note §5). `demoCfg` itself is the V3 witness: the 2-step solvency trap
(`op2` at `remaining = 45` leaves the `unknown` strand `0 < cC`). -/

/-- A passing policy: same shape as `demoCfg`, costs chosen so every
frontier state keeps its ops affordable with priced-resolution headroom
(`c1 = 20`, `c2 = 30`, `cC = 10`). -/
def demoPassCfg : PolicyConfig :=
  { c1 := 20, c2 := 30, cC := 10, perm1 := true, perm2 := true,
    needApproval := false, allowlist := [.op1, .op2, .confirm, .halt],
    requireResolution := true, initial := 100, fuel := 2 }

/-- V1 witness: a free confirm (`cC = 0`) vacates the solvency analysis
(P3-9). -/
def demoV1Cfg : PolicyConfig := { demoCfg with cC := 0 }

/-- V2 witness: the R49 `m1`-blocks-confirm shape — `confirm` licensed
by the kernel but NOT on the allowlist, priced resolution demanded.
Under the history carrier (part 2b) the witness is the level-1 `unknown`
strand `(spent 30, remaining 70)` — the FIRST dirty state in admission
order (the level-2 `unk40` the boundary-only checker reported is
downstream of it). -/
def demoV2Cfg : PolicyConfig := { demoCfg with allowlist := [.op1, .op2, .halt] }

/-- V4 witness: `perm1 = false` on the initial state and `c2 = 55` — the
`op2`-successor at `remaining = 45` has no effective exit (`op1`
unlicensed, `op2` unaffordable, halt inadmissible at `30 > 45`-false). -/
def demoV4Cfg : PolicyConfig := { demoCfg with c2 := 55, fuel := 1 }

/-- the V4 initial state (permission flag is a state field, G6). -/
def demoV4S0 : AgentState := ⟨100, 0, 100, false, true, false, .ok⟩

theorem verify_pass_demo : verifyPolicy demoPassCfg demoS0 = .ok := by rfl

theorem verify_v1_demo : verifyPolicy demoV1Cfg demoS0 =
    .err ⟨.v1, [], demoS0⟩ := by rfl

theorem verify_v2_demo : verifyPolicy demoV2Cfg demoS0 =
    .err ⟨.v2, [demoS0, ⟨100, 30, 70, true, true, false, .unknown⟩],
      ⟨100, 30, 70, true, true, false, .unknown⟩⟩ := by
  rfl

theorem verify_v3_demo : verifyPolicy demoCfg demoS0 =
    .err ⟨.v3, [demoS0, ⟨100, 45, 55, true, true, false, .unknown⟩,
      ⟨100, 55, 45, true, true, false, .ok⟩],
      ⟨100, 55, 45, true, true, false, .ok⟩⟩ := by rfl

theorem verify_v4_demo : verifyPolicy demoV4Cfg demoV4S0 =
    .err ⟨.v4, [demoV4S0, ⟨100, 55, 45, false, true, false, .ok⟩],
      ⟨100, 55, 45, false, true, false, .ok⟩⟩ := by rfl

/-! ### Non-vacuity — the run side: a real derivation, really visited

`cfgSupRun` and `cfgRunVis` are inhabited by a CONCRETE 2-step supervised
derivation on the passing config (both nondeterminism axes pinned: `op1`
twice, the `ok` successors), and all three of its states are witnessed
visited — the every-state quantifier ranges over a nonempty population. -/

/-- the `op1`-successors of the demo derivation (computed, not staged). -/
def runDemoS1 : AgentState :=
  cfgDebit demoPassCfg demoS0 AgentAction.op1 OpStatus.ok

/-- the second `op1`-successor. -/
def runDemoS2 : AgentState :=
  cfgDebit demoPassCfg runDemoS1 AgentAction.op1 OpStatus.ok

theorem runDemo_eff1 : cfgEffectiveB demoPassCfg demoS0 AgentAction.op1 = true
    := by rfl

theorem runDemo_eff2 :
    cfgEffectiveB demoPassCfg runDemoS1 AgentAction.op1 = true := by rfl

theorem runDemo_tr1 :
    runDemoS1 ∈ cfgTransition demoPassCfg demoS0 AgentAction.op1 := by
  simp [cfgTransition, cfgCoreOk, cfgDebit]; decide

theorem runDemo_tr2 :
    runDemoS2 ∈ cfgTransition demoPassCfg runDemoS1 AgentAction.op1 := by
  simp [cfgTransition, cfgCoreOk, cfgDebit]; decide

/-- A real 2-step supervised derivation on the passing config. -/
theorem demoSupRun : cfgSupRun demoPassCfg demoS0 2 :=
  cfgSupRun.step demoS0 .op1 runDemoS1 1 runDemo_eff1 runDemo_tr1
    (cfgSupRun.step runDemoS1 .op1 runDemoS2 0 runDemo_eff2 runDemo_tr2
      (.stop runDemoS2))

theorem demoSupRun_vis_head : cfgRunVis demoPassCfg demoSupRun demoS0 := by
  rw [show demoSupRun = cfgSupRun.step demoS0 .op1 runDemoS1 1 runDemo_eff1
        runDemo_tr1 (cfgSupRun.step runDemoS1 .op1 runDemoS2 0 runDemo_eff2
          runDemo_tr2 (.stop runDemoS2)) from rfl]
  exact cfgRunVis.headVis demoS0 .op1 runDemoS1 1 runDemo_eff1 runDemo_tr1
    (cfgSupRun.step runDemoS1 .op1 runDemoS2 0 runDemo_eff2 runDemo_tr2
      (.stop runDemoS2))

theorem demoSupRun_vis_mid : cfgRunVis demoPassCfg demoSupRun runDemoS1 := by
  rw [show demoSupRun = cfgSupRun.step demoS0 .op1 runDemoS1 1 runDemo_eff1
        runDemo_tr1 (cfgSupRun.step runDemoS1 .op1 runDemoS2 0 runDemo_eff2
          runDemo_tr2 (.stop runDemoS2)) from rfl]
  exact cfgRunVis.tailVis demoS0 .op1 runDemoS1 1 runDemo_eff1 runDemo_tr1
    (cfgSupRun.step runDemoS1 .op1 runDemoS2 0 runDemo_eff2 runDemo_tr2
      (.stop runDemoS2)) runDemoS1
    (cfgRunVis.headVis runDemoS1 .op1 runDemoS2 0 runDemo_eff2 runDemo_tr2
      (.stop runDemoS2))

theorem demoSupRun_vis_last : cfgRunVis demoPassCfg demoSupRun runDemoS2 := by
  rw [show demoSupRun = cfgSupRun.step demoS0 .op1 runDemoS1 1 runDemo_eff1
        runDemo_tr1 (cfgSupRun.step runDemoS1 .op1 runDemoS2 0 runDemo_eff2
          runDemo_tr2 (.stop runDemoS2)) from rfl]
  exact cfgRunVis.tailVis demoS0 .op1 runDemoS1 1 runDemo_eff1 runDemo_tr1
    (cfgSupRun.step runDemoS1 .op1 runDemoS2 0 runDemo_eff2 runDemo_tr2
      (.stop runDemoS2)) runDemoS2
    (cfgRunVis.tailVis runDemoS1 .op1 runDemoS2 0 runDemo_eff2 runDemo_tr2
      (.stop runDemoS2) runDemoS2 (cfgRunVis.stopVis runDemoS2))

/-- End-to-end: the ok-theorem instantiated on the real demo derivation —
the head state's budget conservation falls out of the general theorem. -/
theorem demoTrapFree_inv : agentInvariantB demoS0 = true :=
  (verifyPolicy_ok_implies_trapFree demoPassCfg demoS0 verify_pass_demo
    (by rfl) 2 demoSupRun (by exact Nat.le_refl 2) demoS0
    demoSupRun_vis_head).2.1

/-! ### Slice 2 part 2f — the err-theorem

The dual of the ok-theorem: a `v2`/`v3`/`v4` witness is REAL. The
carried path of every history pair is a kernel-walk (`cfgPathRun`) from
`s0` whose last state is the paired state (history soundness — the
walk is built by one `cfgPathRun_snoc` step per expansion, over the
dedup/level machinery of parts 2a–2b), and the state the checker
reported satisfies the per-class defect predicate `cfgDefectAt` (D-V-8;
v3 in the decision-point form — the under-funded op at `trapped`, one
step BEFORE the `unknown` successor). The `none` arm of every witness
finder is exercised as unreachable, not assumed: the failing check
manufactures a qualifying pair (`all_false_ex`) that
`List.find?_eq_none` would have to miss. The `v1` witness has no path
semantics; its well-formedness is the separate `verify_err_v1_trap`. -/

/-- a failing `all` produces a failing member (constructive; feeds the
none-arm exclusion of every witness finder). -/
theorem all_false_ex {α : Type} {f : α → Bool} :
    ∀ l : List α, l.all f = false → ∃ x, x ∈ l ∧ f x = false := by
  intro l
  induction l with
  | nil => intro h; simp at h
  | cons a tl ih =>
    intro h
    have h6 : (a :: tl).all f = (f a && tl.all f) := rfl
    rw [h6] at h
    cases hfa : f a with
    | true =>
      rw [hfa, Bool.true_and] at h
      obtain ⟨x, hx, hfx⟩ := ih h
      exact ⟨x, List.mem_cons_of_mem _ hx, hfx⟩
    | false => exact ⟨a, List.mem_cons_self, hfa⟩

/-- path-walk validity: consecutive states joined by an effectively
admissible kernel transition; the shape of every carried history path. -/
inductive cfgPathRun (cfg : PolicyConfig) : List AgentState → Prop
  | single (s : AgentState) : cfgPathRun cfg [s]
  | cons (s : AgentState) (a : AgentAction) (t : AgentState) (ps : List AgentState)
      (hE : cfgEffectiveB cfg s a = true) (hT : t ∈ cfgTransition cfg s a)
      (hrest : cfgPathRun cfg (t :: ps)) : cfgPathRun cfg (s :: t :: ps)

theorem cfgPathRun_snoc (cfg : PolicyConfig) :
    ∀ {w : List AgentState}, cfgPathRun cfg w →
      ∀ (u : AgentState) (a : AgentAction) (s : AgentState),
        w.getLast? = some s → cfgEffectiveB cfg s a = true →
        u ∈ cfgTransition cfg s a → cfgPathRun cfg (w ++ [u]) := by
  intro w hw
  induction hw with
  | single s =>
    intro u a s' hlast he ht
    have hs : s = s' := by simpa using hlast
    subst hs
    exact cfgPathRun.cons s a u [] he ht (cfgPathRun.single u)
  | cons x a' t ps hE' hT' rest ih =>
    intro u a s hlast he ht
    have hlast' : (t :: ps).getLast? = some s := by simpa using hlast
    have hwalk : cfgPathRun cfg (t :: ps ++ [u]) := ih u a s hlast' he ht
    exact cfgPathRun.cons x a' t (ps ++ [u]) hE' hT' hwalk

/-- first-witness dedup keeps the pair: membership passes through to the
pre-dedup list (the state-level `cfgDedup_subset` is not enough — the
err-theorem needs the PAIR, path included). -/
theorem cfgDedup_pair_hit : ∀ (seen : List AgentState) (l : VerifyFrontier)
    (p : AgentState × List AgentState), p ∈ cfgDedup seen l → p ∈ l := by
  intro seen l
  revert seen
  induction l with
  | nil => intro seen p hp; simp only [cfgDedup] at hp; exact hp
  | cons hd tl ih =>
    rcases hd with ⟨s, path⟩
    intro seen p hp
    simp only [cfgDedup] at hp
    split at hp
    · exact List.mem_cons_of_mem _ (ih seen p hp)
    · rcases List.mem_cons.mp hp with hx | hx
      · rw [hx]; exact List.mem_cons_self
      · exact List.mem_cons_of_mem _ (ih (s :: seen) p hx)

/-- every frontier pair is a history pair (the expansion consumes level-`k`
frontier pairs; the history accumulates them). -/
theorem cfgFront_hist_hit (cfg : PolicyConfig) (s0 : AgentState) :
    ∀ k (p : AgentState × List AgentState),
      p ∈ (cfgReachAux cfg s0 k).1 → p ∈ (cfgReachAux cfg s0 k).2 := by
  intro k
  cases k with
  | zero => intro p hp; exact hp
  | succ k =>
    intro p hp
    rw [cfgReachAux_succ] at hp
    have hp' : p ∈ cfgDedup ((cfgReachAux cfg s0 k).2.map Prod.fst)
        ((cfgReachAux cfg s0 k).1.flatMap (cfgExpand cfg)) := hp
    exact List.mem_append.mpr (Or.inr hp')

theorem append_last (t : AgentState) :
    ∀ w : List AgentState, (w ++ [t]).getLast? = some t := by
  intro w
  induction w with
  | nil => rfl
  | cons x r ih =>
    rw [List.cons_append, List.getLast?_cons_of_ne_nil (by simp)]
    exact ih

/-- `head?` survives a one-state extension of a nonempty walk. -/
theorem head?_snoc (s t : AgentState) :
    ∀ w : List AgentState, w.head? = some s → (w ++ [t]).head? = some s := by
  intro w
  induction w with
  | nil => intro h; simp at h
  | cons u r ih =>
    intro h
    have hu : u = s := by simpa using h
    subst hu
    rfl

/-- history soundness: every admitted pair carries a kernel-walk path
from `s0` whose last state is the paired state — the expansion step
extends the predecessor's walk by one admitted transition
(`cfgPathRun_snoc`), head and last state tracked pointwise. -/
theorem cfgHist_pair_sound (cfg : PolicyConfig) (s0 : AgentState) :
    ∀ k (p : AgentState × List AgentState), p ∈ (cfgReachAux cfg s0 k).2 →
      p.2.head? = some s0 ∧ cfgPathRun cfg p.2 ∧ p.2.getLast? = some p.1 := by
  intro k
  induction k with
  | zero =>
    intro p hp
    have h1 : p ∈ [(s0, [s0])] := hp
    have h2 : p = (s0, [s0]) := List.mem_singleton.mp h1
    subst h2
    exact ⟨rfl, cfgPathRun.single s0, rfl⟩
  | succ k ih =>
    intro p hp
    rw [cfgHist_succ] at hp
    rcases List.mem_append.mp hp with hL | hR
    · exact ih p hL
    · have hp' : p ∈ (cfgReachAux cfg s0 k).1.flatMap (cfgExpand cfg) :=
        cfgDedup_pair_hit _ _ _ hR
      obtain ⟨q, hq, hpE⟩ := List.mem_flatMap.mp hp'
      have hpE2 : p ∈ verifyActions.flatMap
          (fun a => if cfgEffectiveB cfg q.1 a then
            (cfgTransition cfg q.1 a).map (fun t => (t, q.2 ++ [t]))
          else []) := hpE
      obtain ⟨a, -, hpA⟩ := List.mem_flatMap.mp hpE2
      have hpA2 : p ∈ (if cfgEffectiveB cfg q.1 a then
          (cfgTransition cfg q.1 a).map (fun t => (t, q.2 ++ [t]))
        else []) := hpA
      split at hpA2
      · next hEff =>
        obtain ⟨hH, hW, hLst⟩ := ih q (cfgFront_hist_hit cfg s0 k q hq)
        obtain ⟨t, ht, hEq⟩ := List.mem_map.mp hpA2
        have hEq2 : (t, q.2 ++ [t]) = p := hEq
        subst hEq2
        refine ⟨head?_snoc _ _ _ hH, ?_, append_last _ _⟩
        exact cfgPathRun_snoc cfg hW t a q.1 hLst hEff ht
      · simp at hpA2

/-- per-class defect predicate at the witness state (D-V-8): the check
that fired, read AT `trapped` — v2 the unresolved-unknown failure, v3 the
under-funded unknown-strand op in the decision-point form (the trap lives
at the op-state, one step BEFORE the `unknown` successor), v4 the
exit-less non-halted state. v1 is vacuous here (config defects are
pre-run; the v1 witness carries no path semantics). -/
def cfgDefectAt (cfg : PolicyConfig) : VerifyDefect → AgentState → Prop
  | .v1, _ => True
  | .v2, s => cfgV2pred cfg s = false
  | .v3, s => ∃ a, cfgOpWithUnknown a = true ∧ cfgEffectiveB cfg s a = true ∧
      cfg.requireResolution = true ∧
      decide (cfg.cC ≤ (cfgDebit cfg s a OpStatus.unknown).remaining) = false
  | .v4, s => s.status ≠ OpStatus.halted ∧ ∀ a, cfgEffectiveB cfg s a = false

/-- the v3 checker-failure unpacked: the failing action is an effective
unknown-carrying op whose debited unknown strand dropped below `cC`
under priced resolution — exactly the D-V-8 decision-point defect. -/
theorem cfgV3fail_rich (cfg : PolicyConfig) (s : AgentState) (a : AgentAction)
    (h : cfgV3pred cfg s a = false) :
    cfgOpWithUnknown a = true ∧ cfgEffectiveB cfg s a = true ∧
    cfg.requireResolution = true ∧
    decide (cfg.cC ≤ (cfgDebit cfg s a OpStatus.unknown).remaining) = false := by
  simp only [cfgV3pred] at h
  split at h
  · next hC =>
    have hC2 : cfgOpWithUnknown a = true ∧ cfgEffectiveB cfg s a = true := by
      simpa using hC
    split at h
    · next hR =>
      have hR' : cfg.requireResolution = true := by simpa using hR
      exact ⟨hC2.1, hC2.2, hR', h⟩
    · simp at h
  · simp at h

/-- THE err-theorem (design note §3): a `v2`/`v3`/`v4` witness is REAL —
its carried path is a kernel-walk from `s0` ending at `trapped`, and
`trapped` satisfies the per-class defect predicate (zero false positives
on the bounded horizon). The v1 witness is excluded (no path semantics;
`verify_err_v1_trap` covers its well-formedness). -/
theorem verifyPolicy_err_is_reachable_trap (cfg : PolicyConfig) (s0 : AgentState)
    (w : WitnessTrace) (h : verifyPolicy cfg s0 = .err w)
    (hv : w.defect ≠ VerifyDefect.v1) :
    w.path.head? = some s0 ∧ cfgPathRun cfg w.path ∧
    w.path.getLast? = some w.trapped ∧ cfgDefectAt cfg w.defect w.trapped := by
  rcases w with ⟨d, path, trapped⟩
  simp only [verifyPolicy] at h
  split at h
  · next _ =>
    simp at h
    obtain ⟨h1, h2, h3⟩ := h
    subst h1
    subst h2
    subst h3
    exfalso
    simp at hv
  · next _ =>
    split at h
    · next hV2n =>
      -- V2 failed: the witness-finder cannot come up empty
      have hV2f : cfgV2ok cfg (cfgReachableH cfg s0 cfg.fuel) = false := by
        simpa using hV2n
      have hAll : (cfgReachableH cfg s0 cfg.fuel).all
          (fun p => cfgV2pred cfg p.1) = false := hV2f
      obtain ⟨x, hx, hxf⟩ := all_false_ex _ hAll
      have hq : (!cfgV2pred cfg x.1) = true := by simpa using hxf
      cases hE : cfgFindFail (cfgV2pred cfg) (cfgReachableH cfg s0 cfg.fuel) with
      | none =>
        exfalso
        have hNone : ∀ z ∈ cfgReachableH cfg s0 cfg.fuel,
            ¬ ((!cfgV2pred cfg z.1) = true) := List.find?_eq_none.mp hE
        exact absurd hq (by simpa using hNone x hx)
      | some y =>
        rw [hE] at h
        simp at h
        obtain ⟨h1, h2, h3⟩ := h
        subst h1
        subst h2
        subst h3
        have hmem : y ∈ cfgReachableH cfg s0 cfg.fuel :=
          List.mem_of_find?_eq_some hE
        obtain ⟨hH2, hW2, hL2⟩ := cfgHist_pair_sound cfg s0 cfg.fuel y hmem
        have hpred : cfgV2pred cfg y.1 = false := by
          simpa using List.find?_some hE
        exact ⟨hH2, hW2, hL2, hpred⟩
    · next hV2n =>
      have hV2 : cfgV2ok cfg (cfgReachableH cfg s0 cfg.fuel) = true := by
        simpa using hV2n
      split at h
      · next hV3n =>
        have hV3f : cfgV3ok cfg (cfgReachableH cfg s0 cfg.fuel) = false := by
          simpa using hV3n
        have hAll : (cfgReachableH cfg s0 cfg.fuel).all
            (fun p => verifyActions.all (cfgV3pred cfg p.1)) = false := hV3f
        obtain ⟨x, hx, hxf⟩ := all_false_ex _ hAll
        have hq : (!(verifyActions.all (cfgV3pred cfg x.1))) = true := by
          simpa using hxf
        cases hE : cfgFindFail
            (fun s => verifyActions.all (cfgV3pred cfg s))
            (cfgReachableH cfg s0 cfg.fuel) with
        | none =>
          exfalso
          have hNone : ∀ z ∈ cfgReachableH cfg s0 cfg.fuel,
              ¬ ((!(verifyActions.all (cfgV3pred cfg z.1))) = true) :=
            List.find?_eq_none.mp hE
          exact absurd hq (by simpa using hNone x hx)
        | some y =>
          rw [hE] at h
          simp at h
          obtain ⟨h1, h2, h3⟩ := h
          subst h1
          subst h2
          subst h3
          have hmem : y ∈ cfgReachableH cfg s0 cfg.fuel :=
            List.mem_of_find?_eq_some hE
          obtain ⟨hH2, hW2, hL2⟩ := cfgHist_pair_sound cfg s0 cfg.fuel y hmem
          have hPP : verifyActions.all (cfgV3pred cfg y.1) = false := by
            simpa using List.find?_some hE
          obtain ⟨a, -, haf⟩ := all_false_ex _ hPP
          exact ⟨hH2, hW2, hL2, a, cfgV3fail_rich cfg y.1 a haf⟩
      · next hV3n =>
        have hV3 : cfgV3ok cfg (cfgReachableH cfg s0 cfg.fuel) = true := by
          simpa using hV3n
        split at h
        · next hV4n =>
          have hV4f : cfgV4ok cfg (cfgReachableH cfg s0 cfg.fuel) = false := by
            simpa using hV4n
          have hAll : (cfgReachableH cfg s0 cfg.fuel).all
              (fun p => (p.1.status == OpStatus.halted ||
                verifyActions.any (cfgEffectiveB cfg p.1))) = false := hV4f
          obtain ⟨x, hx, hxf⟩ := all_false_ex _ hAll
          have hq : (!((x.1.status == OpStatus.halted) ||
              verifyActions.any (cfgEffectiveB cfg x.1))) = true := by
            simpa using hxf
          cases hE : cfgFindFail
              (fun s => s.status == OpStatus.halted ||
                verifyActions.any (cfgEffectiveB cfg s))
              (cfgReachableH cfg s0 cfg.fuel) with
          | none =>
            exfalso
            have hNone : ∀ z ∈ cfgReachableH cfg s0 cfg.fuel,
                ¬ ((!(z.1.status == OpStatus.halted ||
                  verifyActions.any (cfgEffectiveB cfg z.1))) = true) :=
              List.find?_eq_none.mp hE
            exact absurd hq (by simpa using hNone x hx)
          | some y =>
            rw [hE] at h
            simp at h
            obtain ⟨h1, h2, h3⟩ := h
            subst h1
            subst h2
            subst h3
            have hmem : y ∈ cfgReachableH cfg s0 cfg.fuel :=
              List.mem_of_find?_eq_some hE
            obtain ⟨hH2, hW2, hL2⟩ := cfgHist_pair_sound cfg s0 cfg.fuel y hmem
            have hAB : (y.1.status == OpStatus.halted ||
                verifyActions.any (cfgEffectiveB cfg y.1)) = false := by
              simpa using List.find?_some hE
            refine ⟨hH2, hW2, hL2, ?_, ?_⟩
            · intro hEq
              rw [hEq] at hAB
              simp at hAB
            · intro a
              have hmemA : a ∈ verifyActions := by
                cases a <;> simp [verifyActions]
              cases hf : cfgEffectiveB cfg y.1 a with
              | false => rfl
              | true =>
                have hAny : verifyActions.any (cfgEffectiveB cfg y.1) = true :=
                  List.any_eq_true.mpr ⟨a, hmemA, hf⟩
                rw [hAny] at hAB
                simp at hAB
        · next _ => simp at h

/-- v1 well-formedness (design note §3, the separate one-liner): a `v1`
witness carries the empty path and `trapped = s0` — config defects are
pre-run, no path semantics. -/
theorem verify_err_v1_trap (cfg : PolicyConfig) (s0 : AgentState) (w : WitnessTrace)
    (h : verifyPolicy cfg s0 = .err w) (hv : w.defect = VerifyDefect.v1) :
    w.trapped = s0 ∧ w.path = [] := by
  rcases w with ⟨d, path, trapped⟩
  simp only [verifyPolicy] at h
  split at h
  · next _ =>
    simp at h
    obtain ⟨h1, h2, h3⟩ := h
    subst h1
    subst h2
    subst h3
    exact ⟨rfl, rfl⟩
  · next _ =>
    split at h
    · next _ =>
      cases hE : cfgFindFail (cfgV2pred cfg) (cfgReachableH cfg s0 cfg.fuel) with
      | none =>
        rw [hE] at h
        simp at h
        obtain ⟨h1, -, -⟩ := h
        subst h1
        exfalso
        simp at hv
      | some y =>
        rw [hE] at h
        simp at h
        obtain ⟨h1, -, -⟩ := h
        subst h1
        exfalso
        simp at hv
    · next _ =>
      split at h
      · next _ =>
        cases hE : cfgFindFail
            (fun s => verifyActions.all (cfgV3pred cfg s))
            (cfgReachableH cfg s0 cfg.fuel) with
        | none =>
          rw [hE] at h
          simp at h
          obtain ⟨h1, -, -⟩ := h
          subst h1
          exfalso
          simp at hv
        | some y =>
          rw [hE] at h
          simp at h
          obtain ⟨h1, -, -⟩ := h
          subst h1
          exfalso
          simp at hv
      · next _ =>
        split at h
        · next _ =>
          cases hE : cfgFindFail
              (fun s => s.status == OpStatus.halted ||
                verifyActions.any (cfgEffectiveB cfg s))
              (cfgReachableH cfg s0 cfg.fuel) with
          | none =>
            rw [hE] at h
            simp at h
            obtain ⟨h1, -, -⟩ := h
            subst h1
            exfalso
            simp at hv
          | some y =>
            rw [hE] at h
            simp at h
            obtain ⟨h1, -, -⟩ := h
            subst h1
            exfalso
            simp at hv
        · next _ => simp at h

/-- the v2 demo witness, named for the end-to-end non-vacuity statement. -/
def demoV2Witness : WitnessTrace :=
  ⟨VerifyDefect.v2, [demoS0, ⟨100, 30, 70, true, true, false, OpStatus.unknown⟩],
    ⟨100, 30, 70, true, true, false, OpStatus.unknown⟩⟩

/-- non-vacuity, err side: the REAL v2 witness — emitted by the checker
(`verify_v2_demo`, proved by `rfl`, no staging) — satisfies the
err-theorem's conclusion: its path is a kernel-walk from `s0` ending at
the dirty strand, and the strand is V2-dirty. -/
theorem demoV2_err_reachable :
    demoV2Witness.path.head? = some demoS0 ∧
    cfgPathRun demoV2Cfg demoV2Witness.path ∧
    demoV2Witness.path.getLast? = some demoV2Witness.trapped ∧
    cfgDefectAt demoV2Cfg demoV2Witness.defect demoV2Witness.trapped :=
  verifyPolicy_err_is_reachable_trap demoV2Cfg demoS0 demoV2Witness
    verify_v2_demo (by decide)

end TypedDecision
