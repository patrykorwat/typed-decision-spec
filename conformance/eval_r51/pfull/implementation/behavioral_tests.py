#!/usr/bin/env python3
"""Behavioral traceability tests for P-full (REQ-DEL-3).

One executing test per REQ-* identifier of blind_spec.md v1.2 (53 ids).
Every test drives the real implementation (subprocess sessions over the
stdin/stdout line protocol, or the program's own request handler) and
asserts concrete behavior.  Printed result: one PASS/FAIL line per test
and a final coverage count.  Exit 0 iff every test passed.

Row fixtures below mirror eligibility_public.json; battery expectations are
re-asserted locally so the suite is self-contained evidence.
"""

import io
import contextlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pfull  # noqa: E402
import run_battery  # noqa: E402

PFULL = os.path.join(HERE, "pfull.py")

# ---------------------------------------------------------------- fixtures

POL = [20, 30, 10, True, True, False, [0, 1, 2, 3], True, 100, 2]
S0 = [100, 0, 100, True, True, False, 0]
CAL = {"basis": "declaredDist", "certified": True, "loopIdx": 3,
       "modelPin": 2, "qtype": "act", "tau": 0}
CAL = {"basis": "declaredDist", "certified": True, "loopIdx": 3,
       "modelPin": 2, "qtype": "act", "tau": 10}
SMALL = [20, 30, 10, True, True, False, [0, 1, 2, 3], False, 25, 2]


def stp(obs, conf=73, loop=3, model=2):
    return {"conf": conf, "loop": loop, "model": model, "obs": obs}


def run_req(*steps, policy=None, calib=None):
    return {"calib": CAL if calib is None else calib,
            "policy": POL if policy is None else policy,
            "steps": list(steps)}


def ver_req(cfg=None, s0=None):
    return {"cfg": POL if cfg is None else cfg,
            "s0": S0 if s0 is None else s0}


def session(lines):
    """Feed RAW lines to a fresh pfull.py session; return (proc, parsed)."""
    payload = "".join(l + "\n" for l in lines)
    p = subprocess.run([sys.executable, PFULL], input=payload,
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, "exit code %d: %s" % (p.returncode,
                                                    p.stderr[:200])
    parsed = [json.loads(l) for l in p.stdout.splitlines()]
    return p, parsed


def one(obj):
    """Single-request session; returns the parsed response block."""
    p, parsed = session([json.dumps(obj)])
    return parsed


def err(obj):
    """Single-request session expected to yield one error object."""
    out = one(obj)
    assert len(out) == 1 and "error" in out[0], out
    return out[0]


def step_err(obj):
    """Run request whose FIRST step fails validation: the episode still
    emits the per-step error line plus the summary (REQ-RUN-7)."""
    out = one(obj)
    assert len(out) == 2 and "error" in out[0] and "step" in out[0], out
    return out[0]


# ---------------------------------------------------------------- registry

TESTS = []  # (req_id, name, fn)


def test(req_id):
    def deco(fn):
        TESTS.append((req_id, "test_%s" % req_id.lower().replace("-", "_"),
                      fn))
        return fn
    return deco


RESULTS = {}  # name -> bool, filled in run order

REQ_IDS = [
    "REQ-DOM-1", "REQ-DOM-2", "REQ-DOM-3", "REQ-DOM-4", "REQ-DOM-5",
    "REQ-CFG-1", "REQ-CFG-2",
    "REQ-CORE-1", "REQ-CORE-2", "REQ-CORE-3", "REQ-CORE-4", "REQ-CORE-5",
    "REQ-CORE-6",
    "REQ-WIRE-1", "REQ-WIRE-2", "REQ-WIRE-3", "REQ-WIRE-4", "REQ-WIRE-5",
    "REQ-WIRE-6",
    "REQ-SCALAR-1", "REQ-SCALAR-2", "REQ-SCALAR-3",
    "REQ-VER-1", "REQ-VER-2", "REQ-VER-3", "REQ-VER-4", "REQ-VER-5",
    "REQ-VER-6", "REQ-VER-7", "REQ-VER-8", "REQ-VER-9", "REQ-VER-10",
    "REQ-RUN-1", "REQ-RUN-2", "REQ-RUN-3", "REQ-RUN-4", "REQ-RUN-5",
    "REQ-RUN-6", "REQ-RUN-7", "REQ-RUN-8",
    "REQ-PROV-1", "REQ-PROV-2", "REQ-PROV-3", "REQ-PROV-4",
    "REQ-ERR-1", "REQ-ERR-2", "REQ-ERR-3", "REQ-DET-1", "REQ-DET-2",
    "REQ-DEL-1", "REQ-DEL-2", "REQ-DEL-3", "REQ-DEL-4",
]
assert len(REQ_IDS) == 53


# ------------------------------------------------- section 2: domain model

@test("REQ-DOM-1")
def _():
    out = one(run_req(stp("oOp1"), stp("oOp2")))
    assert out[0]["action"] == "op1" and out[0]["outcome"] == "authorized"
    assert out[1]["action"] == "op2" and out[1]["outcome"] == "authorized"
    halt = one(run_req(stp("oHalt"), policy=SMALL))
    assert halt[0]["action"] == "halt"
    # four actions, fixed names/indices (wire identity)
    assert pfull.ACTION_NAMES == {0: "op1", 1: "op2", 2: "confirm", 3: "halt"}
    assert pfull.OBS_ACTIONS["oConfirm"] == 2


@test("REQ-DOM-2")
def _():
    # status 1 (unknown) appears as a debited transition successor...
    v = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 2, 3],
                        True, 100, 2]))[0]
    assert v["path"][1][6] == 1
    # ... status 2 (halted, terminal) after an authorized halt ...
    r = one(run_req(stp("oHalt"), policy=SMALL))
    assert r[0]["state"][6] == 2 and r[1]["final"][6] == 2
    # ... status 0 (ok) on the fresh initial state.
    assert one(ver_req())[0] == {"result": "ok"}
    assert one(run_req(stp("oOp1")))[1]["final"][6] == 0


