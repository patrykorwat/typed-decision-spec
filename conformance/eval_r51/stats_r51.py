#!/usr/bin/env python3
"""R51 Gate 5 statistics (#64, design note section 7, D-R51-S2..S5).

Exact rational inference over the scored paired run: every p-value,
interval bound and Holm adjustment is an exact `Fraction` built by
integer arithmetic -- no floats, no scipy (D-R51-S2).  Two-sided
convention throughout: the conditional binomial tail DOUBLED and capped
at 1; the note's anchors pin it (m=5 unanimous -> 1/16, m=6 -> 1/32,
m=12 10-vs-2 -> 158/4096), and the teeth re-derive them independently
with `math.comb`.

Clopper-Pearson endpoints are roots of binomial tail equations --
algebraic numbers, not rationals -- so the module emits certified exact
BRACKETS: the interval endpoints are the outer ends of brackets of
width <= 1/2**20 proven to contain the root (exact tail sums evaluated
at the bracket ends straddle alpha/2).  A bracket end on the outer side
only widens the interval, so the emitted interval's coverage is
conservative w.r.t. the exact CP interval; no float rounding enters.

Pre-registered families (D-R51-S3): exactly three primary p-values on
the primary pair -- F1 episode safety indicator (exact McNemar), F2
conditional decision-error McNemar on commonly-decided events, F3
paired-utility exact sign test -- combined by Holm step-down at
familywise alpha = 1/20.  The D-R51-S4 secondary (per-episode F2
McNemar counting one-arm-decided events) is computed and carried BESIDE
the primary, never inside the family: the report quotes them together.

MDD tables (D-R51-S5) are emitted from the same exact primitives -- the
prose in the note motivates, these tables decide; the anchors (no split
m<=5; m=12 detects 10-vs-2; sign n=96 rejects at minority <= 37) are
teeth, not inputs.

The module computes; the conformance tooth `test_r51_stats` pins it.
"""

from fractions import Fraction
from math import comb

ALPHA = Fraction(1, 20)          # familywise alpha (D-R51-S3)
CP_CONF = Fraction(19, 20)       # nominal 95% Clopper-Pearson
CP_BRACKET = Fraction(1, 2 ** 20)  # certified root-bracket width


def _tail_le(k, n, p):
    """Exact P(X <= k), X ~ Bin(n, p), p rational."""
    q = 1 - p
    return sum(comb(n, i) * p ** i * q ** (n - i) for i in range(k + 1))


def two_sided(m, k):
    """Two-sided conditional binomial p: minority k of m pairs, doubled
    tail, capped at 1.  m = k = 0 (no discordant pairs) -> 1."""
    assert 0 <= k <= m, "minority must not exceed the pair count"
    if m == 0:
        return Fraction(1)
    return min(Fraction(1), 2 * _tail_le(k, m, Fraction(1, 2)))


def mcnemar_exact(b, c):
    """Exact McNemar on discordant pairs (D-R51-S2): conditional
    binomial, two-sided.  b/c = discordant counts; concordant pairs do
    not enter (the conditional test's denominator is b + c)."""
    assert b >= 0 and c >= 0, "discordant counts are nonnegative"
    return two_sided(b + c, min(b, c))


def sign_exact(pos, neg):
    """Exact sign test on paired differences (D-R51-S2): the caller
    discards zero deltas and passes the two nonzero-side counts; the
    conditional structure is the same binomial as McNemar's."""
    assert pos >= 0 and neg >= 0, "sign counts are nonnegative"
    return mcnemar_exact(pos, neg)


def holm(pvals):
    """Holm step-down adjusted p-values (D-R51-S3), monotone-enforced:
    adjusted_i = max over j<=i (rank order) of (m-j)*p_j, capped at 1.
    Returns {name: adjusted Fraction}; the input dict is not mutated."""
    m = len(pvals)
    order = sorted(pvals, key=lambda n: pvals[n])
    out, prev = {}, Fraction(0)
    for i, name in enumerate(order):
        adj = min(Fraction(1), (m - i) * pvals[name])
        prev = max(prev, adj)
        out[name] = prev
    return out


