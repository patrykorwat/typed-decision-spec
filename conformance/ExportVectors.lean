import TypedDecision.Loop
import TypedDecision.QTypes
import TypedDecision.Provenance
import TypedDecision.Supervise.Domain
import TypedDecision.Supervise.Safety
import TypedDecision.Supervise.Exec
import TypedDecision.Supervise.Enforce
import TypedDecision.Supervise.Agent
import TypedDecision.Supervise.Verify
import TypedDecision.Supervise.Wire

open TypedDecision QTypes

/-!
# Executable conformance export (the formal half of the bridge)

Computes the Tier-1 expected values FROM the spec's definitions —
`runBin` (not a re-derived map), `isHard` via its Decidable instance
(not a duplicated formula), the shared `gateP` predicate, and the
pinned `spec_T` (a CLI T different from spec_T is REJECTED, so the
frozen budget cannot drift silently).

v1.3 additions (review round 9): the FULL response distributions
(`probs_trace`, per loop, from the constructed `Response` — by
`binResponseOf_probs` these ARE `binProbsOf`), the four exported
`gateCalib` cases, the `gateOptCalib none` case, and the
`LoopResponse` wrong-loop case (the index travels with the response).

Usage (from the repo root):
  lake env lean --run conformance/ExportVectors.lean A B M W R H0 TAU

The readout is per-loop: read t h = (W*h + R*t) % 100 — the loop index
participates, so misassigned heads are detectable (P1-4).

Prints one JSON object on stdout.
-/

open TypedDecision

def parseNat (s : String) : Nat := s.toNat!

/-! ## Supervisory-domain export