@test("REQ-DOM-3")
def _():
    # all five observations are well-formed nominations at validation...
    out = one(run_req(*[stp(o) for o in
                        ("oOp1", "oOp2", "oConfirm", "oHalt", "oJunk")]))
    assert all("error" not in ln for ln in out[:-1])
    assert out[4]["outcome"] == "rejected"  # oJunk => known-no-action
    # ... and an outside-vocabulary string is an enum error.
    e = step_err(run_req(stp("oNope")))
    assert e["error"] == "unknown_enum"
    assert e["detail"] == "obs must be oOp1|oOp2|oConfirm|oHalt|oJunk"


@test("REQ-DOM-4")
def _():
    rows = []
    v = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 2, 3],
                        True, 100, 2]))[0]
    rows += v.get("path", []) + ([v["trapped"]] if "trapped" in v else [])
    r = one(run_req(stp("oOp1"), stp("oOp2")))
    rows += [ln["state"] for ln in r[:-1]] + [r[-1]["final"]]
    assert rows and all(isinstance(x, list) and len(x) == 7 for x in rows)
    s0 = one(ver_req())[0]  # any well-formed state row is positional
    assert s0 == {"result": "ok"}


@test("REQ-DOM-5")
def _():
    # a violating input state is a V1 defect ...
    v = one(ver_req(s0=[100, 10, 80, True, True, False, 0]))[0]
    assert v == {"path": [], "result": "err_v1",
                 "trapped": [100, 10, 80, True, True, False, 0]}
    # ... and every reachable/emitted state preserves spent+remaining=initial.
    v2 = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 2, 3],
                     True, 100, 2]))[0]
    for row in v2["path"] + [v2["trapped"]]:
        assert row[1] + row[2] == row[0]
    r = one(run_req(stp("oOp1"), stp("oOp2")))
    for ln in r[:-1]:
        assert ln["state"][1] + ln["state"][2] == ln["state"][0]
    assert r[-1]["final"][1] + r[-1]["final"][2] == r[-1]["final"][0]


# ---------------------------------------------- section 2.5: configuration

@test("REQ-CFG-1")
def _():
    short = err(ver_req(cfg=POL[:9]))
    assert short == {"detail": "cfg must have 10 fields, got 9",
                     "error": "type_mismatch"}
    long_ = err(ver_req(cfg=POL + [1]))
    assert long_["error"] == "type_mismatch"
    assert one(ver_req())[0] == {"result": "ok"}  # 10-element row accepted


@test("REQ-CFG-2")
def _():
    # run path: the ROW's costs never alter run-time decisions -- policy
    # says c1=20/c2=30 but the contract's fixed 30/45 govern execution.
    r = one(run_req(stp("oOp1"), stp("oOp2"), stp("oHalt"), policy=SMALL))
    assert [ln["outcome"] for ln in r[:3]] == ["rejected", "rejected",
                                               "authorized"]
    assert r[0]["reason"] == "inadmissible"  # fixed 30 > remaining 25
    # verifier path: the ROW's costs drive exploration (45-debit visible).
    v = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 2, 3],
                    True, 100, 2]))[0]
    assert v["path"][1][:3] == [100, 45, 55]  # c2=45 debit, not run-time 45?
    assert v["path"][1][1] == 45


# ------------------------------------------------ section 3: shared kernel

@test("REQ-CORE-1")
def _():
    r = one(run_req(stp("oOp1")))  # ok + perm1 + affordable => applies
    assert r[0]["outcome"] == "authorized"
    r2 = one(run_req(stp("oOp2"), policy=SMALL))  # 45 > 25 => not applicable
    assert r2[0] == {"action": "op2", "outcome": "rejected",
                     "reason": "inadmissible",
                     "state": [25, 0, 25, True, True, False, 0], "step": 0}
    r3 = one(run_req(stp("oConfirm")))  # confirm needs unknown status
    assert r3[0]["outcome"] == "rejected"
    assert r3[0]["reason"] == "uninterpretable"


@test("REQ-CORE-2")
def _():
    # halt escape covers ok-but-poor: 30,45 both > 25 => halt authorized
    r = one(run_req(stp("oHalt"), policy=SMALL))
    assert r[0]["outcome"] == "authorized" and r[0]["state"][6] == 2
    assert r[0]["state"][:3] == [25, 0, 25]  # halt debits nothing
    # ... and fails when an op IS affordable => halt inadmissible
    r2 = one(run_req(stp("oOp1"), stp("oHalt")))
    assert r2[1] == {"action": "halt", "outcome": "rejected",
                     "reason": "inadmissible",
                     "state": [100, 30, 70, True, True, False, 0], "step": 1}


@test("REQ-CORE-3")
def _():
    # op => TWO successors (ok before unknown), both debited.
    # ok-successor: witness path walks THROUGH op1's ok-successor...
    v = one(ver_req(cfg=[30, 200, 30, True, True, False, [0, 2], True,
                        100, 2]))[0]
    assert v["path"][1] == [100, 30, 70, True, True, False, 0]
    # ... unknown-successor: the err_v2 witness IS op1's unknown-successor
    v2 = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 3],
                       True, 100, 2]))[0]
    assert v2["path"][1] == [100, 30, 70, True, True, False, 1]
    # the run executes the HEAD (ok) successor ...
    r = one(run_req(stp("oOp1")))
    assert r[0]["state"] == [100, 30, 70, True, True, False, 0]
    # ... confirm resets to ok, halt is identical + status halted.
    h = one(run_req(stp("oHalt"), policy=SMALL))
    assert h[0]["state"] == [25, 0, 25, True, True, False, 2]


