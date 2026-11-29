# Supervisory enforcement design note: three-way outcomes and a non-bypassable executor (#40, A5)

Status: design v2 — recorded BEFORE any implementation code. v1 was audited
by the independent judge (Antigravity/Gemini, 2026-11-29): verdict
FIX-FIRST (5×P1, 3×P2, 1×P3); every finding is applied in this version
(resolutions listed in the "Judge audit" section at the end). Extends
`docs/supervisory-layer-design.md` (D1–D6 unchanged); decision labels here
are `E*` to keep the two ledgers disjoint.

## Problem (verified on HEAD 9e0f2c5)

The 2026-11-29 external review found the core P1 gap: `supervise` is
definitionally `D.interpret` (Safety.lean), `gatedInterpret` consults the
gate but never `SafeAction`, and `safe_actions_only` proves only
ADMISSIBILITY of the decided action. In the demo, `ready + oDeploy` is
interpretable, admissible — and UNSAFE (a failure successor violates the
invariant, `demo_deploy_not_safe_ready`), yet every current supervisor
path returns `some deploy`. The system DESCRIBES the unsafe action
(frozen `sup_safe` table, conformance asserts "admissible-but-NOT-safe")
but nothing blocks it. The executor bypasses the supervisor entirely:
`runStep` calls raw `D.interpret` (Exec.lean), so a decided unsafe
observation executes.

README's "rejected-unsafe case" wording currently promises behavior the
code does not have; after this slice it becomes true.

## Recorded decisions

### E1. Three-way outcome (adopted — review round 2)

The supervised outcome is a THREE-way inductive, not a two-way `Option`:

```
inductive SupervisedOutcome (D : DecisionSystem) (s : D.State) where
  | authorized : AuthorizedAction D s → SupervisedOutcome D s
  | deferred   : SupervisedOutcome D s
  | rejected   : (a : D.Action) → SupervisedOutcome D s
```

* `deferred` = UNCERTAINTY: gate abstention (below τ, wrong loop, no
  calibration record) or an uninterpretable proposal (junk / not licensed
  in this state). The system does not know.
* `rejected a` = SAFETY-REFUSED: the gate decided and `interpret`
  licensed `a`, but the checker declined to certify it. With a
  SOUNDNESS-ONLY checker this means "uncertified" (a trivial
  all-false checker is sound and refuses everything); it means provably
  `¬ SafeAction D s a` whenever the checker is also COMPLETE — which the
  demo's is (`demoSafe_iff` is an iff, so the demo `rejected` really is
  known-unsafe). The distinction sound-vs-complete is recorded, not
  papered over.
* Conflating these would hide the difference between "not sure" and
  "known unsafe" (the round-2 argument; adopted verbatim).

### E2. The safety checker is a per-instance obligation, not magic (adopted)

`SafeAction D s a` is `Prop`-valued over a nondeterministic relation —
not computable in general. The checker is a separate structure the
instantiation must supply WITH its soundness proof:

```
structure SafetyChecker (D : DecisionSystem) where
  check : D.State → D.Action → Bool
  sound : ∀ s a, check s a = true → SafeAction D s a
```

(The issue's "`safeCheck : State → Action → Bool`" name is realized as
the structure field `check`; the soundness theorem is the field `sound`.)
Demo discharge: `check := demoSafeB` — the Bool mirror that ALREADY
exists (A2) with the iff-bridge `demoSafe_iff`, so soundness is
`fun s a h => (demoSafe_iff s a).mp h`. No new demo predicate is written;
the single-source discipline (trace = export = theorems) is inherited,
not re-established. A general system supplies its own checker + proof;
whether safety is table-decidable is a per-instance fact, not an
assumption of the layer (recorded decision — the issue offered this
choice explicitly).

### E3. `AuthorizedAction` carries its evidence and CANNOT be minted outside the pipeline (adopted — judge Option A)

```
structure AuthorizedAction (D : DecisionSystem) (s : D.State) where
  private mk ::
    obs         : D.Observation
    decision    : Nat
    action      : D.Action
    interpreted : D.interpret s obs = some action
    safe        : SafeAction D s action
```

