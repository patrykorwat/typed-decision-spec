# R1 design note: real backend adapter + provenance capture (#43)

Status: DESIGN v2 (post-judge; code lands only after this revision).
v1 was audited by the independent judge (Antigravity/Gemini, 2026-11-29):
verdict FIX-FIRST, 8×P1 / 4×P2 / 1×P3. Every finding is applied in this
revision; the mapping finding → change is recorded on issue #43.
Implements the scope of issue #43 (Real backend adapter + provenance
manifest, P0) within the 2026-12-06 dataset/preregistration timebox
from the governance record
(`docs/governance/value-experiment-preregistration.md`). Decisions are
numbered R1-D1 … R1-D10 (D9/D10 added in v2).

## 0. The gap being closed (verified live 2026-11-29)

The repo has a complete reference adapter
(`conformance/adapter.py`: `build(q, engine_output)` per all six QType
branches — exact names `choice`, `noul`, `score`, `multi`, `act`,
`tool`) and a formal bridge (Lean export ↔ frozen vectors ↔ Python
mirror, suite 36/36). Nothing connects a REAL engine to that adapter:
there is no capture layer, no manifest, no record of raw failures.
Issue #43 requires end-to-end: raw request → real inference →
normalization into `build()`, with every output, API error, timeout and
unparseable payload RECORDED — no case disappears silently.

### 0.1 Engine availability probe (live, 2026-11-29; RESOLVED 2026-11-29/12-03)