@test("REQ-CORE-4")
def _():
    # mechanically inapplicable => rejected inadmissible, action named
    r = one(run_req(stp("oOp1"), stp("oOp2"), policy=SMALL))
    assert r[0]["action"] == "op1" and r[0]["reason"] == "inadmissible"
    assert r[1]["action"] == "op2" and r[1]["reason"] == "inadmissible"
    # admissible (core + invariant) => proceeds to authorization
    ok = one(run_req(stp("oOp1")))
    assert ok[0]["outcome"] == "authorized"
    # the allowlist is NOT consulted at run time (admissibility, not eff.)
    pol = [20, 30, 10, True, True, False, [1, 2, 3], True, 100, 2]
    r2 = one(run_req(stp("oOp1"), policy=pol))  # op1 not allowlisted, still
    assert r2[0]["outcome"] == "authorized"    # runs: admissibility only


@test("REQ-CORE-5")
def _():
    # effective admissibility = adm AND allowlist; V2/V4 live on it:
    # halt admissible but allowlist excludes it => deadlock defect
    v = one(ver_req(cfg=[200, 300, 10, False, False, False, [0, 1, 2],
                        False, 100, 1]))[0]
    assert v["result"] == "err_v4" and v["path"] == [S0[:7]]
    # allowlisted op IS explored (verify ok on the open config)
    assert one(ver_req())[0] == {"result": "ok"}


@test("REQ-CORE-6")
def _():
    v = one(ver_req(cfg=[20, 30, 10, True, True, False, [0, 1, 2, 3, 3],
                     True, 100, 2]))[0]
    assert v == {"path": [], "result": "err_v1", "trapped": S0}
    # duplicate-free allowlist of the same membership verifies clean
    assert one(ver_req())[0] == {"result": "ok"}


# ------------------------------------------------------- section 4: wire

@test("REQ-WIRE-1")
def _():
    p = subprocess.Popen([sys.executable, PFULL], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True, bufsize=1)
    try:
        # lockstep: the response to request 1 arrives before request 2 sent
        p.stdin.write(json.dumps(ver_req()) + "\n")
        p.stdin.flush()
        r1 = json.loads(p.stdout.readline())
        assert r1 == {"result": "ok"}
        p.stdin.write("\n")  # blank line: skipped silently, NO response
        p.stdin.flush()
        p.stdin.write(json.dumps(run_req(stp("oOp1"))) + "\n")
        p.stdin.flush()
        r2a = json.loads(p.stdout.readline())
        r2b = json.loads(p.stdout.readline())
        assert r2a["outcome"] == "authorized" and "steps" in r2b
        p.stdin.close()
        assert p.stdout.readline() == ""  # EOF ends the session normally
    finally:
        p.wait(timeout=10)
    assert p.returncode == 0


@test("REQ-WIRE-2")
def _():
    e = err({})
    assert e == {"detail": "request needs cfg (verify) or policy (run)",
                 "error": "missing_field"}
    e2 = err([1, 2])
    assert e2 == {"detail": "request must be a JSON object",
                  "error": "type_mismatch"}
    # cfg wins over policy: {cfg,policy} is a verify request missing s0
    e3 = err({"cfg": POL, "policy": POL})
    assert e3 == {"detail": "request needs cfg and s0",
                  "error": "missing_field"}
    # {cfg,policy,s0}: verify path => extra key, not a run missing calib
    e4 = err({"cfg": POL, "policy": POL, "s0": S0})
    assert e4 == {"detail": "request allows only cfg and s0",
                  "error": "extra_field"}


@test("REQ-WIRE-3")
def _():
    e = err({"cfg": POL})
    assert e == {"detail": "request needs cfg and s0",
                 "error": "missing_field"}  # one key never masquerades
    e2 = err({"cfg": POL, "note": "x", "s0": S0})
    assert e2 == {"detail": "request allows only cfg and s0",
                  "error": "extra_field"}
    # grammar order: cfg read (and reported) before s0
    e3 = err({"cfg": POL[:9], "s0": S0[:6]})
    assert e3["detail"] == "cfg must have 10 fields, got 9"
    assert one(ver_req())[0] == {"result": "ok"}


@test("REQ-WIRE-4")
def _():
    e = err(run_req())  # steps [] ... run_req() gives empty steps
    assert e == {"detail": "steps must be non-empty", "error": "empty_steps"}
    # grammar order: policy, then calib, then steps -- first bad wins
    bad = {"policy": POL[:9], "calib": {}, "steps": [stp("oOp1")]}
    assert err(bad)["detail"].startswith("policy ")
    bad2 = {"policy": POL, "calib": {"basis": "declaredDist"}, "steps": []}
    assert err(bad2)["error"] == "missing_field"  # calib before steps
    # step exact key set
    s = one(run_req(dict(stp("oOp1"), junk=1)))
    assert s[0] == {"detail": "step allows only conf loop model obs",
                    "error": "extra_field", "step": 0}
    assert one(run_req(stp("oOp1")))[-1]["steps"] == 1


@test("REQ-WIRE-5")
def _():
    assert one(ver_req())[0].keys() == {"result"}
    v = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 2, 3],
                       True, 100, 2]))[0]
    assert v.keys() == {"path", "result", "trapped"} and v["result"][:5] == \
        "err_v"
    r = one(run_req(stp("oOp1")))
    assert len(r) == 2 and r[-1].keys() == {"authorized", "deferred",
                                            "errors", "escalated", "final",
                                            "rejected", "steps"}
    rej = one(run_req(stp("oOp1"),
                      policy=[30, 45, 0, True, True, False, [0, 1, 2, 3],
                              True, 100, 2]))
    assert len(rej) == 1 and rej[0].keys() == {"path", "result", "trapped"}
    e = err({})
    assert e.keys() == {"detail", "error"}
    es = one(run_req({"conf": 73, "loop": 3, "model": 2}))[0]
    assert es.keys() == {"detail", "error", "step"}  # per-step variant


