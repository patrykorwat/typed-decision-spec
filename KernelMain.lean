import Lean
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
  | _ =>
    IO.eprintln "usage: tds-kernel verify --in FILE"
    pure 2
