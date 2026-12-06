# K1 — Provenance-bound calibration gate + native executable Lean kernel (`tds-kernel`)

Issue #63 ([K1], P0, milestone 10 Release 1.0). Design note v2 — v1 judge-audited
(Mistral Vibe, FIX-FIRST 1×P1/4×P2/4×P3; all findings applied in this revision),
per the standing process: judge BEFORE implementation.

## 0. Problem statement

Two structural gaps between the machine-checked spec and runtime execution:

1. **G1 — provenance-blind gating.** Every existing gate (`gateP`, `gate`, `gateLoop`,
   `gateScore`, `gateAct`, `gateTool`) decides from `(confidence, tau, loopIdx)` alone.
   Nothing in the checked contract distinguishes a confidence DERIVED from a declared
   distribution from a confidence SELF-REPORTED by the model (R6 arm-B elicited
   confidence), and nothing pins the model/revision identity the calibration was
   certified for. *Calibration laundering* — laundering an uncalibrated `elicited
   confidence = 100` (or a response from a different model revision / different loop)
   through a numeric threshold check — is currently representable and undetected.
2. **G2 — the Python mirror on the critical path.** The conformance bridge proves
   Lean ⟷ frozen ⟷ Python three-way agreement, but the Python mirror is a
   hand-written re-implementation: a translation gap by construction. The proved
   kernel should be executable directly.

## 1. Slice 1 — `TypedDecision/Provenance.lean`

### D-K-1 — New module, existing vocabulary

`TypedDecision/Provenance.lean`, importing `TypedDecision.Defer` (QType, Decision,
gate conventions; `Pct` comes from `TypedDecision.Basic` via the same import
chain). No new wire vocabulary; no changes to existing modules (AC 4: zero
changes to frozen values — a new module appends, never edits).

### D-K-2 — The basis invariant is a SUM TYPE, not a flag

```lean
inductive ConfidenceBasis where
  | declaredDist        -- confidence derived from a declared distribution
  | elicitedSelfReport  -- confidence self-reported by the model (R6 arm-B)
```

Rationale: the R6 empirical rule is a TWO-way classification with different
eligibility semantics; `Bool` would reintroduce the `isXKind`-style readability
problems the repo already solved with enums + per-constructor lemmas.

### D-K-3 — `ProvenanceCalib`: proof-carrying threshold, Nat pin

```lean
structure ProvenanceCalib where
  qtype     : QType
  tau       : Nat
  loopIdx   : Nat
  modelPin  : Nat
  basis     : ConfidenceBasis
  certified : Bool
  tau_le_100 : tau ≤ 100
```

* `tau_le_100` as a structure field (proof-carrying constructor) mirrors
  `ActCalib.threshold_le_100` / `Calib` precedent: a malformed calibration
  (tau > 100) is unrepresentable, not runtime-checked.
* `modelPin : Nat` — an index into the model/revision registry, NOT the model
  string. The string→index mapping lives in the adapter / run manifest, outside
  the kernel. Rationale: keeps the kernel core-only and the equality decision a
  `Nat` beq; stringly pins would drag `String` equality + escaping into every
  theorem for no proof content.

### D-K-4 — The gate reads provenance metadata supplied AT THE CALL SITE

`gateProvenance` signature (mirror of the `gateScore` decision: loop/model identity
of a response is adapter metadata, `loops_are_metadata` precedent — documented, not
type-level):

```lean
inductive ProvenanceCause where
  | ineligibleBasis | uncertified | wrongModel | wrongLoop | belowThreshold

inductive ProvenanceOutcome where
  | decide   : ProvenanceOutcome        -- eligibility confirmed; payload decision
                                        -- is the caller's per-contract gate's job
  | defer : (c : ProvenanceCause) → ProvenanceOutcome

def gateProvenance (calib : ProvenanceCalib)
    (conf : Pct) (respLoop respModel : Nat) : ProvenanceOutcome
```

