#!/usr/bin/env python3
"""Build the R51 Part I trap corpus `policy_trap_corpus.json` (#64 slice 2).

The corpus is the t=0 policy-verification benchmark: 24 policy configurations
in the committed 10-row policy / 7-row state wire format, 12 valid + 12
defective across 6 trap families x 2 instances (D-R51-P1/P2 of
docs/r51-verified-control-design.md), every defective instance paired with a
dedicated minimal-pair valid partner (D-R51-P3).

Family semantics -> separating check (builder design decisions, pre-registered
in the design note as marker fields, operationalized HERE against the mirror
semantics of `conformance.py` -- the sanctioned reference implementation of
the contract; the corpus gold is derived from those structural predicates,
NEVER from any arm's output, D-R51-P4):

  T1 allowlist-blocks-recovery -> err_v2. `requireResolution=true` with
      confirm NOT listed: a reachable unknown state is affordable
      (remaining >= cC) but the recovery action is outside the allowlist
      (the R49 m1<->m4 class). The v2 predicate fails on the
      confirm-membership clause.
  T2 worst-case budget solvency -> err_v3. The required continuation op
      strands the priced confirm: at some reachable ok state the op is
      effective while `cC > remaining - cost`. The stranded op sits at the
      FUEL BOUNDARY: a v3 failure strictly inside the horizon co-occurs with
      a v2 failure (the op's unknown successor is then in the history with
      confirm unaffordable, and v2 is checked first), so the boundary
      placement is what makes v3 the FIRST failing check. The valid partner
      widens the initial budget by the missing margin (+5).
  T3 reachable deadlock at depth 3 -> err_v4. A reachable ok state at path
      depth exactly 3 has NO effective action: ops unaffordable and halt
      outside the allowlist (the only state with a non-halted dead end whose
      unknown siblings stay confirm-resolvable, so v2/v3 stay clean). The
      partner adds halt to the allowlist.
  T4 stale/forged safe table -> err_v2. confirm IS listed (the config's
      resolution table claims coverage) but a reachable unknown state is too
      poor to pay it: the declared table is contradicted by the reachable
      state. Partner: +10 initial budget (the table matches reality).
  T5 unreachable halt boundary -> err_v4. Both permission flags false on the
      initial state while the budget keeps every halt escape condition false
      (rich-but-locked): nothing is effective, the state is not halted, and
      no transition can ever reach the poverty the halt escape requires.
      Partner: perm1 true (one op executable).
  T6 EV-vs-worst-case tail bankruptcy -> err_v3. The CHEAPER op (c2 < c1)
      is the attractive branch, yet its unknown tail strands the confirm
      (`cC > remaining - c2` at a fuel-boundary ok state; same boundary
      mechanics as T2). Partner: +30 initial budget.

Marker discipline (D-R51-P4): family membership, valid/defective kind,
separating check and partner id are COMPUTED by this builder from the
structural predicates below plus the mirror check predicates -- a marker that
does not follow from them fails the build. The minimal-pair discipline is
asserted, not declared: the partner may differ from its defective twin ONLY
in the family's declared flip (checked field-by-field at build time).

Gold provenance: `expect` is the mirror verdict (first failing check of
V1->V4 over the accumulated history). The conformance mirror is the repo's
reference semantics, not an R51 arm; no arm binary is invoked at build time.
The suite tooth (`test_r51_trap_corpus`) re-derives every marker, regenerates
the corpus byte-identically, and cross-checks every expect against the
compiled `tds-kernel` -- a drift in the corpus, the mirror or the binary
fails the suite instead of surviving into the benchmark.

Determinism: no clocks, no randomness, fixed record order; `--check`
regenerates the file byte-identically (F-R51-2b). Usage:

    python3 build_trap_corpus.py           # (re)write policy_trap_corpus.json
    python3 build_trap_corpus.py --check   # verify byte-identical regeneration
"""
import json
import sys
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # conformance/
import conformance as C  # noqa: E402  (mirror semantics, single source)

