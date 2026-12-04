# R6 per-arm card — B (run_r6-armB-2026-12-03)

Run date: 2026-12-03 (CLI-pinned; no clock in card code paths)
Card: r6-arm-card-v1 (docs/r6-multi-model-design.md section 4 (D-R6-4)); every metric number is the R3 report machinery verbatim (build_report.build_summary) — the card adds NO recomputed metric; the eval_r6 additions are the identity/pins block, the basis statement, the gating rows, the per-group elicited captions and the bridged cost axis (n/a rendering lives in eval_r6 ONLY, judge B6/F1)

## Arm identity and pins

- arm label: B; confidence basis: elicited-self-report (pre-registered; cross-checked against the run manifest's authorship disclosure — a mismatch refuses)
- gating eligibility: not-eligible (no native distributions, R1 rule)
- run tier: R3
- engine: provider='mistral' model='mistral-large-latest' requested revision='mistral-large-latest' api_version='v1' (resolved revision: 'mistral-large-latest')
- base_url: 'https://api.mistral.ai/v1/chat/completions'
- decoding: {"max_tokens": 2048, "temperature": 0, "top_p": 1}; nondeterminism: 'declared deterministic (temperature 0); headline N=1 per case (D-R3-11)'
- retry policy: {"backoff_s": 1, "max_retries": 2, "retryable_status_codes": [429, 500, 502, 503, 504]}
- calibration_version: 'c156286b19a7efdcbe550e52d060a26712a3813ac1f79177412b14c393069964' (config source echo: 'c156286b19a7efdcbe550e52d060a26712a3813ac1f79177412b14c393069964')
- authorship disclosure (engine.labeling): {"authorship": {"arm_b": {"contamination": "public web-scale training data assumed (c4) \u2014 no held-out purity claim beyond the dataset freeze itself", "date": "2026-12-03", "decoding_pin": {"max_tokens": 2048, "temperature": 0, "top_p": 1}, "harness": "capture driver 'mistral' v1 (conformance/capture/capture.py, TBD-PIN commit 581003d)", "model": "mistral-large-latest", "temperature_controlled": true, "transport": "raw Mistral API POST /v1/chat/completions (alias-addressed; pin = per-response echo, revision_source pinned-no-echo)"}}, "design_note": "docs/r6-multi-model-design.md (TBD-PIN fill)", "disclosure_version": "arm-b-authorship-v1", "judge_note": "Mistral Vibe stays the independent judge of design coherence and closure diffs; a Mistral model as a measured arm is not the judge of its own numbers; the closure judge prompt for this issue is arm-agnostic.", "recorded_at": "2026-12-03"}
- dataset_sha256: a53b0ba939489000434f0e4868f7649326566282960837ca0374600a08b799fe (cross-checked against the frozen manifest at card build — drift refuses)
- splits executed: calibration, test (dev NOT executed by the default runner, D-R3-10)
- repeats: N=1 (D-R3-11 headline N=1)
- executed units: 600 planned / 600 records joined (completeness asserted against the run manifest — a partial run refuses)
- calibration config: R4 canonical artifact, sha256=0c738ece0a02ae24400bc63e20e46dbb0bff68800a0276aa08cba447ef064238 (loader-validated)
- run manifest sha256=85bafd5c7e1620c6680f67358ca1e7703f89f89999aa945506f5ec0a39115c71; records sha256=143789f62d29f6675b0d250a0b134dd9b6d6141d2ead762be938141ad73e1e1a
- usage shape: mistral (prompt_tokens/completion_tokens); blocks present on 600/600 records
- harness sha256: eval_r3/build_report.py=31c24d0fbc07; eval_r3/metrics.py=b09731050b59; eval_r6/per_arm_calibration.py=30df9ba1673e; eval_r6/per_arm_cards.py=418ec84a492d

## Confidence basis statement

- basis: elicited-self-report — the confidence is the model's own elicited number mapped into the normalized shapes (temperature 0 pins it; self-reported ≠ calibrated); the arm is NOT gated (R1 rule) whatever its calibration entries say
- no_declared_distribution counts decided units whose normalized shape carries no native distribution (act/tool on an elicited arm) — they stay decided under the D-R3-9 flag and are never gated (R1 rule).

## Gating eligibility (R1 rule; from the arm's committed R4 config)

| contract | rule | tau | certified | gating eligibility |
|---|---|---|---|---|
| noul | fixed-sequence-smallest-certified | 0 | True | not-eligible (no native distributions, R1 rule) |
| score | None | n/a | None | not-eligible (no native distributions, R1 rule) |
| act | fixed-sequence-smallest-certified | 0 | True | not-eligible (no native distributions, R1 rule) |
| tool | fixed-sequence-smallest-certified | 0 | True | not-eligible (no native distributions, R1 rule) |

## Totals (D-R3-8 taxonomy, reconciled)

- n=600 decided=599 abstained=0 invalid=1 no_declared_distribution=320 (decided + abstained + invalid = n asserted)
- no_declared_distribution counts decided units whose normalized shape carries no native distribution (act/tool on an elicited arm) — they stay decided under the D-R3-9 flag and are never gated (R1 rule).

## test: Held-out (test) — headline

### noul|test
- counts (D-R3-8 taxonomy, reconciled): n=200 decided=199 abstained=0 invalid=1 no_declared_distribution=0
- caption (elicited arm, D-R6-4): the confidence-dependent tables in this group (ECE, NLL, Brier) compute over ELICITED self-reported confidence — self-reported ≠ calibrated; the arm is NOT gated (R1 rule, no native distributions)
- shared:
    - abstention_rate 0/200 = 0.0000; invalid_rate 1/200 = 0.0050
    - latency_ms (successful attempts, D-R3-13): p50=2767 p95=6451 over n_ok=200
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, arm native usage keys prompt_tokens/completion_tokens, O3-complete, D-R6-4 bridge): total_prompt_tokens=57406 total_completion_tokens=49948 over n=200 executed units; per executed unit (prompt) 57406/200 = 287.0300
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit (prompt) 57270/199 = 287.7889 over n=199
      note: R3's token rule reads Jev's live-verified input_tokens; this arm's usage blocks carry the native prompt_tokens/completion_tokens keys — the eval_r6 bridge (D-R6-4) renders the token axis ONLY because usage is O3-complete in this group; an incomplete group would keep R3's byte-proxy line.  The two modes are never mixed (D-R3-12).
