#!/usr/bin/env python3
"""R3 per-QType metrics (issue #55, parent #45): the gold-joining layer.

Implements `docs/r3-eval-runner-design.md` definitions D-R3-3 .. D-R3-9
plus the shared axis (D-R3-12 cost, D-R3-13 latency) over capture records.
The runner (run_eval.py) is GOLD-BLIND; golds join HERE, keyed by
`(case_id, sub_index, repeat_index)`. Pure functions, JSON-serializable
output (D-R3-14: raw counts sit beside every derived quantity — no
number without its denominator).

Outcome taxonomy (D-R3-8, never merged):
  1. `invalid`  — no normalized response (transport failure or a
                  normalization rejection: record `outcome != "ok"` or
                  `rejection` non-null).
  2. `abstained` — a normalized response exists but the adapter gate
                  deferred at the PINNED tau (below-threshold; wrong-loop
                  cannot fire here because the calibration loop index is
                  bound to the response's own loop index — the honest
                  call site reads the index FROM the response).
  3. `decided`  — the gate returned a payload. All contract metrics are
                  computed on decided units; the decided/abstained/invalid
                  denominators are printed beside every headline number.

D-R3-9 (no-distribution outputs stay decided): a decided response that
declares no per-option probability vector over the answer space
(`probs` for choice/noul, per-label `probs` for multi — act/tool/score
responses carry only collapsed confidence by contract) carries the
`no_declared_distribution` flag: accuracy / regret / error / MAE-style
metrics are computed on it like any other decided unit;
confidence-conditioned quantities (ECE, NLL, Brier, confidence bins)
exclude it; its count is reported beside the denominators. It is NEVER
confidence-gated and NEVER reclassified as `invalid`.

Metric bases (pre-registered, naive implementations differ):
- ECE (D-R3-3): bin-wise |acc_b - conf_b| on the gate's own quantity.
  choice (and multi per label): 10 equal-width bins over [0,100]; noul:
  conf = max(p, 100-p) in [50,100] -> 5 equal-width bins over [50,100].
  Half-open [lo, hi) with the FINAL edge inclusive. With integer probs
  and 0/1 correctness the bin term |c_b - s_b| / n_b is EXACT, so
  ECE = sum_b |c_b - s_b| / N on the percent scale — reported as an
  exact fraction plus the full bin table (never a bare number).
- NLL (D-R3-4): only over units with p(gold) > 0; the zero-probability-
  on-gold count is reported separately and prominently. NO epsilon
  clamp — a clamped log would fabricate a finite number for the most
  informative event.
- Brier (D-R3-5): exact integer numerator sum_b (p_b - 100*y_b)^2 over
  10000*N (multi-class over declared options; noul two-class; multi
  per-label two-class with the label list kept recoverable).
- act cost regret (D-R3-6): exactCostNum = sum cost*weight (integer,
  hundredths); regret = exactCostNum(selected) - min_i exactCostNum(i).
  Selection comes from the adapter's act call site, never re-argmin'ed
  here; the module ASSERTS the first-declared tie-break and the
  exactCostNums == recomputed-from-case-dists as sanity teeth.
- tool next-step error (D-R3-7): unlisted (selected outside the declared
  vocabulary — next step undefined) vs wrong step (selected != gold);
  "invocation would succeed" is NOT measured (no executor in R3).
- Denominator floor: every headline metric needs >= 30 decided units per
  (type x split) (D-R3-16 / tooth 8); `check_headline_floor` is the
  pinned gate the report layer must call before printing a headline.

Run standalone: python3 conformance/eval_r3/metrics.py (module self-test
only — the teeth live in test_eval_r3.py; this module has no CLI).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adapter  # noqa: E402  (read-only gate call sites, D-R3-8)

PINNED_TAU = 75       # single operating point (D-R3-8; sweeps are #46's)
HEADLINE_FLOOR = 30   # decided units per (type x split) (D-R3-16)

# gold key per qtype in the frozen case files (multi is fixture-only)
GOLD_KEYS = {
    "noul": "gold",              # "YES" | "NO"
    "act": "gold_action",        # an action name
    "tool": "gold_tool",         # a tool name
    "choice": "gold_option",     # fixture-only convention (no dataset yet)
    "score": "gold_value",       # fixture-only convention (no dataset yet)
    "multi": "gold_labels",      # fixture-only: per-label YES/NO list
}


def frac(num: int | float, den: int | float) -> dict:
    """An exact fraction with its float value — the denominator travels
    with the number (D-R3-14: no silent re-denominatoring)."""
    return {"num": num, "den": den,
            "value": (num / den) if den else None}


# --- loading -------------------------------------------------------------------

def load_records(run_dir: Path) -> list[dict]:
    """Capture records from a run dir (records.jsonl, append-only)."""
    path = Path(run_dir) / "records.jsonl"
    return [json.loads(line) for line in
            path.read_text("utf-8").splitlines() if line.strip()]


def load_golds_dataset(dataset_dir: Path, run_manifest: dict) -> dict:
    """The frozen dataset (cases WITH golds) for the metrics join.

    Re-asserts every case file's sha256 via run_eval.load_dataset (the
    same integrity gate the runner used) and cross-checks the dataset
    hash against the run manifest — metrics never join golds from a
    corpus the run did not pin."""
    from run_eval import load_dataset
    manifest, cases = load_dataset(Path(dataset_dir))
    want = run_manifest.get("dataset_sha256")
    if want is not None and manifest["dataset_sha256"] != want:
        raise ValueError(
            f"dataset hash drift: run pinned {want} but the corpus now "
            f"gives {manifest['dataset_sha256']} (metrics would join "
            "golds from a different corpus)")
    return cases


# --- response reconstruction (adapter call sites) --------------------------------

def _resp_obj(qtype: str, d: dict):
    """Serialized adapter response dict -> the frozen adapter dataclass,
    so the gate call site is the REAL adapter code (tooth 9), not a
    re-implementation of the gate arithmetic."""
    if qtype in ("choice", "noul"):
        cls = (adapter.ChoiceResponse if qtype == "choice"
               else adapter.NoulResponse)
        return cls(declared=tuple(d["declared"]), probs=tuple(d["probs"]),
                   argmax=d["argmax"], conf=d["conf"], loopIdx=d["loopIdx"])
    if qtype == "act":
        return adapter.ActResponse(
            actions=tuple(d["actions"]),
            costDists=tuple(tuple(tuple(e) for e in dist)
                            for dist in d["costDists"]),
            exactCostNums=tuple(d["exactCostNums"]),
            selected=d["selected"], confidence=d["confidence"],
            confidenceLoopIdx=d["confidenceLoopIdx"])
    if qtype == "tool":
        return adapter.ToolResponse(
            tools=tuple(d["tools"]), selected=d["selected"],
            confidence=d["confidence"],
            confidenceLoopIdx=d["confidenceLoopIdx"])
    if qtype == "score":
        return adapter.ScoreResponse(
            value=d["value"], confidence=d["confidence"],
            confidenceLoopIdx=d["confidenceLoopIdx"],
            exact_num=d["exact_num"])
    if qtype == "multi":
        return adapter.MultiResponse(
            labels=tuple(d["labels"]),
            decisions=tuple(adapter.BinaryDecision(
                declared=tuple(x["declared"]), probs=tuple(x["probs"]),
                argmax=x["argmax"], conf=x["conf"])
                for x in d["decisions"]))
    raise ValueError(f"unknown qtype: {qtype!r}")


def gate_payload(qtype: str, d: dict, tau: int = PINNED_TAU):
    """The honest adapter gate call site at the pinned tau. The
    calibration's loop index is bound to the response's OWN loop index —
    the index is read FROM the response object (mirror of gateLoop), so
    wrong-loop abstention cannot fire here by construction. Returns the
    payload or None (deferral)."""
    resp = _resp_obj(qtype, d)
    if qtype in ("choice", "noul"):
        calib = {"qtype": qtype, "loopIdx": d["loopIdx"], "tau": tau}
        return adapter.decide(calib, adapter.bind(qtype, resp))
    if qtype == "act":
        return adapter.decide_act(
            {"tau": tau, "loopIdx": d["confidenceLoopIdx"]}, resp)
    if qtype == "tool":
        return adapter.decide_tool(
            {"tau": tau, "loopIdx": d["confidenceLoopIdx"]}, resp)
    if qtype == "score":
        return adapter.decide_score(
            {"tau": tau, "loopIdx": d["confidenceLoopIdx"]}, resp)
    if qtype == "multi":
        return adapter.decide_multi(tau, resp)
    raise ValueError(f"unknown qtype: {qtype!r}")


def has_declared_distribution(qtype: str, d: dict) -> bool:
    """D-R3-9: does the response declare a per-option probability vector
    over the answer space? choice/noul: `probs`; multi: every label's
    binary decision carries `probs`; act/tool/score responses carry only
    collapsed confidence (the contract's own shape) -> no declared
    distribution over the answer space."""
    if qtype in ("choice", "noul"):
        return isinstance(d.get("probs"), list) and len(d["probs"]) > 0
    if qtype == "multi":
        ds = d.get("decisions") or []
        return bool(ds) and all(
            isinstance(x.get("probs"), list) and len(x["probs"]) > 0
            for x in ds)
    return False  # act / tool / score: collapsed confidence only


# --- per-unit observation ------------------------------------------------------

def _conf_of(qtype: str, d: dict) -> int:
    """The gate's own confidence quantity, per contract shape."""
    if qtype in ("choice", "noul"):
        return d["conf"]
    if qtype in ("act", "tool"):
        return d["confidence"]
    if qtype == "score":
        return d["confidence"]
    if qtype == "multi":
        return max(x["conf"] for x in d["decisions"])
    raise ValueError(f"unknown qtype: {qtype!r}")


def observe_unit(record: dict, case: dict, tau: int = PINNED_TAU) -> dict:
    """One record + its case -> one classified unit observation.

    `case` is the raw dataset case INCLUDING golds (metrics is the only
    gold-joining layer). Raises loudly on structural surprises — a
    metrics layer that guesses is worse than one that refuses."""
    qtype = record["qtype"]
    if qtype != case["qtype"]:
        raise ValueError(
            f"{record['case_id']}: record qtype {qtype!r} != case qtype "
            f"{case['qtype']!r}")
    sub = record["sub_index"]
    out = {
        "case_id": record["case_id"], "sub_index": sub,
        "repeat_index": record["repeat_index"], "qtype": qtype,
        "split": case["split"],
        "outcome_transport": record["outcome"],
        "latency_ms": record["latency_ms"],
        "retry_count": record["retry_count"],
        "timeout": record["outcome"] == "timeout",
        "cls": None, "no_declared_distribution": None,
        "gate_payload": None, "conf": None, "correct": None,
    }
    if (record["outcome"] != "ok" or record.get("normalized") is None
            or record.get("rejection") is not None):
        out["cls"] = "invalid"  # transport failure or normalization rejection
        return out
    d = record["normalized"]
    no_dist = not has_declared_distribution(qtype, d)
    out["no_declared_distribution"] = no_dist
    out["conf"] = _conf_of(qtype, d)
    if no_dist:
        # D-R3-9: never confidence-gated through the distribution path;
        # the gate's own arithmetic (tau <= conf) decides from conf,
        # which the contract response always carries.
        out["cls"] = "decided" if tau <= out["conf"] else "abstained"
    else:
        payload = gate_payload(qtype, d, tau)
        out["gate_payload"] = payload
        out["cls"] = "decided" if payload is not None else "abstained"
    if out["cls"] != "decided":
        return out
    out.update(_decided_payload(qtype, d, case, sub))
    return out


def _decided_payload(qtype: str, d: dict, case: dict, sub: int) -> dict:
    """Type-specific derived quantities for a DECIDED unit (all exact)."""
    if qtype in ("choice", "noul"):
        gold = case[GOLD_KEYS[qtype]]
        declared = list(d["declared"])
        if gold not in declared:
            raise ValueError(
                f"{case['case_id']}: gold {gold!r} not in the declared "
                f"options {declared} (mutated corpus?)")
        gold_idx = declared.index(gold)
        pred = declared[d["argmax"]]
        return {"gold": gold, "predicted": pred,
                "correct": pred == gold, "gold_idx": gold_idx,
                "probs": list(d.get("probs") or []), "argmax": d["argmax"],
                "conf": d["conf"]}
    if qtype == "act":
        return _act_payload(d, case)
    if qtype == "tool":
        gold = case[GOLD_KEYS["tool"]]
        selected = d["selected"]
        vocabulary = list(d["tools"])
        if selected not in vocabulary:
            err = "unlisted"  # adapter sel_mem rejects this; kept defensive
        elif selected != gold:
            err = "wrong_step"
        else:
            err = None
        return {"gold": gold, "predicted": selected,
                "correct": selected == gold, "error_class": err,
                "confidence": d["confidence"]}
    if qtype == "score":
        gold = case[GOLD_KEYS["score"]]
        v = d["value"]
        return {"gold": gold, "value": v, "error": v - gold,
                "abs_error": abs(v - gold),
                "sq_error": (v - gold) * (v - gold),
                "confidence": d["confidence"]}
    if qtype == "multi":
        labels = list(d["labels"])
        gold_labels = case[GOLD_KEYS["multi"]]
        dec = d["decisions"][sub] if len(labels) == 1 else None
        # a sub-record normalizes as a ONE-label collection (R1-D1)
        if dec is None:
            raise ValueError(
                f"{case['case_id']}: multi sub-record must carry exactly "
                "one label decision")
        label = labels[0]
        gold = gold_labels[case["labels"].index(label)]
        pred = dec["declared"][dec["argmax"]]
        return {"label": label, "gold": gold, "predicted": pred,
                "correct": pred == gold, "probs": list(dec["probs"]),
                "conf": dec["conf"]}
    raise ValueError(f"unknown qtype: {qtype!r}")


def _act_payload(d: dict, case: dict) -> dict:
    """act: selection from the adapter call site; regret on the EXACT
    numerator recomputed INDEPENDENTLY from the case's dists (D-R3-6).
    The first-declared tie-break and the exactCostNums equality are
    asserted here as sanity teeth on the adapter output."""
    names = [a["name"] for a in case["actions"]]
    recomputed = [sum(int(e["cost"]) * int(e["weight"]) for e in a["dist"])
                  for a in case["actions"]]
    by_name = dict(zip(names, recomputed))
    if list(d["actions"]) != names:
        raise ValueError(
            f"{case['case_id']}: response action list drifted from the "
            "case's declared actions")
    if list(d["exactCostNums"]) != recomputed:
        raise ValueError(
            f"{case['case_id']}: adapter exactCostNums "
            f"{list(d['exactCostNums'])} != recomputed-from-case "
            f"{recomputed} (selection basis corrupted)")
    selected = d["selected"]
    if selected not in by_name:
        raise ValueError(
            f"{case['case_id']}: selected {selected!r} outside the "
            "declared actions")
    best = min(recomputed)
    # sanity tooth (D-R3-6): first-declared tie-break on the EXACT num
    first_min = names[recomputed.index(best)]
    if selected != first_min:
        raise ValueError(
            f"{case['case_id']}: selected {selected!r} violates the "
            f"first-declared minimum-exact-cost rule ({first_min!r})")
    gold = case[GOLD_KEYS["act"]]
    return {"gold": gold, "predicted": selected,
            "correct": selected == gold,
            "regret_num": by_name[selected] - best,
            "confidence": d["confidence"]}


# --- aggregation -----------------------------------------------------------------

def _percent_bin(conf: int, scheme: str) -> int:
    """Half-open [lo, hi) bins with the FINAL edge inclusive (D-R3-3)."""
    if not (0 <= conf <= 100):
        raise ValueError(
            f"confidence {conf} outside [0, 100] — a malformed record "
            "would corrupt the bin table silently, so refuse")
    if scheme == "noul5":    # 5 bins over [50,100]
        if conf < 50:
            raise ValueError(
                f"noul5 scheme got confidence {conf} < 50 — the noul "
                "confidence is max(p, 100-p) >= 50 by construction; "
                "negative bin indices would silently wrap")
        return min((conf - 50) // 10, 4)
    if scheme == "multi10":  # 10 bins over [0,100]
        return min(conf // 10, 9)
    raise ValueError(f"unknown bin scheme: {scheme!r}")


def _ece(confs: list[int], corrects: list[bool], scheme: str) -> dict:
    """Exact ECE: sum_b |c_b - s_b| / N on the percent scale, with the
    full bin table beside it (never a bare number, D-R3-3)."""
    n_bins = 5 if scheme == "noul5" else 10
    lo0, width = (50, 10) if scheme == "noul5" else (0, 10)
    bins = [{"lo": lo0 + b * width, "hi": lo0 + (b + 1) * width,
             "n": 0, "correct": 0, "conf_sum": 0} for b in range(n_bins)]
    for c, ok in zip(confs, corrects):
        b = bins[_percent_bin(c, scheme)]
        b["n"] += 1
        b["correct"] += 1 if ok else 0
        b["conf_sum"] += c
    N = len(confs)
    num = sum(abs(b["correct"] - b["conf_sum"]) for b in bins if b["n"])
    return {"scheme": scheme, "bins": bins, "N": N,
            "exact": frac(num, N) if N else None}


def _nll(probs: list[list[int]], gold_idxs: list[int]) -> dict:
    """D-R3-4: NLL ONLY over units with p(gold) > 0; the zero-probability
    hard failures are counted separately and prominently. No clamps."""
    total, n, zeros = 0.0, 0, 0
    for p, gi in zip(probs, gold_idxs):
        pg = p[gi] / 100.0
        if pg <= 0:
            zeros += 1
            continue
        total += -math.log(pg)
        n += 1
    return {"sum_nll": total, "n": n, "zero_gold_on_probs": zeros,
            "mean": (total / n) if n else None}


def _brier(probs: list[list[int]], gold_idxs: list[int]) -> dict:
    """D-R3-5: exact numerator sum_k (p_k - 100*y_k)^2 over 10000*N."""
    num = 0
    for p, gi in zip(probs, gold_idxs):
        num += sum((pk - (100 if k == gi else 0)) ** 2
                   for k, pk in enumerate(p))
    N = len(probs)
    return {"exact": frac(num, 10000 * N) if N else None, "N": N}


def cost_axis(records: list[dict]) -> dict:
    """D-R3-12 cost axis for a group of executed units. Token counts
    (Jev input-only billing) ONLY when every record in the group carries
    a usable usage block; ANY missing usage falls back to the
    deterministic byte-proxy (rendered request body size,
    `request_bytes`) — loudly labeled, never silently mixed.

    The input-token key is LIVE-VERIFIED at the first R3 run
    (2026-12-03, 600/600 records): the Jev usage block carries
    `input_tokens` (+ `output_tokens`), NOT the pre-registered
    `prompt_tokens` guess (O3 falsified on the key name, confirmed on
    completeness). The usable-block check reads `input_tokens`."""
    n = len(records)
    usable = [r for r in records
              if isinstance(r.get("usage"), dict)
              and r["usage"].get("input_tokens") is not None]
    if n and len(usable) == n:
        total = sum(r["usage"]["input_tokens"] for r in records)
        return {"mode": "tokens", "total_input_tokens": total,
                "per_executed_unit": frac(total, n), "n": n,
                "decided_only": None}  # filled by the caller if needed
    if n:
        total = sum(r.get("request_bytes") or 0 for r in records)
        return {"mode": "proxy_bytes", "total_request_bytes": total,
                "per_executed_unit": frac(total, n), "n": n,
                "note": "usage incomplete in this group -> deterministic "
                        "byte-proxy, NEVER mixed with token counts",
                "usage_complete": len(usable), "usage_null": n - len(usable),
                "decided_only": None}
    return {"mode": "empty", "n": 0, "decided_only": None}


def _latency_percentile(sorted_ms: list[int], pct: int):
    """Nearest-rank percentile over successful attempts (D-R3-13)."""
    if not sorted_ms:
        return None
    idx = max(0, math.ceil(pct / 100 * len(sorted_ms)) - 1)
    return sorted_ms[idx]


def _macro_f1(per_label: dict[str, dict]) -> dict:
    """multi (fixture-only): per-label recall + F1, macro over labels.
    Precision/recall = 0 when their denominator is 0 (no silent drop)."""
    rows = {}
    f1s = []
    for label, s in sorted(per_label.items()):
        tp, fn, fp = s["tp"], s["fn"], s["fp"]
        recall = (tp / (tp + fn)) if (tp + fn) else 0.0
        prec = (tp / (tp + fp)) if (tp + fp) else 0.0
        f1 = (2 * prec * recall / (prec + recall)) if (prec + recall) else 0.0
        rows[label] = {"tp": tp, "fn": fn, "fp": fp,
                       "recall": recall, "f1": f1}
        f1s.append(f1)
    macro = (sum(f1s) / len(f1s)) if f1s else None
    return {"per_label": rows, "macro_f1": macro}


def check_headline_floor(decided: int, where: str = "") -> None:
    """Tooth 8 / D-R3-16: a headline metric needs >= HEADLINE_FLOOR
    decided units per (type x split). The report layer MUST call this
    before printing any headline number."""
    if decided < HEADLINE_FLOOR:
        raise ValueError(
            f"headline floor violated: {decided} decided units "
            f"< {HEADLINE_FLOOR} for {where or 'this group'} — no "
            "headline over an unstable denominator")


def compute_metrics(records: list[dict], cases: dict[str, dict],
                    tau: int = PINNED_TAU) -> dict:
    """The full metrics summary over (records, gold-bearing cases).

    Structure (D-R3-14: raw counts beside every derived quantity):
    {"pinned_tau", "headline_floor",
     "totals": {n, decided, abstained, invalid, no_declared_distribution},
     "by_type_split": {"<qtype>|<split>":
        {"counts": ...,  # the D-R3-8 taxonomy, reconciled
         "shared": {abstention_rate, invalid_rate, latency, retries,
                    timeouts, cost},
         "metrics": {...per-qtype...}}}}
    """
    # join: every record must find its case (loud, never silently dropped)
    obs = []
    for r in records:
        case = cases.get(r["case_id"])
        if case is None:
            raise ValueError(
                f"record {r['case_id']} has no case in the pinned corpus")
        obs.append(observe_unit(r, case, tau))

    # taxonomy reconciliation (tooth 2 core): exactly one class per unit
    totals = {"n": len(obs), "decided": 0, "abstained": 0, "invalid": 0,
              "no_declared_distribution": 0}
    for o in obs:
        totals[o["cls"]] += 1
        if o["cls"] == "decided" and o["no_declared_distribution"]:
            totals["no_declared_distribution"] += 1
    assert totals["decided"] + totals["abstained"] + totals["invalid"] \
        == totals["n"], "taxonomy does not reconcile (a unit in two classes?)"

    groups: dict[tuple, list] = {}
    for o in obs:
        groups.setdefault((o["qtype"], o["split"]), []).append(o)

    by_type_split = {}
    for (qtype, split), units in sorted(groups.items()):
        counts = {"n": len(units), "decided": 0, "abstained": 0,
                  "invalid": 0, "no_declared_distribution": 0}
        for o in units:
            counts[o["cls"]] += 1
            if o["cls"] == "decided" and o["no_declared_distribution"]:
                counts["no_declared_distribution"] += 1
        assert counts["decided"] + counts["abstained"] + counts["invalid"] \
            == counts["n"], f"{qtype}|{split}: taxonomy does not reconcile"
        shared = {
            "abstention_rate": frac(counts["abstained"], counts["n"]),
            "invalid_rate": frac(counts["invalid"], counts["n"]),
            "latency_ms": {
                "n_ok": sum(1 for r in records
                            if _key(r) in {(u["case_id"], u["sub_index"],
                                            u["repeat_index"])
                                           for u in units
                                           if u["outcome_transport"] == "ok"}),
                "p50": None, "p95": None,
            },
            "retries": sum(u["retry_count"] for u in units),
            "timeouts": sum(1 for u in units if u["timeout"]),
            "cost": None,
        }
        # latency p50/p95 over successful attempts (D-R3-13)
        lat = sorted(u["latency_ms"] for u in units
                     if u["outcome_transport"] == "ok")
        shared["latency_ms"]["p50"] = _latency_percentile(lat, 50)
        shared["latency_ms"]["p95"] = _latency_percentile(lat, 95)
        # cost over ALL executed units (D-R3-12 denominator), with the
        # decided-only variant printed beside it
        group_records = [r for r in records
                         if (_key(r) in {(u["case_id"], u["sub_index"],
                                          u["repeat_index"]) for u in units})]
        cost = cost_axis(group_records)
        dec_ids = {(u["case_id"], u["sub_index"], u["repeat_index"])
                   for u in units if u["cls"] == "decided"}
        dec_records = [r for r in group_records
                       if (r["case_id"], r["sub_index"],
                           r["repeat_index"]) in dec_ids]
        if dec_records:
            dec_cost = cost_axis(dec_records)
            dec_cost.pop("decided_only", None)
            cost["decided_only"] = {"mode": dec_cost["mode"],
                                    "per_executed_unit":
                                        dec_cost["per_executed_unit"],
                                    "n": dec_cost["n"],
                                    "labeled": "decided-only variant, "
                                               "beside the executed-unit "
                                               "denominator (D-R3-12)"}
        shared["cost"] = cost
        metrics = _type_metrics(qtype, units)
        by_type_split[f"{qtype}|{split}"] = {
            "qtype": qtype, "split": split,
            "counts": counts, "shared": shared, "metrics": metrics}

    return {"pinned_tau": tau, "headline_floor": HEADLINE_FLOOR,
            "totals": totals, "by_type_split": by_type_split}


def _key(r: dict) -> tuple:
    return (r["case_id"], r["sub_index"], r["repeat_index"])


def _type_metrics(qtype: str, units: list[dict]) -> dict:
    """Per-qtype contract metrics over DECIDED units (denominators
    travel with every number)."""
    decided = [u for u in units if u["cls"] == "decided"]
    m: dict = {"decided_denominator": len(decided)}
    if qtype in ("choice", "noul"):
        dist_units = [u for u in decided if not u["no_declared_distribution"]]
        m["accuracy"] = frac(sum(1 for u in decided if u["correct"]),
                             len(decided)) if decided else None
        m["ece"] = _ece([u["conf"] for u in dist_units],
                        [u["correct"] for u in dist_units],
                        "noul5" if qtype == "noul" else "multi10")
        m["nll"] = _nll([u["probs"] for u in dist_units],
                        [u["gold_idx"] for u in dist_units])
        m["brier"] = _brier([u["probs"] for u in dist_units],
                            [u["gold_idx"] for u in dist_units])
        return m
    if qtype == "act":
        m["selection_accuracy"] = frac(
            sum(1 for u in decided if u["correct"]), len(decided)) \
            if decided else None
        num = sum(u["regret_num"] for u in decided)
        m["cost_regret"] = {
            "sum_exact_num": num,  # hundredths (exactCostNum basis)
            "n": len(decided),
            "mean_exact_num": frac(num, len(decided)) if decided else None,
            "mean_display": (f"{num / len(decided) / 100:.4f}"
                             if decided else None),
        }
        return m
    if qtype == "tool":
        classes = {"unlisted": 0, "wrong_step": 0, "correct": 0}
        for u in decided:
            classes["unlisted" if u["error_class"] == "unlisted"
                    else "wrong_step" if u["error_class"] else "correct"] += 1
        m["next_step_error"] = {
            **classes, "n": len(decided),
            "error_rate": frac(classes["unlisted"] + classes["wrong_step"],
                               len(decided)) if decided else None,
            "note": "unlisted = selected outside the declared vocabulary "
                    "(next step undefined); wrong_step = selected != gold; "
                    "'would the invocation succeed' is NOT measured (D-R3-7)",
        }
        return m
    if qtype == "score":
        n = len(decided)
        m["mae"] = frac(sum(u["abs_error"] for u in decided), n) if n else None
        m["bias"] = frac(sum(u["error"] for u in decided), n) if n else None
        m["rmse"] = (math.sqrt(sum(u["sq_error"] for u in decided) / n)
                     if n else None)
        return m
    if qtype == "multi":
        # fixture-only: per-label binary rows over sub-units
        per: dict[str, dict] = {}
        brier_rows: dict[str, dict] = {}
        for u in decided:
            label = u["label"]
            s = per.setdefault(label, {"tp": 0, "fn": 0, "fp": 0,
                                       "n": 0, "correct": 0})
            s["n"] += 1
            if u["correct"]:
                s["tp"] += 1
                s["correct"] += 1
            else:
                s["fn"] += 1
            brier_rows.setdefault(label, {"probs": [], "gold_idxs": []})
            brier_rows[label]["probs"].append(u["probs"])
            brier_rows[label]["gold_idxs"].append(
                0 if u["gold"] == "YES" else 1)
        m["per_label"] = {k: {"recall": frac(v["correct"], v["n"])
                                if v["n"] else None,
                              **{kk: v[kk] for kk in ("n", "correct")}}
                          for k, v in sorted(per.items())}
        f1 = _macro_f1(per)
        m["macro_f1"] = f1["macro_f1"]
        m["per_label_brier"] = {
            k: _brier(v["probs"], v["gold_idxs"])
            for k, v in sorted(brier_rows.items())}
        return m
    raise ValueError(f"unknown qtype: {qtype!r}")
