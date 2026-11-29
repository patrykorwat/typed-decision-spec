#!/usr/bin/env python3
"""Empirical harness (#29): coverage vs selective risk for the gated contracts.

Protocol: selective classification — report the RISK-COVERAGE TRADE-OFF,
never abstention alone (Chow 1970; El-Yaniv & Wiener 2010; Geifman &
El-Yaniv 2017). Every number below is an EMPIRICAL claim about THIS
synthetic dataset and the reference engine — never a theorem (the
standing repo discipline: probability claims stay out of Lean).

Dataset: FULLY DETERMINISTIC, no RNG. Questions are addressed by state
strings; the clean signal is the reference engine's own readout
(`conformance.ReferenceEngine`, the same sha256 -> h0 -> LCG pin the
frozen vectors use); the eval engine is the clean signal plus a
deterministic per-(question, loop) perturbation derived from sha256 of
the state tag. Ground truth is defined BY CONSTRUCTION: the clean
engine's argmax / min-exact-cost / max-tool-score at the calibration
loop. EVERY reported decision — headline and sweep — is made through
the production adapter's honest call sites (`adapter.build` +
`adapter.decide` / `decide_score` / `decide_act` / `decide_tool` /
`decide_multi`), never through a bare threshold comparison in this
script: the decided/abstained status comes from the call sites' return
values, and every scalar payload the call sites return AT THE OPERATING
POINT is asserted against an independent recomputation (the binary call
site's payload is the literal argmax marker, checked on every deciding
in-loop call). The scored prediction itself is the adapter-built
response (argmax / value / selected), which is what the risk metrics
consume.

Three noise regimes, so the curves are not predetermined:

- BASE (bound +/-16): the bounded readout perturbation. Under it a
  binary argmax flip caps the noisy confidence below 67, so for tau >= 67
  a ZERO binary selective risk is a mathematical consequence of the noise
  bound, not an empirical discovery — the report says so, and the heavy
  regime exists to break that ceiling.
- HEAVY (bound +/-45, separate state prefix): a readout perturbation
  that can flip a binary prediction at ANY confidence UP TO ~94/95 (a
  flip from p_clean >= 50 reaches at most p_noisy = 5, conf = 95, and
  from p_clean <= 49 at most conf = 94) — so the risk-coverage curve is
  empirically informative from tau = 70 through 95, while tau = 100
  remains zero by construction (a bound >= 50 already flips the
  p_clean = 50 tie side, and >= 51 the p_clean = 49 side).
- CORRELATED confidence (score/act/tool): the independent-confidence
  baseline models confidence as a stream fully independent of the
  selection signal (the gate then cannot reduce risk except by noise).
  The correlated regime derives the confidence from the noisy signal's
  OWN margin (50 + top1-top2 margin for score/tool, the relative
  cheapest-vs-second margin for act; plus small independent noise) — the
  mechanism the binary family has intrinsically — so the gate has
  something to work with. NOTE: conditioning on a large noisy margin
  induces a winner's-curse selection effect; the correlated score row is
  reported with that caveat, not as a clean risk reduction.

Learn-then-Test comparison: for EACH grid threshold, a Clopper-Pearson
upper bound on the calibration decided-subset error rate computed at
failure probability DELTA/K (K = |grid|; Bonferroni union bound over the
grid, so no ordering assumptions), with target risk level ALPHA. A
threshold QUALIFIES iff its bound <= ALPHA; the qualifying threshold
with the LARGEST coverage is selected; no qualifying threshold = the
EMPTY SET (an honest finite-sample outcome, not a procedure failure).
Split: deterministic even/odd SYSTEM split (per-label multi units stay
with their system). IDEALIZATION (stated in the report): treating the
hash-derived units as exchangeable is a modeling choice (deterministic
hashing of unique tags gives computationally i.i.d.-looking units); it
does not certify tau on real traffic. The pinned tau = 75 remains a
calibration INPUT.

Run:  python3 conformance/eval_harness.py
Regenerates docs/reports/eval-selective-risk-2026-11-28.{md,json}
byte-identically (deterministic dataset, no clock, no RNG, no git SHA
embedded). Exit 0 on success.
"""

import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adapter  # noqa: E402  (the production reference adapter, Phase B)
import conformance as conf  # noqa: E402  (ReferenceEngine + the frozen pin)

REPO_ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = REPO_ROOT / "docs" / "reports"
MD_PATH = REPORT_DIR / "eval-selective-risk-2026-11-28.md"
JSON_PATH = REPORT_DIR / "eval-selective-risk-2026-11-28.json"

TAU0 = conf.CALIBRATION_THRESHOLD  # 75 — the pinned binary threshold
T_CAL = 5                          # the frozen calibration loop (*_conf_loop)
T_WRONG = 8                        # the misuse loop (mirror of the SPEC_T case)
N_BINARY = 500
N_SCALAR = 500
N_MULTI = 200                      # systems; 4 labels each -> 800 label decisions
LABELS = ["licensing", "zoning", "budget", "safety"]
ACT_ACTIONS = ["deploy", "rollback", "hold"]
TOOL_VOCAB = ["deploy", "rollback", "hold", "restart"]
SCORE_VALUES = [0, 40, 100]
TAU_GRID = [0, 25, 40, 50, 60, 70, 75, 80, 85, 90, 95, 100]
BOUND_BASE = 16                    # base regime: perturbation in [-16, +16]
BOUND_HEAVY = 45                   # heavy regime: perturbation in [-45, +45]
ALPHA = 0.05                       # LTT target risk level
DELTA = 0.05                       # LTT failure probability (confidence 1 - DELTA)

PREFIX_BASE = "eval-2026-11-28"
PREFIX_HEAVY = "eval-2026-11-28-heavy"


def frozen_sha() -> str:
    """The exact frozen-vector sha256 pin this report runs against."""
    raw = json.loads(conf.VECTORS_PATH.read_text(encoding="utf-8"))
    return raw["vectors_sha256"]


def noise(tag: str, t, bound: int = BOUND_BASE) -> int:
    """Deterministic per-(tag, loop) perturbation in [-bound, +bound]."""
    h = hashlib.sha256(f"{tag}|noise|{t}".encode()).hexdigest()[:8]
    return int(h, 16) % (2 * bound + 1) - bound


def renorm(ws: list) -> list:
    """Scale integer weights to sum EXACTLY to 100 (largest-remainder)."""
    total = sum(ws)
    if total == 0:
        # degenerate all-zero input: a uniform distribution (deterministic)
        base = 100 // len(ws)
        out = [base] * len(ws)
        out[0] += 100 - base * len(ws)
        return out
    raw = [w * 100 / total for w in ws]
    floors = [int(r) for r in raw]
    short = 100 - sum(floors)
    order = sorted(range(len(ws)), key=lambda i: raw[i] - floors[i], reverse=True)
    for i in order[:short]:
        floors[i] += 1
    return floors


def clamp(x: int, lo: int = 0, hi: int = 100) -> int:
    return max(lo, min(hi, x))


def bin_calib(q: str, tau: int) -> dict:
    """A binary calibration for question type `q` at the calibration loop."""
    return {"qtype": q, "loopIdx": T_CAL, "tau": tau}


def scalar_calib(tau: int) -> dict:
    """A score/act/tool calibration ({tau, loopIdx} — no qtype field)."""
    return {"tau": tau, "loopIdx": T_CAL}


# ---------------------------------------------------------------- gating
# Gate FACTORIES: every reported decision goes through the adapter's
# honest call sites. A factory maps a threshold to a unit predicate.
def binary_gates(q: str):
    def make(tau: int):
        calib = bin_calib(q, tau)
        # B7 (issue #42): the units carry responses already BOUND to their
        # request's question type at construction (binary_dataset); the
        # gate takes the bound object — no independent q argument
        return lambda u: adapter.decide(calib, u["resp"]) is not None
    return make


