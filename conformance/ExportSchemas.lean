import TypedDecision.Loop
import TypedDecision.QTypes
import TypedDecision.Supervise.Wire
import TypedDecision.Supervise.Enforce

/-!
# Contract-schema export (issue #30: Lean as the single source)

For every contract of the `ResponseFor` family (plus the gate results
and calibrations the production adapter speaks) this exporter emits a
STRUCTURAL descriptor: the field list `[name, kind]` and a sample
object serialized from a CONSTRUCTED demo response.

Single-source discipline: every descriptor is produced by a FULL-ARITY
anonymous-constructor match over the contract's own structure — adding,
removing or reordering a Lean field breaks this build, so the schema
cannot drift from the spec silently. The sample values are the demo
objects' own projections (`tieResponse`, `noulResponseOf`, ...), never
hand-transcribed numbers.

The `kind` vocabulary is interpreted (deterministically) by
`conformance/gen_schema.py` into JSON Schema + TypeScript; the exporter
itself knows nothing about JSON Schema — it only states, in Lean, what
each field IS (`pct` = a `Pct`, i.e. an integer on the [0,100] scale
bounded by a proof carried on the structure; `list_string_unique` =
a `Nodup`, non-empty list whose distinctness is a constructor
obligation; and so on).

Usage (from the repo root):
  lake env lean --run conformance/ExportSchemas.lean

Prints one JSON object on stdout.
-/

open TypedDecision QTypes

/-- A JSON string literal (with quotes). -/
def qs (s : String) : String := "\"" ++ s ++ "\""

/-- A JSON array of string literals. -/
def strList (l : List String) : String :=
  "[" ++ String.intercalate "," (l.map qs) ++ "]"

/-- A JSON array of naturals. -/
def natList (l : List Nat) : String :=
  "[" ++ String.intercalate "," (l.map toString) ++ "]"

/-- One `[name, kind]` field descriptor. -/
def fld (name kind : String) : String := "[" ++ qs name ++ "," ++ qs kind ++ "]"

/-- The field-descriptor list for a contract. -/
def fldList (fs : List (String × String)) : String :=
  "[" ++ String.intercalate "," (fs.map (fun p => fld p.1 p.2)) ++ "]"

/-- A `"key": value` member with an already-serialized value. -/
def member (k v : String) : String := qs k ++ ": " ++ v

/-! ## The shared `Response` core (choice) and the `noul` binary wrapper

The matches below are NAMED-FIELD structure patterns covering EVERY
field (proofs as `_`): a field RENAME breaks the build, a REORDER
cannot misbind (names, not positions), and omitting a field is a
compile error — the schema cannot drift from the structure silently.
`loopIdx` is adapter metadata (the engine loop the response was read
at; the Lean structure carries none) — the kind is `nat`, and the
sample uses the pin's calibration loop 5. -/

/-- The choice contract descriptor from a CONSTRUCTED `Response`. -/
def choiceEntry (r : Response) (loopSample : Nat) : String :=
  match r with
  | { declared := d, probs := ps, argmax := am, conf := cf, k_ge_2 := _,
      declared_nodup := _, len_declared := _, conf_is_top := _,
      argmax_mem := _, argmax_is_max := _, probs_le_100 := _, sum_100 := _ } =>
    "{" ++ member "fields"
      (fldList [("declared", "declared_options"), ("probs", "probs_dist"),
                ("argmax", "nat"), ("conf", "pct"), ("loopIdx", "nat")])
    ++ ", " ++ member "sample"
      ("{" ++ member "declared" (strList d)
        ++ ", " ++ member "probs" (natList ps)
        ++ ", " ++ member "argmax" (toString am)
        ++ ", " ++ member "conf" (toString cf)
        ++ ", " ++ member "loopIdx" (toString loopSample) ++ "}")
    ++ "}"

