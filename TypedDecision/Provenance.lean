import TypedDecision.Defer

/-!
# Provenance gate (K1) — eligibility of a confidence claim

Strict provenance gating for decision responses: a response is ELIGIBLE for a
payload decision only when its confidence carries certified, declared-dist
provenance bound to the calibrated loop and model. The gate returns eligibility
ONLY; the per-contract payload decision (binary argmax / score value / act
action / tool) remains the existing `gate*` family's job. Documented
composition at a fair call-site: `gateProvenance = .decide → gate<contract>`.

Design: `docs/k1-provenance-kernel-design.md` (D-K-1..D-K-6). Key decisions:

* `ConfidenceBasis` is a SUM TYPE, not a flag — the R6 empirical rule is a
  two-way classification with different eligibility semantics.
* `ProvenanceCalib.tau_le_100` is a proof-carrying field (mirrors
  `ActCalib.threshold_le_100`): a malformed calibration (tau > 100) is
  unrepresentable, not runtime-checked.
* `modelPin : Nat` is an index into the model/revision registry; the
  string→index mapping lives in the adapter / run manifest, outside the
  kernel (keeps the module core-only; the equality decision is a `Nat` beq).
* Cause precedence is FIXED (ineligibleBasis → uncertified → wrongModel →
  wrongLoop → belowThreshold): identity/basis defects are provenance defects;
  the threshold is a magnitude judgment on an already-trusted number. The
  order is deterministic and export-stable, mirrored literally in the Python
  mirror and the frozen vectors.
* Strict mode is the only mode: `certified = false` NEVER decides (no lax
  variant — recorded as a conscious non-feature).
* Loop/model identity of a response is call-site metadata
  (`loops_are_metadata` precedent), not type-level provenance.

Axiom footprint: `[propext]` only (verified by `#print axioms` in the slice
probe) — stricter than the repo-wide policy, per the issue text.
-/

namespace TypedDecision

/-- Basis of a confidence claim: derived from a declared distribution, or
self-reported by the model (R6 arm-B). The two classes carry DIFFERENT
eligibility semantics, hence a sum type and per-constructor lemmas. -/
inductive ConfidenceBasis where
  | declaredDist        -- confidence derived from a declared distribution
  | elicitedSelfReport  -- confidence self-reported by the model (R6 arm-B)
  deriving DecidableEq -- axiom-free; the frozen export decides on it

/-- Provenance calibration: the threshold, loop and model pins a confidence
claim must match to be eligible. `tau_le_100` is part of the STRUCTURE — a
calibration with tau > 100 is unrepresentable. -/
structure ProvenanceCalib where
  qtype : QType
  tau : Nat
  loopIdx : Nat
  modelPin : Nat
  basis : ConfidenceBasis
  certified : Bool
  tau_le_100 : tau ≤ 100

/-- Deferral causes, precedence-fixed (see module docstring): the gate reports
the FIRST failing check, so the cause tag is deterministic given the inputs. -/
inductive ProvenanceCause where
  | ineligibleBasis
  | uncertified
  | wrongModel
  | wrongLoop
  | belowThreshold

/-- Gate outcome: eligibility only. `decide` means the caller's per-contract
gate decides the payload; `defer c` names the precedence-first provenance
defect. -/
inductive ProvenanceOutcome where
  | decide : ProvenanceOutcome
  | defer : (c : ProvenanceCause) → ProvenanceOutcome

/-- The provenance gate. Reads the response's loop/model identity from the
call site (adapter metadata) and the calibration's pins; first failing check
wins. -/
def gateProvenance (calib : ProvenanceCalib)
    (conf : Pct) (respLoop respModel : Nat) : ProvenanceOutcome :=
  match calib.basis, calib.certified with
  | .elicitedSelfReport, _ => .defer .ineligibleBasis
  | .declaredDist, false => .defer .uncertified
  | .declaredDist, true =>
    if respModel = calib.modelPin then
      if respLoop = calib.loopIdx then
        if calib.tau ≤ conf then .decide
        else .defer .belowThreshold
      else .defer .wrongLoop
    else .defer .wrongModel

/-! ### Branch equalities

