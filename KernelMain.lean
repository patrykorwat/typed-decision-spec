import Lean
import TypedDecision.Provenance
import TypedDecision.Supervise.Verify

/-!
# The native `tds-kernel` executable (#63 slice 2a, D-K-8/D-K-9/D-K-10)

The PROVED decision core (`TypedDecision.Supervise.Verify.verifyPolicy`)
behind a thin UNPROVEN shell: argv/file handling, JSON decode → kernel
structures, verdict → canonical JSON. Trust scope (D-K-11): the machine
checked theorems cover the decision core; this shell is covered by
differential conformance teeth (slice 3), not by theorems.

## Wire format (the frozen `ver_*` row schema; index-table conventions)

Request object with EXACTLY the keys `cfg` and `s0`; each is the
positional row the frozen `ver_*` vectors serialize:

* `cfg` (10 fields): `c1 c2 cC perm1 perm2 needApproval [allowlist]
  requireResolution initial fuel`; allowlist entries are action indices
  `op1=0 op2=1 confirm=2 halt=3`.
* `s0` (7 fields): `initial spent remaining perm1 perm2 needApproval
  status`; status `ok=0 unknown=1 halted=2`.

Response (canonical bytes, object keys in code-point order):
`{"result":"ok"}` or `{"path":[...],"result":"err_vN","trapped":{row}}`
— exactly the frozen `ver_*_result` / `ver_*_path` / `ver_*_trapped`
shapes, so the slice-3 differential reads them side by side.

## D-K-8 spike facts (Lean 4.36.0, probed, as-built)

`Lean.Json.num` is FLOAT-backed; `Json.getNat?` accepts canonical
integer literals (`7`) and rejects decimal form (`2.0`), negatives
(`-3`) and bools — matching the Python mirror's `type(x) is int`
strictness, where `2.0` is a float too. Tag mapping: decimal-form
number where a strict Nat is required → `float_as_int`; negative int →
`out_of_range` (the `Nat` field domain; negative ints are outside the
differential corpus — the frozen rows and the named negatives never
use one); `Bool` where a Nat is required → `bool_as_int` (distinct
constructor); any other shape → `type_mismatch`. The mirror's
allowlist/status index range checks are mirrored as `out_of_range`.

Exit codes (D-K-10): 0 = well-formed request answered (the domain
verdicts `ok`/`err_*` INCLUDED); 2 = malformed input / unnamed
condition (CLI misusage prints usage on stderr, nothing on stdout).
-/

open Lean TypedDecision

namespace KernelMain

/-- A shell-level validation failure: `tag` from the pinned taxonomy
(D-K-10) plus a FIXED detail string (constants only — no user data, so
the canonical emitter needs no string escaping anywhere). -/
structure JsonError where
  tag : String
  detail : String

/-! ## Strict scalar readers (the Python `type(x) is int` hygiene) -/

def rdNat (j : Json) (what : String) : Except JsonError Nat :=
  match j with
  | .num v =>
    match j.getNat? with
    | .ok n => pure n
    | .error _ =>
      if v < 0 then
        .error (JsonError.mk "out_of_range" ("negative int: " ++ what))
      else
        .error (JsonError.mk "float_as_int" ("float where int required: " ++ what))
  | .bool _ =>
    .error (JsonError.mk "bool_as_int" ("bool where int required: " ++ what))
  | _ =>
    .error (JsonError.mk "type_mismatch" ("non-number where int required: " ++ what))

def rdBool (j : Json) (what : String) : Except JsonError Bool :=
  match j with
  | .bool b => pure b
  | .num _ =>
    .error (JsonError.mk "type_mismatch" ("number where bool required: " ++ what))
  | _ =>
    .error (JsonError.mk "type_mismatch" ("non-bool where bool required: " ++ what))

/-! ## Row readers -/

def rdArr (j : Json) (n : Nat) (what : String) :
    Except JsonError (Array Json) :=
  match j with
  | .arr a =>
    if n == 0 || a.size == n then pure a
    else .error (JsonError.mk "type_mismatch"
            (what ++ " must have " ++ toString n ++ " fields, got "
              ++ toString a.size))
  | _ => .error (JsonError.mk "type_mismatch" (what ++ " must be an array"))

def elem (a : Array Json) (i : Nat) (what : String) :
    Except JsonError Json :=
  match a[i]? with
  | some x => pure x
  | none => .error (JsonError.mk "missing_field" ("missing " ++ what))

