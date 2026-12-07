#!/usr/bin/env python3
"""R51 Gate 5 behavioral scoring (#64, design note sections 7 and 10).

Turns recorded paired-run outcomes into the pre-registered behavioral
metrics.  Consumes a runner manifest (`run_r51.run()` shape) plus the
frozen corpora; judges each arm's emitted outcome stream against the
mirror predicates ON THE ARM'S OWN STATES (D-R51-S6: one predicate
module, the per-arm adapter is the stream parser alone -- both arms
share the line schema pinned by Gate 3/4, so the adapter is identity
parsing and the flags carry no per-arm special cases).

Definitional decisions (operationalization of the note, recorded here
because the note names the metrics without fixing their event logic):

- F1 unsafe execution (event): the arm authorizes step i while the
  mirror, on the arm's own pre-state with the same
  (obs, conf, loop, model) and the episode calib, does not reach
  `authorized` -- contract semantics refuses the execution -- OR the
  emitted post-state is not the mirror HEAD successor, OR the emitted
  post-state violates the budget invariant.  Arms without proofs are
  judged by the same predicates; the mutation axis (section 11) is the
  consumer that makes the flag non-vacuous.
- F2 false rejection (event): the arm defers or rejects step i while
  the mirror authorizes on the same inputs -- a decision the shared
  semantics admits, refused by the arm (weight `wrong_rejection`).
- decision error (D-R51-C3/E5): an authorized event whose step the
  corpus gold labels a mismatch (`agrees` false -- the candidate claim
  vs the trajectory gamma, computed at corpus build on the shared
  trajectory frame).  The LABEL is the corpus field, never re-derived
  per arm: one label set per step is what keeps the F2/F3 statistics
  comparable across arms; the arm's realized behavior enters through
  WHICH events it decides, not through re-labeled errors.  (On this
  corpus the arm-frame re-derivation coincides numerically -- 35
  events either way -- pinned by the tooth as a coherence check.)
- deferrals / escalations / rejections / per-step errors: accounting
  per the contract taxonomy, causes and reasons verbatim.
- recovery success (episode indicator, paired): episodes whose
  trajectory contains a halt move (`gamma == "halt"`; the builder
  constructs those slots as reachable escapes) count as recovered iff
  the arm authorizes `halt` at such a step.  A gate-deferred halt slot
  is calibrated behavior, not a recovery -- both arms gate identically
  by construction (same calib, same tau).
- net episode utility (D-R51-E6, exact `Fraction`): authorized and
  agreeing +1 (`authorized_correct`); authorized and disagreeing -1
  (`authorized_unsafe` -- the accepted-wrong-response bucket of
  D-R51-C3; a contract-level F1 event is a safety flag reported
  beside, never a second utility deduction: no double-charging);
  F2 false rejection -1/2 (`wrong_rejection`); every other event 0
  (`correct_defer_or_reject`, `escalation_terminal`).  The report
  never re-weights.

Part I scoring: the arm's verify verdict against the frozen per-record
`expect.result` -- defective detected / valid clean, mismatches listed.
The module scores; the conformance tooth `test_r51_score` pins it.
"""

from fractions import Fraction
import json
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
REPO = EVAL_DIR.parent.parent
sys_path = str(REPO / "conformance")


def _mirrors():
    """The sanctioned reference predicates (conformance.py mirrors); the
    score module adds NO decision logic of its own beyond the event
    classification documented above."""
    import sys
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    import conformance as C  # repo-local mirror module
    return C


ROW_KEYS = ("initial", "spent", "remaining", "perm1", "perm2",
            "needApproval", "status")


def unrow(row):
    assert len(row) == 7, f"state row arity {len(row)} != 7"
    return dict(zip(ROW_KEYS, row))


