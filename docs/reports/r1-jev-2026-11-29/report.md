# R1 sample run — TypeSafe Jev (jev-1.14.0), 2026-11-29

Official R1-tier sample run of the capture layer (`conformance/capture/`, #43 M2 step 2),
over the committed 60-case input fixture `conformance/capture/fixtures/r1-sample-v1.json`.

**Revision note (2026-12-03, #43 closure judge round).** The zero-probability
policy was revised (R1-D4 revision 2): exact 0.0 probability levels are ACCEPTED
on the integer mirror scale (the live API emits them; the issue's live-correction
section had already struck the "no-zero grid" caveat) and recorded as
normalization notes. The committed `records.jsonl` was re-derived OFFLINE from
its stored `raw_text` under the current policy (`capture.py --renormalize` —
deterministic, no network; raw bytes / attempts / latency / request ids
untouched) and the offline replay reproduces it exactly. Numbers below are
recomputed from the re-normalized log; the stability section now carries
explicit per-type denominators and the score treatment (the retired policy
counted score rejection==rejection pairs as agreement, which inflated the
earlier headline to 160/160).

## Manifest pins (manifest.json)

| field | value |
|---|---|
| tier | `R1` |
| provider / model | `typesafe` / `jev-latest` (alias) |
| revision | `jev-1.14.0` — resolved per-request: all 240 response bodies carry `"model": "jev-1.14.0"` (`resolved_revisions` in summary.json) |
| api_version | `v1` |
| calibration_version | `c156286b19a7efdcbe550e52d060a26712a3813ac1f79177412b14c393069964` (frozen conformance vectors pin) |
| input_fixture_hash | `73b6e0289718d8bc0fe8e1226b77382ff1958ff5f69720d4cb201feaebc68838` |
| capture_git_sha | `706ec12c46c535ac275a06511faf1bb88189142c` (clean tree — tier R1 refuses dirty) |
| nondeterminism | declared; repeats N=3 per case, stability reported (R1-D7) |
| retry policy | max_retries 2, backoff 1 s, retryable {429,500,502,503,504} |

**Alias-resolution guarantee (R1-D1).** The API accepts ONLY model aliases
(`jev-latest` / `jev-preview`, live-verified at the M2 step-1 probe) — a
request-level revision pin is impossible on this endpoint. The pin is therefore
enforced by (a) the per-response echo, stored verbatim in every record's
`raw_text`, and (b) a run-level refusal: the capture layer extracts the
resolved `model` of every ok record and FAILS LOUDLY if one run mixes
resolutions (`test_capture_mixed_resolved_revision_refused`). An alias move
cannot silently straddle two revisions inside a run; across runs the per-record
echo keeps the offline replay exact.

Request envelope: `{model, state, questions:{name:question}}`, one question per request
(M2 step-1 live finding); multi cases are N sub-requests, one per label.

## Volume and transport

- 60 cases → 80 sub-requests (multi = 10 cases × 3 labels) × 3 repeats = **240
  requests, 240 records**.
- Transport: **240/240 ok on the first attempt** (retry_count 0 everywhere), no 429/5xx/timeouts.
- Latency: median 218 ms, p90 247 ms, max 425 ms (total 53 s of engine time).

## Normalization outcomes

| qtype | records | normalized ok | rejections |
|---|---|---|---|
| choice | 30 | 30 | — |
| noul | 30 | 30 | — |
| multi (sub-records) | 90 | 90 | — |
| act | 30 | 30 | — |
| tool | 30 | 30 | — |
| score | 30 | 30 | — |

**All six QTypes normalize: 240/240 ok, zero rejections** under the R1-D4
policy revision 2. Score responses carry exact 0.0 levels (recorded per level
as normalization notes, never dropped); score confidence is the engine-supplied
adapter input scaled to the mirror scale (Phase B semantics), and the predicted
value is COMPUTED as the EV floor of the distribution (the engine's `score`
field is ignored). Score EV floors in this sample span 12–22 over the 5-level
rubric.

## Live stability (R1-D9(ii) — reported, not gated)

160 repeat pairs (2 per (case_id, sub_index) group across N=3 repeats), with
EXPLICIT per-type denominators and the score decision rule stated:

| qtype (decision rule) | pairs | decision-level agreement | exact normalized equality |
|---|---|---|---|
| choice (argmax) | 20 | 20/20 | 0/20 |
| noul (argmax) | 20 | 20/20 | 9/20 |
| act (selected action) | 20 | 20/20 | 4/20 |
| tool (selected tool) | 20 | 20/20 | 4/20 |
| multi (per-label verdict vector) | 60 | 60/60 | 18/60 |
| score (EV-floor value) | 20 | **9/20** | 4/20 |
| **total** | **160** | **149/160** | **39/160** |

- The four computed-decision families never flip at the decision level.
- **Score is the instability finding of this run**: the EV-floor value flips
  between repeats in 7 of 10 score groups (confidence |Δ| mean 2.5, max 6).
  Under the retired policy these pairs were counted as trivially agreeing
  (rejection == rejection), which masked this — the re-normalized log shows it.
- Exact normalized equality 39/160 — probability levels jitter numerically
  between repeats (confidence |Δ| mean 1.54, max 6 on the ×100 integer grid).
  The engine is temperature-0-declared but not bit-deterministic; downstream
  gating must tolerate grid-level jitter (conf 74 vs 75 straddles the 75
  hard-answer boundary — a real operating-point risk to carry into R3).

## Confidence distributions (normalized ok records)

| qtype | n | min | median | max |
|---|---|---|---|---|
| choice (computed = max probs) | 30 | 33 | 50 | 77 |
| noul (computed = max pair) | 30 | 54 | 57 | 59 |
| act (computed) | 30 | 71 | 75 | 81 |
| tool (computed) | 30 | 68 | 72 | 78 |
| score (engine-supplied, scaled) | 30 | 26 | 32 | 58 |

At τ=75 (K=2 hard-answer boundary): choice 2/30, act 19/30, tool 4/30 records
would decide; noul and score abstain on every record.

## Reproducibility (R1-D9(i) — offline replay, gated)

- `capture.py --replay records.jsonl --fixture r1-sample-v1.json`:
  **replay OK — prompt_hash and ok-record normalization reproduced exactly**
  (240/240 records; re-derivation from stored raw_text is deterministic).
- Evidence provenance: the live run executed at `capture_git_sha` `706ec12…`
  on a clean tree; this report and the re-normalized `records.jsonl` /
  `summary.json` were committed afterward in the evidence commit. The
  re-normalization pass changed only `normalized` / `rejection` /
  `normalization_notes`, re-derived offline from the stored `raw_text`.

## What this run does NOT license

- Sandbox only (R1-D8): paper decisions, no irreversible actions executed.
- No gold labels, no accuracy/ECE claims (#44 owns the labeled dataset).
- Score decision-level instability (9/20) is a property of THIS engine
  revision's jitter against the EV-floor decision rule — recorded as data,
  not a claim about score contracts generally.
- Stability is repeat-level agreement of the same prompt; it is not correctness.

## Files

- `manifest.json` — run manifest (schema: `conformance/capture/schema.json`).
- `records.jsonl` — 240 records, one per request (full attempts, raw_text;
  re-normalized offline under policy revision 2, raw evidence untouched).
- `summary.json` — compiled from the log, recompiled after the
  re-normalization (includes `resolved_revisions`: jev-1.14.0 × 240).
- `report.md` — this file.