The gate's five outcomes as unconditional equalities under the matching
hypotheses — the reusable spine of every theorem below and of the frozen
`prov_*` export (slice 2 of #63 computes the vectors THROUGH these). -/

theorem gate_elicited (calib : ProvenanceCalib) (conf : Pct) (loop model : Nat)
    (hB : calib.basis = .elicitedSelfReport) :
    gateProvenance calib conf loop model = .defer .ineligibleBasis := by
  simp [gateProvenance, hB]

theorem gate_uncertified (calib : ProvenanceCalib) (conf : Pct) (loop model : Nat)
    (hC : calib.certified = false) (hB : calib.basis = .declaredDist) :
    gateProvenance calib conf loop model = .defer .uncertified := by
  simp [gateProvenance, hC, hB]

theorem gate_full (calib : ProvenanceCalib) (conf : Pct) (loop model : Nat)
    (hB : calib.basis = .declaredDist) (hC : calib.certified = true)
    (hM : model = calib.modelPin) (hL : loop = calib.loopIdx)
    (hT : calib.tau ≤ conf) :
    gateProvenance calib conf loop model = .decide := by
  simp [gateProvenance, hB, hC, hM, hL, hT]

theorem gate_wrongModel (calib : ProvenanceCalib) (conf : Pct) (loop model : Nat)
    (hB : calib.basis = .declaredDist) (hC : calib.certified = true)
    (hM : model ≠ calib.modelPin) :
    gateProvenance calib conf loop model = .defer .wrongModel := by
  simp [gateProvenance, hB, hC, hM]

theorem gate_wrongLoop (calib : ProvenanceCalib) (conf : Pct) (loop model : Nat)
    (hB : calib.basis = .declaredDist) (hC : calib.certified = true)
    (hM : model = calib.modelPin) (hL : loop ≠ calib.loopIdx) :
    gateProvenance calib conf loop model = .defer .wrongLoop := by
  simp [gateProvenance, hB, hC, hM, hL]

theorem gate_below (calib : ProvenanceCalib) (conf : Pct) (loop model : Nat)
    (hB : calib.basis = .declaredDist) (hC : calib.certified = true)
    (hM : model = calib.modelPin) (hL : loop = calib.loopIdx)
    (hT : ¬ (calib.tau ≤ conf)) :
    gateProvenance calib conf loop model = .defer .belowThreshold := by
  simp [gateProvenance, hB, hC, hM, hL, hT]

/-! ### The contract theorems (issue AC 1) -/

/-- Elicited basis never decides — for ALL conf, including the boundary
`conf = 100` with `tau = 0` (pinned in the frozen vectors too). This is the
confidence-laundering case the gate exists to close. -/
theorem elicited_never_decides (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat) (hB : calib.basis = .elicitedSelfReport) :
    gateProvenance calib conf loop model ≠ .decide := by
  rw [gate_elicited calib conf loop model hB]
  intro hEq
  exact absurd hEq (by simp)

/-- Uncertified never decides: strict mode is the only mode — there is no lax
variant to fall back on, by construction. -/
theorem uncertified_never_decides (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat) (hC : calib.certified = false) :
    gateProvenance calib conf loop model ≠ .decide := by
  cases hb : calib.basis with
  | declaredDist =>
    rw [gate_uncertified calib conf loop model hC hb]
    intro hEq
    exact absurd hEq (by simp)
  | elicitedSelfReport =>
    rw [gate_elicited calib conf loop model hb]
    intro hEq
    exact absurd hEq (by simp)

/-- Wrong model defers with the precedence-exact tag. The exactness is
conditional on the earlier precedence checks passing (basis declared,
certified) — with `elicitedSelfReport` the tag is `ineligibleBasis` per the
fixed order, so the statement carries the two guard hypotheses. -/
theorem wrong_model_precedence (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat) (hB : calib.basis = .declaredDist)
    (hC : calib.certified = true) (hM : model ≠ calib.modelPin) :
    gateProvenance calib conf loop model = .defer .wrongModel :=
  gate_wrongModel calib conf loop model hB hC hM

/-- Some cause, for ALL mismatching model/loop inputs (whichever earlier
precedence checks apply); the exact-cause half is
`wrong_model_precedence` — the mismatch hypothesis alone does not fix the
tag, the precedence order does. -/
theorem wrong_model_or_loop_never_decides (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat)
    (h : model ≠ calib.modelPin ∨ loop ≠ calib.loopIdx) :
    ∃ c, gateProvenance calib conf loop model = .defer c := by
  rcases h with hM | hL
  · cases hb : calib.basis with
    | declaredDist =>
      cases hc : calib.certified with
      | true => exact ⟨.wrongModel, gate_wrongModel calib conf loop model hb hc hM⟩
      | false => exact ⟨.uncertified, gate_uncertified calib conf loop model hc hb⟩
    | elicitedSelfReport => exact ⟨.ineligibleBasis, gate_elicited calib conf loop model hb⟩
  · cases hb : calib.basis with
    | declaredDist =>
      cases hc : calib.certified with
      | true =>
        by_cases hM : model = calib.modelPin
        · exact ⟨.wrongLoop, gate_wrongLoop calib conf loop model hb hc hM hL⟩
        · exact ⟨.wrongModel, gate_wrongModel calib conf loop model hb hc hM⟩
      | false => exact ⟨.uncertified, gate_uncertified calib conf loop model hc hb⟩
    | elicitedSelfReport => exact ⟨.ineligibleBasis, gate_elicited calib conf loop model hb⟩

/-- Iff characterization of eligibility — THE reusable contract other layers
compose with: the gate decides iff basis is declared-dist, certification
holds, BOTH pins match, and the threshold is met. -/
theorem gateProvenance_conforming (calib : ProvenanceCalib) (conf : Pct)
    (loop model : Nat) :
    gateProvenance calib conf loop model = .decide ↔
      calib.basis = .declaredDist ∧ calib.certified = true ∧
      model = calib.modelPin ∧ loop = calib.loopIdx ∧ calib.tau ≤ conf := by
  constructor
  · intro h
    cases hb : calib.basis with
    | declaredDist =>
      cases hc : calib.certified with
      | true =>
        by_cases hM : model = calib.modelPin
        · by_cases hL : loop = calib.loopIdx
          · by_cases hT : calib.tau ≤ conf
            · exact ⟨rfl, rfl, hM, hL, hT⟩
            · rw [gate_below calib conf loop model hb hc hM hL hT] at h
              exact absurd h (by simp)
          · rw [gate_wrongLoop calib conf loop model hb hc hM hL] at h
            exact absurd h (by simp)
        · rw [gate_wrongModel calib conf loop model hb hc hM] at h
          exact absurd h (by simp)
      | false =>
        rw [gate_uncertified calib conf loop model hc hb] at h
        exact absurd h (by simp)
    | elicitedSelfReport =>
      rw [gate_elicited calib conf loop model hb] at h
      exact absurd h (by simp)
  · intro h
    exact gate_full calib conf loop model h.1 h.2.1 h.2.2.1 h.2.2.2.1 h.2.2.2.2

/-! ### Frozen-vector fixtures (slice 2 of #63)

Named calibrations shared verbatim by the frozen `prov_*` export and its
Python mirror's drift targets. `provConf` is a NAMED response-side
confidence fixture: the gate consumes `conf : Pct` directly (the payload
decision stays with the per-contract `gate*` family, per the module
docstring), so no response structure is constructed here.

Standing negative-case rule (design note D-K-7), pinned by construction:
`provTau = provConf - 1`, so every non-threshold cause below is exported
at a threshold that WOULD decide on its own — the vectors test
provenance, not the threshold. `provTauHi > provConf` isolates the
below-threshold cause the same way. -/

def provConf : Pct := 55

def provTau : Nat := 54

def provTauHi : Nat := 80

def provLoop : Nat := 3

def provModel : Nat := 2

/-- The full-contract calibration: declared dist, certified, τ one below
the fixture confidence, both pins at the fixture identity. -/
def provCalib : ProvenanceCalib where
  qtype := .choice
  tau := provTau
  loopIdx := provLoop
  modelPin := provModel
  basis := .declaredDist
  certified := true
  tau_le_100 := by decide

/-- The elicited twin at the SAME pins — the basis defect in isolation. -/
def provCalibElicited : ProvenanceCalib where
  qtype := .choice
  tau := provTau
  loopIdx := provLoop
  modelPin := provModel
  basis := .elicitedSelfReport
  certified := true
  tau_le_100 := by decide

/-- The laundering boundary (D-K-6): elicited basis, conf 100, τ 0 — a
DECLARED claim with these numbers would decide; elicited never does. -/
def provCalibElicitedHi : ProvenanceCalib where
  qtype := .choice
  tau := 0
  loopIdx := provLoop
  modelPin := provModel
  basis := .elicitedSelfReport
  certified := true
  tau_le_100 := by decide

/-- The uncertified twin — strict mode's only path for a declared claim
whose certification is missing. -/
def provCalibUncert : ProvenanceCalib where
  qtype := .choice
  tau := provTau
  loopIdx := provLoop
  modelPin := provModel
  basis := .declaredDist
  certified := false
  tau_le_100 := by decide

/-- The below-threshold twin: provenance-clean, τ above the fixture
confidence, so the threshold cause is isolated. -/
def provCalibHi : ProvenanceCalib where
  qtype := .choice
  tau := provTauHi
  loopIdx := provLoop
  modelPin := provModel
  basis := .declaredDist
  certified := true
  tau_le_100 := by decide

end TypedDecision
