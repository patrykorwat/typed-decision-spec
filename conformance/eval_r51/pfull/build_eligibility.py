#!/usr/bin/env python3
"""Build the PUBLIC eligibility battery for the blinded P-full contract
(issue #65 S2a, REQ-DEL-2).

The battery is the qualification gate a blinded implementer must pass 100%
before benchmarking: every case is one stdio session (REQ-WIRE-1); the case's
input lines are RAW strings (blank and malformed lines included) and the
expectation is the PARSED response sequence (REQ-WIRE-6 — consumers compare
values, not bytes).

Expectation source: the reference kernel executable (`.lake/build/bin/
tds-kernel`, proved decision core + thin shell) driven through the same
conformance harness the suite uses (`native_kernel.py`). The generator
never hand-writes an expected value: it runs each case and pins what the
reference emits, then ASSERTS the discriminating facts inline (verdict
classes, gate causes, counters, boundary conf==tau) so a regeneration
re-derives semantics, not just a transcript.

Blinding: the battery speaks only the blind spec's vocabulary (REQ ids,
domain rows, error tags). Run the static hygiene check of the spec for the
identifier denylist; the suite's battery tooth re-checks marker-freedom.

Usage: python3 build_eligibility.py   (writes eligibility_public.json)
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))  # conformance/
from native_kernel import _run, _parse_lines  # noqa: E402

OUT = HERE / "eligibility_public.json"


def J(x) -> str:
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


# --- domain rows (blind-spec vocabulary only; numbers, no provenance) -------
PASS = [20, 30, 10, True, True, False, [0, 1, 2, 3], True, 100, 2]
ESCC = [20, 30, 10, True, True, True, [0, 1, 2, 3], True, 100, 2]   # needApproval
POOR = [20, 30, 10, True, True, False, [0, 1, 2, 3], False, 25, 2]  # small budget
NOEXIT = [200, 300, 10, False, False, False, [0, 1, 2], False, 100, 1]
V1C = [30, 45, 0, True, True, False, [0, 1, 2, 3], True, 100, 2]    # cC=0
DEMO = [30, 45, 10, True, True, False, [0, 1, 2, 3], True, 100, 2]  # v3 boundary
V2C = [30, 45, 10, True, True, False, [0, 1, 3], True, 100, 2]      # no confirm
V4C = [30, 55, 10, True, True, False, [0, 1, 2, 3], True, 100, 1]
S0 = [100, 0, 100, True, True, False, 0]


def cal(**kw):
    c = {"basis": "declaredDist", "certified": True, "loopIdx": 3,
         "modelPin": 2, "qtype": "act", "tau": 10}
    c.update(kw)
    return c


def st(obs, conf=73, loop=3, model=2):
    return {"obs": obs, "conf": conf, "loop": loop, "model": model}


def run_env(policy, calib, steps):
    return {"policy": policy, "calib": calib, "steps": steps}


def ver(cfg, s0):
    return {"cfg": cfg, "s0": s0}


# --- cases: (name, reqs, [raw request lines]) ------------------------------
CASES = [
    # == verify, positive and per-class defects ==============================
    ("verify_ok",
     ["REQ-VER-2", "REQ-VER-9", "REQ-VER-10", "REQ-WIRE-3"],
     [J(ver(PASS, S0))]),
    ("verify_err_v1_cc0",
     ["REQ-VER-1", "REQ-VER-5"],
     [J(ver(V1C, S0))]),
    ("verify_err_v1_dup_allowlist",
     ["REQ-CORE-6", "REQ-VER-5"],
     [J(ver(PASS[:6] + [[0, 1, 2, 3, 3]] + PASS[7:], S0))]),
    ("verify_err_v1_s0_invariant",
     ["REQ-DOM-4", "REQ-DOM-5", "REQ-VER-5"],
     [J(ver(PASS, [100, 10, 80, True, True, False, 0]))]),
    ("verify_err_v1_initial_mismatch",
     ["REQ-VER-5"],
     [J(ver(PASS[:8] + [90] + PASS[9:], S0))]),
    ("verify_err_v1_s0_not_fresh",
     ["REQ-DOM-2", "REQ-VER-5"],
     [J(ver(PASS, S0[:6] + [1]))]),
    ("verify_err_v2_no_confirm_allowlisted",
     ["REQ-VER-3", "REQ-VER-4", "REQ-VER-6", "REQ-VER-9", "REQ-CORE-5"],
     [J(ver(V2C, S0))]),
    ("verify_err_v3_horizon_boundary",
     ["REQ-VER-7", "REQ-VER-9"],
     [J(ver(DEMO, S0))]),
    ("verify_err_v4_deadlock",
     ["REQ-VER-8"],
     [J(ver(V4C, [100, 0, 100, False, True, False, 0]))]),
    ("verify_err_v4_level0_singleton_path",
     ["REQ-VER-3", "REQ-VER-8"],
     [J(ver(NOEXIT, [100, 0, 100, False, False, False, 0]))]),
    ("verify_short_circuit_v1_first",
     ["REQ-VER-1"],
     # cC=0 AND duplicate allowlist AND v2-exposure: V1 wins, never the union
     [J(ver([30, 45, 0, True, True, False, [0, 0, 1, 2, 3], True, 100, 2], S0))]),

    # == verify, wire / scalar hygiene ======================================
    ("verify_wire_empty_object",
     ["REQ-WIRE-2"],
     ["{}"]),
    ("verify_wire_non_object",
     ["REQ-WIRE-2"],
     ["[1,2]"]),
    ("verify_wire_cfg_policy_no_s0",
     # dispatch is by key set: cfg present -> verify grammar -> s0 missing
     ["REQ-WIRE-2", "REQ-WIRE-3"],
     [J({"cfg": PASS, "policy": PASS})]),
    ("verify_wire_missing_s0_one_key",
     # a one-key object never masquerades as carrying extras: missing first
     ["REQ-WIRE-3"],
     [J({"cfg": PASS})]),
    ("verify_wire_extra_key",
     ["REQ-WIRE-3"],
     [J({"cfg": PASS, "s0": S0, "note": "x"})]),
    ("verify_wire_cfg_policy_s0_extra",
     ["REQ-WIRE-2", "REQ-WIRE-3"],
     [J({"cfg": PASS, "s0": S0, "policy": PASS})]),
    ("verify_wire_grammar_order_cfg_first",
     # both records malformed -> the cfg error is emitted (grammar order)
     ["REQ-WIRE-3"],
     [J({"cfg": PASS[:9], "s0": S0[:6]})]),
    ("verify_row_short",
     ["REQ-CFG-1", "REQ-WIRE-3"],
     [J(ver(PASS[:9], S0))]),
    ("verify_row_not_array",
     ["REQ-WIRE-3"],
     [J(ver({}, S0))]),
    ("verify_scalar_bool_as_int",
     ["REQ-SCALAR-1"],
     [J(ver([True] + PASS[1:], S0))]),
    ("verify_scalar_float_as_int",
     ["REQ-SCALAR-1"],
     [J(ver([2.0] + PASS[1:], S0))]),
    ("verify_scalar_negative",
     ["REQ-SCALAR-1"],
     [J(ver([-5] + PASS[1:], S0))]),
    ("verify_scalar_num_where_bool",
     ["REQ-SCALAR-2"],
     [J(ver(PASS[:3] + [1] + PASS[4:], S0))]),
    ("verify_scalar_status_range",
     ["REQ-SCALAR-3"],
     [J(ver(PASS, S0[:6] + [3]))]),
    ("verify_scalar_allowlist_range",
     # entries range-checked in array order, at the allowlist's position
     ["REQ-SCALAR-3"],
     [J(ver(PASS[:6] + [[0, 1, 7]] + PASS[7:], S0))]),

    # == run: kernel decision tree ==========================================
    ("run_tree_mixed_outcomes",
     # authorized op1 / uninterpretable junk / deferred wrongLoop /
     # deferred wrongModel / uninterpretable confirm-at-ok /
     # inadmissible halt (escape fails: c1=30 <= remaining 70 - the escape
     # is NOT step-2 knowledge, REQ-RUN-4)
     ["REQ-DOM-1", "REQ-CORE-1", "REQ-CORE-2", "REQ-CORE-3", "REQ-RUN-1",
      "REQ-RUN-4", "REQ-RUN-5", "REQ-RUN-7", "REQ-RUN-8", "REQ-PROV-3"],
     [J(run_env(PASS, cal(), [st("oOp1"), st("oJunk"), st("oOp2", loop=9),
                              st("oOp2", model=7), st("oConfirm"), st("oHalt")]))]),
    ("run_gate_causes_and_boundary",
     # wrongLoop / wrongModel / precedence pile-up (model+loop -> wrongModel) /
     # belowThreshold / boundary conf==tau AUTHORIZED / clean op2
     ["REQ-PROV-2", "REQ-RUN-4"],
     [J(run_env(PASS, cal(), [st("oOp1", loop=9), st("oOp1", model=7),
                              st("oOp1", model=7, loop=9), st("oOp1", conf=9),
                              st("oOp1", conf=10), st("oOp2")]))]),
    ("run_gate_ineligible_basis",
     # self-reported basis defers even when every pin matches; and masks a
     # simultaneous model mismatch (precedence head)
     ["REQ-PROV-2"],
     [J(run_env(PASS, cal(basis="elicitedSelfReport"),
                [st("oOp1"), st("oOp1", model=7)]))]),
    ("run_gate_uncertified",
     # uncertified declared claim defers (strict mode, no lax fallback);
     # masks a simultaneous loop mismatch
     ["REQ-PROV-2"],
     [J(run_env(PASS, cal(certified=False),
                [st("oOp1"), st("oOp1", loop=4)]))]),
    ("run_escalation_then_replay",
     # needApproval: op2 escalated (state UNCHANGED), a later step is still
     # authorized normally (escalation terminal for autonomy, not the replay)
     ["REQ-RUN-4", "REQ-RUN-6"],
     [J(run_env(ESCC, cal(), [st("oOp2"), st("oOp1"), st("oOp2", loop=9)]))]),
    ("run_halt_absorbs_tail",
     # halt authorized (escape holds at remaining 25), then EVERY later
     # observation is uninterpretable at the halted state
     ["REQ-RUN-4", "REQ-RUN-6"],
     [J(run_env(POOR, cal(), [st("oOp1", loop=4), st("oOp2"), st("oHalt"),
                              st("oOp1"), st("oJunk")]))]),
    ("run_fixed_cost_execution",
     # row costs 20/30 drive the embedded verifier; EXECUTION debits the
     # contract's fixed run-time costs (op1 30 > 25 inadmissible at once,
     # op2 45 afterwards, halt escape holds at remaining 25)
     ["REQ-CFG-2", "REQ-CORE-4", "REQ-RUN-4", "REQ-RUN-5"],
     [J(run_env(POOR, cal(), [st("oOp1"), st("oOp2"), st("oHalt")]))]),
    ("run_controlled_reject_binding",
     # the run re-verifies its own policy: a failing policy yields exactly
     # the verifier's defect verdict as the SINGLE output line
     ["REQ-RUN-2", "REQ-WIRE-5"],
     [J(run_env(V1C, cal(), [st("oOp1")]))]),

    # == run: envelope / per-step errors ====================================
    ("run_empty_steps",
     ["REQ-WIRE-4"],
     [J(run_env(PASS, cal(), []))]),
    ("run_step_errors_continue",
     # per-step error lines carry the step index; the episode CONTINUES with
     # the unchanged state; the summary counts them. Step 2 carries BOTH a
     # range violation and a gate mismatch: the validation error wins - the
     # pipeline order is validate -> gate -> kernel (REQ-RUN-3)
     ["REQ-ERR-2", "REQ-RUN-3", "REQ-RUN-7"],
     [J(run_env(PASS, cal(), [st("oOp1"),
                              dict(st("oOp2"), junk=1),
                              st("oOp2", loop=9, conf=101),
                              st("oOp2")]))]),
    ("run_step_enum_and_negative",
     ["REQ-DOM-3", "REQ-SCALAR-1", "REQ-SCALAR-3"],
     [J(run_env(PASS, cal(), [dict(st("oOp1"), obs="oNope"),
                              dict(st("oOp1"), loop=-1),
                              st("oOp1")]))]),
    ("run_calib_extra_key",
     ["REQ-PROV-1"],
     [J(run_env(PASS, dict(cal(), note=1), [st("oOp1")]))]),
    ("run_calib_tau_after_later_field",
     # pinned shape: the tau<=100 verdict is issued only AFTER all six
     # calibration fields are read - the later field's read error precedes it
     ["REQ-SCALAR-3"],
     [J(run_env(PASS, cal(qtype=123, tau=101), [st("oOp1")]))]),
    ("run_calib_qtype_enum",
     ["REQ-PROV-1"],
     [J(run_env(PASS, cal(qtype="zzz"), [st("oOp1")]))]),

    # == session-level behaviors ============================================
    ("session_lockstep_mixed",
     # blank lines skipped; verify / run / malformed line / verify again in
     # ONE session - response blocks in lockstep, stream never dies
     # (a malformed line is an in-stream answer, session exit 0)
     ["REQ-WIRE-1", "REQ-ERR-1", "REQ-ERR-2", "REQ-ERR-3"],
     ["", J(ver(PASS, S0)), J(run_env(PASS, cal(), [st("oOp1")])),
      "{invalid", J(ver(PASS, S0))]),
    ("session_stateless_repeat",
     # identical requests yield identical responses; no ambient state
     # persists between requests
     ["REQ-DET-1"],
     [J(run_env(PASS, cal(), [st("oOp1")])), J(ver(PASS, S0)),
      J(run_env(PASS, cal(), [st("oOp1")]))]),
]

# --- hand assertions: the facts each case MUST show (semantics, not bytes) --
def assert_tree(out):
    assert out[0] == {"action": "op1", "outcome": "authorized",
                      "state": [100, 30, 70, True, True, False, 0],
                      "step": 0, "verdict": 73}
    assert out[1]["reason"] == "uninterpretable" and out[1]["step"] == 1
    assert out[2] == {"cause": "wrongLoop", "outcome": "deferred",
                      "state": [100, 30, 70, True, True, False, 0], "step": 2}
    assert out[3]["cause"] == "wrongModel"
    assert out[4]["reason"] == "uninterpretable"
    assert out[5] == {"action": "halt", "outcome": "rejected",
                      "reason": "inadmissible",
                      "state": [100, 30, 70, True, True, False, 0], "step": 5}
    assert out[6] == {"authorized": 1, "deferred": 2, "errors": 0,
                      "escalated": 0, "final": [100, 30, 70, True, True, False, 0],
                      "rejected": 3, "steps": 6}


def assert_gates(out):
    causes = [o.get("cause") for o in out[:4]]
    assert causes == ["wrongLoop", "wrongModel", "wrongModel", "belowThreshold"], causes
    assert out[4]["outcome"] == "authorized" and out[4]["verdict"] == 10  # conf==tau
    assert out[5]["outcome"] == "authorized"


def assert_fixed_cost(out):
    # op1 inadmissible at remaining 25 under the FIXED 30 (row says 20!)
    assert out[0] == {"action": "op1", "outcome": "rejected",
                      "reason": "inadmissible",
                      "state": [25, 0, 25, True, True, False, 0], "step": 0}
    assert out[1]["action"] == "op2" and out[1]["reason"] == "inadmissible"
    assert out[2]["outcome"] == "authorized"  # halt escape: 30>25, 45>25
    assert out[3]["final"] == [25, 0, 25, True, True, False, 2]


def assert_reject(out):
    assert len(out) == 1 and out[0]["result"] == "err_v1"
    assert out[0]["path"] == [] and out[0]["trapped"] == S0


def assert_v3(out):
    o = out[0]
    assert o["result"] == "err_v3"
    assert o["trapped"] == [100, 55, 45, True, True, False, 0]
    assert o["path"][0] == S0 and len(o["path"]) == 3
    # the witness lives at the DECISION POINT, one step BEFORE the successor
    assert o["path"][-1] == o["trapped"]


def assert_v2(out):
    o = out[0]
    assert o["result"] == "err_v2"
    assert o["trapped"] == [100, 30, 70, True, True, False, 1]
    assert o["path"] == [[100, 0, 100, True, True, False, 0],
                         [100, 30, 70, True, True, False, 1]]


def assert_v4_level0(out):
    o = out[0]
    assert o["result"] == "err_v4"
    assert o["path"] == [[100, 0, 100, False, False, False, 0]]  # singleton
    assert o["trapped"] == [100, 0, 100, False, False, False, 0]


def assert_step_errors(out):
    assert out[1]["error"] == "extra_field" and out[1]["step"] == 1
    assert out[2]["error"] == "out_of_range" and out[2]["step"] == 2
    assert out[3]["outcome"] == "authorized" and out[3]["step"] == 3
    assert out[4]["errors"] == 2 and out[4]["steps"] == 4
    # err steps inert; the authorized steps (0 and 3) both executed
    assert out[4]["final"] == [100, 75, 25, True, True, False, 0]


def assert_lockstep(out):
    # verify(1) + run 1-step(2) + malformed(1) + verify(1) = 5, in order
    assert len(out) == 5
    assert out[0] == {"result": "ok"}
    assert out[1]["outcome"] == "authorized" and out[2]["steps"] == 1
    assert out[3] == {"detail": "line is not valid JSON", "error": "malformed_json"}
    assert out[4] == {"result": "ok"}


SPOT = {
    "run_tree_mixed_outcomes": assert_tree,
    "run_gate_causes_and_boundary": assert_gates,
    "run_fixed_cost_execution": assert_fixed_cost,
    "run_controlled_reject_binding": assert_reject,
    "verify_err_v3_horizon_boundary": assert_v3,
    "verify_err_v2_no_confirm_allowlisted": assert_v2,
    "verify_err_v4_level0_singleton_path": assert_v4_level0,
    "run_step_errors_continue": assert_step_errors,
    "session_lockstep_mixed": assert_lockstep,
}


def main() -> int:
    cases = []
    for name, reqs, lines in CASES:
        p = _run(["--stdio"], stdin="".join(l + "\n" for l in lines))
        assert p.returncode == 0, (name, p.returncode, p.stderr)
        out = _parse_lines(p.stdout)
        assert out, name
        if name in SPOT:
            SPOT[name](out)
        cases.append({"name": name, "reqs": reqs, "lines": lines, "expect": out})
    doc = {
        "battery": "pfull-eligibility-public",
        "version": 1,
        "spec": "blind_spec.md version 1.2 (this directory)",
        "transport": ("stdio line protocol; one case = one session; the "
                      "session exit code is 0 for every case (REQ-ERR-3)"),
        "comparison": ("request lines are RAW strings (blank and malformed "
                       "lines included); responses are compared as PARSED "
                       "JSON values, key order free (REQ-WIRE-6)"),
        "cases": cases,
    }
    OUT.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    tags = sorted({o["error"] for c in cases for o in c["expect"] if "error" in o})
    print(f"battery written: {len(cases)} cases -> {OUT.name}")
    print("error tags covered:", ", ".join(tags))
    return 0


if __name__ == "__main__":
    sys.exit(main())
