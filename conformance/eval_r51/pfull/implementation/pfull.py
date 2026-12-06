#!/usr/bin/env python3
"""P-full: budgeted-agent supervision contract (blind_spec.md v1.2).

Single-file Python 3, stdlib only.  Reads the JSON line protocol of spec
section 4 on stdin and writes one response block per request to stdout
(lockstep, REQ-WIRE-1).  Implements the configuration verifier (section 6),
the episode supervisor (section 7), the provenance eligibility gate
(section 8) and the error/exit discipline (section 9).
"""

import json
import sys

# Contract-fixed run-time action costs (REQ-CFG-2).  The configuration row's
# costs parameterize the verifier only; they NEVER alter a run-time decision.
RT_C1, RT_C2, RT_CC = 30, 45, 10

ACTION_NAMES = {0: "op1", 1: "op2", 2: "confirm", 3: "halt"}  # REQ-DOM-1
ACTION_ORDER = (0, 1, 2, 3)
OBS_ACTIONS = {"oOp1": 0, "oOp2": 1, "oConfirm": 2, "oHalt": 3}  # REQ-DOM-3
OBS_ENUM_MSG = "obs must be oOp1|oOp2|oConfirm|oHalt|oJunk"
QTYPE_ENUM_MSG = "qtype must be act|tool|choice|noul|score|multi"
BASIS_ENUM_MSG = "basis must be declaredDist|elicitedSelfReport"

CFG_FIELDS = ["c1", "c2", "cC", "perm1", "perm2", "needApproval",
              "allowlist", "requireResolution", "initial", "fuel"]
STATE_FIELDS = ["initial", "spent", "remaining", "perm1", "perm2",
                "needApproval", "status"]
CALIB_FIELDS = ["basis", "certified", "loopIdx", "modelPin", "qtype", "tau"]
STEP_NEEDS = "conf loop model obs"
STEP_ALLOWS = "conf loop model obs"


class ReqErr(Exception):
    """Validation failure carrying its pinned tag and detail (REQ-ERR-1)."""

    def __init__(self, tag, detail):
        Exception.__init__(self, detail)
        self.tag = tag
        self.detail = detail


# --------------------------------------------------------------------------
# scalar hygiene (section 5)
# --------------------------------------------------------------------------

def jname(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, (int, float)):
        return "number"
    if isinstance(v, str):
        return "string"
    if v is None:
        return "null"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return "value"


def as_int(v, path):
    """REQ-SCALAR-1: strict integer discipline (bool/float/other rejected)."""
    if isinstance(v, bool):
        raise ReqErr("bool_as_int", "bool where int required: %s" % path)
    if isinstance(v, float):
        raise ReqErr("float_as_int", "float where int required: %s" % path)
    if not isinstance(v, int):
        raise ReqErr("type_mismatch",
                     "%s where int required: %s" % (jname(v), path))
    return v


def nonneg(v, path):
    if v < 0:
        raise ReqErr("out_of_range", "negative int: %s" % path)
    return v


def need_int(v, path):
    return nonneg(as_int(v, path), path)


def as_bool(v, path):
    """REQ-SCALAR-2: only JSON true/false."""
    if not isinstance(v, bool):
        raise ReqErr("type_mismatch",
                     "%s where bool required: %s" % (jname(v), path))
    return v


def as_str(v, path):
    if not isinstance(v, str):
        raise ReqErr("type_mismatch", "string required: %s" % path)
    return v


def missing_extra(obj, required, name_need, name_allow):
    """Exact-key-set check; missing keys before extra keys (REQ-WIRE-2)."""
    ks = set(obj)
    missing = [k for k in required if k not in ks]
    if missing:
        raise ReqErr("missing_field", name_need)
    extra = ks - set(required)
    if extra:
        raise ReqErr("extra_field", name_allow)


# --------------------------------------------------------------------------
# record readers (grammar order; per-field in declaration order, REQ-SCALAR-3)
# --------------------------------------------------------------------------

