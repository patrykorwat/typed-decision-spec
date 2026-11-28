# Eval: coverage vs selective risk for the gated contracts (#29)

Operating point: tau = 75 (the pinned binary threshold), calibration loop t = 5 (the frozen `*_conf_loop`). Gate semantics: for choice/noul/score/act/tool the honest call sites decide iff tau <= confidence AND the response's loop matches the calibration's bound (loop binding enforced); the multi gate is the BARE-THRESHOLD pointwise lift (`decide_multi` — NO loop binding and no calibration object exists at the structural layer, binary-only K = 2, recorded design). Abstention propagates (deferral, never a guess).

Protocol: selective classification — the RISK-COVERAGE TRADE-OFF is the reported quantity, never abstention alone (Chow 1970; El-Yaniv & Wiener 2010; Geifman & El-Yaniv 2017). Every number below is an EMPIRICAL claim about this synthetic dataset and the reference engine; none is a theorem. Every decision — headline and sweep — is made through the production adapter's honest call sites (`adapter.decide*`): the decided/abstained status comes from the call sites' return values; at the operating point every scalar payload they return is asserted against an independent recomputation, and the binary call site's argmax-marker payload is checked on every deciding call; the scored prediction is the adapter-built response.

## Dataset and engine

- **Reference engine**: `conformance.ReferenceEngine` — the same sha256 -> h0 -> LCG pin the frozen vectors use (A=1103515245, B=12345, M=2147483648, W=5, R=7).
- **Frozen-vector pin**: sha256 `ad5d039b65fbcf729e674882ac4bf5c9b164b0f08ff282fe491703c3a08cc320` (the exact `test-vectors/tier1.json` pin this run executed against).
- **Data seed/tag prefix**: `eval-2026-11-28/<type>/<index>` (heavy regime: `eval-2026-11-28-heavy/...`); noise = sha256 of '{tag}|noise|{loop}' first 8 hex mod (2*bound+1) - bound, base bound ±16, heavy bound ±45 (clamped at 0/100).
- **Regimes**: BASE (±16) — under it a binary argmax flip caps the noisy confidence below 67, so binary selective risk at tau >= 67 is zero BY CONSTRUCTION of the noise bound; HEAVY (±45, separate prefix) — flips possible at any confidence UP TO ~94/95 (so the binary curve is empirically informative from tau = 70 through 95; tau = 100 stays zero by construction — a bound >= 50 already flips the p_clean = 50 tie side, and >= 51 the p_clean = 49 side); CORRELATED confidence (score/act/tool) — confidence derived from the noisy signal's own margin plus small noise, alongside the independent-stream baseline.
- **Ground truth**: defined BY CONSTRUCTION — the clean engine's argmax (binary/multi), floor of the clean exact EV (score), clean min-exact-cost action with the first-declared tie-break (act), clean max-score tool (tool) — all at the calibration loop.
- **Pipeline**: predictions built through `adapter.build`; every reported decision made through the honest call sites `adapter.decide` / `decide_score` / `decide_act` / `decide_tool` / `decide_multi`.
- **Size**: 500 binary questions per type and regime (choice, noul — base and HEAVY), 500 scalar scenarios each (score, act, tool — two confidence regimes each), 200 multi systems x 4 labels = 800 label decisions (base and heavy).
- Fully deterministic: no RNG, no clock; rerunning `python3 conformance/eval_harness.py` reproduces this report and its JSON twin byte-identically.

## Headline metrics at the operating point

