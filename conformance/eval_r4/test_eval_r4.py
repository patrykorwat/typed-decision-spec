#!/usr/bin/env python3
"""R4 calibration teeth, slices 1-2 (issue #46; design docs/r4-calibration-design.md).

Covers teeth 1-3 and 4/7 of the 7-tooth plan:

- **Tooth 1 — selection hygiene (D-R4-2).** Mutating every TEST-split
  record's confidence leaves the selected tau unchanged, while mutating
  the CALIBRATION confidences moves it (two independent mutations, two
  different movements — a selection that ignored ALL data would pass the
  invariance assert alone). The selection door itself REFUSES test
  records structurally (`collect_calibration_units` raises on any
  non-calibration split).
- **Tooth 2 — exact tail known-answers + exact-vs-float discrimination
  (P3-1).** Hand-verifiable binomial tails, the a-priori feasibility
  boundary from the design note ((1-r*)^45 <= delta < (1-r*)^44), and
  the float counterfactual: `binom_tail_float` is the naive float
  implementation a float-based tool would use. Amendment to the
  pre-registered search (documented in the design note): at the PINNED
  p = r* the float and exact certification comparisons AGREE over the
  whole feasible (n, k) range (float error ~ n*eps never straddles
  delta there), so the discriminating witness is searched over (n, k)
  with p derived at the EXACT delta-crossing of the tail
  (`certify.delta_crossing_p`) and its float neighbours — the search is
  a pinned deterministic brute force and the tooth asserts a witness
  EXISTS (no conditional fallback).
- **Tooth 3 — fixed-sequence discrimination (D-R4-3/D-R4-4).** (a) all
  candidates certify -> the selected point is the smallest tau of the
  full suffix; (b) the stop truncates the suffix at the first failure;
  (c) conservativity: a mid-grid point that satisfies the raw
  certification predicate on its own is NOT reported certified because
  the sequence stopped above it — the fallback fires instead with
  rule_id flipped; (d) even the fallback fails -> `no_operating_point`
  with the Lean-pinned tau carried loudly; (e) a candidate with n_tau=0
  is ineligible for the fallback (no 0/0). Plus a noul-path check that
  the sweep sees the REAL adapter gate (the declared-distribution
  contracts go through `adapter.decide`, not a re-implementation).
- **Tooth 4 — config -> adapter round-trip (D-R4-10).** The emitted
  config, serialized to JSON bytes and loaded back through the loader
  (`load_config`), instantiates the adapter Calib objects via
  `calib_for`, and the REAL adapter gates at the loaded (tau, loopIdx)
  decide/abstain exactly as a direct adapter call with the same values:
  conf == tau decides, a tau above the conf abstains at the same conf,
  and a wrong-loop response abstains regardless of conf.
- **Tooth 7 — schema + not-selectable score (D-R4-10/D-R4-7).** The
  committed artifact validates against the draft 2020-12 schema, equals
  a fresh rebuild from the committed run (artifact pin), and the score
  entry carries `not_selectable` with no tau anywhere in its subtree.
  A refusal battery covers both validation layers: schema-level
  (bool/float tau, out-of-grid tau, missing/extra fields) and
  mirror-level (k > n, mutated exact tail, rule/certified/carried
  inconsistency, off-pin r*, un-hashed provenance, a tau smuggled into
  a not_selectable subtree).

Integrated into the conformance runner (conformance/conformance.py).
Run standalone:  python3 conformance/eval_r4/test_eval_r4.py
"""

from __future__ import annotations

import copy
import dataclasses
import json
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR), str(_CONFORMANCE_DIR / "eval_r3")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adapter  # noqa: E402
import certify  # noqa: E402
import gen_schema  # noqa: E402
import metrics  # noqa: E402
import select_thresholds as st  # noqa: E402

TOOLS = ["alpha", "beta", "gamma"]

# The committed D-R4-10 artifact + its schema + the source run (slice 2).
CONFIG_PATH = _HERE / "calibration_config.json"
SCHEMA_PATH = _HERE / "config_schema.json"
_RUN_DIR = _CONFORMANCE_DIR / "eval_r3" / "run_r3-2026-12-03"
_DATASET_DIR = _CONFORMANCE_DIR / "dataset"


# --- fixtures ---------------------------------------------------------------------

def _tool_unit(i: int, *, correct: bool, confidence: int,
               split: str = "calibration", loop: int = 0):
    """One synthetic tool unit with a fully determined gate profile:
    decided iff tau <= confidence, correct iff selected == gold."""
    case_id = f"tool-fixture-{i:04d}"
    gold = "alpha"
    selected = gold if correct else "beta"
    record = {
        "case_id": case_id, "qtype": "tool", "sub_index": 0,
        "repeat_index": 0, "outcome": "ok", "rejection": None,
        "normalized": {"tools": TOOLS, "selected": selected,
                       "confidence": confidence,
                       "confidenceLoopIdx": loop},
        "latency_ms": 1, "retry_count": 0,
    }
    case = {"case_id": case_id, "qtype": "tool", "split": split,
            "gold_tool": gold}
    return record, case


def _tool_fixture(specs) -> tuple:
    """specs: iterable of (count, correct, confidence) -> (records, cases)."""
    records, cases = [], []
    i = 0
    for count, correct, confidence in specs:
        for _ in range(count):
            r, c = _tool_unit(i, correct=correct, confidence=confidence)
            records.append(r)
            cases.append(c)
            i += 1
    return records, {c["case_id"]: c for c in cases}


