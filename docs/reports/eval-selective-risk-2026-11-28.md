# Eval: coverage vs selective risk for the gated contracts (#29)

Operating point: tau = 75 (the pinned binary threshold), calibration loop t = 5 (the frozen `*_conf_loop`). Gate semantics: for choice/noul/score/act/tool the honest call sites decide iff tau <= confidence AND the response's loop matches the calibration's bound (loop binding enforced); the multi gate is the BARE-THRESHOLD pointwise lift (`decide_multi` — NO loop binding and no calibration object exists at the structural layer, binary-only K = 2, recorded design). Abstention propagates (deferral, never a guess).

Protocol: selective classification — the RISK-COVERAGE TRADE-OFF is the reported quantity, never abstention alone (Chow 1970; El-Yaniv & Wiener 2010; Geifman & El-Yaniv 2017). Every number below is an EMPIRICAL claim about this synthetic dataset and the reference engine; none is a theorem. Every decision — headline and sweep — is made through the production adapter's honest call sites (`adapter.decide*`); the decided/abstained status and the payload come from the call sites' return values.

## Dataset and engine

- **Reference engine**: `conformance.ReferenceEngine` — the same sha256 -> h0 -> LCG pin the frozen vectors use (A=1103515245, B=12345, M=2147483648, W=5, R=7).
- **Frozen-vector pin**: sha256 `ad5d039b65fbcf729e674882ac4bf5c9b164b0f08ff282fe491703c3a08cc320` (the exact `test-vectors/tier1.json` pin this run executed against).
- **Data seed/tag prefix**: `eval-2026-11-28/<type>/<index>` (heavy regime: `eval-2026-11-28-heavy/...`); noise = sha256 of '{tag}|noise|{loop}' first 8 hex mod (2*bound+1) - bound, base bound ±16, heavy bound ±45 (clamped at 0/100).
- **Regimes**: BASE (±16) — under it a binary argmax flip caps the noisy confidence below 67, so binary selective risk at tau >= 67 is zero BY CONSTRUCTION of the noise bound; HEAVY (±45, separate prefix) — flips possible at any confidence, so the binary curve above tau = 67 is empirically informative; CORRELATED confidence (score/act/tool) — confidence derived from the noisy signal's own margin plus small noise, alongside the independent-stream baseline.
- **Ground truth**: defined BY CONSTRUCTION — the clean engine's argmax (binary/multi), floor of the clean exact EV (score), clean min-exact-cost action with the first-declared tie-break (act), clean max-score tool (tool) — all at the calibration loop.
- **Pipeline**: predictions built through `adapter.build`; every reported decision made through the honest call sites `adapter.decide` / `decide_score` / `decide_act` / `decide_tool` / `decide_multi`.
- **Size**: 200 binary questions per type (choice, noul, plus a heavy-regime choice set), 200 scalar scenarios each (score, act, tool — two confidence regimes each), 100 multi systems x 4 labels = 400 label decisions (base and heavy).
- Fully deterministic: no RNG, no clock; rerunning `python3 conformance/eval_harness.py` reproduces this report and its JSON twin byte-identically.

## Headline metrics at the operating point

| contract | n | decided | coverage | abstention | selective risk | ungated risk | risk reduction |
|---|---|---|---|---|---|---|---|
| choice (error rate, base ±16) | 200 | 103 | 51.50% | 48.50% | 0.0000 | 0.0750 | +0.0750 |
| choice (error rate, HEAVY ±45) | 200 | 119 | 59.50% | 40.50% | 0.1008 | 0.2100 | +0.1092 |
| noul (error rate) | 200 | 103 | 51.50% | 48.50% | 0.0000 | 0.0900 | +0.0900 |
| score (MAE of value, independent conf) | 200 | 103 | 51.50% | 48.50% | 4.8544 | 4.9950 | +0.1406 |
| score (MAE, correlated conf) | 200 | 52 | 26.00% | 74.00% | 5.3077 | 4.9950 | -0.3127 |
| act (wrong cheapest-action rate, independent conf) | 200 | 102 | 51.00% | 49.00% | 0.1078 | 0.0850 | -0.0228 |
| act (wrong cheapest-action rate, correlated conf) | 200 | 69 | 34.50% | 65.50% | 0.0000 | 0.0850 | +0.0850 |
| tool (wrong-selection rate, independent conf) | 200 | 110 | 55.00% | 45.00% | 0.1818 | 0.2000 | +0.0182 |
| tool (wrong-selection rate, correlated conf) | 200 | 83 | 41.50% | 58.50% | 0.0482 | 0.2000 | +0.1518 |
| multi (per-label error rate, base) | 400 | 211 | 52.75% | 47.25% | 0.0000 | 0.0900 | +0.0900 |
| multi (per-label error rate, HEAVY) | 400 | 218 | 54.50% | 45.50% | 0.0826 | 0.2375 | +0.1549 |

