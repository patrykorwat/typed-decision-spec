# R6 — Multi-arm comparison + regression protocol (design note v2)

Issue: #48 ([R6] Multi-model comparison + regression protocol). Milestone: Real-model
evaluation (P1). Status: **v2, judge-audited** (Mistral Vibe FIX-FIRST verdict on v1:
2×P1 / 10×P2 / 7×P3 — all applied in this revision; see amendment history).

## 0. Motivation and validity argument

R3 measured one engine (Jev `jev-latest` → resolved `jev-1.14.0`) over the frozen
dataset `a53b0ba9…` (600 units, calib+test, committed run `run_r3-2026-12-03/`).
R4 added a per-arm calibration protocol; R5 added a paired supervisor evaluation.
R6 makes the protocol **reusable across arms**: run a second engine (or a second
revision of one engine) over the SAME frozen dataset, produce per-arm report cards
with the same metric set, and read cross-arm deltas as a regression view with
pre-registered flag rules.

Validity core: every comparison is **paired at the unit level** over one immutable
dataset. The dataset hash is re-asserted per arm; the join key is the R3 join key
(`case_id, sub_index, repeat_index`). No arm ever sees gold labels (gold-blind
capture, D-R3-1/2, reused verbatim).

**Probe result (2026-12-03 ~16:55 UTC, live, O1-style):** the second Jev alias
`jev-preview` resolves to the SAME revision `jev-1.14.0` as `jev-latest` (single
POST, echo `model: "jev-1.14.0"`; the `/v1/models` description confirms: "Most of
the time this is the same as jev-latest"). Therefore **two-revisions-of-one is
unavailable today**: an identical-revision rerun is a determinism probe, not a
regression arm. The committed protocol run will use the **two-engines shape**
(arm-A = Jev, arm-B = a different provider). The machinery stays shape-agnostic:
an arm is identified by its manifest engine block, and a future Jev revision
promoted past `jev-1.14.0` can be run as a revisions-shape arm with zero new code
(expected consequence of the CLI-parameterized runner — verified at that time, not
assumed: the promoting tick must demonstrate the revisions-shape run with the
unchanged CLI).

## 1. D-R6-1 — Arms and identity

- **arm-A** = the committed R3 run `conformance/eval_r3/run_r3-2026-12-03/`
  (Jev `jev-latest` → `jev-1.14.0`, 600/600 ok, zero rejections). **Reused
  VERBATIM** — never re-executed, never recomputed from raw by the comparison
  layer. The regression view is measured against the committed run; the time
  confound (arm-A captured ~2026-12-03 06:10 UTC, arm-B later) is disclosed in
  the report header, and every flag is interpreted as an **engine-or-time delta**
  (the confound is not removable inside R6; only a revisions-shape arm run later
  by the same clock would separate them).
- **arm-B** = a fresh run over the same frozen dataset behind a new capture
  driver (see D-R6-3). Provider **pinned BEFORE the first arm-B request**
  (TBD-PIN; the same discipline as the #49 arm-B fill — no run without a pin).
  Pre-registered pin constraints:
  - (c1) reachable from the existing harness path used by R3/R5 tooling;
  - (c2) decoding controls recorded; temperature 0 requested when the API
    supports it (preferred — pin preference, not hard requirement); if the
    harness cannot control temperature, the run manifest records
    `temperature_controlled: false` verbatim via the EXISTING `decoding` +
    `nondeterminism` engine-block fields (agy precedent, D-M3-3 v3) — no
    schema.json change;
  - (c3) a text LLM has **no native distributions** over the six contract shapes:
    confidence is **elicited self-reported** (pre-registered prompt asks for the
    option AND a 0–100 confidence in one JSON line), mapped into the EXISTING
    normalized-response confidence field (verified: committed R3 records carry
    `confidence`/`confidenceLoopIdx` in `normalized` — the elicited value maps
    without schema.json changes), with disclosed authorship in the engine
    block's EXISTING free-form `labeling` object (`authorship.arm_b`), and the
    arm is marked **not-eligible for gating** in every table (R1 rule — engines
    without distributions are never gated);
  - (c4) contamination disclosure duty: whatever the provider has seen is
    recorded in `authorship.arm_b` (model, harness, date); no claims of
    held-out purity beyond the dataset freeze itself.
- Candidates under consideration at v2 (final choice = TBD-PIN entry in this
  file's amendment history before the first request):
  raw Mistral API (`mistral-large-latest`, temperature-controllable, 1M ctx,
  helper-proven on ATX) — preferred on (c2); Gemini `gemini-4-hydrogen` via the
  agy harness (proven at scale as Labeler-2) — fallback, with (c2) disclosed as
  `temperature_controlled: false`. Disclosure note: Mistral Vibe is also the
  independent judge of design notes; using a Mistral model as a measured arm
  does not make it judge of its own numbers (the judge audits design coherence
  and closure diffs, never arm metrics), and the judge prompt for this issue
  will be arm-agnostic.

## 2. D-R6-2 — Same-frozen-dataset discipline

- `dataset_sha256 == a53b0ba9…` re-asserted from the committed manifest at every
  arm's run start (reuse of the R3 loader check; drift = loud refusal).
- Splits: calib+test only (600 units); dev NOT executed (D-R3-10, unchanged).
- Rendering: D-R3-2 prose verbatim, same instructions, same weighting of act
  cost distributions, same single-question envelope discipline (R1-D1).
- N=1 headline repeats (D-R3-11); same retry policy block. **Engine-level run
  reproducibility is claimed for NO arm** (N=1 headline already discloses this);
  determinism in R6 means the renderer (D-R6-7), never the engine.
- arm-B confidence elicitation template is pre-registered in this file's
  amendment history BEFORE the first arm-B request and committed as data next
  to the driver (gold-blind: no gold labels or gold-derived counts anywhere in
  the template).

## 3. D-R6-3 — Capture and manifest (engine-only delta, R1-D10)

- A new `BackendDriver` in `conformance/capture/capture.py` (engine-only change
  per R1-D10: a new engine edits the driver, never `schema.json` or the capture
  loop) implementing `render_request` (per-qtype question bodies + the elicited
  confidence wrapper) and `normalize` (parse the JSON line into the existing
  response shapes; non-conforming → `rejection`, never silent repair — R1
  policy; self-reported confidence outside [0,100] or non-integer → rejection).
- `run_eval.py` already parameterizes driver/base-url/api-key-env/model/revision
  (CLI verified 2026-12-03); the arm-B run is a CLI invocation with the new
  driver, not new runner code.
- Manifest: the existing engine block per arm; for arm-B the `revision` field
  records the API's resolved-identity echo when the API provides one, otherwise
  the pinned model string with the echo mechanism disclosed in the manifest
  (`revision_source: "echo" | "pinned-no-echo"`). Mixed-resolution refusal
  (compile_summary) is reused where an echo exists; when it does not, the
  refusal is structurally impossible and the manifest says so.
- arm-B raw outputs, attempts, latency, and usage land in `records.jsonl` with
  the same fields (usage completeness is a live-verified O3-style check before
  any token-cost axis is rendered).
- **Artifact-schema assertion (comparison-layer input contract):** the
  comparison layer consumes the committed `records.jsonl` + `run_manifest.json`
  DIRECTLY — per-unit join key (`case_id`, `sub_index`, `repeat_index`),
  `outcome`, `normalized`, `rejection`, and the engine block are stored per
  record (verified against the committed R3 run). Nothing is re-derived from
  `raw_text` by the comparison layer. If a future arm's artifacts lack any of
  these stored fields, the comparison layer refuses loudly rather than
  re-deriving.

## 4. D-R6-4 — Per-arm metric cards (same metric set, honest gaps)

- Each arm gets a report card built by the R3 `metrics.py`/`build_report.py`
  machinery **verbatim** (same taxonomy, same floors, same cost-axis rule,
  same two-reports convention). Where an arm cannot support a metric, the row
  renders `n/a (reason)` loudly — never a silent zero. **The n/a rendering is
  implemented ONLY in the eval_r6 layer** (a wrapper that post-processes the
  card output); `eval_r3` modules are untouched — the R3 committed card stays
  byte-identical (`--check` green) BY CONSTRUCTION, not by discipline:
  - confidence-dependent metrics (ECE, Brier, NLL, selective risk) on arm-B
    compute over **elicited** confidence with a per-table caption stating the
    elicitation (self-reported ≠ calibrated; in-sample for its own gate is
    irrelevant since arm-B is not gated);
  - gating rows: arm-B `not-eligible (no native distributions, R1 rule)`;
  - token-cost axis renders only if arm-B usage is complete (O3 check).
- Cards live in the committed cross-arm report directory.

## 5. D-R6-5 — Calibration per arm (R4 protocol reuse)

- R4 `select_thresholds.py` re-runs on **arm-B's calibration split** with the
  same pre-registered pins (r* = 1/20, δ = 1/10, fixed-sequence, same grid) and
  emits a per-arm config artifact. arm-B's score contract stays
  `not_selectable` if its elicited scores fail the same eligibility gates.
- **Calibration drift** = per-contract comparison table across arms: chosen τ,
  rule (certified / carried / fallback / not-selectable), n_τ. A
  **certification downgrade** (certified → anything else) is a pre-registered
  regression flag; τ moves without a downgrade are descriptive rows, not flags.
- **Shape disclosure (judge A1):** in the committed two-engines shape, F3/F4
  fire BY CONSTRUCTION (arm-B has no native distributions → its calibration
  rules are structurally weaker than any arm-A `certified` contract). F3/F4
  rows are therefore rendered as **`structural (expected in two-engines shape)`**
  rows — visible, counted, but NOT information-bearing flags. They become
  discriminating flags only for revisions-shape arms (same engine, same
  eligibility basis). A tooth asserts both directions (§8, tooth 9).

## 6. D-R6-6 — Cross-arm comparison and regression flags

- Unit join: exact key `(case_id, sub_index, repeat_index)`; both arms must
  cover the same 600 units; missing/duplicate keys = loud refusal.
- **Decided-set rule for paired deltas (judge B2):** the paired correctness
  delta per contract is computed on the **intersection of the two arms' decided
  sets** (units decided by BOTH arms — the only set where both arms have a
  binary outcome). Units decided by exactly one arm are never silently dropped:
  each asymmetry (decided-A-only / decided-B-only, with reasons) is counted and
  rendered as an explicit accounting row beside the delta.
- Pre-registered delta statistics, exact integer arithmetic house style:
  - **paired per-unit binary deltas**: exact McNemar on discordant pairs with
    an exact binomial two-sided p, reusing the exact-rational binomial
    machinery from R4 `certify.py` (no floats, no normal approximations);
  - **interval (judge B1 — re-specified):** the paired delta is reported as
    exact counts; its uncertainty interval is an exact **Clopper–Pearson
    interval on the discordant-pair proportion `b/(b+c)`** (b = pairs where
    arm-A is correct and arm-B wrong, c = the converse; CP is a single-proportion
    method and is applied to that proportion, labeled as such in the report) —
    NOT an interval "on the delta", which no exact single-proportion method
    provides for dependent proportions;
  - **invalid-output-rate delta**: same discordant-pair construction on
    (invalid, ok) membership per unit, on the same intersection rule;
  - **calibration drift**: the D-R6-5 table (deltas reported exactly).
- **Rejection vs invalid reconciliation (judge B3):** taxonomy-`invalid`
  (parsed-but-non-conforming) and request-level `rejection` (normalize refused)
  are DISTINCT events and never merged. The invalid-rate delta (F2) counts
  taxonomy-invalid membership only; per-contract rejection counts render as
  their own comparison-table rows. Completeness rule (reused D-R3-16): every
  unit yields a stored record (outcome ok, or a rejection/attempt-exhausted
  record per the retry policy) — a unit with NO record = partial run = the run
  is not committable. **No abort threshold is pre-registered on rejection
  counts** — rejections are loud data, not failures; the arm commits when
  complete (600/600 records), whatever the rejection count, with the counts
  rendered.
- **Partial-run / provider-failure policy (judge B4):** recovery = the R3
  idempotent per-unit resume (same `(case_id, sub_index, repeat_index)` key;
  a re-invocation completes the missing units only). Only COMPLETE runs
  (600/600 stored records, dataset hash re-asserted) are committed to
  `conformance/eval_r6/`; partial runs stay in the scratch run directory until
  complete. arm-A is never re-run and never needs recovery.
- **Regression flag rules (pre-registered; a flag is a row in the report, not a
  CI verdict).** Harmful-direction sign convention (judge A2): for accuracy,
  harmful = arm-B strictly worse on the discordant set (b > c); for the invalid
  rate, harmful = arm-B invalid > arm-A invalid. Flag arm-B relative to arm-A
  when:
  - (F1) a paired accuracy delta's exact two-sided p < 0.05 in the harmful
    direction on any contract, or
  - (F2) the invalid-output rate increases with exact p < 0.05, or
  - (F3) any calibration certification downgrades (D-R6-5) — rendered
    `structural (expected in two-engines shape)` per D-R6-5, or
  - (F4) any contract loses gating eligibility that arm-A had — same
    structural rendering.
  **Multiplicity control (judge A2):** the F1+F2 tests form ONE pre-registered
  family per report; raw exact p-values are adjusted by Holm–Bonferron over the
  family size (exact Fraction arithmetic — ordering + multiplication only), and
  flags fire on the ADJUSTED p. The number of tests in the family is printed
  with the adjustment. Every flag row carries the counts it was computed from.
- **Cross-arm comparison table per QType**: all metric rows per arm side by
  side with the deltas column; missing rows `n/a (reason)`; no marketing —
  versions, numbers, assumptions only (scope requirement).

## 7. D-R6-7 — Report, artifacts, determinism

- `conformance/eval_r6/build_comparison_report.py`: deterministic renderer,
  `--check` byte-identical **regeneration from the committed arm artifacts**
  (records, manifests, configs) — this is renderer determinism and is
  satisfiable for ANY arm regardless of engine temperature (the renderer never
  calls the engine; judge B5/C1 resolved: no conflict between
  `temperature_controlled: false` and `--check`). Engine-level reproducibility
  is not claimed (D-R6-2). Committed example report under
  `docs/reports/r6-comparison-<date>/` pinned **in-suite** (drift breaks CI,
  the R3/R4/R5 pattern). Provenance: sha256 of harness modules + both run
  manifests + both arm configs + dataset hash.
- Per-arm raw artifacts (records, manifests, configs) committed next to the R3
  pattern (`conformance/eval_r6/run_<arm>-<date>/`).

## 8. D-R6-8 — Teeth (test plan)

1. Known-answer delta fixtures: discordant-pair counts, exact p and CP interval
   on the discordant proportion for hand-checked 2×2 tables (including the
   all-discordant and all-concordant degenerate cases, and the zero-discordant
   case where the test is undefined → loud `n/a`, never p = 1 silently).
2. Tautology guards: delta math tested against independently computed
   expectations — the independence is tooth 1's hand-checked tables (fixture
   2×2 counts are derived by hand first, the code must reproduce them), never
   fixture-vs-fixture (judge E2: linkage kept explicit).
3. Join discipline: missing unit, duplicate unit, split mismatch → refusals.
4. Dataset-drift refusal at both arm runners and the comparison layer.
5. arm-B normalize battery: rejection (not repair) for out-of-range,
   non-integer, missing confidence, non-conforming option.
6. Gating-eligibility column: distribution-less arm never renders eligible
   (invariant guard — labeled as a guard, not counted among the
   discriminating teeth; judge E3).
7. Committed-report reproduction tooth (`--check` in-suite), PAIRED with a
   known-answer report fixture (a deterministically wrong renderer must not
   pass; judge E4).
8. Determinism battery: byte-identical rebuild in a fresh interpreter.
9. Flag-discrimination tooth (judge A1/E1): (a) a no-delta fixture (arm-B
   outcomes identical to arm-A, identical calibration rules) produces ZERO
   flags of any kind; (b) a two-engines-shape fixture (arm-B
   distribution-less, arm-A with a `certified` contract) produces F3/F4 as
   `structural (expected)` rows and they are NOT counted as information-bearing
   flags.
10. Artifact-input tooth (judge D1): the comparison layer refuses a run whose
    records lack any stored per-unit field it consumes (join key / outcome /
    normalized / rejection) — loud refusal, never re-derivation from raw.
11. Pre-registration tooth (judge F2): the comparison layer refuses to run when
    the amendment history lacks the TBD-PIN / TBD-TEMPLATE fills (presence
    checked, not convention).

## 9. D-R6-9 — Scope guards

- Zero changes to Lean modules, frozen vectors, adapter contracts, or the
  dataset (the R5 D-R5-10 discipline continues) — AND zero changes to
  `eval_r3`/`eval_r4`/`eval_r5` modules (D-R6-4 n/a rendering lives in
  eval_r6 only; judge B6/F1).
- R5 paired-supervisor evaluation per engine stays **optional** (AC: "R5
  optional per engine") — out of the committed scope of the first R6 slice;
  the protocol records where it would attach.
- Dev split stays unexecuted. arm-A is never re-run inside R6.
- The comparison layer never edits arm artifacts; it reads them.

## 10. Open items

- **TBD-PIN: arm-B provider** — FILLED 2026-12-03 (amendment history below,
  before the first arm-B request): raw Mistral API, `mistral-large-latest`,
  temperature 0 requested (probe-verified), `revision_source: pinned-no-echo`.
- **TBD-TEMPLATE: arm-B confidence-elicitation wrapper** — FILLED 2026-12-03;
  committed as data at `conformance/capture/arm_b_elicitation.json` (the
  driver renders the wrapper FROM the committed template; a tooth asserts
  driver/template identity). Gold-blind.
- Budget estimate for the arm-B run — RECORDED at pin time (amendment history
  below; ~420k input / ≤400k output token upper bound over 600 units).

## Amendment history (append-only)

- 2026-12-03 — v1 drafted (pre-judge). Probe recorded: `jev-preview` →
  `jev-1.14.0` (same revision, live echo) — two-revisions shape unavailable;
  committed run = two-engines shape.
- 2026-12-03 — v2: judge Mistral Vibe FIX-FIRST (2×P1 / 10×P2 / 7×P3), ALL
  applied: B1/P1 interval re-specified (exact CP on the discordant proportion
  `b/(b+c)`, labeled; delta = exact counts); B2/P1 decided-set rule
  pre-registered (intersection + explicit asymmetry accounting rows); B3/P2
  rejection vs invalid reconciled (distinct events; invalid-rate delta =
  taxonomy-invalid only; completeness rule; no abort threshold — loud counts);
  B4/P2 partial-run policy (idempotent resume; only complete runs committed);
  B5+C1/P2 determinism scoped to the renderer (satisfiable at any engine
  temperature); B6+F1/P2 n/a rendering confined to eval_r6 (R3/R4/R5 modules
  untouched by construction); A1+E1/P2 F3/F4 relabeled
  `structural (expected in two-engines shape)` + tooth 9 (both directions);
  A2/P2 Holm–Bonferron over the F1+F2 family (exact Fractions) + harmful-direction
  sign convention pre-registered; A3/P3 flags interpreted as engine-or-time
  deltas; C2/P3 zero-new-code reworded as a verified-then assertion; D1/P2
  artifact-input contract asserted from the committed run + tooth 10; D2/P3
  elicited-confidence mapping confirmed against the existing normalized schema
  fields (confidence/confidenceLoopIdx) and authorship in the engine block's
  free-form `labeling` object — schema.json untouched; E2/P3 tooth-2
  independence linked to tooth 1; E4/P3 tooth 7 paired with a known-answer
  report fixture; F2/P3 pre-registration presence = CI-checkable (tooth 11);
  E3/P3 tooth 6 labeled an invariant guard. Do-not-touch list from the judge
  adopted verbatim: dataset-hash re-assertion + gold-blind capture; engine-only
  delta discipline; arm-A reused verbatim; R1 gating rule; exact arithmetic;
  deterministic `--check` + in-suite pins; pre-registration before first
  request; scope guard.
- 2026-12-03 — **TBD-PIN FILL (before the first arm-B request)**: arm-B =
  **raw Mistral API**, `https://api.mistral.ai/v1/chat/completions`, model
  `mistral-large-latest` — chosen on (c2): temperature 0 REQUESTED and
  accepted live (pin probe 2026-12-03: HTTP 200, `finish_reason: stop`,
  single minimal request with `temperature: 0, top_p: 1`; the response
  `model` field echoes the alias verbatim — NO dated revision is disclosed
  by the API, so `revision_source: "pinned-no-echo"`; the mixed-resolution
  refusal is structurally vacuous for this arm and the run manifest
  discloses that). Harness: the existing Python capture harness — a new
  `mistral` `BackendDriver` in `conformance/capture/capture.py` driven by
  the UNCHANGED `run_eval.py` CLI (`--driver mistral --base-url
  https://api.mistral.ai/v1/chat/completions --api-key-env MISTRAL_API_KEY
  --provider mistral --model mistral-large-latest`); key from ATX
  `~/.config/mistral/key`, exported as `MISTRAL_API_KEY` (never argv,
  never printed). Decoding pinned: `{"temperature": 0, "top_p": 1,
  "max_tokens": 2048}` — max_tokens sized for the model's thinking blocks
  (probe evidence: `content` arrives as a LIST of typed blocks with a
  thinking block even on trivial probes; the elicited JSON line is read
  from the LAST non-empty `type: "text"` block). Usage-block keys are
  live-verified `prompt_tokens` / `completion_tokens` (NOT Jev's
  `input_tokens`/`output_tokens`) — the arm-B O3-style completeness check
  reads THOSE keys; the driver stores the block VERBATIM. Authorship
  disclosure (`authorship.arm_b`, rides in the engine block's free-form
  `labeling` object at run time): model `mistral-large-latest` via the raw
  Mistral API; harness = capture driver `mistral` v1 (the pin commit);
  date 2026-12-03; `temperature_controlled: true` (temperature 0
  requested); contamination (c4): public web-scale training data assumed —
  no held-out purity claim beyond the dataset freeze itself. Disclosure
  note (unchanged from v2): Mistral Vibe stays the independent judge of
  design coherence and closure diffs; a Mistral model as a measured arm is
  not the judge of its own numbers; the closure judge prompt for this
  issue is arm-agnostic.
- 2026-12-03 — **TBD-TEMPLATE FILL (same pin commit; committed as data at
  `conformance/capture/arm_b_elicitation.json`)**: the elicitation wrapper
  (appended by the driver after the question's instructions; gold-blind —
  no gold labels or gold-derived counts anywhere) asks for ONE JSON line:
  `{"answer": <selected option verbatim>, "confidence": <integer 0-100>}`,
  and the driver prepends a structural `Declared options:` line (the
  vocabulary is structural, never parsed from prose — D-R3-2 discipline;
  score uses a 0-INDEXED level legend, the Jev off-by-one convention).
  Mapping of the elicited pair (answer, confidence) — the confidence is
  ALREADY on the 0–100 mirror scale, no ×100 rescaling:
  (a) **noul / multi per-label sub-requests**: the confidence is read as
  the model's P(chosen option correct) and maps to the binary distribution
  over the declared YES/NO pair (answer YES → probs [c, 100−c]; answer NO
  → probs [100−c, c]); a self-report with c < 50 is INCOHERENT (the model
  asserts an option it rates below chance) → rejection
  `incoherent_self_report`, never repaired — the unit re-enters the retry
  policy and lands as a rejection record (loud data). For every decided
  unit the normalized confidence equals the elicited c (conf =
  max(probs), computed-never-supplied unchanged); (b) **act**: the
  elicited answer does NOT select the action — the adapter computes the
  selection from the case's exact cost distributions (act semantics
  unchanged; engine output informs only the confidence); the elicited
  answer is validated against the declared actions (out-of-vocabulary =
  rejection) but does not drive the selection and is not carried in the
  normalized shape (the raw line stays in `raw_text`); the elicited
  confidence IS the response's confidence (`confidenceLoopIdx` 0, trusted
  capture metadata); costDists come from the case (problem data),
  construction identical to the Jev driver; (c) **tool**: the elicited
  answer IS the selected next step (vocabulary membership validated —
  out-of-vocabulary = rejection, `sel_mem` unchanged); the elicited
  confidence IS the response's confidence; (d) **score**: the elicited
  answer is the 0-indexed level; the dist is the one-hot
  `[[value_chosen, 100]]` (the arm asserts its level categorically; the
  value is the EV floor of that dist); the elicited confidence IS the
  response's confidence; (e) **choice**: NOT elicited-eligible (a k>2
  categorical without a distribution protocol) → rejection
  `no_usable_distribution` with a loud reason; the frozen calib+test
  dataset contains zero choice units (noul 280 + act 160 + tool 160), so
  this never fires in the committed run. Driver-side rejection battery
  (never repair): missing answer, answer outside the declared vocabulary,
  missing confidence, boolean or non-integer confidence, out-of-range
  confidence (<0 or >100), no JSON object line in the response text,
  empty choices/message/content; a non-JSON API body stays
  transport-malformed upstream.
- 2026-12-03 — **Budget estimate at pin time** (from the committed arm-A
  run's usage blocks, 600/600 records with complete usage, same frozen
  prompts): input ≈ 343k tokens (mean 572/unit) + elicitation-wrapper
  overhead ≈ 75k (≈125 tokens × 600) → input ≤ ~420k; output ≤ ~400k UPPER
  BOUND (thinking blocks 300–650 tokens per call dominate; the elicited
  JSON line is ≤ ~20 tokens; arm-A's output mean 46/unit is NOT
  representative for this arm). Total ≤ ~0.9M tokens for the 600-unit
  calib+test run, N=1; retry-policy re-adds only transport retries, never
  additional units.
