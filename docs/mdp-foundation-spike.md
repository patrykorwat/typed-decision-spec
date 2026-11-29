# Spike report: MDP foundation compatibility (#31)

Date: 2026-11-28. Scope: decide whether an experimental
`typed-decision-mdp` package can reuse an existing Lean formalization of
MDPs, or must be core-only by hand. Method: concrete build attempts of each
candidate (fresh clone, its own pinned toolchain, full `lake build`, logs
kept), plus a core-only probe measuring what the hand-written alternative
costs. No core module was touched; all experiments ran in a scratch
directory outside the repository.

## Decision (recorded)

**NONE — defer any MDP foundation dependency.** Neither candidate can be
pulled into `typed-decision-spec` without dragging in full Mathlib and a
toolchain mismatch; the finite-horizon exact-Nat machinery this repo would
actually need is cheap to write by hand (measured: ~100 lines for the
mechanical core). If finite-horizon expected-cost optimization is ever
built, it should be a core-only experimental package using DP-MDP and
MDPLib as *references only*. If a later milestone needs infinite-horizon /
discounted theory (contractions, Howard policy iteration), the DP-MDP
library is the only real Lean option — that would be a separate, explicit
decision to accept Mathlib.

## Compatibility matrix

| Candidate | Pinned toolchain | Dependencies | Build at pinned rev | Reusable without Mathlib? |
| --- | --- | --- | --- | --- |
| formalproofs/MDPLib | `leanprover/lean4:v4.35.0-rc2` | mathlib (rev `a218e50f`), checkdecls, doc-gen4 | **FAILS at HEAD** (missing files, below); modules that do build carry **7 `sorry` warnings** | No — `Findist` is `Field W`-typed over `FinEnum Ω` via Mathlib `Finset`/`FinEnum` |
| LeanEconomics/DynamicProgramming `FiniteStates/MarkovDecisionProcesses` | `leanprover/lean4:v4.34.0` | mathlib `v4.34.0` | **SUCCESS** (2330 jobs, zero sorries) | No — the model is ℝ-valued (contraction mappings, `(I − βP_σ)⁻¹r_σ`), 176 theorems, Mathlib throughout |
| Isabelle/HOL (Schäffeler & Abdulaziz, AAAI-23) | n/a | n/a | not attempted | No — different prover; our conformance bridge (frozen vectors, CI) is machine-checked by the Lean 4 kernel, and an Isabelle result would be an unverifiable citation inside the bridge, exactly the position this repo records for external claims |

### Build attempt 1: MDPLib (formalproofs/MDPLib, HEAD 2026-11-28)

`lakefile.toml` (excerpt):

```toml
[[require]]
name = "checkdecls"
git = "https://github.com/PatrickMassot/checkdecls.git"

[[require]]
name = "«doc-gen4»"
git = "https://github.com/leanprover/doc-gen4"
rev = "main"

[[require]]
name = "mathlib"
scope = "leanprover-community"
```

`lean-toolchain`: `leanprover/lean4:v4.35.0-rc2`.

`lake build` from a fresh clone (log kept as `mdplib_build.log`, 1877
lines): Mathlib at the pinned rev builds (3,111 jobs). MDPLib's own modules
also build, but with `sorry` warnings:

```
warning: MDPLib/Probability/Quantile.lean:182:8: declaration uses `sorry`
warning: MDPLib/Probability/Quantile.lean:193:8: declaration uses `sorry`
warning: MDPLib/MDP/Histories.lean:226:8: declaration uses `sorry`
warning: MDPLib/MDP/Histories.lean:228:8: declaration uses `sorry`
warning: MDPLib/MDP/Histories.lean:230:8: declaration uses `sorry`
warning: MDPLib/MDP/Histories.lean:299:8: declaration uses `sorry`
warning: MDPLib/MDP/Histories.lean:366:8: declaration uses `sorry`
```

Line 366 is the `length_of_mem_histories` lemma already flagged in the
issue. The build then fails at the library root:

```
✖ [3022/3103] Running MDPLib.Probability.Convexity
error: no such file or directory (error code: 2)
  file: /…/MDPLib/MDPLib/Probability/Convexity.lean
✖ [3024/3105] Running MDPLib.Probability.StdSimplex
error: no such file or directory (error code: 2)
  file: /…/MDPLib/MDPLib/Probability/StdSimplex.lean
error: MDPLib.lean: bad import 'MDPLib.Probability.Convexity'
error: MDPLib.lean: bad import 'MDPLib.Probability.StdSimplex'
error: Main.lean: bad import 'MDPLib'
Some required targets logged failures:
- MDPLib.Probability.Convexity
- MDPLib.Probability.StdSimplex
- MDPLib
- Main
- mdplib:exe
error: build failed
```

I.e. `MDPLib.lean` imports two files (`Probability/Convexity.lean`,
`Probability/StdSimplex.lean`) that are **absent from the repository
tree** — the HEAD revision does not build even under its own pinned
toolchain. `MDPLib/Risk/CVaR.lean` contains no definitions or proofs at
all: it is a 27-line comment block ("groundwork notes") recording what a
CVaR development would need.

### Build attempt 2: LeanEconomics/DynamicProgramming, `FiniteStates/MarkovDecisionProcesses`

`lean-toolchain`: `leanprover/lean4:v4.34.0`. `lakefile.toml` (excerpt):

```toml
[[require]]
name = "mathlib"
git = "https://github.com/leanprover-community/mathlib4.git"
rev = "v4.34.0"
```

`lake build` from a fresh clone (log kept as `dpmdp_build.log`, 1009
lines): **Build completed successfully (2330 jobs)**, exit 0, zero
`declaration uses sorry` warnings. All eight library modules
(`Basics`, `MDP`, `Bellman`, `Refactoring`, `Examples`, `Applications`,
`ExpectedValue`, `Gumbel`) build. This is a high-quality, reproducible
formalization — but of the *infinite-horizon discounted* theory in ℝ
(value functions as elements of `ℝ^X`, β-contractions, Howard policy
iteration), which is a different (and much heavier) object than the
finite-horizon exact-integer selection this repo needs.

### Attempt 3: candidates under this repo's toolchain (4.36.0, core-only)

`typed-decision-spec` pins `leanprover/lean4:v4.36.0` with zero
dependencies. A lake `require` of either candidate from the main lakefile
compiles the dependency with the **root project's** toolchain, so the
pinned Mathlib revisions would have to build under 4.36.0. Concrete probe
against the 4.35.0-rc2-built Mathlib oleans:

```
$ elan run leanprover/lean4:v4.36.0 lake env lean /tmp/probe436.lean
/tmp/probe436.lean:1:0: error: failed to read file
'…/.lake/packages/mathlib/.lake/build/lib/lean/Mathlib/Order/Basic.olean',
incompatible header
```

(`probe436.lean` = `import Mathlib.Order.Basic`). The pinned oleans are
unusable under 4.36.0; pulling either candidate in would force a **full
Mathlib source build under 4.36.0** (hours of CI time per cold cache, and
the compatibility of those specific Mathlib revisions with 4.36.0 is
untested — likely elaboration churn in Mathlib itself). This alone rules
out any dependency in the main lakefile for an experimental P2 package.

## Core-only probe: what the hand-written route costs