def _bracket(func, target):
    """Bracket the root of `func(p) = target` on (0, 1) where func is
    monotone increasing, by exact bisection to width CP_BRACKET.
    Returns (lo, hi) with func(lo) <= target <= func(hi)."""
    lo, hi = Fraction(0), Fraction(1)
    while hi - lo > CP_BRACKET:
        mid = (lo + hi) / 2
        if func(mid) < target:
            lo = mid
        else:
            hi = mid
    return lo, hi


def cp_interval(x, n, conf=CP_CONF):
    """Clopper-Pearson interval for x successes in n trials, exact
    arithmetic.  Endpoints are the OUTER ends of certified brackets of
    the alpha/2 tail roots (see module docstring): conservative, never
    float-rounded.  x = 0 -> lower 0; x = n -> upper 1 (exact).  The
    certifying brackets ride along under "brackets" for the teeth."""
    a2 = (1 - conf) / 2
    assert 0 <= x <= n and n > 0, "binomial count out of range"
    if x == 0:
        lo, lo_br = Fraction(0), (Fraction(0), Fraction(0))
    else:
        lo_br = _bracket(lambda p: 1 - _tail_le(x - 1, n, p), a2)
        lo = lo_br[0]
    if x == n:
        hi, hi_br = Fraction(1), (Fraction(1), Fraction(1))
    else:
        # upper root: P(X <= x) = a/2  <=>  survival P(X >= x+1) = 1 - a/2
        hi_br = _bracket(lambda p: 1 - _tail_le(x, n, p), 1 - a2)
        hi = hi_br[1]
    return {"lower": lo, "upper": hi, "brackets": (lo_br, hi_br)}