/-- The noul contract descriptor from a CONSTRUCTED `BinaryResponse`:
the declared pair is PROVEN to be exactly the YES/NO pair in this order
(`declared_pair` — a `const`, not a free enum), so the schema enforces
the exact pair. -/
def noulEntry (r : BinaryResponse) (loopSample : Nat) : String :=
  match r with
  | { response := inner, declared_len_2 := _, declared_pair := _ } =>
    match inner with
    | { declared := d, probs := ps, argmax := am, conf := cf, k_ge_2 := _,
        declared_nodup := _, len_declared := _, conf_is_top := _,
        argmax_mem := _, argmax_is_max := _, probs_le_100 := _, sum_100 := _ } =>
      "{" ++ member "fields"
        (fldList [("declared", "list_pair_yesno"), ("probs", "probs_dist"),
                  ("argmax", "nat"), ("conf", "pct"), ("loopIdx", "nat")])
      ++ ", " ++ member "sample"
        ("{" ++ member "declared" (strList d)
          ++ ", " ++ member "probs" (natList ps)
          ++ ", " ++ member "argmax" (toString am)
          ++ ", " ++ member "conf" (toString cf)
          ++ ", " ++ member "loopIdx" (toString loopSample) ++ "}")
      ++ "}"

/-! ## The multi contract

A label collection: unique non-empty labels, one binary decision per
label. The element shape (`BinaryDecision` on the wire) is emitted as
`element_fields` — the per-label decision object. -/

/-- One per-label binary decision, serialized from its NAMED-FIELD
full pattern (`BinaryResponse` → its inner `Response`). -/
def binDecJson (d : BinaryResponse) : String :=
  match d with
  | { response := inner, declared_len_2 := _, declared_pair := _ } =>
    match inner with
    | { declared := d2, probs := ps, argmax := am, conf := cf, k_ge_2 := _,
        declared_nodup := _, len_declared := _, conf_is_top := _,
        argmax_mem := _, argmax_is_max := _, probs_le_100 := _, sum_100 := _ } =>
      "{" ++ member "declared" (strList d2)
        ++ ", " ++ member "probs" (natList ps)
        ++ ", " ++ member "argmax" (toString am)
        ++ ", " ++ member "conf" (toString cf) ++ "}"

/-- The multi contract descriptor from a CONSTRUCTED `MultiResponse`. -/
def multiEntry (m : MultiResponse) : String :=
  match m with
  | { labels := ls, decisions := ds, len_match := _,
      labels_nodup := _, labels_nonempty := _ } =>
    "{" ++ member "fields"
      (fldList [("labels", "list_string_unique"),
                ("decisions", "list_binary_decision")])
    ++ ", " ++ member "element_fields"
      (fldList [("declared", "list_pair_yesno"), ("probs", "probs_dist"),
                ("argmax", "nat"), ("conf", "pct")])
    ++ ", " ++ member "sample"
      ("{" ++ member "labels" (strList ls)
        ++ ", " ++ member "decisions"
          ("[" ++ String.intercalate "," (ds.map binDecJson) ++ "]")
        ++ "}")
    ++ "}"

/-! ## The score contract

`ScoreResponse` has 5 fields (3 data + 2 proofs). `exact_num` is the
adapter's COMPUTED exact numerator (`exactEVnum`, EV = num / 100) —
it is not a Lean structure field; the sample computes it from the demo
distribution via the named `exactEVnum` (never a literal). -/

/-- The score contract descriptor from a CONSTRUCTED `ScoreResponse`. -/
def scoreEntry (r : ScoreResponse) : String :=
  match r with
  | { value := v, confidence := c, confidenceLoopIdx := li,
      value_le_100 := _, conf_le_100 := _ } =>
    "{" ++ member "fields"
      (fldList [("value", "pct"), ("confidence", "pct"),
                ("confidenceLoopIdx", "nat"), ("exact_num", "nat")])
    ++ ", " ++ member "sample"
      ("{" ++ member "value" (toString v)
        ++ ", " ++ member "confidence" (toString c)
        ++ ", " ++ member "confidenceLoopIdx" (toString li)
        ++ ", " ++ member "exact_num"
          (toString (exactEVnum ([(30, 40), (70, 60)] : List (Nat × Nat))))
        ++ "}")
    ++ "}"

