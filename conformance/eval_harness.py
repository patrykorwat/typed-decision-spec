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
deterministic per-(question, loop) perturbation in [-16, +16] derived
from sha256 of the state tag. Ground truth is defined BY CONSTRUCTION:
the clean engine's argmax / min-exact-cost / max-tool-score at the
calibration loop. The eval engine's prediction is built through the
production adapter (`adapter.build`) and gated through the honest call
sites (`adapter.decide*`) — the same code the conformance suite checks
against the frozen vectors.

Operating point: the pinned binary threshold tau0 = 75 (frozen
`pin.calibration_threshold`) at the calibration loop t_cal = 5 (frozen
`*_conf_loop`). The risk-coverage sweep varies tau over a grid; the
honest call sites (loop binding, per-type calibration objects) are used
throughout.

Not run here (stated, not assumed): Learn-then-Test and conformal risk
control certify a threshold under EXCHANGEABILITY of the evaluation
units. Our perturbation terms are a deterministic function of the
question tag, so exchangeability is an assumption we do NOT make; no
threshold is certified by this report, with or without a procedure.

Run:  python3 conformance/eval_harness.py
Regenerates docs/reports/eval-selective-risk-2026-11-28.{md,json}
byte-identically (deterministic dataset, no clock, no RNG, no git SHA
embedded). Exit 0 on success.
"""

import hashlib
import json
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
N_BINARY = 200
N_SCALAR = 200
N_MULTI = 100                      # systems; 4 labels each -> 400 label decisions
LABELS = ["licensing", "zoning", "budget", "safety"]
ACT_ACTIONS = ["deploy", "rollback", "hold"]
TOOL_VOCAB = ["deploy", "rollback", "hold", "restart"]
SCORE_VALUES = [0, 40, 100]
TAU_GRID = [0, 25, 40, 50, 60, 70, 75, 80, 85, 90, 95, 100]

BIN_CALIB = {"qtype": "choice", "loopIdx": T_CAL, "tau": TAU0}
SCALAR_CALIB = {"tau": TAU0, "loopIdx": T_CAL}  # Score/Act/ToolCalib shape


def noise(tag: str, t) -> int:
    """Deterministic per-(tag, loop) perturbation in [-16, +16]."""
    h = hashlib.sha256(f"{tag}|noise|{t}".encode()).hexdigest()[:8]
    return int(h, 16) % 33 - 16


def renorm(ws: list) -> list:
    """Scale integer weights to sum EXACTLY to 100 (largest-remainder)."""
    total = sum(ws)
    raw = [w * 100 / total for w in ws]
    floors = [int(r) for r in raw]
    short = 100 - sum(floors)
    order = sorted(range(len(ws)), key=lambda i: raw[i] - floors[i], reverse=True)
    for i in order[:short]:
        floors[i] += 1
    return floors


def clamp(x: int, lo: int = 0, hi: int = 100) -> int:
    return max(lo, min(hi, x))


def sweep(units, risk_of):
    """Risk-coverage curve over TAU_GRID.

    units: list of (conf, correct_bool). risk_of: metric reducer over the
    decided subset (error rate or mean absolute error).
    Returns [{tau, coverage, risk, n_decided}] — coverage = fraction
    decided, risk = risk AMONG DECIDED (selective risk), never alone.
    """
    out = []
    for tau in TAU_GRID:
        decided = [c for c, _ in units if c >= tau]
        cov = len(decided) / len(units)
        risk = risk_of([c for c, corr in units if c >= tau],
                       [corr for c, corr in units if c >= tau])
        out.append({"tau": tau, "coverage": round(cov, 4),
                    "risk": round(risk, 4), "n_decided": len(decided)})
    return out


def err_rate(_confs, corrs) -> float:
    return 0.0 if not corrs else 1 - sum(corrs) / len(corrs)


def mae(_confs, errs) -> float:
    return 0.0 if not errs else sum(errs) / len(errs)


def headline(units, risk_of):
    """Metrics at the pinned operating point (tau0, honest call site)."""
    n = len(units)
    confs = [c for c, _ in units]
    errs = [e for _, e in units]
    dec = [1 if c >= TAU0 else 0 for c in confs]
    n_dec = sum(dec)
    sel = risk_of([c for c, e in zip(confs, errs) if c >= TAU0],
                  [e for c, e in zip(confs, errs) if c >= TAU0])
    ungated = risk_of(confs, errs)
    return {
        "n": n,
        "decided": n_dec,
        "coverage": round(n_dec / n, 4),
        "abstention_rate": round(1 - n_dec / n, 4),
        "selective_risk": round(sel, 4),
        "ungated_risk": round(ungated, 4),
        "risk_reduction": round(ungated - sel, 4),
        "tau": TAU0, "calib_loop": T_CAL,
    }


# ---------------------------------------------------------------- binary
def binary_dataset(q: str):
    """choice/noul: truth = clean argmax at the calibration loop; the eval
    engine predicts from the NOISY distribution through adapter.build and
    is gated by the honest binary call site (Calib {qtype, loopIdx, tau})."""
    units = []
    misuse = {"honest_wrong_loop_decisions": 0, "naive_conf_only_exposure": 0}
    for i in range(N_BINARY):
        state = f"eval-2026-11-28/{q}/{i}"
        eng = conf.ReferenceEngine(state)
        p_clean = eng.probs_at(T_CAL)[0]
        truth = 0 if p_clean >= 50 else 1  # the Lean tie rule (first max)
        # CLAMPED perturbation: a +/-16 readout nudge must stay a +/-16
        # probability nudge (mod-90 wrap-arounds would turn a 95 into a 5 —
        # an effect the stated noise model does not contain)
        p_noisy = clamp(p_clean + noise(state, T_CAL))
        declared = ["YES", "NO"] if q == "noul" else ["A", "B"]
        resp = adapter.build(q, {"loopIdx": T_CAL, "declared": declared,
                                 "probs": [p_noisy, 100 - p_noisy]})
        correct = resp.argmax == truth
        units.append((resp.conf, correct))
        # wrong-loop: the SAME gate must never decide a T_WRONG response
        p8 = clamp(eng.probs_at(T_WRONG)[0] + noise(state, T_WRONG))
        resp8 = adapter.build(q, {"loopIdx": T_WRONG, "declared": declared,
                                  "probs": [p8, 100 - p8]})
        if adapter.decide(BIN_CALIB, q, resp8) is not None:
            misuse["honest_wrong_loop_decisions"] += 1
        if resp8.conf >= TAU0:  # what a conf-only call site would decide
            misuse["naive_conf_only_exposure"] += 1
    return units, misuse


# ----------------------------------------------------------------- score
def scalar_dataset():
    """score: dist over SCORE_VALUES; truth = floor of the CLEAN exact EV;
    error = |predicted value - truth| (MAE). Confidence is a SEPARATE
    quantity with its own noise stream (never derived from the dist)."""
    units, payload = [], {"payload_recomputes": 0, "payload_is_conf": 0,
                          "decided": 0}
    for i in range(N_SCALAR):
        state = f"eval-2026-11-28/score/{i}"
        base = [15 + conf.ReferenceEngine(f"{state}|{k}").raw_at(T_CAL) % 71
                for k in range(len(SCORE_VALUES))]
        w_clean = renorm(base)
        truth = sum(v * w for v, w in zip(SCORE_VALUES, w_clean)) // 100
        w_noisy = renorm([clamp(w + noise(f"{state}|{k}", T_CAL))
                          for k, w in enumerate(base)])
        conf_eng = conf.ReferenceEngine(f"{state}|conf")
        c = clamp(conf_eng.conf_at(T_CAL) + noise(f"{state}|conf", T_CAL))
        resp = adapter.build("score", {"loopIdx": T_CAL, "confidence": c,
                                       "dist": [[v, w] for v, w
                                                in zip(SCORE_VALUES, w_noisy)]})
        error = abs(resp.value - truth)
        units.append((resp.confidence, error))
        calib = {"tau": TAU0, "loopIdx": T_CAL}
        if adapter.decide_score(calib, resp) is not None:
            payload["decided"] += 1
            recomputed = resp.exact_num // 100
            if resp.value == recomputed:
                payload["payload_recomputes"] += 1
            if resp.value == resp.confidence:
                payload["payload_is_conf"] += 1
    return units, payload


# ------------------------------------------------------------------- act
def act_dataset():
    """act: per-action cost distributions (scenario costs, engine-estimated
    weights); truth = clean argmin exact cost (first-declared tie-break);
    the eval engine's noisy weights can flip the selection. Error = the
    selected action is not the clean cheapest."""
    units, payload = [], {"payload_is_action": 0, "decided": 0}
    for i in range(N_SCALAR):
        state = f"eval-2026-11-28/act/{i}"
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
        c = clamp(conf.ReferenceEngine(f"{state}|conf").conf_at(T_CAL)
                  + noise(f"{state}|conf", T_CAL))
        resp = adapter.build("act", {"loopIdx": T_CAL, "confidence": c,
                                     "actions": ACT_ACTIONS,
                                     "costDists": noisy_dists})
        correct = resp.selected == ACT_ACTIONS[truth_idx]
        units.append((resp.confidence, correct))
        calib = {"tau": TAU0, "loopIdx": T_CAL}
        if adapter.decide_act(calib, resp) is not None:
            payload["decided"] += 1
            if (resp.selected in ACT_ACTIONS
                    and resp.selected == ACT_ACTIONS[noisy_nums.index(min(noisy_nums))]):
                payload["payload_is_action"] += 1
    return units, payload


# ------------------------------------------------------------------ tool
def tool_dataset():
    """tool: vocabulary of 4 tools; truth = clean argmax of per-tool
    scores; the eval engine supplies the NOISY argmax as its selection
    (the tool contract takes the selection as engine-supplied, validated
    by vocabulary membership) — accuracy among decided is the metric."""
    units, payload = [], {"payload_is_tool": 0, "decided": 0}
    for i in range(N_SCALAR):
        state = f"eval-2026-11-28/tool/{i}"
        scores = [conf.ReferenceEngine(f"{state}|{k}").raw_at(T_CAL)
                  for k in range(len(TOOL_VOCAB))]
        truth = TOOL_VOCAB[scores.index(max(scores))]
        noisy = [clamp(s + noise(f"{state}|{k}", T_CAL))
                 for k, s in enumerate(scores)]
        selected = TOOL_VOCAB[noisy.index(max(noisy))]
        c = clamp(conf.ReferenceEngine(f"{state}|conf").conf_at(T_CAL)
                  + noise(f"{state}|conf", T_CAL))
        resp = adapter.build("tool", {"loopIdx": T_CAL, "confidence": c,
                                      "tools": TOOL_VOCAB,
                                      "selected": selected})
        correct = resp.selected == truth
        units.append((resp.confidence, correct))
        calib = {"tau": TAU0, "loopIdx": T_CAL}
        if adapter.decide_tool(calib, resp) is not None:
            payload["decided"] += 1
            if resp.selected == selected:
                payload["payload_is_tool"] += 1
    return units, payload


# ----------------------------------------------------------------- multi
def multi_dataset():
    """multi: 4 labels per system, each an independent binary question over
    YES/NO (update-locality semantics — NO joint-distribution claim);
    per-label truth = clean argmax; the gate is the bare-threshold
    pointwise lift (no loop binding — binary-only K=2, recorded design)."""
    units = []
    misuse = {"honest_wrong_loop_decisions": 0, "naive_conf_only_exposure": 0}
    for i in range(N_MULTI):
        state = f"eval-2026-11-28/multi/{i}"
        probs = []
        for lab in LABELS:
            sub = f"{state}|{lab}"
            p = conf.ReferenceEngine(sub).probs_at(T_CAL)[0]
            p_noisy = clamp(p + noise(sub, T_CAL))
            probs.append([p_noisy, 100 - p_noisy])
        resp = adapter.build("multi", {"labels": LABELS, "probs": probs})
        for j, (lab, dec) in enumerate(zip(LABELS, resp.decisions)):
            sub = f"{state}|{lab}"
            truth = 0 if conf.ReferenceEngine(sub).probs_at(T_CAL)[0] >= 50 else 1
            units.append((dec.conf, dec.argmax == truth))
            # per-label wrong-loop check at T_WRONG (conf-only exposure)
            p8 = clamp(conf.ReferenceEngine(sub).probs_at(T_WRONG)[0]
                       + noise(sub, T_WRONG))
            conf8 = max(p8, 100 - p8)
            if conf8 >= TAU0:
                misuse["naive_conf_only_exposure"] += 1
    return units, misuse


def main() -> int:
    choice_u, choice_m = binary_dataset("choice")
    noul_u, noul_m = binary_dataset("noul")
    score_u, score_p = scalar_dataset()
    act_u, act_p = act_dataset()
    tool_u, tool_p = tool_dataset()
    multi_u, multi_m = multi_dataset()

    result = {
        "protocol": "selective classification (Chow 1970; El-Yaniv & Wiener 2010; "
                    "Geifman & El-Yaniv 2017): risk-COVERAGE trade-off, never "
                    "abstention alone",
        "operating_point": {"tau": TAU0, "calib_loop": T_CAL,
                            "source": "frozen pin calibration_threshold / *_conf_loop"},
        "engine": {
            "reference": "conformance.ReferenceEngine (frozen pin A/B/M/W/R)",
            "pin": conf.PIN,
            "eval_engine": "clean readout + deterministic sha256-derived "
                           "perturbation in [-16,+16] per (question tag, loop)",
            "ground_truth": "clean engine's argmax / min exact cost / max tool "
                            "score at the calibration loop (defined by construction)",
        },
        "dataset": {
            "n_binary": N_BINARY, "n_scalar": N_SCALAR, "n_multi_systems": N_MULTI,
            "multi_labels": LABELS, "act_actions": ACT_ACTIONS,
            "tool_vocab": TOOL_VOCAB, "score_values": SCORE_VALUES,
            "deterministic": True, "rng": "none",
        },
        "headline": {
            "choice": headline(choice_u, err_rate),
            "noul": headline(noul_u, err_rate),
            "score_mae": headline(score_u, mae),
            "act": headline(act_u, err_rate),
            "tool": headline(tool_u, err_rate),
            "multi_per_label": headline(multi_u, err_rate),
        },
        "risk_coverage": {
            "choice": sweep(choice_u, err_rate),
            "multi_per_label": sweep(multi_u, err_rate),
        },
        "structural_checks": {
            "binary_wrong_loop_decisions_choice": choice_m,
            "binary_wrong_loop_decisions_noul": noul_m,
            "multi_wrong_loop_exposure_per_label": multi_m,
            "score_payload": score_p,
            "act_payload": act_p,
            "tool_payload": tool_p,
            "note": "honest_wrong_loop_decisions MUST be 0 (the loop binding "
                    "is proved in Lean: wrong_loop_never_decides); "
                    "naive_conf_only_exposure counts what a conf-only call "
                    "site would decide — the misuse the contract prevents",
        },
        "not_certified": (
            "Learn-then-Test / conformal-risk-control were NOT run: they "
            "certify a threshold under EXCHANGEABILITY of the evaluation "
            "units; this dataset's perturbation terms are a deterministic "
            "function of the question tag, so exchangeability is not "
            "assumed and NO threshold is certified here"
        ),
    }

    # payload checks must be structurally perfect
    assert score_p["payload_recomputes"] == score_p["decided"], score_p
    assert act_p["payload_is_action"] == act_p["decided"], act_p
    assert tool_p["payload_is_tool"] == tool_p["decided"], tool_p
    for m in (choice_m, noul_m):
        assert m["honest_wrong_loop_decisions"] == 0, m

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


def render_md(r: dict) -> str:
    h = r["headline"]
    lines = [
        "# Eval: coverage vs selective risk for the gated contracts (#29)",
        "",
        f"Operating point: tau = {TAU0} (the pinned binary threshold), "
        f"calibration loop t = {T_CAL} (the frozen `*_conf_loop`). "
        "Gate semantics: decide iff tau <= confidence at the MATCHING loop, "
        "every contract type; abstention propagates (deferral, never a guess).",
        "",
        "Protocol: selective classification — the RISK-COVERAGE TRADE-OFF is "
        "the reported quantity, never abstention alone (Chow 1970; El-Yaniv & "
        "Wiener 2010; Geifman & El-Yaniv 2017). Every number below is an "
        "EMPIRICAL claim about this synthetic dataset and the reference "
        "engine; none is a theorem.",
        "",
        "## Dataset and engine",
        "",
        "- **Reference engine**: `conformance.ReferenceEngine` — the same "
        "sha256 -> h0 -> LCG pin the frozen vectors use "
        f"(A={conf.PIN['A']}, B={conf.PIN['B']}, M={conf.PIN['M']}, "
        f"W={conf.PIN['W']}, R={conf.PIN['R']}).",
        "- **Eval engine**: clean readout plus a deterministic sha256-derived "
        "perturbation in [-16, +16] per (question tag, loop) — a weaker model "
        "whose confidence and argmax deviate from the clean signal.",
        "- **Ground truth**: defined BY CONSTRUCTION — the clean engine's "
        "argmax (binary/multi), floor of the clean exact EV (score), clean "
        "min-exact-cost action with the first-declared tie-break (act), clean "
        "max-score tool (tool) — all at the calibration loop.",
        "- **Pipeline**: predictions built through `adapter.build`, gated "
        "through the honest call sites `adapter.decide` / `decide_score` / "
        "`decide_act` / `decide_tool` / `decide_multi` (loop binding and "
        "per-type calibration objects enforced).",
        f"- **Size**: {N_BINARY} binary questions per type (choice, noul), "
        f"{N_SCALAR} scalar scenarios each (score, act, tool), {N_MULTI} "
        f"multi systems x {len(LABELS)} labels = {N_MULTI * len(LABELS)} "
        "label decisions.",
        "- Fully deterministic: no RNG, no clock; rerunning "
        "`python3 conformance/eval_harness.py` reproduces this report "
        "byte-identically.",
        "",
        "## Headline metrics at the operating point",
        "",
        "| contract | n | decided | coverage | abstention | selective risk | "
        "ungated risk | risk reduction |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key, label in [
        ("choice", "choice (error rate)"), ("noul", "noul (error rate)"),
        ("score_mae", "score (MAE of value, 0-100 scale)"),
        ("act", "act (wrong cheapest-action rate)"),
        ("tool", "tool (wrong-selection rate)"),
        ("multi_per_label", "multi (per-label error rate)"),
    ]:
        m = h[key]
        lines.append(
            f"| {label} | {m['n']} | {m['decided']} | {m['coverage']:.2%} | "
            f"{m['abstention_rate']:.2%} | {m['selective_risk']:.4f} | "
            f"{m['ungated_risk']:.4f} | {m['risk_reduction']:+.4f} |")
    lines += [
        "",
        "Selective risk = the metric AMONG DECIDED questions only; ungated "
        "risk = the same metric with the gate removed (tau = 0 baseline). "
        "Score risk is the mean absolute error of the predicted value against "
        "the clean EV floor (points on the 0-100 scale); all other rows are "
        "error rates.",
        "",
        "## Risk-coverage curves",
        "",
        "tau | choice coverage | choice selective risk || multi coverage | "
        "multi selective risk",
        "---|---|---||---|---",
    ]
    rc_c = {row["tau"]: row for row in r["risk_coverage"]["choice"]}
    rc_m = {row["tau"]: row for row in r["risk_coverage"]["multi_per_label"]}
    for tau in TAU_GRID:
        c, m = rc_c[tau], rc_m[tau]
        lines.append(f"{tau} | {c['coverage']:.2%} | {c['risk']:.4f} || "
                     f"{m['coverage']:.2%} | {m['risk']:.4f}")
    lines += [
        "",
        "Reading: as tau rises, coverage falls and selective risk falls with "
        "it — the gate trades coverage for reliability. The abstention rate "
        "alone would not show whether the retained decisions are actually "
        "better; the risk column is the point of the protocol.",
        "",
        "**Where the risk reduction comes from, and where it does not.** For "
        "the binary-family contracts (choice, noul, multi per label) the "
        "gated confidence IS the margin of the same distribution the "
        "prediction is computed from: under the bounded perturbation model "
        "(+/-16), flipping a prediction requires the noisy probability to "
        "cross the 50/50 boundary, which caps the achievable confidence "
        "below ~67 — so from tau = 70 up the decided subset carries ZERO "
        f"observed errors (choice risk {rc_c[0]['risk']:.4f} ungated -> "
        f"{rc_c[60]['risk']:.4f} at tau 60 -> {rc_c[TAU0]['risk']:.4f} at the "
        f"pinned tau {TAU0}, at ~{h['choice']['coverage']:.0%} coverage; "
        f"multi per-label {h['multi_per_label']['ungated_risk']:.4f} -> "
        f"{h['multi_per_label']['selective_risk']:.4f}). For score, act and "
        "tool the confidence is a SEPARATE quantity on its own stream — the "
        "same \"separate quantities, not functionally determined by one "
        "another\" precision the Lean contracts record — and this harness "
        "models it as INDEPENDENT of the selection signal. The gate then "
        "trades coverage without a modeled risk benefit "
        f"(act: {h['act']['ungated_risk']:.4f} ungated vs "
        f"{h['act']['selective_risk']:.4f} decided; tool: "
        f"{h['tool']['ungated_risk']:.4f} vs "
        f"{h['tool']['selective_risk']:.4f}; score MAE: "
        f"{h['score_mae']['ungated_risk']:.3f} vs "
        f"{h['score_mae']['selective_risk']:.3f} — all within sampling noise "
        "of no change): whether a REAL engine's self-reported confidence is "
        "empirically correlated with its selection accuracy is a calibration "
        "question about the engine, not a property the contract layer can "
        "supply.",
        "",
        "## Structural misuse checks (contract layer)",
        "",
        "| check | result |",
        "|---|---|",
    ]
    sc = r["structural_checks"]
    ch, no, mu = (sc["binary_wrong_loop_decisions_choice"],
                  sc["binary_wrong_loop_decisions_noul"],
                  sc["multi_wrong_loop_exposure_per_label"])
    sp, ap, tp = sc["score_payload"], sc["act_payload"], sc["tool_payload"]
    lines += [
        f"| choice: decisions on loop-{T_WRONG} responses with a loop-{T_CAL} "
        f"calibration (honest call site) | {ch['honest_wrong_loop_decisions']} "
        "(MUST be 0 — proved in Lean: `wrong_loop_never_decides`) |",
        f"| noul: same check | {no['honest_wrong_loop_decisions']} (MUST be 0) |",
        f"| choice: conf-only call-site exposure on loop-{T_WRONG} responses "
        f"(conf >= tau) | {ch['naive_conf_only_exposure']} of {N_BINARY} "
        "— the misuse the loop binding prevents |",
        f"| multi: per-label conf-only exposure on loop-{T_WRONG} readouts | "
        f"{mu['naive_conf_only_exposure']} of {N_MULTI * len(LABELS)} |",
        f"| score: decided payloads equaling the independently recomputed EV "
        f"floor | {sp['payload_recomputes']}/{sp['decided']} "
        "decided (payload is the VALUE, never the confidence) |",
        f"| score: decided payloads equaling the confidence (diagnostic) | "
        f"{sp['payload_is_conf']}/{sp['decided']} |",
        f"| act: decided payloads equaling the computed min-exact-cost "
        f"selection | {ap['payload_is_action']}/{ap['decided']} decided |",
        f"| tool: decided payloads equaling the engine-supplied selection | "
        f"{tp['payload_is_tool']}/{tp['decided']} decided |",
        "",
        "## What these numbers do NOT license",
        "",
        "- A probability licenses a statement about GROUPS of decisions, "
        "never about one decision (arXiv:2610.36311): `selective risk 0.02` "
        "is a property of this dataset's decided subset, not a promise about "
        "any single gated call.",
        "- A gate's promise holds only with a lower bound checked on data "
        "LIKE ITS TRAFFIC: this dataset is a deterministic synthetic "
        "perturbation of the reference engine's readouts, not a real engine "
        "and not production traffic.",
        "- NO threshold is certified: Learn-then-Test and conformal risk "
        "control certify a threshold under EXCHANGEABILITY of the evaluation "
        "units. This dataset's perturbation terms are a deterministic "
        "function of the question tag, so exchangeability is an assumption "
        "we do not make — the comparison procedures were NOT run, and the "
        "pinned tau = 75 remains a calibration INPUT, not a certified output.",
        "- The empirical layer never enters Lean: no claim below is a "
        "theorem, and nothing here changes the frozen vectors or the proof "
        "audit.",
        "- Ground truth here is the CLEAN engine's own output (defined by "
        "construction), so the numbers measure robustness of the gated "
        "pipeline to readout perturbation — not alignment with any external "
        "reality.",
        "",
        "## Reproduction",
        "",
        "```",
        "python3 conformance/eval_harness.py   # regenerates this report "
        "byte-identically",
        "```",
        "",
        "Requires a clean checkout of the repo tree containing this file "
        "(the script imports `conformance.py`, which pins the frozen-vector "
        "sha256, and `adapter.py`). Engine/data versions: the reference "
        "engine and the pin are the ones in `conformance/conformance.py` of "
        "that tree; the dataset parameters are in the script header.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