Probe file: exact-Nat finite-horizon backward induction, no imports,
Lean 4.36.0 core only (full source in the appendix). 5 states (`Fin 5`),
3 actions (`Fin 3`), per-distribution weights summing to 100 (mirrors the
repo's `Pct` discipline), values kept as exact Nat numerators, argmin with
first-declared tie-break (mirrors the act contract).

**Measured**: 102 lines, ~1.7 s compile, 0 errors, 6 named theorems
(`evScaled_nonneg`, `bestOf3_is_min`, `Q_ge_cost`, `step_ge_cost`,
`div100_exact_of_mod`, `wsum_mod100`). Tactics used: `simp`, `omega`,
`decide`, `rfl`, `split`, list induction — all core.

**Key finding (costs real proof effort)**: the scaled formulation mixes
scales across steps — with weights out of 100 and values scaled by 100,
each induction step multiplies the scale by another factor of 100, so a
single-scale exact value vector requires dividing the weighted EV back by
100 per step. That division is exact only under a divisibility invariant
(integer costs ⇒ every value ≡ 0 mod 100, hence every weighted sum ≡ 0
mod 100), which must be *proved*: `wsum_mod100` +
`div100_exact_of_mod` ≈ 25 of the probe's 102 lines. A naive port of the
repo's `exactCostNum` pattern without this lemma produces the mixed-scale
sum (the probe's `#eval` output demonstrates it: `V3 = 5050500` is a
sum of terms with different implied scales, not a clean scaled value).

**Cost estimate for a full 5–10-state demo** (per the issue's acceptance
criterion; estimate, extrapolated from the probe): the mechanical core
(distribution structure + invariants, exact EV, argmin-with-tie-break,
induction steps, divisibility invariant) is measured at ~100–150 lines.
A demo with per-(state, action) transition distributions as named data, a
policy-extraction lemma (argmin witness), and a finite-horizon
Bellman-optimality statement lands at roughly **300–500 lines** —
dominated by the optimality lemma and tie-break policy lemmas, not by the
backward induction itself, which is plain recursion on the horizon. All of
it stays inside core-only discipline (`Pct = Nat`, no floats, no Mathlib).

## What is reusable, what is not

* **MDPLib `Findist`** — conceptually the closest to this repo's
  distributions (finite support, weights, computability guards), but
  typed over `Field W` with `FinEnum Ω` and Mathlib `Finset` machinery.
  Not extractable without Mathlib; the sorry-heavy state of `Histories.lean`
  and the missing-file breakage at HEAD make it unattractive even as a
  vendored snapshot. **Reference only.**
* **DP-MDP** — the quality bar is high (builds clean, zero sorries), and
  it is the right *reference* for Bellman/Howard statements if the
  experimental package ever needs to state optimality. Not reusable as a
  dependency without Mathlib, and its ℝ-valued contraction framework is a
  different theory layer than exact-Nat finite-horizon selection.
  **Reference only.**
* **Isabelle/HOL (AAAI-23)** — not an option: a verified result in a
  different prover cannot participate in this repo's Lean-kernel-checked
  bridge (frozen vectors, CI); it would be a citation, not a dependency.
* **Hand-written core-only** — viable and cheap for the actual need;
  probe measurements above.

## Reproducibility

```
git clone --depth 1 https://github.com/formalproofs/MDPLib.git
cd MDPLib && lake build        # fails at HEAD; see log excerpt above
git clone --depth 1 https://github.com/LeanEconomics/DynamicProgramming.git
cd DynamicProgramming/FiniteStates/MarkovDecisionProcesses && lake build   # success, 2330 jobs
```

Both attempts on 2026-11-28, fresh clones, toolchains auto-installed by
elan from the repositories' `lean-toolchain` files. Full logs retained in
the agent workspace (not committed — they are ~2,000 lines each); the
excerpts above are verbatim.

## Appendix: core-only probe source

102 lines, compiles clean with `lean` alone (no lake project needed):

```lean
/-!
  Core-only probe for #31: exact-Nat finite-horizon MDP backward induction.
  No imports (Lean core only, v4.36.0). 5 states (Fin 5), 3 actions (Fin 3),
  transition weights per (state, action) as a List (Fin 5 × Nat) summing to 100,
  costs as exact Nat (scaled: values kept as numerators over 100, no division).
  Backward induction V_0 = 0, V_{t+1}(s) = min_a (100*cost(s,a) + Σ w·V_t(s')).
  Measures the hand-written cost: lines, lemmas, compile time.
-/

def W := 100  -- weight scale (mirrors repo Pct discipline)

structure Dist (n : Nat) where
  entries : List (Fin n × Nat)
  sum_ok : (entries.map Prod.snd).sum = W
deriving Repr

/-- Exact scaled EV over a distribution against a value vector (numerators). -/
def evScaled (n : Nat) (v : Fin n → Nat) (d : Dist n) : Nat :=
  d.entries.foldl (fun acc p => acc + p.2 * v p.1) 0

theorem evScaled_nonneg (n : Nat) (v : Fin n → Nat) (l : List (Fin n × Nat)) :
    0 ≤ l.foldl (fun acc p => acc + p.2 * v p.1) 0 := by
  induction l with
  | nil => simp
  | cons h t ih => simp [List.foldl_cons]

def demoDist : Dist 5 :=
  ⟨[(0, 60), (1, 30), (3, 10)], by decide⟩

def costMat : Fin 5 → Fin 3 → Nat := fun _ _ => 5  -- flat costs for the probe

def V0 : Fin 5 → Nat := fun _ => 0

def Q (v : Fin 5 → Nat) (s : Fin 5) (a : Fin 3) : Nat :=
  100 * costMat s a + evScaled 5 v (demoDist)

/-- min over 3 actions with first-declared tie-break (argmin). -/
def bestOf3 (x y z : Nat) : Nat × Fin 3 :=
  if x ≤ y then
    if x ≤ z then (x, 0) else (z, 2)
  else
    if y ≤ z then (y, 1) else (z, 2)

def step (v : Fin 5 → Nat) (s : Fin 5) : Nat × Fin 3 :=
  bestOf3 (Q v s 0) (Q v s 1) (Q v s 2)

/-- Exact per-step formulation: EV of the scaled value vector divided back by 100.
    Exact (no floor) IFF the weighted sum is divisible by 100 — a divisibility
    invariant that must be PROVED (costs integer ⇒ V_t ≡ 0 mod 100). -/
def evDiv (n : Nat) (v : Fin n → Nat) (d : Dist n) : Nat :=
  (d.entries.foldl (fun acc p => acc + p.2 * v p.1) 0) / 100

theorem div100_exact_of_mod (x : Nat) (h : x % 100 = 0) : (x / 100) * 100 = x := by
  have h1 := Nat.div_add_mod x 100
  have h2 := Nat.mod_lt x (by omega : 0 < 100)
  omega

/-- Divisibility invariant: if every entry of v is ≡ 0 (mod 100) (i.e. v is a
    scaled value vector), the weighted sum ≡ 0 (mod 100). -/
def wsum (n : Nat) (v : Fin n → Nat) (l : List (Fin n × Nat)) : Nat :=
  (l.map (fun p => p.2 * v p.1)).sum

theorem wsum_mod100 (l : List (Fin 5 × Nat)) (v : Fin 5 → Nat)
    (hv : ∀ i, v i % 100 = 0) : wsum 5 v l % 100 = 0 := by
  induction l with
  | nil => simp [wsum]
  | cons h t ih =>
    simp only [wsum, List.map_cons, List.sum_cons]
    have h0 : v h.1 % 100 = 0 := hv h.1
    have hkey : v h.1 = 100 * (v h.1 / 100) := by
      have := Nat.div_add_mod (v h.1) 100; omega
    have hp : (h.2 * v h.1) % 100 = 0 := by
      rw [hkey, Nat.mul_left_comm]
      exact Nat.mul_mod_right _ _
    simp only [wsum] at ih
    omega

def V1 : Fin 5 → Nat := fun s => (step V0 s).1
def V2 : Fin 5 → Nat := fun s => (step V1 s).1
def V3 : Fin 5 → Nat := fun s => (step V2 s).1

-- Probe checks: the machinery computes, the tie-break is deterministic.
#eval (V3 0, V3 1, V2 4, (step V1 2).2)

theorem bestOf3_is_min (x y z : Nat) : (bestOf3 x y z).1 = min x (min y z) := by
  unfold bestOf3
  split <;> split <;> simp <;> omega

theorem Q_ge_cost (v : Fin 5 → Nat) (s : Fin 5) (a : Fin 3) :
    100 * costMat s a ≤ Q v s a := by
  unfold Q evScaled costMat
  have h := evScaled_nonneg 5 v demoDist.entries
  omega

theorem step_ge_cost (v : Fin 5 → Nat) (s : Fin 5) :
    100 * costMat s 0 ≤ (step v s).1 := by
  unfold step
  have h := bestOf3_is_min (Q v s 0) (Q v s 1) (Q v s 2)
  have h0 := Q_ge_cost v s 0
  have heq : Q v s 0 = Q v s 1 ∧ Q v s 1 = Q v s 2 := ⟨rfl, rfl⟩
  rw [h]
  omega
```