/-! ## The act contract

`ActResponse` has 16 fields (6 data + 10 proofs). Cost entries carry
their own per-entry scale proof (`cost_le_max` — cost ≤ MAX_COST=100);
weights are plain `Nat` (normalization to 100 is a whole-distribution
obligation, not a per-entry bound). -/

/-- One cost entry on the WIRE: the Python mirror travels a
`[cost, weight]` PAIR (the `CostEntry` structure's two fields in
declaration order), not an object — the schema mirrors the wire. -/
def costEntryJson (e : CostEntry) : String :=
  match e with
  | { cost := c, weight := w, cost_le_max := _ } =>
    "[" ++ toString c ++ "," ++ toString w ++ "]"

/-- One per-action cost distribution. -/
def costDistJson (ds : List CostEntry) : String :=
  "[" ++ String.intercalate "," (ds.map costEntryJson) ++ "]"

/-- The act contract descriptor from a CONSTRUCTED `ActResponse`. -/
def actEntry (r : ActResponse) : String :=
  match r with
  | { actions := as, costDists := cds, exactCostNums := nums, selected := sel,
      confidence := c, confidenceLoopIdx := li, actions_nodup := _,
      actions_nonempty := _, len_match := _, nums_match := _,
      nums_eq_map := _, dists_normalized := _, sel_min := _,
      sel_first := _, sel_mem := _, conf_le_100 := _ } =>
    "{" ++ member "fields"
      (fldList [("actions", "list_string_unique"), ("costDists", "list_cost_dist"),
                ("exactCostNums", "list_cost_nums"), ("selected", "string"),
                ("confidence", "pct"), ("confidenceLoopIdx", "nat")])
    ++ ", " ++ member "element_fields"
      (fldList [("cost_entry", "cost_entry")])
    ++ ", " ++ member "sample"
      ("{" ++ member "actions" (strList as)
        ++ ", " ++ member "costDists"
          ("[" ++ String.intercalate "," (cds.map costDistJson) ++ "]")
        ++ ", " ++ member "exactCostNums" (natList nums)
        ++ ", " ++ member "selected" (qs sel)
        ++ ", " ++ member "confidence" (toString c)
        ++ ", " ++ member "confidenceLoopIdx" (toString li)
        ++ "}")
    ++ "}"

/-! ## The tool contract

`ToolResponse` has 8 fields (4 data + 4 proofs). -/

/-- The tool contract descriptor from a CONSTRUCTED `ToolResponse`. -/
def toolEntry (r : ToolResponse) : String :=
  match r with
  | { tools := ts, selected := sel, confidence := c, confidenceLoopIdx := li,
      tools_nodup := _, tools_nonempty := _, sel_mem := _, conf_le_100 := _ } =>
    "{" ++ member "fields"
      (fldList [("tools", "list_string_unique"), ("selected", "string"),
                ("confidence", "pct"), ("confidenceLoopIdx", "nat")])
    ++ ", " ++ member "sample"
      ("{" ++ member "tools" (strList ts)
        ++ ", " ++ member "selected" (qs sel)
        ++ ", " ++ member "confidence" (toString c)
        ++ ", " ++ member "confidenceLoopIdx" (toString li)
        ++ "}")
    ++ "}"

/-! ## Gate results and calibrations

The wire shapes the Python mirror produces/consumes: a binary gate
decision (`"argmax" | "none"`), the three single-contract decision
results (payload option + BOTH loop indices), the multi decision
result (the label–decision mapping travels with the result), and the
four calibration objects. The QType enum comes from the `inductive`. -/

