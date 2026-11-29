# Score provenance spike: full loop-indexed provenance for `ScoreResponse`

**Status:** design note (spike #36 — no contract code in this ticket).
**Scope of the decision under evaluation:** the recorded deferral of full
provenance for `ScoreResponse.confidenceLoopIdx` (README "Question-type
scope" / score section; `loops_are_metadata` in `TypedDecision/QTypes.lean`).

## 1. Survey (verified by grep over the whole tree, 2026-11-29)

Every place `confidenceLoopIdx` (or its serialized forms `conf_loop` /
`confidence_loop`) appears:

### Lean (`TypedDecision/`)

- `QTypes.lean:324-329` — `ScoreResponse` structure: `confidenceLoopIdx :
  Nat` is a PLAIN field (no proof argument, no controlled constructor).
- `QTypes.lean:332-349` — witnesses `score85of55` (loop 2) / `score30of55`
  (loop 5) with `rfl` theorems `score85of55_loop` / `score30of55_loop`.
  Note these prove only what the LITERAL records, not where the
  confidence came from.
- `QTypes.lean:370-373` — `same_conf_diff_loop`: the loop index is
  independent data (two witnesses, same confidence, different loops).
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
  act/tool shadow — recorded in §6.
- `QTypes.lean:1189` — `ResponseFor QType.score = ScoreResponse := rfl`
  (a renamed score type would ripple through the family and its
  inhabited theorems).
- `Loop.lean:328-352` — the CONTRAST case: `LoopResponse` + canonical
  constructor `binLoopResponse` with `rfl` provenance theorems
  (`binLoopResponse_loopIdx`, `binLoopResponse_response`) — provenance
  is guaranteed on the canonical path because the stored RESPONSE is
  COMPUTED from the loop (`binResponse r F h0 t`).

### Python adapter (`conformance/adapter.py`)

- `ScoreResponse` dataclass with `confidenceLoopIdx: int` (~line 236);
  strict-int validation (`type(x) is int`).
- `_build_score` (~450-462): the value is COMPUTED from the
  distribution (mirror of `scoreOfDist`); the loop and the confidence
  are TAKEN FROM `engine_output` as supplied — the adapter does not
  (and cannot) re-derive the confidence's source loop.
- `decide_score` / `decide_score_result` (~777-815): mirror `gateScore`
  / `gateScoreResult` — pairing checked (`calib_loop !=
  response.confidenceLoopIdx` → abstain), result carries both indices.

### Export / frozen / mirror

- `conformance/ExportVectors.lean:204-247` — the score block constructs
  responses INLINE: `confidence := rd 5 (iter F 5 H0)` together with
  `confidenceLoopIdx := 5` (lines 208/212). The conf↔loop pairing in
  the frozen JSON is true by CONSTRUCTION of this literal, but the
  "5" in `score_conf_loop` (line 209) is a literal, not a projection
  of a named constructed response. The `score_gate_updated` case does
  go through `scoreOfDist` (lines 242-244).
  The readout itself (`rd t h = (W·h + R·t) % 100`, line 61) carries a
  per-loop member `R·t` — so `rd t (iter F t H0)` is genuinely a
  function OF THE LOOP, the same shape the binary layer pins.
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
- `docs/phase-b-adapter-design.md`, `docs/supervisory-layer-design.md`,
  `docs/related-work.md`, `docs/reports/eval-selective-risk-*` —
  descriptive mentions only (adapter design, supervisory layer,
  related-work positioning, eval report fields).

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
  wrapper whose builder takes `(r, loopIdx)` separately cannot pin
  conf-to-loop (the confidence is not computed from the loop inside
  the builder).
- **API impact:** new type + gate + wrong-loop/defers/payload theorems
  + `ScoreDecisionResult` counterpart + adapter mirror + schema `$defs`
  + export keys. All six `ResponseFor` branches untouched, but the
  score branch grows a second public shape (public-shape confusion
  with `gateScoreResult`, which already claims that title).
- **Proof obligations:** ~2 `rfl` theorems of wrapper mechanics only.
- **Guarantee gained over `loops_are_metadata`: none.** The metadata
  theorem still holds verbatim.

### B. Readout-anchored canonical constructor (true `binLoopResponse` mirror)

`def scoreLoopResponse (r : Readout) (F : Nat → Nat) (h0 : Nat)
(t : Nat) (hvals) (hsum) (hc) : ScoreResponse` with
`confidence := r.f t (iter F t h0)` and `confidenceLoopIdx := t`, plus
`rfl` theorems `scoreLoopResponse_loopIdx : ….confidenceLoopIdx = t`
and `scoreLoopResponse_conf : ….confidence = rd t (iter F t h0)` —
the exact pattern of `binLoopResponse`/`binLoopResponse_loopIdx`/
`_response`.

- **Guaranteed:** ON THE CANONICAL PATH, the recorded index IS the
  loop whose readout produced the confidence (proved, not asserted);
  composes with `scoreOfDist` for the value side. The exporter can
  construct through the builder, so `score_conf_loop` in the frozen
  JSON becomes a projection of a named constructed response instead
  of a parallel literal (values identical — frozen bytes unchanged).
- **Not guaranteed:** mislabeling via raw `mk` stays representable
  (same compromise as binary — the full-strength version stays
  deferred, consistently); production engines whose confidence is not
  the raw readout cannot use the canonical path without changing
  semantics (their responses keep the metadata semantics).
- **API impact:** ~15-25 lines in `QTypes.lean`; `ScoreResponse`,
  `gateScore`, `ResponseFor`, adapter, schema, frozen keys ALL
  unchanged. Optionally rewire the exporter's inline score literals
  through the builder (no frozen drift; `score_conf_loop` then
  computed).
- **Proof obligations:** two `rfl` theorems; the `hc` bound hypothesis
  mirrors `scoreOfDist`'s existing certificate style.
- **Guarantee gained over `loops_are_metadata`:** the metadata theorem
  remains TRUE (raw `mk` is public) but the honest call site now has a
  PROVED-provenance construction path — parity with the binary layer's
  accepted compromise.

### C. Status quo, documented more loudly (no code)

README + docstrings reference this spike's argument: the confidence is
an engine-reported quantity whose source loop is a data-level claim;
without modeling per-loop engine readouts for score, any index-typed
type would only re-package the annotation.

- **Guarantee gained:** none (by design); the deferral becomes
  justified by argument instead of asserted.
- **Cost:** docs-only. **Risk:** the asymmetry with the binary layer
  stays implicit for the next reader (the binary layer HAS a proved
  canonical path; score would not).

## 4. Recommendation

**B**, with C folded in (the README text is updated either way — that
part is required by the spike's acceptance criteria regardless of the
choice).

Reasoning, in order of weight:

1. The gate already reads the index from the structure
   (`gateScore`), and the RESULT shape already carries both indices
   (`gateScoreResult`). Alternative A adds a wrapper + a second public
   gate shape without adding any guarantee the field does not already
   deliver — churn with no teeth.
2. B is the missing half of the score contract's own pattern: the
   value side already has a canonical path (`scoreOfDist`); B gives
   the confidence side the same parity the binary layer accepted
   (`binLoopResponse`). Cost is a few dozen lines with zero API break
   and zero frozen drift.
3. Full-strength provenance (private ctor / index-typed) stays
   deferred for BOTH layers — the decision that was actually deferred
   at review time is unchanged; what B removes is the "not even the
   canonical path proves anything" gap.

**Not recommended:** A (no gained guarantee, real churn), C alone
(the asymmetry argument then has to be defended in prose forever
instead of being fixed for the price of two `rfl`s).

## 5. Consequences if implemented (input for the follow-up issue)

- New declarations: `scoreLoopResponse` + 2 provenance theorems
  (+ optional demo witness); axioms sweep unchanged.
- Exporter: score block constructs via the builder; frozen values
  identical; canonical re-pin procedure (assert no-drift, no new keys,
  sha unchanged) — one frozen round per the standing rule.
- README: provenance paragraph updated — "metadata by default, proved
  provenance on the readout-anchored canonical path (`scoreLoopResponse`),
  mirroring `binLoopResponse`; full-strength deferred for both layers".
- Act/tool shadow: the identical pattern applies (`confidenceLoopIdx`
  in `ActResponse`/`ToolResponse`); deliberately OUT of the follow-up
  scope — record as a separate deferred item rather than expanding the
  first implementation.

## 6. Acceptance-criteria mapping (spike #36)

- Survey enumerates every occurrence — §1 (grep-verified: 15 files,
  listed per layer).
- Each alternative states what is / is not guaranteed, no
  "independent" phrasing for merely separate quantities — §3.
- Design note with a clear recommendation and trade-off — §4.
- AGY verdict appended — pending (this note goes to the judge BEFORE
  any implementation issue is opened).
- If "implement": follow-up issue(s) with this note as spec — §5 is
  the seed; if "do not implement": README/docstring deferral updated
  to reference this spike.