* The constructor is PRIVATE: external modules cannot construct an
  `AuthorizedAction` from a bare action (or from a hand-proved
  `SafeAction`) — the only public minter is `enforce` (E4), which
  requires a decided verdict, a licensed interpretation, and a passing
  check. The gate-bypass escape hatch the v1 draft left open
  (public `mk`) is closed.
* The object is TYPED by the state it was authorized in and carries the
  full evidence chain: which observation, which gate decision payload,
  which action, the interpretation proof, and the `SafeAction` proof.
* Declaration order in `Enforce.lean`: `SafetyChecker` →
  `AuthorizedAction` → `SupervisedOutcome` → `enforce` → `execStep` →
  `safeRun` (outcome references `AuthorizedAction`; judge P3).
* Honest scope note (recorded): `AuthorizedAction` certifies
  gate-passage-at-the-kernel (a decided verdict was consumed), not
  statistical calibration of the gate — calibration provenance is
  enforced at the call-site, where the verdict is computed by the real
  `gateLoop` (E4/E7). The kernel cannot fabricate the object directly.

### E4. The runtime pipeline is ONE composed function; old `supervise` stays (adopted, revised per judge P1-1/P2-6)

```
def enforce (D : DecisionSystem) (chk : SafetyChecker D) (s : D.State)
    (o : D.Observation) (v : Decision) : SupervisedOutcome D s :=
  match gatedInterpret D s (o, v) with
  | none => .deferred                       -- gate abstention OR junk
  | some a =>
    match h : chk.check s a with
    | true  => .authorized ⟨o, n, a, rfl, chk.sound s a h⟩  -- v = some n
    | false => .rejected a
```

* The dispatch reuses `gatedInterpret` (the frozen A3 bridge) instead of
  re-implementing the two-stage match — no drift between the two
  dispatch paths; on `some n` the payload is pattern-matched so the
  decision evidence is bound (the v1 draft's `match h : ... with`
  dependent binder is REQUIRED for `chk.sound s a h` to typecheck — the
  v1 sketch did not compile; judge P1-1).
* The exact shape is pinned by probe-first compilation; what the note
  fixes is the CONTRACT: one function, dispatch through the existing
  bridge, dependent-match proof plumbing, no unused binders.
* `rfl`-pin claim REPLACED (judge P2-6): a polymorphic equality between
  the authorized payload and `gatedInterpret` is not `rfl`-provable
  (stuck neutral terms, different return types). Instead: a projection
  `SupervisedOutcome.toOption : SupervisedOutcome D s → Option D.Action`
  (authorized a ↦ some a.action, deferred/rejected ↦ none), a general
  propositional theorem `enforce_authorized_matches_gated` (case
  analysis), and CONCRETE rfl-witnesses on `demoSystem` ground terms.