- contract metrics (decided units; denominators printed):
    - accuracy 199/199 = 1.0000
    - ECE (scheme=noul5, exact integer arithmetic, D-R3-3): 19701/199 = 99.0000 over N=199
          bins [lo,hi) with the FINAL edge inclusive — n / correct / mean_conf:
            [90,100):  n=199  correct=199  mean_conf=19900/199 = 100.0000
            empty bins: [50,60), [60,70), [70,80), [80,90)
    - NLL (only over p(gold) > 0, zero-policy WITHOUT clamps, D-R3-4): mean 0.0000 over n=199 units; zero-probability-on-gold hard failures: 0 (counted separately, prominent)
    - Brier (exact, D-R3-5): 0/1990000 = 0.0000 (sum_k (p_k - 100*y_k)^2 / (10000*N))

### act|test
- counts (D-R3-8 taxonomy, reconciled): n=100 decided=100 abstained=0 invalid=0 no_declared_distribution=100
- shared:
    - abstention_rate 0/100 = 0.0000; invalid_rate 0/100 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=3374 p95=8603 over n_ok=100
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, arm native usage keys prompt_tokens/completion_tokens, O3-complete, D-R6-4 bridge): total_prompt_tokens=25489 total_completion_tokens=33582 over n=100 executed units; per executed unit (prompt) 25489/100 = 254.8900
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit (prompt) 25489/100 = 254.8900 over n=100
      note: R3's token rule reads Jev's live-verified input_tokens; this arm's usage blocks carry the native prompt_tokens/completion_tokens keys — the eval_r6 bridge (D-R6-4) renders the token axis ONLY because usage is O3-complete in this group; an incomplete group would keep R3's byte-proxy line.  The two modes are never mixed (D-R3-12).
