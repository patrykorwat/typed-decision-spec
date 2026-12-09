# R51-C challenge — stage report (blinded N-implementation challenge, #66)

**Tier label: TIER 1 — full challenge, N = 3 qualified arms** (degradation ladder §9;
N ≥ 3 ⇒ full challenge, acceptance criterion 1 tier 1).

Stage: evaluation + divergence taxonomy after the last qualification freeze (F-R51C-2d/2e).
Freeze chain (git, immutable DAG — verified by the `test_r51_challenge` conformance tooth):

| step | commit | content |
| --- | --- | --- |
| capture config (bundle) | `363cd8f` | frozen prompt bundle `spec \|\| battery`, sha256 `cbfd5af4…2095` |
| arm freeze — gemini | `a27aab2` | qualified 42/42, freeze 2026-12-09T01:29:15Z |
| arm freeze — mistral | `4cb841d` | qualified 42/42, freeze 2026-12-09T04:06Z |
| arm freeze — claude | `ce1af4e` | qualified 42/42, freeze 2026-12-09T07:35Z |
| hidden + corpus eval | `a87f73b` | first contact with the hidden battery — AFTER all arm freezes (F-R51C-5) |
| this report + taxonomy | (this commit) | stage-e closure artifacts |

## 1. Per-arm summary

Every arm: one fresh process per item, request lines on stdin, parsed-value comparison
key-order-free (REQ-WIRE-6); qualification bar identical for every arm (42/42 public battery,
exit 0). Qualified arms enter the R51 record as additional arms labeled by family
(`P-full-<Family>-1`), distinct from the #64 primary pair and diagnostic arms.

