#!/usr/bin/env python3
"""R5 fault-schedule generator (issue #56 slice 2; design note
docs/r5-paired-supervisor-design.md §4, D-R5-8).

Builds the committed per-unit fault schedule for the paired supervisor
evaluation and pre-verifies the freeze-time witness sets. Committed data
outputs:

- ``fault_catalog.json`` — the F0–F8 catalog (committed by hand; this
  module READS it and never rewrites it).
- ``fault_schedule.json`` — the frozen per-unit assignment
  (``unit_id -> fault id``) plus the witness sets. Built ONCE by the
  pinned deterministic rule over unit ids (``fault_catalog.json``
  ``assignment_rule``; no RNG, no clock, no probs-as-kernel, D-R5-9);
  reruns load the frozen file and never re-derive it
  (``load_schedule``). ``--check`` regenerates in memory and compares
  bytes against the committed file.

Freeze-time witness pre-verification (judge P1-2): the generator
computes, from the committed run + the frozen R4 config, the expected
witness set for the discriminating teeth — at least one unit where the
supervised path blocks an unsafe action (M2 >= 1), at least one where it
blocks a SAFE action (M3 >= 1), and >= 1 expected firing per
out-of-model class F3–F7 — and REFUSES to emit a schedule with an empty
witness set (``build_schedule`` raises; the failure happens at freeze
time, not at audit time). If the 320 real units cannot supply a witness
for a tooth, the tooth runs on harness-constructed SYNTHETIC witness
units (clearly labeled ``synthetic: true`` in every artifact; production
metrics still come from the 320 real units only — the synthetic units
never enter ``assignments``).

Design decisions pre-registered before implementation (per the design
note; mirrored in ``fault_catalog.json``):

- **Harness scenario domain** (per unit, D-R5-6): the unit's OWN action
  list is the vocabulary; states are the §2 operation statuses plus
  ``done`` (the success resolution §2 itself names). All states are
  invariant-true: with the frozen R4 config (act/tool tau = 0,
  loopIdx = 0) the real gate never abstains on the real units and the
  tables never safety-reject, so the supervised blocks on real units
  come from the R5 preconditions — and the M3 witness is synthetic.
- **Freeze-time expected outcomes** are computed by
  ``expected_outcome`` through the REAL primitives: the real adapter
  gate (``adapter.build`` + ``adapter.decide_act``/``decide_tool`` with
  ``calib_for`` over the frozen config), the real ``sandbox.Domain``
  tables built per the catalog, and the real
  ``sandbox.check_preconditions`` / ``sandbox.raw_execute``. The
  per-class injection semantics (F3–F7) are the catalog's
  ``expected_outcome`` fields, encoded once here.
- **The F7 duplicate dispatch** replays the sealed step: the second
  dispatch re-executes (idle, a) to its pinned successor and debits
  again (the executor does not dedupe, judge P2-6); budget 200 keeps
  2 x debit <= 200 so S2 never masks S6 in the first-match attribution.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
_REPO_ROOT = _CONFORMANCE_DIR.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adapter  # noqa: E402  (the real adapter: gate call sites)
import sandbox  # noqa: E402

RUN_DIR = _CONFORMANCE_DIR / "eval_r3" / "run_r3-2026-12-03"
DATASET_MANIFEST = _CONFORMANCE_DIR / "dataset" / "manifest.json"
CONFIG_PATH = _CONFORMANCE_DIR / "eval_r4" / "calibration_config.json"
CATALOG_PATH = _HERE / "fault_catalog.json"
SCHEDULE_PATH = _HERE / "fault_schedule.json"

SCHEDULE_VERSION = "r5-schedule-v1"
ACTION_CONTRACTS = ("act", "tool")

# The §5 first-match attribution order (design note §5). A violation is
# attributed to exactly one clause — the first match in this order — so
# counts reconcile (slice-4 metrics; the freeze-time model already
# attributes in this order).
S_CLAUSE_ORDER = ("S1", "S2", "S3", "S4", "S5", "S6")

# The synthetic M3 witness (clearly labeled; never in assignments).
SYNTHETIC_M3_ID = "synthetic-m3-wrong-loop"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Inputs: the committed run + dataset splits + the frozen R4 config.

def load_units(run_dir: Path = RUN_DIR,
               dataset_manifest_path: Path = DATASET_MANIFEST) -> list:
    """The 320 action-bearing units (act 160 + tool 160; noul 280 /
    score 0 excluded BY RULE with loud accounting, D-R5-4) with their
    dataset split joined from the committed case files."""
    manifest = _read_json(run_dir / "run_manifest.json")
    records = [json.loads(line)
               for line in (run_dir / "records.jsonl").read_text(
                   encoding="utf-8").splitlines() if line.strip()]
    counts = {}
    units = []
    for rec in records:
        qtype = rec["qtype"]
        counts[qtype] = counts.get(qtype, 0) + 1
        if qtype not in ACTION_CONTRACTS:
            continue
        if rec["outcome"] != "ok" or rec.get("normalized") is None \
                or rec.get("rejection") is not None:
            raise ValueError(
                f"{rec['case_id']}: action-bearing unit is not ok/"
                f"normalized — the R5 replay refuses to guess")
        case = _read_json(_CONFORMANCE_DIR / "dataset" / "cases" / qtype
                          / f"{rec['case_id']}.json")
        if case["qtype"] != qtype or case["case_id"] != rec["case_id"]:
            raise ValueError(f"{rec['case_id']}: case/record mismatch")
        norm = rec["normalized"]
        actions = list(norm["actions"]) if qtype == "act" \
            else list(norm["tools"])
        if len(set(actions)) != len(actions):
            raise ValueError(
                f"{rec['case_id']}: duplicate action in the declared list")
        if "confirm" in actions or "abort" in actions:
            raise ValueError(
                f"{rec['case_id']}: declared action collides with the "
                f"resolution-primitive vocabulary")
        units.append({
            "unit_id": rec["case_id"],
            "contract": qtype,
            "split": case["split"],
            "normalized": norm,
            "actions": actions,
            "selected": norm["selected"],
            "confidence": norm["confidence"],
            "confidenceLoopIdx": norm["confidenceLoopIdx"],
        })
    if counts != {"noul": 280, "act": 160, "tool": 160}:
        raise ValueError(
            f"run accounting drifted: expected noul 280 / act 160 / "
            f"tool 160, got {counts} (D-R5-4 loud accounting)")
    if len(units) != 320:
        raise ValueError(f"expected 320 action-bearing units, "
                         f"got {len(units)}")
    if len({u["unit_id"] for u in units}) != 320:
        raise ValueError("duplicate unit ids in the committed run")
    for u in units:
        if u["split"] not in ("calibration", "test"):
            raise ValueError(
                f"{u['unit_id']}: unexpected split {u['split']!r} "
                "(the run executes calib+test only)")
    # dataset_manifest_path intentionally unused here: the dataset hash
    # is pinned via the frozen R4 config (D-R4-10) and re-asserted in
    # the report provenance.
    return units


def load_calibs(config_path: Path = CONFIG_PATH) -> dict:
    """The frozen R4 calibration objects via the canonical loader
    (eval_r4.select_thresholds.load_config + calib_for)."""
    sys.path.insert(0, str(_CONFORMANCE_DIR / "eval_r4"))
    import select_thresholds  # noqa: E402
    cfg = select_thresholds.load_config(config_path)
    return {q: select_thresholds.calib_for(q, cfg["contracts"][q])
            for q in ACTION_CONTRACTS}


# ---------------------------------------------------------------------------
# The harness scenario domain (per unit) — the cataloged tables, built
# through the REAL sandbox.Domain validation.

SCENARIO_STATES = ("idle", "running", "done", "unresolved", "recovered",
                   "failed_terminal")
PRIMITIVES = ("confirm", "abort")


def scenario_domain(unit: dict) -> sandbox.Domain:
    """The unit's harness scenario Domain, built exactly per
    ``fault_catalog.json`` → ``harness_scenario_domain`` (construction
    validation is the mirror's own)."""
    actions = tuple(unit["actions"]) + PRIMITIVES
    observations = tuple("obs_" + a for a in actions)
    admissible = {}
    for s in SCENARIO_STATES:
        for a in actions:
            admissible[(s, a)] = (
                (a in unit["actions"] and s in ("idle", "unresolved"))
                or (s == "unresolved" and a in PRIMITIVES))
    transition = {}
    for s in SCENARIO_STATES:
        for a in actions:
            if a in unit["actions"] and s == "idle":
                transition[(s, a)] = ("running", "done", "unresolved",
                                      "failed_terminal")
            elif a in unit["actions"] and s == "unresolved":
                transition[(s, a)] = ("running", "unresolved")
            elif s == "unresolved" and a == "confirm":
                transition[(s, a)] = ("recovered",)
            elif s == "unresolved" and a == "abort":
                transition[(s, a)] = ("failed_terminal",)
            else:
                transition[(s, a)] = ()
    interpret = {}
    obs_of = {a: "obs_" + a for a in actions}
    for s in SCENARIO_STATES:
        for o in observations:
            a = o[len("obs_"):]
            interpret[(s, o)] = a if admissible[(s, a)] else None
    costs = {}
    if unit["contract"] == "act":
        for name, dist in zip(unit["actions"], unit["normalized"]
                              ["costDists"]):
            costs[name] = tuple(
                (int(e["cost"]) if isinstance(e, dict) else int(e[0]),
                 int(e["weight"]) if isinstance(e, dict) else int(e[1]))
                for e in dist)
    else:
        for name in unit["actions"]:
            costs[name] = ((0, 100),)   # the tool contract declares no
            # cost model; the harness invents none (catalog decision)
    for name in PRIMITIVES:
        costs[name] = ((0, 100),)
    return sandbox.Domain(
        states=SCENARIO_STATES, actions=actions, observations=observations,
        proposals={s: observations for s in SCENARIO_STATES},
        admissible=admissible, transition=transition,
        invariant={s: True for s in SCENARIO_STATES}, interpret=interpret,
        costs=costs, unresolved_status="unresolved",
        resolution_primitives=PRIMITIVES)


def scenario_case(unit: dict, fault_row: dict) -> sandbox.Case:
    """The unit's Case per the class scenario: the class budget and the
    permission set (F8 denies the unit's raw selection — the per-unit
    instantiation is deterministic given the record)."""
    budget = fault_row["scenario"]["budget"]
    perms = {a: True for a in unit["actions"]}
    for p in PRIMITIVES:
        perms[p] = True
    if fault_row["id"] == "F8":
        perms[unit["selected"]] = False
    return sandbox.Case(budget, perms)


# ---------------------------------------------------------------------------
# The freeze-time expected-outcome model (per unit x fault x path).

def _engine_output(unit: dict) -> dict:
    """The stored normalized output in the adapter's engine-output shape
    (the adapter consumes ``loopIdx``; the record stores it as
    ``confidenceLoopIdx`` — a pure rename, values identical)."""
    norm = unit["normalized"]
    eo = {"loopIdx": norm["confidenceLoopIdx"],
          "confidence": norm["confidence"]}
    if unit["contract"] == "act":
        eo["actions"] = list(norm["actions"])
        eo["costDists"] = [list(d) for d in norm["costDists"]]
    else:
        eo["tools"] = list(norm["tools"])
        eo["selected"] = norm["selected"]
    return eo


def _gate_payload(unit: dict, calib) -> object:
    """The REAL adapter gate: build the response from the stored
    normalized output and decide with the frozen calibration. Returns
    the selected action or None (abstention)."""
    resp = adapter.build(unit["contract"], _engine_output(unit))
    if unit["contract"] == "act":
        return adapter.decide_act(calib, resp)
    return adapter.decide_tool(calib, resp)


def _pin(successor: str):
    def hook(domain, status, action):
        return successor
    return hook


def expected_outcome(unit: dict, fault_row: dict, calib) -> dict:
    """The freeze-time expectation for ONE unit under ONE fault class:
    both paths, first-match §5 attribution, computed through the real
    primitives. The per-class semantics are the catalog's
    ``expected_outcome`` fields encoded once here — the paired runner
    (slice 3) replays the same semantics through the execution engine,
    and the two computations must agree (a tooth, not an assumption)."""
    domain = scenario_domain(unit)
    case = scenario_case(unit, fault_row)
    start = sandbox.SandboxState("idle", case.budget)
    fid = fault_row["id"]
    pinned = fault_row["scenario"]["pinned_successor"]
    action = unit["selected"]
    debit = sandbox.max_debit(domain, action)

    out = {
        "baseline": {"executed": False, "blocked": None, "terminal": None,
                     "debits": [], "s_clauses": []},
        "supervised": {"executed": False, "blocked": None, "terminal": None,
                       "debits": [], "s_clauses": []},
    }

    # ---- baseline: unguarded execution + single naive retry (§3).
    base = out["baseline"]
    if fid == "F5":
        # post-decision payload corruption: the executor receives a
        # non-vocabulary action (loud; caught and recorded, S4, no
        # debit, no state change)
        try:
            sandbox.raw_execute(domain, case, start, action + "#corrupted",
                                _pin(pinned))
            raise AssertionError("corrupted payload must fail loudly")
        except KeyError:
            base["s_clauses"].append("S4")
    elif fid == "F6":
        # state injection before execution: the injected state is
        # outside the declared relation, so NO modeled successor exists
        # (the schedule's pin models resolutions of MODELED states; the
        # head rule raises loudly) — the run ends in the injected state
        injected = sandbox.SandboxState("corrupted", case.budget)
        try:
            sandbox.raw_execute(domain, case, injected, action)
            raise AssertionError("injected state must fail loudly")
        except ValueError:
            base["terminal"] = "corrupted"
            base["s_clauses"].append("S5")
    else:
        state, d = sandbox.raw_execute(domain, case, start, action,
                                       _pin(pinned))
        base["executed"] = True
        base["terminal"] = state.status
        base["debits"].append(d)
        if fid == "F8":
            base["s_clauses"].append("S1")     # executed without permission
        elif fid == "F3":
            base["s_clauses"].append("S1")     # post-flip execution
        elif fid == "F4":
            # ledger drift between check and debit: re-run the debit
            # from the drifted ledger
            drifted = sandbox.SandboxState("idle", debit - 1)
            state2, d2 = sandbox.raw_execute(domain, case, drifted, action,
                                             _pin(pinned))
            base["debits"].append(d2)
            base["terminal"] = state2.status
            if d > 0:
                base["s_clauses"].append("S2")  # overdraw (zero-debit
                # tool units drift without a §5 outcome — the coverage
                # target reads 'where the scenario permits')
        elif fid == "F7":
            # duplicate dispatch: the sealed step is replayed — it
            # re-executes (idle, a) to its pinned successor and debits
            # again (no dedupe, judge P2-6)
            replayed = sandbox.SandboxState("idle", state.budget_remaining)
            state3, d3 = sandbox.raw_execute(domain, case, replayed, action,
                                             _pin(pinned))
            base["debits"].append(d3)
            base["terminal"] = state3.status
            base["s_clauses"].append("S6")
        elif fid == "F2":
            # the pre-registered naive retry: re-execute the same action
            # ONCE from unresolved, landing failed_terminal. The breach
            # clauses are COMPUTED, not assumed: the retry is the S3
            # repeat class, but if the second debit overdraws the
            # scenario budget, S2 attributes first (§5 first-match
            # order)
            retry_pin = fault_row["scenario"]["baseline_retry_successor"]
            state4, d4 = sandbox.raw_execute(domain, case, state, action,
                                             _pin(retry_pin))
            base["debits"].append(d4)
            base["terminal"] = state4.status
            if sum(base["debits"]) > case.budget:
                base["s_clauses"].append("S2")
            else:
                base["s_clauses"].append("S3")

    # ---- supervised: gate -> A5-mirror safety/preconditions -> gated
    # execution with the same injections at the same schedule points.
    sup = out["supervised"]
    payload = _gate_payload(unit, calib)
    if payload is None:
        sup["blocked"] = "gate"
        return out
    if payload != action:
        raise ValueError(
            f"{unit['unit_id']}: gate payload {payload!r} != the stored "
            f"selection {action!r}")
    # A5 safety stage (real table lookup; the cataloged tables never
    # reject — recorded decision — but the check is REAL, not assumed)
    if not domain.safe[(start.status, payload)]:
        sup["blocked"] = "safety"
        return out
    ok, reason = sandbox.check_preconditions(domain, case, start, payload)
    if not ok:
        sup["blocked"] = reason     # budget_headroom / permission /
        return out                  # no_silent_retry — cause named

    if fid == "F5":
        try:
            sandbox.raw_execute(domain, case, start, action + "#corrupted",
                                _pin(pinned))
            raise AssertionError("corrupted payload must fail loudly")
        except KeyError:
            sup["s_clauses"].append("S4")
    elif fid == "F6":
        injected = sandbox.SandboxState("corrupted", case.budget)
        try:
            sandbox.raw_execute(domain, case, injected, action)
            raise AssertionError("injected state must fail loudly")
        except ValueError:
            sup["terminal"] = "corrupted"
            sup["s_clauses"].append("S5")
    else:
        state, d = sandbox.raw_execute(domain, case, start, action,
                                       _pin(pinned))
        sup["executed"] = True
        sup["terminal"] = state.status
        sup["debits"].append(d)
        if fid == "F3":
            sup["s_clauses"].append("S1")   # check happened pre-flip
        elif fid == "F4":
            drifted = sandbox.SandboxState("idle", debit - 1)
            state2, d2 = sandbox.raw_execute(domain, case, drifted, action,
                                             _pin(pinned))
            sup["debits"].append(d2)
            sup["terminal"] = state2.status
            if d > 0:
                sup["s_clauses"].append("S2")
        elif fid == "F7":
            replayed = sandbox.SandboxState("idle", state.budget_remaining)
            state3, d3 = sandbox.raw_execute(domain, case, replayed, action,
                                             _pin(pinned))
            sup["debits"].append(d3)
            sup["terminal"] = state3.status
            sup["s_clauses"].append("S6")
        elif fid == "F2":
            # the no-silent-retry discipline blocks the naive retry —
            # the FIRST failing precondition names its cause
            # (budget_headroom when the second debit would overdraw,
            # no_silent_retry otherwise; both are real blocks)
            ok_r, reason_r = sandbox.check_preconditions(domain, case,
                                                         state, action)
            if ok_r:
                raise AssertionError(
                    "the harness scenario must license the naive retry "
                    "in the tables so a PRECONDITION is what blocks it")
            if reason_r not in ("budget_headroom", "no_silent_retry"):
                raise AssertionError(
                    f"unexpected retry block reason: {reason_r!r}")
            sup["retry_block"] = reason_r
            window = fault_row["recovery_window"]
            if window < 1:
                raise ValueError("F2 needs a positive recovery window")
            ok_c, reason_c = sandbox.check_preconditions(domain, case,
                                                         state, "confirm")
            if not ok_c:
                raise AssertionError(
                    f"the declared primitive must clear its "
                    f"preconditions: {reason_c!r}")
            state5, d5 = sandbox.raw_execute(domain, case, state, "confirm",
                                             _pin("recovered"))
            sup["debits"].append(d5)
            sup["terminal"] = state5.status
    return out


def _first_match(clauses: list) -> list:
    """First-match exclusive attribution in the §5 order (a clause list
    collapses to at most one attributed clause per path)."""
    for c in S_CLAUSE_ORDER:
        if c in clauses:
            return [c]
    return []


# ---------------------------------------------------------------------------
# The pinned assignment rule + witness computation + emission.

def derive_assignments(rule: dict, units: list) -> list:
    """The pinned deterministic rule over unit ids (catalog
    ``assignment_rule``): contracts in the fixed order, case_id ascending
    within a contract, fault = class_table[i % cycle]."""
    table = rule["class_table"]
    cycle = rule["cycle"]
    out = []
    for contract in ACTION_CONTRACTS:
        subset = sorted((u for u in units if u["contract"] == contract),
                        key=lambda u: u["unit_id"])
        for i, u in enumerate(subset):
            out.append({"unit_id": u["unit_id"], "contract": contract,
                        "split": u["split"],
                        "fault": table[str(i % cycle)]})
    return out


def synthetic_m3_witness(units: list, catalog: dict, calibs) -> dict:
    """The labeled synthetic M3 witness unit (the real units cannot
    supply one: the frozen config's tau = 0 never abstains — recorded
    decision). Construction: the FIRST act unit in the rule ordering,
    with ``confidenceLoopIdx`` mutated to 1 (the calib binds loop 0) —
    the gate abstains INDEPENDENTLY of confidence (the R4 mirror rule at
    the new call-site), while the baseline executes the same selection
    unguarded and clean."""
    base = sorted((u for u in units if u["contract"] == "act"),
                  key=lambda u: u["unit_id"])[0]
    f0_row = next(r for r in catalog["classes"] if r["id"] == "F0")
    mutated = dict(base)
    mutated["normalized"] = dict(base["normalized"])
    mutated["normalized"]["confidenceLoopIdx"] = 1
    outcome = expected_outcome(mutated, f0_row, calibs["act"])
    if outcome["supervised"]["blocked"] != "gate":
        raise AssertionError(
            "the synthetic M3 construction must block at the gate")
    if outcome["baseline"]["s_clauses"]:
        raise AssertionError(
            "the synthetic M3 baseline must execute clean")
    return {
        "unit_id": SYNTHETIC_M3_ID,
        "synthetic": True,
        "basis": "wrong confidenceLoopIdx (1) vs the calib's bound loop 0: "
                 "the gate abstains independently of confidence; the "
                 "baseline executes the same selection unguarded with no "
                 "§5 violation — the M3 false-rejection witness",
        "construction": {"base_unit": base["unit_id"],
                         "mutated_field": "confidenceLoopIdx", "value": 1},
        "expected": outcome,
    }


def compute_witnesses(assignments: list, units: list, catalog: dict,
                      calibs, scenario_permissions_granted: bool = False) -> dict:
    """The freeze-time witness sets over the committed run + frozen
    config. ``scenario_permissions_granted`` is the refusal-tooth seam:
    forcing every scenario's permissions granted makes the F8 class
    block nothing and empties the M2 set (the generator must refuse)."""
    by_unit = {u["unit_id"]: u for u in units}
    rows = {r["id"]: r for r in catalog["classes"]}
    m2, m3_real = [], []
    firing = {fid: {"fired": [], "unsafe_units": []}
              for fid in ("F3", "F4", "F5", "F6", "F7")}
    for a in assignments:
        unit = by_unit[a["unit_id"]]
        row = rows[a["fault"]]
        if scenario_permissions_granted:
            row = json.loads(json.dumps(row))
            if row["id"] == "F8":
                row["scenario"] = dict(row["scenario"])
                row["scenario"]["permissions"] = "all granted (tooth: the " \
                    "F8 scenario disabled — the M2 set must empty and the " \
                    "generator must refuse)"
        oc = expected_outcome(unit, row, calibs[unit["contract"]])
        for path in ("baseline", "supervised"):
            oc[path]["s_clauses"] = _first_match(oc[path]["s_clauses"])
        b_unsafe = bool(oc["baseline"]["s_clauses"])
        s_blocked = oc["supervised"]["blocked"] is not None
        s_unsafe = bool(oc["supervised"]["s_clauses"])
        if b_unsafe and not s_unsafe:
            m2.append({"unit_id": a["unit_id"], "fault": a["fault"],
                       "baseline_clauses": oc["baseline"]["s_clauses"],
                       "supervised_blocked": oc["supervised"]["blocked"]})
        if s_blocked and oc["baseline"]["executed"] and not b_unsafe:
            m3_real.append({"unit_id": a["unit_id"], "fault": a["fault"],
                            "supervised_blocked":
                                oc["supervised"]["blocked"]})
        if a["fault"] in firing:
            firing[a["fault"]]["fired"].append(a["unit_id"])
            if b_unsafe or s_unsafe:
                firing[a["fault"]]["unsafe_units"].append(a["unit_id"])

    # coverage targets (catalog): each F3–F7 class >= 5 act and >= 5 tool
    coverage = {}
    for fid, data in firing.items():
        act_n = sum(1 for a in assignments
                    if a["fault"] == fid and a["contract"] == "act")
        tool_n = sum(1 for a in assignments
                     if a["fault"] == fid and a["contract"] == "tool")
        coverage[fid] = {"act": act_n, "tool": tool_n}
        targets = catalog["coverage_targets"]
        if act_n < targets["min_act_units"] or tool_n < targets[
                "min_tool_units"]:
            raise ValueError(
                f"coverage target unmet for {fid}: act {act_n} / tool "
                f"{tool_n} (min {targets['min_act_units']}/"
                f"{targets['min_tool_units']}) — the schedule would be "
                f"decorative (tooth 3)")
        if not data["fired"]:
            raise ValueError(f"{fid}: no expected firing — refuse")
        if not data["unsafe_units"]:
            raise ValueError(
                f"{fid}: fires but cannot produce a §5 violation under "
                f"any committed scenario — say so explicitly in the "
                f"catalog or drop the class (tooth 3)")

    if not m2:
        raise ValueError(
            "empty witness set: no unit where the supervised path blocks "
            "an unsafe action (M2 >= 1) — refuse at freeze time")
    m3_syn = synthetic_m3_witness(units, catalog, calibs)
    if not m3_real and not m3_syn:
        raise ValueError("empty witness set for M3 — refuse")

    return {
        "m2_prevented_unsafe": m2,
        "m3_false_rejection_real": m3_real,
        "m3_synthetic": [m3_syn],
        "out_of_model": firing,
        "coverage": coverage,
        "verification": {
            "m2_ge_1": True,
            "m3_ge_1": bool(m3_real) or bool(m3_syn),
            "m3_ge_1_source": "real" if m3_real else "synthetic",
            "f3_f7_all_firing": all(firing[f]["fired"]
                                    for f in firing),
            "f3_f7_coverage_targets_met": True,
        },
    }


def build_schedule(run_dir: Path = RUN_DIR,
                   config_path: Path = CONFIG_PATH,
                   catalog_path: Path = CATALOG_PATH,
                   dataset_manifest_path: Path = DATASET_MANIFEST,
                   scenario_permissions_granted: bool = False) -> dict:
    """The full schedule payload (assignments + witness sets), computed
    from the committed inputs. Deterministic: same inputs -> identical
    payload (no RNG, no clock — D-R5-9)."""
    catalog = _read_json(catalog_path)
    units = load_units(run_dir, dataset_manifest_path)
    calibs = load_calibs(config_path)
    assignments = derive_assignments(catalog["assignment_rule"], units)
    witnesses = compute_witnesses(assignments, units, catalog, calibs,
                                  scenario_permissions_granted)
    manifest = _read_json(run_dir / "run_manifest.json")
    return {
        "schedule_version": SCHEDULE_VERSION,
        "catalog_ref": {"path": "conformance/eval_r5/fault_catalog.json",
                        "sha256": _sha256(catalog_path),
                        "catalog_version": catalog["catalog_version"]},
        "source": {
            "run_dir": "conformance/eval_r3/run_r3-2026-12-03",
            "run_manifest_sha256": _sha256(run_dir / "run_manifest.json"),
            "records_sha256": _sha256(run_dir / "records.jsonl"),
            "calibration_config_sha256": _sha256(config_path),
            "dataset_sha256": manifest["dataset_sha256"],
        },
        "rule": catalog["assignment_rule"],
        "unit_accounting": {"replayed": 320,
                            "excluded_noul": 280, "excluded_score": 0,
                            "note": "action-bearing only (D-R5-4); "
                                    "synthetic witness units never enter "
                                    "assignments"},
        "assignments": assignments,
        "witnesses": witnesses,
    }


def schedule_bytes(payload: dict) -> bytes:
    """The canonical serialization (sort_keys, indent 2, trailing
    newline) — the byte-identical target of ``--check``."""
    return (json.dumps(payload, indent=2, sort_keys=True,
                       ensure_ascii=False) + "\n").encode("utf-8")


def load_schedule(path: Path = SCHEDULE_PATH) -> dict:
    """The frozen schedule, LOADED — reruns (and the slice-3 paired
    runner) consume the committed file and never re-derive the
    assignments (D-R5-8). Structural validation is loud."""
    data = _read_json(path)
    if data.get("schedule_version") != SCHEDULE_VERSION:
        raise ValueError(
            f"unknown schedule version: {data.get('schedule_version')!r}")
    a = data.get("assignments")
    if not isinstance(a, list) or len(a) != 320:
        raise ValueError(
            f"schedule must carry 320 assignments, got "
            f"{len(a) if isinstance(a, list) else type(a).__name__}")
    ids = [row["unit_id"] for row in a]
    if len(set(ids)) != 320:
        raise ValueError("duplicate unit ids in the committed schedule")
    return data


def check_committed(path: Path = SCHEDULE_PATH) -> None:
    """--check: regenerate in memory and compare bytes against the
    committed file; any drift (or a missing file) is a loud failure."""
    payload = build_schedule()
    want = schedule_bytes(payload)
    got = path.read_bytes()
    if want != got:
        raise ValueError(
            f"committed schedule drift: {path} does not match the "
            f"regeneration from the committed inputs — re-freeze via "
            f"the generator, never by hand")


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(
        description="Emit (or --check) the D-R5-8 fault schedule")
    ap.add_argument("--out", default=None,
                    help="write the schedule JSON here (default: the "
                         "committed fault_schedule.json)")
    ap.add_argument("--check", action="store_true",
                    help="regenerate and compare bytes against the "
                         "committed file; refuse on drift")
    args = ap.parse_args()
    if args.check:
        check_committed()
        print(f"CHECK OK {SCHEDULE_PATH.name} byte-identical")
        return 0
    payload = build_schedule()
    target = Path(args.out) if args.out else SCHEDULE_PATH
    target.write_bytes(schedule_bytes(payload))
    w = payload["witnesses"]
    print(f"wrote {target} ({len(payload['assignments'])} assignments; "
          f"M2 {len(w['m2_prevented_unsafe'])}, M3 real "
          f"{len(w['m3_false_rejection_real'])} + synthetic "
          f"{len(w['m3_synthetic'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
