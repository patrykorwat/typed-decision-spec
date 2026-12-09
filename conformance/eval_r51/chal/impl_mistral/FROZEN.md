# FROZEN — arm `mistral` (R51-C challenge, #66)

Freeze timestamp: 2026-12-09T04:06:00Z (UTC).
Freeze-order position: after the capture-config freeze `363cd8f`
(bundle + builder + tooth) and the gemini arm freeze `a27aab2`, before any
hidden-battery contact (F-R51C-5).
Qualification result: **42/42, rc 0** (`attempts/attempt2/qualification_log.txt`).

## Per-file sha256 (at freeze time)

    95b691226361f878cdf12a07f37faf1e92e626edb6d79fc80df23a6c01af7711  chal_impl.py
    cbfd5af4ff1e3485978d182e71845d1e109cc50ee4cfeb1c769fca5aaa062095  ../prompt_bundle_chal.txt (shared capture input, frozen at 363cd8f)
    92f384dbe702fcdbece2f1114a0b40cd06e553b312ca4c56a0d4abf21a3fddab  attempts/attempt1/response_raw.json
    39f5dad27eae9923517f9b9bce767b8c4993271acc4b4d467bade49ccbfae561  attempts/attempt1/call_meta.json
    98328b86138d4c46e75243183a17e7b11d4174dba9fc3e816a5570004f94064c  attempts/attempt1/qualification_log.txt
    134e66abe54d0555fcf1e0590f2c5febbd929c297212ba9381590eee421e4704  attempts/attempt1/prompt_header.txt
    c3a5412ff7fc154a22849d6f3c7858c881c1dd084f884bf5b84b98842e2ee188  attempts/attempt2/response_raw.json
    95b691226361f878cdf12a07f37faf1e92e626edb6d79fc80df23a6c01af7711  attempts/attempt2/chal_impl.py
    9aa63227a72d90d6ae39e7fe0cd5022949b55dc4ba8f47bb4d951b0545880457  attempts/attempt2/qualification_log.txt
    134e66abe54d0555fcf1e0590f2c5febbd929c297212ba9381590eee421e4704  attempts/attempt2/prompt_header.txt
    8dde9f38ee819254b606032a36ea7303bda59dc377bbb83c85ca322894183822  attempts/attempt2/call_meta.json

## LOC / dependency footprint

- `chal_impl.py`: 458 lines, 18445 bytes; imports `json`, `sys` (Python 3
  stdlib only, zero third-party dependencies).
- Attempts archived verbatim (raw provider responses + call metadata); no
  post-extraction edits to the frozen implementation.

## Provenance summary

- model: alias/snapshot `mistral-large-latest` (both calls, recorded as
  observed per D-R51C-5; envelope carries no separate snapshot id)
- harness: direct `v1/chat/completions`, `temperature=0`,
  `max_tokens` 16384 (attempt 1, truncated) / 65536 (attempt 2)
  (`temperature_controlled=true`)
- bundle: sha256 `cbfd5af4…2095` (full hash in MANIFEST §6)
- iteration: 2 generation calls (D-R51C-6 cap 5); attempt 2 = same-prompt
  re-run with raised output budget, no new iteration input; no cross-arm
  material
- static arm hygiene (spec denylist, #65 pattern): 0 findings