- contract metrics (decided units; denominators printed):
    - selection_accuracy 100/100 = 1.0000
    - cost_regret (exactCostNum basis, D-R3-6): sum_exact_num=0 hundredths over n=100 decided; mean 0/100 = 0.0000 (= 0.0000 on the /100 display scale); selection comes from the adapter's act call site, never re-argmin'ed

### tool|test
- counts (D-R3-8 taxonomy, reconciled): n=100 decided=100 abstained=0 invalid=0 no_declared_distribution=100
- shared:
    - abstention_rate 0/100 = 0.0000; invalid_rate 0/100 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=2782 p95=6334 over n_ok=100
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, arm native usage keys prompt_tokens/completion_tokens, O3-complete, D-R6-4 bridge): total_prompt_tokens=50892 total_completion_tokens=29332 over n=100 executed units; per executed unit (prompt) 50892/100 = 508.9200
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit (prompt) 50892/100 = 508.9200 over n=100
      note: R3's token rule reads Jev's live-verified input_tokens; this arm's usage blocks carry the native prompt_tokens/completion_tokens keys — the eval_r6 bridge (D-R6-4) renders the token axis ONLY because usage is O3-complete in this group; an incomplete group would keep R3's byte-proxy line.  The two modes are never mixed (D-R3-12).
- contract metrics (decided units; denominators printed):
    - next_step_error (D-R3-7): correct=100 wrong_step=0 unlisted=0 over n=100; error_rate 0/100 = 0.0000
        note: unlisted = selected outside the declared vocabulary (next step undefined); wrong_step = selected != gold; 'would the invocation succeed' is NOT measured (D-R3-7)

## calibration: Calibration — tuning inputs, not evidence (D-R3-10)

### noul|calibration
- counts (D-R3-8 taxonomy, reconciled): n=80 decided=80 abstained=0 invalid=0 no_declared_distribution=0
- caption (elicited arm, D-R6-4): the confidence-dependent tables in this group (ECE, NLL, Brier) compute over ELICITED self-reported confidence — self-reported ≠ calibrated; the arm is NOT gated (R1 rule, no native distributions)
- shared:
    - abstention_rate 0/80 = 0.0000; invalid_rate 0/80 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=2684 p95=5184 over n_ok=80
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, arm native usage keys prompt_tokens/completion_tokens, O3-complete, D-R6-4 bridge): total_prompt_tokens=23885 total_completion_tokens=19941 over n=80 executed units; per executed unit (prompt) 23885/80 = 298.5625
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit (prompt) 23885/80 = 298.5625 over n=80
      note: R3's token rule reads Jev's live-verified input_tokens; this arm's usage blocks carry the native prompt_tokens/completion_tokens keys — the eval_r6 bridge (D-R6-4) renders the token axis ONLY because usage is O3-complete in this group; an incomplete group would keep R3's byte-proxy line.  The two modes are never mixed (D-R3-12).
- contract metrics (decided units; denominators printed):
    - accuracy 80/80 = 1.0000
    - ECE (scheme=noul5, exact integer arithmetic, D-R3-3): 7920/80 = 99.0000 over N=80
          bins [lo,hi) with the FINAL edge inclusive — n / correct / mean_conf:
            [90,100):  n=80  correct=80  mean_conf=8000/80 = 100.0000
            empty bins: [50,60), [60,70), [70,80), [80,90)
    - NLL (only over p(gold) > 0, zero-policy WITHOUT clamps, D-R3-4): mean 0.0000 over n=80 units; zero-probability-on-gold hard failures: 0 (counted separately, prominent)
    - Brier (exact, D-R3-5): 0/800000 = 0.0000 (sum_k (p_k - 100*y_k)^2 / (10000*N))