> **Status update (2026-12-03, #43 closure):** the TypeSafe Jev key was
> acquired (see #43 "VERIFIED LIVE") and the full pipeline below has run
> LIVE: the M2 step-1 schema probe (8/8 ok, commit 706ec12) confirmed and
> CORRECTED the provisional mapping (the live `SystemOneRequest` envelope,
> alias-only model addressing with the resolved revision echoed in the
> response `model` field), and the official R1-tier sample run landed
> (commit 0e45162, evidence `docs/reports/r1-jev-2026-11-29/`). The
> provisionality flag below is historical.

| Candidate | Status | Evidence |
|---|---|---|
| TypeSafe Jev (`api.typesafe.ai/v1/systemone`, pinned `jev-1.14.0`/`1.13.0`) | **AVAILABLE-ON-KEY: BLOCKED** (at probe time; key acquired and VERIFIED LIVE 2026-11-29) | No API key found in any reachable environment: `/opt/data/.env` (local, no typesafe/jev keys), ATX `porwat@192.168.0.23 ~/.env` (GITHUB_TOKEN only), DGX `porwat@192.168.0.12` (no ~/.env), OptiPlex `patryk@100.77.153.68` (~/.bashrc mention only, no key file). Key acquisition is a USER ACTION. |
| `jevplayground.com` | SHAPE-PROBE ONLY | Verified live earlier (2026-11-29, recorded in #43): returns choice/boolean/score with `probabilities` + `confidence`, free, no key; but `/api/evaluate` is undocumented, model unpinned (`jev-latest`), no provenance contract → NOT an R1 backend. |
| basal-serve (LAN example from the issue) | NOT RUNNING | `basal_health` refused on 127.0.0.1:8000; 192.168.0.23:8000 is Portainer (docker ps); no basal process on ATX/DGX/OptiPlex. |
| DGX Spark `192.168.0.12:8000` (tensorfold, model id `GLM-5.3-Flash`) | LIVE, LIMITED | `GET /v1/models` 200; plain chat completion works with greedy sampling at temperature 0; **`logprobs: true` rejected — "logprobs are not supported by this model or backend"**; no `/v1/systemone` (404). |

Consequence used throughout this note: the ONLY engine with a usable
probability distribution that is reachable today is the Jev playground
(shape only, unpinned), and the only PINNED-grade route (official
TypeSafe API) needs a key. The capture layer is therefore designed
ENGINE-AGNOSTIC (R1-D2/D3), the pinned sample run is planned against
Jev-official the moment a key exists, and a bring-up run against the
DGX endpoint is admissible as MECHANICS evidence only — with its
structural limitation recorded (R1-D6), never presented as an R1
confidence result.

**Provisionality flag (judge P2-9):** all Jev-specific request/response
mapping assumptions below (probabilities layout, 0.01–1.00 no-zero
grid, `confidence ≠ max(probabilities)`, decoding parameters) are
PROVISIONAL — extrapolated from the undocumented playground, never
confirmed against `api.typesafe.ai/v1/systemone`. The FIRST step once
the key arrives is one raw schema-probe capture per QType; only after
that probe may the mapping be treated as confirmed. Jev-specific
translation is isolated behind a `BackendDriver` interface
(`render_request`, `parse_to_engine_output`) so schema adjustments do
not touch `schema.json` or the core capture loop (R1-D10).

## R1-D1 — Engine decision and pinning requirement

First OFFICIAL R1 backend: TypeSafe Jev via `POST api.typesafe.ai/v1/
systemone`, pinned revision `jev-1.14.0` (fallback `jev-1.13.0`) —
never `jev-latest`. **Alias-resolution guarantee (live finding, M2 step
1; #43 closure judge round):** the endpoint accepts ONLY aliases
(`jev-latest` / `jev-preview`), so the request cannot carry the pinned
revision; the pin is enforced by the per-response echo (every stored
record keeps the resolved `model` from its raw body) plus a run-level
refusal when one run mixes resolutions (`compile_summary` /
`test_capture_mixed_resolved_revision_refused`). Manifest must pin:
model/revision, provider,
api_version, decoding (temperature 0; seed where supported),
quantization (nullable — recorded only if the API exposes it;
manifest field present in R1-D3). Per-QType request mapping (exact
adapter names; judge P1-3):

| QType | Request mapping |
|---|---|
| `choice` | one request per case, options = declared choice vocabulary |
| `noul` | one request per case, options = declared YES/NO pair |
| `score` | one request per case; options = declared score-value grid (distribution over score values; adapter computes value = EV-floor) |
| `act` | one request per case; options = declared action vocabulary (Choice over actions) |
| `tool` | one request per case; options = declared tool vocabulary (Choice over tools) |
| `multi` | **N sub-requests per case — one per label**, each an independent noul-shaped question over the declared YES/NO pair. There is NO assumed batching endpoint. Each sub-request produces its OWN CaptureRecord with the shared `case_id` plus `sub_index`; a sub-request failure is a failed record for that label only — partial failure is represented record-per-record, never collapsed. |

Six of six enumerated. If the API cannot guarantee determinism (no
seed / server-side caching), that fact is RECORDED in the manifest and
the protocol switches to documented repeats (N repeats per case,
stability reported) — never a silent pretense of determinism (R1-D7).

Question-type eligibility follows the contract, not the vendor: an
engine that does not expose per-option probabilities is NOT eligible
for confidence gating on that QType (R1-D4); the report states this
per engine × QType.

## R1-D2 — Capture record schema (versioned file, not prose)

`conformance/capture/schema.json`: JSON Schema (draft 2020-12,
matching the repo's `gen_schema.py` conventions) for one
**CaptureRecord**. Transport and normalization are SEPARATE axes
(judge P1-1): `outcome` describes the HTTP/transport layer only;
normalization success/failure lives in its own fields.

Required fields:

- `schema_version` (integer ≥ 1; bump on any record-shape change —
  the loud-fail guard keys on it, judge P1-2d),
- `request_id` (string, uuid4), `timestamp` (ISO-8601 UTC),
- `qtype` (one of the six adapter names; REQUIRED on every record so
  failed records still count toward per-QType coverage — judge
  P1-2b),
- `case_id` (string; assigned by the capture layer to every case,
  probe cases included) and `repeat_index` (integer ≥ 0; the N-th
  repeat of the same case under R1-D7) and `sub_index` (integer ≥ 0;
  multi sub-requests, 0 for non-multi) — grouping is unambiguous
  (judge P1-2c, P1-3),
- `question` (the embedded input payload passed to `build()` — NOT
  only a hash; required so offline re-normalization and probe
  re-runs are possible when `dataset_ref` is null; judge P1-2a),
- `dataset_ref` (nullable until #44 freeze: {split, case_id}),
- `prompt_hash` (sha256 of the canonical JSON serialization of the
  exact rendered request BODY only — sort_keys, compact separators,
  UTF-8, never headers/auth; judge P2-12),
- `engine` (manifest block, R1-D3),
- `outcome` (transport): one of `ok` | `api_error` | `timeout` |
  `malformed` | `empty` — EXACTLY ONE record per request, produced in
  a finally-style path: an exception is data, not a crash;
- `attempts` (array, ≥ 1 entry per HTTP attempt: `http_status`
  nullable int, `error_class`, `error_message`, `latency_ms`,
  `body_sha256`) — a final record with only retry_count would
  silently discard failed attempts (judge P1-6a); `latency_ms`
  (top-level) = FINAL attempt latency, `retry_count` =
  len(attempts) − 1; retry policy (retryable codes, max retries,
  backoff) is declared in the manifest, not hard-coded;
- `raw_text` (verbatim UTF-8-decoded body for ok/malformed; error
  body or the marker "timeout" otherwise) and `raw_b64` (required
  exactly when the body is not valid UTF-8 — binary/gateway errors;
  judge P1-6c);
- `normalized` (nullable): strictly the `build(q, engine_output)`
  result object, or null (judge P1-1);
- `rejection` (nullable): object `{code, reason, detail}` — adapter
  or normalization rejection (e.g. no usable distribution, zero
  probability off-grid, out-of-vocabulary). Invariant: on
  `outcome = ok` exactly one of `normalized` / `rejection` is
  non-null; on any failed outcome both are null (judge P1-1);
- `normalization_notes` (array of strings; anomalies such as
  zero-probability occurrences, rounding diagnostics — judge P1-5a),
- `latency_ms`, `retry_count`.

Zero-swallowed-failures is a schema property: every field that could
hide a failure is required, `outcome` is an open-but-enumerated set
(adding a value = schema version bump, loud-fail guard per
`gen_schema.py` precedent), and records are STREAM-APPENDED to a JSONL
log (`flush` + `fsync` per record) during the run — the summary
`.json`/`.md` report is compiled from the log afterwards, so a crash
loses nothing already captured (judge P1-6d).

## R1-D3 — Manifest block

Every record embeds the run manifest (also emitted once per run as
`manifest.json`): `provider`, `model`, `revision` (pinned, never
`latest`), `api_version`, `base_url`, `decoding`
({temperature, seed, top_p}), `nondeterminism` (declared guarantee or
the repeats plan), `retry_policy` ({retryable_status_codes, max_retries,
backoff_s}), `calibration_version` (nullable — frozen pin sha; null
only for bring-up runs), `dataset_hash` (nullable — sha256 of the #44
frozen dataset manifest; null for probe runs), `input_fixture_hash`
(sha256 of the committed sample-case fixture file, R1-D9),
`capture_git_sha` (commit of the capture script) + `capture_git_dirty`
(boolean; a dirty tree REFUSES tier R1 runs — bring-up may override
explicitly), `quantization` (nullable string), `tier` (REQUIRED enum
`R1` | `bring-up` — machine-readable per R1-D6; judge P1-7),
`labeling` (nullable pointer, delegates to #44's labeler manifest).
Conditional rules: `tier = R1` REQUIRES non-null `revision`,
`api_version`, `calibration_version`; `tier = bring-up` permits nulls
with the structural limitation recorded. (Judge P1-7.)

## R1-D4 — Normalization rules (adapter read-only)

- Raw → `build(q, engine_output)`; the adapter is used READ-ONLY —
  no adapter changes, no Lean/frozen changes (issue acceptance
  criterion). Rejections surface in `rejection`, never as a crash.
- **conf computed, never supplied, per QType** (judge P1-5d):
  `choice` / `noul` / `multi` — conf = max(scaled probabilities),
  computed by the adapter; any engine-declared top-level confidence is
  IGNORED for these types (it is not the probability of the selected
  option — confirmed by the playground response shape, recorded in
  #43). `score` — the distribution over score values is scaled and
  the adapter computes value = EV-floor; the engine-declared
  confidence field is recorded AS an adapter input for `confidence`
  (Phase B adapter semantics: score confidence is a separate
  engine-supplied quantity, `confidenceLoopIdx` trusted metadata).
  `act` / `tool` — conf computed by the adapter from the action/tool
  distribution (max), same rule as choice. Scaling happens BEFORE
  max, so conf is always on the integer mirror scale.
- Integer-scale mirror (judge P1-5b): probabilities are parsed from
  the RAW JSON TEXT with `Decimal` (never binary float — naive
  `int(0.29 * 100)` yields 28), then scaled ×100. On-grid rule: each
  scaled value must be an exact integer (grid 0.01–1.00); an off-grid
  value (e.g. 0.333) is a REJECTION with an explicit code, recorded
  in `rejection`, not a silent rounding. Sum invariant: scaled
  probabilities must sum to 100 exactly; any other sum is a rejection
  with the observed sum in `rejection.detail`.
- Zero-probability policy **REVISION 2 (2026-12-03, #43 closure judge
  round)**: exact 0.0 levels are ACCEPTED on the integer mirror scale
  (the mirror admits 0; the live API emits them, which revision 1's
  `zero_probability` rejection treated as unrepresentable) and RECORDED
  as `normalization_notes` — explicit data, never silent clamping
  (judge P1-5c rationale kept). Revision 1 (REJECT with code
  `zero_probability`) is retired; committed evidence predating the
  revision is re-derived offline from stored `raw_text` via
  `capture.py --renormalize` (deterministic; raw bytes untouched).
- Engine without a usable distribution (e.g. the DGX endpoint: no
  logprobs) → `normalized = null` + `rejection` with code; that
  engine × QType is marked not eligible for confidence gating in the
  report. Text-parsed "confidence" is NEVER synthesized.

## R1-D5 — Sample run and evidence (judge P1-4 fix)

Deliverable evidence: a pinned sample run of **≥ 10 cases per
attempted QType** (60 cases if all six are attempted; with R1-D7
repeats the REQUEST count is cases × N — case count and request count
are reported separately). Committed under `docs/reports/` with
tier + engine in the filename (R1-D10): `r1-<engine>-<date>.{json,md}`
for R1-tier runs, `bringup-<engine>-<date>.{json,md}` for bring-up —
a bring-up report can never masquerade as R1 evidence. A row per
request. All six QTypes attempted OR explicitly marked N/A for the
engine, with the reason.

## R1-D6 — Bring-up tier vs R1 tier

A DGX-endpoint run (if executed) is a **bring-up** run: it exercises
capture mechanics (record schema, failure paths, timeout handling)
but its normalized outputs are structurally limited (no
distributions → rejections per R1-D4). The manifest carries
`tier: "bring-up"` as a REQUIRED machine-readable field (R1-D3), the
report filename repeats it (R1-D5); only a pinned,
distribution-capable engine run is `tier: R1` and feeds downstream
numbers (#45+).

## R1-D7 — Determinism protocol

Temperature 0 everywhere. Seed recorded when supported. If the engine
cannot guarantee determinism: the manifest records that, and every
sample case is captured N=3 times; the report states observed
stability (identical/differing outcomes) instead of claiming
reproducibility. Repeat grouping is by (`case_id`, `repeat_index`) on
each record.

## R1-D8 — Sandbox and scope floor

Sandbox only: the engine serves predictions; the harness executes
nothing (no irreversible actions, no transfers). act/tool payloads in
the sample are paper decisions over declared vocabularies. No new
Lean modules (governance freeze, `docs/governance/freeze-rule.md`):
this slice is Python + docs only.

## R1-D9 — Input fixture and reproducibility (judge P1-8 fix)

A versioned input fixture file
`conformance/capture/fixtures/r1-sample-v1.json` (all sample cases:
qtype, case_id, question payload, declared vocabulary) is COMMITTED
and hashed in the manifest (`input_fixture_hash`) — the "re-run" in
the acceptance criterion has a concrete, recoverable input set.
Acceptance criterion 1 (reproducibility) is split so it is testable:

- **(i) Deterministic replay (offline, must be 100%):** re-running
  the capture script against the stored records reproduces
  `prompt_hash` for every case (canonical serialization), and
  offline re-normalization of every stored `raw_text` reproduces the
  stored `normalized`/`rejection` exactly.
- **(ii) Live stability (reported, not gated):** for
  `outcome = ok` record pairs of the same (case_id, repeat_index
  group), report agreement of `normalized`; transport-error
  divergence (429/5xx/timeout on one side) is reported SEPARATELY and
  never counted against model stability.

## R1-D10 — BackendDriver interface (judge P2-9/P3-13)

Engine-specific knowledge (endpoint shape, auth, probability layout,
grid quirks) is isolated behind a thin driver interface:
`render_request(case) -> request body` and
`parse_to_engine_output(raw) -> engine_output` (plus transport
details). The capture loop, `schema.json`, and the adapter call are
driver-agnostic; a Jev schema change on first live contact edits the
Jev driver only. Report/manifest filenames carry tier + engine
(R1-D5).

## File layout

- `conformance/capture/schema.json` — CaptureRecord + manifest schema (versioned).
- `conformance/capture/capture.py` — capture script (stdlib + repo adapter import; BackendDriver interface; JSONL streaming).
- `conformance/capture/fixtures/r1-sample-v1.json` — committed input fixture (R1-D9).
- `conformance/capture/test_capture.py` — fault-injection suite: local `http.server` stubs injecting 400/429/500, timeout, empty body, truncated and non-UTF-8 bodies, zero-probability, missing distributions; asserts the read-only property of `adapter.py` (git-diff clean) and one-record-per-request on every path; integrated into the conformance test runner (judge P2-10).
- `docs/reports/r1-<engine>-<date>.{json,md}` / `bringup-<engine>-<date>.{json,md}` — sample-run evidence.

Schema-validation policy (judge P2-10b): the repo validates with its
own subset validator (`gen_schema.py` precedent) — no undeclared
`jsonschema` dependency; the validator is exercised in
`test_capture.py` against positive and negative records so it cannot
drift from `schema.json` silently.

## Staged milestones (judge P2-11)

- **M1 (unblocked, no key needed):** schema.json + capture.py +
  BackendDriver + fault-injection test suite + fixture file + (if
  executed) a DGX `bring-up` report.
- **M2 (key-gated):** first live schema-probe per QType against the
  official API, then the official Jev `tier: R1` sample run and the
  R1-D9 reproducibility check. Key acquisition remains a USER ACTION.

## Acceptance criteria (from #43, mapped)

1. Re-running capture on the pinned sample reproduces stored outputs
   (deterministic-replay half must be exact; live stability reported
   per R1-D9) → R1-D5/R1-D7/R1-D9.
2. Zero silent failures: report table has a row per request, no
   swallowed exceptions, failed attempts retained in `attempts` →
   R1-D2.
3. No changes to Lean/frozen; adapter read-only (asserted by the
   fault-injection suite) → R1-D4/R1-D8.
