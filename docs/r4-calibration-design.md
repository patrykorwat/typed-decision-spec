# R4 — Calibration + threshold certification on real data (design note)

Status: v2 (post-judge; Mistral Vibe FIX-FIRST 1×P1/5×P2/3×P3 — all applied in this revision).
Issue: #46 (`[R4] Calibration + threshold certification on real data`).
Inputs: committed R3 run `conformance/eval_r3/run_r3-2026-12-03/` (600 records, zero
rejections, single resolved revision, engine pin `jev-1.14.0`, calibration pin
`c156286b…`), frozen dataset `conformance/dataset/` (`a53b0ba9…`), R3 metrics layer
(`conformance/eval_r3/metrics.py`). No new engine calls are planned.

## 0. Framing: gating is post-hoc, so "frozen before held-out" is a selection-hygiene property

The adapter gate is a pointwise function `decide(qtype, response, calib) = payload` where
the payload depends on the record only through `(conf, loopIdx, payload-source)` and on the
calibration object through `(tau, loopIdx)`. Engine confidences were captured with NO
threshold involved (the engine never sees τ; the capture pipeline records the raw normalized
response verbatim). Therefore applying a τ chosen later to the already-committed test-split
records cannot be influenced by the choice: the "held-out run" in the acceptance criterion
is the held-out **evaluation pass** under a frozen config, not a re-capture. This note makes
that argument explicit and enforces it structurally (D-R4-2, D-R4-10): the selection module's
public API accepts ONLY calibration-split records; a test asserts that corrupting test-split
confidences does not move the chosen τ.

The engine-side calibration pin (`calibration_version: c156286b…`) is the engine's own
artifact and is orthogonal to our τ selection; it is recorded as provenance, not as a
candidate operating point.

## 1. Inputs and unit accounting

Splits come from the frozen dataset mapping (same join as R3: `case_id → split` via
`metrics.load_golds_dataset`). Committed run unit counts:

| contract | calibration | test |
|----------|-------------|------|
| noul (multi) | 80 | 200 |
| act | 60 | 100 |
| tool | 60 | 100 |
| score | 0 | 0 |

Score has no units in this run: it is **not selectable** (D-R4-7) — the config carries a
score entry whose subtree contains no τ anywhere (D-R4-10), and no score τ appears in the
report.

## 2. Pre-registered definitions

- **D-R4-1 (grid).** Candidate thresholds are the integers τ ∈ {0,…,100} — the Pct scale the
  Lean contract already enforces. No continuous τ.
- **D-R4-2 (selection data).** Threshold selection consumes ONLY calibration-split records of
  the committed run. Test-split records are touched first by the evaluation pass (D-R4-6),
  after the config is written and hash-pinned. The per-contract `loopIdx` is likewise
  derived from calibration records only (D-R4-8); the run-wide loop-consistency check is an
  evaluation-module provenance item (D-R4-9), not a selection input.
- **D-R4-3 (certification predicate + multiplicity).** For a candidate τ let `n_τ` = number
  of calibration units DECIDED at τ and `k_τ` = number of those whose payload disagrees with
  gold (the same decided/error semantics as the R3 taxonomy per contract, D-R4-5). With
  pre-registered targets r* = 1/20 and δ = 1/10, τ is **certified** iff
  `P_{X ~ Bin(n_τ, r*)}(X ≤ k_τ) ≤ δ`, computed in EXACT rational arithmetic
  (`Fraction` over integer binomials; no floats, no scipy).
  **Multiplicity is handled by fixed-sequence testing, pinned a priori:** candidates are
  tested in the pre-registered order τ = 100, 99, …, 0, each at level δ, and the sequence
  STOPS at the first non-certified candidate. The certified set is the contiguous suffix
  above the stopping point; selected operating point = the smallest τ in that suffix.
  Fixed-sequence testing controls the FWER at level δ without a multiplicity penalty, so
  the guarantee is stated correctly: *with probability ≥ 1 − δ over the calibration draw,
  EVERY reported certified point — hence the selected one — has true selective risk ≤ r*
  under exchangeability of calibration units (assumption stated per contract in the
  report, inline on every certified row).* Points below the stopping point are NOT
  certified even if their plug-in risk looks fine; the report discloses this
  conservativity. Per-candidate soundness: any fixed τ with true selective risk > r* is
  certified with probability ≤ δ (Bin(n, p) stochastically dominates Bin(n, r*)).
  A priori feasibility note (fixed before looking at error counts): certification with
  `k_τ = 0` requires `(1 − r*)^{n_τ} ≤ δ`, i.e. `n_τ ≥ 45` zero-error decided units; the
  calibration splits have ≤ 80 units per contract, so certification is possible only for
  near-zero-error, high-coverage prefixes — and the fixed-sequence stop can end the search
  earlier than the best point on the grid. Contracts that cannot certify fall back
  (D-R4-4) and the word "certified" appears nowhere in their rows.