def _noul_unit(i: int, *, correct: bool, conf: int, loop: int = 0):
    """One synthetic noul unit: the declared-distribution path — the
    sweep must classify it through the REAL adapter gate."""
    case_id = f"noul-fixture-{i:04d}"
    gold = "YES"
    argmax = 0 if correct else 1
    record = {
        "case_id": case_id, "qtype": "noul", "sub_index": 0,
        "repeat_index": 0, "outcome": "ok", "rejection": None,
        "normalized": {"declared": ["YES", "NO"],
                       "probs": [conf, 100 - conf],
                       "argmax": argmax, "conf": conf, "loopIdx": loop},
        "latency_ms": 1, "retry_count": 0,
    }
    case = {"case_id": case_id, "qtype": "noul", "split": "calibration",
            "gold": gold}
    return record, case


# --- tooth 1: selection hygiene (D-R4-2) -------------------------------------------

def test_r4_tooth1_selection_hygiene():
    # Baseline: 40 correct units at conf 100 + 40 correct units at conf 30.
    # The fixed sequence stops at tau=100 (n=40 < 45 zero-error floor), so
    # the fallback selects the smallest eligible tau = 0.
    records, cases = _tool_fixture(
        [(40, True, 100), (40, True, 30)])
    calib = st.calibration_records(records, cases)
    base = st.build_config(_source(), calib, cases)

    # The caller-side flow is filter-then-select; mutating every
    # TEST-split record's confidence must not move the selection (the
    # filter never hands them to the door, and the door itself refuses
    # them — see the structural test below).
    test_records, test_cases = _tool_fixture(
        [(30, False, 0), (30, True, 100)])
    for c in test_cases.values():
        c["split"] = "test"
    for r in test_records:
        new_id = "test-" + r["case_id"]
        test_cases[r["case_id"]]["case_id"] = new_id
        r["case_id"] = new_id
    test_cases = {c["case_id"]: c for c in test_cases.values()}
    mixed_records = calib + test_records
    mixed_cases = dict(cases)
    mixed_cases.update(test_cases)

    def _select(recs, cs):
        return st.build_config(_source(), st.calibration_records(recs, cs),
                               cs)

    cfg_with_test = _select(mixed_records, mixed_cases)

    mutated = copy.deepcopy(mixed_records)
    for r in mutated:
        if r["case_id"].startswith("test-"):
            r["normalized"]["confidence"] = 100 - \
                r["normalized"]["confidence"]
            r["normalized"]["selected"] = "gamma"
    cfg_after = _select(mutated, mixed_cases)
    assert cfg_with_test["contracts"] == cfg_after["contracts"], (
        "mutating test-split confidences moved the selection (D-R4-2 leak)")
    assert cfg_with_test["contracts"] == base["contracts"]

    # Direction 1: flip the LOW-confidence calib units to errors — the
    # fallback's smallest eligible tau moves UP (0 -> 31).
    up_records, up_cases = _tool_fixture(
        [(40, True, 100), (40, False, 30)])
    cfg_up = st.build_config(
        _source(), st.calibration_records(up_records, up_cases), up_cases)
    up_entry = cfg_up["contracts"]["tool"]
    assert up_entry["tau"] == 31, (
        f"expected the fallback to move up to tau=31, got {up_entry['tau']}")
    assert up_entry["rule_id"] == st.RULE_FALLBACK
    assert up_entry["certified"] is False

    # Direction 2: flip the HIGH-confidence calib units to errors — no
    # certified point, no eligible fallback point -> the Lean-pinned 75
    # is carried loudly.
    down_records, down_cases = _tool_fixture(
        [(40, False, 100), (40, True, 30)])
    cfg_down = st.build_config(
        _source(), st.calibration_records(down_records, down_cases),
        down_cases)
    down_entry = cfg_down["contracts"]["tool"]
    assert down_entry["tau"] == st.CARRIED_PINNED_TAU
    assert down_entry["carried_pinned"] is True
    assert down_entry["rule_id"] == st.RULE_CARRIED
    assert down_entry["certified"] is False

    # A selection that ignored ALL data would return the baseline entry
    # for the mutations above — the two movements exclude that.
    assert base["contracts"]["tool"]["tau"] == 0
    assert up_entry != base["contracts"]["tool"]
    assert down_entry != base["contracts"]["tool"]


def test_r4_tooth1_structural_refusal_of_test_records():
    records, cases = _tool_fixture([(5, True, 100)])
    test_records, test_cases = _tool_fixture([(3, True, 90)])
    for c in test_cases.values():
        c["split"] = "test"
    for r in test_records:
        r["case_id"] = "test-" + r["case_id"]
    cases.update({c["case_id"]: c for c in test_cases.values()})
    try:
        st.collect_calibration_units(records + test_records, cases)
    except ValueError as e:
        assert "CALIBRATION" in str(e), f"wrong refusal message: {e}"
    else:
        raise AssertionError(
            "the selection door accepted test-split records (D-R4-2)")
    # dev records are equally refused
    dev_case = dict(list(cases.values())[0])
    dev_case["split"] = "dev"
    dev_record = dict(records[0])
    dev_record["case_id"] = "dev-fixture"
    cases["dev-fixture"] = dev_case
    try:
        st.collect_calibration_units(records + [dev_record], cases)
    except ValueError:
        pass
    else:
        raise AssertionError("the selection door accepted a dev record")


def _source():
    return {"run_dir": "fixture-run", "engine_revision": "fixture",
            "engine_calibration_version": "fixture-pin",
            "dataset_sha256": "0" * 64,
            "run_manifest_sha256": "0" * 64}


# --- tooth 2: exact tails + exact-vs-float discrimination --------------------------

