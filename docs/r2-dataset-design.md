# R2 design note: frozen evaluation dataset + independent gold labels (#44)

Status: DESIGN v1 (pre-judge; dataset code and cases land only after the
judge audit of this note).
Implements the scope of issue #44 (R2, P0) within the 2026-12-06
dataset/preregistration timebox from the governance record
(`docs/governance/value-experiment-preregistration.md`, Amendments 3–4).
Decisions are numbered R2-D1 … R2-D10. This note is Python/docs-only
work under the #51 Lean freeze — no Lean/frozen changes.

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
| `noul` | YES/NO question over a verifiable public source (documented fact check) | YES/NO anchored in the cited source |
| `act` | choose one action from a declared vocabulary with REAL numeric costs (regret measurable) | min-exact-cost action (rule-derived) |
| `tool` | choose the correct next tool from a declared vocabulary, per a written procedure spec | correct next step per the spec (rule-derived) |

`act` cost semantics follow the act contract (README): confidence =
trustworthiness of the action choice itself; cost is a separate scale
(MAX_COST=100 per entry). `tool` label semantics follow the recorded
distinction: **next-step correctness is NOT technical invocation
success** — a case is labeled by which tool the procedure says comes
next, never by whether the call would return 200.

## R2-D2 — Gold-by-construction + independent labeler module

Where the contract allows, gold is derived from case CONSTRUCTION, not
authored by judgment: `act` cases carry numeric per-action cost
distributions, so the correct action is the argmin of exact cost
(Σ cost·weight, first-declared tie-break — the same criterion the
contract formalizes, but computed by an INDEPENDENT script that shares
no code with `conformance/adapter.py` or `conformance/capture/`);
`tool` cases carry a written procedure spec id, and the label follows
from the spec by an explicit rule table. `noul` labels are anchored in
a cited external source (R2-D3). The labeler lives in a separate module
(`conformance/dataset/labeler.py`) importing nothing from the system
under test; this is the "rule-based labeler preferred" clause of the
issue, satisfied by construction.

Disclosure (issue requirement): the case AUTHOR and the rule-table
author are the supervisor's author side (this repo's agent workflow) —
recorded as NOT independent of the supervisor's assumptions; the
derivation itself is mechanical, which is what the rule-based
preference buys.

## R2-D3 — Source policy

Every case carries provenance: `source_url` (or by-construction spec
id), retrieval/authoring date, and for `noul` a verifiable public
source that a second reader can check the YES/NO against. Sources are
fetched and archived (raw text hash recorded in the manifest) so the
label stays checkable if the source moves. Authoring happens in staged
milestones (R2-D10) with the user reviewing content before freeze.

## R2-D4 — Splits and the leakage key

Three splits: `dev` (case authoring iteration), `calibration`
(threshold/τ selection), `test` (held-out; the ONLY split reported for
headline numbers). The leakage key is the **source-cluster id**: cases
sharing a client/document/source variant (same document, same procedure
spec, same cost scenario family) share the cluster id and land in the
SAME split. Assignment is deterministic: cluster id → split via a fixed
published mapping table (committed; not a runtime hash, so the split of
every case is inspectable in the manifest). The test split is never
used for τ selection; the suite asserts calibration∩test = ∅ by
cluster.

## R2-D5 — Sizes and the arithmetic they license

Review arithmetic adopted from the issue: 0 errors in 100 accepted
decisions still bounds risk at ~2.95% (95% one-sided, rule of three
3/n); ~300 clean decisions for a ~1% bound; zero errors is not zero
risk and the report must carry the bound.

Per-type targets (construction permitting; floor, not ceiling):

| Type | dev | calib | test | test-set bound (95% one-sided, 0 errors) |
|---|---|---|---|---|
| noul | 30 | 60 | **300** | ~1.0% |
| act | 20 | 40 | **150** | ~2.0% |
| tool | 20 | 40 | **150** | ~2.0% |

