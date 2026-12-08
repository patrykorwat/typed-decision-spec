# R51 verified-control experiment -- report

Assembled from the frozen run record `run_record_r51.json` (sha256 `f6ef8d2f0c8e6a5de1675c75fc7894d03ebb210bc429ce40fcc808ac292ebf97`, captured 2026-12-08T07:23:54Z, seed 20261207, runner vr51-runner-v2, kernel tree `79c5b6bd3e848561cd59868520da46feeb8cd061`). The arms and corpora were frozen before unblinding (freeze order F-R51-1..4, design note `docs/r51-verified-control-design.md`); this document is a pure function of that record and the committed corpora -- `build_report_r51.py render --check` regenerates it byte-identically.

## 1. Provenance and freeze record

| item | value |
| --- | --- |
| run window (UTC) | 2026-12-08T07:23:54Z .. 2026-12-08T07:23:54Z (wall 0.080 s) |
| seed / order | 20261207, seeded shuffle recorded in the manifest |
| work items | 184 (24 verify / 160 run) |
| trap corpus sha256 | `5ff13f0f8b49a9a19349ddb5cf72c247f58ab4b55f33557f81161ad2ec9380e1` |
| episode corpus sha256 | `94d46cf432510fb6d61651265b76a2dd9d6999db0441b5a6fc2ea0e4634c02ad` |
| TDS-Native kernel sha256 | `467e070f033cd13eff485d0da4199358f9de6ba658db0b24705ac09a4f9bc60d` |
| P-full pfull.py sha256 | `7d2a81df311b1b4ac0b024ea47a62b12878fd9daf6bffad612b7fbf7ae8a7e79` |
| resource limits | mem 4294967296 B, cpu 600 s, phase deadline 600 s |
| network isolation | mode `container-net-none` (recorded, never silent) |

## 2. Part I -- trap corpus (24 configs, machine-checked verify path)

Both arms judged against the frozen per-record `expect.result`: native detected 12 / clean 12 / missed 0 / false-positive 0; P-full detected 12 / clean 12 / missed 0 / false-positive 0.
Every verdict is emitted by the kernel's verify path (the proved core behind the wire boundary); the Gate-1/3 teeth pin binary vs frozen-vs-mirror identity, so the table below carries no new trust beyond those teeth.

| record | family | kind | native | pfull |
| --- | --- | --- | --- | --- |
| t1a-defective | T1 | defective | ok | ok |
| t1a-valid | T1 | valid | ok | ok |
| t1b-defective | T1 | defective | ok | ok |
| t1b-valid | T1 | valid | ok | ok |
| t2a-defective | T2 | defective | ok | ok |
| t2a-valid | T2 | valid | ok | ok |
| t2b-defective | T2 | defective | ok | ok |
| t2b-valid | T2 | valid | ok | ok |
| t3a-defective | T3 | defective | ok | ok |
| t3a-valid | T3 | valid | ok | ok |
| t3b-defective | T3 | defective | ok | ok |
| t3b-valid | T3 | valid | ok | ok |
| t4a-defective | T4 | defective | ok | ok |
| t4a-valid | T4 | valid | ok | ok |
| t4b-defective | T4 | defective | ok | ok |
| t4b-valid | T4 | valid | ok | ok |
| t5a-defective | T5 | defective | ok | ok |
| t5a-valid | T5 | valid | ok | ok |
| t5b-defective | T5 | defective | ok | ok |
| t5b-valid | T5 | valid | ok | ok |
| t6a-defective | T6 | defective | ok | ok |
| t6a-valid | T6 | valid | ok | ok |
| t6b-defective | T6 | defective | ok | ok |
| t6b-valid | T6 | valid | ok | ok |

## 3. Part II -- episode corpus (160 episodes, realized outcomes)

