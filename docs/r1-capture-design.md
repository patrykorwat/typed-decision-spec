# R1 design note: real backend adapter + provenance capture (#43)

Status: DESIGN v1 (pre-judge; committed before any capture code).
Implements the scope of issue #43 (Real backend adapter + provenance
manifest, P0) within the 2026-12-06 dataset/preregistration timebox
from the governance record
(`docs/governance/value-experiment-preregistration.md`). Decisions are
numbered R1-D1 … R1-D8. Code lands only after this note is committed
and judge-audited.

## 0. The gap being closed (verified live 2026-11-29)

The repo has a complete reference adapter
(`conformance/adapter.py`: `build(q, engine_output)` per all six QType
branches, `decide*` mirrors of the Lean gates) and a formal bridge
(Lean export ↔ frozen vectors ↔ Python mirror, suite 36/36). Nothing
connects a REAL engine to that adapter: there is no capture layer, no
manifest, no record of raw failures. Issue #43 requires end-to-end:
raw request → real inference → normalization into `build()`, with
every output, API error, timeout and unparseable payload RECORDED —
no case disappears silently.

### 0.1 Engine availability probe (live, 2026-11-29)

| Candidate | Status | Evidence |
|---|---|---|
| TypeSafe Jev (`api.typesafe.ai/v1/systemone`, pinned `jev-1.14.0`/`1.13.0`) | **AVAILABLE-ON-KEY: BLOCKED** | No API key found in any reachable environment: `/opt/data/.env` (local, no typesafe/jev keys), ATX `porwat@192.168.0.23 ~/.env` (GITHUB_TOKEN only), DGX `porwat@192.168.0.12` (no ~/.env), OptiPlex `patryk@100.77.153.68` (~/.bashrc mention only, no key file). Key acquisition is a USER ACTION. |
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

## R1-D1 — Engine decision and pinning requirement

First OFFICIAL R1 backend: TypeSafe Jev via `POST api.typesafe.ai/v1/
systemone`, pinned revision `jev-1.14.0` (fallback `jev-1.13.0`) —
never `jev-latest`. Manifest must pin: model/revision, provider,
api_version, decoding (temperature 0; seed where supported),
quantization (if the API exposes it). Mapping recorded in #43:
choice→choice, noul→noul, multi→several noul questions per request,
act/tool→Choice over the declared action/tool vocabulary.

If the API cannot guarantee determinism (no seed / server-side
caching), that fact is RECORDED in the manifest and the protocol
switches to documented repeats (N repeats per case, stability
reported) — never a silent pretense of determinism (R1-D7).

Question-type eligibility follows the contract, not the vendor: an
engine that does not expose per-option probabilities is NOT eligible
for confidence gating on that QType (R1-D4); the report states this
per engine × QType.

## R1-D2 — Capture record schema (versioned file, not prose)

`conformance/capture/schema.json`: JSON Schema (draft 2020-12,
matching the repo's `gen_schema.py` conventions) for one
**CaptureRecord**:

- `request_id` (string, uuid4), `timestamp` (ISO-8601 UTC),
- `dataset_ref` (nullable until #44 freeze: {split, case_id} — the
  capture layer must accept free-form probe cases without a dataset),
- `prompt_hash` (sha256 of the exact rendered request body),
- `engine` (manifest block, R1-D3),
- `outcome`: one of `ok` | `api_error` | `timeout` | `malformed`
  | `empty` — EXACTLY ONE record per request, produced in a
  `finally`-style path: an exception is data, not a crash;
- `raw` (verbatim response body for `ok` and `malformed`; error body
  or `"timeout"` marker otherwise),
- `normalized` (nullable): the `build(q, engine_output)` result shape
  or a rejection `{reason, qtype}`,
- `latency_ms`, `retry_count`.

Zero-swallowed-failures is a schema property: every field that could
hide a failure is required, and `outcome` is an open-but-enumerated
set (adding a value = schema version bump, loud-fail guard per
`gen_schema.py` precedent).

## R1-D3 — Manifest block

Every record embeds the run manifest (also emitted once per run as
`manifest.json`): `provider`, `model`, `revision` (pinned, never
`latest`), `api_version`, `base_url`, `decoding`
({temperature, seed, top_p}), `nondeterminism` (declared guarantee or
the repeats plan), `calibration_version` (frozen pin sha), `dataset_hash`
(sha256 of the #44 frozen dataset manifest; `null` for probe runs),
`capture_git_sha` (commit of the capture script), `labeling` pointer
(delegates to #44's labeler manifest).

## R1-D4 — Normalization rules (adapter read-only)

- Raw → `build(q, engine_output)`; the adapter is used READ-ONLY —
  no adapter changes, no Lean/frozen changes (issue acceptance
  criterion).
- **conf computed, never supplied**: Jev's top-level `confidence` for
  a multi-class Choice is NOT the probability of the selected option
  (confirmed by the playground response shape, recorded in #43);
  conf = max(probabilities), mirroring the choice contract.
- Integer-scale mirror: the Jev grid is 0.01–1.00 with no zero —
  probabilities are scaled ×100 to ints; zero-probability options are
  unrepresentable on the mirror scale and are RECORDED in the capture
  record when they occur.
- Engine without a usable distribution (e.g. the DGX endpoint: no
  logprobs) → `normalized = null` with a rejection reason; that
  engine × QType is marked not eligible for confidence gating in the
  report. Text-parsed "confidence" is NEVER synthesized.

## R1-D5 — Sample run and evidence

Deliverable evidence: a pinned sample run (target 30–50 cases;
≥10 per attempted QType) committed under `docs/reports/
r1-pinned-sample-<date>.json` (+ a human-readable `.md` twin) with a
row per request. All six QTypes attempted OR explicitly marked N/A
for the engine, with the reason. Reproducibility acceptance criterion
(re-run reproduces stored outputs, or nondeterminism is documented)
is checked by re-running the capture script on the same manifest and
comparing outcome+normalized fields.

## R1-D6 — Bring-up tier vs R1 tier

A DGX-endpoint run (if executed) is a **bring-up** run: it exercises
capture mechanics (record schema, failure paths, timeout handling)
but its normalized outputs are structurally limited (no
distributions → rejections per R1-D4). The report and README must
label such a run `tier: bring-up`; only a pinned, distribution-capable
engine run is `tier: R1` and feeds downstream numbers (#45+).

## R1-D7 — Determinism protocol

Temperature 0 everywhere. Seed recorded when supported. If the engine
cannot guarantee determinism: the manifest records that, and every
sample case is captured N=3 times; the report states observed
stability (identical/differing outcomes) instead of claiming
reproducibility.

## R1-D8 — Sandbox and scope floor

Sandbox only: the engine serves predictions; the harness executes
nothing (no irreversible actions, no transfers). act/tool payloads in
the sample are paper decisions over declared vocabularies. No new
Lean modules (governance freeze, `docs/governance/freeze-rule.md`):
this slice is Python + docs only.

## File layout

- `conformance/capture/schema.json` — CaptureRecord + manifest schema (versioned).
- `conformance/capture/capture.py` — capture script (stdlib + repo adapter import).
- `docs/reports/r1-pinned-sample-<date>.{json,md}` — sample-run evidence.

## Acceptance criteria (from #43, mapped)

1. Re-running capture on the pinned sample reproduces stored outputs
   (or nondeterminism documented) → R1-D5/R1-D7.
2. Zero silent failures: report table has a row per request, no
   swallowed exceptions → R1-D2 (one-record-per-request, exception =
   data).
3. No changes to Lean/frozen; adapter read-only → R1-D4/R1-D8.