Rationale: noul is the binary type the #49 verdict leans on → largest
test split; act/tool carry the payload-discrimination claims (confidence
semantics differ from binary) at a bound that still separates a useful
gate from noise. The bound each type licenses is recorded PER TYPE in
the manifest and repeated in every report — never pooled across types
(pooled n would overstate each type's precision).

## R2-D6 — Ceiling audit (T1): no saturated cases

Dataset design avoids cases where the model's top probability is
necessarily near 1.0 (they cannot separate thresholds and inflate
apparent gate value). Construction rules: every `act` case has a
near-miss action within a small exact-cost margin; every `tool` case
has a plausible-but-wrong next step in the vocabulary; `noul` includes
ambiguous phrasings and close-call facts with headroom. The ceiling
property stays AUDITABLE, not just asserted: the manifest records, per
type, the top-probability distribution of the gold-label cases from the
first pinned R1 run (fields: count, min/median/max, fraction of cases
with top-prob ≥ 0.95). A dataset whose first-run distribution is
saturated is a dataset defect — the manifest makes that visible before
any headline number is computed.

## R2-D7 — Labeler independence, second labeler, adjudicator

Per the issue's review amendments:

- Family exclusion: no gold label comes from the model under test or a
  close relative (same family as the engine or as any judge in the
  workflow). With TypeSafe Jev as the planned R1 engine, case sources
  and labels are authored/derived without any Jev-family model in the
  loop; the AGY judge (Gemini) is used for DESIGN audit only, never as
  a labeler.
- Second labeler: ≥10% of cases overall AND ≥15 cases PER type,
  labeled by a DIFFERENT procedure (a second rule implementation
  written blind to the first's internals, or the user). Agreement =
  Cohen's kappa + case counts, computed in the suite and REPORTED with
  the dataset.
- Disagreement adjudicator: named in the manifest, NOT the supervisor's
  author — the user (P. Orwat) is named at freeze time; the manifest
  field is populated then and TBD until the freeze commit.
- Authorship record at freeze (Amendment 4): who wrote the cases, the
  rule tables, and the second-labeler procedure, recorded in the
  manifest at the freeze commit.

## R2-D8 — Manifest and freeze procedure

`conformance/dataset/manifest.json` (canonical JSON, committed, never
regenerated in place): per-split sha256 + case counts; per-case
provenance (source, labeler procedure + identity, date); per-type
second-labeler sample size + kappa; adjudicator + authorship record;
per-type top-probability distribution (R2-D6, populated at first pinned
run — field present with `null` values until then); per-type licensed
bound (R2-D5). The freeze commit also records the dataset hash in
`docs/governance/value-experiment-preregistration.md` (the TBD block).
Frozen = committed; a change after freeze is a NEW dataset version, not
an edit.

## R2-D9 — Suite checks (teeth, not prose)

New conformance tests (integrated into `conformance/conformance.py`):

1. Hash integrity: recompute every split sha256 from the committed case
   files against the manifest.
2. Split integrity: no cross-split duplicate by the leakage key
   (source-cluster id); calibration∩test = ∅ by cluster; deterministic
   mapping table matches the manifest assignment.
3. Floors: ≥15 second-labeler cases per type, ≥10% overall; kappa
   present per type.
4. Label-rule teeth: for every `act` case the label equals the
   independent argmin rule recomputed from the case's cost data (the
   labeler module is re-run in the test — a hand-edited label fails);
   near-miss margin present (ceiling-construction rule).
5. Provenance completeness: every case has source/labeler/date; `noul`
   cases have a checkable archived source hash.
6. Semantics guards: no `tool` label derived from invocation success
   fields; `act` cost entries within the per-entry scale.

## R2-D10 — Staged milestones

- **M1 (this issue, unblocked):** directory + manifest schema +
  `labeler.py` (act/tool rules) + suite checks 1–6 running on a
  seeded partial dataset; split tooling.
- **M2:** case authoring to R2-D5 targets (sources fetched + archived;
  user content review before freeze); second-labeler procedure run;
  kappa computed.
- **M3:** freeze commit (manifest finalized, adjudicator named,
  authorship recorded, dataset hash into the preregistration record) →
  unblocks R3 (#45) and the #49 timeline.
M2 case authoring volume is the long pole; M1 lands the machinery so
authoring is checkable from the first case.