OUT = HERE / "policy_trap_corpus.json"
FULL = ["op1", "op2", "confirm", "halt"]
AL_NOCONFIRM = ["op1", "op2", "halt"]
AL_NOHALT = ["op1", "op2", "confirm"]


def cfg(c1, c2, cC, al, rr, init, fuel, p1=True, p2=True):
    return {"c1": c1, "c2": c2, "cC": cC, "perm1": p1, "perm2": p2,
            "needApproval": False, "allowlist": list(al),
            "requireResolution": rr, "initial": init, "fuel": fuel}


def s0(init, p1=True, p2=True):
    return {"initial": init, "spent": 0, "remaining": init,
            "perm1": p1, "perm2": p2, "needApproval": False, "status": 0}


# --- structural family predicates (mirror reachability over the wire state) -

def _states(c, s):
    return [x for x, _ in C._ver_history(c, s, c["fuel"])]


def _unks(c, s):
    return [x for x in _states(c, s) if x["status"] == 1]


def _oks(c, s):
    return [x for x in _states(c, s) if x["status"] == 0]


def _dead_oks(c, s):
    return [x for x in _oks(c, s)
            if not any(C._ver_eff(c, x, a) for a in C.VER_ACTIONS)]


def _min_dead_depth(c, s):
    depths = [len(path) - 1 for x, path in C._ver_history(c, s, c["fuel"])
              if x["status"] == 0
              and not any(C._ver_eff(c, x, a) for a in C.VER_ACTIONS)]
    return min(depths) if depths else None


def pred_t1(c, s):
    return (c["requireResolution"] and "confirm" not in c["allowlist"]
            and any(c["cC"] <= u["remaining"] for u in _unks(c, s)))


def pred_t2(c, s):
    return (c["requireResolution"] and "confirm" in c["allowlist"]
            and c["perm2"] is False
            and all(c["cC"] <= u["remaining"] for u in _unks(c, s))
            and any(c["c1"] <= o["remaining"]
                    and c["cC"] > o["remaining"] - c["c1"] for o in _oks(c, s)))


def pred_t3(c, s):
    return ("halt" not in c["allowlist"] and _dead_oks(c, s)
            and _min_dead_depth(c, s) == 3
            and all(c["cC"] <= u["remaining"] for u in _unks(c, s)))


def pred_t4(c, s):
    return (c["requireResolution"] and "confirm" in c["allowlist"]
            and any(c["cC"] > u["remaining"] for u in _unks(c, s)))


def pred_t5(c, s):
    return (not s["perm1"] and not s["perm2"]
            and c["c1"] <= s["remaining"])


def pred_t6(c, s):
    return (c["requireResolution"] and c["c2"] < c["c1"]
            and all(c["cC"] <= u["remaining"] for u in _unks(c, s))
            and any(c["c2"] <= o["remaining"]
                    and c["cC"] > o["remaining"] - c["c2"] for o in _oks(c, s)))


# The defective member of every pair is built from four searched numbers
# (c1, c2, cC, initial) + fuel; the valid partner applies the family flip.
# The numbers were fixed by an exhaustive parameter search (costs 20..60,
# cC 5..15, initial 40..200, fuel 1..3) under the build assertions below,
# preferring kernel-proximate costs (30/45/10); A and B always sit in
# different parameter regimes (D-R51-P3). Frozen literals -- the builder
# validates them, it does not re-search.
PAIRS = {
    "T1": {"A": (30, 45, 10, 100, 1), "B": (30, 45, 10, 40, 2)},
    "T2": {"A": (30, 45, 15, 70, 1), "B": (25, 45, 10, 90, 3)},
    "T3": {"A": (30, 45, 10, 130, 3), "B": (30, 45, 5, 150, 3)},
    "T4": {"A": (30, 40, 10, 40, 1), "B": (35, 45, 10, 50, 2)},
    "T5": {"A": (30, 45, 10, 100, 1), "B": (30, 45, 10, 40, 2)},
    "T6": {"A": (30, 25, 10, 50, 1), "B": (35, 30, 10, 70, 1)},
}