| contract | n | decided | coverage | abstention | selective risk | ungated risk | risk reduction |
|---|---|---|---|---|---|---|---|
| choice (error rate, base ±16) | 500 | 254 | 50.80% | 49.20% | 0.0000 | 0.0880 | +0.0880 |
| choice (error rate, HEAVY ±45) | 500 | 297 | 59.40% | 40.60% | 0.0842 | 0.2160 | +0.1318 |
| noul (error rate, base ±16) | 500 | 255 | 51.00% | 49.00% | 0.0000 | 0.0960 | +0.0960 |
| noul (error rate, HEAVY ±45) | 500 | 259 | 51.80% | 48.20% | 0.1081 | 0.2200 | +0.1119 |
| score (MAE of value, independent conf) | 500 | 255 | 51.00% | 49.00% | 5.0471 | 4.8440 | -0.2031 |
| score (MAE, correlated conf) | 500 | 133 | 26.60% | 73.40% | 4.9624 | 4.8440 | -0.1184 |
| act (wrong cheapest-action rate, independent conf) | 500 | 266 | 53.20% | 46.80% | 0.0865 | 0.0820 | -0.0045 |
| act (wrong cheapest-action rate, correlated conf) | 500 | 183 | 36.60% | 63.40% | 0.0000 | 0.0820 | +0.0820 |
| tool (wrong-selection rate, independent conf) | 500 | 266 | 53.20% | 46.80% | 0.1654 | 0.1800 | +0.0146 |
| tool (wrong-selection rate, correlated conf) | 500 | 191 | 38.20% | 61.80% | 0.0419 | 0.1800 | +0.1381 |
| multi (per-label error rate, base) | 800 | 409 | 51.12% | 48.88% | 0.0000 | 0.1025 | +0.1025 |
| multi (per-label error rate, HEAVY) | 800 | 438 | 54.75% | 45.25% | 0.0753 | 0.2375 | +0.1622 |

Selective risk = the metric AMONG DECIDED questions only; ungated risk = the same metric with the gate removed (tau = 0 baseline); an em dash means NOTHING was decided at that operating point (the risk is undefined, never silently 0). Score risk is the mean absolute error of the predicted value against the clean EV floor (points on the 0-100 scale); all other rows are error rates.

### Finite-sample uncertainty of the headline rows

Pointwise (non-multiplicity-adjusted) bounds: for error-rate rows the Clopper-Pearson (1 - 0.05) upper bound on the decided subset's error rate; for MAE rows the standard error of the mean.

| contract | n decided | errors | point estimate | uncertainty |
|---|---|---|---|---|
| choice (base) | 254 | 0 | 0.0000 | CP upper 0.0117 |
| choice (HEAVY) | 297 | 25 | 0.0842 | CP upper 0.1156 |
| noul (base) | 255 | 0 | 0.0000 | CP upper 0.0117 |
| noul (HEAVY) | 259 | 28 | 0.1081 | CP upper 0.1452 |
| score (independent) | 255 | — | 5.047 | SE ±0.244 |
| score (correlated) | 133 | — | 4.962 | SE ±0.346 |
| act (independent) | 266 | 23 | 0.0865 | CP upper 0.1203 |
| act (correlated) | 183 | 0 | 0.0000 | CP upper 0.0162 |
| tool (independent) | 266 | 44 | 0.1654 | CP upper 0.2075 |
| tool (correlated) | 191 | 8 | 0.0419 | CP upper 0.0743 |
| multi per label (base) | 409 | 0 | 0.0000 | CP upper 0.0073 |
| multi per label (HEAVY) | 438 | 33 | 0.0753 | CP upper 0.0995 |

## Risk-coverage curves (through the honest call sites)

One (coverage, risk) pair per curve; risk is undefined (—) where nothing is decided.