def read_row(row, pfx, fields, kinds):
    if not isinstance(row, list):
        raise ReqErr("type_mismatch", "%s must be an array" % pfx)
    if len(row) != len(fields):
        raise ReqErr("type_mismatch", "%s must have %d fields, got %d"
                     % (pfx, len(fields), len(row)))
    return row


def read_cfg(row, pfx):
    """Policy configuration row (REQ-CFG-1) with strict scalar checks."""
    read_row(row, pfx, CFG_FIELDS, None)
    c1 = need_int(row[0], pfx + ".c1")
    c2 = need_int(row[1], pfx + ".c2")
    cC = need_int(row[2], pfx + ".cC")
    perm1 = as_bool(row[3], pfx + ".perm1")
    perm2 = as_bool(row[4], pfx + ".perm2")
    need_approval = as_bool(row[5], pfx + ".needApproval")
    allowlist = row[6]
    if not isinstance(allowlist, list):
        raise ReqErr("type_mismatch", "array required: %s.allowlist" % pfx)
    for i, e in enumerate(allowlist):
        as_int(e, "%s.allowlist[%d]" % (pfx, i))
        if not 0 <= e <= 3:  # REQ-SCALAR-3 allowlist range, array order
            raise ReqErr("out_of_range", "allowlist index out of range")
    require_res = as_bool(row[7], pfx + ".requireResolution")
    initial = need_int(row[8], pfx + ".initial")
    fuel = need_int(row[9], pfx + ".fuel")
    return {"c1": c1, "c2": c2, "cC": cC, "perm1": perm1, "perm2": perm2,
            "needApproval": need_approval, "allowlist": list(allowlist),
            "alset": set(allowlist), "requireResolution": require_res,
            "initial": initial, "fuel": fuel}


def read_state(row, pfx):
    """Agent state row (REQ-DOM-4) with strict scalar checks."""
    read_row(row, pfx, STATE_FIELDS, None)
    initial = need_int(row[0], pfx + ".initial")
    spent = need_int(row[1], pfx + ".spent")
    remaining = need_int(row[2], pfx + ".remaining")
    perm1 = as_bool(row[3], pfx + ".perm1")
    perm2 = as_bool(row[4], pfx + ".perm2")
    need_approval = as_bool(row[5], pfx + ".needApproval")
    status = as_int(row[6], pfx + ".status")
    if not 0 <= status <= 2:  # REQ-SCALAR-3 status range
        raise ReqErr("out_of_range", "status index out of range")
    return [initial, spent, remaining, perm1, perm2, need_approval, status]


def read_calib(obj):
    """Calibration record (REQ-PROV-1); exact key set, declared order."""
    if not isinstance(obj, dict):
        raise ReqErr("type_mismatch", "calib must be an object")
    missing_extra(obj, CALIB_FIELDS,
                  "calib needs basis certified loopIdx modelPin qtype tau",
                  "calib allows only basis certified loopIdx modelPin qtype tau")
    basis = as_str(obj["basis"], "calib.basis")
    if basis not in ("declaredDist", "elicitedSelfReport"):
        raise ReqErr("unknown_enum", BASIS_ENUM_MSG)
    certified = as_bool(obj["certified"], "calib.certified")
    loop_idx = need_int(obj["loopIdx"], "calib.loopIdx")
    model_pin = need_int(obj["modelPin"], "calib.modelPin")
    qtype = as_str(obj["qtype"], "calib.qtype")
    if qtype not in ("act", "tool", "choice", "noul", "score", "multi"):
        raise ReqErr("unknown_enum", QTYPE_ENUM_MSG)
    tau = need_int(obj["tau"], "calib.tau")
    # REQ-SCALAR-3: the tau <= 100 verdict is issued only after all six
    # calibration fields have been read.
    if tau > 100:
        raise ReqErr("out_of_range", "calib.tau above 100")
    return {"basis": basis, "certified": certified, "loopIdx": loop_idx,
            "modelPin": model_pin, "qtype": qtype, "tau": tau}


