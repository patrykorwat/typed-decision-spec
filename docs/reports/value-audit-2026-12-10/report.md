# VALUE-AUDIT — final report (#68, phase 1 of the #67 direction review)

**Question audited.** Does there exist a real decision flow in which a
machine-checked TDS guarantee prevents an error, or enables an audit, that the
conventional equivalent does not provide? An honest «no case» outcome was
pre-registered as a first-class result (#68 body; #67 decision record).

**Audited artifact pin:** TDS commit `59b7d04` (HEAD == origin/main at analysis
time), conformance suite 315 PASS at that commit.

## Method (pre-registered, judge-approved before execution)

- Methodology v2 (`tds-cron` working record; sha256 `40052b11…1fbbb`), audited
  by the independent judge BEFORE any evidence was collected: verdict
  **APPROVE-WITH-FIXES — 3×P1 / 5×P2 / 6×P3**, all P1/P2 fixes applied (v2 =
  execution-ready). Key rules: exhibited-failure standard for error-prevention
  claims (a trace/log/replay, not an argument); unverified claims never
  load-bearing; full frozen population, no padding; comparator named per
  candidate; enumeration frozen BEFORE classification; judge pass on the verdict
  table before it is decision-grade.
- Population frozen before any verdict was written (enumeration-before-
  classification, W2): `enumeration.frozen.json`, sha256
  `785458909fbd1c53126b4600eba9ca5893e419c0c2ee96cd20733e03ed765524`.
  **S1 = 9 decision points** in the live operator flows (cron tds-impl A1–A7,
  cron tds-custodian A8, joint A9) + **S2 = 2 flows designed, 0 running**
  (B1 Basal adapter build/decide, B2 single-shot gating). 11 entries, analyzed
  in full — none added or dropped after the freeze.

## Verdict table (final, post judge pass)

Verdict labels are the pre-registered enum: case / no-case /
case-but-covered-elsewhere. Per-source candidate yield: **S1 → 0 candidates;
S2 → 0 candidates.**

| id | flow | verdict | one-line reason |
|----|------|---------|-----------------|
| S1-A1 | tick admission (lock check) | no-case | deterministic local check, no TDS artifact consumed |
| S1-A2 | landing gate (suite rc 0) | no-case | gate consumes rc; the suite IS the conventional comparator |
| S1-A3 | CI-green declaration | no-case | external status aggregation |
| S1-A4 | push verification | no-case | `git rev-parse` compare |
| S1-A5 | frozen-vector mutation | no-case | drift guard conventional; no exhibited incident; delta audit-level, consumed elsewhere |
| S1-A6 | issue closure | no-case | policy over prose inputs |
| S1-A7 | judge-verdict admission | no-case | one-line validator closes it; WEAK class; no exhibited failure |
| S1-A8 | trend / STOP evaluation | no-case | judgment over judgment-produced facts |
| S1-A9 | kernel-behavior acceptance in evals | no-case | sole live consumption, but neither leg meets the exhibited-evidence standard on the current version: no failure that the proofs (as opposed to the tests) caught; no exhibited audit question unreachable for review+suite — W1 self-reference stated, W3 rc-shaped admission collapse stated |
| S2-B1 | Basal adapter build/decide (designed) | no-case | coverage VERIFIED at Basal v3.0.3; no live instance ⇒ no exhibited failure possible; provenance residual has no counterparty in the single-shot API |
| S2-B2 | single-shot gating (designed) | no-case | WEAK; the shipped `max_error`→`deferred` mechanism IS the check; no delta named |

## Per-candidate record (condensed; full fields in the working record)

For every entry the rubric fields were: guarantee consumed / failure without it /
conventional coverage (named comparator) / machine-check delta / verdict + flip
condition. Condensed deltas; the flip line states what would have changed the verdict.

- **S1-A1..A4 (cron plumbing: lock, suite gate, CI poll, push verify).** No TDS
  artifact in the decision; the comparator is the operator's existing cron code
  itself. Flip: an exhibited concurrent-tick trace / parametric admission gate /
  typed-status content — none exists; A3/A4 have no typed-decision content at all.
- **S1-A5 (frozen vectors).** Closest slot: provenance binding (artifact ↔
  generating procedure). No drift incident in the ledger at `59b7d04`; the
  admitting drift test (`test_lean_export_matches_frozen`) is conventional in
  both worlds; what Lean adds (kernel-checked computation of exported values) is
  consumed at suite time, not at this decision. Flip: an exhibited hand-edit
  drift the hash pin missed.
- **S1-A6 (issue closure).** Eligibility inputs (review acceptance) are prose; a
  formal predicate would rest on unformalized facts. Flip: a fully computable
  closure eligibility gotten wrong in a trace.
- **S1-A7 (verdict admission).** Conforming-shaped admission, currently
  unenforced; no malformed-verdict incident in the ledger (the empty
  `verdict_err.txt` recorded honestly as weak absence-of-incident evidence); a
  one-line enum check in the wrapper closes the gap; the interesting question
  (is the verdict CONTENT right) is empirical, not type-level.
- **S1-A8 (custodian STOP).** Trend rule inputs are produced by the same
  judgment the contract would gate; formalizing adds a layer, not a guarantee.
- **S1-A9 (kernel-behavior acceptance in evals) — the strongest candidate, still
  no-case.** The ONLY enumerated point where a TDS guarantee is load-bearing in
  a live decision. Error-prevention leg: the R51 stage-e teeth have a
  demonstrated catch record (divergence taxonomy + `test_r51_challenge`,
  comparator context for what the test layer catches) — but no failure that the
  proofs *as opposed to the tests* caught was ever exhibited; per the
  exhibited-failure standard this leg does not certify. Audit-enablement leg:
  the ∀-certificate + axiom footprint is a real assurance-format delta, but the
  claim «unreachable by conventional audit» was argued, never exhibited as a
  concrete audit question on `59b7d04` that review + suite re-run demonstrably
  cannot answer; the honest collapse (W3) is that the admission act itself stays
  rc-shaped — the proofs raise the meaning of PASS, not the admission. W1: TDS
  judging TDS; generalization beyond this repo not evidenced. Flip: an exhibited
  proof-caught failure, or a demonstrated concrete unreachable audit question.
- **S2-B1/B2 (Basal integration, designed only).** Coverage VERIFIED on the live
  v3.0.3 tag (E1/E2 below): per-option probabilities + runner-up margin,
  `confidence`, `max_error` → `"deferred": true` abstention, multi-pairing
  native in the payload — the gating/abstention deltas collapse against the
  shipped mechanism; the loop-provenance pair has NO counterparty in Basal's
  single-shot response schema (the concept would be adapter-internal
  bookkeeping, not a consumed guarantee). No live instance ⇒ no exhibited
  failure possible; hypothetical error-prevention claims are excluded by the
  methodology.

## Supplement S4 — sejmbench gates (post-closure disclosure amendment)

Added 2026-12-11 after the closure commit `d2fc0ca`, per the user directive of
2026-12-10 (~14:55 UTC): the real, live `radoskoppl/sejmbench` gates were
enumerated as an additional source **S4** and run through the SAME per-candidate
template (§3) and verdict rules (§4). This is an amendment of SOURCES ONLY —
no re-run of the S1/S2 classification, no change to any per-candidate verdict
above. The zero-case branch (pre-registered in #67) is untouched.

Pins: sejmbench audited at `bf3a5c5c3d9e0f412662cf2a6836103d8009c9c3`
(origin/main, 2026-12-10T13:26:27Z); candidates are issues #1, #3, #6, #13, #15
(states read from the live API 2026-12-10 ~21:40Z). Honesty note on «running»:
#1 is closed/landed, #15 partially executed (preview artifact
`results/counterfactual-m3-preview.{md,jsonl}`), #3/#6/#13 designed-not-started —
recorded per candidate, not inherited from any general claim.

| id | sejmbench issue | state @`bf3a5c5` | verdict | one-line reason |
|----|-----------------|------------------|---------|-----------------|
| S4-1 | #1 fixture provenance | closed/landed | no-case | data-provenance gate, no model response and no TDS-guarantee consumption point; already machine-checked (sha256 re-fetch + CI) |
| S4-2 | #3 registry claims | designed, 0 runs | no-case | pre-instantiation: no exhibited failure possible; **would-be** conforming-gate only — mirrors the S2-B «designed, 0 running» class |
| S4-3 | #6 release gate | open, not started | no-case | human process + CI; no machine response contract in the loop |
| S4-4 | #13 private holdout | open, not started | no-case | procedural secrecy / log hygiene; single-shot calls, no loop-provenance counterparty |
| S4-5 | #15 counterfactual | partially executed (preview) | no-case | total post-hoc scorer (`scoring.py`, refusal/abstain/parse classification per item) + the repo's own Lean layer (#24, `c307f3d`) cover the gap; no runtime single-response consumer |

Supplement result: **0 / 5 cases.** Final tally across the extended source set:
**16 candidates inspected — S1 (9) + S2 (2) + S4 (5) — all no-case; the
«no case found» verdict is CONFIRMED on the extended set.**

Per-candidate flip conditions (what would have changed the verdict):

- S4-1: a runtime consumer deciding from fixture metadata with sampled-only tests (none in the repo).
- S4-2: #3 lands with a runtime decision consumer (not batch scoring) AND an exhibited misclassification the conventional scorer misses.
- S4-3: a machine-decision item in the release checklist (none; owner approval is by design).
- S4-4: a holdout scoring path consuming gated per-item decisions at runtime (the build spec publishes aggregates only).
- S4-5: a consumer acting on a SINGLE model response at runtime with only sampled validation, plus a replayed misclassification.

## Independent judge review

Three judge passes (Mistral Vibe, single-shot, no tools; ATX wrapper), per the
pre-registration:

1. **Methodology audit (before any evidence collection): APPROVE-WITH-FIXES —
   3×P1 / 5×P2 / 6×P3.** All P1/P2 (exhibited-failure standard; unverified-claim
   rule; full-population AC1; selection rationale + positive branch; TDS commit
   pin + per-candidate comparator; enumeration freeze; judge pass before AC4)
   applied in v2 before execution.
2. **Verdict-table audit (AC4): ACCEPT-WITH-FIXES — 2×P1 / 3×P2 / 5×P3** (all
   five P3 positive recognitions: rubric compliance on the ten no-cases sound;
   no padding/bias either direction; claim hygiene consistent — no unverified
   claim load-bearing; W1 stated; decision-ready after fixes). Dispositions:

| # | Finding | Disposition |
|---|---------|-------------|
| P1-1 | S1-A9 audit-enablement leg argues, never exhibits, the §4(b) counterexample | ACCEPTED — S1-A9 downgraded to no-case; zero-case branch triggers (the judge marked downgrade as the clean branch) |
| P1-2 | verdict label outside the §3 enum | ACCEPTED — final table uses enum labels only |
| P2-1 | per-source yield implicit | ACCEPTED — stated: S1 → 0, S2 → 0 |
| P2-2 | A9 row drops W1/W3 caveats | ACCEPTED — caveats in the row |
| P2-3 | A9 field 3 mixes evidence classes | ACCEPTED — stage-e catch record labeled comparator context, not the exhibited-failure leg |
3. **S4 supplement sanity pass (post-closure amendment): ACCEPT — 0 blocking
   P1.** Per-candidate sanity 5/5 «no-case sound»; the unverified-claim rule
   honored (S4-2/3/4 classified pre-instantiation, no exhibited failure claimed
   where none can exist); S4-5 received the deepest treatment and meets the
   same standard as the main audit's strongest candidate (named coverage +
   explicit, falsifiable flip condition). Dispositions of the remaining notes:

| # | Finding | Disposition |
|---|---------|-------------|
| P1-note | S4-2 «guarantee consumed» is marked «(would-be)» — keep the hedge visible in the final one-liner | ACCEPTED — hedge retained verbatim in the S4-2 row above |
| P2-1 | S4-5 treated at full standard — confirmation, no action | ACKNOWLEDGED |
| P2-2 | single load-bearing claim: sejmbench-internal Lean layer (#24, `c307f3d`) covers the audit-reach niche — re-verify at execution | RE-VERIFIED — `c307f3d` is an ancestor of the pinned sejmbench HEAD `bf3a5c5` (`git merge-base --is-ancestor` OK); the MaskBridge/counterfactual section is present in the repo README at that pin (E6) |
| P3-1 | «running vs designed» handled per candidate with an up-front honesty note | ACKNOWLEDGED (note reproduced in the S4 preamble) |
| P3-2 | no confirmation pressure either direction | ACKNOWLEDGED |
| P3-3 | tally phrasing garbled in the draft («5 sources S1-candidates… S4») | ACCEPTED — reworded: 16 candidates = S1 (9) + S2 (2) + S4 (5) |

## Final verdict and disposition

**«no case found» — 11/11 enumerated entries no-case; per-source yield S1 → 0,
S2 → 0.** Falsifiability (carried from the pre-registration): the verdict flips
on an exhibited failure that the proofs — not the tests — catch, or a
demonstrated concrete audit question on the pinned commit that review + suite
cannot answer; neither exists at `59b7d04`.

Disposition (pre-registered zero-case branch of #67): **maintenance-only +
publication; phase-2 integration tickets are not created.** The formal guarantees
remain real and maintained (kernel proofs, conformance suite, CI); no further
integration work is justified by the audited evidence at this version.

**Amendment note (post-closure).** The S4 supplement above extends the evidence
base to 16 candidates (S1 9 + S2 2 + S4 5) without changing any verdict: the
final verdict remains «no case found», and the disposition (maintenance-only +
publication, no phase-2 tickets) is unchanged. This section and the
administrative record on #68 are the entirety of the amendment; the zero-case
branch executed at closure is not re-opened.

## Evidence appendix (version-pinned)

- **E1.** Basal release: `GET api.github.com/repos/rkinas/basal/releases/latest`
  → `tag_name: v3.0.3` (checked 2026-12-10 ~09:15 UTC); tags v3.0.3 … v2.5.5.
- **E2.** Basal v3.0.3 README
  (`raw.githubusercontent.com/rkinas/basal/v3.0.3/README.md`, 29,737 bytes,
  fetched 2026-12-10): L24 confidence-threshold triage; L197–217 per-option
  `probabilities` + runner-up margin + `confidence`; L241–242
  `max_error: 0.05` → `"deferred": true`; L298–299 calibration caution;
  multi-response single-object pairing (~L228).
- **E3.** TDS pin: commit `59b7d04`, suite 315 PASS, HEAD == origin/main at
  analysis time.
- **E4.** Enumeration freeze sha256
  `785458909fbd1c53126b4600eba9ca5893e419c0c2ee96cd20733e03ed765524`;
  methodology v2 judge APPROVE-WITH-FIXES, fixes applied pre-execution.
- **E5.** R51 teeth catch record: stage-e divergence taxonomy +
  `test_r51_challenge`, commit `59b7d04` (comparator context per P2-3).
- **E6.** sejmbench pin: `bf3a5c5c3d9e0f412662cf2a6836103d8009c9c3`
  (origin/main, 2026-12-10T13:26:27Z). Re-verification of the S4-5 coverage
  claim: sejmbench `c307f3d` (#24 L1 closure: proof-audit docs/lean README +
  MaskBridge, counterfactual section) is an ancestor of the pin
  (`git merge-base --is-ancestor` OK, checked 2026-12-10 ~23:55 UTC); the
  MaskBridge/counterfactual material is present in the repo README at the pin.
- **E7.** S4 judge sanity pass: ACCEPT, 0 blocking P1 (Mistral Vibe via the ATX
  vibe-judge wrapper, single-shot, 2026-12-10 ~23:50 UTC; 14.3 kB prompt = draft
  `analysis_supplement.md` + audit instructions); verdict recorded in the
  implementation ledger and dispositioned in the judge-review section above.