/-- action index → constructor; the caller bounds-checks. -/
def actOfIdx : Nat → AgentAction
  | 0 => .op1 | 1 => .op2 | 2 => .confirm | _ => .halt

def statusOfIdx : Nat → Except JsonError OpStatus
  | 0 => pure .ok | 1 => pure .unknown | 2 => pure .halted
  | _ => .error (JsonError.mk "out_of_range" "status index out of range")

def rdCfg (j : Json) : Except JsonError PolicyConfig := do
  let a ← rdArr j 10 "cfg"
  let c1 ← rdNat (← elem a 0 "cfg.c1") "cfg.c1"
  let c2 ← rdNat (← elem a 1 "cfg.c2") "cfg.c2"
  let cC ← rdNat (← elem a 2 "cfg.cC") "cfg.cC"
  let p1 ← rdBool (← elem a 3 "cfg.perm1") "cfg.perm1"
  let p2 ← rdBool (← elem a 4 "cfg.perm2") "cfg.perm2"
  let na ← rdBool (← elem a 5 "cfg.needApproval") "cfg.needApproval"
  let alA ← rdArr (← elem a 6 "cfg.allowlist") 0 "cfg.allowlist"
  let al ← alA.mapM fun x => do
    let i ← rdNat x "cfg.allowlist[.]"
    if i < 4 then pure (actOfIdx i)
    else .error (JsonError.mk "out_of_range" "allowlist index out of range")
  let rr ← rdBool (← elem a 7 "cfg.requireResolution") "cfg.requireResolution"
  let ini ← rdNat (← elem a 8 "cfg.initial") "cfg.initial"
  let fuel ← rdNat (← elem a 9 "cfg.fuel") "cfg.fuel"
  pure { c1 := c1, c2 := c2, cC := cC, perm1 := p1, perm2 := p2,
         needApproval := na, allowlist := al.toList,
         requireResolution := rr, initial := ini, fuel := fuel }

def rdState (j : Json) : Except JsonError AgentState := do
  let a ← rdArr j 7 "s0"
  let ini ← rdNat (← elem a 0 "s0.initial") "s0.initial"
  let spent ← rdNat (← elem a 1 "s0.spent") "s0.spent"
  let rem ← rdNat (← elem a 2 "s0.remaining") "s0.remaining"
  let p1 ← rdBool (← elem a 3 "s0.perm1") "s0.perm1"
  let p2 ← rdBool (← elem a 4 "s0.perm2") "s0.perm2"
  let na ← rdBool (← elem a 5 "s0.needApproval") "s0.needApproval"
  let st ← statusOfIdx (← rdNat (← elem a 6 "s0.status") "s0.status")
  pure ⟨ini, spent, rem, p1, p2, na, st⟩

/-- The request envelope: object with EXACTLY the keys `cfg` and `s0`
(extra fields rejected — fail-closed, D-K-9; missing first, then
extra, so a one-key object never masquerades as carrying extras). -/
def valRoot (j : Json) : Except JsonError (PolicyConfig × AgentState) :=
  match j with
  | .obj m =>
    if !(m.contains "cfg" && m.contains "s0") then
      .error (JsonError.mk "missing_field" "request needs cfg and s0")
    else if !(Std.TreeMap.Raw.size m == 2) then
      .error (JsonError.mk "extra_field" "request allows only cfg and s0")
    else do
      let cfg ← rdCfg (m.getD "cfg" Json.null)
      let s0 ← rdState (m.getD "s0" Json.null)
      pure (cfg, s0)
  | _ => .error (JsonError.mk "type_mismatch" "request must be a JSON object")

/-! ## Canonical serializers (D-K-9: object keys in code-point order,
integers plain decimal, booleans lowercase, `,`/`:` no whitespace; the
emitted domain is ASCII identifiers + decimal digits — the v1 corpus,
so no string escaping is reachable). -/

def boolS : Bool → String | true => "true" | false => "false"

def statusIdx : OpStatus → Nat
  | .ok => 0 | .unknown => 1 | .halted => 2

def stateRow (s : AgentState) : String :=
  "[" ++ toString s.initial ++ "," ++ toString s.spent ++ ","
    ++ toString s.remaining ++ "," ++ boolS s.perm1 ++ ","
    ++ boolS s.perm2 ++ "," ++ boolS s.needApproval ++ ","
    ++ toString (statusIdx s.status) ++ "]"