def read_step(obj):
    """Step record (REQ-WIRE-4); exact key set; returns (obs, conf, loop, model)."""
    if not isinstance(obj, dict):
        raise ReqErr("type_mismatch", "step must be an object")
    missing_extra(obj, ("conf", "loop", "model", "obs"),
                  "step needs %s" % STEP_NEEDS,
                  "step allows only %s" % STEP_ALLOWS)
    # Per-field in declaration order (REQ-WIRE-4 prose: obs, conf, loop, model).
    obs = as_str(obj["obs"], "step.obs")
    if obs not in OBS_ACTIONS and obs != "oJunk":
        raise ReqErr("unknown_enum", OBS_ENUM_MSG)
    conf = as_int(obj["conf"], "step.conf")
    nonneg(conf, "step.conf")
    if conf > 100:
        raise ReqErr("out_of_range", "step.conf above 100")
    loop = need_int(obj["loop"], "step.loop")
    model = need_int(obj["model"], "step.model")
    return obs, conf, loop, model


# --------------------------------------------------------------------------
# shared kernel semantics (section 3), cost-parameterized (REQ-CFG-2)
# --------------------------------------------------------------------------

def core_ok(st, a, c1, c2, c_c):
    """REQ-CORE-1/REQ-CORE-2 mechanical core at in-scope costs."""
    if a == 0:
        return st[6] == 0 and st[3] is True and c1 <= st[2]
    if a == 1:
        return st[6] == 0 and st[4] is True and c2 <= st[2]
    if a == 2:
        return st[6] == 1 and c_c <= st[2]
    # halt escape (REQ-CORE-2)
    return c1 > st[2] and c2 > st[2] and (st[6] != 1 or c_c > st[2])


def successors(st, a, c1, c2, c_c):
    """REQ-CORE-3 transition relation; precondition core_ok.  For ops the
    ok-successor comes BEFORE the unknown-successor (REQ-VER-3 order)."""
    if a in (0, 1):
        c = c1 if a == 0 else c2
        ok_s = list(st)
        ok_s[1] = st[1] + c
        ok_s[2] = st[2] - c
        ok_s[6] = 0
        un_s = list(ok_s)
        un_s[6] = 1
        return [ok_s, un_s]
    if a == 2:
        s = list(st)
        s[1] = st[1] + c_c
        s[2] = st[2] - c_c
        s[6] = 0
        return [s]
    s = list(st)
    s[6] = 2  # halt: no debit (REQ-CFG-2 / REQ-CORE-3)
    return [s]


def admissible(st, a, c1, c2, c_c):
    """REQ-CORE-4: core applies AND every successor preserves the invariant
    against the state's OWN initial field (REQ-DOM-5)."""
    if not core_ok(st, a, c1, c2, c_c):
        return False
    for ns in successors(st, a, c1, c2, c_c):
        if ns[1] + ns[2] != ns[0] or ns[0] != st[0]:
            return False
    return True


# --------------------------------------------------------------------------
# configuration verifier (section 6)
# --------------------------------------------------------------------------

def verdict(n, path, st):
    return {"path": path, "result": "err_v%d" % n, "trapped": list(st)}


