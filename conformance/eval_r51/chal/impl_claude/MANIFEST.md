# Arm manifest — claude (R51-C challenge, #66 Slice 3 step c)

Per `docs/r51-challenge-design.md` §5 (schema v2, commit 001c0b0); validated by
`../validate_manifest_chal.py` (loud-fail on any gap). Scope deviation for this
arm (agy wrapper instead of a keyed direct API) was amended BEFORE capture in
issue comment 7531045450 (2026-12-08), per note §4 / F-R51C-4
(harness-disclosure-only amendment — no re-audit required).

## 1. Identity

- family: `claude`
- provider: Anthropic Claude models served through the Google Antigravity CLI
  (`agy`) — the host has no keyed direct-Anthropic path (probe 2026-12-08,
  `probe_result.json`: no `ANTHROPIC_API_KEY`, no claude CLI)
- model id requested: `claude-sonnet-5-5-medium` (agy catalog id, reasoning
  effort embedded in the id; the dotted `claude-sonnet-5.5` form and the
  `--effort` flag are not valid for claude models in agy 1.5.26)
- version/snapshot as reported by the harness at call time: the agy JSON
  envelope exposes NO provider model/snapshot field (fields observed:
  `status`, `response`, `usage`, `conversation_id`, `duration_seconds`) —
  recorded AS OBSERVED per D-R51C-5; conversation id
  `2d4a5007-d169-4753-ac81-f3ff23c080b9`
- call date (UTC): attempt 1 ~07:20, 2026-12-09 (harness-reported duration
  43.9 s)

## 2. Harness

- harness: `agy` 1.5.26 print mode — `agy --model claude-sonnet-5-5-medium
  --output-format json --dangerously-skip-permissions -p <prompt>` (caller
  script `agy_call_claude.py`; argv-list subprocess, prompt read from file)
- `temperature_controlled`: **false** — agy exposes no sampling controls
  (no temperature/topP keys in `--settings`; recorded per the amendment);
  provider-side sampling params are whatever the wrapper defaults to
- single-shot; prompt via file argument; raw harness stdout archived verbatim
  (`attempts/attempt1/response_raw.json`, sha-pinned in §7)
- usage as reported by the envelope: 39575 total (input 32111, output 7464,
  cache_read 8688)

## 3. API version

Wrapper-level: `agy` 1.5.26 print mode (`--output-format json`). The envelope
carries no provider API-version field; recorded as observed — envelope fields
present: `status` (SUCCESS), `response`, `usage`, `conversation_id`,
`duration_seconds` (see the archived raw response). The underlying provider
endpoint version is behind the wrapper and not separately observable from this
harness.

## 4. Tools and permissions

`agy` wrapper print mode run with `--dangerously-skip-permissions` (any
tool the agent-side turn chooses is auto-approved by the wrapper). The task
itself is pure single-shot text generation (one fenced python block); the
archived envelope carries the final response text only. No host state outside
the scratch call directory is touched by the recorded run. Wrapper
credentials: the operator's Antigravity OAuth login on the host (file-based
token; not part of this repo).

## 5. System prompt

No operator-side system role was set (single-prompt print-mode call). The
per-call harness boilerplate PREPENDED to the frozen bundle is archived
verbatim, hash-pinned — the SAME file used by the gemini and mistral arms:

- attempt 1 (`attempts/attempt1/prompt_header.txt`, sha256
  `134e66abe54d0555fcf1e0590f2c5febbd929c297212ba9381590eee421e4704`):
  task framing (single-file Python 3, stdlib only, JSON line protocol per spec
  §4, battery conformance, REQ check list), output format = one fenced
  ```python block, nothing else.

Wrapper-internal agent instructions (agy's own system prompt layer) are part
of the harness, disclosed here per the amendment; harness layers are excluded
from the bundle hash by definition (D-R51C-2).

## 6. Prompt-bundle hash

sha256 of the content bundle EXACTLY as defined in D-R51C-2 (`spec || battery`,
byte-exact, boilerplate excluded): the frozen committed artifact
`../prompt_bundle_chal.txt` —

    cbfd5af4ff1e3485978d182e71845d1e109cc50ee4cfeb1c769fca5aaa062095

(asserted at prompt-build time; re-verified by the conformance tooth
`test_r51_chal_bundle`. The full prompt bytes are byte-identical to the
gemini/mistral arms' prompt — same boilerplate + same bundle.)

## 7. Attempts

Bounded iteration per D-R51C-6 (cap 5); ONE generation call was needed — the
first attempt qualified, no iteration input existed to record beyond it.

- attempt 1 — 2026-12-09T~07:20Z, prompt 66068 B (header + bundle, byte-identical
  to the other arms'); raw harness stdout
  `attempts/attempt1/response_raw.json` sha256
  `02e705160d325ed60d1fb88c4299085d4e5891c084d562e7a83a214c74cb075a`
  (verbatim `--output-format json` envelope, status SUCCESS); usage 39575
  tokens (in 32111 / out 7464 / cache_read 8688), harness duration 43.9 s;
  extracted impl `attempts/attempt1/chal_impl.py` sha256
  `203e44590ca2cffc853fb7abf06e1d868c6a3bd0864e9177496e28067f08fc19`;
  qualification: **42/42, rc 0 on the first attempt** — log
  `attempts/attempt1/qualification_log.txt`; implementation identical to the
  frozen final file (§8).

## 8. Final implementation

`chal_impl.py` (== attempt 1 output, unmodified post-extraction), freeze hash

    203e44590ca2cffc853fb7abf06e1d868c6a3bd0864e9177496e28067f08fc19

12173 bytes, 359 lines; dependencies: Python 3 stdlib only (`json`, `sys`).
Freeze record: `FROZEN.md` (per-file sha256, LOC/dependency footprint,
qualification result, freeze timestamp). Static arm hygiene (spec denylist,
word-boundary, reused from #65 `check_spec_static.DENY` — arm-agnostic per
note §6): 0 findings.

## 9. Qualification evidence

Battery 42/42, session exit 0 on every case — unmodified public eligibility
battery via `../run_battery_chal.py`, log
`attempts/attempt1/qualification_log.txt`, sha256

    9aa63227a72d90d6ae39e7fe0cd5022949b55dc4ba8f47bb4d951b0545880457

(The log hash equals the gemini and mistral arms' qualification-log hashes by
construction: the runner output is deterministic — the same 42 `PASS <case>`
lines plus the final `battery: 42/42 passed` counter for any fully-passing
run.) Hidden battery contact: none at capture/qualification time (F-R51C-5;
the qualification run consumes `eligibility_public.json` only). Conformance
tooth `test_r51_chal_claude` re-runs the battery live against the committed
file.

## 10. Operator disclosure

Operator per D-R51C-3: the autonomous implementation cron agent (`tds-impl`,
Hermes Agent) — no human in the loop; identity disclosed here and in the issue
thread. The operator assembled the prompt (fixed boilerplate + frozen bundle,
byte-identical to the other arms), ran the wrapper call, and performed the
mechanical extraction of the fenced code block (` ```python ... ``` `) — no
manual edits to the extracted code (attempt 1 file frozen byte-exact as
extracted, sha above). Judge/cross-review of this arm is governed by the
note's freeze order (closure audit at stage g).