Selective risk = the metric AMONG DECIDED questions only; ungated risk = the same metric with the gate removed (tau = 0 baseline). Score risk is the mean absolute error of the predicted value against the clean EV floor (points on the 0-100 scale); all other rows are error rates.

## Risk-coverage curves (through the honest call sites)

tau | choice cov | choice risk | choice-H cov | choice-H risk || multi cov | multi risk | multi-H risk || noul risk | score-C MAE | act-C risk | tool-C risk
---|---|---|---|---||---|---|---||---|---|---|---
0 | 100.00% | 100.00% || 100.00% | 0.2375 | 0.0900 || 4.9950 | 0.0850 | 0.2000
25 | 100.00% | 100.00% || 100.00% | 0.2375 | 0.0900 || 4.9950 | 0.0222 | 0.2000
40 | 100.00% | 100.00% || 100.00% | 0.2375 | 0.0900 || 5.0000 | 0.0000 | 0.2020
50 | 100.00% | 100.00% || 100.00% | 0.2375 | 0.0900 || 4.9941 | 0.0000 | 0.1685
60 | 81.00% | 83.50% || 81.00% | 0.1867 | 0.0122 || 5.1280 | 0.0000 | 0.1119
70 | 65.00% | 68.50% || 62.25% | 0.1328 | 0.0000 || 4.9753 | 0.0000 | 0.0926
75 | 51.50% | 59.50% || 52.75% | 0.0826 | 0.0000 || 5.3077 | 0.0000 | 0.0482
80 | 43.00% | 53.50% || 44.00% | 0.0495 | 0.0000 || 5.6923 | 0.0000 | 0.0492
85 | 30.00% | 43.50% || 35.75% | 0.0318 | 0.0000 || 5.2857 | 0.0000 | 0.0189
90 | 18.50% | 38.00% || 26.00% | 0.0000 | 0.0000 || 5.5455 | 0.0000 | 0.0000
95 | 9.50% | 32.50% || 19.50% | 0.0000 | 0.0000 || 6.5000 | 0.0000 | 0.0000
100 | 6.50% | 27.00% || 12.75% | 0.0000 | 0.0000 || 6.7273 | 0.0000 | 0.0000

**Reading — where the risk reduction comes from, and where it does not.** For the binary-family contracts under the BASE regime the gated confidence IS the margin of the same distribution the prediction is computed from: with a ±16 perturbation, flipping a prediction requires the noisy probability to cross the 50/50 boundary, which caps the achievable confidence below 67 — so the BASE risk-coverage curve is informative only at tau = 60 (choice risk 0.0750 ungated -> 0.0309 at tau 60 -> 0.0000 at the pinned tau 75); every point at tau >= 70 is zero BY CONSTRUCTION of the noise bound, not by empirical discovery. The HEAVY regime (±45) removes that ceiling: its curve shows the trade-off across the whole grid (choice risk 0.2100 ungated -> 0.1008 at tau 75 — errors REMAIN possible and observed at the operating point). For score, act and tool under the INDEPENDENT-confidence baseline the gate trades coverage without a modeled risk benefit — the confidence stream carries no information about the selection. Under the CORRELATED regime the confidence is derived from the noisy signal's own margin (the mechanism the binary family has intrinsically): act shows the trade-off (risk 0.0850 ungated -> 0.0000 decided at 34% coverage), tool likewise (0.2000 -> 0.0482 at 42% coverage), while the correlated score shows NO MAE benefit at its decided subset (4.995 -> 5.308 — within sampling noise; the margin-to-EV-error link is weaker than the margin-to-argmax link). Whether a REAL engine's self-reported confidence behaves like the independent or the correlated regime is a calibration question about the engine, not a property the contract layer can supply.

## Threshold comparison: Learn-then-Test (deterministic, idealized)

Method: Learn-then-Test over the tau grid: for EACH threshold a Clopper-Pearson (1 - ALPHA/K) upper bound on the calibration decided-subset error rate (K = |grid| = 12, Bonferroni — family-wise risk level ALPHA without ordering assumptions); a threshold qualifies iff its bound <= ALPHA, and the qualifying threshold with the LARGEST coverage is selected. No qualifying threshold = the EMPTY SET. Deterministic even/odd calibration/test split. ALPHA = 0.05.