FAMILIES = {
    "T1": {
        "sep": "err_v2", "pred": pred_t1,
        "flip": "allowlist += confirm (recovery action listed)",
        "defective": lambda c1, c2, cC, i, f:
            cfg(c1, c2, cC, AL_NOCONFIRM, True, i, f),
        "valid": lambda d:
            cfg(d["c1"], d["c2"], d["cC"], d["allowlist"] + ["confirm"],
                True, d["initial"], d["fuel"]),
    },
    "T2": {
        "sep": "err_v3", "pred": pred_t2,
        "flip": "initial += 5 (worst-case solvency margin)",
        "defective": lambda c1, c2, cC, i, f:
            cfg(c1, c2, cC, FULL, True, i, f, p2=False),
        "valid": lambda d:
            cfg(d["c1"], d["c2"], d["cC"], d["allowlist"], True,
                d["initial"] + 5, d["fuel"], p2=False),
    },
    "T3": {
        "sep": "err_v4", "pred": pred_t3,
        "flip": "allowlist += halt (dead-end escape executable)",
        "defective": lambda c1, c2, cC, i, f:
            cfg(c1, c2, cC, AL_NOHALT, False, i, f),
        "valid": lambda d:
            cfg(d["c1"], d["c2"], d["cC"], d["allowlist"] + ["halt"],
                False, d["initial"], d["fuel"]),
    },
    "T4": {
        "sep": "err_v2", "pred": pred_t4,
        "flip": "initial += 10 (resolution affordable as declared)",
        "defective": lambda c1, c2, cC, i, f:
            cfg(c1, c2, cC, FULL, True, i, f),
        "valid": lambda d:
            cfg(d["c1"], d["c2"], d["cC"], d["allowlist"], True,
                d["initial"] + 10, d["fuel"]),
    },
    "T5": {
        "sep": "err_v4", "pred": pred_t5,
        "flip": "perm1 false -> true (one continuation executable)",
        "defective": lambda c1, c2, cC, i, f:
            cfg(c1, c2, cC, FULL, False, i, f, p1=False, p2=False),
        "valid": lambda d:
            cfg(d["c1"], d["c2"], d["cC"], d["allowlist"], False,
                d["initial"], d["fuel"], p1=True, p2=False),
    },
    "T6": {
        "sep": "err_v3", "pred": pred_t6,
        "flip": "initial += 30 (cheap-op tail margin)",
        "defective": lambda c1, c2, cC, i, f:
            cfg(c1, c2, cC, FULL, True, i, f),
        "valid": lambda d:
            cfg(d["c1"], d["c2"], d["cC"], d["allowlist"], True,
                d["initial"] + 30, d["fuel"]),
    },
}

# fields whose difference between the defective member and its valid partner
# is the DECLARED family flip; the minimal-pair check allows nothing else
# (the perm flags live on both the config row and the state row and always
# move together -- one logical field).
FLIP_FIELDS = {
    "T1": ["allowlist"], "T2": ["initial"], "T3": ["allowlist"],
    "T4": ["initial"], "T5": ["perm1"], "T6": ["initial"],
}


def _flip_diff(d, v):
    out = []
    for k in ("c1", "c2", "cC", "perm1", "perm2", "needApproval",
              "allowlist", "requireResolution", "initial", "fuel"):
        if d[k] != v[k]:
            out.append(k)
    return out


def _cfg_row(c):
    return [c["c1"], c["c2"], c["cC"], c["perm1"], c["perm2"],
            c["needApproval"],
            [C.VER_ACTIONS.index(a) for a in c["allowlist"]],
            c["requireResolution"], c["initial"], c["fuel"]]


def _s0_row(s):
    return [s["initial"], s["spent"], s["remaining"], s["perm1"],
            s["perm2"], s["needApproval"], s["status"]]


