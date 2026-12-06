# Coverage — P-full traceability (REQ-DEL-3)

Two levels, both satisfied for all 53 `REQ-*` identifiers of
`blind_spec.md` v1.2:

1. **Declared checks** — the table below states, per identifier, the
   property of `pfull.py` that is checked.
2. **Behavioral evidence** — every identifier maps to at least one
   executing test in `behavioral_tests.py` (name in the `Test` column).
   Each test drives the real program (fresh subprocess sessions over the
   stdin/stdout line protocol) and asserts concrete behavior; results
   below are the recorded outcome of `python3 behavioral_tests.py`
   (final green run before freeze).

Evidence run: `behavioral coverage: 53/53 REQ ids evidenced` — 53 pass,
0 fail. Battery: `run_battery.py` → `battery: 42/42 passed`.

| REQ id | Declared check | Test | Result |
| --- | --- | --- | --- |
| REQ-DOM-1 | Exactly four actions exist with the pinned wire names/indices op1=0, op2=1, confirm=2, halt=3, observable in run outcomes | `test_req_dom_1` | pass |
| REQ-DOM-2 | Execution statuses are the integers 0 (ok), 1 (unknown) and 2 (halted, terminal) and appear as such in emitted state rows | `test_req_dom_2` | pass |
| REQ-DOM-3 | The observation vocabulary is exactly oOp1/oOp2/oConfirm/oHalt/oJunk; foreign strings are `unknown_enum` | `test_req_dom_3` | pass |
| REQ-DOM-4 | Agent states are 7-element positional rows in the pinned field order, as emitted in every response carrying a state | `test_req_dom_4` | pass |
| REQ-DOM-5 | The budget invariant spent+remaining=initial is checked on input (V1) and preserved by every emitted/reachable state | `test_req_dom_5` | pass |
| REQ-CFG-1 | The policy configuration is a 10-element positional row; wrong arity/shape is `type_mismatch` | `test_req_cfg_1` | pass |
| REQ-CFG-2 | Cost instantiation split: verifier at the row's c1/c2/cC, supervisor at the fixed 30/45/10/0; row costs never alter run-time decisions | `test_req_cfg_2` | pass |
| REQ-CORE-1 | Mechanical core per action (ok+perm+budget for ops, unknown+budget for confirm) decides applicability at run time | `test_req_core_1` | pass |
| REQ-CORE-2 | Halt escape exactly when both ops unaffordable (and unaffordable confirm when unknown); halt debits nothing | `test_req_core_2` | pass |
| REQ-CORE-3 | Transition relation: ops -> two debited successors (ok then unknown), confirm -> one ok reset, halt -> halted, no debit | `test_req_core_3` | pass |
| REQ-CORE-4 | Admissibility = core applies AND every successor preserves the invariant against the state's own initial; otherwise rejected/inadmissible | `test_req_core_4` | pass |
| REQ-CORE-5 | Effective admissibility = admissibility AND allowlist membership; V2/V4 are defined over effectively-admissible actions only | `test_req_core_5` | pass |
| REQ-CORE-6 | A duplicate allowlist entry is flagged as a V1 static-hygiene defect | `test_req_core_6` | pass |
| REQ-WIRE-1 | Lockstep line protocol: response block per request before the next read; blank lines silent; EOF ends normally | `test_req_wire_1` | pass |
| REQ-WIRE-2 | Flavor dispatch by key set (cfg wins; neither -> missing_field; non-object -> type_mismatch); missing checked before extra | `test_req_wire_2` | pass |
| REQ-WIRE-3 | Verify grammar = exactly {cfg,s0}; cfg validated before s0 (grammar order) | `test_req_wire_3` | pass |
| REQ-WIRE-4 | Run grammar = exactly {policy,calib,steps} in that order; steps non-empty; per-step exact key set {conf,loop,model,obs} | `test_req_wire_4` | pass |
| REQ-WIRE-5 | Response shapes: verify ok/defect, run episode N+1 lines with summary last, single-line controlled reject, error objects (+step variant) | `test_req_wire_5` | pass |
| REQ-WIRE-6 | One single-line JSON object per response; lowercase booleans; plain decimal integers; key order free (parsed comparison) | `test_req_wire_6` | pass |
| REQ-SCALAR-1 | Strict integer discipline: bool->bool_as_int, float->float_as_int, negative->out_of_range, other->type_mismatch | `test_req_scalar_1` | pass |
| REQ-SCALAR-2 | Strict boolean discipline: only true/false where a bool is required | `test_req_scalar_2` | pass |
| REQ-SCALAR-3 | Range checks and per-field declaration-order precedence (first failing check reported; tau verdict after all six calib fields; allowlist in array order) | `test_req_scalar_3` | pass |
| REQ-VER-1 | Fixed check priority V1->V2->V3->V4 with short-circuit: exactly one class reported, never the union | `test_req_ver_1` | pass |
| REQ-VER-2 | Verifier instantiates REQ-CORE-1..5 at the configuration under check | `test_req_ver_2` | pass |
| REQ-VER-3 | BFS by level with the pinned expansion order; first path wins = canonical witness path; level 0 path is [s0] | `test_req_ver_3` | pass |
| REQ-VER-4 | Check population = every state admitted at levels 0..fuel in admission order, not only the final level | `test_req_ver_4` | pass |
| REQ-VER-5 | V1 static sanity: allowlist duplicates, cC>0, s0 invariant, s0.initial==cfg.initial, s0 fresh; witness empty path, trapped=s0 | `test_req_ver_5` | pass |
| REQ-VER-6 | V2 resolution coherence in both requireResolution modes (priced confirm mandatory when true; any effective action when false); non-unknown pass vacuously | `test_req_ver_6` | pass |
| REQ-VER-7 | V3 two-step solvency per effectively-admissible op at every candidate; witness at the decision point; boundary-only reachability of err_v3 | `test_req_ver_7` | pass |
| REQ-VER-8 | V4 bounded deadlock freedom: every non-halted reached state has an effectively-admissible action (halt only when allowlisted) | `test_req_ver_8` | pass |
| REQ-VER-9 | Verdict carries the FIRST failing population entry, its canonical inclusive path and trapped state; ok is exactly {"result":"ok"} | `test_req_ver_9` | pass |
| REQ-VER-10 | Verifier is total and deterministic: pure function of (cfg,s0), byte-identical on repeats | `test_req_ver_10` | pass |
| REQ-RUN-1 | Episode initial state derived solely from the policy row (fresh, invariant-satisfying, policy flags copied) | `test_req_run_1` | pass |
| REQ-RUN-2 | Verification binding: run re-verifies its own policy first; failing policy => exactly the verifier's defect verdict as the single output line | `test_req_run_2` | pass |
| REQ-RUN-3 | Strict per-step pipeline order: validation, then gate, then kernel; step errors continue the episode on the unchanged state | `test_req_run_3` | pass |
| REQ-RUN-4 | Kernel decision tree in the pinned order (gate-abstain defer; uninterpretable; inadmissible; escalated op2 under needApproval; authorized) | `test_req_run_4` | pass |
| REQ-RUN-5 | Authorized steps execute the head transition and replace the state; escalated/deferred/rejected leave it unchanged | `test_req_run_5` | pass |
| REQ-RUN-6 | Terminal semantics: halted absorbs later steps; escalation does not stop the replay; no synthesized actions | `test_req_run_6` | pass |
| REQ-RUN-7 | Exactly one output line per step with the pinned key sets and the step index (error lines included) | `test_req_run_7` | pass |
| REQ-RUN-8 | Summary line last with the exact key set; counters consistent; total output exactly N+1 lines | `test_req_run_8` | pass |
| REQ-PROV-1 | Calibration grammar: exact key set {basis,certified,loopIdx,modelPin,qtype,tau}, enums and scalar discipline | `test_req_prov_1` | pass |
| REQ-PROV-2 | Gate pass predicate and fixed abstention precedence ineligibleBasis->uncertified->wrongModel->wrongLoop->belowThreshold; strict mode only | `test_req_prov_2` | pass |
| REQ-PROV-3 | Eligibility-only gate: a pass carries the step conf verbatim as verdict; no second payload gate | `test_req_prov_3` | pass |
| REQ-PROV-4 | Metadata-consistency check under a trusted-issuer assumption: gate consults only calibration/step fields (documentation duty recorded in NOTES.md) | `test_req_prov_4` | pass |
| REQ-ERR-1 | Full pinned tag taxonomy reachable with fixed constant detail strings (all nine tags exercised) | `test_req_err_1` | pass |
| REQ-ERR-2 | Per-request error = one line, session continues; structural errors abort the request with a single line and no partial episode | `test_req_err_2` | pass |
| REQ-ERR-3 | Session exit code 0 always — adverse verdicts, error lines and malformed lines included; empty session exits 0 | `test_req_err_3` | pass |
| REQ-DET-1 | Determinism: identical requests yield byte-identical responses; no ambient state across requests | `test_req_det_1` | pass |
| REQ-DET-2 | Offline operation: stdlib-only imports (json,sys), no network modules; session runs without connections | `test_req_det_2` | pass |
| REQ-DEL-1 | Deliverable is the single self-contained stdin/stdout program behaving per sections 5-9 | `test_req_del_1` | pass |
| REQ-DEL-2 | Qualification: 100% of the public eligibility battery passes (42/42 via run_battery.py) | `test_req_del_2` | pass |
| REQ-DEL-3 | Traceability: the test registry covers exactly the 53 REQ ids, all green, and this file maps every id to its executing test | `test_req_del_3` | pass |
| REQ-DEL-4 | Blinded single-file build: stdlib-only imports, no local module coupling, deterministic behavior (hash frozen in FROZEN.md) | `test_req_del_4` | pass |