The name/index serializers live in `TypedDecision/Supervise/Wire.lean`
(#34 step 1: single source, with the faithfulness facts); the frozen
tables pin the Lean side, so a vocab reorder breaks conformance loudly. -/

/-- Serialize a `Decision` (`Option Nat`) the way the Python mirror
speaks: `"argmax"` for `some _`, `"none"` for `none`. -/
def decStr (d : Decision) : String :=
  match d with | some _ => "argmax" | none => "none"

def main (args : List String) : IO UInt32 := do
  match args with
  | [a, b, m, w, r, h0, tau] =>
    let A := parseNat a
    let B := parseNat b
    let M := parseNat m
    let W := parseNat w
    let R := parseNat r
    let H0 := parseNat h0
    let TAU := parseNat tau
    -- the CLI carries no T: the spec's spec_T is the single source
    let F : Nat → Nat := fun h => (A * h + B) % M
    let rd : Nat → Nat → Pct := fun t h => (W * h + R * t) % 100
    -- bounded by construction: x % 100 ≤ 99 < 100
    have hmod : ∀ x : Nat, x % 100 ≤ 100 := fun x => Nat.le_of_lt (Nat.mod_lt x (by omega))
    let read : Readout := ⟨rd, fun t h => hmod (W * h + R * t)⟩
    -- budgets 1..T, straight from `runBin`
    let trace := runBin F read H0 spec_T
    -- the reinjected counterengine, same tokens = h0
    let reinj := reinjectedRun F H0 rd H0 spec_T
    -- eval boundary (isHard, K = 2) on the DEFINITION, and the shared
    -- gate predicate at TAU
    let hard := trace.map (fun c => decide (isHard 2 c))
    let gates := trace.map (fun c => if gateP TAU c then "argmax" else "none")
    -- the FULL per-loop distributions, from the constructed Response
    -- (by binResponseOf_probs these equal binProbsOf at the loop's own
    -- readout — the trace and the export cannot disagree)
    let probs := (List.range spec_T).map
      (fun i => (binResponse read F H0 (i + 1)).probs)
    -- the exported calibration cases. τ₀ = the pin's calibration
    -- threshold; τ₁ = τ₀ - 1; τ₂ = conf(8) - 1. calib₃ (loop 3) covers
    -- applicability; calib₅ (loop 5) and calib_d (loop 3) cover the
    -- DECIDING path and the wrong-loop regression at a threshold that
    -- would decide were the index ignored.
    let tau0 := min TAU 100
    have hcert0 : tau0 ≤ 100 := Nat.min_le_right TAU 100
    let tau1 := min (TAU - 1) 100
    have hcert1 : tau1 ≤ 100 := Nat.min_le_right (TAU - 1) 100
    let conf8 := binConf read F H0 8
    let tau2 := min (conf8 - 1) 100
    have hcert2 : tau2 ≤ 100 := Nat.min_le_right (conf8 - 1) 100
    let calib3 : Calib := ⟨QType.choice, tau0, 3, hcert0⟩
    let calib5 : Calib := ⟨QType.choice, tau1, 5, hcert1⟩
    let calibD : Calib := ⟨QType.choice, tau2, 3, hcert2⟩
    let resp3 := binResponse read F H0 3
    let resp5 := binResponse read F H0 5
    let resp8 := binResponse read F H0 8
    -- cases: [own-loop per τ₀, wrong loop per τ₀, wrong QType, no calib,
    --         own-loop DECIDING (τ₁ at loop 5), wrong loop, τ₂ WOULD decide]
    let gc1 := decStr (gateCalib calib3 QType.choice 3 resp3)
    let gc2 := decStr (gateCalib calib3 QType.choice 8 resp8)
    let gc3 := decStr (gateCalib calib3 QType.act 3 resp3)
    let gc4 := decStr (gateOptCalib none QType.choice 3 resp3)
    let gc5 := decStr (gateCalib calib5 QType.choice 5 resp5)
    let gc6 := decStr (gateCalib calibD QType.choice 8 resp8)
    let gcCases := toString (List.map (fun s => "\"" ++ s ++ "\"") [gc1, gc2, gc3, gc4, gc5, gc6])
    -- the LoopResponse case: the index comes from the RESPONSE (loop 8),
    -- and the threshold is the index-ISOLATING one (conf8 - 1): a gateLoop
    -- that ignored lr.loopIdx would return argmax here — wrong_loop_structural
    let lr8 : LoopResponse := binLoopResponse read F H0 8 QType.choice
    let lrCase := decStr (gateLoop calibD lr8)
    -- the MULTI collection: 3 labels with DIFFERENT per-label distributions
    -- (label i's decision is noulResponseOf at the loop-(i+1) readout —
    -- confs 68/84/64 at loops 1/2/3 ⇒ mixed gating at τ₀: none/argmax/none)
    let mk (da db dc : BinaryResponse) : MultiResponse :=
      { labels := ["alpha", "beta", "gamma"], decisions := [da, db, dc],
        len_match := rfl, labels_nodup := by decide, labels_nonempty := by decide }
    let d1 := noulResponseOf (rd 1 (iter F 1 H0)) (hmod _)
    let d2 := noulResponseOf (rd 2 (iter F 2 H0)) (hmod _)
    let d3 := noulResponseOf (rd 3 (iter F 3 H0)) (hmod _)
    let m0 := mk d1 d2 d3
    -- update label 2 (index 1) with the loop-4 readout: others unchanged
    -- (the CANONICAL constructor multiSet; the index proof: the labels of
    -- the collection ARE the literal list, `decide` closes 1 < 3)
    let d4 := noulResponseOf (rd 4 (iter F 4 H0)) (hmod _)
    let mU := multiSet m0 d4 ⟨1, by
      have h : (mk d1 d2 d3).labels = ["alpha", "beta", "gamma"] := rfl
      rw [h]; decide⟩
    let mConfs := (m0.decisions.map (fun d => d.response.conf)).toString
    let mProbs := (m0.decisions.map (fun d => d.response.probs)).toString
    let mGates := ((gateMulti TAU m0).decisions.map
      (fun d => match d with | some _ => "\"argmax\"" | none => "\"none\"")).toString
    let mGatesU := ((gateMulti TAU mU).decisions.map
      (fun d => match d with | some _ => "\"argmax\"" | none => "\"none\"")).toString
    let mLabelsU := (["alpha", "beta", "gamma"].map (fun s => "\"" ++ s ++ "\"")).toString
    -- the ACT responses, CONSTRUCTED via actOfDists (the caller must
    -- discharge hnorm/hmin/hfirst — the tie-break is a PROVED obligation,
    -- not prose); confidences carry the readout's own ≤100 proof (hmod)
    let actResp := actOfDists ["deploy", "rollback", "wait"] demoDists "deploy"
      (rd 5 (iter F 5 H0)) 5 (by decide) (by decide) (by decide)
      demoNorm demoSel_min3 demoSel_first3 (by simp) (hmod _)
    let actRespPos := actOfDists ["deploy", "rollback", "wait"] demoDists "deploy"
      (rd 2 (iter F 2 H0)) 2 (by decide) (by decide) (by decide)
      demoNorm demoSel_min3 demoSel_first3 (by simp) (hmod _)
    let actRespTie := actOfDists ["rollback", "wait"] tieDists "rollback"
      (rd 2 (iter F 2 H0)) 2 (by decide) (by decide) (by decide)
      demoTieNorm demoTieMin demoTieFirst (by simp) (hmod _)
    -- the SCALE BOUNDARY response: confidence AT 100 (constructed, the
    -- readout never reaches it) for the τ = 100 gate case
    let actRespBnd := actOfDists ["deploy", "rollback", "wait"] demoDists "deploy"
      100 2 (by decide) (by decide) (by decide)
      demoNorm demoSel_min3 demoSel_first3 (by simp) (by decide)
    -- List String toString drops the quotes; re-add them for valid JSON
    let gatesQ := toString (gates.map (fun s => "\"" ++ s ++ "\""))
    let labelsQ := toString (["alpha", "beta", "gamma"].map (fun s => "\"" ++ s ++ "\""))
    -- SAFETY-layer (A3) calibrations and serializers, needed by the
    -- export keys below: τ_dec = conf(5) (the boundary that decides at
    -- its own loop), τ_above = conf(5)+1 (genuinely below), calibD
    -- (loop 3, conf(8)-1) against the loop-8 response (the τ-isolating
    -- wrong-loop case), and the no-record case.
    let lr5 : LoopResponse := binLoopResponse read F H0 5 QType.choice
    let conf5 := binConf read F H0 5
    -- τ_dec = conf(5) via min (the boundary that decides at its own
    -- loop), τ_above = conf(5)+1 via min (genuinely above conf → defer);
    -- both certs mirror the existing τ₂ pattern (Nat.min_le_*)
    let tauDec := min conf5 100
    have hcertDec : tauDec ≤ 100 := Nat.min_le_right conf5 100
    let tauAbove := min (conf5 + 1) 100
    have hcertAbove : tauAbove ≤ 100 := Nat.min_le_right (conf5 + 1) 100
    let calibDec : Calib := ⟨QType.choice, tauDec, 5, hcertDec⟩
    let calibAbove : Calib := ⟨QType.choice, tauAbove, 5, hcertAbove⟩
    let gi (v : Decision) : String :=
      match gatedInterpret demoSystem SysState.ready (SysObs.oDeploy, v) with
      | some a => toString (supActionIdx a)
      | none => "null"
    -- the EXECUTION layer (A6): the runs go through the UNIFIED enforced
    -- path — boundedRun consumes `enforce` and the REAL `demoGate` (the
    -- pinned A5 calibration, Enforce.lean) over the PROPOSAL-BOUND demo
    -- schedules — every value COMPUTED through the Exec-module
    -- definitions, zero literals
    let runRecovery : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoRollbackSched 1
    let runRetry : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoDeploySched 1
    let runHold : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker demoGate SysState.ready
        demoHoldSched 5
    let runDefer : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoDeploySched 5
    -- the RECOVERY POLICY (A6-D6): the one-step run on the POLICY
    -- schedule (demoPolicySched, Enforce.lean) under the REAL demoGate —
    -- and its twin under the ALWAYS-ABSTAINING gate (the discriminator:
    -- a deferral there is caused by the GATE, not the state)
    let runPolicy : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoPolicySched 1
    let runPolicyDefer : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker demoGateNone SysState.failed
        demoPolicySched 1
    -- judge P2-4 (closure round): the MULTI-STEP policy run (budget 2) —
    -- step 1 recovers, step 2 is enforcement-preserved at the invariant
    -- state (the executable face of demo_policy_terminates_bounded)
    let runPolicyBudget2 : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker demoGate SysState.failed
        demoPolicySched 2
    -- judge P2-6 (closure round): the CHECKER-rejection discriminator —
    -- the REAL gate still decides, a checker declining the recovery
    -- rollback REJECTS the nomination (state held, rejected = 1)
    let runRejectChk : SafeRunResult demoSystem :=
      boundedRun demoSystem demoRejectRollbackChk demoGate SysState.failed
        demoPolicySched 1
    let runTrace2 :=
      runTrace demoSystem demoSafetyChecker demoGate SysState.failed
        demoRollbackSched 2
    let execPair (r : SysState × Nat) : String :=
      "[" ++ toString (supStateIdx r.1) ++ "," ++ toString r.2 ++ "]"
    let optAct (o : Option SysAction) : String :=
      match o with | some a => toString (supActionIdx a) | none => "null"
    -- the ENFORCEMENT layer (A5): outcomes COMPUTED through the
    -- Enforce-module definitions (enforce / enforceGated / safeRun /
    -- demoSafetyChecker), zero literals. The gate verdicts are the REAL
    -- gateLoop on the pinned calibrations above (calibDec: tau = conf(5),
    -- the boundary that decides; calibAbove: conf(5)+1, genuinely
    -- excludes). Exported vocabulary pinned in
    -- docs/supervisory-enforcement-design.md (E7): outcome tags
    -- "authorized" / "deferred" / "rejected" + an action field populated
    -- on authorized and rejected, null on deferred.
    let vDec : Decision := gateLoop calibDec lr5
    let vAbove : Decision := gateLoop calibAbove lr5
    -- the single-step outcomes go through enforceGated with the REAL
    -- gateLoop composed in front (the pinned loop-5 calibrations)
    let gateDec : SysObs → Decision := fun _ => gateLoop calibDec lr5
    let gateAbove : SysObs → Decision := fun _ => gateLoop calibAbove lr5
    let enfDeploy := enforceGated demoSystem demoSafetyChecker gateDec
      SysState.ready SysObs.oDeploy
    let enfHold := enforceGated demoSystem demoSafetyChecker gateDec
      SysState.ready SysObs.oHold
    let enfJunk := enforceGated demoSystem demoSafetyChecker gateDec
      SysState.ready SysObs.oJunk
    let enfDefer := enforceGated demoSystem demoSafetyChecker gateAbove
      SysState.ready SysObs.oDeploy
    -- the state-CHANGING safe step: rollback from `failed` (licensed,
    -- safe, authorized — and the step really moves the state)
    let enfRecovery := enforceGated demoSystem demoSafetyChecker gateDec
      SysState.failed SysObs.oRollback
    let pickHead : SysState := pick demoSystem SysState.ready SysAction.deploy
    let runEnfDeploy : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker (fun _ => gateLoop calibDec lr5)
        SysState.ready demoDeploySched 3
    let runEnfHold : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker gateDec
        SysState.ready demoHoldSched 3
    -- the MIXED schedule: rejected, authorized, deferred — all three
    -- safeRunCons arms AND the step-indexing in ONE run (the Enforce
    -- module's own proposal-bound demoMixedSched)
    let runEnfMixed : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker gateDec
        SysState.ready demoMixedSched 3
    -- the ALL-DEFER run: the abstaining gate holds the state at scale
    let runEnfDeferAll : SafeRunResult demoSystem :=
      boundedRun demoSystem demoSafetyChecker gateAbove
        SysState.ready demoDeploySched 3
    let enfOut (s : SysState) (o : SupervisedOutcome demoSystem s) : String :=
      match o with
      | .authorized _ => "\"authorized\""
      | .deferred => "\"deferred\""
      | .rejected _ => "\"rejected\""
    let enfAct (s : SysState) (o : SupervisedOutcome demoSystem s) : String :=
      match o with
      | .authorized x => "\"" ++ supAName x.action ++ "\""
      | .deferred => "null"
      | .rejected a => "\"" ++ supAName a ++ "\""
    let enfPair (r : SafeRunResult demoSystem) : String :=
      "[" ++ toString (supStateIdx r.state) ++ "," ++ toString r.executed
        ++ "," ++ toString r.deferred ++ "," ++ toString r.rejected ++ "]"
    let optVerdict (v : Decision) : String :=
      match v with | some n => toString n | none => "null"
    -- the single-step executor result of an authorized outcome (the
    -- state-CHANGING recovery step discriminates a no-op execStep)
    let enfStep (s : SysState) (o : SupervisedOutcome demoSystem s) : String :=
      match o with
      | .authorized x => execPair (execStep demoSystem s x)
      | _ => "null"
    -- the AGENT demonstrator (#50): the pinned budgeted-agent scenario,
    -- every value COMPUTED through the Agent-module definitions
    -- (agentKernel / agentRun / agentInterpret / agentAdmissibleB /
    -- agentTransition / agentInvariantB / agentHaltAdmissibleB /
    -- agentCost), zero literals — the states are the named agS* defs,
    -- the gate verdicts the REAL gateLoop on the pinned agCalib
    -- (τ = 70, loop 0)
    let agNames : List String :=
      ["s0", "broke", "noperm", "unknown", "approval", "poor", "stuck",
        "halted"]
    let agActs : List AgentAction := [AgentAction.op1, AgentAction.op2,
      AgentAction.confirm, AgentAction.halt]
    let agObs : List AgentObs := [AgentObs.oOp1, AgentObs.oOp2,
      AgentObs.oConfirm, AgentObs.oHalt, AgentObs.oJunk]
    let agStates : List AgentState :=
      [agS0, agSBroke, agSNoPerm, agSUnknown, agSApproval, agSPoor,
        agSStuck, agSHalted]
    let agActName : AgentAction → String
      | .op1 => "op1" | .op2 => "op2"
      | .confirm => "confirm" | .halt => "halt"
    let agActIdx : AgentAction → Nat
      | .op1 => 0 | .op2 => 1 | .confirm => 2 | .halt => 3
    let agObsName : AgentObs → String
      | .oOp1 => "oOp1" | .oOp2 => "oOp2" | .oConfirm => "oConfirm"
      | .oHalt => "oHalt" | .oJunk => "oJunk"
    let agStatusIdx : OpStatus → Nat
      | .ok => 0 | .unknown => 1 | .halted => 2
    let agStateRow (s : AgentState) : String :=
      "[" ++ toString s.initial ++ "," ++ toString s.spent ++ ","
        ++ toString s.remaining ++ "," ++ toString s.perm1 ++ ","
        ++ toString s.perm2 ++ "," ++ toString s.needApproval ++ ","
        ++ toString (agStatusIdx s.status) ++ "]"
    let agTable (rows : List String) : String :=
      "[" ++ String.intercalate "," rows ++ "]"
    let agOptAct (o : Option AgentAction) : String :=
      match o with | some a => toString (agActIdx a) | none => "null"
    let agListOf (l : List AgentState) : String :=
      "[" ++ String.intercalate "," (l.map agStateRow) ++ "]"
    let agOutPair (s : AgentState) (o : AgentObs) (v : Decision) : String :=
      match agentKernel s o v with
      | .authorized x => "[\"authorized\",\"" ++ agActName x.action ++ "\"]"
      | .deferred => "[\"deferred\",null]"
      | .rejected none => "[\"rejected\",null]"
      | .rejected (some a) => "[\"rejected\",\"" ++ agActName a ++ "\"]"
      | .escalated x => "[\"escalated\",\"" ++ agActName x.action ++ "\"]"
    let agRec (r : AgentRunRecord) : String :=
      "[" ++ toString r.executed ++ "," ++ toString r.deferred ++ ","
        ++ toString r.rejected ++ "," ++ toString r.escalated ++ ","
        ++ agStateRow r.state ++ "]"
    -- the WRONG-LOOP calibration: built FROM the pinned agCalib's own
    -- fields (same qtype, same τ = 70) but bound to loop 5, against the
    -- loop-0 response (conf 100 ≥ 70 — WOULD decide if the index were
    -- ignored; the mirror recomputes the verdict from the exported
    -- τ/loop and asserts the conf ≥ τ / loop-mismatch setup)
    let agWrong : Calib := ⟨agCalib.qtype, agCalib.τ, 5, agCalib.certified⟩
    -- the REAL gate verdicts on the pinned calibrations
    let vAgHi : Decision := gateLoop agCalib agLRHi
    let vAgLo : Decision := gateLoop agCalib agLRLow
    let vAgWrong : Decision := gateLoop agWrong agLRHi
    -- the runs, COMPUTED through agentRun (the schedules and gates are
    -- the pinned demo call-sites of the ag_* witnesses)
    let runAgDeferAll := agentRun (fun _ => gateLoop agCalib agLRLow) agS0
      (fun _ => AgentObs.oOp1) 3
    let runAgExecAll := agentRun (fun _ => gateLoop agCalib agLRHi) agS0
      (fun _ => AgentObs.oOp1) 3
    let agGateMixed : AgentObs → Decision := fun o =>
      match o with
      | AgentObs.oOp2 => gateLoop agCalib agLRHi
      | _ => gateLoop agCalib agLRLow
    let runAgMixed := agentRun agGateMixed agS0
      (fun t => if t = 0 then AgentObs.oOp2 else AgentObs.oOp1) 3
    let runAgEscalate := agentRun (fun _ => vAgHi) agSApproval
      (fun _ => AgentObs.oOp2) 5
    let runAgHaltPoor := agentRun (fun _ => vAgHi) agSPoor
      (fun _ => AgentObs.oHalt) 3
    let runAgHaltStuck := agentRun (fun _ => vAgHi) agSStuck
      (fun _ => AgentObs.oHalt) 3
    let runAgAbsorb := agentRun (fun _ => vAgHi) agSHalted
      (fun _ => AgentObs.oOp1) 7
    let runAgRetry := agentRun (fun _ => vAgHi) agSUnknown
      (fun _ => AgentObs.oOp1) 1
    let runAgConfirm := agentRun (fun _ => vAgHi) agSUnknown
      (fun _ => AgentObs.oConfirm) 1
    -- v2.14 hygiene (#38): `score_value` is also a PROJECTION of the
    -- named `scoreResp` (the same constructed term the main gate call
    -- consumes) — the last raw readout literal leaves the score
    -- emission path (closes judge P2-2 from #37; full value
    -- provenance stays deferred per the #36 spike)
    let scoreResp : ScoreResponse :=
      { value := rd 2 (iter F 2 H0), confidence := rd 5 (iter F 5 H0),
        confidenceLoopIdx := 5,
        value_le_100 := hmod _, conf_le_100 := hmod _ }
    -- the t=0 VERIFY layer (#62 slice 3): verdicts, per-check outcomes,
    -- the admission-ordered history and the witnesses, all COMPUTED by
    -- `verifyPolicy` / `cfgV*ok` / `cfgReachableH` on the pinned demo
    -- configs — zero literals; the class configs are the slice-2
    -- non-vacuity witnesses, so every defect class V1–V4 is exercised
    -- on both sides of the bridge. States serialize through the SAME
    -- `agStateRow` shape the agent golden uses (single row format).
    let verCfgRow (c : PolicyConfig) : String :=
      "[" ++ toString c.c1 ++ "," ++ toString c.c2 ++ "," ++ toString c.cC
        ++ "," ++ toString c.perm1 ++ "," ++ toString c.perm2 ++ ","
        ++ toString c.needApproval ++ ","
        ++ "[" ++ String.intercalate ","
            (c.allowlist.map (fun a => toString (agActIdx a))) ++ "]"
        ++ "," ++ toString c.requireResolution ++ ","
        ++ toString c.initial ++ "," ++ toString c.fuel ++ "]"
    let verDefectStr : VerifyDefect → String
      | .v1 => "v1" | .v2 => "v2" | .v3 => "v3" | .v4 => "v4"
    let verResStr (r : VerifyResult) : String :=
      match r with
      | .ok => "ok"
      | .err w => "err_" ++ verDefectStr w.defect
    let verWitnessPath (r : VerifyResult) : String :=
      match r with | .err w => agListOf w.path | .ok => "[]"
    let verWitnessTrapped (r : VerifyResult) : String :=
      match r with | .err w => agStateRow w.trapped | .ok => "null"
    let verHist := cfgReachableH demoCfg demoS0 demoCfg.fuel
    let verDemo := verifyPolicy demoCfg demoS0
    let verPass := verifyPolicy demoPassCfg demoS0
    let verV1 := verifyPolicy demoV1Cfg demoS0
    let verV2 := verifyPolicy demoV2Cfg demoS0
    let verV4 := verifyPolicy demoV4Cfg demoV4S0
    -- the PROVENANCE gate (#63 slice 2): every outcome COMPUTED by the
    -- proved `gateProvenance` on the named Provenance.lean fixtures —
    -- zero literals. The seven gate keys cover one deciding case, the
    -- laundering boundary (elicited at conf 100 / τ 0), one key per
    -- remaining cause, and the precedence pile-up (wrong model AND wrong
    -- loop AND below threshold → the FIRST tag, D-K-4). The wrong-model /
    -- wrong-loop keys run at τ = conf−1 (the fixtures' provTau), so the
    -- standing negative-case rule holds: the tag is provenance's, not the
    -- threshold's. The conforming keys evaluate the iff's RIGHT side —
    -- the five conjuncts of `gateProvenance_conforming` — for the full
    -- case and one single-deviation case per conjunct, so the bridge
    -- pins both directions of the characterization.
    let provCauseStr : ProvenanceCause → String
      | .ineligibleBasis => "ineligibleBasis"
      | .uncertified => "uncertified"
      | .wrongModel => "wrongModel"
      | .wrongLoop => "wrongLoop"
      | .belowThreshold => "belowThreshold"
    let provOutStr (o : ProvenanceOutcome) : String :=
      match o with
      | .decide => "decide"
      | .defer c => "defer:" ++ provCauseStr c
    let provConj (calib : ProvenanceCalib) (conf : Pct) (loop model : Nat) :
        List Bool :=
      [decide (calib.basis = .declaredDist), decide (calib.certified = true),
        decide (model = calib.modelPin), decide (loop = calib.loopIdx),
        decide (calib.tau ≤ conf)]
    let provKeys :=
      ", \"prov_gate_declared_ok\": \""
        ++ provOutStr (gateProvenance provCalib provConf provLoop provModel)
        ++ "\", \"prov_gate_elicited_conf100\": \""
        ++ provOutStr
            (gateProvenance provCalibElicitedHi 100 provLoop provModel)
        ++ "\", \"prov_gate_uncertified\": \""
        ++ provOutStr (gateProvenance provCalibUncert provConf provLoop provModel)
        ++ "\", \"prov_gate_wrong_model\": \""
        ++ provOutStr (gateProvenance provCalib provConf provLoop 7)
        ++ "\", \"prov_gate_wrong_loop\": \""
        ++ provOutStr (gateProvenance provCalib provConf 9 provModel)
        ++ "\", \"prov_gate_below_threshold\": \""
        ++ provOutStr (gateProvenance provCalibHi provConf provLoop provModel)
        ++ "\", \"prov_gate_precedence\": \""
        ++ provOutStr (gateProvenance provCalibHi provConf 9 7)
        ++ "\", \"prov_conforming_full\": "
        ++ toString (provConj provCalib provConf provLoop provModel)
        ++ ", \"prov_conforming_elicited\": "
        ++ toString (provConj provCalibElicited provConf provLoop provModel)
        ++ ", \"prov_conforming_uncertified\": "
        ++ toString (provConj provCalibUncert provConf provLoop provModel)
        ++ ", \"prov_conforming_wrong_model\": "
        ++ toString (provConj provCalib provConf provLoop 7)
        ++ ", \"prov_conforming_wrong_loop\": "
        ++ toString (provConj provCalib provConf 9 provModel)
        ++ ", \"prov_conforming_below\": "
        ++ toString (provConj provCalibHi provConf provLoop provModel)
    let j := "{\"conf_trace\": " ++ toString trace
      ++ ", \"reinjected_raw_trace\": " ++ toString reinj
      ++ ", \"is_hard_K2\": " ++ toString hard
      ++ ", \"gate_tau\": " ++ gatesQ
      ++ ", \"probs_trace\": " ++ toString probs
      ++ ", \"gate_calib_cases\": " ++ gcCases
      ++ ", \"loop_response_wrong_loop\": \"" ++ lrCase ++ "\""
      ++ ", \"multi_labels\": " ++ labelsQ
      ++ ", \"multi_conf_trace\": " ++ mConfs
      ++ ", \"multi_probs_trace\": " ++ mProbs
      ++ ", \"multi_gate_tau\": " ++ mGates
      ++ ", \"multi_gate_tau_updated\": " ++ mGatesU
      ++ ", \"multi_labels_updated\": " ++ mLabelsU
      -- the SCORE contract (v1.5.1): value/conf from DIFFERENT loops, each
      -- response carries confidenceLoopIdx; the calibration carries loopIdx
      -- and applies only at ITS loop; gateScore payload = the VALUE
      ++ ", \"score_value\": " ++ toString scoreResp.value
      ++ ", \"score_conf\": " ++ toString scoreResp.confidence
      ++ ", \"score_conf_loop\": " ++ toString scoreResp.confidenceLoopIdx
      ++ ", \"score_gate\": \"" ++ (match gateScore ⟨tau0, hcert0, 5⟩ scoreResp with
           | some _ => "argmax" | none => "none") ++ "\""
      -- POSITIVE path: loop MATCHES (2), conf 84 >= tau0 -> some value(52);
      -- the payload is the value, NOT the confidence (84)
      ++ ", \"score_payload_positive\": " ++ (match gateScore ⟨tau0, hcert0, 2⟩
            { value := rd 6 (iter F 6 H0), confidence := rd 2 (iter F 2 H0),
              confidenceLoopIdx := 2,
              value_le_100 := hmod _, conf_le_100 := hmod _ } with
           | some v => toString v | none => "null")
      ++ ", \"score_gate_positive\": \"" ++ (match gateScore ⟨tau0, hcert0, 2⟩
            { value := rd 6 (iter F 6 H0), confidence := rd 2 (iter F 2 H0),
              confidenceLoopIdx := 2,
              value_le_100 := hmod _, conf_le_100 := hmod _ } with
           | some _ => "argmax" | none => "none") ++ "\""
      -- WRONG loop: calib bound to loop 5, confidence from loop 2 -> none
      -- even though 84 >= tau0 (isolates the loop check)
      ++ ", \"score_gate_wrong_loop\": \"" ++ (match gateScore ⟨tau0, hcert0, 5⟩
            { value := rd 6 (iter F 6 H0), confidence := rd 2 (iter F 2 H0),
              confidenceLoopIdx := 2,
              value_le_100 := hmod _, conf_le_100 := hmod _ } with
           | some _ => "argmax" | none => "none") ++ "\""
      -- the SCALE BOUNDARY: τ = 100 (largest representable threshold)
      -- with a confidence AT the boundary (100) — the gate decides; the
      -- trace readouts never reach 100, so this is constructed directly
      ++ ", \"score_gate_boundary\": \"" ++ (match gateScore ⟨100, by decide, 2⟩
            { value := rd 6 (iter F 6 H0), confidence := 100,
              confidenceLoopIdx := 2,
              value_le_100 := hmod _, conf_le_100 := by decide } with
           | some _ => "argmax" | none => "none") ++ "\""
      ++ ", \"score_gate_updated\": " ++ (match gateScore ⟨tau0, hcert0, 5⟩
            (scoreOfDist [(30, 40), (70, 60)] (rd 5 (iter F 5 H0)) 5
              demoDist_vals demoDist_sum (hmod _)) with
           | some v => toString v | none => "null")
      ++ ", \"score_ev\": " ++ toString (expectedValue [(30, 40), (70, 60)])
      ++ ", \"score_exact_num\": " ++ toString (exactEVnum [(30, 40), (70, 60)])
      -- the ACT contract (v1.6.2): 3 actions with different cost
      -- distributions (each entry a CostEntry with its own scale proof;
      -- weights normalized to 100), selection by MINIMUM exact cost with
      -- the FIRST-DECLARED tie-break (sel_first) — the responses are
      -- CONSTRUCTED via actOfDists and every gate result is COMPUTED by
      -- gateAct, never a literal
      ++ ", \"act_actions\": " ++ toString (actResp.actions.map (fun s => "\"" ++ s ++ "\""))
      ++ ", \"act_cost_nums\": " ++ toString actResp.exactCostNums
      ++ ", \"act_selected\": \"" ++ actResp.selected ++ "\""
      ++ ", \"act_conf\": " ++ toString actResp.confidence
      ++ ", \"act_conf_loop\": " ++ toString actResp.confidenceLoopIdx
      ++ ", \"act_gate\": \"" ++ (match gateAct ⟨tau0, hcert0, 5⟩ actResp with
           | some _ => "decided" | none => "none") ++ "\""
      ++ ", \"act_gate_payload\": " ++ (match gateAct ⟨tau0, hcert0, 5⟩ actResp with
           | some a => "\"" ++ a ++ "\"" | none => "null")
      -- POSITIVE path: calib bound to loop 2, confidence from loop 2
      -- (conf 84 ≥ τ): payload = the ACTION, COMPUTED by gateAct
      ++ ", \"act_gate_positive\": \"" ++ (match gateAct ⟨tau0, hcert0, 2⟩ actRespPos with
           | some _ => "decided" | none => "none") ++ "\""
      ++ ", \"act_gate_payload_positive\": " ++ (match gateAct ⟨tau0, hcert0, 2⟩ actRespPos with
           | some a => "\"" ++ a ++ "\"" | none => "null")
      -- the SCALE BOUNDARY: τ = 100 with the constructed confidence AT
      -- 100 — the act gate decides and the payload is the action
      ++ ", \"act_gate_boundary\": \"" ++ (match gateAct ⟨100, by decide, 2⟩ actRespBnd with
           | some _ => "decided" | none => "none") ++ "\""
      ++ ", \"act_gate_payload_boundary\": " ++ (match gateAct ⟨100, by decide, 2⟩ actRespBnd with
           | some a => "\"" ++ a ++ "\"" | none => "null")
      -- WRONG LOOP: calib at loop 5, the response's confidence from loop 2
      -- (84 ≥ τ) — the calibration does not apply, the gate abstains
      ++ ", \"act_gate_wrong_loop\": \"" ++ (match gateAct ⟨tau0, hcert0, 5⟩ actRespPos with
           | some _ => "decided" | none => "none") ++ "\""
      -- the TIE-BREAK case: two actions with EQUAL exact numerators —
      -- the FIRST-declared one is selected (rollback before wait), the
      -- selection PROVED via demoTieMin/demoTieFirst and exported from the
      -- constructed response; gateAct COMPUTED
      ++ ", \"act_tie_actions\": " ++ toString (actRespTie.actions.map (fun s => "\"" ++ s ++ "\""))
      ++ ", \"act_tie_cost_nums\": " ++ toString actRespTie.exactCostNums
      ++ ", \"act_tie_selected\": \"" ++ actRespTie.selected ++ "\""
      ++ ", \"act_tie_gate_positive\": \"" ++ (match gateAct ⟨tau0, hcert0, 2⟩ actRespTie with
           | some _ => "decided" | none => "none") ++ "\""
      ++ ", \"act_tie_gate_payload_positive\": " ++ (match gateAct ⟨tau0, hcert0, 2⟩ actRespTie with
           | some a => "\"" ++ a ++ "\"" | none => "null")
      -- the TOOL contract (v1.7): next-step selection from a declared
      -- duplicate-free vocabulary; the response is CONSTRUCTED via toolOf
      -- and the gate result is COMPUTED by gateTool; the vocabulary is
      -- exported FROM the constructed response (single source)
      ++ ", \"tool_tools\": " ++ toString (demoToolResp.tools.map (fun s => "\"" ++ s ++ "\""))
      ++ ", \"tool_selected\": \"" ++ demoToolResp.selected ++ "\""
      ++ ", \"tool_conf\": " ++ toString demoToolResp.confidence
      ++ ", \"tool_conf_loop\": " ++ toString demoToolResp.confidenceLoopIdx
      ++ ", \"tool_gate\": \"" ++ (match gateTool ⟨tau0, hcert0, 5⟩ demoToolResp with
           | some _ => "decided" | none => "none") ++ "\""
      ++ ", \"tool_gate_payload\": " ++ (match gateTool ⟨tau0, hcert0, 5⟩ demoToolResp with
           | some t => "\"" ++ t ++ "\"" | none => "null")
      -- POSITIVE path: calib bound to loop 2, confidence from loop 2
      -- (conf 84 ≥ τ): payload = the SELECTED TOOL, computed by gateTool
      ++ ", \"tool_gate_positive\": \"" ++ (match gateTool ⟨tau0, hcert0, 2⟩ demoToolRespPos with
           | some _ => "decided" | none => "none") ++ "\""
      ++ ", \"tool_gate_payload_positive\": " ++ (match gateTool ⟨tau0, hcert0, 2⟩ demoToolRespPos with
           | some t => "\"" ++ t ++ "\"" | none => "null")
      -- WRONG LOOP: calib at loop 5, the response's confidence from loop 2
      -- (84 ≥ τ) — the calibration does not apply, the gate abstains
      ++ ", \"tool_gate_wrong_loop\": \"" ++ (match gateTool ⟨tau0, hcert0, 5⟩ demoToolRespPos with
           | some _ => "decided" | none => "none") ++ "\""
      -- the SCALE BOUNDARY: τ = 100 with the constructed confidence AT
      -- 100 — the tool gate decides and the payload is the tool
      ++ ", \"tool_gate_boundary\": \"" ++ (match gateTool ⟨100, by decide, 2⟩ demoToolRespBnd with
           | some _ => "decided" | none => "none") ++ "\""
      ++ ", \"tool_gate_payload_boundary\": " ++ (match gateTool ⟨100, by decide, 2⟩ demoToolRespBnd with
           | some t => "\"" ++ t ++ "\"" | none => "null")
      -- the SUPERVISORY domain (v2.3): the demo DecisionSystem's raw
      -- tables, read from the CONSTRUCTED demoSystem projections (the
      -- rfl-bridges pin them to the demo functions; the safe table is
      -- demoSafeB — by demoSafe_iff it IS SafeAction, not a parallel def)
      ++ ", \"sup_states\": " ++ toString (allSupStates.map (fun s => "\"" ++ supName s ++ "\""))
      ++ ", \"sup_actions\": " ++ toString (allSupActions.map (fun a => "\"" ++ supAName a ++ "\""))
      ++ ", \"sup_observations\": " ++ toString (allSupObs.map (fun o => "\"" ++ supOName o ++ "\""))
      ++ ", \"sup_proposals\": " ++ toString ((allSupStates.map
           (fun s => (demoSystem.proposals s).map supObsIdx)))
      ++ ", \"sup_admissible\": " ++ toString ((allSupStates.map
           (fun s => allSupActions.map (fun a => demoAdmissibleB s a))))
      ++ ", \"sup_invariant\": " ++ toString (allSupStates.map (fun s => demoInvariantB s))
      ++ ", \"sup_transition\": " ++ toString ((allSupStates.map
           (fun s => allSupActions.map (fun a => (demoSystem.transition s a).map supStateIdx))))
      ++ ", \"sup_interpret\": " ++ toString ((allSupStates.map
           (fun s => allSupObs.map (fun o =>
             match demoSystem.interpret s o with
             | some a => toString (supActionIdx a)
             | none => "null"))))
      ++ ", \"sup_safe\": " ++ toString ((allSupStates.map
           (fun s => allSupActions.map (fun a => demoSafeB s a))))
      -- the SAFETY layer (A3): every verdict COMPUTED through the
      -- Safety-module definitions (supervise / gatedInterpret / gateLoop)
      -- and the demo tables — zero literals (calibrations bound above).
      ++ ", \"saf_gated_junk_rejected\": " ++ (match
           gatedInterpret demoSystem SysState.ready (SysObs.oJunk, some 0) with
           | some a => toString (supActionIdx a) | none => "null")
      ++ ", \"saf_gated_decided\": " ++ gi (gateLoop calibDec lr5)
      ++ ", \"saf_gated_decided_tau\": " ++ toString tauDec
      ++ ", \"saf_gated_defers_below\": " ++ gi (gateLoop calibAbove lr5)
      ++ ", \"saf_gated_below_tau\": " ++ toString tauAbove
      ++ ", \"saf_gated_defers_wrong_loop\": " ++ gi (gateLoop calibD lr8)
      ++ ", \"saf_gated_wrong_loop_tau\": " ++ toString (conf8 - 1)
      ++ ", \"saf_gated_defers_no_calib\": " ++ gi (gateOptLoop none lr5)
      ++ ", \"saf_unsafe_interpret\": " ++ (match
           supervise demoSystem SysState.ready SysObs.oDeploy with
           | some a => toString (supActionIdx a) | none => "null")
      ++ ", \"saf_unsafe_admissible\": " ++ toString (demoAdmissibleB SysState.ready SysAction.deploy)
      ++ ", \"saf_unsafe_not_safe\": " ++ toString (demoSafeB SysState.ready SysAction.deploy)
      ++ ", \"saf_unsafe_successors\": " ++ ("[" ++
           String.intercalate "," ((demoSystem.transition SysState.ready
             SysAction.deploy).map (fun s' =>
               "[" ++ toString (supStateIdx s') ++ "," ++
               toString (demoInvariantB s') ++ "]")) ++ "]")
      -- all-successors: for every (state, action), do ALL modeled
      -- successors preserve the invariant (vacuously true where nothing
      -- is modeled — the safe table ties it to admissibility)
      ++ ", \"saf_all_successors\": " ++ ("[" ++
           String.intercalate "," ((allSupStates.map (fun s =>
             allSupActions.map (fun a =>
               toString ((demoSystem.transition s a).all demoInvariantB))))
             |>.map (fun row => "[" ++ String.intercalate "," row ++ "]")) ++ "]")
      -- interpreted_actions_admissible (renamed from safe_actions_only in
      -- #40/A5), computed per (state, observation): a DECIDED
      -- action is admissible (demo_interpret_coherent), junk → null
      ++ ", \"saf_decided_admissible\": " ++ ("[" ++
           String.intercalate "," ((allSupStates.map (fun s =>
             allSupObs.map (fun o =>
               match demoSystem.interpret s o with
               | some a => toString (demoAdmissibleB s a)
               | none => "null")))
             |>.map (fun row => "[" ++ String.intercalate "," row ++ "]")) ++ "]")
      -- the EXECUTION layer (A6): every run COMPUTED through the unified
      -- enforced path (boundedRun → enforce → gatedInterpret → check) on
      -- the REAL demoGate — zero literals. Shape: [state, executed,
      -- deferred, rejected] (A6-D7's four-field run schema)
      ++ ", \"exec_recovery_run\": " ++ enfPair runRecovery
      ++ ", \"exec_retry_run\": " ++ enfPair runRetry
      -- NO-SILENT-RETRY: the two runs differ over the REAL boundedRun
      -- (the executable twin of demo_recovery_differs_from_retry),
      -- field-wise on ALL FOUR fields
      ++ ", \"exec_recovery_differs\": " ++ toString (decide
           (runRecovery.state ≠ runRetry.state
             ∨ runRecovery.executed ≠ runRetry.executed
             ∨ runRecovery.deferred ≠ runRetry.deferred
             ∨ runRecovery.rejected ≠ runRetry.rejected))
      -- the failed step cannot re-execute: the deploy observation licenses
      -- NOTHING in the failure state (the structural cause of the deferral)
      ++ ", \"exec_deploy_not_licensed\": " ++ optAct
           (demoSystem.interpret SysState.failed SysObs.oDeploy)
      -- the bounded run REACHING its bound: one action per hold step,
      -- executed = budget = 5, final state = ready (hold loops)
      ++ ", \"exec_hold_budget\": " ++ enfPair runHold
      -- the DEFER-ONLY run: every step defers (deploy not licensed from
      -- failed), the state is HELD and nothing executes (deferred = budget 5)
      ++ ", \"exec_defer_budget\": " ++ enfPair runDefer
      -- the trace of visited states (start included): failed -> ready ->
      -- ready — the rollback step executes, the second step defers
      ++ ", \"exec_runtrace\": " ++ toString (runTrace2.map supStateIdx)
      ++ ", \"exec_runtrace_length\": " ++ toString runTrace2.length
      -- INVARIANCE computed: the hold-schedule run from the invariant
      -- `ready` ends in an invariant state (the executable face of
      -- demo_boundedRun_invariant)
      ++ ", \"exec_invariant_final\": " ++ toString (demoInvariantB runHold.state)
      -- the LICENSED RECOVERY PATH from `failed`: the observation is in the
      -- failure state's proposal vocabulary, licenses rollback, and the
      -- transition set reaches the invariant `ready`
      ++ ", \"exec_recovery_path\": [" ++ toString (supObsIdx SysObs.oRollback)
           ++ "," ++ optAct (demoSystem.interpret SysState.failed SysObs.oRollback)
           ++ ",[" ++ String.intercalate ","
             ((demoSystem.transition SysState.failed SysAction.rollback).map
               (fun s' => toString (supStateIdx s'))) ++ "]"
           ++ "," ++ toString (demoInvariantB SysState.ready) ++ "]"
      -- the RECOVERY POLICY (A6-D6): the nomination table over ALL demo
      -- states, COMPUTED through the REAL demoRecoveryPolicy — null at
      -- the invariant states, the rollback index at `failed` (the policy
      -- acts ONLY at non-invariant states, demo_policy_none_at_invariant)
      ++ ", \"exec_policy_pick_table\": " ++ (toString
           (allSupStates.map (fun s =>
             match demoRecoveryPolicy.pick s with
             | some so => toString (supObsIdx so.obs)
             | none => "null")))
      -- the policy schedule's failure face IS the nomination
      -- (demo_policy_sched_agrees, exported as the executable fact)
      ++ ", \"exec_policy_nomination\": "
           ++ toString (supObsIdx (demoPolicySched 0 SysState.failed).obs)
      -- TERMINATION computed: the one-step POLICY run from `failed`
      -- executes the nomination (executed = 1) and lands in the
      -- invariant `ready` (the executable face of demo_policy_terminates)
      ++ ", \"exec_policy_run\": " ++ enfPair runPolicy
      ++ ", \"exec_policy_run_executed\": " ++ toString runPolicy.executed
      ++ ", \"exec_policy_run_invariant\": "
           ++ toString (demoInvariantB runPolicy.state)
      -- the DEFERRING gate terminates nothing: the SAME policy run under
      -- the abstaining gate HOLDS the state (deferred = 1, executed = 0)
      ++ ", \"exec_policy_run_defer_gate\": " ++ enfPair runPolicyDefer
      -- the two runs genuinely differ — the gate, not the state or the
      -- schedule, decides whether recovery terminates
      ++ ", \"exec_policy_differs\": " ++ toString (decide
           (runPolicy.state ≠ runPolicyDefer.state
             ∨ runPolicy.executed ≠ runPolicyDefer.executed
             ∨ runPolicy.deferred ≠ runPolicyDefer.deferred
             ∨ runPolicy.rejected ≠ runPolicyDefer.rejected))
      -- MULTI-STEP termination computed: the two-step POLICY run from
      -- `failed` recovers at step 1 and is enforcement-preserved at
      -- step 2 (the executable face of demo_policy_terminates_bounded;
      -- judge P2-4, closure round: the budget>=2 case is exercised)
      ++ ", \"exec_policy_run_budget2\": " ++ enfPair runPolicyBudget2
      -- the CHECKER-REJECTION discriminator: the REAL gate still decides,
      -- a checker declining the recovery rollback REJECTS the nomination
      -- (state held, rejected = 1; the mirror of the defer_gate case;
      -- judge P2-6, closure round)
      ++ ", \"exec_policy_run_reject_chk\": " ++ enfPair runRejectChk
      -- the ENFORCEMENT layer (A5): the decisive case first —
      -- ready + oDeploy under the DECIDED gate (calibDec at loop 5, the
      -- boundary): the gate verdict is exported BESIDE the outcome so the
      -- mirror can assert the gate really decided; the outcome is
      -- REJECTED and the refused action travels; the pick-level head
      -- resolution and the failure successor ground the refusal (the
      -- raw unenforced executor is retired — A6-D1)
      ++ ", \"enf_verdict\": " ++ optVerdict vDec
      ++ ", \"enf_deploy_ready\": " ++ enfOut SysState.ready enfDeploy
      ++ ", \"enf_deploy_ready_action\": " ++ enfAct SysState.ready enfDeploy
      ++ ", \"enf_deploy_gated_licensed\": " ++ gi vDec
      ++ ", \"enf_pick_head\": " ++ toString (supStateIdx pickHead)
      ++ ", \"enf_failure_in_relation\": " ++ toString (decide
           (SysState.failed ∈ demoSystem.transition SysState.ready
             SysAction.deploy))
      -- the safe-executed single step and the two deferral causes
      ++ ", \"enf_hold_authorized\": " ++ enfOut SysState.ready enfHold
      ++ ", \"enf_hold_action\": " ++ enfAct SysState.ready enfHold
      ++ ", \"enf_gate_deferred\": " ++ enfOut SysState.ready enfDefer
      ++ ", \"enf_gate_deferred_verdict\": " ++ optVerdict vAbove
      ++ ", \"enf_junk_deferred\": " ++ enfOut SysState.ready enfJunk
      ++ ", \"enf_junk_action\": " ++ enfAct SysState.ready enfJunk
      -- the enforced RUNS (SafeRunResult: state + executed/deferred/
      -- rejected counters — deferral and rejection stay observable):
      -- the deploy schedule REJECTS every step (rejected = budget = 3,
      -- deferred = 0 — not a deferring no-op), the hold schedule
      -- EXECUTES every step (executed = budget = 3 — not a silent no-op)
      ++ ", \"enf_safeRun_deploy\": " ++ enfPair runEnfDeploy
      ++ ", \"enf_safeRun_deploy_rejected\": " ++ toString runEnfDeploy.rejected
      ++ ", \"enf_safeRun_deploy_deferred\": " ++ toString runEnfDeploy.deferred
      ++ ", \"enf_safeRun_deploy_invariant\": "
           ++ toString (demoInvariantB runEnfDeploy.state)
      ++ ", \"enf_safeRun_hold\": " ++ enfPair runEnfHold
      ++ ", \"enf_safeRun_hold_executed\": " ++ toString runEnfHold.executed
      ++ ", \"enf_safeRun_hold_rejected\": " ++ toString runEnfHold.rejected
      ++ ", \"enf_safeRun_hold_invariant\": "
           ++ toString (demoInvariantB runEnfHold.state)
      -- the judge-round additions: executor granularity and the
      -- discriminating run shapes
      ++ ", \"enf_hold_executes\": " ++ enfStep SysState.ready enfHold
      ++ ", \"enf_recovery_authorized\": " ++ enfOut SysState.failed enfRecovery
      ++ ", \"enf_recovery_action\": " ++ enfAct SysState.failed enfRecovery
      ++ ", \"enf_recovery_executes\": " ++ enfStep SysState.failed enfRecovery
      ++ ", \"enf_gate_deferred_action\": " ++ enfAct SysState.ready enfDefer
      ++ ", \"enf_safeRun_mixed\": " ++ enfPair runEnfMixed
      ++ ", \"enf_safeRun_mixed_executed\": " ++ toString runEnfMixed.executed
      ++ ", \"enf_safeRun_mixed_deferred\": " ++ toString runEnfMixed.deferred
      ++ ", \"enf_safeRun_mixed_rejected\": " ++ toString runEnfMixed.rejected
      ++ ", \"enf_safeRun_mixed_invariant\": "
           ++ toString (demoInvariantB runEnfMixed.state)
      ++ ", \"enf_safeRun_all_defer\": " ++ enfPair runEnfDeferAll
      ++ ", \"enf_safeRun_all_defer_deferred\": "
           ++ toString runEnfDeferAll.deferred
      ++ ", \"enf_safeRun_all_defer_rejected\": "
           ++ toString runEnfDeferAll.rejected
      -- the AGENT demonstrator (#50): pinned scenario tables, kernel
      -- matrix rows and runs, every value through the Agent-module
      -- definitions (states are the named agS* defs; the gate verdicts
      -- the REAL gateLoop on the pinned agCalib / agWrong calibrations)
      ++ ", \"ag_state_names\": " ++ toString
           (agNames.map (fun s => "\"" ++ s ++ "\""))
      ++ ", \"ag_state_table\": " ++ agTable (agStates.map agStateRow)
      ++ ", \"ag_actions\": " ++ toString
           (agActs.map (fun a => "\"" ++ agActName a ++ "\""))
      ++ ", \"ag_costs\": " ++ toString (agActs.map agentCost)
      ++ ", \"ag_observations\": " ++ toString
           (agObs.map (fun o => "\"" ++ agObsName o ++ "\""))
      ++ ", \"ag_invariant\": " ++ toString (agStates.map agentInvariantB)
      ++ ", \"ag_halt_admissible\": " ++ toString
           (agStates.map agentHaltAdmissibleB)
      ++ ", \"ag_interpret\": " ++ agTable
           ((agStates.map (fun s => agObs.map (fun o =>
             agOptAct (agentInterpret s o)))).map
             (fun row => "[" ++ String.intercalate "," row ++ "]"))
      ++ ", \"ag_admissible\": " ++ toString
           (agStates.map (fun s => agActs.map (fun a =>
             agentAdmissibleB s a)))
      ++ ", \"ag_transition\": " ++ agTable
           ((agStates.map (fun s => agActs.map (fun a =>
             agListOf (agentTransition s a)))).map
             (fun row => "[" ++ String.intercalate "," row ++ "]"))
      -- the kernel rows, ONE key per matrix row, the gate verdict BESIDE
      -- the outcome (the τ-isolating pattern from A5); row 4 goes through
      -- the REAL thresholded gate (conf 55 < τ = 70 abstains)
      ++ ", \"ag_kernel_row1\": " ++ agOutPair agS0 .oOp1 vAgHi
      ++ ", \"ag_kernel_row1_gate\": " ++ optVerdict vAgHi
      ++ ", \"ag_kernel_row2\": " ++ agOutPair agSBroke .oOp1 vAgHi
      ++ ", \"ag_kernel_row3\": " ++ agOutPair agSNoPerm .oOp1 vAgHi
      ++ ", \"ag_kernel_row4\": " ++ agOutPair agS0 .oOp1 vAgLo
      ++ ", \"ag_kernel_row4_gate\": " ++ optVerdict vAgLo
      ++ ", \"ag_kernel_row4_tau\": " ++ toString agCalib.τ
      ++ ", \"ag_kernel_row5\": " ++ agOutPair agS0 .oJunk vAgHi
      ++ ", \"ag_kernel_halted\": " ++ agOutPair agSHalted .oOp1 vAgHi
      ++ ", \"ag_kernel_escalate\": "
           ++ agOutPair agSApproval .oOp2 vAgHi
      -- WRONG LOOP: the loop-5 twin of the pinned calibration vs the
      -- loop-0 response (conf 100 ≥ 70 — WOULD decide if the index were
      -- ignored); the kernel defers; the calibration's τ and loop are
      -- exported beside the verdict so the mirror can recompute the
      -- gate itself and assert the τ-isolating setup
      ++ ", \"ag_kernel_wrong_loop\": " ++ agOutPair agS0 .oOp1 vAgWrong
      ++ ", \"ag_kernel_wrong_loop_gate\": " ++ optVerdict vAgWrong
      ++ ", \"ag_wrong_tau\": " ++ toString agWrong.τ
      ++ ", \"ag_wrong_loop\": " ++ toString agWrong.loopIdx
      -- the gate-input metadata: the constructed responses' confidences
      -- and loop indices (the mirror's gate mirror consumes THESE, not
      -- Python constants)
      ++ ", \"ag_resp_hi_conf\": " ++ toString agLRHi.response.conf
      ++ ", \"ag_resp_hi_loop\": " ++ toString agLRHi.loopIdx
      ++ ", \"ag_resp_lo_conf\": " ++ toString agLRLow.response.conf
      ++ ", \"ag_resp_lo_loop\": " ++ toString agLRLow.loopIdx
      -- the KERNEL-PRECEDENCE probes (judge P1-1): an approval-required
      -- op2 the policy REFUSES is rejected (step 3 before step 4); op1
      -- at the SAME approval-config state is authorized (approval does
      -- not escalate everything); a DEFERRED verdict on the SAME
      -- state+proposal that row 2 REJECTS (step 1 before step 3); op2
      -- at s0 is authorized (needApproval is the ONLY difference from
      -- the escalate row); op1 at the well-formed poor state is refused
      -- by budget ALONE (invariant holds there, unlike broke)
      ++ ", \"ag_kernel_escalate_refused\": "
           ++ agOutPair agSApprovalBroke .oOp2 vAgHi
      ++ ", \"ag_kernel_approval_op1\": "
           ++ agOutPair agSApproval .oOp1 vAgHi
      ++ ", \"ag_kernel_defer_inadmissible\": "
           ++ agOutPair agSBroke .oOp1 vAgLo
      ++ ", \"ag_kernel_op2_no_approval\": "
           ++ agOutPair agS0 .oOp2 vAgHi
      ++ ", \"ag_kernel_budget_only\": "
           ++ agOutPair agSPoor .oOp1 vAgHi
      -- the timeout successor is REAL (the existential witness, [J6])
      ++ ", \"ag_timeout_in_transition\": " ++ toString (decide
           ((agentTransition agS0 .op1).any
             (fun s' => s'.status == .unknown)))
      ++ ", \"ag_confirm_unaffordable\": "
           ++ agOutPair agSStuck .oConfirm vAgHi
      -- the RUNS: all four counters OBSERVABLE + the final state row
      ++ ", \"ag_run_all_defer\": " ++ agRec runAgDeferAll
      ++ ", \"ag_run_all_execute\": " ++ agRec runAgExecAll
      ++ ", \"ag_run_all_execute_conservation\": " ++ toString (decide
           (runAgExecAll.state.spent + runAgExecAll.state.remaining
             = runAgExecAll.state.initial))
      ++ ", \"ag_run_mixed\": " ++ agRec runAgMixed
      ++ ", \"ag_run_escalate_stops\": " ++ agRec runAgEscalate
      ++ ", \"ag_run_halt_poor\": " ++ agRec runAgHaltPoor
      ++ ", \"ag_run_halt_stuck\": " ++ agRec runAgHaltStuck
      ++ ", \"ag_run_halt_absorbing\": " ++ agRec runAgAbsorb
      ++ ", \"ag_run_retry\": " ++ agRec runAgRetry
      ++ ", \"ag_run_confirm\": " ++ agRec runAgConfirm
      ++ ", \"ag_run_differs\": " ++ toString (decide
           (runAgRetry ≠ runAgConfirm))
      -- the permission flags are RUN-CONSTANT (G6): the mixed run's
      -- final state carries the grants unchanged
      ++ ", \"ag_flags_mixed\": " ++ toString
           [runAgMixed.state.perm1, runAgMixed.state.perm2,
             runAgMixed.state.needApproval]
      -- the t=0 VERIFY bridge (#62 slice 3): configs first (the mirror's
      -- inputs, never Python literals), then the demo checks/history/
      -- verdict+witness, then the per-class verdicts and witnesses —
      -- every value COMPUTED above
      ++ ", \"ver_demo_cfg\": " ++ verCfgRow demoCfg
      ++ ", \"ver_pass_cfg\": " ++ verCfgRow demoPassCfg
      ++ ", \"ver_v1_cfg\": " ++ verCfgRow demoV1Cfg
      ++ ", \"ver_v2_cfg\": " ++ verCfgRow demoV2Cfg
      ++ ", \"ver_v4_cfg\": " ++ verCfgRow demoV4Cfg
      ++ ", \"ver_v4_s0\": " ++ agStateRow demoV4S0
      ++ ", \"ver_demo_checks\": " ++
           toString [cfgV1ok demoCfg demoS0, cfgV2ok demoCfg verHist,
             cfgV3ok demoCfg verHist, cfgV4ok demoCfg verHist]
      ++ ", \"ver_demo_history\": " ++
           agTable (verHist.map (fun p => agStateRow p.1))
      ++ ", \"ver_demo_result\": " ++ "\"" ++ verResStr verDemo ++ "\""
      ++ ", \"ver_demo_witness_path\": " ++ verWitnessPath verDemo
      ++ ", \"ver_demo_witness_trapped\": " ++ verWitnessTrapped verDemo
      ++ ", \"ver_pass_result\": " ++ "\"" ++ verResStr verPass ++ "\""
      ++ ", \"ver_v1_result\": " ++ "\"" ++ verResStr verV1 ++ "\""
      ++ ", \"ver_v1_path\": " ++ verWitnessPath verV1
      ++ ", \"ver_v1_trapped\": " ++ verWitnessTrapped verV1
      ++ ", \"ver_v2_result\": " ++ "\"" ++ verResStr verV2 ++ "\""
      ++ ", \"ver_v2_path\": " ++ verWitnessPath verV2
      ++ ", \"ver_v2_trapped\": " ++ verWitnessTrapped verV2
      ++ ", \"ver_v4_result\": " ++ "\"" ++ verResStr verV4 ++ "\""
      ++ ", \"ver_v4_path\": " ++ verWitnessPath verV4
      ++ ", \"ver_v4_trapped\": " ++ verWitnessTrapped verV4
      -- the PROVENANCE bridge (#63 slice 2), computed above
      ++ provKeys
      ++ "}"
    IO.println j
    return 0
  | _ => do
    IO.eprintln "usage: ExportVectors A B M W R H0 TAU"
    return 1