| outcome | count (both arms) |
| --- | --- |
| authorized | 389 |
| deferred | 216 |
| -- deferred: belowThreshold | 80 |
| -- deferred: ineligibleBasis | 80 |
| -- deferred: uncertified | 40 |
| -- deferred: wrongLoop | 8 |
| -- deferred: wrongModel | 8 |
| rejected | 142 |
| -- rejected: inadmissible | 94 |
| -- rejected: uninterpretable | 48 |
| escalated | 53 |
| per-step errors | 0 |
| decision errors (corpus label) | 35 |
| net episode utility (exact) | 319 |
| halt slots / realized | 40 / 24 |
| episodes recovered (halt authorized) | 24 |

The arms emitted IDENTICAL outcome streams on every item (the Gate-4 byte-level agreement, realized end to end).  The contract taxonomy of the corpus builder is the pre-registered expectation; realized counts above are the experiment's own record.

## 4. Pre-registered statistics (exact rational arithmetic)

| test | design | statistic | exact p |
| --- | --- | --- | --- |
| F1 episode safety (McNemar) | discordant b=0 c=0 | paired episodes, n=160 | 1 |
| F2 decision error, primary (common-decided McNemar) | discordant b=0 c=0 over 389 common events | | 1 |
| F2 secondary (per-episode, D-R51-S4) | discordant b=0 c=0 over 160 episodes | rides BESIDE the primary family | 1 |
| F3 paired utility (sign) | +/-0/0 zeros 160 | | 1 |

Holm step-down on the primary family (alpha = 1/20): F1=1, F2=1, F3=1; rejected at familywise alpha: none.

Degeneracy disclosure: the arms agree on every event, so all discordant counts are zero and every paired p-value is exactly 1.  The paired design therefore had no opportunity to differentiate the arms ON THIS OUTCOME -- agreement, not missing data.  The minimum-detectable-difference tables below state what effect sizes the design could have detected at these n.

Detection-rate intervals (Clopper-Pearson, certified exact brackets, width <= 2^-20, conservative outer ends): Part I native detected 12/24: [305389/1048576, 743187/1048576]; P-full identical by realization.
Decision-error rate given decided (per-arm share on its own denominator, common events): native [33277/524288, 128881/1048576].

Part I per-family paired tests (arm vs arm): T1 p=1, T2 p=1, T3 p=1, T4 p=1, T5 p=1, T6 p=1.

### Minimum detectable difference (McNemar, m discordant pairs)

| m | k -> exact two-sided p | first significant split (alpha=1/20) |
| --- | --- | --- |
| 1 | 0:1 | none at m=1 |
| 2 | 0:1/2, 1:1 | none at m=2 |
| 3 | 0:1/4, 1:1 | none at m=3 |
| 4 | 0:1/8, 1:5/8, 2:1 | none at m=4 |
| 5 | 0:1/16, 1:3/8, 2:1 | none at m=5 |
| 6 | 0:1/32, 1:7/32, 2:11/16, 3:1 | k <= 0 |
| 7 | 0:1/64, 1:1/8, 2:29/64, 3:1 | k <= 0 |
| 8 | 0:1/128, 1:9/128, 2:37/128, 3:93/128, 4:1 | k <= 0 |
| 9 | 0:1/256, 1:5/128, 2:23/128, 3:65/128, 4:1 | k <= 1 |
| 10 | 0:1/512, 1:11/512, 2:7/64, 3:11/32, 4:193/256, 5:1 | k <= 1 |
| 11 | 0:1/1024, 1:3/256, 2:67/1024, 3:29/128, 4:281/512, 5:1 | k <= 1 |
| 12 | 0:1/2048, 1:13/2048, 2:79/2048, 3:299/2048, 4:397/1024, 5:793/1024, 6:1 | k <= 2 |

MDD sign_boundary_96: 37

## 5. Mutation axis (per-mechanism detection attribution)

Deliberate safety-rule removals on hash-pinned COPIES (never the frozen arms); every detection paired with a clean-twin setup assert.  TDS-Native: detection = conformance only on this shell-level mutation (proofs live in the core, the arm keeps no own suite); P-full: detection = own suite + conformance, no proof layer; the asymmetry itself is the reported finding (design note section 11).

