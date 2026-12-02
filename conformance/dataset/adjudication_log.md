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

---

All six units below are **content-review defects** found by the M3-b (2/2)
content review (2026-12-02, review run `m3b_review`, 213/213 units, 0
INVALID): 207 `pass`, 6 `fixed`, 0 `dropped`. They are not Labeler-1 vs
Labeler-2 label disagreements; the entry format is adapted accordingly.
The reviewer is the disclosed content-only reviewer (`DISCLOSED_REVIEWER`
in `checks.py`), NOT an independent second labeler; `porwat` stays the
adjudicator backstop per commit f3f74c3. Data fixes land in a follow-up
builder commit BEFORE any freeze (M3-e); golds are re-verified against the
repaired text as part of that sub-step.

## act-cluster-ra02 / act-r004 (2026-12-02, M3-b 2/2, ref #44 #54)

- **Unit:** `act-cluster-ra02` (act, case `act-r004`).
- **Review verdict:** `fixed` — scenario prose says "31-point handling
  surcharge on top of a 30-point base" (implying 61), contradicting the
  cost table (handling = 31); tables and tie-breaks otherwise sound.
- **Resolution: fix spec/data** — correct the prose to match the cost
  table (table is the computed-gold source; prose is derivative).
- **Rationale:** gold is COMPUTED via `labeler.label_act` from the cost
  table, so the table governs; the prose mis-transcription is an authoring
  defect with no effect on gold once repaired.
- **Adjudicator:** `porwat` (per user directive 2026-12-02 delegating the
  M3-b follow-up: "use agy — the agents do not need me").
- **Separation assertion:** reviewer is disclosed non-independent
  (model agent, user-delegated); adjudicator is the human owner — the
  D-M3-5 rule `second_labeler != adjudicator` HOLDS.
- **Effects:** pending builder fix (prose edit in the act-r004 cluster
  builder); gold unchanged; no manifest/mapping impact expected (case
  content hash changes -> `build_manifest.py` re-run required).

## act-cluster-ra33 / act-r079 (2026-12-02, M3-b 2/2, ref #44 #54)

- **Unit:** `act-cluster-ra33` (act, case `act-r079`).
- **Review verdict:** `fixed` — prose says the candle-flare upgrade has a
  "2% tail at 32", contradicting the explicit cost table and the actions
  dist weight 9 (9%).
- **Resolution: fix spec/data** — correct the prose to the table/dist
  value (9 at 32).
- **Rationale:** same as act-r004 — computed gold follows the table; the
  prose contradiction is an authoring defect.
- **Adjudicator:** `porwat` (per user directive 2026-12-02, as above).
- **Separation assertion:** HOLDS (disclosed non-independent model
  reviewer; human adjudicator).
- **Effects:** pending builder fix (prose edit); `build_manifest.py`
  re-run after the content change.

## noul-r024 (2026-12-02, M3-b 2/2, ref #44 #54)

- **Unit:** `noul-r024` (noul).
- **Review verdict:** `fixed` — superscripts were stripped in BOTH the
  excerpt ("10 30", "10 -30") and the question ("10 24"), leaving
  ambiguous/malformed numbers instead of 10^30, 10^-30 and 10^24.
- **Resolution: fix spec/data** — restore the superscript forms in
  excerpt and question from the archived source; re-verify gold against
  the repaired text.
- **Rationale:** a transcription-layer defect (superscript flattening)
  that corrupts the very quantities the case turns on; the intended
  by-construction gold was authored against the superscripted text.
- **Adjudicator:** `porwat` (per user directive 2026-12-02, as above).
- **Separation assertion:** HOLDS (as above).
- **Effects:** pending builder fix (excerpt + question; source file
  touched too — `source_archive_hashes` re-check); case content hash
  changes -> `build_manifest.py` re-run; mapping re-pin per pinned policy
  if the content hash enters the mapping inputs.

## noul-r148 (2026-12-02, M3-b 2/2, ref #44 #54)

- **Unit:** `noul-r148` (noul).
- **Review verdict:** `fixed` — the question drops "capable of" from the
  excerpt's official definition ("storms that are capable of producing"),
  altering the definition and making the gold `YES` ambiguous.
- **Resolution: fix spec/data** — restore the qualifier in the question
  so it matches the excerpt verbatim; gold re-verified against the
  repaired text.
- **Rationale:** the qualifier is part of the official definition the
  case quotes; dropping it changes the entailment target. Restoring the
  verbatim phrase restores the intended by-construction reading.
- **Adjudicator:** `porwat` (per user directive 2026-12-02, as above).
- **Separation assertion:** HOLDS (as above).
- **Effects:** pending builder fix; `build_manifest.py` re-run; mapping
  re-pin per pinned policy as needed.

## noul-r247 (2026-12-02, M3-b 2/2, ref #44 #54)

- **Unit:** `noul-r247` (noul).
- **Review verdict:** `fixed` — the excerpt is truncated mid-sentence at
  the end ("data indicator" without completion or punctuation);
  checklist items 1 and 3 pass.
- **Resolution: fix spec/data** — extend the excerpt to the completing
  sentence from the archived source; re-verify gold.
- **Rationale:** a truncated quotation misrepresents the source and can
  change entailment; the fix restores the verbatim source span.
- **Adjudicator:** `porwat` (per user directive 2026-12-02, as above).
- **Separation assertion:** HOLDS (as above).
- **Effects:** pending builder fix (excerpt + `source_archive_hashes`
  re-check); `build_manifest.py` re-run; mapping re-pin per pinned
  policy as needed.

## noul-r250 (2026-12-02, M3-b 2/2, ref #44 #54)

- **Unit:** `noul-r250` (noul).
- **Review verdict:** `fixed` — the excerpt states 404 indicates not
  finding a representation OR unwillingness to disclose that one exists;
  the case dropped the second disjunct, making the question ambiguous
  and the gold `YES` overstated.
- **Resolution: fix spec/data** — restore the full two-disjunct sentence
  from the archived source; gold re-verified against the repaired text.
- **Rationale:** the second disjunct is load-bearing for the question's
  reading; the by-construction gold was authored against the full
  definition.
- **Adjudicator:** `porwat` (per user directive 2026-12-02, as above).
- **Separation assertion:** HOLDS (as above).
- **Effects:** pending builder fix; `build_manifest.py` re-run; mapping
  re-pin per pinned policy as needed.