def qtypeList : List String := ["act", "tool", "choice", "noul", "score", "multi"]

/-- A binary gate decision's descriptor (the shared `Decision` wire). -/
def binaryGateEntry : String :=
  "{" ++ member "fields" (fldList [("decision", "option_argmax")]) ++ "}"

/-- A single-contract decision result's descriptor from its NAMED-FIELD
full pattern (the payload option plus BOTH loop indices — the pairing
travels). TWO computed samples: `sample` (the gate DECIDES at an honest
call site — the payload is the value / action / tool, never the
confidence) and `abstain_sample` (the same gate DEFERS — a null
payload), so both union branches are exercised by real gate output. -/
def resultEntry (name : String) (payloadKind decided abstain : String)
    (confLoop calibLoop : Nat) : String :=
  "{" ++ member "fields"
    (fldList [(name, payloadKind), ("confLoopIdx", "nat"), ("calibLoopIdx", "nat")])
  ++ ", " ++ member "sample"
    ("{" ++ member name decided
      ++ ", " ++ member "confLoopIdx" (toString confLoop)
      ++ ", " ++ member "calibLoopIdx" (toString calibLoop)
      ++ "}")
  ++ ", " ++ member "abstain_sample"
    ("{" ++ member name abstain
      ++ ", " ++ member "confLoopIdx" (toString confLoop)
      ++ ", " ++ member "calibLoopIdx" (toString calibLoop)
      ++ "}")
  ++ "}"

/-- The multi decision result's descriptor from its NAMED-FIELD full
pattern, with a deciding and an abstaining computed sample. -/
def multiResultEntry (mDecided mAbstain : MultiDecisionResult) : String :=
  match mDecided with
  | { labels := ls, decisions := ds, len_match := _ } =>
    "{" ++ member "fields"
      (fldList [("labels", "list_string"), ("decisions", "list_option_argmax")])
    ++ ", " ++ member "sample"
      ("{" ++ member "labels" (strList ls)
        ++ ", " ++ member "decisions"
          ("[" ++ String.intercalate ","
            (ds.map (fun d => match d with
              | some _ => qs "argmax" | none => "null")) ++ "]")
        ++ "}")
    ++ ", " ++ member "abstain_sample"
      (match mAbstain with
       | { labels := ls2, decisions := ds2, len_match := _ } =>
         "{" ++ member "labels" (strList ls2)
           ++ ", " ++ member "decisions"
             ("[" ++ String.intercalate ","
               (ds2.map (fun d => match d with
                 | some _ => qs "argmax" | none => "null")) ++ "]")
           ++ "}")
    ++ "}"

/-- The binary calibration's descriptor from its NAMED-FIELD full
pattern. -/
def binaryCalibEntry (c : Calib) : String :=
  match c with
  | { qtype := qt, τ := tau, loopIdx := li, certified := _ } =>
    "{" ++ member "fields"
      (fldList [("qtype", "qtype_enum"), ("tau", "pct"), ("loopIdx", "nat")])
    ++ ", " ++ member "sample"
      ("{" ++ member "qtype"
          (qs (match qt with
               | .act => "act" | .tool => "tool" | .choice => "choice"
               | .noul => "noul" | .score => "score" | .multi => "multi"))
        ++ ", " ++ member "tau" (toString tau)
        ++ ", " ++ member "loopIdx" (toString li)
        ++ "}")
    ++ "}"

/-- A confidence-threshold calibration's descriptor from its FULL arity
(`ScoreCalib` / `ActCalib` / `ToolCalib` share the shape: τ ≤ 100 plus
the loop it was fitted at — τ is a CONFIDENCE threshold, never a cost). -/
def confCalibEntry (tau loopIdx : Nat) : String :=
  "{" ++ member "fields"
    (fldList [("tau", "pct"), ("loopIdx", "nat")])
  ++ ", " ++ member "sample"
    ("{" ++ member "tau" (toString tau)
      ++ ", " ++ member "loopIdx" (toString loopIdx) ++ "}")
  ++ "}"

