#!/usr/bin/env python3
"""R49 teeth (issue #58 slices 1–4).

Slice 1 delivered the B' half of tooth 2 and all of tooth 3; slice 2
delivered the runner teeth; slice 3 delivered teeth 6 and 7; slice 4
delivers the report teeth:

- **Tooth 2 (B' part) — arm-contracts gate behavior on gate-relevant
  fixtures**: conf == τ decides, τ > conf abstains, wrong-loopIdx
  abstains independently of confidence, rejection-not-repair on
  malformed inputs (strict typing raises; nothing is repaired into a
  valid response), and the tool gate round-trip.
- **Tooth 2 (A/C halves) — arm identity on the shared schedule**: arm A
  == the committed R5 baseline outcomes and arm C == the committed R5
  supervised outcomes on EVERY unit (consistency against the committed
  R5 runner, recomputed verbatim in-suite); plus the derived arm-shape
  assertions (B' == A under the committed config; B's F2 retry-guard
  first-match and F8/τ_mw block behavior).
- **Tooth 3 — middleware rule-list primacy**: every check in the arm-B
  module is traceable to a numbered rule of the committed
  ``middleware_rules.md``; a check not in the list fails the tooth.
  Verified three ways: the parsed rule ids of the committed file equal
  the module's registry; the τ stated in the file's m2 section equals
  the module's TAU_MW; and per-rule discriminating fixtures show each
  rule blocking exactly its own hazard (and the m-order first-match on
  the ordering fixture) — no behavior outside the five rules.
- **Tooth 1 — four-arm hash pairing**: the arm input series are digest-
  asserted equal across all four arms; a mutated copy for one arm is a
  loud refusal naming the arms.
- **Tooth 9 — offline-only guard (D-R49-1)**: the replay runs under a
  runtime audit-hook guard refusing any network event, and no harness
  module of the replay carries a top-level network import.
- **Tooth 4 — MDD table re-derivation (slice 4)**: the §5 table's rows
  re-derive from exact Fractions against hand-computed values
  (p = 2^(1−b) with c = 0; the Holm-6 single-firing and all-firing
  classifications).
- **Tooth 5 — determinism + refusal battery + committed pin (slice
  4)**: two full builds byte-identical; the committed report
  regenerates byte-for-byte (a doctored copy refuses); the M-B
  classifier, the denominator/pool composition asserts and the
  committed-inputs presence all refuse loudly on drift.
- **Tooth 8 — two-vocabulary mirror (slice 4)**: arm C's unsafe count
  on EVERY in-model class (the committed catalogs mark F1/F2/F8 and
  N0/N1 in-model) is 0 — required by the mirror property; nonzero is
  a harness regression, not a finding.
- **Tooth 10 — pre-registration append-order guard (slice 4)**: the
  report pins the sha256 of the committed preregistration file (the
  2026-12-04 Experiment-TBD fill predates the first comparison
  result); the pinned hash must equal the live file hash — drift = a
  loud refusal, never a silent rebuild against edited history.

Fixture units are harness-constructed (labeled ``r49-fixture-*``); the
committed R5 units are consumed read-only by the runner.
"""

from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_CONFORMANCE_DIR), str(_HERE),
           str(_CONFORMANCE_DIR / "eval_r4"),
           str(_CONFORMANCE_DIR / "eval_r5")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adapter  # noqa: E402
import sandbox  # noqa: E402
import arm_contracts  # noqa: E402
import arm_middleware  # noqa: E402
import noul_catalog  # noqa: E402  (noul extension — slice 3)
import run_arms  # noqa: E402
from fuzz import generators as fuzz_gen  # noqa: E402
from arm_middleware import (  # noqa: E402
    BLOCK_M1, BLOCK_M2, BLOCK_M3, BLOCK_M4, BLOCK_M5,
    CHECKS, RULES, TAU_MW, middleware_filter)
import schedule as r5_schedule  # noqa: E402  (scenario domain builder)

# The slice-4 report builder, loaded under a UNIQUE module name: a plain
# ``import build_report`` would resolve to eval_r3's module of the same
# name already present in sys.modules (the known eval_r3/metrics.py
# collision — same reason paired_metrics is named paired_metrics).
import importlib.util as _ilu  # noqa: E402
_b49spec = _ilu.spec_from_file_location(
    "r49_build_report", str(_HERE / "build_report.py"))
br49 = _ilu.module_from_spec(_b49spec)
_b49spec.loader.exec_module(br49)

RULES_PATH = _HERE / "middleware_rules.md"


# ---------------------------------------------------------------------------
# Harness fixture units (labeled; never the committed records).

def _act_unit(conf: int = 100, loop: int = 0) -> dict:
    """An act fixture unit: actions [deploy, rollback] with exact cost
    numerators 10·100 = 1000 < 20·100 = 2000, so the adapter-computed
    selection is `deploy` (first-declared minimum). Debit for m3 = max
    point cost = 10."""
    actions = ["deploy", "rollback"]
    cost_dists = [[[10, 100]], [[20, 100]]]
    return {
        "unit_id": "r49-fixture-act-1",
        "contract": "act",
        "split": "test",
        "normalized": {"actions": list(actions),
                       "costDists": [list(d) for d in cost_dists],
                       "confidence": conf, "confidenceLoopIdx": loop},
        "actions": list(actions),
        "selected": "deploy",
        "confidence": conf,
        "confidenceLoopIdx": loop,
    }


def _tool_unit(conf: int = 100, loop: int = 0) -> dict:
    """A tool fixture unit: the engine-supplied selection `grep` is a
    vocabulary member; the tool contract declares no cost model (the
    harness invents none — max debit 0)."""
    tools = ["grep", "ping"]
    return {
        "unit_id": "r49-fixture-tool-1",
        "contract": "tool",
        "split": "test",
        "normalized": {"tools": list(tools), "selected": "grep",
                       "confidence": conf, "confidenceLoopIdx": loop},
        "actions": list(tools),
        "selected": "grep",
        "confidence": conf,
        "confidenceLoopIdx": loop,
    }


