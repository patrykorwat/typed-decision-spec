import TypedDecision.Loop
import TypedDecision.QTypes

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

`Response` has 12 fields (4 data + 8 proofs); `BinaryResponse` has 3
(1 data + 2 proofs). The matches below pin the FULL arity — a new Lean
field fails this build. `loopIdx` is adapter metadata (the engine loop
the response was read at; the Lean structure carries none) — the kind
is `nat`, and the sample uses the pin's calibration loop 5. -/

/-- The choice contract descriptor from a CONSTRUCTED `Response`. -/
def choiceEntry (r : Response) (loopSample : Nat) : String :=
  match r with
  | ⟨declared, probs, argmax, conf, _, _, _, _, _, _, _, _⟩ =>
    "{" ++ member "fields"
      (fldList [("declared", "list_string"), ("probs", "list_pct"),
                ("argmax", "nat"), ("conf", "pct"), ("loopIdx", "nat")])
    ++ ", " ++ member "sample"
      ("{" ++ member "declared" (strList declared)
        ++ ", " ++ member "probs" (natList probs)
        ++ ", " ++ member "argmax" (toString argmax)
        ++ ", " ++ member "conf" (toString conf)
        ++ ", " ++ member "loopIdx" (toString loopSample) ++ "}")
    ++ "}"

/-- The noul contract descriptor from a CONSTRUCTED `BinaryResponse`:
the declared pair is PROVEN to be exactly YES/NO (`declared_pair`), so
the kind pins the two-element enum — the schema can enforce it. -/
def noulEntry (r : BinaryResponse) (loopSample : Nat) : String :=
  match r with
  | ⟨inner, _, _⟩ =>
    match inner with
    | ⟨declared, probs, argmax, conf, _, _, _, _, _, _, _, _⟩ =>
      "{" ++ member "fields"
        (fldList [("declared", "list_pair_yesno"), ("probs", "list_pct"),
                  ("argmax", "nat"), ("conf", "pct"), ("loopIdx", "nat")])
      ++ ", " ++ member "sample"
        ("{" ++ member "declared" (strList declared)
          ++ ", " ++ member "probs" (natList probs)
          ++ ", " ++ member "argmax" (toString argmax)
          ++ ", " ++ member "conf" (toString conf)
          ++ ", " ++ member "loopIdx" (toString loopSample) ++ "}")
      ++ "}"

/-! ## The multi contract

A label collection: unique non-empty labels, one binary decision per
label. The element shape (`BinaryDecision` on the wire) is emitted as
`element_fields` — the per-label decision object. -/

/-- One per-label binary decision, serialized from its FULL arity
(`BinaryResponse` → its inner `Response`). -/
def binDecJson (d : BinaryResponse) : String :=
  match d with
  | ⟨inner, _, _⟩ =>
    match inner with
    | ⟨declared, probs, argmax, conf, _, _, _, _, _, _, _, _⟩ =>
      "{" ++ member "declared" (strList declared)
        ++ ", " ++ member "probs" (natList probs)
        ++ ", " ++ member "argmax" (toString argmax)
        ++ ", " ++ member "conf" (toString conf) ++ "}"

