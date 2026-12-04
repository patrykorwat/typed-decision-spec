# R6 per-arm card — A (run_r3-2026-12-03)

Run date: 2026-12-03 (CLI-pinned; no clock in card code paths)
Card: r6-arm-card-v1 (docs/r6-multi-model-design.md section 4 (D-R6-4)); every metric number is the R3 report machinery verbatim (build_report.build_summary) — the card adds NO recomputed metric; the eval_r6 additions are the identity/pins block, the basis statement, the gating rows, the per-group elicited captions and the bridged cost axis (n/a rendering lives in eval_r6 ONLY, judge B6/F1)

## Arm identity and pins

- arm label: A; confidence basis: declared-distribution-derived (pre-registered; cross-checked against the run manifest's authorship disclosure — a mismatch refuses)
- gating eligibility: eligible (declared distributions; per-contract rows below)
- run tier: R3
- engine: provider='typesafe' model='jev-latest' requested revision='jev-1.14.0' api_version='v1' (resolved revision: 'jev-1.14.0')
- base_url: 'https://api.typesafe.ai/v1/systemone'
- decoding: {"seed": null, "temperature": 0, "top_p": 1}; nondeterminism: 'declared deterministic (temperature 0); headline N=1 per case (D-R3-11)'
- retry policy: {"backoff_s": 1, "max_retries": 2, "retryable_status_codes": [429, 500, 502, 503, 504]}
- calibration_version: 'c156286b19a7efdcbe550e52d060a26712a3813ac1f79177412b14c393069964' (config source echo: 'c156286b19a7efdcbe550e52d060a26712a3813ac1f79177412b14c393069964')
- dataset_sha256: a53b0ba939489000434f0e4868f7649326566282960837ca0374600a08b799fe (cross-checked against the frozen manifest at card build — drift refuses)
- splits executed: calibration, test (dev NOT executed by the default runner, D-R3-10)
- repeats: N=1 (D-R3-11 headline N=1)
- executed units: 600 planned / 600 records joined (completeness asserted against the run manifest — a partial run refuses)
- calibration config: R4 canonical artifact, sha256=e9ca2553786b8ddbe5fab1301a966ad5c541094f44f86b58f0ffa055bf3ca6b6 (loader-validated)
- run manifest sha256=9789075f7628b1f7568a7e5a2250c43ddb0e4f673ee500ebf780d3ce62a0b69b; records sha256=db036a194a9e0bf52fce04cc5323bbc0462e4d1e278921f49fa0086416966357
- usage shape: jev (input_tokens/output_tokens); blocks present on 600/600 records
- harness sha256: eval_r3/build_report.py=31c24d0fbc07; eval_r3/metrics.py=b09731050b59; eval_r6/per_arm_calibration.py=30df9ba1673e; eval_r6/per_arm_cards.py=418ec84a492d

## Confidence basis statement

- basis: declared-distribution-derived — the confidence derives from the engine's native declared distributions (Jev); no elicited caption is rendered on any table

## Gating eligibility (R1 rule; from the arm's committed R4 config)

| contract | rule | tau | certified | gating eligibility |
|---|---|---|---|---|
| noul | empirical-plug-in | 0 | False | eligible (tau=0) |
| score | None | n/a | None | not eligible (not_selectable) |
| act | empirical-plug-in | 0 | False | eligible (tau=0) |
| tool | fixed-sequence-smallest-certified | 0 | True | eligible (tau=0) |

## Totals (D-R3-8 taxonomy, reconciled)

- n=600 decided=579 abstained=21 invalid=0 no_declared_distribution=302 (decided + abstained + invalid = n asserted)

## test: Held-out (test) — headline

### noul|test
- counts (D-R3-8 taxonomy, reconciled): n=200 decided=198 abstained=2 invalid=0 no_declared_distribution=0
- shared:
    - abstention_rate 2/200 = 0.0100; invalid_rate 0/200 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=223 p95=270 over n_ok=200
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, Jev input-only billing, D-R3-12): total_input_tokens=97926 over n=200 executed units; per executed unit 97926/200 = 489.6300
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit 97034/198 = 490.0707 over n=198
- contract metrics (decided units; denominators printed):
    - accuracy 198/198 = 1.0000
    - ECE (scheme=noul5, exact integer arithmetic, D-R3-3): 19118/198 = 96.5556 over N=198
          bins [lo,hi) with the FINAL edge inclusive — n / correct / mean_conf:
            [70,80):  n=1  correct=1  mean_conf=77/1 = 77.0000
            [80,90):  n=2  correct=2  mean_conf=177/2 = 88.5000
            [90,100):  n=195  correct=195  mean_conf=19062/195 = 97.7538
            empty bins: [50,60), [60,70)
    - NLL (only over p(gold) > 0, zero-policy WITHOUT clamps, D-R3-4): mean 0.0251 over n=198 units; zero-probability-on-gold hard failures: 0 (counted separately, prominent)
    - Brier (exact, D-R3-5): 4620/1980000 = 0.0023 (sum_k (p_k - 100*y_k)^2 / (10000*N))

