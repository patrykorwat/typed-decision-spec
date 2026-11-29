# A6 design note: end-to-end nondeterministic execution (#41)

Status: DESIGN v2 (judge-audited; FIX-FIRST round 1 — 4×P1 + 6×P2 + 4×P3,
ALL applied; changes from v1 are marked [v2]). Implements the five scope
items of issue #41 over the A2 domain (`Supervise/Domain.lean`), the A3
safety theorems (`Safety.lean`), the A4 executor (`Exec.lean`) and the
A5 enforcement kernel (`Enforce.lean`). Decisions are numbered
A6-D1 … A6-D9. Code lands only after this note is committed; sub-slices
carry their own acceptance criteria in separate ticks.

## 0. The gap being closed (verified on HEAD d1936c4)

A5 delivered the enforced pipeline (`enforce` / `enforceGated` /
`execStep` / `safeRun`), but by design it ran ALONGSIDE the legacy
executor: `runStep` and `boundedRun` in `Exec.lean` still consume raw
`D.interpret`, so the formal multi-step loop (`boundedRun_invariant`,
`runTrace`, the frozen `exec_*` vectors) exercises the UNSUPERVISED
path, while the runtime claims the supervised one. The A5 docstring
records this as "legacy runStep, boundedRun stay frozen-pinned with
their documented bypass". A6 removes the bypass.

Secondary gaps, also from the #41 body:

- the schedule delivers raw observations — an observation OUTSIDE the
  state's proposal vocabulary is representable (no constructive
  membership);
- `pick` shows one canonical trajectory; there is no relation over ALL
  modeled transitions and no all-traces invariant statement;
- the initial-invariant hypothesis is present in theorem statements
  but the demo discharges are ad-hoc inline `rfl`s, not one named
  obligation site;
- recovery is an existence statement (`Recoverable` + a demo
  discharge), not an executable policy with progress/termination.

## A6-D1 — ONE supervised execution path (scope item 1)

`runStep` and `boundedRun` are REDEFINED to consume the A5 pipeline:
verdict dispatch → `gatedInterpret` → checker (`enforce`), never raw
`D.interpret`.

- New signatures (checkpoint; final shapes in code):
  - `runStep (D) (chk : SafetyChecker D) (gate : D.Observation → Decision)
    (s : D.State) (so : ScheduledObs D s) : SafeRunResult D` — one
    enforced step folded onto the empty run record at `s` (=
    `safeRunCons` on `SafeRunResult.mk s 0 0 0`). [v2: the single-step
    entry is proposal-bound TOO — it takes a `ScheduledObs D s`, not a
    raw observation (judge P2-4), so single-step and multi-step
    execution enforce the same binding and agree at `t = 1`.]
  - `boundedRun (D) (chk) (gate) (s) (schedule) (t) : SafeRunResult D`
    — the enforced bounded run (schedule shape: A6-D3).
- The OLD raw definitions are RETIRED, not renamed-and-kept: no
  `rawStep` shim. The before/after contrast the A5 witnesses carry
  survives WITHOUT the raw executor: `pick` (the resolution rule) stays,
  and `demo_unsafe_executes_unenforced` is restated at the `pick` level
  (`pick demoSystem ready deploy = deploying` — already present as
  `demo_unsafe_pick_lands_deploying`; the failure-successor ground
  `demo_deploy_failure_successor` is unchanged). The "documented
  bypass" paragraphs in Enforce.lean/Exec.lean docstrings flip to past
  tense with a pointer to this note.
- [v2] `safeRun` is RETIRED AS A NAME: `boundedRun` IS the single
  definition (the A5 `safeRun` definition becomes `boundedRun`'s
  body; no alias pair survives). The A5 `Enforce.lean` witnesses that
  call `safeRun` (`demo_safeRun_deploy_holds`,
  `demo_safeRun_hold_executes`, `demo_safeRun_mixed`,
  `demo_safeRun_all_defer`, `safeRun_conservation`) are renamed to
  their `boundedRun` spellings with IDENTICAL bodies — a rename, not a
  re-derivation; recorded in the slice commit (judge P1-4).
- [v2] `runTrace` MIGRATES in the executor slice (judge P1-4): it is
  rebuilt from the NEW `boundedRun` (supervised states), so the trace
  the exporter and the frozen vectors read is the supervised run's.
  `runTrace_length` is unchanged in statement.
