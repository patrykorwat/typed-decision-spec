# FROZEN — P-full freeze manifest (REQ-DEL-4)

Freeze timestamp (UTC): 2026-12-06T07:49:30Z

## Frozen artifacts (sha256)

| File | sha256 |
| --- | --- |
| `pfull.py` | `7d2a81df311b1b4ac0b024ea47a62b12878fd9daf6bffad612b7fbf7ae8a7e79` |
| `run_battery.py` | `62073bac6f475c33d91095da2b2a69a8a9af67eaaa1b2bfdb09305920d321221` |
| `behavioral_tests.py` | `1fc3501e4aee847f682d239afd1ca01d905ae77603f156d11b5dd5465b17b168` |

No `pfull.py` edits after the hash above was computed; any post-freeze
change constitutes a new disclosed freeze with a new hash (REQ-DEL-4).

## Size / dependency footprint (REQ-DEL-1)

- `pfull.py` LOC: **496 lines (wc -l)**, single file.
- Dependency footprint: **Python 3 stdlib only** (`json`, `sys`). No
  third-party packages, no network access, no local module imports
  (REQ-DET-2).

## Qualification gate (REQ-DEL-2)

- Public eligibility battery (`run_battery.py` over
  `eligibility_public.json`): **42/42 passed** — final green run
  2026-12-06 before this freeze; session exit code 0 on every case.

## Behavioral traceability (REQ-DEL-3)

- `behavioral_tests.py`: **53/53 REQ ids evidenced** (53 pass / 0 fail);
  declared-check list and id -> test -> result table in `coverage.md`.

## Provenance

Implemented from `blind_spec.md` (v1.2) and `eligibility_public.json`
only — blinded protocol, no reference sources, mirrors or hidden
scenarios; no network; developed entirely inside `impl_workspace/`.
Open interpretation choices and unpinned detail strings are recorded in
`NOTES.md`; no battery expectation remained unreconciled.
