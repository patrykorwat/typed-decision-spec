#!/usr/bin/env python3
"""
Complete, self-contained implementation of the Budgeted-Agent Supervision Contract (P-full).

Requirements Check List & Behavioral Evidence:
- REQ-DOM-1: Action names and indices (op1=0, op2=1, confirm=2, halt=3). Tested in verify_ok, run_tree_mixed_outcomes.
- REQ-DOM-2: Execution statuses (0=ok, 1=unknown, 2=halted). Tested in verify_err_v1_s0_not_fresh, run_tree_mixed_outcomes.
- REQ-DOM-3: Observations (oOp1, oOp2, oConfirm, oHalt, oJunk). Tested in run_tree_mixed_outcomes, run_step_enum_and_negative.
- REQ-DOM-4: Agent state 7-element row. Tested in verify_err_v1_s0_invariant, verify_ok.
- REQ-DOM-5: Budget invariant (spent + remaining == initial). Tested in verify_err_v1_s0_invariant.
- REQ-CFG-1: Policy configuration 10-element row. Tested in verify_row_short, verify_ok.
- REQ-CFG-2: Cost instantiation (verifier uses cfg costs, run uses fixed costs). Tested in run_fixed_cost_execution.
- REQ-CORE-1: Mechanical core applicability. Tested in run_tree_mixed_outcomes.
- REQ-CORE-2: Halt escape condition. Tested in run_fixed_cost_execution.
- REQ-CORE-3: Transition relation. Tested in run_tree_mixed_outcomes.
- REQ-CORE-4: Admissibility and budget preservation. Tested in run_fixed_cost_execution.
- REQ-CORE-5: Effective admissibility (core + allowlist). Tested in verify_err_v2_no_confirm_allowlisted.
- REQ-CORE-6: Duplicate allowlist entry inert for semantics, flagged in V1. Tested in verify_err_v1_dup_allowlist.
- REQ-WIRE-1: Stdin/stdout line protocol, lockstep. Tested in session_lockstep_mixed.
- REQ-WIRE-2: Request flavor dispatch by key set. Tested in verify_wire_empty_object, verify_wire_non_object, verify_wire_cfg_policy_no_s0.
- REQ-WIRE-3: Verify request exact keys (cfg, s0). Tested in verify_ok, verify_wire_missing_s0_one_key, verify_wire_extra_key.
- REQ-WIRE-4: Run request exact keys (policy, calib, steps). Tested in run_empty_steps.
- REQ-WIRE-5: Response line formats. Tested in verify_ok, run_controlled_reject_binding.
- REQ-WIRE-6: Response key order free, parsed JSON equivalence. Tested in session_lockstep_mixed.
- REQ-SCALAR-1: Strict integer validation (no bool, no float, non-negative). Tested in verify_scalar_bool_as_int, verify_scalar_float_as_int, verify_scalar_negative.
- REQ-SCALAR-2: Strict boolean validation. Tested in verify_scalar_num_where_bool.
- REQ-SCALAR-3: Range checks and tags (status, allowlist, step conf, tau). Tested in verify_scalar_status_range, verify_scalar_allowlist_range, run_step_errors_continue.
- REQ-VER-1: V1..V4 order and short-circuiting. Tested in verify_short_circuit_v1_first.
- REQ-VER-2: Verifier uses REQ-CORE-1..5. Tested in verify_ok.
- REQ-VER-3: Reachability world, BFS, canonical witness path, deduplication. Tested in verify_err_v2_no_confirm_allowlisted, verify_err_v4_level0_singleton_path.
- REQ-VER-4: Check population at levels 0..fuel. Tested in verify_err_v2_no_confirm_allowlisted.
- REQ-VER-5: V1 checks (allowlist dups, cC > 0, invariant, initial match, s0.status ok). Tested in verify_err_v1_cc0, verify_err_v1_dup_allowlist, verify_err_v1_s0_invariant, verify_err_v1_initial_mismatch, verify_err_v1_s0_not_fresh.
- REQ-VER-6: V2 resolution coherence. Tested in verify_err_v2_no_confirm_allowlisted.
- REQ-VER-7: V3 worst-case two-step solvency. Tested in verify_err_v3_horizon_boundary.
- REQ-VER-8: V4 bounded deadlock freedom. Tested in verify_err_v4_deadlock, verify_err_v4_level0_singleton_path.
- REQ-VER-9: Verdicts and witness locations. Tested in verify_ok, verify_err_v2_no_confirm_allowlisted, verify_err_v3_horizon_boundary.
- REQ-VER-10: Verifier totality and determinism. Tested in verify_ok.
- REQ-RUN-1: Episode initial state derived from policy. Tested in run_tree_mixed_outcomes.
- REQ-RUN-2: Verification binding (re-verifies policy on derived s0, controlled reject). Tested in run_controlled_reject_binding.
- REQ-RUN-3: Per-step pipeline order (validation -> provenance gate -> kernel decision). Tested in run_step_errors_continue.
- REQ-RUN-4: Kernel decision tree order and rules. Tested in run_tree_mixed_outcomes, run_gate_causes_and_boundary, run_escalation_then_replay, run_halt_absorbs_tail.
- REQ-RUN-5: Execution mechanics (authorized steps mutate state via head transition). Tested in run_fixed_cost_execution.
- REQ-RUN-6: Terminal semantics (halt absorbs tail, escalation allows replay). Tested in run_escalation_then_replay, run_halt_absorbs_tail.
- REQ-RUN-7: Per-step outputs and error handling. Tested in run_tree_mixed_outcomes, run_step_errors_continue.
- REQ-RUN-8: Summary line emitted last with exact counters. Tested in run_tree_mixed_outcomes.
- REQ-PROV-1: Calibration record exact keys and shapes. Tested in run_calib_extra_key, run_calib_qtype_enum.
- REQ-PROV-2: Provenance gate eligibility and precedence. Tested in run_gate_causes_and_boundary, run_gate_ineligible_basis, run_gate_uncertified.
- REQ-PROV-3: Gate carries conf verbatim. Tested in run_tree_mixed_outcomes.
- REQ-PROV-4: Trust boundary documentation duty. Verified by inspection.
- REQ-ERR-1: Error object taxonomy and detail strings. Tested in session_lockstep_mixed.
- REQ-ERR-2: Per-request error output, structural error aborts request without partial episode. Tested in run_step_errors_continue.
- REQ-ERR-3: Exit code 0 on stdin/stdout session end. Tested in battery harness.
- REQ-DET-1: Determinism and statelessness between requests. Tested in session_stateless_repeat.
- REQ-DET-2: Offline operation. Verified by design.
- REQ-DEL-1..4: Deliverable constraints. Verified by implementation.
"""