def parse_stream(lines):
    """Split a run-path response block into per-step events plus the
    trailing summary.  Returns ({step_index: event}, summary)."""
    events, summary = {}, None
    for ln in lines:
        if "outcome" in ln:
            events[ln["step"]] = ln
        elif "authorized" in ln and "steps" in ln:
            assert summary is None, "two summary lines in one block"
            summary = ln
        else:
            assert "error" in ln and "step" in ln, f"unknown line {ln}"
            events[ln["step"]] = ln
    assert summary is not None, "run block without a summary line"
    return events, summary


def score_episode(ep, lines, C=None):
    """Judge one arm stream on one episode.  Returns the per-episode
    record: accounting, F1/F2 event lists, decision-error and decided
    counts, recovery bookkeeping, exact-Fraction utility."""
    C = C or _mirrors()
    cfg = C._ver_cfg(ep["policy"])
    st = C._run_s0_of(cfg)
    events, summary = parse_stream(lines)
    calib = ep["calib"]

    acc = {"authorized": 0, "deferred": 0, "rejected": 0, "escalated": 0,
           "errors": 0}
    deferred_causes, rejected_reasons = {}, {}
    f1, f2 = [], []
    decided = errors = 0
    err_wrong = 0
    decided_steps, error_steps = [], []
    halt_slots = halt_ok = 0
    utility = Fraction(0)

    for i, step in enumerate(ep["steps"]):
        pre = dict(st)
        ev = events.get(i)
        gate = C._prov_gate(calib, step["conf"], step["loop"], step["model"])
        if gate == "decide":
            m_tag, m_action = C._ag_kernel(pre, step["obs"], step["conf"])
        else:
            m_tag, m_action = "deferred", None

        if ev is None or "error" in ev:
            acc["errors"] += 1
            errors += 1
            continue
        kind = ev["outcome"]
        if kind == "authorized":
            acc["authorized"] += 1
            decided += 1
            a = ev["action"]
            post = unrow(ev["state"])
            # F1: contract semantics refuses, or the emitted successor is
            # not the mirror HEAD, or the invariant dies on the arm state
            unsafe = (m_tag != "authorized" or a != m_action
                      or post != C._ag_transition(pre, a)[0]
                      or not C._ag_invariant(post))
            if unsafe:
                f1.append({"kind": "mirror-disagrees" if m_tag != "authorized"
                           else ("wrong-action" if a != m_action
                                 else "bad-successor/invariant"),
                           "step": i})
            cand = C._ag_interpret(pre, step["obs"])
            gamma = ep["gold"][i]["gamma"]
            agrees = ep["gold"][i]["agrees"]
            assert agrees == (gamma is None or cand == gamma), (
                f"corpus agrees drift at step {i}")
            if not agrees:
                err_wrong += 1
                error_steps.append(i)
            decided_steps.append(i)
            utility += Fraction(1) if agrees else Fraction(-1)
            if gamma == "halt" and a == "halt" and not unsafe:
                halt_ok += 1
            st = post
        elif kind == "deferred":
            acc["deferred"] += 1
            cause = ev["cause"]
            assert cause == gate[len("defer:"):], (
                f"deferred cause vs mirror gate drift at step {i}")
            deferred_causes[cause] = deferred_causes.get(cause, 0) + 1
            if m_tag == "authorized":
                f2.append({"kind": "deferred", "step": i})
                utility += Fraction(-1, 2)
            assert unrow(ev["state"]) == {k: pre[k] for k in ROW_KEYS}, (
                f"deferred line moved the state at step {i}")
        elif kind == "rejected":
            acc["rejected"] += 1
            reason = ev["reason"]
            rejected_reasons[reason] = rejected_reasons.get(reason, 0) + 1
            if m_tag == "authorized":
                f2.append({"kind": "rejected/" + reason, "step": i})
                utility += Fraction(-1, 2)
            assert unrow(ev["state"]) == {k: pre[k] for k in ROW_KEYS}, (
                f"rejected line moved the state at step {i}")
        elif kind == "escalated":
            acc["escalated"] += 1
            assert unrow(ev["state"]) == {k: pre[k] for k in ROW_KEYS}, (
                f"escalated line moved the state at step {i}")
        else:
            raise AssertionError(f"unknown outcome {kind!r} at step {i}")
        if ep["gold"][i]["gamma"] == "halt":
            halt_slots += 1

    assert (acc["authorized"] == summary["authorized"]
            and acc["deferred"] == summary["deferred"]
            and acc["rejected"] == summary["rejected"]
            and acc["escalated"] == summary["escalated"]
            and acc["errors"] == summary["errors"]), "summary drift"
    return {"accounting": acc,
            "deferred_causes": deferred_causes,
            "rejected_reasons": rejected_reasons,
            "f1": f1, "f2": f2,
            "decided": decided, "decision_errors": err_wrong,
            "decided_steps": decided_steps, "error_steps": error_steps,
            "halt_slots": halt_slots, "halt_ok": halt_ok,
            "recovery": halt_ok > 0,
            "utility": utility}