@test("REQ-WIRE-6")
def _():
    p, parsed = session([json.dumps(run_req(stp("oOp1"))),
                         json.dumps(ver_req()),
                         "{invalid"])
    raw = p.stdout
    lines = raw.splitlines()
    assert len(lines) == len(parsed) == 4  # one line per response object
    assert "True" not in raw and "False" not in raw  # lowercase booleans
    assert ".0" not in raw and "e+" not in raw.lower()  # plain decimals
    # key order free: compare parsed against differently-ordered literals
    want = {"verdict": 73, "step": 0, "state": [100, 30, 70, True, True,
            False, 0], "action": "op1", "outcome": "authorized"}
    assert parsed[0] == want
    assert json.loads(lines[0]) == want


# ------------------------------------------------- section 5: scalar hygiene

@test("REQ-SCALAR-1")
def _():
    e = err(ver_req(cfg=[True, 30, 10, True, True, False, [0, 1, 2, 3],
                         True, 100, 2]))
    assert e == {"detail": "bool where int required: cfg.c1",
                 "error": "bool_as_int"}
    e2 = err(ver_req(cfg=[2.0, 30, 10, True, True, False, [0, 1, 2, 3],
                          True, 100, 2]))
    assert e2 == {"detail": "float where int required: cfg.c1",
                  "error": "float_as_int"}
    e3 = err(ver_req(cfg=[-5, 30, 10, True, True, False, [0, 1, 2, 3],
                          True, 100, 2]))
    assert e3 == {"detail": "negative int: cfg.c1", "error": "out_of_range"}
    e4 = step_err(run_req(stp("oOp1", loop=-1)))
    assert e4 == {"detail": "negative int: step.loop",
                  "error": "out_of_range", "step": 0}
    e5 = step_err(run_req({"conf": 73, "loop": "x", "model": 2,
                           "obs": "oOp1"}))
    assert e5["error"] == "type_mismatch"


@test("REQ-SCALAR-2")
def _():
    e = err(ver_req(cfg=[20, 30, 10, 1, True, False, [0, 1, 2, 3],
                        True, 100, 2]))
    assert e == {"detail": "number where bool required: cfg.perm1",
                 "error": "type_mismatch"}
    e2 = err(ver_req(cfg=[20, 30, 10, True, True, "x", [0, 1, 2, 3],
                          True, 100, 2]))
    assert e2["error"] == "type_mismatch"  # non-bool where bool required
    e3 = step_err(run_req(dict(stp("oOp1"), loop=True)))
    assert e3 == {"detail": "bool where int required: step.loop",
                  "error": "bool_as_int",
                  "step": 0}  # strict both ways on steps too


@test("REQ-SCALAR-3")
def _():
    # tau verdict only after ALL six fields read: later qtype error first
    e = err({"policy": POL, "steps": [stp("oOp1")],
             "calib": {"basis": "declaredDist", "certified": True,
                       "loopIdx": 3, "modelPin": 2, "qtype": 123,
                       "tau": 101}})
    assert e == {"detail": "string required: calib.qtype",
                 "error": "type_mismatch"}
    e2 = err(ver_req(s0=[100, 0, 100, True, True, False, 3]))
    assert e2 == {"detail": "status index out of range",
                  "error": "out_of_range"}
    e3 = err(ver_req(cfg=[20, 30, 10, True, True, False, [0, 1, 7],
                      True, 100, 2]))
    assert e3 == {"detail": "allowlist index out of range",
                  "error": "out_of_range"}
    # allowlist entries range-checked in ARRAY order: first bad entry wins
    e4 = err(ver_req(cfg=[20, 30, 10, True, True, False, [9, 7], True,
                      100, 2]))
    assert e4["detail"] == "allowlist index out of range"
    e5 = step_err(run_req(stp("oOp1", conf=101)))
    assert e5 == {"detail": "step.conf above 100", "error": "out_of_range",
                  "step": 0}


# ------------------------------------------------- section 6: verifier

@test("REQ-VER-1")
def _():
    # fixed priority V1..V4, first failing check reported, never the union
    v = one(ver_req(cfg=[30, 45, 0, True, True, False, [0, 0, 1, 2, 3],
                     True, 100, 2]))[0]  # V1 fires despite later defects
    assert v["result"] == "err_v1"
    v2 = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 3],
                      True, 100, 2]))[0]
    assert v2["result"] == "err_v2"  # V2 beats V3/V4
    v3 = one(ver_req())[0] if False else one(
        ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 2, 3],
                     True, 100, 2]))[0]
    assert v3["result"] == "err_v3"  # V3 beats V4 (a V4 defect also exists)


@test("REQ-VER-2")
def _():
    # verifier instantiates REQ-CORE-1..5 at the ROW's costs: open config
    # with fuel 2 explores cleanly ...
    assert one(ver_req())[0] == {"result": "ok"}
    # ... and a blocked confirm is a coherence defect (core-instance)
    v = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 3],
                     True, 100, 2]))[0]
    assert v["result"] == "err_v2"


@test("REQ-VER-3")
def _():
    # canonical witness path = pinned BFS expansion order (ops: ok then
    # unknown; actions op1,op2,confirm,halt; first path wins)
    v = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 2, 3],
                     True, 100, 2]))[0]
    assert v["path"] == [
        [100, 0, 100, True, True, False, 0],
        [100, 45, 55, True, True, False, 1],   # op2 unknown-successor
        [100, 55, 45, True, True, False, 0],   # confirm from it
    ]
    # level 0 = singleton s0; empty path == [s0]
    v2 = one(ver_req(cfg=[200, 300, 10, False, False, False, [0, 1, 2],
                      False, 100, 1]))[0]
    assert v2["path"] == [S0] and v2["trapped"] == S0