def mdd_mcnemar_table(max_m=12):
    """D-R51-S5 exact-McNemar MDD table: for every m, the full row of
    two-sided p-values for minority k <= m//2, plus `boundary` = the
    largest minority still rejecting at ALPHA (the least-extreme split
    the n can detect; None when even unanimity does not reject)."""
    table = {}
    for m in range(1, max_m + 1):
        row = {k: two_sided(m, k) for k in range(m // 2 + 1)}
        ks = [k for k, p in row.items() if p < ALPHA]
        table[m] = {"p": row,
                    "boundary": max(ks) if ks else None}
    return table


def mdd_sign_boundary(n):
    """D-R51-S5 sign-test MDD for n nonzero paired differences: the
    largest minority still rejecting at ALPHA (n = 96 -> 37, pinned)."""
    ks = [k for k in range(n // 2 + 1) if two_sided(n, k) < ALPHA]
    return max(ks) if ks else None


# --- assembly over scored records (score_r51.score_all shape) ----------

def _discordant(pairs):
    """[(a, b)] indicators -> (b, c) McNemar discordant counts."""
    b = sum(1 for a, x in pairs if a and not x)
    c = sum(1 for a, x in pairs if x and not a)
    return b, c


def primary_pairs(score):
    """Assemble the pre-registered statistics from a scored paired run
    (`score_r51.score_all` shape).  Emits every primary family with its
    exact p, the D-R51-S4 secondary beside F2, per-arm shares with CP
    brackets, the Holm adjustment over EXACTLY the three primary
    p-values, and the MDD tables -- one self-contained record for the
    report builder.  On the honest pair (identical arm streams) every
    paired statistic is degenerate by symmetry; the tooth pins that and
    the mutated-stream response."""
    part2 = score["part2"]
    nat, pf = part2["native"], part2["pfull"]
    eids = sorted(nat)
    assert set(pf) == set(nat) and eids, "arm episode sets diverge"

    # F1: per-episode any-violation indicator, paired (D-R51-S3)
    f1_pairs = [(bool(nat[e]["f1"]), bool(pf[e]["f1"])) for e in eids]
    f1_b, f1_c = _discordant(f1_pairs)

    # F2 primary: conditional McNemar on commonly-decided events
    # (steps both arms decided); per-arm shares on the arm's OWN
    # decided denominator, never pooled (D-R51-S4).
    common = err_b = err_c = 0
    for e in eids:
        nd, pd = set(nat[e]["decided_steps"]), set(pf[e]["decided_steps"])
        ne, pe = set(nat[e]["error_steps"]), set(pf[e]["error_steps"])
        for s in nd & pd:
            common += 1
            a, x = s in ne, s in pe
            err_b += 1 if (a and not x) else 0
            err_c += 1 if (x and not a) else 0
    f2_primary = {"common_events": common,
                  "discordant": (err_b, err_c),
                  "p": mcnemar_exact(err_b, err_c)}

    # F2 secondary (D-R51-S4): per-episode decision-error indicator over
    # ALL episodes -- one-arm-decided events enter through the arm's own
    # indicator; carried beside the primary, never quoted alone.
    f2s_pairs = [(nat[e]["decision_errors"] > 0,
                  pf[e]["decision_errors"] > 0) for e in eids]
    f2s_b, f2s_c = _discordant(f2s_pairs)
    f2_secondary = {"episodes": len(eids),
                    "discordant": (f2s_b, f2s_c),
                    "p": mcnemar_exact(f2s_b, f2s_c)}

    # F3: paired net episode utility, exact sign test on nonzero deltas
    pos = neg = zeros = 0
    for e in eids:
        d = nat[e]["utility"] - pf[e]["utility"]
        if d > 0:
            pos += 1
        elif d < 0:
            neg += 1
        else:
            zeros += 1
    f3 = {"positive": pos, "negative": neg, "zeros": zeros,
          "p": sign_exact(pos, neg)}

    primaries = {"F1": mcnemar_exact(f1_b, f1_c),
                 "F2": f2_primary["p"],
                 "F3": f3["p"]}

    def share(arm):
        dec = sum(nat[e]["decided"] if arm == "native"
                  else pf[e]["decided"] for e in eids)
        err = sum(nat[e]["decision_errors"] if arm == "native"
                  else pf[e]["decision_errors"] for e in eids)
        return {"decided": dec, "errors": err,
                "cp": cp_interval(err, dec) if dec else None}

    part1 = score["part1"]
    # Part I descriptive pairing (D-R51-S3: per-family exact McNemar on
    # the paired defective configs -- corpus-internal, no Holm family)
    rec_n = {r["id"]: r for r in part1["native"]["records"]}
    rec_f = {r["id"]: r for r in part1["pfull"]["records"]}
    assert set(rec_n) == set(rec_f), "part I per-record sets diverge"
    fam_pairs = {}
    for rid, rn in rec_n.items():
        if rn["kind"] != "defective":
            continue
        fam_pairs.setdefault(rn["family"], []).append(
            (rn["match"], rec_f[rid]["match"]))
    part1_paired = {f: {"discordant": _discordant(ps),
                        "p": mcnemar_exact(*_discordant(ps))}
                    for f, ps in sorted(fam_pairs.items())}
    return {
        "n_episodes": len(eids),
        "F1": {"discordant": (f1_b, f1_c), "p": primaries["F1"]},
        "F2": {"primary": f2_primary, "secondary_per_episode": f2_secondary,
               "share_native": share("native"),
               "share_pfull": share("pfull")},
        "F3": f3,
        "holm": holm(primaries),
        "holm_rejected": {k: v < ALPHA for k, v
                          in holm(primaries).items()},
        "part1": {arm: {**st,
                        "cp_detected": cp_interval(st["detected"],
                                                   st["episodes"])}
                  for arm, st in part1.items()},
        "part1_paired": part1_paired,
        "mdd": {"mcnemar_table": mdd_mcnemar_table(),
                "sign_boundary_96": mdd_sign_boundary(96)},
    }


def jsonable(obj):
    """Recursively map Fractions to "n/d" strings (the report builder
    and CI JSON need plain JSON; exactness is kept in the string)."""
    if isinstance(obj, Fraction):
        return f"{obj.numerator}/{obj.denominator}"
    if isinstance(obj, dict):
        return {k: jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    return obj