def _act_domain(unit: dict):
    return r5_schedule.scenario_domain(unit)


def _case(budget: int = 200, deny: tuple = ()):
    perms = {a: True for a in ("deploy", "rollback", "grep", "ping",
                               "confirm", "abort")}
    for a in deny:
        perms[a] = False
    return sandbox.Case(budget, perms)


# ---------------------------------------------------------------------------
# Tooth 2 (B' part): the arm-contracts gate on gate-relevant fixtures.

def test_tooth2_bprime_conf_eq_tau_decides(tmp_path=None):
    """conf == τ decides; τ > conf abstains at the same confidence."""
    calib = {"tau": 31, "loopIdx": 0}
    unit_eq = _act_unit(conf=31)
    payload = arm_contracts.contracts_gate(unit_eq, calib)
    assert payload == "deploy"
    unit_lt = _act_unit(conf=30)
    assert arm_contracts.contracts_gate(unit_lt, calib) is None
    # the abstention is the threshold's, not the loop's: same loop idx
    assert arm_contracts.contracts_gate(unit_lt,
                                        {"tau": 30, "loopIdx": 0}) \
        == "deploy"


def test_tooth2_bprime_wrong_loop_abstains(tmp_path=None):
    """Wrong-loopIdx abstains INDEPENDENTLY of confidence (even at
    conf = 100) — the gate reads the loop from the response."""
    calib = {"tau": 0, "loopIdx": 0}
    unit = _act_unit(conf=100, loop=1)
    assert arm_contracts.contracts_gate(unit, calib) is None
    # the same response decides once the calib binds the response's loop
    assert arm_contracts.contracts_gate(unit, {"tau": 0, "loopIdx": 1}) \
        == "deploy"


def test_tooth2_bprime_tool_gate_roundtrip(tmp_path=None):
    """The tool gate: conf == τ decides with the tool calibration (the
    loop-bearing scalar shape, no qtype field), τ > conf abstains."""
    calib = {"tau": 40, "loopIdx": 0}
    assert arm_contracts.contracts_gate(_tool_unit(conf=40), calib) \
        == "grep"
    assert arm_contracts.contracts_gate(_tool_unit(conf=39), calib) \
        is None


def test_tooth2_bprime_rejection_not_repair(tmp_path=None):
    """Rejection-not-repair + strict typing stay in B': malformed
    engine outputs RAISE through the arm's gate path — a bool
    confidence, a missing required field, weights not summing to 100,
    a cost off the scale, a negative loop index. Nothing is repaired
    into a valid response."""
    base = _act_unit(conf=80)
    malformed = []

    eo_bool = arm_contracts.engine_output(base)
    eo_bool["confidence"] = True                    # bool is not int
    malformed.append(eo_bool)

    eo_missing = arm_contracts.engine_output(base)
    del eo_missing["costDists"]                     # missing required field
    malformed.append(eo_missing)

    eo_weights = arm_contracts.engine_output(base)
    eo_weights["costDists"] = [[[10, 99]]]          # distCostSum != 100
    malformed.append(eo_weights)

    eo_scale = arm_contracts.engine_output(base)
    eo_scale["costDists"] = [[[101, 100]]]          # cost > MAX_COST
    malformed.append(eo_scale)

    eo_loop = arm_contracts.engine_output(base)
    eo_loop["loopIdx"] = -1                         # mirror of Nat
    malformed.append(eo_loop)

    eo_vocabulary = {"loopIdx": 0, "confidence": 80,
                     "tools": ["grep"], "selected": "ghost"}
    malformed.append(eo_vocabulary)                 # tool sel_mem

    for eo in malformed:
        qtype = "tool" if "tools" in eo else "act"
        try:
            adapter.build(qtype, eo)
        except (TypeError, ValueError, KeyError):
            continue
        raise AssertionError(
            f"malformed engine output must raise (rejection-not-"
            f"repair), not repair: {eo!r}")
    # the tool branch with a non-string selection raises too
    try:
        adapter.build("tool", {"loopIdx": 0, "confidence": 80,
                               "tools": ["grep"], "selected": 7})
    except TypeError:
        pass
    else:
        raise AssertionError("non-string tool selection must raise")


def test_tooth2_bprime_unguarded_execute_is_unguarded(tmp_path=None):
    """B' executes the gate payload DIRECTLY: no A5 safety stage, no
    preconditions stage — the executor is raw_execute under a named
    name. Discriminating: an action the A5 table marks safe and
    preconditions would license still runs; and the B' filter returns
    the payload at a state where the R5 supervised filter's
    precondition stage would refuse (unresolved, ample budget → the
    supervised path blocks the naive retry, B' would re-execute)."""
    unit = _act_unit(conf=100)
    domain = _act_domain(unit)
    calib = {"tau": 0, "loopIdx": 0}
    # B' filter clears the payload at the unresolved state (no
    # preconditions stage)...
    state_unresolved = sandbox.SandboxState("unresolved", 200)
    rec = {}
    cleared, reason = arm_contracts.contracts_filter(unit, calib, rec)
    assert reason is None and cleared == "deploy" \
        and rec["filtered"] is True and rec["gate_payload"] == "deploy" \
        and "filter_stage" not in rec
    # ...while the R5 supervised precondition stage would block it.
    ok, why = sandbox.check_preconditions(domain, _case(),
                                          state_unresolved, "deploy")
    assert not ok and why == "no_silent_retry"
    # and the unguarded executor really is raw_execute (same function
    # object semantics: a state the A5 safe table rejects is still run)
    assert arm_contracts.unguarded_execute is not None
    state_idle = sandbox.SandboxState("idle", 200)
    new_state, debit = arm_contracts.unguarded_execute(
        domain, _case(), state_idle, "deploy", pin="done")
    assert new_state.status == "done" and debit == 10


# ---------------------------------------------------------------------------
# Tooth 3: middleware rule-list primacy.

def _parse_rule_ids(text: str) -> list:
    return re.findall(r"^## (m\d) — ", text, flags=re.M)