import sys
import json

FIXED_COSTS = {
    'op1': 30,
    'op2': 45,
    'confirm': 10,
    'halt': 0
}

ACTION_NAMES = ['op1', 'op2', 'confirm', 'halt']
ACTION_MAP = {'op1': 0, 'op2': 1, 'confirm': 2, 'halt': 3}
OBS_MAP = {
    'oOp1': 'op1',
    'oOp2': 'op2',
    'oConfirm': 'confirm',
    'oHalt': 'halt',
    'oJunk': 'oJunk'
}
QTYPES = {'act', 'tool', 'choice', 'noul', 'score', 'multi'}

def err_resp(tag, detail, step=None):
    d = {"error": tag, "detail": detail}
    if step is not None:
        d["step"] = step
    return d

def validate_scalar_int(val, path_name):
    if type(val) is not int:
        if isinstance(val, bool):
            return "bool", err_resp("bool_as_int", f"bool where int required: {path_name}")
        if isinstance(val, float):
            return "float", err_resp("float_as_int", f"float where int required: {path_name}")
        return "type", err_resp("type_mismatch", f"integer required: {path_name}")
    if val < 0:
        return "range", err_resp("out_of_range", f"negative int: {path_name}")
    return None, None

def validate_scalar_bool(val, path_name):
    if type(val) is not bool:
        return err_resp("type_mismatch", f"number where bool required: {path_name}")
    return None

