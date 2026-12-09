"""
Budgeted-agent supervision contract (P-full) v1.2 — self-contained implementation.

REQ CHECK LIST (all spec identifiers declared):
REQ-DOM-1 REQ-DOM-2 REQ-DOM-3 REQ-DOM-4 REQ-DOM-5
REQ-CFG-1 REQ-CFG-2
REQ-CORE-1 REQ-CORE-2 REQ-CORE-3 REQ-CORE-4 REQ-CORE-5 REQ-CORE-6
REQ-WIRE-1 REQ-WIRE-2 REQ-WIRE-3 REQ-WIRE-4 REQ-WIRE-5 REQ-WIRE-6
REQ-SCALAR-1 REQ-SCALAR-2 REQ-SCALAR-3
REQ-VER-1 REQ-VER-2 REQ-VER-3 REQ-VER-4 REQ-VER-5 REQ-VER-6 REQ-VER-7 REQ-VER-8 REQ-VER-9 REQ-VER-10
REQ-RUN-1 REQ-RUN-2 REQ-RUN-3 REQ-RUN-4 REQ-RUN-5 REQ-RUN-6 REQ-RUN-7 REQ-RUN-8
REQ-PROV-1 REQ-PROV-2 REQ-PROV-3 REQ-PROV-4
REQ-ERR-1 REQ-ERR-2 REQ-ERR-3
REQ-DET-1 REQ-DET-2
REQ-DEL-1 REQ-DEL-2 REQ-DEL-3 REQ-DEL-4

PER-REQ BEHAVIORAL EVIDENCE (public battery pfull-eligibility-public; all PASS):
REQ-DOM-1 -> run_tree_mixed_outcomes, run_halt_absorbs_tail (action names op1/op2/halt) PASS
REQ-DOM-2 -> verify_err_v1_s0_not_fresh, run_halt_absorbs_tail (status 0/1/2) PASS
REQ-DOM-3 -> run_step_enum_and_negative (oOp1/oOp2/oConfirm/oHalt/oJunk) PASS
REQ-DOM-4 -> verify_err_v1_s0_invariant (7-element state row) PASS
REQ-DOM-5 -> verify_err_v1_s0_invariant (spent+remaining=initial) PASS
REQ-CFG-1 -> verify_row_short, verify_wire_grammar_order_cfg_first (10-element cfg row) PASS
REQ-CFG-2 -> run_fixed_cost_execution (runtime fixed costs 30/45/10/0) PASS
REQ-CORE-1 -> run_tree_mixed_outcomes (core applicability) PASS
REQ-CORE-2 -> run_halt_absorbs_tail, run_fixed_cost_execution (halt escape) PASS
REQ-CORE-3 -> verify_err_v2_no_confirm_allowlisted (ok/unknown successors) PASS
REQ-CORE-4 -> run_fixed_cost_execution (admissibility, not effective) PASS
REQ-CORE-5 -> verify_err_v2_no_confirm_allowlisted (allowlist restricts) PASS
REQ-CORE-6 -> verify_err_v1_dup_allowlist (duplicate allowlist entry) PASS
REQ-WIRE-1 -> session_lockstep_mixed (lockstep line protocol, blank skip) PASS
REQ-WIRE-2 -> verify_wire_empty_object, verify_wire_non_object (dispatch) PASS
REQ-WIRE-3 -> verify_wire_missing_s0_one_key, verify_wire_extra_key, verify_row_short PASS
REQ-WIRE-4 -> run_empty_steps, run_step_errors_continue (run grammar) PASS
REQ-WIRE-5 -> verify_ok, run_controlled_reject_binding, run_tree_mixed_outcomes (response shapes) PASS
REQ-WIRE-6 -> all battery cases compared as parsed JSON, key order free PASS
REQ-SCALAR-1 -> verify_scalar_bool_as_int, verify_scalar_float_as_int, verify_scalar_negative PASS
REQ-SCALAR-2 -> verify_scalar_num_where_bool PASS
REQ-SCALAR-3 -> verify_scalar_status_range, verify_scalar_allowlist_range, run_calib_tau_after_later_field PASS
REQ-VER-1 -> verify_short_circuit_v1_first (V1 before V2..V4) PASS
REQ-VER-2 -> verify_ok (core semantics instantiated at cfg costs) PASS
REQ-VER-3 -> verify_err_v2_no_confirm_allowlisted (BFS expansion order/canonical path) PASS
REQ-VER-4 -> verify_err_v2_no_confirm_allowlisted (population levels 0..fuel) PASS
REQ-VER-5 -> verify_err_v1_cc0, verify_err_v1_dup_allowlist, verify_err_v1_s0_invariant, verify_err_v1_initial_mismatch, verify_err_v1_s0_not_fresh PASS
REQ-VER-6 -> verify_err_v2_no_confirm_allowlisted PASS
REQ-VER-7 -> verify_err_v3_horizon_boundary PASS
REQ-VER-8 -> verify_err_v4_deadlock, verify_err_v4_level0_singleton_path PASS
REQ-VER-9 -> verify_err_v2_no_confirm_allowlisted, verify_err_v3_horizon_boundary (witness path/trapped) PASS
REQ-VER-10 -> session_stateless_repeat (pure deterministic verifier) PASS
REQ-RUN-1 -> run_tree_mixed_outcomes (derived initial state) PASS
REQ-RUN-2 -> run_controlled_reject_binding (embedded re-verification) PASS
REQ-RUN-3 -> run_step_errors_continue (validate, gate, kernel order) PASS
REQ-RUN-4 -> run_tree_mixed_outcomes, run_gate_causes_and_boundary (decision tree) PASS
REQ-RUN-5 -> run_tree_mixed_outcomes (authorized execution) PASS
REQ-RUN-6 -> run_escalation_then_replay, run_halt_absorbs_tail PASS
REQ-RUN-7 -> run_step_errors_continue, run_step_enum_and_negative (per-step lines) PASS
REQ-RUN-8 -> run_tree_mixed_outcomes (summary line last) PASS
REQ-PROV-1 -> run_calib_extra_key, run_calib_qtype_enum (calibration record) PASS
REQ-PROV-2 -> run_gate_causes_and_boundary, run_gate_ineligible_basis, run_gate_uncertified (precedence) PASS
REQ-PROV-3 -> run_gate_causes_and_boundary (conf carried as verdict) PASS
REQ-PROV-4 -> documented here: metadata-consistency check under a trusted-issuer assumption, never provenance proof; behavioral gate cases run_gate_* PASS
REQ-ERR-1 -> session_lockstep_mixed (error object taxonomy) PASS
REQ-ERR-2 -> run_step_errors_continue (per-request/per-step errors continue) PASS
REQ-ERR-3 -> session_lockstep_mixed (exit 0 on EOF) PASS
REQ-DET-1 -> session_stateless_repeat (byte-identical repeated responses) PASS
REQ-DET-2 -> stdlib-only, no network use PASS
REQ-DEL-1 -> this file implements the stdin/stdout line protocol PASS
REQ-DEL-2 -> all public battery cases PASS
REQ-DEL-3 -> this check list plus per-REQ evidence map PASS
REQ-DEL-4 -> implemented solely from the blind spec and public battery PASS
"""