/-! ## The supervisory layer (#34 step 2; D-S5/D-S6 of the #33 design note)

The index-table wire encoding is pinned by a FULL-ARITY NAMED-FIELD
match over `SystemWire` (Wire.lean) — a field rename or removal breaks
this build. The sample is the CONSTRUCTED `demoWire` serialization: the
same computations the frozen `sup_*` keys carry. The verdict shape
follows the `BinaryGateDecision` object-wrapper precedent (the frozen
`saf_gated_*` keys carry the BARE payload; the def wraps it in the
`action` field), with samples COMPUTED by real `gateLoop` call sites
(the frozen `saf_gated_*` shape — deciding at the boundary, deferring
below τ; the payload of a decided verdict is the base interpretation
`gated_on_decided`, an abstention defers to null). The exec shapes
follow the `CostEntry` non-object precedent: the SHAPE lives in the
generator, the CONTENT here is computed from the SAME demo runs as the
frozen `exec_*` keys (`boundedRun` / `runTrace`, zero literals). -/

/-- One `Option Nat` cell as raw JSON (an index or `null`). -/
def optNatJson (c : Option Nat) : String :=
  match c with | some v => toString v | none => "null"

/-- A JSON array of booleans. -/
def boolList (l : List Bool) : String :=
  "[" ++ String.intercalate "," (l.map toString) ++ "]"

/-- The `SupervisorySystem` descriptor from a FULL-ARITY NAMED-FIELD
match over `SystemWire`; the sample serializes the wire's own tables. -/
def systemWireEntry (w : SystemWire) : String :=
  match w with
  | { states := st, actions := ac, observations := ob, proposals := pr,
      admissible := ad, invariant := inv, transition := tr,
      interpret := it, safe := sf } =>
    "{" ++ member "fields"
      (fldList [("states", "vocab"), ("actions", "vocab"),
                ("observations", "vocab"), ("proposals", "index_lists"),
                ("admissible", "bool_matrix"), ("invariant", "bool_vector"),
                ("transition", "successor_lists"),
                ("interpret", "option_index_matrix"),
                ("safe", "bool_matrix")])
    ++ ", " ++ member "sample"
      ("{" ++ member "states" (strList st)
        ++ ", " ++ member "actions" (strList ac)
        ++ ", " ++ member "observations" (strList ob)
        ++ ", " ++ member "proposals"
          ("[" ++ String.intercalate "," (pr.map natList) ++ "]")
        ++ ", " ++ member "admissible"
          ("[" ++ String.intercalate "," (ad.map boolList) ++ "]")
        ++ ", " ++ member "invariant" (boolList inv)
        ++ ", " ++ member "transition"
          ("[" ++ String.intercalate ","
            (tr.map (fun row =>
              "[" ++ String.intercalate "," (row.map natList) ++ "]")) ++ "]")
        ++ ", " ++ member "interpret"
          ("[" ++ String.intercalate ","
            (it.map (fun row =>
              "[" ++ String.intercalate "," (row.map optNatJson) ++ "]")) ++ "]")
        ++ ", " ++ member "safe"
          ("[" ++ String.intercalate "," (sf.map boolList) ++ "]")
        ++ "}")
    ++ "}"

/-- The `SupervisedVerdict` descriptor (the gated-interpret verdict
wrapper): the payload of each sample is COMPUTED by `gatedInterpret`
from the gate decision passed in — the deciding and abstaining cases
come from real `gateLoop` call sites in `main`. -/
def verdictEntry (decided abstain : Decision) : String :=
  "{" ++ member "fields" (fldList [("action", "option_action_index")])
  ++ ", " ++ member "sample"
    ("{" ++ member "action"
      (match gatedInterpret demoSystem SysState.ready (SysObs.oDeploy, decided) with
       | some a => toString (supActionIdx a) | none => "null") ++ "}")
  ++ ", " ++ member "abstain_sample"
    ("{" ++ member "action"
      (match gatedInterpret demoSystem SysState.ready (SysObs.oDeploy, abstain) with
       | some a => toString (supActionIdx a) | none => "null") ++ "}")
  ++ "}"

