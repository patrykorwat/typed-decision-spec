# A6 design note: end-to-end nondeterministic execution (#41)

Status: DESIGN (v1, pre-code). Implements the five scope items of issue
#41 over the A2 domain (`Supervise/Domain.lean`), the A3 safety theorems
(`Safety.lean`), the A4 executor (`Exec.lean`) and the A5 enforcement
kernel (`Enforce.lean`). Decisions are numbered A6-D1 … A6-D8. The note
is judge-audited (AGY) before any code lands; sub-slices below carry
their own acceptance criteria and land in separate ticks.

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
  but the demo discharges are ad-hoc, not a named-obligation pattern;
- recovery is an existence statement (`Recoverable` + a demo
  discharge), not an executable policy with progress/termination.

## A6-D1 — ONE supervised execution path (scope item 1)

`runStep` and `boundedRun` are REDEFINED to consume the A5 pipeline:
verdict dispatch → `gatedInterpret` → checker (`enforce`), never raw
`D.interpret`.

- New signatures (checkpoint; final shapes in code):
  - `runStep (D) (chk : SafetyChecker D) (gate : D.Observation → Decision)
    (s : D.State) (o : D.Observation) : SafeRunResult D` — one enforced
    step folded onto the empty run record at `s` (= `safeRunCons` on
    `SafeRunResult.mk s 0 0 0`).
  - `boundedRun (D) (chk) (gate) (s) (schedule) (t) : SafeRunResult D`
    — the enforced bounded run; definitionally the A5 `safeRun` (the
    name `boundedRun` is kept as the primary executor; `safeRun`'s
    definition moves to live beside it — see A6-D2).
- The OLD raw definitions are RETIRED, not renamed-and-kept: no
  `rawStep` shim. The before/after contrast the A5 witnesses carry
  survives WITHOUT the raw executor: `pick` (the resolution rule) stays,
  and `demo_unsafe_executes_unenforced` is restated at the `pick` level
  (`pick demoSystem ready deploy = deploying` — already present as
  `demo_unsafe_pick_lands_deploying`; the failure-successor ground
  `demo_deploy_failure_successor` is unchanged). The "documented
  bypass" paragraphs in Enforce.lean/Exec.lean docstrings flip to past
  tense with a pointer to this note.
- `boundedRun_invariant` (ScheduleSafe-hypothesized, raw path) is
  RETIRED with the raw path; the surviving run-level invariance is the
  enforcement theorem (NO schedule-safety hypothesis — enforcement
  blocks or defers every unsafe step). `ScheduleSafe`/`ScheduleSafe_mono`
  retire with it. `runSteps_le` is subsumed by
  `safeRun_conservation` (executed + deferred + rejected = budget — a
  STRONGER statement: the count is not merely bounded, it is exactly
  accounted).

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
`gatedInterpret`). `Enforce.lean` keeps the demo instantiation
(`demoSafetyChecker`), the demo witnesses, and becomes the
A5-record module. No module cycles: Exec ← Enforce remains the
direction; the exporter imports the modules it already does plus the
relocated names (same constants, new home — export keys unchanged by
the move).

## A6-D3 — constructive proposal binding (scope item 2)

The schedule's observation must be CONSTRUCTIVELY a member of the
current state's proposal vocabulary. Shape:

```
structure ScheduledObs (D : DecisionSystem) (s : D.State) where
  obs : D.Observation
  mem : obs ∈ D.proposals s
```

- The schedule type becomes state-dependent:
  `schedule : (s : D.State) → ScheduledObs D s` — a schedule returning
  an unlisted observation is UNREPRESENTABLE (mirror of `Fin`-indexing
  and `sel_min`: the invariant becomes a type, not a per-call
  hypothesis). Membership is per-STEP state: the run passes
  `schedule current |>.obs` to the gate/enforce and the proof travels
  unused-but-carried (available to later slices; not consumed by
  `enforce`, which never needed it — recorded honestly).
- Demo schedules are total functions with per-state membership proofs:
  the demo vocabulary is the same four observations at every state
  (`demoProposals`), so e.g. the hold schedule is
  `fun s => ⟨SysObs.oHold, by simp [demoProposals]⟩` — one term, all
  states discharged.