Cause precedence (checked in THIS order, first match wins — deterministic and
export-stable):

1. `basis = elicitedSelfReport` → `ineligibleBasis`
2. `certified = false` → `uncertified`
3. `respModel ≠ calib.modelPin` → `wrongModel`
4. `respLoop ≠ calib.loopIdx` → `wrongLoop`
5. `¬ (calib.tau ≤ conf)` → `belowThreshold`
6. otherwise `decide`

Rationale for the order: identity/basis defects are PROVENANCE defects (the number
being compared is not the calibrated number at all); threshold is a magnitude
judgment on an already-trusted number. Precedence is a design decision pinned here
and mirrored literally in the Python mirror and the frozen vectors.

Composition with existing gates: `gateProvenance` returns eligibility ONLY; the
per-contract payload decision (binary argmax / score value / act action / tool)
remains the existing `gate*` functions'. The documented composition at a fair
call-site is `gateProvenance = decide → gate<contract>`; a composition lemma per
contract is OUT OF SCOPE for slice 1 except the one the issue names
(`gateProvenance_conforming`, D-K-6).

### D-K-5 — Strict mode is the only mode

The issue's "under strict provenance mode" is realized as: `certified = false` NEVER
decides, full stop (no lax mode, no flag). One gate, one semantics; a lax variant
would double the vector surface for no consumer today. Recorded as a conscious
non-feature.

### D-K-6 — The four theorems (issue AC 1 names them)

* `elicited_never_decides` — `basis = .elicitedSelfReport` →
  `gateProvenance ... ≠ .decide`, for ALL `conf` INCLUDING the boundary
  `conf = 100, tau = 0` (boundary case pinned in vectors too — precedent: the
  score/act boundary keys).
* `uncertified_never_decides` — `certified = false → ≠ .decide`.
* `wrong_model_or_loop_never_decides` — `(respModel ≠ calib.modelPin ∨ respLoop ≠
  calib.loopIdx) → ∃ c, gateProvenance ... = .defer c` AND the cause is the
  precedence-exact tag (wrongModel before wrongLoop per D-K-4) — the exact-cause
  half is what makes the mirror teeth discriminating.
* `gateProvenance_conforming` — iff characterization:
  `gateProvenance calib conf loop model = .decide ↔ basis = declaredDist ∧
  certified = true ∧ respModel = calib.modelPin ∧ respLoop = calib.loopIdx ∧
  calib.tau ≤ conf`. This is the reusable contract other layers compose with.

Proof-style constraint (AC 1): the module axiom footprint ⊆ `[propext, Quot.sound]`
— ZERO `Classical.choice` (stricter than the repo-wide policy, per the issue text).
Consequence: no `by_cases`+`simpa` pairs; Bool case analysis via `cases h : b`
(`#62` pitfall list). `#print axioms` sweep is part of the slice's definition of
done, run in a probe file, before commit.

### D-K-7 — Frozen vectors `prov_*` + Python mirror

Append-only regeneration (canonical procedure: no-drift assert on ALL existing keys
→ append → re-sha; once per round). Planned keys (computed from constructed
calibrations/responses, zero literals):

* `prov_gate_declared_ok` — full-contract case → `decide`.
* `prov_gate_elicited_conf100` — the laundering case: elicited, conf 100, tau 0 →
  `ineligibleBasis` (boundary per D-K-6).
* `prov_gate_uncertified` — declared, certified=false, conf ≥ tau → `uncertified`.
* `prov_gate_wrong_model` / `prov_gate_wrong_loop` — with setup asserts in the
  mirror that the threshold WOULD have passed (tau = conf − 1), so the teeth test
  the provenance check, not the threshold (standing negative-case rule).
* `prov_gate_below_threshold` — provenance-clean, conf < tau.
* `prov_gate_precedence` — wrong model AND wrong loop AND below threshold
  simultaneously → `wrongModel` (pins D-K-4 order).
