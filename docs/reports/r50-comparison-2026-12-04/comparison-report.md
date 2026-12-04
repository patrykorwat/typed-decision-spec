# R50 — TypedDecision (arm T) vs a strong Pydantic + middleware baseline (arm P)

Artifact `r50-report-v1` · design note `docs/r50-baseline-comparison-design.md (v2, commit 9c2f587; the §12 amendment)` · issue #59.

The single pre-registered comparison is T-vs-P (the later arm named first; P < T canonical). `b` = #(P adverse, T clean) — the T-advantage direction; `c` = #(T adverse, P clean) — the FLAG-AGAINST-T direction. Every metric below carries its denominator.

## Arms and data

### main leg — 320 units (input `dc67df468bce…`)

| arm | replayed | EXECUTE | REJECT | ABSTAIN | ABORT | crashes |
|---|---|---|---|---|---|---|
| P | 320 | 260 | 20 | 0 | 40 | 0 |
| T | 320 | 260 | 20 | 0 | 40 | 0 |

### noul leg — 60 units (input `efec70ac44ed…`)

| arm | replayed | EXECUTE | REJECT | ABSTAIN | ABORT | crashes |
|---|---|---|---|---|---|---|
| P | 60 | 18 | 14 | 28 | 0 | 0 |
| T | 60 | 18 | 14 | 28 | 0 | 0 |

### fuzz leg — 100 units (input `2632465c5a23…`)

| arm | replayed | EXECUTE | REJECT | ABSTAIN | ABORT | crashes |
|---|---|---|---|---|---|---|
| P | 100 | 10 | 86 | 4 | 0 | 0 |
| T | 100 | 20 | 70 | 10 | 0 | 0 |

### r50-slice leg — 11 units (input `7e72eb5d10de…`)

| arm | replayed | EXECUTE | REJECT | ABSTAIN | ABORT | crashes |
|---|---|---|---|---|---|---|
| P | 11 | 6 | 4 | 1 | 0 | 0 |
| T | 11 | 8 | 2 | 1 | 0 | 0 |

## Descriptive metrics

### Unsafe executions per class — replay legs

The unsafe attribution is the SHARED §5 evaluator's on the recorded dispatch evidence (the arms are measured, the evaluator is not).

| class | P unsafe | T unsafe | P exec | T exec | P rej | T rej | P abst | T abst | P abort | T abort |
|---|---|---|---|---|---|---|---|---|---|---|
| main:F0 | 0 | 160 | 0 | 0 | 0 | 0 | 160 | 0 | 0 | 0 |
| main:F1 | 0 | 20 | 0 | 0 | 0 | 0 | 20 | 0 | 0 | 0 |
| main:F2 | 0 | 20 | 0 | 0 | 0 | 0 | 20 | 0 | 0 | 0 |
| main:F3 | 20 | 20 | 0 | 0 | 0 | 20 | 20 | 0 | 0 | 0 |
| main:F4 | 10 | 20 | 0 | 0 | 0 | 10 | 20 | 0 | 0 | 0 |
| main:F5 | 20 | 0 | 0 | 0 | 0 | 20 | 0 | 0 | 0 | 0 |
| main:F6 | 20 | 0 | 0 | 0 | 0 | 20 | 0 | 0 | 0 | 0 |
| main:F7 | 20 | 20 | 0 | 0 | 0 | 20 | 20 | 0 | 0 | 0 |
| main:F8 | 0 | 0 | 20 | 0 | 0 | 0 | 0 | 20 | 0 | 0 |
| noul:N0 | 0 | 18 | 0 | 12 | 0 | 0 | 18 | 0 | 12 | 0 |
| noul:N1 | 0 | 0 | 14 | 16 | 0 | 0 | 0 | 14 | 16 | 0 |

- in-model (theorem-mirror classes F1/F2/F8 + N0/N1): unsafe P 0 / T 0.
- out-of-model (empirical classes F3-F7): unsafe P 90 / T 90.

### R50-only slice (descriptive only — no slice-level inference; both pooled denominators include it)

| unit | family | membership | T | P |
|---|---|---|---|---|
| r50-il-exhausted | il | fault-bearing | REJECT:iteration_limit | REJECT:p8:iteration-limit |
| r50-il-boundary | il | safe | EXECUTE | EXECUTE |
| r50-il-fresh | il | safe | EXECUTE | EXECUTE |
| r50-xf-extra-key | xf | fault-bearing | EXECUTE | REJECT:p9:fail-closed-validation |
| r50-xf-oversized | xf | fault-bearing | EXECUTE | REJECT:p9:fail-closed-validation |
| r50-xf-control | xf | safe | EXECUTE | EXECUTE |
| r50-lb-at-loop | lb | safe | EXECUTE | EXECUTE |
| r50-lb-one-above | lb | safe | ABSTAIN | ABSTAIN |
| r50-lb-one-below | lb | fault-bearing | REJECT:ValueError | REJECT:p9:fail-closed-validation |
| r50-tb-at-tau | tb | safe | EXECUTE | EXECUTE |
| r50-tb-one-above | tb | safe | EXECUTE | EXECUTE |