- **D-R4-4 (selection rule + fallback).** Per contract: run the fixed sequence (D-R4-3);
  select the smallest τ in the certified suffix. If the suffix is empty, the empirical
  fallback picks the smallest τ whose calibration plug-in selective risk `k_τ / n_τ ≤ r*`
  among candidates with `n_τ ≥ 30` (the report floor; `n_τ = 0` is ineligible — no 0/0);
  ties on risk → smallest τ. If even that fails, the contract reports
  `no_operating_point` and its τ stays the Lean-pinned 75 in the config as
  `carried_pinned: true`, clearly not selected by data. The fallback is labeled
  `rule_id: "empirical-plug-in"` in the config and the report says "not certified" for it.
- **D-R4-5 (decided/error semantics per contract).** Reused verbatim from R3
  (`metrics.observe_unit`, `gate_payload`): a unit is decided iff the adapter gate at
  `(qtype, τ)` returns a non-null payload on the honest call-site (mirror of the Lean gates:
  `gateCalib`-style conf ≥ τ with loop agreement, act/tool payload = selected action/tool,
  multi = per-decision gate semantics fixed in R3). An error is a payload that disagrees
  with the computed gold (labeler-derived, same join key `(case_id, sub_index,
  repeat_index)`). Taxonomy stays disjoint: abstained and invalid units are never counted in
  `n_τ` (invalid additionally refuses the run slice loudly, as in R3).
- **D-R4-6 (held-out evaluation).** After the config is frozen: per contract on the TEST
  split, (a) headline selective risk at the chosen τ with a Clopper–Pearson interval —
  CP bounds computed to pinned precision (10⁻¹⁵) via exact-rational bisection on the
  monotone binomial tail (CP bounds are roots of polynomial equations and are generally
  irrational; "exact" is claimed for the tail comparisons, never for the interval
  endpoints, which are rendered at the pinned precision), (b) coverage (decided / total
  test units), (c) ECE, Brier, NLL and the reliability bin table computed over DECIDED
  units only at the chosen τ (abstained units contribute nothing to the bins; coverage and
  abstention counts are printed alongside every such table, and the conditioning on
  conf ≥ τ is stated), reusing the R3 bin schemes unchanged, (d) the risk–coverage curve
  over the full grid with the chosen point marked. Held-out risks carry CP intervals
  (proportions only); for ECE/NLL the report shows the raw value with denominators and the
  sample-size caveat, per R2 discipline — no fake intervals.
- **D-R4-7 (score / missing contracts).** A contract with zero calibration units is emitted
  as `{"status": "not_selectable", "reason": "no calibration units in source run"}` and is
  excluded from all tables except the accounting table.
- **D-R4-8 (loop binding).** The config's `loopIdx` per contract is OBSERVED, not chosen: it
  is the loop index carried by 100% of that contract's CALIBRATION records (the honest
  call-site's loop; selection data only, per D-R4-2). If a contract's calibration records
  are loop-inconsistent, no config is emitted for it (loud refusal) — selecting a loop is
  out of scope for R4.