def scalar_gates(kind: str):
    def make(tau: int):
        calib = scalar_calib(tau)
        fn = getattr(adapter, f"decide_{kind}")
        return lambda u: fn(calib, u["resp"]) is not None
    return make


def multi_gates():
    def make(tau: int):
        return lambda u: adapter.decide_multi(tau, u["resp"]).decisions[u["j"]] == "argmax"
    return make


def headline(units, risk_of, gate):
    """Metrics at the pinned operating point (tau0, honest call site)."""
    n = len(units)
    decided = [u for u in units if gate(u)]
    n_dec = len(decided)
    sel = risk_of(decided)
    ungated = risk_of(units)
    sel_r = None if sel is None else round(sel, 4)
    ung_r = None if ungated is None else round(ungated, 4)
    rr = None if (sel is None or ungated is None) else round(ungated - sel, 4)
    return {
        "n": n,
        "decided": n_dec,
        "coverage": round(n_dec / n, 4),
        "abstention_rate": round(1 - n_dec / n, 4),
        "selective_risk": sel_r,
        "ungated_risk": ung_r,
        "risk_reduction": rr,
        "tau": TAU0, "calib_loop": T_CAL,
    }


def sweep(units, risk_of, gate_factory):
    """Risk-coverage curve over TAU_GRID through the honest call sites.

    Returns [{tau, coverage, risk, n_decided}] — coverage = fraction
    decided, risk = risk AMONG DECIDED (selective risk), never alone;
    risk is None (JSON null, MD "—") when NOTHING is decided at that
    tau — undefined, never silently 0.
    """
    out = []
    for tau in TAU_GRID:
        gate = gate_factory(tau)
        decided = [u for u in units if gate(u)]
        cov = len(decided) / len(units)
        r = risk_of(decided)
        out.append({"tau": tau, "coverage": round(cov, 4),
                    "risk": None if r is None else round(r, 4),
                    "n_decided": len(decided)})
    return out


def err_rate(units):
    """Selective error rate; None when nothing is decided (undefined)."""
    if not units:
        return None
    return 1 - sum(1 for u in units if u["correct"]) / len(units)


def mae(units):
    """Mean absolute error; None when nothing is decided (undefined)."""
    if not units:
        return None
    return sum(u["err"] for u in units) / len(units)


def mae_se(units):
    """Standard error of the MAE over the decided subset (None if n < 2)."""
    if units is None or len(units) < 2:
        return None
    n = len(units)
    mean = sum(u["err"] for u in units) / n
    var = sum((u["err"] - mean) ** 2 for u in units) / (n - 1)
    return math.sqrt(var / n)


def headline_uncertainty(units, gate, kind: str) -> dict:
    """Finite-sample uncertainty for a headline row: for error rates the
    pointwise Clopper-Pearson (1 - DELTA) upper bound on the decided
    subset's error rate; for MAE rows the standard error of the mean."""
    decided = [u for u in units if gate(u)]
    n_dec = len(decided)
    if kind == "err":
        errs = sum(1 for u in decided if not u["correct"])
        point = errs / n_dec if n_dec else None
        up = cp_upper(errs, n_dec, DELTA)
        assert point is None or point <= up, (point, up)
        return {"metric": "error rate", "n_decided": n_dec,
                "errors": errs,
                "point": None if point is None else round(point, 4),
                "cp_upper": round(up, 4)}
    mean = mae(decided)
    se = mae_se(decided)
    return {"metric": "MAE", "n_decided": n_dec,
            "mean": None if mean is None else round(mean, 4),
            "se": None if se is None else round(se, 4)}


# ---------------------------------------------------------------- binary
def binary_dataset(q: str, prefix: str = None, bound: int = BOUND_BASE):
    """choice/noul: truth = clean argmax at the calibration loop; the eval
    engine predicts from the NOISY distribution through adapter.build and
    is gated by the honest binary call site (per-q Calib {qtype, loopIdx,
    tau}). Wrong-loop misuse is checked THROUGH the call site with a
    loop-8 response; the call site's returned payload (the argmax marker)
    is checked on every deciding in-loop call."""
    prefix = prefix or f"{PREFIX_BASE}/{q}"
    units = []
    misuse = {"honest_wrong_loop_decisions": 0, "naive_conf_only_exposure": 0,
              "positive_control_decided": 0, "payload_marker_ok": 0}
    for i in range(N_BINARY):
        state = f"{prefix}/{i}"
        eng = conf.ReferenceEngine(state)
        p_clean = eng.probs_at(T_CAL)[0]
        truth = 0 if p_clean >= 50 else 1  # the Lean tie rule (first max)
        # CLAMPED perturbation: a +/-bound readout nudge must stay a
        # +/-bound probability nudge (mod-90 wrap-arounds would turn a 95
        # into a 5 — an effect the stated noise model does not contain)
        p_noisy = clamp(p_clean + noise(state, T_CAL, bound))
        declared = ["YES", "NO"] if q == "noul" else ["A", "B"]
        resp = adapter.build(q, {"loopIdx": T_CAL, "declared": declared,
                                 "probs": [p_noisy, 100 - p_noisy]})
        correct = resp.argmax == truth
        # B7 (issue #42): bind AT CONSTRUCTION — the bound object travels
        # in the unit, the gate never re-pairs it
        units.append({"_i": i, "resp": adapter.bind(q, resp),
                      "correct": correct})
        out = adapter.decide(bin_calib(q, TAU0), adapter.bind(q, resp))
        if out is not None:
            misuse["positive_control_decided"] += 1
            if out == "argmax":  # the binary gate payload contract
                misuse["payload_marker_ok"] += 1
        # wrong-loop: the SAME gate must never decide a T_WRONG response
        p8 = clamp(eng.probs_at(T_WRONG)[0] + noise(state, T_WRONG, bound))
        resp8 = adapter.build(q, {"loopIdx": T_WRONG, "declared": declared,
                                  "probs": [p8, 100 - p8]})
        if adapter.decide(bin_calib(q, TAU0),
                          adapter.bind(q, resp8)) is not None:
            misuse["honest_wrong_loop_decisions"] += 1
        if resp8.conf >= TAU0:  # what a conf-only call site would decide
            misuse["naive_conf_only_exposure"] += 1
    return units, misuse


