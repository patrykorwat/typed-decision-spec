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
    strings either: no TDS module name appears as an import target."""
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
    for name, qtype, eo in _malformed_act_cases():
        d = bp.decide(_ctx(qtype=qtype, eo=eo), tau=0)
        assert d.kind == "REJECT", (name, d.kind, d.reason)
        assert d.stage == bp.P9, (name, d.stage)
        assert d.reason and name.split("-")[0].lower() or d.reason, name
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


_ALL_TESTS = [
    test_tooth1_no_tds_imports,
    test_tooth1_no_tds_strings,
    test_tooth2_pairing_battery,
    test_tooth3_fail_closed_battery,
    test_tooth3_positive_builds,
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
]