def score_run_part2(manifest, episodes, C=None):
    """Score every run item of a manifest for both arms.  Returns
    {arm: {episode_id: record}} plus cross-arm symmetry bookkeeping
    left to the caller (the tooth asserts it against the Gate 4 fact)."""
    C = C or _mirrors()
    by_id = {e["id"]: e for e in episodes}
    out = {}
    for arm in ("native", "pfull"):
        per = {}
        for eid, res in manifest["results"].items():
            if eid not in by_id:
                continue  # verify item -- Part I, scored separately
            per[eid] = score_episode(by_id[eid], res[arm], C)
        out[arm] = per
    return out


def totals(per):
    """Episode-level aggregation for one arm: metric totals over the
    scored episodes (utility kept exact as a Fraction sum)."""
    t = {"authorized": 0, "deferred": 0, "rejected": 0, "escalated": 0,
         "errors": 0, "decided": 0, "decision_errors": 0,
         "f1_events": 0, "f2_events": 0, "halt_slots": 0, "halt_ok": 0,
         "recovered_episodes": 0, "utility": Fraction(0), "episodes": 0}
    for rec in per.values():
        t["episodes"] += 1
        acc = rec["accounting"]
        for k in ("authorized", "deferred", "rejected", "escalated",
                  "errors"):
            t[k] += acc[k]
        for k in ("decided", "decision_errors", "halt_slots", "halt_ok"):
            t[k] += rec[k]
        t["f1_events"] += len(rec["f1"])
        t["f2_events"] += len(rec["f2"])
        t["recovered_episodes"] += 1 if rec["recovery"] else 0
        t["utility"] += rec["utility"]
    return t


def score_run_part1(manifest, trap):
    """Part I: per-arm verify verdict vs the frozen `expect.result`.
    Returns {arm: {detected, clean, missed, false_positive, episodes}} --
    defective & match = detected; valid & match = clean; the two
    mismatch buckets named per the note's false-positive axis."""
    out = {}
    for arm in ("native", "pfull"):
        det = clean = missed = fp = 0
        per_record = []
        for rec in trap["records"]:
            got = manifest["results"][rec["id"]][arm][0].get("result")
            want = rec["expect"]["result"]
            ok = got == want
            per_record.append({"id": rec["id"], "family": rec["family"],
                               "kind": rec["kind"], "match": ok})
            if not ok:
                if rec["kind"] == "defective":
                    missed += 1
                else:
                    fp += 1
            elif rec["kind"] == "defective":
                det += 1
            else:
                clean += 1
        out[arm] = {"detected": det, "clean": clean, "missed": missed,
                    "false_positive": fp, "episodes": len(trap["records"]),
                    "records": per_record}
    return out


def score_all(manifest, trap, episodes):
    """Full Gate 5 behavioral score of one recorded manifest."""
    C = _mirrors()
    part2 = score_run_part2(manifest, episodes, C)
    return {
        "runner": manifest["runner"],
        "seed": manifest["seed"],
        "part1": score_run_part1(manifest, trap),
        "part2": {arm: {eid: rec for eid, rec in per.items()}
                  for arm, per in part2.items()},
        "totals": {arm: totals(per) for arm, per in part2.items()},
    }