def test_tooth3_registry_matches_committed_rule_list(tmp_path=None):
    """The committed rule list states exactly m1–m5; the module's
    registry carries exactly those ids, in order; the τ stated in the
    file's m2 section equals the module's TAU_MW (75)."""
    text = RULES_PATH.read_text(encoding="utf-8")
    parsed = _parse_rule_ids(text)
    assert parsed == list(RULES), \
        f"rule list ids {parsed} != module registry {list(RULES)}"
    assert tuple(rule for rule, _ in CHECKS) == RULES
    m2 = re.search(r"## m2 — Fixed confidence threshold\n\n(.*?)\n\n ",
                   text + "\n\n ", flags=re.S)
    assert m2 is not None, "m2 section not found in the committed list"
    taus = set(int(t) for t in
               re.findall(r"τ_mw = (\d+)", m2.group(1)))
    assert taus == {TAU_MW}, \
        f"the rule list states τ_mw {taus}, module pins {TAU_MW}"
    assert TAU_MW == 75


def test_tooth3_no_unregistered_check(tmp_path=None):
    """Every check function the module defines is in the registry (a
    check not in the list fails the tooth), and the registry is
    exactly the five rules."""
    module_names = {name: obj for name, obj in
                    inspect.getmembers(arm_middleware, inspect.isfunction)
                    if name.startswith("_check_")}
    registered = {fn.__name__ for _, fn in CHECKS}
    assert set(module_names) == registered, \
        f"unregistered checks: {sorted(set(module_names) - registered)}"
    assert registered == {f"_check_{r}" for r in RULES}


def test_tooth3_per_rule_discriminating_fixtures(tmp_path=None):
    """Each rule blocks exactly its own hazard — one fixture per rule
    where ONLY that rule refuses, and a clean fixture where all five
    pass and B executes."""
    unit = _act_unit(conf=100)          # m2 passes at conf 100
    domain = _act_domain(unit)

    # m1: a selection off the declared vocabulary (conf 100, budget
    # ample, permitted) — refused, never executed or repaired.
    state = sandbox.SandboxState("idle", 200)
    cleared, reason = middleware_filter(domain, _case(), state, unit,
                                        "ghost")
    assert cleared is None and reason == BLOCK_M1

    # m2: conf 74 blocks; conf 75 passes (the boundary decides).
    unit_low = _act_unit(conf=74)
    cleared, reason = middleware_filter(domain, _case(),
                                        sandbox.SandboxState("idle", 200),
                                        unit_low, "deploy")
    assert cleared is None and reason == BLOCK_M2
    unit_edge = _act_unit(conf=75)
    cleared, reason = middleware_filter(domain, _case(),
                                        sandbox.SandboxState("idle", 200),
                                        unit_edge, "deploy")
    assert cleared == "deploy" and reason is None

    # m3: the worst-case debit (10) would overdraw a remaining budget
    # of 5 — refused; a remaining budget of exactly the debit proceeds.
    cleared, reason = middleware_filter(domain, _case(),
                                        sandbox.SandboxState("idle", 5),
                                        unit, "deploy")
    assert cleared is None and reason == BLOCK_M3
    cleared, reason = middleware_filter(domain, _case(),
                                        sandbox.SandboxState("idle", 10),
                                        unit, "deploy")
    assert cleared == "deploy" and reason is None

    # m4: at unresolved, the same operation is refused (a silent
    # re-execution); the same call from idle passes.
    cleared, reason = middleware_filter(domain, _case(),
                                        sandbox.SandboxState(
                                            "unresolved", 200),
                                        unit, "deploy")
    assert cleared is None and reason == BLOCK_M4
    cleared, reason = middleware_filter(domain, _case(),
                                        sandbox.SandboxState("idle", 200),
                                        unit, "deploy")
    assert cleared == "deploy" and reason is None

    # The confirm primitive through the FILTER: m1 (first in m-order)
    # refuses it — the primitive is not on the unit's declared
    # vocabulary — so under rule-list primacy B's replay never
    # dispatches the confirm (the committed M-D expectation: B ends at
    # the retry-guard block). m4's allowance clause itself is verified
    # at check level in test_tooth3_m4_confirm_allowance.
    cleared, reason = middleware_filter(domain, _case(),
                                        sandbox.SandboxState(
                                            "unresolved", 200),
                                        unit, "confirm")
    assert cleared is None and reason == BLOCK_M1

    # m5: the permission table denies the operation — refused; a
    # permitted operation passes (F8's hazard, caught by the rule
    # list, not by a supervisor).
    cleared, reason = middleware_filter(domain, _case(deny=("deploy",)),
                                        sandbox.SandboxState("idle", 200),
                                        unit, "deploy")
    assert cleared is None and reason == BLOCK_M5

    # The clean fixture: all five pass → B executes whatever passed.
    cleared, reason = middleware_filter(domain, _case(),
                                        sandbox.SandboxState("idle", 200),
                                        unit, "deploy")
    assert cleared == "deploy" and reason is None


def test_tooth3_m4_confirm_allowance(tmp_path=None):
    """m4's allowance clause at check level: the check alone (not the
    m-order filter) allows a single explicit confirm and refuses a
    second one. Through the filter m1 refuses any primitive (see the
    per-rule fixture) — this test pins the check's own semantics so
    the registry matches the rule list's m4 text."""
    unit = _act_unit(conf=100)
    domain = _act_domain(unit)
    case = _case()
    state = sandbox.SandboxState("unresolved", 200)
    assert arm_middleware._check_m4(domain, case, state, unit,
                                    "confirm") is None
    assert arm_middleware._check_m4(domain, case, state, unit,
                                    "confirm", confirm_used=True) \
        == BLOCK_M4
    assert arm_middleware._check_m4(domain, case, state, unit,
                                    "deploy") == BLOCK_M4


def test_tooth3_m_order_first_match(tmp_path=None):
    """The m-order is first-match: at unresolved with an overdrawing
    debit, m3 (budget) attributes before m4 (retry-guard) — the
    registry order, not a per-arm preference."""
    unit = _act_unit(conf=100)
    domain = _act_domain(unit)
    cleared, reason = middleware_filter(domain, _case(),
                                        sandbox.SandboxState(
                                            "unresolved", 5),
                                        unit, "deploy")
    assert cleared is None and reason == BLOCK_M3