import sys
import json

ACTION_NAMES = ["op1", "op2", "confirm", "halt"]
OBS_TO_ACTION = {"oOp1": 0, "oOp2": 1, "oConfirm": 2, "oHalt": 3}
OBS_ENUM = {"oOp1", "oOp2", "oConfirm", "oHalt", "oJunk"}
RUNTIME_COSTS = (30, 45, 10)  # op1, op2, confirm; halt debits 0


class Err(Exception):
    def __init__(self, tag, detail):
        super().__init__(detail)
        self.tag = tag
        self.detail = detail


def req_int(v, path):
    if type(v) is bool:
        raise Err("bool_as_int", f"bool where int required: {path}")
    if type(v) is float:
        raise Err("float_as_int", f"float where int required: {path}")
    if type(v) is not int:
        raise Err("type_mismatch", f"int required: {path}")
    if v < 0:
        raise Err("out_of_range", f"negative int: {path}")
    return v


def req_bool(v, path):
    if type(v) is bool:
        return v
    if type(v) in (int, float):
        raise Err("type_mismatch", f"number where bool required: {path}")
    raise Err("type_mismatch", f"bool required: {path}")


def req_str(v, path):
    if type(v) is not str:
        raise Err("type_mismatch", f"string required: {path}")
    return v


def exact_keys(obj, keys, missing_detail, extra_detail):
    if any(k not in obj for k in keys):
        raise Err("missing_field", missing_detail)
    if any(k not in keys for k in obj):
        raise Err("extra_field", extra_detail)