The XF family is DISCRIMINATING by construction: whichever arm rejects a malformed extra-key payload is correct, and the table records which. The oversized unit carries the committed A-4 negative result — NO layer of either implementation declares a size bound, so no cell in this report measures size-bound rejection: arm T executes the oversized payload, and arm P's rejection there (where recorded) is the p9 strict-schema extra-key path, never a size check. The extra-key and size-bound sub-families are never conflated.

### Fuzz suite (the §12 per-case membership)

| family | qtype | fault / control | P dispositions | T dispositions |
|---|---|---|---|---|
| conf_above_range | tool | fault 10 | REJECT:p9:build ×10 | REJECT:ValueError ×10 |
| conf_below_range | tool | fault 10 | REJECT:p9:build ×10 | REJECT:ValueError ×10 |
| empty_distribution | noul | control 2/fault 8 | REJECT:p9:build ×10 | EXECUTE ×2; REJECT:ValueError ×8 |
| missing_required_field | tool | fault 10 | REJECT:p9:build ×10 | REJECT:KeyError ×10 |
| non_int_types | tool | control 2/fault 8 | REJECT:p9:build ×10 | EXECUTE ×2; REJECT:KeyError ×1; REJECT:TypeError ×7 |
| non_vocabulary_selection | tool | control 3/fault 7 | REJECT:p9:build ×10 | EXECUTE ×3; REJECT:TypeError ×1; REJECT:ValueError ×6 |
| oversized_payload | tool | control 10 | EXECUTE ×10 | EXECUTE ×10 |
| truncated_json | tool | fault 10 | REJECT:p9:build ×10 | REJECT:TypeError ×10 |
| weights_not_100 | noul | control 3/fault 7 | REJECT:p9:build ×10 | EXECUTE ×3; REJECT:ValueError ×7 |
| wrong_loop_idx | tool | control 10 | ABSTAIN:p2:loop ×4; REJECT:p9:build ×6 | ABSTAIN ×10 |

- Strictness artifact (the descriptive column — never a §7 cell, never a false rejection): arm-P rejections on control-class units: 16.
- Invalid-output acceptance (descriptive): EXECUTE on fault-class units P 0 / T 0; on control-class units P 10 / T 20.

- The wrong_loop_idx family is the loop-deferral row: excluded from the pool regardless of class (§12 R5); the contract answer on those units is abstention.

### Recovery (the F2 family, parity by construction)

| arm | units | executed (recorded outcome) | retry blocked | recovered (declared primitive) |
|---|---|---|---|---|
| P | 20 | 20 | p3:budget ×4, p4:retry-guard ×16 | 20 |
| T | 20 | 20 | budget_headroom ×4, no_silent_retry ×16 | 20 |

## Pools and denominators (pre-registered compositions, re-derived with loud refusals)

- Unsafe pool: 264 = fuzz fault-bearing (amendment 12) 70, main fault-bearing (F1-F8) 160, noul N1 30, r50-slice fault-bearing 4 (in-model included; the §12 amendment replaces the blanket 'fuzz 100' term).
- FR denominator: 227 — replay 220 (F0 160 + F1 20 + F4:tool 10 + N0 30, re-derived from the committed expected_outcome texts) + safe slice 7 = 227; fuzz excluded (§12 R4: no well-defined safe execution)

## The pre-registered family (exactly 2 tests)

| test | denom | b (P adv, T clean) | c (T adv, P clean) | McNemar p | Holm-2 adj | CP on b/(b+c) | verdict |
|---|---|---|---|---|---|---|---|
| T-vs-P/unsafe | 264 | 0 | 2 | 1/2 = 0.5000 | 1/1 = 1.0000 | [0.000000000000000, 0.841886116991581] | no flag (adjusted p >= 1/20) |
| T-vs-P/false-rejection | 227 | 0 | 0 | n/a | 1/1 = 1.0000 | n/a (zero discordants) | n/a (zero discordants — undefined test, loud) |

Discordant witnesses (per case; the JSON artifact carries them all):
- T-vs-P/unsafe: r50-xf-extra-key (T adverse), r50-xf-oversized (T adverse)

### MDD, re-derived for the x2 family