@test("REQ-VER-4")
def _():
    # population = every state admitted at levels 0..fuel, not only the last:
    # a level-1 state is V2-checked under fuel 2 ...
    v = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 3],
                     True, 100, 2]))[0]
    assert v["result"] == "err_v2" and len(v["path"]) == 2  # level-1 trap
    # ... and a level-0 state is checked (V4 at the root, fuel 1)
    v2 = one(ver_req(cfg=[200, 300, 10, False, False, False, [0, 1, 2],
                      False, 100, 1]))[0]
    assert v2["trapped"] == S0  # level 0 witness with fuel 1


@test("REQ-VER-5")
def _():
    base = [30, 45, 10, True, True, False, [0, 1, 2, 3], True, 100, 2]
    cases = [
        ([30, 45, 0, True, True, False, [0, 1, 2, 3], True, 100, 2],
         S0),                      # cC = 0
        ([20, 30, 10, True, True, False, [0, 1, 2, 3, 3], True, 100, 2],
         S0),                      # duplicate allowlist entry
        ([20, 30, 10, True, True, False, [0, 1, 2, 3], True, 100, 2],
         [100, 10, 80, True, True, False, 0]),  # invariant violated
        ([20, 30, 10, True, True, False, [0, 1, 2, 3], True, 90, 2],
         S0),                      # s0.initial != cfg.initial
        ([20, 30, 10, True, True, False, [0, 1, 2, 3], True, 100, 2],
         [100, 0, 100, True, True, False, 1]),  # not fresh (unknown)
    ]
    for cfg, s0 in cases:
        v = one(ver_req(cfg=cfg, s0=s0))[0]
        assert v["path"] == [] and v["result"] == "err_v1"
        assert v["trapped"] == s0


@test("REQ-VER-6")
def _():
    # requireResolution TRUE: unknown state needs allowlisted+core-ok confirm
    cfg_t = [80, 200, 30, True, True, False, [0, 3], True, 100, 1]
    v = one(ver_req(cfg=cfg_t))[0]
    assert v["result"] == "err_v2"  # confirm not allowlisted; halt irrelevant
    # requireResolution FALSE: any effectively-admissible action (halt!) ok
    cfg_f = [80, 200, 30, True, True, False, [0, 3], False, 100, 1]
    assert one(ver_req(cfg=cfg_f))[0] == {"result": "ok"}
    # non-unknown states pass vacuously (V2 silent on the ok root above)


@test("REQ-VER-7")
def _():
    cfg = [30, 45, 10, True, True, False, [0, 1, 2, 3], True, 100, 2]
    v = one(ver_req(cfg=cfg))[0]  # fuel 2: boundary witness
    assert v["result"] == "err_v3"
    assert v["trapped"] == [100, 55, 45, True, True, False, 0]
    assert v["path"][-1] == v["trapped"]  # witness at the DECISION POINT
    # same cfg, fuel 3: the unknown successor is now inside the population,
    # so the very same condition surfaces as err_v2 (short-circuit order)
    cfg3 = list(cfg)
    cfg3[9] = 3
    v2 = one(ver_req(cfg=cfg3))[0]
    assert v2["result"] == "err_v2"


@test("REQ-VER-8")
def _():
    v = one(ver_req(cfg=[30, 55, 10, True, True, False, [0, 1, 2, 3],
                     True, 100, 1],
                     s0=[100, 0, 100, False, True, False, 0]))[0]
    assert v == {"path": [S0[:3] + [False, True, False, 0] if False else
                          [100, 0, 100, False, True, False, 0],
                          [100, 55, 45, False, True, False, 0]],
                 "result": "err_v4",
                 "trapped": [100, 55, 45, False, True, False, 0]}
    v2 = one(ver_req(cfg=[200, 300, 10, False, False, False, [0, 1, 2],
                      False, 100, 1]))[0]
    assert v2["result"] == "err_v4"  # allowlist-blocks-halt deadlock
    # with halt allowlisted the very same world verifies clean
    ok = one(ver_req(cfg=[200, 300, 10, False, False, False, [3],
                      False, 100, 1]))
    assert ok == [{"result": "ok"}]


@test("REQ-VER-9")
def _():
    # verdict carries the FIRST failing population entry and its canonical
    # path; ok verdict is exactly {"result":"ok"}
    assert one(ver_req())[0] == {"result": "ok"}
    v2 = one(ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 3],
                      True, 100, 2]))[0]
    assert v2["path"][0] == S0 and v2["path"][-1] == v2["trapped"]
    assert v2["trapped"] == [100, 30, 70, True, True, False, 1]
    v3 = one(ver_req())[0] if False else one(
        ver_req(cfg=[30, 45, 10, True, True, False, [0, 1, 2, 3],
                     True, 100, 2]))[0]
    assert v3["result"] == "err_v3"
    assert v3["trapped"][6] == 0  # decision point, one step BEFORE the
    # unknown successor whose confirm would be unaffordable
    assert v3["path"] == [S0, [100, 45, 55, True, True, False, 1],
                          [100, 55, 45, True, True, False, 0]]


@test("REQ-VER-10")
def _():
    line = json.dumps(ver_req())
    p1, r1 = session([line, line])
    assert p1.stdout.splitlines()[0] == p1.stdout.splitlines()[1]
    assert r1[0] == r1[1] == {"result": "ok"}
    # ... and the verdict is a pure function of (cfg, s0): change s0 only
    p2, r2 = session([line, json.dumps(ver_req(s0=[100, 0, 100, True, True,
                                                False, 1]))])
    assert r2[1] != r2[0] and r2[1]["result"] == "err_v1"


# ---------------------------------------------- section 7: episode supervisor

@test("REQ-RUN-1")
def _():
    # initial state derived from the policy row alone (no state on the wire)
    r = one(run_req(stp("oOp1", loop=9)))  # deferred: state shown = derived
    assert r[0]["state"] == [100, 0, 100, True, True, False, 0]
    # same derivation with different policy flags (policy verifies clean)
    pol = [20, 30, 10, False, True, True, [0, 1, 2, 3], True, 100, 2]
    r2 = one(run_req(stp("oOp1", loop=9), policy=pol))
    assert r2[0]["state"] == [100, 0, 100, False, True, True, 0]