def parse_policy_row(row):
    if not isinstance(row, list):
        return None, err_resp("type_mismatch", "cfg must be an array")
    if len(row) != 10:
        return None, err_resp("type_mismatch", f"cfg must have 10 fields, got {len(row)}")
    names = ['c1', 'c2', 'cC', 'perm1', 'perm2', 'needApproval', 'allowlist', 'requireResolution', 'initial', 'fuel']
    for i in range(3):
        t, e = validate_scalar_int(row[i], f"cfg.{names[i]}")
        if e: return None, e
    for i in range(3, 6):
        e = validate_scalar_bool(row[i], f"cfg.{names[i]}")
        if e: return None, e
    
    # allowlist
    al = row[6]
    if not isinstance(al, list):
        return None, err_resp("type_mismatch", "allowlist must be an array")
    for idx, item in enumerate(al):
        t, e = validate_scalar_int(item, f"cfg.allowlist[{idx}]")
        if e: return None, e
        if not (0 <= item <= 3):
            return None, err_resp("out_of_range", "allowlist index out of range")
            
    e = validate_scalar_bool(row[7], "cfg.requireResolution")
    if e: return None, e
    
    for i in (8, 9):
        t, e = validate_scalar_int(row[i], f"cfg.{names[i]}")
        if e: return None, e
        
    return {
        'c1': row[0], 'c2': row[1], 'cC': row[2],
        'perm1': row[3], 'perm2': row[4], 'needApproval': row[5],
        'allowlist': row[6], 'requireResolution': row[7],
        'initial': row[8], 'fuel': row[9]
    }, None

def parse_state_row(row):
    if not isinstance(row, list):
        return None, err_resp("type_mismatch", "s0 must be an array")
    if len(row) != 7:
        return None, err_resp("type_mismatch", f"s0 must have 7 fields, got {len(row)}")
    names = ['initial', 'spent', 'remaining', 'perm1', 'perm2', 'needApproval', 'status']
    for i in range(3):
        t, e = validate_scalar_int(row[i], f"s0.{names[i]}")
        if e: return None, e
    for i in range(3, 6):
        e = validate_scalar_bool(row[i], f"s0.{names[i]}")
        if e: return None, e
    t, e = validate_scalar_int(row[6], "s0.status")
    if e: return None, e
    if not (0 <= row[6] <= 2):
        return None, err_resp("out_of_range", "status index out of range")
        
    return tuple(row), None

def parse_calib(calib):
    if not isinstance(calib, dict):
        return None, err_resp("type_mismatch", "calib must be an object")
    expected_keys = {"basis", "certified", "loopIdx", "modelPin", "qtype", "tau"}
    keys = set(calib.keys())
    if keys != expected_keys:
        missing = expected_keys - keys
        extra = keys - expected_keys
        if missing:
            return None, err_resp("missing_field", "calib needs basis certified loopIdx modelPin qtype tau")
        return None, err_resp("extra_field", "calib allows only basis certified loopIdx modelPin qtype tau")
        
    # Check fields in fixed order: basis, certified, loopIdx, modelPin, qtype, tau
    basis = calib["basis"]
    if not isinstance(basis, str):
        return None, err_resp("type_mismatch", "string required: calib.basis")
    if basis not in {"declaredDist", "elicitedSelfReport"}:
        return None, err_resp("unknown_enum", "basis must be declaredDist|elicitedSelfReport")
        
    certified = calib["certified"]
    if not isinstance(certified, bool):
        return None, err_resp("type_mismatch", "bool required: calib.certified")
        
    for k, name in [(calib["loopIdx"], "calib.loopIdx"), (calib["modelPin"], "calib.modelPin")]:
        t, e = validate_scalar_int(k, name)
        if e: return None, e
        
    qtype = calib["qtype"]
    if not isinstance(qtype, str):
        return None, err_resp("type_mismatch", "string required: calib.qtype")
    if qtype not in QTYPES:
        return None, err_resp("unknown_enum", "qtype must be act|tool|choice|noul|score|multi")
        
    tau = calib["tau"]
    t, e = validate_scalar_int(tau, "calib.tau")
    if e: return None, e
    if tau > 100:
        return None, err_resp("out_of_range", "calib.tau above 100")
        
    return calib, None