# ----------------------------------------------------------------- score
def score_dataset():
    """score: dist over SCORE_VALUES; truth = floor of the CLEAN exact EV;
    error = |predicted value - truth| (MAE). TWO confidence regimes:
    independent (own hash stream, never derived from the dist) and
    correlated (the noisy weights' own top1-top2 margin + noise). The
    payload check asserts the CALL SITE's DECIDED PAYLOAD — for BOTH
    regimes — against an INDEPENDENTLY recomputed EV floor
    (sum(v*w)//100 from the noisy weights, NOT the response's own
    exact_num field)."""
    units_ind, units_corr = [], []
    payload = {"payload_recomputes": 0, "payload_is_conf": 0,
               "decided": 0, "decided_corr": 0,
               "positive_control_decided": 0,
               "wrong_loop_decisions": 0, "wrong_loop_conf_exposure": 0}
    gate0 = scalar_gates("score")(TAU0)
    for i in range(N_SCALAR):
        state = f"{PREFIX_BASE}/score/{i}"
        base = [15 + conf.ReferenceEngine(f"{state}|{k}").raw_at(T_CAL) % 71
                for k in range(len(SCORE_VALUES))]
        w_clean = renorm(base)
        truth = sum(v * w for v, w in zip(SCORE_VALUES, w_clean)) // 100
        w_noisy = renorm([clamp(w + noise(f"{state}|{k}", T_CAL))
                          for k, w in enumerate(base)])
        c_ind = clamp(conf.ReferenceEngine(f"{state}|conf").conf_at(T_CAL)
                      + noise(f"{state}|conf", T_CAL))
        margin = max(w_noisy) - sorted(w_noisy, reverse=True)[1]
        c_corr = clamp(50 + margin + noise(f"{state}|cm", T_CAL))
        dist = [[v, w] for v, w in zip(SCORE_VALUES, w_noisy)]
        resp_i = adapter.build("score", {"loopIdx": T_CAL, "confidence": c_ind,
                                         "dist": dist})
        resp_c = adapter.build("score", {"loopIdx": T_CAL, "confidence": c_corr,
                                         "dist": dist})
        error = abs(resp_i.value - truth)
        units_ind.append({"_i": i, "resp": resp_i, "err": error})
        units_corr.append({"_i": i, "resp": resp_c, "err": error})
        # payload discipline THROUGH the call site, against an independent
        # recomputation of the EV floor — for BOTH confidence regimes
        recomputed = sum(v * w for v, w in zip(SCORE_VALUES, w_noisy)) // 100
        for resp, dkey in ((resp_i, "decided"), (resp_c, "decided_corr")):
            out = adapter.decide_score(scalar_calib(TAU0), resp)
            if out is not None:
                payload[dkey] += 1
                if out == recomputed:
                    payload["payload_recomputes"] += 1
                if out == resp.confidence:
                    payload["payload_is_conf"] += 1
        if gate0(units_ind[-1]):
            payload["positive_control_decided"] += 1
        # wrong-loop: a loop-8 response must never decide at the loop-5 calib
        w8 = renorm([clamp(w + noise(f"{state}|{k}", T_WRONG))
                     for k, w in enumerate(base)])
        c8 = clamp(conf.ReferenceEngine(f"{state}|conf").conf_at(T_WRONG)
                   + noise(f"{state}|conf", T_WRONG))
        resp8 = adapter.build("score", {"loopIdx": T_WRONG, "confidence": c8,
                                        "dist": [[v, w] for v, w
                                                 in zip(SCORE_VALUES, w8)]})
        if adapter.decide_score(scalar_calib(TAU0), resp8) is not None:
            payload["wrong_loop_decisions"] += 1
        if resp8.confidence >= TAU0:
            payload["wrong_loop_conf_exposure"] += 1
    return units_ind, units_corr, payload


