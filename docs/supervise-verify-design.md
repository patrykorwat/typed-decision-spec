# Supervise/Verify — the t=0 policy & domain checker (design note, v2)

Status: JUDGE-AUDITED (Mistral Vibe, single-shot, 2026-12-04; verdict
FIX-FIRST — 3×P1 / 5×P2 / 3×P3; ALL findings applied in this revision,
see §7). Issue #62 (P0, milestone 10). Builds on
`TypedDecision/Supervise/Agent.lean` (the budgeted-agent kernel, #50)
and `TypedDecision/Supervise/Wire.lean` (#34). Core Lean 4 only; the
Wire.lean axiom-gate discipline applies (zero `Mathlib`, zero
`sorryAx`, zero `Classical.choice`, no `native_decide`).

## 1. What is verified, and when

`Verify.lean` is a CONFIGURATION-TIME (`t = 0`) checker: given a policy
configuration and the initial agent state, it decides — before the first
model call — whether the bounded closed world the policy induces is free
of the compositional defects that per-call runtime middleware
(`t > 0`, one proposed call at a time) is structurally blind to. The two
motivating traps, both observed empirically:

* the R49 allowlist-blocks-confirm deadlock (`m1` refusing the `m4`
  priced recovery primitive), and
* the 2-step solvency trap: an op admissible at `remaining` whose
  `unknown`-branch successor leaves `remaining' < confirmCost`, so the
  modeled timeout strand cannot be priced-resolved.

The checker returns `VerifyResult := .ok | .err WitnessTrace`: either the
policy is certified trap-free on the bounded horizon, or a CONCRETE
reachable counterexample (defect class, step-by-step state trace from
`s0`, trapped state) is produced.

## 2. Design decisions (binding for the implementation)

D-V-1 (representation — reuse, no second wire). The checker is
parameterized over the EXISTING `AgentState` / `AgentAction` / `OpStatus`
vocabulary from `Agent.lean`, reused verbatim. No new index-table wire
layer is introduced: `AgentState` fields are `Nat`/`Bool`/`OpStatus`, the
state space reachable from `s0` under a fuel bound is finite BY
CONSTRUCTION (frontier expansion), so no state enumeration table is
needed. The `SystemWire` table machinery stays where it is (supervisory
system #34); `Verify.lean` does not re-encode it. (The observation
vocabulary `agentProposals`/`agentInterpret` is consumed, not re-derived
— see D-V-7/V2 and P2-8 resolution there.)

D-V-2 (PolicyConfig — the declared surface).

```
structure PolicyConfig where
  c1 c2 cC : Nat            -- per-action costs; cC = confirmCost
  perm1 perm2 : Bool        -- permission flags (run-constant, G6)
  needApproval : Bool       -- carried for the record; escalation is
                            -- terminal (G2c) and out of t=0 scope (§6)
  allowlist : List AgentAction  -- the middleware layer's licenses
  requireResolution : Bool  -- an `unknown` strand must be PRICED-resolved
                            -- (confirm); when false, any exit — halt
                            -- included — counts as resolved
  initial : Nat             -- declared initial budget
  fuel : Nat                -- step bound of the verified horizon
```

The worst-case debit `maxDebit a` is COMPUTED, never supplied:
`maxDebit a = cfgCost cfg a` (the debit is deterministic in amount; the
nondeterminism lives in the successor STATUS, not the debit). A supplied
maxDebit field would be a forged-data surface with no payoff — the same
computed-never-supplied discipline as the response contracts.
`allowlist.Nodup` is checked at t=0 as a sanity obligation only — a
duplicated entry is semantically inert (membership is what the gates
read); the check guards malformed configs, not behavior (P3-11).
Zero-cost ops (`c1 = 0` or `c2 = 0`) are harmless under a fuel bound and
deliberately NOT checked — only `cC > 0` is load-bearing (a free confirm
would vacate the solvency analysis; P3-9 resolution).

D-V-3 (kernel parameterization, mirror WITH pointwise tie-back). The
kernel functions are parameterized mirrors of the Agent.lean shapes with
config fields in place of the pinned constants: `cfgCoreOk` (status
applicability, perm flag, headroom `cfgCost a ≤ remaining`, halt escape
`cfgHaltAdmissibleB`), `cfgDebit`, `cfgTransition` (ops: two successors
`ok`/`unknown`, both debited; confirm: deterministic reset; halt:
terminal), `cfgAdmissibleB = cfgCoreOk s a && (cfgTransition s
a).all agentInvariantB` — the invariant is budget conservation against
the STATE's own `initial` (G5), unchanged. Slice 2 carries POINTWISE
equality lemmas at the pinned demo config
(`cfgTransition demoCfg = agentTransition`, likewise debit / coreOk /
admissible — `rfl`/`funext`, within the `[propext, Quot.sound]` budget):
the certificate certifies the DEPLOYED kernel, not a parallel
universe (P1-3). Full simulation beyond the pinned instantiation stays
out of scope (§6).

D-V-4 (allowlist = middleware layer OVER the kernel, R49 placement).
Effective admissibility is `cfgEffectiveB s a := cfgAdmissibleB s a &&
allowlisted a` — the allowlist filters AFTER the kernel policy, exactly
the arm-B `m1` placement. This is the layer whose compositional faults
V2/V4 catch: the kernel alone never deadlocks (halt escape, proved in
#50), but the allowlist can block halt or confirm.

D-V-5 (reachability — path-carrying frontier, deterministic; order
PINNED literally). Exploration order, replicated IDENTICALLY by the
Python mirror (P2-6): actions in declaration order
`[op1, op2, confirm, halt]`; per action, successors in transition
order (`[ok, unknown]` for the ops — the `ok` successor first). 
`cfgReachableP cfg s0 : Nat → List (AgentState × Path)` where
`Path := List AgentState` is the walked path `s0 :: … :: s` (head s0):
`R 0 = [(s0, [s0])]`; `R (k+1)` expands every pair by every
effectively-admissible action's successors in the pinned order and drops
a new pair whose state was already reached at an earlier-or-equal level
(first-witness wins — deterministic and export-stable). Frontier
membership never loses a STATE (dedup is by state, keeping the first
path), which is what the soundness direction needs; path validity is
structural (each stored path is built by consing one transition step)
and proved by induction on the frontier recursion — no BFS re-derivation
at witness time.

D-V-6 (V1 — checks + theorems, no table diff). There is no stored
`safe` table in the config (D-V-2), so the wire-era
`safe == recomputeSafe` forged-table surface does not exist: safety is
computed from the same defs it is defined by, and the integrity
obligation becomes the proved identity of the two computations
(`cfgSafeB s a = cfgAdmissibleB s a ∧ successors-invariant`, with the
admissible→safe direction a theorem mirroring `agent_admissible_safe`).
Runtime-checked at t=0: `allowlist.Nodup` (sanity, P3-11); `cC > 0`;
`s0` well-formed (`agentInvariantB s0`, `s0.initial = cfg.initial`,
`s0.status = ok`). D4 (`admitted → successors ≠ []`) is a theorem of the
transition shape (ops/confirm/halt branches are literal cons-lists under
`cfgCoreOk`), mirroring the #50 kernel — proved, not checked.

D-V-7 (V2/V3/V4 — the three bounded checks over the frontier).

* V2 (resolution coherence, requireResolution-parameterized — P1-1).
  Antecedent: frontier state `s` with `s.status = unknown` (the
  ¬invariant disjunct of v1 is vacuous on the frontier — every frontier
  state satisfies the invariant, lemma `frontier_invariant` in slice 2;
  the disjunct is KEPT for issue-letter fidelity WITH that lemma, per
  P2-8). Recovery, per config:
  - `requireResolution = true`: the strand must be PRICED-resolvable —
    `confirm ∈ allowlist ∧ cfgCoreOk s .confirm` (affordability is
    V3's job at the predecessor; here only licensing is demanded). This
    is the R49 m1-blocks-m4 shape: halt being available does NOT
    satisfy the check when the policy demands priced resolution.
  - `requireResolution = false`: any exit suffices —
    `∃ a, cfgEffectiveB s a` (halt included).
  The observation-path form of the issue (∃ proposal `o` with
  `agentInterpret s o = some a` and `a` licensed) is KEPT and proved
  EQUIVALENT to the direct form by a named lemma
  (`v2_obs_iff_direct`; on the fixed vocabulary `agentInterpret` is
  surjective onto status-applicable actions) — P2-8 resolution: kept
  with the lemma, not assumed.
* V3 (worst-case timeout solvency, 2-step lookahead; allowlist-aware —
  P2-4): for every frontier state `s`, every `a` with
  `cfgEffectiveB s a` whose transition carries an `unknown` successor
  (the two ops): `requireResolution → (cfgDebit s a .unknown).remaining
  ≥ cC`. Quantifying over effectively-admissible ops only keeps the
  check co-extensive with reachable traps (a trap through an op the
  allowlist never lets run is not a defect — P2-4). This is the check
  the step-local `maxDebit a ≤ remaining` headroom cannot express.
* V4 (bounded deadlock freedom): every frontier state `s` with
  `s.status ≠ halted` has an exit: `∃ a, cfgEffectiveB s a` — the halt
  escape INCLUDED only when halt survives the allowlist (D-V-4; the
  R49 m1-blocks-halt deadlock fires here).

`verifyPolicy cfg s0` runs V1, then the frontier once, then V2/V3/V4
over it, short-circuiting at the FIRST failing check in the fixed order
V1 → V2 → V3 → V4 (deterministic witness priority; documented, not
incidental).

D-V-8 (WitnessTrace; v3 trapped-state semantics pinned — P2-5).

```
inductive VerifyDefect | v1 | v2 | v3 | v4
structure WitnessTrace where
  defect : VerifyDefect
  path : List AgentState    -- s0 :: … :: trapped; []-path only for v1
  trapped : AgentState
```

`path` is nonempty with head `s0` for v2/v4 and `trapped` is the path's
last state; the per-class meaning of "trapped exhibits the defect" is
the state-predicate AT `trapped` (v2: the unresolved-unknown predicate;
v4: the no-exit predicate). For v3 the trap lives at the OP-state, one
step BEFORE the `unknown` successor: `trapped` is the frontier state
where the under-funded op sits, and the v3 defect predicate is
`∃ a, cfgEffectiveB (trapped) a ∧ unknown-successor ∧
(cfgDebit trapped a .unknown).remaining < cC` — the path ends at the
decision point, NOT extended through the offending branch (a second
design, path-through-successor, was considered and rejected: it would
make `trapped` a state the checker did not examine at V3 and complicate
the err-theorem's predicate). A `v1` witness carries the empty path and
`trapped = s0` (config defects are pre-run).

## 3. Slice 2 — the theorems (statements pinned now)

Runs are SUPERVISED runs (P1-2): `cfgSupRun cfg` — a finite trace from
`s0` in which every taken action is effectively admissible
(`cfgEffectiveB`) and every step's successor is a `cfgTransition`
successor (nondeterministic resolution between them, D3 — no
probabilities). BOTH nondeterminism axes are inside the predicate:
which effectively-admissible action is taken, and which successor the
transition yields.

* `verifyPolicy_ok_implies_trapFree`: `verifyPolicy cfg s0 = .ok ∧
  agentInvariant s0 →` every `cfgSupRun` trace from `s0` of length
  `≤ cfg.fuel` (i) visits only frontier states, (ii) preserves budget
  conservation at every state, and (iii) never reaches an
  unresolvable-`unknown` or exit-less non-terminal state within the
  horizon. The run quantifier is over `cfgSupRun` at the SUPPLIED
  config — via the D-V-3 pointwise lemmas this IS the deployed kernel's
  supervised fragment at the pinned demo config. Proof shape: induction
  on the trace length; the frontier-completeness lemma (every
  effectively-admissible one-step successor of a frontier state is a
  frontier state at the next level; first-witness dedup preserves
  membership) is the workhorse. The composition lemma
  `frontier_unknown_resolvable` (every unknown frontier state of a
  passing policy is resolvable: V3 fired at the predecessor and V2 at
  the state — NAMED, per the judge's hidden-assumptions note, not
  implicit) discharges (iii)'s unknown clause; the exit clause comes
  from V4 directly.
* `verifyPolicy_err_is_reachable_trap`: `verifyPolicy cfg s0 = .err w ∧
  w.defect ∈ {v2, v3, v4} →` `w.path` is a valid `cfgSupRun` path
  `s0 →* w.trapped` (frontier construction, D-V-5) and `w.trapped`
  satisfies the per-class defect predicate of D-V-8 (zero false
  positives on the bounded horizon). `v1` witnesses are excluded here
  (no path semantics); their well-formedness (`trapped = s0`) is a
  separate one-liner.

Non-vacuity (named, one per class, concrete configs): a passing policy
(all four checks green, full `verifyPolicy … = .ok` by `rfl`/`decide`)
and a failing one per V1–V4 — including the R49 allowlist-blocks-confirm
witness (allowlist without `confirm`, op admissible,
`requireResolution = true`, timeout strand halt-resolvable but not
priced-resolvable → V2 fires DESPITE halt being licensed: the
P1-1-corrected semantics) and the 2-step solvency trap (`c1 ≤ rem`,
`rem < c1 + cC`, `requireResolution = true` → V3).

## 4. Slice 3 — conformance bridge

New `ver_*` frozen keys appended to `tier1.json` via the canonical path
(`ExportVectors.lean` computes from the PROVED definitions; sha256
re-pinned; zero drift on existing keys asserted first). Exported per
demo config + `s0`: the four check outcomes, the `VerifyResult`, one ok
and one err witness (full path) — enough to exercise every defect class
V1–V4 on both sides. Demo-config `fuel` stays SMALL (≤ 5) in the frozen
vectors: the pass witness is kernel-evaluated (`decide` over the whole
frontier computation) and reduction cost grows with the frontier, not
just fuel (P2-7). The Python mirror re-implements frontier + checks
independently WITH THE PINNED exploration order of D-V-5 (paths compared
as exact lists; order is data, pinned on both sides — P2-6); negative
probe teeth each MUTATE one ingredient per class and ASSERT DETECTION:
the mutated vector must make the mirror's verdict differ from the frozen
value — a tooth that merely runs is not a tooth (P2-6). Axiom sweep on
every new top-level declaration (`⊆ [propext, Quot.sound]`; target zero
`Classical.choice` per the issue; all frontier/check code stays
constructive — Nat/Bool/enum decidability only, no `Classical.em` in
code paths).

## 5. Non-vacuity guards (checked at implementation, before freeze)

The checker must be able to FAIL: each V-class has a committed failing
config; the pass-witness runs `.ok` end-to-end; the frontier is
nonempty (`s0` always present); unknown states are reachable (the
op-timeout branch — witnessed by the V2/V3 failing configs whose trap
state sits on an unknown strand descended from an op, `s0.status = ok`
being a V1 obligation).

## 6. Out of scope

No probabilities on transitions (`Response.probs` never a transition
kernel, D3 — unchanged); no simulation beyond the pinned pointwise
equalities of D-V-3 (the mirrors at arbitrary configs are the verified
object; the pinned demo config is the conformance anchor); approval/
escalation dynamics (`needApproval` recorded, escalation is terminal at
t>0 — the t=0 checker does not model the approver); no changes to frozen
R3–R6/R49/R50 artifacts; no `Enforce.enforce` reuse (the A5 kernel
divergence is recorded in #50; the verifier reasons about the agent
kernel directly).

## 7. Revision history (append-only)

- v1 (2026-12-04): initial draft; judge audit requested pre-implementation.
- v2 (2026-12-04): judge verdict FIX-FIRST (3×P1 / 5×P2 / 3×P3) applied in full —
  P1-1 V2 made requireResolution-parameterized (priced-confirm vs any-exit),
  halting no longer satisfies demanded priced resolution;
  P1-2 ok-theorem quantifier pinned to SUPERVISED runs (`cfgSupRun`),
  both nondeterminism axes inside the predicate;
  P1-3 pointwise equality lemmas mirror↔kernel at the pinned demo config
  added to slice 2 (certificate covers the deployed kernel);
  P2-4 V3 quantifier restricted to effectively-admissible ops;
  P2-5 v3 trapped-state semantics pinned (decision-point state + named
  defect predicate; path-through-successor rejected, rationale in D-V-8);
  P2-6 exploration order pinned literally, mirrored in Python, teeth
  assert detection (mutated vector ⇒ mirror verdict differs);
  P2-7 demo fuel ≤ 5 in frozen vectors (kernel-reduction budget);
  P2-8 observation-path form kept WITH equivalence lemma
  `v2_obs_iff_direct`; vacuous ¬invariant disjunct kept WITH
  `frontier_invariant` lemma;
  P3-9 zero-cost ops documented harmless, only `cC > 0` checked;
  P3-10 acceptance wording: lake build zero errors AND zero warnings;
  "all teeth fire" explicit CI gate beside bridge-green;
  P3-11 `allowlist.Nodup` documented as sanity-only (duplicates inert);
  hidden assumptions recorded: constructive decidability only in
  frontier/check code; `frontier_unknown_resolvable` named composition
  lemma (V3-at-predecessor ∧ V2-at-state) in slice 2.

## 8. Dated amendment (2026-12-04, post slice-2a probe) — the check carrier is the accumulated first-witness history

Probe evidence (`escCfg` = `c1 30, c2 95, cC 10`, full allowlist,
`requireResolution`, `fuel 2`, kernel `s0`): `verifyPolicy = .ok` while
the level-1 state `remaining 5, status unknown` is V2-defective
(confirm unaffordable, `10 > 5`) and lies on the supervised step
`s0 –op2→ unk5`; the defect halts out (`halted5` on the boundary level,
V2-vacuous there). Blanket coverage monotonicity — a per-state defect at
first-reach `j < fuel` propagating to a boundary-layer defect — is
FALSE, so the boundary-layer reading of D-V-7 does not deliver §3's
ok-theorem clause (iii) as stated.

Resolution (binding for slice 2 part 2b and the slice-3 bridge): the
level-`k` frontier is the first-reach-`k` layer; V2/V3/V4 and the
witness finder run over the ACCUMULATED first-witness history — every
pair admitted by the dedup at any level `0..fuel`, in admission
(level-ascending) order. "The frontier once" (D-V-7) is realized as: the
exploration runs once; the checks quantify over the history. Then every
run state of position `≤ fuel` is a history state (first-reach
`≤ position`; front membership of reachable states via the
dedup-cover lemma), and the ok-theorem of §3 holds AS STATED — clause
(iii) blanket, no weakening.

Consequences, pinned now:

* `cfgReachAux` carries `(frontier, history)`; the seen-set is
  `history.map Prod.fst` (derived, not stored twice).
* The slice-2 membership lemmas re-base on the new carrier; the
  frontier projections keep their shape (`cfgReachableP` unchanged).
* The V2 demo witness migrates to the level-1 `unk70` with path
  `[s0, unk70]` — same defect, found earlier in admission order
  (canonical BFS witness priority, unchanged discipline). The V3/V4
  demo witnesses are boundary states and are pinned/unpinned by their
  `rfl` lemmas at implementation time.
* The err-theorem shape is unchanged: `trapped` is a history state, the
  carried path is its first-witness path (consecutive supervised steps
  by construction).
* The ok-theorem packages the run induction with the level bookkeeping
  `j + m ≤ fuel` (head at front level `j`, run length `m`); the step
  closes `j' + n ≤ (j+1) + n ≤ fuel`.