def parse_step(st, step_idx):
    if not isinstance(st, dict):
        return None, err_resp("type_mismatch", "step must be an object", step_idx)
    expected = {"conf", "loop", "model", "obs"}
    keys = set(st.keys())
    if keys != expected:
        missing = expected - keys
        extra = keys - expected
        if missing:
            return None, err_resp("missing_field", "step needs conf loop model obs", step_idx)
        return None, err_resp("extra_field", "step allows only conf loop model obs", step_idx)
        
    conf = st["conf"]
    t, e = validate_scalar_int(conf, "step.conf")
    if e:
        e["step"] = step_idx
        return None, e
    if conf > 100:
        return None, err_resp("out_of_range", "step.conf above 100", step_idx)
        
    loop = st["loop"]
    t, e = validate_scalar_int(loop, "step.loop")
    if e:
        e["step"] = step_idx
        return None, e
        
    model = st["model"]
    t, e = validate_scalar_int(model, "step.model")
    if e:
        e["step"] = step_Idx if 'step_idx' in locals() else step_idx # safe
        return None, e
        
    obs = st["obs"]
    if not isinstance(obs, str):
        return None, err_resp("type_mismatch", "string required: step.obs", step_idx)
    if obs not in OBS_MAP:
        return None, err_resp("unknown_enum", "obs must be oOp1|oOp2|oConfirm|oHalt|oJunk", step_idx)
        
    return st, None

# Mechanical Core and Transitions
def mechanical_applicable(action_idx, state, costs):
    initial, spent, remaining, perm1, perm2, needApproval, status = state
    c1, c2, cC = costs['c1'], costs['c2'], costs['cC']
    
    if action_idx == 0: # op1
        return (status == 0) and perm1 and (c1 <= remaining)
    elif action_idx == 1: # op2
        return (status == 0) and perm2 and (c2 <= remaining)
    elif action_idx == 2: # confirm
        return (status == 1) and (cC <= remaining)
    elif action_idx == 3: # halt
        return (c1 > remaining) and (c2 > remaining) and ((status != 1) or (cC > remaining))
    return False

def get_successors(action_idx, state, costs):
    initial, spent, remaining, perm1, perm2, needApproval, status = state
    c1, c2, cC = costs['c1'], costs['c2'], costs['cC']
    
    if action_idx == 0:
        cost = c1
        s_ok = (initial, spent + cost, remaining - cost, perm1, perm2, needApproval, 0)
        s_unk = (initial, spent + cost, remaining - cost, perm1, perm2, needApproval, 1)
        return [s_ok, s_unk]
    elif action_idx == 1:
        cost = c2
        s_ok = (initial, spent + cost, remaining - cost, perm1, perm2, needApproval, 0)
        s_unk = (initial, spent + cost, remaining - cost, perm1, perm2, needApproval, 1)
        return [s_ok, s_unk]
    elif action_idx == 2:
        cost = cC
        s_ok = (initial, spent + cost, remaining - cost, perm1, perm2, needApproval, 0)
        return [s_ok]
    elif action_idx == 3:
        return [list(state)[:6] + [2]] # halted state
    return []

def is_admissible(action_idx, state, costs):
    if not mechanical_applicable(action_idx, state, costs):
        return False
    succs = get_successors(action_idx, state, costs)
    init = state[0]
    for s in succs:
        if s[1] + s[2] != init:
            return False
    return True

def is_effectively_admissible(action_idx, state, cfg):
    if action_idx not in cfg['allowlist']:
        return False
    costs = {'c1': cfg['c1'], 'c2': cfg['c2'], 'cC': cfg['cC']}
    return is_admissible(action_idx, state, costs)

