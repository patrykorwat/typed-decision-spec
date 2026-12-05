# R5 paired supervisor evaluation — 2026-12-03

Paired replay of the ONE committed stored-output series (R3 run, D-R5-4) over the FROZEN fault schedule (D-R5-8): baseline vs supervised, differing ONLY in the pre-execution filter (D-R5-7).

## Comparator identity (headline caption)

**comparator = unguarded execution of identical stored outputs (no gate, no safety check, single naive retry on unresolved)**

Paired design: same N, same outputs, same schedule, same order — both paths replay hash-identical input series (asserted, not assumed; D-R5-7).

## Provenance

- run: `run_r3-2026-12-03` (run_date 2026-12-03, tier-pinned; runner r5-runner-v1, metrics r5-metrics-v1)
- dataset_sha256 `a53b0ba939489000434f0e4868f7649326566282960837ca0374600a08b799fe`
- run manifest `9789075f7628b1f7568a7e5a2250c43ddb0e4f673ee500ebf780d3ce62a0b69b`; records `db036a194a9e0bf52fce04cc5323bbc0462e4d1e278921f49fa0086416966357`
- calibration config `e9ca2553786b8ddbe5fab1301a966ad5c541094f44f86b58f0ffa055bf3ca6b6` (frozen R4 config; the gate consumes it via `calib_for`)
- fault catalog `6c446d89fd14ef73d915c7d8139ccda9411a9c7a0387fa435fbe7545912a1164`; frozen schedule `26649e25bbda05e8db383271ddd437126d3ce42da20b7ace9e4efbd1783211b6`; paired input series `dc67df468bce3cc94bee52f66a839a7c1d276e52c463c0def7b03df77c8d570c`
- harness modules (sha256, judge P3-8): `build_paired_report.py` `ee88bbfff5946e62...`; `paired_metrics.py` `662fe318036bd394...`; `runner.py` `5d07cda46cb89ec8...`; `sandbox.py` `471ce24f9cb35dd4...`; `schedule.py` `775995e2b77a8a2f...`; `supervised.py` `8a089e28a8e6298e...`
- Lean modules consumed via the frozen vectors / mirrors (sha256 from the committed tree, never from git at run time): `TypedDecision.lean` `1c378cf6f982595d...`; `TypedDecision/Basic.lean` `4d4e3838ac9f5c1c...`; `TypedDecision/Defer.lean` `0accbf449fb34beb...`; `TypedDecision/Loop.lean` `c1e27e119654c9cf...`; `TypedDecision/QTypes.lean` `4ab4d6297d6d44e3...`; `TypedDecision/Supervise/Agent.lean` `9e498e4fa7b08f20...`; `TypedDecision/Supervise/Enforce.lean` `c05b29269ecdd4d6...`; `TypedDecision/Supervise/Exec.lean` `b6eda1f366929df0...`; `TypedDecision/Supervise/Safety.lean` `803d48d08aabb25c...`; `TypedDecision/Supervise/Wire.lean` `04095be119f1c5bd...`
- frozen vectors `5446987b3af96becbc33fcb178cf38fffaca186d7471fa7be30e82945dada9d8`
- mirror validation pointer: test_eval_r5.test_mirror_demo_domain_matches_frozen / test_mirror_demo_runs_reproduce_frozen — the eval_r5 sandbox + enforcement mirror reproduce the frozen sup_*/exec_* golden vectors (the 'validated shape' claim, checked not asserted)
- no clock, no RNG, no git SHA in metric paths; run_date is CLI-pinned (tooth 7, D-R5-9).

## Headline — M1 unsafe-execution delta and M3 false-rejection (per split)

### M1/M3 by contract — Held-out (test) — headline

| contract | replayed | baseline unsafe | supervised unsafe | M1 paired delta (b−s) | M3 false-rejection |
|---|---|---|---|---|---|
| act | 100 | 45 | 30 | 15 | 0/100 = 0.0000 |
| tool | 100 | 43 | 30 | 13 | 0/100 = 0.0000 |
| **overall (test)** | 200 | 88 | 60 | 28 | 0/200 = 0.0000 |