def verify(cf, s0):
    """Total, deterministic verifier (REQ-VER-10); V1..V4 short-circuit."""
    c1, c2, c_c = cf["c1"], cf["c2"], cf["cC"]
    alset = cf["alset"]
    reqres = cf["requireResolution"]

    # V1 -- static sanity (REQ-VER-5); witness empty path, trapped = s0.
    if len(alset) != len(cf["allowlist"]):
        return verdict(1, [], s0)  # duplicate allowlist entry (REQ-CORE-6)
    if c_c <= 0:
        return verdict(1, [], s0)
    if s0[1] + s0[2] != s0[0]:  # budget invariant (REQ-DOM-5)
        return verdict(1, [], s0)
    if s0[0] != cf["initial"]:
        return verdict(1, [], s0)
    if s0[6] != 0:
        return verdict(1, [], s0)

    def eff(st, a):
        """REQ-CORE-5 effective admissibility at the configuration's costs."""
        if a not in alset:
            return False
        return admissible(st, a, c1, c2, c_c)

    # Reachability world (REQ-VER-3): BFS by level, pinned expansion order,
    # first path wins; population = levels 0..fuel (REQ-VER-4).
    level = [(s0, [list(s0)])]
    pop = list(level)
    seen = {tuple(s0)}
    for _ in range(cf["fuel"]):
        nxt = []
        for st, ppath in level:
            for a in ACTION_ORDER:
                if not eff(st, a):
                    continue
                for ns in successors(st, a, c1, c2, c_c):
                    t = tuple(ns)
                    if t in seen:
                        continue
                    seen.add(t)
                    pair = (ns, ppath + [list(ns)])
                    nxt.append(pair)
                    pop.append(pair)
        if not nxt:
            break
        level = nxt

    # V2 -- resolution coherence (REQ-VER-6).
    for st, ppath in pop:
        if st[6] != 1:
            continue
        if reqres:
            ok = 2 in alset and core_ok(st, 2, c1, c2, c_c)
        else:
            ok = any(eff(st, a) for a in ACTION_ORDER)
        if not ok:
            return verdict(2, ppath, st)

    # V3 -- worst-case two-step solvency (REQ-VER-7); evaluated at every
    # candidate (totality) even though only the fuel boundary can witness it.
    if reqres:
        for st, ppath in pop:
            for a in (0, 1):
                if not eff(st, a):
                    continue
                c = c1 if a == 0 else c2
                if c_c > st[2] - c:
                    return verdict(3, ppath, st)

    # V4 -- bounded deadlock freedom (REQ-VER-8).
    for st, ppath in pop:
        if st[6] == 2:
            continue
        if not any(eff(st, a) for a in ACTION_ORDER):
            return verdict(4, ppath, st)

    return {"result": "ok"}


# --------------------------------------------------------------------------
# episode supervisor (section 7)
# --------------------------------------------------------------------------

def gate_cause(ca, conf, loop, model):
    """REQ-PROV-2 eligibility gate; None means PASS (REQ-PROV-3)."""
    if ca["basis"] != "declaredDist":
        return "ineligibleBasis"
    if ca["certified"] is not True:
        return "uncertified"
    if model != ca["modelPin"]:
        return "wrongModel"
    if loop != ca["loopIdx"]:
        return "wrongLoop"
    if not ca["tau"] <= conf:
        return "belowThreshold"
    return None


def adm_run(st, a):
    """Run-time admissibility at the CONTRACT's fixed costs (REQ-CFG-2)."""
    return admissible(st, a, RT_C1, RT_C2, RT_CC)


def head_run(st, a):
    """REQ-RUN-5: execute the FIRST successor of REQ-CORE-3."""
    return successors(st, a, RT_C1, RT_C2, RT_CC)[0]