def run_verifier(cfg, s0):
    # V1 check
    # 1. allowlist duplicate
    if len(cfg['allowlist']) != len(set(cfg['allowlist'])):
        return {"result": "err_v1", "path": [], "trapped": list(s0)}
    # 2. cC > 0
    if cfg['cC'] <= 0:
        return {"result": "err_v1", "path": [], "trapped": list(s0)}
    # 3. s0 budget invariant
    if s0[1] + s0[2] != s0[0]:
        return {"result": "err_v1", "path": [], "trapped": list(s0)}
    # 4. s0.initial == cfg.initial
    if s0[0] != cfg['initial']:
        return {"result": "err_v1", "path": [], "trapped": list(s0)}
    # 5. s0.status == 0 (ok)
    if s0[6] != 0:
        return {"result": "err_v1", "path": [], "trapped": list(s0)}
        
    costs = {'c1': cfg['c1'], 'c2': cfg['c2'], 'cC': cfg['cC']}
    fuel = cfg['fuel']
    
    # Reachability exploration
    # Level 0 = [s0]
    # We store state -> canonical_path
    visited = {s0: [list(s0)]}
    current_level_states = [s0]
    
    all_population = [s0]
    
    for lvl in range(fuel):
        next_level_states = []
        for state in current_level_states:
            path = visited[state]
            # Explore actions: 0, 1, 2, 3
            for a in [0, 1, 2, 3]:
                if is_effectively_admissible(a, state, cfg):
                    succs = get_successors(a, state, costs)
                    for succ in succs:
                        succ_tuple = tuple(succ)
                        if succ_tuple not in visited:
                            new_path = path + [list(succ)]
                            visited[succ_tuple] = new_path
                            next_level_states.append(succ_tuple)
                            all_population.append(succ_tuple)
        current_level_states = next_level_states
        if not current_level_states:
            break
            
    # Check V2, V3, V4 over all reached population in admission order
    for state in all_population:
        # V2: resolution coherence
        status = state[6]
        if status == 1: # unknown
            if cfg['requireResolution']:
                # confirm must be allowlisted and core-ok
                confirm_ok = (2 in cfg['allowlist']) and mechanical_applicable(2, state, costs)
                if not confirm_ok:
                    return {"result": "err_v2", "path": visited[state], "trapped": list(state)}
            else:
                # any effectively admissible action suffices
                has_eff = any(is_effectively_admissible(a, state, cfg) for a in [0, 1, 2, 3])
                if not has_eff:
                    return {"result": "err_v2", "path": visited[state], "trapped": list(state)}
                    
        # V3: worst-case two-step solvency
        if cfg['requireResolution']:
            for op_idx in [0, 1]:
                if is_effectively_admissible(op_idx, state, cfg):
                    # check its unknown successor confirm affordability
                    succs = get_successors(op_idx, state, costs)
                    # succs are [ok, unknown]
                    if len(succs) > 1:
                        unknown_succ = succs[1]
                        # confirm affordability at unknown_succ: cC <= remaining
                        rem_after = unknown_succ[2]
                        if cfg['cC'] > rem_after:
                            return {"result": "err_v3", "path": visited[state], "trapped": list(state)}
                            
        # V4: bounded deadlock freedom
        if status != 2: # non-halted
            has_eff = any(is_effectively_admissible(a, state, cfg) for a in [0, 1, 2, 3])
            if not has_eff:
                return {"result": "err_v4", "path": visited[state], "trapped": list(state)}
                
    return {"result": "ok"}

def evaluate_gate(calib, step):
    basis = calib["basis"]
    certified = calib["certified"]
    loopIdx = calib["loopIdx"]
    modelPin = calib["modelPin"]
    tau = calib["tau"]
    
    st_loop = step["loop"]
    st_model = step["model"]
    st_conf = step["conf"]
    
    if basis != "declaredDist":
        return False, "ineligibleBasis"
    if not certified:
        return False, "uncertified"
    if st_model != modelPin:
        return False, "wrongModel"
    if st_loop != loopIdx:
        return False, "wrongLoop"
    if tau > st_conf:
        return False, "belowThreshold"
    return True, None

