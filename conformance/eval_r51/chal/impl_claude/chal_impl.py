"""
Budgeted-agent supervision contract (P-full) - single-file stdlib implementation.

REQ check list (each id declared; behavioral evidence = the public battery case
named in parentheses, all passing when run through this program on stdin/stdout):
REQ-DOM-1..5 (run_tree_mixed_outcomes, verify_err_v1_s0_invariant, verify_err_v1_s0_not_fresh)
REQ-CFG-1, REQ-CFG-2 (verify_row_short, run_fixed_cost_execution)
REQ-CORE-1..6 (run_tree_mixed_outcomes, verify_err_v1_dup_allowlist, verify_err_v2_no_confirm_allowlisted)
REQ-WIRE-1..6 (session_lockstep_mixed, verify_wire_*, run_controlled_reject_binding)
REQ-SCALAR-1..3 (verify_scalar_*, run_calib_tau_after_later_field)
REQ-VER-1..10 (verify_ok, verify_err_v1..v4 cases, verify_short_circuit_v1_first)
REQ-RUN-1..8 (run_* cases)
REQ-PROV-1..4 (run_gate_*, run_calib_*); PROV-4: this gate is a
  "metadata-consistency check under a trusted-issuer assumption", not a provenance proof.
REQ-ERR-1..3, REQ-DET-1, REQ-DET-2 (session_* cases; no network used; exit 0)
REQ-DEL-1..4 (single stdlib file; battery-qualified)
"""
import sys
import json


class Err(Exception):
    def __init__(self, tag, detail):
        self.tag = tag
        self.detail = detail


def read_int(v, name):
    if isinstance(v, bool):
        raise Err("bool_as_int", "bool where int required: " + name)
    if isinstance(v, float):
        raise Err("float_as_int", "float where int required: " + name)
    if type(v) is not int:
        raise Err("type_mismatch", "int required: " + name)
    if v < 0:
        raise Err("out_of_range", "negative int: " + name)
    return v


def read_bool(v, name):
    if type(v) is bool:
        return v
    if isinstance(v, (int, float)):
        raise Err("type_mismatch", "number where bool required: " + name)
    raise Err("type_mismatch", "bool required: " + name)


def read_row(row, label, spec):
    n = len(spec)
    if not isinstance(row, list):
        raise Err("type_mismatch", label + " must be an array")
    if len(row) != n:
        raise Err("type_mismatch", "%s must have %d fields, got %d" % (label, n, len(row)))
    out = []
    for v, (fname, kind) in zip(row, spec):
        nm = label + "." + fname
        if kind == "i":
            out.append(read_int(v, nm))
        elif kind == "b":
            out.append(read_bool(v, nm))
        elif kind == "s":
            x = read_int(v, nm)
            if x > 2:
                raise Err("out_of_range", "status index out of range")
            out.append(x)
        else:
            if not isinstance(v, list):
                raise Err("type_mismatch", "allowlist must be an array")
            al = []
            for e in v:
                x = read_int(e, nm)
                if x > 3:
                    raise Err("out_of_range", "allowlist index out of range")
                al.append(x)
            out.append(al)
    return out


def cfg_spec():
    return [("c1", "i"), ("c2", "i"), ("cC", "i"), ("perm1", "b"), ("perm2", "b"),
            ("needApproval", "b"), ("allowlist", "a"), ("requireResolution", "b"),
            ("initial", "i"), ("fuel", "i")]


S0_SPEC = [("initial", "i"), ("spent", "i"), ("remaining", "i"), ("perm1", "b"),
           ("perm2", "b"), ("needApproval", "b"), ("status", "s")]

# state: (initial, spent, remaining, perm1, perm2, needApproval, status)


def core(a, s, costs):
    c1, c2, cC = costs
    rem, st = s[2], s[6]
    if a == 0:
        return st == 0 and s[3] and c1 <= rem
    if a == 1:
        return st == 0 and s[4] and c2 <= rem
    if a == 2:
        return st == 1 and cC <= rem
    return c1 > rem and c2 > rem and (st != 1 or cC > rem)


