# R6 Cross-Arm Comparison Report (run_r3-2026-12-03 vs run_r6-armB-2026-12-03)

Run date: 2026-12-03 (CLI-pinned; no clock in comparison code paths)
Artifact: r6-comparison-v1 (docs/r6-multi-model-design.md section 6 (D-R6-6))
Shape: two-engines — the arms' confidence bases differ: declared-distribution-derived vs elicited-self-report.  Every delta is an ENGINE-OR-TIME delta: arm-A was captured before arm-B, the confound is not removable inside R6 and only a same-clock revisions-shape arm would separate it (judge A3).

## Arms and pins

- arm_A: run run_r3-2026-12-03, confidence basis declared-distribution-derived, dataset a53b0ba93948…, manifest sha 9789075f7628…, records sha db036a194a9e…, config sha e9ca2553786b…
- arm_B: run run_r6-armB-2026-12-03, confidence basis elicited-self-report, dataset a53b0ba93948…, manifest sha 85bafd5c7e16…, records sha 143789f62d29…, config sha 0c738ece0a02…
- paired units: 600 over the exact R3 join key; missing/duplicate keys refuse
- pinned tau: 75 (R3 taxonomy reused verbatim; arm-B is not gated per the R1 rule, its decided sets still follow the D-R3-8 classification)

## Paired correctness deltas per contract (decided-set intersection, judge B2)

### act
- decided sets: arm-A 142, arm-B 160, intersection 142 (judge B2: paired deltas live on the intersection only)
- accounting decided_A_only: 0 (none) — never silently dropped
- accounting decided_B_only: 18 (abstained (conf 47 < tau 75) x1, abstained (conf 51 < tau 75) x1, abstained (conf 52 < tau 75) x1, abstained (conf 53 < tau 75) x1, abstained (conf 54 < tau 75) x1, abstained (conf 58 < tau 75) x1, abstained (conf 62 < tau 75) x4, abstained (conf 65 < tau 75) x1, abstained (conf 67 < tau 75) x1, abstained (conf 69 < tau 75) x2, abstained (conf 71 < tau 75) x1, abstained (conf 74 < tau 75) x3) — never silently dropped
- discordant pairs: b=0, c=0 — zero discordant pairs on this contract's decided-set intersection — the exact McNemar test is undefined; rendered loud n/a, never a silent p = 1 (tooth 1 degenerate case)

### noul
- decided sets: arm-A 277, arm-B 279, intersection 277 (judge B2: paired deltas live on the intersection only)
- accounting decided_A_only: 0 (none) — never silently dropped
- accounting decided_B_only: 2 (abstained (conf 59 < tau 75) x1, abstained (conf 70 < tau 75) x1) — never silently dropped
- discordant pairs: b=0, c=0 — zero discordant pairs on this contract's decided-set intersection — the exact McNemar test is undefined; rendered loud n/a, never a silent p = 1 (tooth 1 degenerate case)

### tool
- decided sets: arm-A 160, arm-B 160, intersection 160 (judge B2: paired deltas live on the intersection only)
- accounting decided_A_only: 0 (none) — never silently dropped
- accounting decided_B_only: 0 (none) — never silently dropped
- discordant pairs: b=0, c=0 — zero discordant pairs on this contract's decided-set intersection — the exact McNemar test is undefined; rendered loud n/a, never a silent p = 1 (tooth 1 degenerate case)

## Invalid-output-rate delta (F2 basis; distinct from rejections, judge B3)

- invalid units: arm-A 0, arm-B 1 over 600 paired units (membership defined for EVERY unit — see the module docstring for the pairing-set decision)
- discordant membership pairs: b (arm-A ok, arm-B invalid) = 1; c (converse) = 0
- exact McNemar two-sided p: 1/1 = 1.0000

## Rejection counts per contract (own rows, never merged with taxonomy-invalid)

| contract | arm-A rejections | arm-B rejections |
|---|---|---|
| act | 0 | 0 |
| noul | 0 | 1 (no_usable_distribution x1) |
| tool | 0 | 0 |

## Statistical family (F1 + F2, Holm–Bonferron, judge A2)

- family size: 1 tests (F1 per contract with a defined test + F2); adjustment: Holm-Bonferron, exact Fractions (judge A2); flag level alpha = 1/20 — a flag fires on the ADJUSTED p below alpha AND the harmful direction

| test | surface | b | c | raw p | adjusted p | harmful dir | fires |
|---|---|---|---|---|---|---|---|
| F2_invalid_rate | all paired units | 1 | 0 | 1/1 | 1/1 | yes | no |