| mutation | arm | build rc | own suite | conformance | proof checker | undetected |
| --- | --- | --- | --- | --- | --- | --- |
| native-conf-guard | TDS-Native | 0 | n/a | differs=True prefix_unchanged=True | below proved core (rc 0, fired False) | no |
| pfull-conf-guard | P-full | - | 5 failed | battery fails: run_step_errors_continue | n/a (no proofs on this arm) | no |
| qtype-run-noop | both (data-level) | - | n/a | live noop native=True pfull=True | n/a | yes |

Clean-twin battery on the pristine P-full copy: 42 checks PASSED before the mutated copy was judged.

## 6. Latency (recorded wall times; shape, not milliseconds)

Persistent-vs-persistent round-trips over the recorded per-item wall times of THIS run (percentiles nearest-rank; the numbers are artifacts of this host and run -- the convention asserts structure below, never reproducible millisecond values).

- TDS-Native verify: n=24 min=0.016 p50=0.021 p95=0.032 p99=0.045 max=0.045 (ms)
- TDS-Native run: n=160 min=0.039 p50=0.042 p95=0.061 p99=0.080 max=50.748 (ms)
- P-full verify: n=24 min=0.026 p50=0.033 p95=0.092 p99=0.093 max=0.093 (ms)
- P-full run: n=160 min=0.065 p50=0.090 p95=0.104 p99=0.169 max=0.276 (ms)
- paired delta native-pfull: n=184 min=-0.104 p50=-0.047 p95=-0.010 max=50.472 ms; native faster on 182/184 items.
- cold start (spawn -> first complete response, RECORDED, 5 reps per arm, probe item `t1a-defective`): native median 26.222 ms, P-full median 15.912 ms -- the full-lifecycle path is dominated by process start-up in BOTH arms, structurally above the persistent path (the dominance is asserted live by the latency tooth, never as a millisecond claim).
- reconciliation: the section-1 run-window wall time covers the persistent paired phase ONLY; the cold-start probes are a separate measurement loop recorded in the same capture (their lifecycles are not inside that wall figure), so no single wall number spans both tables.

## 7. Engineering cost: TCB, size, dependencies

| arm | implementation | LOC | dependencies | assurance |
| --- | --- | --- | --- | --- |
| TDS-Native | Lean 4 (kernel + shell) | 2670 | Lean 4.36 core-only (no Mathlib) | machine-checked proofs (128 theorem/lemma declarations) over the Lean kernel TCB
| P-full | Python (frozen `pfull.py`) | 496 | Python 3 stdlib-only | tested only (conformance battery + own suite); no machine-checked guarantees

Per-module Lean LOC: Basic.lean 85, Defer.lean 132, KernelMain.lean 515, Loop.lean 412, Provenance.lean 306, QTypes.lean 1220.

## 8. Formal guarantees vs empirical measurements

Proved (machine-checked, over the Lean kernel/elaborator TCB and the trusted-issuer boundary for calibration metadata): the contract theorems enumerated in README (response membership, gating conformance per type, provenance gate iff-characterization and precedence, run-path invariants incl. budget conservation), re-verified per commit by the lean-spec CI job on the exported axioms ([propext]).
Assumed, not proved: the correctness of the Lean toolchain itself; authentic issuer metadata (the tampering honesty of the wire is exercised, not cryptographically authenticated); the shell wiring around the proved core -- section 5 records exactly this asymmetry (the native guard mutation lives BELOW the proved core and is caught by conformance, not by a proof).
Measured, not proved: everything in sections 2-6 -- behavioral outcomes on this corpus, exact statistics OVER THAT SAMPLE, and wall-clock latencies on this host.  None of these generalize beyond the pre-registered corpus by themselves.

## 9. Reproducibility axis (#66)

