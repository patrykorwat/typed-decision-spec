# R2 M2 closing cut log — exact R2-D5 re-cut + machinery-seed retirement (#52)

One-shot event record required by the #52 judge conditions (pre-registered
balance-failure policy; every attempt logged; pre/post hashes recorded).

## Event

- Date: 2026-11-30 (single cut attempt; no retries, no re-seeding).
- Trigger: M2 volume authoring complete at exactly the R2-D5 totals
  (act 175, tool 175, noul 300) — the generator asserts
  per-type corpus totals == per-type target totals before cutting.
- Seed: `r2-m1-seed-4` (the recorded lineage seed; NO fresh random draw).
- Algorithm: `r2-d5-exact-v1` — per type, clusters ranked by
  `sha256(seed | cluster_id)`; dev = earliest-ranked-inclusive subset with
  case sizes summing EXACTLY to the dev target (canonical tie-break:
  lexicographically maximal indicator vector in rank order, integer
  subset-sum DP); calibration likewise on the remainder; test = the rest.
- Inventory hash pinned in the table: `aa0eb91cdd15be65eee06bd9b73b3765cbe6057eb3c6b1349cc1b061d48d96f2`
  (cluster_id → size → per-case content sha256 EXCLUDING the split field,
  so the pin keys corpus content, not split placement).
- Pin: `policy: "pinned"`, `pin_revision: 1`, `schema_version: 2`.
  Migration note: the legacy table (schema v1, no policy) was replaced via
  `--write` (the one permitted path for an unpinned table); from now on a
  re-cut requires `--new-pin --design-ref <ref>` and a cut-log entry here.

## Realized per-type per-split case counts (== R2-D5 targets, exact)

| Type | dev | calibration | test | total |
|---|---|---|---|---|
| noul | 20 | 80 | 200 | 300 |
| act | 15 | 60 | 100 | 175 |
| tool | 15 | 60 | 100 | 175 |

Corpus total: 650 cases over 246 clusters (act 79, tool 59, noul 108).

## Balance metrics of the single attempt (check 7 bands: noul YES share
## within [40%, 60%]; act/tool gold-at-index-0 within 0.15 of 1/3)

| Type/split | noul YES | act idx0 | tool idx0 |
|---|---|---|---|
| dev | 11/20 (55%) | 5/15 (33.3%) | 5/15 (33.3%) |
| calibration | 40/80 (50.0%) | 20/60 (33.3%) | 20/60 (33.3%) |
| test | 99/200 (49.5%) | 32/100 (32.0%) | 33/100 (33.0%) |

All bands PASS on the first cut — the pre-registered remedy ladder
(document deviation → dev/calibration-only cluster swaps, never test →
new pin revision) was NOT invoked.

## Split-field-only diff (machine-verified)

Per-case canonical content sha256 EXCLUDING the `split` field, computed
from the committed corpus immediately before the re-sync (650 hashes,
recorded in the run's working notes) and recomputed after syncing 334
case files to the new assignment: 650/650 content-identical, zero diffs.

## Hash chain: pre → post

| Quantity | Pre (pin ea97a073…) | Post (pin 55aaa6d8…) |
|---|---|---|
| mapping_table_hash | 2d893a6bd9f7a26662bb7a0647e3b5d086f3de4e2c3df95f0b581a66e6cb26d6 | 04423d6313352a7bd707974bc406e0f850fc3ad95d5a64e66c06c68381b7111a |
| dataset_sha256 | ea97a07344aab8aee51b869a8a7edd2e286a92b28127f86300c50d6c33e55f78 | 55aaa6d85ae44fc9fa22e7fb5c3475e1faa31de405074684544cd36bd593928b |
| split_hashes (dev/calib/test) | a585f2ee… / 03cead67… / 7bfc9ee4… | 7b038305… / 240b4940… / e44f47c2… |

Reason for the re-pin: "R2 final re-cut to exact R2-D5 targets +
machinery-seed retirement (#52); split-field-only case diff
(machine-verified); one canonical re-pin at M2 volume completion."

## Verification at the pin point

- `gen_mapping.py --check`: reproduction MATCHES the committed table.
- `test_dataset.py` 22/22 (incl. the two new check-2 teeth: unpinned
  policy, case-split drift).
- Full conformance suite with Lean export: run recorded on issue #52.


## Re-pin 2 — 2026-12-02, M3-d adjudication gold fix (#54, D-M3-5)

Reason: "M3-d adjudication of the single Labeler-2 disagreement `noul-s005`
resolved **fix spec/data** (gold `NO` -> `YES`, user directive 2026-12-02
delegating the ruling; rationale in `adjudication_log.md`). A noul gold
change alters the case content hash, so the pinned inventory hash changed
and the table was re-pinned (pin_revision 1 -> 2). Assignments verified
IDENTICAL (all 246 clusters, same splits; `noul-cluster-005` stays `test`);
no case added/dropped; D-M3-5b drop contingency NOT triggered."

## Hash chain: pre (pin 55aaa6d8…) → post (pin 2)

| Quantity | Pre (pin_revision 1) | Post (pin_revision 2) |
|---|---|---|
| dataset_sha256 | 55aaa6d85ae44fc9fa22e7fb5c3475e1faa31de405074684544cd36bd593928b | 209964cc5f6d6652567392a55d98f68a48a3a499453b1342b61102caeebebdad |

Verification at the pin point: `gen_mapping.py --check` MATCH; assignments
byte-identical pre/post; `kappa_report.py` re-run over `run_r2_m3_c`
(noul 30/30 -> 1000); full suite with Lean export recorded on issue #54.

## Re-pin 3 — 2026-12-02, M3-b 2/2 review fixes (#54, D-M3-5 builder sub-step)

Reason: "Six units the Labeler-2 review resolved **fix spec/data**
(`act-r004`, `act-r079` prose-vs-table; `noul-r024` superscripts,
`noul-r148` dropped qualifier, `noul-r247` truncated excerpt, `noul-r250`
dropped second disjunct — rationale in `adjudication_log.md`) were repaired
through their builders. Two source excerpts changed bytes
(`noul-r08.txt`, `noul-r83.txt` -> `source_archive_hashes` re-check) and six
case files changed content hashes; sibling cases sharing those sources
(`noul-r022`, `noul-r023`, `noul-r248`, `noul-r249`) re-pinned their
`excerpt_sha256`. The pinned inventory hash (member case sha256s) went
stale, so the table was re-pinned (pin_revision 2 -> 3). Assignments
verified IDENTICAL (all 246 clusters, same splits); no case added/dropped;
D-M3-5b drop contingency NOT triggered."

## Hash chain: pre (pin 2) → post (pin 3)

| Quantity | Pre (pin_revision 2) | Post (pin_revision 3) |
|---|---|---|
| dataset_sha256 | 209964cc5f6d6652567392a55d98f68a48a3a499453b1342b61102caeebebdad | a53b0ba939489000434f0e4868f7649326566282960837ca0374600a08b799fe |

Verification at the pin point: `gen_mapping.py --check` MATCH; assignments
byte-identical pre/post (246 clusters); full suite with Lean export recorded
on issue #54.
