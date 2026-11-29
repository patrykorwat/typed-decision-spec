# Score provenance spike: full loop-indexed provenance for `ScoreResponse`

**Status:** design note (spike #36 — no contract code in this ticket).
**Revision:** v2 — post-audit revision (AGY judge round 1: FIX-FIRST,
5×P1; all P1s addressed, see §7). v1 recommended alternative B; v2
re-evaluates and recommends C after the audit surfaced concrete flaws
in B's sketch (§4).
**Scope of the decision under evaluation:** the recorded deferral of full
provenance for `ScoreResponse.confidenceLoopIdx` (README "Question-type
scope" / score section; `loops_are_metadata` in `TypedDecision/QTypes.lean`).

## 1. Survey (verified by grep over the whole tree, 2026-11-29)

Pattern searched: `confidenceLoopIdx`, `conf_loop`, `confidence_loop`
across `*.lean`, `*.py`, `*.json`, `*.md`, `*.ts`. All 15 matching files,
enumerated explicitly:

1. `TypedDecision/QTypes.lean` (34 occurrences)
2. `conformance/ExportVectors.lean` (9)
3. `conformance/ExportSchemas.lean` (12)
4. `conformance/adapter.py` (20)
5. `conformance/conformance.py` (41)
6. `conformance/eval_harness.py` (3)
7. `schema/contracts.schema.json` (9)
8. `schema/contracts.d.ts` (6)
9. `test-vectors/tier1.json` (3)
10. `README.md` (4)
11. `docs/phase-b-adapter-design.md` (2)
12. `docs/supervisory-layer-design.md` (3)
13. `docs/related-work.md` (1)
14. `docs/reports/eval-selective-risk-2026-11-28.md` (1)
15. `docs/reports/eval-selective-risk-2026-11-28.json` (1)

Contrast case (matched by the loopIdx pattern, not by the search terms
above — listed for the comparison, not as a `confidenceLoopIdx` hit):
`TypedDecision/Loop.lean` (`LoopResponse`/`binLoopResponse`). No other
Lean module, test file, or vector tier matches (`tier1.json` is the only
frozen file; there is no tier2).

### Lean (`TypedDecision/`)

- `QTypes.lean:324-329` — `ScoreResponse` structure: `confidenceLoopIdx :
  Nat` is a PLAIN field (no proof argument, no controlled constructor).
- `QTypes.lean:332-349` — witnesses `score85of55` (loop 2) / `score30of55`
  (loop 5) with `rfl` theorems `score85of55_loop` / `score30of55_loop`.
  Note these prove only what the LITERAL records, not where the
  confidence came from.
- `QTypes.lean:370-373` — `same_conf_diff_loop`: the loop index is a
  SEPARATE quantity, not functionally determined by the value or the
  confidence (two witnesses, same confidence, different loops).
- `QTypes.lean:460-464` — `scoreOfDist`: the CANONICAL construction path
  for the value side (value = `expectedValue dist`, proved on scale);
  the loop index is taken as an argument and stored as-is.
- `QTypes.lean:471-474` — `ScoreCalib` carries its own `loopIdx : Nat`.
- `QTypes.lean:480-505` — `gateScore` reads the index FROM THE
  STRUCTURE (`c.loopIdx = r.confidenceLoopIdx`); abstention theorems
  `gateScore_wrong_loop_never_decides` / `gateScore_defers_below`;
  `gateScore_payload_is_value`.
- `QTypes.lean:535-537` — `loops_are_metadata`: the theorem that RECORDS
  the metadata decision (∃ response with conf 55 / loop 5 regardless of
  the value's origin).
- `QTypes.lean:543-577` — `ScoreDecisionResult` + `gateScoreResult*`:
  the gate RESULT carries both indices (`confLoopIdx` from the response,
  `calibLoopIdx` from the calibration) and is the public contract shape.
- The same metadata pattern exists in the sibling contracts:
  `ActResponse.confidenceLoopIdx` (`QTypes.lean:663`, gate `gateAct:734`)
  and `ToolResponse.confidenceLoopIdx` (`QTypes.lean:1036`, gate
  `gateTool:1074`). Any provenance decision for score has an identical
  act/tool shadow — addressed in §4/§5.
- `QTypes.lean:1189` — `ResponseFor QType.score = ScoreResponse := rfl`
  (a renamed score type would ripple through the family and its
  inhabited theorems).
- `Loop.lean:328-352` — the CONTRAST case: `LoopResponse` + canonical
  constructor `binLoopResponse` with `rfl` provenance theorems
  (`binLoopResponse_loopIdx`, `binLoopResponse_response`) — provenance
  is guaranteed on the canonical path because the stored RESPONSE is
  COMPUTED from the loop (`binResponse r F h0 t`).
- Module topology (verified): `Basic → Defer (QType, gate) → {QTypes,
  Loop}`; QTypes and Loop are siblings, neither imports the other. A
  construction combining `Readout` (Loop.lean:55, `f : Nat → Nat → Pct`)
  with `ScoreResponse`/`scoreOfDist` (QTypes) cannot live in QTypes
  without adding `import TypedDecision.Loop` there (no cycle — Loop
  does not import QTypes) or in a new module importing both.

### Python adapter (`conformance/adapter.py`)

- `ScoreResponse` dataclass with `confidenceLoopIdx: int` (~line 236);
  strict-int validation (`type(x) is int`).
- `_build_score` (~450-462): the value is COMPUTED from the
  distribution (mirror of `scoreOfDist`); the loop and the confidence
  are TAKEN FROM `engine_output` as supplied — the adapter does not
  (and cannot, without an engine-side per-loop readout function)
  re-derive the confidence's source loop.
- `decide_score` / `decide_score_result` (~777-815): mirror `gateScore`
  / `gateScoreResult` — pairing checked (`calib_loop !=
  response.confidenceLoopIdx` → abstain), result carries both indices.

### Export / frozen / mirror

- `conformance/ExportVectors.lean:204-247` — the score block constructs
  responses INLINE. Three distinct value/confidence sources, which any
  "construct via a builder" plan must respect:
  - main block: `score_value` = raw readout `rd 2 (iter F 2 H0)` (NOT
    an EV of a distribution), `score_conf` = raw readout `rd 5`,
    `confidenceLoopIdx := 5` and the frozen key `score_conf_loop` are
    LITERALS (lines 207-212);
  - positive/wrong-loop/boundary cases: same inline pattern with
    `rd 6`/`rd 2` and literals 2;
  - `score_gate_updated` (lines 242-244): goes through `scoreOfDist`,
    with confidence = raw readout `rd 5 (iter F 5 H0)` and loop 5 —
    here the conf↔loop pairing is by construction of the builder.
  The readout (`rd t h = (W·h + R·t) % 100`, line 61) carries a
  per-loop member `R·t` — `rd t (iter F t H0)` is genuinely a function
  OF THE LOOP, the same shape the binary layer pins.
- `test-vectors/tier1.json` — frozen keys `score_conf_loop` (= 5),
  `act_conf_loop`, `tool_conf_loop`; `score_value`/`score_conf` are
  pinned to `rd 2`/`rd 5` outputs respectively.
- `conformance/conformance.py` — `_mirror_gate_score` (line 893,
  pairing check mirror), `score_conf_loop == 5` assertion (line 930),
  and the B3 bridge path (lines 1561-1661) which DOES derive the
  confidence from the engine readout `ref.raw_at(5)` — i.e. on the
  bridge test path the confidence really is the loop-5 readout, but
  that derivation lives in the TEST, not in the adapter or the model.

### Schema artifacts (`schema/`)

- `contracts.schema.json` — `ScoreResponse`: `confidenceLoopIdx` =
  integer ≥ 0; `ScoreCalib`: `loopIdx` integer ≥ 0.
- `contracts.d.ts` — same, `ScoreResponse` (line 61) / `ScoreCalib`.

### Docs

- `README.md:66-70` — the recorded deferral ("trusted adapter
  metadata, not a proof of origin … full provenance would need a
  loop-indexed type — deliberately deferred").
- `README.md:176-179` — "`loopIdx` is unbounded metadata — the
  recorded provenance decision; the index-typed variant is named in
  `binLoopResponse`'s docstring as the full-strength version."
- `README.md:213-217` — act confidence loop (same metadata semantics).
- Files 11-15 above — descriptive mentions only (adapter design,
  supervisory layer, related-work positioning, eval report fields).

## 2. What "provenance" can mean here

The binary layer's provenance has a specific shape: the stored response
is COMPUTED from loop `t` (`binResponse r F h0 t`), so a canonical
constructor can pin "stored index = the loop that produced the stored
response" by `rfl`. Full-strength provenance would additionally make
mislabeled construction unrepresentable (private ctor / index-typed
structure) — named but deliberately not chosen even for binary.

For score, the value side is already canonical (`scoreOfDist`: value =
computed EV). The confidence side is an engine-reported quantity: in
the Lean model there is no object the confidence could be pinned
AGAINST — unless, as the exporter and the bridge test already do, the
confidence is derived from the per-loop readout `rd t (iter F t H0)`.
So "full provenance" for score is reachable only on the
readout-anchored path; the metadata decision is about everything else.

## 3. Alternatives

### A. Loop-indexed wrapper variant (structural `LoopResponse` mirror)

A `ScoreLoopResponse { loopIdx : Nat, response : ScoreResponse }` plus
canonical builder and a `gateScoreLoop` reading the wrapper.

- **Guaranteed:** index and response travel together; the gate reads
  the wrapper. **Not guaranteed:** anything the field does not already
  give — `gateScore` ALREADY reads the index from the structure, and a
  wrapper whose builder takes response and loop separately cannot pin
  conf-to-loop (the confidence is not computed from the loop inside
  the builder).
- **API impact:** new type + gate + wrong-loop/defers/payload theorems
  + `ScoreDecisionResult` counterpart + adapter mirror + schema `$defs`
  + export keys. All six `ResponseFor` branches untouched, but the
  score branch grows a second public shape (public-shape confusion
  with `gateScoreResult`, which already claims that title).
- **Guarantee gained over `loops_are_metadata`: none.** The metadata
  theorem still holds verbatim.

### B. Readout-anchored canonical constructor (true `binLoopResponse` mirror)

A builder of the form (v2 — repaired signature; v1's sketch omitted the
distribution parameter and mis-stated the rfl target):

```
-- cannot live in QTypes.lean without `import TypedDecision.Loop`
-- (no cycle: Loop does not import QTypes); or a new module importing both
def scoreLoopResponse (read : Readout) (F : Nat → Nat) (h0 : Nat) (t : Nat)
    (dist : List (Nat × Nat))
    (hvals : ∀ p ∈ dist, p.1 ≤ 100) (hsum : distSum dist = 100)
    (hc : read.f t (iter F t h0) ≤ 100) : ScoreResponse :=
  { value := expectedValue dist
    confidence := read.f t (iter F t h0)
    confidenceLoopIdx := t
    value_le_100 := expectedValue_le_100 dist hvals hsum
    conf_le_100 := hc }

theorem scoreLoopResponse_loopIdx … : (.confidenceLoopIdx) = t := rfl
theorem scoreLoopResponse_conf … :
    (.confidence) = read.f t (iter F t h0) := rfl   -- read.f, NOT the
                                                     -- exporter's rd instance
```

- **Guaranteed:** ON THE CANONICAL PATH, the recorded index and the
  stored confidence are both computed from the SAME loop `t` (proved,
  not asserted) — the exact compromise level the binary layer accepted
  (`binLoopResponse`). **Not guaranteed:** (i) mislabeling via raw
  `mk` stays representable (raw ctor public, as in binary); (ii) the
  ENGINE's true source loop — a constant readout pairs any confidence
  with any `t`, and the Python adapter CANNOT mirror the builder
  (`_build_score` receives the confidence as supplied; production
  engines do not expose a per-loop readout function), so the proved
  path exists only in the Lean/exporter toy world; (iii) the value's
  origin (still dist-computed, orthogonal).
- **Adoption is narrow:** the exporter's main score block cannot be
  rebuilt through this builder at all — its `score_value` is the raw
  `rd 2` readout, not an EV of any distribution, so "frozen values
  identical via the builder" (v1's claim) is INFEASIBLE for that
  block. The builder would be usable only in spots already going
  through `scoreOfDist` (`score_gate_updated`). Outside the exporter,
  it has zero callers.
- **API impact:** ~20-30 lines in a new or extended module; core
  `ScoreResponse`, `gateScore`, `ResponseFor`, adapter, schema, frozen
  keys unchanged.
- **Guarantee gained over `loops_are_metadata`:** real but confined —
  proved conf↔loop construction on a path the production adapter
  cannot use.

### C. Status quo, documented (no new Lean API)

README + docstrings reference this spike's argument: the confidence is
an engine-reported quantity whose source loop is a data-level claim;
without modeling per-loop engine readouts for score, any index-typed
type would only re-package the annotation — and the modeling that WOULD
ground it (B) cannot be mirrored by the production adapter, so the
formal guarantee and the adapter reality would diverge.

- **Guarantee gained:** none (by design); the deferral becomes
  justified by argument instead of asserted.
- **Cost:** docs-only. **Optional hygiene (no new API):** the
  exporter's parallel literal `score_conf_loop := 5` can be replaced
  by projecting `.confidenceLoopIdx` from an explicitly constructed
  response — removing the transcription risk WITHOUT any new Lean
  declaration and with byte-identical frozen values; deferred to the
  next frozen round that happens for other reasons (no churn round of
  its own).

### D. Full-strength loop-indexed type (the ACTUALLY deferred design)

The design the original deferral named: mislabeling made
UNREPRESENTABLE — a private/controlled constructor (index-typed
structure or a proof-carrying field, e.g. `confidenceLoopIdx` packaged
with a proof that the confidence was produced at that loop).

- **Guaranteed:** mislabeled provenance unrepresentable, not just
  unproved — strictly stronger than A/B/C.
- **Cost — the reason it was deferred, now made explicit:** breaks the
  public constructor surface of `ScoreResponse` (every witness, the
  adapter's `build`, the schema samples, and the inline exporter
  literals construct raw); ripples through `ResponseFor` (`= rfl`
  dispatch theorems, `ResponseFor_inhabited`), the bridge export, the
  frozen keys, and the Python mirror validation; and the proof a
  proof-carrying field would demand does not EXIST for
  engine-reported confidences (there is no in-model object to prove
  against — the same gap as in B, but now load-bearing). The binary
  layer made the SAME choice (raw `LoopResponse.mk` public; the
  full-strength version named but not taken) — D for score only would
  make the two layers inconsistent in the opposite direction.
- **Guarantee/cost ratio:** worst of the four for this contract.

## 4. Recommendation

**C** — keep the metadata semantics, document the deferral with the
argument, and defer the exporter literal-hygiene item (no new API,
byte-identical) to the next frozen round.

Why not B (v1's recommendation, revised after the audit round):

1. B's proved conf↔loop construction cannot be mirrored by the
   production adapter (`_build_score` receives the confidence as
   supplied) — the contract would gain a formal guarantee that no
   real caller can exercise, while README would start claiming
   "proved provenance" for a path that is exporter-only. That is a
   documentation-honesty regression, not an upgrade.
2. B's adoption surface is one exporter case (`score_gate_updated`);
   the main score block is builder-infeasible (§3 B).
3. The asymmetry argument for B (v1: "fix the asymmetry for the price
   of two rfls") does not survive: implementing B for score only
   SHIFTS the asymmetry to binary+score vs act/tool, and act/tool
   scope expansion is explicitly out (issue non-goal). The asymmetry
   is better resolved by stating WHY it exists: binary responses are
   loop-derived IN the model (the bridge is loop-indexed by
   construction), score confidences are engine-reported — a grounded
   reason, not an accident to fix.

Why not A: no gained guarantee, real churn (§3 A). Why not D: the
strongest guarantee, but the proof it would demand does not exist for
engine-reported confidences, and its cost profile is exactly what the
original deferral declined — for binary too (§3 D).

C still satisfies the spike's "if do not implement" branch: README and
docstring deferral texts are updated to reference this spike (§5), so
the deferral is justified by argument rather than asserted.

## 5. Consequences (input for the follow-up work)

Since the recommendation is C, the follow-up is documentation + one
deferred hygiene candidate:

- README (provenance paragraph, ~line 66-70) and `QTypes.lean`
  docstrings (`loops_are_metadata`, `scoreOfDist`): reference this
  spike; state the grounded asymmetry (binary responses loop-derived
  in-model; score confidence engine-reported) and that full-strength
  (D) was evaluated and declined for the same reason as in the binary
  layer. Docs-only commit; no Lean/Python/frozen change; suite must
  stay green with zero declaration diffs.
- Exporter hygiene (deferred candidate, own issue or folded into the
  next frozen-touching iteration): replace the parallel literal
  `score_conf_loop := 5` with a projection from an explicitly
  constructed `ScoreResponse`; byte-identical frozen values, so no
  re-pin round and no sha change — but per the standing rule it rides
  an existing frozen round rather than triggering one.
- Axioms: no new declarations in C; the sweep surface is unchanged
  (relevant for the hygiene rule "zero sorryAx").
- Act/tool shadow: the same metadata semantics stays; the grounded
  asymmetry argument applies verbatim — recorded here so a future
  spike does not re-derive it.

## 6. Acceptance-criteria mapping (spike #36)

- Survey enumerates every occurrence — §1 (grep-verified; all 15
  matching files enumerated explicitly, counts per file; the contrast
  case `Loop.lean` is labeled as such).
- Each alternative states what is / is not guaranteed, no
  "independent" phrasing for merely separate quantities — §3 (A, B,
  C, D; §1 uses "separate quantity" wording throughout).
- Design note with a clear recommendation and trade-off — §4.
- AGY verdict appended — §7 (round 1: FIX-FIRST; P1s addressed in this
  revision). No implementation issue opened (recommendation is
  "do not implement").
- "Do not implement" branch — §5: README/docstring deferral updated to
  reference this spike (follow-up docs commit).

## 7. Independent judge review (AGY / Gemini via Antigravity, 2026-11-29)

**Round 1 verdict: FIX-FIRST** (5×P1, 4×P2, 3×P3), on note v1.
Disposition:

- P1-1 (B's sketch ill-formed: missing dist parameter; rfl theorem
  referencing the exporter's `rd` instead of `read.f`; unverified
  module placement/import-cycle risk) — fixed: §3 B gives the repaired
  signature, theorems reference `read.f`, §1 records the verified
  module topology.
- P1-2 (the actually-deferred full-strength design never evaluated; A
  a strawman) — fixed: new §3 D evaluates the full-strength
  loop-indexed/private-ctor design on its merits.
- P1-3 (frozen-rollout contradictions; main score block
  builder-infeasible since `score_value` is a raw `rd 2` readout) —
  fixed: §3 B states the infeasibility; §5 splits the exporter
  literal-hygiene (projection, no new API, byte-identical, rides an
  existing frozen round) from any new-API adoption.
- P1-4 (asymmetry argument collapses under act/tool scope constraint;
  B's guarantee weaker than claimed — adapter cannot mirror, constant
  readout pairs arbitrary conf with any t) — fixed: §4 re-evaluates
  and flips the recommendation B → C with the grounded-asymmetry
  argument.
- P1-5 (survey file count mismatch; glob left unexpanded; contrast
  files mixed into the count) — fixed: §1 enumerates all 15 files
  explicitly with per-file counts; `Loop.lean` labeled a contrast case.
- P2-1 (§4/§6 reconciliation of the README-update requirement) —
  fixed: the README/docstring update is now unconditional (§4, §5).
- P2-2 ("independent data" phrasing in §1) — fixed: "separate
  quantity, not functionally determined".
- P2-3 (Lean-Python parity) — adopted: it is now argument 1 for C.
- P2-4 (separate the exporter literal cleanup; defer to an existing
  frozen round) — adopted (§5).
- P3-1 (axioms sweep confirmation) — noted in §5. P3-2
  (`score_gate_updated` confidence source) — stated in §1. P3-3
  (naming risk of `scoreLoopResponse`) — moot under C, noted here.

The judge is advisory; the standing gates (lake build, full suite, CI)
were not exercised by this docs-only revision and were green on the
base commit (069800d, run for both jobs success).