### act|test
- counts (D-R3-8 taxonomy, reconciled): n=100 decided=87 abstained=13 invalid=0 no_declared_distribution=87
- shared:
    - abstention_rate 13/100 = 0.1300; invalid_rate 0/100 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=223 p95=267 over n_ok=100
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, Jev input-only billing, D-R3-12): total_input_tokens=51534 over n=100 executed units; per executed unit 51534/100 = 515.3400
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit 44990/87 = 517.1264 over n=87
- contract metrics (decided units; denominators printed):
    - selection_accuracy 87/87 = 1.0000
    - cost_regret (exactCostNum basis, D-R3-6): sum_exact_num=0 hundredths over n=87 decided; mean 0/87 = 0.0000 (= 0.0000 on the /100 display scale); selection comes from the adapter's act call site, never re-argmin'ed

### tool|test
- counts (D-R3-8 taxonomy, reconciled): n=100 decided=100 abstained=0 invalid=0 no_declared_distribution=100
- shared:
    - abstention_rate 0/100 = 0.0000; invalid_rate 0/100 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=223 p95=277 over n_ok=100
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, Jev input-only billing, D-R3-12): total_input_tokens=77593 over n=100 executed units; per executed unit 77593/100 = 775.9300
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit 77593/100 = 775.9300 over n=100
- contract metrics (decided units; denominators printed):
    - next_step_error (D-R3-7): correct=100 wrong_step=0 unlisted=0 over n=100; error_rate 0/100 = 0.0000
        note: unlisted = selected outside the declared vocabulary (next step undefined); wrong_step = selected != gold; 'would the invocation succeed' is NOT measured (D-R3-7)

## calibration: Calibration — tuning inputs, not evidence (D-R3-10)

### noul|calibration
- counts (D-R3-8 taxonomy, reconciled): n=80 decided=79 abstained=1 invalid=0 no_declared_distribution=0
- shared:
    - abstention_rate 1/80 = 0.0125; invalid_rate 0/80 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=229 p95=264 over n_ok=80
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, Jev input-only billing, D-R3-12): total_input_tokens=39847 over n=80 executed units; per executed unit 39847/80 = 498.0875
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit 39362/79 = 498.2532 over n=79
- contract metrics (decided units; denominators printed):
    - accuracy 79/79 = 1.0000
    - ECE (scheme=noul5, exact integer arithmetic, D-R3-3): 7658/79 = 96.9367 over N=79
          bins [lo,hi) with the FINAL edge inclusive — n / correct / mean_conf:
            [90,100):  n=79  correct=79  mean_conf=7737/79 = 97.9367
            empty bins: [50,60), [60,70), [70,80), [80,90)
    - NLL (only over p(gold) > 0, zero-policy WITHOUT clamps, D-R3-4): mean 0.0209 over n=79 units; zero-probability-on-gold hard failures: 0 (counted separately, prominent)
    - Brier (exact, D-R3-5): 922/790000 = 0.0012 (sum_k (p_k - 100*y_k)^2 / (10000*N))

### act|calibration
- counts (D-R3-8 taxonomy, reconciled): n=60 decided=55 abstained=5 invalid=0 no_declared_distribution=55
- shared:
    - abstention_rate 5/60 = 0.0833; invalid_rate 0/60 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=225 p95=269 over n_ok=60
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, Jev input-only billing, D-R3-12): total_input_tokens=30696 over n=60 executed units; per executed unit 30696/60 = 511.6000
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit 28191/55 = 512.5636 over n=55
- contract metrics (decided units; denominators printed):
    - selection_accuracy 55/55 = 1.0000
    - cost_regret (exactCostNum basis, D-R3-6): sum_exact_num=0 hundredths over n=55 decided; mean 0/55 = 0.0000 (= 0.0000 on the /100 display scale); selection comes from the adapter's act call site, never re-argmin'ed

### tool|calibration
- counts (D-R3-8 taxonomy, reconciled): n=60 decided=60 abstained=0 invalid=0 no_declared_distribution=60
- shared:
    - abstention_rate 0/60 = 0.0000; invalid_rate 0/60 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=224 p95=261 over n_ok=60
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, Jev input-only billing, D-R3-12): total_input_tokens=45374 over n=60 executed units; per executed unit 45374/60 = 756.2333
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit 45374/60 = 756.2333 over n=60
- contract metrics (decided units; denominators printed):
    - next_step_error (D-R3-7): correct=60 wrong_step=0 unlisted=0 over n=60; error_rate 0/60 = 0.0000
        note: unlisted = selected outside the declared vocabulary (next step undefined); wrong_step = selected != gold; 'would the invocation succeed' is NOT measured (D-R3-7)

## Scope statements

- contract types with NO rows in this run (loudly listed, never silently dropped): choice, multi, score — the pinned dataset has no units of these types in the executed splits (O2 scope note, D-R3-14)
- O3 cost note: token counts are printed ONLY when EVERY record of the group carries a usable usage block; any gap flips the group to the deterministic request-bytes proxy, loudly labeled, never mixed (D-R3-12).
- Two-reports convention (D-R3-15): this card is part of the Real Model Evaluation Report family, computed by conformance/eval_r6 from committed capture records; the Formal Conformance Report is a different artifact.

## Traceability (D-R3-14)

- Every number above is derivable from the committed records + committed cases by the committed modules (the R3 machinery, reused verbatim; the runner never read the golds).  arm_<label>-card.json keeps the raw counts beside every derived quantity; `per_arm_cards.py --check` regenerates both files and compares byte-for-byte.