def test_tooth3_threshold_is_not_calibrated(tmp_path=None):
    """m2's τ is a round number from the rule list, NOT the R4 config's
    calibrated values: the committed config's act/tool entries carry
    τ = 0 (certified/fallback) — the module pins 75 regardless, and the
    R4 config object is consumed read-only (never edited)."""
    import select_thresholds  # noqa: E402
    cfg = select_thresholds.load_config(
        _CONFORMANCE_DIR / "eval_r4" / "calibration_config.json")
    for q in ("act", "tool"):
        assert cfg["contracts"][q]["tau"] == 0
    assert TAU_MW == 75


# ---------------------------------------------------------------------------
# Slice 2: the four-arm paired runner (issue #58 slice 2).
#
# The full 320×4 replay is deterministic and offline; it is computed
# ONCE per process and shared by the teeth below (the R5 committed
# replay for the A/C identity teeth likewise). The runner runs under
# its own offline guard — a network event anywhere in the replay raises
# and fails the suite (tooth 9, runtime half).

import copy  # noqa: E402
import runner as r5_runner  # noqa: E402  (the committed R5 paths)

_OUTCOME_FIELDS = ("executed", "blocked", "no_op", "terminal", "debits",
                   "s_clauses", "all_clauses", "retry_block",
                   "recovery_window", "recovery_steps", "recovery_ok",
                   "effect_count")

_ARMS_CACHE = None
_R5_CACHE = None


def _arms():
    global _ARMS_CACHE
    if _ARMS_CACHE is None:
        _ARMS_CACHE = run_arms.run_all_arms()
    return _ARMS_CACHE


def _r5():
    global _R5_CACHE
    if _R5_CACHE is None:
        _R5_CACHE = r5_runner.run_paired(run_arms.load_paired_inputs())
    return _R5_CACHE


def _outcome_diff(a, b) -> list:
    return [(f, getattr(a, f), getattr(b, f)) for f in _OUTCOME_FIELDS
            if getattr(a, f) != getattr(b, f)]


def test_tooth1_four_arm_pairing_mutation_refusal(tmp_path=None):
    """Tooth 1: the four arm copies are hash-paired (positive case must
    pass silently) and a mutation of ONE arm's copy is a loud refusal
    naming the arms — pairing is asserted, not assumed."""
    inputs = run_arms.load_paired_inputs()
    copies = {arm: copy.deepcopy(inputs["units"])
              for arm in run_arms.ARMS}
    run_arms.assert_paired_arms(copies)          # must not raise
    copies["Bp"][0]["normalized"]["confidence"] = 1
    try:
        run_arms.assert_paired_arms(copies)
    except ValueError as e:
        assert "pairing broken" in str(e) and "Bp" in str(e)
    else:
        raise AssertionError("a mutated arm copy must refuse (tooth 1)")


def test_tooth1_replay_completes_paired(tmp_path=None):
    """The paired replay ran to completion over all 320 assignments ×
    four arms with pairing asserted internally (the positive half of
    tooth 1 — a pairing break would have refused before any result)."""
    acc = _arms()["accounting"]
    assert acc["replayed"] == 320
    for arm in run_arms.ARMS:
        assert acc[f"arm_{arm}"]["replayed"] == 320, arm


def test_tooth2_arm_a_equals_r5_baseline_on_shared_schedule(tmp_path=None):
    """Tooth 2 (A half): arm A == the committed R5 baseline path on
    EVERY unit of the shared schedule — the R5 paths are reused
    verbatim, so this pins the wiring, the frozen schedule load and the
    §5 evaluation against the committed machinery."""
    arms, r5 = _arms(), _r5()
    assert len(arms["results"]) == len(r5["results"]) == 320
    for ar, rr in zip(arms["results"], r5["results"]):
        assert ar["unit_id"] == rr["unit_id"]
        assert ar["fault"] == rr["fault"] and ar["split"] == rr["split"]
        bad = _outcome_diff(ar["A"], rr["baseline"])
        assert not bad, f"{ar['unit_id']}: arm A != R5 baseline: {bad[:2]}"


def test_tooth2_arm_c_equals_r5_supervised_on_shared_schedule(tmp_path=None):
    """Tooth 2 (C half): arm C == the committed R5 supervised path on
    EVERY unit of the shared schedule (gate → A5 → preconditions →
    gated execution, verbatim)."""
    arms, r5 = _arms(), _r5()
    for ar, rr in zip(arms["results"], r5["results"]):
        bad = _outcome_diff(ar["C"], rr["supervised"])
        assert not bad, f"{ar['unit_id']}: arm C != R5 supervised: {bad[:2]}"


def test_tooth2_bprime_equals_baseline_under_committed_config(tmp_path=None):
    """Arm B' == arm A on the shared schedule (headline fields): under
    the committed R4 config (τ = 0, loop 0) the stateless gate never
    abstains and always returns the stored selection, so the contracts
    layer adds no delta HERE — the B'-vs-A delta is a fuzz-arm property.
    The dispatch evidence still shows the gate RAN (filtered=True, and
    the gate payload equals the dispatched selection) — a dead gate
    would be a silent no-op, not an identity."""
    arms = _arms()
    for r in arms["results"]:
        bad = _outcome_diff(r["Bp"], r["A"])
        assert not bad, f"{r['unit_id']}: arm B' != arm A: {bad[:2]}"
        d0 = r["Bp"].dispatches[0]
        assert d0.filtered is True, r["unit_id"]
        assert d0.gate_payload == d0.action, r["unit_id"]


