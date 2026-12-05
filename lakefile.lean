import Lake
open Lake DSL

/-- Machine-checked contract spec for typed decision engines
(System 1 through System 1.5). Core Lean only — no Mathlib,
no external dependencies; `lake build` after `elan` installs
the pinned toolchain. -/
package «typed_decision» where

@[default_target]
lean_lib «TypedDecision» where

/-- The native kernel binary (#63 slice 2a, D-K-8): the proved decision
core (`verifyPolicy`) behind a thin unproven shell. `supportInterpreter
:= false` first per the slice plan — enabled only if the smoke
reduction fails; the choice and its latency effect are recorded in the
as-built notes. -/
@[default_target]
lean_exe «tds-kernel» where
  root := `KernelMain
  supportInterpreter := false
