# FROZEN — arm `gemini` (R51-C challenge, #66)

Freeze timestamp: 2026-12-09T01:29:15Z (UTC).
Freeze-order position: after the capture-config freeze `363cd8f`
(bundle + builder + tooth), before any hidden-battery contact (F-R51C-5).
Qualification result: **42/42, rc 0** (`attempts/attempt2/qualification_log.txt`).

## Per-file sha256 (at freeze time)

    138a2a3d33d96c403b330f7ecaa543f2d517e53223f4eb0f00989d0f389b8892  chal_impl.py
    cbfd5af4ff1e3485978d182e71845d1e109cc50ee4cfeb1c769fca5aaa062095  ../prompt_bundle_chal.txt (shared capture input, frozen at 363cd8f)
    6b1b61aa66957ab1c4ec33543f134b17f5b0da16fc3707dadc24de5f58918689  attempts/attempt1/response_raw.json
    26c88dff33b066076b8f0500279537ff01b9e619494005d8e22f38773528e9b0  attempts/attempt1/chal_impl.py
    8c055c1bb1eb2ea76f17b12416d4a4e92cbb916f0cb273508b13deef44f57f98  attempts/attempt1/qualification_log.txt
    134e66abe54d0555fcf1e0590f2c5febbd929c297212ba9381590eee421e4704  attempts/attempt1/prompt_header.txt
    c4b8ba46d2ae18503f2c99e80772c6edfdbeee0831d98b0fd666ce8766870f70  attempts/attempt1/call_meta.json
    a2fab8ec0090c24f24e7439e601bfde50603eee94f0ee584dbe86a9a25440c01  attempts/attempt2/response_raw.json
    9aa63227a72d90d6ae39e7fe0cd5022949b55dc4ba8f47bb4d951b0545880457  attempts/attempt2/qualification_log.txt
    8d6c19083e887b7656bf111fc25f61ef688aec67ca0f440b96b0e261596ede52  attempts/attempt2/prompt_header.txt
    be0fc6868b711a27ecc33b3daaa5430ec12c81de64dfdf59fa48a18fa04c2569  attempts/attempt2/call_meta.json

## LOC / dependency footprint

- `chal_impl.py`: 584 lines, 24881 bytes; imports `json`, `sys` (Python 3
  stdlib only, zero third-party dependencies).
- Attempts archived verbatim (raw provider responses + call metadata); no
  post-extraction edits to the frozen implementation.

## Provenance summary

- model: alias `gemini-2.5-flash` -> reported snapshot `gemini-3.5-flash-lite`
  (both calls, recorded as observed per D-R51C-5)
- harness: direct `v1beta generateContent`, `temperature=0`,
  `maxOutputTokens=65536` (`temperature_controlled=true`)
- bundle: sha256 `cbfd5af4…2095` (full hash in MANIFEST §6)
- iteration: 2 attempts (D-R51C-6 cap 5), attempt 2 = revision of own attempt-1
  output + public-battery failure log; no cross-arm material
- static arm hygiene (spec denylist, #65 pattern): 0 findings