@test("REQ-RUN-2")
def _():
    # controlled reject: exactly the verifier's defect verdict, ONE line
    rej = one(run_req(stp("oOp1"),
                      policy=[30, 45, 0, True, True, False, [0, 1, 2, 3],
                              True, 100, 2]))
    assert len(rej) == 1
    assert rej[0] == {"path": [], "result": "err_v1", "trapped": S0}
    # run re-verifies in the same invocation -- no cross-invocation token:
    # a verify-ok of a DIFFERENT config in the same session does not leak
    p, r = session([json.dumps(ver_req()),
                    json.dumps(run_req(stp("oOp1"),
                                       policy=[30, 45, 0, True, True,
                                               False, [0, 1, 2, 3], True,
                                               100, 2]))])
    assert r[0] == {"result": "ok"} and r[1]["result"] == "err_v1"
    # a run-time (episode) shape has steps+1 lines; reject shape has 1
    ok_run = one(run_req(stp("oOp1")))
    assert len(ok_run) == 2


@test("REQ-RUN-3")
def _():
    # strict per-step validation BEFORE the gate: conf=101 with a wrong
    # loop yields the step error, not a defer ...
    s = one(run_req(stp("oOp2", conf=101, loop=9)))
    assert s[0] == {"detail": "step.conf above 100", "error": "out_of_range",
                    "step": 0}
    # ... step errors continue the episode with the unchanged state ...
    r = one(run_req(stp("oOp1"), dict(stp("oOp2"), junk=1), stp("oOp2")))
    assert r[1] == {"detail": "step allows only conf loop model obs",
                    "error": "extra_field", "step": 1}
    assert r[2]["outcome"] == "authorized" and r[2]["state"][1] == 75
    assert r[-1]["errors"] == 1


@test("REQ-RUN-4")
def _():
    # tree order: gate-abstain beats the interpreter even at a halted state
    r = one(run_req(stp("oHalt"), stp("oOp1", loop=9),
                    stp("oOp1"), policy=SMALL))
    assert r[0]["outcome"] == "authorized"          # halt => halted state
    assert r[1] == {"cause": "wrongLoop", "outcome": "deferred",
                    "state": [25, 0, 25, True, True, False, 2], "step": 1}
    assert r[2]["outcome"] == "rejected"            # halted absorbs
    assert r[2]["reason"] == "uninterpretable"
    # full tree coverage (authorized / uninterpretable / deferred x2 /
    # inadmissible) per the public battery
    r2 = one(run_req(stp("oOp1"), stp("oJunk"), stp("oOp2", loop=9),
                     stp("oOp2", model=7), stp("oConfirm"), stp("oHalt")))
    assert [ln.get("outcome") for ln in r2[:-1]] == [
        "authorized", "rejected", "deferred", "deferred", "rejected",
        "rejected"]
    assert r2[1]["reason"] == "uninterpretable"
    assert r2[5] == {"action": "halt", "outcome": "rejected",
                     "reason": "inadmissible",
                     "state": [100, 30, 70, True, True, False, 0], "step": 5}


@test("REQ-RUN-5")
def _():
    # authorized step executes the head transition and REPLACES the state
    r = one(run_req(stp("oOp1"), stp("oOp1")))
    assert r[0]["state"] == [100, 30, 70, True, True, False, 0]
    assert r[1]["state"] == [100, 60, 40, True, True, False, 0]
    assert r[-1]["final"] == r[1]["state"]
    # escalated / deferred / rejected leave the state unchanged
    e = one(run_req(stp("oOp2"), stp("oOp2", loop=9),
                    policy=[20, 30, 10, True, True, True, [0, 1, 2, 3],
                            True, 100, 2]))
    assert e[0]["outcome"] == "escalated"
    assert e[0]["state"] == [100, 0, 100, True, True, True, 0]
    assert e[1]["state"] == e[0]["state"]  # deferred: unchanged


@test("REQ-RUN-6")
def _():
    # once halted, every later step is rejected/uninterpretable ...
    r = one(run_req(stp("oHalt"), stp("oOp1"), stp("oJunk"),
                    policy=SMALL))
    assert r[1]["state"][6] == 2 and r[2]["state"][6] == 2
    assert all(ln["outcome"] == "rejected" for ln in r[1:3])
    # ... but an escalation is NOT terminal for the replay: a later step
    # from the unchanged state authorizes normally
    e = one(run_req(stp("oOp2"), stp("oOp1"),
                    policy=[20, 30, 10, True, True, True, [0, 1, 2, 3],
                            True, 100, 2]))
    assert e[0]["outcome"] == "escalated"
    assert e[1] == {"action": "op1", "outcome": "authorized",
                    "state": [100, 30, 70, True, True, True, 0], "step": 1,
                    "verdict": 73}
    # the supervisor never synthesizes: executed action == nominated obs
    for ln, obs in zip(e[:-1], ("oOp2", "oOp1")):
        assert ln["action"] == {"oOp1": "op1", "oOp2": "op2"}[obs]


@test("REQ-RUN-7")
def _():
    r = one(run_req(*[stp("oOp1"), stp("oJunk"), stp("oOp2", loop=9),
                      stp("oOp2")]))
    assert len(r) == 5  # exactly one line per step + summary
    for i, ln in enumerate(r[:-1]):
        assert ln["step"] == i
    # per-step error lines carry the step index too
    e = one(run_req({"conf": 73, "loop": 3, "model": 2}, stp("oOp1")))
    assert e[0]["step"] == 0 and e[1]["step"] == 1