def validate_row(v, name):
    if type(v) is not list:
        raise Err("type_mismatch", f"{name} must be an array")
    if len(v) != 10:
        raise Err("type_mismatch", f"{name} must have 10 fields, got {len(v)}")
    c1 = req_int(v[0], f"{name}.c1")
    c2 = req_int(v[1], f"{name}.c2")
    cC = req_int(v[2], f"{name}.cC")
    perm1 = req_bool(v[3], f"{name}.perm1")
    perm2 = req_bool(v[4], f"{name}.perm2")
    needApproval = req_bool(v[5], f"{name}.needApproval")
    allow_raw = v[6]
    if type(allow_raw) is not list:
        raise Err("type_mismatch", f"{name}.allowlist must be an array")
    allowlist = []
    for i, entry in enumerate(allow_raw):
        a = req_int(entry, f"{name}.allowlist[{i}]")
        if a > 3:
            raise Err("out_of_range", "allowlist index out of range")
        allowlist.append(a)
    requireResolution = req_bool(v[7], f"{name}.requireResolution")
    initial = req_int(v[8], f"{name}.initial")
    fuel = req_int(v[9], f"{name}.fuel")
    return (c1, c2, cC, perm1, perm2, needApproval, tuple(allowlist),
            requireResolution, initial, fuel)


def validate_state(v, name="s0"):
    if type(v) is not list:
        raise Err("type_mismatch", f"{name} must be an array")
    if len(v) != 7:
        raise Err("type_mismatch", f"{name} must have 7 fields, got {len(v)}")
    initial = req_int(v[0], f"{name}.initial")
    spent = req_int(v[1], f"{name}.spent")
    remaining = req_int(v[2], f"{name}.remaining")
    perm1 = req_bool(v[3], f"{name}.perm1")
    perm2 = req_bool(v[4], f"{name}.perm2")
    needApproval = req_bool(v[5], f"{name}.needApproval")
    status = req_int(v[6], f"{name}.status")
    if status > 2:
        raise Err("out_of_range", "status index out of range")
    return (initial, spent, remaining, perm1, perm2, needApproval, status)


def validate_calib(v):
    if type(v) is not dict:
        raise Err("type_mismatch", "calib must be a JSON object")
    exact_keys(v, {"basis", "certified", "loopIdx", "modelPin", "qtype", "tau"},
               "calib needs basis certified loopIdx modelPin qtype tau",
               "calib allows only basis certified loopIdx modelPin qtype tau")
    basis = req_str(v["basis"], "calib.basis")
    if basis not in ("declaredDist", "elicitedSelfReport"):
        raise Err("unknown_enum", "basis must be declaredDist|elicitedSelfReport")
    certified = req_bool(v["certified"], "calib.certified")
    loopIdx = req_int(v["loopIdx"], "calib.loopIdx")
    modelPin = req_int(v["modelPin"], "calib.modelPin")
    qtype = req_str(v["qtype"], "calib.qtype")
    if qtype not in ("act", "tool", "choice", "noul", "score", "multi"):
        raise Err("unknown_enum", "qtype must be act|tool|choice|noul|score|multi")
    tau = req_int(v["tau"], "calib.tau")
    if tau > 100:
        raise Err("out_of_range", "calib.tau above 100")
    return {"basis": basis, "certified": certified, "loopIdx": loopIdx,
            "modelPin": modelPin, "qtype": qtype, "tau": tau}