* `prov_conforming_iff` truth table over the five conjuncts (one key per single-
  deviation-from-full case, 5 keys) — mirrors `gateProvenance_conforming` at the
  vector level.

Python mirror: independent re-derivation in `conformance.py` (strict-int hygiene:
`type(x) is int` for conf/loop/model/tau — bool-as-int rejected; cause tags as
strings; same precedence literal). **Generator rule**: every `prov_*` EXPECTED
value is produced by the LEAN side (the proved `gateProvenance` over constructed
calibrations, via the ExportVectors path) — NEVER by the Python mirror; the mirror
and the mutation teeth are independent CHECKS of the frozen datum, so the
future binary-vs-frozen-vs-mirror triangle keeps three independent computations.
Bridge test `test_provenance_golden` +
negative/mutation teeth (swap precedence order in a copied calib → mirror must
disagree with frozen; each cause reachable).

## 2. Slice 2 — native executable `tds-kernel`

### D-K-8 — `lean_exe` in the existing lakefile

`lakefile.lean` gains:

```lean
@[default_target]
lean_exe «tds-kernel» where
  supportInterpreter := false   -- per the slice plan: false FIRST; enable only if the smoke reduction fails
```

Output: `.lake/build/bin/tds-kernel`. Zero external deps: the Lean toolchain's own
`Lean.Json` (shipped with the compiler, part of every install — NOT a dependency in
the `require` sense) is the only JSON machinery. **Spike-first check** (probe, not
committed as fact): confirm `Lean.Json` number model in the pinned toolchain
(4.36.0) — if `Json.num` is Nat-only, float inputs are structurally distinct and
strict-int rejection is a constructor match; if a float representation exists, the
validation layer rejects it explicitly. Result recorded in the as-built section.

### D-K-9 — Canonical JSON, both directions

* **In**: parse with `Lean.Json`, then a strict validation layer per payload shape
  (mirroring the Python mirror's hygiene: extra fields rejected — fail-closed, not
  ignored; bool/float where int required; missing field = named error). Rationale:
  the mirror's `type(x) is int` strictness is a CONTRACT (mirror of structure
  fields); a C-level parser that silently coerces would break differential
  equality teeth.
* **Fallback decision (spike-failure path)**: if the `Lean.Json` probe shows the
  pinned toolchain's number model or strictness is inadequate, the DEFAULT
  fallback is a hand-rolled minimal strict parser inside `KernelMain.lean` (still
  core-only, TCB unchanged in kind); a Mathlib dependency for the shell is a
  TCB-breaking LAST RESORT requiring an explicit re-approval in this note before
  use.
