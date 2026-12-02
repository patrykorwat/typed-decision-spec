# Adjudication log (Amendment 5, D-M3-5)

Entry format: case id | Labeler-1 gold | Labeler-2 | resolution | rationale |
adjudicator | separation assertion. Labels are never hand-edited in place; a
noul gold change necessarily changes the case-file sha256 (visible in the
manifest `cases[].file_sha256`, recomputed by `build_manifest.py`).

## noul-s005 (2026-12-02, M3-d, ref #54)

- **Case:** `noul-s005` (noul, test split) — "Does the bulletin state that a
  90-day pass costs less than three monthly passes?" Excerpt
  (`sources/noul-s005.txt`, sha256 `abf085d9…`, unchanged): 90-day pass 180
  points; monthly pass 70 points.
- **Labeler-1 gold:** `NO` (human, by-construction, 2026-11-29).
- **Labeler-2:** `YES` (gemini-4-hydrogen via agy 1.5.21, harness branch,
  run_r2_m3_c, 2026-12-01T22:36:05Z).
- **Resolution: fix spec/data** — gold corrected `NO` -> `YES` in
  `cases/noul/noul-s005.json` (excerpt untouched; `excerpt_sha256` unchanged).
- **Rationale:** the stated prices make the statement arithmetically true:
  3 x 70 = 210 > 180 = 90-day pass, so the plain excerpt-entailment reading
  supports YES. The corpus convention counts derived comparisons (sibling
  case `noul-s003`: derived price comparison, gold YES). The original NO has
  no documented construction rationale anywhere in the repo (no builder
  script covers the `noul-s00x` family); the most plausible authoring error
  is keying the near-miss to ONE monthly pass (180 > 70 -> NO) instead of
  three.
- **Adjudicator:** `porwat` (disclosed CONFLICTED sole-human; ruling issued
  by user directive 2026-12-02, delegating the M3-d call on the evidence
  above).
- **Separation assertion:** `second_labeler != adjudicator` — HOLDS
  (Labeler 2 is a model, the adjudicator is human).
- **Effects:** `build_manifest.py` re-run (manifest `cases[].file_sha256`
  for noul-s005 + `dataset_sha256` recomputed per D-M3-6 step 3);
  `kappa_report.py` re-run over the committed `run_r2_m3_c` dir (noul
  agreement 30/30; the freeze gate stays evaluated on the FINAL run only,
  D-M3-4). Review coverage, sample membership, quotas and floors unchanged
  (no case dropped; D-M3-5b not triggered).
