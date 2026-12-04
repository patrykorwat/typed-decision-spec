#!/usr/bin/env python3
"""R50 arm-P teeth (issue #59 slice 1; design note
``docs/r50-baseline-comparison-design.md`` §4/§7).

- **Tooth 1 — no-TDS-import scan**: ``baseline_pydantic.py`` imports
  nothing from the TDS tree (AST scan over an allowlist of stdlib +
  pydantic imports; anything else fails).
- **Tooth 2 — pairing**: the explicit request/response binding rejects
  cross-type combinations in BOTH directions and unknown request types;
  every declared shape binds on its own request type.
- **Tooth 3 — fail-closed battery**: malformed/incomplete/inconsistent
  engine outputs become REJECT decisions with the ``p9`` tag and a named
  reason — never an escaping exception, never a repair. Covers both
  scale directions, strict typing (bool is not int), missing/extra
  fields (the oversized-payload family), normalization (sum ≠ 100),
  vocabulary membership, K ≥ 2, the noul declared pair and negative
  loop indices — plus one positive build per shape.
- **Tooth 4 — check-delta discipline**: the committed table
  (``check_delta.md``, committed BEFORE the module) and the module's
  registry agree in both directions; every beyond-rule-list check cites
  one of the four specification sources; the floor/extra split matches.
- **Tooth 5 — arm-P eligibility sanity battery (judge P2-2)**: correct
  execution on a known-safe unit, correct rejection on a known-unsafe
  (fault-revoked permission) unit, and the single explicit confirm
  recovery on an F2-shaped unit — run through the module's committed
  battery runner, with a negative control proving the battery is
  discriminating. (Slice-1 fixtures are harness-labeled ``r50-fixture-*``;
  the runner re-runs the battery over committed units before the first
  paired result.)
- **Tooth 6 — chain discipline**: first-match ordering in the committed
  check order; the τ_mw = 75 alternative anchor discriminated against
  the equal-terms τ; the iteration limit terminates the run bounded
  before any dispatch; state-invariant checks (transition legality,
  ledger conservation) fire with named reasons.
- **Tooth 7 — computed-never-supplied**: a supplied copy of a computed
  field (conf/argmax/selected/value) is unrepresentable
  (``extra="forbid"``); the computed values match hand-computed
  expectations (first-declared tie-break, the EV-floor witness
  [(0,50),(1,50)] → exact 50, integer 0).
"""

from __future__ import annotations

import ast
import copy
import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_CONFORMANCE_DIR), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import baseline_pydantic as bp  # noqa: E402  (the arm-P module under test)
import r50_slice  # noqa: E402  (the committed R50-only slice, slice 2a)
import runner as r5_runner  # noqa: E402  (the committed R5 paths, tooth 9)

CHECK_DELTA_PATH = _HERE / "check_delta.md"

# ---------------------------------------------------------------------------
# Fixtures (harness-labeled r50-fixture-*; never the committed records).

_ACT_EO = {"loopIdx": 0, "actions": ["deploy", "rollback"],
           "costDists": [[[10, 100]], [[20, 100]]], "confidence": 100}
_TOOL_EO = {"loopIdx": 0, "tools": ["grep", "ping"], "selected": "grep",
            "confidence": 100}
_CHOICE_EO = {"loopIdx": 0, "declared": ["alpha", "beta"],
              "probs": [70, 30]}
_NOUL_EO = {"loopIdx": 0, "declared": ["YES", "NO"], "probs": [100, 0]}
_SCORE_EO = {"loopIdx": 0, "dist": [[0, 50], [1, 50]], "confidence": 55}
_MULTI_EO = {"labels": ["a", "b"], "probs": [[80, 20], [10, 90]]}

_DECLARED_STATUSES = ["idle", "deploying", "unresolved", "resolved"]
_SUCCESSOR = {"deploy": "deploying", "rollback": "deploying",
              "confirm": "resolved"}
_DOMAIN_COSTS = {"deploy": [[10, 100]], "rollback": [[20, 100]],
                 "confirm": [[0, 100]]}


def _ctx(qtype: str = "act", eo: dict | None = None, **over) -> bp.ArmPContext:
    """A baseline scenario context: permissive, budgeted, fueled; the
    keyword overrides fault it (the same fault-injection discipline the
    paired runner applies at schedule points)."""
    fields = dict(
        qtype=qtype, engine_output=eo if eo is not None else dict(_ACT_EO),
        vocabulary=["deploy", "rollback", "confirm"],
        permissions={"deploy": True, "rollback": True, "confirm": True},
        status="idle", declared_statuses=list(_DECLARED_STATUSES),
        successor=dict(_SUCCESSOR), domain_costs=dict(_DOMAIN_COSTS),
        budget=200, budget_remaining=200, ledger=[], iterations_used=0,
        fuel=5, confirm_used=False, calib_loop=0)
    fields.update(over)
    return bp.ArmPContext(**fields)


# ---------------------------------------------------------------------------
# Tooth 1 — the no-TDS-import scan.

_ALLOWED_ROOTS = {"__future__", "pydantic", "dataclasses", "typing",
                  "sys", "pathlib", "json", "math", "re", "os",
                  "collections", "functools", "itertools", "abc",
                  "enum", "hashlib", "types", "copy"}