| tau | choice cov | choice risk | choice-H cov | choice-H risk | noul cov | noul risk | noul-H cov | noul-H risk | multi cov | multi risk | multi-H cov | multi-H risk | score (MAE) cov | score (MAE) risk | score-C (MAE) cov | score-C (MAE) risk | act cov | act risk | act-C cov | act-C risk | tool cov | tool risk | tool-C cov | tool-C risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 100.00% | 0.0880 | 100.00% | 0.2160 | 100.00% | 0.0960 | 100.00% | 0.2200 | 100.00% | 0.1025 | 100.00% | 0.2375 | 100.00% | 4.8440 | 100.00% | 4.8440 | 100.00% | 0.0820 | 100.00% | 0.0820 | 100.00% | 0.1800 | 100.00% | 0.1800 |
| 25 | 100.00% | 0.0880 | 100.00% | 0.2160 | 100.00% | 0.0960 | 100.00% | 0.2200 | 100.00% | 0.1025 | 100.00% | 0.2375 | 100.00% | 4.8440 | 100.00% | 4.8440 | 100.00% | 0.0820 | 69.40% | 0.0173 | 100.00% | 0.1800 | 100.00% | 0.1800 |
| 40 | 100.00% | 0.0880 | 100.00% | 0.2160 | 100.00% | 0.0960 | 100.00% | 0.2200 | 100.00% | 0.1025 | 100.00% | 0.2375 | 97.80% | 4.8732 | 97.40% | 4.8665 | 98.00% | 0.0796 | 55.80% | 0.0072 | 98.60% | 0.1826 | 97.40% | 0.1745 |
| 50 | 100.00% | 0.0880 | 100.00% | 0.2160 | 100.00% | 0.0960 | 100.00% | 0.2200 | 100.00% | 0.1025 | 100.00% | 0.2375 | 89.80% | 4.9087 | 86.00% | 4.8860 | 91.00% | 0.0835 | 49.00% | 0.0082 | 92.00% | 0.1739 | 87.20% | 0.1468 |
| 60 | 83.80% | 0.0406 | 82.80% | 0.1643 | 80.00% | 0.0225 | 83.00% | 0.2000 | 82.13% | 0.0381 | 82.75% | 0.1888 | 76.40% | 4.8560 | 64.60% | 4.9009 | 81.40% | 0.0909 | 43.20% | 0.0000 | 80.60% | 0.1737 | 67.80% | 0.1032 |
| 70 | 63.20% | 0.0000 | 66.80% | 0.1198 | 60.60% | 0.0000 | 61.80% | 0.1359 | 60.50% | 0.0000 | 63.62% | 0.1238 | 61.00% | 4.9344 | 38.80% | 4.9433 | 62.00% | 0.0903 | 37.20% | 0.0000 | 63.00% | 0.1714 | 47.40% | 0.0717 |
| 75 | 50.80% | 0.0000 | 59.40% | 0.0842 | 51.00% | 0.0000 | 51.80% | 0.1081 | 51.12% | 0.0000 | 54.75% | 0.0753 | 51.00% | 5.0471 | 26.60% | 4.9624 | 53.20% | 0.0865 | 36.60% | 0.0000 | 53.20% | 0.1654 | 38.20% | 0.0419 |
| 80 | 40.80% | 0.0000 | 52.00% | 0.0538 | 40.00% | 0.0000 | 45.40% | 0.0529 | 41.75% | 0.0000 | 46.37% | 0.0431 | 42.80% | 5.0888 | 21.00% | 5.1333 | 41.80% | 0.0909 | 35.80% | 0.0000 | 42.60% | 0.1643 | 29.80% | 0.0403 |
| 85 | 29.40% | 0.0000 | 43.00% | 0.0279 | 27.80% | 0.0000 | 40.00% | 0.0350 | 32.37% | 0.0000 | 40.37% | 0.0310 | 31.80% | 4.9434 | 16.00% | 5.0875 | 29.20% | 0.0959 | 33.00% | 0.0000 | 31.60% | 0.1772 | 25.00% | 0.0240 |
| 90 | 20.60% | 0.0000 | 36.20% | 0.0110 | 19.20% | 0.0000 | 34.00% | 0.0176 | 22.63% | 0.0000 | 33.25% | 0.0038 | 22.00% | 4.8818 | 10.60% | 5.3774 | 21.80% | 0.1009 | 27.40% | 0.0000 | 22.80% | 0.1930 | 17.40% | 0.0000 |
| 95 | 12.60% | 0.0000 | 30.20% | 0.0000 | 12.20% | 0.0000 | 28.40% | 0.0000 | 15.62% | 0.0000 | 28.00% | 0.0000 | 14.20% | 4.6761 | 5.80% | 6.1724 | 14.20% | 0.0986 | 22.00% | 0.0000 | 12.80% | 0.2031 | 12.40% | 0.0000 |
| 100 | 7.20% | 0.0000 | 25.00% | 0.0000 | 6.80% | 0.0000 | 21.40% | 0.0000 | 10.87% | 0.0000 | 22.38% | 0.0000 | 7.40% | 4.7027 | 4.00% | 6.4500 | 8.60% | 0.0930 | 18.20% | 0.0000 | 7.40% | 0.2973 | 8.00% | 0.0000 |