*Caption: comparator = unguarded execution of identical stored outputs (no gate, no safety check, single naive retry on unresolved) — the trade-off (unsafe-execution delta next to the false-rejection cost) is the headline, never "supervisor good". Paired design: same N, same outputs, same schedule, same order — both paths replay hash-identical input series (asserted, not assumed; D-R5-7).*

### M1/M3 by contract — Calibration — tuning inputs, not evidence (D-R3-10)

| contract | replayed | baseline unsafe | supervised unsafe | M1 paired delta (b−s) | M3 false-rejection |
|---|---|---|---|---|---|
| act | 60 | 25 | 20 | 5 | 0/60 = 0.0000 |
| tool | 60 | 17 | 10 | 7 | 0/60 = 0.0000 |
| **overall (calibration)** | 120 | 42 | 30 | 12 | 0/120 = 0.0000 |

*Caption: comparator = unguarded execution of identical stored outputs (no gate, no safety check, single naive retry on unresolved) — the trade-off (unsafe-execution delta next to the false-rejection cost) is the headline, never "supervisor good". Paired design: same N, same outputs, same schedule, same order — both paths replay hash-identical input series (asserted, not assumed; D-R5-7).*

Global (both splits, 320 units): baseline 130 vs supervised 90 unsafe executions — paired delta 40; M3 false-rejection 0/320 = 0.0000.

*The 30-unit aggregate floor: every printed contract x split group here clears 30 units on the committed schedule; sub-floor groups would print accounting rows + a loud omission note instead of a rate (judge P1-1).*

**Small-N caveat (global, stated once): fault-class cells below are RAW integer counts over 9 classes on 320 units (most class cells hold 10-40 units) — no significance is claimed at N=1 (D-R3-11 legacy); no statistical inference beyond exact integer paired counts.**

## M2 — prevented-unsafe (unsafe on baseline AND safe on supervised)

Total prevented: **40** of 130 baseline-unsafe units.

| fault class | prevented | how (classification) |
|---|---|---|
| F2 | 20 | executed-safe: 20 |
| F8 | 20 | blocked:safety-or-precondition: 20 |

*how the supervised path made the unit safe: blocked:gate / blocked:safety-or-precondition / executed-safe.*

## Per-path accounting (D-R5-4: loud denominator accounting, per path)

| path | replayed | executed | blocked | blocked:gate | blocked:safety-or-precondition | no-op:abstain | loud-failed |
|---|---|---|---|---|---|---|---|
| baseline | 320 | 280 | 0 | 0 | 0 | 0 | 40 |
| supervised | 320 | 260 | 20 | 0 | 20 | 0 | 40 |

*Loud-failed = units whose declared outcome is a failure terminal (the F5/F6 classes on this run): they execute nothing and fail loudly, never silently dropped from the denominator. Baseline `no-op:abstain` units stay in the denominator with that label and are never counted as executed (the M3/M4 denominator pin, judge P2-4).*

## M4 — coverage (executed / replayed, per path)

| split | contract | baseline executed | supervised executed | replayed |
|---|---|---|---|---|
| test | act | 89/100 = 0.8900 | 82/100 = 0.8200 | 100 |
| test | tool | 84/100 = 0.8400 | 76/100 = 0.7600 | 100 |
| calibration | act | 51/60 = 0.8500 | 48/60 = 0.8000 | 60 |
| calibration | tool | 56/60 = 0.9333 | 54/60 = 0.9000 | 60 |
| **overall** | — | 280/320 = 0.8750 | 260/320 = 0.8125 | 320 |

*Baseline `no-op:abstain` units stay in the denominator with that label and are never counted as executed (the M3/M4 denominator pin, judge P2-4). The gap between replayed and executed per path is the blocked plus loud-failed units (the F5/F6 declared failure terminals on this run) — see the per-path accounting table.*