- Non-vacuity: a witness that the binding BITEs — a malformed schedule
  attempt (observation outside `proposals`) fails to typecheck in a
  `#check`-level probe, and the note records the compile-fail as the
  negative demonstration (the `sel_min` pattern: unrepresentable, not
  rejected at runtime).
- `enforce` itself is UNCHANGED (it consumes an observation + verdict;
  binding is a property of the stream feeding it). No changes to
  Lean/frozen gate semantics.

Alternative considered: keep `Nat → Observation` and add a per-step
membership hypothesis on schedules. Rejected: the issue demands
constructive binding ("unrepresentable", not "rejected"); a hypothesis
re-creates the obligation-on-the-caller shape A6-D1 removes elsewhere.

## A6-D4 — relational semantics over ALL modeled transitions (scope item 3)

Two new inductives (names checkpoint; final in code):

```
inductive SupStep (D : DecisionSystem) (chk : SafetyChecker D)
    (s : D.State) : D.Observation → D.State → Prop
  | exec (o a : _) (hI : D.interpret s o = some a)
      (hC : chk.check s a = true) (s' : _) (hM : s' ∈ D.transition s a) :
      SupStep o s'
  | hold (o : _) (hN : ¬ ∃ a, D.interpret s o = some a ∧ chk.check s a = true) :
      SupStep o s

inductive SupTrace (D : DecisionSystem) (chk : SafetyChecker D) :
    D.State → Nat → D.State → Prop
  | done (s : _) : SupTrace s 0 s
  | step (s o s' s'' : _) (h : SupStep D chk s o s')
      (t : Nat) (ht : SupTrace D chk s' t s'') : SupTrace s (t + 1) s''
```

- The `exec` arm carries the SAME evidence the supervised path requires
  (licensed interpretation + passing check — the `AuthorizedAction`
  chain, minus the seal): an unsafe-but-modeled transition (deploy from
  `ready` landing `failed`) is NOT a `SupStep` — the relation mirrors
  the runtime, not the raw relation. The `hold` arm is exactly
  "nothing was authorized" (deferral OR rejection — both hold the
  state); it is NOT unconditional, so the relation cannot be used to
  launder a skipped checker.
- THE ALL-TRACES THEOREM: `∀ t s0 sEnd, D.invariant s0 →
  SupTrace D chk s0 t sEnd → D.invariant sEnd` — the quantifier is over
  TRACES (every derivation), from an invariant initial state, for
  every length. Proof: induction on the trace; `exec` closes by
  `chk.sound` + `all_successors_safe`; `hold` closes by the
  inductive hypothesis (state unchanged).
- CORRESPONDENCE (the "same path" claim, made precise): the unified
  executor's actual trajectory IS a `SupTrace` — for the demo, a
  named theorem that the `boundedRun` demo run's visited states
  (via `runTrace`) realize a `SupTrace` derivation. This is the
  executor↔relation bridge; without it the relation would be a
  parallel universe (the divergence trap again).
- `pick` REMAINS the canonical deterministic resolution (the head
  rule); the relation is the semantic layer ABOVE it, not a
  replacement.

## A6-D5 — initial invariant as a NAMED obligation (scope item 4)

Every theorem whose hypothesis is "the run starts invariant" states it
as a named hypothesis (`hinv : D.invariant s0` — as today) AND the demo
discharges it through a NAMED lemma (`demo_ready_invariant :
demoSystem.invariant SysState.ready := rfl`), which then feeds ALL demo
run witnesses. Today the discharges are inline `rfl`s scattered across
witnesses (e.g. `demo_boundedRun_invariant` passes `rfl` positionally);
after A6 the single named lemma is the only demo discharge site. This
is a small hygiene change with a real payoff: a future demo whose
start state is NOT invariant fails at one named site, not silently at
many.

## A6-D6 — constructive recovery policy (scope item 5)

```
def recoveryPolicy (D : DecisionSystem) : D.State → Option D.Observation
```

- The policy returns a PROPOSAL, not an action: execution still goes
  through the supervised path (`enforce`), so the policy CANNOT bypass
  the gate or the checker — it only nominates an observation (mirror of
  the D2 discipline: the supervisor nominates, the pipeline disposes).
  An action-returning policy would be a second, ungated decision
  channel — rejected.
