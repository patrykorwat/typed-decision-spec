#!/usr/bin/env python3
"""R4 exact certification helpers (issue #46; design D-R4-3 / D-R4-6).

This module carries the exact-arithmetic core shared by threshold
selection (`select_thresholds.py`) and the held-out evaluation:

- **Exact binomial tails.** `binom_tail(n, k, p)` / `binom_survival(n,
  k, p)` compute P(X <= k) / P(X >= k) for X ~ Bin(n, p) as `Fraction`
  sums of integer-binomial terms — no floats on the certification path.
  Float `p` is REFUSED (a float tail is the counterfactual, not the
  contract); `p` must be a `Fraction` or `int`.
- **Certification predicate (D-R4-3).** With the pre-registered targets
  r* = 1/20 and delta = 1/10, a candidate with n decided / k erroring
  calibration units is certified iff P(X <= k) <= delta for
  X ~ Bin(n, r*), compared EXACTLY. Per-candidate soundness: any fixed
  point with true selective risk > r* is certified with probability
  <= delta (Bin(n, p) stochastically dominates Bin(n, r*)). The
  multiplicity story (fixed-sequence testing over the descending grid)
  lives in `select_thresholds.py`, not here.
- **Clopper-Pearson intervals (D-R4-6a).** CP bounds are roots of
  polynomial equations and are generally IRRATIONAL, so they are
  computed by exact-rational bisection on the monotone tail to the
  pinned precision 1e-15 and rendered at that pinned decimal precision
  (judge P2-1: "exact" is claimed for tail comparisons, NEVER for the
  interval endpoints).
- **`binom_tail_float`.** The naive float implementation a float-based
  tool would use. It exists ONLY as the tooth-2 counterfactual; it must
  never appear on a certification path.

Strict-int discipline mirrors capture/adapter: integer arguments are
checked with `type(x) is int` (`bool` is a subclass of `int` and is
REFUSED), bounds are checked in both directions.
"""

from __future__ import annotations

from fractions import Fraction
from math import comb, nextafter

# Pre-registered targets (D-R4-3) — pinned here once, imported everywhere.
R_STAR = Fraction(1, 20)   # target selective risk
DELTA = Fraction(1, 10)    # certification level (also the FWER of the fixed sequence)

# Clopper-Pearson settings (D-R4-6a) — pinned: two-sided 95% intervals,
# bisection to 1e-15, rendered at 15 decimals.
CP_ALPHA = Fraction(1, 20)
CP_PRECISION = Fraction(1, 10 ** 15)
CP_RENDER_PLACES = 15


def _strict_int(x, name: str) -> int:
    if type(x) is not int:
        raise TypeError(
            f"{name} must be a strict int (bool/float/str refused), got "
            f"{type(x).__name__}: {x!r}")
    return x


def _strict_prob(p) -> Fraction:
    """p must be an exact Fraction or int in [0, 1]; float is refused."""
    if type(p) is float:
        raise TypeError(
            "probability p must be an exact Fraction/int on the "
            f"certification path, got float {p!r}")
    p = Fraction(p)
    if not (0 <= p <= 1):
        raise ValueError(f"probability p outside [0, 1]: {p}")
    return p


def binom_tail(n: int, k: int, p) -> Fraction:
    """P(X <= k) for X ~ Bin(n, p), EXACT (Fraction over integer
    binomials via the exact pmf recurrence)."""
    n = _strict_int(n, "n")
    k = _strict_int(k, "k")
    if n < 0:
        raise ValueError(f"negative n: {n}")
    if not (0 <= k <= n):
        raise ValueError(f"k={k} outside [0, n={n}]")
    p = _strict_prob(p)
    if n == 0 or k >= n:
        return Fraction(1)
    q = 1 - p
    if p == 0:
        return Fraction(1)
    if p == 1:
        return Fraction(0)
    total = Fraction(0)
    term = q ** n                      # P(X = 0)
    for i in range(k + 1):
        total += term
        term = term * (n - i) * p / ((i + 1) * q)
    return total


def binom_survival(n: int, k: int, p) -> Fraction:
    """P(X >= k) for X ~ Bin(n, p), EXACT (complement of the tail)."""
    n = _strict_int(n, "n")
    k = _strict_int(k, "k")
    if not (0 <= k <= n):
        raise ValueError(f"k={k} outside [0, n={n}]")
    if k == 0:
        return Fraction(1)
    return 1 - binom_tail(n, k - 1, p)


def is_certified(n: int, k: int) -> bool:
    """D-R4-3 certification predicate, compared EXACTLY:
    P(X <= k) <= delta for X ~ Bin(n, r*)."""
    n = _strict_int(n, "n")
    k = _strict_int(k, "k")
    return binom_tail(n, k, R_STAR) <= DELTA