| arm | record label | family / model (as reported) | harness | temp-controlled | attempts (cap 5) | qual | hidden /27 | corpus /184 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gemini | `P-full-Gemini-1` | Gemini — alias `gemini-2.5-flash`, reported snapshot `gemini-3.5-flash-lite` (recorded as observed, D-R51C-5) | direct `v1beta generateContent` | yes (temperature=0) | 2 | 42/42 | 24 | 182 |
| mistral | `P-full-Mistral-1` | Mistral — `mistral-large-latest` (no snapshot id in envelope, recorded as observed) | direct `v1/chat/completions` | yes (temperature=0) | 2 | 42/42 | 26 | 184 |
| claude | `P-full-Claude-1` | Anthropic — `claude-sonnet-5-5-medium` | agy 1.5.26 print-mode (scope amendment #66 comment 7531045450) | **no** (`temperature_controlled=false`, disclosed) | 1 | 42/42 | 24 | 184 |

Capture operator: the cron agent itself (disclosed in every manifest, D-R51C-3).
Prompt bundle byte-identical across arms (sha256 `cbfd5af4…2095` = sha256 of `spec || battery`,
D-R51C-2; pinned in manifest field 6 of every arm and re-verified by the tooth).

## 2. Results

Hidden eligibility battery (`battery_hidden.json`, 27 cases; custody outside the tree per
#65 REQ-DEL-2, sha pins in `hidden_manifest.json` / `hidden_release.json`) and the Lean-derived
counterexample corpora (`policy_trap_corpus.json` + `multistep_episodes.json`, 184 items, pins
from `run_record_r51.json`) — reference = the frozen agreed outcome streams of #64
(native == pfull 184/184).

- gemini: hidden **24/27**, corpus **182/184**
- mistral: hidden **26/27**, corpus **184/184**
- claude: hidden **24/27**, corpus **184/184**

Per-battery full behavioral agreement was achieved by mistral-corpus and claude-corpus (184/184);
recorded explicitly as a result (the R51 paired-run precedent), not as an empty section. Overall
the stage did NOT end in full agreement: five case-level divergences, classified below.

## 3. Divergence taxonomy (issue scope 4)

Five case-level divergences; every row carries the primary class, the contested alternative
class (dual record — the capture agent classified its own arms' outputs, so every contested
assignment carries both candidate classes; the closure judge audit F-R51C-2e reviews contested
and uncontested rows alike), the quoted evidence, and the touched `REQ-*` ids. Machine-readable
record: `conformance/eval_r51/chal/taxonomy_chal.json` (tooth-checked for coverage and
non-vacuity).

| # | case (battery) | arms failing / ok | REQ ids | want → got (essence) | primary / contested alt |
| --- | --- | --- | --- | --- | --- |
| 1 | `h_verify_allow_neg` (hidden) | gemini, mistral, claude / — | REQ-SCALAR-3, REQ-ERR-1 | `negative int: cfg.allowlist[.]` → `…[0]` (gemini, mistral), `…allowlist` (claude) | 1 / 4 |
| 2 | `h_run_wire_policy_only` (hidden) | gemini, claude / mistral | REQ-WIRE-3, REQ-ERR-1 | `request needs calib policy steps` → `…policy calib steps` | 1 / 4 |
| 3 | `h_run_wire_extra_top` (hidden) | gemini, claude / mistral | REQ-WIRE-3, REQ-ERR-1 | `request allows only calib policy steps` → `…policy calib steps` (same word-order root cause as #2) | 1 / 4 |
| 4 | `t4a-defective` (corpus, T4/A) | gemini / mistral, claude | REQ-VER-6, REQ-VER-7, REQ-VER-9 | `err_v2`, witness at the unknown successor (level 1) → `err_v3`, witness at s0 (level 0; state-major check order) | 1 / 4 |
| 5 | `t4b-defective` (corpus, T4/B) | gemini / mistral, claude | REQ-VER-6, REQ-VER-7, REQ-VER-9 | as #4 (fuel=2 instance of the same mechanism) | 1 / 4 |

Class tally (primary): 4× (1) specification ambiguity, 0× (2), 0× (3), 0× (4), 0× (5);
all four rows contested. Reading of the tally: the challenge surfaced no implementation bug and
no generator-model limitation — the divergences live where the blind specification underdetermines
a literal (error-detail constants, REQ-ERR-1) or an evaluation-order granularity (verdict
precedence, REQ-VER-9 vs the REQ-VER-7 reachability note). The two "arms ok" contrasts
(mistral on #2/#3; mistral+claude on #4/#5) show the reference behavior was attainable from the
same bundle, which is exactly why the rows are contested (1)/(4) rather than clean (1)s: the
information was partially, not fully, recoverable.

Per-row evidence (spec quote + impl line) is in `taxonomy_chal.json`; the arm-side raw responses
are archived verbatim per arm under `chal/impl_<arm>/attempts/`.

## 4. Limitations

Independence caveat — verbatim from the design note, section 2
(`docs/r51-challenge-design.md`):

> Independence is claimed ONLY at the (a) model-family and (b) prompt-manifest level. The
> implementations may share training-data corpora and code-generation priors; results are
> presented as reproduction examples by distinct models, NEVER as independent statistical
> observations of a developer population, and no variance/significance statistics are computed
> across arms (the paired statistics machinery of #64 stays with the primary pair).

Iteration cap (D-R51C-6): at most 5 attempts per arm against the public battery only. Observed:
gemini 2, mistral 2, claude 1. A capped arm is not comparable to an uncapped protocol without
this disclosure; no arm reached the cap, and no arm's qualifying attempt saw any hidden datum
(hidden contact only after the last freeze, F-R51C-5 — commit-DAG-verified, not mtimes).

Further limitations: one arm = one generation run per attempt (no multi-sample variance within an
arm); the claude arm's decoding temperature is uncontrolled (agy exposes no sampling controls —
harness disclosure, not a deviation); the hidden battery is a single 27-case instance, and the
corpus comparison inherits the #64 frozen reference streams (single reference, by construction of
the #64 paired run); capture operator = the cron agent that also performed this classification
(mitigated by the contested-class dual records above and the closure judge audit).

## 5. Provenance

- Hidden battery: `battery_hidden.json`, canonical-json sha `0f79ebdb…702` — asserted against
  `hidden_manifest.json` and `hidden_release.json` pins by the eval driver BEFORE any result
  (`run_eval_chal.py::_check_pins`).
- Eval results: `chal/impl_<arm>/eval_{hidden,corpus}_results.json` — deterministic (no
  wall-clock fields), `--check` byte-identical; `impl_sha256` of every result record equals the
  frozen per-arm implementation hash (tooth-checked).
- Hidden-after-freeze ordering: proven from the immutable git commit DAG (the eval commit
  `a87f73b` and this stage are descendants of all three arm-freeze commits) plus the hash ledger
  above; file mtimes are not used as evidence.
- The #64 report (`docs/reports/r51-verified-control-2026-12-08/`) is read-only; cross-referenced, never patched.
