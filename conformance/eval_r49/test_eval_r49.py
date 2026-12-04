#!/usr/bin/env python3
"""R49 teeth (issue #58 slices 1–2).

Slice 1 delivered the B' half of tooth 2 and all of tooth 3; slice 2
delivers the runner teeth:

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
from arm_middleware import (  # noqa: E402
    BLOCK_M1, BLOCK_M2, BLOCK_M3, BLOCK_M4, BLOCK_M5,
    CHECKS, RULES, TAU_MW, middleware_filter)
import schedule as r5_schedule  # noqa: E402  (scenario domain builder)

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
import run_arms  # noqa: E402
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
    """Tooth 9 (runtime half, probed directly): a network event inside
    the guard raises the offline-only refusal; outside the guard the
    same lookup is unimpeded (the guard is scoped, not sticky)."""
    import socket
    try:
        with run_arms.offline_guard():
            socket.getaddrinfo("localhost", 80)
    except RuntimeError as e:
        assert "offline-only invariant" in str(e)
    else:
        raise AssertionError("the offline guard must refuse a network event")
    socket.getaddrinfo("localhost", 80)   # outside: no refusal


def test_tooth9_no_network_imports_in_harness_modules(tmp_path=None):
    """Tooth 9 (static half): no top-level network import in any harness
    module of the four-arm replay — the runtime guard is the enforcing
    half, this is the import-surface half."""
    pattern = re.compile(
        r"^(?:import|from)\s+(socket|urllib|http|requests|ftplib|smtplib"
        r"|telnetlib|xmlrpc)\b", re.MULTILINE)
    for mod in (run_arms, arm_middleware, arm_contracts, r5_runner,
                r5_schedule, sandbox, adapter):
        hit = pattern.search(inspect.getsource(mod))
        assert not hit, f"{mod.__name__}: network import {hit.group(0)!r}"


_ALL_TESTS = [v for k, v in sorted(globals().items())
              if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    for t in _ALL_TESTS:
        t()
        print(f"PASS {t.__name__}")