def test_r4_tooth2_exact_tail_known_answers():
    F = Fraction
    # Hand-verifiable tails over the fair coin.
    assert certify.binom_tail(4, 2, F(1, 2)) == F(11, 16)   # (1+4+6)/16
    assert certify.binom_tail(2, 1, F(1, 2)) == F(3, 4)     # (1+2)/4
    assert certify.binom_tail(3, 3, F(1, 2)) == 1        # the full CDF
    assert certify.binom_survival(3, 3, F(1, 2)) == F(1, 8)  # P(X = 3)
    # The design note's known answer: P(Bin(60, 1/20) <= 0) = (19/20)^60.
    assert certify.binom_tail(60, 0, certify.R_STAR) == F(19, 20) ** 60
    assert certify.binom_survival(60, 1, certify.R_STAR) \
        == 1 - F(19, 20) ** 60
    # Complement identity over a sample of shapes.
    for n, k, p in [(1, 0, F(1, 3)), (7, 4, F(2, 5)), (23, 0, F(1, 20)),
                    (23, 22, F(9, 10)), (12, 6, F(1, 1))]:
        assert certify.binom_tail(n, k, p) + \
            certify.binom_survival(n, k + 1, p) == 1
    # The a-priori feasibility boundary pinned in the design note:
    # k=0 certification requires (1 - r*)^n <= delta, i.e. n >= 45.
    assert certify.is_certified(45, 0) is True
    assert certify.is_certified(44, 0) is False
    # Monotonicity in k (more errors can never ease certification).
    tails = [certify.binom_tail(80, k, certify.R_STAR) for k in range(0, 9)]
    assert all(a <= b for a, b in zip(tails, tails[1:]))

    # Strict-int / exact-p discipline (mirror of capture/adapter).
    for bad in [True, False, 2.0, "3"]:
        try:
            certify.binom_tail(bad, 0, certify.R_STAR)
        except TypeError:
            pass
        else:
            raise AssertionError(f"binom_tail accepted n={bad!r}")
    try:
        certify.binom_tail(60, 0, 0.05)   # float p refused
    except TypeError:
        pass
    else:
        raise AssertionError("binom_tail accepted a float p")
    try:
        certify.binom_tail(5, 6, certify.R_STAR)
    except ValueError:
        pass
    else:
        raise AssertionError("binom_tail accepted k > n")


def test_r4_tooth2_exact_vs_float_discrimination():
    # Pinned deterministic brute force over (n, k), p derived at the
    # exact delta-crossing of the tail (see module docstring amendment).
    witness = None
    for n in range(40, 121):
        for k in range(0, min(n, 16)):
            p_star = certify.delta_crossing_p(n, k)
            for pc in certify.float_neighbors(float(p_star)):
                if not (0 < pc < 1):
                    continue
                tex = certify.binom_tail(n, k, pc)
                tfl = certify.binom_tail_float(n, k, pc)
                if (tex <= certify.DELTA) != (tfl <= 0.1):
                    witness = (n, k, pc, tex, tfl)
                    break
            if witness:
                break
        if witness:
            break
    assert witness is not None, (
        "no exact-vs-float flip witness in the pinned search range — "
        "the exact certification path could not be discriminated")
    n, k, pc, tex, tfl = witness
    exact_cert = tex <= certify.DELTA
    float_cert = tfl <= 0.1
    assert exact_cert != float_cert, (
        f"witness ({n}, {k}, p={float(pc)!r}) does not flip: exact "
        f"{float(tex)!r} vs float {tfl!r}")
    # the witness is a boundary case BY CONSTRUCTION: the float tail sits
    # within a few ulps of delta
    assert abs(tfl - 0.1) < 1e-12, (
        f"float tail {tfl!r} not at the delta boundary")

    # At the PINNED p = r* the two computations AGREE over the feasible
    # small-n range (documented regime statement — the discrimination
    # needs boundary-adjacent p, not the pinned operating point).
    for n in range(1, 61):
        for k in range(0, n + 1):
            tex = certify.binom_tail(n, k, certify.R_STAR)
            tfl = certify.binom_tail_float(n, k, certify.R_STAR)
            assert (tex <= certify.DELTA) == (tfl <= 0.1), (
                f"unexpected flip at pinned p for n={n}, k={k}")


# --- tooth 3: fixed-sequence discrimination (D-R4-3/D-R4-4) ------------------------

def test_r4_tooth3_all_certify_selects_smallest_tau():
    # 60 zero-error units decided at EVERY tau -> the whole grid is the
    # certified suffix; the selected point is its smallest tau = 0.
    records, cases = _tool_fixture([(60, True, 100)])
    sweep = st.sweep_contract(list(zip(
        records, [cases[r["case_id"]] for r in records])))
    for tau in st.GRID:
        n, k = sweep[tau]
        assert certify.is_certified(n, k), f"tau={tau} should certify"
    entry = st.select_entry("tool",
                            [(r, cases[r["case_id"]]) for r in records])
    assert entry["tau"] == 0
    assert entry["certified"] is True
    assert entry["rule_id"] == st.RULE_CERTIFIED
    assert entry["carried_pinned"] is False
    assert entry["n_decided_calib"] == 60 and entry["k_errors_calib"] == 0
    # the recorded tail is the exact value at the selected point
    exact = certify.binom_tail(60, 0, certify.R_STAR)
    assert entry["tail_num"] == exact.numerator
    assert entry["tail_den"] == exact.denominator
    assert entry["guarantee_note"] == st.EXCHANGE_NOTE
    assert entry["loopIdx"] == 0  # observed from the fixtures (D-R4-8)


def test_r4_tooth3_stop_truncates_the_suffix():
    # tau=100 certifies (60 zero-error); tau=99 admits 20 errors and
    # fails -> the sequence STOPS there and the suffix is {100}.
    records, cases = _tool_fixture(
        [(60, True, 100), (20, False, 99)])
    units = [(r, cases[r["case_id"]]) for r in records]
    sweep = st.sweep_contract(units)
    assert sweep[100] == (60, 0)
    assert sweep[99] == (80, 20)
    assert certify.is_certified(60, 0) is True
    assert certify.is_certified(80, 20) is False
    entry = st.select_entry("tool", units)
    assert entry["tau"] == 100, (
        f"the stop at tau=99 must truncate the suffix to {{100}}, got "
        f"tau={entry['tau']}")
    assert entry["certified"] is True
    assert entry["rule_id"] == st.RULE_CERTIFIED
    assert entry["n_decided_calib"] == 60


