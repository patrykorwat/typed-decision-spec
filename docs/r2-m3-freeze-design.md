# R2 M3 — dataset freeze: design note (v2, 2026-11-30)

Issue: #44 [R2] (milestone: Real-model evaluation). Timebox: **2026-12-06**
(preregistration `docs/governance/value-experiment-preregistration.md` § Timebox).
Predecessors: M0 (Amendment 5, commit 1ab4138), M1 (dataset machinery, b6e8181),
M2 (volume + re-cut, 45e6cb5 / 887ed09). Design pattern follows the repo
convention: design note → independent judge audit → implementation issue(s).

**v2 (post-judge, 2026-11-30):** independent judge audit (Mistral Vibe,
mistral-large-latest, 2026-11-30) returned **FIX-FIRST** with 4×P1 / 5×P2 /
3×P3. All four P1s and all P2/P3s are applied in this revision: stop-rule
numbers made internally consistent (P1-1), noul review unit narrowed to
content, gold defensibility routed to adjudication (P1-2), noul second-labeler
sample sized to ≥ 30 so both readings of the 10% floor pass (P1-3), drop-path
contingency made an explicit M3 sub-step instead of a scope contradiction
(P1-4), kappa re-run path + final-run gate + deadline fallback (P2-5),
pre-registered deterministic model-selection rule + replayability artifacts
(P2-6, P3-12), hash-input enumeration promoted to a pre-freeze suite
assertion (P2-7), disagreement counts published next to kappa (P2-8),
worst-case review budget (P3-9), act cluster-granularity assumption stated
(P3-10), noul gold pinned via case-file hashes (P3-11).

## 1. Starting state (verified 2026-11-30)

- Corpus **650 cases**, exactly the R2-D5 targets: act 175 (dev 15 / calib 60 /
  test 100), tool 175 (15 / 60 / 100), noul 300 (20 / 80 / 200).
- Clusters: act 79, tool 59 (one per procedure spec), noul 108 (one per
  archived source). Cluster floors (R2-D4, frozen-only): noul test ≥ 50, act/tool
  test ≥ 30, ≤ 5 cases/cluster — all currently satisfiable.
- Mapping table **PINNED** (`policy: "pinned"`, `pin_revision: 1`, seed
  `r2-m1-seed-4`, `algorithm_version: r2-d5-exact-v1`); per-batch re-cut retired.
- `dataset_sha256 = 55aaa6d8…`, checks 1–8 PASS in `freeze_state: draft`,
  suite 79/79 with Lean export, CI green.
- Manifest fields awaiting freeze values: `freeze_state: "draft"`,
  `authorship.labeler_2 = null`, `per_type.<t>.second_labeler = null/null/null`,
  `adjudication.adjudication_log = null`.
- Adjudicator already recorded: `porwat` (`disclosed_conflicted: true`,
  `barred_from_labeling: true`, separation rule `second_labeler != adjudicator`).
- Exclusion denylist (check 8): `jev, typesafe, gemini, antigravity, mistral`.

## 2. What M3 must produce (definition of done)

One freeze commit chain that:

1. Completes the **human content review** (SLA below) with a committed,
   machine-checkable review record.