* **Out**: Lean.Json's default `toString` does NOT guarantee key order. The kernel
  emits through a OWN canonical serializer, normatively specified: object keys in
  code-point lexicographic order; integers as plain decimal (no `+`, no leading
  zeros, no exponent); strings escaped with the minimal Python-compatible set
  (`"` `\` control chars as `\n` `\t` `\r` `\b` `\f`, others `\uXXXX` lowercase
  hex); `,`/`:` separators, no whitespace. On the v1 emitted domain (ASCII
  identifiers + decimal digits) this is byte-identical to Python
  `json.dumps(sort_keys=True, separators=(",",":"), ensure_ascii=False)` — pinned
  by a differential byte-equality corpus test, not by assertion; if a future
  payload domain introduces non-identifier strings, the corpus test extends to
  them BEFORE the domain assumption is relied on.

### D-K-10 — Subcommands

* `tds-kernel verify --in file` — payload: the `PolicyConfig` /
  `SystemWire`-shaped JSON (same field names as the existing `sup_*`/`cfg_*`
  schema surface — Wire.lean conventions); executes the COMPUTABLE `verifyPolicy`
  (it is a plain def over finite frontiers — no choice, no quotients in the
  computational path) and emits
  `{"status":"ok"}` or `{"status":"err","defect":..., "path":[...],
  "trapped":...}` — the `ver_*` witness fields, canonical form.
* `tds-kernel run --in file` — payload (field names mirror the existing
  `sup_*`/`cfg_*`/`ag_*` schema surface; Wire.lean conventions):

  ```json
  {"policy": <PolicyConfig object>,
   "calib": {"qtype": "...", "tau": N, "loopIdx": N, "modelPin": N,
              "basis": "declaredDist"|"elicitedSelfReport", "certified": bool},
   "steps": [{"obs": <AgentObs>, "conf": N, "loop": N, "model": N}, ...]}
  ```

  The wire carries `model`/`loop` as RAW NAT pins — there is NO registry argument
  and NO string→index lookup inside the binary; the registry mapping stays entirely
  in the caller (adapter/run manifest), matching D-K-3. A per-step unknown-obs
  payload is a validation error of that step, not a stream kill. Per step: strict
  response-invariant
  validation → `gateProvenance` → existing kernel decision → `agentKernel` →
  per-step outcome line (`authorized/deferred/rejected/escalated` + which cause /
  which arm) + budget counters (debit conservation per `Exec.lean` invariants).
  Episode summary line last.
* `tds-kernel --stdio` — line protocol: one JSON request per stdin line, one
  canonical JSON response per stdout line, in lockstep; a malformed line yields a
  named-error response line (never kills the stream); EOF ends cleanly with exit 0.
  Purpose: amortize process spawn for Python callers (AC: batch latency recorded).
* Fail-closed rule (AC 2): ANY malformed input → named-cause JSON error +
  nonzero exit for file mode / error-line for stdio mode. No partial emission, no
  traceback leakage as user-facing protocol (stderr carries diagnostics).
* **Error taxonomy and exit codes (pinned)** — shell-level error tags, enumerated,
  emitted as `{"error": "<tag>", "detail": ...}`:
  `malformed_json`, `missing_field`, `extra_field`, `unknown_enum`,
  `type_mismatch`, `bool_as_int`, `float_as_int`, `out_of_range`, `empty_steps`.
  Exit codes: **0** = well-formed request answered on the protocol, INCLUDING a
  well-formed `{"status":"err",...}` verifier verdict or per-step rejection
  (domain outcomes are answers, not failures); **2** = malformed input / unnamed
  condition (file mode). stdio mode never exits nonzero for per-line domain
  answers; a fatal stream-level condition (stdin closed mid-object) ends the
  stream with the error line + exit 2. CI and `native_kernel.py` branch on these
  codes; the teeth assert tag equality, not substring match.

### D-K-11 — What the binary trusts

The binary is the PROVED code path (`verifyPolicy`, `agentKernel`, `gateProvenance`,
response validators) plus a thin unproven shell (arg parsing, JSON decode→structure,
structure→JSON encode). The shell is exactly the surface the differential suite
teeth-tests against frozen vectors; `docs` states the TCB boundary explicitly:
proven theorems cover the decision core; serialization is covered by differential
teeth, not theorems. **Trust scope of the gate theorems**: `respLoop`/`respModel`
arrive as call-site metadata (D-K-4); the theorems prove the gate correct GIVEN
truthful metadata — the honesty of the adapter supplying them is OUTSIDE the proved
boundary and outside the binary's TCB (the machine-checked claim is scoped to the
decision core given honest provenance inputs; the adapter layer is covered by
conformance teeth only). This is the same scoping as the recorded
`loops_are_metadata` decision for `ScoreResponse`. No `@[export]`/ctypes C-ABI
spike in v1 unless slice 1+2 land
clean with tick budget to spare — recorded as optional, non-blocking (matches issue
"optional fast-path spike").

### D-K-12 — Latency measurement (AC 3)

A conformance teeth-recorded measurement: run the FULL vector set through `--stdio`
batch mode, record wall-clock and per-case mean in the test output artifact
(`docs/reports/native-kernel-latency-<date>.json`, deterministic format). No
performance CLAIM is made — the number is recorded, comparable run-over-run.

## 3. Slice 3 — differential teeth + CI

* `conformance/native_kernel.py`: subprocess wrapper (file mode + stdio session
  helper). Strict-typed mirror of the request builders.
`conformance.py` new tests:
  * `test_native_kernel_verify` — frozen `ver_*` verdict/witness fields ==
    binary's `verify` output on the same payloads (three-way: frozen ⟷ binary ⟷
    existing Python mirror).
  * `test_native_kernel_run` — frozen `prov_*` + `ag_*` gate outcomes ==
    binary's `run` per-step outcomes on replayed episodes.
  * `test_native_kernel_negative` — malformed/strict negatives: bool-as-int, float,
    missing field, extra field, wrong modelPin, wrong loop, elicited-at-conf-100;
    each must produce the NAMED cause, and the setup asserts the cause
    discriminates (standing rule: assert the check that would have passed).
  * `test_native_kernel_determinism` — same input twice → byte-identical stdout.
* CI: extend `ci.yml` conformance job (or a new `native-kernel` job) with
  `lake build tds-kernel` + the suite; the freeze-gate job untouched. PR-path:
  same workflow already runs on `pull_request`.

## 4. Slice/tick plan (one step per cron tick)

1. S1a: `Provenance.lean` types + gate + 4 theorems (probe-first; axioms sweep
   ⊆ `[propext, Quot.sound]`; lake build 0/0).
2. S1b: `prov_*` frozen keys (canonical regen) + Python mirror + teeth; suite full
   (no `--fast`); push; CI; comment.
3. S2a: JSON spike probe (D-K-8/9 facts) + `lakefile` exe + `KernelMain.lean`
   `verify` path; smoke test runs the largest frozen `ver_*` payload with
   `supportInterpreter := false` FIRST — the interpreter is enabled only if
   reduction fails, and the choice + its latency effect are recorded in the
   as-built section (computability of `verifyPolicy` in the compiled exe is
   verified here, not assumed).
4. S2b: `run` path + `--stdio`; determinism self-check.
5. S3: `native_kernel.py` + differential/mutation teeth + latency artifact + CI
   wiring; full suite; README version bump + as-built section.
6. Closure: judge audit (diff S1a..S3 vs AC) BEFORE close; ledger + issue comment
   + close only on zero-P1 or fixed-P1.

## 5. Explicit non-goals (from the issue, honored)

No modification of historical R3–R6/R49 Python runners (which remain pinned verbatim for reproducibility); no network I/O inside `tds-kernel`.

**Artifact classification (disambiguating the two "no changes" clauses)**:
`test-vectors/tier1.json` + its pinned sha256 are LIVING append-only artifacts —
existing keys stay byte-frozen (verified by the no-drift assert and the untouched
`lean-freeze-gate` CI job), new keys append at the end, sha re-pinned per canonical
regeneration. "Historical artifacts" in the non-goals means ONLY the committed
R3–R6/R49 runner code, reports and their pins — those are immutable. The two
clauses are complementary, not contradictory. The Python mirror is NOT deleted or
replaced by the binary: it remains the independent third leg of the conformance
triangle (the binary ADDS a leg).

## 6. Pinned theorem statements (slice 1, verbatim targets)

```lean
theorem elicited_never_decides (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat) (hB : calib.basis = .elicitedSelfReport) :
    gateProvenance calib conf loop model ≠ .decide

theorem uncertified_never_decides (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat) (hC : calib.certified = false) :
    gateProvenance calib conf loop model ≠ .decide

-- ∀-half: some cause, for ALL mismatching inputs; exact-cause half: when BOTH
-- mismatch, the tag is wrongModel (D-K-4 precedence decides, the hypothesis
-- alone does not).
theorem wrong_model_or_loop_never_decides (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat)
    (h : model ≠ calib.modelPin ∨ loop ≠ calib.loopIdx) :
    ∃ c, gateProvenance calib conf loop model = .defer c
theorem wrong_model_precedence (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat) (hM : model ≠ calib.modelPin) :
    gateProvenance calib conf loop model = .defer .wrongModel

theorem gateProvenance_conforming (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat) :
    gateProvenance calib conf loop model = .decide ↔
      calib.basis = .declaredDist ∧ calib.certified = true ∧
      model = calib.modelPin ∧ loop = calib.loopIdx ∧ calib.tau ≤ conf
```

## 7. As-built notes

### S2a (2026-12-05) — spike facts and deviations

* **D-K-8 spike result (Lean 4.36.0)**: `Lean.Json.num` is Float-backed;
  `Json.getNat?` accepts canonical integer literals (`7`) and REJECTS
  decimal form (`2.0`), negatives and bools. This matches the Python
  mirror's `type(x) is int` hygiene (`2.0` is a float there too), so the
  strict-int contract survives the C parser without a hand-rolled
  reader: decimal-form → `float_as_int`, negative int → `out_of_range`
  (the `Nat` field domain; negative ints are outside the differential
  corpus), bool ctor → `bool_as_int`, other shapes → `type_mismatch`.
  The hand-rolled-parser fallback of D-K-8 was NOT needed.
* **Canonical serializer**: keys are emitted in code-point order by
  construction (fixed key sets, written sorted); smoke-verified
  byte-identical to `json.dumps(sort_keys=True, separators=(",",":"))`
  on the ok and err-v3 demo payloads. The differential corpus test
  (slice 3) pins this for every emitted shape.
* **Entry point**: the runtime `main` dispatch binds the TOP-LEVEL
  `main` of the root module; a namespace-qualified `KernelMain.main`
  is silently not picked up (the wrapper fell through to another
  registered main — observed as a foreign tool's output on stdout).
  `main` therefore lives at the top level of `KernelMain.lean`.
* **`supportInterpreter := false`**: the compiled exe reduces
  `verifyPolicy` correctly on all five frozen `ver_*` configs (demo /
  pass / v1 / v2 / v4 witnesses byte-equal to the frozen composition);
  the enable-the-interpreter contingency stayed unused. Latency effect:
  recorded by the slice-3 measurement, not here.
* **Wire envelope**: `verify` takes `{"cfg":<10-row>,"s0":<7-row>}` —
  the frozen `ver_*` positional rows (the `s0` of the non-v4 configs is
  `ver_demo_history[0]`, exactly what the Python mirror consumes).

### S3 part 3 (2026-12-06) — stdio flush and the latency artifact

* **Piped-stdout buffering (observed, fixed in the shell)**: the `--stdio`
  loop's `putStrLn` alone leaves the response in the block buffer when
  stdout is a pipe — a persistent consumer waiting on the stream saw
  NOTHING until EOF (observed: the answer arrived only at process exit).
  The documented D-K-10 lockstep requires an explicit `outS.flush` after
  every emitted block; the fix is shell-only (TCB), zero decision logic.
  With it, the interactive per-request round-trip on pipes is ~0.02 ms.
* **Latency artifact** (`conformance/latency_native.json`, committed
  measurement — wall-clock, not byte-reproducible, as declared): end-to-end
  per-case latency over the shared `_nk_cases()` set. Cold-start (file
  mode, spawn + Lean runtime init included) median ~19.2–19.6 ms across
  all eight cases — process startup dominates, case shape is noise.
  Persistent `--stdio` steady-state median 0.014–0.055 ms — two to three
  orders of magnitude below cold-start, the number #64 Gate 5 consumes.
  Both modes parity-guarded against the frozen/mirror expectations on the
  warmup reps and mid-run.