def _bisect_root(n: int, k: int, side: str, target: Fraction) -> Fraction:
    """Exact-rational bisection of the monotone tail to CP_PRECISION.

    side == "lower": root of survival(n, k, p) = target — survival is
    INCREASING in p (the CP lower bound for k >= 1 errors; k = 0 never
    reaches this branch, `cp_interval` hardcodes 0). side == "upper":
    root of tail(n, k, p) = target — tail is DECREASING in p (the CP
    upper bound for k < n; k = n never reaches this branch). The two
    orientations are separate branches: survival(0)=0 < target and
    survival(1)=1 > target bracket the lower root; tail(0)=1 > target
    and tail(1)=0 < target bracket the upper root. (Judge P1, #46
    closure: the previous single-branch version carried the upper
    branch's update rule into the lower side, so the bracket check
    fired for every k >= 1 — the committed report's k = 0 rows never
    exercised it.)"""
    lo, hi = Fraction(0), Fraction(1)
    if side == "lower":
        # f(p) = survival(n, k, p) - target is INCREASING in p.
        while hi - lo > CP_PRECISION:
            mid = (lo + hi) / 2
            if binom_survival(n, k, mid) < target:
                lo = mid
            else:
                hi = mid
    else:
        # f(p) = tail(n, k, p) - target is DECREASING in p.
        while hi - lo > CP_PRECISION:
            mid = (lo + hi) / 2
            if binom_tail(n, k, mid) > target:
                lo = mid
            else:
                hi = mid
    return (lo + hi) / 2


def cp_interval(n: int, k: int, alpha: Fraction = CP_ALPHA) -> tuple:
    """Two-sided Clopper-Pearson interval for a proportion observed as
    k errors / n trials (D-R4-6a), as exact-rational bounds computed to
    the pinned precision. `alpha` must be an exact Fraction."""
    n = _strict_int(n, "n")
    k = _strict_int(k, "k")
    if type(alpha) is float or not isinstance(alpha, Fraction):
        alpha = Fraction(alpha)
    if not (0 < alpha < 1):
        raise ValueError(f"alpha outside (0, 1): {alpha}")
    a2 = alpha / 2
    lower = Fraction(0) if k == 0 else _bisect_root(n, k, "lower", a2)
    upper = Fraction(1) if k == n else _bisect_root(n, k, "upper", a2)
    return (lower, upper)


def render_fixed(f: Fraction, places: int = CP_RENDER_PLACES) -> str:
    """Pinned decimal rendering of an exact rational (round-half-up,
    documented): the CP endpoints are irrational, so their rendering —
    not their value — is what the report pins."""
    if not isinstance(f, Fraction):
        f = Fraction(f)
    scaled = f * 10 ** places
    num, den = scaled.numerator, scaled.denominator
    q, r = divmod(num, den)
    if 2 * r >= den:
        q += 1
    sign = "-" if q < 0 else ""
    q = abs(q)
    unit, frac_part = divmod(q, 10 ** places)
    return f"{sign}{unit}.{frac_part:0{places}d}"


def binom_tail_float(n: int, k: int, p) -> float:
    """TOOTH-2 COUNTERFACTUAL ONLY: the naive float implementation a
    float-based tool would use (math.comb * float powers, summed).
    Never call this on a certification path."""
    n = _strict_int(n, "n")
    k = _strict_int(k, "k")
    pf = float(p)
    if not (0.0 <= pf <= 1.0):
        raise ValueError(f"probability p outside [0, 1]: {pf}")
    qf = 1.0 - pf
    return sum(comb(n, i) * pf ** i * qf ** (n - i) for i in range(k + 1))


def delta_crossing_p(n: int, k: int, iterations: int = 120) -> Fraction:
    """The exact p at which tail(n, k, p) = DELTA (tooth 2's pinned
    derivation: the tail is continuous and strictly decreasing in p on
    [0, 1] for k < n, so the crossing is unique). Pure search scaffolding
    for the exact-vs-float tooth — not part of the certification path."""
    n = _strict_int(n, "n")
    k = _strict_int(k, "k")
    if not (0 <= k < n):
        raise ValueError(
            f"tail(n={n}, k={k}, p) does not cross DELTA for k >= n")
    lo, hi = Fraction(0), Fraction(1)
    for _ in range(iterations):
        mid = (lo + hi) / 2
        if binom_tail(n, k, mid) > DELTA:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def float_neighbors(x: float, each_side: int = 2) -> list:
    """The float grid around `x`: x itself plus `each_side` nextafter
    neighbours on both sides, as exact Fractions (deterministic on any
    IEEE-754 platform). Used only by the tooth-2 search."""
    out = [Fraction(x)]
    down = up = x
    for _ in range(each_side):
        down = nextafter(down, 0.0)
        up = nextafter(up, 1.0)
        out.append(Fraction(down))
        out.append(Fraction(up))
    return out