2. Runs the **second labeler** on a stratified sample meeting the Amendment 4
   floors under BOTH readings (≥ 15 per type, ≥ 10% overall corpus-wide AND
   per type), computes **Cohen's kappa ≥ 0.80 per type** (`kappa_per_mille ≥
   800`), and records identity + numbers in the manifest.
3. Resolves every labeler disagreement through the **Amendment 5 adjudication
   procedure** (fix spec/data or drop the case — never hand-edit a label) with
   a committed adjudication log referenced from the manifest.
4. Flips `freeze_state: "frozen"` and rebuilds `dataset_sha256` through the
   canonical builder — activating **check 3** (floors) and the frozen-only
   cluster floors in CI.
5. Fills the **dataset-hash TBD entries** in the preregistration file and
   commits it (Ordering step 1 → 2).

Explicitly OUT of scope for M3: new cases, Lean contract or frozen-vector
changes, R3 runner work (#45), value-experiment arms (#49). Mapping re-cuts
are out of scope EXCEPT through the drop contingency (D-M3-5b), which is an
in-scope, fully logged path.

## 3. Decisions to audit (D-M3-1 … D-M3-7)

### D-M3-1 — Human content review SLA (user-directed)

Review is of CONTENT (does the excerpt/spec/table support an unambiguous
question), NOT of gold labels: act/tool golds are re-derived mechanically
(check 4); noul gold defensibility is tested exclusively through the Labeler-2
disagreement → Amendment 5 adjudication path (D-M3-5). Governance ruling
recorded here: **content review is not second-labeling** — the reviewer never
sees or rates the stored gold, so the adjudicator's bar on labeling
(Amendment 5) is not engaged by the review role.

| Track | Unit of review | Coverage |
|---|---|---|
| tool | procedure spec + derived next-step table (59 units) | **100%** |
| act | family cluster: scenario design, cost-table shape, tie/near-miss design (79 units) | **100%** |
| noul | per case: verbatim excerpt fidelity (matches archived source) + question unambiguity/answerability from the excerpt (300 cases) | **≥ 25% (≥ 75 cases), stratified** |

Noul stratification: proportional across splits with a test-leaning floor —
sample ≥ 25% of EACH split's noul cases (dev ≥ 5, calib ≥ 20, test ≥ 50 of
20/80/200), so the audit exercises the split that is immutable after freeze.
Total ≈ 75+ cases.

Act cluster granularity assumption (stated): within an act cluster the FAMILY
design (scenario coherence, table scale sanity, tie-break structure) is shared
across its ≤ 5 cases; what varies per case (exact cost tables, near-miss
margins) is covered mechanically by check 4 (label-rule teeth re-derivation,
non-saturation asserts) and by the Labeler-2 sample (D-M3-4) — hence
cluster-level review is sufficient and per-case human review is not duplicated.

**Stop-rule (hard):** any material defect (excerpt mismatch, ambiguity,
inconsistent rule/cost table) halts the freeze sequence for the affected track
until the Amendment 5 fix-or-drop procedure completes and the affected checks
re-run green. For the noul audit, the defect-rate trigger is pre-set in
INTEGER counts (exact 5% is unreachable at sample sizes 5/20/50, so no
percentage is quoted): **≥ 1 defect in the dev sample, ≥ 2 in the calib
sample, ≥ 3 in the test sample expands that split's audit to 100%** before
freeze may proceed. The stop-rule never resolves by lowering the SLA.

Reviewer identity: **P. Orwat (single-human capacity, disclosed in the review
record; the review role is content-only, distinct from the adjudicator role
and from Labeler 2 — see the governance ruling above).

**D-M3-1 v3 delta (user capacity ruling, 2026-12-02):** the human reviewer
capacity is not required to complete the project — per the user directive
("use agy for this; the ban is lifted; the TDS agents do not need me to
finish"), the content-only review MAY be executed by a user-delegated model
agent through the Antigravity CLI harness. The review record MUST disclose
the actual reviewer identity (model@harness) and the delegation; the
disclosed reviewer constant lives in `checks.py`
(`DISCLOSED_REVIEWER`). Two disclosures travel with the verdicts:
(a) the delegated reviewer is NOT a human and NOT independent of the
pipeline, (b) it shares the Labeler-2 model family (gemini via agy) — the
review is therefore a disclosed, non-independent content pass, and the
adjudicator (porwat, human, D-M3-5) stays the backstop for any verdict
escalated to `fixed`/`dropped` (per-unit adjudication linkage, check 9).

### D-M3-2 — Review record format

`conformance/dataset/review_log_m3.json` — an array of per-unit records:
`{unit_id (spec_id | cluster_id | case_id), track, verdict
("pass" | "fixed" | "dropped"), reviewed_by, date, notes}`. Suite check
(extension of check 5 area): the review record must exist, cover the D-M3-1
units, and every "fixed"/"dropped" verdict must point at an adjudication-log
entry (D-M3-5). Kept as data + a mechanical check, not prose.

### D-M3-3 — Labeler 2 identity (pre-registered selection rule)

**v3 delta (2026-12-01, user ruling):** the exclusion denylist is amended —
tokens `gemini` and `antigravity` are REMOVED (the Gemini API is callable
from external harnesses again, so the family no longer implies an
authoring-workflow conflict); `mistral` stays (independent judge of this
design). The selection rule is superseded accordingly:

* **harness-primary:** `gemini-4-hydrogen` served via the Google
  Antigravity CLI (`agy`, verified 1.5.21 on the ATX host) in print mode —
  single-shot, effort `high`, no tools.  The harness does not expose
  sampling temperature; the checkpoint records `temperature_controlled =
  false` with the harness version pinned instead of a greedy claim.
* **primary (local-vLLM path, unchanged):** `openai/gpt-oss-20b` — the
  snapshot for revision `6cee5e81…` is already downloaded and
  integrity-verified on spark-27b7 (byte-sum gate PASS).
* **fallback:** `Qwen/Qwen3-32B-AWQ` (unchanged).

The checkpoint validator and the gold-blind runner accept all three
branches; a record's model/harness-revision identity is checked against
the checkpoint by the kappa report exactly as before.  Everything else in
this section (sample, independence-by-artifacts, kappa gate on the final
run, stop-rule) is unchanged.

An **open-weight instruct model served locally on DGX Spark** (vLLM), so no
API/key dependency lands in the freeze path. Constraints: must NOT be in the
exclusion denylist nor share the Labeler-1 family (`glm`). **Deterministic
selection rule, fixed before the run (researcher degree of freedom closed):**
`openai/gpt-oss-20b` IF downloadable and licence-verified at the M3-c start
checkpoint; OTHERWISE `Qwen/Qwen3-32B-AWQ`. No other candidate; the runner
records which branch fired and why. Before the run, the implementation commits:
exact checkpoint hash (HF revision / sha256), licence identifier, vLLM
version, decoding config (**temperature 0 / greedy**), and the prompt
templates (D-M3-4). Identity recorded as
`authorship.labeler_2.identity.model_id` with the run date. The denylist
itself is NOT changed by M3.

### D-M3-4 — Second-labeler procedure (per type)

Labeler 2 labels independently of `labeler.py` and of the stored gold:

- **act** — receives the scenario, the k actions, and the per-action cost
  distributions; selects the minimum-expected-cost action under the published
  first-declared tie-break rule. Exact integer arithmetic permitted via a
  calculator, with calculator use recorded in the run log; access to
  `labeler.py`/gold excluded.
- **tool** — receives the procedure spec excerpt + current state; selects the
  next step from the case vocabulary. Same access rules.
- **noul** — receives the verbatim excerpt + question; binary
  supports/does-not-support judgment.

Enforcement of "independent" is by ARTIFACTS, not procedure prose: the served
case subset, prompt templates, decoding config, raw outputs, and calculator
log are committed under `conformance/dataset/labeler2/` — the run is fully
replayable and auditable.

Sample: **≥ 15 per type AND ≥ 10% of the corpus under BOTH readings —
corpus-wide (≥ 65 of 650) AND per type (≥ 10% of the type's total: act ≥ 18,
tool ≥ 18, noul ≥ 30)** — stratified so the TEST split alone provides ≥ 15 per
type (`test_split_sample ≥ 15`, matching the `SecondLabeler` schema
semantics); remaining sample drawn from calib then dev. Concrete planned sizes:
act 15/5/3, tool 15/5/3, noul 15/10/5 per (test/calib/dev) — totals act 23,
tool 23, noul 30 = 76 ≥ 65; every type ≥ 15 in test alone; noul meets its
per-type 10% floor exactly (30 of 300) — after any drop, the re-draw rule
(D-M3-5b) restores the floors before the gate is evaluated. Sample selection:
deterministic, seeded (`r2-m3-l2-sample-1`), stratified by (type, split) over
the pinned mapping, script committed and its output committed as data.

Kappa: computed **per type** with the integer-arithmetic Cohen's kappa already
in `labeler.py` (`kappa_per_mille`), stored in `per_type.<t>.second_labeler`.
Gate: ≥ 800 each, evaluated on the **final** run (after any re-draw), never on
an intermediate one. Small-sample prevalence sensitivity is acknowledged: with
n = 23–30 the gate can fail on a handful of disagreements for reasons
unrelated to label quality; therefore the committed run report publishes, next
to each `kappa_per_mille`, the per-type n, raw agreement/disagreement counts,
and the observed marginals (the manifest `SecondLabeler` schema is frozen at
`additionalProperties: false`, so these live in the run report file, not the
manifest). Below the gate on any type → stop-rule: adjudicate every
disagreement on that type; if the labeler-2 procedure (not the data) is the
cause, document the defect, fix the procedure, and re-run the FULL sample —
the corrected run's kappa is the recorded one. After ANY fix/drop touching
sampled cases, Labeler 2 re-runs on the affected cases (or the sample
re-draws to restore ≥ 15/type, ≥ 65 overall, per-type ≥ 10%, test ≥ 15) and
kappa is recomputed on the final run. **Deadline fallback:** if the kappa gate
is unmet at 2026-12-06, the freeze slips or scope is reassessed per the
preregistration timebox — the floor is never waived.

### D-M3-5 — Adjudication (Amendment 5 mechanics) and the drop contingency

Every Labeler-1/Labeler-2 disagreement gets an entry in
`conformance/dataset/adjudication_log.md`: case id, both labels, resolution
(**fix spec/data | drop case**; labels are never hand-edited — for act/tool
check 4 re-derivation would fail a hand-edited label; for noul the gold is
pinned by the case file's sha256, which is a dataset input, so a label change
necessarily changes the file hash and is visible), rationale, adjudicator =
`porwat` (disclosed CONFLICTED sole-human), and a per-entry assertion
`second_labeler != adjudicator` (holds by construction: Labeler 2 is a model,
the adjudicator is human). Manifest pointer `adjudication.adjudication_log`
set to the file path.

**Drop contingency (D-M3-5b, in scope by decision):** if a drop breaks a
per-type R2-D5 total (the exact-count invariant of check 2), the sequence is:
(1) `--new-pin --design-ref` mapping re-pin with a committed cut-log entry
(`pin_revision` bumps); (2) re-draw the seeded Labeler-2 sample on the new pin
(new seed derivative, recorded); (3) re-verify review coverage on the new pin;
(4) re-run Labeler 2 / kappa on the final sample (D-M3-4); (5) record the
bumped `pin_revision` in the preregistration fill. A drop is expected to be a
rare, fully logged path; if it cascades beyond a re-pin, the fallback is the
preregistration scope-reassessment, not an SLA reduction.

### D-M3-6 — Freeze mechanics and ordering

Sequence inside the freeze tick(s):

1. Review record complete (D-M3-1/2) — no open "fixed" without log entry.
2. Labeler-2 run + kappa recorded (D-M3-3/4).
3. Adjudication closed (D-M3-5) — `build_manifest.py` re-run if any case
   changed/dropped (incl. D-M3-5b if triggered).
4. **Hash-input enumeration (pre-freeze suite assertion, not deferred):**
   verified against `build_manifest.py` — `dataset_sha256` is the canonical
   hash over EXACTLY the four R2-D8 dataset inputs (`mapping_table_hash`,
   `procedure_spec_hashes`, `source_archive_hashes`, `split_hashes`); review /
   labeler-2 / adjudication artifacts and the new `authorship` /
   `adjudication` manifest fields are NOT hash inputs, so they do not perturb
   the hash. Consequence, decided deliberately: freezing binds WHO labeled
   and adjudicated through the committed manifest file at the freeze commit
   and through the preregistration's recorded dataset hash + freeze-commit
   pointer, not through `dataset_sha256` itself (which stays a pure
   data-content hash); the suite assertion pins both properties (exactly-4
   inputs; artifact addition is hash-neutral) before the flip.
5. Manifest edit: `freeze_state: "frozen"`, `labeler_2`,
   `per_type.*.second_labeler`, `adjudication_log` — then recompute
   `dataset_sha256` through the canonical builder.
6. Full suite (frozen-only check 3 + cluster floors now active), CI green.
7. Preregistration fill: dataset hash(es) into the TBD block, dated append
   note in the amendment history, commit (Ordering step 2). Experiment-design
   TBDs (arm-B/fuzz author, MDD numbers) stay open — they belong to #49 and
   must be filled before the first arm run, not by M3.

### D-M3-7 — What "frozen" means afterwards

Post-freeze change policy already pinned at M2: test split immutable; growth =
new pin revision with cut log + design-note reference; any post-freeze label
change goes through a dated preregistration append, never an in-place rewrite.

## 4. Acceptance criteria (for the implementation issue(s))

- [ ] `review_log_m3.json` committed; covers 59 tool specs, 79 act clusters,
      ≥ 75 stratified noul cases per D-M3-1; mechanical check passes in CI.
- [ ] Labeler-2 sample files + selection script committed; sample sizes meet
      D-M3-4 floors under BOTH readings (≥ 15/type, ≥ 65 overall corpus-wide,
      per-type ≥ 10%: act ≥ 18, tool ≥ 18, noul ≥ 30; `test_split_sample ≥ 15`).
- [ ] Model-selection record committed (branch fired, checkpoint hash,
      licence, vLLM version, decoding config, prompt templates).
- [ ] `authorship.labeler_2` + `per_type.*.second_labeler` filled;
      `kappa_per_mille ≥ 800` for act, tool, noul on the final run; run report
      publishes per-type n, raw agreement counts, marginals.
- [ ] `adjudication_log.md` committed (may state "no disagreements" only if
      kappa gates passed and zero disagreements were produced — an empty log
      with recorded numbers is valid); manifest pointer set.
- [ ] Hash-input enumeration assertion green (P2-7); `freeze_state: "frozen"`;
      `dataset_sha256` recomputed by the canonical builder; full suite green
      including frozen-only checks; CI green on the freeze SHA.
- [ ] Preregistration dataset-hash entries filled and committed; README
      version history + Files updated; #44 closed with the checklist.

## 5. Sub-step split (ledger ticks)

M3-a this note + judge audit + implementation issue → M3-b review tooling +
human review (several ticks) → M3-c Labeler-2 environment + run + kappa →
M3-d adjudication (if any) → M3-e freeze commit + preregistration fill +
close #44.

## 6. Open risks

- **Kappa failure on act near-miss cases**: a ~20B model doing exact integer
  arithmetic on near-miss margins may under-agree for reasons unrelated to
  label quality. Mitigation: calculator permitted and logged (D-M3-4), the
  drawn sample is uniform over cases (not difficulty-weighted), and the
  D-M3-4 stop-rule covers a genuinely broken procedure.
- **Single-human review capacity vs the 2026-12-06 timebox**: base budget
  59 + 79 + ~75 ≈ **213 review units**; worst case with the noul stop-rule
  expansion (a full split audit to 100%: dev 20 / calib 80 / test 200) adds
  up to ~150 units → **≤ ~363 units**. If an expansion fires or the timebox
  slips, the preregistration fallback is scope REASSESSMENT (fewer
  contracts/cases), not SLA reduction — the expansion trigger itself is the
  early-warning signal to reassess, not a silent overrun.
- **gpt-oss-20b availability/licence**: resolved by the deterministic
  selection rule with a named fallback (D-M3-3), so the identity decision
  cannot block the freeze path.