**Reading — where the risk reduction comes from, and where it does not.** For the binary-family contracts under the BASE regime the gated confidence IS the margin of the same distribution the prediction is computed from: with a ±16 perturbation, flipping a prediction requires the noisy probability to cross the 50/50 boundary, which caps the achievable confidence below 67 — so the BASE risk-coverage curve is informative only at tau = 60 (choice risk 0.0880 ungated -> 0.0406 at tau 60 -> 0.0000 at the pinned tau 75); every point at tau >= 70 is zero BY CONSTRUCTION of the noise bound, not by empirical discovery. The HEAVY regime (±45) removes that ceiling up to tau = 95 (choice risk 0.2160 ungated -> 0.0842 at tau 75 — errors REMAIN possible and observed at the operating point). For score, act and tool under the INDEPENDENT-confidence baseline the gate trades coverage without a modeled risk benefit — the confidence stream carries no information about the selection. Under the CORRELATED regime the confidence is derived from the noisy signal's own margin (the mechanism the binary family has intrinsically): act shows the trade-off (risk 0.0820 ungated -> 0.0000 decided at 37% coverage), tool likewise (0.1800 -> 0.0419 at 38% coverage), while the correlated score shows NO MAE benefit at its decided subset (4.844 -> 4.962) — a winner's-curse selection effect, not sampling noise: conditioning on a large noisy-weight margin selects instances whose opposing weights took larger perturbations. Whether a REAL engine's self-reported confidence behaves like the independent or the correlated regime is a calibration question about the engine, not a property the contract layer can supply.

## Threshold comparison: Learn-then-Test (deterministic, idealized)

Method: Learn-then-Test over the tau grid: for EACH threshold a Clopper-Pearson (1 - DELTA/K) upper bound on the calibration decided-subset error rate (K = |grid| = 12, Bonferroni union bound — no ordering assumptions; DELTA is the failure probability, ALPHA the target risk level); a threshold qualifies iff its bound <= ALPHA, and the qualifying threshold with the LARGEST coverage is selected. No qualifying threshold = the EMPTY SET. Deterministic split: even/odd index for the per-question datasets, even/odd SYSTEM for multi (all labels of a system stay together — never a label-parity split). ALPHA = 0.05 (target risk), DELTA = 0.05 (failure probability).

| contract | selected tau | calib n(decided) | CP upper bound (at DELTA/K) | test coverage | test risk |
|---|---|---|---|---|---|
| choice (base) | 70 | 160 | 0.0337 | 62.40% | 0.0000 |
| choice (HEAVY) | empty set | 0 | — | 0.00% | — |
| noul (base) | 70 | 145 | 0.0371 | 63.20% | 0.0000 |
| noul (HEAVY) | empty set | 0 | — | 0.00% | — |
| multi per label (base) | 70 | 240 | 0.0226 | 61.00% | 0.0000 |
| multi per label (HEAVY) | 90 | 137 | 0.0392 | 32.25% | 0.0078 |
| act (correlated) | 60 | 109 | 0.0490 | 42.80% | 0.0000 |
| tool (correlated) | empty set | 0 | — | 0.00% | — |

Idealization (stated, not hidden): exchangeability of the hash-derived units — a MODELING CHOICE (deterministic hashing of unique tags gives computationally i.i.d.-looking units); it does NOT certify tau on real traffic. One additional caveat for REAL multi traffic: the synthetic generator draws each label from its own hash stream (independent labels), so the per-label Binomial CP bound is valid HERE; on real traffic where labels within a system are correlated, the system-level split alone does not fix the effective sample size and per-label binomial bounds would OVERSTATE it.

Reading: with a Bonferroni union bound over the 12-point grid, certifying a risk bound of 5% needs at least 107 error-free decided CALIBRATION units (the 0-error Clopper-Pearson bound at failure probability 0.00417 only drops below 0.05 past that n) — a hard floor, not a soft tendency. Against that floor: choice/noul/multi (base) and act (correlated) clear it and certify (their zero-error tails have enough decided calibration units); multi (HEAVY) certifies tau = 90 with a NONZERO bounded test risk; choice and noul (HEAVY) return the empty set because their thresholds with >= 107 decided units incur too many errors while their low-error high-tau thresholds decide fewer units than the floor; tool (correlated) returns the empty set because its zero-error tail decides fewer than 107 calibration units.