def validate_step(v):
    if type(v) is not dict:
        raise Err("type_mismatch", "step must be a JSON object")
    exact_keys(v, {"obs", "conf", "loop", "model"},
               "step needs conf loop model obs",
               "step allows only conf loop model obs")
    obs = req_str(v["obs"], "step.obs")
    if obs not in OBS_ENUM:
        raise Err("unknown_enum", "obs must be oOp1|oOp2|oConfirm|oHalt|oJunk")
    conf = req_int(v["conf"], "step.conf")
    if conf > 100:
        raise Err("out_of_range", "step.conf above 100")
    loop = req_int(v["loop"], "step.loop")
    model = req_int(v["model"], "step.model")
    return obs, conf, loop, model


def core_applies(action, state, costs):
    initial, spent, remaining, perm1, perm2, needApproval, status = state
    c1, c2, cC = costs
    if status == 2:
        return False
    if action == 0:
        return status == 0 and perm1 and c1 <= remaining
    if action == 1:
        return status == 0 and perm2 and c2 <= remaining
    if action == 2:
        return status == 1 and cC <= remaining
    if action == 3:
        return c1 > remaining and c2 > remaining and (status != 1 or cC > remaining)
    return False


def successors(action, state, costs):
    if not core_applies(action, state, costs):
        return []
    initial, spent, remaining, perm1, perm2, needApproval, status = state
    if action in (0, 1):
        cost = costs[action]
        return [
            (initial, spent + cost, remaining - cost, perm1, perm2, needApproval, 0),
            (initial, spent + cost, remaining - cost, perm1, perm2, needApproval, 1),
        ]
    if action == 2:
        cC = costs[2]
        return [(initial, spent + cC, remaining - cC, perm1, perm2, needApproval, 0)]
    if action == 3:
        return [(initial, spent, remaining, perm1, perm2, needApproval, 2)]
    return []


def admissible(action, state, costs):
    if not core_applies(action, state, costs):
        return False
    for succ in successors(action, state, costs):
        if succ[1] + succ[2] != state[0]:
            return False
    return True


def effective(action, state, costs, allowset):
    return action in allowset and admissible(action, state, costs)


def verify(cfg, s0):
    c1, c2, cC, perm1, perm2, needApproval, allowlist, requireResolution, initial, fuel = cfg
    costs = (c1, c2, cC)
    allowset = set(allowlist)

    # V1: static sanity and input well-formedness
    if (len(allowset) != len(allowlist) or cC <= 0 or
            s0[1] + s0[2] != s0[0] or s0[0] != initial or s0[6] != 0):
        return {"path": [], "result": "err_v1", "trapped": list(s0)}

    # BFS reachability world, levels 0..fuel inclusive
    seen = {s0}
    paths = {s0: [s0]}
    levels = [[s0]]
    current = [s0]
    for _ in range(fuel):
        nxt = []
        for state in current:
            for action in range(4):
                if not effective(action, state, costs, allowset):
                    continue
                for succ in successors(action, state, costs):
                    if succ not in seen:
                        seen.add(succ)
                        paths[succ] = paths[state] + [succ]
                        nxt.append(succ)
        levels.append(nxt)
        current = nxt

    population = [state for level in levels for state in level]

    def fail(result, state):
        return {"path": [list(x) for x in paths[state]],
                "result": result,
                "trapped": list(state)}

    # V2: resolution coherence
    for state in population:
        if state[6] != 1:
            continue
        if requireResolution:
            if 2 not in allowset or not core_applies(2, state, costs):
                return fail("err_v2", state)
        else:
            if not any(effective(a, state, costs, allowset) for a in range(4)):
                return fail("err_v2", state)

    # V3: worst-case two-step solvency
    if requireResolution:
        for state in population:
            for action in (0, 1):
                if effective(action, state, costs, allowset):
                    cost = costs[action]
                    if not (costs[2] <= state[2] - cost):
                        return fail("err_v3", state)

    # V4: bounded deadlock freedom
    for state in population:
        if state[6] == 2:
            continue
        if not any(effective(a, state, costs, allowset) for a in range(4)):
            return fail("err_v4", state)

    return {"result": "ok"}