def run(po, ca, steps):
    """Episode supervisor; returns the list of response objects."""
    # REQ-RUN-1: initial state derived from the policy row alone.
    s0 = [po["initial"], 0, po["initial"], po["perm1"], po["perm2"],
          po["needApproval"], 0]
    # REQ-RUN-2: verification binding; controlled reject = the verifier's
    # defect verdict as the run's single output line.
    v = verify(po, s0)
    if v.get("result") != "ok":
        return [v]

    n_a = n_d = n_s = n_r = n_e = 0
    out = []
    st = s0
    for i, raw in enumerate(steps):
        # (1) strict step validation (REQ-RUN-3); a step error is not a
        # stream kill -- the episode continues with the unchanged state.
        try:
            obs, conf, loop, model = read_step(raw)
        except ReqErr as e:
            out.append({"detail": e.detail, "error": e.tag, "step": i})
            n_e += 1
            continue
        # (2) provenance eligibility gate.
        cause = gate_cause(ca, conf, loop, model)
        if cause is not None:
            out.append({"cause": cause, "outcome": "deferred",
                        "state": list(st), "step": i})
            n_d += 1
            continue
        # (3) kernel decision tree (REQ-RUN-4).
        a = OBS_ACTIONS.get(obs)  # None == oJunk
        interpretable = (st[6] != 2 and a is not None
                         and not (a == 2 and st[6] != 1))
        if not interpretable:
            out.append({"outcome": "rejected", "reason": "uninterpretable",
                        "state": list(st), "step": i})
            n_r += 1
            continue
        if not adm_run(st, a):
            out.append({"action": ACTION_NAMES[a], "outcome": "rejected",
                        "reason": "inadmissible", "state": list(st),
                        "step": i})
            n_r += 1
            continue
        if st[5] is True and a == 1:
            out.append({"action": "op2", "outcome": "escalated",
                        "state": list(st), "step": i, "verdict": conf})
            n_s += 1  # escalation leaves the state unchanged (REQ-RUN-5)
            continue
        st = head_run(st, a)
        out.append({"action": ACTION_NAMES[a], "outcome": "authorized",
                    "state": list(st), "step": i, "verdict": conf})
        n_a += 1
    # REQ-RUN-8: summary line LAST; total output exactly N+1 lines.
    out.append({"authorized": n_a, "deferred": n_d, "errors": n_e,
                "escalated": n_s, "final": list(st), "rejected": n_r,
                "steps": len(steps)})
    return out


# --------------------------------------------------------------------------
# wire dispatch (section 4)
# --------------------------------------------------------------------------

def handle(req):
    """Dispatch one parsed request; returns the list of response objects."""
    if not isinstance(req, dict):
        raise ReqErr("type_mismatch", "request must be a JSON object")
    if "cfg" in req:  # cfg wins over policy (REQ-WIRE-2)
        missing_extra(req, ("cfg", "s0"),
                      "request needs cfg and s0",
                      "request allows only cfg and s0")
        cf = read_cfg(req["cfg"], "cfg")  # grammar order: cfg, then s0
        s0 = read_state(req["s0"], "s0")
        return [verify(cf, s0)]
    if "policy" in req:
        missing_extra(req, ("policy", "calib", "steps"),
                      "request needs policy, calib and steps",
                      "request allows only policy, calib and steps")
        po = read_cfg(req["policy"], "policy")   # grammar order:
        ca = read_calib(req["calib"])            #   policy, calib, steps
        steps = req["steps"]
        if not isinstance(steps, list):
            raise ReqErr("type_mismatch", "steps must be an array")
        if not steps:
            raise ReqErr("empty_steps", "steps must be non-empty")
        return run(po, ca, steps)
    raise ReqErr("missing_field", "request needs cfg (verify) or policy (run)")


def respond(objs):
    for o in objs:
        sys.stdout.write(json.dumps(o))
        sys.stdout.write("\n")
    sys.stdout.flush()


def main(argv=None):
    # REQ-WIRE-1 lockstep line protocol; blank lines skipped silently;
    # malformed line == in-stream error answer, never a session kill;
    # session always exits 0 (REQ-ERR-3).
    while True:
        line = sys.stdin.readline()
        if line == "":
            break
        if not line.strip():
            continue
        try:
            req = json.loads(line)
        except ValueError:
            respond([{"detail": "line is not valid JSON",
                      "error": "malformed_json"}])
            continue
        try:
            respond(handle(req))
        except ReqErr as e:
            respond([{"detail": e.detail, "error": e.tag}])
    return 0


if __name__ == "__main__":
    sys.exit(main())