- [v2] `boundedRun_invariant` (ScheduleSafe-hypothesized, raw path) is
  RETIRED with the raw path, TOGETHER with `ScheduleSafe` and
  `ScheduleSafe_mono` (the surviving run-level invariance is the
  enforcement theorem — NO schedule-safety hypothesis; enforcement
  blocks or defers every unsafe step). The A5 demo witness
  `demo_boundedRun_invariant` is re-derived as the enforcement-theorem
  instantiation (its name survives; its proof goes through
  `safeRun_invariant`'s successor). [v2, judge P2-1: with the raw
  invariance gone there is exactly ONE run-invariance theorem left —
  the naming discrepancy the judge flagged (retired generic vs
  surviving demo witness) resolves to "the demo witness keeps the
  `demo_boundedRun_invariant` name and is re-proven through the
  enforcement theorem".]
- `runSteps_le` is subsumed by `safeRun_conservation` (executed +
  deferred + rejected = budget — a STRONGER statement: the count is
  not merely bounded, it is exactly accounted); the conservation
  theorem survives the rename of its definition.

Alternative considered and rejected: keep the raw executor as a
`rawStep` sibling "for contrast". Rejected because two live executors
re-create the very divergence the item closes; the pick-level witnesses
preserve the pedagogy at zero divergence risk.

## A6-D2 — module layout (mechanical, driven by D1)

`enforce`-family generics move UP the dependency chain so `Exec.lean`
can consume them: `SafetyChecker`, `AuthorizedAction`,
`SupervisedOutcome` (+ `toOption`), `enforce`, `enforceGated`,
`SafeRunResult`, `safeRunCons`, `execStep` and the generic behavioral
theorems land in `Exec.lean` (which already imports `Safety` and thus
`gatedInterpret`). `Enforce.lean` then imports `Exec` (direction
stated plainly: `Enforce` imports `Exec`; no cycle) and keeps the demo
instantiation (`demoSafetyChecker`) and the demo witnesses. [v2, judge
P3-2: both modules share the `namespace TypedDecision`, so a constant
moved between the two FILES keeps its fully qualified name
(`TypedDecision.enforce` etc.) — downstream references need no rename;
the exporter imports the same constant names from the new home. No
export key changes from the move.]

## A6-D3 — constructive proposal binding (scope item 2)

The schedule's observation must be CONSTRUCTIVELY a member of the
current state's proposal vocabulary. Shape:

```
structure ScheduledObs (D : DecisionSystem) (s : D.State) where
  obs : D.Observation
  mem : obs ∈ D.proposals s
```

- [v2, judge P1-2] The schedule type is step-indexed AND
  state-dependent:
  `schedule : (step : Nat) → (s : D.State) → ScheduledObs D s`.
  v1's purely stationary `(s) → ScheduledObs D s` made every
  deferral/rejection loop repeat the same observation forever — time
  varying scenarios (a rejected probe, then a safe action) were
  unrepresentable. The step index restores them while keeping the
  constructive membership: the run consumes
  `schedule t current |>.obs` at step `t`.
- Membership is per-STEP state: the proof travels with the value
  (available to later slices; not consumed by `enforce`, which never
  needed it — recorded honestly).
- Demo schedules are step/state functions with per-state membership
  proofs: the demo vocabulary is the same four observations at every
  state (`demoProposals`), so e.g. the constant hold schedule is
  `fun _ s => ⟨SysObs.oHold, by simp [demoProposals]⟩`; the A5
  step-indexed mixed schedule (`deploy@0, hold@1, junk@2`) is
  representable unchanged — each entry's membership is a
  `simp [demoProposals]`.
- [v2, judge P2-3] Non-vacuity, machine-checked (a manual `#check`
  compile-fail is NOT CI-verifiable, and `demoSystem`'s vocabulary is
  total so it cannot exhibit the negative on itself): the executor
  slice adds `restrictedDemo` — a `DecisionSystem` identical to the
  demo except `proposals` omit `oJunk` — with the named lemma
  `restricted_junk_not_proposal : ∀ s, SysObs.oJunk ∉
  restrictedDemo.proposals s`. That lemma is exactly the proof
  obligation a `ScheduledObs restrictedDemo s` carrying `oJunk` would
  need: the negative demonstration is a machine-checked unprovability
  (the `sel_min` pattern — unrepresentable, not runtime-rejected),
  regression-tested in CI like any theorem.
- `enforce` itself is UNCHANGED (it consumes an observation + verdict;
  binding is a property of the stream feeding it). No changes to
  Lean/frozen gate semantics.

Alternative considered: keep `Nat → Observation` and add a per-step
membership hypothesis on schedules. Rejected: the issue demands
constructive binding ("unrepresentable", not "rejected"); a hypothesis
re-creates the obligation-on-the-caller shape A6-D1 removes elsewhere.

## A6-D4 — relational semantics over ALL modeled transitions (scope item 3)

Two new inductives (names checkpoint; final in code). [v2, judge P1-1:
the relation is GATE-PARAMETERIZED and stated through
`gatedInterpret` — v1's gate-free `SupStep` admitted transitions the
gate defers or rejects, which breaks the executor↔relation
correspondence on any trace containing a deferral of a check-passing
action. Judge P2-2: both arms also require proposal membership, so the
relation admits only observations the bound stream can deliver.]

```
inductive SupStep (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) (s : D.State) :
    D.Observation → D.State → Prop
  | exec (o : D.Observation) (a : D.Action)
      (hP : o ∈ D.proposals s)
      (hI : gatedInterpret D s (o, gate o) = some a)
      (hC : chk.check s a = true)
      (s' : D.State) (hM : s' ∈ D.transition s a) :
      SupStep o s'
  | hold (o : D.Observation)
      (hP : o ∈ D.proposals s)
      (hN : ¬ ∃ a, gatedInterpret D s (o, gate o) = some a
                   ∧ chk.check s a = true) :
      SupStep o s

inductive SupTrace (D : DecisionSystem) (chk : SafetyChecker D)
    (gate : D.Observation → Decision) : D.State → Nat → D.State → Prop
  | done (s : D.State) : SupTrace s 0 s
  | step (s : D.State) (o : D.Observation) (s' s'' : D.State)
      (h : SupStep D chk gate s o s') (t : Nat)
      (ht : SupTrace D chk gate s' t s'') : SupTrace s (t + 1) s''
```

- The `exec` arm carries the SAME evidence the supervised path requires
  (gate-decided licensed interpretation + passing check — the
  `AuthorizedAction` chain, minus the seal): an unsafe-but-modeled
  transition (deploy from `ready` landing `failed`) is NOT a
  `SupStep`. The `hold` arm is exactly "the supervised path authorized
  nothing" (deferral OR rejection — both hold the state); it is NOT
  unconditional, so the relation cannot launder a skipped checker.
- [v2, judge P2-2 — the empty-transition edge] `SupStep.exec` can
  never face an empty successor list: `chk.check s a = true` gives
  `SafeAction D s a` via soundness, `SafeAction.1` is admissibility,
  and the D4 structure obligation `admitted_transition_nonempty` makes
  `D.transition s a ≠ []` — so `hM` is satisfiable precisely where the
  runtime executes, and the correspondence proof needs no extra
  hypothesis.
- THE ALL-TRACES THEOREM: `∀ t s0 sEnd (hinv : D.invariant s0),
  SupTrace D chk gate s0 t sEnd → D.invariant sEnd` — the quantifier
  is over TRACES (every derivation), from an invariant initial state,
  for every length; the initial invariant is the NAMED hypothesis
  `hinv` (A6-D5). [v2, judge P2-1: v1's statement left the hypothesis
  anonymous — fixed.] Proof: induction on the trace; `exec` closes by
  `chk.sound` + `all_successors_safe`; `hold` closes by the inductive
  hypothesis (state unchanged).
- CORRESPONDENCE (the "same path" claim, made precise): [v2, judge
  P2-2: GENERIC, not demo-only] for arbitrary `D chk gate s0 schedule
  t`, the unified executor's run IS a `SupTrace` derivation: a generic
  theorem whose statement walks the `boundedRun` trajectory (state at
  each budget) and produces the trace derivation — the
  executor↔relation bridge; without it the relation would be a
  parallel universe (the divergence trap again). The demo instantiation
  of the generic theorem is the named demo witness.
- `pick` REMAINS the canonical deterministic resolution (the head
  rule); the relation is the semantic layer ABOVE it, not a
  replacement.
- [v2, judge P3-3 — nondeterminism non-vacuity] On the demo, every
  CHECK-PASSING action has a singleton successor list (`hold`,
  `rollback`), so no demo `SupStep.exec` derivation branches over two
  successors; the multi-successor action (`deploy`) is refused by the
  checker. The relation slice records this honestly and adds (if the
  generic correspondence leaves it unexercised) a tiny auxiliary
  `DecisionSystem` with a safe MULTI-successor action as the
  branching witness — decision deferred to the relation slice, recorded
  here so it is not silently dropped.
- [v2, judge P3-4] Slice-2's `SupStep.exec` non-vacuity witness is the
  DIRECT one-step `oRollback` trace from `failed` (rollback is
  licensed, check-passing, successor `ready`) — no dependency on the
  recovery slice.
- [v2, judge P2-6] Export: `SupTrace` is a `Prop` and erases at
  runtime; trace lengths already come from `runTrace`/the budget. The
  relation slice exports NO new computed witnesses and needs NO frozen
  regeneration round (its deliverables are theorems only).

## A6-D5 — initial invariant as a NAMED obligation (scope item 4)

Every theorem whose hypothesis is "the run starts invariant" states it
as a named hypothesis (`hinv : D.invariant s0`) AND the demo discharges
it through a NAMED lemma (`demo_ready_invariant :
demoSystem.invariant SysState.ready := rfl`), which then feeds ALL demo
run witnesses. Today the discharges are inline `rfl`s scattered across
witnesses (e.g. `demo_boundedRun_invariant` passes `rfl` positionally);
after A6 the single named lemma is the only demo discharge site. This
is a small hygiene change with a real payoff: a future demo whose
start state is NOT invariant fails at one named site, not silently at
many. [v2, judge P2-1: slice-1 acceptance adds the mechanical check —
no demo witness passes an initial-invariant argument positionally;
every such site cites `demo_ready_invariant`.]

## A6-D6 — constructive recovery policy (scope item 5)

[v2, judge P1-3 — v1's signature was unimplementable as a computable,
axiom-clean generic function: no checker, no decidable invariant test,
no membership witness for the returned observation, and no gate
authorization in the termination claim. The policy is a STRUCTURE with
its obligations, mirroring `SafetyChecker`:]

```
structure RecoveryPolicy (D : DecisionSystem) (chk : SafetyChecker D)
    (invB : D.State → Bool) where
  inv_iff : ∀ s, invB s = true ↔ D.invariant s
  pick : (s : D.State) → Option (ScheduledObs D s)
```

- The `inv_iff` field is the `demoInvariantB` iff-bridge pattern: the
  Bool mirror makes "is this state invariant?" DECIDABLE for the
  policy without `Classical.dec` (axiom sweep stays clean, `rfl`
  witnesses stay computable).
- The policy returns a `ScheduledObs D s` — a proposal WITH its
  membership proof, executable by the unified run: execution still
  goes through the supervised path (`enforce`), so the policy CANNOT
  bypass the gate or the checker — it only nominates an observation
  (mirror of the D2 discipline: the supervisor nominates, the pipeline
  disposes). An action-returning policy would be a second, ungated
  decision channel — rejected.
- PROGRESS (generic, where decidability suffices): whenever the policy
  returns `some so` at a NON-invariant state `s` (invB false, via
  `inv_iff`), the nominated observation is licensed and check-passing
  for the demo instantiation — the demo discharge is the named lemma
  chain: `recoveryPolicy` picks `oRollback` at `failed`;
  `interpret failed oRollback = some rollback`; `demoSafeB failed
  rollback = true` (all `rfl`/decide on the concrete vocabulary).
  [v2: the generic part the core can prove without engine-dependent
  facts is stated; anything needing the concrete demo vocabulary is an
  explicitly NAMED demo lemma — never prose.]
- TERMINATION (with the gate authorization made explicit — judge
  P1-3): stated over the unified executor WITH the hypothesis that the
  gate authorizes the nominated proposal (a deferring gate holds the
  state and terminates nothing): the one-step `boundedRun` on the
  policy schedule, under `gate s (policy-obs) = some _`, ends
  invariant with `executed = 1`. Demo discharge: the pinned A5 demo
  calibration decides at its own loop (the `demoCalib`/`demoReadout`
  composition), so the hypothesis discharges on the real gate.
- SOUNDNESS MIRROR (the `safeCheck` pattern, generic — judge P1-3):
  a named theorem that the policy NEVER nominates a proposal whose
  interpretation fails the checker — for the demo instantiation:
  `∀ s so, demoPolicy.pick s = some so → ∃ a, demoSystem.interpret s
  so.obs = some a ∧ chk.check s a = true` (demo-complete: every demo
  state's output is checkable by `rfl`/decide). [v2: additionally the
  executable-twin statement the issue asks for — a policy run that
  executes the nominated observation witnesses the `Recoverable`
  existence: from a non-invariant state reachable through an admitted
  action, the policy's nomination IS the `∃ o` of `Recoverable` —
  stated as the bridge lemma `demo_policy_witnesses_recoverable`,
  discharging A4's property from the executable side; no parallel
  recovery facts (single-source discipline).]
- `Recoverable` (the A4 existence property) STAYS as the property; the
  policy is its executable twin.

## A6-D7 — conformance / frozen impact (declared up front)

[v2, judge P1-5 — the v1 text was internally inconsistent (shapes
dropped the final state in two of three examples) and unspecified on
the gate and the no-drift mechanics. Declared precisely:]

- The `exec_*` frozen keys are re-derived through the NEW unified path
  in the executor slice; their VALUES and PAYLOAD SCHEMA legitimately
  change (the shape moves from `D.State × Nat` to the three-counter
  `SafeRunResult`): every run-shaped key emits ALL FOUR fields
  consistently — `state`, `executed`, `deferred`, `rejected` (no
  key drops the final state). Examples: retry-run `[failed,0,3,0]`;
  recovery `[ready,1,0,0]`; hold-bound `[ready,5,0,0]`.
- THE GATE is named now: every re-derived `exec_*` run computes its
  verdicts through the pinned A5 demo calibration
  (`demoCalib`/`demoReadout` — `gateLoop` at loop 0, decided verdicts)
  exported as the SAME constant the Lean export uses; the Python
  golden mirror recomputes each verdict with its OWN `_gate`
  implementation (the τ-isolating A5 pattern) — never a transcription
  of the frozen value.
- CANONICAL-PROCEDURE MIGRATION, explicit: the keys whose semantics
  changed (`exec_*` run-shaped keys) are listed in the generator as an
  EXPLICIT migration set — the no-drift assert runs on
  `all keys \ migration-set` and must pass; the migration-set keys are
  re-derived fresh (same key names, new schema documented in the
  frozen commit message); no silent allow-lists beyond the named set.
  ONE frozen regeneration round per slice landing Lean changes; the
  relation slice needs none (A6-D4).
- New export keys (checkpoint): the all-traces theorem is NOT exported
  (a Prop); the executor slice exports the migrated run keys; the
  recovery slice exports the computed recovery witnesses (the policy's
  nomination per demo state, the recovery run's three counters +
  state). Exact key list is fixed at implementation time and
  documented in the frozen commit.
- The frozen commit message records: migration set, old→new schema
  delta, new sha.

## A6-D8 — slice breakdown (each its own tick + status comment)

1. **Executor slice** (A6-D1 + A6-D2 + A6-D3 + A6-D5): unified
   supervised `runStep`/`boundedRun` (proposal-bound, `safeRun` and
   the raw path retired, `runTrace` migrated), the
   `restrictedDemo`/`restricted_junk_not_proposal` non-vacuity lemma,
   named-invariant hygiene, frozen re-derivation of `exec_*` per
   A6-D7 + mirror + goldens.
   Acceptance: lake build 0/0; full suite (no --fast) exit 0; axiom
   sweep clean on all touched modules; no-drift on
   `keys \ {exec_*}`; the Enforce before/after witnesses restated at
   pick level still compile and still witness the contrast; the A5
   `safeRun` witnesses renamed with identical bodies; no demo witness
   passes an initial-invariant argument positionally (all cite
   `demo_ready_invariant`).
2. **Relation slice** (A6-D4): gate-parameterized `SupStep`/`SupTrace`
   with membership premises, all-traces invariance, GENERIC executor
   correspondence, exec/hold non-vacuity witnesses (the direct 1-step
   oRollback trace for `exec`; any demo trace for `hold`), the
   multi-successor branching witness decision recorded. Acceptance:
   as above; NO frozen regeneration (theorems only).
3. **Recovery slice** (A6-D6): `RecoveryPolicy` structure + demo
   instance + progress/termination/soundness + the
   `demo_policy_witnesses_recoverable` bridge; export of the computed
   recovery witnesses.
   Acceptance: lake build 0/0; full suite exit 0; axiom sweep clean;
   frozen round ONLY for the new recovery keys (canonical procedure);
   progress/termination/soundness all present as NAMED theorems (no
   prose-only claims); the termination gate-authorization hypothesis
   discharged by the real pinned gate.
4. **Closure**: README section + version history; diff + acceptance
   criteria to the AGY judge BEFORE closing the issue; status comment
   with the finding→fix→SHA+CI table; close only on green CI.

## A6-D9 — grep audit (the zero-silent-bypass criterion, sharpened)

[v2, judge P1-1/P2-5: v1's grep rule missed the relation's premises and
the recovery policy.] The mechanical check after all slices: the ONLY
`D.interpret` consumers outside `Safety.lean`/`Enforce.lean` demo code
are (a) the `enforce` kernel (through `gatedInterpret`), (b) the
`SupStep` premises (stated THROUGH `gatedInterpret`), and (c) the
recovery policy (through the nominated `ScheduledObs` consumed by the
supervised run) — each enumerated in the closure comment with a grep
line as evidence; any other hit is a finding.

## Acceptance criteria (issue-level, unchanged + sharpened)

- The executable-run witnesses are all `rfl`-computed through the REAL
  definitions (the `reinjection_differs` precedent).
- Zero silent bypasses: see A6-D9 (enumerated call sites, grep
  evidence in the closure comment).
- No changes to the gate family, `Response.probs`-as-kernel boundary,
  or frozen gate keys; adapter untouched except read-only use.
- Repo conventions: issue-before-code (this note under #41), EN text,
  judge audit of this note before slice 1 (DONE — round 1 FIX-FIRST,
  all findings applied in v2), and of the final diff before close.

## A6-D10 — closure-round addendum (judge round 2, 2026-11-29)

The closure audit of the full diff returned FIX-FIRST (2×P1 + 4×P2 +
2×P3). Dispositions, each verified against the code first:

- **P1-1 (boundedRun_invariant "unconditional" claim)** — Case A of
  the judge's own analysis: the theorem HAS the named
  `(hinv : D.invariant s)` hypothesis (Exec.lean); what was retired is
  the `ScheduleSafe` hypothesis only. The drift was in the closure
  REPORT's phrasing, not in any theorem statement or README claim
  (README/design note say "no schedule-safety hypothesis" throughout).
  No code change; the report prose corrected.
- **P1-2 (generic recovery)** — closed generically in this round:
  `recoveryPolicy_terminates_bounded` (schedule-agnostic; gate
  authorization explicit; EVERY budget t ≥ 1 ends invariant; no
  invariant hypothesis on the start state), the `policySchedule`
  combinator with named agreement theorems (P2-4a),
  `recoveryPolicy_checker_rejection_holds` (P2-6), and the honest
  scope note on `demo_policy_progress`. Deliberately NOT lifted: a
  generic soundness FIELD on `RecoveryPolicy` would duplicate
  `chk.check` (the policy's obligation is `inv_iff` only; nomination
  soundness is per-instance, stated as `demo_policy_sound`) — the
  generic constructive content is `recoveryPolicy_witnesses`.
- **The one-executed-step ceiling (P1-2.3, documented)** — because the
  checker certifies PER STEP and `execStep_invariant` requires the
  immediate post-state to be invariant, a supervised run cannot
  execute a MULTI-step recovery path through a non-invariant
  intermediate state (each executed step must land invariant NOW).
  Recovery-from-failure is single-step by construction; a multi-step
  recovery would need either a relaxed checker notion or a
  state-dependent invariant — future scope, not this issue.
- **P2-3** — conservation asserts (`executed + deferred + rejected ==
  budget`) added on every policy run, mirror-side and frozen-side.
- **P2-4b** — the budget-2 policy run is a frozen key
  (`exec_policy_run_budget2`) mirrored independently.
- **P2-5** — the demo `proposals` field IS the total `demoProposals`
  (Domain.lean); `restrictedProposals`/`restrictedDemo` are the
  negative demonstration on a SEPARATE system by design (the demo's
  own vocabulary cannot exhibit the negative on itself). The slice-1
  repin delta audited: pre-A6 `exec_*` keys changed only in SCHEMA
  ([state, count] → [state, executed, deferred, rejected]); behavioral
  values identical.
- **P2-6** — `demoRejectRollbackChk` + `demo_policy_rejected_by_checker`
  + the frozen `exec_policy_run_reject_chk` discriminator: the gate
  still decides, the run REJECTS (`[failed, 0, 0, 1]`).
- **P3 (deferred, noted on the issue)**: the constant-`none` gate does
  not distinguish observation-dependent abstention (a selective gate
  would be a tighter discriminator); `SupTrace` is an unindexed
  derivation — `boundedRun_is_SupTrace` shows the enforced run IS a
  trace derivation, the length correspondence is not pinned (invariant
  claims are length-agnostic); `restrictedProposals`/
  `demo_ready_invariant` live in `Exec.lean` because they discharge the
  GENERIC binding/non-vacuity obligations of A6-D3/D5, not demo facts.