def test_r4_tooth3_conservativity_mid_grid_not_certified():
    # tau=100 fails on its own (44 zero-error units: (19/20)^44 > delta),
    # so the sequence stops IMMEDIATELY — even though tau=30 would
    # satisfy the raw predicate (94 zero-error units), it sits BELOW the
    # stop and must NOT be reported certified; the fallback fires.
    records, cases = _tool_fixture(
        [(44, True, 100), (50, True, 30)])
    units = [(r, cases[r["case_id"]]) for r in records]
    sweep = st.sweep_contract(units)
    assert certify.is_certified(*sweep[100]) is False   # (44, 0)
    assert certify.is_certified(*sweep[30]) is True     # (94, 0)
    entry = st.select_entry("tool", units)
    assert entry["certified"] is False, (
        "a point below the fixed-sequence stop was reported certified "
        "(conservativity violated)")
    assert entry["rule_id"] == st.RULE_FALLBACK
    assert entry["guarantee_note"] == st.FALLBACK_NOTE
    # the fallback still picks the smallest eligible tau (= 0)
    assert entry["tau"] == 0
    assert entry["n_decided_calib"] == 94 and entry["k_errors_calib"] == 0


def test_r4_tooth3_no_operating_point_carries_pinned_tau():
    # 20 units: nothing certifies (n < 45) and the fallback is ineligible
    # (n < 30) -> no_operating_point, Lean-pinned tau=75 carried loudly.
    records, cases = _tool_fixture([(20, True, 100)])
    units = [(r, cases[r["case_id"]]) for r in records]
    entry = st.select_entry("tool", units)
    assert entry["tau"] == st.CARRIED_PINNED_TAU
    assert entry["carried_pinned"] is True
    assert entry["certified"] is False
    assert entry["rule_id"] == st.RULE_CARRIED
    assert entry["guarantee_note"] == st.CARRIED_NOTE
    assert entry["n_decided_calib"] == 20


def test_r4_tooth3_zero_n_candidates_ineligible_for_fallback():
    # 40 units at conf 50: tau=100 decides NOTHING (n_tau = 0) and must
    # be ineligible for the fallback — a naive 0/0 risk would crash or
    # silently qualify; the eligible set excludes it and the fallback
    # selects among the decided rows only.
    records, cases = _tool_fixture([(40, True, 50)])
    units = [(r, cases[r["case_id"]]) for r in records]
    sweep = st.sweep_contract(units)
    assert sweep[100] == (0, 0)
    eligible = [
        tau for tau in st.GRID
        if sweep[tau][0] >= st.FALLBACK_FLOOR
        and Fraction(sweep[tau][1], sweep[tau][0]) <= certify.R_STAR
    ]
    assert 100 not in eligible
    assert eligible and min(eligible) == 0
    entry = st.select_entry("tool", units)
    assert entry["tau"] == 0
    assert entry["rule_id"] == st.RULE_FALLBACK
    assert entry["n_decided_calib"] == 40


def test_r4_tooth3_noul_units_go_through_the_real_gate():
    # noul is a declared-distribution contract: the sweep must classify
    # its units through the REAL adapter gate (adapter.decide), so the
    # decided profile follows the gate's own arithmetic, and the gold
    # join marks the wrong-argmax unit as an error.
    records, cases = [], {}
    for i, (correct, conf) in enumerate(
            [(True, 80), (True, 80), (False, 80)]):
        r, c = _noul_unit(i, correct=correct, conf=conf)
        records.append(r)
        cases[c["case_id"]] = c
    units = [(r, cases[r["case_id"]]) for r in records]
    sweep = st.sweep_contract(units)
    assert sweep[80] == (3, 1)    # conf 80 >= 80 decides; one wrong argmax
    assert sweep[81] == (0, 0)    # conf 80 < 81 abstains
    entry = st.select_entry("noul", units)
    assert entry["loopIdx"] == 0
    assert entry["certified"] is False
    # 3 units (n < 30 at every tau): nothing certifies, the fallback is
    # ineligible -> the carried pinned point fires.
    assert entry["rule_id"] == st.RULE_CARRIED
    assert entry["carried_pinned"] is True
    assert entry["tau"] == st.CARRIED_PINNED_TAU
    assert entry["n_decided_calib"] == 3
    assert entry["k_errors_calib"] == 1


# --- tooth 4: config -> adapter round-trip (D-R4-10) --------------------------------

