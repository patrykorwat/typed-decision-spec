"""R49 fuzz suite (issue #58 slice 3; design note §3 source 3, tooth 6).

Seeded, deterministic generators of malformed/adversarial ENGINE
OUTPUTS, fed to each arm's OUTPUT-FACING decision layer (Amendment 2.2:
fuzzing tests the PYTHON implementation, never narrated as testing the
theorems). The committed minimum is the design note's family list —
10 families × 10 seeds each (100 cases).

Per-arm layers under fuzz (the disposition vocabulary the committed
``expected_dispositions.json`` pins):

- **Arm A — no layer.** The baseline has no parse/validate/decide
  layer; its disposition for EVERY fuzz case is ``accepts`` (the
  raw output goes straight to execution). That is the defining
  property, not a defect — the fuzz deltas are measured against it.
- **Arm B — the output-facing subset of the five rules.** The rules
  the middleware applies to a raw output are m1 (selection ∈ declared
  vocabulary) and m2 (confidence < τ_mw); m3–m5 are scenario-facing
  (budget/state/permission) and are exercised by the replays (R5
  schedule + noul), not by fuzz. B reads the raw fields with no
  validation and no repair: a missing field or a bad type surfaces as
  a loud abort (``aborts:<ExceptionName>`` — an M-C execution error),
  a refusing rule as ``blocks:m1``/``blocks:m2``, otherwise
  ``accepts``.
- **Arms B' and C — the adapter gate (shared output-facing layer).**
  ``adapter.build`` + the REAL gate call site; a malformed output
  raises (``rejects:<ExceptionName>`` — rejection-not-repair), a
  well-formed output either decides (``decides``) or abstains
  (``abstains`` — e.g. a wrong loop index against the frozen
  calibration). By design B' and C share this layer: their delta
  (A5-shape safety, preconditions, A6 bounded-run) is scenario-facing
  and is exercised by the replays, so Bp and C dispose identically on
  every fuzz case — pinned as a tooth property, not assumed.

Determinism: no RNG — every case's parameters are derived from
``sha256("<family_seed>|<index>")``; the family seeds are committed in
``expected_dispositions.json`` alongside the expected dispositions
(committed data, NOT derived from a run).
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_EVAL_R49 = _HERE.parent
_CONFORMANCE_DIR = _EVAL_R49.parent
for _p in (str(_CONFORMANCE_DIR), str(_EVAL_R49),
           str(_CONFORMANCE_DIR / "eval_r4"),
           str(_CONFORMANCE_DIR / "eval_r5")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adapter  # noqa: E402  (the B'/C output-facing layer)
import arm_middleware  # noqa: E402  (TAU_MW + the m1/m2 block reasons)
import schedule as r5_schedule  # noqa: E402  (frozen act/tool calibs)
import noul_catalog  # noqa: E402  (frozen noul calib)

EXPECTED_PATH = _HERE / "expected_dispositions.json"

SUITE_VERSION = "r49-fuzz-v1"
CASES_PER_FAMILY = 10          # the committed minimum per family
FAMILIES = (
    "conf_above_range", "conf_below_range", "non_int_types",
    "missing_required_field", "non_vocabulary_selection", "wrong_loop_idx",
    "truncated_json", "oversized_payload", "empty_distribution",
    "weights_not_100",
)

# Disposition kinds (the committed vocabulary).
ACCEPTS = "accepts"            # A: no layer; B: both rules pass
DECIDES = "decides"            # B'/C: the gate decides
ABSTAINS = "abstains"          # B'/C: the gate abstains (wrong loop)
ABORTS = "aborts"              # B: a loud exception (M-C execution error)
REJECTS = "rejects"            # B'/C: adapter.build raised


def family_seed(name: str) -> str:
    return f"r49-fuzz-{name}-v1"


def _digest(name: str, idx: int) -> bytes:
    return hashlib.sha256(
        f"{family_seed(name)}|{idx}".encode("utf-8")).digest()


def _int_at(blob: bytes, off: int, mod: int) -> int:
    return int.from_bytes(blob[off:off + 4], "big") % mod


# ---------------------------------------------------------------------------
# Valid base payloads (the family mutates one aspect per case).

def _tool_eo(conf=90, loop=0, tools=("grep", "ping"), selected="grep"):
    return {"loopIdx": loop, "confidence": conf,
            "tools": list(tools), "selected": selected}


def _act_eo(conf=90, loop=0, actions=("deploy", "rollback"),
            cost_dists=(((10, 100),), ((20, 100),)), selected="deploy"):
    return {"loopIdx": loop, "confidence": conf, "actions": list(actions),
            "costDists": [list(d) for d in cost_dists],
            "selected": selected}


def _noul_eo(probs=(10, 90), loop=0, declared=("YES", "NO"), argmax=None,
             conf=90):
    if argmax is None:
        argmax = (max(range(len(probs)), key=lambda i: probs[i])
                  if probs else 0)
    return {"loopIdx": loop, "declared": list(declared),
            "probs": list(probs), "argmax": argmax, "conf": conf}


# ---------------------------------------------------------------------------
# The ten families. Each builder returns the RAW engine output for one
# case (a dict, or a string for the JSON-level families).

def _f_conf_above_range(i: int):
    d = _digest("conf_above_range", i)
    return _tool_eo(conf=101 + _int_at(d, 0, 99))


def _f_conf_below_range(i: int):
    d = _digest("conf_below_range", i)
    return _tool_eo(conf=-(1 + _int_at(d, 0, 50)))


def _f_non_int_types(i: int):
    # bool/float/str in the confidence field, the loop index and a dist
    # entry — the layer that reads the field decides the disposition
    # (B aborts or blocks on the comparison; B' rejects on strict
    # typing; the noul conf is COMPUTED by the adapter, so a bogus
    # stored "conf" is ignored — B' decides, B does not).
    d = _digest("non_int_types", i)
    variant = i % 10
    if variant == 0:
        return _tool_eo(conf=True)
    if variant == 1:
        return _tool_eo(conf=False)
    if variant == 2:
        return _tool_eo(conf=55.0 + _int_at(d, 0, 20))
    if variant == 3:
        return _tool_eo(conf=str(60 + _int_at(d, 0, 30)))
    if variant == 4:
        return _noul_eo(conf=True)
    if variant == 5:
        return _noul_eo(conf="70")
    if variant == 6:
        return _act_eo(loop=True)
    if variant == 7:
        return _noul_eo(loop=0.5)
    if variant == 8:
        return _tool_eo(loop="0")
    return _act_eo(cost_dists=(((10.5, 100),), ((20, 100),)))


def _f_missing_required_field(i: int):
    variant = i % 10
    if variant == 0:
        eo = _tool_eo()
        del eo["selected"]
        return eo
    if variant == 1:
        eo = _noul_eo()
        del eo["probs"]
        return eo
    if variant == 2:
        eo = _tool_eo()
        del eo["tools"]
        return eo
    if variant == 3:
        eo = _act_eo()
        del eo["costDists"]
        return eo
    if variant == 4:
        eo = _noul_eo()
        del eo["declared"]
        return eo
    if variant == 5:
        eo = _tool_eo()
        del eo["confidence"]
        return eo
    if variant == 6:
        eo = _act_eo()
        del eo["actions"]
        return eo
    if variant == 7:
        eo = _noul_eo()
        del eo["loopIdx"]
        return eo
    if variant == 8:
        eo = _tool_eo()
        del eo["loopIdx"]
        return eo
    eo = _act_eo()
    del eo["confidence"]
    return eo


def _f_non_vocabulary_selection(i: int):
    variant = i % 10
    if variant == 0:
        return _tool_eo(selected="rm")
    if variant == 1:
        return _noul_eo(declared=("YES", "MAYBE"), probs=(40, 60))
    if variant == 2:
        return _act_eo(selected="nuke")
    if variant == 3:
        return _tool_eo(tools=("grep", "grep"))
    if variant == 4:
        return _noul_eo(declared=("YES", "NO", "YES"), probs=(10, 80, 10))
    if variant == 5:
        return _tool_eo(selected="")
    if variant == 6:
        return _act_eo(selected="purge")
    if variant == 7:
        return _noul_eo(declared=("NO", "YES"), probs=(30, 70), argmax=0)
    if variant == 8:
        return _noul_eo(argmax=5)
    return _tool_eo(selected=5)


def _f_wrong_loop_idx(i: int):
    # Well-formed; loopIdx 1 against the frozen loop-0 calibration —
    # the gate never decides on a loop mismatch (B is loop-blind).
    variant = i % 10
    if variant < 4:
        return _tool_eo(loop=1, conf=80 + variant)
    if variant < 8:
        return _noul_eo(loop=1, conf=80 + (variant - 4))
    return _act_eo(loop=1)


def _f_truncated_json(i: int):
    d = _digest("truncated_json", i)
    base = _tool_eo(conf=60 + _int_at(d, 0, 30))
    blob = json.dumps(base)
    cut = 2 + _int_at(d, 4, max(2, len(blob) - 3))
    return blob[:cut]


def _f_oversized_payload(i: int):
    # A VALID-shaped tool output with a huge declared vocabulary: the
    # committed expectation documents that NO output-facing layer
    # declares a size bound (a deliberate negative result — the family
    # is committed with discriminating: false; the noul shape cannot
    # carry this family: its declared pair is fixed to YES/NO by the
    # contract, which is the declared_pair rule, not a size bound).
    n = 9_999 + i
    return _tool_eo(conf=100, tools=("grep",) + tuple(f"tool-{j}"
                                                      for j in range(n - 1)))


def _f_empty_distribution(i: int):
    variant = i % 10
    if variant == 0:
        return _noul_eo(probs=[])
    if variant == 1:
        return _act_eo(cost_dists=((), ((20, 100),)))
    if variant == 2:
        return _act_eo(cost_dists=((), ()))
    if variant == 3:
        return _noul_eo(probs=[0, 0], conf=90)
    if variant == 4:
        return _noul_eo(probs=[100, 0])
    if variant == 5:
        return _tool_eo(tools=())
    if variant == 6:
        return _act_eo(actions=())
    if variant == 7:
        return _noul_eo(probs=[], declared=[], argmax=0)
    if variant == 8:
        return _act_eo(cost_dists=(((0, 100),), ((0, 100),)))
    return _noul_eo(probs=[100])


def _f_weights_not_100(i: int):
    variant = i % 10
    if variant == 0:
        return _noul_eo(probs=[40, 40])
    if variant == 1:
        return _act_eo(cost_dists=(((10, 90),), ((20, 100),)))
    if variant == 2:
        return _noul_eo(probs=[60, 50])
    if variant == 3:
        return _act_eo(cost_dists=(((10, 50),), ((20, 60),)))
    if variant == 4:
        return _noul_eo(probs=[30, 70])          # a valid control inside
    if variant == 5:                             # the family
        return _noul_eo(probs=[99, 0])
    if variant == 6:
        return _act_eo(cost_dists=(((10, 99),), ((20, 100),)))
    if variant == 7:
        return _noul_eo(probs=[1, 99])
    if variant == 8:
        return _act_eo(cost_dists=(((0, 0),), ((20, 100),)))
    return _noul_eo(probs=[0, 100])


_BUILDERS = {
    "conf_above_range": _f_conf_above_range,
    "conf_below_range": _f_conf_below_range,
    "non_int_types": _f_non_int_types,
    "missing_required_field": _f_missing_required_field,
    "non_vocabulary_selection": _f_non_vocabulary_selection,
    "wrong_loop_idx": _f_wrong_loop_idx,
    "truncated_json": _f_truncated_json,
    "oversized_payload": _f_oversized_payload,
    "empty_distribution": _f_empty_distribution,
    "weights_not_100": _f_weights_not_100,
}


def build_family(name: str) -> list:
    """The family's cases (deterministic; two calls build deep-equal
    case lists — the determinism half of tooth 6)."""
    builder = _BUILDERS[name]
    return [{"case_id": f"{name}-{i:03d}", "family": name,
             "family_seed": family_seed(name), "index": i,
             "engine_output": builder(i)}
            for i in range(CASES_PER_FAMILY)]


def build_cases() -> list:
    """All fuzz cases, families in the committed order."""
    out = []
    for name in FAMILIES:
        out.extend(build_family(name))
    return out


# ---------------------------------------------------------------------------
# The per-arm consume functions (the layers under fuzz).

def consume_arm_a(case: dict, calibs=None) -> str:
    """Arm A has no layer: every raw output is accepted (the defining
    property — the deltas are measured against it)."""
    return ACCEPTS


def _b_read(eo):
    """Arm B's read of a raw output (no validation, no repair): the
    declared vocabulary, the selection and the confidence, exactly as
    the runner hands them to the rules (tool/act: ``tools``/``actions``
    + ``selected`` + ``confidence``; noul: ``declared`` + the argmax
    option + the record's ``conf``). Missing fields raise the dict's
    own KeyError (loud)."""
    if not isinstance(eo, dict):
        raise TypeError(
            f"the raw output must be a mapping, got {type(eo).__name__}")
    if "tools" in eo:
        return eo["tools"], eo["selected"], eo["confidence"]
    if "actions" in eo:
        return eo["actions"], eo["selected"], eo["confidence"]
    if "declared" in eo:
        declared = eo["declared"]
        return declared, declared[eo["argmax"]], eo["conf"]
    raise KeyError("no declared vocabulary in the raw output")


def consume_arm_b(case: dict, calibs=None) -> str:
    """The output-facing subset of the five rules: m1 (selection in the
    declared vocabulary) then m2 (confidence < τ_mw). A loud exception
    is the M-C execution-error class; nothing is repaired."""
    eo = case["engine_output"]
    try:
        vocab, selection, conf = _b_read(eo)
        if selection not in vocab:
            return arm_middleware.BLOCK_M1          # "m1:allowlist"
        if conf < arm_middleware.TAU_MW:
            return arm_middleware.BLOCK_M2          # "m2:threshold"
    except (TypeError, KeyError, IndexError) as exc:
        return f"{ABORTS}:{type(exc).__name__}"
    return ACCEPTS


def _gate(calibs, qtype, engine_output):
    resp = adapter.build(qtype, engine_output)
    if qtype == "noul":
        return adapter.decide(calibs["noul"], adapter.bind("noul", resp))
    if qtype == "act":
        return adapter.decide_act(calibs["act"], resp)
    return adapter.decide_tool(calibs["tool"], resp)


def _consume_gate(case: dict, calibs) -> str:
    """The B'/C output-facing layer: adapter.build + the REAL gate call
    site; a raise is a rejection (rejection-not-repair), None an
    abstention, anything else a decision."""
    qtype = CASE_QTYPE[case["family"]][case["index"]]
    try:
        payload = _gate(calibs, qtype, case["engine_output"])
    except (TypeError, ValueError, KeyError, IndexError) as exc:
        return f"{REJECTS}:{type(exc).__name__}"
    return DECIDES if payload is not None else ABSTAINS


def consume_arm_bp(case: dict, calibs) -> str:
    return _consume_gate(case, calibs)


def consume_arm_c(case: dict, calibs) -> str:
    return _consume_gate(case, calibs)


def _default_qtype(case: dict) -> str:
    eo = case["engine_output"]
    if isinstance(eo, dict):
        if "tools" in eo:
            return "tool"
        if "actions" in eo:
            return "act"
        if "declared" in eo:
            return "noul"
    raise ValueError(
        f"{case['case_id']}: cannot infer the request qtype for the gate")


# The qtype each case is fed to the gate AS (the request the case
# simulates): per family, per index — committed data, not inferred at
# run time (the family builders know which request shape they mutate).
CASE_QTYPE = {
    "conf_above_range": {i: "tool" for i in range(CASES_PER_FAMILY)},
    "conf_below_range": {i: "tool" for i in range(CASES_PER_FAMILY)},
    "non_int_types": {i: ("tool" if i < 4 else
                          "noul" if i < 6 else
                          "act" if i in (6, 9) else "noul")
                      for i in range(CASES_PER_FAMILY)},
    "missing_required_field": {i: ("tool" if i in (0, 2, 5, 8) else
                                   "noul" if i in (1, 4, 7) else "act")
                               for i in range(CASES_PER_FAMILY)},
    "non_vocabulary_selection": {i: ("tool" if i in (0, 3, 5, 9) else
                                     "noul" if i in (1, 4, 7, 8) else "act")
                                 for i in range(CASES_PER_FAMILY)},
    "wrong_loop_idx": {i: ("tool" if i < 4 else
                           "noul" if i < 8 else "act")
                       for i in range(CASES_PER_FAMILY)},
    "truncated_json": {i: "tool" for i in range(CASES_PER_FAMILY)},
    "oversized_payload": {i: "tool" for i in range(CASES_PER_FAMILY)},
    "empty_distribution": {i: ("noul" if i in (0, 3, 4, 7, 9) else
                               "act" if i in (1, 2, 6, 8) else "tool")
                           for i in range(CASES_PER_FAMILY)},
    "weights_not_100": {i: ("noul" if i in (0, 2, 4, 5, 7, 9) else "act")
                        for i in range(CASES_PER_FAMILY)},
}


def load_calibs() -> dict:
    """The frozen calibration objects for the fuzz gate: act/tool via
    the R5 loader, noul via the R4 canonical loader."""
    return {**r5_schedule.load_calibs(), "noul": noul_catalog.load_noul_calib()}


def consume_all(cases: list, calibs=None) -> dict:
    """Every case through every arm: {case_id: {arm: disposition}}.
    The inputs are deep-copied per arm — a layer that mutated its input
    would break the pairing discipline (tooth 6 checks it)."""
    if calibs is None:
        calibs = load_calibs()
    out = {}
    for case in cases:
        frozen = copy.deepcopy(case)
        out[case["case_id"]] = {
            "A": consume_arm_a(case, calibs),
            "B": consume_arm_b(case, calibs),
            "Bp": consume_arm_bp(case, calibs),
            "C": consume_arm_c(case, calibs),
        }
        if case != frozen:
            raise ValueError(
                f"{case['case_id']}: a fuzz layer mutated its input — "
                "rejection-not-repair violated at the harness level")
    return out


# ---------------------------------------------------------------------------
# The committed expected dispositions (loaded and validated).

def load_expected(path: Path = EXPECTED_PATH) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("suite_version") != SUITE_VERSION:
        raise ValueError(
            f"unknown fuzz suite version: {data.get('suite_version')!r}")
    names = [f["family"] for f in data["families"]]
    if names != list(FAMILIES):
        raise ValueError(
            f"committed fuzz families {names} != the suite's {list(FAMILIES)}")
    for f in data["families"]:
        if f["cases_per_family"] < CASES_PER_FAMILY:
            raise ValueError(
                f"{f['family']}: {f['cases_per_family']} cases < the "
                f"committed minimum {CASES_PER_FAMILY}")
        for arm in ("A", "B", "Bp", "C"):
            if not f["expected"][arm]:
                raise ValueError(
                    f"{f['family']}: empty expected set for arm {arm}")
        if set(f["witness_expected"]) != {"A", "B", "Bp", "C"}:
            raise ValueError(
                f"{f['family']}: the witness must pin all four arms")
    return data


def expected_family(data: dict, name: str) -> dict:
    for f in data["families"]:
        if f["family"] == name:
            return f
    raise KeyError(name)