## Structural misuse checks (contract layer)

| check | result |
|---|---|
| choice: decisions on loop-8 responses with a loop-5 calibration (honest call site) | 0 of 500 (MUST be 0 — proved in Lean: `wrong_loop_never_decides`) |
| noul: same check (its OWN `qtype: noul` calibration) | 0 of 500 (MUST be 0) |
| score: loop-8 responses decided at the loop-5 calib | 0 of 500 (MUST be 0) |
| act: loop-8 responses decided at the loop-5 calib | 0 of 500 (MUST be 0) |
| tool: loop-8 responses decided at the loop-5 calib | 0 of 500 (MUST be 0) |
| positive controls: the SAME call sites DO decide in-loop responses | choice 254/500, noul 255/500, score 255/500, act 266/500, tool 266/500 (each MUST be > 0) |
| conf-only exposure on loop-8 responses (a conf-only call site WOULD decide — the rejection is caused by the loop binding, not by low confidence; each MUST be > 0) | choice 257/500, noul 275/500, score 257/500, act 274/500, tool 242/500 |
| multi: the gate is the BARE-THRESHOLD lift — there is NO loop binding (no loop metadata exists at the structural layer), so no wrong-loop counter applies; this is a recorded design property, not a defect | — |
| binary: call-site payloads (the argmax marker) correct on every deciding base-regime call at the operating point | choice 254/254, noul 255/255 |
| score: decided PAYLOADS (from `decide_score`, BOTH confidence regimes) equaling the independently recomputed EV floor | 388/388 decided (payload is the VALUE, never the confidence) |
| score: decided payloads equaling the confidence (diagnostic) | 1/388 |
| act: decided payloads (from `decide_act`, BOTH regimes) equaling the computed min-exact-cost selection | 449/449 decided |
| tool: decided payloads (from `decide_tool`, BOTH regimes) equaling the engine-supplied selection | 457/457 decided |

## What these numbers do NOT license

- A probability licenses a statement about GROUPS of decisions, never about one decision (arXiv:2610.36311): a selective risk of a few percent is a property of this dataset's decided subset, not a promise about any single gated call.
- A gate's promise holds only with a lower bound checked on data LIKE ITS TRAFFIC: this dataset is a deterministic synthetic perturbation of the reference engine's readouts, not a real engine and not production traffic.
- ZERO observed selective risk does not mean zero error risk: the finite-sample CP upper bounds above stay in the few-percent range even at 0 observed errors, and under the BASE ±16 noise bound errors at tau >= 67 are IMPOSSIBLE by construction — the HEAVY regime exists precisely to keep the curve falsifiable.
- The multi gate has NO loop binding (binary-only K = 2, recorded design): the wrong-loop guarantees demonstrated for the bound contracts do NOT extend to multi.
- The lack of risk reduction under the INDEPENDENT-confidence baseline reflects that synthetic model, not evidence for or against gating score/act/tool on a real calibrated engine; the CORRELATED regime shows what a margin-tracking confidence could buy — with the winner's-curse caveat above for score.
- Results are specific to one calibration loop (t = 5) and fixed synthetic vocabularies/cost grids.
- The empirical layer never enters Lean: no claim in this report is a theorem, and nothing here changes the frozen vectors or the proof audit.
- Ground truth here is the CLEAN engine's own output (defined by construction), so the numbers measure robustness of the gated pipeline to readout perturbation — not alignment with any external reality.

## Reproduction

```
python3 conformance/eval_harness.py   # regenerates this report and the .json twin byte-identically
```

Requires a clean checkout of the repo tree containing this file (the script imports `conformance.py`, which pins the frozen-vector sha256 — this run executed against `ad5d039b65fbcf729e674882ac4bf5c9b164b0f08ff282fe491703c3a08cc320` — and `adapter.py`). Engine versions: the reference engine and the pin are the ones in `conformance/conformance.py` of that tree. Dataset parameters: tag prefix `eval-2026-11-28/<type>/<index>` (heavy: `eval-2026-11-28-heavy/...`), noise formula and bounds, tau grid, vocabularies, and the LTT split/alpha are all in the script header and the JSON twin (`docs/reports/eval-selective-risk-2026-11-28.json`).