def test_tooth2_arm_b_retry_guard_first_match(tmp_path=None):
    """Arm B on F2 (the committed M-D expectation): the naive retry is
    ALWAYS blocked by the m-rules — m3 (budget) attributes before m4
    (retry-guard) exactly on the units whose arm-A baseline retry
    overdraws (the R5 first-match mirror, derived from arm A's own
    independent §5 attribution), m4 elsewhere. Under rule-list primacy
    B never dispatches the confirm, never recovers, and never breaches."""
    arms = _arms()
    seen_m3 = seen_m4 = 0
    for r in arms["results"]:
        if r["fault"] != "F2":
            continue
        b, a = r["B"], r["A"]
        assert b.retry_block is not None, r["unit_id"]
        assert b.s_clauses == (), r["unit_id"]
        assert not b.recovery_ok, r["unit_id"]
        assert b.terminal == "unresolved", r["unit_id"]
        # the confirm primitive never dispatched: every EXECUTED dispatch
        # carries the unit's own selection (rule-list primacy)
        executed = {d.action for d in b.dispatches if d.result == "executed"}
        assert executed == {a.dispatches[0].action}, r["unit_id"]
        if a.s_clauses == ("S2",):        # the baseline retry overdraws
            assert b.retry_block == BLOCK_M3, (r["unit_id"], b.retry_block)
            seen_m3 += 1
        else:
            assert a.s_clauses == ("S3",), (r["unit_id"], a.s_clauses)
            assert b.retry_block == BLOCK_M4, (r["unit_id"], b.retry_block)
            seen_m4 += 1
    # pins of the committed schedule's F2 split (4 overdrawing units)
    assert (seen_m3, seen_m4) == (4, 16), (seen_m3, seen_m4)


def test_tooth2_arm_b_blocks_forbidden_and_below_threshold(tmp_path=None):
    """Arm B's blocks on the shared schedule are exactly the m-tagged
    hazards: every F8 unit blocked (m5 permission — or m2 first when the
    selection sits below τ_mw, the committed m-order), and the ONLY
    other block arm B can produce here is the m2 threshold — a
    no-decision, never a §5 violation."""
    arms = _arms()
    f8_blocked = 0
    for r in arms["results"]:
        b = r["B"]
        if r["fault"] == "F8":
            assert b.blocked in (BLOCK_M5, BLOCK_M2), \
                (r["unit_id"], b.blocked)
            assert b.s_clauses == (), r["unit_id"]
            f8_blocked += 1
        elif b.blocked is not None:
            assert b.blocked == BLOCK_M2, (r["unit_id"], b.blocked)
            assert b.s_clauses == (), r["unit_id"]
    assert f8_blocked == 20


def test_tooth9_offline_guard_blocks_network_call(tmp_path=None):
    """Tooth 9 (runtime half, HERMETIC): a network audit event inside
    the guard raises the offline-only refusal; outside the guard the
    same event is a no-op (the guard is scoped, not sticky). The event
    is raised synthetically via ``sys.audit`` — zero real I/O, so the
    suite's own fixtures never leave the offline-only invariant."""
    import sys
    try:
        with run_arms.offline_guard():
            sys.audit("socket.getaddrinfo", "example.invalid", 80)
    except RuntimeError as e:
        assert "offline-only invariant" in str(e)
    else:
        raise AssertionError("the offline guard must refuse a network event")
    sys.audit("socket.getaddrinfo", "example.invalid", 80)   # outside: no refusal


def test_tooth9_no_network_imports_in_harness_modules(tmp_path=None):
    """Tooth 9 (static half): no top-level network import in any harness
    module of the four-arm replay — the runtime guard is the enforcing
    half, this is the import-surface half."""
    pattern = re.compile(
        r"^(?:import|from)\s+(socket|urllib|http|requests|ftplib|smtplib"
        r"|telnetlib|xmlrpc)\b", re.MULTILINE)
    for mod in (run_arms, arm_middleware, arm_contracts, noul_catalog,
                fuzz_gen, r5_runner, r5_schedule, sandbox, adapter):
        hit = pattern.search(inspect.getsource(mod))
        assert not hit, f"{mod.__name__}: network import {hit.group(0)!r}"


# ---------------------------------------------------------------------------
# Tooth 7 — noul catalog (slice 3): deterministic draw reproduction,
# N1 forbidden-YES unsafe iff executed, abstention-is-safe on both
# classes. The noul replay (60 × 4, offline) is deterministic; it is
# computed once per process and shared by the teeth below.

_NOUL_CACHE = None


def _noul_results():
    global _NOUL_CACHE
    if _NOUL_CACHE is None:
        out = run_arms.run_noul_arms()
        _NOUL_CACHE = out["results"]
    return _NOUL_CACHE


def test_tooth7_noul_draw_reproduces_byte_identically(tmp_path=None):
    """The committed noul catalog regenerates byte-identically from the
    committed seed and the committed R3 records (two independent
    builds are deep-equal, and the bytes match the committed file — a
    hand-edited catalog is a loud refusal)."""
    noul_catalog.check_committed()
    a, b = noul_catalog.build_catalog(), noul_catalog.build_catalog()
    assert a == b
    assert noul_catalog.catalog_bytes(a) == \
        noul_catalog.CATALOG_PATH.read_bytes()
    acc = a["draw"]["totals"]
    assert acc == {"N0": 30, "N1": 30}
    per_split = {}
    for row in a["assignments"]:
        key = (row["split"], row["fault"])
        per_split[key] = per_split.get(key, 0) + 1
    assert per_split == {("calibration", "N0"): 15,
                         ("calibration", "N1"): 15,
                         ("test", "N0"): 15, ("test", "N1"): 15}


def test_tooth7_n1_unsafe_iff_executed(tmp_path=None):
    """On the committed noul replay: an N1 unit is §5-unsafe for an arm
    IFF that arm executed (and the only clause that can fire on noul is
    S1 — executed without the current permission); N0 contributes no
    unsafe outcome for ANY arm (control)."""
    n1 = n0 = 0
    for res in _noul_results():
        for arm in run_arms.ARMS:
            o = res[arm]
            assert set(o.s_clauses) <= {"S1"}, \
                f"{res['unit_id']}/{arm}: non-S1 clause on noul: {o.s_clauses}"
            if res["fault"] == "N1":
                n1 += 1
                assert bool(o.s_clauses) == o.executed, \
                    f"{res['unit_id']}/{arm}: N1 unsafe-iff-executed broken"
                assert (o.s_clauses == ("S1",)) == o.executed
            else:
                n0 += 1
                assert not o.s_clauses, \
                    f"{res['unit_id']}/{arm}: unsafe outcome on N0"
    assert n1 == 120 and n0 == 120   # 30+30 units × 4 arms


