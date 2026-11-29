# Generic gate over the `ResponseFor` family: evaluation spike

**Status:** design note (spike #39 — no contract code in this ticket).
**Revision:** v2 — post-audit revision (AGY judge round 1: FIX-FIRST,
4×P1; all P1s addressed in this revision together with P2-1…P2-5 and
P3-1…P3-3; the recorded decision D was assessed SOUND and unchanged —
see §7).
**Scope of the decision under evaluation:** the recorded Phase A non-goal —
"deliberately NO generic gate over the family" (`TypedDecision/QTypes.lean`,
`ResponseFor` section, decision 3; README v2.0-a) — deferred twice as a
spike candidate (README v2.12 recorded-decisions pointer; ledger #36/#37).

## 1. Survey of the current gating surface (verified by grep, 2026-11-29)

Five per-contract gates plus the loop layer, with their exact signatures
and the `QType` constructors each covers:

| Gate | Module | QType(s) | Signature | Result type |
|---|---|---|---|---|
| `gate` / `selectiveGate` | Defer | choice, noul (raw response; `_ty` unused — both members share one gate) | `(QType) (τ) (r : Response)` | `Decision = Option Nat` |
| `gateCalib` / `gateLoop` / `gateOptCalib` / `gateOptLoop` | Loop | choice, noul (loop-bound layer above `gate`) | `(c : Calib) …` / `(c) (lr : LoopResponse)` | `Decision` |
| `gateMulti` | QTypes | multi | `(τ : Pct) (m : MultiResponse)` | `MultiDecisionResult` (structure: labels + per-label `Option Nat` + `len_match`) |
| `gateScore` | QTypes | score | `(c : ScoreCalib) (r : ScoreResponse)` | `Option Nat` (payload = value) |
| `gateScoreResult` | QTypes | score | same input | `ScoreDecisionResult` (value + confLoopIdx + calibLoopIdx) |
| `gateAct` | QTypes | act | `(c : ActCalib) (r : ActResponse)` | `Option String` (payload = selected action) |
| `gateActResult` | QTypes | act | same input | `ActDecisionResult` (action + both loop indices) |
| `gateTool` | QTypes | tool | `(c : ToolCalib) (r : ToolResponse)` | `Option String` (payload = selected tool) |
| `gateToolResult` | QTypes | tool | same input | `ToolDecisionResult` (selected + both loop indices) |

All six constructors are covered: choice and noul share the Defer gate
(plus the Loop layer above it), multi has its own collection gate, and
score/act/tool each have a scalar gate plus a `*Result` structure.

What is ALREADY shared: `gateP (τ) (c) := τ ≤ c` (Defer.lean) — the
threshold predicate, "one definition, no duplication", used by `gate`,
the selective witness and the executable export. Every gate above
delegates its decide/defer comparison to it (directly or via the shared
`gate` helper inside `gateMulti`'s pointwise lift).

What differs per contract — and this is the entire remaining content of
each gate:

1. **Payload type**: `Option Nat` (choice/noul argmax; score value) vs
   `Option String` (act action; tool selected) vs a structure
   (`MultiDecisionResult` — a per-label mapping, not an Option). Note
   the shapes already repeat: `Option Nat` has three members
   (choice, noul, score) and `Option String` two (act, tool).
2. **Calibration object**: raw `τ` (`gate`, `gateMulti`) vs `Calib`
   (τ + loopIdx, `gateCalib`/`gateLoop`) vs per-contract calib
   structures (`ScoreCalib`, `ActCalib`, `ToolCalib` — each τ +
   `threshold_le_100` + own loopIdx field). Even within one payload
   shape the calib differs: choice/noul take a bare `Pct` in Defer
   (or a `Calib` in the Loop layer), score/act/tool take their own
   structures.
3. **Loop binding**: choice/noul gate the response's own confidence
   (with the loop-indexed variant living in the Loop layer); multi has
   no loop binding at all (raw `τ`, pointwise lift); score/act/tool
   compare the CALIBRATION's loop index against the response's
   confidence-loop field (wrong loop ⇒ abstain, proven per gate:
   `gateScore_wrong_loop_never_decides`, `gateAct_…`,
   `gateTool_…`).
4. **Provenance carried in the result**: scalar gates return a bare
   Option; the `*Result` structures carry confLoopIdx + calibLoopIdx;
   multi carries the label mapping; choice/noul carry nothing (the
   binary loop layer is where their provenance lives).

Downstream consumers: the Phase B production adapter (`conformance/
adapter.py`) is dispatch-keyed per QType — `build(q, engine_output)`
produces the family member, `decide()` mirrors each gate at a fair
call-site; every frozen gate field (abstention / positive payload /
wrong-loop / updated) is driven through the adapter path by the
conformance suite (33 tests, no `--fast`).

## 2. Candidate shapes

**A. Dependent gate over the family.**
A naive signature
`def gateFor (q : QType) (c : CalibFor q) (r : ResponseFor q) : Option (PayloadFor q)`
fails twice: it drops per-type loop provenance (`confLoopIdx`,
`calibLoopIdx`) for score/act/tool (violating the spike's
provenance-preservation criterion) and cannot represent multi (a
per-label mapping, not an Option). The strongest idiomatic Lean 4
formulation instead uses two dependent families aliasing the EXISTING
types directly — `CalibFor : QType → Type` and
`ResultFor : QType → Type` (mapping each `q` to `Decision`,
`MultiDecisionResult`, or the concrete `*DecisionResult`, with `rfl`
dispatch) — and defines
`gateFor (q) (c : CalibFor q) (r : ResponseFor q) : ResultFor q`.
This avoids parallel wrapper structures, but exposes the core problem:
`CalibFor` is still ambiguous for choice/noul (bare `Pct` in Defer vs
`Calib` in Loop), and no polymorphic caller can inspect `ResultFor q`
(e.g. to test abstention or read provenance) without matching on `q`
again — the family is a dispatch table, not a uniform interface.

**B. Typeclass/structure unifying the gate signature**
(a `Gated q` class with `decide : … → Option (PayloadFor q)`).
Same payload-type problem as A. Its instances CAN delegate to the
existing `*_is_public_shape` theorems rather than erasing them, so the
real drawback is not lost theorems but typeclass/`outParam`
indirection that still does not resolve the contract heterogeneity
(defer-vs-loop for choice/noul, pointwise multi vs scalar results).

**C. Generic *properties* over the family, not a generic gate**
(a `Conforming`-style predicate quantified over the family:
"for every q, the per-contract gate defers below τ and never decides
on wrong loop"). A 6-way `cases q` delegating to the existing
per-contract theorems proves this cheaply — but its content is exactly
those six already-proven facts, packaged with no consumer today.

**D. Do not implement.** Keep the per-contract gates; the family stays
what Phase A made it — a typed unification of the response-shape
assignment, with the adapter as the dispatch-keyed consumer.

## 3. Evaluation

- **What would a generic gate add?** The only content uniform across
  ALL six contracts — the threshold comparison — is already factored
  into `gateP` ("one definition, no duplication"). The loop-bound
  subset (score/act/tool) additionally shares the wrong-loop guard and
  the `(payload, confLoopIdx, calibLoopIdx)` result pattern, but that
  pattern is precisely what their `*Result` structures and per-gate
  wrong-loop theorems already name; unifying the triad is a
  subset-refactor, not a family gate (see §4, trigger 1).
- **Cost vs. value (shape A, leanest form).** Even aliasing the
  existing result types directly (`CalibFor` + `ResultFor`, ~40 lines
  of Lean plus six `rfl` dispatch equations), `gateFor` is a pure
  dispatch table that cannot be consumed generically without
  re-matching on `q` and adds no new contract invariant. If kept
  Lean-only, it is dead API surface; if wired into the executable
  export and conformance bridge (so the generic entrypoint is actually
  exercised end-to-end), it adds a new bridge/adapter dispatch surface
  and frozen-round maintenance for zero contract-strength gain.
- **Shape C** is the cheapest genuinely-new object (one quantified
  theorem via `cases q` + `exact` delegation), but it merely packages
  six already-proven facts with no consumer; its value appears only
  under trigger 2 below.
- **Adapter-duplication argument (checked, not assumed):** the adapter
  is dispatch-keyed and mirrors each gate at a fair call-site; a
  generic `gateFor` does not eliminate any of the six per-type mirrors
  in `adapter.py`, so it adds a dispatch/sync surface without reducing
  Python-side duplication (the sync surface is exactly the pitfall the
  D-S7 frozen==sample==mirror triangle exists to control).
- **Why is `ResponseFor` justified, then, if `gateFor` is not?**
  `ResponseFor` is a zero-runtime-cost type-level completeness index
  over the response contracts (every member IS its existing structure,
  by `rfl`); `gateFor` would try to unify heterogeneous OPERATIONAL
  interfaces (bare `Pct` vs `Calib` vs per-contract calibs; pointwise
  multi vs scalar results). The family unifies an assignment; a gate
  would have to unify behavior.

## 4. Recorded decision (v2, post-audit): **D — do not implement**

The generic gate stays a non-goal, now with an argued record instead of
a bare deferral. The shared part of gating is `gateP`; the distinct
parts are the contracts' payload/calib/loop-binding/provenance
semantics, which the family correctly keeps apart. Nothing in the
current stack (gates + adapter + frozen bridge) leaves a provable gap
the generic layer would close. Closing deliverables under decision D
(spike #39 criterion 4): this note committed, the judge audit recorded
on #39, a README recorded-decisions bullet + Files entry — and zero
implementation code.

**Revisit triggers** (conditions under which this decision should be
re-opened):
1. The family grows enough that repeated loop-bound contracts (beyond
   the existing score/act/tool triad, or alongside the existing
   choice/noul and act/tool duplicates) create real gate/theorem
   boilerplate — first evaluate a shared loop-bound combinator /
   parameterized result structure for that subset; reopen a
   whole-family `gateFor` only if the heterogeneity across members
   (notably multi and the choice/noul Defer/Loop split) also narrows.
2. A consumer needs polymorphic code over the family — distinguish the
   two cases: a polymorphic PROOF/property over all `q` (supervisory
   rule stating a gate invariant) → shape C, one quantified theorem; a
   polymorphic EXECUTABLE/callable gate taking arbitrary `q` → shape A
   with `ResultFor`.
3. The adapter is ever replaced by a Lean-side executable gate path —
   that removes the Python mirror overhead AND creates a Lean-side
   polymorphic consumer (if input deserializes into a sigma type
   `Σ q, ResponseFor q`); the calculus changes even though a Lean
   entrypoint that dispatches on concrete `q` would not, by itself,
   mandate shape A.
4. Schema convergence: if multi ever adopts loop-bound calibration/
   provenance and choice/noul unify the bare-`Pct` vs `Calib` split,
   the heterogeneity objection weakens and `gateFor` (or a uniform
   result interface) becomes worth revisiting.

## 5. Non-vacuity record

Had shape A been adopted, the non-vacuity obligation (per the spike
issue) would be: for EACH `q : QType`, a witness pair where the generic
gate decides and where it abstains, matching the per-contract gate's
verdict on the same inputs, including a wrong-loop abstention for the
loop-bound members and a per-label mixed verdict for multi. The
existing frozen vectors already provide exactly these witnesses per
contract (`*_gate_tau75` deciding case, `*_gate_*_below`/wrong-loop
abstention cases); any future revisit can reuse them as the
discriminating set rather than inventing new ones.

## 6. If implemented (for the record, not this ticket)

Shape A acceptance criteria would be: `CalibFor`/`ResultFor` (and, if
needed, `PayloadFor`) families with `rfl` dispatch AND per-type
provenance preserved (aliasing the existing
`*DecisionResult`/`MultiDecisionResult` types, not stripping provenance
to a bare `Option`); zero weakening (each member's gate theorems remain
the named surface; `gateFor q` reduces to the per-contract gate by
`rfl`, and any per-member verdict theorems on `gateFor` delegate via
`exact` to the existing theorems — dispatch EQUATIONS are `rfl`,
implications are not); probe-first; conformance verification reusing
the §5 witness set across the APPLICABLE gate branches per member
(deciding + below-threshold abstention for all six, wrong-loop
abstention for the loop-bound members, per-label mixed verdict for
multi — §1/§5, not a uniform four-branch grid); a new frozen round
through the canonical procedure (Lean export → no-drift → append → sha)
and an adapter dispatch mirror IF `gateFor` is exported to the bridge;
AGY judge audit of the closing diff.

## 7. Audit trail

v1: pre-audit draft. AGY judge round 1: **FIX-FIRST, 4×P1** — verdict
quotes: "The D — do not implement recommendation is honest and not
premature. A competent Lean 4 reviewer would not demand implementation
today"; the P1s were Shape A strawman framing (P1-1/P1-2),
self-contradictory revisit trigger 1 (P1-3), and Lean 4 category error
plus impossible uniform-branch requirement in §6 (P1-4); 5×P2 and 3×P3
recommended. v2 (this revision): all four P1s applied (§2 shape A
rewritten against the idiomatic `ResultFor` formulation; §3 cost
recalibrated to the leanest form; §4 trigger 1 rewritten; §6
provenance-preservation + per-member applicability fixed), plus P2-1
(closing deliverables), P2-2 (survey table QType column, multi in
bullet 3, "uniform across all six" qualification), P2-3
(ResponseFor-vs-gateFor asymmetry), P2-4 (adapter argument
recalibrated), P2-5 (triggers 2–4 split/refined) and P3-1…P3-3. The
decision D was assessed sound and is unchanged.