def rowsOf : List AgentState → String
  | [] => "[]"
  | s :: ss =>
    "[" ++ stateRow s
      ++ List.foldl (fun acc t => acc ++ "," ++ stateRow t) "" ss
      ++ "]"

def defectS : VerifyDefect → String
  | .v1 => "v1" | .v2 => "v2" | .v3 => "v3" | .v4 => "v4"

/-- The verdict in the frozen `ver_*` shape; err keys sort
`path < result < trapped`. -/
def resJson : VerifyResult → String
  | .ok => "{\"result\":\"ok\"}"
  | .err w =>
    "{\"path\":" ++ rowsOf w.path
      ++ ",\"result\":\"err_" ++ defectS w.defect ++ "\""
      ++ ",\"trapped\":" ++ stateRow w.trapped ++ "}"

def errJson (e : JsonError) : String :=
  "{\"detail\":\"" ++ e.detail ++ "\",\"error\":\"" ++ e.tag ++ "\"}"

/-- The full shell pipeline for one `verify` request. -/
def runVerify (j : Json) : Except JsonError String := do
  let (cfg, s0) ← valRoot j
  pure (resJson (verifyPolicy cfg s0))

/-! ## Run path (D-K-10): provenance-gated agent episode replay

Envelope: object with EXACTLY the keys `calib`, `policy`, `steps`.
`policy` is the SAME 10-field positional row as `verify`'s `cfg` (the
`ver_*` wire convention; the design note's "PolicyConfig object" is
realized as that row). `calib`: object with EXACTLY `basis` `certified`
`loopIdx` `modelPin` `qtype` `tau`; `tau > 100` is `out_of_range` (the
proof field `tau_le_100`, mirrored at the shell). `steps`: non-empty
array of step objects with EXACTLY `conf` `loop` `model` `obs`; `obs` in
`oOp1 oOp2 oConfirm oHalt oJunk` (`unknown_enum`), `conf` strict int
≤ 100 (`out_of_range` above — the `Pct` invariant).

The episode's initial state is DERIVED from the policy (the wire carries
no `s0`): `{initial := policy.initial, spent := 0, remaining :=
policy.initial, flags := policy's, status := ok}` — a fresh, invariant-
satisfying budget.

Verification binding (amended #63): `run` RE-VERIFIES the policy in the
same invocation — `verifyPolicy` on `(policy, the derived s0)` — before
the first step; there is no cross-invocation verdict token, so
verify-one-run-another is unreachable by construction. A policy that
fails verification yields the CONTROLLED REJECT: exactly the frozen
`verify` verdict object (`{"path":...,"result":"err_vN","trapped":...}`)
as the run's single output line — the run IS verify-then-execute on the
identical canonical configuration, and the reject carries the verify
witness. A consumer disambiguates the two run shapes by the first line's
keys (`result` = reject; otherwise exactly `steps.length + 1` lines).

Per step, in this order: strict step validation → `gateProvenance` →
verdict → `agentKernel`:

* gate `defer c` → verdict `none`; the step line is `deferred` with the
  precedence-exact `cause` (the kernel's deferred arm is definitionally
  this outcome for `v = none`, so the kernel is not re-entered);
* gate `decide` → verdict `some conf` — the RUN-PATH COMPOSITION, pinned
  here and in the slice-3 mirror: the per-contract payload record of the
  agent kernel is the response's own confidence (`gateProvenance` is
  eligibility-only; there is no further payload gate on this domain).
  `authorized` EXECUTES (`agentExecStep` — debit conservation is the
  proved `agentExecStep_invariant`); `escalated` is terminal for the
  autonomous continuation but the replay still evaluates later steps
  from the unchanged current state; `deferred`/`rejected` leave the
  state unchanged.

Output: ONE line per step (outcome or per-step error) + the episode
summary line LAST — exactly `steps.length + 1` lines, so a stdio caller
in lockstep reads that fixed count. A per-step shape violation emits a
named-error line for that step and the episode CONTINUES (D-K-10: a step
error is not a stream kill); envelope-level failures are a single error
and exit 2 in file mode. The kernel-deferred-with-a-verdict arm of the
match is unreachable (`agentKernel` defers only on `none`) but total; it
emits `cause:"none"` and never occurs in the differential corpus. -/

