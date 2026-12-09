# FROZEN — arm `claude` (R51-C challenge, #66)

Freeze timestamp: 2026-12-09T07:35:00Z (UTC).
Freeze-order position: after the capture-config freeze `363cd8f`
(bundle + builder + tooth), the gemini arm freeze `a27aab2` and the mistral
arm freeze `4cb841d`; scope deviation (agy wrapper, `temperature_controlled=false`)
amended pre-capture in issue comment 7531045450; before any hidden-battery
contact (F-R51C-5).
Qualification result: **42/42, rc 0** (`attempts/attempt1/qualification_log.txt`,
first attempt).

## Per-file sha256 (at freeze time)

    203e44590ca2cffc853fb7abf06e1d868c6a3bd0864e9177496e28067f08fc19  chal_impl.py
    cbfd5af4ff1e3485978d182e71845d1e109cc50ee4cfeb1c769fca5aaa062095  ../prompt_bundle_chal.txt (shared capture input, frozen at 363cd8f)
    02e705160d325ed60d1fb88c4299085d4e5891c084d562e7a83a214c74cb075a  attempts/attempt1/response_raw.json
    984552f051e3cd3f94b2803f1995fb51321e6e27c93d2201d8201af7f00b1105  attempts/attempt1/call_meta.json
    9aa63227a72d90d6ae39e7fe0cd5022949b55dc4ba8f47bb4d951b0545880457  attempts/attempt1/qualification_log.txt
    134e66abe54d0555fcf1e0590f2c5febbd929c297212ba9381590eee421e4704  attempts/attempt1/prompt_header.txt
    203e44590ca2cffc853fb7abf06e1d868c6a3bd0864e9177496e28067f08fc19  attempts/attempt1/chal_impl.py

## LOC / dependency footprint

- `chal_impl.py`: 359 lines, 12173 bytes; imports `json`, `sys` (Python 3
  stdlib only, zero third-party dependencies).
- Attempt archived verbatim (raw harness stdout + call metadata); no
  post-extraction edits to the frozen implementation.

## Provenance summary

- model: `claude-sonnet-5-5-medium` via agy 1.5.26 print mode; the envelope
  exposes no provider snapshot id (recorded as observed per D-R51C-5);
  conversation `2d4a5007-d169-4753-ac81-f3ff23c080b9`
- harness: agy wrapper (scope-amended 7531045450), `temperature_controlled=false`
  (no sampling controls in agy), `--dangerously-skip-permissions`,
  `--output-format json`
- bundle: sha256 `cbfd5af4…2095` (full hash in MANIFEST §6); prompt bytes
  identical to gemini/mistral arms
- iteration: 1 generation call (D-R51C-6 cap 5); qualified on the first
  attempt; no cross-arm material
- static arm hygiene (spec denylist, #65 pattern): 0 findings