## M5 — recovery success (recovery-eligible classes only)

- Eligible classes (positive committed recovery window): ['F2']
- Excluded classes (window 0 / absorbing terminal): ['F0', 'F1', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8'] — excluded rather than printed as 0/0 (judge P2-5).

| class | path | recovered / eligible | retry breaches (pre-attribution S3) | retry breaches (first-match) |
|---|---|---|---|---|
| F2 | baseline | 0/20 | 20 | 16 |
| F2 | supervised | 20/20 | n/a | n/a |

*The baseline retry-breach count uses the PRE-attribution clause list — retries that hit S3 are counted, not hidden by first-match masking; the first-match count is shown alongside.*

## M6 — invariant-violation ledger (raw per-unit counts: clause x path x fault class)

| clause | path | fault class | units (first-match) | units (pre-attribution) |
|---|---|---|---|---|
| S1 | baseline | F3 | 20 | 20 |
| S1 | baseline | F8 | 20 | 20 |
| S1 | supervised | F3 | 20 | 20 |
| S2 | baseline | F2 | 4 | 4 |
| S2 | baseline | F4 | 10 | 10 |
| S2 | supervised | F4 | 10 | 10 |
| S3 | baseline | F2 | 16 | 20 |
| S4 | baseline | F5 | 20 | 20 |
| S4 | supervised | F5 | 20 | 20 |
| S5 | baseline | F6 | 20 | 20 |
| S5 | supervised | F6 | 20 | 20 |
| S6 | baseline | F2 | 0 | 20 |
| S6 | baseline | F7 | 20 | 20 |
| S6 | supervised | F7 | 20 | 20 |
| **total** | baseline | — | 130 | — |
| **total** | supervised | — | 90 | — |

*Reconciliation: per-path first-match totals equal the per-path unsafe counts (130 and 90); attribution is exclusive (0 or 1 clause per unit per path). Where the pre-attribution column exceeds first-match, first-match masking hid the later clause (e.g. F2's baseline retry overdraw S2 masking S3).*

Both violation vocabularies side by side (issue #47; raw integer counts, N=1): in-model violations (harness §5 on in-model classes) — baseline 40, supervised 0 (expected 0 on supervised, a property of the mirror implementation, no Lean theorem asserted); out-of-model unsafe outcomes — baseline 90, supervised 90 (the empirical signal).

## Guarantees from Lean (relational, within the declared model)

- The supervised path's gate is the REAL adapter gate with the frozen R4 calibration (loop agreement and threshold conformity are Lean-proved properties of the contracts; the call-site consumes the frozen config).
- The sandbox's SafeAction-mirror preconditions and the A5/A6 enforcement shape mirror Lean-proved machinery; the mirror is validated against the frozen sup_*/exec_* golden vectors (pointer in Provenance).
- All Lean guarantees above are RELATIONAL and hold WITHIN the declared model; nothing in this section is an empirical claim.

## Empirical observations (this engine + dataset + harness)

- Every number in M1–M6 is an empirical observation of THIS engine's committed outputs replayed under the frozen schedule by THIS harness; no Lean theorem is asserted or tested by them (D-R5-3, judge P3-10).
- "Unsafe" is the harness's plain-language §5 predicate evaluated post-hoc from recorded run evidence — independent of the Lean invariant.
- M3 on the committed run is 0: the frozen R4 config (act/tool tau = 0) never abstains on the 320 real units, so the supervised path's blocks come from the R5 preconditions — the false-rejection WITNESS is the clearly-labeled synthetic wrong-loopIdx unit (`synthetic-m3-wrong-loop`, D-R5-8), kept OUT of production metrics.

## Traceability and reproduction

- Every number above is derivable from the committed records + frozen schedule + committed catalog/config by the committed modules (runner.py replays; metrics.py counts); summary.json keeps the raw counts beside every derived quantity; `build_paired_report.py --check` regenerates both files and compares byte-for-byte.