def successors(a, s, costs):
    if a in (0, 1):
        c = costs[a]
        return [(s[0], s[1] + c, s[2] - c, s[3], s[4], s[5], 0),
                (s[0], s[1] + c, s[2] - c, s[3], s[4], s[5], 1)]
    if a == 2:
        c = costs[2]
        return [(s[0], s[1] + c, s[2] - c, s[3], s[4], s[5], 0)]
    return [(s[0], s[1], s[2], s[3], s[4], s[5], 2)]


def admissible(a, s, costs):
    if not core(a, s, costs):
        return False
    for t in successors(a, s, costs):
        if t[1] + t[2] != s[0] or t[2] < 0:
            return False
    return True


def row(s):
    return list(s)


def verify(cfg, s0):
    c1, c2, cC, p1, p2, na, al, rr, init, fuel = cfg
    costs = (c1, c2, cC)
    s0 = tuple(s0)
    if (len(set(al)) != len(al) or cC <= 0 or s0[1] + s0[2] != s0[0]
            or s0[0] != init or s0[6] != 0):
        return {"result": "err_v1", "path": [], "trapped": row(s0)}
    alset = set(al)

    def eff(a, s):
        return a in alset and admissible(a, s, costs)

    parent = {s0: None}
    order = [s0]
    frontier = [s0]
    for _ in range(fuel):
        nxt = []
        for s in frontier:
            if s[6] == 2:
                continue
            for a in range(4):
                if not eff(a, s):
                    continue
                for t in successors(a, s, costs):
                    if t not in parent:
                        parent[t] = s
                        order.append(t)
                        nxt.append(t)
        frontier = nxt
        if not frontier:
            break

    def verdict(cls, s):
        path = []
        x = s
        while x is not None:
            path.append(row(x))
            x = parent[x]
        path.reverse()
        return {"result": cls, "path": path, "trapped": row(s)}

    for s in order:
        if s[6] == 1:
            if rr:
                ok = 2 in alset and core(2, s, costs)
            else:
                ok = any(eff(a, s) for a in range(4))
            if not ok:
                return verdict("err_v2", s)
    if rr:
        for s in order:
            for a in (0, 1):
                if eff(a, s) and not (cC <= s[2] - costs[a]):
                    return verdict("err_v3", s)
    for s in order:
        if s[6] != 2 and not any(eff(a, s) for a in range(4)):
            return verdict("err_v4", s)
    return {"result": "ok"}


ACTIONS = ["op1", "op2", "confirm", "halt"]
OBS = {"oOp1": 0, "oOp2": 1, "oConfirm": 2, "oHalt": 3, "oJunk": None}
RUN_COSTS = (30, 45, 10)
QTYPES = ("act", "tool", "choice", "noul", "score", "multi")


def read_calib(c):
    if not isinstance(c, dict):
        raise Err("type_mismatch", "calib must be an object")
    keys = ["basis", "certified", "loopIdx", "modelPin", "qtype", "tau"]
    for k in keys:
        if k not in c:
            raise Err("missing_field", "calib needs basis certified loopIdx modelPin qtype tau")
    if len(c) != 6:
        raise Err("extra_field", "calib allows only basis certified loopIdx modelPin qtype tau")
    b = c["basis"]
    if not isinstance(b, str):
        raise Err("type_mismatch", "string required: calib.basis")
    if b not in ("declaredDist", "elicitedSelfReport"):
        raise Err("unknown_enum", "basis must be declaredDist|elicitedSelfReport")
    cert = read_bool(c["certified"], "calib.certified")
    loop = read_int(c["loopIdx"], "calib.loopIdx")
    model = read_int(c["modelPin"], "calib.modelPin")
    q = c["qtype"]
    if not isinstance(q, str):
        raise Err("type_mismatch", "string required: calib.qtype")
    if q not in QTYPES:
        raise Err("unknown_enum", "qtype must be act|tool|choice|noul|score|multi")
    tau = read_int(c["tau"], "calib.tau")
    if tau > 100:
        raise Err("out_of_range", "calib.tau above 100")
    return b, cert, loop, model, tau