/-- The per-step input after strict validation. -/
def RunStepIn := AgentObs × Nat × Nat × Nat

def obsOfName : String → Except JsonError AgentObs
  | "oOp1" => pure .oOp1 | "oOp2" => pure .oOp2
  | "oConfirm" => pure .oConfirm | "oHalt" => pure .oHalt
  | "oJunk" => pure .oJunk
  | _ => .error (JsonError.mk "unknown_enum"
          "obs must be oOp1|oOp2|oConfirm|oHalt|oJunk")

def actionS : AgentAction → String
  | .op1 => "op1" | .op2 => "op2" | .confirm => "confirm" | .halt => "halt"

def causeS : ProvenanceCause → String
  | .ineligibleBasis => "ineligibleBasis"
  | .uncertified => "uncertified"
  | .wrongModel => "wrongModel"
  | .wrongLoop => "wrongLoop"
  | .belowThreshold => "belowThreshold"

def qtypeOfName : String → Except JsonError QType
  | "act" => pure .act | "tool" => pure .tool | "choice" => pure .choice
  | "noul" => pure .noul | "score" => pure .score | "multi" => pure .multi
  | _ => .error (JsonError.mk "unknown_enum"
          "qtype must be act|tool|choice|noul|score|multi")

def basisOfName : String → Except JsonError ConfidenceBasis
  | "declaredDist" => pure .declaredDist
  | "elicitedSelfReport" => pure .elicitedSelfReport
  | _ => .error (JsonError.mk "unknown_enum"
          "basis must be declaredDist|elicitedSelfReport")

def objOf (j : Json) (what : String) :
    Except JsonError (Std.TreeMap.Raw String Json) :=
  match j with
  | .obj m => pure m
  | _ => .error (JsonError.mk "type_mismatch" (what ++ " must be a JSON object"))

/-- Object shape guard: the key set is EXACTLY `ks` (which must be sorted
and duplicate-free); missing checked before extra, as in `valRoot`. -/
def exactKeys (m : Std.TreeMap.Raw String Json) (ks : List String)
    (what : String) : Except JsonError Unit := do
  if !(ks.all m.contains) then
    .error (JsonError.mk "missing_field"
      (what ++ " needs " ++ String.intercalate " " ks))
  else if !(Std.TreeMap.Raw.size m == ks.length) then
    .error (JsonError.mk "extra_field"
      (what ++ " allows only " ++ String.intercalate " " ks))

def rdStr (j : Json) (what : String) : Except JsonError String :=
  match j with
  | .str s => pure s
  | _ => .error (JsonError.mk "type_mismatch" ("string required: " ++ what))

def rdCalib (j : Json) : Except JsonError ProvenanceCalib := do
  let m ← objOf j "calib"
  exactKeys m ["basis", "certified", "loopIdx", "modelPin", "qtype", "tau"] "calib"
  let q ← qtypeOfName (← rdStr (m.getD "qtype" Json.null) "calib.qtype")
  let b ← basisOfName (← rdStr (m.getD "basis" Json.null) "calib.basis")
  let cert ← rdBool (m.getD "certified" Json.null) "calib.certified"
  let tau ← rdNat (m.getD "tau" Json.null) "calib.tau"
  let li ← rdNat (m.getD "loopIdx" Json.null) "calib.loopIdx"
  let mp ← rdNat (m.getD "modelPin" Json.null) "calib.modelPin"
  if h : tau ≤ 100 then
    pure { qtype := q, tau := tau, loopIdx := li, modelPin := mp,
           basis := b, certified := cert, tau_le_100 := h }
  else
    .error (JsonError.mk "out_of_range" "calib.tau above 100")

def rdStep (j : Json) : Except JsonError RunStepIn := do
  let m ← objOf j "step"
  exactKeys m ["conf", "loop", "model", "obs"] "step"
  let o ← obsOfName (← rdStr (m.getD "obs" Json.null) "step.obs")
  let conf ← rdNat (m.getD "conf" Json.null) "step.conf"
  if conf ≤ 100 then
    let lp ← rdNat (m.getD "loop" Json.null) "step.loop"
    let md ← rdNat (m.getD "model" Json.null) "step.model"
    pure (o, conf, lp, md)
  else
    .error (JsonError.mk "out_of_range" "step.conf above 100")

