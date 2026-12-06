# NOTES — P-full implementation (blind_spec.md v1.2)

Implementer: independent implementer, blinded protocol (spec +
`eligibility_public.json` only; no reference sources, mirrors or hidden
batteries consulted; no network, no git).

## Implementation shape

- Single file `pfull.py`, Python 3 standard library only (`json`, `sys`).
  Line protocol on stdin/stdout, lockstep: one response block is written
  and flushed before the next request line is read; the session always
  exits 0 (REQ-ERR-3).
- The verifier (section 6) and the episode supervisor (section 7) share one
  kernel: `core_ok` / `successors` / `admissible` are cost-parameterized
  (REQ-CFG-2).  The verifier instantiates them at the configuration row's
  `c1/c2/cC`; the run path instantiates the contract-fixed costs
  op1=30, op2=45, confirm=10, halt=0.  The row's costs never touch a
  run-time decision (exercised by `run_fixed_cost_execution`).
- Exploration is breadth-first by level with the pinned expansion order
  (actions op1,op2,confirm,halt; ops emit the ok-successor before the
  unknown-successor); the first path to a state is its canonical path
  (REQ-VER-3).  The check population is every state admitted at levels
  0..fuel in admission order (REQ-VER-4); V1..V4 short-circuit (REQ-VER-1).

## Resolved ambiguities / underspecified details

The battery pins exact `detail` strings only for the sites it exercises.
For the remaining sites I chose fixed constants by analogy with the pinned
ones; they are listed here so the choice is disclosed and stable:

- Run-envelope key set errors: `request needs policy, calib and steps`
  (missing) / `request allows only policy, calib and steps` (extra), by
  symmetry with the pinned verify-envelope strings.
- Step-record missing keys: `step needs conf loop model obs` (the pinned
  extra-key string is `step allows only conf loop model obs`).
- Calib record missing keys: `calib needs basis certified loopIdx modelPin
  qtype tau`; non-object calib: `calib must be an object`; non-object step:
  `step must be an object`; non-array steps: `steps must be an array`.
- Row-shape strings are parameterized by the key name carrying the row:
  on the run path a malformed policy reads `policy must be an array` /
  `policy must have N fields, got M` and per-field paths `policy.c1`, ...
  (verify uses the pinned `cfg.*` forms; s0 uses `s0.*`).
- Non-string where string required: `string required: <path>` (pin from
  `run_calib_tau_after_later_field`), generalized to every string field,
  e.g. `calib.basis`, `step.obs`.
- Wrong JSON shape where int required (neither bool nor number):
  `<json-type> where int required: <path>`, e.g. `string where int
  required: cfg.c1`; wrong shape where bool required:
  `<json-type> where bool required: <path>` (pin: `number where bool
  required: cfg.perm1`).  JSON type names: number/string/bool/null/
  array/object.
- Negative-value messages use `negative int: <path>` (pin:
  `negative int: cfg.c1`, `negative int: step.loop`).  For fields with a
  named range check the named message covers the whole range violation
  (`status index out of range`, `allowlist index out of range` — pins);
  for bounded-above scalars the named message covers only the upper bound
  (`step.conf above 100`) and the negative case uses `negative int:`.
  Unpinned analogues chosen: `calib.tau above 100`; negative `conf`
  reports `negative int: step.conf`.
- Enum strings for unpinned vocabularies, by analogy with the two pinned
  enum messages: `basis must be declaredDist|elicitedSelfReport`.
- Allowlist element type errors carry a positional path
  `cfg.allowlist[<i>]` (resp. `policy.allowlist[<i>]`).
- Step fields are validated in declaration order `obs, conf, loop, model`
  (the order of REQ-WIRE-4's prose).  The pinned evidence does not
  discriminate between that and alphabetical order; nothing in the public
  battery has two defective step fields.  Calibration fields validate in
  the REQ-PROV-1 order with the tau range check after all six reads
  (REQ-SCALAR-3) — behaviorally identical to in-position checking because
  `tau` is last; implemented as the spec states regardless.
- `verify_wire_*` cases: `cfg` wins over `policy` (REQ-WIRE-2) and the
  exact-key-set check runs before row validation, so `{cfg, policy}` is a
  missing-`s0` error, not an extra-key error (missing before extra).

## Structural observations recorded during implementation

- At run time the execution status can never be `unknown`: the episode
  always executes the HEAD (ok) successor (REQ-RUN-5) and the derived
  initial state is ok (REQ-RUN-1).  Consequently an authorized `confirm`
  is unreachable in the run path and `oConfirm` at a non-unknown state is
  always rejected/uninterpretable — the kernel tree is still implemented
  in full (the confirm branch is exercised through the verifier, whose
  world contains unknown states, e.g. `verify_err_v2_*`, and by the
  interpreter branch for `oConfirm` at unknown states).
- For the same reason the run-time invariance half of admissibility
  (REQ-CORE-4) can never reject on its own (a debit preserves
  `spent+remaining=initial` whenever the current state satisfies it); it
  is implemented and evaluated anyway, per the definition of admissibility.
  The kernel-deferred `cause:"none"` line of REQ-RUN-7 is likewise
  unreachable in conforming inputs; the code path is retained for totality.
- `err_v3` totality: the V3 scan runs over the whole population although
  only level-`fuel` decision points can witness it (any interior failure
  is also a V2 failure at the op's unknown successor, and V2 is evaluated
  first).  Verified behaviorally: the same configuration reports `err_v3`
  at fuel 2 and `err_v2` at fuel 3 (`test_req_ver_7`).
- The optional file-argument interface of REQ-ERR-3 ("Supporting file
  arguments ... is an OPTIONAL additional interface") is NOT provided; the
  deliverable exposes only the stdin/stdout line protocol, so no
  file-mode exit-code behavior exists to test.
- REQ-PROV-4 is a documentation duty: the gate is a metadata-consistency
  check under a trusted-issuer assumption — it does not authenticate the
  origin of `basis`/`certified`/`modelPin`/`loopIdx`.  No claim beyond
  that is made anywhere; `test_req_prov_4` additionally verifies the gate
  consults only the calibration fields (the record-keeping `qtype` does
  not alter any outcome).

## Battery reconciliation

None.  All 42 public cases pass with the spec-as-read semantics; no
battery expectation required a reinterpretation, and neither the battery
nor the spec was edited.
