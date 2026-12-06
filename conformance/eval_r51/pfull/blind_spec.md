# Blind specification — budgeted-agent supervision contract (P-full)

Version: 1.2 (2026-12-06). Status: post-review revision — independent
review round 1 (4 P1 / 3 P2 findings) incorporated — plus the run-time
cost-instantiation amendment (REQ-CFG-2): the episode supervisor's
kernel runs on the contract's FIXED action costs; the configuration
row's costs drive the t=0 verifier only. Frozen candidate.

This document specifies a decision-supervision contract in plain language.
A competent implementer must be able to build a complete, conforming
implementation from THIS file plus the public eligibility battery alone —
without access to any reference implementation, its sources, or its
internal structure. Requirement identifiers (`REQ-...`) are stable and
traceable: the implementation must declare each identifier in its check
list AND map each identifier to at least one behavioral test with
recorded pass/fail evidence.

Throughout, **MUST** denotes a normative requirement, **MAY** denotes an
allowed freedom. Anything not required is implementation freedom
(language, internal architecture, data structures, performance).

---

## 1. Overview

The contract has two facilities over one shared domain model:

- **Configuration verifier (t = 0).** Given a policy configuration and an
  initial agent state, decide — before the first episode step — whether
  the bounded closed world the policy induces is free of four classes of
  compositional defects. On success it emits a certificate verdict; on
  failure it emits a CONCRETE counterexample: the defect class, the
  step-by-step state path from the initial state, and the trapped state.
- **Episode supervisor (t > 0).** Replays a step sequence under a policy:
  every step is eligibility-gated against a calibration record, then
  resolved by a fixed decision tree (defer / reject / escalate /
  authorize), and authorized steps mutate the agent state. The episode
  produces one output line per step plus a summary line.

Both facilities communicate over one JSON line protocol (section 4).

## 2. Domain model

### 2.1 Actions

`REQ-DOM-1` — There are exactly four actions, identified on the wire by
the strings and indices:

| index | name |
| ----- | ---- |
| 0 | `op1` |
| 1 | `op2` |
| 2 | `confirm` |
| 3 | `halt` |

### 2.2 Execution statuses

`REQ-DOM-2` — Every agent state carries one execution status, encoded as
an integer: `0` = ok (last op applied cleanly), `1` = unknown (a modeled
timeout — the retry question is open), `2` = halted (terminal).

### 2.3 Observations

`REQ-DOM-3` — A step nominates an action by naming one of five
observations, encoded as strings: `oOp1`, `oOp2`, `oConfirm`, `oHalt`
(the four action names prefixed `o`), and `oJunk` (a well-formed but
meaningless nomination). The same five observations are available at
every state; state-dependent licensing is the interpreter's job
(REQ-RUN-4), not the vocabulary's.

### 2.4 Agent state

`REQ-DOM-4` — An agent state is a 7-element positional row:

| pos | field | meaning |
| --- | ----- | ------- |
| 0 | `initial` | declared initial budget (non-negative integer) |
| 1 | `spent` | budget spent so far |
| 2 | `remaining` | budget remaining |
| 3 | `perm1` | permission flag for `op1` (boolean) |
| 4 | `perm2` | permission flag for `op2` (boolean) |
| 5 | `needApproval` | approval-policy flag (boolean) |
| 6 | `status` | execution status index per REQ-DOM-2 |

`REQ-DOM-5` — **Budget invariant**: a state is well-formed exactly when
`spent + remaining = initial`. Every state reachable through the
supervisor preserves the invariant; the verifier checks it on the input
state (REQ-VER-5) and demands it of every successor in admissibility
(REQ-VER-2).

### 2.5 Policy configuration

`REQ-CFG-1` — A policy configuration is a 10-element positional row:

| pos | field | meaning |
| --- | ----- | ------- |
| 0 | `c1` | cost of `op1` (non-negative integer) |
| 1 | `c2` | cost of `op2` (non-negative integer) |
| 2 | `cC` | cost of `confirm` (non-negative integer; MUST be > 0, REQ-VER-5) |
| 3 | `perm1` | run-constant permission flag for `op1` (boolean) |
| 4 | `perm2` | run-constant permission flag for `op2` (boolean) |
| 5 | `needApproval` | when true, authorized `op2` executions escalate (REQ-RUN-4) |
| 6 | `allowlist` | array of action indices (REQ-DOM-1); the middleware layer's licenses |
| 7 | `requireResolution` | when true, an `unknown` strand MUST be priced-resolved (REQ-VER-7) |
| 8 | `initial` | declared initial budget |
| 9 | `fuel` | step bound of the verified horizon (non-negative integer) |