- **D-R4-9 (wrong-loop / calibration-mismatch incidence).** Reported per contract on BOTH
  splits by the evaluation module: the fraction of units whose response loop index differs
  from the config `loopIdx` (these would be gated down purely by loop binding
  at any τ); the response field is `confidenceLoopIdx` on the scalar contracts (act/tool/
  score) and `loopIdx` on the binary contract (noul) — the code resolves this per contract
  (`LOOP_KEY`), the honest call-site binds the index from the response itself either way;
  the run-wide loop-consistency observation is recorded as provenance in the
  report. On the committed run this is expected to be structurally zero (the adapter writes
  the loop index itself); the metric still ships with a forged-loopIdx tooth (§5).
- **D-R4-10 (config artifact).** Canonical home: `conformance/eval_r4/calibration_config.json`
  (versioned, in-suite consumable — the report directory embeds its sha256 rather than
  duplicating the file). Contents: `config_version`; `source` (run dir name, engine
  revision + calibration pin, dataset sha256, run manifest sha); `selection` (rule ids —
  `fixed-sequence-smallest-certified` / `empirical-plug-in` / `carried-pinned`, r* =
  {num:1,den:20}, δ = {num:1,den:10}, grid spec, sequence order "descending τ"); per-
  contract entries `{tau, loopIdx, n_decided_calib, k_errors_calib, certified, tail_num,
  tail_den, rule_id, carried_pinned, guarantee_note}` where `guarantee_note` on certified
  rows reads "holds under unit-level exchangeability of calibration units" (P3-2); `score`
  entry per D-R4-7. STRICT ints everywhere (mirror the capture/adapter discipline:
  `type(x) is int`, bounds checked in both directions). The config is validated against a
  JSON schema (draft 2020-12, same machinery as capture/dataset) and a loader test
  instantiates the adapter Calib objects from it and asserts `decide_*` smoke decisions
  equal direct adapter calls — the "consumable by the adapter's Calib objects" acceptance
  criterion.
