#!/usr/bin/env python3
"""R4 calibration teeth, slice 1 (issue #46; design docs/r4-calibration-design.md).

Covers teeth 1-3 of the 7-tooth plan:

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

Integrated into the conformance runner (conformance/conformance.py).
Run standalone:  python3 conformance/eval_r4/test_eval_r4.py
"""

from __future__ import annotations

import copy
import sys
from fractions import Fraction
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR), str(_CONFORMANCE_DIR / "eval_r3")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import certify  # noqa: E402
import select_thresholds as st  # noqa: E402

TOOLS = ["alpha", "beta", "gamma"]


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