| contract | selected tau | calib n(decided) | CP upper bound | test coverage | test risk |
|---|---|---|---|---|---|
| choice (base) | empty set | 0 | — | 0.00% | — |
| choice (HEAVY) | empty set | 0 | — | 0.00% | — |
| multi per label | 70 | 127 | 0.0422 | 61.00% | 0.0000 |
| act (correlated) | empty set | 0 | — | 0.00% | — |
| tool (correlated) | empty set | 0 | — | 0.00% | — |

Idealization (stated, not hidden): exchangeability of the hash-derived units — a MODELING CHOICE (deterministic hashing of unique tags gives computationally i.i.d.-looking units); it does NOT certify tau on real traffic. Reading: certifying a risk bound of 5% at family-wise alpha over the 12-point grid needs roughly 107 error-free decided calibration units — more than most thresholds' decided subsets provide at N = 200 (100 calibration units), which is exactly why the empty set is the honest finite-sample outcome for the small-sample contracts, not a failure of the procedure.

## Structural misuse checks (contract layer)

| check | result |
|---|---|
| choice: decisions on loop-8 responses with a loop-5 calibration (honest call site) | 0 of 200 (MUST be 0 — proved in Lean: `wrong_loop_never_decides`) |
| noul: same check (its OWN `qtype: noul` calibration) | 0 of 200 (MUST be 0) |
| score: loop-8 responses decided at the loop-5 calib | 0 of 200 (MUST be 0) |
| act: loop-8 responses decided at the loop-5 calib | 0 of 200 (MUST be 0) |
| tool: loop-8 responses decided at the loop-5 calib | 0 of 200 (MUST be 0) |
| positive controls: the SAME call sites DO decide in-loop responses | choice 103/200, noul 103/200, score 103/200, act 102/200, tool 110/200 (each MUST be > 0) |
| choice: conf-only call-site exposure on loop-8 responses (conf >= tau) | 94 of 200 — the misuse the loop binding prevents |
| multi: the gate is the BARE-THRESHOLD lift — there is NO loop binding (no loop metadata exists at the structural layer), so no wrong-loop counter applies; this is a recorded design property, not a defect | — |
| score: decided PAYLOADS (from `decide_score`) equaling the independently recomputed EV floor | 103/103 decided (payload is the VALUE, never the confidence) |
| score: decided payloads equaling the confidence (diagnostic) | 0/103 |
| act: decided payloads (from `decide_act`) equaling the computed min-exact-cost selection | 102/102 decided |
| tool: decided payloads (from `decide_tool`) equaling the engine-supplied selection | 110/110 decided |

## What these numbers do NOT license

- A probability licenses a statement about GROUPS of decisions, never about one decision (arXiv:2610.36311): a selective risk of a few percent is a property of this dataset's decided subset, not a promise about any single gated call.
- A gate's promise holds only with a lower bound checked on data LIKE ITS TRAFFIC: this dataset is a deterministic synthetic perturbation of the reference engine's readouts, not a real engine and not production traffic.
- ZERO observed selective risk does not mean zero error risk: with n ~= 103 decided units the finite-sample upper bound stays in the few-percent range, and under the BASE ±16 noise bound errors at tau >= 67 are IMPOSSIBLE by construction — the HEAVY regime exists precisely to keep the curve falsifiable.
- The multi gate has NO loop binding (binary-only K = 2, recorded design): the wrong-loop guarantees demonstrated for the bound contracts do NOT extend to multi.
- The lack of risk reduction under the INDEPENDENT-confidence baseline reflects that synthetic model, not evidence for or against gating score/act/tool on a real calibrated engine; the CORRELATED regime shows what a margin-tracking confidence could buy.
- Results are specific to one calibration loop (t = 5) and fixed synthetic vocabularies/cost grids.
- The empirical layer never enters Lean: no claim in this report is a theorem, and nothing here changes the frozen vectors or the proof audit.
- Ground truth here is the CLEAN engine's own output (defined by construction), so the numbers measure robustness of the gated pipeline to readout perturbation — not alignment with any external reality.

## Reproduction

```
python3 conformance/eval_harness.py   # regenerates this report and the .json twin byte-identically
```

Requires a clean checkout of the repo tree containing this file (the script imports `conformance.py`, which pins the frozen-vector sha256 — this run executed against `ad5d039b65fbcf729e674882ac4bf5c9b164b0f08ff282fe491703c3a08cc320` — and `adapter.py`). Engine versions: the reference engine and the pin are the ones in `conformance/conformance.py` of that tree. Dataset parameters: tag prefix `eval-2026-11-28/<type>/<index>` (heavy: `eval-2026-11-28-heavy/...`), noise formula and bounds, tau grid, vocabularies, and the LTT split/alpha are all in the script header and the JSON twin (`docs/reports/eval-selective-risk-2026-11-28.json`).
