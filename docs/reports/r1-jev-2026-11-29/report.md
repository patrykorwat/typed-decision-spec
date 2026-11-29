# R1 sample run — TypeSafe Jev (jev-1.14.0), 2026-11-29

Official R1-tier sample run of the capture layer (`conformance/capture/`, #43 M2 step 2),
over the committed 60-case input fixture `conformance/capture/fixtures/r1-sample-v1.json`.

## Manifest pins (manifest.json)

| field | value |
|---|---|
| tier | `R1` |
| provider / model | `typesafe` / `jev-latest` (alias) |
| revision | `jev-1.14.0` — confirmed per-request: all 240 response bodies carry `"model": "jev-1.14.0"` (resolved-alias pin evidence, R1-D1) |
| api_version | `v1` |
| calibration_version | `c156286b19a7efdcbe550e52d060a26712a3813ac1f79177412b14c393069964` (frozen conformance vectors pin) |
| input_fixture_hash | `73b6e0289718d8bc0fe8e1226b77382ff1958ff5f69720d4cb201feaebc68838` |
| capture_git_sha | `706ec12c46c535ac275a06511faf1bb88189142c` (clean tree — tier R1 refuses dirty) |
| nondeterminism | declared; repeats N=3 per case, stability reported (R1-D7) |
| retry policy | max_retries 2, backoff 1 s, retryable {429,500,502,503,504} |

Request envelope: `{model, state, questions:{name:question}}`, one question per request
(M2 step-1 live finding); multi cases are N sub-requests, one per label.

## Volume and transport

- 60 cases → 80 sub-requests (multi = 10 cases × 3 labels) × 3 repeats = **240
  requests, 240 records**.
- Transport: **240/240 ok on the first attempt** (retry_count 0 everywhere), no 429/5xx/timeouts.
- Latency: median 218 ms, p90 248 ms, max 425 ms (total 53 s of engine time).

## Normalization outcomes

| qtype | records | normalized ok | rejections |
|---|---|---|---|
| choice | 30 | 30 | — |
| noul | 30 | 30 | — |
| multi (sub-records) | 90 | 90 | — |
| act | 30 | 30 | — |
| tool | 30 | 30 | — |
| score | 30 | 0 | **30 × `zero_probability`** |

Score: live distributions contain exact 0.0 levels → the committed R1-D4
`zero_probability` policy rejects every score case. Recorded as data, never silently
dropped: on this engine, score is **not eligible for confidence gating** until the
policy changes (expected from the M2 step-1 probe; the sample run confirms it at scale).

## Live stability (R1-D9(ii) — reported, not gated)

160 repeat pairs (2 per (case_id, sub_index) group across N=3 repeats):

- **Decision-level stability: 160/160 (100%).** choice/noul argmax never flips
  (40/40), act/tool selected tool/action never changes (40/40), multi per-label
  YES/NO verdicts never flip (60/60).
- Exact normalized equality: 54/160 — probability levels jitter numerically between
  repeats (confidence Δ mean 1.43, max 5 on the ×100 integer grid). The engine is
  temperature-0-declared but not bit-deterministic; downstream gating must tolerate
  grid-level jitter (conf 74 vs 75 straddles the 75 hard-answer boundary — a real
  operating-point risk to carry into R3).
- Conf distributions (normalized ok records): choice n=30 min 33 / median 50 / max 77;
  noul n=30 min 54 / median 57 / max 59. At τ=75 (K=2 hard-answer boundary) only
  2/30 choice records would decide; noul would abstain on every record.

## Reproducibility (R1-D9(i) — offline replay, gated)

`capture.py --replay records.jsonl --fixture r1-sample-v1.json`:
**replay OK — prompt_hash and ok-record normalization reproduced exactly**
(240/240 records; re-derivation from stored raw_text is deterministic).

## What this run does NOT license

- Sandbox only (R1-D8): paper decisions, no irreversible actions executed.
- No gold labels, no accuracy/ECE claims (#44 owns the labeled dataset).
- Score-type gating ineligibility is a policy fact on THIS engine revision, not a
  claim about score generally.
- Stability is repeat-level agreement of the same prompt; it is not correctness.

## Files

- `manifest.json` — run manifest (schema: `conformance/capture/schema.json`).
- `records.jsonl` — 240 records, one per request (full attempts, raw_text).
- `summary.json` — compiled from the log after the run (R1-D2).
- `report.md` — this file.