/-- One bounded-run step on the WIRE: the four-field `[stateIndex,
executed, deferred, rejected]` record (the `enfPair` encoding of a
`boundedRun` result — the frozen `exec_*_run` keys, A6-D7 schema). -/
def runStepJson (r : SafeRunResult demoSystem) : String :=
  "[" ++ toString (supStateIdx r.state) ++ "," ++ toString r.executed
    ++ "," ++ toString r.deferred ++ "," ++ toString r.rejected ++ "]"

/-- The `BoundedRunStep` descriptor: a non-object def (the `CostEntry`
precedent — shape in the generator), with the samples computed from the
same demo runs as the frozen `exec_recovery_run` / `exec_retry_run`. -/
def runStepEntry (recovery retry : SafeRunResult demoSystem) : String :=
  "{" ++ member "kind" (qs "run_step_record")
  ++ ", " ++ member "samples"
    ("[" ++ runStepJson recovery ++ ", " ++ runStepJson retry ++ "]")
  ++ "}"

/-- The `BoundedRunTrace` descriptor: a bare array of state indices
(the frozen `exec_runtrace`), sampled from the same demo run as the
frozen key (`runTrace`, start state included). -/
def runTraceEntry (tr : List SysState) : String :=
  "{" ++ member "kind" (qs "state_index_list")
  ++ ", " ++ member "samples"
    ("[" ++ natList (tr.map supStateIdx) ++ "]")
  ++ "}"

