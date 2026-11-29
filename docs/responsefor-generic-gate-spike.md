# Generic gate over the `ResponseFor` family: evaluation spike

**Status:** design note (spike #39 — no contract code in this ticket).
**Revision:** v1 (pre-audit).
**Scope of the decision under evaluation:** the recorded Phase A non-goal —
"deliberately NO generic gate over the family" (`TypedDecision/QTypes.lean`,
`ResponseFor` section, decision 3; README v2.0-a) — deferred twice as a
spike candidate (README v2.12 recorded-decisions pointer; ledger #36/#37).

## 1. Survey of the current gating surface (verified by grep, 2026-11-29)

Five per-contract gates plus the loop layer, with their exact signatures:

| Gate | Module | Signature | Result type |
|---|---|---|---|
| `gate` / `selectiveGate` | Defer | `(QType) (τ) (r : Response)` | `Decision = Option Nat` |
| `gateCalib` / `gateLoop` / `gateOptCalib` / `gateOptLoop` | Loop | `(c : Calib) …` / `(c) (lr : LoopResponse)` | `Decision` |
| `gateMulti` | QTypes | `(τ : Pct) (m : MultiResponse)` | `MultiDecisionResult` (structure: labels + per-label `Option Nat` + `len_match`) |
| `gateScore` | QTypes | `(c : ScoreCalib) (r : ScoreResponse)` | `Option Nat` (payload = value) |
| `gateScoreResult` | QTypes | same input | `ScoreDecisionResult` (value + confLoopIdx + calibLoopIdx) |
| `gateAct` | QTypes | `(c : ActCalib) (r : ActResponse)` | `Option String` (payload = selected action) |
| `gateActResult` | QTypes | same input | `ActDecisionResult` (action + both loop indices) |
| `gateTool` | QTypes | `(c : ToolCalib) (r : ToolResponse)` | `Option String` (payload = selected tool) |
| `gateToolResult` | QTypes | same input | `ToolDecisionResult` (selected + both loop indices) |

What is ALREADY shared: `gateP (τ) (c) := τ ≤ c` (Defer.lean) — the
threshold predicate, "one definition, no duplication", used by `gate`,
the selective witness and the executable export. Every gate above
delegates its decide/defer comparison to it (directly or via the shared
`gate` helper inside `gateMulti`'s pointwise lift).

What differs per contract — and this is the entire remaining content of
each gate:

1. **Payload type**: `Option Nat` (choice/noul argmax; score value) vs
   `Option String` (act action; tool selected) vs a structure
   (`MultiDecisionResult` — a per-label mapping, not an Option).
2. **Calibration object**: raw `τ` (`gate`, `gateMulti`) vs `Calib`
   (τ + loopIdx, `gateCalib`/`gateLoop`) vs per-contract calib
   structures (`ScoreCalib`, `ActCalib`, `ToolCalib` — each τ +
   `threshold_le_100` + own loopIdx field).
3. **Loop binding**: choice/noul gate the response's own confidence;
   score/act/tool compare the CALIBRATION's loop index against the
   response's confidence-loop field (wrong loop ⇒ abstain, proven per
   gate: `gateScore_wrong_loop_never_decides`, `gateAct_…`,
   `gateTool_…`); `gateCalib`/`gateLoop` bind the readout loop from the
   calibration and pass it through the loop-indexed readout.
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
`def gateFor (q : QType) (c : CalibFor q) (r : ResponseFor q) : Option (PayloadFor q)`
requires TWO new dependent families (`CalibFor`, `PayloadFor`) plus a
unified result type. The `multi` member cannot be an `Option` payload
(it is a per-label mapping), so either multi is excluded (the family
gate covers 5 of 6 — a silent weakening) or the result becomes a
further wrapper (`GatedResult q`), which is a new public API surface
parallel to the three existing `*Result` structures.

**B. Typeclass/structure unifying the gate signature**
(a `Gated q` class with `decide : … → Option (PayloadFor q)`).
Same payload-type problem as A, plus class resolution obscures the
per-contract provenance theorems (each `*_is_public_shape` theorem
speaks about a concrete structure; a class-based formulation would
restate them as instances, losing the named-theorem surface the
README/audit indexes).

**C. Generic *properties* over the family, not a generic gate**
(a `Conforming`-style predicate quantified over the family:
"for every q, the per-contract gate defers below τ and never decides
on wrong loop"). This is provable today per gate, and would be a
single new theorem quantifying over `q` — but it can only be stated
with dependent match over the six gate/payload shapes, i.e. it
re-encodes all differences (1)–(4) in one term whose content is six
per-contract facts already proven and already driven by frozen vectors.

**D. Do not implement.** Keep the per-contract gates; the family stays
what Phase A made it — a typed unification of the response-shape
assignment, with the adapter as the dispatch-keyed consumer.

## 3. Evaluation

- **What would a generic gate add?** The only uniform content of the
  gates — the threshold comparison — is already factored into `gateP`
  ("one definition, no duplication"). The remaining per-contract
  differences (payload, calib object, loop binding, provenance) are
  exactly the semantics the contracts exist to keep distinct; a generic
  layer can hold them only by re-encoding them as dependent families
  (A: two new families + a result wrapper; B: a class hiding the same
  case split). Neither adds a guarantee: every decide/defer/wrong-loop
  behavior is already a named theorem per gate AND already exercised
  end-to-end by the adapter + frozen vectors (the suite asserts the
  deciding threshold case in addition to abstention —
  `*_gate_tau_*`/`*_gate_wrong_loop` fields with τ-isolating setup).
- **Cost.** Shape A is conservatively 2 new dependent families, a
  wrapper result type, six dispatch theorems + six provenance-preservation
  lemmas per new structure, plus a new export/frozen round for any
  field it emits (the bridge rule: a gated contract's wrong-loop field
  must exist in the bridge — a generic gate without its own frozen
  columns is an inconsistent conformance standard). That is a milestone,
  not a cleanup, for zero contract-strength gain.
- **Shape C** is the cheapest genuinely-new object (one quantified
  theorem), but its content is a conjunction of already-proven facts;
  as a single dependent-match term it would be the largest proof in the
  repo stating the least. If a downstream consumer ever needs
  polymorphic gate code, C is the fallback shape.
- **Adapter duplication argument (checked, not assumed):** the adapter
  is dispatch-keyed and cannot consume a generic Lean gate without its
  own Python mirror anyway; mirroring shape A would mean six mirrors
  plus a seventh generic mirror — strictly more surface to keep in
  sync (the pitfall the D-S7 frozen==sample==mirror triangle exists to
  control).

## 4. Recorded decision (v1, pre-audit): **D — do not implement**

The generic gate stays a non-goal, now with an argued record instead of
a bare deferral. The shared part of gating is `gateP`; the distinct
parts are the contracts' payload/provenance semantics, which the family
correctly keeps apart. Nothing in the current stack (gates + adapter +
frozen bridge) leaves a provable gap the generic layer would close.

**Revisit triggers** (conditions under which this decision should be
re-opened):
1. A seventh question type joins the family whose payload/provenance
   shape matches an existing member — a `PayloadFor` family then has
   two members per shape and stops being a re-encoding of differences.
2. A consumer needs polymorphic gate code over `ResponseFor` (e.g. a
   supervisory rule that must gate a `q : QType` it does not dispatch
   on) — implement shape C first (one quantified theorem), shape A only
   if the polymorphic CODE, not just the property, is required.
3. The adapter is ever replaced by a Lean-side executable gate path —
   at that point shape A's export cost disappears and the calculus
   changes.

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

Shape A acceptance criteria would be: `PayloadFor`/`CalibFor` families
with `rfl` dispatch; zero weakening (each member's gate theorems remain
the named surface; the generic gate's per-member verdict theorems are
`rfl`-derivations from them); probe-first; a new frozen round through
the canonical procedure (Lean export → no-drift → append → sha) covering
all four gate branches per member; adapter mirror for the generic path;
AGY judge audit of the closing diff.

## 7. Audit trail

v1: pre-audit draft (this revision). AGY judge verdict to be recorded
here and on the issue before any implementation issue could open.