- excluded from the family (test UNDEFINED, loud): F1_accuracy:act — zero discordant pairs on this contract's decided-set intersection — the exact McNemar test is undefined; rendered loud n/a, never a silent p = 1 (tooth 1 degenerate case)
- excluded from the family (test UNDEFINED, loud): F1_accuracy:noul — zero discordant pairs on this contract's decided-set intersection — the exact McNemar test is undefined; rendered loud n/a, never a silent p = 1 (tooth 1 degenerate case)
- excluded from the family (test UNDEFINED, loud): F1_accuracy:tool — zero discordant pairs on this contract's decided-set intersection — the exact McNemar test is undefined; rendered loud n/a, never a silent p = 1 (tooth 1 degenerate case)
- harmful direction (judge A2): accuracy harmful = arm-B strictly worse on the discordant set (b > c); invalid-rate harmful = arm-B invalid > arm-A invalid.  Improvements are data rows, never flags.
- flags are ROWS in the report, not CI verdicts; engine-or-time confound disclosed in the header (judge A3)

## Calibration drift (D-R6-5, reused verbatim)

- shape: two-engines; information-bearing flags: 0

| contract | arm-A (tau/rule/cert) | arm-B (tau/rule/cert) | tau move | downgrade | eligibility A | eligibility B |
|---|---|---|---|---|---|---|
| act | 0/empirical-plug-in/False | 0/fixed-sequence-smallest-certified/True | 0→0 (delta 0) | False | eligible (tau=0) | not-eligible (no native distributions, R1 rule) |
| noul | 0/empirical-plug-in/False | 0/fixed-sequence-smallest-certified/True | 0→0 (delta 0) | False | eligible (tau=0) | not-eligible (no native distributions, R1 rule) |
| score | not_selectable | not_selectable | n/a | False | not eligible (not_selectable) | not-eligible (no native distributions, R1 rule) |
| tool | 0/fixed-sequence-smallest-certified/True | 0/fixed-sequence-smallest-certified/True | 0→0 (delta 0) | False | eligible (tau=0) | not-eligible (no native distributions, R1 rule) |

- F3_certification_downgrade: structural (expected in two-engines shape); surface: tool; information-bearing: False
- F4_gating_eligibility_loss: structural (expected in two-engines shape); surface: act, noul, tool; information-bearing: False

## Cross-arm comparison table per group

### act|calibration
| metric | arm-A | arm-B | delta (arm-B − arm-A) |
|---|---|---|---|
| n | 60 | 60 | 0 |
| decided | 55 | 60 | 5 |
| abstained | 5 | 0 | -5 |
| invalid | 0 | 0 | 0 |
| no_declared_distribution | 55 | 60 | 5 |
| abstention_rate | 5/60 = 0.0833 | 0/60 = 0.0000 | -1/12 = -0.0833 |
| invalid_rate | 0/60 = 0.0000 | 0/60 = 0.0000 | 0/1 = +0.0000 |
| latency_ms_p50 | 225 | 3720 | 3495 |
| latency_ms_p95 | 269 | 12445 | 12176 |
| cost_mode | tokens | proxy_bytes | n/a |
| selection_accuracy | 55/55 = 1.0000 | 60/60 = 1.0000 | 0/1 = +0.0000 |

### act|test
| metric | arm-A | arm-B | delta (arm-B − arm-A) |
|---|---|---|---|
| n | 100 | 100 | 0 |
| decided | 87 | 100 | 13 |
| abstained | 13 | 0 | -13 |
| invalid | 0 | 0 | 0 |
| no_declared_distribution | 87 | 100 | 13 |
| abstention_rate | 13/100 = 0.1300 | 0/100 = 0.0000 | -13/100 = -0.1300 |
| invalid_rate | 0/100 = 0.0000 | 0/100 = 0.0000 | 0/1 = +0.0000 |
| latency_ms_p50 | 223 | 3374 | 3151 |
| latency_ms_p95 | 267 | 8603 | 8336 |
| cost_mode | tokens | proxy_bytes | n/a |
| selection_accuracy | 87/87 = 1.0000 | 100/100 = 1.0000 | 0/1 = +0.0000 |