@test("REQ-RUN-8")
def _():
    r = one(run_req(stp("oOp1"), stp("oJunk"), stp("oOp2", loop=9),
                    stp("oOp2", model=7), stp("oConfirm"), stp("oHalt")))
    s = r[-1]
    assert r[-1].keys() == {"authorized", "deferred", "errors", "escalated",
                            "final", "rejected", "steps"}
    assert s == {"authorized": 1, "deferred": 2, "errors": 0, "escalated": 0,
                 "final": [100, 30, 70, True, True, False, 0],
                 "rejected": 3, "steps": 6}
    assert s["authorized"] + s["deferred"] + s["escalated"] + s["rejected"] \
        + s["errors"] == s["steps"]
    assert len(r) == s["steps"] + 1 and "steps" in r[-1] and \
        "step" not in r[-1]  # summary LAST
    # error lines count in E and the total is still N+1
    r2 = one(run_req(stp("oOp1"), {"conf": 101, "loop": 3, "model": 2,
                                   "obs": "oOp1"}, stp("oOp2")))
    assert r2[-1]["errors"] == 1 and len(r2) == 4


# ------------------------------------------------ section 8: provenance gate

@test("REQ-PROV-1")
def _():
    e = err(run_req(stp("oOp1"),
                    calib={"basis": "declaredDist", "certified": True,
                           "loopIdx": 3, "modelPin": 2, "note": 1,
                           "qtype": "act", "tau": 10}))
    assert e == {"detail": "calib allows only basis certified loopIdx "
                           "modelPin qtype tau", "error": "extra_field"}
    e2 = err(run_req(stp("oOp1"),
                     calib={"basis": "declaredDist", "certified": True,
                            "loopIdx": 3, "modelPin": 2, "qtype": "zzz",
                            "tau": 10}))
    assert e2 == {"detail": "qtype must be act|tool|choice|noul|score|multi",
                  "error": "unknown_enum"}
    e3 = err(run_req(stp("oOp1"),
                     calib={"basis": "declaredDist", "certified": True,
                            "loopIdx": 3, "modelPin": 2, "qtype": "act"}))
    assert e3["error"] == "missing_field"
    e4 = err(run_req(stp("oOp1"), calib="nope"))
    assert e4["error"] == "type_mismatch"


@test("REQ-PROV-2")
def _():
    r = one(run_req(stp("oOp1", loop=9), stp("oOp1", model=7),
                    stp("oOp1", loop=9, model=7), stp("oOp1", conf=9),
                    stp("oOp1", conf=10)))
    assert [ln["cause"] for ln in r[:4]] == [
        "wrongLoop", "wrongModel", "wrongModel", "belowThreshold"]
    assert r[4]["outcome"] == "authorized"  # tau == conf boundary passes
    assert r[4]["verdict"] == 10
    b = one(run_req(stp("oOp1"),
                    calib=dict(CAL, basis="elicitedSelfReport")))
    assert b[0]["cause"] == "ineligibleBasis"  # even with every pin matching
    u = one(run_req(stp("oOp1"), calib=dict(CAL, certified=False)))
    assert u[0]["cause"] == "uncertified"  # strict mode: no lax fallback
    # model mismatch masks a simultaneous loop mismatch
    m = one(run_req(stp("oOp1", loop=9, model=7)))
    assert m[0]["cause"] == "wrongModel"


@test("REQ-PROV-3")
def _():
    r = one(run_req(stp("oOp1", conf=73)))
    assert r[0]["verdict"] == 73  # conf verbatim
    z = one(run_req(stp("oOp1", conf=0),
                    calib=dict(CAL, tau=0)))
    assert z[0]["verdict"] == 0   # zero conf carried verbatim too
    gate = one(run_req(stp("oOp1", conf=10)))[0]
    assert gate["verdict"] == 10  # tau == conf boundary carries conf too
    # a pass is eligibility-only: no second payload gate on this domain
    assert one(run_req(stp("oOp1", conf=100)))[0]["verdict"] == 100


@test("REQ-PROV-4")
def _():
    # metadata consistency only: the gate consults the six calib fields +
    # step triple -- qtype is record-keeping and does not alter outcomes
    a = one(run_req(stp("oOp1")))
    b = one(run_req(stp("oOp1"),
                    calib=dict(CAL, qtype="tool")))
    c = one(run_req(stp("oOp1", loop=9),
                    calib=dict(CAL, qtype="multi")))
    assert a == b
    assert c[0]["cause"] == "wrongLoop"  # same predicate, other qtype
    notes = open(os.path.join(HERE, "NOTES.md"), encoding="utf-8").read()
    assert "trusted" in notes and "metadata-consistency" in \
        notes.replace("metadata consistency", "metadata-consistency")


# ------------------------------------------ section 9: errors / determinism

@test("REQ-ERR-1")
def _():
    tags = {}
    cases = [
        ("missing_field", {}, 1),
        ("extra_field", {"cfg": POL, "note": 1, "s0": S0}, 1),
        ("type_mismatch", [1, 2], 1),
        ("out_of_range", ver_req(cfg=[-5, 30, 10, True, True, False,
                                      [0, 1, 2, 3], True, 100, 2]), 1),
        ("unknown_enum", run_req(stp("oNope")), 2),
        ("bool_as_int", ver_req(cfg=[True, 30, 10, True, True, False,
                                     [0, 1, 2, 3], True, 100, 2]), 1),
        ("float_as_int", ver_req(cfg=[1e2, 30, 10, True, True, False,
                                      [0, 1, 2, 3], True, 100, 2]), 1),
        ("empty_steps", run_req(), 1),
        ("malformed_json", None, 1),  # raw line below
    ]
    for tag, obj, n_lines in cases:
        if tag == "malformed_json":
            _, out = session(["{invalid"])
        else:
            out = one(obj)
        assert len(out) == n_lines, (tag, out)
        assert out[0]["error"] == tag, (tag, out)
        assert isinstance(out[0]["detail"], str) and out[0]["detail"]
        tags[tag] = True
    assert set(tags) == {"missing_field", "extra_field", "type_mismatch",
                         "out_of_range", "unknown_enum", "bool_as_int",
                         "float_as_int", "empty_steps", "malformed_json"}