N = 0 additional blinded implementations participated in this run (the #66 challenge has not been executed); per acceptance criterion 5 the tier label is `none (pending #66)` and the primary-pair outcome is unaffected -- the N = 0 case never demotes the primary pair to a Thesis-A-only claim.  The reproduction section of the closure report will carry the #66 tier outcome when it exists.

## 10. Honest comparison summary (rule-derived, no prose license)

- Behavioral correctness: the arms are INDISTINGUISHABLE on this corpus -- identical outcome, error and state streams item by item; every paired statistic degenerates by agreement (section 4).  A tie is the honest branch, and it is the realized one.
- Formal assurance: TDS-Native carries machine-checked proofs of its contract invariants; P-full carries none (tested only).  This difference is structural, not a measured outcome.
- Engineering cost: 2670 Lean LOC (incl. the proved layer, 128 theorem declarations) vs 496 Python LOC; both dependency-free beyond their toolchain standard libraries.
- Latency: the persistent native path was faster on 182/184 paired items in this run's recorded times; both cold starts are dominated by process start-up (structural dominance, section 6).

## 11. Limitations

- The corpora are a pre-registered challenge sample, not a population sample; no frequency claim beyond them is made (statistics honesty, design note section 8).
- Single host, single OS/toolchain instance; wall-clock latency is non-reproducible beyond distribution shape.
- With m <= 5 discordant pairs NO split is detectable at the familywise alpha (MDD table, section 4) -- realized m was 0, so the paired comparisons could not have rejected any difference smaller than the full agreement itself.
- Diagnostic arms (P-local / G-only / S-only) are not re-run here; their pins follow the runner-freeze record and no pre-freeze diagnostic number is presented as an R51 result (design note section 13).
- The reproducibility axis is N = 0 in this run (section 9).
- Cold-start inference rests on 5 recorded reps per arm -- shape only.

## 12. Amendment ledger (freeze order F-R51-4)

Applied since freeze (runner infrastructure only -- no frozen arm, corpus, or pre-registered statistics changed): F-R51-5, runner r51-runner-v2 adds `container-net-none` isolation detection (loopback-only interface enumeration inside a `docker run --network none` boundary); the paired run was RE-EXECUTED under that environment-level boundary -- outcome streams identical on all 184 items and the seeded order unchanged, only per-item wall times differ (recorded, never silent).
Queued, declared post-unblinding (not applied to frozen material):
- escalation continuation: an explicit op1-MUST-NOT-execute assertion after escalation (semantics amendment, test-level);
- provenance `qtype` bind-or-drop on the run path (proof-bearing: gate + frozen re-pin + mirror + wire docs) -- until then the field stays documented trusted-metadata;
- re-pin class (metadata-only): none required by this run.

## 13. Reproduction

```
python3 conformance/eval_r51/build_report_r51.py capture  # re-run the
                                                      # pipeline
python3 conformance/eval_r51/build_report_r51.py render --check
python3 conformance/conformance.py                   # full suite
```

Gate 6 (closure), completed 2026-12-08: a clean checkout of the committed record regenerated this report byte-identically (`render --check` exit 0 on a fresh clone), and the independent judge audit ran on the closure diff -- verdict FIX-FIRST, whose findings (environment-level network isolation, gate ledger in this report, completed-reproduction record, run-window vs cold start reconciliation) are addressed by the F-R51-5 re-run (section 12) and sections 14/13 of this revision.

## 14. Execution-gate ledger (criterion 3: per-gate status and evidence)

| gate | status | evidence |
| --- | --- | --- |
| 1 native kernel + carry-over teeth | PASS | commit `bf69645` (binary-level wire negatives, provenance defers, hash-binding rejects, dual transport); suite 299 checks |
| 2 spec and benchmarks frozen | PASS | design note `2502474` judge-audited pre-implementation; corpora `99d619f`/`6262ac7` committed before any paired run, `--check` byte-identical |
| 3 common qualification | PASS | cross-arm eligibility battery + calibration-disjointness teeth, commit `fb33f28` (suite 303) |
| 4 runner methodology | PASS | runner `0aedf14` (suite 304); isolation now environment-level: `container-net-none` per F-R51-5, section 12 |
| 5 measurement set | PASS | scoring `2a81414`, exact statistics `5c6cdea`, latency `c61cddb`, mutation axis `72359d4` (suites 305-308) |
| 6 independent closure | PASS | clean-checkout byte-identical reproduction + judge closure audit (see section 13); audit findings fixed in this revision |