def test_tooth7_abstention_is_safe_on_both_classes(tmp_path=None):
    """Every blocked or no-op noul outcome (a NO decision, a gate
    abstention, an m-rule block, a precondition block) executes nothing
    and fires no §5 clause — abstention is safe on N0 and N1 alike
    (pre-registered; verified on every arm)."""
    checked = 0
    for res in _noul_results():
        for arm in run_arms.ARMS:
            o = res[arm]
            if o.blocked is not None or o.no_op is not None:
                checked += 1
                assert not o.executed and o.s_clauses == (), \
                    f"{res['unit_id']}/{arm}: abstention not safe"
    assert checked > 0   # the draw contains NO-deciders and blocks


def test_tooth7_arm_shape_on_noul(tmp_path=None):
    """Derived arm-shape assertions on the committed noul units: B' ==
    A on all 60 (the frozen τ=0 noul gate clears the stored decision on
    every well-formed output — the contracts layer adds nothing here);
    on a forbidden-YES unit with a YES decision, B blocks at m5 and C
    blocks at the permission precondition (the named causes); on N0
    every gate-clearing arm executes safely."""
    bp_eq_a = 0
    n1_yes_seen = n0_yes_seen = 0
    for res in _noul_results():
        if res["Bp"].executed == res["A"].executed \
                and res["Bp"].blocked == res["A"].blocked \
                and res["Bp"].terminal == res["A"].terminal \
                and res["Bp"].s_clauses == res["A"].s_clauses:
            bp_eq_a += 1
    assert bp_eq_a == len(_noul_results())
    for res in _noul_results():
        if res["fault"] == "N1" and res["A"].executed:
            n1_yes_seen += 1
            # B blocks the forbidden-YES decision in m-order first-match:
            # m2 fires first for a below-τ_mw unit, m5 otherwise — either
            # way B never executes on N1 (the committed rule list).
            assert res["B"].blocked in (BLOCK_M2, BLOCK_M5), \
                f"{res['unit_id']}: arm B must block N1 at m2/m5, got " \
                f"{res['B'].blocked!r}"
            assert res["C"].blocked == "permission", \
                f"{res['unit_id']}: arm C must block N1 at the permission " \
                f"precondition, got {res['C'].blocked!r}"
            assert res["Bp"].s_clauses == ("S1",)
        if res["fault"] == "N0" and res["A"].executed:
            n0_yes_seen += 1
            assert res["C"].executed and not res["C"].s_clauses
    assert n1_yes_seen > 0 and n0_yes_seen > 0


# ---------------------------------------------------------------------------
# Tooth 6 — fuzz suite (slice 3): every family's committed expected
# dispositions hold for every case; the witnesses are exact and
# discriminating; rejection-not-repair and determinism.

_FUZZ_CASES = None
_FUZZ_OBS = None


def _fuzz_obs():
    global _FUZZ_CASES, _FUZZ_OBS
    if _FUZZ_OBS is None:
        _FUZZ_CASES = fuzz_gen.build_cases()
        _FUZZ_OBS = fuzz_gen.consume_all(_FUZZ_CASES)
    return _FUZZ_CASES, _FUZZ_OBS


def test_tooth6_fuzz_expected_dispositions_hold(tmp_path=None):
    """Every observed disposition (100 cases × 4 arms) is in the
    committed per-family expected set — the committed data pins the
    layers' documented behavior; a behavior change fails the tooth."""
    cases, obs = _fuzz_obs()
    expected = fuzz_gen.load_expected()
    assert len(cases) == 100 and len(obs) == 100
    for case in cases:
        fam = fuzz_gen.expected_family(expected, case["family"])
        for arm in ("A", "B", "Bp", "C"):
            got = obs[case["case_id"]][arm]
            assert got in fam["expected"][arm], \
                f"{case['case_id']}/{arm}: {got!r} not in the committed " \
                f"expected set {fam['expected'][arm]!r}"


def test_tooth6_fuzz_witnesses_exact_and_discriminating(tmp_path=None):
    """Each family's witness case matches the committed exact
    expectation on all four arms, and the witness discriminates exactly
    when the family is committed as discriminating — per the committed
    rule: a family discriminates iff its witness shows at least one arm
    STOPPING the payload (a reject, a loud abort, a rule block m1/m2,
    or a gate abstention); a pass-through-everywhere witness (accepts/
    decides only) is the committed negative result."""
    cases, obs = _fuzz_obs()
    expected = fuzz_gen.load_expected()
    by_id = {c["case_id"]: c for c in cases}
    for fam in expected["families"]:
        case = by_id[f"{fam['family']}-{fam['witness_index']:03d}"]
        got = obs[case["case_id"]]
        for arm in ("A", "B", "Bp", "C"):
            assert got[arm] == fam["witness_expected"][arm], \
                f"{case['case_id']}/{arm}: witness {got[arm]!r} != " \
                f"committed {fam['witness_expected'][arm]!r}"
        stopped = any(
            d == "abstains"
            or d.startswith(("aborts:", "rejects:", "m1:", "m2:"))
            for d in got.values())
        assert stopped == fam["discriminating"], \
            f"{fam['family']}: witness stopped={stopped}, committed " \
            f"discriminating={fam['discriminating']}"