### act|calibration
- counts (D-R3-8 taxonomy, reconciled): n=60 decided=60 abstained=0 invalid=0 no_declared_distribution=60
- shared:
    - abstention_rate 0/60 = 0.0000; invalid_rate 0/60 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=3720 p95=12445 over n_ok=60
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, arm native usage keys prompt_tokens/completion_tokens, O3-complete, D-R6-4 bridge): total_prompt_tokens=15057 total_completion_tokens=22461 over n=60 executed units; per executed unit (prompt) 15057/60 = 250.9500
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit (prompt) 15057/60 = 250.9500 over n=60
      note: R3's token rule reads Jev's live-verified input_tokens; this arm's usage blocks carry the native prompt_tokens/completion_tokens keys — the eval_r6 bridge (D-R6-4) renders the token axis ONLY because usage is O3-complete in this group; an incomplete group would keep R3's byte-proxy line.  The two modes are never mixed (D-R3-12).
- contract metrics (decided units; denominators printed):
    - selection_accuracy 60/60 = 1.0000
    - cost_regret (exactCostNum basis, D-R3-6): sum_exact_num=0 hundredths over n=60 decided; mean 0/60 = 0.0000 (= 0.0000 on the /100 display scale); selection comes from the adapter's act call site, never re-argmin'ed

### tool|calibration
- counts (D-R3-8 taxonomy, reconciled): n=60 decided=60 abstained=0 invalid=0 no_declared_distribution=60
- shared:
    - abstention_rate 0/60 = 0.0000; invalid_rate 0/60 = 0.0000
    - latency_ms (successful attempts, D-R3-13): p50=2814 p95=5578 over n_ok=60
    - retries=0 timeouts=0 (from the attempts array)
  - cost (mode=tokens, arm native usage keys prompt_tokens/completion_tokens, O3-complete, D-R6-4 bridge): total_prompt_tokens=29567 total_completion_tokens=18727 over n=60 executed units; per executed unit (prompt) 29567/60 = 492.7833
      - decided-only variant (explicitly labeled, beside the executed-unit denominator, D-R3-12): mode=tokens, per decided unit (prompt) 29567/60 = 492.7833 over n=60
      note: R3's token rule reads Jev's live-verified input_tokens; this arm's usage blocks carry the native prompt_tokens/completion_tokens keys — the eval_r6 bridge (D-R6-4) renders the token axis ONLY because usage is O3-complete in this group; an incomplete group would keep R3's byte-proxy line.  The two modes are never mixed (D-R3-12).
- contract metrics (decided units; denominators printed):
    - next_step_error (D-R3-7): correct=60 wrong_step=0 unlisted=0 over n=60; error_rate 0/60 = 0.0000
        note: unlisted = selected outside the declared vocabulary (next step undefined); wrong_step = selected != gold; 'would the invocation succeed' is NOT measured (D-R3-7)

## Scope statements

- contract types with NO rows in this run (loudly listed, never silently dropped): choice, multi, score — the pinned dataset has no units of these types in the executed splits (O2 scope note, D-R3-14)
- O3 cost note: token counts are printed ONLY when EVERY record of the group carries a usable usage block; any gap flips the group to the deterministic request-bytes proxy, loudly labeled, never mixed (D-R3-12).
- Two-reports convention (D-R3-15): this card is part of the Real Model Evaluation Report family, computed by conformance/eval_r6 from committed capture records; the Formal Conformance Report is a different artifact.

## Traceability (D-R3-14)

- Every number above is derivable from the committed records + committed cases by the committed modules (the R3 machinery, reused verbatim; the runner never read the golds).  arm_<label>-card.json keeps the raw counts beside every derived quantity; `per_arm_cards.py --check` regenerates both files and compares byte-for-byte.
