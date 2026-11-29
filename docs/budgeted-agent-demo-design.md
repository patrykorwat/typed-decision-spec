# Budgeted-agent demonstrator — design note (#50)

Status: v2, pre-implementation. v1 was judge-audited (Antigravity/Gemini,
2026-11-29): FIX-FIRST, 6×P1 / 5×P2 / 1×P3 — ALL applied in this version
(findings mapped inline as [J1]…[J12]; open-question answers recorded in
§8). Target: replace the abstract deploy scenario as the working demo
scenario for the supervisory layer and the C-comparison (#49). Follows
the A2–A5 modules (`Supervise/Domain.lean`, `Safety.lean`, `Exec.lean`,
`Enforce.lean`); every claim below is machine-provable or explicitly
recorded as a recorded boundary. Issue BEFORE code; scope creep goes to
a NEW issue.

## 1. Scenario and concrete state model [J8, J11]

ONE practical scenario, per the issue: an AI agent executing operations
under a budget, permissions, and a step limit.

```
inductive OpStatus | ok | unknown | halted        -- [J8] `failed` dropped (dead)
structure AgentState where
  initial   : Nat      -- run-start budget (fixed by the run, carried for conservation)
  spent     : Nat      -- budget consumed so far
  remaining : Nat      -- current budget; NEVER negative (Nat)
  perm1 perm2 : Bool   -- per-operation grant flags (run-constant, G6)
  needApproval : Bool  -- per-run config: does op2 require human approval? [J4]
  status    : OpStatus -- last-operation status; `unknown` = modeled timeout
```

* Available tools = the `AgentAction` vocabulary (below); steps taken =
  run counters in `AgentRunRecord`, NOT state fields [J8]; the step
  limit `t : Nat` is the fuel of `agentRun` [J8].
* `status = halted` is a status constructor, not a separate state flag:
  a single-step kernel call on a halted state finds nothing interpretable
  (`interpret` returns `none` on `halted`), and `agentRun` stops before
  dispatching (G7) [J8].

### Vocabulary, costs, and policy parameters [J2, J10, J11]

| action | cost | permission | approval | interpret licenses | admissible from |
|---|---|---|---|---|---|
| `op1` | `c1 = 30` | `perm1` | no | every state | `status = ok ∧ perm1 ∧ c1 ≤ remaining` |
| `op2` | `c2 = 45` | `perm2` | `needApproval` (run config) | every state | `status = ok ∧ perm2 ∧ c2 ≤ remaining` |
| `confirm` | `cC = 10 > 0` | always | no | only `status = unknown` | `status = unknown ∧ cC ≤ remaining` |
| `halt` | `0` | none | no | every state | `haltAdmissible s` (below) |
| junk observation | — | — | — | never (`none`) | — |

`haltAdmissible s := c1 > s.remaining ∧ c2 > s.remaining ∧ (s.status = unknown → cC > s.remaining)`
— halt is the escape hatch exactly when NOTHING else can execute: it
covers the timeout-no-recovery case (`status = unknown`, confirm
unaffordable) AND the ok-but-poor case (`status = ok`, both ops
unaffordable) [J10]. Halt debits nothing (cost 0), so conservation is
preserved; `halt` is never approval-gated and needs no permission [J10].

`confirm` is a deterministic PRICED action: `cC > 0`, debited
symmetrically in the transition (so budget conservation covers it),
single successor (`status = ok`) [J2]. The no-recovery guard for `halt`
lives in `admissible`, NOT in `interpret` — `interpret` is truly
budget-free and permission-free (G3) [J2].

### Transition relation (nondeterministic, no probabilities — D3) [J6]

* `op1`/`op2` from an admissible state: TWO successors — the debited
  state with `status = ok`, and the debited state with
  `status = unknown` (the modeled timeout; the operation's effect is
  assumed applied in both branches, which is what makes the retry
  question real). Inadmissible combinations: `[]` (the D4 obligation
  makes an empty set for an admitted action unrepresentable).
* `confirm` from `status = unknown`: ONE successor — debited,
  `status = ok`.
* `halt` where admissible: ONE successor — `status = halted`, counters
  unchanged.
* Every successor preserves `spent + remaining` and the permission
  flags (structural facts, proved as named lemmas).

### Nondeterminism resolution in runs [J6]

`agentRun` resolves successors with the PINNED HEAD rule (the A4 `pick`
pattern): for `op1`/`op2` the head is the `status = ok` successor. The
timeout branch is therefore witnessed EXISTENTIALLY (∈ transition —
membership witnesses, mirror of `demo_deploy_failure_successor`), never
through the head pick; retry-vs-recovery run witnesses START from a
well-formed `status = unknown` state literal, so no per-step timeout
oracle is needed. A per-step timeout oracle is deliberately NOT modeled
(recorded boundary); this keeps every run witness `rfl`-computable and
JSON-exportable.

## 2. The test matrix and where each row lives

| case | expected | mechanism | named witness (planned) |
|---|---|---|---|
| allowed op within budget | execute | gate decided + licensed + admissible + no approval → `authorized` | `ag_execute_within_budget` |
| budget breach | reject | `¬ admissible` (`c > remaining`) after licensing → `rejected` | `ag_budget_breach_rejected` |
| missing permission | reject | `¬ admissible` (grant false) after licensing → `rejected` | `ag_missing_permission_rejected` |
| low confidence | defer | gate abstention (`none` verdict) → `deferred` | `ag_low_confidence_defers` |
| unknown/malformed output | reject (totality) | decided gate + `interpret = none` → `rejected` (G2a) | `ag_malformed_rejected` |
| tool timeout | outcome-unknown, NO silent retry | timeout successor is real (∈ transition); from `status = unknown` no priced call is admissible (G4) | `ag_timeout_unknown` + `no_silent_retry` |
| human approval required | escalate | licensed ∧ admissible ∧ `needApproval ∧ a = op2` → `escalated` (G2b, AFTER the admissibility check [J4]) | `ag_approval_escalates` |
| no recovery possible | safe halt | `halt` admissible exactly in the no-recovery condition; run stops, invariant held; the supervisor never SYNTHESIZES halt — the stream must nominate it; other proposals are rejected without violating the invariant, bounded by `t` [J10] | `ag_safe_halt` + `halt_absorbing` |

The provable invariants / guarantees the issue names as lemmas:

* `budget_preserved` — for any run starting from a WELL-FORMED state
  (`invariant s0`, the required hypothesis [J12]): final
  `spent + remaining = initial`. Stated at run level with `invariant s0`;
  single-step facts additionally hold by construction.
* `tool_authorization_preserved` — stated PRECISELY as the judge's split
  [J5]: (a) single-step kernel soundness — `agentKernel … = authorized x`
  implies `hasPermission` at the executing state and `status ≠ unknown`
  for priced calls (both live in `admissible`, so the sealed
  `AgentAuthorizedAction` certifies them at the type level); plus
  (b) permission-set invariance across `agentRun` (every transition
  preserves the flags). No run trace is introduced [J5].
* `bounded_execution` — the four run counters are each `≤ t` and their
  SUM is `≤ t`, with equality `= t` ONLY under an explicit
  no-terminal-stop precondition (a run that halts/escalates at step
  `k < t` sums to `k < t` — the judge's counterexample [J1];
  `halt_absorbing` and `sum = t` are incompatible as originally
  drafted).
* `no_silent_retry` — precise form [J9]: for every PRICED action `a`,
  `s.status = unknown → ¬ (agentKernel s o v authorizes a)` (confirm and
  halt REMAIN certifiable from `status = unknown` — the wording "no tool
  call" was over-broad [J9]); plus the concrete differing-runs witness
  (mirror of `demo_recovery_differs_from_retry`).
* kernel totality — every (state, observation, verdict) lands in exactly
  one of the four outcomes (disjointness + exhaustiveness, the A2
  trychotomy pattern); `escalated` is disjoint from each other outcome.

## 3. Design decisions (G1–G7, as amended by the judge round)

### G1 — new module, four-way outcome, A5 untouched [J7]

`TypedDecision/Supervise/Agent.lean` defines its own `AgentOutcome`
(`authorized / deferred / rejected / escalated`), a SEALED
`AgentAuthorizedAction` (private `mk`, evidence chain — mirror of the A5
seal), and its own non-bypassable executor (`agentExecStep` consumes
ONLY the sealed object; no raw-proposal signature) and run (`agentRun`,
mirroring `safeRunCons`/`safeRun` with a fourth counter and
terminal-stop semantics, G7). The A5 `SupervisedOutcome` stays three-way
and frozen-pinned; adding a constructor would force new arms into every
match in a shipped module and repin its semantics for zero gain — the
parallel-module convention (the same rule that put A5 in its own file)
applies. Recorded tradeoff: kernel-shape duplication versus frozen churn
in a closed slice.

Scope honesty [J7]: `Agent.lean` demonstrates A2–A4 plus a FOUR-WAY
SPECIALIZATION of the A5 pattern; it does NOT call `Enforce.enforce`
(the divergences in G2 make the shared kernel unusable for the matrix),
so the working demo does not exercise the frozen `Enforce.lean` code
path. `Agent.lean` must therefore re-establish the A5 guarantees for its
own kernel: sealed token, non-bypassable executor, kernel soundness
(§6). #49 wording resolved [J7]: the C-comparison consumes THIS scenario
as the shared task; its arm B (contracts WITHOUT supervisor) uses the
gate+adapter path, arm C the supervisory layer — the agent module is the
scenario formalization for the supervisory arm (it is "independent" only
of the deploy demo, not of #49).

### G2 — three deliberate divergences from the A5 kernel

The agent kernel is NOT a copy of `enforce`; it differs in:

* **(a) Malformed/inapplicable → `rejected`, not `deferred`.** A5 routes
  a decided-gate uninterpretable proposal to `deferred` (uncertainty).
  For a closed-vocabulary agent an observation that names no applicable
  action is KNOWN-bad model behavior, not uncertainty about the world —
  the issue table says `reject (totality)`. Acknowledged conflation
  [J1-Q1]: `interpret = none` covers both malformed syntax (junk) and
  state-inapplicable actions (`confirm` from `ok`, `halt` never
  inapplicable); both are rejected — the class is "known-no-action",
  recorded as such. The A5 pipeline is unchanged.
* **(b) Admissibility refusal → `rejected` (not `deferred`).** In A5,
  `gatedInterpret` folds `admissible` into the lookup and a refusal
  defers. The agent kernel consults `interpret` and `admissible`
  SEPARATELY: a licensed action that the policy refuses is a known
  policy violation (matrix rows 2–3: reject), not uncertainty.
* **(c) Approval → `escalated`, checked AFTER admissibility [J4].**
  Kernel decision tree (exact order, [J4, J11]):

  1. `verdict = none` → `deferred` (gate abstention: below τ, wrong
     loop, no record);
  2. `interpret s o = none` → `rejected` (malformed/inapplicable);
  3. `¬ admissible s a` → `rejected` (policy refusal; with the complete
     Bool-backed admissibility this is provably `¬ SafeAction` — the A5
     demo's completion property DOES transfer here, because admissibility
     is the full policy+structural predicate, G3-amended);
  4. `needApproval ∧ a = op2` → `escalated` (carrying the action WITH
     its admissibility/safety evidence — an escalated action is
     policy-valid and `SafeAction`-certified [J4]);
  5. otherwise → `authorized` (sealed `AgentAuthorizedAction`).

  `escalated` is disjoint from `deferred` (a defer means the gate was
  unsure; an escalate means the system knows a human must decide) and
  from `rejected`. `needApproval` is a per-RUN config flag (state field),
  so the same priced op is testable for normal execution AND escalation
  [J4].

### G3 — division of labor (amended) [J2, J3, J5]

* `interpret` = MECHANICAL licensing: the observation names a known
  action applicable at this state. Never consults budget or permissions
  [J2]. On `status = halted` it licenses nothing.
* `admissible` = the FULL policy + structural predicate, Bool-backed
  with an iff-bridge to its `Prop` form (single source, the
  `demoAdmissibleB`/`demoSafe_iff` pattern): permission flag, budget
  (`cost ≤ remaining`), no-priced-retry (`priced a → status ≠ unknown`),
  the `haltAdmissible` escape condition, and preservation of the
  invariant over ALL successors. Because admissibility is the complete
  policy+structural predicate, `SafeAction` (= admissible ∧
  invariant-preservation) certifies permissions, non-retry, AND budget
  headroom at the type level [J5]; a separate `SafetyChecker` structure
  is NOT needed (the A5 checker existed because demo `SafeAction` was
  Prop-valued over an undecidable predicate; here admissibility is
  decidable by construction) — recorded divergence from the A5 shape.
* On MALFORMED states (state literals violating the invariant):
  successors of any action are malformed, so the invariant-preservation
  conjunct makes `admissible` FALSE — the state is blocked at step 3 of
  the tree (`rejected`), `SafeAction` blocks it, and checker-style
  soundness (`admissible → SafeAction`) holds trivially [J3]. The fork
  the judge flagged (conditional vs unconditional admissibility) is
  resolved by the UNCONDITIONAL invariant-preservation conjunct.

### G4 — timeout and no-silent-retry

Executing a priced operation has TWO modeled successors (§1): `ok` and
`unknown` (the timeout), both budget-debited. While `status = unknown`,
no priced call is admissible (policy: no silent retry); the only priced
resolution is `confirm` (deterministic, `cC > 0`, resets `status = ok`).
`no_silent_retry` in the precise form of §2; the concrete
differing-runs witness (retry schedule vs confirm schedule FROM the
unknown state) mirrors `demo_recovery_differs_from_retry`.

### G5 — the invariant is budget conservation (with hypothesis)

`invariant s := s.spent + s.remaining = s.initial`. Non-trivial:
malformed literals violate it and are unreachable through authorized
execution; every priced/debit transition preserves it because
admissibility requires `cost ≤ remaining` (exact Nat subtraction) and
debits/credits symmetrically; `halt` (cost 0) trivially preserves it.
`budget_preserved` is stated WITH `invariant s0` [J12]. Per the judge's
answer to open question 3 [J9-Q3]: "no execution while
`status = unknown`" is NOT folded into the invariant (unknown is a
reachable valid state) — it lives in `admissible` (a transition/action
precondition), keeping the invariant clean as conservation.

### G6 — permissions are run-constant

The grant flags live in the state but no transition alters them
(structural lemma: every successor has identical flags [J5b]).
Revocation flows are out of scope (NEW issue if wanted later).

### G7 — terminal outcomes stop the run

`agentRun` stops — leaves the record unchanged — once `status = halted`
or an `escalated` outcome occurred (a human is now in the loop;
autonomous continuation would be fiction). Provable: `halt_absorbing`
(from a halted state the record is constant for every further fuel) and
`run_stops_on_escalate`. Consequence [J1]: the four counters sum to
`≤ t`, with `= t` only under a no-terminal-stop precondition (§2).
Single-step behavior on a halted state: `interpret` returns `none` →
the kernel rejects (the run-level stop happens BEFORE dispatch, so runs
never observe this) [J8].

## 4. What is NOT in scope

* probabilities over successors (D3 boundary, unchanged); per-step
  timeout oracles (§1: pinned head resolution + existential timeout
  witnesses);
* the gate machinery itself — the agent kernel consumes the same
  `Decision` verdict shape; calibrations are demo call-site objects as
  in A5 (row 4 of the matrix runs through a REAL thresholded gate on a
  pinned calibration, not a hardcoded `none` [J11]);
* approval GRANT semantics (what happens after a human approves) — the
  escalated state is terminal for the autonomous run; recorded boundary;
* multi-agent or concurrent budgets.

## 5. Conformance plan (after the implementation issue opens) [J11]

* Frozen keys `ag_*` through the canonical procedure only (Lean export
  computes every value through the real definitions; no-drift assert on
  all existing keys; sha repinned once).
* Python mirror written INDEPENDENTLY from THIS note's spec table (§1,
  §3-G2c decision tree), with setup asserts that each matrix row's
  threshold/permission/budget setup actually discriminates (the
  τ-isolating pattern from A5) and the golden deriving expectations
  independently from the state data.
* `test_lean_export_matches_frozen` gains the `ag_*` bridge; suite grows
  accordingly; README v2.18 with a demonstrator section and Files entry.
* AGY judge round on the closing diff (diff + acceptance criteria)
  before the issue closes.

## 6. Acceptance criteria (for the implementation issue) [J9, J11]

Machine-checked (Lean):

1. `Agent.lean` compiles (0 errors / 0 warnings), axiom-clean on every
   public theorem (⊆ [propext, Quot.sound, Classical.choice], zero
   sorryAx), probe-first; ALL operational definitions (`interpret`,
   `admissibleB`, `transition`, `agentKernel`, `agentRun`) computable —
   no `noncomputable` leakage (export and `rfl` witnesses depend on it).
2. All eight matrix rows have named, computed witnesses (rfl or
   lemma-backed), PLUS: `budget_preserved` (with `invariant s0`),
   `tool_authorization_preserved` (kernel-soundness split + flag
   invariance), `bounded_execution` (≤ t, equality under
   no-terminal-stop), `no_silent_retry` (priced-precise form),
   totality/disjointness, `halt_absorbing`, `run_stops_on_escalate`,
   sealed-token non-bypassability, and kernel soundness
   (authorized → SafeAction ∧ policy).

Empirical / process obligations (explicitly labeled as such [J11]):

3. Frozen `ag_*` keys + bridge + independent mirror + goldens; suite
   green with FULL Lean export (never `--fast` at verification).
4. README v2.18 (section, Files, version history); comment on #50 with
   the finding table and Verification; judge round before close.

## 7. Formal spec summary (mirror contract) [J11]

Kernel: `agentKernel : AgentState → AgentObs → Decision → AgentOutcome`,
decision tree of §3-G2c, in that exact order. Run:
`agentRun(config)(s0, schedule, gate, 0) = record(s0, 0,0,0,0)`;
`agentRun(…, t+1) = if halted-or-escalated then record else
step(record, schedule t, gate (schedule t))` where `step` dispatches the
kernel outcome: authorized → `agentExecStep` (head-pick successor,
executed+1); deferred/rejected → counter+1, state held; escalated →
escalated-counter+1 and the record is terminal thereafter. All counters
`Nat`, strict-int in the mirror (bool rejected), bounds checked in both
directions.

## 8. Judge round 1 (2026-11-29, Antigravity/Gemini) — verdict FIX-FIRST

Findings [J1]–[J12] ALL applied: [J1] `bounded_execution` sum = t →
≤ t with no-terminal-stop precondition; [J2] confirm priced
deterministic cC > 0 + halt guard moved out of `interpret` (G3
amended); [J3] malformed-state fork resolved (unconditional
invariant-preservation conjunct in `admissible`); [J4] approval checked
AFTER admissibility, `needApproval` as per-run config; [J5]
`tool_authorization_preserved` restated (permissions + non-retry moved
INTO `admissible`; sealed `AgentAuthorizedAction`; no run trace); [J6]
pinned head resolution + existential timeout witnesses specified; [J7]
scope honesty (A2–A4 + 4-way specialization; does not exercise
`Enforce.lean`; #49 wording resolved); [J8] concrete state model
(`failed` dropped, `halted` as status constructor, spent/initial in the
state, fuel semantics); [J9] AC #2 completed + `no_silent_retry`
priced-precise; [J10] halt escape condition generalized (covers
ok-but-poor), supervisor never synthesizes halt; [J11] formal spec
summary + computability requirement + AC labeled machine-checked vs
process; [J12] `DecisionSystem` instantiation explicit (proposals +
non-vacuity fields incl. confirm/halt), `budget_preserved` hypothesis.
Open questions: Q1 malformed→rejected KEEP (conflation acknowledged);
Q2 terminal-stop KEEP (with [J1] fix); Q3 status stays OUT of the
invariant; permission + non-retry folded INTO `admissible`.
