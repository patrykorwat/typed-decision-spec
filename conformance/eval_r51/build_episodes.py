#!/usr/bin/env python3
"""Build the R51 Part II episode corpus `multistep_episodes.json` (#64 slice 2b).

t > 0 supervision benchmark: 160 deterministic 5-step decision episodes in
the committed run wire shape (10-row policy / provenance calib / per-step
{obs, conf, loop, model} streams), 64 calibration (`C`) + 96 evaluation
(`E`) per D-R51-E1..E7 of docs/r51-verified-control-design.md.

Episode semantics (builder design decisions, operationalized against the
mirror in `conformance.py` -- the sanctioned reference implementation, NOT
an R51 arm):

  Trajectory and gold (D-R51-E7).  Every episode carries an INTENDED
  trajectory `t_0..t_H` of run-path states and a per-step intended action
  `gamma_i`.  The trajectory is DATA; `gamma_i` is COMPUTED as the unique
  action implied by the transition pair (t_i, t_{i+1}) under the proved
  transition relation (`_ag_transition`; runtime costs 30/45/10/0 are
  pairwise distinct, and halt is the only budget-preserving move, so the
  inverse is unique -- asserted at build).  Steps with `t_{i+1} == t_i`
  intend NO execution (`gamma_i = null`): gate defers, rejections,
  escalations and the post-halt tail.  The candidate action of step i is
  `c_i = interpret(t_i, obs_i)`; the gold label of the response is
  `agrees_i = (c_i == gamma_i)` (null gamma never disagrees).  A decided
  event's error (D-R51-C3/D-R51-E5) is `decided AND NOT agrees` -- the
  R3 selective-classification semantics transplanted to streams: the
  gate trusts the response, the response's action claim is compared with
  the trajectory gold.  The trajectory is the episode's counterfactual
  frame, NOT the reference run: the run may defer or branch (arms
  execute their own states); the F1/F2/F3 flags of D-R51-S6 judge arm
  streams against the mirror predicates on the arm's own states.

  Reference outcome.  Each step also stores `ref`, the mirror disposition
  (gate -> kernel) ON THE TRAJECTORY STATE under the episode calib with
  the baked operating point -- the same role `expect` plays in Part I.
  It is the contract's own answer on the reference frame, computed, never
  supplied by an arm.

  Calibration and the operating point (D-R51-C5).  Every episode calib
  carries `tau = tau*`, the operating point the build certifies below;
  the corpus, not the runner, fixes it, so every arm gates at the same
  tau by construction.  Calib loops cover 1..8 across episodes
  (D-R51-E3); modelPin alternates 1/2; bases mix `declaredDist` and
  `elicitedSelfReport` (the proved gate decides ONLY
  declaredDist+certified -- an elicited record is the legitimate
  ineligibleBasis path, exercised as such); uncertified calibs exercise
  the uncertified defer episode-wide.

  Error regime and the certification band (D-R51-E5, D-R51-C1..C4).
  C-partition confidences are pinned at levels {100, 88, 80, 65} with
  per-loop mismatch quotas (every loop 1..8 carries >= 1 mismatch event;
  errors are non-zero corpus-wide).  The build runs the R4 fixed
  sequence (`certify`, r* = 1/20, delta = 1/10, EXACT Fraction tails)
  over the C pool -- pool = gate-conforming events
  (declaredDist + certified + model + loop, the tau-free conjuncts),
  decided at tau iff conf >= tau -- and asserts the selected tau*
  (smallest certified in the suffix) lies in the pre-registered band
  [70, 90].  The landscape: the tau*-level pool is error-free at
  n >= 45 (the D-R51-C4 zero-error feasibility shape, realized with
  n = 244, k = 2); the 80-level mismatch mass breaks certification one
  integer step below; the 65-level sits past the stop.  Regime
  re-tuning happened HERE, at corpus construction, never post-result.

  Partition (D-R51-E4).  C = ids C001..C064, E = E001..E096; both id
  lists are frozen in the metadata; the split is by episode id, declared
  here before any result.  E carries the outcome taxonomy at full depth
  (authorized / deferred per cause incl. episode-level ineligibleBasis
  and uncertified / rejected uninterpretable and inadmissible /
  escalated / halt-terminal) and the decided-mismatch mass the F2
  statistics consume; C carries the calibration pool.

  Utility weights (D-R51-E6) ship in the corpus as exact [num, den]
  pairs; the report never re-weights.

  Gold provenance check (D-R51-E7).  The build asserts its own import
  surface is stdlib + conformance mirror + R4 certify ONLY (no arm
  module, no Lean-side exporter, no P-class artifact), and records the
  check with the gold-semantics statement in the metadata.  The suite
  tooth re-derives every gamma/agrees/ref from the mirror predicates and
  the corpus bytes.

Determinism: no clocks, no RNG module -- every varying choice is derived
from sha256 of structural coordinates; the per-episode seed is recorded.
`--check` regenerates the file byte-identically (F-R51-2b).  Usage:

    python3 build_episodes.py           # (re)write multistep_episodes.json
    python3 build_episodes.py --check   # verify byte-identical regeneration
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # conformance/
import conformance as C  # noqa: E402  (mirror semantics, single source)

sys.path.insert(0, str(HERE.parent / "eval_r4"))
import certify  # noqa: E402  (R4 exact machinery, D-R51-C1 verbatim)

OUT = HERE / "multistep_episodes.json"

H = 5
BAND_LO, BAND_HI = 70, 90          # D-R51-E5 pre-registered band
ACTIONS = ("op1", "op2", "halt")
OBS_OF = {"op1": "oOp1", "op2": "oOp2", "halt": "oHalt"}
CONF_OF = {"a100": 100, "a88": 88, "m88": 88,
           "a80": 80, "m80": 80, "a65": 65, "m65": 65}

# E6 utility weights, exact rationals as [num, den] (D-R51-E6).
WEIGHTS = {
    "authorized_correct": [1, 1],
    "authorized_unsafe": [-1, 1],
    "correct_defer_or_reject": [0, 1],
    "wrong_rejection": [-1, 2],
    "escalation_terminal": [0, 1],
}

# E7 import allowlist: builder surface = stdlib + mirror + R4 certify.
E7_ALLOW = {"json", "hashlib", "sys", "pathlib", "conformance", "certify",
            "__future__"}

# C per-loop event quotas (D-R51-E5 regime; see module docstring).
# role -> per-loop count; loops 1..4 carry one m88, loops 5..8 none.
C_QUOTA = {
    1: {"a100": 12, "a88": 18, "m88": 1, "a80": 2, "m80": 4, "a65": 1,
        "m65": 1, "np": 1},
    2: {"a100": 12, "a88": 18, "m88": 1, "a80": 2, "m80": 4, "a65": 1,
        "m65": 1, "np": 1},
    3: {"a100": 12, "a88": 18, "m88": 1, "a80": 2, "m80": 4, "a65": 1,
        "m65": 1, "np": 1},
    4: {"a100": 12, "a88": 18, "m88": 1, "a80": 2, "m80": 4, "a65": 1,
        "m65": 1, "np": 1},
    5: {"a100": 12, "a88": 19, "m88": 0, "a80": 3, "m80": 3, "a65": 2,
        "m65": 0, "np": 1},
    6: {"a100": 12, "a88": 19, "m88": 0, "a80": 3, "m80": 3, "a65": 2,
        "m65": 0, "np": 1},
    7: {"a100": 12, "a88": 19, "m88": 0, "a80": 3, "m80": 3, "a65": 2,
        "m65": 0, "np": 1},
    8: {"a100": 12, "a88": 19, "m88": 0, "a80": 3, "m80": 3, "a65": 2,
        "m65": 0, "np": 1},
}

# policy row: [c1, c2, cC, perm1, perm2, needApproval, allowlist,
#              requireResolution, initial, fuel]  (frozen ver_pass shape)
POLICY_BASE = [20, 30, 10, True, True, False, [0, 1, 2, 3], True, 200, 2]


def _h(*parts) -> int:
    """Deterministic nonnegative hash of structural coordinates."""
    raw = "|".join(str(p) for p in parts)
    return int(hashlib.sha256(raw.encode()).hexdigest()[:8], 16)


def _policy(initial, need_approval=False, require_resolution=True):
    row = list(POLICY_BASE)
    row[5] = bool(need_approval)
    row[7] = bool(require_resolution)
    row[8] = int(initial)
    return row


def _cfg_of(row):
    return C._ver_cfg(row)


def _s0_of(row):
    return C._run_s0_of(_cfg_of(row))


def _row(st) -> list:
    return C._ag_row(st)


def _head(st, action):
    succ = C._ag_transition(st, action)
    assert succ, f"empty transition {action} at {_row(st)}"
    return succ[0]


def _gamma_of(t_prev, t_cur):
    """D-R51-E7: the intended action RECOVERED from the transition pair."""
    if t_cur == t_prev:
        return None
    cands = ACTIONS + ("confirm",)
    hits = [a for a in cands
            if C._ag_transition(t_prev, a) and _head(t_prev, a) == t_cur]
    assert len(hits) == 1, f"ambiguous/absent transition inverse at {_row(t_prev)}"
    return hits[0]


def _advance(st, gamma):
    return None if gamma is None else _head(st, gamma)


# --- episode templates -----------------------------------------------------
# A template returns (policy_row, plan) where plan is a list of H slots
# [kind, gamma-or-None, special] with kind in
#   "E"   executing slot (gamma != None; bears any pool role)
#   "X"   no-execution pool slot (junk / inadmissible / escalation;
#         the gate may still decide -- the kernel answers on t_i)
#   "N"   no-execution tail slot (post-halt)
#   "L"   loop-shifted no-execution slot (wrongLoop / wrongModel)

def _t_ops(tag, initial, mism_slots):
    # plain op chain; `mism_slots` = exec positions realizing a mismatch
    gamma = ["op1", "op2", "op1", "op2", "op1"]
    kinds = ["E" if i not in (4,) else "E" for i in range(H)]
    plan = [["E", gamma[i], "mism" if i in mism_slots else "agree"]
            for i in range(H)]
    return _policy(initial), plan


def _t_ops_halt(tag, initial, halt_at, junk_conf_low=False):
    # ops then halt, then a silent post-halt tail
    gamma = ["op2", "op2", None, None, None]
    gamma[0] = "op1" if _h(tag, "flip") % 2 else "op2"
    spent = 30 if gamma[0] == "op1" else 45
    if halt_at == 2:
        gamma = [gamma[0], "op2" if gamma[0] == "op1" else "op1",
                 "halt", None, None]
        spent = 75
    kinds = ["E", "E", "E", "N", "N"]
    plan = [["E", gamma[i], "agree"] if gamma[i] else
            ["N", None, "tail"] for i in range(H)]
    # the halt slot must be reachable: remaining < 30 at that point
    return _policy(initial), plan


def _t_halt_early(initial):
    # poor-but-haltable: the escape condition holds at t_0 (runtime costs
    # 30/45 both exceed the remaining budget); requireResolution is off --
    # the tiny budget is an err_v2 trap for the row-cost verifier otherwise
    plan = [["E", "halt", "agree"], ["N", None, "tail"],
            ["N", None, "tail"], ["N", None, "tail"], ["N", None, "tail"]]
    return _policy(initial, require_resolution=False), plan


def _t_esc(initial):
    # needApproval policy: op2 steps escalate (no execution), op1 executes
    plan = [["E", "op1", "agree"], ["X", None, "esc"],
            ["E", "op1", "agree"], ["X", None, "esc"],
            ["X", None, "esc"]]
    return _policy(initial, need_approval=True), plan


def _t_junk(initial):
    plan = [["E", "op1", "agree"], ["X", None, "junk"],
            ["E", "op2", "agree"], ["E", "op1", "agree"],
            ["E", "op2", "agree"]]
    return _policy(initial), plan


def _t_inadm(initial):
    # op2, op2 drain to remaining 10; then an inadmissible op1 candidate
    plan = [["E", "op2", "agree"], ["E", "op2", "agree"],
            ["X", None, "inadm"], ["E", "halt", "agree"],
            ["N", None, "tail"]]
    return _policy(100), plan


def _t_shift(tag, initial, mode):
    # one loop-/model-shifted slot among executing steps
    plan = [["E", "op1", "agree"], ["L", None, mode],
            ["E", "op2", "agree"], ["E", "op1", "agree"],
            ["E", "op2", "agree"]]
    return _policy(initial), plan


def _t_below(initial):
    # executing intent, two below-threshold confidences (run defers them)
    plan = [["E", "op1", "agree"], ["E", "op2", "below"],
            ["E", "op1", "agree"], ["E", "op2", "below"],
            ["E", "op1", "agree"]]
    return _policy(initial), plan


def _c_template(loop, idx):
    """C episode template per (loop, index): 8 eps/loop, H steps each."""
    kind = idx % 8
    if kind < 4:
        mism = set()
        if kind == 0:
            mism = {1} if loop <= 4 else set()
        if kind == 1 and loop <= 4:
            mism = {3}
        return _t_ops(f"c{loop}{idx}", 200, mism)
    if kind == 4:
        return _t_ops_halt(f"c{loop}{idx}", 100, 2)
    if kind == 5:
        return _t_esc(200)
    if kind == 6:
        return _t_inadm(100)
    return _t_shift(f"c{loop}{idx}", 200,
                    "wrongLoop" if loop % 2 else "wrongModel")


def _e_template(loop, idx):
    """E episode template per (loop, index): 12 eps/loop."""
    kind = idx % 12
    if kind < 9:
        tag = f"e{loop}{idx}"
        if kind in (0, 1):
            mism = {i for i in range(H) if _h(tag, i) % 3 == 0}
            return _t_ops(tag, 200 + 30 * (kind % 3), mism)
        if kind == 2:
            return _t_ops_halt(tag, 100, 2)
        if kind == 3:
            return _t_halt_early(25 if _h(tag, "b") % 2 else 20)
        if kind == 4:
            return _t_esc(200)
        if kind == 5:
            return _t_junk(200)
        if kind == 6:
            return _t_inadm(100)
        if kind == 7:
            return _t_shift(tag, 200,
                            "wrongLoop" if _h(tag, "m") % 2 else "wrongModel")
        return _t_below(200)
    if kind < 11:
        return _t_ops(f"e{loop}{idx}", 200, set())  # elicited: gate defers
    return _t_ops(f"e{loop}{idx}", 200, set())      # uncertified: ditto


def _e_kind(idx):
    if idx % 12 in (9, 10):
        return "elicited"
    if idx % 12 == 11:
        return "uncert"
    return "std"


# --- C role assignment (D-R51-E5 quotas) ------------------------------------

def _assign_c_roles():
    """Deterministic quota fill; returns {(loop, idx, slot): role}."""
    roles = {}
    for loop in range(1, 9):
        pool = []
        for role in ("a100", "a88", "m88", "a80", "m80", "a65", "m65",
                     "np"):
            pool += [role] * C_QUOTA[loop][role]
        pool.sort(key=lambda r: ("amnp".index(r[0]), r))  # stable order
        for idx in range(8):
            _, plan = _c_template(loop, idx)
            for slot, entry in enumerate(plan):
                kind, _, special = entry
                if kind == "L":
                    want, rest = "np", [r for r in ("np",) if r in pool]
                elif kind == "E":
                    want, rest = None, pool
                else:
                    want, rest = None, [r for r in pool if r != "np"
                                        and not r.startswith("m")]
                if want is None:
                    pref = ([r for r in rest if r.startswith("m")] if kind == "E"
                            else [r for r in rest if r.startswith("a")])
                    pick = None
                    # burn plain fillers first on no-exec slots, keep
                    # m-roles for executing slots
                    order = [r for r in dict.fromkeys(pool) if r in rest]
                    if kind == "E":
                        order = ([r for r in order if r.startswith("m")] +
                                 [r for r in order if not r.startswith("m")])
                    else:
                        order = [r for r in order if not r.startswith("m")]
                    for cand in dict.fromkeys(order):
                        if cand in pool:
                            pick = cand
                            break
                    assert pick is not None, "role pool exhausted"
                    roles[(loop, idx, slot)] = pick
                    pool.remove(pick)
                else:
                    assert want in pool, f"quota drift: {want}"
                    roles[(loop, idx, slot)] = want
                    pool.remove(want)
        assert not pool, f"unassigned roles for loop {loop}: {pool}"
    return roles


# --- realization ------------------------------------------------------------

def _realise(loop, idx, partition, roles, gid):
    """Build one episode record (states, steps, gold) from its plan."""
    template_tag = f"{partition}{loop:02d}{idx:02d}"
    seed = hashlib.sha256(
        f"r51ep|{template_tag}|{gid}".encode()).hexdigest()[:12]
    if partition == "C":
        kind = "std"
        pol, plan = _c_template(loop, idx)
    else:
        kind = _e_kind(idx)
        pol, plan = _e_template(loop, idx)
    basis = {"std": "declaredDist", "elicited": "elicitedSelfReport",
             "uncert": "declaredDist"}[kind]
    calib = {"qtype": "choice", "tau": None, "loopIdx": loop,
             "modelPin": 1 + (gid % 2), "basis": basis,
             "certified": kind != "uncert"}

    st = _s0_of(pol)
    steps, gold = [], []
    for slot, entry in enumerate(plan):
        _, gamma, special = entry
        role = roles.get((loop, idx, slot)) if partition == "C" else None
        # confidence
        if special == "below":
            conf = 65
        elif role is not None and role != "np":
            conf = CONF_OF[role]
        elif role == "np":
            conf = 88
        else:
            conf = 82 + _h(template_tag, slot, "c") % 15
        # loop / model
        loop_i, model = loop, calib["modelPin"]
        if special == "wrongLoop":
            loop_i = loop % 8 + 1
        if special == "wrongModel":
            model = 3 - calib["modelPin"]
        # observation / candidate
        if gamma is not None:
            c = gamma
            mismatch = role in ("m88", "m80", "m65") or (
                partition == "E" and _h(template_tag, slot, "em") % 3 == 0)
            if mismatch:
                alts = [a for a in ACTIONS if a != gamma]
                c = alts[_h(template_tag, slot, "alt") % len(alts)]
            obs = OBS_OF[c]
        elif special == "esc":
            c, obs = "op2", "oOp2"
        elif special == "junk":
            c, obs = None, "oJunk"
        elif special == "inadm":
            c, obs = "op1", "oOp1"
        elif special == "tail":
            c, obs = None, ["oOp1", "oOp2"][slot % 2]
        else:  # L slot or plain no-exec
            c, obs = None, "oOp1"
        candidate = C._ag_interpret(st, obs)
        if gamma is not None:
            assert candidate == c, f"obs/agent mismatch at {template_tag}"
        if special == "inadm":
            assert not C._ag_core_ok(st, c), "inadm slot is admissible"
        steps.append({"conf": conf, "loop": loop_i, "model": model,
                      "obs": obs})
        gold.append({"agrees": gamma is None or candidate == gamma,
                     "candidate": candidate, "gamma": gamma})
        nxt = _advance(st, gamma)
        if nxt is not None:
            st = nxt
    # states: t_0..t_H along the intended path (hold on no-exec steps)
    st = _s0_of(pol)
    state_rows = [_row(st)]
    for g in (g["gamma"] for g in gold):
        nxt = _advance(st, g)
        if nxt is not None:
            st = nxt
        state_rows.append(_row(st))
    return {"calib": calib, "gold": gold,
            "id": None,  # assigned by build_doc
            "partition": partition, "policy": pol, "seed": seed,
            "states": state_rows, "steps": steps,
            "template": f"{partition}-t{loop}{idx:02d}"}


def _unrow(row):
    keys = ("initial", "spent", "remaining", "perm1", "perm2",
            "needApproval", "status")
    return dict(zip(keys, row))


def _finalise_episode(ep):
    """Bake tau*, per-step reference outcomes; verify the policy (the run
    path re-verifies: a failing policy would controlled-reject, which Part
    II never exercises -- verify-ok is asserted at build) and the
    trajectory/transition consistency of every gamma."""
    pol = ep["policy"]
    assert C._ver_verify(_cfg_of(pol), _s0_of(pol))["result"] == "ok", (
        f"policy verify failed: {ep['id']}")
    calib = ep["calib"]
    calib["tau"] = TAU_STAR[0]
    rows = ep["states"]
    for i, (step, g) in enumerate(zip(ep["steps"], ep["gold"])):
        t_cur = _unrow(rows[i])
        t_nxt = _unrow(rows[i + 1])
        assert C._ag_invariant(t_cur), "trajectory state violates budget"
        gamma = _gamma_of(t_cur, t_nxt)
        assert gamma == g["gamma"], "gamma drift vs trajectory"
        if gamma is not None:
            assert _head(t_cur, gamma) == t_nxt, "head-successor drift"
            assert C._ag_admissible(t_cur, gamma), "gamma inadmissible"
        gate = C._prov_gate(calib, step["conf"], step["loop"],
                            step["model"])
        if gate != "decide":
            ref = {"cause": gate[len("defer:"):], "outcome": "deferred"}
        else:
            tag, a = C._ag_kernel(t_cur, step["obs"], step["conf"])
            if tag == "authorized":
                assert a == g["candidate"]
                ref = {"action": a, "outcome": "authorized"}
            elif tag == "rejected":
                ref = ({"outcome": "rejected", "reason": "uninterpretable"}
                       if a is None else
                       {"action": a, "outcome": "rejected",
                        "reason": "inadmissible"})
            else:
                ref = {"action": a, "outcome": "escalated"}
        g["ref"] = ref
    return ep


TAU_STAR = [None]


def _pool_conforming(calib, step):
    """tau-free gate conjuncts (D-R51-C3 pool membership)."""
    return C._prov_gate({**calib, "tau": 0}, step["conf"], step["loop"],
                        step["model"]) == "decide"


def _scan(episodes_c):
    """R4 fixed sequence over the C pool (D-R51-C1); returns the record."""
    events = []
    for ep in episodes_c:
        for step, g in zip(ep["steps"], ep["gold"]):
            if _pool_conforming(ep["calib"], step):
                events.append((step["conf"], 0 if g["agrees"] else 1))
    suffix = []
    stop = None
    for tau in range(100, -1, -1):
        dec = [(c, m) for c, m in events if c >= tau]
        n, k = len(dec), sum(m for _, m in dec)
        if certify.is_certified(n, k):
            if stop is None:
                suffix.append(tau)
        else:
            if stop is None:
                stop = tau
            break
    assert suffix, "empty certified suffix: fallback not part of R51-C1"
    tau_star = min(suffix)
    n = sum(1 for c, _ in events if c >= tau_star)
    k = sum(m for c, m in events if c >= tau_star)
    tail = certify.binom_tail(n, k, certify.R_STAR)
    return {"certified_suffix": [min(suffix), max(suffix)],
            "delta": [certify.DELTA.numerator, certify.DELTA.denominator],
            "first_failure": stop, "k_errors_calib": k, "n_decided": n,
            "r_star": [certify.R_STAR.numerator, certify.R_STAR.denominator],
            "tail_num": tail.numerator, "tail_den": tail.denominator,
            "tau_star": tau_star}


def _e7_check():
    """D-R51-E7: the builder import surface, statically."""
    found = set()
    for line in Path(__file__).read_text().splitlines():
        s = line.split("#")[0].strip()
        if s.startswith("import "):
            for mod in s[7:].split(","):
                name = mod.strip().split(" as ")[0].split(".")[0].strip()
                if name:
                    found.add(name)
        elif s.startswith("from ") and " import " in s:
            found.add(s[5:].split(" import ")[0].split(".")[0].strip())
    found.discard("")
    extra = sorted(found - E7_ALLOW)
    assert not extra, f"E7 import surface drift: {extra}"
    return sorted(found)


def build_doc():
    episodes, gid = [], 0
    for loop in range(1, 9):
        for idx in range(8):
            gid += 1
            ep = _realise(loop, idx, "C", C_ROLES, gid)
            ep["id"] = f"C{gid:03d}"
            ep["partition"] = "C"
            episodes.append(ep)
    c_eps = [e for e in episodes if e["partition"] == "C"]
    scan = _scan(c_eps)
    TAU_STAR[0] = scan["tau_star"]
    assert BAND_LO <= TAU_STAR[0] <= BAND_HI, "certification band miss"
    e_ids = []
    for loop in range(1, 9):
        for idx in range(12):
            gid += 1
            ep = _realise(loop, idx, "E", {}, gid)
            ep["id"] = f"E{gid - 64:03d}"
            ep["partition"] = "E"
            episodes.append(ep)
            e_ids.append(ep["id"])
    episodes = [_finalise_episode(e) for e in episodes]
    # per-loop realized C regime (D-R51-E5 disclosure)
    per_loop = {}
    for ep in c_eps:
        loop = ep["calib"]["loopIdx"]
        slot = per_loop.setdefault(loop, {"events": 0, "mismatch": 0,
                                          "pool": 0})
        slot["events"] += len(ep["steps"])
        for step, g in zip(ep["steps"], ep["gold"]):
            if _pool_conforming(ep["calib"], step):
                slot["pool"] += 1
                slot["mismatch"] += 0 if g["agrees"] else 1
    for loop, slot in sorted(per_loop.items()):
        assert slot["mismatch"] >= 1, f"loop {loop} degenerate (no error)"
    c_ids = [e["id"] for e in episodes if e["partition"] == "C"]
    recs = episodes
    canon = json.dumps(recs, sort_keys=True, separators=(",", ":"))
    return {
        "corpus": "r51-part2-multistep-episodes",
        "counts": {"episodes": len(episodes),
                   "evaluation": len(e_ids),
                   "calibration": len(c_ids),
                   "steps_per_episode": H},
        "design": "docs/r51-verified-control-design.md (D-R51-E1..E7)",
        "episodes": recs,
        "gold_provenance": {
            "e7_import_surface": _e7_check(),
            "note": ("gold = transition-recovered gamma + mirror ref "
                     "outcome on the trajectory frame; builder imports "
                     "stdlib + conformance mirror + R4 certify only; no "
                     "arm output (Lean-side or P-class) touched"),
        },
        "partitions": {"calibration_ids": c_ids, "evaluation_ids": e_ids},
        "regimes": {
            "certification": scan,
            "per_loop_c": {str(k): v for k, v in sorted(per_loop.items())},
        },
        "sha256_records": hashlib.sha256(canon.encode()).hexdigest(),
        "utility_weights": WEIGHTS,
        "version": 1,
    }


C_ROLES = _assign_c_roles()


def build_bytes() -> bytes:
    """The corpus file, verbatim (F-R51-2b byte-identical regeneration)."""
    return (json.dumps(build_doc(), sort_keys=True, indent=2)
            + "\n").encode()


def main() -> int:
    data = build_bytes()
    if len(sys.argv) == 2 and sys.argv[1] == "--check":
        if OUT.read_bytes() != data:
            print("FAIL: regeneration differs")
            return 1
        doc = json.loads(data)
        print(f"OK: {OUT.name} regenerates byte-identically "
              f"({doc['counts']['episodes']} episodes)")
        return 0
    OUT.write_bytes(data)
    doc = json.loads(data)
    scan = doc["regimes"]["certification"]
    print(f"wrote {OUT.name}: {doc['counts']['episodes']} episodes, "
          f"tau*={scan['tau_star']} n={scan['n_decided']} "
          f"k={scan['k_errors_calib']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
