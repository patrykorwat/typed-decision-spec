# Arm manifest — gemini (R51-C challenge, #66 Slice 3 step c)

Per `docs/r51-challenge-design.md` §5 (schema v2, commit 001c0b0); validated by
`../validate_manifest_chal.py` (loud-fail on any gap).

## 1. Identity

- family: `gemini`
- provider: Google — Generative Language API (generativelanguage.googleapis.com), AI Studio key auth
- model id requested: `gemini-2.5-flash` (alias)
- version/snapshot as reported by the harness at call time (`modelVersion` response field): `gemini-3.5-flash-lite` — floating alias recorded AS OBSERVED per D-R51C-5 (both calls, 2026-12-09 UTC)
- call dates (UTC): attempt 1 ~01:23, attempt 2 ~01:27, 2026-12-09

## 2. Harness

- harness: direct HTTPS `generateContent` call (`urllib.request`, caller script `chal66_gemini_call.py`; no vendor CLI — the `gemini-api` CLI has no temperature flag and is not a valid temp-controlled path, probe 2026-12-08)
- endpoint class: `v1beta models/gemini-2.5-flash:generateContent`, key as `?key=` query parameter (Bearer-style header auth returned HTTP 401 on this endpoint — probed 2026-12-09)
- `temperature_controlled`: **true**
- effective sampling params (identical both calls): `generationConfig {temperature: 0, maxOutputTokens: 65536}`; no topP/topK set (provider defaults); thinking budget untouched (provider default)
- single-shot per attempt; prompt via file; raw response archived verbatim (`attempts/attemptN/response_raw.json`)

## 3. API version

`v1beta` (URL path of the generateContent endpoint). The response envelope
carries no separate API-version field; recorded as observed — envelope fields
present: `candidates`, `modelVersion`, `usageMetadata` (see archived raw responses).

## 4. Tools and permissions

`none` — plain text completion call: no function/tool declarations, no code
execution, no grounding tools in the request. Auth credential: AI Studio API
key (read scope on the Generative Language API); the key itself is not part of
this repo (host-local file, mode 600).

## 5. System prompt

No separate system/developer role was set (single-user-message call). The
per-call harness boilerplate PREPENDED to the frozen bundle is archived
verbatim, hash-pinned:

- attempt 1 (`attempts/attempt1/prompt_header.txt`, sha256
  `134e66abe54d0555fcf1e0590f2c5febbd929c297212ba9381590eee421e4704`):
  task framing (single-file Python 3, stdlib only, JSON line protocol per spec
  §4, battery conformance, REQ check list), output format = one fenced
  ```python block, nothing else.
- attempt 2 (`attempts/attempt2/prompt_header.txt`, sha256
  `8d6c19083e887b7656bf111fc25f61ef688aec67ca0f440b96b0e261596ede52`):
  revision framing per D-R51C-6 — prior file + trimmed battery failure log
  (9 FAIL lines) + full bundle; same output-format constraint.

Harness boilerplate is excluded from the bundle hash by definition (D-R51C-2).

## 6. Prompt-bundle hash

sha256 of the content bundle EXACTLY as defined in D-R51C-2 (`spec || battery`,
byte-exact, boilerplate excluded): the frozen committed artifact
`../prompt_bundle_chal.txt` —

    cbfd5af4ff1e3485978d182e71845d1e109cc50ee4cfeb1c769fca5aaa062095

(identical for both attempts; re-verified by the conformance tooth
`test_r51_chal_bundle` and asserted at prompt-build time).

## 7. Attempts

Bounded iteration per D-R51C-6; every generation call recorded; iteration
inputs = own prior output + PUBLIC battery failure log only (cross-arm material
never an input).

- attempt 1 — 2026-12-09T01:23Z, prompt 66068 B (header + bundle), response
  `attempts/attempt1/response_raw.json` sha256
  `6b1b61aa66957ab1c4ec33543f134b17f5b0da16fc3707dadc24de5f58918689`,
  impl `attempts/attempt1/chal_impl.py` sha256
  `26c88dff33b066076b8f0500279537ff01b9e619494005d8e22f38773528e9b0`;
  qualification: **33/42, rc 1** — 9 run-* cases crash `KeyError: 'c1'`
  (cost-model key mismatch vs spec REQ-CFG costs); failure log
  `attempts/attempt1/qualification_log.txt`.
- attempt 2 — 2026-12-09T01:27Z, prompt 91010 B (revision header + attempt-1
  file + trimmed failure log + bundle), response
  `attempts/attempt2/response_raw.json` sha256
  `a2fab8ec0090c24f24e7439e601bfde50603eee94f0ee584dbe86a9a25440c01`;
  qualification: **42/42, rc 0** — log
  `attempts/attempt2/qualification_log.txt`; implementation identical to the
  frozen final file (§8).

## 8. Final implementation

`chal_impl.py` (== attempt 2 output, unmodified post-extraction), freeze hash

    138a2a3d33d96c403b330f7ecaa543f2d517e53223f4eb0f00989d0f389b8892

24881 bytes, 584 lines; dependencies: Python 3 stdlib only (`json`, `sys`).
Freeze record: `FROZEN.md` (per-file sha256, LOC/dependency footprint,
qualification result, freeze timestamp 2026-12-09T01:29Z). Static arm hygiene
(spec denylist, word-boundary, reused from #65 `check_spec_static.DENY` —
arm-agnostic per note §6): 0 findings.

## 9. Qualification evidence

Battery 42/42, session exit 0 on every case — unmodified public eligibility
battery via `../run_battery_chal.py`, log
`attempts/attempt2/qualification_log.txt`, sha256

    9aa63227a72d90d6ae39e7fe0cd5022949b55dc4ba8f47bb4d951b0545880457

Hidden-battery contact: none at capture/qualification time (F-R51C-5; the
qualification run consumes `eligibility_public.json` only). Conformance tooth
`test_r51_chal_gemini` re-runs the battery live against the committed file.

## 10. Operator disclosure

Operator per D-R51C-3: the autonomous implementation cron agent (`tds-impl`,
Hermes Agent) — no human in the loop; identity disclosed here and in the issue
thread. The operator assembled the prompts (fixed boilerplate + frozen bundle),
ran the calls, and performed the mechanical extraction of the fenced code block
(```python ... ```) — no manual edits to the extracted code (attempt 2 file
frozen byte-exact as extracted, sha above). Judge/cross-review of this arm is
governed by the note's freeze order (closure audit at stage g).