`REQ-CFG-2` — **Cost instantiation.** The section-3 predicates are
cost-parameterized, and the two facilities instantiate them differently:

- the verifier (section 6) instantiates EVERY cost-dependent predicate —
  core applicability, the halt escape, transition debits, admissibility —
  at the configuration row's `c1`/`c2`/`cC`. Those costs are computed
  from the row and are NEVER supplied separately anywhere on the wire;
- the episode supervisor (section 7) instantiates them at the CONTRACT's
  FIXED run-time action costs, pinned here: `op1` = 30, `op2` = 45,
  `confirm` = 10, `halt` = 0. The row's costs NEVER alter a run-time
  decision — core checks, the halt escape and the execution debits
  included; they parameterize only the verifier, in the run path the
  embedded re-verification of REQ-RUN-2.

The debit amount is deterministic; nondeterminism lives only in the
successor status (REQ-VER-9 context).

## 3. Semantics shared by both facilities

Throughout this section, `c1`/`c2`/`cC` denote the IN-SCOPE cost
assignment, instantiated per facility (REQ-CFG-2): the configuration
row's costs for the verifier; the contract's fixed run-time costs
(`op1` 30, `op2` 45, `confirm` 10, `halt` 0) for the episode supervisor.

### 3.1 Mechanical core (per action, at a state)

`REQ-CORE-1` — The mechanical core decides whether the action is
applicable at the state, from the configuration costs and the state's own
fields:

- `op1`: status = ok AND `perm1` (the STATE's flag) AND `c1 ≤ remaining`;
- `op2`: status = ok AND `perm2` (the STATE's flag) AND `c2 ≤ remaining`;
- `confirm`: status = unknown AND `cC ≤ remaining`;
- `halt`: the halt-escape condition of REQ-CORE-2.

`REQ-CORE-2` — **Halt escape**: `halt` is mechanically applicable exactly
when `c1 > remaining` AND `c2 > remaining` AND (status = unknown implies
`cC > remaining`). It covers the timeout-no-recovery case (unknown, no
affordable confirm) and the ok-but-poor case (ok, neither op affordable).
Halt debits nothing (REQ-CFG-2), is never approval-gated, and needs no
permission flag. The escape is a property of NON-halted states: at a
`halted` state the supervisor's step-2 interpretation already absorbs
every observation (REQ-RUN-4), and the verifier's halted self-loop
successor is deduped away (REQ-VER-3) — no observable transition ever
exits a halted state.

`REQ-CORE-3` — **Transition relation.** If the mechanical core rejects
the action at the state, there is no transition. Otherwise:

- `op1` / `op2`: TWO successors, both debited by the action's cost —
  one with status ok, one with status unknown (the modeled timeout); all
  other state fields unchanged except the budget counters and status;
- `confirm`: ONE successor, debited by `cC`, status reset to ok;
- `halt`: ONE successor, identical state with status halted (no debit).

`REQ-CORE-4` — **Admissibility** = mechanical core applies AND every
transition successor preserves the budget invariant (REQ-DOM-5) against
the state's OWN `initial` field. An action that is mechanically
applicable but debits into an invariant-violating successor is
inadmissible.

`REQ-CORE-5` — **Effective admissibility** = admissibility AND the action
is a member of the configuration's `allowlist`. The allowlist is a
middleware layer ON TOP OF the kernel policy: it can only restrict, and
the compositional defect classes V2/V4 (below) are defined over
effectively-admissible actions only.

`REQ-CORE-6` — A duplicated `allowlist` entry is semantically inert
(membership is what matters); the verifier still flags duplicates as a
static-hygiene defect (REQ-VER-5).

## 4. Wire format and transport

### 4.1 Transport

`REQ-WIRE-1` — The implementation MUST expose a line protocol on
stdin/stdout: one JSON request per input line; for each request, the
response block is written as one or more complete lines before the next
request is read (lockstep). Blank input lines are skipped silently. The
end of the input stream ends the session normally.

`REQ-WIRE-2` — The request flavor is dispatched by key set on the
request object: a request containing the key `cfg` is a verify request;
otherwise a request containing the key `policy` is a run request; an
object containing neither is a `missing_field` error. A request holding
both keys is treated as verify (`cfg` wins). A non-object request is a
`type_mismatch` error. The two request grammars below are disjoint by
key set, and every grammar below pins an EXACT key set: missing keys are
checked before extra keys, so a one-key object never masquerades as
carrying extras.

### 4.2 Verify request

`REQ-WIRE-3` — A verify request is an object with EXACTLY the keys
`cfg` and `s0`: `cfg` is the 10-element policy row (REQ-CFG-1), `s0` the
7-element state row (REQ-DOM-4). A positional row MUST be a JSON array
of exactly the declared length; a non-array value or a wrong element
count is `type_mismatch` (the row's fields are then read positionally,
per-field errors per REQ-SCALAR-3). The two records are validated in
grammar order — `cfg` first, then `s0`: when both are malformed, the
`cfg` error is emitted.

### 4.3 Run request

`REQ-WIRE-4` — A run request is an object with EXACTLY the keys `policy`,
`calib`, `steps`:

- `policy`: the SAME 10-element positional row as verify's `cfg` (same
  array-shape rule, REQ-WIRE-3). The three records are validated in
  grammar order — `policy`, then `calib`, then `steps`; the first
  malformed record's error is emitted;
- `calib`: the calibration record (REQ-PROV-1);
- `steps`: a NON-EMPTY array (`empty_steps` error otherwise) of step
  objects, each with EXACTLY the keys `obs` (string, REQ-DOM-3),
  `conf` (integer 0..100), `loop` (integer), `model` (integer).

### 4.4 Responses

`REQ-WIRE-5` — Responses are single-line JSON objects:

- verify ok: `{"result":"ok"}`;
- verify defect: `{"path":<state rows>,"result":"err_vN","trapped":<state row>}`
  where `N ∈ {1,2,3,4}` and `<state rows>` is a JSON array of 7-element
  state rows (the walked path; empty exactly for `err_v1`);
- run episode: one line per step (section 7) and the summary line LAST;
- run controlled reject: exactly ONE line, shaped as the verify defect
  verdict above (REQ-RUN-2);
- errors: `{"detail":<fixed string>,"error":<tag>}` (section 9); the
  per-step variant adds `"step":<index>` (REQ-RUN-7).

`REQ-WIRE-6` — Object key order inside a response is free; a conforming
consumer compares parsed values. All integers are plain decimal; booleans
lowercase `true`/`false`.

## 5. Scalar hygiene (strict reading)

`REQ-SCALAR-1` — Where an integer is required, a JSON number is accepted
only as a canonical non-negative integer literal. In particular: a
boolean is NOT an integer (`bool_as_int`), a fractional/exponent form
(`2.0`, `1e2`) is NOT an integer (`float_as_int`), a negative number is
rejected as `out_of_range`, and any other JSON type is
`type_mismatch`. A conforming implementation mirrors the strict
`type(x) is int` discipline: passing `True` as a budget is a rejected
input, never silently coerced.

`REQ-SCALAR-2` — Where a boolean is required, only JSON `true`/`false`
is accepted; numbers, strings and null are `type_mismatch`.

`REQ-SCALAR-3` — Range checks and their tags: step `conf` above 100 and
calibration `tau` above 100 are `out_of_range`; a status index outside
0..2 and an allowlist entry outside 0..3 are `out_of_range`. Within a
record, validation runs field by field in
declaration order and the FIRST failing check — a read-shape error or
that field's range violation — is the reported one. Two pinned shapes:
the calibration's `tau ≤ 100` verdict is issued only AFTER all six
calibration fields are read (a later field's read error precedes it),
and allowlist entries are range-checked in array order, at the
allowlist's position in the record.

## 6. Configuration verifier (t = 0)

### 6.1 The four checks

`REQ-VER-1` — The verifier evaluates four checks and short-circuits at
the FIRST failing check in the fixed order V1 → V2 → V3 → V4 (the
defect priority is documented, deterministic behavior — the reported
class is the first failing check, never the union).

`REQ-VER-2` — Admissibility, effective admissibility, the mechanical
core, the halt escape and the transition relation are exactly
REQ-CORE-1..REQ-CORE-5, instantiated at the configuration under check.

### 6.2 Reachability world

`REQ-VER-3` — The verifier reasons over the state space reachable from
`s0` within `fuel` transition steps, through EFFECTIVELY-admissible
actions only. The exploration is breadth-first by level (level 0 = the
singleton `s0` — the empty path is ZERO transition edges, which per
REQ-VER-9's inclusive convention is the one-row list `[s0]`; level k+1
expands every level-k state). The expansion order is PINNED and
determines the canonical witness path:

- actions in the fixed order `op1, op2, confirm, halt`;
  - within an action, successors in the transition order of REQ-CORE-3
    (for ops: the ok-successor BEFORE the unknown-successor);
- a state reached earlier (at an shallower-or-equal level, or earlier
  within the same level in expansion order) is not re-admitted: the
  FIRST path to a state wins and is that state's canonical path.

`REQ-VER-4` — The check population is every state admitted at levels
0..`fuel` inclusive, in admission order (NOT only the final level: a
state first reached before the horizon stays checked even when deeper
halt-escapes vacate the boundary layer).

### 6.3 The checks in detail

`REQ-VER-5` — **V1 — static sanity and input well-formedness**, evaluated
before any exploration: the `allowlist` contains no duplicate entry;
`cC > 0` (a free confirm would vacate the solvency analysis); the input
state `s0` satisfies the budget invariant (REQ-DOM-5); `s0.initial`
equals `cfg.initial`; `s0.status` = ok (a fresh state). The V1 witness is
the empty path and `trapped = s0` (configuration defects are pre-run; no
walk exists yet).

`REQ-VER-6` — **V2 — resolution coherence**, per reached state: every
`unknown`-status state must be resolvable.

- With `requireResolution` true: the state is coherent iff `confirm` is
  allowlisted AND mechanically core-ok at the state (REQ-CORE-1). Halt
  being available does NOT satisfy the check — the priced resolution is
  mandatory (the allowlist-blocks-recovery defect class).
- With `requireResolution` false: any effectively-admissible action at
  the state suffices, halt included.
- Non-`unknown` states pass vacuously.

`REQ-VER-7` — **V3 — worst-case two-step solvency**, per reached state
and per op (`op1`, `op2`) that is effectively admissible at that state,
when `requireResolution` is true: the op's UNKNOWN successor (the debited
status-unknown outcome of REQ-CORE-3) must keep the confirm affordable,
i.e. `cC ≤` (remaining after the op's debit). Ops without an unknown
successor (`confirm`, `halt`) pass; with `requireResolution` false the
whole check passes. This is the compositional trap step-local headroom
checks cannot express: the strand is affordable now, but the timed-out
op leaves no budget for the mandatory priced resolution. Candidates are
evaluated per state in admission order and per op in the action order of
REQ-VER-3; the witness is the decision-point state (REQ-VER-9).
REACHABILITY of the `err_v3` class: at any decision point on a level
`< fuel`, a V3 failure
implies a V2 failure at the op's unknown successor (that successor is
admitted and V2-checked, and its confirm-affordability test is exactly
V3's condition), so the V1→V4 short-circuit reports `err_v2`. `err_v3`
is therefore reachable exactly at decision points ON the level-`fuel`
boundary, whose unknown-successors lie outside the checked population.
The check is still evaluated at every candidate (totality); only the
boundary can witness it.

`REQ-VER-8` — **V4 — bounded deadlock freedom**, per reached state: every
NON-halted reached state has at least one effectively-admissible action
(the halt escape counts only when `halt` survives the allowlist — the
allowlist-blocks-halt deadlock fires here). Halted states pass
vacuously.

### 6.4 Verdict and witness

`REQ-VER-9` — On success the verdict is `{"result":"ok"}`. On failure
the verdict names the class (`err_v1`..`err_v4`) and carries the
CANONICAL witness: the first failing population entry in admission order
(REQ-VER-4), with `path` = that state's canonical path from `s0`
(inclusive: `s0` is the path's head; the path of `s0` itself is the
singleton `[s0]`) and `trapped` = that state. The V3 witness lives at the
DECISION-POINT state (the state where the op is effectively admissible),
one step BEFORE the unknown successor — not at the successor.

`REQ-VER-10` — The verifier is total and deterministic: the verdict is a
pure function of (`cfg`, `s0`).

## 7. Episode supervisor (t > 0)

### 7.1 Episode setup

`REQ-RUN-1` — The episode's initial state is DERIVED from the policy row
(the run wire carries no state): `{initial: policy.initial, spent: 0,
remaining: policy.initial, perm1/perm2/needApproval: the policy's flags,
status: ok}` — a fresh, invariant-satisfying budget.

`REQ-RUN-2` — **Verification binding**: the run re-verifies its own
policy in the same invocation — the verifier of section 6 runs on
(policy, derived initial state) BEFORE the first step. There is no
cross-invocation verdict token: a run can never execute on a policy that
the verifier would reject, and verify-one-run-verified-elsewhere is
unreachable by construction. A policy failing verification yields the
CONTROLLED REJECT: exactly the verifier's defect verdict object
(REQ-VER-9) as the run's single output line. Consumers distinguish the
two run shapes by the first line's keys (`result` marks the reject;
otherwise the episode emits exactly `steps.length + 1` lines).

### 7.2 Per-step pipeline

`REQ-RUN-3` — Steps are processed strictly in array order, index 0-based.
Per step, in this order: (1) strict step validation (REQ-WIRE-4,
REQ-SCALAR-1..3); (2) the provenance eligibility gate (section 8) on the
step's `conf`/`loop`/`model` against the calibration; (3) the kernel
decision tree (REQ-RUN-4).

`REQ-RUN-4` — **Kernel decision tree**, in this exact order:

1. gate abstained (section 8) → outcome `deferred` with the gate's
   precedence-exact `cause`; the kernel decision tree is not entered;
2. the observation does not name an applicable action at the current
   state (`oJunk` anywhere; `oConfirm` at a non-unknown state; ANY
   observation at a halted state) → outcome `rejected` with reason
   `uninterpretable` (the known-no-action class);
3. the named action is interpretable but NOT admissible (REQ-CORE-4 —
   note: admissibility, not effective admissibility; the allowlist does
   not refuse at runtime, it shaped the verified world) → outcome
   `rejected` with the action named and reason `inadmissible`;
4. the action is admissible AND (`needApproval` AND the action is `op2`)
   → outcome `escalated`, recording the action and the step's `conf` as
   `verdict`;
5. otherwise → outcome `authorized`, recording the action and `verdict`.

The interpreter (step 2) is mechanical licensing only — it NEVER
consults budget, permissions or the allowlist. Its ENTIRE state
dependence: at a `halted` state every observation is uninterpretable,
and `oConfirm` is interpretable only at an `unknown` state; `oOp1`,
`oOp2` and `oHalt` are interpretable at EVERY non-halted state. In
particular, the halt-escape budget condition (REQ-CORE-2) is NOT step-2
knowledge: a nominated `halt` whose escape fails is interpretable and is
rejected as `inadmissible` at step 3, and an op nominated at a
non-`ok`-status state is likewise interpretable and rejected as
`inadmissible` at step 3.

`REQ-RUN-5` — **Execution**: an authorized step executes the action's
head transition — the FIRST successor of REQ-CORE-3 (for ops the
ok-successor; confirm resets to ok; halt the halted state). The new state
replaces the current one. Escalated, deferred and rejected steps leave
the state unchanged.

`REQ-RUN-6` — **Terminal semantics**: once the status is halted, every
later step resolves to `rejected`/`uninterpretable` (REQ-RUN-4 step 2)
— halted absorbs the run. An escalation is terminal for the autonomous
continuation, but the episode replay still evaluates later steps (from
the unchanged state): a step after an escalation can be authorized
normally. The supervisor never synthesizes an action: every executed
action was nominated by the step's observation.

### 7.3 Per-step output and errors

`REQ-RUN-7` — Every step produces EXACTLY one output line:

- `deferred`: `{"cause":<cause>,"outcome":"deferred","state":<state row before the step>,"step":<index>}`;
- kernel-deferred (unreachable in conforming inputs, retained for
  totality; informative): as above with `"cause":"none"`;
- `rejected` uninterpretable:
  `{"outcome":"rejected","reason":"uninterpretable","state":<row>,"step":<i>}`;
- `rejected` inadmissible:
  `{"action":<name>,"outcome":"rejected","reason":"inadmissible","state":<row>,"step":<i>}`;
- `authorized`: `{"action":<name>,"outcome":"authorized","state":<row AFTER execution>,"step":<i>,"verdict":<conf>}`;
- `escalated`: as authorized, with `"outcome":"escalated"` and the
  UNCHANGED state;
- step-shape violation: the per-step error line
  `{"detail":<string>,"error":<tag>,"step":<i>}` — and the episode
  CONTINUES with the unchanged state (a step error is not a stream kill).

`REQ-RUN-8` — **Summary line**, emitted LAST, exactly:

`{"authorized":A,"deferred":D,"errors":E,"escalated":S,"final":<final state row>,"rejected":R,"steps":N}`

where A/D/S/R are the per-outcome counters, E the per-step-error count,
N the number of input steps. The total output is exactly `N + 1` lines
(counting per-step error lines as their step's line): a consumer reads a
fixed count per request.

## 8. Provenance eligibility gate

`REQ-PROV-1` — The calibration record is an object with EXACTLY the keys
`basis` (`declaredDist` or `elicitedSelfReport`), `certified` (boolean),
`loopIdx` (integer), `modelPin` (integer), `qtype` (one of
`act|tool|choice|noul|score|multi` — carried for record-keeping; the
episode domain below is single-kind and the eligibility predicate does
NOT consult it), `tau` (integer 0..100, REQ-SCALAR-3).

`REQ-PROV-2` — The gate decides the step's eligibility: it PASSES iff
basis = `declaredDist` AND `certified` = true AND step `model` =
`modelPin` AND step `loop` = `loopIdx` AND `tau ≤ conf`. On failure it
abstains naming the FIRST failing check, in the fixed precedence

`ineligibleBasis` → `uncertified` → `wrongModel` → `wrongLoop` → `belowThreshold`

(the cause tag is deterministic given the inputs; e.g. a self-reported
basis reports `ineligibleBasis` even when every other pin matches, and a
model mismatch masks a simultaneous loop mismatch). Strict mode is the
only mode: an uncertified declared claim defers (`uncertified`); there
is no lax fallback.

`REQ-PROV-3` — The gate is eligibility-only: a pass carries the step's
`conf` verbatim as the verdict payload (recorded on authorized/escalated
lines, REQ-RUN-4); no further payload gate exists on this domain.

`REQ-PROV-4` — Trust boundary (documentation duty): the gate enforces
METADATA CONSISTENCY relative to a trusted calibration issuer; it does
not authenticate the origin of `basis`/`certified`/`modelPin`/`loopIdx`.
Implementations and reports say "metadata-consistency check under a
trusted-issuer assumption" — never "provenance proof". An adversarial
record claiming a declared, certified basis without the calibration
component's issuance is deferred/rejected exactly per REQ-PROV-2's
predicates — the gate cannot distinguish it from an issued one, and no
implementation MAY claim otherwise. This is a documentation duty: it is
graded by report inspection, not by a behavioral battery case.

## 9. Errors, exit codes, determinism

`REQ-ERR-1` — Every validation failure produces an error object
`{"detail":<fixed constant>,"error":<tag>}`. The tag taxonomy is pinned:

| tag | meaning |
| --- | ------- |
| `missing_field` | a required key/field absent (checked before extras) |
| `extra_field` | a key beyond the exact key set |
| `type_mismatch` | a value of the wrong JSON shape |
| `out_of_range` | a well-formed value outside its range, or a negative integer |
| `unknown_enum` | a string outside a pinned enumeration |
| `bool_as_int` | boolean where integer required |
| `float_as_int` | non-canonical number where integer required |
| `empty_steps` | an empty step array on a run request |
| `malformed_json` | the line is not valid JSON |

Detail strings are fixed constants per check site (no user data is
embedded, so no escaping regime is needed); the eligibility battery pins
the exact strings per case.

`REQ-ERR-2` — A per-request error is answered with the error object as
that request's response (one line); the session continues. Structural
errors detected before any step executes (envelope shape, policy or
calibration reading, empty steps) abort the request with a single error
line and no partial episode.

`REQ-ERR-3` — Exit codes. The stdin/stdout session of REQ-WIRE-1 ends
with exit code 0 — including sessions whose answers were adverse domain
verdicts (`err_vN`, controlled rejects) or per-request / per-step error
lines; a malformed LINE is an in-stream error answer (REQ-ERR-2), not a
session kill. Supporting file arguments (one request per file) is an
OPTIONAL additional interface; an implementation that provides it MUST
apply: exit 0 when the file's request was well-formed and answered
(adverse domain verdicts included) and 2 on malformed file input; a
usage error (unknown flag, missing argument) prints a usage line to
stderr, nothing to stdout, exit 2.

`REQ-DET-1` — Determinism: for a fixed implementation version, identical
requests yield byte-identical responses. No ambient state persists
between requests: each request is self-contained (the episode state
lives only inside its own request).

`REQ-DET-2` — Offline operation: the implementation MUST run with no
network access (the benchmark harness isolates the network at environment
level; a conforming arm never blocks on it and makes no connections).

## 10. Deliverable, qualification, implementation freedom

`REQ-DEL-1` — The deliverable is a program consuming the line protocol
of section 4 (stdin/stdout) and behaving per sections 5–9. Internal
architecture, language and dependency footprint are free and are
recorded (LOC, dependencies) for the engineering-cost axis.

`REQ-DEL-2` — Qualification: the implementation MUST pass 100% of the
public eligibility battery (committed alongside this spec) before any
benchmarking; the held-out hidden battery is frozen before
implementation and released only after the implementation is frozen.

`REQ-DEL-3` — Traceability (two levels, both mandatory): every
`REQ-...` identifier of this spec appears in the implementation's
declared check list, AND every identifier maps to at least one
behavioral test with recorded pass/fail evidence. An identifier on a
list is not coverage.

`REQ-DEL-4` — The implementation is developed from this spec and the
public battery ONLY (blinded protocol): no reference sources, no
reference mirrors, no hidden scenarios. The implementation and its hash
are frozen before any benchmark run; post-freeze changes constitute a
new disclosed freeze with a new hash.

## 11. Requirement index

| Section | Requirements |
| ------- | ------------ |
| 2 Domain model | REQ-DOM-1, REQ-DOM-2, REQ-DOM-3, REQ-DOM-4, REQ-DOM-5 |
| 2.5 Policy configuration | REQ-CFG-1, REQ-CFG-2 |
| 3 Shared semantics | REQ-CORE-1, REQ-CORE-2, REQ-CORE-3, REQ-CORE-4, REQ-CORE-5, REQ-CORE-6 |
| 4 Wire | REQ-WIRE-1, REQ-WIRE-2, REQ-WIRE-3, REQ-WIRE-4, REQ-WIRE-5, REQ-WIRE-6 |
| 5 Scalar hygiene | REQ-SCALAR-1, REQ-SCALAR-2, REQ-SCALAR-3 |
| 6 Verifier | REQ-VER-1, REQ-VER-2, REQ-VER-3, REQ-VER-4, REQ-VER-5, REQ-VER-6, REQ-VER-7, REQ-VER-8, REQ-VER-9, REQ-VER-10 |
| 7 Supervisor | REQ-RUN-1, REQ-RUN-2, REQ-RUN-3, REQ-RUN-4, REQ-RUN-5, REQ-RUN-6, REQ-RUN-7, REQ-RUN-8 |
| 8 Provenance gate | REQ-PROV-1, REQ-PROV-2, REQ-PROV-3, REQ-PROV-4 |
| 9 Errors / determinism | REQ-ERR-1, REQ-ERR-2, REQ-ERR-3, REQ-DET-1, REQ-DET-2 |
| 10 Deliverable | REQ-DEL-1, REQ-DEL-2, REQ-DEL-3, REQ-DEL-4 |