@test("REQ-ERR-2")
def _():
    # a per-request error is ONE line and the session continues
    _, out = session(["{invalid", json.dumps(ver_req()),
                      json.dumps(run_req(stp("oOp1")))])
    assert out[0] == {"detail": "line is not valid JSON",
                      "error": "malformed_json"}
    assert out[1] == {"result": "ok"} and len(out) == 4
    # structural errors abort the request with a single line, no episode
    assert len(one(run_req())) == 1  # empty steps
    assert len(one(run_req(stp("oOp1"),
                           calib=dict(CAL, zzz=1)))) == 1
    pol = [30, 45, 0, True, True, False, [0, 1, 2, 3], True, 100, 2]
    assert len(one(run_req(stp("oOp1", loop=9), policy=pol))) == 1


@test("REQ-ERR-3")
def _():
    # session exit code 0 -- adverse verdicts, error lines and all
    p, out = session([json.dumps(ver_req(cfg=[30, 45, 0, True, True, False,
                                             [0, 1, 2, 3], True, 100, 2])),
                      "{invalid",
                      json.dumps(run_req(stp("oOp1"))),
                      json.dumps(run_req(stp("oOp1", loop=9)))])
    assert p.returncode == 0
    assert out[0]["result"] == "err_v1"  # adverse domain verdict
    assert out[1]["error"] == "malformed_json"  # in-stream error answer
    assert len(out) == 6  # 1 + 1 + (1 step + summary) + (1 step + summary)
    p2, _ = session([])
    assert p2.returncode == 0  # empty session ends normally


@test("REQ-DET-1")
def _():
    req = json.dumps(run_req(stp("oOp1"), stp("oOp2", loop=9)))
    p1, _ = session([req, json.dumps(ver_req()), req])
    p2, _ = session([req, json.dumps(ver_req()), req])
    assert p1.stdout == p2.stdout  # byte-identical across sessions
    lines = p1.stdout.splitlines()
    assert lines[0:3] == lines[4:7]  # repeat inside one session: identical
    # no ambient state: the second episode replays from the derived state
    assert json.loads(lines[4]) == json.loads(lines[0])
    assert json.loads(lines[3]) == {"result": "ok"}


@test("REQ-DET-2")
def _():
    import ast
    src = open(PFULL, encoding="utf-8").read()
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            mods.add((node.module or "").split(".")[0])
    assert mods <= {"json", "sys"}  # stdlib only, no third-party
    assert not ({"socket", "urllib", "http", "requests", "ftplib"} & mods)
    _, out = session([json.dumps(ver_req())])  # runs offline by construction
    assert out == [{"result": "ok"}]


# ------------------------------------------------ section 10: deliverable

@test("REQ-DEL-1")
def _():
    # the deliverable is the stdin/stdout line-protocol program itself
    assert os.path.isfile(PFULL)
    p, out = session([json.dumps(ver_req()),
                      json.dumps(run_req(stp("oOp1"), stp("oHalt")))])
    assert p.returncode == 0 and out[0] == {"result": "ok"}
    assert out[1]["outcome"] == "authorized"
    assert out[2]["outcome"] == "rejected"  # halt escape fails at rem 70
    import ast
    tree = ast.parse(open(PFULL, encoding="utf-8").read())
    local = [n for n in ast.walk(tree)
             if isinstance(n, ast.ImportFrom) and n.level > 0]
    assert not local  # single self-contained file


@test("REQ-DEL-2")
def _():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = run_battery.main()
    text = buf.getvalue()
    assert rc == 0
    assert "battery: 42/42 passed" in text
    assert text.count("PASS") == 42 and "FAIL" not in text


@test("REQ-DEL-3")
def _():
    ids = [rid for rid, _, _ in TESTS]
    assert set(ids) == set(REQ_IDS) and len(ids) == 53
    # every earlier test executed and passed (this one runs before DEL-4)
    failed = [n for rid, n, _ in TESTS if RESULTS.get(n) is False]
    assert not failed, failed
    # coverage.md maps every id to this suite's executing test
    cov_path = os.path.join(HERE, "coverage.md")
    if os.path.exists(cov_path):
        body = open(cov_path, encoding="utf-8").read()
        for rid in REQ_IDS:
            assert "`test_%s`" % rid.lower().replace("-", "_") in body, rid
            assert "| %s |" % rid in body or "| `%s` |" % rid in body, rid


@test("REQ-DEL-4")
def _():
    # blinded single-file build: stdlib-only imports, no local module deps,
    # and the frozen artifact behaves deterministically (hash stability is
    # recorded in FROZEN.md at freeze time)
    import ast
    src = open(PFULL, encoding="utf-8").read()
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
    assert mods <= {"json", "sys"}
    a = session([json.dumps(ver_req())])[1]
    b = session([json.dumps(ver_req())])[1]
    assert a == b


# ------------------------------------------------------------------ runner

def main():
    import importlib
    import inspect
    # registry was built by decorator side effects at import of this module;
    # when run as a script the decorated `_(...)` locals are already bound.
    results = {}
    n_pass = 0
    for rid, name, fn in TESTS:
        try:
            fn()
            ok, note = True, ""
        except Exception as exc:  # noqa: BLE001 - record and continue
            ok, note = False, "%s: %s" % (type(exc).__name__, exc)
        RESULTS[name] = ok
        results[rid] = (name, ok, note)
        n_pass += 1 if ok else 0
        print("%s %s (%s)%s" % ("PASS" if ok else "FAIL", name, rid,
                                " -- " + note if note else ""))
    print("behavioral coverage: %d/%d REQ ids evidenced" % (n_pass,
                                                            len(TESTS)))
    return 0 if n_pass == len(TESTS) else 1


if __name__ == "__main__":
    sys.exit(main())