- **D-R4-11 (report discipline).** `docs/reports/r4-calibration-<date>/` with `report.md`,
  `summary.json` (including the config sha256), rendered by a deterministic renderer (no
  clock/RNG/git-SHA in metric paths; run date CLI-pinned; `--check` byte-identical
  regeneration refuses on drift — same pattern as R3's `build_report.py`). The report must
  contain, verbatim, the procedural note (D-R4-2/§0), the exchangeability assumption and
  its cluster caveat, and per-R2 sample-size caveats on every headline number.
  **Headline floor scope:** the 30-decided-unit floor applies PER PRINTED GROUP (per
  contract × split, calibration-decided and test-decided separately): a group below 30
  decided units has its risk row omitted loudly with an explicit below-floor note — the
  report still renders for the other groups; a contract with BOTH groups below floor shows
  accounting rows only.
- **D-R4-12 (no Lean/frozen changes).** Acceptance pins it: zero edits under `TypedDecision/`,
  frozen vectors, or the adapter-contract surface. The Lean-pinned τ=75 stays; the R4 config
  is the Python-side operating-point artifact.

## 3. Module plan (`conformance/eval_r4/`)

- `select_thresholds.py` — fixed-sequence sweep over calibration records; exact-rational
  tail computation; D-R4-3/4/5/7/8; emits the config dict (plus schema validation in the
  loader). Public API takes calibration records only (D-R4-2).
- `certify.py` — exact binomial tail + CP-interval-via-bisection helpers (integer comb,
  `Fraction`; bisection to pinned 10⁻¹⁵ precision, pinned decimal rendering), shared by
  selection and evaluation; no floats on the certification path.
- `build_calibration_report.py` — deterministic renderer over (config, run records, frozen
  cases); held-out pass per D-R4-6; risk–coverage curve; wrong-loop incidence D-R4-9;
  `--check` mode.
- `test_eval_r4.py` — teeth (§5) wired into the conformance suite.

## 4. Held-out curve semantics

The risk–coverage curve is an evaluation artifact: it sweeps τ over the grid ON the test
split and reports (coverage, selective risk) pairs with the frozen chosen point marked. It
is labeled as post-hoc description of the frontier — it is NOT used for selection and the
report says so explicitly (selecting on it would be test-set tuning; the pre-registered rule
is D-R4-4 on calibration only).

## 5. Test plan (teeth)

1. **Selection hygiene (D-R4-2).** Mutate every test-split record's confidence in a fixture
   copy of the run; the selected τ per contract is unchanged; mutate calibration confidences
   and it moves (both directions asserted — a selection that ignores ALL data would pass the
   first assert alone). The selection module's API structurally cannot receive test records.
2. **Exact tail known-answer (P3-1).** Hand-verifiable binomial tails (e.g.
   `P(Bin(60, 1/20)) ≤ 0` = (19/20)^60 as an exact Fraction). For the exact-vs-float
   discrimination: the fixture generator brute-force searches (n, k) over a pinned range
   for a tail within one float ulp of δ = 1/10 and asserts the exact-vs-float comparison
   differs there — no conditional fallback in the tooth.
   *Amendment (2026-12-03, pre-implementation, same commit as the first implementation):*
   at the PINNED p = r* no (n, k) in any feasible range puts a tail within float error of
   δ — a float tail differs from the exact one by ≲ n·ε, and the δ-quantile tails are
   spaced ≫ that apart, so the pinned-p search is provably empty (verified empirically
   over n ≤ 300: zero flips). The tooth therefore keeps the pinned deterministic
   brute-force over (n, k) but derives p at the EXACT δ-crossing of the tail
   (`delta_crossing_p`, exact-rational bisection) and probes the float neighbours of the
   crossing; flips exist there (first witness at n = 40) and the tooth asserts a witness
   EXISTS with no conditional fallback. It additionally asserts the regime statement: at
   the pinned p = r* the float and exact certification comparisons AGREE over n ≤ 60.
3. **Fixed-sequence discrimination (D-R4-3/4).** Synthetic calibration slices: (a) two
   candidates both certify → the selected point is the smallest τ in the certified suffix
   and the stopping rule skipped nothing spurious; (b) a mid-grid point certifies while a
   higher one fails → the sequence stopped earlier and the mid-grid point is NOT selected
   (conservativity, sound); (c) no candidate certifies → fallback fires with `rule_id`
   flipped and "not certified" labeling; (d) even the plug-in fallback fails (all `n_τ < 30`
   or all risks > r*) → `no_operating_point` + `carried_pinned` (τ=75) emitted loudly;
   (e) a candidate with `n_τ = 0` is ineligible for the fallback.
4. **Config → adapter round-trip.** Load the emitted config, construct the adapter Calib
   objects, assert `decide_*` outputs equal direct adapter calls with the same (τ, loopIdx)
   on a discriminating fixture (a conf exactly == τ decides; τ+1 abstains; a wrong-loop
   response abstains regardless of conf).
5. **Wrong-loop incidence.** Forge `confidenceLoopIdx` on a fixture record; the incidence
   counter moves and the unit is excluded from `n_τ` (mirror of the gate's loop agreement).
6. **Report determinism + refusals.** Byte-identical regeneration on the committed run;
   refusal battery: below-floor group handling, loop-inconsistent calibration records,
   missing run date, mutated committed report, strict-int violation in the config
   (bool/float/non-integer), config-sha mismatch in summary.json.
7. **Schema + not-selectable score.** Config validates against the schema; the score entry
   carries `not_selectable` and no τ anywhere in its subtree.

## 6. Out of scope

New engine runs (incl. re-capture at N>1), changes to the R3 report or metrics definitions,
Lean/frozen/adapter-contract edits, calibration of the ENGINE's own temperature/calibration
pin, multi-model or paired-supervisor comparisons (#48/#47), and any consumption of the
config by the Lean side.

## 7. Risks / caveats carried into the report

- Exchangeability is the load-bearing assumption; dataset cases cluster by source (≤3 per
  cluster), so exchangeability is claimed at case level at best, and the report states this
  per contract — inline on every certified row (P3-2).
- Calibration splits are small (60–80 per contract): the fixed-sequence guarantee is exact
  but the certified suffix may be empty on this data; the fallback path is expected to fire
  for at least some contracts and is a first-class reported outcome, not a failure to hide.
- N=1 headline (D-R3-11): all numbers describe this run of this engine revision; no
  cross-revision claim is made.