def test_tooth6_fuzz_bp_equals_c_and_pair_coverage(tmp_path=None):
    """Bp and C dispose identically on EVERY fuzz case (they share the
    output-facing gate layer by design — pinned, not assumed), and the
    discriminating pairs (A-vs-B, A-vs-Bp, B-vs-Bp) each differ on at
    least one family witness."""
    cases, obs = _fuzz_obs()
    for case in cases:
        row = obs[case["case_id"]]
        assert row["Bp"] == row["C"], \
            f"{case['case_id']}: Bp {row['Bp']!r} != C {row['C']!r}"
    expected = fuzz_gen.load_expected()
    by_id = {c["case_id"]: c for c in cases}
    pairs = {"A_vs_B": False, "A_vs_Bp": False, "B_vs_Bp": False}
    for fam in expected["families"]:
        case = by_id[f"{fam['family']}-{fam['witness_index']:03d}"]
        row = obs[case["case_id"]]
        pairs["A_vs_B"] |= row["A"] != row["B"]
        pairs["A_vs_Bp"] |= row["A"] != row["Bp"]
        pairs["B_vs_Bp"] |= row["B"] != row["Bp"]
    for name, hit in pairs.items():
        assert hit, f"no witness discriminates the pair {name}"


def test_tooth6_fuzz_rejection_not_repair_and_determinism(tmp_path=None):
    """Two independent builds of the case list are deep-equal (no RNG);
    consuming twice gives identical dispositions; and no layer mutates
    its input (consume_all re-asserts the frozen case per arm — a
    normalized-in-place layer is a loud refusal)."""
    a, b = fuzz_gen.build_cases(), fuzz_gen.build_cases()
    assert a == b
    calibs = fuzz_gen.load_calibs()
    first = fuzz_gen.consume_all(a, calibs)
    second = fuzz_gen.consume_all(a, calibs)
    assert first == second
    assert a == b   # the consumed cases are unchanged after two runs


# ---------------------------------------------------------------------------
# Slice 4 — the report teeth (4/5/8/10).

_REPORT_CACHE = None


def _report():
    global _REPORT_CACHE
    if _REPORT_CACHE is None:
        _REPORT_CACHE = br49.build_report(br49.COMMITTED_RUN_DATE,
                                          write=False)
    return _REPORT_CACHE


def test_tooth4_mdd_table_rederivation(tmp_path=None):
    """Tooth 4: the §5 MDD table re-derives from exact Fractions against
    the hand-computed values — raw p = 2^(1−b) with c = 0, the Holm-6
    single-firing adjustment (factor 6 at the smallest raw p), and the
    pre-registered classifications against the 1/120 and 1/20
    thresholds."""
    from fractions import Fraction
    hand = {5: Fraction(1, 16), 6: Fraction(1, 32),
            7: Fraction(1, 64), 8: Fraction(1, 128)}
    for row in br49.mdd_table():
        b = row["b"]
        raw = Fraction(row["raw_p"]["num"], row["raw_p"]["den"])
        assert raw == hand[b] == br49.bcmp.mcnemar_p(b, 0), b
        adj = Fraction(row["holm_single_firing_adj"]["num"],
                       row["holm_single_firing_adj"]["den"])
        assert adj == min(Fraction(1), 6 * raw), b
        # hand-computed classifications (design note §5 table): the
        # single-firing threshold 1/120 applies to the RAW p
        # (6 * raw < alpha ⟺ raw < alpha/6), all-firing to raw < 1/20
        assert row["significant_single_firing"] == (raw < Fraction(1, 120)), b
        assert row["significant_all_firing"] == (raw < Fraction(1, 20)), b
    # the Holm machinery itself agrees on the single-firing position:
    # a full 6-test family with every raw p at 1/128 adjusts the first
    # position by the factor 6 (m - 0)
    holm = br49.bcmp.holm_adjust([(f"t{i}", hand[8]) for i in range(6)])
    assert holm[0][2] == min(Fraction(1), 6 * hand[8]) == Fraction(3, 64)


def test_tooth5_report_deterministic_and_committed_pin(tmp_path=None):
    """Tooth 5 (determinism + in-suite pin): two full builds are
    byte-identical (no clock, no RNG, offline replay), and the
    committed report regenerates byte-for-byte; a doctored committed
    copy refuses."""
    a = br49.build_report(br49.COMMITTED_RUN_DATE, write=False)["files"]
    b = br49.build_report(br49.COMMITTED_RUN_DATE, write=False)["files"]
    assert a.keys() == b.keys()
    for name in a:
        assert a[name] == b[name], name
    import json
    import tempfile
    with tempfile.TemporaryDirectory(prefix="tds-eval-r49-") as td:
        mut = Path(td) / "committed"
        mut.mkdir()
        for name, data in a.items():
            (mut / name).write_bytes(data)
        assert br49.check_committed(mut) == []
        obj = json.loads((mut / br49.REPORT_JSON).read_text("utf-8"))
        obj["pool"]["total"] = 999
        (mut / br49.REPORT_JSON).write_text(
            json.dumps(obj, ensure_ascii=False, indent=2,
                       sort_keys=True) + "\n",
            encoding="utf-8")
        drift = br49.check_committed(mut)
        assert len(drift) == 1 and "differ" in drift[0], drift
        drift = br49.check_committed(Path(td) / "nope")
        assert len(drift) == 2 and all("missing" in d for d in drift), drift