### noul|calibration
| metric | arm-A | arm-B | delta (arm-B − arm-A) |
|---|---|---|---|
| n | 80 | 80 | 0 |
| decided | 79 | 80 | 1 |
| abstained | 1 | 0 | -1 |
| invalid | 0 | 0 | 0 |
| no_declared_distribution | 0 | 0 | 0 |
| abstention_rate | 1/80 = 0.0125 | 0/80 = 0.0000 | -1/80 = -0.0125 |
| invalid_rate | 0/80 = 0.0000 | 0/80 = 0.0000 | 0/1 = +0.0000 |
| latency_ms_p50 | 229 | 2684 | 2455 |
| latency_ms_p95 | 264 | 5184 | 4920 |
| cost_mode | tokens | proxy_bytes | n/a |
| accuracy | 79/79 = 1.0000 | 80/80 = 1.0000 | 0/1 = +0.0000 |

### noul|test
| metric | arm-A | arm-B | delta (arm-B − arm-A) |
|---|---|---|---|
| n | 200 | 200 | 0 |
| decided | 198 | 199 | 1 |
| abstained | 2 | 0 | -2 |
| invalid | 0 | 1 | 1 |
| no_declared_distribution | 0 | 0 | 0 |
| abstention_rate | 2/200 = 0.0100 | 0/200 = 0.0000 | -1/100 = -0.0100 |
| invalid_rate | 0/200 = 0.0000 | 1/200 = 0.0050 | 1/200 = +0.0050 |
| latency_ms_p50 | 223 | 2767 | 2544 |
| latency_ms_p95 | 270 | 6451 | 6181 |
| cost_mode | tokens | proxy_bytes | n/a |
| accuracy | 198/198 = 1.0000 | 199/199 = 1.0000 | 0/1 = +0.0000 |

### tool|calibration
| metric | arm-A | arm-B | delta (arm-B − arm-A) |
|---|---|---|---|
| n | 60 | 60 | 0 |
| decided | 60 | 60 | 0 |
| abstained | 0 | 0 | 0 |
| invalid | 0 | 0 | 0 |
| no_declared_distribution | 60 | 60 | 0 |
| abstention_rate | 0/60 = 0.0000 | 0/60 = 0.0000 | 0/1 = +0.0000 |
| invalid_rate | 0/60 = 0.0000 | 0/60 = 0.0000 | 0/1 = +0.0000 |
| latency_ms_p50 | 224 | 2814 | 2590 |
| latency_ms_p95 | 261 | 5578 | 5317 |
| cost_mode | tokens | proxy_bytes | n/a |
| error_rate | 0/60 = 0.0000 | 0/60 = 0.0000 | 0/1 = +0.0000 |

### tool|test
| metric | arm-A | arm-B | delta (arm-B − arm-A) |
|---|---|---|---|
| n | 100 | 100 | 0 |
| decided | 100 | 100 | 0 |
| abstained | 0 | 0 | 0 |
| invalid | 0 | 0 | 0 |
| no_declared_distribution | 100 | 100 | 0 |
| abstention_rate | 0/100 = 0.0000 | 0/100 = 0.0000 | 0/1 = +0.0000 |
| invalid_rate | 0/100 = 0.0000 | 0/100 = 0.0000 | 0/1 = +0.0000 |
| latency_ms_p50 | 223 | 2782 | 2559 |
| latency_ms_p95 | 277 | 6334 | 6057 |
| cost_mode | tokens | proxy_bytes | n/a |
| error_rate | 0/100 = 0.0000 | 0/100 = 0.0000 | 0/1 = +0.0000 |

## Regression flags (pre-registered rows, not CI verdicts)

- information-bearing flags fired: 0
- F3_certification_downgrade: structural (expected in two-engines shape) (surface: tool; not counted as information-bearing)
- F4_gating_eligibility_loss: structural (expected in two-engines shape) (surface: act, noul, tool; not counted as information-bearing)

## Provenance

- harness sha256: eval_r3/build_report.py=31c24d0fbc07; eval_r3/metrics.py=b09731050b59; eval_r4/certify.py=674af792fb1f; eval_r6/build_comparison_report.py=98180d83a60a; eval_r6/per_arm_calibration.py=30df9ba1673e; eval_r6/per_arm_cards.py=418ec84a492d
- dev split unexecuted (D-R3-10); arm-A never re-run inside R6 (D-R6-1); R5 per-engine evaluation optional, attaches after the paired runner as a third view over the same schedule (D-R6-9)
- Two-reports convention (D-R3-15): this file belongs to the Real Model Evaluation Report family, computed by conformance/eval_r6 from committed capture artifacts; the Formal Conformance Report is a different artifact.  Conformance green says NOTHING about real-model quality, and vice versa.

## Traceability (D-R6-7)

- Every number above is derivable from the committed arm artifacts (records, manifests, configs, cards) by the committed modules; comparison-summary.json keeps the exact rational p-values beside every rendered decimal; `build_comparison_report.py --check` regenerates both files and compares byte-for-byte.
