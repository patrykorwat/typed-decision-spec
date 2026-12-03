# R3 design: real-model evaluation runner + per-QType metrics + two-reports convention

Issue: #45 ([R3], milestone 8). Status: DESIGN, judge-audited 2026-12-03
(Mistral Vibe: FIX-FIRST — 1×P1 / 4×P2 / 3×P3; ALL findings applied to this
revision: no-distribution outputs stay decided with a flag, dev-split policy
unified, normative renderer field mapping added, reproducibility criterion split
into report-vs-runner, cost denominator pinned, noul ECE binning over [50,100],
headline floor pinned at 30, per-label Brier + join key + manifest counts
published). No Lean, frozen-vector, adapter-contract
or dataset-content changes in this layer.

## 0. Summary and positioning

R1 (#43) produced the capture layer: gold-blind real-model runs recorded as
append-only JSONL records with exact raw bytes, attempts, latency and a
normalization path into the adapter's engine-output shapes. R2 (#44/#54) produced
the frozen evaluation dataset (650 cases, `dataset_sha256 a53b0ba9…`,
`freeze_state: frozen`, scope_types `act | tool | noul`, splits dev 50 / calib 200 /
test 400). R3 turns both into NUMBERS: one runner executes the pinned dataset
through the pinned engine, and a metrics layer reports what each contract actually
owes — never a uniform "accuracy".

The runner is deliberately the SAME machinery #49 (four-arm value comparison) will
reuse: arms A/B/B'/C differ in what wraps the model output, but the capture-record
production line (render → request → raw bytes → normalize → adapter) is shared.

## 1. Inputs and pins (nothing new is invented)

| Input | Pin | Source |
|---|---|---|
| Dataset | frozen manifest, `dataset_sha256 a53b0ba9…`, splits by `mapping_table.json` | `conformance/dataset/` |
| Engine | Jev via `conformance/capture/capture.py` (`JevDriver`); alias request + per-response echo pin + run-level mixed-resolution refusal (R1-D1 rev 2) | R1 capture layer |
| Adapter (honest call sites) | `conformance/adapter.py` `build()` / `decide*()` — mirrors of the Lean contracts | Phase B |
| Normalization policy | R1-D4 rev 2: conf = max(scaled probs), computed never supplied; exact 0.0 levels accepted with `normalization_notes` | R1 |
| Gold labels | case files' `gold` / `gold_action` (frozen with the dataset) | R2 |

**D-R3-1 (gold-blind production line).** The runner never reads `gold` /
`gold_action`. It iterates case ids from the manifest, renders requests, executes,
and appends capture records (same record schema family as R1). Gold labels are
joined ONLY inside the metrics module, which reads records + cases afterwards.
This keeps the R1 property that a buggy metric can be recomputed from stored raw
outputs without re-running the engine.

**D-R3-2 (dataset → fixture renderer, structural only).** The R2 case files and
the R1 fixture shape differ (act cases carry `prompt` prose + structural
`actions`; the Jev driver wants `{question: {type, instructions, criteria}}`).
The runner adds a deterministic renderer that builds the fixture from STRUCTURAL
fields only; the case's authored `prompt`/`question` prose is rendered VERBATIM
as `instructions` (it is gold-independent task text — the act prompt states the
selection rule and cost table, not the gold action), while the option VOCABULARY
is taken structurally, never parsed from prose. Normative field mapping:

| Case field (R2) | Fixture field (Jev) | QTypes |
|---|---|---|
| `prompt` (verbatim) | `instructions` | act, tool |
| `actions[*].name` (structural list) | `criteria` = `{name: name}` | act |
| `vocabulary` (structural list) | `criteria` = `{name: name}` | tool |
| `excerpt_path` source file bytes (verbatim; hash already pinned by the dataset) + `"\n\n"` + `question` | `instructions` | noul |
| `type` derived from `qtype` | `type` | all |

choice/score/multi have no R2 instances; their mapping (declared
`options`/`labels` → `criteria`, authored text → `instructions`) follows the same
rule and is exercised only by fixtures until such a dataset exists. Rendered
fixtures are hashed per case (`input_fixture_hash` in the record, as R1 already
does); the report carries the hash set so a silent re-render drift trips.

## 2. Architecture (three modules, one direction of data flow)

```
runner (gold-blind)          metrics (reads golds)         report (deterministic)
conformance/eval_r3/         conformance/eval_r3/          conformance/eval_r3/
  run_eval.py                  metrics.py                    build_report.py
  renders + executes           joins records <-> golds       regenerates the report
  appends records.jsonl        computes per-QType metrics    from records + manifest
```

- **run_eval.py**: manifest-driven loop; reuse `capture.py` primitives
  (`JevDriver`, `execute_request`, `normalize`, `make_record`,
  `check_record_invariant`, `compile_summary`) — no parallel capture
  implementation. Resumable and idempotent per (case, sub_index, repeat_index)
  like the labeler2 runner; a re-run skips already-recorded units. Records live in
  `conformance/eval_r3/run_<id>/records.jsonl` (committed with the report).
- **metrics.py**: pure functions over (records, cases, manifest). No I/O beyond
  reading; no network; no clock. Join key = `(case_id, sub_index, repeat_index)`
  (the record's unit identity; golds live on the case keyed by `case_id`). Every
  metric returns counts + denominators, not
  bare floats — the report prints derived quantities, the JSON keeps the counts
  (traceability, see §5).
- **build_report.py**: renders `docs/reports/r3-eval-<date>/{report.md,summary.json}`
  deterministically from committed records (byte-identical regeneration; the run
  date lives in the directory name and manifest block, not in the metric code
  paths).

## 3. Metrics (per QType, exactly as #45 scopes them)

The metrics module implements the full table below. The PINNED dataset has
`scope_types = {act, tool, noul}` — choice/score/multi rows are implemented and
unit-tested against synthetic fixtures (so #49 arms and future datasets can use
them), but the committed R3 example report covers only the three dataset types.
This is stated in the report, not hidden.

| Type | Contract metrics | Shared (all types) |
|---|---|---|
| choice | accuracy, Brier, NLL, ECE | invalid rate, abstention rate, latency p50/p95, cost/decision, retries/timeouts |
| noul | accuracy, Brier, NLL, ECE | (same) |
| multi | macro-F1, per-label recall, Brier | (same) |
| score | MAE, RMSE, bias | (same) |
| act | selection accuracy AND cost regret = exactCostNum(selected) − min exactCostNum | (same) |
| tool | selection accuracy AND next-step error (wrong next action for the goal — distinct from whether an invocation would succeed) | (same) |

Metric definitions pre-registered here:

- **D-R3-3 (ECE).** Confidence-ECE over the gate's own quantity. Multi-class
  types (choice; multi per label): bins = 10 equal-width over [0,100] on the
  integer scale. Binary noul: conf = max(p, 100−p) ∈ [50,100] (the same quantity
  the gate consumes), so noul uses 5 equal-width bins over [50,100] — bins 0–50
  are structurally unreachable and are not printed as empty rows. Bins are
  half-open [lo, hi) with the FINAL edge inclusive (100 falls in the last bin).
  ECE = Σ_b (n_b/N)·|acc_b − conf_b| computed in exact integer arithmetic where
  possible and reported with per-bin counts (a bin table, not a bare number).
- **D-R3-4 (NLL with a zero policy, no silent clamp).** Probs live on the
  integer scale-100 mirror; p(gold) = 0 is possible (R1-D4 rev 2 accepts exact
  0.0). NLL is reported ONLY over cases with p(gold) > 0, and the count of
  zero-probability-on-gold cases ("hard failures") is reported separately and
  prominently. No epsilon clamp — a clamped +log(1e-12) would fabricate a finite
  number for the most informative event.
- **D-R3-5 (Brier).** Multi-class Brier over the normalized (scale-100) probs of
  the declared options, /100² per term, summed; for noul the two-class form; for
  multi the PER-LABEL Brier (mean over labels of the two-class form on that
  label's sub-record), reported with the label list so per-label values stay
  recoverable.
- **D-R3-6 (act cost regret units).** Regret is computed on the contract's own
  quantity: exactCostNum = Σ cost·weight (integer), regret =
  exactCostNum(selected) − min_i exactCostNum(i), reported in exact hundredths
  (i.e. /100 shown alongside). Selection itself comes from the adapter's act
  call site, never re-argmin'ed in the metrics layer; ties → first-declared is
  the adapter's obligation, and the metrics layer ASSERTS it as a sanity tooth on
  the adapter output rather than reimplementing it.
- **D-R3-7 (tool next-step error).** For tool cases the gold names the correct
  next tool. Next-step error = selected ∉ declared vocabulary (unlisted tool —
  the agent's next step is undefined) OR selected ≠ gold (wrong next step).
  Reported split into those two classes; "invocation would succeed" is NOT
  measured (no executor in R3 — sandbox execution belongs to #49's arms).
- **D-R3-8 (abstention/invalid taxonomy, never merged).** Three disjoint
  outcomes per unit, from the honest call sites only:
  1. `invalid` — normalization rejection (capture `outcome != "ok"`);
  2. `abstained` — adapter `decide*` returned none (gate deferral at the pinned
     τ, wrong-loop, or below-threshold);
  3. `decided` — adapter returned a decision; all contract metrics are computed
     on decided units, and the decided/abstained/invalid denominators are printed
     beside every headline number (no silent re-denominatoring).
  The pinned τ comes from the contract constants (75 on the integer scale); the
  report is a single-τ report (sweeps belong to the selective-risk harness and
  later calibration work in #46).
- **D-R3-9 (confidence semantics per type; no-distribution outputs stay decided).**
  Reported per type as the contract declares it: score confidence = credibility of
  the value; act/tool = selection correctness credibility. A model output WITHOUT
  a declared distribution is a DECIDED unit carrying a
  `no_declared_distribution` flag: non-confidence metrics (accuracy, macro-F1,
  per-label recall, MAE/RMSE/bias, act regret, tool next-step error) are computed
  on it like any other decided unit; confidence-conditioned quantities (ECE,
  confidence-binned tables) exclude it; its count is reported separately beside
  the denominators (same treatment as the D-R3-4 hard-failure count). It is
  NEVER confidence-gated and NEVER reclassified as `invalid` — reclassifying it
  would silently shrink the metric denominators (issue #45: "reported but NOT
  confidence-gated").

## 4. Splits, cost and latency

- **D-R3-10 (split policy).** The held-out (test) table is the headline. The
  calibration table is printed labeled "calibration — tuning inputs, not
  evidence". The dev split is NOT executed in the committed example run (see
  D-R3-16); if a dev table is ever produced in a later run, it is printed as
  development-only diagnostics and never enters a headline. Per #45: results are
  ALWAYS split by calibration vs held-out; no pooled numbers in the headline.
- **D-R3-11 (repeats / stability).** Headline run = N=1 attempt per case (the
  paired-replay principle: nondeterminism must not decide comparisons). Engine
  nondeterminism is handled exactly as R1-D1 rev 2: alias + per-response echo +
  run-level mixed-resolution refusal. A separate stability sub-run (pinned subset,
  N=3, same machinery) may be appended as its own table — never folded into the
  headline denominators.
- **D-R3-12 (cost accounting from the response `usage`).** The Jev response
  carries a `usage` block (live-verified M2 probe; currently ignored by the
  driver). The runner stores it VERBATIM as an additive record field `usage`
  (driver edit + capture-loop field, per R1-D10 engine changes edit the driver,
  never schema.json; additive field = R1 records remain valid). Cost is reported
  in input tokens (Jev: input-only billing, output free). DENOMINATOR pinned:
  cost per executed unit = total prompt tokens over ALL executed units (decided,
  abstained, invalid — retries and failed parses cost tokens too) / number of
  executed units, reported per type × split; a decided-only variant is printed
  BESIDE it, explicitly labeled. If a response lacks usage, the record carries
  `usage: null` and the cost axis falls back to a deterministic byte-proxy
  (rendered request body size) clearly LABELED as a proxy, never silently mixed
  with token counts.
- **D-R3-13 (latency).** p50/p95 over successful attempts' `latency_ms` (per
  type × split); retries/timeouts counts come from the attempts array (R1
  already records every attempt with error_class and latency).

## 5. Traceability and the two-reports convention

- **D-R3-14 (audit trail).** Every number in the report is derivable from
  committed records + committed cases by the committed metrics module. The
  summary.json keeps raw counts (n, decided, abstained, invalid, per-bin counts,
  regret sums) beside derived quantities; report.md prints the derivation
  denominators. No number is transcribed by hand anywhere in the pipeline.
- **D-R3-15 (two-reports convention, README).** README adopts, per release:
  1. **Formal Conformance Report** — what `conformance/conformance.py` + the Lean
     spec prove/mirror (system matches the declared contracts); computed by CI;
     lives in the repo (frozen vectors + check suite), green or the release is
     broken.
  2. **Real Model Evaluation Report** — what this runner measures (whether the
     system is worth using: per-QType metrics, cost, latency on the pinned
     engine); computed by `conformance/eval_r3/` from committed capture records;
     lives in `docs/reports/r3-eval-<date>/`.
  The README section states what each contains, who computes it (CI vs the
  committed runner), and where it lives. It also states the standing rule:
  conformance green says NOTHING about real-model quality, and vice versa.

## 6. What R3 deliberately does NOT do

- No #49 arm logic (no middleware, no supervisor enforcement, no fuzzing) — the
  runner is the shared production line; arms are #49's issue.
- No threshold calibration/certification (that is #46's scope; the report pins
  τ = 75 and reports at that single operating point).
- No new Lean modules, no frozen-vector changes, no adapter-contract changes.
  Adapter bugs found by R3 go to NEW issues.
- No sandbox execution (tool "would it work" is out of scope; next-step error is
  defined without an executor, D-R3-7).

## 7. Test plan (teeth, mirroring repo discipline)

1. **Known-answer metric fixtures** — synthetic records with hand-computed
   metrics (accuracy, Brier, NLL-with-zero, ECE bins, F1, MAE/RMSE/bias, act
   regret, tool error classes); every formula gets at least one case where a
   naive implementation differs.
2. **Taxonomy disjointness tooth** — a record cannot be counted in two outcome
   classes; totals reconcile (decided + abstained + invalid = n) for every table.
3. **Gold-blindness tooth** — runner executed against cases with MUTATED golds
   produces byte-identical records (records depend on cases' structural fields
   only).
4. **Renderer determinism tooth** — re-render produces identical
   `input_fixture_hash` set; a tampered structural field (action list) changes
   the hash loudly.
5. **Idempotent resume tooth** — re-run over an existing run dir appends nothing
   and exits clean.
6. **Regeneration tooth** — `build_report.py` over committed records reproduces
   the committed report byte-identically (no clock, no RNG, no git SHA in metric
   code paths).
7. **Proxy-mixing tooth** — a run with any `usage: null` record refuses to print
   a token-based cost headline (loud proxy fallback instead).
8. **Denominator tooth** — the report refuses to print a headline metric whose
   decided-denominator is below the PINNED floor of 30 decided units per
   (type × split) (no accuracy over 3 units; 30 matches the sampling floors of
   D-R3-16).
9. **Adapter call-site tooth** — every decided payload is asserted against an
   independent recomputation at the operating point (same discipline as the
   eval_harness).

## 8. Acceptance criteria mapping (#45)

| #45 criterion | Where |
|---|---|
| Runner reproducible from manifest; R1/R2 artifacts in, report out | TWO separable criteria: (a) the REPORT is byte-identically reproducible from committed records + cases by the committed code (D-R3-14, test 6); (b) the RUNNER is manifest-driven and idempotent, and re-execution is reproducible up to engine nondeterminism under the documented refusal semantics (D-R3-11) |
| Committed example report for the pinned sample | §2 build_report; first run over pinned dataset splits (D-R3-16 below) |
| Every number traceable to stored raw outputs | §5 D-R3-14 + §7.6 |
| Per-type metrics, not uniform accuracy | §3 table |
| Invalid/abstention/latency/cost/retries for ALL types | §3 shared column, D-R3-8/12/13 |
| Confidence semantics per type | D-R3-9 |
| Calibration vs held-out split, held-out headline | D-R3-10 |
| Two-reports convention in README | D-R3-15 |
| No Lean/frozen changes | §6 |

**D-R3-16 (first-run volume).** The committed example report covers the FULL
calibration + test splits (200 + 400 = 600 decisions, N=1). Frozen manifest
per-(type × split) counts — dev/calib/test: act 15/60/100, tool 15/60/100, noul
20/80/200 — so the executed calib+test denominators are act 160, tool 160, noul
280; every one of them clears the 30-unit headline floor (§7.8). Rationale: the
dataset is frozen and already paid for; per-split floors give stable
denominators; the dev split (50) is excluded from the run to keep "held-out"
honest. If engine availability or budget blocks the full run, the fallback is a
pinned stratified sample (deterministic rank = sha256(seed|case_id) per (type,
split), seed pre-registered in the run manifest BEFORE execution, floors ≥ 30
per type × split) with the shortfall stated in the report — never a quiet
partial run presented as full.

## 9. Open items (explicit, not silent)

- **O1 (engine availability).** The pinned Jev endpoint was live 2026-11-29
  (R1). If it is unavailable at run time, the runner + metrics + report land
  first (fully tested against recorded fixtures), and the committed example
  report waits for a live window — the layering makes this a scheduling issue,
  not a design one.
- **O2 (score/multi/choice rows)** are implemented but unexercised by the pinned
  dataset; their known-answer fixtures are the only evidence until a dataset
  with those types exists. Stated in the report.
- **O3 (usage field completeness)** — VERIFIED at the first live run
  (2026-12-03, calib+test, 600/600 records): every Jev response carries a
  `usage` block, but with keys `input_tokens` + `output_tokens` — NOT the
  pre-registered `prompt_tokens` guess (falsified on the key name,
  confirmed on completeness; input-only billing holds). The cost axis
  reads `input_tokens` (live-verified); the proxy fallback (D-R3-12)
  covers any group with missing usage.
