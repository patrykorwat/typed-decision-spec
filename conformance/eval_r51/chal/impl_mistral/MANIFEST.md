# Arm manifest — mistral (R51-C challenge, #66 Slice 3 step c)

Per `docs/r51-challenge-design.md` §5 (schema v2, commit 001c0b0); validated by
`../validate_manifest_chal.py` (loud-fail on any gap).

## 1. Identity

- family: `mistral`
- provider: Mistral AI — chat completions API (api.mistral.ai), API-key auth
  (`Authorization: Bearer`, host-local key file mode 600, not part of this repo)
- model id requested: `mistral-large-latest` (alias)
- version/snapshot as reported by the harness at call time (`model` response
  field): `mistral-large-latest` — the response envelope carries no separate
  snapshot id; recorded AS OBSERVED per D-R51C-5 (both calls, 2026-12-09 UTC)
- call dates (UTC): attempt 1 ~03:46, attempt 2 ~03:53 (latency 488 s), 2026-12-09

## 2. Harness

- harness: direct HTTPS `chat.completions` call (`urllib.request`, caller
  script `chal66_mistral_call.py`; no vendor CLI in the loop)
- endpoint: `https://api.mistral.ai/v1/chat/completions`, key as Bearer header
- `temperature_controlled`: **true**
- effective sampling params: `temperature: 0`; `max_tokens` 16384 (attempt 1)
  / 65536 (attempt 2 — raised after the attempt-1 truncation, §7); no top_p
  set (provider default)
- single-shot per attempt; prompt via file; raw response archived verbatim
  (`attempts/attemptN/response_raw.json`)
- model note: `mistral-large-latest` is a reasoning model — completion tokens
  split into `reasoning_tokens` + visible text (usage
  `completion_tokens_details`); the visible answer is the `text` block(s) of
  `message.content`

## 3. API version

`v1/chat/completions` (URL path of the endpoint). The response envelope carries
no separate API-version field; recorded as observed — envelope fields present:
`id`, `created`, `model`, `usage`, `object`, `choices` (see archived raw
responses).

## 4. Tools and permissions

`none` — plain chat completion call: no tool/function declarations, no code
execution, no web search in the request. Auth credential: Mistral API key
(read scope on the platform API); the key itself is not part of this repo
(host-local file, mode 600).

## 5. System prompt

No separate system role was set (single-user-message call). The per-call
harness boilerplate PREPENDED to the frozen bundle is archived verbatim,
hash-pinned — the SAME file for both attempts (attempt 2 re-ran the identical
prompt; only the provider-side `max_tokens` budget changed):

- attempts 1 and 2 (`attempts/attemptN/prompt_header.txt`, sha256
  `134e66abe54d0555fcf1e0590f2c5febbd929c297212ba9381590eee421e4704`):
  task framing (single-file Python 3, stdlib only, JSON line protocol per spec
  §4, battery conformance, REQ check list), output format = one fenced
  ```python block, nothing else.

Harness boilerplate is excluded from the bundle hash by definition (D-R51C-2).

## 6. Prompt-bundle hash

sha256 of the content bundle EXACTLY as defined in D-R51C-2 (`spec || battery`,
byte-exact, boilerplate excluded): the frozen committed artifact
`../prompt_bundle_chal.txt` —

    cbfd5af4ff1e3485978d182e71845d1e109cc50ee4cfeb1c769fca5aaa062095

(identical for both attempts; re-verified by the conformance tooth
`test_r51_chal_bundle` and asserted at prompt-build time).

## 7. Attempts

Bounded iteration per D-R51C-6; every generation call recorded. Attempt 2 is a
re-run of the SAME prompt with a raised provider-side output budget — no new
iteration input (no own-prior-output revision, no failure-log feedback); the
attempt-1 truncation was a harness-budget artifact, not an implementation
defect.

- attempt 1 — 2026-12-09T~03:46Z, prompt 66068 B (header + bundle),
  `max_tokens 16384`; response `attempts/attempt1/response_raw.json` sha256
  `92f384dbe702fcdbece2f1114a0b40cd06e553b312ca4c56a0d4abf21a3fddab`;
  finish_reason `length` — the whole budget consumed by reasoning tokens
  (16383 of 16384), message.content = single truncated thinking block, NO text
  block => no fenced code block extractable, qualification not runnable
  (harness observation `attempts/attempt1/qualification_log.txt`); attempt
  retired, budget raised.
- attempt 2 — 2026-12-09T~03:53Z, SAME prompt (66068 B), `max_tokens 65536`;
  response `attempts/attempt2/response_raw.json` sha256
  `c3a5412ff7fc154a22849d6f3c7858c881c1dd084f884bf5b84b98842e2ee188`;
  finish_reason `stop`, 46719 completion tokens (41388 reasoning); extracted
  impl `attempts/attempt2/chal_impl.py` sha256
  `95b691226361f878cdf12a07f37faf1e92e626edb6d79fc80df23a6c01af7711`;
  qualification: **42/42, rc 0** — log
  `attempts/attempt2/qualification_log.txt`; implementation identical to the
  frozen final file (§8).

## 8. Final implementation

`chal_impl.py` (== attempt 2 output, unmodified post-extraction), freeze hash

    95b691226361f878cdf12a07f37faf1e92e626edb6d79fc80df23a6c01af7711

18445 bytes, 458 lines; dependencies: Python 3 stdlib only (`json`, `sys`).
Freeze record: `FROZEN.md` (per-file sha256, LOC/dependency footprint,
qualification result, freeze timestamp 2026-12-09T04:06Z). Static arm hygiene
(spec denylist, word-boundary, reused from #65 `check_spec_static.DENY` —
arm-agnostic per note §6): 0 findings.

## 9. Qualification evidence

Battery 42/42, session exit 0 on every case — unmodified public eligibility
battery via `../run_battery_chal.py`, log
`attempts/attempt2/qualification_log.txt`, sha256

    9aa63227a72d90d6ae39e7fe0cd5022949b55dc4ba8f47bb4d951b0545880457

(The log hash equals the gemini arm's qualification-log hash by construction:
the runner output is deterministic — the same 42 `PASS <case>` lines plus the
final `battery: 42/42 passed` counter for any fully-passing run.) Hidden
battery contact: none at capture/qualification time (F-R51C-5; the
qualification run consumes `eligibility_public.json` only). Conformance tooth
`test_r51_chal_mistral` re-runs the battery live against the committed file.

## 10. Operator disclosure

Operator per D-R51C-3: the autonomous implementation cron agent (`tds-impl`,
Hermes Agent) — no human in the loop; identity disclosed here and in the issue
thread. The operator assembled the prompts (fixed boilerplate + frozen
bundle), ran the calls, and performed the mechanical extraction of the fenced
code block (` ```python ... ``` `) — no manual edits to the extracted code
(attempt 2 file frozen byte-exact as extracted, sha above). Judge/cross-review
of this arm is governed by the note's freeze order (closure audit at stage g).