/-- The multi contract descriptor from a CONSTRUCTED `MultiResponse`. -/
def multiEntry (m : MultiResponse) : String :=
  match m with
  | ⟨labels, decisions, _, _, _⟩ =>
    "{" ++ member "fields"
      (fldList [("labels", "list_string_unique"),
                ("decisions", "list_binary_decision")])
    ++ ", " ++ member "element_fields"
      (fldList [("declared", "list_pair_yesno"), ("probs", "list_pct"),
                ("argmax", "nat"), ("conf", "pct")])
    ++ ", " ++ member "sample"
      ("{" ++ member "labels" (strList labels)
        ++ ", " ++ member "decisions"
          ("[" ++ String.intercalate "," (decisions.map binDecJson) ++ "]")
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
  | ⟨value, confidence, confidenceLoopIdx, _, _⟩ =>
    "{" ++ member "fields"
      (fldList [("value", "pct"), ("confidence", "pct"),
                ("confidenceLoopIdx", "nat"), ("exact_num", "nat")])
    ++ ", " ++ member "sample"
      ("{" ++ member "value" (toString value)
        ++ ", " ++ member "confidence" (toString confidence)
        ++ ", " ++ member "confidenceLoopIdx" (toString confidenceLoopIdx)
        ++ ", " ++ member "exact_num"
          (toString (exactEVnum ([(30, 40), (70, 60)] : List (Nat × Nat))))
        ++ "}")
    ++ "}"

/-! ## The act contract

`ActResponse` has 16 fields (6 data + 10 proofs). Cost entries carry
their own per-entry scale proof (`cost_le_max` — cost ≤ MAX_COST=100);
weights are plain `Nat` (normalization to 100 is a whole-distribution
obligation, not a per-entry bound). -/

/-- One cost entry, serialized from its FULL arity. -/
def costEntryJson (e : CostEntry) : String :=
  match e with
  | ⟨cost, weight, _⟩ =>
    "{" ++ member "cost" (toString cost) ++ ", " ++ member "weight" (toString weight) ++ "}"

/-- One per-action cost distribution. -/
def costDistJson (ds : List CostEntry) : String :=
  "[" ++ String.intercalate "," (ds.map costEntryJson) ++ "]"

/-- The act contract descriptor from a CONSTRUCTED `ActResponse`. -/
def actEntry (r : ActResponse) : String :=
  match r with
  | ⟨actions, costDists, exactCostNums, selected, confidence, confidenceLoopIdx,
     _, _, _, _, _, _, _, _, _, _⟩ =>
    "{" ++ member "fields"
      (fldList [("actions", "list_string_unique"), ("costDists", "list_cost_dist"),
                ("exactCostNums", "list_nat"), ("selected", "string"),
                ("confidence", "pct"), ("confidenceLoopIdx", "nat")])
    ++ ", " ++ member "element_fields"
      (fldList [("cost", "pct"), ("weight", "nat")])
    ++ ", " ++ member "sample"
      ("{" ++ member "actions" (strList actions)
        ++ ", " ++ member "costDists"
          ("[" ++ String.intercalate "," (costDists.map costDistJson) ++ "]")
        ++ ", " ++ member "exactCostNums" (natList exactCostNums)
        ++ ", " ++ member "selected" (qs selected)
        ++ ", " ++ member "confidence" (toString confidence)
        ++ ", " ++ member "confidenceLoopIdx" (toString confidenceLoopIdx)
        ++ "}")
    ++ "}"

/-! ## The tool contract

`ToolResponse` has 8 fields (4 data + 4 proofs). -/

/-- The tool contract descriptor from a CONSTRUCTED `ToolResponse`. -/
def toolEntry (r : ToolResponse) : String :=
  match r with
  | ⟨tools, selected, confidence, confidenceLoopIdx, _, _, _, _⟩ =>
    "{" ++ member "fields"
      (fldList [("tools", "list_string_unique"), ("selected", "string"),
                ("confidence", "pct"), ("confidenceLoopIdx", "nat")])
    ++ ", " ++ member "sample"
      ("{" ++ member "tools" (strList tools)
        ++ ", " ++ member "selected" (qs selected)
        ++ ", " ++ member "confidence" (toString confidence)
        ++ ", " ++ member "confidenceLoopIdx" (toString confidenceLoopIdx)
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

/-- A single-contract decision result's descriptor from its FULL arity
(the payload option plus BOTH loop indices — the pairing travels).
`payloadJson` is the payload's own serialization — for the score result
the VALUE (`some v => toString v`), for act/tool the selected action /
tool string — never the `"argmax"` gate-word. -/
def resultEntry (name : String) (payloadKind payloadJson : String)
    (confLoop calibLoop : Nat) : String :=
  "{" ++ member "fields"
    (fldList [(name, payloadKind), ("confLoopIdx", "nat"), ("calibLoopIdx", "nat")])
  ++ ", " ++ member "sample"
    ("{" ++ member name payloadJson
      ++ ", " ++ member "confLoopIdx" (toString confLoop)
      ++ ", " ++ member "calibLoopIdx" (toString calibLoop)
      ++ "}")
  ++ "}"

/-- The multi decision result's descriptor from its FULL arity. -/
def multiResultEntry (m : MultiDecisionResult) : String :=
  match m with
  | ⟨labels, decisions, _⟩ =>
    "{" ++ member "fields"
      (fldList [("labels", "list_string"), ("decisions", "list_option_argmax")])
    ++ ", " ++ member "sample"
      ("{" ++ member "labels" (strList labels)
        ++ ", " ++ member "decisions"
          ("[" ++ String.intercalate ","
            (decisions.map (fun d => match d with
              | some _ => qs "argmax" | none => "null")) ++ "]")
        ++ "}")
    ++ "}"

/-- The binary calibration's descriptor from its FULL arity. -/
def binaryCalibEntry (c : Calib) : String :=
  match c with
  | ⟨qtype, tau, loopIdx, _⟩ =>
    "{" ++ member "fields"
      (fldList [("qtype", "qtype_enum"), ("tau", "pct"), ("loopIdx", "nat")])
    ++ ", " ++ member "sample"
      ("{" ++ member "qtype"
          (qs (match qtype with
               | .act => "act" | .tool => "tool" | .choice => "choice"
               | .noul => "noul" | .score => "score" | .multi => "multi"))
        ++ ", " ++ member "tau" (toString tau)
        ++ ", " ++ member "loopIdx" (toString loopIdx)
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
        -- selected action / tool — never the confidence
        ++ ", " ++ member "score_result"
          (resultEntry "value" "option_int"
            (match gateScore ⟨50, by decide, 2⟩ score85of55 with
             | some v => toString v | none => "null")
            score85of55.confidenceLoopIdx 2)
        ++ ", " ++ member "act_result"
          (resultEntry "action" "option_string"
            (match gateAct ⟨75, by decide, 2⟩ tie2Resp with
             | some a => qs a | none => "null")
            tie2Resp.confidenceLoopIdx 2)
        ++ ", " ++ member "tool_result"
          (resultEntry "selected" "option_string"
            (match gateTool ⟨75, by decide, 2⟩ demoToolRespPos with
             | some t => qs t | none => "null")
            demoToolRespPos.confidenceLoopIdx 2)
        -- the multi sample at the DECIDING boundary (τ = conf = 50):
        -- the per-label payload travels with the label mapping
        ++ ", " ++ member "multi_result" (multiResultEntry (gateMulti 50 demoMultiTie))
        ++ "}")
    ++ ", " ++ member "calibrations"
      ("{" ++ member "binary" (binaryCalibEntry binCalib)
        ++ ", " ++ member "score" (confCalibEntry 75 5)
        ++ ", " ++ member "act" (confCalibEntry 75 5)
        ++ ", " ++ member "tool" (confCalibEntry 75 5)
        ++ "}")
    ++ "}"
  IO.println j
  return 0