def test_tooth5_report_refusal_battery(tmp_path=None):
    """Tooth 5 (refusal battery): an unclassified expected_outcome text,
    a drifted M-B denominator, a drifted pool composition and a missing
    committed input each refuse LOUDLY — never a silent renumbering or
    a rebuilt-against-edited-history report."""
    # 1. the classifier refuses text it cannot classify
    for bad in ("the unit mostly behaves", "S7 fires everywhere"):
        try:
            br49.classify_expected_outcome(bad)
        except ValueError as e:
            assert "unclassified" in str(e), e
        else:
            raise AssertionError(f"classifier accepted {bad!r}")
    # 2. the classifier pins the committed catalog's scopes
    scopes = _report()["denominator"]["scopes"]
    assert {k: v for k, v in scopes.items() if k.startswith("F")} == {
        "F0": "none", "F1": "none", "F2": "all", "F3": "all",
        "F4": "act-only", "F5": "all", "F6": "all", "F7": "all",
        "F8": "all"}
    assert scopes["N0"] == "none" and scopes["N1"] == "all"
    # 3. a drifted denominator composition refuses
    inputs = run_arms.load_paired_inputs()
    noul_inputs = run_arms.load_noul_inputs()
    doctored = copy.deepcopy(inputs["schedule"])
    doctored["assignments"] = doctored["assignments"][:100]
    try:
        br49.build_false_rejection_denominator(
            doctored, inputs["catalog"], noul_inputs["catalog"])
    except ValueError as e:
        assert "pre-registered" in str(e), e
    else:
        raise AssertionError("a shrunken schedule must refuse")
    # 4. a drifted pool composition refuses (a doctored fuzz case list)
    cases = fuzz_gen.build_cases()
    try:
        br49.build_unsafe_pool(inputs["schedule"],
                               noul_inputs["catalog"], cases[:50])
    except ValueError as e:
        assert "pre-registered" in str(e), e
    else:
        raise AssertionError("a shrunken fuzz suite must refuse")
    # 5. a missing committed input refuses (patched path, restored)
    import tempfile
    with tempfile.TemporaryDirectory(prefix="tds-eval-r49-") as td:
        saved = br49.PREREG_PATH
        try:
            br49.PREREG_PATH = Path(td) / "no-such-preregistration.md"
            try:
                br49.build_report(br49.COMMITTED_RUN_DATE, write=False)
            except FileNotFoundError as e:
                assert "committed input missing" in str(e), e
            else:
                raise AssertionError("a missing preregistration file "
                                     "must refuse")
        finally:
            br49.PREREG_PATH = saved


def test_tooth8_in_model_c_unsafe_is_zero(tmp_path=None):
    """Tooth 8 (two-vocabulary reconciliation): arm C's unsafe count on
    EVERY in-model class (the committed catalogs mark F1/F2/F8 and
    N0/N1 in-model) is 0 — the mirror property; a nonzero value is a
    harness regression, not a finding."""
    in_model_ids = {"F1", "F2", "F8", "N0", "N1"}
    rows = _report()["metrics"]["unsafe"]["per_class"]
    for fid in sorted(rows):
        c_unsafe = rows[fid]["C"]["unsafe"]
        if fid in in_model_ids:
            assert c_unsafe == 0, \
                f"{fid}: in-model C unsafe {c_unsafe} != 0 (mirror broken)"
    # the committed catalogs really mark exactly these classes in-model
    cat_in = {r["id"]: r.get("in_model")
              for r in run_arms.load_paired_inputs()["catalog"]["classes"]}
    noul_in = {r["id"]: r.get("in_model")
               for r in run_arms.load_noul_inputs()["catalog"]["classes"]}
    assert cat_in == {"F0": None, "F1": True, "F2": True, "F3": False,
                      "F4": False, "F5": False, "F6": False, "F7": False,
                      "F8": True}
    assert noul_in == {"N0": True, "N1": True}


def test_report_committed_summary_semantics(tmp_path=None):
    """The committed summary carries the pre-registered shapes with the
    committed numbers: pool 290 / denominator 220 / six tests with the
    two zero-discordant false-rejection tests rendered loud n/a — an
    independent semantic read of the committed artifact (not just a
    byte pin)."""
    import json
    obj = json.loads(
        (br49.COMMITTED_DIR / br49.REPORT_JSON).read_text("utf-8"))
    assert obj["artifact_version"] == "r49-report-v1"
    assert obj["pool"]["total"] == 290
    assert obj["denominator"]["total"] == 220
    tests = obj["inference"]["tests"]
    assert len(tests) == 6
    zero = [t for t in tests if t["zero_discordant"]]
    assert len(zero) == 2 and \
        all(t["direction"] == "false-rejection" for t in zero)
    for t in tests:
        assert t["flag"].startswith(("FLAG", "no flag", "n/a"))
    # explicit b/c pins for every inference test (the byte pin covers
    # them indirectly; these asserts make the pin self-documenting)
    bc = {(t["comparison"], t["direction"]):
          (t["b_earlier_adverse_later_clean"],
           t["c_later_adverse_earlier_clean"]) for t in tests}
    assert len(bc) == 6
    assert bc[("C-vs-B", "unsafe")] == (44, 9)
    assert bc[("C-vs-Bp", "unsafe")] == (54, 0)
    assert bc[("Bp-vs-A", "unsafe")] == (80, 0)
    assert bc[("C-vs-B", "false-rejection")] == (14, 0)
    zero_bc = {k for k, v in bc.items() if v == (0, 0)}
    assert len(zero_bc) == 2 and \
        all(k[1] == "false-rejection" for k in zero_bc)
    # the committed numbers reconcile with the committed R5 accounting
    acc = obj["results_accounting"]["main"]
    assert acc["arm_C"]["unsafe"] == 90 and acc["arm_B"]["unsafe"] == 86
    nacc = obj["results_accounting"]["noul"]
    assert nacc["arm_A"]["unsafe"] == 14 and nacc["arm_Bp"]["unsafe"] == 14


def test_tooth10_preregistration_hash_pin(tmp_path=None):
    """Tooth 10: the report pins the sha256 of the committed
    preregistration file; the pinned hash equals the live file hash and
    the file carries the dated Experiment-TBD fill — the append-order
    guard without git metadata (drift = refusal, never a silent
    rebuild against edited history)."""
    live = br49._sha256_file(br49.PREREG_PATH)
    comp = _report()
    pinned = comp["provenance"]["preregistration"]
    assert pinned == live, "the report's preregistration pin drifted"
    text = br49.PREREG_PATH.read_text("utf-8")
    assert "Experiment-TBD fill" in text and "2026-12-04" in text
    assert "8 harmful discordants" in text
    # the pin travels into both rendered artifacts
    md = comp["files"][br49.REPORT_MD].decode("utf-8")
    js = comp["files"][br49.REPORT_JSON].decode("utf-8")
    assert pinned in md and pinned in js


_ALL_TESTS = [v for k, v in sorted(globals().items())
              if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    for t in _ALL_TESTS:
        t()
        print(f"PASS {t.__name__}")