def test_r4_tooth4_config_adapter_roundtrip():
    # A fixture config whose tool entry lands MID-GRID (tau=31): 40
    # correct units at conf 100 + 40 errors at conf 30 make the
    # plug-in fallback select tau=31 (same construction as tooth 1
    # direction 1 — assert the discriminating setup first).
    records, cases = _tool_fixture([(40, True, 100), (40, False, 30)])
    cfg = st.build_config(_source(),
                          st.calibration_records(records, cases), cases)
    entry = cfg["contracts"]["tool"]
    assert entry["tau"] == 31, (
        f"fixture setup: expected the fallback at tau=31, got "
        f"{entry['tau']}")

    # Full round trip: canonical JSON bytes -> loader (schema + mirror).
    with tempfile.TemporaryDirectory(prefix="tds-r4-config-") as td:
        path = Path(td) / "config.json"
        path.write_bytes(st.config_json_bytes(cfg))
        loaded = st.load_config(path)
    assert loaded == cfg, "the config did not survive its own JSON bytes"

    # calib_for instantiates the adapter calibration for the loaded
    # entry; a direct adapter call with the same (tau, loopIdx) must
    # agree with the loaded-calib gate on every fixture response.
    calib = st.calib_for("tool", entry)
    assert calib == {"tau": 31, "loopIdx": 0}
    direct = {"tau": entry["tau"], "loopIdx": entry["loopIdx"]}

    def _tool_resp(conf, loop):
        return adapter.ToolResponse(
            tools=("alpha", "beta", "gamma"), selected="alpha",
            confidence=conf, confidenceLoopIdx=loop)

    r_eq = _tool_resp(31, 0)        # conf == tau -> DECIDES
    r_lo = _tool_resp(30, 0)        # conf < tau -> abstains
    r_wrong_loop = _tool_resp(100, 1)  # wrong loop -> abstains regardless
    assert adapter.decide_tool(calib, r_eq) == "alpha", (
        "conf == tau must decide at the loaded calibration")
    assert adapter.decide_tool(calib, r_lo) is None
    assert adapter.decide_tool(calib, r_wrong_loop) is None, (
        "a wrong-loop response must abstain regardless of conf")
    # tau+1 abstains at the SAME conf — the loaded tau is load-bearing,
    # the gate is not a pass-through.
    assert adapter.decide_tool(dict(calib, tau=32), r_eq) is None
    for resp in (r_eq, r_lo, r_wrong_loop):
        assert adapter.decide_tool(calib, resp) == \
            adapter.decide_tool(direct, resp), (
            "the loaded-calib gate and the direct adapter call diverged")

    # The committed artifact: real records through the same path. tau=0
    # decides every loop-0 unit; the wrong-loop copy abstains.
    committed = st.load_config(CONFIG_PATH)
    records_run = metrics.load_records(_RUN_DIR)
    act_rec = next(r for r in records_run if r["qtype"] == "act")
    act_resp = metrics._resp_obj("act", act_rec["normalized"])
    acalib = st.calib_for("act", committed["contracts"]["act"])
    assert acalib == {"tau": 0, "loopIdx": 0}
    assert adapter.decide_act(acalib, act_resp) == act_resp.selected
    assert adapter.decide_act(
        acalib, dataclasses.replace(
            act_resp, confidenceLoopIdx=act_resp.confidenceLoopIdx + 1),
    ) is None, "the real act gate must abstain on a wrong-loop copy"

    tool_rec = next(r for r in records_run if r["qtype"] == "tool")
    tool_resp = metrics._resp_obj("tool", tool_rec["normalized"])
    tcalib = st.calib_for("tool", committed["contracts"]["tool"])
    assert adapter.decide_tool(tcalib, tool_resp) == tool_resp.selected
    assert adapter.decide_tool(
        tcalib, dataclasses.replace(
            tool_resp, confidenceLoopIdx=tool_resp.confidenceLoopIdx + 1),
    ) is None

    # noul: the binary calibration carries the qtype; the committed
    # tau=0 decides at conf=50, a tau above the conf abstains at the
    # SAME conf, and a wrong-loop response abstains regardless. (The
    # conf == tau boundary itself is exercised on the tool fixture
    # above — a valid binary response never carries conf < 50, so the
    # committed tau=0 admits every conf.)
    ncalib = st.calib_for("noul", committed["contracts"]["noul"])
    assert ncalib == {"qtype": "noul", "loopIdx": 0, "tau": 0}

    def _noul_resp(conf, loop):
        return adapter.NoulResponse(
            declared=("YES", "NO"), probs=(conf, 100 - conf),
            argmax=0, conf=conf, loopIdx=loop)

    assert adapter.decide(ncalib, adapter.bind("noul", _noul_resp(50, 0))) \
        == "argmax"
    assert adapter.decide(dict(ncalib, tau=51),
                          adapter.bind("noul", _noul_resp(50, 0))) is None
    assert adapter.decide(dict(ncalib, tau=51),
                          adapter.bind("noul", _noul_resp(50, 0))) == \
        adapter.decide({"qtype": "noul", "loopIdx": 0, "tau": 51},
                       adapter.bind("noul", _noul_resp(50, 0)))
    assert adapter.decide(ncalib, adapter.bind("noul", _noul_resp(100, 1))) \
        is None

    # score: not_selectable -> NO calibration exists (calib_for yields
    # the honest None), and the gate at None is the honest no-record
    # deferral — never a fabricated tau.
    assert st.calib_for("score", committed["contracts"]["score"]) is None
    score_resp = adapter.ScoreResponse(
        value=52, confidence=55, confidenceLoopIdx=0, exact_num=5200)
    assert adapter.decide_score(None, score_resp) is None


# --- tooth 7: schema + not-selectable score (D-R4-10/D-R4-7) ------------------------

def _committed_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _assert_no_tau(entry: dict) -> None:
    """D-R4-7: no tau anywhere in a not_selectable subtree."""
    if isinstance(entry, dict):
        for key, val in entry.items():
            assert key != "tau", (
                "the not_selectable score subtree carries a tau (D-R4-7)")
            _assert_no_tau(val)
    elif isinstance(entry, list):
        for val in entry:
            _assert_no_tau(val)


def _load_mutated(mutate):
    """Deep-copy the committed config, mutate it, write it to a temp
    file and load it — returns (raised exception or None)."""
    cfg = copy.deepcopy(_committed_config())
    mutate(cfg)
    try:
        with tempfile.TemporaryDirectory(prefix="tds-r4-config-") as td:
            path = Path(td) / "bad.json"
            path.write_text(json.dumps(cfg), encoding="utf-8")
            st.load_config(path)
    except (TypeError, ValueError) as e:
        return e
    return None