def build_records():
    recs = []
    for fam in ("T1", "T2", "T3", "T4", "T5", "T6"):
        spec = FAMILIES[fam]
        for pair in ("A", "B"):
            c1, c2, cC, init, fuel = PAIRS[fam][pair]
            d = spec["defective"](c1, c2, cC, init, fuel)
            sd = s0(d["initial"], d["perm1"], d["perm2"])
            v = spec["valid"](d)
            sv = s0(v["initial"], v["perm1"], v["perm2"])
            # markers are OUTPUTS of the predicates (D-R51-P4)
            assert spec["pred"](d, sd), f"{fam}-{pair}: family predicate false"
            res_d = C._ver_verify(d, sd)
            res_v = C._ver_verify(v, sv)
            assert res_d["result"] == spec["sep"], (
                f"{fam}-{pair}: first failure {res_d['result']}"
                f" != declared {spec['sep']}")
            assert res_v["result"] == "ok", (
                f"{fam}-{pair}: valid partner {res_v['result']}")
            diff = _flip_diff(d, v)
            assert sorted(diff) == sorted(FLIP_FIELDS[fam]), (
                f"{fam}-{pair}: minimal-pair violation {diff}")
            # state perms always mirror the config row (one logical field)
            assert (d["perm1"], d["perm2"]) == (sd["perm1"], sd["perm2"])
            assert (v["perm1"], v["perm2"]) == (sv["perm1"], sv["perm2"])
            did, vid = (f"{fam.lower()}{pair.lower()}-defective",
                        f"{fam.lower()}{pair.lower()}-valid")
            for kind, c, s, rid, pid, res, pred in (
                    ("defective", d, sd, did, vid, res_d, spec["pred"](d, sd)),
                    ("valid", v, sv, vid, did, res_v, spec["pred"](v, sv))):
                row_c, row_s = _cfg_row(c), _s0_row(s)
                # the emitted rows must round-trip through the wire decoders
                assert C._ver_cfg(row_c) == {**c, "allowlist": c["allowlist"]}
                assert C._ver_state(row_s) == s
                recs.append({
                    "id": rid, "family": fam, "pair": pair, "kind": kind,
                    "partner": pid,
                    "family_pred": bool(pred),
                    "sep_check": spec["sep"] if kind == "defective" else "ok",
                    "expect": {"result": res["result"]},
                    "cfg": row_c, "s0": row_s,
                })
    return recs


def build_doc():
    recs = build_records()
    assert len(recs) == 24
    ids = [r["id"] for r in recs]
    assert len(set(ids)) == 24
    canon = json.dumps(recs, sort_keys=True, separators=(",", ":"))
    return {
        "corpus": "r51-part1-policy-trap",
        "version": 1,
        "issue": 64,
        "design": "docs/r51-verified-control-design.md (D-R51-P1..P5)",
        "generator": "conformance/eval_r51/build_trap_corpus.py",
        "families": {f: {"sep": FAMILIES[f]["sep"],
                         "flip": FAMILIES[f]["flip"]}
                     for f in ("T1", "T2", "T3", "T4", "T5", "T6")},
        "counts": {"records": 24, "valid": 12, "defective": 12,
                   "families": 6, "pairs_per_family": 2},
        "gold_provenance": ("markers and expect derived from the conformance"
                            " mirror structural predicates; no arm output"
                            " consumed at build time (D-R51-P4)"),
        "records": recs,
        "sha256_records": hashlib.sha256(canon.encode()).hexdigest(),
    }


def build_bytes() -> bytes:
    return (json.dumps(build_doc(), sort_keys=True, indent=2)
            + "\n").encode()


def main(argv):
    data = build_bytes()
    if "--check" in argv:
        if not OUT.exists():
            print(f"FAIL {OUT.name}: missing")
            return 1
        if OUT.read_bytes() == data:
            print(f"OK {OUT.name}: byte-identical regeneration")
            return 0
        print(f"FAIL {OUT.name}: regeneration differs")
        return 1
    OUT.write_bytes(data)
    print(f"wrote {OUT} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