# ------------------------------------------------------------------- act
def act_dataset():
    """act: per-action cost distributions (scenario costs, engine-estimated
    weights); truth = clean argmin exact cost (first-declared tie-break);
    the eval engine's noisy weights can flip the selection. Error = the
    selected action is not the clean cheapest. TWO confidence regimes:
    independent (own stream) and correlated (the noisy cost signal's own
    relative margin between the cheapest and second-cheapest action).
    The payload check asserts the CALL SITE's returned payload (never the
    response object's field) for BOTH regimes."""
    units_ind, units_corr = [], []
    payload = {"payload_is_action": 0, "decided": 0, "decided_corr": 0,
               "positive_control_decided": 0,
               "wrong_loop_decisions": 0, "wrong_loop_conf_exposure": 0}
    gate0 = scalar_gates("act")(TAU0)
    for i in range(N_SCALAR):
        state = f"{PREFIX_BASE}/act/{i}"
        costs = []
        for k in range(len(ACT_ACTIONS)):
            sub = f"{state}|{k}"
            c1 = 10 + conf.ReferenceEngine(f"{sub}|c1").raw_at(T_CAL) % 91
            c2 = 10 + conf.ReferenceEngine(f"{sub}|c2").raw_at(T_CAL) % 91
            w = 15 + conf.ReferenceEngine(f"{sub}|w").raw_at(T_CAL) % 71
            costs.append([[c1, w], [c2, 100 - w]])
        clean_nums = [sum(c * w for c, w in dist) for dist in costs]
        truth_idx = clean_nums.index(min(clean_nums))  # first-declared
        noisy_dists, noisy_nums = [], []
        for k, dist in enumerate(costs):
            w0 = clamp(dist[0][1] + noise(f"{state}|{k}", T_CAL))
            w1 = 100 - w0
            noisy_dists.append([[dist[0][0], w0], [dist[1][0], w1]])
            noisy_nums.append(dist[0][0] * w0 + dist[1][0] * w1)
        expected_sel = ACT_ACTIONS[noisy_nums.index(min(noisy_nums))]
        c_ind = clamp(conf.ReferenceEngine(f"{state}|conf").conf_at(T_CAL)
                      + noise(f"{state}|conf", T_CAL))
        s = sorted(noisy_nums)
        rel_margin = min(100, (s[1] - s[0]) * 100 // max(s[0], 1))
        c_corr = clamp(rel_margin + noise(f"{state}|cm", T_CAL))
        resp_i = adapter.build("act", {"loopIdx": T_CAL, "confidence": c_ind,
                                       "actions": ACT_ACTIONS,
                                       "costDists": noisy_dists})
        resp_c = adapter.build("act", {"loopIdx": T_CAL, "confidence": c_corr,
                                       "actions": ACT_ACTIONS,
                                       "costDists": noisy_dists})
        correct = resp_i.selected == ACT_ACTIONS[truth_idx]
        units_ind.append({"_i": i, "resp": resp_i, "correct": correct})
        units_corr.append({"_i": i, "resp": resp_c, "correct": correct})
        # payload THROUGH the call site: it must be the computed
        # min-exact-cost selection (first-declared), never conf or cost
        for resp, dkey in ((resp_i, "decided"), (resp_c, "decided_corr")):
            out = adapter.decide_act(scalar_calib(TAU0), resp)
            if out is not None:
                payload[dkey] += 1
                if out == expected_sel:
                    payload["payload_is_action"] += 1
        if gate0(units_ind[-1]):
            payload["positive_control_decided"] += 1
        # wrong-loop: a loop-8 response must never decide at the loop-5 calib
        noisy8 = []
        for k, dist in enumerate(costs):
            w0 = clamp(dist[0][1] + noise(f"{state}|{k}", T_WRONG))
            noisy8.append([[dist[0][0], w0], [dist[1][0], 100 - w0]])
        c8 = clamp(conf.ReferenceEngine(f"{state}|conf").conf_at(T_WRONG)
                   + noise(f"{state}|conf", T_WRONG))
        resp8 = adapter.build("act", {"loopIdx": T_WRONG, "confidence": c8,
                                      "actions": ACT_ACTIONS,
                                      "costDists": noisy8})
        if adapter.decide_act(scalar_calib(TAU0), resp8) is not None:
            payload["wrong_loop_decisions"] += 1
        if resp8.confidence >= TAU0:
            payload["wrong_loop_conf_exposure"] += 1
    return units_ind, units_corr, payload


# ------------------------------------------------------------------ tool
def tool_dataset():
    """tool: vocabulary of 4 tools; truth = clean argmax of per-tool
    scores; the eval engine supplies the NOISY argmax as its selection
    (the tool contract takes the selection as engine-supplied, validated
    by vocabulary membership) — accuracy among decided is the metric.
    TWO confidence regimes: independent and correlated (the noisy score
    signal's own top1-top2 margin). Payload checks through the call site
    for BOTH regimes."""
    units_ind, units_corr = [], []
    payload = {"payload_is_tool": 0, "decided": 0, "decided_corr": 0,
               "positive_control_decided": 0,
               "wrong_loop_decisions": 0, "wrong_loop_conf_exposure": 0}
    gate0 = scalar_gates("tool")(TAU0)
    for i in range(N_SCALAR):
        state = f"{PREFIX_BASE}/tool/{i}"
        scores = [conf.ReferenceEngine(f"{state}|{k}").raw_at(T_CAL)
                  for k in range(len(TOOL_VOCAB))]
        truth = TOOL_VOCAB[scores.index(max(scores))]
        noisy = [clamp(s + noise(f"{state}|{k}", T_CAL))
                 for k, s in enumerate(scores)]
        selected = TOOL_VOCAB[noisy.index(max(noisy))]
        c_ind = clamp(conf.ReferenceEngine(f"{state}|conf").conf_at(T_CAL)
                      + noise(f"{state}|conf", T_CAL))
        margin = max(noisy) - sorted(noisy, reverse=True)[1]
        c_corr = clamp(50 + margin + noise(f"{state}|cm", T_CAL))
        resp_i = adapter.build("tool", {"loopIdx": T_CAL, "confidence": c_ind,
                                        "tools": TOOL_VOCAB,
                                        "selected": selected})
        resp_c = adapter.build("tool", {"loopIdx": T_CAL, "confidence": c_corr,
                                        "tools": TOOL_VOCAB,
                                        "selected": selected})
        correct = resp_i.selected == truth
        units_ind.append({"_i": i, "resp": resp_i, "correct": correct})
        units_corr.append({"_i": i, "resp": resp_c, "correct": correct})
        for resp, dkey in ((resp_i, "decided"), (resp_c, "decided_corr")):
            out = adapter.decide_tool(scalar_calib(TAU0), resp)
            if out is not None:
                payload[dkey] += 1
                if out == selected:
                    payload["payload_is_tool"] += 1
        if gate0(units_ind[-1]):
            payload["positive_control_decided"] += 1
        # wrong-loop: a loop-8 response must never decide at the loop-5 calib
        noisy8 = [clamp(s + noise(f"{state}|{k}", T_WRONG))
                  for k, s in enumerate(scores)]
        sel8 = TOOL_VOCAB[noisy8.index(max(noisy8))]
        c8 = clamp(conf.ReferenceEngine(f"{state}|conf").conf_at(T_WRONG)
                   + noise(f"{state}|conf", T_WRONG))
        resp8 = adapter.build("tool", {"loopIdx": T_WRONG, "confidence": c8,
                                       "tools": TOOL_VOCAB,
                                       "selected": sel8})
        if adapter.decide_tool(scalar_calib(TAU0), resp8) is not None:
            payload["wrong_loop_decisions"] += 1
        if resp8.confidence >= TAU0:
            payload["wrong_loop_conf_exposure"] += 1
    return units_ind, units_corr, payload


# ----------------------------------------------------------------- multi
def multi_dataset(prefix: str = None, bound: int = BOUND_BASE):
    """multi: 4 labels per system, each an independent binary question over
    YES/NO (update-locality semantics — NO joint-distribution claim);
    per-label truth = clean argmax. The gate is `adapter.decide_multi` —
    the BARE-THRESHOLD pointwise lift: there is NO loop binding and NO
    calibration object (binary-only K = 2, recorded design), so nothing
    here "prevents" decisions on any readout by loop matching. Each unit
    carries its SYSTEM index (`_sys`) so the LTT split can be made at the
    system level, never by label parity."""
    prefix = prefix or f"{PREFIX_BASE}/multi"
    units = []
    for i in range(N_MULTI):
        state = f"{prefix}/{i}"
        probs = []
        for lab in LABELS:
            sub = f"{state}|{lab}"
            p = conf.ReferenceEngine(sub).probs_at(T_CAL)[0]
            p_noisy = clamp(p + noise(sub, T_CAL, bound))
            probs.append([p_noisy, 100 - p_noisy])
        resp = adapter.build("multi", {"labels": LABELS, "probs": probs})
        for j, (lab, dec) in enumerate(zip(LABELS, resp.decisions)):
            sub = f"{state}|{lab}"
            truth = 0 if conf.ReferenceEngine(sub).probs_at(T_CAL)[0] >= 50 else 1
            units.append({"_i": i, "_sys": i, "resp": resp, "j": j,
                          "correct": dec.argmax == truth})
    return units


# ------------------------------------------------------------------- LTT
def cp_upper(errors: int, n: int, delta: float = DELTA) -> float:
    """Clopper-Pearson (1 - delta) upper bound on the error rate."""
    if n == 0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        tail = sum(math.comb(n, k) * mid ** k * (1 - mid) ** (n - k)
                   for k in range(errors + 1))
        if tail > delta:
            lo = mid
        else:
            hi = mid
    return hi


def split_units(units):
    """Deterministic calibration/test split at the UNIT level for the
    per-question datasets (index parity) and at the SYSTEM level for
    multi (all 4 labels of a system stay together — never a label-parity
    split, which would evaluate on disjoint label types)."""
    calib, test = [], []
    for u in units:
        key = u.get("_sys", u["_i"])
        (calib if key % 2 == 0 else test).append(u)
    return calib, test


def ltt_union_bound(units, gate_factory, tau_grid=None):
    """Deterministic Learn-then-Test comparison: for EACH grid threshold,
    a Clopper-Pearson (1 - DELTA/K) upper bound on the calibration
    decided-subset error rate (K = |grid| — Bonferroni union bound, so no
    ordering assumptions; DELTA is the failure probability, ALPHA the
    target risk level); a threshold QUALIFIES iff its bound <= ALPHA, and
    we select the qualifying threshold with the LARGEST coverage (the
    smallest qualifying tau — coverage decreases in tau). No qualifying
    threshold = the EMPTY SET (the honest finite-sample outcome, not a
    failure of the procedure). System-level split (see split_units).
    IDEALIZATION (stated in the report): exchangeability of the
    hash-derived units."""
    tau_grid = tau_grid or TAU_GRID
    k = len(tau_grid)
    calib, test = split_units(units)
    qualifying = []
    for tau in tau_grid:
        gate = gate_factory(tau)
        dec = [u for u in calib if gate(u)]
        errs = sum(1 for u in dec if not u["correct"])
        ucb = cp_upper(errs, len(dec), DELTA / k)
        if ucb <= ALPHA:
            qualifying.append((tau, len(dec), ucb))
    if not qualifying:
        return {"selected_tau": None, "qualifying_count": 0,
                "calib_decided": 0, "calib_ucb": None,
                "test_coverage": 0.0, "test_risk": None,
                "alpha": ALPHA, "delta": DELTA, "grid_k": k}
    tau, calib_n, calib_ucb = min(qualifying, key=lambda t: t[0])
    gate = gate_factory(tau)
    dec = [u for u in test if gate(u)]
    tr = err_rate(dec)
    return {"selected_tau": tau,
            "qualifying_count": len(qualifying),
            "calib_decided": calib_n,
            "calib_ucb": round(calib_ucb, 4),
            "test_coverage": round(len(dec) / len(test), 4),
            "test_risk": None if tr is None else round(tr, 4),
            "alpha": ALPHA, "delta": DELTA, "grid_k": k}


# ------------------------------------------------------------------ main
def main() -> int:
    choice_u, choice_m = binary_dataset("choice")
    noul_u, noul_m = binary_dataset("noul")
    choice_hu, choice_hm = binary_dataset("choice", PREFIX_HEAVY + "/choice",
                                          BOUND_HEAVY)
    noul_hu, noul_hm = binary_dataset("noul", PREFIX_HEAVY + "/noul",
                                      BOUND_HEAVY)
    multi_u = multi_dataset()
    multi_hu = multi_dataset(PREFIX_HEAVY + "/multi", BOUND_HEAVY)
    score_u, score_cu, score_p = score_dataset()
    act_u, act_cu, act_p = act_dataset()
    tool_u, tool_cu, tool_p = tool_dataset()

    ltt = {
        "method": "Learn-then-Test over the tau grid: for EACH threshold a "
                  "Clopper-Pearson (1 - DELTA/K) upper bound on the "
                  "calibration decided-subset error rate (K = |grid| = "
                  f"{len(TAU_GRID)}, Bonferroni union bound — no ordering "
                  "assumptions; DELTA is the failure probability, ALPHA the "
                  "target risk level); a threshold qualifies iff its bound "
                  "<= ALPHA, and the qualifying threshold with the LARGEST "
                  "coverage is selected. No qualifying threshold = the "
                  "EMPTY SET. Deterministic split: even/odd index for the "
                  "per-question datasets, even/odd SYSTEM for multi (all "
                  "labels of a system stay together — never a label-parity "
                  "split).",
        "idealization": "exchangeability of the hash-derived units — a "
                        "MODELING CHOICE (deterministic hashing of unique "
                        "tags gives computationally i.i.d.-looking units); "
                        "it does NOT certify tau on real traffic",
        "results": {
            "choice": ltt_union_bound(choice_u, binary_gates("choice")),
            "choice_heavy": ltt_union_bound(choice_hu,
                                            binary_gates("choice")),
            "noul": ltt_union_bound(noul_u, binary_gates("noul")),
            "noul_heavy": ltt_union_bound(noul_hu, binary_gates("noul")),
            "multi_per_label": ltt_union_bound(multi_u, multi_gates()),
            "multi_heavy_per_label": ltt_union_bound(multi_hu, multi_gates()),
            "act_corr": ltt_union_bound(act_cu, scalar_gates("act")),
            "tool_corr": ltt_union_bound(tool_cu, scalar_gates("tool")),
        },
    }

    uncertainty = {
        "note": "pointwise (non-multiplicity-adjusted) finite-sample "
                "uncertainty of each HEADLINE decided subset: for error "
                f"rates the Clopper-Pearson (1 - {DELTA}) upper bound; for "
                "MAE rows the standard error of the mean",
        "rows": {
            "choice": headline_uncertainty(choice_u,
                                           binary_gates("choice")(TAU0), "err"),
            "choice_heavy": headline_uncertainty(choice_hu,
                                                 binary_gates("choice")(TAU0),
                                                 "err"),
            "noul": headline_uncertainty(noul_u, binary_gates("noul")(TAU0),
                                         "err"),
            "noul_heavy": headline_uncertainty(noul_hu,
                                               binary_gates("noul")(TAU0),
                                               "err"),
            "act": headline_uncertainty(act_u, scalar_gates("act")(TAU0), "err"),
            "act_corr": headline_uncertainty(act_cu, scalar_gates("act")(TAU0),
                                             "err"),
            "tool": headline_uncertainty(tool_u, scalar_gates("tool")(TAU0),
                                         "err"),
            "tool_corr": headline_uncertainty(tool_cu,
                                              scalar_gates("tool")(TAU0), "err"),
            "multi_per_label": headline_uncertainty(multi_u,
                                                    multi_gates()(TAU0), "err"),
            "multi_heavy_per_label": headline_uncertainty(
                multi_hu, multi_gates()(TAU0), "err"),
            "score_mae": headline_uncertainty(score_u,
                                              scalar_gates("score")(TAU0),
                                              "mae"),
            "score_mae_corr": headline_uncertainty(score_cu,
                                                   scalar_gates("score")(TAU0),
                                                   "mae"),
        },
    }

    result = {
        "protocol": "selective classification (Chow 1970; El-Yaniv & Wiener 2010; "
                    "Geifman & El-Yaniv 2017): risk-COVERAGE trade-off, never "
                    "abstention alone",
        "operating_point": {"tau": TAU0, "calib_loop": T_CAL,
                            "source": "frozen pin calibration_threshold / *_conf_loop"},
        "engine": {
            "reference": "conformance.ReferenceEngine (frozen pin A/B/M/W/R)",
            "pin": conf.PIN,
            "frozen_vectors_sha256": frozen_sha(),
            "seed_prefix": PREFIX_BASE,
            "noise_formula": "sha256('{tag}|noise|{loop}') first 8 hex, "
                             "mod (2*bound+1) - bound; base bound "
                             f"{BOUND_BASE}, heavy bound {BOUND_HEAVY}",
            "eval_engine": "clean readout + deterministic sha256-derived "
                           "perturbation per (question tag, loop); heavy regime "
                           "uses a separate state prefix and a +/-45 bound",
            "confidence_regimes": {
                "binary_family": "the gated confidence IS the margin of the same "
                                 "distribution the prediction is computed from",
                "scalar_independent": "own hash stream ({tag}|conf), independent "
                                      "of the selection signal (baseline)",
                "scalar_correlated": "the noisy signal's own margin plus small "
                                     "noise ({tag}|cm) — the mechanism the "
                                     "binary family has intrinsically; NOTE: "
                                     "conditioning on a large noisy margin "
                                     "induces a winner's-curse selection "
                                     "effect, so correlated score rows carry "
                                     "that caveat",
            },
            "ground_truth": "clean engine's argmax / min exact cost / max tool "
                            "score at the calibration loop (defined by construction)",
            "pipeline": "predictions built through adapter.build; EVERY reported "
                        "decision (headline and sweep) made through the honest "
                        "call sites adapter.decide / decide_score / decide_act / "
                        "decide_tool / decide_multi — decided status taken from "
                        "the call sites' return values; every scalar payload "
                        "the call sites return is asserted against an "
                        "independent recomputation, and the binary call "
                        "site's argmax-marker payload is checked on every "
                        "deciding call; the scored prediction is the "
                        "adapter-built response (argmax/value/selected)",
        },
        "dataset": {
            "n_binary": N_BINARY, "n_scalar": N_SCALAR, "n_multi_systems": N_MULTI,
            "multi_labels": LABELS, "act_actions": ACT_ACTIONS,
            "tool_vocab": TOOL_VOCAB, "score_values": SCORE_VALUES,
            "tau_grid": TAU_GRID, "alpha_ltt": ALPHA, "delta_ltt": DELTA,
            "deterministic": True, "rng": "none",
        },
        "headline": {
            "choice": headline(choice_u, err_rate, binary_gates("choice")(TAU0)),
            "choice_heavy": headline(choice_hu, err_rate,
                                     binary_gates("choice")(TAU0)),
            "noul": headline(noul_u, err_rate, binary_gates("noul")(TAU0)),
            "noul_heavy": headline(noul_hu, err_rate,
                                   binary_gates("noul")(TAU0)),
            "score_mae": headline(score_u, mae, scalar_gates("score")(TAU0)),
            "score_mae_corr": headline(score_cu, mae, scalar_gates("score")(TAU0)),
            "act": headline(act_u, err_rate, scalar_gates("act")(TAU0)),
            "act_corr": headline(act_cu, err_rate, scalar_gates("act")(TAU0)),
            "tool": headline(tool_u, err_rate, scalar_gates("tool")(TAU0)),
            "tool_corr": headline(tool_cu, err_rate, scalar_gates("tool")(TAU0)),
            "multi_per_label": headline(multi_u, err_rate, multi_gates()(TAU0)),
            "multi_heavy_per_label": headline(multi_hu, err_rate,
                                              multi_gates()(TAU0)),
        },
        "risk_coverage": {
            "choice": sweep(choice_u, err_rate, binary_gates("choice")),
            "choice_heavy": sweep(choice_hu, err_rate, binary_gates("choice")),
            "noul": sweep(noul_u, err_rate, binary_gates("noul")),
            "noul_heavy": sweep(noul_hu, err_rate, binary_gates("noul")),
            "multi_per_label": sweep(multi_u, err_rate, multi_gates()),
            "multi_heavy_per_label": sweep(multi_hu, err_rate, multi_gates()),
            "score_mae": sweep(score_u, mae, scalar_gates("score")),
            "score_mae_corr": sweep(score_cu, mae, scalar_gates("score")),
            "act": sweep(act_u, err_rate, scalar_gates("act")),
            "act_corr": sweep(act_cu, err_rate, scalar_gates("act")),
            "tool": sweep(tool_u, err_rate, scalar_gates("tool")),
            "tool_corr": sweep(tool_cu, err_rate, scalar_gates("tool")),
        },
        "threshold_comparison_ltt": ltt,
        "headline_uncertainty": uncertainty,
        "structural_checks": {
            "binary_wrong_loop_decisions_choice": choice_m,
            "binary_wrong_loop_decisions_noul": noul_m,
            "score_payload": score_p,
            "act_payload": act_p,
            "tool_payload": tool_p,
            "multi_note": "the multi gate is adapter.decide_multi — the "
                          "bare-threshold pointwise lift with NO loop binding "
                          "and NO calibration object (binary-only K = 2, "
                          "recorded design); nothing here prevents a decision "
                          "on any readout by loop matching, so no wrong-loop "
                          "counter is reported for multi",
            "note": "honest_wrong_loop_decisions / wrong_loop_decisions MUST "
                    "be 0 (the loop binding is proved in Lean: "
                    "wrong_loop_never_decides); *_conf_exposure counts what a "
                    "conf-only call site would decide — the misuse the "
                    "contract prevents (MUST be > 0, so the rejection is "
                    "genuinely caused by the loop binding and not by low "
                    "confidence); positive_control_decided > 0 proves the "
                    "same call site DOES decide in-loop responses; "
                    "payload_marker_ok / payload_* counts MUST equal the "
                    "respective decided counts",
        },
        "not_certified": (
            "The LTT comparison above runs under a stated EXCHANGEABILITY "
            "idealization; it does not certify tau on real traffic. Conformal "
            "risk control was not run. NO threshold is certified for "
            "production use: the pinned tau = 75 remains a calibration INPUT."
        ),
    }

    # structural checks must be perfect: no wrong-loop decision anywhere the
    # contract binds loops, payloads always the call-site payloads, positive
    # controls prove the same gates DO decide in-loop, and the exposure
    # counters prove the wrong-loop rejection is caused by the BINDING
    # (the loop-8 response would have decided on confidence alone)
    for m in (choice_m, noul_m, choice_hm, noul_hm):
        assert m["honest_wrong_loop_decisions"] == 0, m
        assert m["positive_control_decided"] > 0, m
        assert m["payload_marker_ok"] == m["positive_control_decided"], m
        assert m["naive_conf_only_exposure"] > 0, m
    for p in (score_p, act_p, tool_p):
        assert p["wrong_loop_decisions"] == 0, p
        assert p["positive_control_decided"] > 0, p
        assert p["wrong_loop_conf_exposure"] > 0, p
        assert p["payload_recomputes" if p is score_p else
                 "payload_is_action" if p is act_p else
                 "payload_is_tool"] == p["decided"] + p["decided_corr"], p

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    JSON_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8")
    MD_PATH.write_text(render_md(result), encoding="utf-8")
    print(f"wrote {JSON_PATH}")
    print(f"wrote {MD_PATH}")
    for k, h in result["headline"].items():
        print(f"{k}: coverage={h['coverage']} selective={h['selective_risk']} "
              f"ungated={h['ungated_risk']}")
    return 0


def _cov_risk(sweep_rows):
    return {row["tau"]: row for row in sweep_rows}


def fr(x, spec=".4f"):
    """Format a risk-like value; None (undefined) renders as an em dash."""
    return "—" if x is None else format(x, spec)


def render_md(r: dict) -> str:
    h = r["headline"]
    eng = r["engine"]
    sc = r["structural_checks"]
    ch, no = sc["binary_wrong_loop_decisions_choice"], \
        sc["binary_wrong_loop_decisions_noul"]
    sp, ap, tp = sc["score_payload"], sc["act_payload"], sc["tool_payload"]
    rc = {k: _cov_risk(v) for k, v in r["risk_coverage"].items()}
    ltt = r["threshold_comparison_ltt"]
    unc = r["headline_uncertainty"]["rows"]
    lines = [
        "# Eval: coverage vs selective risk for the gated contracts (#29)",
        "",
        f"Operating point: tau = {TAU0} (the pinned binary threshold), "
        f"calibration loop t = {T_CAL} (the frozen `*_conf_loop`). Gate "
        "semantics: for choice/noul/score/act/tool the honest call sites "
        "decide iff tau <= confidence AND the response's loop matches the "
        "calibration's bound (loop binding enforced); the multi gate is the "
        "BARE-THRESHOLD pointwise lift (`decide_multi` — NO loop binding and "
        "no calibration object exists at the structural layer, binary-only "
        "K = 2, recorded design). Abstention propagates (deferral, never a "
        "guess).",
        "",
        "Protocol: selective classification — the RISK-COVERAGE TRADE-OFF is "
        "the reported quantity, never abstention alone (Chow 1970; El-Yaniv & "
        "Wiener 2010; Geifman & El-Yaniv 2017). Every number below is an "
        "EMPIRICAL claim about this synthetic dataset and the reference "
        "engine; none is a theorem. Every decision — headline and sweep — is "
        "made through the production adapter's honest call sites "
        "(`adapter.decide*`): the decided/abstained status comes from the "
        "call sites' return values; at the operating point every scalar "
        "payload they return is asserted against an independent "
        "recomputation, and the binary call site's argmax-marker payload "
        "is checked on every deciding call; "
        "the scored prediction is the adapter-built response.",
        "",
        "## Dataset and engine",
        "",
        "- **Reference engine**: `conformance.ReferenceEngine` — the same "
        "sha256 -> h0 -> LCG pin the frozen vectors use "
        f"(A={conf.PIN['A']}, B={conf.PIN['B']}, M={conf.PIN['M']}, "
        f"W={conf.PIN['W']}, R={conf.PIN['R']}).",
        f"- **Frozen-vector pin**: sha256 `{eng['frozen_vectors_sha256']}` "
        "(the exact `test-vectors/tier1.json` pin this run executed against).",
        f"- **Data seed/tag prefix**: `{PREFIX_BASE}/<type>/<index>` (heavy "
        f"regime: `{PREFIX_HEAVY}/...`); noise = sha256 of "
        f"'{'{tag}|noise|{loop}'}' first 8 hex mod (2*bound+1) - bound, base "
        f"bound ±{BOUND_BASE}, heavy bound ±{BOUND_HEAVY} (clamped at 0/100).",
        "- **Regimes**: BASE (±16) — under it a binary argmax flip caps the "
        "noisy confidence below 67, so binary selective risk at tau >= 67 is "
        "zero BY CONSTRUCTION of the noise bound; HEAVY (±45, separate "
        "prefix) — flips possible at any confidence UP TO ~94/95 (so the "
        "binary curve is empirically informative from tau = 70 through 95; "
        "tau = 100 stays zero by construction — a bound >= 50 already "
        "flips the p_clean = 50 tie side, and >= 51 the p_clean = 49 "
        "side); CORRELATED confidence (score/act/tool) — confidence "
        "derived from the noisy signal's own margin plus small noise, "
        "alongside the independent-stream baseline.",
        "- **Ground truth**: defined BY CONSTRUCTION — the clean engine's "
        "argmax (binary/multi), floor of the clean exact EV (score), clean "
        "min-exact-cost action with the first-declared tie-break (act), clean "
        "max-score tool (tool) — all at the calibration loop.",
        "- **Pipeline**: predictions built through `adapter.build`; every "
        "reported decision made through the honest call sites `adapter.decide`"
        " / `decide_score` / `decide_act` / `decide_tool` / `decide_multi`.",
        f"- **Size**: {N_BINARY} binary questions per type and regime "
        f"(choice, noul — base and HEAVY), {N_SCALAR} scalar scenarios each "
        f"(score, act, tool — two confidence regimes each), {N_MULTI} multi "
        f"systems x {len(LABELS)} labels = {N_MULTI * len(LABELS)} label "
        "decisions (base and heavy).",
        "- Fully deterministic: no RNG, no clock; rerunning "
        "`python3 conformance/eval_harness.py` reproduces this report and its "
        "JSON twin byte-identically.",
        "",
        "## Headline metrics at the operating point",
        "",
        "| contract | n | decided | coverage | abstention | selective risk | "
        "ungated risk | risk reduction |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, label in [
        ("choice", "choice (error rate, base ±16)"),
        ("choice_heavy", "choice (error rate, HEAVY ±45)"),
        ("noul", "noul (error rate, base ±16)"),
        ("noul_heavy", "noul (error rate, HEAVY ±45)"),
        ("score_mae", "score (MAE of value, independent conf)"),
        ("score_mae_corr", "score (MAE, correlated conf)"),
        ("act", "act (wrong cheapest-action rate, independent conf)"),
        ("act_corr", "act (wrong cheapest-action rate, correlated conf)"),
        ("tool", "tool (wrong-selection rate, independent conf)"),
        ("tool_corr", "tool (wrong-selection rate, correlated conf)"),
        ("multi_per_label", "multi (per-label error rate, base)"),
        ("multi_heavy_per_label", "multi (per-label error rate, HEAVY)"),
    ]:
        m = h[key]
        lines.append(
            f"| {label} | {m['n']} | {m['decided']} | {m['coverage']:.2%} | "
            f"{m['abstention_rate']:.2%} | {fr(m['selective_risk'])} | "
            f"{fr(m['ungated_risk'])} | "
            f"{'—' if m['risk_reduction'] is None else format(m['risk_reduction'], '+.4f')} |")
    lines += [
        "",
        "Selective risk = the metric AMONG DECIDED questions only; ungated "
        "risk = the same metric with the gate removed (tau = 0 baseline); "
        "an em dash means NOTHING was decided at that operating point (the "
        "risk is undefined, never silently 0). Score risk is the mean "
        "absolute error of the predicted value against the clean EV floor "
        "(points on the 0-100 scale); all other rows are error rates.",
        "",
        "### Finite-sample uncertainty of the headline rows",
        "",
        f"Pointwise (non-multiplicity-adjusted) bounds: for error-rate rows "
        f"the Clopper-Pearson (1 - {DELTA}) upper bound on the decided "
        "subset's error rate; for MAE rows the standard error of the mean.",
        "",
        "| contract | n decided | errors | point estimate | uncertainty |",
        "|---|---|---|---|---|",
    ]
    for key, label in [
        ("choice", "choice (base)"), ("choice_heavy", "choice (HEAVY)"),
        ("noul", "noul (base)"), ("noul_heavy", "noul (HEAVY)"),
        ("score_mae", "score (independent)"),
        ("score_mae_corr", "score (correlated)"),
        ("act", "act (independent)"), ("act_corr", "act (correlated)"),
        ("tool", "tool (independent)"), ("tool_corr", "tool (correlated)"),
        ("multi_per_label", "multi per label (base)"),
        ("multi_heavy_per_label", "multi per label (HEAVY)"),
    ]:
        u = unc[key]
        if u["metric"] == "error rate":
            lines.append(f"| {label} | {u['n_decided']} | {u['errors']} | "
                         f"{fr(u['point'])} | CP upper {fr(u['cp_upper'])} |")
        else:
            lines.append(f"| {label} | {u['n_decided']} | — | "
                         f"{fr(u['mean'], '.3f')} | SE ±{fr(u['se'], '.3f')} |")
    lines += [
        "",
        "## Risk-coverage curves (through the honest call sites)",
        "",
        "One (coverage, risk) pair per curve; risk is undefined (—) where "
        "nothing is decided.",
        "",
    ]
    curve_cols = [("choice", "choice"), ("choice_heavy", "choice-H"),
                  ("noul", "noul"), ("noul_heavy", "noul-H"),
                  ("multi_per_label", "multi"),
                  ("multi_heavy_per_label", "multi-H"),
                  ("score_mae", "score (MAE)"),
                  ("score_mae_corr", "score-C (MAE)"),
                  ("act", "act"), ("act_corr", "act-C"),
                  ("tool", "tool"), ("tool_corr", "tool-C")]
    assert len({k for k, _ in curve_cols}) == len(curve_cols)
    # cross-table consistency: the curve table's operating-point coverage
    # must equal the headline table's coverage for every curve
    for key, _ in curve_cols:
        assert abs(rc[key][TAU0]["coverage"] - h[key]["coverage"]) < 1e-9, key
        r0, r1 = rc[key][TAU0]["risk"], h[key]["selective_risk"]
        assert (r0 is None) == (r1 is None) and (
            r0 is None or abs(r0 - r1) < 1e-9), (key, r0, r1)
    header = ["tau"]
    for _, name in curve_cols:
        header += [f"{name} cov", f"{name} risk"]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("|" + "---|" * len(header))
    for tau in TAU_GRID:
        row = [str(tau)]
        for key, _ in curve_cols:
            row += [f"{rc[key][tau]['coverage']:.2%}",
                    fr(rc[key][tau]['risk'])]
        lines.append("| " + " | ".join(row) + " |")
        assert len(row) == len(header), (len(row), len(header))
    lines += [
        "",
        "**Reading — where the risk reduction comes from, and where it does "
        "not.** For the binary-family contracts under the BASE regime the "
        "gated confidence IS the margin of the same distribution the "
        "prediction is computed from: with a ±16 perturbation, flipping a "
        "prediction requires the noisy probability to cross the 50/50 "
        "boundary, which caps the achievable confidence below 67 — so the "
        f"BASE risk-coverage curve is informative only at tau = 60 (choice "
        f"risk {fr(rc['choice'][0]['risk'])} ungated -> "
        f"{fr(rc['choice'][60]['risk'])} at tau 60 -> "
        f"{fr(rc['choice'][TAU0]['risk'])} at the pinned tau {TAU0}); every "
        "point at tau >= 70 is zero BY CONSTRUCTION of the noise bound, not "
        "by empirical discovery. The HEAVY regime (±45) removes that ceiling "
        f"up to tau = 95 (choice risk {fr(rc['choice_heavy'][0]['risk'])} "
        f"ungated -> {fr(rc['choice_heavy'][TAU0]['risk'])} at tau {TAU0} — "
        "errors REMAIN possible and observed at the operating point). For "
        "score, act and tool under the INDEPENDENT-confidence baseline the "
        "gate trades coverage without a modeled risk benefit — the "
        "confidence stream carries no information about the selection. Under "
        "the CORRELATED regime the confidence is derived from the noisy "
        "signal's own margin (the mechanism the binary family has "
        f"intrinsically): act shows the trade-off (risk "
        f"{fr(rc['act_corr'][0]['risk'])} ungated -> "
        f"{fr(h['act_corr']['selective_risk'])} decided at "
        f"{h['act_corr']['coverage']:.0%} coverage), tool likewise "
        f"({fr(rc['tool_corr'][0]['risk'])} -> "
        f"{fr(h['tool_corr']['selective_risk'])} at "
        f"{h['tool_corr']['coverage']:.0%} coverage), while the correlated "
        f"score shows NO MAE benefit at its decided subset "
        f"({fr(rc['score_mae_corr'][0]['risk'], '.3f')} -> "
        f"{fr(h['score_mae_corr']['selective_risk'], '.3f')}) — a "
        "winner's-curse selection effect, not sampling noise: conditioning "
        "on a large noisy-weight margin selects instances whose opposing "
        "weights took larger perturbations. Whether a REAL "
        "engine's self-reported confidence behaves like the independent or "
        "the correlated regime is a calibration question about the engine, "
        "not a property the contract layer can supply.",
        "",
        "## Threshold comparison: Learn-then-Test (deterministic, idealized)",
        "",
        f"Method: {ltt['method']} ALPHA = {ALPHA} (target risk), "
        f"DELTA = {DELTA} (failure probability).",
        "",
        "| contract | selected tau | calib n(decided) | CP upper bound "
        "(at DELTA/K) | test coverage | test risk |",
        "|---|---|---|---|---|---|",
    ]
    for key, label in [("choice", "choice (base)"),
                       ("choice_heavy", "choice (HEAVY)"),
                       ("noul", "noul (base)"),
                       ("noul_heavy", "noul (HEAVY)"),
                       ("multi_per_label", "multi per label (base)"),
                       ("multi_heavy_per_label", "multi per label (HEAVY)"),
                       ("act_corr", "act (correlated)"),
                       ("tool_corr", "tool (correlated)")]:
        v = ltt["results"][key]
        sel = v["selected_tau"] if v["selected_tau"] is not None else "empty set"
        ucb = fr(v["calib_ucb"])
        risk = fr(v["test_risk"])
        lines.append(f"| {label} | {sel} | {v['calib_decided']} | {ucb} | "
                     f"{v['test_coverage']:.2%} | {risk} |")
    n_needed = math.ceil(math.log(DELTA / len(TAU_GRID)) / math.log(1 - ALPHA))
    lines += [
        "",
        f"Idealization (stated, not hidden): {ltt['idealization']}. One "
        "additional caveat for REAL multi traffic: the synthetic generator "
        "draws each label from its own hash stream (independent labels), so "
        "the per-label Binomial CP bound is valid HERE; on real traffic "
        "where labels within a system are correlated, the system-level "
        "split alone does not fix the effective sample size and per-label "
        "binomial bounds would OVERSTATE it.",
        "",
        "Reading: with a Bonferroni union bound over the "
        f"{len(TAU_GRID)}-point grid, certifying a risk bound of 5% needs "
        f"at least {n_needed} error-free decided CALIBRATION units (the "
        "0-error Clopper-Pearson bound at failure probability "
        f"{DELTA / len(TAU_GRID):.5f} only drops below {ALPHA} past that "
        "n) — a hard floor, not a soft tendency. Against that floor: "
        "choice/noul/multi (base) and act (correlated) clear it and "
        "certify (their zero-error tails have enough decided calibration "
        "units); multi (HEAVY) certifies tau = "
        f"{ltt['results']['multi_heavy_per_label']['selected_tau']} with a "
        "NONZERO bounded test risk; choice and noul (HEAVY) return the "
        "empty set "
        "because their thresholds with >= "
        f"{n_needed} decided units incur too many errors while their "
        "low-error high-tau thresholds decide fewer units than the floor; "
        "tool (correlated) returns the empty set because its zero-error "
        f"tail decides fewer than {n_needed} calibration units.",
        "",
        "## Structural misuse checks (contract layer)",
        "",
        "| check | result |",
        "|---|---|",
        f"| choice: decisions on loop-{T_WRONG} responses with a loop-{T_CAL} "
        f"calibration (honest call site) | {ch['honest_wrong_loop_decisions']} "
        f"of {N_BINARY} (MUST be 0 — proved in Lean: "
        "`wrong_loop_never_decides`) |",
        f"| noul: same check (its OWN `qtype: noul` calibration) | "
        f"{no['honest_wrong_loop_decisions']} of {N_BINARY} (MUST be 0) |",
        f"| score: loop-{T_WRONG} responses decided at the loop-{T_CAL} calib | "
        f"{sp['wrong_loop_decisions']} of {N_SCALAR} (MUST be 0) |",
        f"| act: loop-{T_WRONG} responses decided at the loop-{T_CAL} calib | "
        f"{ap['wrong_loop_decisions']} of {N_SCALAR} (MUST be 0) |",
        f"| tool: loop-{T_WRONG} responses decided at the loop-{T_CAL} calib | "
        f"{tp['wrong_loop_decisions']} of {N_SCALAR} (MUST be 0) |",
        "| positive controls: the SAME call sites DO decide in-loop responses | "
        f"choice {ch['positive_control_decided']}/{N_BINARY}, noul "
        f"{no['positive_control_decided']}/{N_BINARY}, score "
        f"{sp['positive_control_decided']}/{N_SCALAR}, act "
        f"{ap['positive_control_decided']}/{N_SCALAR}, tool "
        f"{tp['positive_control_decided']}/{N_SCALAR} (each MUST be > 0) |",
        "| conf-only exposure on loop-8 responses (a conf-only call site "
        "WOULD decide — the rejection is caused by the loop binding, not by "
        "low confidence; each MUST be > 0) | "
        f"choice {ch['naive_conf_only_exposure']}/{N_BINARY}, noul "
        f"{no['naive_conf_only_exposure']}/{N_BINARY}, score "
        f"{sp['wrong_loop_conf_exposure']}/{N_SCALAR}, act "
        f"{ap['wrong_loop_conf_exposure']}/{N_SCALAR}, tool "
        f"{tp['wrong_loop_conf_exposure']}/{N_SCALAR} |",
        "| multi: the gate is the BARE-THRESHOLD lift — there is NO loop "
        "binding (no loop metadata exists at the structural layer), so no "
        "wrong-loop counter applies; this is a recorded design property, not "
        "a defect | — |",
        "| binary: call-site payloads (the argmax marker) correct on every "
        f"deciding base-regime call at the operating point | choice "
        f"{ch['payload_marker_ok']}/"
        f"{ch['positive_control_decided']}, noul {no['payload_marker_ok']}/"
        f"{no['positive_control_decided']} |",
        f"| score: decided PAYLOADS (from `decide_score`, BOTH confidence "
        f"regimes) equaling the independently recomputed EV floor | "
        f"{sp['payload_recomputes']}/{sp['decided'] + sp['decided_corr']} "
        "decided (payload is the VALUE, never the confidence) |",
        "| score: decided payloads equaling the confidence (diagnostic) | "
        f"{sp['payload_is_conf']}/{sp['decided'] + sp['decided_corr']} |",
        f"| act: decided payloads (from `decide_act`, BOTH regimes) equaling "
        f"the computed min-exact-cost selection | {ap['payload_is_action']}/"
        f"{ap['decided'] + ap['decided_corr']} decided |",
        f"| tool: decided payloads (from `decide_tool`, BOTH regimes) "
        f"equaling the engine-supplied selection | {tp['payload_is_tool']}/"
        f"{tp['decided'] + tp['decided_corr']} decided |",
        "",
        "## What these numbers do NOT license",
        "",
        "- A probability licenses a statement about GROUPS of decisions, "
        "never about one decision (arXiv:2610.36311): a selective risk of a "
        "few percent is a property of this dataset's decided subset, not a "
        "promise about any single gated call.",
        "- A gate's promise holds only with a lower bound checked on data "
        "LIKE ITS TRAFFIC: this dataset is a deterministic synthetic "
        "perturbation of the reference engine's readouts, not a real engine "
        "and not production traffic.",
        "- ZERO observed selective risk does not mean zero error risk: the "
        "finite-sample CP upper bounds above stay in the few-percent range "
        "even at 0 observed errors, and under the BASE ±16 noise bound "
        "errors at tau >= 67 are IMPOSSIBLE by construction — the HEAVY "
        "regime exists precisely to keep the curve falsifiable.",
        "- The multi gate has NO loop binding (binary-only K = 2, recorded "
        "design): the wrong-loop guarantees demonstrated for the bound "
        "contracts do NOT extend to multi.",
        "- The lack of risk reduction under the INDEPENDENT-confidence "
        "baseline reflects that synthetic model, not evidence for or against "
        "gating score/act/tool on a real calibrated engine; the CORRELATED "
        "regime shows what a margin-tracking confidence could buy — with "
        "the winner's-curse caveat above for score.",
        "- Results are specific to one calibration loop (t = 5) and fixed "
        "synthetic vocabularies/cost grids.",
        "- The empirical layer never enters Lean: no claim in this report is "
        "a theorem, and nothing here changes the frozen vectors or the proof "
        "audit.",
        "- Ground truth here is the CLEAN engine's own output (defined by "
        "construction), so the numbers measure robustness of the gated "
        "pipeline to readout perturbation — not alignment with any external "
        "reality.",
        "",
        "## Reproduction",
        "",
        "```",
        "python3 conformance/eval_harness.py   # regenerates this report and "
        "the .json twin byte-identically",
        "```",
        "",
        "Requires a clean checkout of the repo tree containing this file "
        "(the script imports `conformance.py`, which pins the frozen-vector "
        f"sha256 — this run executed against `{eng['frozen_vectors_sha256']}` "
        "— and `adapter.py`). Engine versions: the reference engine and the "
        "pin are the ones in `conformance/conformance.py` of that tree. "
        "Dataset parameters: tag prefix `" + PREFIX_BASE + "/<type>/<index>` "
        f"(heavy: `{PREFIX_HEAVY}/...`), noise formula and bounds, tau grid, "
        "vocabularies, and the LTT split/alpha are all in the script header "
        "and the JSON twin (`docs/reports/eval-selective-risk-2026-11-28.json`).",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