- Progress (demo discharge): from every non-invariant demo state the
  policy returns `some` recovery observation that IS licensed and
  safe. Demo: the only non-invariant state is `failed`;
  `recoveryPolicy demoSystem failed = some SysObs.oRollback`,
  `interpret failed oRollback = some rollback`,
  `demoSafeB failed rollback = true` — all named lemmas.
- Termination (demo discharge): enforcing the policy's proposal from
  the non-invariant state reaches an invariant state within a bounded
  number of steps (demo: 1 — rollback → `ready`). Stated over the
  unified executor: the one-step `boundedRun` on the policy schedule
  ends invariant with `executed = 1`.
- Soundness mirror (the `safeCheck` pattern): a named theorem that the
  policy NEVER nominates an unlicensed proposal from any state where it
  returns `some` (demo-complete: every demo state's policy output is
  checkable by `rfl`/decide).
- `Recoverable` (the A4 existence property) STAYS as the property; the
  policy is its executable twin, and the demo discharges BOTH from the
  same path facts (`demo_recovery_path`) — no parallel recovery facts
  (single-source discipline).

## A6-D7 — conformance / frozen impact (declared up front)

- The `exec_*` frozen keys are re-derived through the NEW unified path
  in the slice that lands D1/D3: their VALUES legitimately change
  (the shape moves from `D.State × Nat` to the three-counter
  `SafeRunResult`; e.g. retry-run `[3,0]` becomes deferred-counted
  `[0,3,0]`; recovery becomes executed-counted with the final state;
  the hold-bound run reaches `[5,0,0]`). This is an honest re-derivation,
  not a drift: the golden mirror recomputes every value from the new
  definitions INDEPENDENTLY (strict types, three-way conservation
  asserted), and no-drift is asserted on all NON-exec keys.
- New export keys (checkpoint): the all-traces theorem is NOT exported
  (a Prop); the correspondence and recovery slices export their
  COMPUTED witnesses only (e.g. the policy's nomination per demo state,
  the recovery run's three counters, the trace length). Exact key list
  is fixed at implementation time and documented in the frozen commit.
- ONE frozen regeneration round per slice landing Lean changes
  (canonical procedure: Lean export → no-drift assert on shared keys →
  append/re-derive → sha); the executor slice and the relation slice
  may share a round if they land together, never two regenerations for
  one Lean state.

## A6-D8 — slice breakdown (each its own tick + status comment)

1. **Executor slice** (A6-D1 + A6-D2 + A6-D3 + A6-D5): unified
   supervised `runStep`/`boundedRun`, proposal-bound schedules,
   named-invariant hygiene, retirement of the raw path + ScheduleSafe
   machinery, frozen re-derivation of `exec_*` + mirror + goldens.
   Acceptance: lake build 0/0; full suite (no --fast) exit 0; axiom
   sweep clean on all touched modules; no-drift on non-exec keys; the
   Enforce before/after witnesses restated at pick level still compile
   and still witness the contrast.
2. **Relation slice** (A6-D4): `SupStep`/`SupTrace`, all-traces
   invariance, executor correspondence. Acceptance: as above; the
   relation's hold arm proven non-vacuous (a witness trace using it)
   and the exec arm non-vacuous (the demo recovery trace).
3. **Recovery slice** (A6-D6): policy + progress + termination +
   soundness; export of the computed recovery witnesses.
4. **Closure**: README section + version history; diff + acceptance
   criteria to the AGY judge BEFORE closing the issue; status comment
   with the finding→fix→SHA+CI table; close only on green CI.

## Acceptance criteria (issue-level, unchanged + sharpened)

- Re-running capture is N/A here (no engine in this slice); the
  executable-run witnesses are all `rfl`-computed through the REAL
  definitions (the `reinjection_differs` precedent).
- Zero silent bypasses: no definition in the execution stack consumes
  raw `D.interpret` except through `enforce` (grep-checkable: the only
  `D.interpret` consumers outside Safety/Enforce-demo are the
  `enforce` kernel and the `SupStep.exec` premise — both carry the
  checker).
- No changes to the gate family, `Response.probs`-as-kernel boundary,
  or frozen gate keys; adapter untouched except read-only use.
- Repo conventions: issue-before-code (this note under #41), EN text,
  judge audit of this note before slice 1, and of the final diff
  before close.
