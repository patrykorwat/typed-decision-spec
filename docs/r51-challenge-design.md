# R51-C — blinded N-implementation challenge (design note & pre-registration)

Status: v2 (post-judge; Mistral Vibe verdict FIX-FIRST 2×P1 / 3×P2 / 4×P3 — all applied, see
dispositions on #66; judge round complete per F-R51C-1, no capture code exists yet).
Issue: #66 (`[R51-chal] Blinded N-implementation challenge — full stage (N >= 3 independent contract implementations)`).
Inputs (anchors, none re-derived here): blind specification v1.2
`conformance/eval_r51/pfull/blind_spec.md` (frozen candidate, #65);
public eligibility battery `conformance/eval_r51/pfull/implementation/eligibility_public.json`
(42 cases, battery id `pfull-eligibility-public`) with runner pattern `run_battery.py`;
hidden release `conformance/eval_r51/pfull/implementation/hidden_release.json` (sealed until §6);
R51 corpora `conformance/eval_r51/policy_trap_corpus.json` + `multistep_episodes.json`
pinned by hash in `run_record_r51.json` (#64); frozen #64 report
`docs/reports/r51-verified-control-2026-12-08/` — read-only for this stage.
Nothing has been captured: no generation call, no arm directory, no results. This note is the pre-registration.

## 1. Scope, role, and non-goals

R51-C captures `N >= 3` independent implementations of the #65 blind specification from
DISTINCT model families and measures where the plain-language contract reproduces and where
independent implementations diverge. Products: (a) additional `P-full-Model-<k>` arms for the
R51 robustness record, tier-labeled per AC 1 (N>=3 full challenge / N=2 limited pilot /
N=1 exploratory / N=0 → stage recorded as failed capture, no reproducibility claim);
(b) a per-requirement divergence taxonomy (§7).

The challenge COMPLEMENTS the #64/#65 primary pair and never substitutes for it: the primary-pair
conclusions of the frozen #64 report stand regardless of N (already pre-registered in
`docs/r51-verified-control-design.md` §1).

Non-goals: no changes to the blind spec after the first implementation exists (spec v2 = disclosed
re-run of ALL arms); no changes to frozen `tier1.json`, dataset `a53b0ba9…`, committed
R3–R6/R49/R50 artifacts, the #64 run record/report, or `TypedDecision/`; no TDS kernel, mirror, or
conformance-suite edits beyond the additive teeth/report of §8; no production-benchmark or
developer-population claims.

## 2. Independence: what is and is not claimed

Independence is claimed ONLY at the (a) model-family and (b) prompt-manifest level. The
implementations may share training-data corpora and code-generation priors; results are presented
as reproduction examples by distinct models, NEVER as independent statistical observations of a
developer population, and no variance/significance statistics are computed across arms (the
paired statistics machinery of #64 stays with the primary pair).

Operational rules:

- D-R51C-1. One arm = one (model family, harness, prompt manifest) triple. Families targeted at
  note-freeze time: Gemini, Anthropic Claude, Mistral (§4). Two arms NEVER share a family even if
  delivered by different harnesses.
- D-R51C-2. Arms are captured in ISOLATION: no arm's prompt, response, or failure log is an input
  to another arm's generation. The CONTENT bundle sent to every arm is byte-identical across arms
  and is defined EXACTLY as `spec || battery` concatenated verbatim (same spec + same battery —
  #66 scope item 1); the prompt-bundle hash (§5 item 6) is sha256 of THAT bundle and nothing else.
  Per-arm harness boilerplate is NOT part of the hashed bundle; it is recorded verbatim in the
  manifest next to the hash. (Single definition, used identically in §5, here, and §8.)
- D-R51C-3. The capture operator is the cron agent itself; this is disclosed in every manifest
  (`operator` field) — the arms are agent-mediated generations, not unattended vendor runs.

## 3. Freeze order and amendment classes

F-R51C-1. This note is judge-audited (Mistral Vibe via `vibe-judge`, single-shot, full text on
       stdin) BEFORE any capture code or generation call. Verdict + dispositions recorded on #66.
F-R51C-2. Freeze order, each step hash-recorded in the next: (a) this note committed + judge
       round; (b) challenge runner committed — parameterized battery runner (the #65
       `run_battery.py` hardcodes the `pfull.py` path; the chal variant takes the implementation
       path + battery path as arguments and is otherwise behavior-identical, diff-justified in its
       docstring) + capture-log validator (manifest schema of §5, loud-fail on missing fields);
       (c) per-arm capture + qualification (§6), each arm frozen on pass, in any family order;
       (d) after ALL arms frozen or degradation recorded (§9): hidden battery + Lean-derived
       counterexample corpus runs (§7), unmodified arms, results committed;
       (e) taxonomy table + stage report + conformance tooth (§8) + closure judge audit.
F-R51C-3. Every artifact carries sha256; manifests record harness version + date + all attempts.
F-R51C-4. Amendment classes as in #64 §2: PRE-UNBLINDING (before any hidden-battery number exists)
       allowed with disclosure, EXCEPT that amendments touching the manifest schema (§5), the
       freeze order (F-R51C-2), the qualification bar (§6), or the taxonomy classes (§7) require a
       fresh judge audit before capture proceeds — disclosure alone is insufficient for those
       classes (the pre-unblinding window is exactly where a pre-registration can be quietly
       weakened). POST-UNBLINDING restricted to non-statistical edits; a corrected
       re-run of an arm after hidden results is a DISCLOSED v2 with a new hash and is reported
       next to v1, never in its place (AC 2).
F-R51C-5. Hidden-battery results are committed only after the last qualification freeze; zero
       post-hoc fixes to a qualified implementation, EVER (AC 2: qualified arms are frozen
       artifacts; `FROZEN.md` per arm, #65 pattern).

## 4. Arms and harnesses (capture reality, recorded per arm)

Target families and harnesses, with the sampling-control reality of each harness stated up front:

- `gemini` — Google Gemini. PRIMARY path: direct provider API (`generateContent`) with
  `temperature=0` explicitly set, keyed from the execution host's existing Google AI Studio
  credential — this arm CAN pin sampling (`temperature_controlled=true`, effective params
  recorded). FALLBACK path: `agy` CLI (Antigravity, ATX), which exposes NO sampling controls
  (no temperature/top-p in `--settings`); the fallback arm records
  `temperature_controlled=false` plus harness name+version, and the deviation from issue scope
  item 2 (`temperature = 0`) is amended on #66 EXPLICITLY BEFORE that arm's capture (comment
  linking the amendment, referenced from the manifest) — a disclosed manifest field alone is not
  an accepted deviation path. Single-shot run; prompt via stdin file; raw response archived.
- `claude` — Anthropic Claude (sonnet-class). PRIMARY path: direct provider Messages API with
  `temperature=0` if a keyed path exists on the execution host at capture time (probed BEFORE
  the arm's capture, probe recorded in the manifest). FALLBACK: the `agy` harness under the
  same rules as the gemini fallback above (`temperature_controlled=false` disclosure + #66
  scope amendment before capture). Identical archival pattern either way.
- `mistral` — Mistral Large via the raw Mistral API (`chat.completions`, `temperature=0`
  explicitly set — this arm CAN pin sampling; `temperature_controlled=true`,
  effective params recorded). Wrapper script on the execution host; response JSON archived raw.

D-R51C-4. If a family harness is unavailable at capture time (auth failure, quota, outage), the
       arm is recorded `family_unavailable` with the reason and the stage proceeds with the
       achieved N (§9) — degradation is loud, never silent (AC / issue scope 5).
D-R51C-5. Model identity is pinned as provider + exact model id + version/snapshot string as
       reported by the harness at call time; a floating `latest` alias is recorded AS OBSERVED
       (alias string + call date), since snapshot resolution is not controllable from the harness.

## 5. Per-arm manifest (schema; validator loud-fails on gaps)

Each arm directory `conformance/eval_r51/chal/impl_<family>/` carries `MANIFEST.md` with:

1. family, provider, model id + version/snapshot, call date (UTC);
2. harness name + version, endpoint class, `temperature_controlled` + effective sampling params;
3. `api_version` — the exact API version / endpoint revision reported by the harness or provider
   response envelope at call time (issue scope 2: FULL provenance includes API version);
4. `tools_and_permissions` — tools granted to the generation call and their permission scope
   (issue scope 2 verbatim field; `none` is a valid recorded value, absence is not);
5. system/developer prompt verbatim (harness boilerplate included, marked as such);
6. prompt-bundle hash: sha256 of the content bundle EXACTLY as defined in D-R51C-2
   (`spec || battery`, verbatim; harness boilerplate excluded — recorded separately per item 5);
7. attempts: ordered list — every generation call with raw response file + sha256, whether it
   passed qualification, and the failure note (iteration is allowed ONLY against the PUBLIC
   battery / static checks, bounded: <= 5 attempts per arm, D-R51C-6);
8. final implementation files + sha256 (freeze hash, `FROZEN.md` #65 pattern: freeze timestamp,
   per-file sha256, LOC + dependency footprint, qualification result);
9. qualification evidence: battery 42/42 exit-0 log hash;
10. operator disclosure (D-R51C-3).

The capture-log validator loud-fails on ANY missing field 1–10 (a manifest without
`api_version` or `tools_and_permissions` does not pass — AC 1 "complete manifests").

D-R51C-6. Bounded iteration: a failing attempt may be followed by a revision call whose input is
       the arm's own failing output + the public battery failure log. Cross-arm material is never
       an input (D-R51C-2). Attempt 6+ ⇒ arm frozen on its best failing state and recorded
       `did_not_qualify` (counts toward the divergence record as a capture failure, not silently
       dropped).

## 6. Qualification (identical bar for every arm)

An arm QUALIFIES iff the parameterized battery runner passes 42/42 cases with session exit 0 on
every case — the unmodified public eligibility battery, verbatim from #65. No arm-specific
tolerances, no re-derivation, no extra checks beyond the #65 static hygiene pattern where it is
arm-agnostic (denylist / reference-identifier leakage check REUSED, decision pre-committed HERE:
it references only spec-level `REQ-*` identifiers and the spec denylist, never `pfull.py`
internals — verified against the v1.2 spec text at note-freeze time; any later change to this
decision is a pre-unblinding amendment per F-R51C-4, decided at freeze time, not at run time).
Qualification happens BEFORE any hidden-battery contact; the hidden release file is not read by
any capture-side code (enforced by the runner: capture mode never touches it).

## 7. Evaluation after freeze + divergence taxonomy

After the last qualification freeze (F-R51C-2d) every qualified arm runs UNMODIFIED:

- the hidden battery (`hidden_release.json`), same session protocol as the public runner;
- the Lean-derived counterexample corpus (`policy_trap_corpus.json`; multistep episodes where the
  wire contract applies), pinned hashes from `run_record_r51.json`.

Results are tabulated PER REQUIREMENT: for every `REQ-*` id touched by a differing outcome, the
arm-pair disagreement is recorded. Every observed divergence is classified into exactly one of
the issue's five classes: (1) specification ambiguity; (2) omitted requirement; (3) implementation
bug; (4) semantic misinterpretation; (5) generator-model limitation — with the quoted evidence
line(s) from the arm output and the spec clause. Classification is performed by the capture
agent; every CONTESTED assignment (operator unsure between two classes) carries BOTH candidate
classes recorded next to each other, and the closure judge audit (F-R51C-2e) reviews contested
and uncontested assignments alike — the operator that generated the arms also classifies their
divergences, so the dual record is the mitigation for self-review bias toward classes (3)/(5).
The classification table is committed as a reviewed table; the taxonomy —
not a bare divergence count — is the deliverable (issue scope 4). Qualified arms enter the R51
record as additional arms labeled by family (`P-full-Model-1..<k>`), clearly distinct from the
primary pair and diagnostic arms of #64.

Non-vacuity guards (checked by the stage tooth, §8): at least one capture attempt archived per
TARGETED family even when it fails qualification; the taxonomy table states `full behavioral
agreement on the evaluated batteries` explicitly if zero divergences are observed — the
degenerate-agreement outcome is a result (R51 paired-run precedent), not an empty section; the
achieved-N tier label appears in the report header.

## 8. Artifacts, report, and conformance tooth

New artifacts (all additive; nothing frozen by #64/#65 is edited):

- `conformance/eval_r51/chal/` — runner, validator, per-arm directories, capture logs;
- `docs/reports/r51-challenge-<date>/report.md` — stage report: tier label, per-arm manifests
  summary, hidden + corpus results per arm, divergence taxonomy table, limitations (incl. the
  no-statistical-independence caveat of §2 verbatim AND the explicit statement of the
  <= 5-attempts-per-arm iteration cap of D-R51C-6 — a capped arm is not comparable to an
  uncapped protocol without this disclosure);
- `conformance/conformance.py` — one additive tooth `test_r51_challenge` covering: manifest
  schema completeness (loud-fail on any of the ten §5 fields), freeze-hash stability of every
  qualified arm (re-hash vs `FROZEN.md`), prompt-bundle hash identity across arms (sha256 of
  `spec || battery` per D-R51C-2 — the single definition of §5 item 6 / D-R51C-2 / this tooth),
  hidden-after-freeze ordering proven from the IMMUTABLE git commit DAG (every hidden-result
  commit must be a descendant of all arm freeze commits) plus the hash ledger — file mtimes are
  NOT evidence (mutable, forgeable) and a ledger entry alone is self-attested, so the DAG
  relation is the primary check,
  taxonomy non-vacuity (incl. contested-class dual records present where declared), tier-label
  consistency with achieved N.

The #64 report document is read-only; cross-references point at it, never patch it.

## 9. Degradation ladder (explicit, recorded in report + ledger)

- N >= 3 qualified: full challenge (AC 1 tier 1).
- N = 2: limited pilot — reported as a pilot, no full-challenge claim (AC 1 tier 2).
- N = 1: exploratory result, insufficient for any reproducibility conclusion (AC 1 tier 3).
- N = 0: stage recorded as failed capture with per-family `family_unavailable`/`did_not_qualify`
  reasons; no reproducibility claim; #64/#65 conclusions unaffected.

## 10. Acceptance criteria traceability (issue #66)

| AC | Where |
| --- | --- |
| 1 tiered N reading | §1, §9; tier label in report header + tooth |
| 2 hidden after freeze; zero post-hoc fixes; v2 disclosed | F-R51C-5, §6, §7, F-R51C-4 |
| 3 taxonomy in report; no post-qualification edits | §7, §8, F-R51C-5 |
| 4 zero changes to frozen artifacts; CI green | §1 non-goals, §8 additive-only; suite + CI per slice |