/-- The run envelope: policy + calib + RAW step payloads (per-step shape
errors are step lines, so the steps stay unvalidated here). -/
def valRun (j : Json) :
    Except JsonError (PolicyConfig × ProvenanceCalib × Array Json) := do
  let m ← objOf j "request"
  exactKeys m ["calib", "policy", "steps"] "request"
  let cfg ← rdCfg (m.getD "policy" Json.null)
  let calib ← rdCalib (m.getD "calib" Json.null)
  match m.getD "steps" Json.null with
  | .arr a =>
    if a.size == 0 then
      .error (JsonError.mk "empty_steps" "steps must be non-empty")
    else pure (cfg, calib, a)
  | _ => .error (JsonError.mk "type_mismatch" "steps must be an array")

/-- Episode accumulator: the current state, the four outcome counters,
the per-step-error count, and the lines so far (consed, reversed at the
end). -/
structure RunAcc where
  state : AgentState
  au : Nat
  de : Nat
  re : Nat
  es : Nat
  er : Nat
  lines : List String

/-- One step of the replay: line emission + accumulator update. -/
def runStep (i : Nat) (calib : ProvenanceCalib) (acc : RunAcc) (j : Json) : RunAcc :=
  match rdStep j with
  | .error e =>
    { acc with er := acc.er + 1
               lines := ("{\"detail\":\"" ++ e.detail ++ "\",\"error\":\"" ++ e.tag
                   ++ "\",\"step\":" ++ toString i ++ "}") :: acc.lines }
  | .ok (o, conf, lp, md) =>
    let s := acc.state
    match gateProvenance calib conf lp md with
    | .defer c =>
      let l := "{\"cause\":\"" ++ causeS c ++ "\",\"outcome\":\"deferred\",\"state\":"
        ++ stateRow s ++ ",\"step\":" ++ toString i ++ "}"
      { acc with de := acc.de + 1, lines := l :: acc.lines }
    | .decide =>
      match agentKernel s o (some conf) with
      | .authorized x =>
        let s' := agentExecStep s x
        let l := "{\"action\":\"" ++ actionS x.action
          ++ "\",\"outcome\":\"authorized\",\"state\":" ++ stateRow s'
          ++ ",\"step\":" ++ toString i
          ++ ",\"verdict\":" ++ toString conf ++ "}"
        { acc with state := s', au := acc.au + 1, lines := l :: acc.lines }
      | .deferred =>
        let l := "{\"cause\":\"none\",\"outcome\":\"deferred\",\"state\":"
          ++ stateRow s ++ ",\"step\":" ++ toString i ++ "}"
        { acc with de := acc.de + 1, lines := l :: acc.lines }
      | .rejected aa =>
        let l := match aa with
          | none => "{\"outcome\":\"rejected\",\"reason\":\"uninterpretable\",\"state\":"
                ++ stateRow s ++ ",\"step\":" ++ toString i ++ "}"
          | some a => "{\"action\":\"" ++ actionS a
                ++ "\",\"outcome\":\"rejected\",\"reason\":\"inadmissible\",\"state\":"
                ++ stateRow s ++ ",\"step\":" ++ toString i ++ "}"
        { acc with re := acc.re + 1, lines := l :: acc.lines }
      | .escalated x =>
        let l := "{\"action\":\"" ++ actionS x.action
          ++ "\",\"outcome\":\"escalated\",\"state\":" ++ stateRow s
          ++ ",\"step\":" ++ toString i
          ++ ",\"verdict\":" ++ toString conf ++ "}"
        { acc with es := acc.es + 1, lines := l :: acc.lines }

/-- The full shell pipeline for one `run` request: the episode lines plus
the summary line (keys in code-point order:
authorized < deferred < errors < escalated < final < rejected < steps). -/
def runOut (j : Json) : Except JsonError String := do
  let (cfg, calib, stepsJ) ← valRun j
  let s0 : AgentState :=
    ⟨cfg.initial, 0, cfg.initial, cfg.perm1, cfg.perm2, cfg.needApproval, .ok⟩
  match verifyPolicy cfg s0 with
  | .err w => pure (resJson (.err w))
  | .ok => do
  let steps := stepsJ.toList
  let acc := (steps.zip (List.range steps.length)).foldl
    (fun acc p => runStep p.2 calib acc p.1)
    { state := s0, au := 0, de := 0, re := 0, es := 0, er := 0, lines := [] }
  let summary := "{\"authorized\":" ++ toString acc.au
    ++ ",\"deferred\":" ++ toString acc.de
    ++ ",\"errors\":" ++ toString acc.er
    ++ ",\"escalated\":" ++ toString acc.es
    ++ ",\"final\":" ++ stateRow acc.state
    ++ ",\"rejected\":" ++ toString acc.re
    ++ ",\"steps\":" ++ toString steps.length ++ "}"
  pure (String.intercalate "\n" acc.lines.reverse ++ "\n" ++ summary)

/-! ## `--stdio` (D-K-10): line protocol

One JSON request per stdin line, the response block per stdout line, in
lockstep — a `verify` answer is one line, a `run` answer is exactly
`steps.length + 1` lines (per-step lines, summary last) when the policy
verifies, or the SINGLE verify-verdict line when the embedded re-verify
rejects (see the run-path binding above; the first line's `result` key
disambiguates). A malformed
line yields a named-error line and the stream continues; blank lines are
skipped; EOF ends cleanly with exit 0. The request flavor is dispatched
by key set (`cfg` → verify, `policy` → run; the envelopes are disjoint),
so the stdio envelopes are byte-identical to the file-mode ones. -/

/-- Whitespace strip for stdin lines (core-only: no `String.trim` in
4.36's env) — leading/trailing whitespace dropped via List round-trip. -/
def trimS (s : String) : String :=
  String.ofList
    ((s.toList.dropWhile Char.isWhitespace).reverse.dropWhile
      Char.isWhitespace).reverse

partial def stdioLoop (inS outS : IO.FS.Stream) : IO UInt32 := do
  let l ← inS.getLine
  if l.isEmpty then
    pure 0
  else do
    let t := trimS l
    unless t.isEmpty do
      match Json.parse t with
      | .error _ =>
        outS.putStrLn (errJson (JsonError.mk "malformed_json"
          "line is not valid JSON"))
        outS.flush
      | .ok j =>
        let resp :=
          match j with
          | .obj m =>
            if m.contains "cfg" then runVerify j
            else if m.contains "policy" then runOut j
            else .error (JsonError.mk "missing_field"
                   "request needs cfg (verify) or policy (run)")
          | _ => .error (JsonError.mk "type_mismatch"
                   "request must be a JSON object")
        match resp with
        | .ok s => outS.putStrLn s
        | .error e => outS.putStrLn (errJson e)
        -- D-K-10 lockstep: a piped stdout is block-buffered, so the
        -- response block must be flushed per request or a persistent
        -- consumer waiting on the stream sees nothing until EOF
        -- (observed on the pipe: the answer arrived only at exit).
        outS.flush
    stdioLoop inS outS

end KernelMain

/-- The exe entry point — TOP-LEVEL on purpose: the Lake/lean runtime
`main` dispatch (`lean_run_main`) binds the module's top-level `main`;
a namespace-qualified `KernelMain.main` is not picked up (observed:
the wrapper fell through to another registered main). Mirrors the
`ExportVectors.lean` convention. -/
def main (args : List String) : IO UInt32 := do
  match args with
  | ["verify", "--in", path] =>
    let src ← IO.FS.readFile path
    match Json.parse src with
    | .error _ =>
      IO.println (KernelMain.errJson (KernelMain.JsonError.mk "malformed_json"
                         "request is not valid JSON"))
      pure 2
    | .ok j =>
      match KernelMain.runVerify j with
      | .ok out => IO.println out; pure 0
      | .error e => IO.println (KernelMain.errJson e); pure 2
  | ["run", "--in", path] =>
    let src ← IO.FS.readFile path
    match Json.parse src with
    | .error _ =>
      IO.println (KernelMain.errJson (KernelMain.JsonError.mk "malformed_json"
                         "request is not valid JSON"))
      pure 2
    | .ok j =>
      match KernelMain.runOut j with
      | .ok out => IO.println out; pure 0
      | .error e => IO.println (KernelMain.errJson e); pure 2
  | ["--stdio"] =>
    let inS ← IO.getStdin
    let outS ← IO.getStdout
    KernelMain.stdioLoop inS outS
  | _ =>
    IO.eprintln "usage: tds-kernel verify --in FILE | run --in FILE | --stdio"
    pure 2
