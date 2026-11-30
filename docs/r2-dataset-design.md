# R2 design note: frozen evaluation dataset + independent gold labels (#44)

Status: DESIGN v2 (post-judge; dataset code and cases land only after
this revision).
v1 was audited by the independent judge (Antigravity/Gemini, 2026-11-29):
verdict FIX-FIRST, 6×P1 / 5×P2 / 2×P3. Every P1 and every actionable P2/P3
is applied in this revision; the mapping finding → change is recorded on
issue #44.
Implements the scope of issue #44 (R2, P0) within the 2026-12-06
dataset/preregistration timebox from the governance record
(`docs/governance/value-experiment-preregistration.md`, Amendments 3–4).
Decisions are numbered R2-D1 … R2-D10 plus R2-D1b (added in v2). This
note is Python/docs-only work under the #51 Lean freeze — no
Lean/frozen changes.

## 0. The gap being closed

The repo has a formal contract family (Lean), a reference adapter
(`conformance/adapter.py`), a capture layer (`conformance/capture/`,
R1 M1) — and NO evaluation dataset. Every "real-model number" reported
so far comes from synthetic vectors. Issue #44: the dataset decides
whether any real-model number means anything. It must exist BEFORE the
runner (R3/#45), with independent gold labels, principled splits, and a
reproducible frozen manifest.

Constraint inherited from the governance record (Amendment 4): the
minimum contract set is **act, tool, noul** — the budgeted-agent
scenario's needs plus one binary type. choice/multi/score are stretch
goals AFTER the freeze; this note designs the three minimum types.

## R2-D1 — Scope: three types, task shapes

| QType | Task shape | Gold label |
|---|---|---|
| `noul` | OPEN-BOOK YES/NO question over an archived verifiable source excerpt supplied in the prompt (grounded fact check) | YES/NO entailed by the archived excerpt |
| `act` | choose one action from a declared vocabulary with EXPLICIT numeric cost distributions in the prompt (an honest arithmetic word problem; regret measurable) | min-exact-cost action (rule-derived) |
| `tool` | choose the correct next tool from a declared vocabulary, given the full written procedure spec + serialized current state in the prompt | correct next step per the spec (rule-derived) |

`act` cost semantics follow the act contract (README): confidence =
trustworthiness of the action choice itself; cost is a separate scale
(MAX_COST=100 per entry). `tool` label semantics follow the recorded
distinction: **next-step correctness is NOT technical invocation
success** — a case is labeled by which tool the procedure says comes
next, never by whether the call would return 200.

Prompt-visibility is explicit per type (v2): the model sees the
archived excerpt (noul), the explicit cost table (act), the full
procedure spec + state (tool). No hidden-information cases.

## R2-D1b — Case schema and exact arithmetic (v2)

- `noul`: open-book — the prompt carries the archived source excerpt
  (exact byte-bounded excerpt, hash-recorded); the question is answerable
  from the excerpt alone. No closed-book recall cases (they would need
  an `as_of_date` and risk pre-cutoff saturation).
- `act`: the prompt carries the action vocabulary and each action's
  cost distribution as explicit numbers. "Real costs" means real-world
  scenario costs scaled to the contract scale (`0 ≤ cost ≤ 100` per
  entry), not real-money amounts. Weight normalization: integer weights
  summing to 100 per distribution (mirrors the contract's `Pct` scale).
- `tool`: the prompt carries the full procedure spec text and the
  serialized current state; the label rule is a table keyed by
  (spec id, state predicate) → tool.
- Arithmetic: `labeler.py` computes `Σ cost·weight` with Python `int`
  or `fractions.Fraction` ONLY — never `float` (deliberately small
  near-miss margins would make IEEE-754 rounding flip selections vs the
  contract's exact integer arithmetic). Integer weights (sum 100) keep
  everything in `int`.
- Near-miss rule (quantified, v2): every non-tie `act` case satisfies
  `0 < exactCostNum(runner-up) − exactCostNum(best) ≤ 20` (exact-cost
  units on the 0–10000 scale that Σ cost·weight with weights ≤ 100
  yields). A small explicit tie-break subset (first-declared rule
  exercised) is included per type: ≥10% of `act` test cases are exact
  ties.

## R2-D2 — Gold-by-construction + independent labeler module

Where the contract allows, gold is derived from case CONSTRUCTION, not
authored by judgment: `act` cases carry numeric per-action cost
distributions, so the correct action is the argmin of exact cost
(Σ cost·weight, first-declared tie-break — the same criterion the
contract formalizes, but computed by an INDEPENDENT script that shares
no code with `conformance/adapter.py` or `conformance/capture/`);
`tool` cases carry a written procedure spec id, and the label follows
from the spec by an explicit rule table. `noul` labels are anchored in
the archived excerpt (R2-D3). The labeler lives in a separate module
(`conformance/dataset/labeler.py`) importing nothing from the system
under test; this is the "rule-based labeler preferred" clause of the
issue, satisfied by construction.

Disclosure (issue requirement): the case AUTHOR and the rule-table
author are the supervisor's author side (this repo's agent workflow,
model family GLM — logged in the authorship record) — recorded as NOT
independent of the supervisor's assumptions; the derivation itself is
mechanical, which is what the rule-based preference buys.

## R2-D3 — Source policy

Every case carries provenance: `source_url` + archival permalink (or
by-construction spec id), retrieval/authoring date, and for `noul` a
committed normalized UTF-8 excerpt under `conformance/dataset/sources/`
with its SHA-256 recorded in the manifest. Sources are restricted to
permissively licensed or public-domain material (CC-BY-SA Wikipedia /
Wikidata, IETF RFCs, government/regulatory publications, open-license
technical specs); `source_license` is recorded per case. No raw
full-page dumps of arbitrary web pages in the public repo — excerpts
with full attribution only.

## R2-D4 — Splits, leakage key, mapping-table provenance

Three splits: `dev` (case authoring iteration), `calibration`
(threshold/τ selection), `test` (held-out; the ONLY split reported for
headline numbers). The leakage key is the **source-cluster id**: cases
sharing a document/source variant or procedure-spec family share the
cluster id and land in the SAME split. The cluster→split assignment is
generated by a documented seeded deterministic script, and the
GENERATED table is committed — split membership is inspectable AND
non-cherry-pickable (regenerating with the same seed reproduces the
table; any hand edit is a visible diff). The suite additionally
enforces the many-to-one invariants: one canonical `source_url` /
`procedure_spec_id` → exactly one `cluster_id` (v2). The test split is
never used for τ selection; the suite asserts calibration∩test = ∅ by
cluster.

M2 closing re-cut and machinery-seed retirement (#52, 2026-11-30): with
volume authoring complete at exactly the R2-D5 totals (act 175, tool
175, noul 300), the mapping was re-cut ONCE to the exact per-type
R2-D5 case-count targets (the 1:4:10 ratio): per type, clusters ranked
by `sha256(seed | cluster_id)` with the recorded seed `r2-m1-seed-4`
(no fresh random draw), the dev subset is the earliest-ranked-inclusive
subset whose case sizes sum EXACTLY to the dev target (canonical
tie-break: the lexicographically maximal indicator vector in rank
order, computed by integer subset-sum DP; calibration likewise on the
remainder; test = the rest — exact because the per-type corpus totals
equal the per-type target totals, which the generator asserts). The
table now records `seed`, `algorithm_version`, a cluster-inventory
hash (cluster_id → size → per-case content sha256, split-independent),
and `policy: "pinned"` (`pin_revision: 1`): the table is the DATUM,
the per-batch re-cut workflow is RETIRED — `--write` refuses a pinned
table, a deliberate re-pin requires `--new-pin --design-ref` (bumps
`pin_revision`) and a committed cut-log entry. Reproduction is retained
as a tamper alarm: adding/removing cases or clusters after the pin
trips check 2 loudly instead of silently re-cutting. Post-freeze change
policy: the test split is immutable after M3; growth (if any) is a NEW
pin revision with a full cut log and design-note reference, never an
edit. The cut log (`conformance/dataset/cut_log_r2_m2_recut.md`)
records the single cut attempt with per-split balance metrics and the
pre/post hashes; the pre-registered remedy ladder for a balance-band
failure (document deviation → dev/calibration-only cluster swaps, never
test → new pin revision) was not needed — all bands passed on the first
cut.

Cluster floors (v2): per type per split, ≥ N distinct clusters — noul
test ≥ 50, act/tool test ≥ 30 — and ≤ 5 cases per cluster, so the
risk-bound arithmetic below is not inflated by intra-cluster
correlation.

## R2-D5 — Sizes and the arithmetic they license

Review arithmetic adopted from the issue: 0 errors in 100 accepted
decisions still bounds risk at ~2.95% (95% one-sided, rule of three
3/n); zero errors is not zero risk and the report must carry the bound.

v2 correction (judge P1-4): `3/n` bounds the risk over **accepted**
decisions (`n_accepted` after gating), not the split size `N_test`.
With a deliberately non-saturated dataset (R2-D6) the gate abstains on
uncertain cases, so `n_accepted ≤ N_test`. The manifest therefore does
NOT freeze a "licensed bound"; it records the
`ideal_zero_abstention_floor = 3 / N_test` per type, explicitly
caveated as valid only at 100% coverage, 0 errors, and independent
clusters. Actual reported risk bounds are computed dynamically in
R3/#49 from `n_accepted` using exact Clopper–Pearson bounds plus
cluster-robust (cluster-bootstrap) intervals.

Right-sized targets (v2; single-human review capacity before
2026-12-06):

| Type | dev | calib | test | zero-abstention floor (0 errors, 100% coverage) |
|---|---|---|---|---|
| noul | 20 | 80 | **200** | ~1.5% |
| act | 15 | 60 | **100** | ~3.0% |
| tool | 15 | 60 | **100** | ~3.0% |

(550 cases total; calibration ≥ 60 per type so a single calibration
error moves the τ-selection risk estimate by ≤ ~1.7%, judge P2-9. The
floors are per type and never pooled — pooling would overstate each
type's precision. If #49 coverage-adjusted bounds prove too loose for
the verdict, a v1.1 dataset expansion is the remedy, recorded as such.)

Human-review SLA (v2): the user reviews 100% of `tool` procedure specs,
100% of `act` scenario families, and a stratified audit sample of `noul`
cases (≥ 25%), with a defect-rate stop rule — any found defect triggers
a full review of the affected construction batch.

## R2-D6 — Ceiling audit (T1): no saturated cases

Dataset design avoids cases where the model's top probability is
necessarily near 1.0 (they cannot separate thresholds and inflate
apparent gate value). Construction rules: every `act` case has a
near-miss action within the R2-D1b margin; every `tool` case has a
plausible-but-wrong next step in the vocabulary; `noul` questions are
UNAMBIGUOUSLY worded over non-trivial, nuanced or recent verifiable
facts (boundary dates, explicit exception clauses, numeric thresholds
stated in the source) — human readers agree on the label while the
model exhibits genuine epistemic uncertainty. Ambiguous wording is
excluded (it would be irreducible label noise, not model uncertainty —
v2).

The ceiling property stays AUDITABLE without mutating the frozen
manifest (v2): ceiling telemetry lives in a separate APPEND-ONLY
artifact `conformance/dataset/ceiling_audit.<run_id>.json`, keyed by
`dataset_sha256`, recording per type AND PER SPLIT two distributions —
`max_y P(y)` (confidence) and `P(y_gold)` (correct-class probability) —
with count/min/median/max and the fraction of cases ≥ 0.95. The frozen
`manifest.json` contains no run telemetry and no post-freeze
placeholders. Non-saturation is PRE-VALIDATED before freeze on the
dev/calibration splits with a proxy model from a non-excluded family
(never the engine under test, never on test); the post-freeze rule for
the engine run is preregistered: if the engine's ceiling_audit on test
shows saturation, that is FLAGGED in the #49 report — the test split is
NEVER edited in response to test scores.

## R2-D7 — Labeler independence, second labeler, adjudicator

Per the issue's review amendments, sharpened in v2:

- Family exclusion: no gold label AND no case content comes from the
  model under test or a close relative (same family as the engine or as
  any judge in the workflow). With TypeSafe Jev as the planned R1
  engine, nothing Jev-family touches authoring or labeling; the AGY
  judge (Gemini) is used for DESIGN audit only, never as a labeler. The
  authorship record carries machine-readable identities (`model_id` /
  `human_id`) for: case authoring, rule-table authoring, Labeler 1,
  Labeler 2, adjudication (v2).
- Second labeler (non-vacuous, type-specific protocols — v2):
  - `noul`: a locally hosted open-weight model from a family distinct
    from both the engine (Jev) and the authoring workflow (GLM), exact
    model id logged, reading the archived excerpt (no rule table
    exists to copy — this measures label validity, not code
    duplication).
  - `tool`: Labeler 2 derives the next tool from the WRITTEN PROCEDURE
    SPEC + prompt only, blind to the rule table — measuring
    spec-to-rule fidelity, not re-implementation of the table.
  - `act`: two distinct roles — (i) an exact-arithmetic differential
    test (independent second implementation of argmin; catches coding
    bugs) AND (ii) semantic verification that the scenario prompt's
    vocabulary and cost table match the task description (catches
    construction errors the arithmetic cannot see).
  - Sampling is stratified so the TEST split itself meets ≥10% overall
    AND ≥15 cases per type — a sample drawn only from dev would pass
    checks while leaving test unverified (v2).
- Agreement gate (v2): Cohen's kappa per type must reach **κ ≥ 0.80**
  at freeze; below the gate the affected spec/cases are revised (or the
  case dropped) BEFORE freeze — the kappa value plus case counts is
  computed in the suite and reported with the dataset.
- Adjudication (v2): disagreements on rule-derived types are resolved
  by fixing the underlying spec/cost data or dropping the case — never
  by hand-editing a label (which would break the R2-D9 label-rule
  re-run check).
- Adjudicator governance (v2): no external human adjudicator is
  recruitable before 2026-12-06, so this note proposes **Governance
  Amendment 5**: P. Orwat is recorded as CONFLICTED SOLE-HUMAN
  adjudicator (he directs the supervisor project), barred from acting
  as Labeler 2 on any item he may have to adjudicate, with a committed
  adjudication log (written rationale per resolved disagreement). Hard
  separation enforced: `second_labeler != adjudicator` on every
  adjudicated item. The amendment is a governance-record change and
  lands as its own commit before M2. **ADOPTED as R2 M0
  (2026-11-29)**: canonical text in
  `docs/governance/value-experiment-preregistration.md` ("Adjudicator
  governance (Amendment 5)" + Amendment 5 row in the append-only
  history; the TBD block records P. Orwat as adjudicator); the
  manifest fields this creates (adjudicator identity, adjudication-log
  pointer, per-item second_labeler/adjudicator separation) are part of
  M1's schema work.

## R2-D8 — Manifest, freeze procedure, dataset hash

`conformance/dataset/manifest.json` (canonical JSON, committed, never
regenerated after freeze): per-split sha256 + case counts; per-case
provenance (source + license + archival permalink, labeler procedure +
identity, date); per-type second-labeler sample size (incl. the test
split) + Cohen's kappa; adjudicator + adjudication-log pointer +
authorship record with machine-readable identities; per-type
`ideal_zero_abstention_floor` (R2-D5); cluster floors (R2-D4). The
manifest carries `"freeze_state": "draft" | "frozen"` (v2): `draft`
runs the suite checks in schema/kappa-math mode without freeze floors
(so M1's seeded partial dataset does not fail CI), `frozen` enforces
everything and is required by R3/#45 before any headline experiment.

`dataset_sha256` is defined exactly (v2): the SHA-256 of canonical JSON
over `{split_hashes, mapping_table_hash, procedure_spec_hashes,
source_archive_hashes}` — excluding any post-freeze run telemetry. The
freeze commit records `dataset_sha256` in
`docs/governance/value-experiment-preregistration.md` (the TBD block).
Frozen = committed; a change after freeze is a NEW dataset version, not
an edit.

## R2-D9 — Suite checks (teeth, not prose)

New conformance tests (integrated into `conformance/conformance.py`;
v2 makes every check mechanical and symmetric):

1. Hash integrity: recompute every split sha256 from the committed case
   files against the manifest; verify committed archived source files
   exist on disk and match their recorded SHA-256; verify
   `dataset_sha256` recomputes from its defined inputs.
2. Split integrity: no cross-split duplicate by the leakage key;
   calibration∩test = ∅ by cluster; the committed mapping table matches
   the seeded script's regeneration; many-to-one: one canonical
   `source_url` / `procedure_spec_id` maps to exactly one `cluster_id`.
3. Floors (only in `freeze_state: frozen`): ≥15 second-labeler cases
   per type AND ≥10% overall, stratified so the test split alone meets
   both; κ ≥ 0.80 per type; cluster floors per R2-D4.
4. Label-rule teeth: `labeler.py` re-run on EVERY `act` AND `tool` case
   (a hand-edited label fails); `act` near-miss margin and explicit
   tie-break subset present; `tool` vocabulary ≥ 2, gold ∈ vocabulary,
   plausible distractor present.
5. Provenance completeness: every case has source/license/labeler/date;
   `noul` cases have a committed excerpt with recorded hash.
6. Semantics guards, mechanical: the `tool` case schema REJECTS
   invocation-success fields (HTTP status, exit codes) — a case
   carrying them fails validation; `act` cost entries within
   `0 ≤ cost ≤ 100`, integer weights summing to 100; labeler arithmetic
   int/Fraction only.
7. Balance guards (v2): `noul` YES share per split within [40%, 60%];
   `act`/`tool` gold-at-index-0 frequency within tolerance of `1/k`
   (guards against exploiting the first-declared tie-break and
   positional bias).
8. Family-exclusion guard (v2): every machine-readable identity in the
   authorship/labeler record is checked against the exclusion denylist
   (engine family + judge family).

## R2-D10 — Staged milestones

- **M0 (v2, before M2):** Governance Amendment 5 commit (conflicted
  sole-human adjudicator + adjudication-log rule) — governance-record
  change, lands before any labeling starts.
- **M1 (this issue, unblocked):** directory + manifest schema +
  `labeler.py` (act/tool rules) + suite checks 1–8 running on a seeded
  partial dataset in `freeze_state: draft`; split tooling (seeded
  mapping-table generator).
  As-built (2026-11-29): landed as `conformance/dataset/` — schema,
  independent labeler, seeded mapping generator, canonical manifest
  builder, checks 1–8, and the 30-case machinery seed (winner
  `r2-m1-seed-4` from a documented deterministic balance search);
  20 suite tests with per-check tamper teeth and a non-vacuous
  frozen-floor gate. Draft proportions are equal thirds (machinery
  only); M2 regenerates with the R2-D5 ratios and real cases.
- **M2:** case authoring to R2-D5 targets (sources fetched + excerpted
  + archived with license; user content review per the R2-D5 SLA);
  second-labeler procedures run (incl. the non-GLM open-weight model
  for noul); kappa computed; dev/calibration non-saturation
  pre-validation with the proxy model.
- **M3:** freeze commit (manifest `freeze_state: frozen`, dataset_sha256
  into the preregistration TBD block, authorship + adjudication log
  recorded) → unblocks R3 (#45) and the #49 timeline.
M2 case authoring volume is the long pole; M1 lands the machinery so
authoring is checkable from the first case.