def test_r4_tooth7_config_schema_and_not_selectable_score():
    # The committed artifact validates against the draft 2020-12 schema
    # (repo subset validator) and equals a fresh rebuild from the
    # committed run — the artifact is pinned, a hand edit or a silent
    # selection-rule drift fails CI.
    cfg = _committed_config()
    schema_doc = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = gen_schema.validate_against_def(
        cfg, "CalibrationConfig", schema_doc)
    assert errors == [], f"committed config fails its schema: {errors}"
    fresh = st.build_config_from_run(_RUN_DIR, _DATASET_DIR)
    assert st.config_json_bytes(fresh) == CONFIG_PATH.read_bytes(), (
        "the committed config artifact drifted from a fresh rebuild of "
        "the committed run")
    loaded = st.load_config(CONFIG_PATH)
    assert loaded == cfg

    # Real-data shape pins (the committed run's calibration split):
    # tool certified at tau=0, noul/act empirical fallbacks, score not
    # selectable with no tau anywhere in its subtree, loopIdx observed
    # (D-R4-8) everywhere.
    contracts = cfg["contracts"]
    assert contracts["tool"]["certified"] is True
    assert contracts["tool"]["tau"] == 0
    assert contracts["tool"]["rule_id"] == st.RULE_CERTIFIED
    for q in ("noul", "act"):
        assert contracts[q]["certified"] is False
        assert contracts[q]["rule_id"] == st.RULE_FALLBACK
        assert contracts[q]["tau"] == 0
    for q in ("noul", "act", "tool"):
        assert contracts[q]["loopIdx"] == 0
    score = contracts["score"]
    assert score["status"] == "not_selectable"
    assert isinstance(score["reason"], str) and score["reason"]
    _assert_no_tau(score)

    # Schema-level refusals (the draft 2020-12 subset is loud).
    e = _load_mutated(lambda c: c["contracts"]["tool"].update(tau=True))
    assert e is not None and "schema" in str(e), f"bool tau accepted: {e}"
    e = _load_mutated(lambda c: c["contracts"]["tool"].update(tau=31.0))
    assert e is not None and "schema" in str(e), f"float tau accepted: {e}"
    e = _load_mutated(lambda c: c["contracts"]["tool"].update(tau=101))
    assert e is not None and "schema" in str(e), f"tau=101 accepted: {e}"
    e = _load_mutated(
        lambda c: c["contracts"]["tool"].pop("guarantee_note"))
    assert e is not None and "schema" in str(e), f"missing field accepted: {e}"
    e = _load_mutated(
        lambda c: c["contracts"]["tool"].update(extra_field=1))
    assert e is not None and "schema" in str(e), f"extra field accepted: {e}"
    e = _load_mutated(lambda c: c["contracts"].pop("score"))
    assert e is not None and "schema" in str(e), "a missing contract accepted"

    # Mirror-level refusals (cross-field pins the schema cannot express).
    e = _load_mutated(lambda c: c["contracts"]["tool"].update(
        n_decided_calib=1, k_errors_calib=2))
    assert e is not None, "k > n accepted (mirror layer)"
    e = _load_mutated(lambda c: c["contracts"]["tool"].update(tail_den=7))
    assert e is not None and "recomputed" in str(e), (
        "a mutated exact tail accepted (mirror layer)")
    e = _load_mutated(lambda c: c["contracts"]["noul"].update(
        certified=True))
    assert e is not None, "a certified fallback row accepted"
    e = _load_mutated(lambda c: c["contracts"]["tool"].update(
        rule_id=st.RULE_FALLBACK))
    assert e is not None, "a certified row with the fallback rule accepted"
    e = _load_mutated(lambda c: c["contracts"]["tool"].update(
        carried_pinned=True))
    assert e is not None, "a carried flag on a certified row accepted"
    e = _load_mutated(lambda c: c["selection"].update(
        r_star={"num": 1, "den": 10}))
    assert e is not None, "an off-pin r* accepted (mirror layer)"
    e = _load_mutated(
        lambda c: c["source"].update(dataset_sha256="not-a-hash"))
    assert e is not None, "an un-hashed provenance accepted"
    e = _load_mutated(lambda c: c["contracts"]["score"].update(tau=42))
    assert e is not None, "a tau smuggled into not_selectable accepted"


# --- teeth 5/6: wrong-loop incidence + report determinism/refusals ------------------

import build_calibration_report as bcr  # noqa: E402

_REPORT_DATE = "2026-12-03"
_COMMITTED_REPORT_DIR = (_CONFORMANCE_DIR.parent / "docs" / "reports"
                         / "r4-calibration-2026-12-03")


def _calib45_fixture():
    """45 zero-error calibration tool units at conf 100: exactly the
    a-priori feasibility boundary — is_certified(45, 0) is True, so the
    config selects the certified tau=0 (loop observed 0)."""
    records, cases = _tool_fixture([(45, True, 100)])
    return records, cases, st.build_config(
        _source(), st.calibration_records(records, cases), cases)