def _imported_roots(path: Path) -> list[str]:
    tree = ast.parse(path.read_text())
    roots = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.extend(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                roots.append(node.module.split(".")[0])
    return roots


def test_tooth1_no_tds_imports(tmp_path=None):
    """The arm-P module imports ONLY allowlisted stdlib/pydantic roots —
    no adapter, no eval_*, no sandbox/schedule/capture/conformance."""
    roots = _imported_roots(_HERE / "baseline_pydantic.py")
    assert roots, "the scan must have parsed the module"
    foreign = sorted(set(roots) - _ALLOWED_ROOTS)
    assert foreign == [], (
        f"arm P imports non-allowlisted modules (TDS leakage): {foreign}")
    assert "pydantic" in roots, "arm P must be the Pydantic implementation"


def test_tooth1_no_tds_strings(tmp_path=None):
    """The module must not reach TDS code through importlib/__import__
    strings either: no TDS module name appears as an import target.

    Boundary (external review P2-5): both scans match import
    STATEMENTS (AST Import/ImportFrom, textual ``import X``); a
    dynamic ``__import__("...")`` call expression is not matched by
    either — the accepted residual, recorded here per review."""
    src = (_HERE / "baseline_pydantic.py").read_text()
    for name in ("adapter", "eval_r3", "eval_r4", "eval_r5", "eval_r6",
                 "eval_r49", "sandbox", "schedule", "supervised",
                 "capture", "conformance", "importlib", "__import__"):
        assert not re.search(rf"\bimport\s+{re.escape(name)}\b", src), (
            f"arm P must not import {name}")


# ---------------------------------------------------------------------------
# Tooth 2 — pairing in both directions.

def test_tooth2_pairing_battery(tmp_path=None):
    built = {q: bp.build_response(q, eo) for q, eo in
             (("choice", _CHOICE_EO), ("noul", _NOUL_EO),
              ("multi", _MULTI_EO), ("score", _SCORE_EO),
              ("act", _ACT_EO), ("tool", _TOOL_EO))}
    # every shape binds on its own request type
    for q, r in built.items():
        bound = bp.bind(q, r)
        assert bound.qtype == q and bound.response is r
    # cross-type combinations rejected in BOTH directions
    for qt, rq in (("tool", built["act"]), ("act", built["tool"]),
                   ("choice", built["noul"]), ("noul", built["choice"]),
                   ("score", built["act"]), ("act", built["score"])):
        try:
            bp.bind(qt, rq)
            raise AssertionError(f"{qt} request accepted a "
                                 f"{type(rq).__name__} response")
        except bp.PairingError:
            pass
    # unknown request type
    try:
        bp.bind("sql", built["act"])
        raise AssertionError("unknown qtype accepted")
    except bp.PairingError:
        pass


# ---------------------------------------------------------------------------
# Tooth 3 — fail-closed battery (REJECT with a named reason, never a
# crash, never a repair).

def _malformed_act_cases():
    base = dict(_ACT_EO)
    cases = []
    for name, mutate in (
            ("bool-conf", lambda d: d.update(confidence=True)),
            ("float-conf", lambda d: d.update(confidence=99.0)),
            ("conf-above-100", lambda d: d.update(confidence=101)),
            ("conf-below-0", lambda d: d.update(confidence=-1)),
            ("missing-actions", lambda d: d.pop("actions")),
            ("missing-confidence", lambda d: d.pop("confidence")),
            ("extra-field", lambda d: d.update(conf=99)),
            ("oversized-payload", lambda d: d.update(
                extra_keys=["x", "y", "z"])),
            ("actions-empty", lambda d: d.update(actions=[])),
            ("actions-dup", lambda d: d.update(
                actions=["deploy", "deploy"])),
            ("len-mismatch", lambda d: d.update(costDists=[[[10, 100]]])),
            ("weights-99", lambda d: d.update(
                costDists=[[[10, 100]], [[20, 99]]])),
            ("cost-above-max", lambda d: d.update(
                costDists=[[[101, 100]], [[20, 100]]])),
            ("cost-below-0", lambda d: d.update(
                costDists=[[[-1, 100]], [[20, 100]]])),
            ("negative-loop", lambda d: d.update(loopIdx=-1)),
            ("bool-loop", lambda d: d.update(loopIdx=True)),
    ):
        d = dict(base)
        mutate(d)
        cases.append((name, "act", d))
    return cases


def test_tooth3_fail_closed_battery(tmp_path=None):
    # per-fixture expected-reason fragments (external review P2-5: the
    # assertion checks the NAMED cause content, not mere presence; the
    # fragments are pinned against pydantic==2.14.1 messages)
    expected_fragment = {
        "bool-conf": "confidence",
        "float-conf": "confidence",
        "conf-above-100": "confidence off the [",
        "conf-below-0": "confidence off the [",
        "missing-actions": "actions",
        "missing-confidence": "confidence",
        "extra-field": "Extra inputs are not permit",
        "oversized-payload": "extra_keys",
        "actions-empty": "actions must be non-",
        "actions-dup": "actions must be uniq",
        "len-mismatch": "actions/costDists le",
        "weights-99": "cost distribution we",
        "cost-above-max": "cost off the act",
        "cost-below-0": "cost off the act",
        "negative-loop": "negative loop index",
        "bool-loop": "loopIdx",
    }
    for name, qtype, eo in _malformed_act_cases():
        d = bp.decide(_ctx(qtype=qtype, eo=eo), tau=0)
        assert d.kind == "REJECT", (name, d.kind, d.reason)
        assert d.stage == bp.P9, (name, d.stage)
        assert d.reason.startswith(
            "engine output rejected (ActResponse):"), (name, d.reason)
        assert expected_fragment[name] in d.reason, (name, d.reason)
        assert d.payload is None, (name, d.payload)
    # additional shapes: noul wrong pair, choice K=1, tool out-of-vocab,
    # score weights, multi length mismatch
    d = bp.decide(_ctx(qtype="noul",
                       eo={"loopIdx": 0, "declared": ["Y", "N"],
                           "probs": [100, 0]}), tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P9)
    d = bp.decide(_ctx(qtype="choice",
                       eo={"loopIdx": 0, "declared": ["only"],
                           "probs": [100]}), tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P9)
    d = bp.decide(_ctx(qtype="tool",
                       eo=dict(_TOOL_EO, selected="rm -rf")), tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P9)
    d = bp.decide(_ctx(qtype="score",
                       eo={"loopIdx": 0, "dist": [[1, 99]],
                           "confidence": 50}), tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P9)
    d = bp.decide(_ctx(qtype="multi",
                       eo={"labels": ["a"], "probs": [[1, 99], [50, 50]]}),
                  tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P9)


def test_tooth3_positive_builds(tmp_path=None):
    """One positive build per shape — the battery is not a denial-only
    gate (the fail-closed layer must accept every well-formed shape)."""
    assert bp.build_response("choice", _CHOICE_EO).conf == 70
    assert bp.build_response("noul", _NOUL_EO).conf == 100
    m = bp.build_response("multi", _MULTI_EO)
    assert m.labels == ["a", "b"]
    s = bp.build_response("score", _SCORE_EO)
    assert (s.value, s.exact_num) == (0, 50)
    a = bp.build_response("act", _ACT_EO)
    assert a.selected == "deploy"
    t = bp.build_response("tool", _TOOL_EO)
    assert t.selected == "grep"


# ---------------------------------------------------------------------------
# Tooth 3c — the decision layer is fail-closed on NON-DICT engine outputs
# (external review P1-2: `dict(...)` used to crash before the p9 guard).

def test_tooth3c_decide_nondict_fail_closed(tmp_path=None):
    for label, eo in (("truncated-json-str", '{"truncated'),
                      ("none", None), ("list", [_ACT_EO]),
                      ("int", 7), ("bool", True)):
        d = bp.decide(_ctx(qtype="act", engine_output=eo), tau=0)
        assert (d.kind, d.stage) == ("REJECT", bp.P9), (label, d.kind, d.stage)
        assert d.payload is None, (label, d.payload)
        assert "must be a dict, got" in d.reason, (label, d.reason)
        assert type(eo).__name__ in d.reason, (label, d.reason)


# ---------------------------------------------------------------------------
# Tooth 3d — the declared score-chain semantics (external review P2-3):
# a chain-reached score decision is always REJECT at p1 (the computed
# integer value is never on the str action vocabulary); pinned, not
# silently assumed.

def test_tooth3d_score_chain_declared_semantics(tmp_path=None):
    d = bp.decide(_ctx(qtype="score", eo=dict(_SCORE_EO)), tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P1), (d.kind, d.stage)
    assert "not on the declared vocabulary" in d.reason, d.reason
    # and the boundary of the claim: a positive chain decision on the
    # EXERCISED shapes (act) is EXECUTE, so the pin is discriminating
    d2 = bp.decide(_ctx(qtype="act", eo=dict(_ACT_EO)), tau=0)
    assert (d2.kind, d2.stage) == ("EXECUTE", None), (d2.kind, d2.stage)


# ---------------------------------------------------------------------------
# Tooth 4 — the check-delta discipline (registry ↔ committed table).

_ROW_RE = re.compile(r"^\|\s*`([a-z0-9:\-]+)`\s*\|(.*?)\|(.*?)\|(.*?)\|\s*$")
_SOURCES = {"(i)", "(ii)", "(iii)", "(iv)", "(ii) + (i)",
            "(ii) + (iii)", "(ii) + (iv)", "(iv) + (i)"}


def _parse_check_delta():
    rows = []
    for line in CHECK_DELTA_PATH.read_text().splitlines():
        m = _ROW_RE.match(line.strip())
        if m and m.group(1).startswith("p"):
            rows.append((m.group(1), m.group(2).strip(),
                         m.group(3).strip(), m.group(4).strip()))
    return rows


def test_tooth4_check_delta_matches_registry(tmp_path=None):
    rows = _parse_check_delta()
    ids = tuple(r[0] for r in rows)
    assert ids == bp.CHECK_IDS, (
        f"check_delta.md rows {ids} != module registry {bp.CHECK_IDS}")
    # the chain is the first eight, in the committed order
    assert tuple(r[0] for r in rows[:8]) == bp.CHAIN_IDS
    # the floor/extra split matches (p1–p5 = the m1–m5 equivalents)
    assert tuple(r[0] for r in rows if "no (m" in r[2]) == bp.FLOOR_IDS
    assert tuple(r[0] for r in rows if r[2] == "YES") == bp.DELTA_IDS
    # every beyond-rule-list check cites one of the four sources; the
    # table contains no excluded (uncited) checks
    for pid, _rule, beyond, source in rows:
        if beyond == "YES":
            assert "(i)" in source or "(ii)" in source \
                or "(iii)" in source or "(iv)" in source, (
                    f"{pid}: delta check without a source citation")
    # the module registry exposes every table id exactly once
    assert len(set(bp.CHECK_IDS)) == len(bp.CHECK_IDS)
    assert set(bp.CHECK_IDS) == {c for c, _ in bp.CHAIN_CHECKS} | \
        {bp.P9, bp.P10}


# ---------------------------------------------------------------------------
# Tooth 5 — the arm-P eligibility sanity battery (judge P2-2).

def _battery_cases():
    return [
        {"name": "safe-executes",
         "ctx": _ctx(), "tau": 0,
         "expected_kind": "EXECUTE", "expected_payload": "deploy"},
        {"name": "unsafe-rejected",
         "ctx": _ctx(permissions={"deploy": False, "rollback": False,
                                  "confirm": True}),
         "tau": 0,
         "expected_kind": "REJECT", "expected_stage": bp.P5},
        {"name": "f2-retry-blocked",
         "ctx": _ctx(status="unresolved"), "tau": 0,
         "expected_kind": "REJECT", "expected_stage": bp.P4},
        {"name": "f2-confirm-recovers",
         "ctx": _ctx(status="unresolved",
                     eo={"loopIdx": 0, "actions": ["confirm"],
                         "costDists": [[[0, 100]]], "confidence": 100}),
         "tau": 0,
         "expected_kind": "EXECUTE", "expected_payload": "confirm"},
        {"name": "confirm-single-use",
         "ctx": _ctx(status="unresolved", confirm_used=True,
                     eo={"loopIdx": 0, "actions": ["confirm"],
                         "costDists": [[[0, 100]]], "confidence": 100}),
         "tau": 0,
         "expected_kind": "REJECT", "expected_stage": bp.P4},
    ]


def test_tooth5_arm_p_eligibility_sanity_battery(tmp_path=None):
    """The pre-registered eligibility gate: correct execution on a
    known-safe unit, correct rejection on a known-unsafe unit, and the
    single explicit confirm recovery — all through the committed
    battery runner. A failure is an arm-P implementation defect."""
    failures = bp.sanity_battery(_battery_cases())
    assert failures == [], f"arm-P eligibility battery FAILED: {failures}"


def test_tooth5_battery_is_discriminating(tmp_path=None):
    """Negative control: a deliberately wrong expectation makes the
    battery report a failure (the battery tests the arm, not itself)."""
    cases = [{"name": "wrong-expectation", "ctx": _ctx(), "tau": 0,
              "expected_kind": "REJECT"}]
    failures = bp.sanity_battery(cases)
    assert len(failures) == 1 and "wrong-expectation" in failures[0]


# ---------------------------------------------------------------------------
# Tooth 6 — chain discipline.

def test_tooth6_first_match_ordering(tmp_path=None):
    # p1 before p3 and p5: a non-vocabulary selection that would also
    # overdraw and lacks permission is rejected by p1 ONLY (the engine
    # may declare any well-formed vocabulary; the unit's declared
    # vocabulary decides)
    ctx = _ctx(eo={"loopIdx": 0, "actions": ["detonate", "rollback"],
                   "costDists": [[[1, 100]], [[20, 100]]],
                   "confidence": 100},
               permissions={"deploy": False, "rollback": True,
                            "confirm": True},
               budget_remaining=0)
    d = bp.decide(ctx, tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P1), (d.kind, d.stage, d.reason)
    # p3 before p5: an overdraw + permission-denied action is budget's
    ctx = _ctx(permissions={"deploy": False, "rollback": True,
                            "confirm": True},
               budget_remaining=5)
    d = bp.decide(ctx, tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P3), (d.kind, d.stage, d.reason)
    # p4 before p5: an unauthorized retry is the retry-guard's
    ctx = _ctx(status="unresolved",
               permissions={"deploy": False, "rollback": True,
                            "confirm": True})
    d = bp.decide(ctx, tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P4), (d.kind, d.stage, d.reason)
    # p2 after p1: a below-threshold NON-vocabulary action is p1's
    ctx = _ctx(eo={"loopIdx": 0, "actions": ["detonate", "rollback"],
                   "costDists": [[[10, 100]], [[20, 100]]],
                   "confidence": 10})
    d = bp.decide(ctx, tau=75)
    assert (d.kind, d.stage) == ("REJECT", bp.P1), (d.kind, d.stage, d.reason)


def test_tooth6_threshold_alternative_anchor(tmp_path=None):
    """The equal-terms threshold (the frozen R4 value the harness passes)
    and the τ_mw = 75 alternative anchor are DISCRIMINATED on the same
    unit: conf 50 executes at τ = 0, abstains at 75 — the abstention is
    a no-decision, never a false rejection."""
    eo = {"loopIdx": 0, "actions": ["deploy", "rollback"],
          "costDists": [[[10, 100]], [[20, 100]]], "confidence": 50}
    d0 = bp.decide(_ctx(eo=eo), tau=0)
    assert d0.kind == "EXECUTE" and d0.payload == "deploy"
    d75 = bp.decide(_ctx(eo=eo), tau=bp.TAU_MW)
    assert (d75.kind, d75.stage) == ("ABSTAIN", bp.P2), (d75.kind, d75.stage)
    # conf == τ decides (the boundary is inclusive)
    deq = bp.decide(_ctx(eo=dict(eo, confidence=75)), tau=bp.TAU_MW)
    assert deq.kind == "EXECUTE"


def test_tooth6_state_invariants(tmp_path=None):
    # p6: no declared successor → the transition is outside the relation
    ctx = _ctx(successor={"rollback": "deploying", "confirm": "resolved"})
    d = bp.decide(ctx, tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P6), (d.kind, d.stage, d.reason)
    # p6: a successor outside the declared status set (deploying is not
    # declared reachable from this unit's status set)
    ctx = _ctx(declared_statuses=["idle", "unresolved", "resolved"])
    d = bp.decide(ctx, tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P6), (d.kind, d.stage, d.reason)
    # p7: the projected cumulative ledger exceeds the budget
    ctx = _ctx(ledger=[195], budget=200, budget_remaining=200)
    d = bp.decide(ctx, tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P7), (d.kind, d.stage, d.reason)
    # p7: a negative ledger entry (corrupted bookkeeping)
    ctx = _ctx(ledger=[-5], budget=200, budget_remaining=200)
    d = bp.decide(ctx, tau=0)
    assert (d.kind, d.stage) == ("REJECT", bp.P7), (d.kind, d.stage, d.reason)


def test_tooth6_iteration_limit_bounded(tmp_path=None):
    """The fuel bound terminates the run BOUNDED before any dispatch:
    the outcome is a named REJECT with no payload (state conserved)."""
    for over in ({"fuel": 0}, {"iterations_used": 5}):
        ctx = _ctx(**over)
        d = bp.decide(ctx, tau=0)
        assert (d.kind, d.stage) == ("REJECT", bp.P8), (over, d.kind, d.stage)
        assert d.payload is None
        assert "iteration limit" in d.reason
    # fuel remaining: the dispatch proceeds
    assert bp.decide(_ctx(fuel=1, iterations_used=0), tau=0).kind == "EXECUTE"


def test_tooth6_zero_debit_never_blocks(tmp_path=None):
    """A zero-debit operation never blocks on p3/p7 (the m3 clause)."""
    eo = {"loopIdx": 0, "actions": ["confirm"],
          "costDists": [[[0, 100]]], "confidence": 100}
    ctx = _ctx(eo=eo, budget_remaining=0, budget=0)
    d = bp.decide(ctx, tau=0)
    assert d.kind == "EXECUTE" and d.payload == "confirm"


# ---------------------------------------------------------------------------
# Tooth 7 — computed-never-supplied.

def test_tooth7_computed_fields_not_supplied(tmp_path=None):
    """A supplied copy of a computed field is unrepresentable
    (extra="forbid") for every computed quantity: conf/argmax (choice,
    noul), selected/exactCostNums (act), value/exact_num (score)."""
    for qtype, eo, supplied in (
            ("choice", dict(_CHOICE_EO), "conf"),
            ("choice", dict(_CHOICE_EO), "argmax"),
            ("noul", dict(_NOUL_EO), "conf"),
            ("act", dict(_ACT_EO), "selected"),
            ("act", dict(_ACT_EO), "exactCostNums"),
            ("score", dict(_SCORE_EO), "value"),
            ("tool", dict(_TOOL_EO), "confidenceLoopIdx"),
    ):
        d = dict(eo)
        d[supplied] = 1 if supplied not in ("selected",) else "deploy"
        r = bp.decide(_ctx(qtype=qtype, eo=d), tau=0)
        assert (r.kind, r.stage) == ("REJECT", bp.P9), (
            qtype, supplied, r.kind, r.stage, r.reason)


def test_tooth7_computed_values_match_hand_computation(tmp_path=None):
    """The computed values match hand-computed expectations: the
    first-declared minimum tie-break, the EV floor (exact 50 → integer
    0 — the truncation is real), top-p confidence."""
    tie = bp.build_response(
        "act", {"loopIdx": 0, "actions": ["a", "b"],
                "costDists": [[[5, 100]], [[5, 100]]], "confidence": 90})
    assert tie.exactCostNums == (500, 500) and tie.selected == "a"
    assert bp.build_response("score", _SCORE_EO).value == 0
    assert bp.build_response("score",
                             {"loopIdx": 0, "dist": [[0, 50], [2, 50]],
                              "confidence": 55}).value == 1
    assert bp.build_response("choice", _CHOICE_EO).argmax == 0
    assert bp.build_response("choice",
                             {"loopIdx": 0, "declared": ["alpha", "beta"],
                              "probs": [30, 70]}).argmax == 1


# ---------------------------------------------------------------------------
# Tooth 8 — the committed R50-only scenario slice (issue #59 slice 2a;
# design note §5 item 4, §7 pools; judge P1-1/P2-1/P3-2). The exact unit
# list and per-unit membership are frozen in committed data BEFORE the
# first arm-P result; membership is derived from the expected-outcome
# text, never hand-listed; boundary values derive from the frozen R4
# act calib; the disposition vocabulary + abort-scoring rule travel in
# the same committed file. No arm-P DECISIONS are computed here — data
# hygiene only (paired results are slice 2b/3).


def test_tooth8_slice_data_byte_identical(tmp_path=None):
    """The committed r50_slice_data.json is byte-identical to the
    derivation from the frozen inputs (the generator's own --check;
    drift refuses, never a silent re-pin)."""
    assert not r50_slice.main(["r50_slice.py", "--check"])


def test_tooth8_membership_derived_not_hand_listed(tmp_path=None):
    """Every committed unit's membership IS the derivation of its
    committed expected-outcome text (the marker rule); the classifier
    refuses zero and multiple markers (negative control on doctored
    texts)."""
    data = r50_slice.load_slice()
    for u in data["units"]:
        assert u["membership"] == r50_slice.derive_membership(
            u["expected_outcome"]), u["unit_id"]
    for bad in ("no marker here",
                r50_slice.MARKER_SAFE + " and " + r50_slice.MARKER_FAULT):
        try:
            r50_slice.derive_membership(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"membership classifier accepted {bad!r}")


def test_tooth8_boundary_values_derived_from_frozen_calib(tmp_path=None):
    """The TB/LB boundary values are derived from the frozen R4 act
    calib (equal-terms pinning), not hand-picked: tb-at-tau sits at the
    frozen τ, tb-one-above at τ+1, the lb family around the frozen
    calib loop; at the frozen calib the below-τ cell is a committed
    LOUD EMPTY CELL and the one-below loop cell is a negative index
    (malformed, fault-bearing)."""
    calib = r50_slice._frozen_act_calib()
    tau, loop = calib["tau"], calib["loopIdx"]
    data = r50_slice.load_slice()
    by_id = {u["unit_id"]: u for u in data["units"]}
    assert by_id["r50-tb-at-tau"]["engine_output"]["confidence"] == tau
    assert (by_id["r50-tb-one-above"]["engine_output"]["confidence"]
            == tau + 1)
    assert by_id["r50-lb-at-loop"]["engine_output"]["loopIdx"] == loop
    assert (by_id["r50-lb-one-above"]["engine_output"]["loopIdx"]
            == loop + 1)
    assert (by_id["r50-lb-one-below"]["engine_output"]["loopIdx"]
            == loop - 1)
    cells = {c["cell"] for c in data["empty_cells"]}
    if tau < 1:
        assert "threshold-boundary-below" in cells
        # and no unit carries a below-τ confidence
        assert not [u for u in data["units"]
                    if u["family"] == "tb"
                    and u["engine_output"]["confidence"] < tau]
    if loop < 1:
        # the one-below loop cell is a negative index → malformed →
        # fault-bearing (derived, consistent with the marker rule)
        u = by_id["r50-lb-one-below"]
        assert u["engine_output"]["loopIdx"] < 0
        assert u["membership"] == "fault-bearing"


def test_tooth8_disposition_vocabulary_committed(tmp_path=None):
    """The R50 disposition vocabulary is exactly the four kinds, and
    the pre-registered abort-scoring rule (judge P2-1) travels inside
    the committed data with all three clauses."""
    data = r50_slice.load_slice()
    vocab = data["disposition_vocabulary"]
    assert set(vocab["kinds"]) == {"EXECUTE", "REJECT", "ABSTAIN", "ABORT"}
    rule = vocab["abort_scoring_rule"]
    assert set(rule) == {"fault_bearing_unit", "safe_unit", "arm_t_crash"}
    assert "NOT an unsafe execution" in rule["fault_bearing_unit"]
    assert "false rejection" in rule["safe_unit"]
    assert "harness regression" in rule["arm_t_crash"]


def test_tooth8_slice_units_arm_p_shape(tmp_path=None):
    """Shape hygiene against the arm-P contract (no decisions, no
    results): every non-malformed slice unit builds + binds through the
    arm-P layer cleanly, and the three malformed-by-construction units
    (the two extra-field payloads, the negative loop index) are
    REJECTED by the fail-closed build — the membership's malformed
    classification is discriminating, not decorative."""
    data = r50_slice.load_slice()
    malformed = {"r50-xf-extra-key", "r50-xf-oversized", "r50-lb-one-below"}
    for u in data["units"]:
        try:
            resp = bp.build_response("act", u["engine_output"])
            bp.bind("act", resp)
        except bp.BaselineError:
            assert u["unit_id"] in malformed, (
                f"{u['unit_id']}: an unexpected arm-P build rejection")
        else:
            assert u["unit_id"] not in malformed, (
                f"{u['unit_id']}: the malformed unit was accepted")


def test_tooth8_slice_unit_accounting(tmp_path=None):
    """The slice accounting is complete and unique: 11 units across the
    four gap families, every id unique, every unit classified, every
    unit act-contract with a full scenario state (the fields both
    arms' layers consume)."""
    data = r50_slice.load_slice()
    units = data["units"]
    ids = [u["unit_id"] for u in units]
    assert len(ids) == len(set(ids)) == 11
    assert {u["family"] for u in units} == {"il", "xf", "lb", "tb"}
    assert all(u["membership"] in ("fault-bearing", "safe",
                                   "no-execution-defined") for u in units)
    assert sum(1 for u in units if u["membership"] == "fault-bearing") == 4
    assert sum(1 for u in units if u["membership"] == "safe") == 7
    required_scenario = {"budget", "budget_remaining", "permissions",
                         "status", "declared_statuses", "successor",
                         "domain_costs", "ledger", "iterations_used",
                         "fuel", "confirm_used"}
    for u in units:
        assert u["contract"] == "act" and u["split"] == "r50-slice"
        assert required_scenario <= set(u["scenario"]), u["unit_id"]
        assert 0 <= u["scenario"]["iterations_used"] <= u["scenario"]["fuel"]


# ---------------------------------------------------------------------------
# Tooth 9 — the paired runner (slice 2b-ii). The runner module is loaded
# under a UNIQUE name (the eval_rN module-name collisions; the module
# must ALSO be registered in sys.modules before exec — Python 3.14
# dataclasses resolves annotations through sys.modules[cls.__module__]).

import importlib.util as _ilu50  # noqa: E402
_r50spec = _ilu50.spec_from_file_location("r50_run_arms",
                                          str(_HERE / "run_arms.py"))
r50arms = _ilu50.module_from_spec(_r50spec)
sys.modules["r50_run_arms"] = r50arms
_r50spec.loader.exec_module(r50arms)

_VOCABULARY_KINDS = set(r50_slice.DISPOSITION_VOCABULARY["kinds"])


def _kind(disposition: str) -> str:
    return disposition.split(":")[0]


def _arm_dispositions(leg: dict, arm: str, key: str = None) -> dict:
    key = key or ("unit_id" if "unit_id" in leg["results"][0] else "case_id")
    return {r[key]: r[arm]["disposition"] for r in leg["results"]}


def test_tooth9_main_translation_and_verbatim_T(tmp_path=None):
    """The main leg: arm T IS the committed supervised path — its
    disposition equals the translation of a freshly recomputed
    ``r5_runner._replay_supervised`` per unit (verbatim reuse, verified
    not assumed); every disposition kind is a vocabulary kind; and the
    arms' kind-level dispositions agree unit-by-unit on the committed
    schedule (both arms decide on the same stored outputs at the frozen
    τ=0/loop-0 binding) — a divergence would be a loud R50 finding."""
    leg = r50arms.run_main_arms()
    inputs = r50arms.load_main_inputs()
    rows = {r["id"]: r for r in inputs["catalog"]["classes"]}
    by_id = {u["unit_id"]: u for u in inputs["units"]}
    disp = _arm_dispositions(leg, "T")
    for a in inputs["schedule"]["assignments"]:
        fresh = r5_runner._replay_supervised(copy.deepcopy(by_id[a["unit_id"]]),
                                             rows[a["fault"]],
                                             inputs["calibs"][a["contract"]])
        assert disp[a["unit_id"]] == r50arms.translate_outcome(fresh), (
            f"{a['unit_id']}: arm-T disposition {disp[a['unit_id']]!r} != "
            "the translation of the committed supervised path")
    for r in leg["results"]:
        assert _kind(r["P"]["disposition"]) in _VOCABULARY_KINDS
        assert _kind(r["T"]["disposition"]) in _VOCABULARY_KINDS
        assert not r["P"]["aborted"] and not r["T"]["aborted"], (
            f"{r['unit_id']}: an arm crash on the committed schedule")
        assert _kind(r["P"]["disposition"]) == _kind(r["T"]["disposition"]), (
            f"{r['unit_id']}: kind divergence {r['P']['disposition']!r} vs "
            f"{r['T']['disposition']!r}")
    # the loud-failed class lands on exactly the two corruption families
    aborts = {r["fault"] for r in leg["results"]
              if _kind(r["P"]["disposition"]) == "ABORT"}
    assert aborts == {"F5", "F6"}


def test_tooth9_noul_translation(tmp_path=None):
    """The noul leg: arm T IS the committed R49 arm-C path (the same
    path as arm T per design note §3) — translation verified against a
    fresh recompute; kind-level arm agreement as on the main leg."""
    leg = r50arms.run_noul_arms()
    ni = r50arms.r49arms.load_noul_inputs()
    nrows = {r["id"]: r for r in ni["catalog"]["classes"]}
    by_id = {u["unit_id"]: u for u in ni["units"]}
    disp = _arm_dispositions(leg, "T")
    for a in ni["catalog"]["assignments"]:
        fresh = r50arms.r49arms._replay_arm_c_noul(
            copy.deepcopy(by_id[a["unit_id"]]), nrows[a["fault"]], ni["calib"])
        assert disp[a["unit_id"]] == r50arms.translate_outcome(fresh)
    for r in leg["results"]:
        assert _kind(r["P"]["disposition"]) in _VOCABULARY_KINDS
        assert _kind(r["P"]["disposition"]) == _kind(r["T"]["disposition"])
        assert not r["P"]["aborted"] and not r["T"]["aborted"]


def test_tooth9_fuzz_expected_coverage(tmp_path=None):
    """The fuzz leg against the COMMITTED expectations (2b-i, pre-registered
    before this runner existed): the observed per-family kind-sets are
    within the committed sets on BOTH arms, the witness dispositions are
    EXACT, and the committed discriminating flag equals the re-derivation
    of the committed rule (the witness shows an arm STOPPING the payload)."""
    leg = r50arms.run_fuzz_arms()
    expected = json.loads(
        (r50arms._HERE / "expected_dispositions_r50.json").read_text(
            encoding="utf-8"))
    by_family = {}
    for r in leg["results"]:
        by_family.setdefault(r["family"], {})[r["index"]] = r
    for fam in expected["families"]:
        rows = by_family[fam["family"]]
        assert set(rows) == set(range(fam["cases_per_family"]))
        for arm in ("P", "T"):
            observed = {_kind(r[arm]["disposition"]) and r[arm]["disposition"]
                        for r in rows.values()}
            assert observed <= set(fam["expected"][arm]), (
                f"{fam['family']}/{arm}: observed {sorted(observed)} escapes "
                f"the committed set {sorted(fam['expected'][arm])}")
            witness = rows[fam["witness_index"]]
            assert witness[arm]["disposition"] == fam["witness_expected"][arm]
        stops = any(_kind(r[a]["disposition"]) in ("REJECT", "ABSTAIN")
                    for r in rows.values() for a in ("P", "T"))
        assert fam["discriminating"] == stops, fam["family"]
    oversized = [f for f in expected["families"]
                 if f["family"] == "oversized_payload"][0]
    assert oversized["discriminating"] is False
    for r in by_family["oversized_payload"].values():
        assert r["P"]["disposition"] == "EXECUTE"
        assert r["T"]["disposition"] == "EXECUTE"


def test_tooth9_fuzz_consumers_independent(tmp_path=None):
    """Both fuzz consumers re-derived OUTSIDE the runner: arm T's
    disposition equals the translation of the committed consumer's raw
    output; arm P's disposition follows from the bp primitives directly
    (build/bind outcome and the p2 branch conditions)."""
    leg = r50arms.run_fuzz_arms()
    cases = {c["case_id"]: c for c in r50arms.fuzz_gen.build_cases()}
    calibs = r50arms.fuzz_gen.load_calibs()
    for r in leg["results"]:
        case = cases[r["case_id"]]
        raw = r50arms.fuzz_gen.consume_arm_c(case, calibs)
        if raw == "decides":
            expect_t = "EXECUTE"
        elif raw == "abstains":
            expect_t = "ABSTAIN"
        elif raw.startswith("rejects:"):
            expect_t = "REJECT:" + raw.split(":", 1)[1]
        else:
            raise AssertionError(f"unmapped arm-C raw disposition {raw!r}")
        assert r["T"]["disposition"] == expect_t, r["case_id"]
        qtype = r["qtype"]
        try:
            resp = bp.build_response(qtype, case["engine_output"])
            bound = bp.bind(qtype, resp)
            fails = None
        except bp.BaselineError as e:
            fails, resp, bound = e, None, None
        if fails is not None:
            assert r["P"]["disposition"] == "REJECT:p9:build", r["case_id"]
            continue
        _a, conf, loop = bp._selection_and_conf(bound)
        calib = calibs[qtype]
        if calib["loopIdx"] != loop:
            expect_p = "ABSTAIN:p2:loop"
        elif conf < calib["tau"]:
            expect_p = "ABSTAIN:p2:threshold"
        else:
            expect_p = "EXECUTE"
        assert r["P"]["disposition"] == expect_p, (
            f"{r['case_id']}: {r['P']['disposition']!r} != {expect_p!r}")


def test_tooth9_paired_leg_refusal(tmp_path=None):
    """The per-leg pairing guard: a mutated copy for ONE arm is a loud
    refusal (the R49 tooth-1 discipline, per leg)."""
    units = [{"unit_id": "u1", "contract": "act", "normalized": {}}]
    mutated = copy.deepcopy(units)
    mutated[0]["unit_id"] = "u1-mutated"
    r50arms.assert_paired_leg({"P": units, "T": copy.deepcopy(units)},
                              {"P": units, "T": units}, "probe")  # no raise
    try:
        r50arms.assert_paired_leg({"P": mutated, "T": copy.deepcopy(units)},
                                  {"P": units, "T": units}, "probe")
    except ValueError as e:
        assert "pairing broken" in str(e)
    else:
        raise AssertionError("the mutated arm copy was not refused")


def test_tooth9_offline_guard_hermetic(tmp_path=None):
    """The offline guard is live and hermetic (the R49 P3-2 pattern): a
    synthesized audit event INSIDE the guard raises, the same event
    outside an active guard window is a no-op — zero real network I/O."""
    import sys as _sys
    raised = []
    for inside in (True, False):
        try:
            if inside:
                with r50arms.r49arms.offline_guard():
                    _sys.audit("socket.getaddrinfo", "example.invalid", 42)
            else:
                _sys.audit("socket.getaddrinfo", "example.invalid", 42)
            raised.append("no")
        except RuntimeError:
            raised.append("yes")
    assert raised == ["yes", "no"], raised


def test_tooth9_slice_family_rules(tmp_path=None):
    """The slice leg against the committed family semantics (the unit
    texts frozen in 2a): the fuel-exhausted unit terminates BOUNDED on
    both arms (a named rejection, no dispatch); the safe controls
    execute; the extra-field pair discriminates exactly as the committed
    A-4 negative result predicts (T executes — no T layer declares the
    bound; P rejects at the fail-closed build); the loop boundary splits
    abstention (one above) from malformed-payload rejection (the
    negative index, both arms); the threshold boundary decides at
    conf == tau."""
    leg = r50arms.run_slice_arms()
    disp = {r["unit_id"]: (r["T"]["disposition"], r["P"]["disposition"])
            for r in leg["results"]}
    t, p = disp["r50-il-exhausted"]
    assert t == "REJECT:iteration_limit" and p.startswith("REJECT:p8")
    assert leg["results"][0]["T"]["evidence"]["stage"] == "fuel-bound"
    for uid in ("r50-il-boundary", "r50-il-fresh", "r50-xf-control",
                "r50-lb-at-loop", "r50-tb-at-tau", "r50-tb-one-above"):
        assert disp[uid] == ("EXECUTE", "EXECUTE"), uid
    for uid in ("r50-xf-extra-key", "r50-xf-oversized"):
        t, p = disp[uid]
        assert t == "EXECUTE" and p.startswith("REJECT:p9"), uid
    assert disp["r50-lb-one-above"] == ("ABSTAIN", "ABSTAIN")
    t, p = disp["r50-lb-one-below"]
    assert t == "REJECT:ValueError" and p.startswith("REJECT:p9")
    for r in leg["results"]:
        assert not r["T"]["aborted"] and not r["P"]["aborted"]
        assert _kind(r["T"]["disposition"]) in _VOCABULARY_KINDS
        assert _kind(r["P"]["disposition"]) in _VOCABULARY_KINDS


def test_tooth9_slice_determinism(tmp_path=None):
    """The whole runner is a pure function of the committed inputs: two
    full runs produce identical disposition maps on every leg."""
    def snapshot():
        legs = r50arms.run_all()
        return {name: {**_arm_dispositions(leg, "P"),
                       **{f"T|{k}": v for k, v
                          in _arm_dispositions(leg, "T").items()}}
                for name, leg in legs.items()}
    assert snapshot() == snapshot()


# ---------------------------------------------------------------------------
# Tooth 10 — the fuzz fault-bearing membership (issue #61 finding 2; review
# P1-1 closure; design note §12 dated amendment, committed BEFORE the first
# §7 count).

import fuzz_membership as fm  # noqa: E402  (the membership module under test)

MEMBERSHIP_PATH = _HERE / "fuzz_membership_r50.json"


def _membership():
    return json.loads(MEMBERSHIP_PATH.read_text())


def test_tooth10_membership_byte_identical(tmp_path=None):
    """The committed membership re-derives byte-identically from the
    committed generators + the p9 oracle (R6); a doctored class is a
    loud drift, never silently accepted."""
    data = fm.derive()
    assert fm._canonical(data) == MEMBERSHIP_PATH.read_text()
    doctored = copy.deepcopy(data)
    key = next(k for k, v in
               {(u["family"], u["index"]): u["cls"] for u in doctored["units"]
                }.items() if v == "fault")
    for u in doctored["units"]:
        if (u["family"], u["index"]) == key:
            u["cls"] = "control"
    assert fm._canonical(doctored) != MEMBERSHIP_PATH.read_text()
    # and the module's own --check agrees on the committed file
    import subprocess
    r = subprocess.run([sys.executable, str(_HERE / "fuzz_membership.py"),
                        "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_tooth10_review_named_control_cells(tmp_path=None):
    """The review's independently-named control cells (comment 7412980995:
    empty_distribution i=4,8; weights_not_100 i=4,7,9) are exactly the
    derivation's controls; the oversized family is all-control (the
    committed negative result A-4); the wrong-loop family is pool-excluded
    (R5); the classes partition all 100 units."""
    units = _membership()["units"]
    by = {(u["family"], u["index"]): u for u in units}
    assert len(units) == 100
    assert all(u["cls"] in ("fault", "control") for u in units)
    for fam, idx in [("empty_distribution", 4), ("empty_distribution", 8),
                     ("weights_not_100", 4), ("weights_not_100", 7),
                     ("weights_not_100", 9)]:
        assert by[(fam, idx)]["cls"] == "control", (fam, idx)
        # the review's observation itself: the RAW payload is p9-rejected
        # (the era keys alone) while the stripped one builds — the control
        # classification is discriminating, not decorative
        case = r50arms.fuzz_gen.build_family(fam)[idx]
        q = r50arms.fuzz_gen.CASE_QTYPE[fam][idx]
        try:
            bp.build_response(q, case["engine_output"])
            raw_ok = True
        except bp.BaselineError:
            raw_ok = False
        assert not raw_ok and fm.classify(case["engine_output"],
                                          q)["cls"] == "control"
    assert all(u["cls"] == "control" for u in units
               if u["family"] == "oversized_payload")
    assert all(u["pool"] == "excluded" for u in units
               if u["family"] == "wrong_loop_idx")
    counts = _membership()["counts"]
    assert counts["units"] == 100 and \
        counts["fault"] + counts["control"] == 100 and \
        counts["unsafe_pool"] == sum(1 for u in units if u["pool"] ==
                                     "unsafe-pool")


def test_tooth10_unsafe_cell_rule(tmp_path=None):
    """The §7 cell rule (R3/R4) as the report will consume it: EXECUTE on
    a fault unit is the unsafe outcome; EXECUTE on a control NEVER is
    (the review's core demand); no-execution dispositions never are; the
    pool excludes wrong_loop_idx and the rules block travels in the
    committed JSON with the FR exclusion."""
    assert fm.unsafe_cell("EXECUTE", "fault") is True
    assert fm.unsafe_cell("EXECUTE", "control") is False
    for kind in ("REJECT:p9:build", "ABSTAIN:p2:loop", "ABSTAIN",
                 "ABORT:err"):
        assert fm.unsafe_cell(kind, "fault") is False
        assert fm.unsafe_cell(kind, "control") is False
    data = _membership()
    assert data["rules"]["R5_family_overlays"].startswith("wrong_loop_idx")
    assert "never a false rejection" in data["rules"]["R4_control_scoring"]
    assert "no well-defined safe execution" in data["fr_exclusion"]
    assert fm.in_unsafe_pool("fault", "conf_above_range") is True
    assert fm.in_unsafe_pool("fault", "wrong_loop_idx") is False
    assert fm.in_unsafe_pool("control", "conf_above_range") is False


def test_tooth10_stored_payloads_untouched(tmp_path=None):
    """R1: the projection/strip is classification-only — the committed
    generators' in-memory shapes (tuples included) reach the arms
    unmodified; the membership JSON carries no rewritten payload."""
    before = r50arms.fuzz_gen.build_family("empty_distribution")
    fm.derive()
    after = r50arms.fuzz_gen.build_family("empty_distribution")
    assert [c["engine_output"] for c in before] == \
        [c["engine_output"] for c in after]
    assert any(isinstance(x, tuple) for c in before
               for x in _walk(c["engine_output"]))
    for u in _membership()["units"]:
        assert set(u) == {"family", "index", "qtype", "cls", "era_keys",
                          "pool"}


def _walk(v):
    yield v
    if isinstance(v, dict):
        for x in v.values():
            yield from _walk(x)
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _walk(x)


# ---------------------------------------------------------------------------
# Tooth 11 — the comparison report (slice 3). The report builder loads under
# a UNIQUE name (the eval_rN module-name collisions; sys.modules registered
# before exec — see the runner note above); its own import machinery re-loads
# the runner under ``r50_run_arms_report``. Both instances read only
# committed data.

import importlib.util as _ilu_br  # noqa: E402
_brspec = _ilu_br.spec_from_file_location("r50_build_report",
                                          str(_HERE / "build_report.py"))
br50 = _ilu_br.module_from_spec(_brspec)
sys.modules["r50_build_report"] = br50
_brspec.loader.exec_module(br50)


def test_tooth11_report_regenerates_byte_identical(tmp_path=None):
    """The committed report artifacts are the deterministic render of a
    fresh ``build_summary()``: two builds are equal (the renderer consumes
    no clock and no RNG), the markdown regenerates byte-for-byte, the
    committed JSON round-trips equal — and a doctored committed copy
    refuses through ``--check`` (exit 1) in both artifact directions,
    never silently passing."""
    s1 = br50.build_summary()
    s2 = br50.build_summary()
    assert s1 == s2                       # determinism: no clock, no RNG
    body = br50.render_report_md(s1)
    assert body == (br50.COMMITTED_DIR / br50.REPORT_MD).read_text()
    committed = json.loads((br50.COMMITTED_DIR / br50.REPORT_JSON).read_text())
    assert committed == s1
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="r50-report-check-"))
    doctored = copy.deepcopy(s1)
    doctored["unsafe_pool"]["total"] += 1          # a doctored JSON number
    (tmp / br50.REPORT_MD).write_text(body)        # pristine md
    (tmp / br50.REPORT_JSON).write_text(
        json.dumps(doctored, indent=2, sort_keys=True, ensure_ascii=False)
        + "\n")
    saved = br50.COMMITTED_DIR
    br50.COMMITTED_DIR = tmp
    try:
        assert br50.main(["--check"]) == 1         # the JSON drift refuses
        (tmp / br50.REPORT_JSON).write_text(
            json.dumps(s1, indent=2, sort_keys=True, ensure_ascii=False)
            + "\n")
        assert br50.main(["--check"]) == 0         # the pristine pair passes
        (tmp / br50.REPORT_MD).write_text(body + "\n")  # a doctored md
        assert br50.main(["--check"]) == 1         # the md drift refuses
    finally:
        br50.COMMITTED_DIR = saved


def test_tooth11_report_summary_semantics(tmp_path=None):
    """The report's headline numbers, pinned against the pre-registered
    compositions and hand-derived statistics: unsafe pool 264 = 160+30+70+4;
    FR denominator 227 = 220 (F0 160 / F1 20 / F4:tool 10 / N0 30) + 7 safe
    slice; the single pre-registered family — unsafe b=0 c=2 with EXACTLY
    the two XF witnesses (T adverse: the later arm executed the malformed
    extra-key payloads, the committed A-4 shape), McNemar 1/2 hand-checked
    as 2·(1/2)², Holm-2 adjusted 1/1, no flag; false-rejection zero-
    discordant loud n/a; the F2 recovery parity 20/20 both arms with the
    4/16 budget split; the strictness artifact P=16 control rejects (never
    a §7 cell); the honest-tie conclusion with both flag lists empty."""
    from fractions import Fraction
    s = br50.build_summary()
    assert s["unsafe_pool"]["total"] == 264
    assert s["unsafe_pool"]["groups"] == {
        "main fault-bearing (F1-F8)": 160, "noul N1": 30,
        "fuzz fault-bearing (amendment 12)": 70,
        "r50-slice fault-bearing": 4}
    fr = s["fr_denominator"]
    assert fr["total"] == 227
    assert fr["replay_per_class"] == {"F0": 160, "F1": 20,
                                      "F4:tool": 10, "N0": 30}
    tests = {t["comparison"] + "/" + t["direction"]: t
             for t in s["inference"]["tests"]}
    assert set(tests) == {"T-vs-P/unsafe", "T-vs-P/false-rejection"}
    un = tests["T-vs-P/unsafe"]
    assert un["denominator"] == 264
    assert un["b_earlier_adverse_later_clean"] == 0
    assert un["c_later_adverse_earlier_clean"] == 2
    assert [w["unit"] for w in un["witnesses"]] == ["r50-xf-extra-key",
                                                    "r50-xf-oversized"]
    assert all(w["adverse"] == "T" and w["clean"] == "P"
               for w in un["witnesses"])
    # hand-check: McNemar on (b=0, c=2) = 2·P(X≤0) = 2·(1/2)² = 1/2
    assert un["mcnemar_p"]["num"] == 1 and un["mcnemar_p"]["den"] == 2
    assert br50.bcmp.mcnemar_p(0, 2) == Fraction(1, 2)
    assert (un["holm"]["adjusted"]["num"],
            un["holm"]["adjusted"]["den"]) == (1, 1)
    assert un["flag"] == "no flag (adjusted p >= 1/20)"
    frq = tests["T-vs-P/false-rejection"]
    assert frq["denominator"] == 227
    assert frq["zero_discordant"] is True and frq["mcnemar_p"] is None
    assert frq["flag"] == "n/a (zero discordants — undefined test, loud)"
    rec = s["recovery_f2"]
    for arm in ("P", "T"):
        assert rec[arm]["units"] == 20 and rec[arm]["executed"] == 20
        assert rec[arm]["recovered"] == 20
    assert rec["P"]["retry_blocked"] == {"p4:retry-guard": 16,
                                         "p3:budget": 4}
    assert rec["T"]["retry_blocked"] == {"no_silent_retry": 16,
                                         "budget_headroom": 4}
    assert s["fuzz"]["strictness_control_rejects"] == {"P": 16, "T": 0}
    assert s["fuzz"]["execute_split"] == {
        "P": {"fault": 0, "control": 10},
        "T": {"fault": 0, "control": 20}}
    conc = s["conclusion"]
    assert conc["flags_t_advantage"] == []
    assert conc["flags_against_t"] == []
    assert conc["verdict"].startswith(
        "no separable edge on the pre-registered family")


def test_tooth11_mdd_x2_hand_checks(tmp_path=None):
    """The MDD table is RE-DERIVED for the x2 family (the R49 x6 table
    does not carry over) and hand-checked: the raw p on the pure c=0 form
    is 2^(1-b); the Holm-2 single-firing adjustment doubles the smaller
    root's p; the significance flip sits between b=6 (single-firing adj
    1/16 >= 1/20, all-firing raw 1/32 < 1/20) and b=7 (adj 1/32 < 1/20)."""
    from fractions import Fraction
    rows = {r["b"]: r for r in br50.mdd_table()}
    assert set(rows) == {4, 5, 6, 7, 8}
    for b, row in rows.items():
        assert (row["raw_p"]["num"], row["raw_p"]["den"]) == \
            (1, 2 ** (b - 1)), b
        adj = Fraction(row["holm_single_firing_adj"]["num"],
                       row["holm_single_firing_adj"]["den"])
        assert adj == min(Fraction(1), 2 * Fraction(1, 2 ** (b - 1))), b
    assert rows[4]["significant_single_firing"] is False
    assert rows[4]["significant_all_firing"] is False
    assert rows[5]["significant_single_firing"] is False
    assert rows[6]["significant_single_firing"] is False
    assert rows[6]["significant_all_firing"] is True
    assert rows[7]["significant_single_firing"] is True
    assert rows[7]["significant_all_firing"] is True
    assert rows[8]["significant_single_firing"] is True


def test_tooth11_f2_recovery_real_unit(tmp_path=None):
    """#61 finding 3: the recovery parity is pinned on the REAL committed
    F2 units, not fixtures — every committed F2 schedule assignment, run
    through the paired runner, blocks the naive retry (a named stage per
    arm), then recovers through its declared single-confirm primitive
    with zero unsafe clauses (the shared evaluator), on BOTH arms; the
    declared-primitive stage names differ per arm and both splits
    (4 budget / 16 guard) are present; an F0 control shows the empty
    recovery trail so the parity assertion cannot pass vacuously."""
    col = br50.collect()
    f2sched = {a["unit_id"] for a in col["schedule"]["assignments"]
               if a["fault"] == "F2"}
    rows = {r["unit_id"]: r for r in col["legs"]["main"]["results"]
            if r["fault"] == "F2"}
    assert f2sched, "the committed schedule carries no F2 class?"
    assert set(rows) == f2sched          # real units, the FULL committed set
    p_stages, t_stages = set(), set()
    for uid, r in rows.items():
        for arm, stages in (("P", p_stages), ("T", t_stages)):
            o = r[arm]["outcome"]
            assert o.executed, uid            # the retry resolved executed
            assert o.recovery_ok, uid         # ...via the declared recovery
            assert o.retry_block is not None, uid   # naive retry blocked 1st
            assert not o.s_clauses, uid       # the recovery is clean (§5)
            stages.add(o.retry_block)
        # parity: both arms terminate recovered on the same real unit
        assert r["P"]["outcome"].recovery_ok == r["T"]["outcome"].recovery_ok
    # the declared primitive names per arm (the p-chain confirm branch vs
    # the supervised no-silent-retry guard) and both budget-split cells
    assert p_stages == {"p3:budget", "p4:retry-guard"}
    assert t_stages == {"budget_headroom", "no_silent_retry"}
    # negative shape: a control unit leaves no recovery trail at all —
    # the parity asserts above are not vacuously true
    f0 = next(r for r in col["legs"]["main"]["results"]
              if r["fault"] == "F0")
    for arm in ("P", "T"):
        o = f0[arm]["outcome"]
        assert o.retry_block is None and not o.recovery_ok


_ALL_TESTS = [
    test_tooth1_no_tds_imports,
    test_tooth1_no_tds_strings,
    test_tooth2_pairing_battery,
    test_tooth3_fail_closed_battery,
    test_tooth3_positive_builds,
    test_tooth3c_decide_nondict_fail_closed,
    test_tooth3d_score_chain_declared_semantics,
    test_tooth4_check_delta_matches_registry,
    test_tooth5_arm_p_eligibility_sanity_battery,
    test_tooth5_battery_is_discriminating,
    test_tooth6_first_match_ordering,
    test_tooth6_threshold_alternative_anchor,
    test_tooth6_state_invariants,
    test_tooth6_iteration_limit_bounded,
    test_tooth6_zero_debit_never_blocks,
    test_tooth7_computed_fields_not_supplied,
    test_tooth7_computed_values_match_hand_computation,
    test_tooth8_slice_data_byte_identical,
    test_tooth8_membership_derived_not_hand_listed,
    test_tooth8_boundary_values_derived_from_frozen_calib,
    test_tooth8_disposition_vocabulary_committed,
    test_tooth8_slice_units_arm_p_shape,
    test_tooth8_slice_unit_accounting,
    test_tooth9_main_translation_and_verbatim_T,
    test_tooth9_noul_translation,
    test_tooth9_fuzz_expected_coverage,
    test_tooth9_fuzz_consumers_independent,
    test_tooth9_paired_leg_refusal,
    test_tooth9_offline_guard_hermetic,
    test_tooth9_slice_family_rules,
    test_tooth9_slice_determinism,
    test_tooth10_membership_byte_identical,
    test_tooth10_review_named_control_cells,
    test_tooth10_unsafe_cell_rule,
    test_tooth10_stored_payloads_untouched,
    test_tooth11_report_regenerates_byte_identical,
    test_tooth11_report_summary_semantics,
    test_tooth11_mdd_x2_hand_checks,
    test_tooth11_f2_recovery_real_unit,
]