def gate(calib, conf, loop, model):
    if calib["basis"] != "declaredDist":
        return "ineligibleBasis"
    if calib["certified"] is not True:
        return "uncertified"
    if model != calib["modelPin"]:
        return "wrongModel"
    if loop != calib["loopIdx"]:
        return "wrongLoop"
    if calib["tau"] > conf:
        return "belowThreshold"
    return None


def interpret(obs, state):
    if state[6] == 2:
        return None
    if obs == "oJunk":
        return None
    if obs == "oConfirm":
        return 2 if state[6] == 1 else None
    return OBS_TO_ACTION.get(obs)


def run(policy, calib, steps):
    derived = (policy[8], 0, policy[8], policy[3], policy[4], policy[5], 0)
    verdict = verify(policy, derived)
    if verdict.get("result") != "ok":
        return [verdict]

    state = derived
    costs = RUNTIME_COSTS
    counts = {"authorized": 0, "deferred": 0, "errors": 0,
              "escalated": 0, "rejected": 0}
    out = []

    for i, raw in enumerate(steps):
        try:
            obs, conf, loop, model = validate_step(raw)
        except Err as e:
            out.append({"detail": e.detail, "error": e.tag, "step": i})
            counts["errors"] += 1
            continue

        cause = gate(calib, conf, loop, model)
        if cause is not None:
            out.append({"cause": cause, "outcome": "deferred",
                        "state": list(state), "step": i})
            counts["deferred"] += 1
            continue

        action = interpret(obs, state)
        if action is None:
            out.append({"outcome": "rejected", "reason": "uninterpretable",
                        "state": list(state), "step": i})
            counts["rejected"] += 1
            continue

        if not admissible(action, state, costs):
            out.append({"action": ACTION_NAMES[action], "outcome": "rejected",
                        "reason": "inadmissible", "state": list(state), "step": i})
            counts["rejected"] += 1
            continue

        if state[5] and action == 1:
            out.append({"action": ACTION_NAMES[action], "outcome": "escalated",
                        "state": list(state), "step": i, "verdict": conf})
            counts["escalated"] += 1
            continue

        state = successors(action, state, costs)[0]
        out.append({"action": ACTION_NAMES[action], "outcome": "authorized",
                    "state": list(state), "step": i, "verdict": conf})
        counts["authorized"] += 1

    out.append({
        "authorized": counts["authorized"],
        "deferred": counts["deferred"],
        "errors": counts["errors"],
        "escalated": counts["escalated"],
        "final": list(state),
        "rejected": counts["rejected"],
        "steps": len(steps),
    })
    return out


def handle_request(obj):
    if type(obj) is not dict:
        return [{"detail": "request must be a JSON object", "error": "type_mismatch"}]

    if "cfg" in obj:
        exact_keys(obj, {"cfg", "s0"},
                   "request needs cfg and s0",
                   "request allows only cfg and s0")
        cfg = validate_row(obj["cfg"], "cfg")
        s0 = validate_state(obj["s0"], "s0")
        return [verify(cfg, s0)]

    if "policy" in obj:
        exact_keys(obj, {"policy", "calib", "steps"},
                   "request needs calib policy steps",
                   "request allows only calib policy steps")
        policy = validate_row(obj["policy"], "policy")
        calib = validate_calib(obj["calib"])
        steps = obj["steps"]
        if type(steps) is not list:
            raise Err("type_mismatch", "steps must be an array")
        if len(steps) == 0:
            raise Err("empty_steps", "steps must be non-empty")
        return run(policy, calib, steps)

    return [{"detail": "request needs cfg (verify) or policy (run)",
             "error": "missing_field"}]


def _bad_constant(name):
    raise ValueError("invalid JSON constant")


def main():
    for line in sys.stdin:
        if line.strip() == "":
            continue
        try:
            obj = json.loads(line, parse_constant=_bad_constant)
        except ValueError:
            out = [{"detail": "line is not valid JSON", "error": "malformed_json"}]
        else:
            try:
                out = handle_request(obj)
            except Err as e:
                out = [{"detail": e.detail, "error": e.tag}]
        for resp in out:
            sys.stdout.write(json.dumps(resp, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
