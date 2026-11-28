# Related work and positioning (recorded 2026-11, issue #32)

Purpose: record the 2026-11 prior-art scan once, so future reviews stop
re-deriving it. Each entry states what the work does and what it lacks
**for this repo's goal**. Every claim below is checkable against the
linked abstract/README — one line per fact, no paraphrased abstracts.

## Positioning statement

None of the works below formalizes a typed per-question contract family
(`ResponseFor : QType -> Type`) with confidence/loop-provenance binding
and gate semantics as machine-checked Lean definitions backed by a
frozen conformance bridge (Lean export → frozen vectors → independent
Python mirror). The supervisory layer (Layer 2-3, A1–A4) is adjacent to
LeanGuard but consumes typed, gate-checked responses with loop
provenance rather than raw tool calls. Stated once, without marketing.

## Runtime guardrails and verified planning for LLM agents

- **LeanGuard** (arXiv:2611.02332) — checks every proposed tool call
  against a Lean 4 policy (state predicates + scoped past-time temporal
  operators) before it reaches the environment; evaluation is
  fail-closed and the decision procedure is proved equivalent to a
  LeanLTL semantics. Lacks: a typed per-question decision-contract
  layer — it consumes raw calls, not gate-checked responses with loop
  provenance. Closest neighbor; the difference is positioned explicitly.
  https://arxiv.org/abs/2611.02332
- **Soteria** (arXiv:2611.17880) — reconciles safety and utility through
  hierarchical plans formally verified against specifications before any
  tool invocation, with the verified plan doubling as runtime-enforcement
  guidance when unsafe actions are blocked. Lacks: a confidence-
  calibration contract layer; operates on plans and tool calls.
  https://arxiv.org/abs/2611.17880
- **Agent-C** (arXiv:2512.23738) — enforces formal temporal safety
  properties during token generation: a DSL compiled to first-order
  logic, SMT-checked against the call trace, with constrained
  generation producing a compliant alternative when the model attempts a
  non-compliant tool call. Lacks: per-question typed decision contracts
  and confidence gating.
  https://arxiv.org/abs/2512.23738
- **VEPA** (arXiv:2610.12813) — a lifelong guardrail as an evolving
  formal policy of executable symbolic rules over typed agent events;
  an LLM proposes policy patches, a deterministic verifier accepts only
  structurally valid conflict-free policies, and an evidence-aware
  authority layer gates activation. Lacks: machine-checked proofs of the
  policy semantics and any confidence/provenance contract.
  https://arxiv.org/abs/2610.12813
- **ToolGate** (arXiv:2601.04688) — forward execution over an explicit
  symbolic state (typed key-value mapping) where each tool carries a
  Hoare-style pre/postcondition; the precondition gates invocation, the
  postcondition decides whether a result may be committed. Lacks: a
  per-question confidence contract; the state evolves from tool results,
  not from gate-checked model decisions.
  https://arxiv.org/abs/2601.04688
- **MFOTL/MonPoly offline monitoring** (arXiv:2610.09793) — replays
  recorded agent trajectories (AgentDojo, STAC) through the unmodified
  MonPoly monitor under metric first-order temporal logic. Its finding
  that provenance-aware policies discriminate better, and that BINDING
  PROVENANCE TO THE LOOKUP THAT PRODUCED IT closes a planted-line
  evasion, independently supports this repo's loop-provenance design
  (`confidenceLoopIdx`): the binding must travel with the data.
  https://arxiv.org/abs/2610.09793

## MDP formalizations (the P2 direction, issue #31)

- **MDPLib** (github.com/formalproofs/MDPLib) — Lean formalization of
  MDP theory (tabular MDPs, `Findist`, robust/risk-averse variants).
  Recorded build facts (verified 2026-11, issue #31): latest Reservoir
  build on Lean v4.34.0-rc2 (repo pinned 4.36.0, core-only, zero deps),
  `MDPLib/Risk/CVaR.lean` a stub upstream. Not a decision-contract
  layer; pulling it in would end the core-only discipline.
  https://github.com/formalproofs/MDPLib
- **LeanEconomics/DynamicProgramming** — dynamic-programming results in
  Lean (recorded in the #31 scan as a 176-theorem checked
  formalization of Sargent-Stachurski ch. 5; finite-state /
  Markov-decision-process chapters). Dependency weight vs core-only
  assessed in the #31 spike, not here.
  https://github.com/LeanEconomics/DynamicProgramming
- **Schäffeler & Abdulaziz, AAAI-23** — formally verified executable
  value/policy iteration and backward induction for tabular MDPs in
  Isabelle/HOL (AFP: `MDP-Algorithms`). Different prover — not an option
  for a Lean core-only repo; recorded here so the alternative is not
  re-derived. https://ojs.aaai.org/index.php/AAAI/article/view/26759
  (AFP entry: https://isa-afp.org/entries/MDP-Algorithms.html)

## Typed-decision literature (the ecosystem this repo formalizes)

- **Narrow Decision Models** (arXiv:2610.25553) — System-1 architecture
  answering typed questions (Choice / Score / Noul) with calibrated
  probabilities over caller-supplied options, trained per organization;
  the model interface whose contract semantics this repo formalizes.
  https://arxiv.org/abs/2610.25553
- **Decision-gate benchmarking** (arXiv:2610.00346) — one harness sends
  the same semantic requests to System One decision models, trained
  classifiers and generative LLMs and scores them on decision-gate
  items; establishes that the gate consumer needs a declared option plus
  a thresholdable probability. Empirical accuracy claims, no contracts.
  https://arxiv.org/abs/2610.00346
- **"Confidence Is Not a Promise"** (arXiv:2610.36311) — audits what a
  returned probability licenses: a threshold chosen by point estimate
  breaks a promised accuracy bound on most evaluations while
  Learn-then-Test keeps it; a gate's promise must be checked on data
  like its traffic. This repo's standing rule — accuracy/calibration
  claims are empirical prose, never theorems — follows the same split.
  https://arxiv.org/abs/2610.36311
- **Language gaps in confidence gates** (arXiv:2610.37688) — one
  confidence threshold yields unequal coverage across languages in
  typed decision interfaces; frames the confidence gate as selective
  prediction with a reject option (Chow 1970). Empirical coverage
  results; no formal gate semantics.
  https://arxiv.org/abs/2610.37688
- **Laya recalibration recipe** (arXiv:2611.16499) — a five-step
  hands-on recipe (measure, diagnose, fit, validate, deploy) for
  recalibrating a typed-decision model's confidence scores, showing
  pooled vs bucket-macro ECE divergence across option-count buckets.
  Calibration practice; orthogonal to the contract/gate formalization.
  https://arxiv.org/abs/2611.16499

## Provenance of this scan

- Every arXiv identifier above was re-verified against its abstract
  page on 2026-11-28 (title and the specific property claimed match).
- The MDPLib / LeanEconomics build facts are recorded from the #31
  spike scan (concrete build attempts live in the #31 report, not
  here); this file does not restate them as independently re-verified.
- Agent-C and VEPA had no identifiers in the original scan (issue #32
  body); identifiers 2512.23738 and 2610.12813 were located and verified
  during the write-up of this file.