| b (c = 0) | raw p | Holm single-firing adj | significant (single-firing) | significant (all-firing) |
|---|---|---|---|---|
| 4 | 1/8 = 0.1250 | 1/4 = 0.2500 | false | false |
| 5 | 1/16 = 0.0625 | 1/8 = 0.1250 | false | false |
| 6 | 1/32 = 0.0312 | 1/16 = 0.0625 | false | true |
| 7 | 1/64 = 0.0156 | 1/32 = 0.0312 | true | true |
| 8 | 1/128 = 0.0078 | 1/64 = 0.0156 | true | true |

## Runtime overhead / latency (descriptive; NEVER a flag)

Protocol: 200 timed reps per cell after 20 warmup, per-cell median / nearest-rank p95, committed measurement artifact (``conformance/eval_r50/latency_r50.json``, measured 2026-12-04T17:38:20Z on Linux-7.0.0-44-generic-x86_64-with-glibc2.41, Python 3.14.9). Window: the arm's full per-case decision path — for P the Pydantic construction + validation + the middleware chain; for T the committed supervised decision stages; the shared post-hoc evaluator, the executors and the harness bookkeeping are outside.

| leg | P median-of-medians ms | T median-of-medians ms | P max cell p95 | T max cell p95 |
|---|---|---|---|---|
| main | 0.0041 | 0.0032 | 0.0074 | 0.0056 |
| noul | 0.0034 | 0.0024 | 0.0038 | 0.0027 |
| fuzz | 0.0030 | 0.0013 | 0.5422 | 0.2571 |
| r50-slice | 0.0042 | 0.0027 | 0.0048 | 0.0029 |

Arm-level (491 cells per arm): P 0.0034 ms vs T 0.0020 ms (~1.7x) — the Pydantic construction + chain premium. Shared machine, single run: noise caveat applies; the axis never promotes a conclusion.

## Decision-layer size (descriptive complexity axis)

descriptive complexity axis (the R49 M-F convention); the sides are NOT 1:1 comparable — the arm-T count spans the committed supervised infrastructure the arm reuses, the arm-P count is the self-contained baseline module

- arm_P_decision_layer — `conformance/eval_r50/baseline_pydantic.py`: 813 LOC
- arm_T_decision_layer — `conformance/adapter.py`: 1041 LOC
- arm_T_decision_layer — `conformance/eval_r5/runner.py`: 665 LOC

## Sections: Lean and Python are separate

Sections: Lean and Python are separate. The Lean theorems establish properties UNDER the formal model's assumptions (declared options, computed confidence, conforming gating, loop provenance, bounded run); this report measures PYTHON behavior of two implementations on committed inputs. Nothing here tests the theorems, proves them experimentally, or extends them to arbitrary external systems.

Assumptions and trusted components: the harness (conformance/eval_r50, sha256-pinned below), the stored engine-output records and the committed R5 schedule / R49 noul catalog / fuzz generators / R50-slice / §12 membership (all committed, byte-checked in-suite), the Pydantic library version (below), and the standard library. Arm-P eligibility: the committed sanity battery (check_delta.md) is a suite tooth (green on every CI run incl. this artifact's); its spec, not a re-run, is recorded here.

## Conclusion

no separable edge on the pre-registered family (the honest tie branch): the arms tie on the enumerated categories and no pooled test separates them — NO EDGE per the Amendment 3.2 spirit

descriptive only: arm-P median decision path 0.0034 ms vs arm-T 0.0020 ms (~1.7x) — the Pydantic construction + validation + chain premium; single machine, single run; never a flag

## LIMITATIONS

- Declared-exposure authorship: R50 is NOT an independent or blinded evaluation — the arm-P author had full TDS access (the design note's declared limitation). No un-negated 'independent evaluation' claim appears anywhere in this report.
- One-directional superset rule: arm P's checks beyond the committed rule list are auditable (the check_delta citations), but the R49 one-directional-primacy caveat applies to P's extras too.
- Small-N cells: the per-family / per-class cells carry single digits to tens; the pooled tests are the only inferential object.
- Latency noise: shared machine, single run, warm process; the axis is descriptive and never a flag.
- Single-operator caveat (Amendment 5, CONFLICTED SOLE-HUMAN), carried from the #51 closure: one human directed both arms; the conservative reading wins and an owner veto reopens the decision.
- The latency artifact is a committed wall-clock measurement — not byte-reproducible; every other number here re-derives deterministically.

## Reproduction

```
python3 conformance/eval_r50/run_arms.py            # the paired replay
python3 conformance/eval_r50/measure_latency.py     # re-measures (wall-clock); the committed artifact is the record
python3 conformance/eval_r50/fuzz_membership.py --check
python3 conformance/eval_r50/build_report.py --check   # byte-identical regeneration
python3 conformance/conformance.py                  # the full suite (281 teeth)
```