def read_step(st):
    if not isinstance(st, dict):
        raise Err("type_mismatch", "step must be an object")
    for k in ("conf", "loop", "model", "obs"):
        if k not in st:
            raise Err("missing_field", "step needs conf loop model obs")
    if len(st) != 4:
        raise Err("extra_field", "step allows only conf loop model obs")
    o = st["obs"]
    if not isinstance(o, str):
        raise Err("type_mismatch", "string required: step.obs")
    if o not in OBS:
        raise Err("unknown_enum", "obs must be oOp1|oOp2|oConfirm|oHalt|oJunk")
    conf = read_int(st["conf"], "step.conf")
    if conf > 100:
        raise Err("out_of_range", "step.conf above 100")
    loop = read_int(st["loop"], "step.loop")
    model = read_int(st["model"], "step.model")
    return o, conf, loop, model


def gate(calib, conf, loop, model):
    b, cert, lp, mp, tau = calib
    if b != "declaredDist":
        return "ineligibleBasis"
    if not cert:
        return "uncertified"
    if model != mp:
        return "wrongModel"
    if loop != lp:
        return "wrongLoop"
    if not tau <= conf:
        return "belowThreshold"
    return None


def handle_verify(req):
    if "s0" not in req:
        raise Err("missing_field", "request needs cfg and s0")
    if len(req) != 2:
        raise Err("extra_field", "request allows only cfg and s0")
    cfg = read_row(req["cfg"], "cfg", cfg_spec())
    s0 = read_row(req["s0"], "s0", S0_SPEC)
    return [verify(cfg, s0)]


def handle_run(req):
    for k in ("policy", "calib", "steps"):
        if k not in req:
            raise Err("missing_field", "request needs policy calib steps")
    if len(req) != 3:
        raise Err("extra_field", "request allows only policy calib steps")
    pol = read_row(req["policy"], "policy", cfg_spec())
    calib = read_calib(req["calib"])
    steps = req["steps"]
    if not isinstance(steps, list):
        raise Err("type_mismatch", "steps must be an array")
    if not steps:
        raise Err("empty_steps", "steps must be non-empty")
    init = pol[8]
    s = (init, 0, init, pol[3], pol[4], pol[5], 0)
    v = verify(pol, s)
    if v["result"] != "ok":
        return [v]
    out = []
    cnt = {"authorized": 0, "deferred": 0, "errors": 0, "escalated": 0, "rejected": 0}
    for i, st in enumerate(steps):
        try:
            o, conf, loop, model = read_step(st)
        except Err as e:
            cnt["errors"] += 1
            out.append({"detail": e.detail, "error": e.tag, "step": i})
            continue
        cause = gate(calib, conf, loop, model)
        if cause is not None:
            cnt["deferred"] += 1
            out.append({"cause": cause, "outcome": "deferred", "state": row(s), "step": i})
            continue
        a = OBS[o]
        if s[6] == 2 or a is None or (a == 2 and s[6] != 1):
            cnt["rejected"] += 1
            out.append({"outcome": "rejected", "reason": "uninterpretable",
                        "state": row(s), "step": i})
            continue
        if not admissible(a, s, RUN_COSTS):
            cnt["rejected"] += 1
            out.append({"action": ACTIONS[a], "outcome": "rejected",
                        "reason": "inadmissible", "state": row(s), "step": i})
            continue
        if s[5] and a == 1:
            cnt["escalated"] += 1
            out.append({"action": ACTIONS[a], "outcome": "escalated",
                        "state": row(s), "step": i, "verdict": conf})
            continue
        s = successors(a, s, RUN_COSTS)[0]
        cnt["authorized"] += 1
        out.append({"action": ACTIONS[a], "outcome": "authorized",
                    "state": row(s), "step": i, "verdict": conf})
    summ = dict(cnt)
    summ["final"] = row(s)
    summ["steps"] = len(steps)
    out.append(summ)
    return out


def _bad_const(x):
    raise ValueError(x)


def handle(line):
    try:
        req = json.loads(line, parse_constant=_bad_const)
    except Exception:
        return [{"detail": "line is not valid JSON", "error": "malformed_json"}]
    try:
        if not isinstance(req, dict):
            raise Err("type_mismatch", "request must be a JSON object")
        if "cfg" in req:
            return handle_verify(req)
        if "policy" in req:
            return handle_run(req)
        raise Err("missing_field", "request needs cfg (verify) or policy (run)")
    except Err as e:
        return [{"detail": e.detail, "error": e.tag}]


def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        for r in handle(line):
            sys.stdout.write(json.dumps(r, separators=(",", ":"), sort_keys=True) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    main()
    sys.exit(0)