* The OLD `supervise` (plain `D.interpret`) is KEPT, not redefined:
  it is pinned in the frozen `sup_*` exports and the A3 theorem layer
  (#27); redefining it would drift frozen pins and silently change what
  existing theorems quantify over. `enforce` is the runtime path going
  forward. `gatedInterpret` and its theorems stay frozen-pinned.
* Gate composition (judge P1-3, resolved Option A + honest bridge): the
  demo/bridge layer gets a single top-level entry
  `enforceGated (D) (chk) (gate : D.Observation → Decision) (s) (o) :=
  enforce D chk s o (gate o)` — gate → interpret → check in ONE call.
  The generic layer takes the gate as a function (the layer is gate-
  family agnostic; D2); the demo call-site passes the REAL
  `gateLoop` on the pinned calibration, so the frozen decisive case
  exercises the actual calibration gate, not a fabricated verdict.

### E5. Rename and non-vacuous restatement (adopted, revised per judge P1-5)

* `safe_actions_only` is renamed to what it proves: the subject is
  `supervise = D.interpret` (gate-free), so the honest name is
  **`interpreted_actions_admissible`** (demo mirror renamed likewise;
  "decided" is reserved for gate decisions in this repo's vocabulary).
  The rename is REPOSITORY-WIDE (grep across `.lean`, `.py`, `.md` —
  theorem names, docstrings, conformance comments, README pointers, the
  design note) EXCEPT frozen-pinned legacy identifiers (`sup_*` export
  keys are JSON field names, not theorem names — unchanged).
* The v1 replacement theorem (`enforced_authorized_safe`) was VACUOUS
  (proved from the payload's own field without inspecting `enforce`) —
  replaced by BEHAVIORAL theorems about `enforce`:
  * `enforce_authorized_spec`: if `enforce … = authorized x` then
    `v.isSome` and `D.interpret s o = some x.action` and
    `chk.check s x.action = true` (pins the dispatch, not just the
    payload);
  * `enforce_rejects_unsafe`: `v = some n → D.interpret s o = some a →
    ¬ SafeAction D s a → enforce … = rejected a` (needs soundness ONLY,
    no completeness);
  * `enforce_deferred_on_abstention` (`v = none → deferred`) and
    `enforce_deferred_on_unlicensed` (`interpret s o = none → deferred`).
* Legacy names `supervise`, `runStep`, `boundedRun` keep their names
  (frozen-pinned) with docstrings stating their exact (unenforced)
  scope — the "no overclaiming name remains" criterion applies to
  theorem names, recorded as such.

### E6. The enforced executor closes the bypass (adopted, revised per judge P1-2/P1-4)

New executor over authorized objects only:

```
def execStep (D : DecisionSystem) (s : D.State)
    (x : AuthorizedAction D s) : D.State × Nat := (pick D s x.action, 1)
```

* `pick` contract RECORDED (judge P1-2): `pick` stutters on an empty
  successor list (`| [] => s`), and `SafeAction` over an empty list is
  vacuous — the gap is closed by the D4 obligation: `x.safe.1` is
  admissibility, so `D.admitted_transition_nonempty` makes the empty
  branch unreachable for an authorized action, and `pick_mem` puts the
  resolved state INSIDE the modeled successor set. Intermediate lemma:
  `execStep_invariant : D.invariant s → D.invariant (execStep D s x).1`
  = `all_successors_safe … _ (pick_mem … x.safe.1)`. No new `safePick`
  is introduced; `execStep` counts 1 (the transition is real by
  `pick_mem`, never a dead-end stutter).
* `safeRun` signature PINNED: `safeRun (D) (chk) (gate : D.Observation →
  Decision) (s) (schedule : Nat → D.Observation) (t : Nat)`, each step
  `i ∈ 0..t-1` going through `enforceGated` on `schedule i` (forward
  indexing, mirroring `boundedRun`'s `schedule 0..t-1` consumption).
  The result is a STRUCTURED record (judge P1-4) — deferral and
  rejection must stay OBSERVABLE:

```
structure SafeRunResult (D : DecisionSystem) where
  state    : D.State
  executed : Nat
  deferred : Nat
  rejected : Nat
```

  deferred/rejected steps hold the state (counts 0 for executed); an
  authorized step executes through `pick` (executed +1).
* THE KEY THEOREM — the point of the whole slice:

```
theorem safeRun_invariant : D.invariant s →
  D.invariant (safeRun D chk gate s schedule t).state
```

  with NO schedule-safety hypothesis (compare `boundedRun_invariant`,
  which needs `ScheduleSafe`). Under enforcement any schedule is safe:
  unsafe proposals are rejected and never move the state; the induction
  uses `all_successors_safe` on the authorized payload's evidence field —
  the executor literally consumes the proof it needs.
* The old `runStep`/`boundedRun` stay (frozen `exec_*` pins, #28) with
  their documented bypass; `safeRun` is the supervised path. rfl-witnesses
  pin the before/after pair, both computed through the real definitions:
  `demo_unsafe_executes_unenforced` (the OLD executor runs the unsafe
  deploy: `runStep demoSystem ready oDeploy = (pick …, 1)` — the head
  resolution lands in `deploying`, the SAFE successor; the refusal is
  warranted by the FAILURE successor in the modeled relation
  (`demo_failure_outcome_reachable`), not by the head — `SafeAction`
  quantifies over ALL successors) and `demo_unsafe_rejected`
  (`enforce … = rejected deploy`).

### E7. Export, mirror, and the decisive test (adopted, revised per judge P2-8/P2-9)

New frozen keys `enf_*`, all COMPUTED through `enforce`/`enforceGated`/
`demoSafeB`/`safeRun` via the Lean exporter (zero transcribed
formulas). Exported outcome vocabulary PINNED: tag strings
`"authorized"` / `"deferred"` / `"rejected"` (exactly the constructor
names), plus an `"action"` field: the refused/licensed action's
representable name on `authorized` and `rejected`, `null` on
`deferred`.

* `enf_deploy_ready_gate_decided` — the decisive case: `ready + oDeploy`
  with a DECIDED gate → `rejected` + `"action": "deploy"`. Setup
  assertions (judge P2-9): ONE bound verdict `v := gateLoop <pinned
  calib> <pinned response>` with (a) `v ≠ none` (the gate really
  decided), (b) `gatedInterpret demoSystem ready (oDeploy, v) = some
  deploy` (the bridge licenses it), (c) the UNENFORCED executor really
  executes it (`runStep demoSystem ready oDeploy = (pick …, 1)` with
  `pick` resolving the head `deploying` — the action EXECUTES despite
  the failure successor in its modeled set), and (d) `enforce … v =
  rejected deploy` — absent the check the action WOULD have executed
  (τ-isolating precedent).
* `enf_hold_authorized` — a safe-executed single-step case through the
  whole bridge (hold from an invariant state: gate decided, check true,
  `authorized` + `"action": "hold"`).
* `enf_gate_deferred` — below-τ gate → `deferred` (uncertainty, distinct
  from reject in BOTH export and mirror).
* `enf_junk_deferred` — uninterpretable proposal under a decided gate →
  `deferred` (the D2 refusal propagates as uncertainty, not as safety
  evidence).
* `enf_safeRun_invariant_deploy` — enforced run from `ready` on the
  deploy schedule: `state = ready`, `executed = 0`, `deferred = 0`,
  `rejected = t > 0` (EVERY step rejected — not merely no-op; judge
  P1-4), and the final state invariant.
* `enf_safeRun_hold_executed` — the non-vacuous counterpart (judge
  P2-8): enforced run from `ready` on the hold schedule via the real
  gate: `executed = t > 0`, `deferred = 0`, `rejected = 0`, final state
  invariant. Without this, a `safeRun` that ignores `enforce` and
  always holds would pass everything.
* Mirror: independent Python `enforce`/`safeRun` replicas with
  strict-int (`type(x) is int`) on all integer fields (decision
  payloads, counts, loop indices), negative probes (bool/float rejected),
  Nat-typed fields non-negative by construction; setup assertions that
  each discriminating case really discriminates (reject-vs-defer against
  the frozen table; deploy-run rejected-count vs hold-run executed-count).
* Goldens derive expectations from the DATA (state/action/transition
  tables), not from the export's own output.

### E8. README honesty (adopted)

After the code lands: the README "rejected-unsafe case" paragraph is
updated to describe the enforced pipeline (the wording becomes true);
a version-history entry records the slice; the Files section lists this
note.

## Out of scope (recorded)

* Probabilities over successors (D3/MDP spike #31 unchanged).
* Redefining or deleting `supervise`, `runStep`, `boundedRun`, or any
  frozen-pinned definition — the new layer composes around them.
* Multi-state authorization transfer (an `AuthorizedAction D s` is valid
  only at `s`; re-authorization at a new state is a new `enforce` call).
* Checker completeness in general: the structure requires soundness
  only; the demo checker is complete as a fact of `demoSafe_iff`.

## Slice plan

1. Enforce.lean core: E1–E3 structures (private mk, evidence fields),
   `enforce` (dependent match through `gatedInterpret`), `toOption`,
   behavioral theorems (E5), demo checker instance, decisive rfl-witnesses.
2. Enforce.lean executor: E6 (`execStep`, `execStep_invariant`, `safeRun`
   with `SafeRunResult`, `safeRun_invariant`, before/after witnesses);
   rename E5 repository-wide; axioms sweep.
3. Conformance: E7 exporter section, canonical frozen round (once),
   mirror + goldens + negatives, suite green with full Lean export.
4. README (E8) + judge audit of the full diff + issue comment + close.

## Acceptance criteria (mirror of issue #40, judge-aligned)

* Three notions explicit: admissible (existing), `SafeAction` (existing),
  `AuthorizedAction` (new, gate-decided AND interpreted AND check-passed,
  private constructor, evidence carried).
* Bool checker + soundness theorem exist as the `SafetyChecker` structure
  (`check` field + `sound` field); demo discharge through the existing
  iff-bridge; decision recorded.
* New pipeline composed in ONE function (`enforce`, dispatch through
  `gatedInterpret`; `enforceGated` composes the real gate); decision on
  old `supervise` recorded (E4: kept, rationale given).
* Decisive test: ready + oDeploy REJECTS (export + mirror + golden) with
  the would-have-executed setup assertions (single bound verdict,
  unenforced-executor witness included).
* `safe_actions_only` renamed to `interpreted_actions_admissible`
  repository-wide (frozen-pinned legacy names carved out and recorded);
  non-vacuous behavioral theorems added; no overclaiming theorem name
  remains.
* Demo carries a blocked-despite-decided case AND a safe-executed case,
  both through the whole bridge, at single-step AND run granularity.
* README wording honest; `lake build` 0 err/0 warn; full suite (no
  `--fast`) exit 0; new declarations axiom-clean = `#print axioms` on
  every new public declaration reports a subset of the repo baseline
  `[propext, Quot.sound, Classical.choice]` and zero `sorryAx` (repo
  convention; the judge's stricter no-`Classical.choice` reading is
  recorded but not adopted — the repo baseline admits it); frozen via
  canonical procedure once.

## Judge audit (round 1, 2026-11-29, Antigravity/Gemini)

Verdict **FIX-FIRST** — 5×P1, 3×P2, 1×P3; all applied in this v2:

* P1-1 (enforce sketch did not compile: plain match cannot feed `rfl` to
  `chk.sound`; unqualified constructors; unused `n` binder) → E4 rewritten:
  dispatch through `gatedInterpret`, `match h : chk.check s a with`
  dependent binder, dot-notation constructors.
* P1-2 (safeRun_invariant gap: `pick` on `[]` + vacuous SafeAction;
  unpinned schedule type/indexing) → E6: pick contract recorded via D4 +
  `pick_mem`, `execStep_invariant` intermediate lemma, schedule
  `Nat → D.Observation` forward `0..t-1` pinned, gate function explicit.
* P1-3 (public constructor = gate-bypass escape hatch; `enforce` consumes
  a verdict instead of composing the gate) → E3: `private mk` + evidence
  fields; E4: `enforceGated` single entry; honest scope note on
  calibration provenance.
* P1-4 (safeRun's `State × Nat` conflates deferred and rejected) → E6:
  `SafeRunResult` with `deferred`/`rejected` counters; decisive export
  asserts `rejected = t`, `deferred = 0`.
* P1-5 (vacuous `enforced_authorized_safe`; rename target conflates
  gate-decided with interpret-licensed; incomplete rename scope) → E5:
  behavioral spec theorems, rename to `interpreted_actions_admissible`,
  repository-wide grep with frozen-pinned carve-outs.
* P2-6 (polymorphic rfl-pin impossible) → E4: `toOption` projection +
  propositional theorem + concrete demo rfl-witnesses.
* P2-7 (soundness-only checker ≠ known-unsafe) → E1 prose: SAFETY-REFUSED
  semantics; completeness as demo-only fact.
* P2-8 (vacuous no-op safeRun passes E7) → E7: `enf_safeRun_hold_executed`.
* P2-9 (disconnected verdict in the setup assertion; export vocabulary
  unpinned) → E7: single bound `v := gateLoop …` with four assertions;
  tag strings + `"action"` field pinned.
* P3-10 (declaration order; `safeCheck` vs `check`; unspecified bounds;
  "axiom-clean" undefined) → E3 order, E2 naming, E7 strict-int scope,
  acceptance criteria: axiom-clean = repo baseline subset, judge's
  stricter reading recorded but not adopted.
