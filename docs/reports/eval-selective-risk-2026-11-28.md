# Eval: coverage vs selective risk for the gated contracts (#29)

Operating point: tau = 75 (the pinned binary threshold), calibration loop t = 5 (the frozen `*_conf_loop`). Gate semantics: decide iff tau <= confidence at the MATCHING loop, every contract type; abstention propagates (deferral, never a guess).

Protocol: selective classification — the RISK-COVERAGE TRADE-OFF is the reported quantity, never abstention alone (Chow 1970; El-Yaniv & Wiener 2010; Geifman & El-Yaniv 2017). Every number below is an EMPIRICAL claim about this synthetic dataset and the reference engine; none is a theorem.

## Dataset and engine

- **Reference engine**: `conformance.ReferenceEngine` — the same sha256 -> h0 -> LCG pin the frozen vectors use (A=1103515245, B=12345, M=2147483648, W=5, R=7).
- **Eval engine**: clean readout plus a deterministic sha256-derived perturbation in [-16, +16] per (question tag, loop) — a weaker model whose confidence and argmax deviate from the clean signal.
- **Ground truth**: defined BY CONSTRUCTION — the clean engine's argmax (binary/multi), floor of the clean exact EV (score), clean min-exact-cost action with the first-declared tie-break (act), clean max-score tool (tool) — all at the calibration loop.
- **Pipeline**: predictions built through `adapter.build`, gated through the honest call sites `adapter.decide` / `decide_score` / `decide_act` / `decide_tool` / `decide_multi` (loop binding and per-type calibration objects enforced).
- **Size**: 200 binary questions per type (choice, noul), 200 scalar scenarios each (score, act, tool), 100 multi systems x 4 labels = 400 label decisions.
- Fully deterministic: no RNG, no clock; rerunning `python3 conformance/eval_harness.py` reproduces this report byte-identically.

## Headline metrics at the operating point

| contract | n | decided | coverage | abstention | selective risk | ungated risk | risk reduction |
|---|---|---|---|---|---|---|---|
| choice (error rate) | 200 | 103 | 51.50% | 48.50% | 0.0000 | 0.0750 | +0.0750 |
| noul (error rate) | 200 | 103 | 51.50% | 48.50% | 0.0000 | 0.0900 | +0.0900 |
| score (MAE of value, 0-100 scale) | 200 | 103 | 51.50% | 48.50% | 4.8544 | 4.9950 | +0.1406 |
| act (wrong cheapest-action rate) | 200 | 102 | 51.00% | 49.00% | 0.1078 | 0.0850 | -0.0228 |
| tool (wrong-selection rate) | 200 | 110 | 55.00% | 45.00% | 0.1818 | 0.2000 | +0.0182 |
| multi (per-label error rate) | 400 | 211 | 52.75% | 47.25% | 0.0000 | 0.0900 | +0.0900 |

Selective risk = the metric AMONG DECIDED questions only; ungated risk = the same metric with the gate removed (tau = 0 baseline). Score risk is the mean absolute error of the predicted value against the clean EV floor (points on the 0-100 scale); all other rows are error rates.

## Risk-coverage curves

tau | choice coverage | choice selective risk || multi coverage | multi selective risk
---|---|---||---|---
0 | 100.00% | 0.0750 || 100.00% | 0.0900
25 | 100.00% | 0.0750 || 100.00% | 0.0900
40 | 100.00% | 0.0750 || 100.00% | 0.0900
50 | 100.00% | 0.0750 || 100.00% | 0.0900
60 | 81.00% | 0.0309 || 81.00% | 0.0123
70 | 65.00% | 0.0000 || 62.25% | 0.0000
75 | 51.50% | 0.0000 || 52.75% | 0.0000
80 | 43.00% | 0.0000 || 44.00% | 0.0000
85 | 30.00% | 0.0000 || 35.75% | 0.0000
90 | 18.50% | 0.0000 || 26.00% | 0.0000
95 | 9.50% | 0.0000 || 19.50% | 0.0000
100 | 6.50% | 0.0000 || 12.75% | 0.0000

Reading: as tau rises, coverage falls and selective risk falls with it — the gate trades coverage for reliability. The abstention rate alone would not show whether the retained decisions are actually better; the risk column is the point of the protocol.

**Where the risk reduction comes from, and where it does not.** For the binary-family contracts (choice, noul, multi per label) the gated confidence IS the margin of the same distribution the prediction is computed from: under the bounded perturbation model (+/-16), flipping a prediction requires the noisy probability to cross the 50/50 boundary, which caps the achievable confidence below ~67 — so from tau = 70 up the decided subset carries ZERO observed errors (choice risk 0.0750 ungated -> 0.0309 at tau 60 -> 0.0000 at the pinned tau 75, at ~52% coverage; multi per-label 0.0900 -> 0.0000). For score, act and tool the confidence is a SEPARATE quantity on its own stream — the same "separate quantities, not functionally determined by one another" precision the Lean contracts record — and this harness models it as INDEPENDENT of the selection signal. The gate then trades coverage without a modeled risk benefit (act: 0.0850 ungated vs 0.1078 decided; tool: 0.2000 vs 0.1818; score MAE: 4.995 vs 4.854 — all within sampling noise of no change): whether a REAL engine's self-reported confidence is empirically correlated with its selection accuracy is a calibration question about the engine, not a property the contract layer can supply.

## Structural misuse checks (contract layer)

| check | result |
|---|---|
| choice: decisions on loop-8 responses with a loop-5 calibration (honest call site) | 0 (MUST be 0 — proved in Lean: `wrong_loop_never_decides`) |
| noul: same check | 0 (MUST be 0) |
| choice: conf-only call-site exposure on loop-8 responses (conf >= tau) | 94 of 200 — the misuse the loop binding prevents |
| multi: per-label conf-only exposure on loop-8 readouts | 228 of 400 |
| score: decided payloads equaling the independently recomputed EV floor | 103/103 decided (payload is the VALUE, never the confidence) |
| score: decided payloads equaling the confidence (diagnostic) | 0/103 |
| act: decided payloads equaling the computed min-exact-cost selection | 102/102 decided |
| tool: decided payloads equaling the engine-supplied selection | 110/110 decided |

## What these numbers do NOT license

- A probability licenses a statement about GROUPS of decisions, never about one decision (arXiv:2610.36311): `selective risk 0.02` is a property of this dataset's decided subset, not a promise about any single gated call.
- A gate's promise holds only with a lower bound checked on data LIKE ITS TRAFFIC: this dataset is a deterministic synthetic perturbation of the reference engine's readouts, not a real engine and not production traffic.
- NO threshold is certified: Learn-then-Test and conformal risk control certify a threshold under EXCHANGEABILITY of the evaluation units. This dataset's perturbation terms are a deterministic function of the question tag, so exchangeability is an assumption we do not make — the comparison procedures were NOT run, and the pinned tau = 75 remains a calibration INPUT, not a certified output.
- The empirical layer never enters Lean: no claim below is a theorem, and nothing here changes the frozen vectors or the proof audit.
- Ground truth here is the CLEAN engine's own output (defined by construction), so the numbers measure robustness of the gated pipeline to readout perturbation — not alignment with any external reality.

## Reproduction

```
python3 conformance/eval_harness.py   # regenerates this report byte-identically
```

Requires a clean checkout of the repo tree containing this file (the script imports `conformance.py`, which pins the frozen-vector sha256, and `adapter.py`). Engine/data versions: the reference engine and the pin are the ones in `conformance/conformance.py` of that tree; the dataset parameters are in the script header.