def _report_run_dir(records: list, tmpdir: Path) -> Path:
    """A minimal committed-run shape (manifest + records.jsonl) the R3
    loader accepts: run_tier R3, one unit per case, repeats=1."""
    run_dir = Path(tmpdir) / "run_fixture"
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "run_tier": "R3", "repeats": 1,
        "units": [{"case_id": r["case_id"], "qtype": r["qtype"]}
                  for r in records],
        "engine": {"provider": "fixture", "model": "fixture",
                   "revision": "fixture-0"},
        "dataset_sha256": None,
    }
    (run_dir / "run_manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8")
    (run_dir / "records.jsonl").write_text(
        "\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    return run_dir


def _report_cfg_file(cfg: dict, tmpdir: Path) -> Path:
    path = Path(tmpdir) / "calibration_config.json"
    path.write_bytes(st.config_json_bytes(cfg))
    return path


def test_r4_tooth5_wrong_loop_incidence():
    """Tooth 5 (D-R4-9): forging a record's confidenceLoopIdx moves the
    incidence counter AND removes the unit from the decided set at ANY
    tau — the mirror of the gate's loop agreement (the real adapter
    abstains on wrong loop regardless of conf, tooth 4)."""
    calib_records, calib_cases, cfg = _calib45_fixture()
    # _tool_fixture pins split="calibration"; build the test slice via
    # _tool_unit directly with split="test" (ids offset to avoid colliding
    # with the calibration fixture's case ids).
    records, cases = [], {}
    for i in range(40):
        r, c = _tool_unit(1000 + i, correct=True, confidence=100,
                          split="test")
        records.append(r)
        cases[c["case_id"]] = c
    all_records = calib_records + records
    all_cases = dict(calib_cases)
    all_cases.update(cases)
    import tempfile
    with tempfile.TemporaryDirectory(prefix="tds-r4-tooth5-") as td:
        run_dir = _report_run_dir(all_records, td)
        cfg_path = _report_cfg_file(cfg, td)
        base = bcr.build_summary(run_dir, _REPORT_DATE, cfg=cfg,
                                 config_path=cfg_path, cases=all_cases)
    tool = base["contracts"]["tool"]
    assert tool["tau"] == 0 and tool["loopIdx"] == 0
    inc = tool["loop_incidence"]["test"]
    assert inc["mismatched"] == 0 and inc["readable"] == 40
    g = tool["groups"]["test"]
    assert g["counts"]["decided"] == 40 and g["counts"]["n"] == 40
    assert g["counts"]["loop_gated_abstained"] == 0
    assert g["selective_risk"]["num"] == 0 and g["selective_risk"]["den"] == 40
    # Baseline curve at the chosen tau: 40 decided.
    assert tool["curve"]["points"][0]["n_decided"] == 40

    # Forge ONE unit's loop index; rebuild from an INDEPENDENT copy.
    forged_records = copy.deepcopy(all_records)
    victim = [r for r in forged_records
              if r["case_id"] == "tool-fixture-1000"]
    assert len(victim) == 1, "fixture bookkeeping: expected exactly one test unit"
    victim = victim[0]
    assert victim["normalized"]["confidenceLoopIdx"] == 0
    victim["normalized"]["confidenceLoopIdx"] = 7
    with tempfile.TemporaryDirectory(prefix="tds-r4-tooth5-") as td:
        run_dir = _report_run_dir(forged_records, td)
        cfg_path = _report_cfg_file(cfg, td)
        # The cases map is shared (splits/golds unchanged by the forgery).
        after = bcr.build_summary(run_dir, _REPORT_DATE, cfg=cfg,
                                  config_path=cfg_path, cases=all_cases)
    tool = after["contracts"]["tool"]
    inc = tool["loop_incidence"]["test"]
    assert inc["mismatched"] == 1 and inc["readable"] == 40, (
        f"the incidence counter did not move: {inc}")
    assert inc["rate"]["num"] == 1 and inc["rate"]["den"] == 40
    g = tool["groups"]["test"]
    assert g["counts"]["decided"] == 39, (
        "a wrong-loop unit stayed decided at the config point — the loop "
        "gate mirror is broken")
    assert g["counts"]["abstained"] == 1
    assert g["counts"]["loop_gated_abstained"] == 1
    assert g["selective_risk"]["den"] == 39
    # The unit is excluded at EVERY tau (loop binding is tau-independent).
    assert all(p["n_decided"] == 39 for p in tool["curve"]["points"]), (
        "the wrong-loop unit re-entered the decided set at some tau")
    # The calibration slice (loop-consistent) is untouched.
    assert tool["groups"]["calibration"]["counts"]["decided"] == 45
    assert tool["loop_incidence"]["calibration"]["mismatched"] == 0


def test_r4_tooth6_report_determinism_and_refusals():
    """Tooth 6: byte-identical regeneration, the below-floor omission
    (D-R4-11), the missing run-date refusal, the loop-inconsistent
    calibration refusal, and the committed-copy drift detection incl.
    the config-sha pin."""
    import tempfile
    calib_records, calib_cases, cfg = _calib45_fixture()
    # A TEST slice whose decided count is BELOW the floor at the chosen
    # tau: 20 units -> accounting rows only for the test group, while the
    # calibration group (45 decided) prints its risk row.
    records, cases = [], dict(calib_cases)
    for i in range(20):
        r, c = _tool_unit(100 + i, correct=True, confidence=100,
                          split="test")
        records.append(r)
        cases[c["case_id"]] = c
    all_records = calib_records + records
    with tempfile.TemporaryDirectory(prefix="tds-r4-tooth6-") as td:
        run_dir = _report_run_dir(all_records, td)
        cfg_path = _report_cfg_file(cfg, td)

        # Determinism: two independent builds -> identical bytes.
        first = bcr.build_report(run_dir, _REPORT_DATE, cfg=cfg,
                                 config_path=cfg_path, cases=cases,
                                 write=False)["files"]
        second = bcr.build_report(run_dir, _REPORT_DATE, cfg=cfg,
                                  config_path=cfg_path, cases=cases,
                                  write=False)["files"]
        assert first == second, "the report is not deterministic"

        # Below-floor handling (D-R4-11): the test group keeps accounting
        # rows and the loud note, and loses risk + reliability.
        text = first["report.md"].decode("utf-8")
        assert "FLOOR" in text and "OMITTED" in text, (
            "a below-floor group did not carry the loud omission note")
        assert "decided=20" in text
        assert "selective risk (errors/decided)" in text  # calib group prints
        tool = json.loads(first["summary.json"])["contracts"]["tool"]
        tg = tool["groups"]["test"]
        assert tg["below_floor"] is True and "cp_interval" not in tg
        assert "metrics" not in tg and "floor_note" in tg
        cg = tool["groups"]["calibration"]
        assert cg["below_floor"] is False and "cp_interval" in cg

        # Refusal: missing run date (no clock in metric paths).
        try:
            bcr.build_summary(run_dir, "", cfg=cfg, config_path=cfg_path,
                              cases=cases)
        except ValueError as e:
            assert "run_date" in str(e), f"wrong refusal: {e}"
        else:
            raise AssertionError("an empty run_date was accepted")

        # Refusal: loop-inconsistent calibration records — the config
        # emission refuses loudly (D-R4-8), so no report can exist.
        mixed = copy.deepcopy(calib_records)
        mixed[0]["normalized"]["confidenceLoopIdx"] = 3
        try:
            st.build_config(
                _source(), st.calibration_records(mixed, calib_cases),
                calib_cases)
        except ValueError as e:
            assert "loop-inconsistent" in str(e), f"wrong refusal: {e}"
        else:
            raise AssertionError(
                "loop-inconsistent calibration records produced a config")

        # Committed-copy drift: mutate report.md / stale config sha.
        committed = Path(td) / "committed"
        committed.mkdir()
        for name, data in first.items():
            (committed / name).write_bytes(data)
        assert bcr.check_report(run_dir, _REPORT_DATE, committed, cfg=cfg,
                                config_path=cfg_path, cases=cases) == []
        (committed / "report.md").write_bytes(
            first["report.md"] + b"\n<!-- tampered -->\n")
        drift = bcr.check_report(run_dir, _REPORT_DATE, committed, cfg=cfg,
                                 config_path=cfg_path, cases=cases)
        assert any("report.md" in d for d in drift), f"drift missed: {drift}"
        # Restore, then stale the config pin inside summary.json.
        (committed / "report.md").write_bytes(first["report.md"])
        stale = json.loads(first["summary.json"])
        stale["provenance"]["config_sha256"] = "0" * 64
        (committed / "summary.json").write_text(
            json.dumps(stale, ensure_ascii=False, indent=2,
                       sort_keys=True) + "\n", encoding="utf-8")
        drift = bcr.check_report(run_dir, _REPORT_DATE, committed, cfg=cfg,
                                 config_path=cfg_path, cases=cases)
        assert any("config_sha256" in d for d in drift), (
            f"the stale config pin was not detected: {drift}")


def test_r4_report_committed_reproduction():
    """The committed example report is pinned IN-SUITE (mirror of the R3
    P2-2 tooth): future metric/render drift breaks CI, not only a live
    --check."""
    drift = bcr.check_report(_RUN_DIR, _REPORT_DATE, _COMMITTED_REPORT_DIR,
                             dataset_dir=_DATASET_DIR)
    assert drift == [], (
        "the committed R4 report drifted from a fresh regeneration: "
        + "; ".join(drift))


def test_r4_tooth2_cp_interval_k_ge_1():
    """Judge P2-1 (#46 closure): the CP path for k >= 1 — the branch the
    committed run's k = 0 rows never exercise (and which, pre-fix,
    RAISED for every k >= 1). Known reference: the textbook CP95%
    interval for 1/10 is about [0.0025, 0.4450]."""
    # Round-trip over a small grid: no raise, lower <= k/n <= upper, and
    # each endpoint satisfies its defining tail equation within a
    # tolerance far above the pinned 1e-15 bisection precision.
    for n, k in ((10, 1), (10, 3), (40, 5), (60, 2), (100, 7), (200, 13)):
        lo, hi = certify.cp_interval(n, k)
        assert lo <= Fraction(k, n) <= hi, f"{n},{k}: interval misses k/n"
        tol = Fraction(1, 10 ** 12)
        if k > 0:
            assert abs(certify.binom_survival(n, k, lo)
                       - certify.CP_ALPHA / 2) <= tol, f"{n},{k}: lower root"
        if k < n:
            assert abs(certify.binom_tail(n, k, hi)
                       - certify.CP_ALPHA / 2) <= tol, f"{n},{k}: upper root"
    lo, hi = certify.cp_interval(10, 1)
    assert Fraction(1, 400) <= lo <= Fraction(1, 250), (
        f"lower bound off the textbook reference: {float(lo)}")
    assert Fraction(445, 1000) <= hi <= Fraction(446, 1000), (
        f"upper bound off the textbook reference: {float(hi)}")


def test_r4_report_renders_cp_for_erring_group():
    """Judge P2-2 (#46 closure): the report builder renders a CP
    interval (not a crash) for an at-floor group with >= 1 error — the
    acceptance-criterion path ('confidence intervals on headline
    numbers') that the all-zero-error committed run never exercised."""
    import tempfile
    calib_records, calib_cases, cfg = _calib45_fixture()
    records, cases = [], dict(calib_cases)
    i = 0
    for correct, conf in ([(True, 100)] * 35 + [(False, 100)] * 5):
        r, c = _tool_unit(2000 + i, correct=correct, confidence=conf,
                          split="test")
        records.append(r)
        cases[c["case_id"]] = c
        i += 1
    all_records = calib_records + records
    all_cases = dict(calib_cases)
    all_cases.update(cases)
    with tempfile.TemporaryDirectory(prefix="tds-r4-cp-err-") as td:
        run_dir = _report_run_dir(all_records, td)
        cfg_path = _report_cfg_file(cfg, td)
        res = bcr.build_report(run_dir, _REPORT_DATE, cfg=cfg,
                               config_path=cfg_path, cases=all_cases,
                               write=False)
    tool = json.loads(res["files"]["summary.json"])["contracts"]["tool"]
    g = tool["groups"]["test"]
    assert g["counts"]["decided"] == 40 and g["errors"] == 5, (
        f"fixture misbuilt: {g['counts']}, errors={g['errors']}")
    assert g["below_floor"] is False, "40 decided must clear the floor"
    cp = g["cp_interval"]
    assert float(cp["lower"]) <= 0.125 <= float(cp["upper"]), (
        f"the CP interval does not contain the observed risk 5/40: {cp}")
    text = res["files"]["report.md"].decode("utf-8")
    assert "5/40" in text and cp["lower"] in text and cp["upper"] in text, (
        "the erring group's CP interval is not rendered in the report")


_ALL_TESTS = [v for k, v in sorted(globals().items())
              if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    failures = 0
    for t in _ALL_TESTS:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL {t.__name__}: {e}")
    sys.exit(1 if failures else 0)