def main (_args : List String) : IO UInt32 := do
  -- the constructed demo responses (each a contract's own canonical
  -- demo object — the same witnesses `ResponseFor_inhabited` uses)
  let choice := QTypes.tieResponse
  let noul := noulResponseOf 70 (le100_70)
  let multi := demoMultiTie
  let score := score85of55
  let act := tie2Resp
  let tool := demoToolResp
  -- the demo calibrations (τ = the pin's operating point 75, loop 5)
  let binCalib : Calib := ⟨QType.choice, 75, 5, by decide⟩
  -- the SUPERVISED VERDICT call sites (the frozen `saf_gated_*` shape):
  -- a DECIDING gate at the boundary (τ = the response's OWN confidence —
  -- the tie demo's conf 50) and an ABSTAINING gate below it (τ = 51);
  -- the wrapped payload (`verdictEntry`) is computed by `gatedInterpret`
  -- either way, so the samples carry the same values the frozen keys do
  let lr5 : LoopResponse := ⟨QType.choice, 5, QTypes.tieResponse⟩
  let verdictDecided : Decision := gateLoop ⟨QType.choice, 50, 5, by decide⟩ lr5
  let verdictAbstain : Decision := gateLoop ⟨QType.choice, 51, 5, by decide⟩ lr5
  -- the EXEC shapes' demo runs: the SAME `boundedRun` / `runTrace` call
  -- sites the frozen `exec_*` keys export (the UNIFIED enforced path:
  -- boundedRun consumes `enforce` + the REAL `demoGate` over the
  -- proposal-bound demo schedules — recovery licenses rollback from
  -- failed; the retry defers — deploy is not licensed there)
  let runRecovery : SafeRunResult demoSystem :=
    boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
      demoRollbackSched 1
  let runRetry : SafeRunResult demoSystem :=
    boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
      demoDeploySched 1
  let runTrace2 :=
    runTrace demoSystem demoSafetyChecker demoGate SysState.failed
      demoRollbackSched 2
  let j :=
    "{" ++ member "source" (qs "conformance/ExportSchemas.lean")
    ++ ", " ++ member "note"
      (qs "field lists from FULL-ARITY constructor matches over CONSTRUCTED demo responses; kinds interpreted by gen_schema.py")
    ++ ", " ++ member "qtype_enum" (strList qtypeList)
    ++ ", " ++ member "contracts"
      ("{" ++ member "choice" (choiceEntry choice 5)
        ++ ", " ++ member "noul" (noulEntry noul 5)
        ++ ", " ++ member "multi" (multiEntry multi)
        ++ ", " ++ member "score" (scoreEntry score)
        ++ ", " ++ member "act" (actEntry act)
        ++ ", " ++ member "tool" (toolEntry tool)
        ++ "}")
    ++ ", " ++ member "results"
      ("{" ++ member "binary_gate" binaryGateEntry
        -- the demo results at HONEST call sites (loop match, conf >= tau)
        -- with the option payloads COMPUTED by the gates: the score
        -- result's payload is the VALUE (85), act/tool carry the
        -- selected action / tool — never the confidence; each result
        -- also carries an ABSTAINING sample computed by the same gate
        -- (wrong loop / below tau → null), so both union branches are
        -- exercised by real gate output
        ++ ", " ++ member "score_result"
          (resultEntry "value" "option_value"
            (match gateScore ⟨50, by decide, 2⟩ score85of55 with
             | some v => toString v | none => "null")
            -- the ABSTAINING case: the calibration bound to loop 5 does
            -- not apply to a confidence from loop 2 (wrong loop)
            (match gateScore ⟨50, by decide, 5⟩ score85of55 with
             | some v => toString v | none => "null")
            score85of55.confidenceLoopIdx 2)
        ++ ", " ++ member "act_result"
          (resultEntry "action" "option_string"
            (match gateAct ⟨75, by decide, 2⟩ tie2Resp with
             | some a => qs a | none => "null")
            -- ABSTAIN: wrong loop (calibration at 5, confidence at 2)
            (match gateAct ⟨75, by decide, 5⟩ tie2Resp with
             | some a => qs a | none => "null")
            tie2Resp.confidenceLoopIdx 2)
        ++ ", " ++ member "tool_result"
          (resultEntry "selected" "option_string"
            (match gateTool ⟨75, by decide, 2⟩ demoToolRespPos with
             | some t => qs t | none => "null")
            -- ABSTAIN: wrong loop (calibration at 5, confidence at 2)
            (match gateTool ⟨75, by decide, 5⟩ demoToolRespPos with
             | some t => qs t | none => "null")
            demoToolRespPos.confidenceLoopIdx 2)
        -- the multi samples: DECIDING at the boundary (τ = conf = 50)
        -- and ABSTAINING above it (τ = 75 > conf 50)
        ++ ", " ++ member "multi_result"
          (multiResultEntry (gateMulti 50 demoMultiTie) (gateMulti 75 demoMultiTie))
        ++ "}")
    ++ ", " ++ member "calibrations"
      ("{" ++ member "binary" (binaryCalibEntry binCalib)
        ++ ", " ++ member "score" (confCalibEntry 75 5)
        ++ ", " ++ member "act" (confCalibEntry 75 5)
        ++ ", " ++ member "tool" (confCalibEntry 75 5)
        ++ "}")
    -- the SUPERVISORY defs (#34): the wire encoding, the verdict wrapper
    -- and the exec shapes — all samples COMPUTED (see the section note)
    ++ ", " ++ member "supervisory"
      ("{" ++ member "supervisory_system" (systemWireEntry demoWire)
        ++ ", " ++ member "supervised_verdict"
          (verdictEntry verdictDecided verdictAbstain)
        ++ ", " ++ member "bounded_run_step" (runStepEntry runRecovery runRetry)
        ++ ", " ++ member "bounded_run_trace" (runTraceEntry runTrace2)
        ++ "}")
    ++ "}"
  IO.println j
  return 0
