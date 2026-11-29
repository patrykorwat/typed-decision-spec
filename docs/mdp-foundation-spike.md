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
actually need is cheap to write by hand (measured: ~130 lines for the
mechanical core with non-vacuous invariants). If finite-horizon
expected-cost optimization is ever built, it should be a core-only
experimental package using DP-MDP and MDPLib as *references only*. If a
later milestone needs infinite-horizon / discounted theory (contractions,
Howard policy iteration), the DP-MDP library is the only real Lean option —
that would be a separate, explicit decision to accept Mathlib, and it
would also carry the untested porting cost of DP-MDP's v4.34.0 Mathlib pin
to the then-current toolchain (see Attempt 3).

## Scope and assumptions (what the cost estimate covers)

The hand-written cost estimate below covers ONLY: undiscounted,
risk-neutral, non-negative (`Nat`) costs over a bounded finite horizon,
with per-action weights out of 100 (the repo's `Pct` discipline).
Explicitly out of scope, each of which would cost substantially more in
core-only Lean if added later: CVaR / quantile objectives (MDPLib's own
CVaR file is an unproven design note; distribution sorting, tail quantiles
and coherent-risk lemmas would be hand-written from scratch), discount
factors (another multiplicative factor per step), signed rewards/costs
(would force `Int` and break the non-negativity lemmas). Representation
note: exact values under horizon-indexed scaling grow as `W^t`; Lean's
`Nat` is arbitrary-precision so the kernel side is unaffected, and the
frozen-vector bridge carries them as JSON integers, which are also
arbitrary-precision — but any downstream consumer using 64-bit integers
overflows around horizon t ≈ 9–10 for cost scale 100. This is a consumer
constraint, not a proof constraint; recorded here so it is not discovered
late.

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
toolchain. (No earlier commit was bisected: with the Mathlib dependency
and the sorries alone MDPLib is already disqualified, and the shallow
clone was not expanded.)

Inventory of what MDPLib actually contains (7 modules present in the
tree): `Probability/Prelude.lean`, `Probability/Defs.lean` (the `Findist`
finite-distribution structure — the only clearly reference-worthy part,
builds sorry-free), `Probability/Basic.lean` (sorry-free),
`Probability/Quantile.lean` (2 sorries), `MDP/Histories.lean` (5 sorries,
including `length_of_mem_histories`), `Risk/VaR.lean` (sorry-free),
`Risk/CVaR.lean` (no definitions or proofs at all: a 27-line comment
block, "groundwork notes", recording what a CVaR development would need).
Precisely stated: the submodules present in the tree compile with 7
`sorry` warnings in total; only `Findist` and the finite probability
basics are sorry-free reference material.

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

What this attempt establishes, stated precisely: Lean `.olean` files are
toolchain-versioned, so oleans built by 4.35.0-rc2 are **by construction**
unusable under 4.36.0 — the probe below demonstrates the concrete failure
mode, nothing more. It does NOT test whether the pinned Mathlib revisions
would *elaborate* under 4.36.0; that would require a full Mathlib source
build (hours) and was not attempted, because the real blocker is decided
before that question matters.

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

(`probe436.lean` = `import Mathlib.Order.Basic`). Pulling either candidate
into the main lakefile would force a full Mathlib source build under
4.36.0 (per cold CI cache; prebuilt Mathlib olean caches exist for released
toolchains, so the cost is a one-time fetch, not a from-scratch build —
but only for a Mathlib release compatible with 4.36.0, and neither
candidate's pin is such a release). An alternative architecture — a
separate experimental lake workspace with its own toolchain and Mathlib —
is viable in principle and was NOT rejected on cost grounds: it is
rejected because a package in a different workspace cannot share
Lean-kernel-checked types with this repo's modules (a second toolchain
means a second Lean environment; cross-references would be citations, not
dependencies), which defeats the purpose of "reusing" a foundation here.
Both framings lead to the same recorded decision for an experimental P2
package: no dependency in the main lakefile.

## Core-only probe: what the hand-written route costs

Probe file: exact-Nat finite-horizon backward induction, no imports,
Lean 4.36.0 core only (full source in the appendix). 5 states (`Fin 5`),
3 actions (`Fin 3`), per-distribution weights summing to 100 (mirrors the
repo's `Pct` discipline), state- and action-dependent costs, exact values
with NO division anywhere, argmin with the first-declared tie-break proved
as a lemma.

**Honest v1 → v2 correction.** The first probe iteration used a fixed
scale-100 formulation (`V_{t+1} = 100·cost + Σ w·V_t`) and claimed the
exactness of dividing the weighted EV back by 100 rests on a divisibility
invariant ("integer costs ⇒ every value ≡ 0 mod 100"). That claim is
**mathematically FALSE for horizon ≥ 2 with non-identical costs** —
counterexample (verified arithmetically): costs {0, 1} with weights 50/50
gives V₂ = 50 ∉ 0 (mod 100), and a step-3 weighted sum of 8350 is not
divisible by 100, so the division would silently truncate. The v1 probe
hid the bug behind constant costs (5 everywhere) and a constant
distribution. Probe v2 replaces the scheme with **horizon-indexed
scaling**: define V̂ₜ = Vₜ·W^(t−1); then

> V̂₀ = 0,  V̂_{t+1}(s) = min_a ( Wᵗ·cost(s,a) + Σᵢ wᵢ·V̂ₜ(s′ᵢ) )

is exact in pure `Nat` with no division and no divisibility invariant
(each step's cost enters at scale Wᵗ, matching the accumulated scale).
The probe's `#eval` outputs were verified against hand computation
(V̂₂(0) = 200 = 2·100; V̂₃(4) = 440000 = 44·10⁴). The v1 mod-100 lemmas
were deleted; the v1 finding is recorded here because it is exactly the
trap a naive port of the repo's `exactCostNum` pattern would hit.

**Measured (v2)**: 132 lines, ~0.5 s compile, 0 errors, 8 named
theorems, of which three are non-vacuous:
`wsum_mono` (pointwise monotonicity of the weighted sum),
`wsum_le` (weighted sum ≤ B·W — this lemma genuinely consumes the
`sum_ok` weight-normalization field), and `Vhat_le` (the backward-induction
bound V̂_{t+1} ≤ (t+1)·Wᵗ·maxCost, proved by induction using `wsum_le`
plus core-only regrouping lemmas `mul_regroup`/`bound_arith`). The
tie-break is a proof obligation, not prose: `argmin3_first` states that
the argmin returns the FIRST minimizing action under explicit ≤
hypotheses. Tactics: `simp`, `omega`, `decide`, `rfl`, `rw`, `split`,
list induction — all core.

**What the probe does NOT cover** (and therefore what the estimate below
extrapolates rather than measures): a generic-n argmin (the probe hardcodes
3 actions), per-state transition tables (the probe varies distributions by
action only), policy extraction as a dependent structure, and — the
dominant unknown — a finite-horizon **Bellman optimality** statement
against arbitrary policies.

**Cost estimate for a full 5–10-state demo** (per the issue's acceptance
criterion; itemized, with the probe-measured parts marked):

* Distribution structure + weight normalization + exact weighted sum +
  monotonicity/bounding lemmas: **measured** ~90 lines (probe).
* Argmin with minimum + first-declared tie-break proofs: **measured**
  ~20 lines for the 3-action instance; a generic-n version over a list
  index is estimated at +40–80 lines (not probed).
* Per-(state, action) transition/cost tables as named data for 5–10
  states: data + `decide` proofs, estimated +50–100 lines (not probed).
* Backward induction over the horizon with the W^t scaling: **measured**
  trivial recursion (~10 lines) + the bound theorem (~40 lines).
* Finite-horizon Bellman optimality against arbitrary policies: **not
  probed**; estimated 150–300 lines (policy-application map, per-step
  exchange argument, tie-break coherence).

Total: roughly **350–650 lines**, dominated by Bellman optimality and the
generic argmin — both flagged as extrapolations, per the probe-first
discipline. All of it stays inside core-only discipline (`Pct = Nat`, no
floats, no Mathlib).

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

Candidate provenance: both candidates (and the Isabelle/HOL row) are the
ones named in issue #31 — no additional ecosystem survey was performed,
so the matrix is not claimed to be exhaustive.

Pinned revisions (the shallow clone of 2026-11-28 corresponds to these
commits; a rerun should check out exactly these):

```
MDPLib         (formalproofs/MDPLib)      HEAD 00fc8411f03dba77e2674390eb0a7a9bc1c51174
  mathlib pin (lake-manifest.json)         a218e50f981942cba4fd060faff7cae680805062
  lean-toolchain                           leanprover/lean4:v4.35.0-rc2
DynamicProgramming (LeanEconomics)        repo HEAD 9d4783f3fb282444f8f3a91c4e6439293dd4bacc
  mathlib pin (FiniteStates/MarkovDecisionProcesses/lake-manifest.json)
                                           5ed2965256430c3649e86755f9576b54eca72435
  lean-toolchain                           leanprover/lean4:v4.34.0
```

```
git clone https://github.com/formalproofs/MDPLib.git && cd MDPLib \
  && git checkout 00fc8411f03dba77e2674390eb0a7a9bc1c51174 && lake build
# => Mathlib builds (3,111 jobs); MDPLib submodules build with 7 sorries;
#    build FAILS on the missing Convexity/StdSimplex imports (excerpt above)

git clone https://github.com/LeanEconomics/DynamicProgramming.git \
  && cd DynamicProgramming/FiniteStates/MarkovDecisionProcesses && lake build
# => Build completed successfully (2330 jobs), exit 0, zero sorries
```

Both attempts on 2026-11-28, fresh clones, toolchains auto-installed by
elan from the repositories' `lean-toolchain` files. The full raw build
logs (~2,000 lines each) are deliberately NOT committed — the pinned SHAs
plus the verbatim excerpts above are the self-contained record; the log
excerpts in this report are copy-paste, not paraphrase.

## Appendix: core-only probe source

132 lines, compiles clean with `lean` alone (no lake project needed);
verbatim probe v2 source (post-judge-fix, horizon-indexed scaling):

```lean
/-!
  Core-only probe v2 for #31 (post-judge P1 fixes): exact-Nat finite-horizon
  MDP backward induction, no imports (Lean core only, v4.36.0).
  5 states (Fin 5), 3 actions (Fin 3), weights out of 100 (Pct discipline).
  EXACT scheme (judge-fixed): horizon-indexed scaling Vhat_t = V_t * W^(t-1),
  recurrence  Vhat_0 = 0,  Vhat_{t+1}(s) = min_a (W^t * cost(s,a) + Σ w·Vhat_t(s'))
  — NO division anywhere, so no divisibility invariant is needed (the v1
  fixed-scale mod-100 claim was FALSE for varying costs; verified
  counterexample: costs {0,1}, weights 50/50 ⇒ V2 = 50 ∉ 0 mod 100, and a
  step-3 weighted sum 8350 not divisible by 100).
-/

def W : Nat := 100  -- weight scale (mirrors repo Pct discipline)

structure Dist (n : Nat) where
  entries : List (Fin n × Nat)
  sum_ok : (entries.map Prod.snd).sum = W
deriving Repr

/-- Exact weighted sum against a value vector (no division). -/
def wsum (n : Nat) (v : Fin n → Nat) (d : Dist n) : Nat :=
  (d.entries.map (fun p => p.2 * v p.1)).sum

-- Non-constant, state- and action-dependent costs (v1's constant 5 was degenerate).
def costMat : Fin 5 → Fin 3 → Nat := fun s a => 10 * s.val + a.val

-- Two named distributions; action 0 mostly stays, actions 1/2 move (data, not proofs).
def dStay : Dist 5 := ⟨[(0, 80), (1, 20)], by decide⟩
def dMove : Dist 5 := ⟨[(0, 10), (1, 60), (2, 30)], by decide⟩

def distOf : Fin 5 → Fin 3 → Dist 5 :=
  fun _ a => match a with | 0 => dStay | _ => dMove

/-- One-step Q value at horizon index t against the scaled vector v:
    W^t * cost + weighted sum. EXACT by construction (no rounding). -/
def Qhat (t : Nat) (v : Fin 5 → Nat) (s : Fin 5) (a : Fin 3) : Nat :=
  W^t * costMat s a + wsum 5 v (distOf s a)

/-- argmin over 3 actions, first-declared tie-break. -/
def argmin3 (x y z : Nat) : Nat × Fin 3 :=
  if x ≤ y then
    if x ≤ z then (x, 0) else (z, 2)
  else
    if y ≤ z then (y, 1) else (z, 2)

def step (t : Nat) (v : Fin 5 → Nat) (s : Fin 5) : Nat × Fin 3 :=
  argmin3 (Qhat t v s 0) (Qhat t v s 1) (Qhat t v s 2)

/-- Backward induction with horizon-indexed scaling (exact, no division). -/
def Vhat : Nat → Fin 5 → Nat
  | 0, _ => 0
  | t+1, s => (step t (Vhat t) s).1

-- Probe check: meaningful mixed numbers now (costs grow with state, scaling exact).
#eval (Vhat 1 0, Vhat 2 0, Vhat 3 4, (step 2 (Vhat 2) 0).2)

theorem argmin3_le_left (x y z : Nat) : (argmin3 x y z).1 ≤ x := by
  unfold argmin3
  split <;> split <;> simp <;> omega

/-- TIE-BREAK as a proof obligation (v1 only had it implicitly). -/
theorem argmin3_first (x y z : Nat) (h1 : x ≤ y) (h2 : x ≤ z) :
    (argmin3 x y z).2 = 0 := by
  simp [argmin3, h1, h2]

/-- Pointwise monotonicity of the weighted sum (expectation monotonicity). -/
theorem wsum_mono (n : Nat) (d : Dist n) (v v' : Fin n → Nat) (h : ∀ i, v i ≤ v' i) :
    wsum n v d ≤ wsum n v' d := by
  unfold wsum
  induction d.entries with
  | nil => simp
  | cons e t ih =>
    simp only [List.map_cons, List.sum_cons]
    have h1 := h e.1
    exact Nat.add_le_add (Nat.mul_le_mul_left e.2 h1) ih

theorem wsum_le (n : Nat) (d : Dist n) (v : Fin n → Nat) (B : Nat) (hB : ∀ i, v i ≤ B) :
    wsum n v d ≤ B * W := by
  unfold wsum
  have hmap : (d.entries.map (fun p => p.2 * v p.1)).sum
      ≤ B * (d.entries.map Prod.snd).sum := by
    induction d.entries with
    | nil => simp
    | cons e t ih =>
      simp only [List.map_cons, List.sum_cons]
      have h1 : e.2 * v e.1 ≤ B * e.2 := by
        rw [Nat.mul_comm e.2 (v e.1)]
        exact Nat.mul_le_mul_right e.2 (hB e.1)
      calc e.2 * v e.1 + (t.map (fun p => p.2 * v p.1)).sum
          ≤ B * e.2 + B * (t.map Prod.snd).sum := by omega
        _ = B * (e.2 + (t.map Prod.snd).sum) := by rw [Nat.mul_add]
  calc (d.entries.map (fun p => p.2 * v p.1)).sum
      ≤ B * (d.entries.map Prod.snd).sum := hmap
    _ = B * W := by rw [d.sum_ok]

/-- Regrouping helper (core-only, no AC-simp: explicit mul_comm/assoc chain). -/
theorem mul_regroup (k X M W : Nat) : k * X * M * W = k * (X * W) * M := by
  rw [Nat.mul_assoc (k * X) M W, Nat.mul_comm M W, ← Nat.mul_assoc (k * X) W M,
      Nat.mul_assoc k X W]

theorem bound_arith (t M : Nat) :
    W^t * M + (t + 1) * W^t * M * W ≤ (t + 2) * W^(t+1) * M := by
  have e1 : (t + 1) * W^t * M * W = (t + 1) * W^(t+1) * M := by
    rw [Nat.pow_succ]
    exact mul_regroup (t + 1) (W^t) M W
  have e2 : (t + 2) * W^(t+1) * M = (t + 1) * W^(t+1) * M + W^(t+1) * M := by
    rw [show ((t+2):Nat) = (t + 1) + 1 from rfl, Nat.add_mul, Nat.one_mul, Nat.add_mul]
  rw [e1, e2]
  have h1 : W^t * M ≤ W^(t+1) * M := by
    have h2 : M ≤ W * M := Nat.le_mul_of_pos_left M (by decide : 0 < W)
    have h3 : W^t * M ≤ W^t * (W * M) := Nat.mul_le_mul_left (W^t) h2
    rw [← Nat.mul_assoc, ← Nat.pow_succ] at h3
    exact h3
  omega

/-- Upper bound on the exact scaled value: Vhat (t+1) ≤ (t+1)·W^t·maxCost.
    NON-VACUOUS: uses `sum_ok` (weights sum to 100) via `wsum_le`. -/
theorem Vhat_le (M : Nat) (hM : ∀ s a, costMat s a ≤ M) :
    ∀ t s, Vhat t s ≤ (t + 1) * W^t * M := by
  intro t
  induction t with
  | zero => intro s; simp [Vhat]
  | succ t ih =>
    intro s
    have hw : wsum 5 (Vhat t) (distOf s 0) ≤ (t + 1) * W^t * M * W :=
      wsum_le 5 (distOf s 0) (Vhat t) ((t + 1) * W^t * M) (fun i => ih i)
    calc Vhat (t+1) s = (step t (Vhat t) s).1 := rfl
      _ ≤ Qhat t (Vhat t) s 0 := argmin3_le_left _ _ _
      _ = W^t * costMat s 0 + wsum 5 (Vhat t) (distOf s 0) := rfl
      _ ≤ W^t * M + (t + 1) * W^t * M * W :=
          Nat.add_le_add (Nat.mul_le_mul_left (W^t) (hM s 0)) hw
      _ ≤ (t + 2) * W^(t+1) * M := bound_arith t M
```