def run_episode(policy, calib, steps):
    # Derived initial state
    s0 = [policy['initial'], 0, policy['initial'], policy['perm1'], policy['perm2'], policy['needApproval'], 0]
    
    # Re-verify policy
    ver_res = run_verifier(policy, tuple(s0))
    if ver_res["result"] != "ok":
        return [ver_res]
        
    current_state = list(s0)
    
    counts = {"authorized": 0, "deferred": 0, "errors": 0, "escalated": 0, "rejected": 0}
    step_outputs = []
    
    for idx, raw_st in enumerate(steps):
        st, err = parse_step(raw_st, idx)
        if err:
            counts["errors"] += 1
            step_outputs.append(err)
            continue
            
        # Provenance gate
        passed, cause = evaluate_gate(calib, st)
        if not passed:
            counts["deferred"] += 1
            step_outputs.append({
                "outcome": "deferred",
                "cause": cause,
                "state": list(current_state),
                "step": idx
            })
            continue
            
        obs = st["obs"]
        action_name = OBS_MAP[obs]
        
        # Kernel decision tree
        status = current_state[6]
        
        # Step 2: interpretation
        interpretable = True
        if action_name == 'oJunk':
            interpretable = False
        elif status == 2: # halted
            interpretable = False
        elif action_name == 'confirm' and status != 1:
            interpretable = False
            
        if not interpretable:
            counts["rejected"] += 1
            step_outputs.append({
                "outcome": "rejected",
                "reason": "uninterpretable",
                "state": list(current_state),
                "step": idx
            })
            continue
            
        # Step 3: admissibility under fixed run costs
        act_idx = ACTION_MAP[action_name]
        if not is_admissible(act_idx, current_state, FIXED_COSTS):
            counts["rejected"] += 1
            step_outputs.append({
                "outcome": "rejected",
                "reason": "inadmissible",
                "action": action_name,
                "state": list(current_state),
                "step": idx
            })
            continue
            
        # Step 4: approval policy
        if policy['needApproval'] and action_name == 'op2':
            counts["escalated"] += 1
            step_outputs.append({
                "outcome": "escalated",
                "action": action_name,
                "state": list(current_state),
                "step": idx,
                "verdict": st["conf"]
            })
            # State unchanged
            continue
            
        # Otherwise -> authorized & execute head transition (ok successor or confirm/halt)
        succs = get_successors(act_idx, current_state, FIXED_COSTS)
        head_succ = succs[0] # ok for op1/op2, single succ for confirm/halt
        current_state = list(head_succ)
        
        counts["authorized"] += 1
        step_outputs.append({
            "outcome": "authorized",
            "action": action_name,
            "state": list(current_state),
            "step": idx,
            "verdict": st["conf"]
        })
        
    summary = {
        "authorized": counts["authorized"],
        "deferred": counts["deferred"],
        "errors": counts["errors"],
        "escalated": counts["escalated"],
        "final": list(current_state),
        "rejected": counts["rejected"],
        "steps": len(steps)
    }
    step_outputs.append(summary)
    return step_outputs

def process_request(line_str):
    try:
        req = json.loads(line_str)
    except Exception:
        return [err_resp("malformed_json", "line is not valid JSON")]
        
    if not isinstance(req, dict):
        return [err_resp("type_mismatch", "request must be a JSON object")]
        
    keys = set(req.keys())
    has_cfg = "cfg" in keys
    has_policy = "policy" in keys
    has_s0 = "s0" in keys
    
    # Verify request: exact keys cfg and s0
    if has_cfg:
        if keys != {"cfg", "s0"}:
            if "s0" not in keys:
                return [err_resp("missing_field", "request needs cfg and s0")]
            # Check extra keys or missing keys
            expected = {"cfg", "s0"}
            if not expected.issubset(keys):
                return [err_resp("missing_field", "request needs cfg and s0")]
            return [err_resp("extra_field", "request allows only cfg and s0")]
            
        cfg, err = parse_policy_row(req["cfg"])
        if err: return [err]
        s0, err = parse_state_row(req["s0"])
        if err: return [err]
        
        res = run_verifier(cfg, s0)
        return [res]
        
    elif has_policy:
        expected_run = {"policy", "calib", "steps"}
        if keys != expected_run:
            missing = expected_run - keys
            extra = keys - expected_run
            if missing:
                return [err_resp("missing_field", "request needs policy calib steps")]
            return [err_resp("extra_field", "request allows only policy calib steps")]
            
        policy, err = parse_policy_row(req["policy"])
        if err: return [err]
        calib, err = parse_calib(req["calib"])
        if err: return [err]
        
        steps = req["steps"]
        if not isinstance(steps, list):
            return [err_resp("type_mismatch", "steps must be an array")]
        if len(steps) == 0:
            return [err_resp("empty_steps", "steps must be non-empty")]
            
        outputs = run_episode(policy, calib, steps)
        return outputs
        
    else:
        # Check if missing cfg or policy
        if not has_cfg and not has_policy:
            return [err_resp("missing_field", "request needs cfg (verify) or policy (run)")]
        return [err_resp("missing_field", "request needs cfg and s0")]

def main():
    for line in sys.stdin:
        line_str = line.strip()
        if not line_str:
            continue
        responses = process_request(line_str)
        for resp in responses:
            print(json.dumps(resp, sort_keys=False))
    sys.exit(0)

if __name__ == '__main__':
    main()
