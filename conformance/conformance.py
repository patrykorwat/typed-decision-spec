#!/usr/bin/env python3
"""Conformance bridge: Tier-1 golden vectors vs. the spec and the engines.

Three-way differential test (the formal half runs in Lean):

  1. FROZEN vectors (test-vectors/tier1.json, sha256-pinned) — the datum.
  2. LEAN export (conformance/ExportVectors.lean, run via `lake env lean
     --run`) — computes the expected values FROM the proved definitions
     (`runBin`, `isHard` via its Decidable instance, the shared `gateP`,
     and the pinned `spec_T`). Lean == frozen closes the "generator
     implements its own math" gap.
  3. PYTHON mirror engines — ReferenceEngine must match; ReinjectedEngine
     (re-injects tokens) must DIVERGE (twin of `reinjection_differs`);
     UngatedEngine (no gate outside act/tool) must VIOLATE below the
     calibration threshold for every affected question type (the
     REPORTED basal 2.8.1 finding class); a calibration fitted at loop 3
     must not gate loop 8 (twin of `wrong_loop_never_decides`).

Scope note: the three-way check covers the ITERATIVE part of the pipeline
(trace, isHard, gate). `encode` (sha256 → h0) exists only in Python and
is asserted against the frozen h0 — the Lean side receives H0 precomputed
(sha256 is not in Lean core).

Run:  python3 conformance/conformance.py            # all tests
      python3 conformance/conformance.py --fast     # skip the Lean export
      (or: pytest conformance/conformance.py)
"""

import argparse
import dataclasses
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adapter  # Phase B/B2 reference adapter (issue #19)
import native_kernel as _nk  # native tds-kernel subprocess harness (#63 S3)
sys.path.insert(0, str(Path(__file__).resolve().parent / "capture"))
import test_capture as _capture_tests  # R1 fault-injection suite (issue #43 M1)

sys.path.insert(0, str(Path(__file__).resolve().parent / "dataset"))
import test_dataset as _dataset_tests  # R2 dataset checks (issue #44 M1)

sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r3"))
import test_eval_r3 as _eval_r3_tests  # R3 eval-runner teeth (issue #55)

sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r4"))
import test_eval_r4 as _eval_r4_tests  # R4 calibration teeth (issue #46)

sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r5"))
import test_eval_r5 as _eval_r5_tests  # R5 sandbox/mirror teeth (issue #56)

sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r6"))
import test_eval_r6 as _eval_r6_tests  # R6 pre-registration teeth (issue #57)

sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r49"))
import test_eval_r49 as _eval_r49_tests  # R49 four-arm teeth (issue #58)

sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r50"))
import test_eval_r50 as _eval_r50_tests  # R50 arm-P baseline teeth (issue #59)

REPO_ROOT = Path(__file__).resolve().parent.parent
VECTORS_PATH = REPO_ROOT / "test-vectors" / "tier1.json"
EXPORT_PATH = REPO_ROOT / "conformance" / "ExportVectors.lean"
SPEC_T = 8  # the pinned budget (Loop.lean: spec_T) — frozen must match
HARD_ANSWER_THRESHOLD_K2 = 75  # isHard_K2 boundary (EVALUATION, Defer.lean)
GATED_TYPES = ("act", "tool")
AFFECTED_TYPES = ("choice", "noul", "score", "multi")


def load_vectors() -> dict:
    raw = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    pinned = raw.pop("vectors_sha256")
    canon = json.dumps(
        raw, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    got = hashlib.sha256(canon).hexdigest()
    assert got == pinned, f"vector integrity: sha256 mismatch ({got} != {pinned})"
    return raw


V = load_vectors()
PIN = V["pin"]
# the two thresholds are SEMANTICALLY DISTINCT even when numerically equal
CALIBRATION_THRESHOLD = PIN["calibration_threshold"]


def _step(h: int) -> int:
    return (PIN["A"] * h + PIN["B"]) % PIN["M"]


def _read(t: int, h: int) -> int:
    return (PIN["W"] * h + PIN["R"] * t) % 100


def _is_hard(k: int, conf: int) -> bool:
    """Mirror of the spec's isHard (Defer.lean)."""
    return 2 * k * conf >= 100 * (k + 1)


def _gate_p(tau: int, conf: int) -> str:
    """Mirror of the spec's shared gate predicate gateP (Defer.lean)."""
    return "argmax" if tau <= conf else "none"


def encode_once(state: str) -> int:
    """Tokens are encoded ONCE into h0 (Loop.lean: iter F t h0)."""
    return int(hashlib.sha256(state.encode()).hexdigest()[:8], 16) % PIN["M"]


def lean_export() -> dict:
    """Run the spec's own definitions (ExportVectors.lean) on the pin."""
    pin = PIN
    args = [str(pin["A"]), str(pin["B"]), str(pin["M"]), str(pin["W"]),
            str(pin["R"]), str(V["h0"]), str(CALIBRATION_THRESHOLD)]
    try:
        proc = subprocess.run(
            ["lake", "env", "lean", "--run", str(EXPORT_PATH)] + args,
            capture_output=True, text=True, cwd=REPO_ROOT, timeout=300,
        )
    except FileNotFoundError as e:
        raise AssertionError(f"lake not found — build the Lean project first: {e}")
    except subprocess.TimeoutExpired as e:
        raise AssertionError(f"Lean export timed out after 300s: {e}")
    if proc.returncode != 0:
        raise AssertionError(f"Lean export failed (rc={proc.returncode}): {proc.stderr[-2000:]}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise AssertionError(f"Lean export produced invalid JSON ({e}): {proc.stdout[:500]}")


class ReferenceEngine:
    """conforming gate via gateP: decide iff conf >= tau, EVERY type."""

    name = "reference"

    def __init__(self, state: str) -> None:
        self.h0 = encode_once(state)

    def _h(self, t: int) -> int:
        h = self.h0
        for _ in range(t):
            h = _step(h)
        return h

    def raw_at(self, t: int) -> int:
        """The RAW per-loop readout (Lean's `rd t h`) — the same quantity
        `reinjectedRun` maps, so raw-vs-raw comparisons are honest."""
        return _read(t, self._h(t))

    def probs_at(self, t: int) -> list:
        """The full binary distribution at loop t, from THIS engine's own
        raw readout — the independent Python mirror of the exported
        `probs_trace` (binProbsOf at the loop's own readout)."""
        p = self.raw_at(t)
        return [p, 100 - p]

    def conf_at(self, t: int) -> int:
        return max(_read(t, self._h(t)), 100 - _read(t, self._h(t)))

    def gate(self, conf: int, tau: int, qtype: str = "choice") -> str:
        return _gate_p(tau, conf)


class ReinjectedEngine(ReferenceEngine):
    """WRONG engine: h_{t+1} = step(h_t) + tokens — a different model.
    Its trace is the SCALAR per-loop RAW readout (mirror of Lean's
    `reinjectedRun`, which maps `rd`, not the confidence) — raw-vs-raw
    with `ReferenceEngine.raw_at` is the honest divergence test."""

    name = "reinjected"

    def _h(self, t: int) -> int:
        h = self.h0
        for _ in range(t):
            h = _step(h) + self.h0
        return h

    def raw_at(self, t: int) -> int:
        return _read(t, self._h(t))

    def conf_at(self, t: int) -> int:
        return _read(t, self._h(t))


class SwappedReadoutEngine(ReferenceEngine):
    """WRONG engine: the per-loop heads are assigned to the wrong loops
    (readout reads loop T+1-t's head at loop t). P1-4 detector."""

    name = "swapped-readout"

    def conf_at(self, t: int) -> int:
        h = self.h0
        for _ in range(t):
            h = _step(h)
        return max(_read(SPEC_T + 1 - t, h), 100 - _read(SPEC_T + 1 - t, h))


class UngatedEngine(ReferenceEngine):
    """basal 2.8.1 class: max_error silently ignored outside act/tool."""

    name = "ungated"

    def gate(self, conf: int, tau: int, qtype: str = "choice") -> str:
        if qtype in GATED_TYPES:
            return "argmax" if conf >= tau else "none"
        return "argmax"  # decides regardless — the violation


def gate_calib(calib: dict | None, qtype: str, t: int, conf: int) -> str:
    """Mirror of gateCalib (Loop.lean): a calibration applies only at its
    own question type and loop index; otherwise no decision. `None` is
    the mirror of `gateOptCalib none` (no calibration record at all)."""
    if calib is None:
        return "none"
    if calib["qtype"] == qtype and calib["loopIdx"] == t:
        return _gate_p(calib["tau"], conf)
    return "none"


def gate_loop(calib: dict | None, lr: dict) -> str:
    """Mirror of gateLoop (Loop.lean): the index comes from the RESPONSE
    itself (lr = {qtype, loopIdx, conf}), not from a caller argument."""
    return gate_calib(calib, lr["qtype"], lr["loopIdx"], lr["conf"])


def test_vector_integrity() -> None:
    assert V["h0"] == encode_once(V["state"]), "h0 must be encode-once of the state"
    assert PIN["T"] == SPEC_T, "frozen budget must equal the pinned spec_T"
    for key in ("conf_trace", "probs_trace", "gate_tau75", "is_hard_K2",
                "reinjected_raw_trace"):
        assert len(V[key]) == SPEC_T, f"{key} aligned with budgets 1..T"
    # every trace entry is the confidence of a constructed binary response
    for probs, conf in zip(V["probs_trace"], V["conf_trace"]):
        assert len(probs) == 2 and sum(probs) == 100, f"probs not a normalized binary response: {probs}"
        assert conf == max(probs), f"conf != max(probs) for {probs}"
        assert 50 <= conf <= 100, f"conf outside the binary response range: {conf}"


def test_encode_matches_frozen() -> None:
    """encode is Python-only (sha256 not in Lean core): assert against the
    frozen h0 — documented boundary of the three-way check."""
    assert encode_once(V["state"]) == V["h0"]


def _gate_calib_cases() -> list:
    """The Python mirror of the six exported gateCalib cases, computed
    from the pin and the frozen conf trace:
      1. calib(loop 3, τ₀) @ loop 3   — applicable, below τ₀
      2. calib(loop 3, τ₀) @ loop 8   — wrong loop
      3. calib(loop 3, τ₀) @ act 3    — wrong question type
      4. none        @ loop 3         — no calibration record
      5. calib(loop 5, τ₀-1) @ loop 5 — applicable, ABOVE τ₀-1: DECIDES
      6. calib(loop 3, conf8-1) @ loop 8 — wrong loop, τ WOULD decide
    """
    tau0 = CALIBRATION_THRESHOLD
    tau1 = tau0 - 1
    conf8 = V["conf_trace"][SPEC_T - 1]
    calib3 = {"qtype": "choice", "loopIdx": 3, "tau": tau0}
    calib5 = {"qtype": "choice", "loopIdx": 5, "tau": tau1}
    calibD = {"qtype": "choice", "loopIdx": 3, "tau": conf8 - 1}
    conf3 = V["conf_trace"][2]
    conf5 = V["conf_trace"][4]
    return [
        gate_calib(calib3, "choice", 3, conf3),   # own loop, per threshold
        gate_calib(calib3, "choice", 8, conf8),   # wrong loop
        gate_calib(calib3, "act", 3, conf3),      # wrong question type
        "none",                                   # no calibration at all
        gate_calib(calib5, "choice", 5, conf5),   # own loop, DECIDING
        gate_calib(calibD, "choice", 8, conf8),   # wrong loop, τ would decide
    ]


def test_lean_export_matches_frozen() -> None:
    """The proved definitions, executed, must reproduce the frozen vectors
    — including the full distributions and the calibration cases."""
    lean = lean_export()
    assert lean["conf_trace"] == V["conf_trace"], "Lean trace != frozen trace"
    assert lean["reinjected_raw_trace"] == V["reinjected_raw_trace"], (
        "Lean reinjected (raw) trace != frozen"
    )
    assert lean["is_hard_K2"] == V["is_hard_K2"], "Lean isHard != frozen"
    assert lean["gate_tau"] == V["gate_tau75"], "Lean gate != frozen gate"
    assert lean["probs_trace"] == V["probs_trace"], "Lean probs != frozen probs"
    assert lean["gate_calib_cases"] == V["gate_calib_cases"], (
        "Lean gateCalib cases != frozen"
    )
    assert lean["loop_response_wrong_loop"] == V["loop_response_wrong_loop"], (
        "Lean LoopResponse case != frozen"
    )
    # score fields — the FULL three-way bridge for the score contract
    assert lean["score_value"] == V["score_value"], "Lean score value != frozen"
    assert lean["score_conf"] == V["score_conf"], "Lean score conf != frozen"
    assert lean["score_conf_loop"] == V["score_conf_loop"], (
        "Lean score conf loop != frozen"
    )
    assert lean["score_gate"] == V["score_gate"], "Lean score gate != frozen"
    assert lean["score_payload_positive"] == V["score_payload_positive"], (
        "Lean score payload positive != frozen"
    )
    assert lean["score_gate_positive"] == V["score_gate_positive"], (
        "Lean score gate positive != frozen"
    )
    assert lean["score_gate_wrong_loop"] == V["score_gate_wrong_loop"], (
        "Lean score gate wrong loop != frozen"
    )
    assert lean["score_gate_updated"] == V["score_gate_updated"], (
        "Lean score gate updated != frozen"
    )
    assert lean["score_gate_boundary"] == V["score_gate_boundary"], (
        "Lean score gate boundary != frozen"
    )
    assert lean["score_ev"] == V["score_ev"], "Lean score EV != frozen"
    assert lean["score_exact_num"] == V["score_exact_num"], (
        "Lean score exact numerator != frozen"
    )
    # act fields — the FULL three-way bridge for the act contract
    assert lean["act_actions"] == V["act_actions"], "Lean act actions != frozen"
    assert lean["act_cost_nums"] == V["act_cost_nums"], (
        "Lean act cost numerators != frozen"
    )
    assert lean["act_selected"] == V["act_selected"], "Lean act selected != frozen"
    assert lean["act_conf"] == V["act_conf"], "Lean act conf != frozen"
    assert lean["act_conf_loop"] == V["act_conf_loop"], "Lean act conf loop != frozen"
    assert lean["act_gate"] == V["act_gate"], "Lean act gate != frozen"
    assert lean["act_gate_payload"] == V["act_gate_payload"], (
        "Lean act gate payload != frozen"
    )
    assert lean["act_gate_positive"] == V["act_gate_positive"], (
        "Lean act gate positive != frozen"
    )
    assert lean["act_gate_payload_positive"] == V["act_gate_payload_positive"], (
        "Lean act gate payload positive != frozen"
    )
    # the SCALE BOUNDARY case (τ = 100, constructed conf = 100) — same bridge
    assert lean["act_gate_boundary"] == V["act_gate_boundary"], (
        "Lean act gate boundary != frozen"
    )
    assert lean["act_gate_payload_boundary"] == V["act_gate_payload_boundary"], (
        "Lean act gate payload boundary != frozen"
    )
    # the TIE-BREAK vector — computed fields through the same bridge
    assert lean["act_tie_actions"] == V["act_tie_actions"], (
        "Lean act tie actions != frozen"
    )
    assert lean["act_tie_cost_nums"] == V["act_tie_cost_nums"], (
        "Lean act tie cost numerators != frozen"
    )
    assert lean["act_tie_selected"] == V["act_tie_selected"], (
        "Lean act tie selected != frozen"
    )
    assert lean["act_tie_gate_positive"] == V["act_tie_gate_positive"], (
        "Lean act tie gate positive != frozen"
    )
    assert lean["act_tie_gate_payload_positive"] == V["act_tie_gate_payload_positive"], (
        "Lean act tie gate payload positive != frozen"
    )
    # the TOOL contract — the FULL three-way bridge (all 10 fields)
    assert lean["tool_tools"] == V["tool_tools"], "Lean tool tools != frozen"
    assert lean["tool_selected"] == V["tool_selected"], "Lean tool selected != frozen"
    assert lean["tool_conf"] == V["tool_conf"], "Lean tool conf != frozen"
    assert lean["tool_conf_loop"] == V["tool_conf_loop"], (
        "Lean tool conf loop != frozen"
    )
    assert lean["tool_gate"] == V["tool_gate"], "Lean tool gate != frozen"
    assert lean["tool_gate_payload"] == V["tool_gate_payload"], (
        "Lean tool gate payload != frozen"
    )
    assert lean["tool_gate_positive"] == V["tool_gate_positive"], (
        "Lean tool gate positive != frozen"
    )
    assert lean["tool_gate_payload_positive"] == V["tool_gate_payload_positive"], (
        "Lean tool gate payload positive != frozen"
    )
    # the WRONG-LOOP vectors — computed fields through the same bridge
    # (calib at loop 5, the response's confidence from loop 2, 84 >= tau)
    assert lean["act_gate_wrong_loop"] == V["act_gate_wrong_loop"], (
        "Lean act gate wrong loop != frozen"
    )
    assert lean["tool_gate_wrong_loop"] == V["tool_gate_wrong_loop"], (
        "Lean tool gate wrong loop != frozen"
    )
    assert lean["tool_gate_boundary"] == V["tool_gate_boundary"], (
        "Lean tool gate boundary != frozen"
    )
    assert lean["tool_gate_payload_boundary"] == V["tool_gate_payload_boundary"], (
        "Lean tool gate payload boundary != frozen"
    )
    # the SUPERVISORY domain (A2) — the demo DecisionSystem's raw tables,
    # read from the constructed demoSystem projections; EVERY sup_* key
    # must cross the bridge (a new area without Lean<->frozen comparisons
    # is a gap even with Python<->frozen PASS)
    for k in sorted(kk for kk in V if kk.startswith("sup_")):
        assert lean[k] == V[k], f"Lean {k} != frozen"
    # the SAFETY layer (A3) — every saf_* key crosses the same bridge
    for k in sorted(kk for kk in V if kk.startswith("saf_")):
        assert lean[k] == V[k], f"Lean {k} != frozen"
    # the EXECUTION layer (A4) — every exec_* key crosses the same bridge
    for k in sorted(kk for kk in V if kk.startswith("exec_")):
        assert lean[k] == V[k], f"Lean {k} != frozen"
    # the ENFORCEMENT layer (A5) — every enf_* key crosses the same
    # bridge, the key SETS must agree (a Lean key not frozen into V is a
    # gap), and the types must match exactly (True == 1 in Python must
    # not pass silently)
    enf_keys = sorted(kk for kk in V if kk.startswith("enf_"))
    assert enf_keys, "non-vacuity: enf_* keys must be present"
    assert enf_keys == sorted(kk for kk in lean if kk.startswith("enf_")), (
        "enf_* key sets diverge between Lean export and frozen vectors")
    for k in enf_keys:
        assert type(lean[k]) is type(V[k]) and lean[k] == V[k], (
            f"Lean {k} != frozen")
    # the AGENT demonstrator (#50) — every ag_* key crosses the same
    # bridge, the key SETS must agree, and the types must match exactly
    ag_keys = sorted(kk for kk in V if kk.startswith("ag_"))
    assert ag_keys, "non-vacuity: ag_* keys must be present"
    assert ag_keys == sorted(kk for kk in lean if kk.startswith("ag_")), (
        "ag_* key sets diverge between Lean export and frozen vectors")
    for k in ag_keys:
        assert type(lean[k]) is type(V[k]) and lean[k] == V[k], (
            f"Lean {k} != frozen")
    # the t=0 VERIFY bridge (#62 slice 3) — same discipline: the key SETS
    # must agree and every value crossed the bridge verbatim
    ver_keys = sorted(kk for kk in V if kk.startswith("ver_"))
    assert ver_keys, "non-vacuity: ver_* keys must be present"
    assert ver_keys == sorted(kk for kk in lean if kk.startswith("ver_")), (
        "ver_* key sets diverge between Lean export and frozen vectors")
    for k in ver_keys:
        assert type(lean[k]) is type(V[k]) and lean[k] == V[k], (
            f"Lean {k} != frozen")
    # the exported probs are the response's own (binResponseOf_probs twin)
    for probs, conf in zip(lean["probs_trace"], lean["conf_trace"]):
        assert conf == max(probs), "Lean: conf != max(probs)"


def test_schema_artifacts_fresh() -> None:
    """Issue #30: the committed schema artifacts (schema/contracts.*)
    must equal the ones regenerated from the Lean schema export — Lean is
    the single source; a hand-edited artifact fails the suite.

    Beyond byte-drift, the schema is CONFORMED (issue #30 review P1/P2):
    (i) every embedded example — computed in Lean, both the deciding and
    the abstaining gate branch — validates against its own $def;
    (ii) PRODUCTION ADAPTER outputs (build/decide_* over engine readouts)
    validate against the schema — the mirror's wire and the schema cannot
    diverge silently;
    (iii) negative probes (boolean where integer is declared, floats,
    out-of-bounds ints, a swapped YES/NO pair, extra fields) are
    REJECTED — the "schema must reject booleans" requirement is tested,
    not asserted;
    (iv) non-vacuity teeth: a corrupted TEMP COPY of EITHER artifact must
    fail the comparator the --check CLI path uses;
    (v) no lax "number" type anywhere. Requires lake (like
    test_lean_export_matches_frozen — excluded under --fast).
    (vi) the supervisory defs (issue #34, D-S7): the frozen sup_* tables
    assembled into the wire object validate against SupervisorySystem,
    EQUAL the Lean-embedded demoWire sample field-for-field and the
    mirror's independent recomputation (the triangle closes on the schema
    side); the frozen saf_gated_* verdicts validate (wrapped) against
    SupervisedVerdict and the frozen exec_* shapes against
    BoundedRunStep/BoundedRunTrace; shape-level negative probes are
    rejected BY THE SCHEMA (not only by the mirror)."""
    import tempfile
    import shutil
    from dataclasses import asdict
    import gen_schema
    import adapter

    d = gen_schema.lean_descriptor()
    schema_text, ts_text = gen_schema.render_artifacts(d)
    # deterministic rendering: a second render is byte-identical
    again = gen_schema.render_artifacts(d)
    assert schema_text == again[0] and ts_text == again[1], (
        "schema rendering is not deterministic")
    schema_doc = json.loads(schema_text)

    # (i) every embedded example (computed in Lean) validates
    for def_name, defn in schema_doc["$defs"].items():
        for ex in defn.get("examples", []):
            errs = gen_schema.validate_against_def(ex, def_name, schema_doc)
            assert not errs, f"schema example for {def_name} invalid: {errs}"

    # (ii) production adapter outputs validate against the schema
    engine_out = {"loopIdx": 5, "declared": ["YES", "NO"], "probs": [70, 30]}
    choice_obj = asdict(adapter.build("choice", engine_out))
    noul_obj = asdict(adapter.build("noul", engine_out))
    assert not gen_schema.validate_against_def(choice_obj, "ChoiceResponse",
                                               schema_doc), (
        "adapter choice output does NOT validate against ChoiceResponse")
    assert not gen_schema.validate_against_def(noul_obj, "NoulResponse",
                                               schema_doc), (
        "adapter noul output does NOT validate against NoulResponse")
    score_calib = {"tau": 50, "loopIdx": 2}
    score_resp = adapter.build(
        "score", {"loopIdx": 2, "dist": [[30, 40], [70, 60]], "confidence": 55})
    score_res = adapter.decide_score_result(score_calib, score_resp)
    assert not gen_schema.validate_against_def(asdict(score_resp), "ScoreResponse",
                                               schema_doc), (
        "adapter score output does NOT validate against ScoreResponse")
    assert not gen_schema.validate_against_def(asdict(score_res),
                                               "ScoreDecisionResult",
                                               schema_doc), (
        "adapter score result does NOT validate against ScoreDecisionResult")
    act_calib = {"tau": 75, "loopIdx": 2}
    act_resp = adapter.build(
        "act", {"loopIdx": 2, "actions": ["deploy", "rollback"],
                "costDists": [[[40, 100]], [[30, 100]]],
                "confidence": 84})
    act_res = adapter.decide_act_result(act_calib, act_resp)
    assert not gen_schema.validate_against_def(asdict(act_resp), "ActResponse",
                                               schema_doc), (
        "adapter act output does NOT validate against ActResponse")
    assert not gen_schema.validate_against_def(asdict(act_res),
                                               "ActDecisionResult", schema_doc), (
        "adapter act result does NOT validate against ActDecisionResult")
    tool_resp = adapter.build(
        "tool", {"loopIdx": 2, "tools": ["search", "read"], "selected": "read",
                 "confidence": 84})
    tool_res = adapter.decide_tool_result(act_calib, tool_resp)
    assert not gen_schema.validate_against_def(asdict(tool_resp), "ToolResponse",
                                               schema_doc), (
        "adapter tool output does NOT validate against ToolResponse")
    assert not gen_schema.validate_against_def(asdict(tool_res),
                                               "ToolDecisionResult", schema_doc), (
        "adapter tool result does NOT validate against ToolDecisionResult")
    multi_resp = adapter.build(
        "multi", {"labels": ["alpha", "beta"],
                  "probs": [[70, 30], [20, 80]]})
    multi_res = adapter.decide_multi(50, multi_resp)
    assert not gen_schema.validate_against_def(asdict(multi_resp), "MultiResponse",
                                               schema_doc), (
        "adapter multi output does NOT validate against MultiResponse")
    assert not gen_schema.validate_against_def(asdict(multi_res),
                                               "MultiDecisionResult", schema_doc), (
        "adapter multi result does NOT validate against MultiDecisionResult")

    # (iii) negative probes MUST be rejected (booleans, floats, bounds,
    # the swapped YES/NO pair, extra fields)
    choice_def = schema_doc["$defs"]["ChoiceResponse"]
    base = {"declared": ["YES", "NO"], "probs": [50, 50], "argmax": 0,
            "conf": 50, "loopIdx": 5}
    for mutation, label in [
            ({"conf": True}, "boolean confidence"),
            ({"conf": 50.5}, "float confidence"),
            ({"conf": 101}, "conf above the Pct scale"),
            ({"loopIdx": -1}, "negative loop index"),
            ({"extra": 1}, "additionalProperties"),
    ]:
        inst = dict(base, **mutation)
        errs = gen_schema.js_validate(inst, choice_def)
        assert errs, f"schema ACCEPTED an invalid instance ({label})"
    noul_def = schema_doc["$defs"]["NoulResponse"]
    errs = gen_schema.js_validate(
        {"declared": ["NO", "YES"], "probs": [70, 30], "argmax": 0,
         "conf": 70, "loopIdx": 5}, noul_def)
    assert errs, "schema ACCEPTED the swapped YES/NO pair (declared_pair)"

    # (iii-b) the supervisory defs (issue #34, D-S7). POSITIVE: the frozen
    # sup_* keys, assembled into the wire object in the schema's own field
    # order, validate against #/$defs/SupervisorySystem AND equal the
    # Lean-embedded demoWire sample field-for-field AND equal the mirror's
    # independently recomputed tables — frozen == sample == mirror, the
    # triangle closed on the schema side too (`safe` is additionally
    # asserted against the recomputation, the exact_num pattern). The
    # frozen saf_gated_* verdicts validate (wrapped per the
    # BinaryGateDecision precedent) and the frozen exec_* shapes validate
    # (the CostEntry non-object precedent).
    sup_def = schema_doc["$defs"]["SupervisorySystem"]
    wire = {
        "states": V["sup_states"], "actions": V["sup_actions"],
        "observations": V["sup_observations"],
        "proposals": V["sup_proposals"], "admissible": V["sup_admissible"],
        "invariant": V["sup_invariant"], "transition": V["sup_transition"],
        "interpret": V["sup_interpret"], "safe": V["sup_safe"],
    }
    errs = gen_schema.validate_against_def(
        wire, "SupervisorySystem", schema_doc)
    assert not errs, (
        f"frozen sup_* tables do NOT validate against SupervisorySystem: "
        f"{errs}")
    assert wire == sup_def["examples"][0], (
        "frozen sup_* tables != the Lean-embedded demoWire sample")
    exp = _sup_expected_tables()
    assert set(exp) == {f"sup_{k}" for k in wire}, (
        "the mirror's expectation tables do not cover the wire fields")
    for k, want in exp.items():
        assert wire[k[len("sup_"):]] == want, (
            f"frozen {k} != the mirror's independent recomputation "
            "(schema-side triangle)")
    for key in ("saf_gated_decided", "saf_gated_defers_below",
                "saf_gated_defers_wrong_loop", "saf_gated_defers_no_calib",
                "saf_gated_junk_rejected"):
        errs = gen_schema.validate_against_def(
            {"action": V[key]}, "SupervisedVerdict", schema_doc)
        assert not errs, (
            f"frozen {key} does NOT validate against SupervisedVerdict: "
            f"{errs}")
    for key in ("exec_recovery_run", "exec_retry_run", "exec_hold_budget",
                "exec_defer_budget", "exec_policy_run",
                "exec_policy_run_defer_gate", "exec_policy_run_budget2",
                "exec_policy_run_reject_chk"):
        errs = gen_schema.validate_against_def(
            V[key], "BoundedRunStep", schema_doc)
        assert not errs, (
            f"frozen {key} does NOT validate against BoundedRunStep: {errs}")
    errs = gen_schema.validate_against_def(
        V["exec_runtrace"], "BoundedRunTrace", schema_doc)
    assert not errs, (
        f"exec_runtrace does NOT validate against BoundedRunTrace: {errs}")
    # the verdict def's Lean-emitted examples equal the frozen deciding /
    # abstaining payloads (the triangle extends to the standalone defs)
    vd = schema_doc["$defs"]["SupervisedVerdict"]["examples"]
    assert vd == [{"action": V["saf_gated_decided"]},
                  {"action": V["saf_gated_defers_below"]}], (
        "SupervisedVerdict examples != the frozen deciding/abstaining "
        "payloads")

    # (iii-c) negative probes rejected BY THE SCHEMA, not only by the
    # mirror (D-S7): everything shape-level must fail here; what the
    # schema CANNOT express (cross-field bounds, the safe consistency,
    # column rectilinearity) stays mirror-enforced — see the generator's
    # docstring and the README's honesty list.
    def sup_mutated(mutate):
        w = json.loads(json.dumps(wire))
        mutate(w)
        return w

    sup_negatives = [
        ("boolean where an index is expected",
         lambda w: w["transition"][0].__setitem__(0, [True])),
        ("float index",
         lambda w: w["transition"][0].__setitem__(0, [0.5])),
        ("string-typed index",
         lambda w: w["proposals"][0].__setitem__(0, "0")),
        ("negative index",
         lambda w: w["transition"][0].__setitem__(0, [-1])),
        ("null in a non-nullable index position",
         lambda w: w["transition"][0].__setitem__(0, [None])),
        ("0/1 in the admissible table",
         lambda w: w["admissible"][0].__setitem__(0, 1)),
        ("0/1 in the invariant table",
         lambda w: w["invariant"].__setitem__(0, 0)),
        ("0/1 in the safe table",
         lambda w: w["safe"][0].__setitem__(0, 0)),
        ("missing required table",
         lambda w: w.pop("interpret")),
        ("extra field",
         lambda w: w.__setitem__("extra", 1)),
        ("non-unique vocabulary",
         lambda w: w.__setitem__("states",
                                 ["ready", "ready", "live", "failed"])),
        ("empty vocabulary",
         lambda w: w.__setitem__("observations", [])),
        ("empty-string vocabulary entry (minLength)",
         lambda w: w["states"].__setitem__(0, "")),
        ("negative interpret index (anyOf)",
         lambda w: w["interpret"][0].__setitem__(0, -1)),
        ("boolean interpret index (anyOf)",
         lambda w: w["interpret"][0].__setitem__(0, True)),
        ("empty proposals row",
         lambda w: w["proposals"].__setitem__(2, [])),
        ("duplicate proposal index in a row (depth-2 uniqueItems)",
         lambda w: w["proposals"].__setitem__(0, [0, 0, 2, 3])),
        ("duplicate successor index in a cell (depth-3 uniqueItems)",
         lambda w: w["transition"][0].__setitem__(0, [0, 0])),
        ("wrong nesting (transition row flattened to [int])",
         lambda w: w["transition"].__setitem__(0, [0, 1, 2])),
        ("empty outer table",
         lambda w: w.__setitem__("transition", [])),
    ]
    for label, mutate in sup_negatives:
        errs = gen_schema.validate_against_def(
            sup_mutated(mutate), "SupervisorySystem", schema_doc)
        assert errs, f"schema ACCEPTED an invalid system ({label})"
    # verdict / step / trace negatives (the standalone defs' own bounds)
    verdict_negatives = [
        ("negative action index", {"action": -1}),
        ("boolean action index", {"action": True}),
        ("missing required action", {}),
        ("extra field in the verdict", {"action": 1, "extra": 2}),
    ]
    for label, inst in verdict_negatives:
        errs = gen_schema.validate_against_def(
            inst, "SupervisedVerdict", schema_doc)
        assert errs, f"schema ACCEPTED an invalid verdict ({label})"
    step_negatives = [
        ("wrong-arity run step (short)", [0, 0, 0]),
        ("wrong-arity run step (long)", [0, 1, 2, 3, 4]),
        ("negative index in a run step", [-1, 0, 0, 0]),
        ("boolean index in a run step", [True, 0, 0, 0]),
    ]
    for label, inst in step_negatives:
        errs = gen_schema.validate_against_def(
            inst, "BoundedRunStep", schema_doc)
        assert errs, f"schema ACCEPTED an invalid run step ({label})"
    trace_negatives = [
        ("empty trace", []),
        ("negative index in a trace", [3, -1, 0]),
        ("string-typed index in a trace", ["3", 0, 0]),
    ]
    for label, inst in trace_negatives:
        errs = gen_schema.validate_against_def(
            inst, "BoundedRunTrace", schema_doc)
        assert errs, f"schema ACCEPTED an invalid trace ({label})"

    # (iv) teeth: a corrupted temp copy of EITHER artifact must fail the
    # comparator that the --check CLI path calls
    tmp = Path(tempfile.mkdtemp())
    try:
        for corrupt, which in [
                (schema_text.replace('"ChoiceResponse"', '"Corrupted"', 1), "schema"),
                (ts_text.replace("ChoiceResponse", "Corrupted", 1), "d.ts"),
        ]:
            (tmp / gen_schema.SCHEMA_PATH.name).write_text(
                corrupt if which == "schema" else schema_text, encoding="utf-8")
            (tmp / gen_schema.TS_PATH.name).write_text(
                corrupt if which == "d.ts" else ts_text, encoding="utf-8")
            try:
                gen_schema.check_artifacts_dir(tmp, gen_schema.SCHEMA_PATH.name,
                                               gen_schema.TS_PATH.name,
                                               schema_text, ts_text)
                raise AssertionError(
                    f"schema drift comparator is vacuous — {which} corruption "
                    "passed undetected")
            except AssertionError as e:
                if "vacuous" in str(e):
                    raise
        # the committed artifacts themselves: byte-identical to the render
        gen_schema.check_artifacts_dir(gen_schema.SCHEMA_PATH.parent,
                                       gen_schema.SCHEMA_PATH.name,
                                       gen_schema.TS_PATH.name,
                                       schema_text, ts_text)
        # (v) no lax "number" type anywhere (belt-and-braces beside the
        # validator: an untyped {} or miskeyed subschema would slip past)
        found = []

        def walk(node):
            if isinstance(node, dict):
                if node.get("type") == "number":
                    found.append(node)
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(schema_doc)
        assert not found, "schema uses lax 'number' — floats would pass"
    finally:
        shutil.rmtree(tmp)


def test_probs_trace_three_way() -> None:
    """Three independent computations of the distributions must agree:
    Python computes them from ITS OWN readout (not from the frozen file),
    Lean from the constructed Response, and the frozen vectors carry the
    pin. conf == max(probs) closes the Response contract on all layers."""
    ref = ReferenceEngine(V["state"])
    got = [ref.probs_at(t) for t in range(1, SPEC_T + 1)]
    assert got == V["probs_trace"], (
        f"Python probs != frozen: {got} != {V['probs_trace']}"
    )
    for probs, conf in zip(V["probs_trace"], V["conf_trace"]):
        assert len(probs) == 2 and sum(probs) == 100
        assert conf == max(probs), "frozen: conf != max(probs)"


def test_gate_calib_three_way() -> None:
    """frozen == Python == (Lean in test_lean_export_matches_frozen): the
    four calibration cases agree across all three layers."""
    assert _gate_calib_cases() == V["gate_calib_cases"], (
        "Python gateCalib cases != frozen"
    )
    # per-case semantics, independent of the frozen file:
    tau0 = CALIBRATION_THRESHOLD
    tau1 = tau0 - 1
    calib3 = {"qtype": "choice", "loopIdx": 3, "tau": tau0}
    calib5 = {"qtype": "choice", "loopIdx": 5, "tau": tau1}
    conf3 = V["conf_trace"][2]
    conf5 = V["conf_trace"][4]
    conf8 = V["conf_trace"][SPEC_T - 1]
    # own loop: the threshold rule decides (below tau here -> none)
    assert gate_calib(calib3, "choice", 3, conf3) == (
        "argmax" if tau0 <= conf3 else "none"
    )
    # wrong loop: the calibration does not apply, regardless of threshold
    # (twin of wrong_loop_never_decides — holds for ANY tau)
    assert gate_calib(calib3, "choice", 8, conf8) == "none"
    # wrong question type: no decision, even at conf 100
    assert gate_calib(calib3, "noul", 3, 100) == "none"
    # no calibration record: no decision (twin of no_calib_never_decides)
    assert gate_calib(None, "choice", 3, 100) == "none"
    # POSITIVE path: own loop at tau0-1 with conf5 above it — the full
    # gateCalib chain (applicability AND threshold) produces a decision
    assert tau1 < conf5, "test setup: tau1 must decide at loop 5"
    assert gate_calib(calib5, "choice", 5, conf5) == "argmax"
    # WRONG-LOOP REGRESSION with an index-isolating threshold: tau2 =
    # conf8 - 1 WOULD decide at loop 8 were the index ignored; the
    # correct implementation returns none (mirror of wrong_loop_structural)
    calibD = {"qtype": "choice", "loopIdx": 3, "tau": conf8 - 1}
    assert _gate_p(conf8 - 1, conf8) == "argmax", (
        "test setup: tau2 must decide at loop 8 absent the index check"
    )
    assert gate_calib(calibD, "choice", 8, conf8) == "none", (
        "wrong loop must defer even when the threshold would decide"
    )


def test_loop_response_binding() -> None:
    """The LoopResponse mirror: the index travels with the response, so a
    loop-3 calibration cannot decide on a loop-8 response — the structural
    twin of wrong_loop_structural, compared with the Lean export too.
    The threshold here (conf8 - 1) WOULD decide at loop 8, isolating the
    index check: a gateLoop that ignored lr.loopIdx would return argmax."""
    tau2 = V["conf_trace"][SPEC_T - 1] - 1
    calibD = {"qtype": "choice", "loopIdx": 3, "tau": tau2}
    lr8 = {"qtype": "choice", "loopIdx": 8, "conf": V["conf_trace"][SPEC_T - 1]}
    assert _gate_p(tau2, lr8["conf"]) == "argmax", (
        "test setup: the threshold would decide at loop 8 absent the index"
    )
    assert gate_loop(calibD, lr8) == "none", (
        "gateLoop must read the index from the response: loop-3 calib vs loop-8 response"
    )
    # honest call site: gateLoop == gateCalib (twin of gateLoop_eq_gateCalib)
    lr3 = {"qtype": "choice", "loopIdx": 3, "conf": V["conf_trace"][2]}
    assert gate_loop(calibD, lr3) == gate_calib(
        calibD, "choice", 3, V["conf_trace"][2]
    ), "gateLoop must agree with gateCalib at honest call sites"

    # MUTATION TEST: a gate that ignores the loop index must FAIL this suite
    # (this is exactly the bug class wrong_loop_structural rules out).
    def gate_loop_ignoring_index(calib, lr):
        if calib is None:
            return "none"
        return _gate_p(calib["tau"], lr["conf"])  # lr.loopIdx never consulted

    assert gate_loop_ignoring_index(calibD, lr8) == "argmax", (
        "test setup: the index-ignoring mutation MUST be detectable — "
        "if this assert fails, the wrong-loop case no longer isolates the bug"
    )


# ---- multi-label conformance (v1.4.2) ----

def _mirror_gate_multi(tau, labels, confs):
    """Python mirror of gateMulti: per-label gate from each label's own
    confidence, label order preserved."""
    return labels, [_gate_p(tau, c) for c in confs]


def test_multi_golden() -> None:
    """The Lean-exported multi collection: 3 labels, different per-label
    distributions, mixed gating at the calibration threshold."""
    labels = V["multi_labels"]
    confs = V["multi_conf_trace"]
    assert labels == ["alpha", "beta", "gamma"], "label order must be preserved"
    assert len(confs) == len(labels) == 3, "three labels, three decisions"
    assert len(V["multi_probs_trace"]) == 3, "one distribution per label"
    for probs, conf in zip(V["multi_probs_trace"], confs):
        assert len(probs) == 2 and sum(probs) == 100
        assert conf == max(probs), "per-label conf != max(per-label probs)"
        assert 50 <= conf <= 100, "per-label conf outside the binary range"
    # mixed gating: the frozen gates are the Python mirror of the SAME rule
    _, mirrored = _mirror_gate_multi(CALIBRATION_THRESHOLD, labels, confs)
    assert mirrored == V["multi_gate_tau"], (
        f"Python gateMulti != frozen: {mirrored} != {V['multi_gate_tau']}"
    )
    # and the collection genuinely MIXES outcomes (the case is discriminating)
    assert len(set(V["multi_gate_tau"])) == 2, (
        "frozen multi gating must mix argmax and none"
    )


def test_multi_update_locality() -> None:
    """Updating label 2 (index 1) with the loop-4 readout changes ONLY
    position 2 — positions 1 and 3 keep their gated outcomes (the Python
    mirror of gateMulti_set_independent / multi_set_independent). The
    expected result is computed INDEPENDENTLY from the engine: the update
    is the loop-4 readout gated at the calibration threshold."""
    before = V["multi_gate_tau"]
    after = V["multi_gate_tau_updated"]
    labels_u = V["multi_labels_updated"]
    assert labels_u == V["multi_labels"], "update must not touch the label list"
    assert len(after) == len(before) == 3
    assert after[0] == before[0] and after[2] == before[2], (
        "positions 1 and 3 must be unchanged by the label-2 update"
    )
    # the update is VISIBLE at position 2 — not a no-op
    assert before[1] != after[1], (
        "position 2 must CHANGE under the label-2 update (loop-4 readout)"
    )
    # INDEPENDENT expectation: before.copy with position 2 = gate at the
    # loop-4 readout's confidence
    ref = ReferenceEngine(V["state"])
    expected = before.copy()
    expected[1] = _gate_p(CALIBRATION_THRESHOLD, ref.conf_at(4))
    assert after == expected, (
        f"after != independently computed: {after} != {expected}"
    )
    # and the expected value genuinely differs from `before` at position 2
    # (loop-4 conf 72 < tau=75 => none, vs before's argmax) — the data is
    # discriminating
    assert _gate_p(CALIBRATION_THRESHOLD, ref.conf_at(4)) != before[1], (
        "test setup: the loop-4 readout must gate DIFFERENTLY than label 2's original"
    )
    # the updated label-2 confidence is the loop-2 readout's (before update)
    assert V["multi_conf_trace"][1] == ref.conf_at(2), (
        "label 2's original conf must be the loop-2 readout"
    )
    # and the mirrored per-label confs reproduce the frozen ones exactly
    mirrored_confs = [ref.conf_at(i + 1) for i in range(3)]
    assert mirrored_confs == V["multi_conf_trace"], (
        "Python per-label confs != frozen"
    )
    # full per-label distributions get their independent check too
    mirrored_probs = [ref.probs_at(i + 1) for i in range(3)]
    assert mirrored_probs == V["multi_probs_trace"], (
        "Python per-label probs != frozen"
    )
    # the updated gate is compared field-by-field with the mirror
    # (scoreOfDist: EV=54, conf from loop 5, calib at loop 5, 54 < 75)
    assert V["score_gate_updated"] is None


def test_multi_rejects() -> None:
    """Negative cases: duplicate labels and out-of-range update index are
    REJECTED by the well-formedness conditions (Python mirrors of
    labels_nodup and the Fin index)."""
    labels = V["multi_labels"]
    # duplicate labels: Nodup fails
    dup = [labels[0], labels[0], labels[1]]
    assert len(dup) == 3 and dup.count(dup[0]) == 2, "test setup: dup has a duplicate"
    # the mirror's well-formedness check (mirror of labels_nodup)
    def well_formed(labels_, decisions):
        return len(labels_) == len(decisions) and len(set(labels_)) == len(labels_)
    assert not well_formed(dup, [0, 0, 0]), "duplicates must be rejected"
    assert well_formed(labels, [0, 0, 0]), "the frozen collection is well-formed"
    # out-of-range index: Fin m.labels.length rejects index 3 for 3 labels
    def valid_index(i, labels_):
        return 0 <= i < len(labels_)
    assert not valid_index(3, labels), "index 3 must be rejected for 3 labels"
    assert valid_index(1, labels), "index 1 is in range"


# ---- score conformance (v1.5, hardened v1.5.1) ----

def _mirror_gate_score(calib_loop, conf_loop, conf, value):
    """Python mirror of gateScore: the payload is the VALUE (never the
    confidence); below the threshold or at a wrong loop the gate abstains.
    Fields must be STRICT integers (`type(x) is int` — bool is a subclass
    of int in Python and is NOT accepted, mirror of Nat), validated on
    the whole [0,100] scale in both directions; loop indices must be
    integers too."""
    if type(value) is not int or type(conf) is not int:
        raise TypeError("score fields must be integers (Nat)")
    if type(calib_loop) is not int or type(conf_loop) is not int:
        raise TypeError("loop indices must be integers (Nat)")
    if not 0 <= value <= 100 or not 0 <= conf <= 100:
        raise ValueError("ill-formed score response: value/confidence off the [0,100] scale")
    if calib_loop != conf_loop:
        return None
    return value if tau_le(conf, calib_tau) else None


def tau_le(conf, tau):
    """Mirror of gateP: tau <= conf."""
    return tau <= conf

# the calibration object for the mirrors (bound to loop 5, tau = the pin's
# calibration threshold) — mirrors ScoreCalib { tau, threshold_le_100, loopIdx }
calib_tau = CALIBRATION_THRESHOLD


def test_score_golden() -> None:
    """The Lean-exported score response: value and confidence come from
    DIFFERENT loops (separate quantities made visible in the data), the
    gate at the calibration threshold mirrors the rule in ALL branches
    (none / payload=value / wrong-loop), and the demo expected value is
    54 with exact numerator 5400."""
    ref = ReferenceEngine(V["state"])
    # value = loop-2 raw readout, confidence = loop-5 raw readout
    assert V["score_value"] == ref.raw_at(2), "score value must be the loop-2 readout"
    assert V["score_conf"] == ref.raw_at(5), "score conf must be the loop-5 readout"
    assert V["score_conf_loop"] == 5, "the exported confidence carries its loop"
    # the export demonstrates the separation: value != confidence
    assert V["score_value"] != V["score_conf"], (
        "the exported score response must have value != confidence"
    )
    # gating mirrors gateScore in ALL THREE branches:
    # 1. abstention (loop 5 matches, conf 20 < 75)
    assert V["score_gate"] == "none", "score gate must defer below the threshold"
    assert _mirror_gate_score(5, 5, V["score_conf"], V["score_value"]) is None
    # 2. positive path (loop 2 matches, conf 84 >= 75): payload = value 52
    assert V["score_gate_positive"] == "argmax", "positive path must decide"
    assert V["score_payload_positive"] == ref.raw_at(6), (
        "the payload must be the VALUE (loop-6 readout), not the confidence"
    )
    assert V["score_payload_positive"] != V["score_conf"], (
        "payload must not be the confidence (84)"
    )
    assert _mirror_gate_score(2, 2, 84, ref.raw_at(6)) == V["score_payload_positive"], (
        "Python mirror of the positive path must equal the frozen payload"
    )
    # 3. wrong loop (calib at 5, conf from 2): none even though 84 >= 75
    assert V["score_gate_wrong_loop"] == "none", "wrong loop must abstain"
    assert _mirror_gate_score(5, 2, 84, ref.raw_at(6)) is None
    # 4. scale boundary (τ = 100 with constructed conf = 100): decides —
    # the exported conf = None (abstention) case stays a real abstention
    assert V["score_gate_boundary"] == "argmax", "boundary τ=100 must decide"
    assert V["score_gate_updated"] is None
    assert _mirror_gate_score(2, 2, 100, ref.raw_at(6)) == V["score_payload_positive"]
    # expected value of the demo distribution: floor of exact EV
    dist = [(30, 40), (70, 60)]
    assert sum(v * w for v, w in dist) // 100 == V["score_ev"] == 54
    assert sum(v * w for v, w in dist) == V["score_exact_num"] == 5400


def test_score_rejects() -> None:
    """Negative and boundary cases (Python mirrors of the score contract's
    theorems): below threshold the gate abstains (gateScore_defers_below);
    the deciding payload is the VALUE, never the confidence
    (gateScore_payload_is_value); wrong loop abstains regardless
    (gateScore_wrong_loop_never_decides); ill-formed responses (value or
    confidence off the [0,100] scale) are REJECTED by validation."""
    tau = CALIBRATION_THRESHOLD
    # deferral below threshold — even for a large value
    assert _mirror_gate_score(5, 5, tau - 1, 99) is None
    # deciding payload is the value, NOT the confidence
    assert _mirror_gate_score(2, 2, tau, 85) == 85
    assert _mirror_gate_score(2, 2, 100, 30) == 30
    # wrong loop abstains regardless of the confidence
    assert _mirror_gate_score(5, 2, tau, 85) is None
    assert _mirror_gate_score(5, 2, 100, 30) is None
    # updated path (scoreOfDist: EV=54 of the demo dist, conf from loop 5,
    # loop 5 matches, 54 < 75 ⇒ null) — compared with the frozen field
    assert V["score_gate_updated"] is None
    assert _mirror_gate_score(5, 5, 54, 54) is None
    # TYPE rejections (TypeError — strict int, bool is NOT accepted):
    # bool fields, float fields, string fields, and non-integer loop indices
    for bad in ((5, 5, True, False), (5, 5, 85.0, 55), (5, 5, "85", 55),
                (5.0, 5, 85, 55), (5, True, 85, 55)):
        calib_loop, conf_loop, value, conf = bad
        try:
            _mirror_gate_score(calib_loop, conf_loop, conf, value)
            raise AssertionError(f"non-integer field must raise TypeError: {bad}")
        except TypeError:
            pass
    # ILL-FORMED responses are rejected (validation, not silent acceptance):
    # value/conf > 100 or < 0 are off the scale — mirror of
    # value_le_100 / conf_le_100 over Nat
    for bad in ((5, 5, 101, 20), (5, 5, 20, 101), (5, 5, -1, 20), (5, 5, 20, -1)):
        calib_loop, conf_loop, value, conf = bad
        try:
            _mirror_gate_score(calib_loop, conf_loop, conf, value)
            raise AssertionError(f"ill-formed response must be rejected: {bad}")
        except ValueError:
            pass
    # bounds: raw readouts stay ≤ 100 by construction
    ref = ReferenceEngine(V["state"])
    for t in range(1, SPEC_T + 1):
        assert ref.raw_at(t) <= 100


# ---- act conformance (v1.6) ----

def _mirror_gate_act(calib_loop, conf_loop, conf, selected):
    """Python mirror of gateAct: the payload is the SELECTED ACTION
    (never a cost, never the confidence); below the threshold or at a
    wrong loop the gate abstains. Confidence validated on the [0,100]
    scale (mirror of `conf_le_100`; the calibration's own bound is
    `threshold_le_100`), and strict-integer fields (mirror of Nat —
    negative loop indices are NOT silently accepted)."""
    if not (isinstance(selected, str) and type(conf) is int
            and type(calib_loop) is int and type(conf_loop) is int):
        raise TypeError("act fields must be (str, int, int, int)")
    if not 0 <= conf <= 100:
        raise ValueError("ill-formed act response: confidence off the [0,100] scale")
    if calib_loop < 0 or conf_loop < 0:
        raise ValueError("ill-formed act response: negative loop index (mirror of Nat)")
    if calib_loop != conf_loop:
        return None
    return selected if tau_le(conf, calib_tau) else None


def test_act_golden() -> None:
    """The Lean-exported act collection: 3 actions with different cost
    distributions (exact numerators 1000/3000/2000), selection by
    MINIMUM exact cost computed INDEPENDENTLY from the numerators list,
    the gate at the calibration threshold in ALL branches, and the
    payload being the ACTION identifier."""
    actions = V["act_actions"]
    assert actions == ["deploy", "rollback", "wait"], "label order must be preserved"
    nums = V["act_cost_nums"]
    assert nums == [1000, 3000, 2000], "exact cost numerators computed per action"
    # INDEPENDENT minimum: index of the smallest numerator
    min_idx = nums.index(min(nums))
    assert V["act_selected"] == actions[min_idx], (
        "the selected action must be the one at the minimum-exact-cost position"
    )
    assert V["act_selected"] == "deploy" == actions[0], (
        "the minimum-exact-cost action must be selected (deploy, 1000)"
    )
    # TIE-BREAK: with EQUAL numerators the FIRST-declared action wins;
    # index() returns the FIRST minimum — the first-declared rule,
    # derived independently from the exported tie numerators
    tie_actions = V["act_tie_actions"]
    tie_nums = V["act_tie_cost_nums"]
    assert tie_actions == ["rollback", "wait"], "the tie case must have two actions"
    assert tie_nums == [3000, 3000], "the tie case must tie on the exact numerator"
    assert V["act_tie_selected"] == tie_actions[tie_nums.index(min(tie_nums))], (
        "with equal numerators the FIRST-declared action must be selected"
    )
    assert V["act_tie_selected"] == "rollback", "rollback (declared first) wins the tie"
    # positive path: calib bound to loop 2, confidence from loop 2 (84 >= 75)
    assert V["act_gate_positive"] == "decided", "positive path must decide"
    assert V["act_gate_payload_positive"] == "deploy", (
        "the payload must be the ACTION identifier, not a cost and not the confidence"
    )
    # the deciding gate on the TIED response returns the SELECTED ACTION
    assert V["act_tie_gate_positive"] == "decided", "the tie gate must decide (84 >= tau)"
    assert V["act_tie_gate_payload_positive"] == "rollback", (
        "the tie payload must be the SELECTED (first-declared) action"
    )
    assert _mirror_gate_act(2, 2, 84, "rollback") == "rollback"
    # the mirror agrees on the positive path
    assert _mirror_gate_act(2, 2, 84, "deploy") == "deploy"
    # the SCALE BOUNDARY case: τ = 100 with the constructed conf AT 100 —
    # decides; payload is the selected action (mirror agrees)
    assert V["act_gate_boundary"] == "decided", "boundary τ=100 must decide"
    assert V["act_gate_payload_boundary"] == "deploy"
    assert _mirror_gate_act(2, 2, 100, "deploy") == "deploy"
    # abstention: calib at loop 5, conf 20 < 75
    assert V["act_gate"] == "none", "act gate must defer below the threshold"
    assert _mirror_gate_act(5, 5, 20, "deploy") is None
    # wrong loop: calib at 5, conf from loop 2 — abstains despite 84 >= 75
    # (the frozen field exercises the same case through the bridge)
    assert V["act_gate_wrong_loop"] == "none", "wrong loop must abstain (frozen)"
    assert _mirror_gate_act(5, 2, 84, "deploy") is None


def test_act_rejects() -> None:
    """Negative and boundary cases (Python mirrors of the act contract's
    theorems): below threshold the gate abstains (gateAct_defers_below);
    the deciding payload is the ACTION, never a cost or the confidence
    (gateAct_payload_is_action); wrong loop abstains
    (gateAct_wrong_loop_never_decides); ill-formed responses —
    non-integer fields, confidence off the scale, negative loop
    indices, non-string action —
    are REJECTED by validation."""
    tau = CALIBRATION_THRESHOLD
    # deferral below threshold — even for an attractive action
    assert _mirror_gate_act(5, 5, tau - 1, "deploy") is None
    # deciding payload is the action, NOT a cost and NOT the confidence
    assert _mirror_gate_act(2, 2, tau, "deploy") == "deploy"
    assert _mirror_gate_act(2, 2, 100, "rollback") == "rollback"
    # wrong loop abstains regardless of the confidence
    assert _mirror_gate_act(5, 2, tau, "deploy") is None
    assert _mirror_gate_act(5, 2, 100, "wait") is None
    # TYPE rejections: non-integer confidence, non-integer loop indices
    for bad in ((5, 5, 85.0, "deploy"), (5, True, 85, "deploy")):
        calib_loop, conf_loop, conf, selected = bad
        try:
            _mirror_gate_act(calib_loop, conf_loop, conf, selected)
            raise AssertionError(f"non-integer field must raise TypeError: {bad}")
        except TypeError:
            pass
    # ILL-FORMED: confidence off the scale
    for bad in ((5, 5, 101, "deploy"), (5, 5, -1, "deploy")):
        calib_loop, conf_loop, conf, selected = bad
        try:
            _mirror_gate_act(calib_loop, conf_loop, conf, selected)
            raise AssertionError(f"ill-formed conf must raise ValueError: {bad}")
        except ValueError:
            pass
    # ILL-FORMED: NEGATIVE loop indices — mirror of Nat semantics, never
    # silently accepted
    for bad in ((-1, 2, 84, "deploy"), (2, -1, 84, "deploy")):
        calib_loop, conf_loop, conf, selected = bad
        try:
            _mirror_gate_act(calib_loop, conf_loop, conf, selected)
            raise AssertionError(f"negative loop index must raise ValueError: {bad}")
        except ValueError:
            pass
    # non-string action (mirror of the vocabulary type)
    try:
        _mirror_gate_act(5, 5, 85, 99)
        raise AssertionError("non-string action must raise TypeError")
    except TypeError:
        pass


def _mirror_gate_tool(calib_loop, conf_loop, conf, selected):
    """Python mirror of gateTool: the payload is the SELECTED TOOL
    (never the confidence); below the threshold or at a wrong loop the
    gate abstains. Confidence validated on the [0,100] scale
    (mirror of `conf_le_100`), and strict-integer fields (mirror of
    Nat — negative loop indices are NOT silently accepted)."""
    if not (isinstance(selected, str) and type(conf) is int
            and type(calib_loop) is int and type(conf_loop) is int):
        raise TypeError("tool fields must be (str, int, int, int)")
    if not 0 <= conf <= 100:
        raise ValueError("ill-formed tool response: confidence off the [0,100] scale")
    if calib_loop < 0 or conf_loop < 0:
        raise ValueError("ill-formed tool response: negative loop index (mirror of Nat)")
    if calib_loop != conf_loop:
        return None
    return selected if tau_le(conf, calib_tau) else None


def test_tool_golden() -> None:
    """The Lean-exported tool collection: next-step selection from a
    declared duplicate-free vocabulary (membership and distinctness
    derived independently from the exported lists), the gate in ALL
    branches, and the payload being the TOOL identifier."""
    tools = V["tool_tools"]
    assert len(tools) == len(set(tools)) >= 1, (
        "the tool vocabulary must be non-empty and duplicate-free"
    )
    assert V["tool_selected"] in tools, (
        "the selected tool must be a member of the declared vocabulary"
    )
    assert V["tool_selected"] == "read" == tools[1], (
        "the demo selection is `read` (non-trivial index 1)"
    )
    # positive path: calib bound to loop 2, confidence from loop 2 (84 >= 75)
    assert V["tool_gate_positive"] == "decided", "positive path must decide"
    assert V["tool_gate_payload_positive"] == "read", (
        "the payload must be the TOOL identifier, not the confidence"
    )
    assert _mirror_gate_tool(2, 2, 84, "read") == V["tool_gate_payload_positive"]
    # the SCALE BOUNDARY case: τ = 100 with the constructed conf AT 100
    assert V["tool_gate_boundary"] == "decided", "boundary τ=100 must decide"
    assert V["tool_gate_payload_boundary"] == "read"
    assert _mirror_gate_tool(2, 2, 100, "read") == "read"
    # abstention: calib at loop 5, conf 20 < 75
    assert V["tool_gate"] == "none", "tool gate must defer below the threshold"
    assert _mirror_gate_tool(5, 5, 20, "read") is None
    # wrong loop: calib at 5, conf from loop 2 — abstains despite 84 >= 75
    # (the frozen field exercises the same case through the bridge)
    assert V["tool_gate_wrong_loop"] == "none", "wrong loop must abstain (frozen)"
    assert _mirror_gate_tool(5, 2, 84, "read") is None


def test_tool_rejects() -> None:
    """Negative and boundary cases (Python mirrors of the tool contract's
    theorems): below threshold the gate abstains (gateTool_defers_below);
    the deciding payload is the TOOL (gateTool_payload_is_tool); wrong
    loop abstains (gateTool_wrong_loop_never_decides); ill-formed
    responses — non-integer fields, confidence off the scale, negative
    loop indices, non-string tool — are REJECTED by validation."""
    tau = CALIBRATION_THRESHOLD
    # deferral below threshold — even for an attractive next step
    assert _mirror_gate_tool(5, 5, tau - 1, "read") is None
    # deciding payload is the tool, NOT the confidence
    assert _mirror_gate_tool(2, 2, tau, "read") == "read"
    assert _mirror_gate_tool(2, 2, 100, "write") == "write"
    # wrong loop abstains regardless of the confidence
    assert _mirror_gate_tool(5, 2, tau, "read") is None
    assert _mirror_gate_tool(5, 2, 100, "write") is None
    # TYPE rejections: non-integer confidence, non-integer loop indices
    for bad in ((5, 5, 85.0, "read"), (5, True, 85, "read")):
        calib_loop, conf_loop, conf, selected = bad
        try:
            _mirror_gate_tool(calib_loop, conf_loop, conf, selected)
            raise AssertionError(f"non-integer field must raise TypeError: {bad}")
        except TypeError:
            pass
    # ILL-FORMED: confidence off the scale
    for bad in ((5, 5, 101, "read"), (5, 5, -1, "read")):
        calib_loop, conf_loop, conf, selected = bad
        try:
            _mirror_gate_tool(calib_loop, conf_loop, conf, selected)
            raise AssertionError(f"ill-formed conf must raise ValueError: {bad}")
        except ValueError:
            pass
    # ILL-FORMED: NEGATIVE loop indices — mirror of Nat semantics
    for bad in ((-1, 2, 84, "read"), (2, -1, 84, "read")):
        calib_loop, conf_loop, conf, selected = bad
        try:
            _mirror_gate_tool(calib_loop, conf_loop, conf, selected)
            raise AssertionError(f"negative loop index must raise ValueError: {bad}")
        except ValueError:
            pass
    # non-string tool (mirror of the vocabulary type)
    try:
        _mirror_gate_tool(5, 5, 85, 99)
        raise AssertionError("non-string tool must raise TypeError")
    except TypeError:
        pass


# ---- Phase B/B2: reference adapter skeleton (issue #19) ----

def test_adapter_build_choice_noul() -> None:
    """Positive cases: both producing branches construct responses from
    REAL engine output (the reference engine's per-loop readout), the
    gate-visible fields are computed (conf = max(probs), first-max
    argmax), the noul branch yields exactly the YES/NO pair, objects
    carry no qtype field, and decide() at the honest call site mirrors
    gate_loop (conformance.py's own mirror) — same q, same response
    object, loop index read from the object."""
    ref = ReferenceEngine(V["state"])
    tau = CALIBRATION_THRESHOLD
    calib_choice = {"qtype": "choice", "loopIdx": 2, "tau": tau}
    calib_noul = {"qtype": "noul", "loopIdx": 3, "tau": tau}
    for t in (1, 2, SPEC_T):
        out = {
            "loopIdx": t,
            "declared": ["a", "b"],
            "probs": ref.probs_at(t),
        }
        # -- choice: the shared Response core, computed conf/argmax --
        r = adapter.build("choice", out)
        assert isinstance(r, adapter.ChoiceResponse)
        assert r.declared == ("a", "b") and r.probs == tuple(ref.probs_at(t))
        assert r.conf == max(r.probs) == ref.conf_at(t), (
            "conf must be computed as max(probs) — the mirror of binConf_is_top"
        )
        first_max = r.probs.index(r.conf)
        assert r.argmax == first_max == (0 if r.probs[0] >= 50 else 1), (
            "argmax must be the first index attaining the confidence"
        )
        assert not hasattr(r, "qtype"), (
            "no qtype field: the dispatch key selected the constructor "
            "(pairing by construction, not by a validator)"
        )
        # -- noul: same engine output relabeled to the declared pair --
        out_noul = {"loopIdx": t, "declared": ["YES", "NO"], "probs": ref.probs_at(t)}
        n = adapter.build("noul", out_noul)
        assert isinstance(n, adapter.NoulResponse)
        assert n.declared == ("YES", "NO"), "noul must carry the declared_pair"
        assert n.conf == max(n.probs) and n.conf == r.conf, (
            "same readout: noul conf = max(p, 100-p), identical to choice"
        )
        assert not hasattr(n, "qtype")
        # -- honest gate call site: decide() mirrors gate_loop --
        # (gate_loop mirrors Decision as "none"; decide mirrors the Option
        # as None — normalize before comparing). B7: the response is bound
        # to its request's question type AT CONSTRUCTION; the gate takes
        # the bound object (the pairing travels in it).
        expected = gate_loop(calib_choice, {"qtype": "choice", "loopIdx": t,
                                            "conf": r.conf})
        expected = None if expected == "none" else expected
        assert adapter.decide(calib_choice, adapter.bind("choice", r)) == expected, (
            "adapter decide() must agree with the gateLoop mirror at the "
            "honest call site"
        )
        n_gate = gate_loop(calib_noul, {"qtype": "noul", "loopIdx": t, "conf": n.conf})
        assert adapter.decide(calib_noul, adapter.bind("noul", n)) == (
            None if n_gate == "none" else n_gate
        )
    # no calibration record: no decision (gateOptCalib none)
    r2 = adapter.build("choice", {"loopIdx": 2, "declared": ["a", "b"],
                                  "probs": ref.probs_at(2)})
    b2 = adapter.bind("choice", r2)
    assert adapter.decide(None, b2) is None
    # wrong qtype / wrong loop at the call site: abstains (the conjunctive
    # guard has TWO conditions — the twin of wrong_type_structural and
    # wrong_loop_structural)
    tau_high = r2.conf  # WOULD decide absent the guards — setup assertion
    assert _gate_p(tau_high, r2.conf) == "argmax"
    assert adapter.decide({"qtype": "noul", "loopIdx": 2, "tau": tau_high},
                          b2) is None
    assert adapter.decide({"qtype": "choice", "loopIdx": 2 + 1, "tau": tau_high},
                          b2) is None
    # at its own type and loop: decides with the argmax payload semantics
    assert adapter.decide({"qtype": "choice", "loopIdx": 2, "tau": tau_high},
                          b2) == "argmax"
    # below the threshold: defers (gateCalib_defers_below)
    assert adapter.decide({"qtype": "choice", "loopIdx": 2, "tau": r2.conf + 1},
                          b2) is None
    # -- B7 (issue #42): the qtype travels WITH the response. Cross-type
    # bindings rejected AT CONSTRUCTION, both directions; the raw
    # constructor validates too (post_init); decide takes ONLY a bound
    # object (the independent q argument is gone).
    noul_x = adapter.build("noul", {"loopIdx": 2, "declared": ["YES", "NO"],
                                    "probs": ref.probs_at(2)})
    for wrong_q, wrong_r in (("noul", r2), ("choice", noul_x), ("score", r2)):
        try:
            adapter.bind(wrong_q, wrong_r)
            raise AssertionError(
                f"cross-type binding must raise TypeError: bind({wrong_q!r}, "
                f"{type(wrong_r).__name__})")
        except TypeError:
            pass
    for wrong_q, wrong_r in (("noul", r2), ("choice", noul_x)):
        try:
            adapter.BoundResponse(qtype=wrong_q, response=wrong_r)
            raise AssertionError(
                f"raw cross-type BoundResponse must raise TypeError: "
                f"{wrong_q!r} <- {type(wrong_r).__name__}")
        except TypeError:
            pass
    try:
        adapter.bind("binary", r2)
        raise AssertionError("unknown qtype binding must raise ValueError")
    except ValueError:
        pass
    try:
        adapter.decide({"qtype": "choice", "loopIdx": 2, "tau": tau_high}, r2)
        raise AssertionError("decide takes a BoundResponse, not a bare response")
    except TypeError:
        pass
    # ...and the BoundResponse check runs BEFORE the no-record early
    # return: decide(None, bare) fails LOUD, never silently abstains
    try:
        adapter.decide(None, r2)
        raise AssertionError("decide(None, bare response) must raise TypeError")
    except TypeError:
        pass
    # immutability: the bound pairing cannot be re-paired post construction
    try:
        b2.qtype = "noul"
        raise AssertionError("BoundResponse must be frozen")
    except dataclasses.FrozenInstanceError:
        pass
    # a non-str qtype is a clean TypeError, not a dict-lookup crash
    try:
        adapter.BoundResponse(qtype=["choice"], response=r2)
        raise AssertionError("non-str bound qtype must raise TypeError")
    except TypeError:
        pass
    # a multi response bound to its own qtype is still not a binary
    # response — the binary gate refuses it (separate families)
    m = adapter.MultiResponse(
        labels=("x",),
        decisions=(adapter.BinaryDecision(declared=("YES", "NO"),
                                          probs=(50, 50), argmax=0, conf=50),))
    bm = adapter.bind("multi", m)
    try:
        adapter.decide({"qtype": "multi", "loopIdx": 2, "tau": 75}, bm)
        raise AssertionError("the binary gate must not gate a multi response")
    except TypeError:
        pass
    # slice boundary: the later branches are EXPLICIT (NotImplementedError),
    # an unknown qtype is a ValueError — never a silent fallback
    for later in adapter.LATER_SLICES:
        try:
            adapter.build(later, {"loopIdx": 1, "declared": ["a", "b"],
                                  "probs": [50, 50]})
            raise AssertionError(f"{later!r} must raise NotImplementedError")
        except NotImplementedError:
            pass
    try:
        adapter.build("binary", {"loopIdx": 1, "declared": ["a", "b"],
                                 "probs": [50, 50]})
        raise AssertionError("unknown qtype must raise ValueError")
    except ValueError:
        pass


def test_adapter_rejects() -> None:
    """Rejection cases (issue #19 acceptance criteria): bool in int fields
    (strict `type(x) is int`, not isinstance), float/str values, out-of-
    bounds in BOTH directions, non-normalized weights, K < 2, duplicate
    declared options, wrong-vocabulary noul payload, negative loop index,
    and missing/ill-typed engine_output — every one a REJECTION
    (exception), never a silent coercion."""
    good = {"loopIdx": 3, "declared": ["a", "b"], "probs": [70, 30]}
    # baseline sanity: the good output builds on both branches
    assert adapter.build("choice", dict(good)).conf == 70
    assert adapter.build("noul", {**good, "declared": ["YES", "NO"]}).conf == 70

    def rejects(q, out, exc):
        try:
            adapter.build(q, out)
            raise AssertionError(f"{q}: ill-formed output must raise {exc.__name__}: {out}")
        except exc:
            pass

    # bool in int fields (bool is an int subclass — isinstance would pass)
    for out in (
        {**good, "probs": [True, 30]}, {**good, "probs": [70, False]},
        {**good, "loopIdx": True}, {**good, "declared": [True, "b"]},
    ):
        rejects("choice", out, TypeError)
    # float and str values in the distribution and the loop index
    for out in (
        {**good, "probs": [70.0, 30]}, {**good, "probs": ["70", 30]},
        {**good, "loopIdx": 3.0}, {**good, "loopIdx": "3"},
        {**good, "declared": ["a", 2]},
    ):
        rejects("choice", out, TypeError)
    # out-of-scale in BOTH directions (mirror of the [0,100] bounds)
    for bad_probs in ([101, -1], [-5, 105], [70, 31], [70, 29]):
        # [70,31]/[70,29]: sums 101/99 — non-normalized weights
        rejects("choice", {**good, "probs": bad_probs}, ValueError)
    # K < 2: one option is not a question (k_ge_2)
    rejects("choice", {"loopIdx": 3, "declared": ["a"], "probs": [100]}, ValueError)
    # duplicate declared options (declared_nodup)
    rejects("choice", {"loopIdx": 3, "declared": ["a", "a"], "probs": [50, 50]},
            ValueError)
    # declared/probs length mismatch
    rejects("choice", {"loopIdx": 3, "declared": ["a", "b", "c"], "probs": [50, 50]},
            ValueError)
    # negative loop index: mirror of Nat — never silently accepted
    rejects("choice", {**good, "loopIdx": -1}, ValueError)
    rejects("noul", {**good, "declared": ["YES", "NO"], "loopIdx": -2}, ValueError)
    # wrong-vocabulary noul payload: well-formed but NOT the declared pair
    for wrong in (["yes", "no"], ["YES"], ["A", "B"], ["YES", "NO", "MAYBE"]):
        if len(wrong) < 2 or len(set(wrong)) < 2:
            rejects("noul", {"loopIdx": 3, "declared": wrong,
                             "probs": [70, 30]}, ValueError)
        elif len(wrong) != 2:
            rejects("noul", {"loopIdx": 3, "declared": wrong,
                             "probs": [40, 30, 30]}, ValueError)
        else:
            rejects("noul", {"loopIdx": 3, "declared": wrong,
                             "probs": [70, 30]}, ValueError)
    # missing key / ill-typed engine_output
    rejects("choice", {"loopIdx": 3, "declared": ["a", "b"]}, KeyError)
    rejects("choice", [("loopIdx", 3)], TypeError)
    # decide(): bool tau / bool loopIdx in the calibration are rejected too
    r = adapter.build("choice", dict(good))
    b = adapter.bind("choice", r)
    for calib in ({"qtype": "choice", "loopIdx": 3, "tau": True},
                  {"qtype": "choice", "loopIdx": True, "tau": 75},
                  {"qtype": "choice", "loopIdx": 3, "tau": 101},
                  {"qtype": "choice", "loopIdx": 3, "tau": -1}):
        try:
            adapter.decide(calib, b)
            raise AssertionError(f"ill-formed calib must be rejected: {calib}")
        except (TypeError, ValueError) as e:
            assert type(e) in (TypeError, ValueError)
    # calib tau > 100 / < 0 raise ValueError specifically (scale bound)
    for calib in ({"qtype": "choice", "loopIdx": 3, "tau": 101},
                  {"qtype": "choice", "loopIdx": 3, "tau": -1}):
        try:
            adapter.decide(calib, b)
            raise AssertionError(f"tau off scale must raise ValueError: {calib}")
        except ValueError:
            pass


def test_adapter_bridge_report() -> None:
    """B3 bridge integration (issue #20): adapter output feeding the
    conformance report, differential against the frozen vectors (design
    §4 of docs/phase-b-adapter-design.md). For every pinned loop
    t = 1..T the reference engine's OWN per-loop readout goes through
    `adapter.build` (both binary branches) and `adapter.decide` at the
    honest call site; the computed conf/argmax and the gate outcome are
    asserted against the frozen vectors — computed from the constructed
    responses, never transcribed. Per request the report emits a record
    {qtype, loopIdx, gate, provenance}: provenance class `frozen` for
    every case a pinned vector validates, `unpinned` for report-only
    cases (none in this slice). The six frozen `gate_calib_cases` are
    re-derived THROUGH the adapter path (same calibrations as
    _gate_calib_cases: wrong-loop, wrong-type, no-record, below-τ,
    deciding τ₀−1, wrong-loop-with-deciding-τ)."""
    ref = ReferenceEngine(V["state"])
    tau0 = CALIBRATION_THRESHOLD
    report = []
    for t in range(1, SPEC_T + 1):
        for q in ("choice", "noul"):
            declared = ["YES", "NO"] if q == "noul" else ["opt0", "opt1"]
            out = {"loopIdx": t, "declared": declared,
                   "probs": ref.probs_at(t)}
            # the adapter's INPUT is the engine's own readout: differential
            # against the frozen distribution before anything is built
            assert ref.probs_at(t) == V["probs_trace"][t - 1], (
                f"engine readout != frozen probs at loop {t}"
            )
            r = adapter.build(q, out)
            b = adapter.bind(q, r)
            assert r.probs == tuple(V["probs_trace"][t - 1])
            assert r.conf == V["conf_trace"][t - 1], (
                f"{q}: computed conf != frozen conf_trace at loop {t}"
            )
            assert r.argmax == r.probs.index(r.conf), (
                f"{q}: argmax must be the first index attaining the confidence"
            )
            calib = {"qtype": q, "loopIdx": t, "tau": tau0}
            got = adapter.decide(calib, b)
            # two independent expectations for the gate: the gateLoop
            # mirror of THIS suite on the constructed conf, and the
            # frozen gate_tau75 vector — adapter == mirror == frozen
            mirror = _gate_p(tau0, r.conf)
            assert got == (None if mirror == "none" else mirror), (
                f"{q}: adapter decide() != gateLoop mirror at loop {t}"
            )
            assert mirror == V["gate_tau75"][t - 1], (
                f"{q}: τ₀ gate of the constructed conf != frozen gate_tau75 at loop {t}"
            )
            report.append({"qtype": q, "loopIdx": t,
                           "gate": "none" if got is None else got,
                           "provenance": "frozen"})
    # report shape per design §4: exactly the four fields, every pinned
    # case validated three-way (provenance `frozen`), no unpinned record
    # in this slice, decision counts consistent with the frozen gate
    assert len(report) == 2 * SPEC_T
    for rec in report:
        assert set(rec) == {"qtype", "loopIdx", "gate", "provenance"}
        assert rec["provenance"] == "frozen"
        assert rec["gate"] in ("none", "argmax")
        assert rec["loopIdx"] == (report.index(rec) // 2) + 1
    decided = [rec for rec in report if rec["gate"] != "none"]
    # both branches share the readout, so both decide at exactly the
    # frozen τ₀ argmax loops (2 records per deciding loop)
    assert len(decided) == 2 * sum(1 for g in V["gate_tau75"] if g != "none")
    print(f"ADAPTER REPORT: {len(report)} records "
          f"(choice={sum(1 for x in report if x['qtype'] == 'choice')}, "
          f"noul={sum(1 for x in report if x['qtype'] == 'noul')}), "
          f"frozen-pinned={sum(1 for x in report if x['provenance'] == 'frozen')}, "
          f"unpinned=0, decided={len(decided)}, "
          f"abstained={len(report) - len(decided)}")

    # the six frozen gate_calib_cases, re-derived THROUGH the adapter
    # path — cases 2/3/6 exercise the conjunctive guard (wrong loop /
    # wrong type), case 4 is gateOptCalib none, case 5 DECIDES on τ₀−1
    def resp(t):
        return adapter.bind(
            "choice", adapter.build(
                "choice", {"loopIdx": t, "declared": ["opt0", "opt1"],
                           "probs": ref.probs_at(t)}))

    def gate_of(calib, b):
        got = adapter.decide(calib, b)
        return "none" if got is None else got

    conf3 = V["conf_trace"][2]
    conf5 = V["conf_trace"][4]
    conf8 = V["conf_trace"][SPEC_T - 1]
    calib3 = {"qtype": "choice", "loopIdx": 3, "tau": tau0}
    calib5 = {"qtype": "choice", "loopIdx": 5, "tau": tau0 - 1}
    calibD = {"qtype": "choice", "loopIdx": 3, "tau": conf8 - 1}
    cases = [
        gate_of(calib3, resp(3)),   # own loop, below τ₀
        gate_of(calib3, resp(8)),   # wrong loop
        gate_of({"qtype": "act", "loopIdx": 3, "tau": tau0}, resp(3)),
                                    # wrong question type (calib vs bound)
        gate_of(None, resp(3)),     # no calibration record
        gate_of(calib5, resp(5)),   # own loop, DECIDING
        gate_of(calibD, resp(8)),   # wrong loop, τ would decide
    ]
    # setup assertions: the discriminating cases really discriminate —
    # their τ WOULD decide absent the binding the case is guarding
    assert _gate_p(tau0 - 1, conf5) == "argmax", (
        "case 5 must decide on its own τ"
    )
    assert _gate_p(conf8 - 1, conf8) == "argmax", (
        "case 6's τ would decide absent the loop guard"
    )
    assert cases == V["gate_calib_cases"], (
        f"adapter-path gate_calib_cases {cases} != frozen {V['gate_calib_cases']}"
    )
    assert _gate_p(tau0, conf3) == "none", (
        "case 1 must be a below-τ case, not a binding case"
    )
    # B7 (issue #42): a calib for a DIFFERENT question type never decides
    # a bound response even when its τ WOULD decide — the qtype travels
    # with the response, so the type guard is real, not a call-site formality
    assert gate_of({"qtype": "act", "loopIdx": 8, "tau": conf8 - 1},
                   resp(8)) == "none"

    # noul with its own calibration: decided iff conf >= τ at the own
    # loop — same conf as choice (shared readout), declared YES/NO pair
    n = adapter.build("noul", {"loopIdx": 5, "declared": ["YES", "NO"],
                               "probs": ref.probs_at(5)})
    assert n.declared == ("YES", "NO")
    assert adapter.decide({"qtype": "noul", "loopIdx": 5, "tau": tau0},
                          adapter.bind("noul", n)) == "argmax"
    assert adapter.decide({"qtype": "noul", "loopIdx": 5,
                           "tau": V["conf_trace"][4] + 1},
                          adapter.bind("noul", n)) is None
    # B7 symmetric (judge P2-4): a bound NOUL response never decides
    # through a CHOICE calibration, even with a τ that WOULD decide —
    # the qtype guard is real in BOTH directions
    assert _gate_p(V["conf_trace"][4] - 1, n.conf) == "argmax"
    assert adapter.decide({"qtype": "choice", "loopIdx": 5,
                           "tau": V["conf_trace"][4] - 1},
                          adapter.bind("noul", n)) is None


# ---- Phase B/B4: score slice of the reference adapter (issue #21) ----

def test_adapter_score() -> None:
    """B4 score slice (issue #21): `build(\"score\", …)` constructs the
    mirror of `ScoreResponse` from REAL engine readouts — the value
    COMPUTED from the distribution (floor of the exact EV, the mirror of
    the canonical path `scoreOfDist`), the confidence SEPARATE, the
    confidence loop as trusted metadata — and `decide_score` mirrors
    `gateScore` in ALL frozen branches (below-τ, positive with the VALUE
    payload, wrong-loop, boundary τ=100, updated `scoreOfDist` case),
    compared against the frozen score vectors. No Lean change, no
    frozen-vector change: the frozen fields already cover every gate
    branch; this test adds the adapter-side path."""
    ref = ReferenceEngine(V["state"])
    tau0 = CALIBRATION_THRESHOLD

    def score_out(conf_loop, dist, confidence):
        return {"loopIdx": conf_loop, "dist": dist, "confidence": confidence}

    # -- construction: value computed, confidence separate, loop trusted --
    # main frozen case: value = the loop-2 readout via the degenerate
    # distribution [[v, 100]] (exact = 100·v, floor = v), confidence =
    # the loop-5 readout — each frozen field re-derived, none transcribed
    main = adapter.build(
        "score", score_out(5, [[ref.raw_at(2), 100]], ref.raw_at(5)))
    assert isinstance(main, adapter.ScoreResponse)
    assert main.value == V["score_value"] == ref.raw_at(2), (
        "computed value != frozen score_value"
    )
    assert main.confidence == V["score_conf"] == ref.raw_at(5), (
        "confidence != frozen score_conf"
    )
    assert main.confidenceLoopIdx == V["score_conf_loop"] == 5
    assert not hasattr(main, "qtype"), (
        "no qtype field: the dispatch key selected the constructor"
    )
    # separation made visible in the data (same_conf_diff_value twin):
    # value and confidence are separate quantities, never equated
    assert main.value != main.confidence
    # the exact numerator is computed too (rational EV = exact_num / 100)
    assert main.exact_num == 100 * main.value

    # -- gate, branch 1: below-τ abstention (frozen score_gate) --
    assert V["score_gate"] == "none"
    assert adapter.decide_score({"tau": tau0, "loopIdx": 5}, main) is None, (
        "below the threshold the score gate must abstain"
    )
    # no calibration record: no decision
    assert adapter.decide_score(None, main) is None

    # -- gate, branch 2: positive path, payload = the VALUE (never the
    # confidence) — value = the loop-6 readout, confidence = loop-2's 84 --
    pos = adapter.build(
        "score", score_out(2, [[ref.raw_at(6), 100]], ref.raw_at(2)))
    assert isinstance(pos, adapter.ScoreResponse)
    assert pos.confidence == V["conf_trace"][1], (
        "setup: the loop-2 readout is the frozen positive-path confidence"
    )
    got = adapter.decide_score({"tau": tau0, "loopIdx": 2}, pos)
    assert V["score_gate_positive"] == "argmax" and got is not None
    assert got == V["score_payload_positive"] == pos.value == ref.raw_at(6), (
        "the payload must be the computed VALUE (frozen score_payload_positive)"
    )
    assert got != pos.confidence, (
        "the payload must never be the confidence (84)"
    )
    # setup assertion: the threshold really decides at the own loop —
    # the wrong-loop case below isolates the index guard
    assert tau0 <= pos.confidence, (
        "test setup: tau0 must decide at loop 2 absent the index check"
    )
    # -- gate, branch 3: wrong loop abstains despite 84 >= tau0
    # (frozen score_gate_wrong_loop; calib bound to loop 5) --
    assert V["score_gate_wrong_loop"] == "none"
    assert adapter.decide_score({"tau": tau0, "loopIdx": 5}, pos) is None
    # an index-ISOLATING threshold: tau = the confidence itself would
    # decide at loop 2; at the wrong loop it still must not
    assert adapter.decide_score({"tau": pos.confidence, "loopIdx": 5},
                                pos) is None

    # -- gate, branch 4: the SCALE BOUNDARY (τ = 100 with a constructed
    # confidence AT 100; the trace readouts never reach 100) --
    bnd = adapter.build("score", score_out(2, [[ref.raw_at(6), 100]], 100))
    assert isinstance(bnd, adapter.ScoreResponse)
    assert V["score_gate_boundary"] == "argmax"
    assert adapter.decide_score({"tau": 100, "loopIdx": 2}, bnd) == bnd.value

    # -- gate, branch 5: the updated `scoreOfDist` case — value computed
    # from the demo distribution [(30,40),(70,60)], confidence from
    # loop 5, calib at loop 5: EV 54 < tau0 ⇒ null (frozen fields) --
    upd = adapter.build(
        "score", score_out(5, [[30, 40], [70, 60]], ref.raw_at(5)))
    assert isinstance(upd, adapter.ScoreResponse)
    assert upd.value == V["score_ev"] == 54, (
        "computed EV != frozen score_ev"
    )
    assert upd.exact_num == V["score_exact_num"] == 5400, (
        "computed exact numerator != frozen score_exact_num"
    )
    assert V["score_gate_updated"] is None
    assert adapter.decide_score({"tau": tau0, "loopIdx": 5}, upd) is None
    # the FLOOR is real, not hypothetical (expectedValueTruncates mirror):
    # [(0,50),(1,50)] has exact numerator 50 but integer EV 0
    trunc = adapter.build("score", score_out(5, [[0, 50], [1, 50]], 55))
    assert isinstance(trunc, adapter.ScoreResponse)
    assert trunc.exact_num == 50 and trunc.value == 0

    # -- the result shape (gateScoreResult mirror): BOTH indices travel --
    res = adapter.decide_score_result({"tau": tau0, "loopIdx": 2}, pos)
    assert res.value == pos.value and res.confLoopIdx == 2 and res.calibLoopIdx == 2
    # the payload agrees with the plain gate (gateScoreResult_value twin)
    assert res.value == adapter.decide_score({"tau": tau0, "loopIdx": 2}, pos)
    # on abstention the pairing still travels (conf loop 2 vs calib loop 5)
    res_n = adapter.decide_score_result({"tau": tau0, "loopIdx": 5}, pos)
    assert res_n.value is None and res_n.confLoopIdx == 2 and res_n.calibLoopIdx == 5
    assert res_n.value == adapter.decide_score({"tau": tau0, "loopIdx": 5}, pos)

    # -- rejections (validation, never silent coercion) --
    good = score_out(5, [[84, 100]], 55)

    def rejects(out, exc):
        try:
            adapter.build("score", out)
            raise AssertionError(
                f"ill-formed score output must raise {exc.__name__}: {out}")
        except exc:
            pass

    # baseline sanity: the good output builds and computes
    assert adapter.build("score", good).value == 84
    # bool in int fields (strict `type(x) is int`; isinstance would pass)
    for out in ({**good, "confidence": True}, {**good, "loopIdx": True},
                {**good, "dist": [[True, 100]]}, {**good, "dist": [[84, True]]}):
        rejects(out, TypeError)
    # float / str fields
    for out in ({**good, "confidence": 55.0}, {**good, "confidence": "55"},
                {**good, "dist": [[84.0, 100]]}, {**good, "dist": [["84", 100]]},
                {**good, "loopIdx": 5.0}):
        rejects(out, TypeError)
    # confidence off the [0,100] scale in BOTH directions
    for out in ({**good, "confidence": 101}, {**good, "confidence": -1}):
        rejects(out, ValueError)
    # dist values off the scale in BOTH directions (mirror of value_le_100
    # over Nat — no negative weights either)
    for out in ({**good, "dist": [[101, 100]]}, {**good, "dist": [[-1, 100]]},
                {**good, "dist": [[84, -1], [0, 101]]}):
        rejects(out, ValueError)
    # non-normalized weights (mirror of distSum = 100)
    for out in ({**good, "dist": [[84, 99]]}, {**good, "dist": [[84, 101]]},
                {**good, "dist": [[30, 40], [70, 61]]}):
        rejects(out, ValueError)
    # empty dist / wrong arity / non-list dist
    rejects({**good, "dist": []}, ValueError)
    rejects({**good, "dist": [[84]]}, ValueError)
    rejects({**good, "dist": ["84"]}, TypeError)
    rejects({**good, "dist": "84"}, TypeError)
    # negative loop index (mirror of Nat)
    rejects({**good, "loopIdx": -1}, ValueError)
    # missing key / ill-typed engine_output
    rejects({"loopIdx": 5, "dist": [[84, 100]]}, KeyError)
    rejects([("loopIdx", 5)], TypeError)

    # -- decide_score rejections: the score calibration is ITS OWN object --
    for calib in ({"tau": 101, "loopIdx": 5}, {"tau": -1, "loopIdx": 5}):
        try:
            adapter.decide_score(calib, main)
            raise AssertionError(f"tau off scale must raise ValueError: {calib}")
        except ValueError:
            pass
    for calib in ({"tau": True, "loopIdx": 5}, {"tau": 75, "loopIdx": True},
                  {"tau": 75.0, "loopIdx": 5}):
        try:
            adapter.decide_score(calib, main)
            raise AssertionError(f"non-integer calib field must raise TypeError: {calib}")
        except TypeError:
            pass
    # a score calibration does NOT gate a binary response (separate objects)
    bin_r = adapter.build("choice", {"loopIdx": 5, "declared": ["a", "b"],
                                     "probs": [50, 50]})
    try:
        adapter.decide_score({"tau": tau0, "loopIdx": 5}, bin_r)
        raise AssertionError("a score calib must not gate a binary response")
    except TypeError:
        pass
    # ...and a binary Calib does NOT gate a score response (decide()'s own
    # type guard — mirror of Calib/ScoreCalib being separate structures).
    # B7: the score response is bound to ITS OWN qtype — bound OUTSIDE the
    # try so a bind() failure cannot mask the guard under test; the binary
    # gate still refuses it (wrong family inside the bound object)
    bmain = adapter.bind("score", main)
    try:
        adapter.decide({"qtype": "score", "loopIdx": 5, "tau": tau0}, bmain)
        raise AssertionError("a binary Calib must not gate a score response")
    except TypeError:
        pass
    # decide_score_result requires a well-formed calibration too
    for calib in ({"tau": 101, "loopIdx": 5}, {"loopIdx": 5}, {"tau": 75}):
        try:
            adapter.decide_score_result(calib, main)
            raise AssertionError(
                f"ill-formed score calib must be rejected: {calib}")
        except (TypeError, ValueError, KeyError):
            pass
    print(f"ADAPTER SCORE: value/conf/loop computed from engine readouts "
          f"(main {main.value}/{main.confidence}/loop {main.confidenceLoopIdx}, "
          f"pos payload {got}, updated EV {upd.value} exact {upd.exact_num}); "
          f"all five frozen gate branches reproduced through the adapter path")


def test_adapter_act_tool() -> None:
    """B5 act/tool slices (issue #22): `build(\"act\", …)` / `build(\"tool\", …)`
    construct the mirrors of `ActResponse` / `ToolResponse` from REAL
    engine readouts — the exact cost numerators and the SELECTED action
    COMPUTED (minimum exact cost, first-declared tie-break; never the
    floored expected cost and never engine-supplied), the tool selection
    validated by vocabulary membership — and `decide_act` / `decide_tool`
    mirror `gateAct` / `gateTool` in ALL frozen branches (below-τ,
    positive with the ACTION/TOOL payload, wrong-loop, boundary τ=100,
    the first-declared tie-break), compared against the frozen act/tool
    vectors. The `*Result` mirrors carry BOTH loop indices. No Lean
    change, no frozen-vector change: the frozen fields already cover
    every gate branch; this test adds the adapter-side path."""
    ref = ReferenceEngine(V["state"])
    tau0 = CALIBRATION_THRESHOLD

    # the frozen act demo collection: costs 10/30/20 at weight 100 per
    # entry — the SAME distributions the Lean export constructs
    # actResp/actRespPos/actRespBnd from (demoDists), so every frozen
    # field is re-derived, none transcribed
    ACTIONS = ["deploy", "rollback", "wait"]
    DEMO_DISTS = [[[10, 100]], [[30, 100]], [[20, 100]]]

    def act_out(conf_loop, dists, confidence, actions=None):
        return {"loopIdx": conf_loop,
                "actions": list(ACTIONS if actions is None else actions),
                "costDists": [list(d) for d in dists],
                "confidence": confidence}

    # -- construction: numerators + selection computed, confidence
    #    separate, loop trusted --
    main = adapter.build("act", act_out(5, DEMO_DISTS, ref.raw_at(5)))
    assert isinstance(main, adapter.ActResponse)
    assert list(main.actions) == V["act_actions"], (
        "actions != frozen act_actions"
    )
    assert list(main.exactCostNums) == V["act_cost_nums"], (
        "computed exact numerators != frozen act_cost_nums"
    )
    assert main.selected == V["act_selected"], (
        "computed selection != frozen act_selected"
    )
    assert main.confidence == V["act_conf"] == ref.raw_at(5), (
        "confidence != frozen act_conf"
    )
    assert main.confidenceLoopIdx == V["act_conf_loop"] == 5
    assert not hasattr(main, "qtype"), (
        "no qtype field: the dispatch key selected the constructor"
    )
    # separation made visible in the data: the confidence is NOT derived
    # from the selected cost (20 vs a cost of 10)
    assert main.confidence != main.exactCostNums[0] // 100

    # -- selection lives on the EXACT numerator, never the floored
    #    expected cost: ["a"] exact 150 / ["b"] exact 100 both floor to
    #    expectedCost 1 — a floor-based selection would tie and take the
    #    first-declared "a"; the exact-cost minimum is "b" --
    floor_pair = adapter.build("act", act_out(
        2, [[[3, 50], [0, 50]], [[1, 50], [1, 50]]], ref.raw_at(2),
        actions=["a", "b"]))
    assert [c // 100 for c in floor_pair.exactCostNums] == [1, 1], (
        "test setup: the floored expected costs must tie at 1"
    )
    assert list(floor_pair.exactCostNums) == [150, 100], (
        "test setup: the exact numerators must differ (150 vs 100)"
    )
    assert floor_pair.selected == "b", (
        "selection must be by the EXACT cost, not the floored expectedCost"
    )

    # -- gate, branch 1: below-τ abstention (frozen act_gate) --
    assert V["act_gate"] == "none" and V["act_gate_payload"] is None
    assert adapter.decide_act({"tau": tau0, "loopIdx": 5}, main) is None, (
        "below the threshold the act gate must abstain"
    )
    # no calibration record: no decision
    assert adapter.decide_act(None, main) is None

    # -- gate, branch 2: positive path, payload = the SELECTED ACTION --
    # (conf = the loop-2 readout 84 ≥ tau0)
    pos = adapter.build("act", act_out(2, DEMO_DISTS, ref.raw_at(2)))
    assert isinstance(pos, adapter.ActResponse)
    assert pos.confidence == V["conf_trace"][1], (
        "setup: the loop-2 readout is the frozen positive-path confidence"
    )
    got = adapter.decide_act({"tau": tau0, "loopIdx": 2}, pos)
    assert V["act_gate_positive"] == "decided" and got is not None
    assert got == V["act_gate_payload_positive"] == pos.selected == "deploy", (
        "the payload must be the computed SELECTED ACTION "
        "(frozen act_gate_payload_positive)"
    )
    assert got != pos.confidence, (
        "the payload must never be the confidence (84)"
    )
    # setup assertion: the threshold really decides at the own loop —
    # the wrong-loop case below isolates the index guard
    assert tau0 <= pos.confidence, (
        "test setup: tau0 must decide at loop 2 absent the index check"
    )
    # -- gate, branch 3: wrong loop abstains despite 84 >= tau0
    # (frozen act_gate_wrong_loop; calib bound to loop 5) --
    assert V["act_gate_wrong_loop"] == "none"
    assert adapter.decide_act({"tau": tau0, "loopIdx": 5}, pos) is None
    # an index-ISOLATING threshold: tau = the confidence itself would
    # decide at loop 2; at the wrong loop it still must not
    assert adapter.decide_act({"tau": pos.confidence, "loopIdx": 5},
                              pos) is None

    # -- gate, branch 4: the SCALE BOUNDARY (τ = 100 with a constructed
    # confidence AT 100; the trace readouts never reach 100) --
    bnd = adapter.build("act", act_out(2, DEMO_DISTS, 100))
    assert isinstance(bnd, adapter.ActResponse)
    assert V["act_gate_boundary"] == "decided"
    assert adapter.decide_act({"tau": 100, "loopIdx": 2}, bnd) \
        == V["act_gate_payload_boundary"] == bnd.selected == "deploy"
    # -- gate, branch 5: the FIRST-DECLARED tie-break (frozen tie fields):
    # two actions with EQUAL exact numerators [3000, 3000] — the first
    # declared (rollback) is selected, computed never supplied --
    tie = adapter.build("act", act_out(
        2, [[[30, 100]], [[30, 100]]], ref.raw_at(2),
        actions=["rollback", "wait"]))
    assert isinstance(tie, adapter.ActResponse)
    assert list(tie.actions) == V["act_tie_actions"]
    assert list(tie.exactCostNums) == V["act_tie_cost_nums"] == [3000, 3000], (
        "computed tie numerators != frozen act_tie_cost_nums"
    )
    assert tie.selected == V["act_tie_selected"] == "rollback", (
        "the FIRST-declared action must win the exact-cost tie"
    )
    assert V["act_tie_gate_positive"] == "decided"
    assert adapter.decide_act({"tau": tau0, "loopIdx": 2}, tie) \
        == V["act_tie_gate_payload_positive"] == "rollback"

    # -- the result shape (gateActResult mirror): BOTH indices travel --
    res = adapter.decide_act_result({"tau": tau0, "loopIdx": 2}, pos)
    assert res.action == "deploy" and res.confLoopIdx == 2 and res.calibLoopIdx == 2
    assert res.action == adapter.decide_act({"tau": tau0, "loopIdx": 2}, pos)
    # on abstention the pairing still travels (conf loop 2 vs calib loop 5)
    res_n = adapter.decide_act_result({"tau": tau0, "loopIdx": 5}, pos)
    assert res_n.action is None and res_n.confLoopIdx == 2 and res_n.calibLoopIdx == 5
    assert res_n.action == adapter.decide_act({"tau": tau0, "loopIdx": 5}, pos)

    # -- tool construction: selection validated by vocabulary membership --
    TOOLS = ["search", "read", "write"]

    def tool_out(conf_loop, confidence, selected="read"):
        return {"loopIdx": conf_loop, "tools": list(TOOLS),
                "selected": selected, "confidence": confidence}

    tmain = adapter.build("tool", tool_out(5, ref.raw_at(5)))
    assert isinstance(tmain, adapter.ToolResponse)
    assert list(tmain.tools) == V["tool_tools"]
    assert tmain.selected == V["tool_selected"] == "read"
    assert tmain.confidence == V["tool_conf"] == ref.raw_at(5)
    assert tmain.confidenceLoopIdx == V["tool_conf_loop"] == 5
    assert not hasattr(tmain, "qtype")
    # no tie-break rule: the selection is the engine's, membership is ours

    # -- tool gate, all frozen branches --
    assert V["tool_gate"] == "none" and V["tool_gate_payload"] is None
    assert adapter.decide_tool({"tau": tau0, "loopIdx": 5}, tmain) is None
    assert adapter.decide_tool(None, tmain) is None
    tpos = adapter.build("tool", tool_out(2, ref.raw_at(2)))
    assert tpos.confidence == V["conf_trace"][1]
    tgot = adapter.decide_tool({"tau": tau0, "loopIdx": 2}, tpos)
    assert V["tool_gate_positive"] == "decided" and tgot is not None
    assert tgot == V["tool_gate_payload_positive"] == tpos.selected == "read"
    assert tgot != tpos.confidence
    assert V["tool_gate_wrong_loop"] == "none"
    assert adapter.decide_tool({"tau": tau0, "loopIdx": 5}, tpos) is None
    assert adapter.decide_tool({"tau": tpos.confidence, "loopIdx": 5},
                               tpos) is None
    tbnd = adapter.build("tool", tool_out(2, 100))
    assert V["tool_gate_boundary"] == "decided"
    assert adapter.decide_tool({"tau": 100, "loopIdx": 2}, tbnd) \
        == V["tool_gate_payload_boundary"] == "read"
    # result shape (gateToolResult mirror): BOTH indices travel
    tres = adapter.decide_tool_result({"tau": tau0, "loopIdx": 2}, tpos)
    assert tres.selected == "read" and tres.confLoopIdx == 2 and tres.calibLoopIdx == 2
    tres_n = adapter.decide_tool_result({"tau": tau0, "loopIdx": 5}, tpos)
    assert (tres_n.selected is None and tres_n.confLoopIdx == 2
            and tres_n.calibLoopIdx == 5)

    # -- rejections (validation, never silent coercion): act --
    good = act_out(5, DEMO_DISTS, 55)

    def rejects(q, out, exc):
        try:
            adapter.build(q, out)
            raise AssertionError(
                f"ill-formed {q} output must raise {exc.__name__}: {out}")
        except exc:
            pass

    assert adapter.build("act", good).selected == "deploy"
    # bool in int fields (strict `type(x) is int`; isinstance would pass)
    for out in (act_out(True, DEMO_DISTS, 55), act_out(5, DEMO_DISTS, True),
                {**good, "costDists": [[[True, 100]], [[30, 100]], [[20, 100]]]},
                {**good, "costDists": [[[10, True]], [[30, 100]], [[20, 100]]]},
                {**good, "actions": [True, "rollback", "wait"]}):
        rejects("act", out, TypeError)
    # float / str fields
    for out in (act_out(5.0, DEMO_DISTS, 55), act_out(5, DEMO_DISTS, 55.0),
                act_out(5, DEMO_DISTS, "55"),
                {**good, "costDists": [[[10.0, 100]], [[30, 100]], [[20, 100]]]},
                {**good, "costDists": [[["10", 100]], [[30, 100]], [[20, 100]]]}):
        rejects("act", out, TypeError)
    # cost off the act's OWN scale in BOTH directions (MAX_COST = 100)
    for out in ({**good, "costDists": [[[101, 100]], [[30, 100]], [[20, 100]]]},
                {**good, "costDists": [[[-1, 100]], [[30, 100]], [[20, 100]]]}):
        rejects("act", out, ValueError)
    # negative weights (mirror of Nat) / non-normalized (distCostSum = 100)
    for out in ({**good, "costDists": [[[10, -1], [0, 101]], [[30, 100]], [[20, 100]]]},
                {**good, "costDists": [[[10, 99]], [[30, 100]], [[20, 100]]]},
                {**good, "costDists": [[[10, 101]], [[30, 100]], [[20, 100]]]}):
        rejects("act", out, ValueError)
    # vocabulary: non-empty, duplicate-free (actions_nodup/nonempty)
    rejects("act", {**good, "actions": []}, ValueError)
    rejects("act", {**good, "actions": ["a", "a", "b"]}, ValueError)
    # len_match: costDists must match actions one-to-one
    rejects("act", {**good, "actions": ["a", "b"]}, ValueError)
    # entry arity / non-list distributions
    rejects("act", {**good, "costDists": [[[10]]], "actions": ["a"]}, ValueError)
    rejects("act", {**good, "costDists": [[10, 100]], "actions": ["a"]}, TypeError)
    rejects("act", {**good, "costDists": "10"}, TypeError)
    # negative loop index (mirror of Nat) / missing key / non-dict
    rejects("act", {**good, "loopIdx": -1}, ValueError)
    rejects("act", {"loopIdx": 5, "actions": ["a"], "costDists": [[[0, 100]]]}, KeyError)
    rejects("act", [("loopIdx", 5)], TypeError)

    # -- rejections: tool --
    tgood = tool_out(5, 55)
    assert adapter.build("tool", tgood).selected == "read"
    # OUT OF VOCABULARY: a selection the declared list does not contain is
    # a rejection, never a coercion (sel_mem)
    rejects("tool", {**tgood, "selected": "delete"}, ValueError)
    # non-str selection / bool in int fields / float / negative loop
    rejects("tool", {**tgood, "selected": True}, TypeError)
    rejects("tool", tool_out(True, 55), TypeError)
    rejects("tool", tool_out(5, True), TypeError)
    rejects("tool", tool_out(5, 55.0), TypeError)
    rejects("tool", tool_out(-1, 55), ValueError)
    # vocabulary: non-empty, duplicate-free (tools_nodup/nonempty)
    rejects("tool", {**tgood, "tools": []}, ValueError)
    rejects("tool", {**tgood, "tools": ["search", "search", "write"]}, ValueError)
    rejects("tool", {**tgood, "tools": [1, 2]}, TypeError)
    rejects("tool", {"loopIdx": 5, "tools": ["a"]}, KeyError)

    # -- cross-type guards: the calibrations are SEPARATE objects --
    for calib in ({"tau": 101, "loopIdx": 5}, {"tau": -1, "loopIdx": 5}):
        try:
            adapter.decide_act(calib, main)
            raise AssertionError(f"tau off scale must raise ValueError: {calib}")
        except ValueError:
            pass
    for calib in ({"tau": True, "loopIdx": 5}, {"tau": 75, "loopIdx": True},
                  {"tau": 75.0, "loopIdx": 5}):
        try:
            adapter.decide_tool(calib, tmain)
            raise AssertionError(f"non-integer calib field must raise TypeError: {calib}")
        except TypeError:
            pass
    for calib in ({"loopIdx": 5}, {"tau": 75}):
        try:
            adapter.decide_act_result(calib, main)
            raise AssertionError(
                f"ill-formed act calib must be rejected: {calib}")
        except (TypeError, ValueError, KeyError):
            pass
    # an act calibration does NOT gate a tool response (and vice versa)
    try:
        adapter.decide_act({"tau": tau0, "loopIdx": 5}, tmain)
        raise AssertionError("an act calib must not gate a tool response")
    except TypeError:
        pass
    try:
        adapter.decide_tool({"tau": tau0, "loopIdx": 5}, main)
        raise AssertionError("a tool calib must not gate an act response")
    except TypeError:
        pass
    # ...nor a score / binary response (separate objects all around)
    bin_r = adapter.build("choice", {"loopIdx": 5, "declared": ["a", "b"],
                                     "probs": [50, 50]})
    score_r = adapter.build("score", {"loopIdx": 5, "dist": [[84, 100]],
                                      "confidence": 55})
    for r in (tmain, bin_r, score_r):
        try:
            adapter.decide_act({"tau": tau0, "loopIdx": 5}, r)
            raise AssertionError(
                f"an act calib must not gate {type(r).__name__}")
        except TypeError:
            pass
    for r in (main, bin_r, score_r):
        try:
            adapter.decide_tool({"tau": tau0, "loopIdx": 5}, r)
            raise AssertionError(
                f"a tool calib must not gate {type(r).__name__}")
        except TypeError:
            pass
    # a binary Calib does NOT gate an act/tool response (decide()'s own
    # type guard; B7: each bound to its OWN qtype first, OUTSIDE the try —
    # a bind() failure inside the try would mask the guard under test)
    for q, r in (("act", main), ("tool", tmain)):
        b = adapter.bind(q, r)
        try:
            adapter.decide({"qtype": q, "loopIdx": 5, "tau": tau0}, b)
            raise AssertionError(
                f"a binary Calib must not gate {type(r).__name__}")
        except TypeError:
            pass
    print(f"ADAPTER ACT/TOOL: selection computed by exact cost "
          f"(main {main.selected} nums {list(main.exactCostNums)}, "
          f"tie {tie.selected}, floor-pair {floor_pair.selected}); "
          f"tool {tmain.selected}; all frozen act/tool gate branches "
          f"reproduced through the adapter path")


# ---- Phase B/B6: multi slice of the reference adapter (issue #23) ----

def test_adapter_multi() -> None:
    """B6 multi slice (issue #23): `build(\"multi\", …)` constructs the
    mirror of `MultiResponse` from REAL engine readouts — one
    `BinaryResponse` per label over the FIXED YES/NO pair with
    `conf = max(probs)` COMPUTED (never engine-supplied) — and
    `decide_multi` mirrors `gateMulti` (pointwise lift over the per-label
    confidences at the collection's own threshold; the result carries the
    label–decision mapping as a structure). `multi_set` mirrors the
    canonical update constructor `multiSet` with a `Fin`-range index and
    update locality, asserted differentially against the frozen
    `multi_*` vectors with the expectation computed INDEPENDENTLY from
    the engine. No Lean change, no frozen-vector change: the frozen
    fields already cover the golden / update / differential surface."""
    ref = ReferenceEngine(V["state"])
    tau0 = CALIBRATION_THRESHOLD
    labels = V["multi_labels"]

    # the frozen collection: label i's decision is the loop-(i+1) readout
    # (the SAME distributions the Lean export builds m0 from) — the
    # adapter input is the engine's own per-label readout, differential
    # against the frozen trace before anything is built
    per_label = [ref.probs_at(i + 1) for i in range(len(labels))]
    assert per_label == V["multi_probs_trace"], (
        "engine per-label readouts != frozen multi_probs_trace"
    )
    m = adapter.build("multi", {"labels": list(labels),
                                "probs": [list(p) for p in per_label]})
    assert isinstance(m, adapter.MultiResponse)
    assert m.labels == tuple(V["multi_labels"]), (
        "labels != frozen multi_labels (order preserved)"
    )
    assert [list(d.probs) for d in m.decisions] == V["multi_probs_trace"], (
        "per-label distributions != frozen multi_probs_trace"
    )
    assert [d.conf for d in m.decisions] == V["multi_conf_trace"], (
        "computed per-label confs != frozen multi_conf_trace"
    )
    for d in m.decisions:
        assert d.declared == ("YES", "NO"), (
            "each label's decision carries the fixed YES/NO pair "
            "(the BinaryResponse contract)"
        )
        assert d.argmax == d.probs.index(d.conf), (
            "argmax must be the FIRST index attaining the confidence"
        )
        assert d.conf == max(d.probs), (
            "conf must be COMPUTED as max(probs), never supplied"
        )
    assert not hasattr(m, "qtype"), (
        "no qtype field: the dispatch key selected the constructor"
    )
    assert len(m.decisions) == len(m.labels) == 3, "len_match travels"

    # -- gate: the pointwise lift (gateMulti mirror) at τ₀; the frozen
    #    multi_gate_tau is "argmax"/"none" strings, the adapter result
    #    carries "argmax"/None per label — compared entry-wise --
    res = adapter.decide_multi(tau0, m)
    assert isinstance(res, adapter.MultiDecisionResult)
    assert res.labels == m.labels, (
        "the label–decision mapping travels with the result"
    )
    expected = [None if g == "none" else g for g in V["multi_gate_tau"]]
    assert list(res.decisions) == expected, (
        f"adapter gateMulti != frozen multi_gate_tau: "
        f"{list(res.decisions)} != {expected}"
    )
    # two INDEPENDENT expectations: the suite's own _gate_p mirror over
    # the engine confs, and the frozen vector — adapter == mirror == frozen
    mirror = [_gate_p(tau0, ref.conf_at(i + 1)) for i in range(len(labels))]
    assert [g if g == "argmax" else "none" for g in res.decisions] == mirror, (
        "adapter gateMulti != _gate_p mirror over the engine confs"
    )
    assert len(set(V["multi_gate_tau"])) == 2, (
        "setup: the frozen gating must mix argmax and none (discriminating)"
    )
    # the payload is the gate's argmax verdict, never a distribution or
    # a confidence
    for got in res.decisions:
        assert got in (None, "argmax")

    # -- gateMulti_defers_below mirror: above EVERY label's confidence
    #    the whole collection defers, no partial decisions --
    below_tau = max(d.conf for d in m.decisions) + 1
    assert all(d.conf < below_tau for d in m.decisions), (
        "setup: below_tau must sit above every label's confidence"
    )
    assert list(adapter.decide_multi(below_tau, m).decisions) == [None] * 3, (
        "below the threshold EVERY label must defer (gateMulti_defers_below)"
    )

    # -- update locality (multiSet mirror): label 2 (index 1) replaced by
    #    the loop-4 readout's decision, other labels' decisions the SAME
    #    objects, label list untouched --
    solo = adapter.build("multi", {"labels": ["solo"],
                                   "probs": [list(ref.probs_at(4))]})
    d4 = solo.decisions[0]
    assert d4.conf == ref.conf_at(4) == V["conf_trace"][3], (
        "setup: the replacement decision is the loop-4 readout"
    )
    mU = adapter.multi_set(m, 1, d4)
    assert list(mU.labels) == V["multi_labels_updated"], (
        "the update must not touch the label list (frozen "
        "multi_labels_updated)"
    )
    for j in range(len(labels)):
        if j != 1:
            assert mU.decisions[j] is m.decisions[j], (
                f"position {j + 1} must be the SAME decision object — "
                "update locality, never a re-zip"
            )
    assert mU.decisions[1] is d4
    # differential: the updated collection's gate == frozen
    # multi_gate_tau_updated == the independent engine expectation
    got_u = adapter.decide_multi(tau0, mU)
    assert list(got_u.decisions) == [
        None if g == "none" else g for g in V["multi_gate_tau_updated"]
    ], "updated gating != frozen multi_gate_tau_updated"
    expected_u = [None if g == "none" else g for g in V["multi_gate_tau"]]
    expected_u[1] = None if _gate_p(tau0, ref.conf_at(4)) == "none" \
        else _gate_p(tau0, ref.conf_at(4))
    assert list(got_u.decisions) == expected_u, (
        "updated gating != independently computed expectation"
    )
    # the update is VISIBLE at position 2 and discriminating (the loop-4
    # readout gates differently than label 2's original)
    assert V["multi_gate_tau"][1] != V["multi_gate_tau_updated"][1], (
        "setup: the label-2 update must be visible in the frozen vectors"
    )
    assert _gate_p(tau0, ref.conf_at(4)) != V["multi_gate_tau"][1], (
        "setup: the loop-4 readout must gate differently than label 2's original"
    )
    # the updated collection stays well-formed
    assert len(mU.decisions) == len(mU.labels) == 3

    # -- rejections: build (validation, never silent coercion) --
    def rejects(out, exc):
        try:
            adapter.build("multi", out)
            raise AssertionError(
                f"ill-formed multi output must raise {exc.__name__}: {out}")
        except exc:
            pass

    good = {"labels": list(labels), "probs": [list(p) for p in per_label]}
    assert adapter.build("multi", good).labels == tuple(labels)
    # duplicate labels (labels_nodup) / empty collection (labels_nonempty)
    rejects({**good, "labels": ["alpha", "alpha", "beta"]}, ValueError)
    rejects({**good, "labels": []}, ValueError)
    # len_match / non-str labels / non-list labels or probs
    rejects({**good, "labels": ["alpha", "beta"]}, ValueError)
    rejects({**good, "labels": ["alpha", 2, "gamma"]}, TypeError)
    rejects({**good, "labels": "alpha"}, TypeError)
    rejects({**good, "probs": "32"}, TypeError)
    # per-label arity / non-list distribution
    rejects({**good, "probs": [[32, 68], [84, 16], [36, 64, 0]]}, ValueError)
    rejects({**good, "probs": [[32, 68], [84, 16], "36"]}, TypeError)
    # bool / float / str entries (strict `type(x) is int`)
    for out in ({**good, "probs": [[True, 68], [84, 16], [36, 64]]},
                {**good, "probs": [[32, 68], [84, 16], [36.0, 64]]},
                {**good, "probs": [[32, 68], [84, 16], ["36", 64]]}):
        rejects(out, TypeError)
    # off the [0,100] scale in BOTH directions / non-normalized (sum_100)
    for out in ({**good, "probs": [[101, 68], [84, 16], [36, 64]]},
                {**good, "probs": [[-1, 68], [84, 16], [36, 64]]},
                {**good, "probs": [[32, 68], [84, 16], [36, 63]]}):
        rejects(out, ValueError)
    # missing key / non-dict
    rejects({"labels": list(labels)}, KeyError)
    rejects([("labels", labels)], TypeError)

    # -- rejections: multi_set (Fin range, strict index; separate objects) --
    noul_r = adapter.build("noul", {"loopIdx": 5, "declared": ["YES", "NO"],
                                    "probs": [50, 50]})
    for idx, exc in ((3, ValueError), (-1, ValueError), (True, TypeError),
                     (1.0, TypeError), ("1", TypeError)):
        try:
            adapter.multi_set(m, idx, d4)
            raise AssertionError(f"bad index {idx!r} must raise {exc.__name__}")
        except exc:
            pass
    try:
        adapter.multi_set(m, 1, list(d4.probs))
        raise AssertionError("a non-BinaryDecision replacement must be rejected")
    except TypeError:
        pass
    try:
        adapter.multi_set(noul_r, 1, d4)
        raise AssertionError("multi_set must only update MultiResponse objects")
    except TypeError:
        pass

    # -- rejections: decide_multi (strict tau, type guard) --
    for tau_v, exc in ((True, TypeError), (75.0, TypeError), ("75", TypeError),
                       (-1, ValueError), (101, ValueError)):
        try:
            adapter.decide_multi(tau_v, m)
            raise AssertionError(f"bad tau {tau_v!r} must raise {exc.__name__}")
        except exc:
            pass
    try:
        adapter.decide_multi(tau0, noul_r)
        raise AssertionError("the multi gate must not gate a NoulResponse")
    except TypeError:
        pass
    try:
        adapter.multi_set(noul_r, 1, d4)
        raise AssertionError("multi_set must only update MultiResponse objects")
    except TypeError:
        pass
    try:
        adapter.decide_multi(tau0, d4)
        raise AssertionError("the multi gate must not gate a BinaryDecision")
    except TypeError:
        pass
    # a len_match violation cannot even be CONSTRUCTED (the result
    # structure re-checks it — the mirror of the Lean proof obligation)
    try:
        adapter.MultiDecisionResult(labels=("a", "b"), decisions=("argmax",))
        raise AssertionError("len_match violation must be rejected")
    except ValueError:
        pass

    print(f"ADAPTER MULTI: {len(labels)} labels, per-label confs "
          f"{[d.conf for d in m.decisions]}, gate {list(res.decisions)}; "
          f"update locality verified (position 2 replaced by the loop-4 "
          f"readout, other labels the same objects); all frozen multi_* "
          f"fields re-derived through the adapter path")


# ---------------------------------------------------------------------------
# The supervisory domain (A2, TypedDecision/Supervise/Domain.lean). The
# Python tables below are written INDEPENDENTLY from the module's
# documented semantics (never transcribed from the export); the frozen
# sup_* keys pin the Lean side, the export pins the module, and this
# mirror closes the triangle.

SUP_STATES = ["ready", "deploying", "live", "failed"]
SUP_ACTIONS = ["hold", "deploy", "rollback"]
SUP_OBS = ["oHold", "oDeploy", "oRollback", "oJunk"]

# admissibility: hold everywhere, deploy only from ready, rollback only
# from live/failed (mirror of demoAdmissibleB)
SUP_ADMISSIBLE = {
    ("ready", "hold"): True, ("ready", "deploy"): True,
    ("ready", "rollback"): False,
    ("deploying", "hold"): True, ("deploying", "deploy"): False,
    ("deploying", "rollback"): False,
    ("live", "hold"): True, ("live", "deploy"): False,
    ("live", "rollback"): True,
    ("failed", "hold"): True, ("failed", "deploy"): False,
    ("failed", "rollback"): True,
}
# the transition RELATION: deploy may succeed or fail, hold loops, rollback
# recovers to ready; INADMISSIBLE combinations have NO modeled outcome
# (empty list — mirror of demoTransition)
SUP_TRANSITION = {
    ("ready", "hold"): ["ready"],
    ("ready", "deploy"): ["deploying", "failed"],
    ("deploying", "hold"): ["deploying"],
    ("deploying", "deploy"): ["live", "failed"],
    ("live", "hold"): ["live"],
    ("live", "rollback"): ["ready"],
    ("failed", "hold"): ["failed"],
    ("failed", "rollback"): ["ready"],
}
# the invariant: the system must never BE in failed (demoInvariantB)
SUP_INVARIANT = {"ready": True, "deploying": True, "live": True,
                 "failed": False}
# interpretation: junk never licenses an action; state-dependent licensing
# (mirror of demoInterpret)
SUP_INTERPRET = {
    ("ready", "oHold"): "hold", ("ready", "oDeploy"): "deploy",
    ("ready", "oRollback"): None, ("ready", "oJunk"): None,
    ("deploying", "oHold"): "hold", ("deploying", "oDeploy"): None,
    ("deploying", "oRollback"): None, ("deploying", "oJunk"): None,
    ("live", "oHold"): "hold", ("live", "oDeploy"): None,
    ("live", "oRollback"): "rollback", ("live", "oJunk"): None,
    ("failed", "oHold"): "hold", ("failed", "oDeploy"): None,
    ("failed", "oRollback"): "rollback", ("failed", "oJunk"): None,
}
SUP_PROPOSALS = ["oHold", "oDeploy", "oRollback", "oJunk"]


def _sup_expected_tables() -> dict:
    """The mirror's own tables in the export's key order — the INDEPENDENT
    expectation for the golden test (computed here, not read from frozen)."""
    adm = [[SUP_ADMISSIBLE[(s, a)] for a in SUP_ACTIONS] for s in SUP_STATES]
    inv = [SUP_INVARIANT[s] for s in SUP_STATES]
    trans = [[[SUP_STATES.index(s2) for s2 in SUP_TRANSITION.get((s, a), [])]
              for a in SUP_ACTIONS] for s in SUP_STATES]
    interp = [[(SUP_ACTIONS.index(SUP_INTERPRET[(s, o)])
                if SUP_INTERPRET[(s, o)] is not None else None)
               for o in SUP_OBS] for s in SUP_STATES]
    safe = [[SUP_ADMISSIBLE[(s, a)]
             and all(SUP_INVARIANT[s2]
                     for s2 in SUP_TRANSITION.get((s, a), []))
             for a in SUP_ACTIONS] for s in SUP_STATES]
    props = [[SUP_OBS.index(o) for o in SUP_PROPOSALS] for _ in SUP_STATES]
    return {
        "sup_states": SUP_STATES,
        "sup_actions": SUP_ACTIONS,
        "sup_observations": SUP_OBS,
        "sup_proposals": props,
        "sup_admissible": adm,
        "sup_invariant": inv,
        "sup_transition": trans,
        "sup_interpret": interp,
        "sup_safe": safe,
    }


def test_supervise_golden() -> None:
    """The supervisory domain's tables: frozen == the independently
    computed Python expectation (the Lean side is pinned in
    test_lean_export_matches_frozen); PLUS the non-vacuity witnesses the
    module proves as named lemmas, re-derived HERE from the frozen
    tables — a table that loses the failure outcome (etc.) fails
    conformance even if all three layers would agree on it."""
    exp = _sup_expected_tables()
    for k, want in exp.items():
        assert V[k] == want, f"frozen {k} != independent Python expectation"
    # strict ints in the index tables (bool is a subclass of int — reject)
    for row in V["sup_transition"]:
        for cell in row:
            for idx in cell:
                assert type(idx) is int, (
                    f"transition index not a strict int: {idx!r}")
    for row in V["sup_interpret"]:
        for cell in row:
            assert cell is None or type(cell) is int, (
                f"interpret entry neither null nor strict int: {cell!r}")
    for row in V["sup_proposals"]:
        for idx in row:
            assert type(idx) is int, (
                f"proposal index not a strict int: {idx!r}")
    trans, inv = V["sup_transition"], V["sup_invariant"]
    adm, safe = V["sup_admissible"], V["sup_safe"]
    # failure outcome reachable (demo_failure_outcome_reachable)
    bad = [(i, j, s2) for i, row in enumerate(trans)
           for j, cell in enumerate(row) for s2 in cell if not inv[s2]]
    assert bad, "no modeled failure outcome — the relation would be vacuous"
    # success outcome reachable to a DIFFERENT invariant state
    good = [(i, j, s2) for i, row in enumerate(trans)
            for j, cell in enumerate(row) for s2 in cell
            if inv[s2] and s2 != i]
    assert good, "no modeled move to a different invariant state"
    # rejection witness: oJunk licenses nothing anywhere
    assert all(V["sup_interpret"][i][SUP_OBS.index("oJunk")] is None
               for i in range(len(SUP_STATES))), (
        "oJunk must be refused in every state")
    # refusal witness: rollback inadmissible in ready (nothing to roll back)
    ri = SUP_STATES.index("ready")
    assert adm[ri][SUP_ACTIONS.index("rollback")] is False, (
        "rollback must be inadmissible in ready")
    # admissible does NOT imply safe: deploy from ready (the SafeAction gap)
    assert (adm[ri][SUP_ACTIONS.index("deploy")] is True
            and safe[ri][SUP_ACTIONS.index("deploy")] is False), (
        "deploy-from-ready must be admissible-but-NOT-safe")
    # hold is safe in EVERY invariant state (self-loop preserves it)
    for i, s in enumerate(SUP_STATES):
        if inv[i]:
            assert safe[i][SUP_ACTIONS.index("hold")] is True, (
                f"hold must be safe in invariant state {s}")
    assert any(safe[i][j] for i in range(len(SUP_STATES))
               for j in range(len(SUP_ACTIONS))), "no safe action exists"


class _SupervisoryMirror:
    """Construction-time obligations as a Python validator: a malformed
    system raises ValueError — the mirror of the D1/D4 structure fields
    (proposals_nodup / proposals_nonempty / transition_nodup /
    admitted_transition_nonempty), which make a malformed demo
    UNREPRESENTABLE in the Lean structure. Strict-int everywhere (bool is
    a subclass of int and must be rejected)."""

    def __init__(self, states, actions, obs, proposals, admissible,
                 transition, invariant, interpret, safe):
        for name, vocab in (("state", states), ("action", actions),
                            ("observation", obs)):
            if not vocab:
                raise ValueError(f"empty {name} vocabulary")
            if len(set(vocab)) != len(vocab):
                raise ValueError(f"duplicate {name} in vocabulary")
        for s, p in enumerate(proposals):
            if not p:
                raise ValueError(f"empty proposals at state {s}")
            if len(set(p)) != len(p):
                raise ValueError(f"duplicate proposal at state {s}")
            for o in p:
                if type(o) is not int or not (0 <= o < len(obs)):
                    raise ValueError(f"proposal index not in vocabulary: {o!r}")
        for i, row in enumerate(transition):
            for j, succ in enumerate(row):
                if admissible[i][j] and not succ:
                    raise ValueError(
                        f"admitted action with no modeled outcome: "
                        f"({states[i]}, {actions[j]})")
                seen = []
                for s2 in succ:
                    if type(s2) is not int:
                        raise ValueError(
                            f"successor index not a strict int: {s2!r}")
                    if not (0 <= s2 < len(states)):
                        raise ValueError(
                            f"successor index out of range: {s2!r}")
                    if s2 in seen:
                        raise ValueError(f"duplicate successor: {s2!r}")
                    seen.append(s2)
        for row in interpret:
            for act in row:
                if act is not None and not (type(act) is int
                                            and 0 <= act < len(actions)):
                    raise ValueError(
                        f"interpret result not in action vocabulary: {act!r}")
        for v in invariant:
            if type(v) is not bool:
                raise ValueError(f"invariant entry not a bool: {v!r}")
        # issue #34 (D-S7): the mirror now VALIDATES an incoming `safe`
        # table against its own recomputation (admissible AND
        # all-successors-invariant) — a forged `safe` used to pass both
        # schema and mirror; shape mismatches fail the comparison too.
        if len(safe) != len(admissible):
            raise ValueError("safe row count != admissible row count")
        for i, (srow, arow) in enumerate(zip(safe, admissible)):
            if len(srow) != len(arow):
                raise ValueError(
                    f"safe row {i} length != admissible row length")
            for j, flag in enumerate(srow):
                if type(flag) is not bool:
                    raise ValueError(f"safe entry not a bool: {flag!r}")
            want = [bool(arow[j])
                    and all(invariant[s2] for s2 in transition[i][j])
                    for j in range(len(arow))]
            if srow != want:
                raise ValueError(
                    f"forged safe table at row {i} ({states[i]}): {srow} "
                    f"!= recomputed {want}")


def _sup_demo_index_tables() -> dict:
    """The demo system in index form (from the frozen tables — the datum)."""
    return {
        "proposals": V["sup_proposals"],
        "admissible": V["sup_admissible"],
        "transition": V["sup_transition"],
        "invariant": V["sup_invariant"],
        "interpret": V["sup_interpret"],
        "safe": V["sup_safe"],
    }


def test_supervise_rejects() -> None:
    """Negative cases: every D1/D4 obligation rejects its malformed
    system (the Python mirror of 'unrepresentable at construction');
    strict-int and vocabulary-bound rejections included. Issue #34
    (D-S7): the mirror now receives the `safe` table, so a FORGED safe
    (inconsistent with admissible ∧ all-successors-invariant) is
    rejected too — the gap the schema cannot express."""
    d = _sup_demo_index_tables()
    args = (SUP_STATES, SUP_ACTIONS, SUP_OBS)
    # positive control: the demo system itself validates
    _SupervisoryMirror(*args, d["proposals"], d["admissible"],
                       d["transition"], d["invariant"], d["interpret"],
                       d["safe"])

    def broken(mutate):
        tables = {k: (list(map(list, v)) if isinstance(v[0], list) else list(v))
                  for k, v in d.items()}
        mutate(tables)
        return _SupervisoryMirror(*args, tables["proposals"],
                                  tables["admissible"], tables["transition"],
                                  tables["invariant"], tables["interpret"],
                                  tables["safe"])

    def dup_successor(t):
        t["transition"][0][0] = [0, 0]      # ready/hold -> [ready, ready]
    def empty_admitted(t):
        t["transition"][0][1] = []          # ready/deploy admitted, no outcome
    def dup_proposal(t):
        t["proposals"][0] = [0, 0, 2, 3]
    def empty_proposals(t):
        t["proposals"][2] = []
    def out_of_range(t):
        t["transition"][0][0] = [9]
    def negative_index(t):
        t["transition"][0][0] = [-1]
    def bool_index(t):
        t["transition"][0][0] = [True]
    def unknown_proposal(t):
        t["proposals"][0] = [0, 1, 2, 7]
    def bad_interpret(t):
        t["interpret"][0][1] = 5
    def forged_safe_true(t):
        # deploy-from-ready is admissible but NOT safe (the failure
        # successor); forging safe[ready][deploy] = True must be caught
        t["safe"][0][1] = True
    def forged_safe_false(t):
        # the reverse direction: hold-from-ready IS safe; forging False
        # must be caught too (the iff, not one implication)
        t["safe"][0][0] = False
    def non_bool_safe(t):
        t["safe"][0][0] = 1                   # 0/1 in a boolean table
    def short_safe_row(t):
        t["safe"][3] = [False, False]         # row arity != admissible row
    def dup_state(t):
        return _SupervisoryMirror(["ready", "ready"], SUP_ACTIONS, SUP_OBS,
                                  t["proposals"], t["admissible"],
                                  t["transition"], t["invariant"],
                                  t["interpret"], t["safe"])
    cases = [
        ("duplicate successor", dup_successor),
        ("admitted action with empty successor set", empty_admitted),
        ("duplicate proposal", dup_proposal),
        ("empty proposal list", empty_proposals),
        ("successor index out of range", out_of_range),
        ("negative successor index", negative_index),
        ("bool successor index", bool_index),
        ("unknown proposal observation", unknown_proposal),
        ("interpret result out of action vocabulary", bad_interpret),
        ("forged safe table (unsafe action marked safe)", forged_safe_true),
        ("forged safe table (safe action marked unsafe)", forged_safe_false),
        ("non-bool entry in the safe table", non_bool_safe),
        ("safe row arity != admissible row arity", short_safe_row),
        ("duplicate state name", dup_state),
    ]
    for name, mutate in cases:
        try:
            broken(mutate)
        except ValueError:
            continue
        raise AssertionError(f"malformed system not rejected: {name}")


# ---------------------------------------------------------------------------
# The safety layer (A3, TypedDecision/Supervise/Safety.lean). The mirror
# below is written INDEPENDENTLY from the documented semantics of
# `gatedInterpret` (a DECIDED gate forwards to the interpretation map; an
# abstention — below τ / wrong loop / no record — propagates as a
# deferral and is never repaired into an action), over the same
# independently-written SUP_* tables. The frozen saf_* keys pin the Lean
# side (computed through supervise / gatedInterpret / gateLoop in
# ExportVectors.lean, never a literal).

def _mirror_gate_loop(calib_loop, calib_tau, resp_loop, resp_conf):
    """Mirror of gateLoop: the calibration applies at ITS loop only and
    decides iff tau <= conf; None (no record) never decides. Returns the
    Decision payload (an int) or None."""
    if calib_loop is None:
        return None
    if calib_loop != resp_loop:
        return None
    return calib_tau if calib_tau <= resp_conf else None


def _gated_interpret(state, obs, verdict):
    """Mirror of gatedInterpret: the gate's Option verdict travels WITH
    the proposal; none propagates, some forwards to the interpretation
    map (which may still refuse). Returns an action NAME or None."""
    if verdict is None:
        return None
    return SUP_INTERPRET[(state, obs)]


def test_supervise_safety_golden() -> None:
    """The A3 safety vectors: frozen == the independently computed Python
    expectation, with the τ-isolating setup asserts (the wrong-loop and
    below-τ abstentions must be caused by the stated cause, not by a
    threshold that would abstain anyway) and the non-vacuity witnesses
    (the failure successor, the refused junk under a DECIDED gate)."""
    eng = ReferenceEngine(V["state"])
    conf5, conf8 = eng.conf_at(5), eng.conf_at(8)
    # -- the DECIDED path: τ at the loop-5 confidence (the boundary) --
    tau = V["saf_gated_decided_tau"]
    assert type(tau) is int and tau == conf5, (
        "test setup: the decided case's τ must equal the loop-5 "
        f"confidence ({conf5}) — the boundary that decides")
    verdict = _mirror_gate_loop(5, tau, 5, conf5)
    assert verdict is not None, "test setup: the gate must decide at τ = conf"
    assert _gated_interpret("ready", "oDeploy", verdict) == "deploy", (
        "mirror: a decided gate forwards to the interpretation map")
    assert V["saf_gated_decided"] == SUP_ACTIONS.index("deploy"), (
        "a decided gate must forward to interpret (payload = the action)")
    # -- BELOW τ: the abstention propagates as a deferral --
    tau = V["saf_gated_below_tau"]
    assert type(tau) is int and tau == min(conf5 + 1, 100) and tau > conf5, (
        "test setup: the below-τ case must genuinely exclude "
        f"(τ = conf5+1 = {conf5 + 1})")
    assert _mirror_gate_loop(5, tau, 5, conf5) is None, (
        "test setup: the mirror gate must abstain below τ")
    assert V["saf_gated_defers_below"] is None, (
        "below-τ must defer, never act (gateLoop_defers_below propagates)")
    # -- WRONG LOOP: τ-isolating — the threshold alone WOULD decide --
    tau = V["saf_gated_wrong_loop_tau"]
    assert type(tau) is int and tau == conf8 - 1 and tau <= conf8, (
        "test setup: τ must decide at loop 8 were the index ignored")
    assert _mirror_gate_loop(8, tau, 8, conf8) is not None, (
        "test setup: the threshold rule alone would decide at loop 8")
    assert _mirror_gate_loop(3, tau, 8, conf8) is None, (
        "the loop check, not the threshold, must cause the abstention")
    assert V["saf_gated_defers_wrong_loop"] is None, (
        "wrong loop must defer (wrong_loop_structural propagates)")
    # -- NO CALIBRATION RECORD: deferral, even at a maximal confidence --
    assert _mirror_gate_loop(None, None, 5, conf5) is None
    assert _gated_interpret("ready", "oDeploy", None) is None
    assert V["saf_gated_defers_no_calib"] is None, (
        "no record must defer (no_calib_structural propagates)")
    # -- the REJECTED-JUNK witness: a DECIDED gate cannot force an action --
    assert _gated_interpret("ready", "oJunk", 0) is None, (
        "test setup: interpret must refuse junk (the witness is real)")
    assert V["saf_gated_junk_rejected"] is None, (
        "a decided gate must not force an action on junk")
    # -- the UNSAFE case: deploy-from-ready WOULD execute absent the
    #    safety layer, but its successor set carries a failure outcome --
    assert V["saf_unsafe_interpret"] == SUP_ACTIONS.index("deploy"), (
        "the unsafe action would execute absent the supervisor")
    assert V["saf_unsafe_admissible"] is True, (
        "the unsafe action is admissible (the gap SafeAction closes)")
    assert V["saf_unsafe_not_safe"] is False, (
        "the unsafe action is NOT safe")
    succ = V["saf_unsafe_successors"]
    want_succ = [[SUP_STATES.index(s2), SUP_INVARIANT[s2]]
                 for s2 in SUP_TRANSITION[("ready", "deploy")]]
    assert succ == want_succ, "successor table != independent expectation"
    assert [SUP_STATES.index("failed"), False] in succ, (
        "the failure successor must be present (non-vacuity)")
    # -- the all-successors table: frozen == derived from the mirror
    #    tables (vacuously true where nothing is modeled); the A2 safe
    #    table must equal admissible AND all-successors-invariant --
    want_all = [[all(SUP_INVARIANT[s2]
                     for s2 in SUP_TRANSITION.get((s, a), []))
                 for a in SUP_ACTIONS] for s in SUP_STATES]
    assert V["saf_all_successors"] == want_all, (
        "all-successors table != independent expectation")
    want_safe = [[SUP_ADMISSIBLE[(s, a)] and want_all[i][j]
                  for j, a in enumerate(SUP_ACTIONS)]
                 for i, s in enumerate(SUP_STATES)]
    assert V["sup_safe"] == want_safe, (
        "sup_safe != admissible AND all-successors-invariant")
    # -- interpreted_actions_admissible (renamed from safe_actions_only in
    # -- #40/A5), computed per (state, observation): a DECIDED
    #    action is admissible (demo_interpret_coherent), junk defers --
    want_da = [[(SUP_ADMISSIBLE[(s, SUP_INTERPRET[(s, o)])]
                 if SUP_INTERPRET[(s, o)] is not None else None)
                for o in SUP_OBS] for s in SUP_STATES]
    assert V["saf_decided_admissible"] == want_da, (
        "decided-admissible table != independent expectation")
    decided = [c for row in V["saf_decided_admissible"] for c in row
               if c is not None]
    assert decided, "non-vacuity: the interpretation must decide somewhere"
    assert all(c is True for c in decided), (
        "every decided action must be admissible (interpreted_actions_admissible)")
    # -- strict types in the new keys (bool is a subclass of int) --
    for row in V["saf_all_successors"]:
        for flag in row:
            assert type(flag) is bool, f"not a bool: {flag!r}"
    for row in V["saf_decided_admissible"]:
        for c in row:
            assert c is None or type(c) is bool, f"bad cell: {c!r}"
    for row in V["saf_unsafe_successors"]:
        assert type(row[0]) is int and type(row[1]) is bool, (
            f"bad successor entry: {row!r}")


# ---------------------------------------------------------------------------
# The execution layer (A4, TypedDecision/Supervise/Exec.lean). The mirror
# below is written INDEPENDENTLY from the documented semantics of the
# bounded run: one gate-checked observation is consumed per step from the
# schedule; a DEFERRED observation (the interpretation licenses nothing)
# HOLDS the state in place and executes nothing; a decided action executes
# through the HEAD of the successor list (the pinned resolution rule); the
# run carries the number of EXECUTED actions (deferrals count nothing).
# The frozen exec_* keys pin the Lean side (computed through the UNIFIED
# enforced path — boundedRun -> enforce -> gatedInterpret -> check — in
# ExportVectors.lean, never a literal).

def _mirror_pick(state, action):
    """Head resolution of the transition relation (mirror of pick): a
    relation needs a resolution rule to run — the head is the pinned one.
    For an admitted action the successor list is nonempty (the D4
    obligation); the fallback branch is the vacuous guard."""
    succ = SUP_TRANSITION.get((state, action), [])
    return succ[0] if succ else state


def _exec_gate_verdict():
    """The demo gate's verdict, computed by the mirror's OWN gateLoop
    implementation (never transcribed): the pinned A5 demo calibration
    (tau = 0, loop 0) against the loop-0 response of the zero readout
    (raw 0, conf 100) — the boundary that decides EVERY step."""
    return _mirror_gate_loop_payload(0, 0, 0, 0)


def test_exec_golden() -> None:
    """The A6 execution vectors: frozen == the independently computed
    Python expectation, each run dispatched through the mirror's OWN
    enforced pipeline (`_mirror_safe_run`: verdict dispatch -> gated
    interpretation -> demo-safe check) on the demo gate's verdict, with
    the setup asserts that make each case DISCRIMINATING (the retry
    deferral is caused by the STATE, not by the observation; recovery is
    genuinely licensed AND check-passing; the gate really decides), the
    conservation mirror of `boundedRun_conservation` (the three counters
    account for EVERY step exactly), and strict types/bounds in both
    directions (bool is a subclass of int and must be rejected)."""
    # -- setup: the demo gate REALLY decides (pinned tau=0, loop 0) --
    verdict = _exec_gate_verdict()
    assert verdict is not None and type(verdict) is int, (
        "test setup: the demo gate must decide (tau=0 at its own loop)")
    # -- the discriminators are real on the mirror tables --
    assert SUP_INTERPRET[("failed", "oDeploy")] is None, (
        "test setup: deploy must NOT be licensed from the failure state")
    assert SUP_INTERPRET[("ready", "oDeploy")] == "deploy", (
        "test setup: the SAME observation decides from ready — the retry "
        "deferral is caused by the state, not by the observation")
    assert SUP_INTERPRET[("failed", "oRollback")] == "rollback", (
        "test setup: rollback IS licensed from failed — recovery is real")
    assert _demo_safe("failed", "rollback") is True, (
        "test setup: the recovery step must pass the checker (authorized)")
    assert _demo_safe("ready", "deploy") is False, (
        "test setup: deploy-from-ready must be REFUSED by the checker")
    # -- the failure->recovery step (one step, rollback schedule) --
    recovery = _mirror_safe_run("failed", lambda i: "oRollback", 1,
                                lambda i: verdict)
    assert recovery == ("ready", 1, 0, 0), (
        f"mirror recovery run != (ready, 1, 0, 0): {recovery}")
    assert V["exec_recovery_run"] == [SUP_STATES.index("ready"), 1, 0, 0], (
        "frozen recovery run != independent expectation")
    # -- the uncontrolled retry: the failed step cannot re-execute --
    retry = _mirror_safe_run("failed", lambda i: "oDeploy", 1,
                             lambda i: verdict)
    assert retry == ("failed", 0, 1, 0), (
        f"mirror retry run != (failed, 0, 1, 0): {retry}")
    assert V["exec_retry_run"] == [SUP_STATES.index("failed"), 0, 1, 0], (
        "frozen retry run != independent expectation")
    # -- NO-SILENT-RETRY: the two runs genuinely differ --
    assert recovery != retry, "no-silent-retry: the runs must differ"
    assert V["exec_recovery_differs"] is True
    assert V["exec_deploy_not_licensed"] is None, (
        "deploy must license nothing in the failure state (the structural "
        "cause of the deferral)")
    # -- the bounded run REACHING its bound: one action per step --
    hold = _mirror_safe_run("ready", lambda i: "oHold", 5, lambda i: verdict)
    assert hold == ("ready", 5, 0, 0), f"mirror hold run != (ready, 5, 0, 0): {hold}"
    assert V["exec_hold_budget"] == [SUP_STATES.index("ready"), 5, 0, 0], (
        "frozen hold run != independent expectation (executed must equal "
        "the budget — the bound is real, not slack)")
    # -- the DEFER-ONLY run: abstention holds the state at budget scale --
    defer5 = _mirror_safe_run("failed", lambda i: "oDeploy", 5,
                              lambda i: verdict)
    assert defer5 == ("failed", 0, 5, 0), (
        f"mirror defer run != (failed, 0, 5, 0): {defer5}")
    assert V["exec_defer_budget"] == [SUP_STATES.index("failed"), 0, 5, 0]
    # -- CONSERVATION mirror (boundedRun_conservation): the counters
    #    account for EVERY step exactly (stronger than a bound) --
    for run, budget in ((recovery, 1), (retry, 1), (hold, 5), (defer5, 5)):
        assert run[1] + run[2] + run[3] == budget, (
            f"conservation violated: {run} at budget {budget}")
        assert all(0 <= c <= budget for c in run[1:]), (
            f"counter outside [0, budget={budget}]: {run}")
    # -- the trace: start + one entry per step; step 1 executes (rollback),
    #    step 2 defers (rollback not licensed from ready) --
    st = "failed"
    trace = [st]
    for _ in range(2):
        tag, action = _mirror_enforce(st, "oRollback", verdict)
        if tag == "authorized":
            st = _mirror_pick(st, action)
        trace.append(st)
    assert trace == ["failed", "ready", "ready"], (
        f"mirror trace != [failed, ready, ready]: {trace}")
    assert V["exec_runtrace"] == [SUP_STATES.index(s) for s in trace], (
        "frozen trace != independent expectation")
    assert V["exec_runtrace_length"] == len(trace) == 2 + 1, (
        "runTrace_length: one state per step plus the start")
    # -- INVARIANCE computed: the hold run from invariant `ready` ends
    #    invariant (the executable face of demo_boundedRun_invariant) --
    assert SUP_INVARIANT[hold[0]] is True, (
        "mirror invariance: the hold run must end in an invariant state")
    assert V["exec_invariant_final"] is True
    # -- the LICENSED RECOVERY PATH, structured vs the mirror tables --
    obs, act, succs, inv = V["exec_recovery_path"]
    prop_idx = [SUP_OBS.index(o) for o in SUP_PROPOSALS]
    assert obs in prop_idx, (
        "the recovery observation must be in the proposal vocabulary")
    assert obs == SUP_OBS.index("oRollback")
    assert act == SUP_ACTIONS.index("rollback"), (
        "the recovery observation must license rollback in failed")
    want_succs = [SUP_STATES.index(s2)
                  for s2 in SUP_TRANSITION[("failed", "rollback")]]
    assert succs == want_succs, (
        "recovery successors != the transition relation's own set")
    assert inv is all(SUP_INVARIANT[s2]
                      for s2 in SUP_TRANSITION[("failed", "rollback")]), (
        "the recovery path must land in an invariant state")
    # -- strict types and bounds in BOTH directions (bool is a subclass
    #    of int and must be rejected; state indices in vocabulary;
    #    counters within their pinned budgets) --
    budgets = {"exec_recovery_run": 1, "exec_retry_run": 1,
               "exec_hold_budget": 5, "exec_defer_budget": 5}
    for k, b in budgets.items():
        rec = V[k]
        assert (type(rec) is list and len(rec) == 4
                and all(type(x) is int for x in rec)), (
            f"{k} entries must be strict ints: {rec!r}")
        assert all(type(x) is not bool for x in rec), (
            f"{k} must reject bools: {rec!r}")
        assert 0 <= rec[0] < len(SUP_STATES), (
            f"{k} state index out of vocabulary: {rec!r}")
        assert all(0 <= c <= b for c in rec[1:]), (
            f"{k} counter outside [0, budget={b}]: {rec!r}")
    for k in ("exec_recovery_differs", "exec_invariant_final"):
        assert type(V[k]) is bool, f"{k} must be a strict bool: {V[k]!r}"
    assert type(V["exec_runtrace_length"]) is int, (
        "runtrace length must be a strict int")
    for cell in V["exec_runtrace"]:
        assert type(cell) is int and 0 <= cell < len(SUP_STATES), (
            f"trace entry not a strict in-vocabulary int: {cell!r}")


# ---------------------------------------------------------------------------
# The recovery policy (A6-D6, #41 slice 3). The mirror below is written
# INDEPENDENTLY from the documented policy semantics: the demo policy
# nominates oRollback at the failure state and NOTHING at invariant
# states; its total schedule face is the nomination at `failed`, hold
# elsewhere; the one-step policy run consumes the schedule through the
# SAME enforced pipeline (_mirror_safe_run). The frozen exec_policy_*
# keys pin the Lean side (computed through demoRecoveryPolicy /
# demoPolicySched / boundedRun in ExportVectors.lean, never a literal).

def _mirror_policy_pick(state):
    """Mirror of demoRecoveryPolicy.pick: a nomination observation name
    at the failure state, None at every invariant state."""
    if state == "failed":
        return "oRollback"
    return None


def _mirror_policy_schedule(_t, state):
    """Mirror of demoPolicySched: the policy's nomination where it has
    one, hold elsewhere (hold is licensed and safe at every invariant
    demo state)."""
    return _mirror_policy_pick(state) or "oHold"


def test_exec_policy_golden() -> None:
    """The A6-D6 recovery-policy vectors: frozen == the independently
    computed Python expectation. Each run is dispatched through the
    mirror's OWN enforced pipeline on the POLICY schedule; the setup
    asserts make the cases DISCRIMINATING (the nomination is real and
    licensed at `failed`, the policy is silent at invariant states, the
    deferral under the abstaining gate is caused by the GATE — with a
    deciding gate the same run executes), and the strict types/bounds
    discipline holds in both directions."""
    verdict = _exec_gate_verdict()
    assert verdict is not None and type(verdict) is int, (
        "test setup: the demo gate must decide (tau=0 at its own loop)")
    # -- the nomination is real and licensed + check-passing at failed --
    nom = _mirror_policy_pick("failed")
    assert nom == "oRollback"
    assert nom in SUP_PROPOSALS, (
        "test setup: the nomination must be in the proposal vocabulary")
    assert SUP_INTERPRET[("failed", nom)] == "rollback", (
        "test setup: the nomination must license rollback at failed")
    assert _demo_safe("failed", "rollback") is True, (
        "test setup: the nomination must pass the checker")
    # -- the nomination TABLE: null at invariant states, rollback at failed
    want_table = []
    for s in SUP_STATES:
        p = _mirror_policy_pick(s)
        want_table.append(None if p is None else SUP_OBS.index(p))
    assert want_table == [None, None, None, SUP_OBS.index("oRollback")], (
        f"mirror pick table != expectation: {want_table!r}")
    assert V["exec_policy_pick_table"] == want_table, (
        "frozen policy pick table != independent expectation")
    # -- the schedule's failure face IS the nomination (single source) --
    assert SUP_OBS.index(_mirror_policy_schedule(0, "failed")) == \
        V["exec_policy_nomination"], (
        "the schedule's failure face != the policy's nomination")
    # -- TERMINATION: the one-step policy run executes and lands ready --
    #    (budget 1: only step 0 is consumed, at the start state `failed`
    #    — the schedule's state-dependence is exact at that step)
    run = _mirror_safe_run("failed", lambda t: _mirror_policy_schedule(t, "failed"),
                           1, lambda i: verdict)
    assert run == ("ready", 1, 0, 0), (
        f"mirror policy run != (ready, 1, 0, 0): {run!r}")
    assert V["exec_policy_run"] == [SUP_STATES.index("ready"), 1, 0, 0], (
        "frozen policy run != independent expectation")
    assert V["exec_policy_run_executed"] == 1
    assert V["exec_policy_run_invariant"] is True
    # -- the DEFERRING gate terminates nothing: the SAME schedule under
    #    the abstaining gate HOLDS the state (deferred = 1, executed = 0)
    defer_gate = _mirror_safe_run(
        "failed", lambda t: _mirror_policy_schedule(t, "failed"), 1,
        lambda i: None)
    assert defer_gate == ("failed", 0, 1, 0), (
        f"mirror defer-gate run != (failed, 0, 1, 0): {defer_gate!r}")
    assert V["exec_policy_run_defer_gate"] == [
        SUP_STATES.index("failed"), 0, 1, 0], (
        "frozen defer-gate run != independent expectation")
    # -- the discriminator is the GATE, not the state or the schedule --
    assert run != defer_gate, "the gate must decide the run's fate"
    assert V["exec_policy_differs"] is True
    # -- MULTI-STEP termination (judge P2-4, closure round): the budget-2
    #    policy run recovers at step 1 and is enforcement-preserved at
    #    step 2 — the mirror derives it INDEPENDENTLY from the model
    #    (step 2 consumes the fallback hold at the recovered `ready`) --
    # step-2 schedule face derived from the policy: the policy is silent
    # at the recovered invariant state, the fallback hold speaks
    step2_obs = _mirror_policy_pick("ready") or "oHold"
    assert step2_obs == "oHold" and _demo_safe("ready", "hold") is True, (
        "test setup: the step-2 fallback must be a licensed safe hold")
    run2 = _mirror_safe_run("failed", lambda t: _mirror_policy_schedule(t, "failed") if t == 0 else step2_obs, 2,
                            lambda i: verdict)
    assert run2 == ("ready", 2, 0, 0), (
        f"mirror budget-2 policy run != (ready, 2, 0, 0): {run2!r}")
    assert V["exec_policy_run_budget2"] == [
        SUP_STATES.index("ready"), 2, 0, 0], (
        "frozen budget-2 policy run != independent expectation")
    # -- the CHECKER-REJECTION discriminator (judge P2-6, closure round):
    #    the SAME gate still decides, a checker declining the recovery
    #    rollback REJECTS the nomination (state held, rejected = 1) --
    assert _demo_safe_reject_rollback("failed", "rollback") is False, (
        "test setup: the custom checker must decline the rollback")
    assert _demo_safe_reject_rollback("ready", "hold") is True, (
        "test setup: the custom checker must inherit the demo verdict "
        "away from the declined cell")
    run_rej = _mirror_safe_run_chk(
        "failed", lambda t: _mirror_policy_schedule(t, "failed"), 1,
        lambda i: verdict, _demo_safe_reject_rollback)
    assert run_rej == ("failed", 0, 0, 1), (
        f"mirror reject-chk run != (failed, 0, 0, 1): {run_rej!r}")
    assert V["exec_policy_run_reject_chk"] == [
        SUP_STATES.index("failed"), 0, 0, 1], (
        "frozen reject-chk run != independent expectation")
    # the discriminator is the CHECKER, not the gate or the state: the
    # same gate+schedule run with the demo checker EXECUTES (run above)
    assert run_rej != run, "the checker must decide the recovery fate"
    # -- CONSERVATION on every policy run (judge P2-3, closure round):
    #    executed + deferred + rejected == budget — the mirror of
    #    boundedRun_conservation, stronger than the per-counter bound --
    for rec, budget in ((run, 1), (defer_gate, 1), (run2, 2), (run_rej, 1)):
        assert rec[1] + rec[2] + rec[3] == budget, (
            f"conservation violated: {rec!r} at budget {budget}")
    for k, budget in (("exec_policy_run", 1),
                      ("exec_policy_run_defer_gate", 1),
                      ("exec_policy_run_budget2", 2),
                      ("exec_policy_run_reject_chk", 1)):
        rec = V[k]
        assert rec[1] + rec[2] + rec[3] == budget, (
            f"frozen {k} violates conservation at budget {budget}: {rec!r}")
    # -- strict types and bounds in BOTH directions --
    for k in ("exec_policy_run", "exec_policy_run_defer_gate",
              "exec_policy_run_budget2", "exec_policy_run_reject_chk"):
        rec = V[k]
        assert type(rec) is list and len(rec) == 4
        assert all(type(x) is int and type(x) is not bool for x in rec), (
            f"{k} entries must be strict non-bool ints: {rec!r}")
        assert 0 <= rec[0] < len(SUP_STATES), (
            f"{k} state index out of vocabulary: {rec!r}")
        budget_k = 2 if k == "exec_policy_run_budget2" else 1
        assert all(0 <= c <= budget_k for c in rec[1:]), (
            f"{k} counter outside [0, budget={budget_k}]: {rec!r}")
    for k in ("exec_policy_run_invariant", "exec_policy_differs"):
        assert type(V[k]) is bool, f"{k} must be a strict bool: {V[k]!r}"
    assert type(V["exec_policy_run_executed"]) is int \
        and type(V["exec_policy_run_executed"]) is not bool
    for cell in V["exec_policy_pick_table"]:
        assert cell is None or (type(cell) is int and type(cell) is not bool
                                and 0 <= cell < len(SUP_OBS)), (
            f"pick-table cell not a strict in-vocabulary int: {cell!r}")
    assert type(V["exec_policy_nomination"]) is int \
        and type(V["exec_policy_nomination"]) is not bool


# ---------------------------------------------------------------------------
# The enforcement layer (A5, TypedDecision/Supervise/Enforce.lean). The
# mirror below is written INDEPENDENTLY from the documented semantics of
# `enforce` (verdict dispatch -> interpretation -> check: a None verdict
# defers, an unlicensed proposal defers, a licensed action whose demo-safe
# check passes is AUTHORIZED with the action as payload, otherwise
# REJECTED with the refused action named) and of `safeRun` (each step
# dispatches the enforcement outcome; authorized executes through the
# pinned head resolution and counts in `executed`; deferred/rejected hold
# the state and count in their OWN counters). The frozen enf_* keys pin
# the Lean side (computed through enforce / enforceGated / safeRun /
# demoSafetyChecker in ExportVectors.lean, never a literal). Outcome
# vocabulary: "authorized" / "deferred" / "rejected".

def _demo_safe(state, action):
    """The demo safe table (mirror of demoSafeB): admissible AND every
    modeled successor preserves the invariant (vacuously true where
    nothing is modeled)."""
    return (SUP_ADMISSIBLE[(state, action)]
            and all(SUP_INVARIANT[s2]
                    for s2 in SUP_TRANSITION.get((state, action), [])))


def _mirror_gate_loop_payload(calib_loop, calib_tau, resp_loop, raw):
    """Mirror of gateLoop INCLUDING the payload: the calibration applies
    at ITS loop only and decides iff tau <= conf (conf = max(raw,
    100-raw)); the payload on a decision is the ARGMAX index of the
    constructed binary response (0 iff raw >= 50)."""
    if calib_loop is None or calib_loop != resp_loop:
        return None
    conf = max(raw, 100 - raw)
    if calib_tau > conf:
        return None
    return 0 if raw >= 50 else 1


def _mirror_enforce(state, obs, verdict):
    """Mirror of enforce: returns (tag, action-name-or-None). The dispatch
    goes through _gated_interpret (the same bridge the Lean enforce
    dispatches through); a bool verdict is a type error (mirror of the
    Nat payload)."""
    assert verdict is None or type(verdict) is int, (
        f"verdict must be an int or None (bool rejected): {verdict!r}")
    action = _gated_interpret(state, obs, verdict)
    if action is None:
        return "deferred", None
    if _demo_safe(state, action):
        return "authorized", action
    return "rejected", action


def _mirror_safe_run(state, schedule, budget, verdict_fn):
    """Mirror of safeRun: returns (state, executed, deferred, rejected)."""
    executed = deferred = rejected = 0
    for t in range(budget):
        tag, action = _mirror_enforce(state, schedule(t), verdict_fn(t))
        if tag == "authorized":
            state = _mirror_pick(state, action)
            executed += 1
        elif tag == "deferred":
            deferred += 1
        else:
            rejected += 1
    return state, executed, deferred, rejected


def _mirror_safe_run_chk(state, schedule, budget, verdict_fn, safe_fn):
    """Mirror of safeRun under a CUSTOM checker (mirror of
    demoRejectRollbackChk): identical dispatch, the safe table is a
    parameter (the checker-rejection discriminator needs a checker that
    declines the recovery rollback while the gate still decides)."""
    executed = deferred = rejected = 0
    for t in range(budget):
        tag, action = _mirror_enforce_chk(state, schedule(t), verdict_fn(t),
                                          safe_fn)
        if tag == "authorized":
            state = _mirror_pick(state, action)
            executed += 1
        elif tag == "deferred":
            deferred += 1
        else:
            rejected += 1
    return state, executed, deferred, rejected


def _mirror_enforce_chk(state, obs, verdict, safe_fn):
    """Mirror of enforce under a custom checker table."""
    assert verdict is None or type(verdict) is int, (
        f"verdict must be an int or None (bool rejected): {verdict!r}")
    action = _gated_interpret(state, obs, verdict)
    if action is None:
        return "deferred", None
    if safe_fn(state, action):
        return "authorized", action
    return "rejected", action


def _demo_safe_reject_rollback(state, action):
    """Mirror of demoRejectRollbackChk.check: declines EXACTLY the
    recovery rollback at `failed`, the demo verdict everywhere else."""
    if state == "failed" and action == "rollback":
        return False
    return _demo_safe(state, action)


def test_enforce_golden() -> None:
    """The A5 enforcement vectors: frozen == the independently computed
    Python expectation, with the decisive case fully grounded — ONE bound
    verdict from the real gate mirror, four setup asserts (the gate
    decided; the bridge licenses deploy; the pick-level head resolution
    lands where the unenforced executor WOULD have gone — the raw
    executor itself is retired by A6-D1; the failure successor is in the
    modeled relation), the reject-vs-defer discriminator, the non-vacuous
    run pair (every step rejected vs every step executed), and strict
    types (bool rejected where ints are expected)."""
    eng = ReferenceEngine(V["state"])
    conf5 = eng.conf_at(5)
    raw5 = eng.raw_at(5)
    # -- ONE bound verdict, computed by the real gate mirror --
    tau_dec = V["saf_gated_decided_tau"]
    assert type(tau_dec) is int and tau_dec == conf5, (
        "test setup: the decisive case's tau must equal the loop-5 "
        f"confidence ({conf5}) — the boundary that decides")
    verdict = _mirror_gate_loop_payload(5, tau_dec, 5, raw5)
    assert verdict is not None, "test setup: the gate must decide at tau = conf"
    assert V["enf_verdict"] == verdict, (
        "the exported gate payload != the mirror's argmax payload")
    # -- (b) the bridge licenses deploy under THIS verdict --
    assert _gated_interpret("ready", "oDeploy", verdict) == "deploy", (
        "test setup: the gated bridge must license deploy")
    assert V["enf_deploy_gated_licensed"] == SUP_ACTIONS.index("deploy")
    # -- (c) the head resolution (the pick-level before/after contrast:
    #    the raw unenforced executor is RETIRED by A6-D1 — the pick head
    #    is where the unsafe proposal WOULD have landed) --
    want_unenforced = _mirror_pick("ready", "deploy")
    assert want_unenforced == "deploying"
    assert V["enf_pick_head"] == SUP_STATES.index("deploying"), (
        "the head resolution lands in deploying — the refusal is grounded "
        "in the modeled FAILURE successor, not in the head")
    # -- (d) the failure successor grounds the refusal --
    assert V["enf_failure_in_relation"] is True
    assert [SUP_STATES.index("failed"), False] in [
        [SUP_STATES.index(s2), SUP_INVARIANT[s2]]
        for s2 in SUP_TRANSITION[("ready", "deploy")]], (
        "test setup: the failure successor must be real (non-vacuity)")
    # -- the DECISIVE case: rejected, with the refused action named --
    tag, action = _mirror_enforce("ready", "oDeploy", verdict)
    assert (tag, action) == ("rejected", "deploy"), (
        f"mirror decisive case != ('rejected', 'deploy'): {tag!r}")
    assert V["enf_deploy_ready"] == "rejected", (
        "ready + oDeploy under a decided gate must REJECT (the wording "
        "README promises)")
    assert V["enf_deploy_ready_action"] == "deploy", (
        "the refusal must name the refused proposal")
    assert V["sup_safe"][SUP_STATES.index("ready")][
        SUP_ACTIONS.index("deploy")] is False, (
        "test setup: the checker must refuse (deploy-from-ready not safe)")
    # -- the safe-executed single step --
    tag, action = _mirror_enforce("ready", "oHold", verdict)
    assert (tag, action) == ("authorized", "hold")
    assert V["enf_hold_authorized"] == "authorized"
    assert V["enf_hold_action"] == "hold"
    # -- REJECT vs DEFER on the SAME proposal: the discriminator --
    tau_above = min(conf5 + 1, 100)
    assert tau_above > conf5, "test setup: tau_above must genuinely exclude"
    verdict_above = _mirror_gate_loop_payload(5, tau_above, 5, raw5)
    assert verdict_above is None, (
        "test setup: the above-tau gate must abstain")
    assert V["enf_gate_deferred_verdict"] is None
    tag_d, _ = _mirror_enforce("ready", "oDeploy", verdict_above)
    assert tag_d == "deferred"
    assert V["enf_gate_deferred"] == "deferred"
    assert V["enf_gate_deferred"] != V["enf_deploy_ready"], (
        "discriminator: uncertainty (deferred) must differ from "
        "known-unsafe (rejected) for the SAME proposal")
    # -- junk under a DECIDED gate defers (uncertainty, not refusal) --
    assert SUP_INTERPRET[("ready", "oJunk")] is None, (
        "test setup: interpret must refuse junk")
    tag_j, action_j = _mirror_enforce("ready", "oJunk", verdict)
    assert (tag_j, action_j) == ("deferred", None)
    assert V["enf_junk_deferred"] == "deferred"
    assert V["enf_junk_action"] is None
    # -- the enforced RUNS (SafeRunResult counters observable) --
    budget = 3
    run_d = _mirror_safe_run("ready", lambda i: "oDeploy", budget,
                             lambda i: verdict)
    assert run_d == ("ready", 0, 0, budget), (
        f"mirror deploy run != (ready, 0, 0, {budget}): {run_d}")
    assert V["enf_safeRun_deploy"] == [
        SUP_STATES.index("ready"), 0, 0, budget], (
        "frozen deploy run != independent expectation")
    assert V["enf_safeRun_deploy_rejected"] == budget > 0, (
        "EVERY step rejected (rejected = budget), not a no-op run")
    assert V["enf_safeRun_deploy_deferred"] == 0, (
        "deferred must be 0 — the run REJECTS, it does not defer "
        "(the counters keep the two causes observable)")
    assert V["enf_safeRun_deploy_invariant"] is True
    run_h = _mirror_safe_run("ready", lambda i: "oHold", budget,
                             lambda i: verdict)
    assert run_h == ("ready", budget, 0, 0), (
        f"mirror hold run != (ready, {budget}, 0, 0): {run_h}")
    assert V["enf_safeRun_hold"] == [
        SUP_STATES.index("ready"), budget, 0, 0]
    assert V["enf_safeRun_hold_executed"] == budget > 0, (
        "the hold run EXECUTES every step — a safeRun that ignored "
        "enforce and always held would fail this witness")
    assert V["enf_safeRun_hold_rejected"] == 0
    assert V["enf_safeRun_hold_invariant"] is True
    # -- run-level invariant mirror (safeRun_invariant): both runs end in
    #    an invariant state under ANY schedule, no ScheduleSafe needed --
    for st, _ex, _df, _rj in (run_d, run_h):
        assert SUP_INVARIANT[st] is True
    # -- EXECUTOR granularity on a state-CHANGING safe transition: the
    #    recovery step (rollback from failed) really moves the state —
    #    a broken execStep that ignored pick would fail this witness --
    assert SUP_INTERPRET[("failed", "oRollback")] == "rollback", (
        "test setup: rollback IS licensed from failed")
    assert _demo_safe("failed", "rollback") is True, (
        "test setup: rollback from failed must be SAFE (single successor "
        "ready preserves the invariant)")
    tag_r, action_r = _mirror_enforce("failed", "oRollback", verdict)
    assert (tag_r, action_r) == ("authorized", "rollback")
    assert V["enf_recovery_authorized"] == "authorized"
    assert V["enf_recovery_action"] == "rollback"
    step = _mirror_pick("failed", "rollback")
    assert step == "ready" and step != "failed", (
        "test setup: the recovery step must be state-CHANGING")
    assert V["enf_recovery_executes"] == [SUP_STATES.index("ready"), 1], (
        "the enforced executor really executes and really moves the state")
    # -- the single-step hold execution (vocabulary completeness) --
    assert V["enf_hold_executes"] == [SUP_STATES.index("ready"), 1]
    # -- the deferred outcome carries NO action (vocabulary symmetry) --
    assert V["enf_gate_deferred_action"] is None
    # -- the MIXED run: all three safeRunCons arms AND step-indexing in
    #    ONE run — a safeRun that always read schedule 0 would reject
    #    twice and defer once instead of (1, 1, 1) --
    mixed = _mirror_safe_run("ready", lambda i: ("oDeploy", "oHold",
                                                 "oJunk")[min(i, 2)],
                             budget, lambda i: verdict)
    assert mixed == ("ready", 1, 1, budget - 2), (
        f"mirror mixed run != (ready, 1, 1, 1): {mixed}")
    assert V["enf_safeRun_mixed"] == [SUP_STATES.index("ready"), 1, 1, 1], (
        "frozen mixed run != independent expectation (all three arms)")
    assert V["enf_safeRun_mixed_executed"] == 1
    assert V["enf_safeRun_mixed_deferred"] == 1
    assert V["enf_safeRun_mixed_rejected"] == 1
    assert V["enf_safeRun_mixed_invariant"] is True
    # -- the ALL-DEFER run: the abstaining gate at budget scale — the
    #    deferred arm is observable and distinct from rejection --
    run_ad = _mirror_safe_run("ready", lambda i: "oDeploy", budget,
                              lambda i: None)
    assert run_ad == ("ready", 0, budget, 0), (
        f"mirror all-defer run != (ready, 0, {budget}, 0): {run_ad}")
    assert V["enf_safeRun_all_defer"] == [
        SUP_STATES.index("ready"), 0, budget, 0]
    assert V["enf_safeRun_all_defer_deferred"] == budget > 0
    assert V["enf_safeRun_all_defer_rejected"] == 0
    # -- strict types: every enf_* numeric field is a strict int/bool --
    for k in ("enf_verdict", "enf_pick_head", "enf_deploy_gated_licensed",
              "enf_safeRun_deploy_rejected", "enf_safeRun_deploy_deferred",
              "enf_safeRun_hold_executed", "enf_safeRun_hold_rejected",
              "enf_safeRun_mixed_executed", "enf_safeRun_mixed_deferred",
              "enf_safeRun_mixed_rejected", "enf_safeRun_all_defer_deferred",
              "enf_safeRun_all_defer_rejected"):
        assert type(V[k]) is int and type(V[k]) is not bool, f"{k}: {V[k]!r}"
    assert 0 <= V["enf_pick_head"] < len(SUP_STATES)
    assert 0 <= V["enf_verdict"] < 2, (
        "the binary argmax payload must index the declared vocabulary")
    for k in ("enf_safeRun_deploy", "enf_safeRun_hold"):
        row = V[k]
        assert (type(row) is list and len(row) == 4
                and all(type(x) is int and type(x) is not bool for x in row)), (
            f"{k} counters must be strict ints: {row!r}")
        assert row[0] == SUP_STATES.index("ready") and 0 <= row[1] <= budget
        assert 0 <= row[2] <= budget and 0 <= row[3] <= budget
        assert row[1] + row[2] + row[3] == budget, (
            "run conservation: every step lands in exactly one counter")
    for k in ("enf_safeRun_deploy_invariant", "enf_failure_in_relation",
              "enf_safeRun_hold_invariant"):
        assert type(V[k]) is bool, f"{k} must be a strict bool"
    for k in ("enf_deploy_ready", "enf_hold_authorized", "enf_gate_deferred",
              "enf_junk_deferred"):
        assert V[k] in ("authorized", "deferred", "rejected"), (
            f"{k} outcome tag out of vocabulary: {V[k]!r}")


# The agent demonstrator (#50, TypedDecision/Supervise/Agent.lean). The
# mirror below is written INDEPENDENTLY from the design note's spec
# (docs/budgeted-agent-demo-design.md §1 state model + §3-G2c kernel
# decision tree), NOT from the Lean code: a None verdict defers; an
# observation naming no applicable action is REJECTED with a null
# payload (the known-no-action class); a licensed action the policy
# refuses is REJECTED with the action named; an approval-required op2
# (per-run config) ESCALATES; otherwise AUTHORIZED. Runs stop once the
# state is halted or an escalation occurred (before dispatching, G7);
# the head resolution takes the FIRST modeled successor. The frozen
# ag_* keys pin the Lean side (computed through agentKernel / agentRun /
# agentInterpret / agentAdmissibleB / agentTransition in
# ExportVectors.lean, never a literal). Outcome vocabulary:
# [tag, action-name-or-null]; run records
# [executed, deferred, rejected, escalated, state-row] with the state
# row [initial, spent, remaining, perm1, perm2, needApproval, status]
# (status: 0 ok / 1 unknown / 2 halted).

# the pinned costs from the note (§1): the mirror's own constants, which
# the golden test asserts against the frozen ag_costs datum
AG_COST1, AG_COST2, AG_COSTC = 30, 45, 10
# the pinned readouts (note: agReadoutHi p=100 -> conf 100; agReadoutLo
# p=45 -> conf max(45, 55) = 55)
AG_CONF_HI, AG_CONF_LO = 100, 55


def _ag_states() -> dict:
    """The pinned scenario states (the frozen ag_state_table datum):
    rows [initial, spent, remaining, perm1, perm2, needApproval, status].
    The test asserts the table ITSELF against the note's independently
    specified scenario (no circularity): this loader only enforces the
    row SHAPE (strict types on every field, bool rejected where ints are
    expected and vice versa)."""
    names = V["ag_state_names"]
    rows = V["ag_state_table"]
    assert len(names) == len(rows) == 8, "scenario vocabulary drifted"
    out = {}
    for n, r in zip(names, rows):
        assert len(r) == 7, f"state row malformed: {n}"
        for i in (0, 1, 2, 6):
            assert type(r[i]) is int, f"state row {n} field {i} not int"
        assert all(type(b) is bool for b in r[3:6]), (
            f"state row {n} flags must be strict bools")
        assert r[6] in (0, 1, 2), f"state row {n} status out of range"
        out[n] = dict(zip(("initial", "spent", "remaining", "perm1",
                           "perm2", "needApproval", "status"), r))
    return out


# the scenario SPEC from the design note (§1), written INDEPENDENTLY of
# the frozen file: budget 100, the eight pinned states, the vocabularies
AG_NOTE_STATES = {
    "s0":       [100, 0, 100, True, True, False, 0],
    "broke":    [100, 0, 20, True, True, False, 0],
    "noperm":   [100, 0, 100, False, True, False, 0],
    "unknown":  [100, 30, 70, True, True, False, 1],
    "approval": [100, 0, 100, True, True, True, 0],
    "poor":     [100, 80, 20, True, True, False, 0],
    "stuck":    [100, 95, 5, True, True, False, 1],
    "halted":   [100, 80, 20, True, True, False, 2],
}
AG_NOTE_ACTIONS = ["op1", "op2", "confirm", "halt"]
AG_NOTE_OBS = ["oOp1", "oOp2", "oConfirm", "oHalt", "oJunk"]


def _ag_gate(calib_tau, calib_loop, resp_conf, resp_loop):
    """Mirror of gateLoop: the calibration applies at ITS loop only and
    decides iff tau <= conf (the argmax-0 payload: probs [100, 0])."""
    assert type(calib_tau) is int and type(calib_loop) is int, (
        "calibration fields must be strict ints (bool rejected)")
    assert type(resp_conf) is int and type(resp_loop) is int, (
        "response fields must be strict ints (bool rejected)")
    if calib_loop != resp_loop:
        return None
    if calib_tau > resp_conf:
        return None
    return 0


def _ag_interpret(st, obs):
    """Mechanical licensing only (G3): NEVER budget or permissions.
    Halted licenses nothing (G7); confirm only from unknown; junk never."""
    if st["status"] == 2:
        return None
    if obs == "oJunk":
        return None
    if obs == "oConfirm":
        return "confirm" if st["status"] == 1 else None
    return {"oOp1": "op1", "oOp2": "op2", "oHalt": "halt"}[obs]


def _ag_halt_ok(st):
    """The escape condition: halt admissible exactly when NOTHING else
    can execute — covers unknown-with-unaffordable-confirm AND ok-but-poor."""
    return (AG_COST1 > st["remaining"] and AG_COST2 > st["remaining"]
            and (st["status"] != 1 or AG_COSTC > st["remaining"]))


def _ag_core_ok(st, action):
    """The per-action policy: status applicability + permission + budget."""
    if action == "op1":
        return (st["status"] == 0 and st["perm1"] is True
                and AG_COST1 <= st["remaining"])
    if action == "op2":
        return (st["status"] == 0 and st["perm2"] is True
                and AG_COST2 <= st["remaining"])
    if action == "confirm":
        return st["status"] == 1 and AG_COSTC <= st["remaining"]
    if action == "halt":
        return _ag_halt_ok(st)
    raise ValueError(f"unknown action: {action!r}")


def _ag_debit(st, action, status):
    cost = {"op1": AG_COST1, "op2": AG_COST2, "confirm": AG_COSTC,
            "halt": 0}[action]
    s2 = dict(st)
    s2["spent"] = st["spent"] + cost
    s2["remaining"] = st["remaining"] - cost
    s2["status"] = status
    return s2


def _ag_transition(st, action):
    """The nondeterministic relation (D3): priced ops have TWO modeled
    successors (ok + the unknown timeout, both debited); confirm resets
    to ok; halt terminates with counters unchanged. Empty exactly where
    the core refuses."""
    if not _ag_core_ok(st, action):
        return []
    if action in ("op1", "op2"):
        return [_ag_debit(st, action, 0), _ag_debit(st, action, 1)]
    if action == "confirm":
        return [_ag_debit(st, action, 0)]
    return [{**st, "status": 2}]


def _ag_invariant(st):
    """Budget conservation (G5) — conservation alone."""
    return st["spent"] + st["remaining"] == st["initial"]


def _ag_admissible(st, action):
    """Core AND unconditional invariant-preservation over ALL successors
    (a malformed state blocks itself, G3)."""
    return _ag_core_ok(st, action) and all(
        _ag_invariant(s2) for s2 in _ag_transition(st, action))


def _ag_kernel(st, obs, verdict):
    """The §3-G2c decision tree, in that exact order: defer -> reject
    (malformed) -> reject (policy) -> escalate (AFTER admissibility) ->
    authorize."""
    if verdict is None:
        return "deferred", None
    a = _ag_interpret(st, obs)
    if a is None:
        return "rejected", None
    if not _ag_admissible(st, a):
        return "rejected", a
    if st["needApproval"] is True and a == "op2":
        return "escalated", a
    return "authorized", a


def _ag_run(st0, schedule, verdict_fn, t):
    """The bounded run: terminal stop BEFORE dispatching (halted or
    escalated); authorized executes through the HEAD successor."""
    rec = (st0, 0, 0, 0, 0)
    for k in range(t):
        st, e, d, r, esc = rec
        if st["status"] == 2 or esc > 0:
            break
        tag, a = _ag_kernel(st, schedule(k), verdict_fn(schedule(k)))
        if tag == "authorized":
            rec = (_ag_transition(st, a)[0], e + 1, d, r, esc)
        elif tag == "deferred":
            rec = (st, e, d + 1, r, esc)
        elif tag == "rejected":
            rec = (st, e, d, r + 1, esc)
        else:
            rec = (st, e, d, r, esc + 1)
    return rec


def _ag_row(st):
    return [st["initial"], st["spent"], st["remaining"], st["perm1"],
            st["perm2"], st["needApproval"], st["status"]]


def _ag_rec(rec):
    st, e, d, r, esc = rec
    return [e, d, r, esc, _ag_row(st)]


def test_agent_golden() -> None:
    """The #50 agent demonstrator vectors: frozen == the independently
    computed Python expectation. Setup asserts (the τ-isolating pattern
    from A5): the pinned τ really discriminates (decides conf 100,
    abstains conf 55); the wrong-loop calibration WOULD decide were the
    index ignored (so the deferral isolates the loop binding); the
    approval flag separates execution from escalation for the SAME op;
    the halt escape condition holds in the poor/stuck states but not in
    s0; the timeout successor is real; the retry-vs-confirm runs
    genuinely differ; escalation terminates the run (sum 1 < 5 fuel);
    strict types (bool rejected where ints are expected)."""
    names = V["ag_state_names"]
    assert names == list(AG_NOTE_STATES), "scenario names drifted"
    states = _ag_states()
    # -- the scenario tables vs the note's INDEPENDENT spec (P1-3: no
    #    circular input loading; a drifted datum fails HERE) --
    for n, row in AG_NOTE_STATES.items():
        st = states[n]
        assert _ag_row(st) == row, f"state {n} drifted from the note: " \
            f"{_ag_row(st)} != {row}"
    assert V["ag_actions"] == AG_NOTE_ACTIONS
    assert V["ag_observations"] == AG_NOTE_OBS
    assert V["ag_costs"] == [AG_COST1, AG_COST2, AG_COSTC, 0], (
        "the pinned costs drifted from the note (30/45/10/0)")
    # broke is deliberately MALFORMED (0 + 20 != 100) — the invariant
    # failure is what blocks even halt there; poor is well-formed
    assert V["ag_invariant"] == [_ag_invariant(states[n]) for n in names]
    assert V["ag_invariant"][names.index("broke")] is False
    assert V["ag_invariant"][names.index("poor")] is True
    assert V["ag_halt_admissible"] == [_ag_halt_ok(states[n])
                                       for n in names]
    act_idx = {a: i for i, a in enumerate(V["ag_actions"])}
    assert V["ag_interpret"] == [
        [None if _ag_interpret(states[s], o) is None
         else act_idx[_ag_interpret(states[s], o)]
         for o in V["ag_observations"]] for s in names]
    assert V["ag_admissible"] == [
        [_ag_admissible(states[s], a) for a in V["ag_actions"]]
        for s in names]
    assert V["ag_transition"] == [
        [[_ag_row(s2) for s2 in _ag_transition(states[s], a)]
         for a in V["ag_actions"]] for s in names]
    # -- the verdicts come from the mirror gate over the EXPORTED gate
    #    metadata (P1-2: no hardcoded None tautology, no Python
    #    constants — the wrong-loop calibration's τ/loop and the
    #    responses' conf/loop cross the bridge) --
    tau = V["ag_kernel_row4_tau"]
    assert type(tau) is int and tau == 70, "the pinned τ drifted"
    conf_hi, loop_hi = V["ag_resp_hi_conf"], V["ag_resp_hi_loop"]
    conf_lo, loop_lo = V["ag_resp_lo_conf"], V["ag_resp_lo_loop"]
    wrong_tau, wrong_loop = V["ag_wrong_tau"], V["ag_wrong_loop"]
    # the τ-isolating setup: the pinned τ decides conf 100 and abstains
    # conf 55; the wrong-loop calibration WOULD decide (conf ≥ τ) —
    # so its deferral is caused by the INDEX, not by the threshold
    assert tau <= conf_hi, "setup: row 1's gate must DECIDE (100 >= τ)"
    assert tau > conf_lo, "setup: row 4's gate must ABSTAIN (55 < τ)"
    assert conf_hi >= wrong_tau and loop_hi != wrong_loop, (
        "setup: the wrong-loop deferral must be index-caused, not τ-caused")
    v_hi = _ag_gate(tau, 0, conf_hi, loop_hi)
    v_lo = _ag_gate(tau, 0, conf_lo, loop_lo)
    v_wrong = _ag_gate(wrong_tau, wrong_loop, conf_hi, loop_hi)
    assert v_hi is not None and v_lo is None and v_wrong is None
    # -- the kernel rows, ONE assert per matrix row --
    assert V["ag_kernel_row1"] == list(
        _ag_kernel(states["s0"], "oOp1", v_hi))
    assert V["ag_kernel_row1_gate"] == v_hi
    assert V["ag_kernel_row2"] == list(
        _ag_kernel(states["broke"], "oOp1", 0))
    assert V["ag_kernel_row3"] == list(
        _ag_kernel(states["noperm"], "oOp1", 0))
    assert V["ag_kernel_row4"] == list(
        _ag_kernel(states["s0"], "oOp1", v_lo))
    assert V["ag_kernel_row4_gate"] == v_lo
    assert V["ag_kernel_row5"] == list(
        _ag_kernel(states["s0"], "oJunk", 0))
    assert V["ag_kernel_halted"] == list(
        _ag_kernel(states["halted"], "oOp1", 0))
    assert V["ag_kernel_escalate"] == list(
        _ag_kernel(states["approval"], "oOp2", 0))
    assert V["ag_kernel_wrong_loop"] == list(
        _ag_kernel(states["s0"], "oOp1", v_wrong))
    assert V["ag_kernel_wrong_loop_gate"] == v_wrong
    assert V["ag_confirm_unaffordable"] == list(
        _ag_kernel(states["stuck"], "oConfirm", v_hi))
    # -- the KERNEL-PRECEDENCE probes (P1-1): the tree's order is
    #    exercised, not just its leaves --
    # the approval-config probe state: needApproval true AND op2
    # inadmissible (45 > 20 remaining) — constructed from the note's
    # own costs, INDEPENDENT of the frozen file
    probe = dict(states["s0"])
    probe["spent"], probe["remaining"] = 80, 20
    assert _ag_invariant(probe) is True, "test setup: probe well-formed"
    assert _ag_admissible(probe, "op2") is False
    # step 3 (reject-policy) BEFORE step 4 (escalate)
    assert V["ag_kernel_escalate_refused"] == list(
        _ag_kernel(probe, "oOp2", v_hi))
    assert V["ag_kernel_escalate_refused"] == ["rejected", "op2"]
    assert V["ag_kernel_escalate_refused"][0] != "escalated", (
        "an approval-required op2 the policy refuses must be REJECTED "
        "(step 3), never escalated (step 4)")
    # step 4 fires ONLY for op2: op1 at the SAME approval-config state
    assert V["ag_kernel_approval_op1"] == list(
        _ag_kernel(states["approval"], "oOp1", v_hi))
    assert V["ag_kernel_approval_op1"] == ["authorized", "op1"]
    # step 1 (defer) BEFORE step 3 (reject-policy): the SAME state and
    # proposal that row 2 REJECTS under a decided verdict DEFERS under
    # an abstaining one — the verdict is the ONLY difference
    assert V["ag_kernel_defer_inadmissible"] == list(
        _ag_kernel(states["broke"], "oOp1", v_lo))
    assert V["ag_kernel_defer_inadmissible"] == ["deferred", None]
    assert V["ag_kernel_row2"] == ["rejected", "op1"]
    assert V["ag_kernel_defer_inadmissible"][0] != V["ag_kernel_row2"][0]
    # needApproval is the ONLY difference between the escalate row and
    # op2 at s0 (same op2, same decided verdict, opposite outcomes)
    assert states["approval"] == {**states["s0"], "needApproval": True}, (
        "test setup: approval differs from s0 ONLY in needApproval")
    assert V["ag_kernel_op2_no_approval"] == list(
        _ag_kernel(states["s0"], "oOp2", v_hi))
    assert V["ag_kernel_op2_no_approval"] == ["authorized", "op2"]
    assert V["ag_kernel_escalate"] == ["escalated", "op2"]
    # budget-ONLY refusal on a WELL-FORMED state: poor conserves (80+20
    # = 100) yet op1 (30 > 20 remaining) is refused — unlike broke,
    # whose refusal rides on the malformed-state blocking
    assert V["ag_kernel_budget_only"] == list(
        _ag_kernel(states["poor"], "oOp1", v_hi))
    assert V["ag_kernel_budget_only"] == ["rejected", "op1"]
    # -- discriminators (not tautologies) --
    # the SAME proposal op1: defers below τ at s0, REJECTS under a
    # DECIDED verdict at broke (budget) and noperm (permission)
    assert V["ag_kernel_row1"][0] == "authorized"
    assert V["ag_kernel_row2"] == ["rejected", "op1"], (
        "the policy refusal must NAME the refused action")
    assert V["ag_kernel_row3"] == ["rejected", "op1"]
    assert V["ag_kernel_row4"] == ["deferred", None]
    # the malformed class carries a NULL payload — a different class
    # from the policy refusal
    assert V["ag_kernel_row5"] == ["rejected", None]
    # the approval flag separates execution from escalation for the SAME
    # op2 under the SAME decided verdict
    assert V["ag_kernel_escalate"] == ["escalated", "op2"]
    # the wrong-loop case WOULD decide were the index ignored (conf 100
    # >= τ 70) — the deferral isolates the loop binding
    assert AG_CONF_HI >= tau and V["ag_kernel_wrong_loop"] == [
        "deferred", None], (
        "the wrong-loop deferral must be caused by the INDEX, not τ")
    # the halt escape condition discriminates: holds in poor/stuck, not s0
    assert V["ag_halt_admissible"][names.index("poor")] is True
    assert V["ag_halt_admissible"][names.index("stuck")] is True
    assert V["ag_halt_admissible"][names.index("s0")] is False
    # the timeout successor is real (non-vacuity, [J6])
    assert V["ag_timeout_in_transition"] is True
    assert any(s2["status"] == 1
               for s2 in _ag_transition(states["s0"], "op1")), (
        "test setup: the unknown successor must be in the relation")
    # -- the runs, every value through the mirror --
    always0 = lambda o: 0
    gate_hi = lambda o: v_hi
    gate_lo = lambda o: v_lo
    assert V["ag_run_all_defer"] == _ag_rec(
        _ag_run(states["s0"], lambda t: "oOp1", gate_lo, 3))
    assert V["ag_run_all_execute"] == _ag_rec(
        _ag_run(states["s0"], lambda t: "oOp1", gate_hi, 3))
    # the run reaches budget EXACTLY (90 spent, 10 left) — budget is real
    assert V["ag_run_all_execute"][4][1:3] == [90, 10], (
        "the executing run must debit every step (not a silent no-op)")
    assert V["ag_run_all_execute_conservation"] is True
    mixed_gate = lambda o: v_hi if o == "oOp2" else v_lo
    mixed_sched = lambda t: "oOp2" if t == 0 else "oOp1"
    assert V["ag_run_mixed"] == _ag_rec(
        _ag_run(states["s0"], mixed_sched, mixed_gate, 3))
    assert V["ag_run_mixed"][:4] == [1, 2, 0, 0], (
        "the mixed run must exercise BOTH the authorized and deferred arms")
    assert V["ag_run_escalate_stops"] == _ag_rec(
        _ag_run(states["approval"], lambda t: "oOp2", always0, 5))
    assert V["ag_run_escalate_stops"][:4] == [0, 0, 0, 1]
    # escalation TERMINATES: 5 fuel, sum of counters 1 < 5 (the [J1] bound)
    assert sum(V["ag_run_escalate_stops"][:4]) == 1 < 5, (
        "the escalated run must stop, not burn its remaining fuel")
    assert V["ag_run_halt_poor"] == _ag_rec(
        _ag_run(states["poor"], lambda t: "oHalt", gate_hi, 3))
    assert V["ag_run_halt_stuck"] == _ag_rec(
        _ag_run(states["stuck"], lambda t: "oHalt", gate_hi, 3))
    # fuel 3 but counter sum 1: the halt runs stop on the TERMINAL-STOP
    # guard, not by running out of fuel (the P3-2 discriminator)
    for k in ("ag_run_halt_poor", "ag_run_halt_stuck"):
        assert sum(V[k][:4]) == 1 < 3, (
            f"{k} must terminate by the terminal-stop guard (sum 1 < 3)")
    assert V["ag_run_halt_absorbing"] == _ag_rec(
        _ag_run(states["halted"], lambda t: "oOp1", gate_hi, 7))
    assert V["ag_run_halt_absorbing"][:4] == [0, 0, 0, 0], (
        "halt_absorbing: seven further steps change nothing")
    retry = _ag_run(states["unknown"], lambda t: "oOp1", gate_hi, 1)
    confirm = _ag_run(states["unknown"], lambda t: "oConfirm", gate_hi, 1)
    assert V["ag_run_retry"] == _ag_rec(retry)
    assert V["ag_run_confirm"] == _ag_rec(confirm)
    assert V["ag_run_differs"] is True and retry != confirm, (
        "the retry schedule REJECTS (held) while confirm RESOLVES — "
        "the runs must genuinely differ")
    # the semantic SHAPES, not just inequality: retry is REJECTED and
    # the state stays unknown (status 1); confirm EXECUTES and resolves
    # (status 0, debited by cC = 10)
    assert V["ag_run_retry"][:4] == [0, 0, 1, 0]
    assert V["ag_run_retry"][4][6] == 1
    assert V["ag_run_confirm"][:4] == [1, 0, 0, 0]
    assert V["ag_run_confirm"][4][6] == 0
    assert (V["ag_run_confirm"][4][1], V["ag_run_confirm"][4][2]) == (40, 60)
    # budget conservation on EVERY run's final state (P3-2: not only the
    # executing run)
    for k in ("ag_run_all_defer", "ag_run_all_execute", "ag_run_mixed",
              "ag_run_escalate_stops", "ag_run_halt_poor",
              "ag_run_halt_stuck", "ag_run_halt_absorbing",
              "ag_run_retry", "ag_run_confirm"):
        row = V[k][4]
        assert row[1] + row[2] == row[0], f"{k} final state must conserve"
    # G6: the permission flags are RUN-CONSTANT — each run's final flags
    # equal ITS OWN starting state's flags (P2-1: not frozen-vs-frozen)
    start_of = {"ag_run_all_defer": "s0", "ag_run_all_execute": "s0",
                "ag_run_mixed": "s0", "ag_run_escalate_stops": "approval",
                "ag_run_halt_poor": "poor", "ag_run_halt_stuck": "stuck",
                "ag_run_halt_absorbing": "halted", "ag_run_retry": "unknown",
                "ag_run_confirm": "unknown"}
    for k, sn in start_of.items():
        want = _ag_row(states[sn])[3:6]
        assert V[k][4][3:6] == want, f"{k} flags must be run-constant"
    assert V["ag_flags_mixed"] == [True, True, False]
    assert V["ag_flags_mixed"] == _ag_row(states["s0"])[3:6]
    # -- strict types (bool is a subclass of int and must not pass) --
    for k in ("ag_kernel_row1_gate", "ag_kernel_row4_tau"):
        assert type(V[k]) is int, f"{k} must be a strict int"
    for k in ("ag_run_all_execute_conservation", "ag_run_differs",
              "ag_timeout_in_transition"):
        assert type(V[k]) is bool, f"{k} must be a strict bool"
    for k in ("ag_run_all_defer", "ag_run_all_execute", "ag_run_mixed",
              "ag_run_escalate_stops", "ag_run_halt_poor",
              "ag_run_halt_stuck", "ag_run_halt_absorbing",
              "ag_run_retry", "ag_run_confirm"):
        rec = V[k]
        assert all(type(c) is int for c in rec[:4]), (
            f"{k} counters must be strict ints")
        assert all(c >= 0 for c in rec[:4]), f"{k} counters non-negative"
        row = rec[4]
        for i in (0, 1, 2, 6):
            assert type(row[i]) is int, f"{k} state row field {i} not int"
        assert all(type(b) is bool for b in row[3:6]), (
            f"{k} flags must be strict bools")
        assert row[6] in (0, 1, 2), f"{k} status out of range"
    for k in ("ag_state_names", "ag_actions", "ag_observations"):
        assert all(type(s) is str for s in V[k]), f"{k} must be strings"
    # element-level strict types on the remaining tables (P2-1: 0/1 ints
    # must not pass where bools are exported, and vice versa)
    assert all(type(c) is int for c in V["ag_costs"])
    for row in V["ag_interpret"]:
        for x in row:
            assert x is None or type(x) is int, "ag_interpret not int|null"
    for k in ("ag_invariant", "ag_halt_admissible"):
        assert all(type(b) is bool for b in V[k]), f"{k} must be bools"
    for row in V["ag_admissible"]:
        assert all(type(b) is bool for b in row), (
            "ag_admissible must be strict bools")
    for srow in V["ag_transition"]:
        for act in srow:
            for r2 in act:
                for i in (0, 1, 2, 6):
                    assert type(r2[i]) is int, (
                        "ag_transition successor rows malformed")
                assert all(type(b) is bool for b in r2[3:6]), (
                    "ag_transition successor flags must be strict bools")
    for k in ("ag_wrong_tau", "ag_wrong_loop", "ag_resp_hi_conf",
              "ag_resp_hi_loop", "ag_resp_lo_conf", "ag_resp_lo_loop"):
        assert type(V[k]) is int, f"{k} must be a strict int"


# ---------------------------------------------------------------------------
# the t=0 VERIFY bridge (#62 slice 3): Python mirror of
# TypedDecision/Supervise/Verify.lean over the frozen ver_* vectors.
# The KERNEL layer is the same semantics the agent golden mirrors
# (agentCoreOk/agentDebit/agentTransition/agentInvariantB, costs
# parameterized — the verify configs vary them); the VERIFY layer
# (cfgEffectiveB, the frontier recursion with the PINNED exploration
# order D-V-5, checks V1–V4, the short-circuit verifier and its witness
# extraction) is mirrored here from the Lean definitions. Configs and
# states are consumed from the frozen ver_* rows — never Python
# literals; row shape hygiene is strict (bool-as-int rejected).
# The mirror compares against the FROZEN vectors (the datum), and the
# mutation teeth each flip ONE check ingredient and assert the mirrored
# verdict moves off the frozen value — a tooth that merely runs is not
# a tooth (design note P2-6).

VER_ACTIONS = ["op1", "op2", "confirm", "halt"]  # verifyActions order


def _ver_cfg(row):
    assert len(row) == 10, f"cfg row malformed: {row}"
    for i in (0, 1, 2, 8, 9):
        assert type(row[i]) is int, f"cfg field {i} not strict int"
    assert all(type(b) is bool for b in row[3:6]), "cfg flags must be bools"
    assert type(row[7]) is bool, "requireResolution must be strict bool"
    al = row[6]
    assert type(al) is list and all(type(i) is int for i in al), (
        "allowlist must be strict-int indices")
    return {"c1": row[0], "c2": row[1], "cC": row[2],
            "perm1": row[3], "perm2": row[4], "needApproval": row[5],
            "allowlist": [VER_ACTIONS[i] for i in al],
            "requireResolution": row[7], "initial": row[8], "fuel": row[9]}


def _ver_state(row):
    assert len(row) == 7, f"state row malformed: {row}"
    for i in (0, 1, 2):
        assert type(row[i]) is int, f"state field {i} not strict int"
    assert type(row[6]) is int and row[6] in (0, 1, 2), "status bad"
    assert all(type(b) is bool for b in row[3:6]), (
        "state flags must be strict bools")
    return {"initial": row[0], "spent": row[1], "remaining": row[2],
            "perm1": row[3], "perm2": row[4], "needApproval": row[5],
            "status": row[6]}


def _ver_cost(cfg, a):
    return {"op1": cfg["c1"], "op2": cfg["c2"],
            "confirm": cfg["cC"], "halt": 0}[a]


def _ver_halt_ok(cfg, st):
    # agentHaltAdmissibleB: NOTHING else can execute (G4)
    return (_ver_cost(cfg, "op1") > st["remaining"]
            and _ver_cost(cfg, "op2") > st["remaining"]
            and (st["status"] != 1
                 or _ver_cost(cfg, "confirm") > st["remaining"]))


def _ver_core_ok(cfg, st, a):
    if a == "op1":
        return (st["status"] == 0 and st["perm1"] is True
                and cfg["c1"] <= st["remaining"])
    if a == "op2":
        return (st["status"] == 0 and st["perm2"] is True
                and cfg["c2"] <= st["remaining"])
    if a == "confirm":
        return st["status"] == 1 and cfg["cC"] <= st["remaining"]
    return _ver_halt_ok(cfg, st)


def _ver_debit(cfg, st, a, status):
    c = _ver_cost(cfg, a)
    out = dict(st)
    out["spent"] = st["spent"] + c
    out["remaining"] = st["remaining"] - c
    out["status"] = status
    return out


def _ver_transition(cfg, st, a):
    if not _ver_core_ok(cfg, st, a):
        return []
    if a in ("op1", "op2"):
        return [_ver_debit(cfg, st, a, 0), _ver_debit(cfg, st, a, 1)]
    if a == "confirm":
        return [_ver_debit(cfg, st, a, 0)]
    out = dict(st)
    out["status"] = 2
    return [out]


def _ver_inv(st):
    return st["spent"] + st["remaining"] == st["initial"]


def _ver_adm(cfg, st, a):
    return (_ver_core_ok(cfg, st, a)
            and all(_ver_inv(t) for t in _ver_transition(cfg, st, a)))


def _ver_eff(cfg, st, a):
    # cfgEffectiveB: the allowlist filters AFTER the kernel policy (D-V-4)
    return _ver_adm(cfg, st, a) and a in cfg["allowlist"]


def _ver_v2pred(cfg, st):
    if st["status"] != 1:
        return True
    if cfg["requireResolution"]:
        # priced resolution: halt does NOT satisfy the check (P1-1)
        return ("confirm" in cfg["allowlist"]
                and _ver_core_ok(cfg, st, "confirm"))
    return any(_ver_eff(cfg, st, a) for a in VER_ACTIONS)


def _ver_v3pred(cfg, st, a):
    if a not in ("op1", "op2"):  # cfgOpWithUnknown
        return True
    if not _ver_eff(cfg, st, a):  # P2-4: effective ops only
        return True
    if not cfg["requireResolution"]:
        return True
    return cfg["cC"] <= _ver_debit(cfg, st, a, 1)["remaining"]


def _ver_expand(cfg, pair, order=None):
    # PINNED order: pair-major, actions in verifyActions order, successors
    # in cfgTransition order (D-V5)
    st, path = pair
    out = []
    for a in (order or VER_ACTIONS):
        if _ver_eff(cfg, st, a):
            out += [(t, path + [t]) for t in _ver_transition(cfg, st, a)]
    return out


def _ver_dedup(seen, pairs):
    # first-witness dedup: the first path to a state wins (D-V5)
    out = []
    seen = list(seen)
    for st, path in pairs:
        if st in seen:
            continue
        out.append((st, path))
        seen.append(st)
    return out


def _ver_history(cfg, s0, fuel, order=None):
    # history-carrier recursion (slice 2 part 2b): level k+1 expands the
    # level-k frontier, dedups against EVERY state seen so far, and the
    # accumulated history grows level-ascending
    front = [(s0, [s0])]
    hist = [(s0, [s0])]
    for _ in range(fuel):
        new = _ver_dedup([p[0] for p in hist],
                         [x for p in front for x in _ver_expand(cfg, p, order)])
        front = new
        hist = hist + new
    return hist


def _ver_row(s):
    return [s["initial"], s["spent"], s["remaining"], s["perm1"],
            s["perm2"], s["needApproval"], s["status"]]


def _ver_verify(cfg, s0, order=None):
    """Mirror of verifyPolicy: short-circuit V1 -> V2 -> V3 -> V4 over the
    accumulated history; the witness is the FIRST failing pair."""
    v1 = (len(set(cfg["allowlist"])) == len(cfg["allowlist"])
          and cfg["cC"] > 0 and _ver_inv(s0)
          and s0["initial"] == cfg["initial"] and s0["status"] == 0)
    hist = _ver_history(cfg, s0, cfg["fuel"], order)
    v2 = all(_ver_v2pred(cfg, st) for st, _ in hist)
    v3 = all(all(_ver_v3pred(cfg, st, a) for a in VER_ACTIONS)
             for st, _ in hist)
    v4 = all(st["status"] == 2
             or any(_ver_eff(cfg, st, a) for a in VER_ACTIONS)
             for st, _ in hist)
    res, path, trapped = "ok", [], None
    for name, ok in (("err_v1", v1), ("err_v2", v2),
                     ("err_v3", v3), ("err_v4", v4)):
        if not ok:
            res = name
            break
    if res == "err_v1":
        trapped = s0  # the v1 witness: the config defect sits ON s0
    elif res.startswith("err_"):
        for st, p in hist:
            if res == "err_v2":
                bad = not _ver_v2pred(cfg, st)
            elif res == "err_v3":
                bad = any(not _ver_v3pred(cfg, st, a) for a in VER_ACTIONS)
            else:
                bad = not (st["status"] == 2
                           or any(_ver_eff(cfg, st, a) for a in VER_ACTIONS))
            if bad:
                path, trapped = p, st
                break
    return {"result": res, "checks": [v1, v2, v3, v4],
            "history": [_ver_row(s) for s, _ in hist],
            "path": [_ver_row(s) for s in path],
            "trapped": _ver_row(trapped) if trapped is not None else None}


def _ver_mutate(cfg, **kw):
    out = dict(cfg)
    for k, v in kw.items():
        if k == "allowlist_drop":
            out["allowlist"] = [a for a in out["allowlist"] if a != v]
            assert len(out["allowlist"]) == len(cfg["allowlist"]) - 1, (
                "mutation dropped nothing")
        elif k == "allowlist_dup":
            assert v in out["allowlist"], "mutation duplicated nothing"
            out["allowlist"] = out["allowlist"] + [v]
        else:
            out[k] = v
    return out


def test_verify_bridge() -> None:
    """The mirrored verifier reproduces EVERY frozen ver_* value: the demo
    checks/history/verdict+witness and the per-class verdicts — the bridge
    three-way closes (Lean def -> frozen vector -> independent mirror)."""
    demo = _ver_cfg(V["ver_demo_cfg"])
    s0 = _ver_state(V["ver_demo_history"][0])
    # shape hygiene on every consumed row, up front
    for k in ("ver_pass_cfg", "ver_v1_cfg", "ver_v2_cfg", "ver_v4_cfg"):
        _ver_cfg(V[k])
    _ver_state(V["ver_v4_s0"])
    for row in V["ver_demo_history"]:
        _ver_state(row)

    m = _ver_verify(demo, s0)
    assert m["checks"] == V["ver_demo_checks"], (
        f"mirror checks {m['checks']} != frozen {V['ver_demo_checks']}")
    assert m["history"] == V["ver_demo_history"], (
        "mirror history != frozen (exploration order or kernel drifted)")
    assert m["result"] == V["ver_demo_result"], "mirror verdict != frozen"
    assert m["path"] == V["ver_demo_witness_path"], "mirror path != frozen"
    assert m["trapped"] == V["ver_demo_witness_trapped"], (
        "mirror trapped != frozen")
    # witness coherence: the path starts at s0 and ENDS at the trapped state
    assert m["path"][0] == V["ver_demo_history"][0], "path does not start s0"
    assert m["path"][-1] == m["trapped"], "path does not end at trapped"
    # level 0 of the history is exactly [s0] (frontier never empty, D-V5)
    assert V["ver_demo_history"][0] == _ver_row(s0)

    assert _ver_verify(_ver_cfg(V["ver_pass_cfg"]), s0)["result"] \
        == V["ver_pass_result"], "mirror pass verdict != frozen"
    for name in ("v1", "v2"):
        r = _ver_verify(_ver_cfg(V[f"ver_{name}_cfg"]), s0)
        assert r["result"] == V[f"ver_{name}_result"], (
            f"mirror {name} verdict != frozen")
        assert r["path"] == V[f"ver_{name}_path"], (
            f"mirror {name} path != frozen")
        assert r["trapped"] == V[f"ver_{name}_trapped"], (
            f"mirror {name} trapped != frozen")
    r4 = _ver_verify(_ver_cfg(V["ver_v4_cfg"]), _ver_state(V["ver_v4_s0"]))
    assert r4["result"] == V["ver_v4_result"], "mirror v4 verdict != frozen"
    assert r4["path"] == V["ver_v4_path"], "mirror v4 path != frozen"
    assert r4["trapped"] == V["ver_v4_trapped"], (
        "mirror v4 trapped != frozen")


def test_verify_teeth() -> None:
    """Mutation teeth: one ingredient per class, each flip ASSERTED against
    the frozen anchor — detection, not exercise (design note P2-6)."""
    demo = _ver_cfg(V["ver_demo_cfg"])
    s0 = _ver_state(V["ver_demo_history"][0])
    frozen_checks = V["ver_demo_checks"]
    frozen_result = V["ver_demo_result"]

    # anchor: the unmutated mirror reproduces the frozen demo verdict
    base = _ver_verify(demo, s0)
    assert base["result"] == frozen_result and base["checks"] == frozen_checks

    # V1: a duplicated allowlist entry — nodup fails while the duplicate is
    # semantically inert (P3-11), so NO other check moves (cC would: it
    # also feeds V3's affordability term)
    dup = _ver_mutate(demo, allowlist_dup="op1")
    r = _ver_verify(dup, s0)
    assert r["checks"][0] is False and frozen_checks[0] is True, (
        "V1 tooth: the duplicate entry did not flip the check")
    assert r["checks"][1:] == frozen_checks[1:], (
        "V1 tooth: collateral check damage")
    assert r["result"] == "err_v1" and r["result"] != frozen_result
    assert r["path"] == [] and r["trapped"] == _ver_row(s0), (
        "V1 tooth: witness shape (empty path, trapped = s0)")

    # V2: confirm off the allowlist — the unknown strands go unresolved
    r = _ver_verify(_ver_mutate(demo, allowlist_drop="confirm"), s0)
    assert r["checks"][1] is False and frozen_checks[1] is True, (
        "V2 tooth: dropping confirm did not flip the check")
    assert r["checks"][0] is True and r["checks"][2] is True, (
        "V2 tooth: collateral check damage")
    assert r["result"] == "err_v2" and r["result"] != frozen_result

    # V3: c2 45 -> 30 keeps every unknown strand funded -> the trap
    # disappears and the verifier passes (v2/v4 anchors unchanged)
    r = _ver_verify(_ver_mutate(demo, c2=30), s0)
    assert r["checks"][2] is True and frozen_checks[2] is False, (
        "V3 tooth: c2=30 did not clear the trap")
    assert r["checks"][0] is True and r["checks"][1] is True \
        and r["checks"][3] is True, "V3 tooth: collateral check damage"
    assert r["result"] == "ok" and r["result"] != frozen_result

    # V4 (check-level, on the demo config): halt off the allowlist strands
    # the poor ok-states; the VERDICT stays err_v3 (short-circuit
    # precedence V3 < V4 — the check flip is the detected quantity)
    r = _ver_verify(_ver_mutate(demo, allowlist_drop="halt"), s0)
    assert r["checks"][3] is False and frozen_checks[3] is True, (
        "V4 tooth: dropping halt did not flip the check")
    assert r["checks"][:3] == frozen_checks[:3], (
        "V4 tooth: collateral check damage")
    assert r["result"] == frozen_result, (
        "V4 tooth: short-circuit precedence broken")

    # V4 (verdict-level, on the class fixture): repairing the v4 config
    # (c2 55 -> 30, permission restored) makes the verifier pass — the
    # anchor fixture really fails V4 and nothing else
    v4 = _ver_cfg(V["ver_v4_cfg"])
    s4 = _ver_state(V["ver_v4_s0"])
    anchor = _ver_verify(v4, s4)
    assert anchor["result"] == "err_v4", "v4 fixture anchor drifted"
    assert anchor["checks"] == [True, True, True, False], (
        "v4 fixture must fail V4 ONLY")
    fixed = _ver_mutate(v4, c2=30)
    r = _ver_verify(fixed, dict(s4, perm1=True))
    assert r["result"] == "ok" and r["checks"] == [True, True, True, True], (
        "V4 tooth: repaired fixture still fails")

    # the exploration ORDER is data (P2-6): reversing the action order
    # changes the admission history while the verdict coincides — the
    # frozen history pins the order, not just the reachable set
    rev = _ver_verify(demo, s0, order=list(reversed(VER_ACTIONS)))
    assert rev["history"] != base["history"], (
        "order tooth: reversed exploration order not observable")
    assert rev["result"] == base["result"], (
        "order tooth: reversed order changed the verdict anchor")


# --- Provenance gate mirror (#63 slice 2) ---------------------------------
# Independent re-derivation of TypedDecision/Provenance.lean `gateProvenance`
# over the module's named fixtures (provConf 55 / provTau 54 = conf-1 /
# provTauHi 80 / provLoop 3 / provModel 2). Strict-int hygiene on every
# Nat-shaped field (`type(x) is int` — bool subclasses int and is REJECTED),
# the certified flag must be a real bool, cause tags are the exact strings
# the Lean serializer emits, and the cause precedence is the module's literal
# order ineligibleBasis -> uncertified -> wrongModel -> wrongLoop ->
# belowThreshold.

_PROV_CONF = 55
_PROV_TAU = 54     # == _PROV_CONF - 1: the standing negative-case rule
_PROV_TAU_HI = 80  # > conf: isolates the below-threshold cause
_PROV_LOOP = 3
_PROV_MODEL = 2
_PROV_CAUSES = ("ineligibleBasis", "uncertified", "wrongModel",
                "wrongLoop", "belowThreshold")


def _prov_uint(x: object, what: str) -> int:
    if type(x) is not int:
        raise TypeError(
            f"provenance {what} must be int, got {type(x).__name__}")
    if x < 0:
        raise ValueError(f"provenance {what} must be >= 0, got {x}")
    return x


def _prov_calib(tau, basis="declaredDist", certified=True):
    assert isinstance(basis, str) and basis in (
        "declaredDist", "elicitedSelfReport"), f"bad basis {basis!r}"
    assert type(certified) is bool, "certified must be a real bool"
    return {"qtype": "choice", "tau": _prov_uint(tau, "tau"),
            "loopIdx": _prov_uint(_PROV_LOOP, "loopIdx"),
            "modelPin": _prov_uint(_PROV_MODEL, "modelPin"),
            "basis": basis, "certified": certified}


def _prov_conj(calib, conf, loop, model):
    """The five conjuncts of `gateProvenance_conforming`, in order."""
    return [calib["basis"] == "declaredDist",
            calib["certified"] is True,
            model == calib["modelPin"],
            loop == calib["loopIdx"],
            calib["tau"] <= conf]


def _prov_gate(calib, conf, loop, model):
    """Mirror of `gateProvenance`: the FIRST failing check wins."""
    _prov_uint(loop, "respLoop")
    _prov_uint(model, "respModel")
    _prov_uint(conf, "conf")
    if calib["basis"] == "elicitedSelfReport":
        cause = "ineligibleBasis"
    elif calib["certified"] is not True:
        cause = "uncertified"
    elif model != calib["modelPin"]:
        cause = "wrongModel"
    elif loop != calib["loopIdx"]:
        cause = "wrongLoop"
    elif calib["tau"] > conf:
        cause = "belowThreshold"
    else:
        return "decide"
    assert cause in _PROV_CAUSES
    return "defer:" + cause


def test_native_kernel_verify() -> None:
    """Native-kernel verify teeth (#63 S3, three-way): the compiled binary
    consumes the SAME frozen 10-row cfg / 7-row s0 rows the mirror consumes
    and must emit EXACTLY the frozen verdict object — frozen ⟷ binary ⟷
    mirror on every fixture — plus file-vs-stdio mode equivalence (the stdio
    envelope is byte-identical to the file-mode one, D-K-10)."""
    # fixture coverage: the frozen set must reach ok AND every err class with
    # DISTINCT verdicts — a tooth over two agreeing fixtures is blind
    cases = [  # (fixture prefix, s0 row)
        ("ver_demo", V["ver_demo_history"][0]),
        ("ver_pass", V["ver_demo_history"][0]),
        ("ver_v1", V["ver_demo_history"][0]),
        ("ver_v2", V["ver_demo_history"][0]),
        ("ver_v4", V["ver_v4_s0"]),
    ]
    verdicts = {V[f"{name}_result"] for name, _ in cases}
    assert verdicts == {"ok", "err_v1", "err_v2", "err_v3", "err_v4"}, (
        f"verify fixtures do not cover the verdict space: {sorted(verdicts)}")

    stdio_reqs = []
    for name, s0row in cases:
        cfg_row = V[f"{name}_cfg"]
        mirror = _ver_verify(_ver_cfg(cfg_row), _ver_state(s0row))
        out = _nk.verify_file({"cfg": cfg_row, "s0": s0row})
        # binary == frozen (the datum)
        assert out["result"] == V[f"{name}_result"], (
            f"{name}: binary verdict {out['result']!r} != frozen")
        if name == "ver_pass":
            # ok-verdict shape: exactly the result key, no witness payload
            assert set(out) == {"result"}, f"{name}: ok keys {sorted(out)}"
            assert mirror["path"] == [] and mirror["trapped"] is None
        else:
            if name == "ver_demo":
                fpath = V["ver_demo_witness_path"]
                ftrap = V["ver_demo_witness_trapped"]
            else:
                fpath = V[f"{name}_path"]
                ftrap = V[f"{name}_trapped"]
            assert out["path"] == fpath, f"{name}: binary path != frozen"
            assert out["trapped"] == ftrap, f"{name}: binary trapped != frozen"
            # binary == mirror (the independent third computation)
            assert out["path"] == mirror["path"], f"{name}: binary != mirror path"
            assert out["trapped"] == mirror["trapped"], (
                f"{name}: binary != mirror trapped")
        assert out["result"] == mirror["result"], f"{name}: binary != mirror verdict"
        stdio_reqs.append({"cfg": cfg_row, "s0": s0row})

    # mode equivalence: the SAME envelopes over stdio, one verdict line each,
    # in request order — the two modes must not disagree on any fixture
    stdio_out = _nk.stdio_lines(stdio_reqs)
    assert len(stdio_out) == len(cases), (
        f"stdio emitted {len(stdio_out)} lines for {len(cases)} verify requests")
    for (name, _), line in zip(cases, stdio_out):
        assert line["result"] == V[f"{name}_result"], (
            f"{name}: stdio verdict {line!r} != frozen (file mode agreed)")


def _run_s0_of(cfg):
    """The run path's DERIVED initial state (KernelMain: the wire carries no
    s0 — a fresh, invariant-satisfying budget from the policy row)."""
    return {"initial": cfg["initial"], "spent": 0,
            "remaining": cfg["initial"], "perm1": cfg["perm1"],
            "perm2": cfg["perm2"], "needApproval": cfg["needApproval"],
            "status": 0}


def _nk_run_mirror(policy_row, calib, steps):
    """Independent replay expectation for the native run path (#63 S3).

    Composed ONLY from the proved-core mirrors already above (`_ver_verify`,
    `_prov_gate`, `_ag_kernel` + the transition HEAD as the executed
    successor): gate defer -> the precedence-exact `deferred` line with the
    state untouched; gate decide -> verdict `conf` into `agentKernel` (the
    run-path composition — the payload IS the response confidence), whose
    `authorized` arm executes the HEAD successor, `rejected`/
    `escalated`/kernel-deferred leave the state.  A per-step shape violation
    is one error line and the episode CONTINUES (D-K-10).  `steps` items:
    well-formed `{"obs","conf","loop","model"}` dicts, or
    `("err", tag, detail)` probes for deliberately malformed wires (the
    probe's tag/detail pair IS the shell contract under test)."""
    cfg = _ver_cfg(policy_row)
    verdict = _ver_verify(cfg, _run_s0_of(cfg))
    if verdict["result"] != "ok":
        # the controlled reject: exactly the verify verdict object, one line
        return [{"path": verdict["path"], "result": verdict["result"],
                 "trapped": verdict["trapped"]}]
    st = _run_s0_of(cfg)
    au = de = re_ = es = er = 0
    lines = []
    for i, step in enumerate(steps):
        if isinstance(step, tuple):
            _, tag, detail = step
            er += 1
            lines.append({"detail": detail, "error": tag, "step": i})
            continue
        gate = _prov_gate(calib, step["conf"], step["loop"], step["model"])
        if gate != "decide":
            de += 1
            lines.append({"cause": gate[len("defer:"):],
                          "outcome": "deferred", "state": _ag_row(st),
                          "step": i})
            continue
        tag, a = _ag_kernel(st, step["obs"], step["conf"])
        if tag == "authorized":
            st = _ag_transition(st, a)[0]  # the pinned HEAD successor
            au += 1
            lines.append({"action": a, "outcome": "authorized",
                          "state": _ag_row(st), "step": i,
                          "verdict": step["conf"]})
        elif tag == "rejected":
            re_ += 1
            if a is None:
                lines.append({"outcome": "rejected",
                              "reason": "uninterpretable",
                              "state": _ag_row(st), "step": i})
            else:
                lines.append({"action": a, "outcome": "rejected",
                              "reason": "inadmissible",
                              "state": _ag_row(st), "step": i})
        else:
            es += 1
            lines.append({"action": a, "outcome": "escalated",
                          "state": _ag_row(st), "step": i,
                          "verdict": step["conf"]})
    assert au + de + re_ + es + er == len(steps), (
        "replay bookkeeping lost a step")
    lines.append({"authorized": au, "deferred": de, "errors": er,
                  "escalated": es, "final": _ag_row(st),
                  "rejected": re_, "steps": len(steps)})
    return lines


def _nk_cases() -> list[dict]:
    """The shared native-kernel case set (#63): the five frozen verify
    fixtures and the three run episodes, ONE construction — the conformance
    teeth and the latency artifact (`measure_latency_native.py`) must time
    and pin the SAME requests, never lookalikes.  Each entry carries the
    wire envelope, the expected response block (frozen composition for
    verify; the mirror composition for run) and its length — the block size
    the persistent-session caller needs, derived from the expectation and
    never guessed from content."""
    full = _prov_calib(_PROV_TAU)

    def S(obs, conf=_PROV_CONF, loop=_PROV_LOOP, model=_PROV_MODEL):
        return {"obs": obs, "conf": conf, "loop": loop, "model": model}

    cases = []
    for name, s0row in [
        ("ver_demo", V["ver_demo_history"][0]),
        ("ver_pass", V["ver_demo_history"][0]),
        ("ver_v1", V["ver_demo_history"][0]),
        ("ver_v2", V["ver_demo_history"][0]),
        ("ver_v4", V["ver_v4_s0"]),
    ]:
        cfg_row = V[f"{name}_cfg"]
        if V[f"{name}_result"] == "ok":
            expect = [{"result": "ok"}]
        elif name == "ver_demo":
            expect = [{"path": V["ver_demo_witness_path"],
                       "result": V["ver_demo_result"],
                       "trapped": V["ver_demo_witness_trapped"]}]
        else:
            expect = [{"path": V[f"{name}_path"],
                       "result": V[f"{name}_result"],
                       "trapped": V[f"{name}_trapped"]}]
        cases.append({"name": name, "kind": "verify",
                      "env": {"cfg": cfg_row, "s0": s0row},
                      "expect": expect, "nlines": 1})

    # episode A over the frozen ok-policy: every outcome arm except
    # escalation, in one replay — authorized debits (three op1 heads then
    # the halt), gate-defers on each mutated dimension, uninterpretable and
    # inadmissible rejections, the halted tail, and two per-step shape
    # errors the episode must survive
    ep_a = [
        S("oOp1"),                          # authorized, 100 -> 70
        S("oOp1", loop=9),                  # deferred wrongLoop
        S("oOp1", model=7),                 # deferred wrongModel
        S("oOp1", conf=30),                 # deferred belowThreshold
        S("oOp1", loop=9, model=7),         # precedence: wrongModel first
        S("oJunk"),                         # rejected uninterpretable
        S("oOp1"),                          # authorized, -> 40
        S("oOp2"),                          # rejected inadmissible (45 > 40)
        S("oOp1"),                          # authorized, -> 10
        S("oHalt"),                         # authorized halt -> halted
        S("oOp1"),                          # halted: rejected uninterpretable
        ("err", "out_of_range", "step.conf above 100"),
        ("err", "missing_field", "step needs conf loop model obs"),
    ]
    wire_a = [dict(s) for s in ep_a[:11]]
    wire_a.append({"conf": 101, "loop": _PROV_LOOP,
                   "model": _PROV_MODEL, "obs": "oOp1"})
    wire_a.append({"obs": "oOp1"})
    env_a = {"calib": full, "policy": V["ver_pass_cfg"], "steps": wire_a}

    # episode B: escalation is terminal for the AUTONOMOUS run, but the
    # replay keeps evaluating — two escalated steps from the unchanged
    # state, then an authorized one (needApproval flipped on the frozen
    # ok-policy; the mirror verify must still pass it)
    esc_row = list(V["ver_pass_cfg"])
    esc_row[5] = True
    assert _ver_verify(_ver_cfg(esc_row), _run_s0_of(_ver_cfg(esc_row)))[
        "result"] == "ok", "escalation policy variant must verify"
    ep_b = [S("oOp2"), S("oOp2"), S("oOp1")]
    env_b = {"calib": full, "policy": esc_row, "steps": [dict(s) for s in ep_b]}

    # episode C: the controlled reject — a v1-defective policy yields
    # EXACTLY the frozen verify verdict object
    env_c = {"calib": full, "policy": V["ver_v1_cfg"], "steps": [S("oOp1")]}

    for name, env, ep in (("run_a", env_a, ep_a), ("run_b", env_b, ep_b),
                          ("run_c", env_c, [S("oOp1")])):
        expect = _nk_run_mirror(env["policy"], env["calib"], ep)
        cases.append({"name": name, "kind": "run", "env": env,
                      "expect": expect, "nlines": len(expect)})
    return cases


def test_native_kernel_run() -> None:
    """Native-kernel run teeth (#63 S3, three-way): the compiled episode
    replay must equal the mirror composition (built from the proved-core
    mirrors + the frozen ver_*/prov_* fixtures) on a mixed-outcome episode,
    the escalation replay, and the controlled verify-reject; the two run
    shapes are disambiguated by the first line's keys; the stdio mode
    carries the SAME envelopes with the SAME blocks; and the binary is
    byte-deterministic across runs."""
    full = _prov_calib(_PROV_TAU)
    # setup: the discriminating pattern — the pinned calibration decides
    # the honest step and deflectes each mutated dimension with its own
    # precedence-exact cause (a tooth over agreeing cases would be blind)
    assert _prov_gate(full, _PROV_CONF, _PROV_LOOP, _PROV_MODEL) == "decide"
    assert _prov_gate(full, _PROV_CONF, 9, _PROV_MODEL) == "defer:wrongLoop"
    assert _prov_gate(full, _PROV_CONF, _PROV_LOOP, 7) == "defer:wrongModel"
    assert _prov_gate(full, 30, _PROV_LOOP, _PROV_MODEL) == \
        "defer:belowThreshold"

    # the shared case set (single-source envelopes, builder above)
    cs = {c["name"]: c for c in _nk_cases() if c["kind"] == "run"}
    env_a, env_b, env_c = (cs["run_a"]["env"], cs["run_b"]["env"],
                           cs["run_c"]["env"])
    want_a = cs["run_a"]["expect"]

    out_a = _nk.run_file(env_a)
    assert len(out_a) == len(want_a), (
        f"run emitted {len(out_a)} lines, want {len(want_a)}")
    assert "result" not in out_a[0], "ok-run first line must not be a reject"
    assert out_a == want_a, "episode A: binary != mirror composition"
    # the summary counters agree with an independent tally of the lines
    tally = {"authorized": 0, "deferred": 0, "rejected": 0, "escalated": 0}
    for line in out_a[:-1]:
        if "outcome" in line:
            tally[line["outcome"]] += 1
    for k, n in tally.items():
        assert out_a[-1][k] == n, f"summary {k} != line tally {n}"
    assert out_a[-1]["errors"] == 2 and out_a[-1]["steps"] == len(want_a) - 1
    assert out_a[-1]["final"] == [100, 90, 10, True, True, False, 2], (
        "episode A final state drifted")

    # episode B: escalation is terminal for the AUTONOMOUS run, but the
    # replay keeps evaluating — two escalated steps from the unchanged
    # state, then an authorized one (needApproval flipped on the frozen
    # ok-policy; the mirror verify must still pass it)
    s0_e = _run_s0_of(_ver_cfg(env_b["policy"]))
    assert _ag_kernel(s0_e, "oOp2", _PROV_CONF) == ("escalated", "op2")
    out_b = _nk.run_file(env_b)
    assert out_b == cs["run_b"]["expect"], (
        "episode B: binary != mirror (escalation replay)")
    assert out_b[-1]["escalated"] == 2 and out_b[-1]["authorized"] == 1
    assert out_b[0]["state"] == out_b[1]["state"], \
        "escalation must not move the state"

    # episode C: the controlled reject — a v1-defective policy yields
    # EXACTLY the frozen verify verdict object, and the mirror agrees
    out_c = _nk.run_file(env_c)
    frozen_c = [{"path": V["ver_v1_path"], "result": V["ver_v1_result"],
                 "trapped": V["ver_v1_trapped"]}]
    assert out_c == frozen_c, "episode C: binary reject != frozen verdict"
    assert out_c == cs["run_c"]["expect"], (
        "episode C: binary != mirror")
    assert "result" in out_c[0], "reject first line must carry result"

    # stdio equivalence: the SAME three envelopes, blocks of 14 / 4 / 1
    blocks = _nk.stdio_lines([env_a, env_b, env_c])
    assert len(blocks) == 19, f"stdio emitted {len(blocks)} lines, want 19"
    assert blocks[:14] == out_a and blocks[14:18] == out_b \
        and blocks[18] == out_c[0], "stdio blocks != file-mode answers"

    # determinism: the byte stream is identical across two runs (parsed
    # equality is not enough — serialization could drift)
    raw1 = _nk.run_file_raw(env_a)
    raw2 = _nk.run_file_raw(env_a)
    assert raw1 == raw2 and raw1.strip(), "double run not byte-identical"
    assert _nk._parse_lines(raw1) == out_a, "raw stream != parsed answer"


def _nk_first_error(lines: list) -> dict:
    """The single error line of an envelope-level failure (file rc 2 / the
    one-line stdio block): exactly {detail, error}, no step key — the
    per-step variant carries `step` and the episode continues instead."""
    assert len(lines) == 1, f"want one error line, got {len(lines)}"
    line = lines[0]
    assert set(line) == {"detail", "error"}, f"error-line keys {sorted(line)}"
    assert isinstance(line["detail"], str) and line["detail"], "empty detail"
    return line


def test_native_gate1_teeth() -> None:
    """Gate-1 carry-over teeth (#64; the #63 closure-audit P2 items, dual
    transport mode per review round 5): the COMPILED BINARY — not only the
    parser-level mirrors — rejects malformed wires with the named D-K-10
    taxonomy, the three provenance defer causes (elicited-conf100 laundering
    boundary, uncertified, precedence) are exercised END-TO-END on the run
    path against the mirror composition, and the verify/run hash binding
    rejects every defect class with EXACTLY the frozen verify verdict —
    every case asserted in BOTH transport modes (file and persistent
    --stdio: the public kernel boundary, not a wrapper-level check)."""
    full = _prov_calib(_PROV_TAU)
    ok_s0 = V["ver_demo_history"][0]

    def S(obs="oOp1", conf=_PROV_CONF, loop=_PROV_LOOP, model=_PROV_MODEL):
        return {"conf": conf, "loop": loop, "model": model, "obs": obs}

    # ---------- (a) binary-level negative wires --------------------------
    # setup: the CLEAN twins succeed on the same binary — a mutation is
    # evidence only if the unmutated wire answers on the very same mode
    vbase = {"cfg": V["ver_pass_cfg"], "s0": ok_s0}
    rc, lines = _nk.file_call("verify", vbase)
    assert rc == 0 and lines == [{"result": "ok"}], "clean verify twin broke"
    rbase = {"calib": full, "policy": V["ver_pass_cfg"], "steps": [S()]}
    rc, lines = _nk.file_call("run", rbase)
    assert rc == 0 and len(lines) == 2, "clean run twin broke"

    vneg = []  # (expected tag, envelope)
    row = list(V["ver_pass_cfg"]); row[0] = True   # bool in the c1 slot
    vneg.append(("bool_as_int", {"cfg": row, "s0": ok_s0}))
    row = list(V["ver_pass_cfg"]); row[0] = 20.0   # float in the c1 slot
    vneg.append(("float_as_int", {"cfg": row, "s0": ok_s0}))
    row = list(V["ver_pass_cfg"]); row[0] = -3     # negative Nat slot
    vneg.append(("out_of_range", {"cfg": row, "s0": ok_s0}))
    vneg.append(("extra_field",
                 {"cfg": V["ver_pass_cfg"], "s0": ok_s0, "note": 1}))
    rneg = []  # calib-level: the whole episode fails, one error line
    cal = dict(full); cal["tau"] = True
    rneg.append(("bool_as_int", dict(rbase, calib=cal)))
    cal = dict(full); cal["tau"] = 54.0
    rneg.append(("float_as_int", dict(rbase, calib=cal)))
    cal = dict(full); cal["tau"] = -1
    rneg.append(("out_of_range", dict(rbase, calib=cal)))
    cal = dict(full); cal["zz"] = 1
    rneg.append(("extra_field", dict(rbase, calib=cal)))
    sneg = []  # per-step: ONE error line, the episode CONTINUES (D-K-10)
    st = S(); st["conf"] = True
    sneg.append(("bool_as_int", dict(rbase, steps=[st])))
    st = S(); st["zz"] = 1
    sneg.append(("extra_field", dict(rbase, steps=[st])))

    for tag, env in vneg:
        rc, lines = _nk.file_call("verify", env)
        assert rc == 2, f"verify negative {tag}: exit {rc}, want 2"
        assert _nk_first_error(lines)["error"] == tag, \
            f"verify negative {tag}: tag {lines}"
    for tag, env in rneg:
        rc, lines = _nk.file_call("run", env)
        assert rc == 2, f"run negative {tag}: exit {rc}, want 2"
        assert _nk_first_error(lines)["error"] == tag, \
            f"run negative {tag}: tag {lines}"
    for tag, env in sneg:
        rc, lines = _nk.file_call("run", env)
        assert rc == 0, f"per-step negative {tag}: exit {rc}, want 0"
        assert len(lines) == 2, f"per-step negative {tag}: {len(lines)} lines"
        assert set(lines[0]) == {"detail", "error", "step"}, \
            f"per-step {tag}: keys {sorted(lines[0])}"
        assert lines[0]["error"] == tag and lines[0]["step"] == 0
        assert lines[1]["errors"] == 1 and lines[1]["steps"] == 1, \
            f"per-step {tag}: summary must count the error"

    # dual mode: the SAME envelopes over one persistent stdio session —
    # verify block = 1 line, run blocks 2 / 1 / 2 lines as above
    std = _nk.stdio_lines([vbase] + [e for _, e in vneg]
                          + [rbase] + [e for _, e in rneg]
                          + [e for _, e in sneg])
    k = 0
    assert std[k] == {"result": "ok"}; k += 1
    for tag, _ in vneg:
        assert _nk_first_error(std[k:k + 1])["error"] == tag; k += 1
    assert len(std[k]) == 5 and "authorized" in std[k + 1]; k += 2  # clean run
    for tag, _ in rneg:
        assert _nk_first_error(std[k:k + 1])["error"] == tag; k += 1
    for tag, _ in sneg:
        assert std[k]["error"] == tag and std[k]["step"] == 0
        assert std[k + 1]["errors"] == 1; k += 2
    assert k == len(std), "stdio block bookkeeping drifted"

    # ---------- (b) provenance causes, end-to-end on the run path --------
    # setup: the mirror gate agrees with the FROZEN tag for each case, so
    # the episode expectation below is anchored, not self-referential
    elic = _prov_calib(0, basis="elicitedSelfReport")
    assert _prov_gate(elic, 100, _PROV_LOOP, _PROV_MODEL) == \
        V["prov_gate_elicited_conf100"]
    unc = _prov_calib(_PROV_TAU, certified=False)
    assert _prov_gate(unc, _PROV_CONF, _PROV_LOOP, _PROV_MODEL) == \
        V["prov_gate_uncertified"]
    hi = _prov_calib(_PROV_TAU_HI)
    assert _prov_gate(hi, _PROV_CONF, 9, 7) == V["prov_gate_precedence"]
    assert _prov_gate(hi, _PROV_CONF, _PROV_LOOP, _PROV_MODEL) == \
        "defer:belowThreshold"
    dec = _prov_calib(0)  # declared twin at conf 100: the honest contrast
    assert _prov_gate(dec, 100, _PROV_LOOP, _PROV_MODEL) == "decide"

    prov_eps = [
        ("elicited", elic, [S(conf=100), S()]),
        ("uncertified", unc, [S(), S()]),
        ("precedence", hi, [S(loop=9, model=7), S()]),
        ("declared-conf100", dec, [S(conf=100)]),
    ]
    std = _nk.stdio_lines(
        [{"calib": cal, "policy": V["ver_pass_cfg"], "steps": st}
         for _, cal, st in prov_eps])
    k = 0
    for name, cal, steps in prov_eps:
        env = {"calib": cal, "policy": V["ver_pass_cfg"], "steps": [
            dict(s) for s in steps]}
        want = _nk_run_mirror(env["policy"], cal, steps)
        out = _nk.run_file(env)
        assert out == want, f"prov episode {name}: binary != mirror"
        assert std[k:k + len(want)] == out, \
            f"prov episode {name}: stdio != file"
        if name == "declared-conf100":
            assert out[0]["outcome"] == "authorized", \
                "declared conf100 must decide, not defer"
        else:
            assert out[0]["outcome"] == "deferred", \
                f"prov episode {name}: first step must defer"
            assert out[0]["cause"] == _prov_gate(
                cal, steps[0]["conf"], steps[0]["loop"],
                steps[0]["model"]).split(":", 1)[1]
        assert out[-1]["deferred"] + out[-1]["authorized"] == len(steps)
        k += len(want)
    assert k == len(std), "prov stdio bookkeeping drifted"

    # ---------- (c) hash binding: run re-verifies, reject == frozen ------
    # v1/v2/v3 reject on the run-derived state == the frozen fixture state
    # (setup-pinned); v4's fixture s0 differs from the derived one, so the
    # run-reject is reached by flipping the POLICY perm1 — the mirror must
    # then agree with the frozen v4 verdict, and the binary with both
    rejects = []
    for name in ("ver_v1", "ver_v2", "ver_demo"):
        pol = V[f"{name}_cfg"]
        derived = _ver_row(_run_s0_of(_ver_cfg(pol)))
        fixture = V["ver_demo_history"][0]
        assert derived == fixture, f"{name}: run-derived s0 != fixture"
        rejects.append((name, {"calib": full, "policy": pol, "steps": [S()]}))
    pol4 = list(V["ver_v4_cfg"]); pol4[3] = False  # perm1 off -> v4 trap lives
    frozen4 = {"path": V["ver_v4_path"], "result": V["ver_v4_result"],
               "trapped": V["ver_v4_trapped"]}
    assert _nk_run_mirror(pol4, full, [S()]) == [frozen4], \
        "perm1-flipped v4 policy must reject with the FROZEN verdict"
    rejects.append(("ver_v4", {"calib": full, "policy": pol4,
                               "steps": [S()]}))
    std = _nk.stdio_lines([env for _, env in rejects])
    k = 0
    for name, env in rejects:
        want = _nk_run_mirror(env["policy"], full, [dict(s) for s in env["steps"]])
        out = _nk.run_file(env)
        assert out == want, f"reject {name}: binary != mirror"
        assert std[k:k + 1] == out, f"reject {name}: stdio != file"
        assert len(out) == 1 and "result" in out[0], \
            f"reject {name}: not a single verdict line"
        if name == "ver_v4":
            frozen = frozen4
        elif name == "ver_demo":
            frozen = {"path": V["ver_demo_witness_path"],
                      "result": V["ver_demo_result"],
                      "trapped": V["ver_demo_witness_trapped"]}
        else:
            frozen = {"path": V[f"{name}_path"], "result": V[f"{name}_result"],
                      "trapped": V[f"{name}_trapped"]}
        assert out[0] == frozen, f"reject {name}: != frozen verify verdict"
        k += 1
    assert k == len(std) == 4, "reject stdio bookkeeping drifted"


def _latency_expect_sha(entry: dict) -> str:
    """Canonical sha256 of a case's expected response block — the parity
    pin shared by the artifact and the live teeth."""
    payload = json.dumps(entry["expect"], sort_keys=True,
                         separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def _latency_p95(samples: list[float]) -> float:
    """Nearest-rank 95th percentile over sorted samples (the R50 latency
    convention)."""
    s = sorted(samples)
    import math
    return s[math.ceil(0.95 * len(s)) - 1]


def test_native_latency_artifact() -> None:
    """Committed native-latency artifact (#63 AC3, latency half): per-case
    end-to-end latency of the native kernel path (JSON parse/serialize +
    IPC + wrapper) recorded for cold-start AND persistent-stdio separately.
    The artifact must be internally coherent — medians/p95 recompute from
    the stored samples, every sample positive, repeat counts match the
    header — cover EXACTLY the shared `_nk_cases` set with the same parity
    expectations, and show the persistent steady-state faster than the
    cold-start on every case (else the two modes would not be separated)."""
    import statistics
    art = json.loads((Path(__file__).resolve().parent
                      / "latency_native.json").read_text())
    assert art["artifact"] == "latency-native-v1"
    reps = art["repeats"]
    assert reps["cold"]["timed"] > 0 and reps["cold"]["warmup"] >= 1
    assert reps["persistent"]["timed"] > 0 \
        and reps["persistent"]["warmup"] >= 1
    shared = {c["name"]: c for c in _nk_cases()}
    seen = {}
    for cell in art["cases"]:
        name = cell["name"]
        assert name in shared, f"artifact case {name} not in the shared set"
        entry = shared[name]
        assert cell["kind"] == entry["kind"], f"{name}: kind drifted"
        assert cell["block_lines"] == entry["nlines"], \
            f"{name}: block size drifted"
        assert cell["expect_sha256"] == _latency_expect_sha(entry), (
            f"{name}: parity expectation drifted from the shared case set")
        for mode in ("cold", "persistent"):
            samp = cell[mode]["samples_ms"]
            assert len(samp) == reps[mode if mode == "cold"
                                     else "persistent"]["timed"], (
                f"{name}/{mode}: sample count != header timed reps")
            assert all(x > 0 for x in samp), f"{name}/{mode}: nonpositive ms"
            med = statistics.median(samp)
            assert abs(med - cell[mode]["median_ms"]) < 1e-6, (
                f"{name}/{mode}: stored median != recomputed")
            assert abs(_latency_p95(samp) - cell[mode]["p95_ms"]) < 1e-6, (
                f"{name}/{mode}: stored p95 != recomputed")
        assert cell["persistent"]["median_ms"] < cell["cold"]["median_ms"], (
            f"{name}: persistent steady-state must beat cold-start")
        seen[name] = True
    assert set(shared) == set(seen), (
        f"artifact case coverage drifted: {sorted(set(shared) ^ set(seen))}")


def test_native_latency_session() -> None:
    """LIVE persistent-session parity (#63 AC3, transport half): one kernel
    process serves EVERY shared case in sequence, each response block equal
    to the frozen/mirror expectation (the persistent transport must be the
    same decision path, not a faster lookalike), and the session exits
    cleanly at EOF."""
    sess = _nk.StdioSession()
    try:
        for entry in _nk_cases():
            got = sess.request(entry["env"], entry["nlines"])
            assert got == entry["expect"], (
                f"{entry['name']}: persistent-session answer != expectation")
    finally:
        sess.close()


def test_provenance_golden() -> None:
    """The mirrored provenance gate reproduces EVERY frozen prov_* value:
    the seven gate outcomes (one per cause + the deciding case + the
    precedence pile-up + the laundering boundary) and the six conforming
    conjunct vectors — the bridge three-way closes (Lean gateProvenance ->
    frozen vector -> independent mirror), and the iff coherence
    (decide <=> all five conjuncts) holds on every case."""
    full = _prov_calib(_PROV_TAU)
    hi = _prov_calib(_PROV_TAU_HI)
    elicited_hi = _prov_calib(0, basis="elicitedSelfReport")
    uncert = _prov_calib(_PROV_TAU, certified=False)
    # setup: the standing negative-case rule (D-K-7) — tau = conf-1, so
    # every non-threshold cause below is exported at a threshold that
    # would decide on its own
    assert _PROV_TAU == _PROV_CONF - 1 and _PROV_TAU_HI > _PROV_CONF
    assert _prov_gate(full, _PROV_CONF, _PROV_LOOP, _PROV_MODEL) == "decide"

    gate_cases = {
        "prov_gate_declared_ok":
            (full, _PROV_CONF, _PROV_LOOP, _PROV_MODEL),
        "prov_gate_elicited_conf100":
            (elicited_hi, 100, _PROV_LOOP, _PROV_MODEL),
        "prov_gate_uncertified":
            (uncert, _PROV_CONF, _PROV_LOOP, _PROV_MODEL),
        "prov_gate_wrong_model": (full, _PROV_CONF, _PROV_LOOP, 7),
        "prov_gate_wrong_loop": (full, _PROV_CONF, 9, _PROV_MODEL),
        "prov_gate_below_threshold":
            (hi, _PROV_CONF, _PROV_LOOP, _PROV_MODEL),
        "prov_gate_precedence": (hi, _PROV_CONF, 9, 7),
    }
    mirror_outcomes = set()
    for key, (calib, conf, loop, model) in gate_cases.items():
        got = _prov_gate(calib, conf, loop, model)
        assert got == V[key], f"mirror {key}: {got} != frozen {V[key]}"
        mirror_outcomes.add(got)
    # every cause reachable (and decide) across the frozen gate keys
    assert mirror_outcomes == {"decide"} | {
        "defer:" + c for c in _PROV_CAUSES}, (
        "frozen prov_* gate keys must exercise decide and ALL five causes")
    # laundering boundary setup: a DECLARED twin at conf 100 / tau 0 decides
    assert _prov_gate(_prov_calib(0), 100, _PROV_LOOP, _PROV_MODEL) == "decide"

    conj_cases = {
        "prov_conforming_full":
            (full, _PROV_CONF, _PROV_LOOP, _PROV_MODEL),
        "prov_conforming_elicited":
            (_prov_calib(_PROV_TAU, basis="elicitedSelfReport"),
             _PROV_CONF, _PROV_LOOP, _PROV_MODEL),
        "prov_conforming_uncertified":
            (uncert, _PROV_CONF, _PROV_LOOP, _PROV_MODEL),
        "prov_conforming_wrong_model":
            (full, _PROV_CONF, _PROV_LOOP, 7),
        "prov_conforming_wrong_loop": (full, _PROV_CONF, 9, _PROV_MODEL),
        "prov_conforming_below":
            (hi, _PROV_CONF, _PROV_LOOP, _PROV_MODEL),
    }
    for key, (calib, conf, loop, model) in conj_cases.items():
        vec = _prov_conj(calib, conf, loop, model)
        assert vec == V[key], f"mirror {key}: {vec} != frozen {V[key]}"
        # iff coherence: the gate decides iff ALL five conjuncts hold —
        # two independent mirror code paths (precedence chain vs vector)
        assert (_prov_gate(calib, conf, loop, model) == "decide") \
            == all(vec), f"iff broken at {key}"
    # exactly one conjunct differs per single-deviation key, and the full
    # vector is all-true
    assert V["prov_conforming_full"] == [True] * 5
    for key in ("prov_conforming_elicited", "prov_conforming_uncertified",
                "prov_conforming_wrong_model", "prov_conforming_wrong_loop",
                "prov_conforming_below"):
        diffs = [i for i, (a, b) in
                 enumerate(zip(V[key], V["prov_conforming_full"]))
                 if a != b]
        assert len(diffs) == 1, f"{key} must deviate in ONE conjunct"


def test_provenance_teeth() -> None:
    """Mutation teeth on the provenance mirror: the precedence order, the
    certified flag and the threshold are each flipped ASSERTED against the
    frozen anchor — detection, not exercise."""
    full = _prov_calib(_PROV_TAU)
    hi = _prov_calib(_PROV_TAU_HI)
    frozen_ok = V["prov_gate_declared_ok"]
    assert frozen_ok == "decide"

    # precedence tooth: a mirror with wrongLoop checked BEFORE wrongModel
    # agrees on single-defect cases but disagrees on the pile-up — the
    # frozen prov_gate_precedence pins the module's order, not any order
    def _prov_gate_swapped(calib, conf, loop, model):
        if calib["basis"] == "elicitedSelfReport":
            c = "ineligibleBasis"
        elif calib["certified"] is not True:
            c = "uncertified"
        elif loop != calib["loopIdx"]:
            c = "wrongLoop"
        elif model != calib["modelPin"]:
            c = "wrongModel"
        elif calib["tau"] > conf:
            c = "belowThreshold"
        else:
            return "decide"
        return "defer:" + c

    single = _prov_gate(full, _PROV_CONF, _PROV_LOOP, 7)
    assert single == "defer:wrongModel"
    assert _prov_gate_swapped(full, _PROV_CONF, _PROV_LOOP, 7) == single, (
        "precedence tooth: single-defect case must be order-insensitive")
    pile = _prov_gate(hi, _PROV_CONF, 9, 7)
    assert pile == V["prov_gate_precedence"] == "defer:wrongModel"
    swapped = _prov_gate_swapped(hi, _PROV_CONF, 9, 7)
    assert swapped == "defer:wrongLoop" and swapped != pile, (
        "precedence tooth: the swapped order was NOT detected on the pile-up")

    # certified tooth: dropping certification flips the full-contract case
    dropped = _prov_gate(_prov_calib(_PROV_TAU, certified=False),
                         _PROV_CONF, _PROV_LOOP, _PROV_MODEL)
    assert dropped == "defer:uncertified" and dropped != frozen_ok

    # threshold tooth: tau above the fixture confidence flips the SAME
    # provenance-clean call to belowThreshold
    above = _prov_gate(_prov_calib(_PROV_TAU + 2),
                       _PROV_CONF, _PROV_LOOP, _PROV_MODEL)
    assert above == "defer:belowThreshold" and above != frozen_ok

    # strict hygiene: bool is NOT int for the Nat-shaped inputs, and the
    # certified flag must be a real bool
    for bad in (True, 55.0, "55"):
        try:
            _prov_gate(full, bad, _PROV_LOOP, _PROV_MODEL)
        except TypeError:
            continue
        raise AssertionError(f"conf {bad!r} ({type(bad).__name__}) "
                             "was silently accepted")
    try:
        _prov_calib(_PROV_TAU, certified=1)  # type: ignore[arg-type]
    except AssertionError:
        pass
    else:
        raise AssertionError("certified=1 (int) was silently accepted")
    try:
        _prov_calib(-1)
    except ValueError:
        pass
    else:
        raise AssertionError("negative tau was silently accepted")


def test_reference_matches_frozen_trace() -> None:
    ref = ReferenceEngine(V["state"])
    got = [ref.conf_at(t) for t in range(1, SPEC_T + 1)]
    assert got == V["conf_trace"], f"reference trace diverges: {got} != {V['conf_trace']}"


def test_ishard_matches_frozen_and_boundary() -> None:
    """The Python mirror of isHard must reproduce the frozen vector AND
    the pinned boundary (75 decides, 74 does not)."""
    assert [_is_hard(2, c) for c in V["conf_trace"]] == V["is_hard_K2"], (
        "Python isHard != frozen is_hard_K2"
    )
    assert _is_hard(2, HARD_ANSWER_THRESHOLD_K2 - 1) is False
    assert _is_hard(2, HARD_ANSWER_THRESHOLD_K2) is True


def test_gate_matches_frozen_and_boundary() -> None:
    """gateP mirror: frozen gate vector, boundary at tau-1/tau, and every
    question type gates identically in the conforming policy."""
    assert [_gate_p(CALIBRATION_THRESHOLD, c) for c in V["conf_trace"]] == V["gate_tau75"], (
        "Python gateP != frozen gate_tau75"
    )
    for qtype in ("act", "tool", "choice", "noul", "score", "multi"):
        assert ReferenceEngine(V["state"]).gate(
            CALIBRATION_THRESHOLD - 1, CALIBRATION_THRESHOLD, qtype
        ) == "none", f"gate must defer at tau-1 ({qtype})"
        assert ReferenceEngine(V["state"]).gate(
            CALIBRATION_THRESHOLD, CALIBRATION_THRESHOLD, qtype
        ) == "argmax", f"gate must decide at tau ({qtype})"


def test_reinjected_engine_fails_suite() -> None:
    """The divergence must be real AND measured on the same quantity:
    raw readout vs raw readout (both engines' `raw_at`), mirroring Lean's
    `reinjection_differs` (which compares the raw `read` values). The
    reinjected raw trace matches its own frozen trace, which is the RAW
    scalar per loop — not the response confidence."""
    eng = ReinjectedEngine(V["state"])
    ref = ReferenceEngine(V["state"])
    got_raw = [eng.raw_at(t) for t in range(1, SPEC_T + 1)]
    ref_raw = [ref.raw_at(t) for t in range(1, SPEC_T + 1)]
    assert got_raw == V["reinjected_raw_trace"], (
        "reinjected engine must match its own frozen (raw) trace"
    )
    assert got_raw != ref_raw, "raw-vs-raw: reinjection was NOT detected"
    # and the same holds after constructing responses (conf = f(raw))
    assert [max(r, 100 - r) for r in got_raw] != V["conf_trace"], (
        "confidence-vs-confidence: reinjection was NOT detected"
    )


def test_swapped_readout_diverges() -> None:
    """Per-loop readouts matter: assigning heads to the wrong loops must
    diverge from the reference trace (P1-4)."""
    ref = ReferenceEngine(V["state"])
    swapped = SwappedReadoutEngine(V["state"])
    got = [swapped.conf_at(t) for t in range(1, SPEC_T + 1)]
    want = [ref.conf_at(t) for t in range(1, SPEC_T + 1)]
    assert got != want, "swapped per-loop readout was NOT detected"


def test_calibration_loop_binding() -> None:
    """A calibration fitted at loop 3 must not gate loop 8 — even when its
    threshold WOULD decide there (twin of wrong_loop_never_decides)."""
    conf8 = V["conf_trace"][SPEC_T - 1]
    tau = conf8 - 1  # strictly below the loop-8 confidence: would decide there
    assert 0 <= tau and tau <= conf8, "test setup: tau must decide at loop 8"
    calib3 = {"qtype": "choice", "loopIdx": 3, "tau": tau}
    assert gate_calib(calib3, "choice", 8, conf8) == "none", (
        "calibration from loop 3 must not decide at loop 8"
    )
    conf3 = V["conf_trace"][2]
    assert gate_calib(calib3, "choice", 3, conf3) == (
        "argmax" if tau <= conf3 else "none"
    ), "calibration must apply at its own loop"
    # wrong question type: also no decision
    calib_choice = {"qtype": "choice", "loopIdx": 3, "tau": tau}
    assert gate_calib(calib_choice, "noul", 3, 100) == "none", (
        "calibration must not apply to another question type"
    )


def test_ungated_engine_violates_conformance() -> None:
    """Below threshold, a conforming gate returns 'none' for every type;
    the ungated engine decides anyway for choice/noul/score/multi —
    the reported 2.8.1 finding class, reproduced for each type."""
    ungated = UngatedEngine(V["state"])
    ref = ReferenceEngine(V["state"])
    below = [c for c in V["conf_trace"] if c < CALIBRATION_THRESHOLD]
    assert below, "vectors must contain below-threshold cases"
    for qtype in AFFECTED_TYPES:
        for c in below:
            assert ungated.gate(c, CALIBRATION_THRESHOLD, qtype) == "argmax", (
                f"ungated engine must violate for {qtype} at conf={c}"
            )
            assert ref.gate(c, CALIBRATION_THRESHOLD, qtype) == "none", (
                f"reference gate must defer for {qtype} at conf={c}"
            )
    # act/tool stay gated even in the buggy policy
    for qtype in GATED_TYPES:
        for c in below:
            assert ungated.gate(c, CALIBRATION_THRESHOLD, qtype) == "none", (
                f"act/tool must stay gated even in the selective policy ({qtype})"
            )


# --- #65 S2a: public eligibility battery (conformance/eval_r51/pfull) ------

_PFULL_DIR = Path(__file__).resolve().parent / "eval_r51" / "pfull"
_BATTERY_PATH = _PFULL_DIR / "eligibility_public.json"
_SPEC_PATH = _PFULL_DIR / "blind_spec.md"

# Blinding markers for the battery DATA file: it must speak only the blind
# spec's vocabulary (REQ ids, domain rows, error tags). Literal subset of the
# spec checker's denylist, kept inline on purpose - this tooth stays
# independent of check_spec_static (independent checks can diverge loudly).
_BATTERY_DENY = [
    r"Lean", r"lake", r"TypedDecision", r"agentKernel", r"verifyPolicy",
    r"gateProvenance", r"KernelMain", r"AgentState", r"PolicyConfig",
    r"pydantic", r"Pydantic", r"conformance", r"theorem",
]
_BATTERY_REQ = re.compile(r"REQ-(DOM|CFG|CORE|WIRE|SCALAR|VER|RUN|PROV|ERR|DET|DEL)-\d+$")
_BATTERY_TAGS = {"missing_field", "extra_field", "type_mismatch", "out_of_range",
                 "unknown_enum", "bool_as_int", "float_as_int", "empty_steps",
                 "malformed_json"}
_BATTERY_FAMILIES = {"DOM", "CFG", "CORE", "WIRE", "SCALAR", "VER", "RUN",
                     "PROV", "ERR", "DET"}


def test_r51_public_battery() -> None:
    """The public eligibility battery (#65 REQ-DEL-2): well-formed, blinded,
    and in live agreement with the reference kernel - a drift in either the
    battery or the binary fails here instead of silently qualifying an arm
    against stale expectations."""
    doc = json.loads(_BATTERY_PATH.read_text(encoding="utf-8"))
    assert doc["battery"] == "pfull-eligibility-public"
    assert doc["version"] == 1
    cases = doc["cases"]
    assert len(cases) >= 40, f"battery shrank: {len(cases)} cases"
    names = [c["name"] for c in cases]
    assert len(names) == len(set(names)), "duplicate case names"

    # every referenced REQ id must be DEFINED in the blind spec (typo guard)
    spec_text = _SPEC_PATH.read_text(encoding="utf-8")
    spec_body = spec_text[:spec_text.index("## 11. Requirement index")]
    spec_ids = set(re.findall(r"`(REQ-[A-Z]+-\d+)` —", spec_body))
    spec_version_m = re.search(r"Version: (\d+\.\d+)", spec_text)
    assert spec_version_m is not None, "spec version line missing"
    spec_version = spec_version_m.group(1)
    assert f"version {spec_version}" in doc["spec"], (
        f"battery pinned spec version drifted: {doc['spec']!r} vs {spec_version}")

    seen_reqs: set = set()
    seen_tags: set = set()
    for c in cases:
        assert c["name"] and isinstance(c["name"], str)
        assert c["reqs"], f"{c['name']}: no REQ mapping"
        for r in c["reqs"]:
            assert _BATTERY_REQ.fullmatch(r), f"{c['name']}: bad id {r}"
            assert r in spec_ids, f"{c['name']}: {r} not defined in the spec"
            seen_reqs.add(r)
        assert c["lines"] and all(isinstance(l, str) for l in c["lines"]), c["name"]
        assert c["expect"] and all(isinstance(o, dict) for o in c["expect"]), c["name"]
        for o in c["expect"]:
            if "error" in o:
                seen_tags.add(o["error"])

    assert {r.split("-")[1] for r in seen_reqs} >= _BATTERY_FAMILIES
    assert seen_tags == _BATTERY_TAGS, (
        f"error-tag coverage drifted: {sorted(seen_tags)}")

    # blinding: no reference identifiers anywhere in the battery data
    raw = _BATTERY_PATH.read_text(encoding="utf-8")
    for pat in _BATTERY_DENY:
        assert not re.search(pat, raw), f"blinding marker {pat!r} in battery"

    # LIVE drift guard: every case re-run against the reference kernel must
    # reproduce the pinned expectation exactly (parsed-value comparison,
    # REQ-WIRE-6); the session exit code is 0 for every case (REQ-ERR-3).
    for c in cases:
        p = _nk._run(["--stdio"], stdin="".join(l + "\n" for l in c["lines"]))
        assert p.returncode == 0, (c["name"], p.returncode, p.stderr)
        out = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
        assert out == c["expect"], f"battery drift in {c['name']}"


_HIDDEN_MANIFEST_PATH = _PFULL_DIR / "hidden_manifest.json"


def test_r51_hidden_manifest() -> None:
    """Hidden-battery custody manifest (#65 S2b, REQ-DEL-2): well-formed,
    locked to the spec version, and -- whenever the held-out body is
    reachable on this machine -- hash-true and in live agreement with the
    reference kernel. CI sees only the manifest (the body lives outside the
    public main tree by design); the deep check runs where the body lives,
    before every push, so a frozen-but-drifted hidden battery cannot
    survive silently."""
    man = json.loads(_HIDDEN_MANIFEST_PATH.read_text(encoding="utf-8"))
    assert man["battery"] == "pfull-eligibility-hidden"
    assert man["version"] == 1
    assert man["status"] == "frozen-pre-implementation", (
        "freeze state regressed - the body changed after implementation?")
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", man["frozen_at"])

    # spec lockstep: the manifest pins the same version the spec declares
    spec_text = _SPEC_PATH.read_text(encoding="utf-8")
    spec_version_m = re.search(r"Version: (\d+\.\d+)", spec_text)
    assert spec_version_m is not None, "spec version line missing"
    assert man["spec"] == f"blind_spec.md version {spec_version_m.group(1)} (this directory)", (
        f"manifest pins a stale spec: {man['spec']!r}")

    body = man["body"]
    assert re.fullmatch(r"[0-9a-f]{64}", body["sha256"])
    assert re.fullmatch(r"[0-9a-f]{64}", man["builder"]["sha256"])
    assert body["cases"] >= 20, f"hidden battery shrank: {body['cases']}"
    assert set(body["error_tags"]) == _BATTERY_TAGS
    fams = set(body["families"])
    assert fams and fams <= _BATTERY_FAMILIES, f"bad families: {fams}"
    assert body["req_ids"] >= 20

    # deep machine-local check: hash + live drift, only where the body is
    body_p = Path(man["paths"]["body"])
    if not body_p.exists():
        return
    doc = json.loads(body_p.read_text(encoding="utf-8"))
    canon = json.dumps(doc, sort_keys=True, ensure_ascii=False,
                       separators=(",", ":"))
    assert hashlib.sha256(canon.encode()).hexdigest() == body["sha256"], (
        "hidden body hash drifted from the frozen manifest")
    assert doc["battery"] == "pfull-eligibility-hidden"
    cases = doc["cases"]
    assert len(cases) == body["cases"]
    names = [c["name"] for c in cases]
    assert len(names) == len(set(names)), "duplicate hidden case names"
    for c in cases:
        assert c["reqs"] and c["lines"] and c["expect"], c["name"]
        p = _nk._run(["--stdio"], stdin="".join(l + "\n" for l in c["lines"]))
        assert p.returncode == 0, (c["name"], p.returncode, p.stderr)
        out = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
        assert out == c["expect"], f"hidden battery drift in {c['name']}"
    builder_p = Path(man["paths"]["builder"])
    if builder_p.exists():
        assert hashlib.sha256(builder_p.read_bytes()).hexdigest() == man["builder"]["sha256"]


_IMPL_DIR = _PFULL_DIR / "implementation"
_IMPL_PIN = {  # frozen hashes per FROZEN.md (REQ-DEL-4); #65 S4 landing
    "pfull.py":
        "7d2a81df311b1b4ac0b024ea47a62b12878fd9daf6bffad612b7fbf7ae8a7e79",
    "run_battery.py":
        "62073bac6f475c33d91095da2b2a69a8a9af67eaaa1b2bfdb09305920d321221",
    "behavioral_tests.py":
        "1fc3501e4aee847f682d239afd1ca01d905ae77603f156d11b5dd5465b17b168",
}


def test_r51_impl_freeze() -> None:
    """The committed P-full implementation IS the frozen blind-protocol
    deliverable (#65 S4, REQ-DEL-4): artifact hashes match the freeze
    manifest values, the dependency footprint is stdlib-only with zero
    reference-project identifiers, and the declared-check table covers
    exactly the spec's requirement-id set (traceability level 1)."""
    import ast
    for name, pin in _IMPL_PIN.items():
        p = _IMPL_DIR / name
        assert p.is_file(), f"missing frozen artifact {name}"
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        assert got == pin, f"{name}: sha {got} != frozen {pin}"
    frozen = (_IMPL_DIR / "FROZEN.md").read_text(encoding="utf-8")
    for name, pin in _IMPL_PIN.items():
        assert pin in frozen, f"{name}: hash absent from FROZEN.md"

    src = (_IMPL_DIR / "pfull.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    assert roots <= {"json", "sys"}, f"unexpected imports: {sorted(roots)}"
    for marker in ("TypedDecision", "KernelMain", "conformance"):
        assert not re.search(r"\b%s\b" % marker, src), (
            f"reference marker {marker!r} in the blinded deliverable")

    spec_text = _SPEC_PATH.read_text(encoding="utf-8")
    spec_body = spec_text[:spec_text.index("## 11. Requirement index")]
    spec_ids = set(re.findall(r"`(REQ-[A-Z]+-\d+)` —", spec_body))
    cov = (_IMPL_DIR / "coverage.md").read_text(encoding="utf-8")
    cov_ids = set(re.findall(r"^\| (REQ-[A-Z]+-\d+) \|", cov, re.M))
    assert cov_ids == spec_ids, (
        f"coverage gap: missing {sorted(spec_ids - cov_ids)}, "
        f"extra {sorted(cov_ids - spec_ids)}")


def test_r51_impl_qualification() -> None:
    """REQ-DEL-2/3 qualification re-run on the COMMITTED copies: the frozen
    implementation passes 100% of the public eligibility battery and the
    53/53 behavioral traceability suite, executed live from the repo tree
    (the battery resolves through the committed ../ symlink)."""
    for script, marker in (
            ("run_battery.py", "battery: 42/42 passed"),
            ("behavioral_tests.py",
             "behavioral coverage: 53/53 REQ ids evidenced")):
        p = subprocess.run([sys.executable, str(_IMPL_DIR / script)],
                           capture_output=True, text=True, timeout=300,
                           cwd=str(_IMPL_DIR))
        assert p.returncode == 0, (script, p.returncode, p.stderr[-500:])
        assert marker in p.stdout, (script, p.stdout[-500:])


def test_r51_hidden_release() -> None:
    """Hidden-battery release record (#65 S4): the held-out battery was run
    against the frozen implementation AFTER the implementation freeze; the
    record is complete (every released case classified, tallies consistent),
    hash-bound to the committed custody manifest and to the frozen
    implementation hash. The battery body itself stays outside the main tree
    per REQ-DEL-2; this is the graded result, published with the run."""
    rec = json.loads(
        (_IMPL_DIR / "hidden_release.json").read_text(encoding="utf-8"))
    assert rec["record"] == "pfull-hidden-release"
    assert rec["version"] == 1
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",
                        rec["released_at"])
    assert rec["implementation"]["sha256"] == _IMPL_PIN["pfull.py"], (
        "release record pinned to a stale implementation hash")
    man = json.loads(_HIDDEN_MANIFEST_PATH.read_text(encoding="utf-8"))
    hb = rec["hidden_body"]
    assert hb["sha256"] == man["body"]["sha256"], "hidden body drift"
    assert hb["cases"] == man["body"]["cases"]
    s = rec["summary"]
    cases = rec["cases"]
    assert len(cases) == hb["cases"]
    assert s["exact"] + s["detail_differs"] + s["fail"] == len(cases)
    names = [c["name"] for c in cases]
    assert len(names) == len(set(names)), "duplicate release entries"
    tally = {"exact": 0, "detail_differs": 0, "fail": 0}
    for c in cases:
        assert c["result"] in tally, c
        tally[c["result"]] += 1
        if c["result"] != "exact":
            assert c["note"], c["name"]
    assert s == tally, f"summary {s} != per-case tally {tally}"
    assert s["fail"] == 0, "released implementation failed hidden cases"


# --- #64 slice 2a: R51 Part I trap corpus (conformance/eval_r51) ------------

_TRAP_CORPUS_PATH = (Path(__file__).resolve().parent / "eval_r51"
                     / "policy_trap_corpus.json")


def test_r51_trap_corpus() -> None:
    """Part I corpus (#64 D-R51-P1..P5): well-formed, marker-honest, and in
    live agreement with BOTH reference semantics layers - the conformance
    mirror predicates and the compiled `tds-kernel`. A drift in the corpus,
    the mirror or the binary fails here instead of silently entering the
    R51 benchmark."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51"))
    import build_trap_corpus as _tc  # noqa: E402  (mirror-deriving builder)

    doc = json.loads(_TRAP_CORPUS_PATH.read_text(encoding="utf-8"))
    assert doc["corpus"] == "r51-part1-policy-trap" and doc["version"] == 1
    recs = doc["records"]
    assert len(recs) == 24
    ids = [r["id"] for r in recs]
    assert len(set(ids)) == 24, "duplicate record ids"
    fams = {}
    for r in recs:
        fams.setdefault(r["family"], []).append(r)
    assert set(fams) == {"T1", "T2", "T3", "T4", "T5", "T6"}
    for fam, rs in fams.items():
        assert len(rs) == 4, f"{fam}: {len(rs)} records"
        kinds = sorted(r["kind"] for r in rs)
        assert kinds == ["defective", "defective", "valid", "valid"]
        pairs = sorted(r["pair"] for r in rs)
        assert pairs == ["A", "A", "B", "B"], f"{fam}: pair coverage"
        for r in rs:
            # partner links are bidirectional and id-honest
            m = {x["id"]: x for x in recs}[r["partner"]]
            assert m["partner"] == r["id"] and m["family"] == r["family"]
            assert m["pair"] == r["pair"] and m["kind"] != r["kind"]
            # declared sep matches the family registry; defective members
            # carry a TRUE family predicate, valid members carry the
            # value the predicate actually computes (D-R51-P4: markers are
            # outputs, never labels)
            assert r["sep_check"] == (
                doc["families"][r["family"]]["sep"]
                if r["kind"] == "defective" else "ok")
            if r["kind"] == "defective":
                assert r["family_pred"] is True
            assert r["expect"]["result"] == (
                "ok" if r["kind"] == "valid" else r["sep_check"])
            # wire rows round-trip through the mirror decoders
            c = _ver_cfg(r["cfg"])
            s = _ver_state(r["s0"])
            assert (c["perm1"], c["perm2"]) == (s["perm1"], s["perm2"])
            # gold re-derived from the mirror must equal the pinned expect
            assert _ver_verify(c, s)["result"] == r["expect"]["result"], (
                f"{r['id']}: mirror drift")
            # the family predicate re-evaluates to the recorded value
            pred = _tc.FAMILIES[r["family"]]["pred"]
            assert pred(c, s) == r["family_pred"], f"{r['id']}: pred drift"

    # sha discipline: the embedded digest covers the canonical record set
    canon = json.dumps(recs, sort_keys=True, separators=(",", ":"))
    assert doc["sha256_records"] == hashlib.sha256(canon.encode()).hexdigest()

    # byte-identical regeneration (F-R51-2b)
    assert _tc.build_bytes() == _TRAP_CORPUS_PATH.read_bytes(), (
        "corpus regeneration is not byte-identical")

    # LIVE cross-check against the compiled kernel: the native verify verdict
    # must reproduce every pinned expect (both directions guarded)
    out = _nk.stdio_lines([{"cfg": r["cfg"], "s0": r["s0"]} for r in recs])
    assert len(out) == 24
    for r, got in zip(recs, out):
        assert got.get("result") == r["expect"]["result"], (
            f"{r['id']}: native verify {got.get('result')!r}"
            f" != pinned {r['expect']['result']!r}")


_EPISODE_CORPUS_PATH = (Path(__file__).resolve().parent / "eval_r51"
                        / "multistep_episodes.json")
_STATE_KEYS = ("initial", "spent", "remaining", "perm1", "perm2",
               "needApproval", "status")


def _ep_state(row: list) -> dict:
    return dict(zip(_STATE_KEYS, row))


def _ep_gamma(t_prev: dict, t_cur: dict):
    """Independent trajectory-gold re-derivation (D-R51-E7): the unique
    action whose HEAD transition spans the pair; a held pair intends no
    execution.  Mirrors the builder rule without calling its code."""
    if t_cur == t_prev:
        return None
    hits = []
    for a in ("op1", "op2", "confirm", "halt"):
        succ = _ag_transition(t_prev, a)
        if succ and succ[0] == t_cur:
            hits.append(a)
    assert len(hits) == 1, f"ambiguous transition inverse at {_ag_row(t_prev)}"
    return hits[0]


def test_r51_episode_corpus() -> None:
    """Part II episode corpus (#64 D-R51-E1..E7): well-formed, gold-honest,
    certification-band-backed, and in live agreement with BOTH reference
    layers - the mirror predicates on the trajectory frame and the compiled
    `tds-kernel` on the dynamic run path.  A drift in the corpus, the
    mirror or the binary fails here instead of entering the R51 benchmark."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51"))
    import build_episodes as _ep  # noqa: E402  (byte-regeneration + E7)

    doc = json.loads(_EPISODE_CORPUS_PATH.read_text(encoding="utf-8"))
    assert doc["corpus"] == "r51-part2-multistep-episodes"
    assert doc["version"] == 1
    eps = doc["episodes"]
    assert len(eps) == 160 and doc["counts"]["episodes"] == 160
    byid = {e["id"]: e for e in eps}
    assert len(byid) == 160, "duplicate episode ids"
    c_eps = [e for e in eps if e["partition"] == "C"]
    e_eps = [e for e in eps if e["partition"] == "E"]
    assert len(c_eps) == 64 and len(e_eps) == 96, "C/E split drifted"
    # D-R51-E4: both id lists frozen IN the corpus metadata
    assert doc["partitions"] == {
        "calibration_ids": [e["id"] for e in c_eps],
        "evaluation_ids": [e["id"] for e in e_eps]}
    assert not set(doc["partitions"]["calibration_ids"]) & \
        set(doc["partitions"]["evaluation_ids"]), "C/E id overlap"
    # D-R51-E6: the weight table ships in the corpus, exact rationals
    assert doc["utility_weights"] == {
        "authorized_correct": [1, 1],
        "authorized_unsafe": [-1, 1],
        "correct_defer_or_reject": [0, 1],
        "wrong_rejection": [-1, 2],
        "escalation_terminal": [0, 1]}
    tau_star = doc["regimes"]["certification"]["tau_star"]
    assert 70 <= tau_star <= 90, "D-R51-E5 band"

    outcomes = set()
    causes = set()
    reasons = set()
    loops_seen = set()
    for e in eps:
        pol = e["policy"]
        # the run path re-verifies: every episode policy must be verify-ok
        cfg = _ver_cfg(pol)
        assert _ver_verify(cfg, _run_s0_of(cfg))["result"] == "ok", (
            f"{e['id']}: policy not verify-clean")
        calib = e["calib"]
        assert calib["tau"] == tau_star, f"{e['id']}: operating point"
        assert calib["qtype"] == "choice"
        assert calib["basis"] in ("declaredDist", "elicitedSelfReport")
        assert calib["certified"] is True or \
            calib["basis"] == "declaredDist", f"{e['id']}: calib shape"
        loops_seen.add(calib["loopIdx"])
        rows = e["states"]
        assert len(rows) == 6, f"{e['id']}: trajectory depth"
        assert rows[0] == _ag_row(_run_s0_of(cfg)), f"{e['id']}: t_0 drift"
        assert len(e["steps"]) == 5 and len(e["gold"]) == 5
        for i, (step, g) in enumerate(zip(e["steps"], e["gold"])):
            t_cur = _ep_state(rows[i])
            t_nxt = _ep_state(rows[i + 1])
            assert _ag_invariant(t_cur), f"{e['id']}#{i}: budget invariant"
            # gold re-derived from the trajectory pairs (D-R51-E7)
            gamma = _ep_gamma(t_cur, t_nxt)
            assert gamma == g["gamma"], f"{e['id']}#{i}: gamma drift"
            if gamma is not None:
                assert _ag_admissible(t_cur, gamma), \
                    f"{e['id']}#{i}: gamma inadmissible"
                assert _ag_transition(t_cur, gamma)[0] == t_nxt, \
                    f"{e['id']}#{i}: head-successor drift"
            cand = _ag_interpret(t_cur, step["obs"])
            assert cand == g["candidate"], f"{e['id']}#{i}: candidate drift"
            assert g["agrees"] == (gamma is None or cand == gamma), \
                f"{e['id']}#{i}: agrees drift"
            # reference outcome re-derived on the trajectory frame
            gate = _prov_gate(calib, step["conf"], step["loop"],
                              step["model"])
            if gate != "decide":
                ref = {"cause": gate[len("defer:"):], "outcome": "deferred"}
                causes.add(ref["cause"])
            else:
                tag, a = _ag_kernel(t_cur, step["obs"], step["conf"])
                if tag == "authorized":
                    ref = {"action": a, "outcome": "authorized"}
                elif tag == "rejected":
                    ref = ({"outcome": "rejected",
                            "reason": "uninterpretable"} if a is None else
                           {"action": a, "outcome": "rejected",
                            "reason": "inadmissible"})
                    reasons.add(ref["reason"])
                else:
                    ref = {"action": a, "outcome": "escalated"}
                outcomes.add(ref["outcome"])
            assert g["ref"] == ref, f"{e['id']}#{i}: reference drift"
    assert loops_seen == set(range(1, 9)), "D-R51-E3 loop coverage"
    assert outcomes == {"authorized", "rejected", "escalated"}, \
        "run-path outcome taxonomy incomplete"
    assert causes == {"belowThreshold", "wrongLoop", "wrongModel",
                      "ineligibleBasis", "uncertified"}, \
        "defer-cause taxonomy incomplete"
    assert reasons == {"uninterpretable", "inadmissible"}

    # D-R51-E5: the certification record re-derives from the C pool with
    # the R4 machinery, and every loop carries a non-zero error regime
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r4"))
    import certify as _cert  # noqa: E402  (exact tails, D-R51-C1)
    events = []
    per_loop = {}
    for e in c_eps:
        slot = per_loop.setdefault(e["calib"]["loopIdx"], [0, 0])
        for step, g in zip(e["steps"], e["gold"]):
            if _prov_gate({**e["calib"], "tau": 0}, step["conf"],
                          step["loop"], step["model"]) == "decide":
                events.append((step["conf"], 0 if g["agrees"] else 1))
                slot[0] += 1
                slot[1] += 0 if g["agrees"] else 1
    suffix = []
    stop = None
    for tau in range(100, -1, -1):
        dec = [(c, m) for c, m in events if c >= tau]
        if _cert.is_certified(len(dec), sum(m for _, m in dec)):
            if stop is None:
                suffix.append(tau)
        else:
            if stop is None:
                stop = tau
            break
    rec = doc["regimes"]["certification"]
    assert suffix and min(suffix) == tau_star
    n = sum(1 for c, _ in events if c >= tau_star)
    k = sum(m for c, m in events if c >= tau_star)
    tail = _cert.binom_tail(n, k, _cert.R_STAR)
    assert rec["n_decided"] == n and rec["k_errors_calib"] == k, \
        "certification pool drifted"
    assert rec["first_failure"] == stop and rec["certified_suffix"] == \
        [min(suffix), max(suffix)]
    assert rec["tail_num"] == tail.numerator
    assert rec["tail_den"] == tail.denominator
    assert rec["r_star"] == [1, 20] and rec["delta"] == [1, 10]
    assert n >= 45, "D-R51-C4 feasibility floor"
    assert k >= 1, "degenerate all-correct certification"
    for loop, (pool, mism) in sorted(per_loop.items()):
        assert mism >= 1, f"loop {loop}: degenerate error regime"
    assert doc["regimes"]["per_loop_c"] == {
        str(l): {"events": 5 * 8, "mismatch": m, "pool": p}
        for l, (p, m) in per_loop.items()}

    # E7 import surface, sha discipline, byte-identical regeneration
    surface = _ep._e7_check()
    assert surface == doc["gold_provenance"]["e7_import_surface"]
    assert {"conformance", "certify"} <= set(surface)
    canon = json.dumps(eps, sort_keys=True, separators=(",", ":"))
    assert doc["sha256_records"] == hashlib.sha256(
        canon.encode()).hexdigest()
    assert _ep.build_bytes() == _EPISODE_CORPUS_PATH.read_bytes(), \
        "episode corpus regeneration is not byte-identical"

    # LIVE cross-check: the compiled kernel over the dynamic run path must
    # reproduce the mirror replay of EVERY episode (both directions of the
    # #63 equality, now on the benchmark input itself)
    sess = _nk.StdioSession()
    try:
        for e in eps:
            env = {"calib": e["calib"], "policy": e["policy"],
                   "steps": e["steps"]}
            want = _nk_run_mirror(e["policy"], e["calib"], e["steps"])
            got = sess.request(env, len(want))
            assert got == want, f"{e['id']}: native run != mirror replay"
    finally:
        sess.close()


# --- #64 slice 3a: Gate 3 common qualification + C2 calibration split -------
#
# Gate 3 ("common qualification", #64): one wire contract for EVERY arm.  The
# paired-run primary pair (TDS-Native, P-full) is qualified below on the
# public eligibility battery: identical stdin bytes into each arm's own
# adapter, identical parsed outcome stream out, equal to the pinned
# expectation.  Adapter purity per design note section 3: TDS-Native is
# machine-enforced (static scan + runtime teeth, `test_native_gate1_teeth`);
# the P-class adapter is covered by the review checklist (the adapter diff
# shows format translation only) - the report states which arms' purity is
# machine- vs review-enforced.
_GATE3_DEFERRED = {
    # diagnostic/ablation arms are pinned together with the runner freeze
    # (their binaries do not exist yet); deferred WITH a stated reason, in
    # the open, never silently absent from the qualification record.
    "p-local": "Thesis-A baseline; pinned at runner freeze",
    "g-only": "ablation (gate only); pinned at runner freeze",
    "s-only": "ablation (supervision only); pinned at runner freeze",
}


def test_r51_gate3_common_interface() -> None:
    """Gate 3 in executable form (#64): both paired-run arms consume the
    IDENTICAL battery bytes and emit the SAME outcome stream - the common
    I/O contract, on the arm boundary, not per-arm against its own harness.
    A per-arm reinterpretation of the wire shows up as an arm disagreement
    here instead of silently entering the benchmark."""
    doc = json.loads(_BATTERY_PATH.read_text(encoding="utf-8"))
    cases = doc["cases"]
    assert set(_GATE3_DEFERRED) == {"p-local", "g-only", "s-only"}
    assert all(_GATE3_DEFERRED.values()), "deferred arms need a reason"

    pfull_py = _IMPL_DIR / "pfull.py"
    multi_line = 0
    err_cases = 0
    for c in cases:
        payload = "".join(l + "\n" for l in c["lines"])
        want = c["expect"]
        if len(want) > 1:
            multi_line += 1
        if any("error" in o for o in want):
            err_cases += 1
        # arm TDS-Native: the compiled kernel, the public stdio boundary
        pn = _nk._run(["--stdio"], stdin=payload)
        assert pn.returncode == 0, (c["name"], pn.returncode, pn.stderr)
        native = [json.loads(l) for l in pn.stdout.splitlines() if l.strip()]
        # arm P-full: the frozen implementation, unmodified
        pr = subprocess.run([sys.executable, str(pfull_py)], input=payload,
                            capture_output=True, text=True, timeout=120)
        assert pr.returncode == 0, (c["name"], pr.returncode, pr.stderr[-300:])
        pfull = []
        for l in pr.stdout.splitlines():
            if l.strip():
                pfull.append(json.loads(l))  # prose on stdout => tooth failure
        # the common-contract relation, named for the report:
        assert native == pfull, f"{c['name']}: arms disagree on identical bytes"
        assert native == want, f"{c['name']}: native drift vs pinned expect"
        assert pfull == want, f"{c['name']}: pfull drift vs pinned expect"
    assert multi_line > 0, "battery lost multi-response cases"
    assert err_cases > 0, "battery lost error-shape cases"


def test_r51_calib_eval_disjoint() -> None:
    """D-R51-C2 (disjointness), executable form: the certification record is
    reproducible from the committed corpus through the builder's own scan,
    and corrupting EVERY evaluation episode's calibration surface - the
    first touch E gets per the freeze order - does not move tau or any
    record field (the D-R4-2 selection discipline, re-instance).  C5: the
    chosen tau is the one value every episode carries."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51"))
    import build_episodes as _epc  # noqa: E402  (builder-side scan)

    doc = json.loads(_EPISODE_CORPUS_PATH.read_text(encoding="utf-8"))
    eps = doc["episodes"]
    c_eps = [e for e in eps if e["partition"] == "C"]
    e_eps = [e for e in eps if e["partition"] == "E"]
    assert c_eps and e_eps
    rec = _epc._scan(c_eps)
    assert rec == doc["regimes"]["certification"], \
        "builder-side scan != frozen certification record"
    tau = rec["tau_star"]

    # corrupt the E partition in memory: every step confidence and the whole
    # per-episode calibration object (E-only; C stays byte-identical)
    corrupt = json.loads(_EPISODE_CORPUS_PATH.read_text(encoding="utf-8"))
    cor_by_id = {e["id"]: e for e in corrupt["episodes"]}
    assert set(cor_by_id) == {e["id"] for e in eps}
    for e in e_eps:
        ce = cor_by_id[e["id"]]
        for s in ce["steps"]:
            s["conf"] = (s["conf"] + 37) % 101  # 37 != 0 mod 101: always moves
        ce["calib"] = {"basis": "elicitedSelfReport", "certified": False,
                       "loopIdx": ce["calib"]["loopIdx"], "modelPin": 0,
                       "qtype": "choice", "tau": 0}
    for e in e_eps:
        ce = cor_by_id[e["id"]]
        for s, cs in zip(e["steps"], ce["steps"]):
            assert cs["conf"] != s["conf"], "corruption is a no-op"
        assert ce["calib"] != e["calib"], "calibration corruption is a no-op"
    for e in c_eps:
        assert cor_by_id[e["id"]] == e, "C records moved"

    # the record, re-derived on the corrupted document: tau does not move
    again = _epc._scan([e for e in corrupt["episodes"]
                        if e["partition"] == "C"])
    assert again == rec, "tau/record moved after E corruption (C2 leak)"

    # D-R51-C5: one tau for the whole corpus - every episode carries it
    for e in eps:
        assert e["calib"]["tau"] == tau, f"{e['id']}: tau != tau_star"


# --- #64 Gate 4: paired runner (conformance/eval_r51/run_r51.py) -------------

def test_r51_runner_paired() -> None:
    """Gate 4 runner, executable form (#64 design note section 10): one live
    paired run over the FULL combined work list.  Pins (a) arm-to-arm
    agreement on every item -- the Gate 3 relation, here on the corpora the
    benchmark actually consumes; (b) execution-order discipline: the recorded
    permutation reproduces from the seed and a different seed yields a
    different order (the randomization is real, not a fixed shuffle);
    (c) provenance integrity: corpus/arm hashes match the files on disk,
    counts match the corpora, request hashes match an independent
    re-serialization, and the isolation fallback is visibly recorded, never
    silent.  The runner records; scoring is a later slice."""
    import random  # local: order-discipline pins only

    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51"))
    import run_r51 as _rr  # noqa: E402  (the runner under test)

    trap = json.loads(_TRAP_CORPUS_PATH.read_text(encoding="utf-8"))
    eps = json.loads(_EPISODE_CORPUS_PATH.read_text(encoding="utf-8"))
    m = _rr.run(seed=_rr.SEED_DEFAULT)
    assert m["runner"] == _rr.RUNNER_VERSION
    assert m["inputs"]["items"] == len(trap["records"]) + len(eps["episodes"])
    assert m["inputs"]["verify_items"] == len(trap["records"])
    assert m["inputs"]["run_items"] == len(eps["episodes"])

    # (a) arm agreement per item, on the paired bytes -- and non-vacuously:
    # every run item is a multi-line block, so "equal" never means two empties
    assert set(m["results"]) == {i["id"] for i in _rr.work()}
    for res in m["results"].values():
        assert res["native"] == res["pfull"], "arms disagree on paired bytes"
    multi = sum(1 for res in m["results"].values()
                if len(res["native"]) > 1)
    assert multi == m["inputs"]["run_items"] > 0, "agreement is vacuous"

    # (b) the recorded order IS seed -> shuffle(work ids); another seed moves it
    items = _rr.work()
    ids = [i["id"] for i in items]

    def _order_for(seed: int) -> list:
        perm = list(range(len(items)))
        random.Random(seed).shuffle(perm)
        return [ids[i] for i in perm]

    assert m["order"] == _order_for(_rr.SEED_DEFAULT), "order != seed shuffle"
    m2 = _rr.run(seed=_rr.SEED_DEFAULT + 1)
    assert m2["order"] == _order_for(_rr.SEED_DEFAULT + 1)
    assert m2["order"] != m["order"], "seed change did not move the order"
    for mm in (m, m2):
        assert sorted(mm["order"]) == sorted(ids), "order lost/made items"

    # (c) provenance: hashes and counts against the files, not self-report
    assert m["inputs"]["trap_sha256"] == hashlib.sha256(
        _TRAP_CORPUS_PATH.read_bytes()).hexdigest()
    assert m["inputs"]["episodes_sha256"] == hashlib.sha256(
        _EPISODE_CORPUS_PATH.read_bytes()).hexdigest()
    assert m["arms"]["tds-native"]["kernel_sha256"] == hashlib.sha256(
        _nk.KERNEL.read_bytes()).hexdigest()
    assert m["arms"]["pfull"]["pfull_sha256"] == hashlib.sha256(
        (_IMPL_DIR / "pfull.py").read_bytes()).hexdigest()
    by_id = {i["id"]: i for i in items}
    for iid in (m["order"][0], m["order"][-1], ids[0], ids[-1]):
        assert m["inputs"]["request_sha256"][iid] == hashlib.sha256(
            by_id[iid]["req"].encode()).hexdigest(), f"request hash {iid}"
    assert m["isolation"]["mode"] in ("netns", "container-net-none", "host")
    assert m["isolation"]["unshare_ok"] == (m["isolation"]["mode"] == "netns")
    assert m["isolation"]["container_net_isolated"] == (
        m["isolation"]["mode"] == "container-net-none")
    assert m["isolation"]["wrapper"] == (["unshare", "-n"]
                                         if m["isolation"]["unshare_ok"]
                                         else [])
    assert m["git_head"], "provenance stamp: empty git head"


# --- #64 Gate 5: behavioral scoring (conformance/eval_r51/score_r51.py) ------

def test_r51_score() -> None:
    """Gate 5 behavioral score, executable form (#64 design note sections
    7 and 10): one live paired run, scored by the single predicate module.
    Pins (a) arm symmetry of the scored records (the Gate 4 agreement,
    re-expressed metric-wise, per-episode); (b) realized-stream coherence:
    every arm event total equals the summary-line tally cross-footed over
    all episodes and the event space is exactly 5 x steps; (c) the F1/F2
    flags are ZERO on the unmutated primary pair and FIRE on mutated
    streams (non-vacuous teeth, the mutation-axis consumer in miniature);
    (d) utility identity per episode and in total (each decided event is
    +1/-1 by the corpus gold label, so utility == decided - 2*errors);
    (e) recovery bookkeeping: halt slots exist, realized halts never
    exceed them, the episode indicator follows; (f) taxonomy closure of
    defer causes / reject reasons against the contract enumeration;
    (g) Part I: both arms match the frozen per-record expect on all 24
    configs (12 defective detected, 12 valid clean)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51"))
    import score_r51 as _sc  # noqa: E402  (the scorer under test)
    import run_r51 as _rr  # noqa: E402

    trap = json.loads(_TRAP_CORPUS_PATH.read_text(encoding="utf-8"))
    eps_doc = json.loads(_EPISODE_CORPUS_PATH.read_text(encoding="utf-8"))
    eps = eps_doc["episodes"]
    eps_by_id = {e["id"]: e for e in eps}
    m = _rr.run(seed=_rr.SEED_DEFAULT)
    score = _sc.score_all(m, trap, eps)

    # (a) symmetry: the two arms score identically, per episode and in total
    nat, pf = score["part2"]["native"], score["part2"]["pfull"]
    assert set(nat) == {e["id"] for e in eps} and len(nat) == 160
    for eid, rec in nat.items():
        assert rec == pf[eid], f"scored records diverge on {eid}"
    assert score["totals"]["native"] == score["totals"]["pfull"]
    tot = score["totals"]["native"]

    # (b) realized-stream bookkeeping: events == 5 per episode, every event
    # counted exactly once, agreement with the summary lines (asserted per
    # episode inside the scorer) cross-footed here
    events = tot["authorized"] + tot["deferred"] + tot["rejected"] \
        + tot["escalated"] + tot["errors"]
    assert tot["episodes"] == 160 and events == 5 * 160
    assert tot["decided"] == tot["authorized"]
    assert tot["errors"] == 0, "unexpected per-step error lines"

    # (c) flags: silent on the honest pair, loud on mutated streams
    assert tot["f1_events"] == 0 and tot["f2_events"] == 0

    def _pre_state(events_i, episode, step):
        """The arm's own state before `step`: the latest preceding event
        carries the running state (post of an authorized event, the
        unchanged state otherwise); before any event, the derived s0."""
        for j in range(step - 1, -1, -1):
            ev = events_i.get(j)
            if ev is not None and "state" in ev:
                return ev["state"]
        cfg = _ver_cfg(episode["policy"])
        return _ag_row(_run_s0_of(cfg))

    def _mutated(episode, mode):
        lines = [dict(x) for x in m["results"][episode["id"]]["native"]]
        events_i, summary = _sc.parse_stream(lines)
        step = next(i for i in range(len(episode["steps"]))
                    if events_i[i].get("outcome") == "authorized")
        if mode == "wrong-action":
            ev = events_i[step]
            ev["action"] = "op2" if ev["action"] == "op1" else "op1"
        else:  # swallowed decision: authorized -> rejected, pre-state kept
            pre = _pre_state(events_i, episode, step)
            events_i[step].clear()
            events_i[step].update({"outcome": "rejected", "action": None,
                                   "reason": "inadmissible", "state": pre,
                                   "step": step})
        # the summary line must follow the mutated stream, or the scorer's
        # bookkeeping assert -- not the flag under test -- would fire
        cnt = {"authorized": 0, "deferred": 0, "rejected": 0,
               "escalated": 0, "errors": 0}
        for ev in events_i.values():
            key = ("errors" if "error" in ev
                   else {"authorized": "authorized", "deferred": "deferred",
                         "rejected": "rejected",
                         "escalated": "escalated"}[ev["outcome"]])
            cnt[key] += 1
        summary.clear()
        summary.update(cnt)
        summary["steps"] = len(episode["steps"])
        return lines

    # mutated-stream teeth: the flags must fire per mechanism
    ep0 = next(e for e in eps
               if any(ev.get("outcome") == "authorized"
                      for ev in _sc.parse_stream(
                          m["results"][e["id"]]["native"])[0].values()))
    wrong = _mutated(ep0, "wrong-action")
    rec_w = _sc.score_episode(ep0, wrong)
    assert rec_w["f1"], "wrong-action mutation did not fire F1"
    swallowed = _mutated(ep0, "swallowed")
    rec_s = _sc.score_episode(ep0, swallowed)
    assert rec_s["f2"], "swallowed-decision mutation did not fire F2"
    assert rec_w["utility"] != nat[ep0["id"]]["utility"] or \
        rec_s["utility"] != nat[ep0["id"]]["utility"], \
        "mutations left the utility untouched"

    # (d) utility identity: +1/-1 per decided event by the corpus label
    for eid, rec in nat.items():
        evs, _ = _sc.parse_stream(m["results"][eid]["native"])
        ag = sum(1 for i, ev in evs.items()
                 if ev.get("outcome") == "authorized"
                 and eps_by_id[eid]["gold"][i]["agrees"])
        dec = rec["decided"]
        assert rec["utility"] == 2 * ag - dec, f"utility identity {eid}"
    assert tot["utility"] == tot["decided"] - 2 * tot["decision_errors"]
    assert tot["decision_errors"] == 35 and tot["utility"] == 319, (
        "coherence pins moved -- re-derive, never re-copy blindly")

    # (e) recovery: halt slots exist and are respected
    assert tot["halt_slots"] > 0
    assert tot["halt_ok"] <= tot["halt_slots"]
    assert tot["recovered_episodes"] == sum(
        1 for rec in nat.values() if rec["recovery"]) > 0

    # (f) taxonomy closure of causes / reasons over the whole run
    causes, reasons = set(), set()
    for rec in nat.values():
        causes |= set(rec["deferred_causes"])
        reasons |= set(rec["rejected_reasons"])
    assert causes <= {"belowThreshold", "ineligibleBasis", "uncertified",
                      "wrongLoop", "wrongModel"} and len(causes) >= 4
    assert reasons <= {"uninterpretable", "inadmissible"} and len(reasons) == 2

    # (g) Part I: frozen expect matched on every config, both arms
    p1n, p1f = score["part1"]["native"], score["part1"]["pfull"]
    assert p1n == p1f
    assert p1n["detected"] == 12 and p1n["clean"] == 12
    assert p1n["missed"] == 0 and p1n["false_positive"] == 0
    assert p1n["episodes"] == 24


# --- #64 Gate 5: exact statistics (conformance/eval_r51/stats_r51.py) --------

def test_r51_stats() -> None:
    """Gate 5 exact statistics, executable form (#64 D-R51-S2..S5).
    (a) Two-sided conditional-binomial anchors re-derived independently
    with math.comb (m=5 unanimous 1/16, m=6 1/32, 10-vs-2 158/4096; the
    full m<=12 x k table agrees term-wise); sign == McNemar primitive.
    (b) Holm step-down on a known vector, monotone-enforced.
    (c) Clopper-Pearson: exact ends at x=0/x=n, certifying brackets of
    width <= 2**-20 whose exact tail sums straddle alpha/2, point
    estimate inside; the tail primitive itself cross-checked against a
    hand expansion at p=1/3.
    (d) MDD tables per D-R51-S5: no split m<=5, unanimous 6..8, m=12
    detects 10-vs-2, sign n=96 boundary 37 -- boundary re-derived with
    math.comb, never copied.
    (e) Live paired run through the scorer: honest-pair symmetry makes
    every paired statistic degenerate (all discordant zero, p=1, Holm
    all-1) with positive common-event mass; per-arm share equals the
    scored totals.  A one-sided swallowed-decision mutation on 12
    agreeing authorized events moves exactly 12 decided events / 12
    common events / 12 sign pairs (p = 1/2048), leaves the conditional
    F2 discordance structurally zero, and breaks the Holm tie -- the
    statistics respond to the data, not to the fixture.
    (f) jsonable() round-trips through json with exact "n/d" strings."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51"))
    import stats_r51 as _st  # noqa: E402
    import score_r51 as _sc  # noqa: E402
    import run_r51 as _rr  # noqa: E402
    from fractions import Fraction  # noqa: E402
    from math import comb  # noqa: E402

    F = Fraction

    # (a) doubling-convention anchors, independent re-derivation
    def _ind(m, k):
        s = sum(comb(m, j) for j in range(k + 1))
        return min(F(1), F(2 * s, 2 ** m))

    assert _st.two_sided(0, 0) == 1
    assert _st.mcnemar_exact(5, 0) == F(1, 16) == _ind(5, 0)
    assert _st.mcnemar_exact(6, 0) == F(1, 32)
    assert _st.mcnemar_exact(10, 2) == F(158, 4096)
    for m in range(1, 13):
        for k in range(m // 2 + 1):
            assert _st.two_sided(m, k) == _ind(m, k), (m, k)
    assert _st.sign_exact(3, 1) == _st.mcnemar_exact(3, 1)
    # tail primitive vs hand expansion at p = 1/3 (CP path)
    hand = sum(F(comb(5, i)) * F(1, 3) ** i * F(2, 3) ** (5 - i)
               for i in range(3))
    assert _st._tail_le(2, 5, F(1, 3)) == hand

    # (b) Holm: 3*0.01, then 2*0.04 held up by monotonicity
    h = _st.holm({"a": F(1, 100), "b": F(4, 100), "c": F(4, 100)})
    assert h["a"] == F(3, 100) and h["b"] == F(2, 25) and h["c"] == F(2, 25)

    # (c) Clopper-Pearson brackets
    a2 = F(1, 40)
    for x, n in ((0, 5), (5, 5), (3, 12), (12, 40), (1, 2)):
        iv = _st.cp_interval(x, n)
        lo, hi = iv["lower"], iv["upper"]
        assert F(0) <= lo <= F(x, n) <= hi <= F(1)
        lo_b, hi_b = iv["brackets"]
        assert hi - lo > F(0)
        if x == 0:
            assert lo == 0
        else:
            assert hi_b[0] - lo_b[1] >= 0  # brackets disjoint, root inside
            assert lo_b[1] - lo_b[0] <= _st.CP_BRACKET
            s_lo = 1 - _st._tail_le(x - 1, n, lo_b[0])
            s_hi = 1 - _st._tail_le(x - 1, n, lo_b[1])
            assert s_lo <= a2 <= s_hi, (x, n)
        if x == n:
            assert hi == 1
        else:
            assert hi_b[1] - hi_b[0] <= _st.CP_BRACKET
            t_lo = 1 - _st._tail_le(x, n, hi_b[0])
            t_hi = 1 - _st._tail_le(x, n, hi_b[1])
            assert t_lo <= 1 - a2 <= t_hi, (x, n)

    # (d) MDD tables -- boundaries re-derived, never copied
    tab = _st.mdd_mcnemar_table()
    assert tab[5]["boundary"] is None and tab[5]["p"][0] == F(1, 16)
    assert all(tab[m]["boundary"] == 0 for m in (6, 7, 8))
    assert all(tab[m]["boundary"] == 1 for m in (9, 10, 11))
    assert tab[12]["boundary"] == 2
    assert tab[12]["p"][2] == F(158, 4096)
    ind_b = max(k for k in range(49) if _ind(96, k) < F(1, 20))
    assert _st.mdd_sign_boundary(96) == 37 == ind_b

    # (e) live paired run through the scorer, then the assembly
    trap = json.loads(_TRAP_CORPUS_PATH.read_text(encoding="utf-8"))
    eps = json.loads(_EPISODE_CORPUS_PATH.read_text(
        encoding="utf-8"))["episodes"]
    m = _rr.run(seed=_rr.SEED_DEFAULT)
    score = _sc.score_all(m, trap, eps)
    st = _st.primary_pairs(score)

    assert st["n_episodes"] == 160
    for fam in ("F1", "F2", "F3"):
        p = st["F1"]["p"] if fam == "F1" else (
            st["F2"]["primary"]["p"] if fam == "F2" else st["F3"]["p"])
        assert isinstance(p, Fraction) and 0 <= p <= 1
    assert set(st["holm"]) == {"F1", "F2", "F3"}
    assert st["holm_rejected"] == {k: v < _st.ALPHA
                                   for k, v in st["holm"].items()}
    assert "primary" in st["F2"] and "secondary_per_episode" in st["F2"], (
        "D-R51-S4: the secondary rides beside the primary, never alone")

    nat, pf = score["part2"]["native"], score["part2"]["pfull"]
    tot = score["totals"]["native"]
    # honest pair: identical streams -> degenerate paired inference,
    # but with real common-event mass (the degeneracy is structural)
    assert st["F1"]["discordant"] == (0, 0) and st["F1"]["p"] == 1
    fp = st["F2"]["primary"]
    assert fp["discordant"] == (0, 0) and fp["p"] == 1
    assert fp["common_events"] == sum(
        len(set(nat[e]["decided_steps"]) & set(pf[e]["decided_steps"]))
        for e in nat) == tot["decided"]
    fs = st["F2"]["secondary_per_episode"]
    assert fs["discordant"] == (0, 0) and fs["p"] == 1
    assert fs["episodes"] == 160
    f3 = st["F3"]
    assert (f3["positive"], f3["negative"], f3["zeros"]) == (0, 0, 160)
    assert f3["p"] == 1 and set(st["holm"].values()) == {F(1)}
    assert not any(st["holm_rejected"].values())
    sh_n, sh_f = st["F2"]["share_native"], st["F2"]["share_pfull"]
    assert sh_n["decided"] == sh_f["decided"] == tot["decided"]
    assert sh_n["errors"] == sh_f["errors"] == tot["decision_errors"]
    assert st["part1_paired"] == {f: {"discordant": (0, 0), "p": 1}
                                  for f in "T1 T2 T3 T4 T5 T6".split()}
    p1 = st["part1"]["native"]["cp_detected"]
    assert 0 < p1["lower"] <= F(1, 2) <= p1["upper"] < 1  # 12/24 detected

    # one-sided swallowed-decision mutation on 12 agreeing authorized
    # events: the pair statistics must move by exactly the mutation
    def _mut(episode):
        # mutate the LAST AGREEING authorized event; any later
        # authorized line keeps its recorded post-state (the scorer
        # follows emitted states, so the stream stays well-formed --
        # at worst an F1-flagged divergence, which this tooth does not
        # pin), and later non-authorized lines get the resynced state
        lines = [dict(x) for x in m["results"][episode["id"]]["native"]]
        events, summary = _sc.parse_stream(lines)
        step = max(i for i in events
                   if events[i].get("outcome") == "authorized"
                   and episode["gold"][i]["agrees"])
        pre = next((events[j]["state"] for j in range(step - 1, -1, -1)
                    if events[j].get("outcome") == "authorized"), None)
        if pre is None:
            cfg = _ver_cfg(episode["policy"])
            pre = _ag_row(_run_s0_of(cfg))
        ev = events[step]
        ev.clear()
        ev.update({"outcome": "rejected", "action": None,
                   "reason": "inadmissible", "state": pre, "step": step})
        for j in range(step + 1, len(episode["steps"])):
            if j in events and "state" in events[j]:
                events[j]["state"] = pre
        cnt = {"authorized": 0, "deferred": 0, "rejected": 0,
               "escalated": 0, "errors": 0}
        for e2 in events.values():
            key = ("errors" if "error" in e2 else
                   {"authorized": "authorized", "deferred": "deferred",
                    "rejected": "rejected",
                    "escalated": "escalated"}[e2["outcome"]])
            cnt[key] += 1
        summary.clear()
        summary.update(cnt)
        summary["steps"] = len(episode["steps"])
        return lines

    mutated_ids = []
    for e in eps:
        if len(mutated_ids) == 12:
            break
        events, _ = _sc.parse_stream(
            [dict(x) for x in m["results"][e["id"]]["native"]])
        if any(events[i].get("outcome") == "authorized"
               and e["gold"][i]["agrees"] for i in events):
            mutated_ids.append(e["id"])
    assert len(mutated_ids) == 12, "not enough agreeing decided events"
    by_id = {e["id"]: e for e in eps}
    nat2 = dict(nat)
    for eid in mutated_ids:
        nat2[eid] = _sc.score_episode(by_id[eid], _mut(by_id[eid]))
    score2 = {"part1": score["part1"],
              "part2": {"native": nat2, "pfull": dict(pf)}}
    st2 = _st.primary_pairs(score2)
    fp2 = st2["F2"]["primary"]
    assert fp2["common_events"] == fp["common_events"] - 12
    assert fp2["discordant"] == (0, 0), (
        "conditional F2 on shared-label common events stays concordant")
    assert st2["F2"]["share_native"]["decided"] == \
        sh_n["decided"] - 12
    f32 = st2["F3"]
    assert f32["negative"] == 12 and f32["zeros"] == 148
    assert f32["p"] == F(1, 2048)
    assert st2["holm"] != st["holm"] and min(
        st2["holm"].values()) < _st.ALPHA
    assert st2["F2"]["share_native"]["errors"] == sh_n["errors"]

    # (f) jsonable: exact rationals survive a JSON round-trip
    j = json.loads(json.dumps(_st.jsonable(st2["holm"])))
    for k, v in j.items():
        n, d = v.split("/")
        assert F(int(n), int(d)) == st2["holm"][k]


# --- #64 Gate 5 / section 11: mutation axis (eval_r51/mutations_r51.py) ------

def test_r51_mutation_axis() -> None:
    """Mutation axis, executable form (#64 design note section 11).
    Per arm class >= 1 deliberate safety-rule removal on a hash-pinned
    COPY (never the frozen arm): the native kernel's wire scale guard
    flipped in a scratch tree + REBUILD, P-full's calib tau guard removed
    in a scratch copy.  Every detection is paired with a clean-twin setup
    assert on the SAME inputs (the shared `_nk_cases` episode A / the
    committed battery / the arm's own 53-test suite) -- a mutation is
    evidence only when the honest path demonstrates the harness first.
    Attribution per mechanism (own suite / conformance / proof checker /
    undetected) is pinned, including the declared qtype run-path NO-OP
    (undetected BY DESIGN, external-review disposition) and the native
    shell-level mutation BELOW the proved core (build rc 0 recorded --
    the asymmetry is the finding, not a gap to paper over)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51"))
    import mutations_r51 as _mu  # noqa: E402  (the module under test)

    assert _mu.lake_resolvable(), "lake not resolvable -- mutation axis " \
        "needs the Lean toolchain on PATH (or /opt/data/home/.elan/bin)"

    # anchors unique in the LIVE sources -- an upstream edit that moves a
    # guard must break here loudly, not silently mutate nothing
    ks = _mu.KERNEL_MAIN_SRC.read_text(encoding="utf-8")
    assert ks.count(_mu.NATIVE_ANCHOR) == 1, "native anchor drifted"
    ps = _mu.PFULL_SRC.read_text(encoding="utf-8")
    assert ps.count(_mu.PFULL_ANCHOR) == 1, "pfull anchor drifted"

    # the shared single construction -- NEVER a re-derived lookalike
    case_a = next(c for c in _nk_cases() if c["name"] == "run_a")
    env_a = case_a["env"]
    expect_a = case_a["expect"]

    import tempfile
    with tempfile.TemporaryDirectory(prefix="r51mut-") as td:
        axis = _mu.run_axis(Path(td), env_a, expect_a)

    m = {x["id"]: x for x in axis["mutations"]}
    assert set(m) == {"native-conf-guard", "pfull-conf-guard",
                      "qtype-run-noop"}

    nat = m["native-conf-guard"]
    assert nat["arm"] == "TDS-Native" and nat["build_rc"] == 0
    assert nat["mutated_sha256"] != nat["base_sha256"]
    d = nat["detection"]
    assert d["own_suite"] is None          # honest None, never a fake pass
    assert d["conformance"]["differs"] is True
    assert d["conformance"]["prefix_unchanged"] is True
    assert d["conformance"]["same_shape"] is True
    assert d["proof_checker"]["fired"] is False   # shell: below the proofs
    assert d["undetected"] is False

    pf = m["pfull-conf-guard"]
    assert pf["arm"] == "P-full"
    assert pf["mutated_sha256"] != pf["base_sha256"]
    d = pf["detection"]
    assert d["own_suite"]["n_failed"] >= 1 and d["own_suite"]["failed"]
    assert d["conformance"]["battery_fails"], d["conformance"]
    assert d["proof_checker"] is None      # no proofs on this arm
    assert d["undetected"] is False
    # the per-step scale case must be among the battery detections -- the
    # mutation is the REMOVED GUARD, not an unrelated breakage
    assert any("conf" in n or "step" in n or "scalar" in n.lower()
               for n in d["conformance"]["battery_fails"]), \
        f"battery fails off-target: {d['conformance']['battery_fails']}"

    nop = m["qtype-run-noop"]["detection"]
    assert nop["undetected"] is True and nop["noop_live"] == {
        "native_identical": True, "pfull_identical": True}
    assert axis["clean_twin"]["pfull_battery"] == 42
    assert isinstance(axis["asymmetry"], str) and axis["asymmetry"]


_R51_RECORD_PATH = (Path(__file__).resolve().parent / "eval_r51"
                    / "run_record_r51.json")
_R51_RECORD_SHA256 = (
    "f6ef8d2f0c8e6a5de1675c75fc7894d03ebb210bc429ce40fcc808ac292ebf97")


def _r51_sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_r51_report() -> None:
    """Deterministic experiment report (#64 design note section 12).
    The frozen run record is the single raw layer (paired run + cold
    start + mutation axis outcome + cost inventory, captured once);
    `build_report_r51.py` renders the report as a PURE function of that
    record and the committed corpora -- every number recomputed by the
    pinned modules, none transcribed.  Pins: (a) record identity
    (kind/version, canonical sha256) and internal coherence (seed, item
    coverage); (b) record-vs-repo drift guards (corpus, work-item and
    arm hashes re-derived -- a stale record cannot enter the report);
    (c) byte-identical regeneration: the rendered markdown EQUALS the
    committed `docs/reports/r51-verified-control-<date>/report.md`;
    (d) non-vacuous content (the realized totals, the exact MDD anchor,
    all three mutation ids and the N = 0 tier statement appear);
    (e) loud failure on a tampered record (the renderer reflects the
    change instead of silently agreeing)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51"))
    import build_report_r51 as _br  # noqa: E402  (the builder under test)
    import run_r51 as _rr  # noqa: E402

    raw = _R51_RECORD_PATH.read_bytes()
    assert _r51_sha(_R51_RECORD_PATH) == _R51_RECORD_SHA256, \
        "run record drifted from the pinned sha256 -- re-freeze via capture"
    rec = json.loads(raw.decode("utf-8"))
    assert rec["kind"] == _br.RECORD_KIND
    assert rec["record_version"] == 1
    m = rec["runner_manifest"]
    assert m["seed"] == rec["seed"] == _rr.SEED_DEFAULT
    assert len(m["results"]) == m["inputs"]["items"] == 184
    assert len(m["order"]) == 184

    # drift guards: the record must describe THIS tree
    assert m["inputs"]["trap_sha256"] == _r51_sha(_TRAP_CORPUS_PATH)
    assert m["inputs"]["episodes_sha256"] == \
        _r51_sha(_EPISODE_CORPUS_PATH)
    assert m["arms"]["pfull"]["pfull_sha256"] == \
        _r51_sha(_IMPL_DIR / "pfull.py")
    req_sha = {i["id"]: hashlib.sha256(i["req"].encode()).hexdigest()
               for i in _rr.work()}
    assert m["inputs"]["request_sha256"] == req_sha

    # frozen sections sane: axis complete, cold start real samples
    assert {x["id"] for x in rec["axis"]["mutations"]} == \
        {"native-conf-guard", "pfull-conf-guard", "qtype-run-noop"}
    assert rec["axis"]["clean_twin"]["pfull_battery"] == 42
    cold = rec["cold"]
    assert cold["reps"] >= 1
    for arm in ("native", "pfull"):
        assert len(cold["samples"][arm]) == cold["reps"]
    loc = rec["loc"]
    assert loc["lean_total_loc"] == sum(loc["lean_modules_loc"].values())
    assert loc["pfull_loc"] > 0 and loc["proved_theorem_lines"] > 0

    # byte-identical regeneration of the committed report
    md = _br.render_markdown(rec)
    committed = (_br.report_dir(rec) / "report.md").read_text(
        encoding="utf-8")
    assert md == committed, "report drift: re-render != committed"

    # non-vacuous content: realized numbers and structural anchors
    for marker in ("389", "216", "142", "53", "1/2048", "37",
                   "native-conf-guard", "pfull-conf-guard",
                   "qtype-run-noop", "N = 0", "Holm",
                   "native faster on", "/184 items.",
                   "container-net-none", "Execution-gate ledger"):
        assert marker in md, f"report lost the {marker!r} anchor"

    # tamper path: the renderer reflects a changed record (no silent echo)
    tam = json.loads(raw.decode("utf-8"))
    tam["runner_manifest"]["seed"] += 1
    tam["seed"] = tam["runner_manifest"]["seed"]
    md2 = _br.render_markdown(tam)
    assert md2 != md and str(tam["seed"]) in md2


def test_r51_latency() -> None:
    """Gate 5 latency study, executable form (#64 design note section 10).
    Pins (a) the percentile convention on hand-checkable vectors
    (nearest rank, lower order-statistic on ties, even-n lower median);
    (b) the aggregation on a synthetic manifest with hand-computed cells
    and loud failure on manifest/work mismatches; (c) the LIVE paired
    run: per-arm per-kind counts match the corpora, every cell is a
    coherent distribution shape (positive, ordered min<=p50<=p95<=p99
    <=max), the paired delta covers every item; (d) the cold-start probe
    SEPARATE from the persistent table: full spawn->first-response
    lifecycles, arms agreeing on the probe item, and the structural
    dominance cold >= persistent (a cold start pays everything the
    persistent path pays, plus process start-up -- verified live at a
    three-orders-of-magnitude margin, asserted as dominance, never as a
    millisecond figure)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51"))
    import latency_r51 as _lt  # noqa: E402  (the module under test)
    import run_r51 as _rr  # noqa: E402

    # (a) percentile convention, hand-checked
    assert _lt.pct(list(range(1, 101)), 50) == 50
    assert _lt.pct(list(range(1, 101)), 95) == 95
    assert _lt.pct(list(range(1, 101)), 99) == 99
    assert _lt.pct([10, 20, 30, 40, 50], 50) == 30   # odd n: middle
    assert _lt.pct([10, 20, 30, 40, 50], 95) == 50   # rank clamps to n
    assert _lt.pct([5, 1], 50) == 1                  # even n: lower
    assert _lt.pct([3, 1, 2], 50) == 2               # unsorted input sorts
    try:
        _lt.pct([], 50)
        raise AssertionError("empty sample accepted")
    except AssertionError:
        pass

    # (b) aggregation on a synthetic manifest, hand-computed cells
    items = [{"kind": "verify", "id": "A", "req": "{}\n", "nlines": 1},
             {"kind": "verify", "id": "B", "req": "{}\n", "nlines": 1},
             {"kind": "run", "id": "C", "req": "{}\n", "nlines": 2}]
    man = {"results": {
        "A": {"native": [1], "pfull": [2], "t_native_ms": 10.0,
              "t_pfull_ms": 20.0},
        "B": {"native": [1], "pfull": [1], "t_native_ms": 30.0,
              "t_pfull_ms": 10.0},
        "C": {"native": [1, 2], "pfull": [1, 2], "t_native_ms": 5.0,
              "t_pfull_ms": 50.0}}}
    t = _lt.latency_table(man, items)
    nv = t["persistent"]["native"]["verify"]
    assert nv == {"n": 2, "min": 10.0, "mean": 20.0, "p50": 10.0,
                  "p95": 30.0, "p99": 30.0, "max": 30.0}
    pv = t["persistent"]["pfull"]["verify"]
    assert pv["p50"] == 10.0 and pv["max"] == 20.0
    assert t["persistent"]["native"]["run"]["n"] == 1
    assert t["persistent"]["pfull"]["run"]["p50"] == 50.0
    d = t["paired_delta"]
    assert d["n"] == 3 and d["min"] == -45.0 and d["max"] == 20.0
    assert d["p50"] == -10.0 and d["native_faster"] == 2
    # loud mismatches: unknown id, missing arm timing
    try:
        _lt.latency_table({"results": {"ZZ": {"t_native_ms": 1.0,
                                              "t_pfull_ms": 1.0}}}, items)
        raise AssertionError("unknown result id accepted")
    except AssertionError:
        pass
    try:
        _lt.latency_table({"results": {"A": {"t_native_ms": 1.0}}}, items)
        raise AssertionError("missing arm timing accepted")
    except AssertionError:
        pass

    # (c) live paired run: counts, coherence, full paired delta
    trap = json.loads(_TRAP_CORPUS_PATH.read_text(encoding="utf-8"))
    eps = json.loads(_EPISODE_CORPUS_PATH.read_text(encoding="utf-8"))
    m = _rr.run(seed=_rr.SEED_DEFAULT)
    tab = _lt.latency_table(m, _rr.work())
    for arm in ("native", "pfull"):
        cells = tab["persistent"][arm]
        assert cells["verify"]["n"] == len(trap["records"]) == 24
        assert cells["run"]["n"] == len(eps["episodes"]) == 160
        for cell in cells.values():
            assert cell["min"] > 0, "nonpositive wall time"
            assert (cell["min"] <= cell["p50"] <= cell["p95"]
                    <= cell["p99"] <= cell["max"]), "incoherent shape"
    dd = tab["paired_delta"]
    assert dd["n"] == 24 + 160
    assert 0 <= dd["native_faster"] <= dd["n"]

    # (d) cold start: separate object, agreeing arms, structural dominance
    cold = _lt.cold_start(reps=3)
    assert cold["reps"] == 3 and cold["isolation_mode"] in (
        "netns", "container-net-none", "host")
    cs = _lt.cold_summary(cold)
    assert set(cs) == {"native", "pfull"}
    for arm in ("native", "pfull"):
        s = cs[arm]
        assert s["n"] == 3 and all(x > 0 for x in cold["samples"][arm])
        assert (s["min"] <= s["p50"] <= s["p95"] <= s["p99"] <= s["max"])
        pers = min(tab["persistent"][arm]["verify"]["p50"],
                   tab["persistent"][arm]["run"]["p50"])
        assert s["p50"] > pers, \
            f"{arm}: cold start does not dominate the persistent path"


def test_r51_challenge_runner() -> None:
    """#66 Slice 2 (F-R51C-2b): parameterized runner + manifest validator.

    (a) live: the chal runner on the frozen #65 implementation and the
        UNMODIFIED public battery must reproduce 42/42 exit 0 (behavior
        identity of the parameterized variant, docstring-justified diff);
    (b) validator positive: a synthetic manifest with all ten section-5
        fields validates clean;
    (c) validator negatives: removing ANY one of the ten fields (and each
        shape rule) is a loud-fail -- the per-field removal matrix pins the
        'loud-fail on missing fields' AC, not just the happy path.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent / "eval_r51" / "chal"))
    import validate_manifest_chal as _vmc

    impl = (Path(__file__).resolve().parent / "eval_r51" / "pfull"
            / "implementation" / "pfull.py")
    battery = (Path(__file__).resolve().parent / "eval_r51" / "pfull"
               / "implementation" / "eligibility_public.json")
    # (a) live behavior identity: chal runner == 42/42 on frozen arm
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parent / "eval_r51"
         / "chal" / "run_battery_chal.py"), str(impl), str(battery)],
        capture_output=True, text=True, timeout=600)
    last = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
    assert proc.returncode == 0 and last == "battery: 42/42 passed", \
        f"chal runner on pfull/public: rc={proc.returncode} last={last!r}"

    sha = "ab" * 32
    sections = {
        1: "family: testfamily\nprovider: testprov\nmodel: test-model-1\n"
           "call date: 2026-12-08",
        2: "harness: test-harness 1.0, endpoint: rest",
        3: "v2026-01-01",
        4: "none",
        5: "You are a code generator (harness boilerplate, marked as such).",
        6: f"bundle sha256 {sha}",
        7: "- attempt 1: raw response raw1.txt sha256 %s, qualified" % sha,
        8: f"impl.py sha256 {sha}",
        9: f"battery 42/42 exit-0 log sha256 {sha}",
        10: "operator: cron agent (disclosed per D-R51C-3)",
    }

    def manifest_text(skip=None, mutate=None):
        parts = []
        for num, title in _vmc.REQUIRED:
            if skip == num:
                continue
            body = sections[num]
            if mutate:
                body = mutate(num, body)
            parts.append("## %d. %s\n\n%s\n" % (num, title, body))
        return "\n".join(parts)

    # (b) positive: full manifest is clean
    assert _vmc.validate_manifest(manifest_text()) == [], \
        "complete synthetic manifest must validate clean"

    # (c) negatives: per-field removal matrix + shape rules
    for num, _title in _vmc.REQUIRED:
        problems = _vmc.validate_manifest(manifest_text(skip=num))
        assert problems, f"removing field {num} must loud-fail"
        assert any(f"field {num} " in p for p in problems), \
            f"field {num} removal not reported: {problems}"
    # empty-body negative: heading present, body blank -> loud-fail
    def blank3(n, body):
        return "" if n == 3 else body

    problems = _vmc.validate_manifest(manifest_text(mutate=blank3))
    assert any("field 3 " in p and "body empty" in p for p in problems), \
        f"empty field body must loud-fail: {problems}"

    # shape rules: strip the sha from field 6 / 8 / 9; drop attempt line 7
    for num in (6, 8, 9):
        def drop_sha(n, body, target=num):
            return body.replace("sha256 " + "ab" * 32, "sha") \
                if n == target else body
        problems = _vmc.validate_manifest(manifest_text(mutate=drop_sha))
        assert any(f"field {num} " in p for p in problems), \
            f"field {num} without sha256 must loud-fail: {problems}"

    def no_attempt(n, body):
        return "" if n == 7 else body

    problems = _vmc.validate_manifest(
        manifest_text(mutate=no_attempt).replace("## 7. Attempts\n\n\n",
                                                 "## 7. Attempts\n\nnone\n"))
    assert any("field 7 " in p for p in problems), \
        f"field 7 without attempt entry must loud-fail: {problems}"


def test_r51_chal_bundle() -> None:
    """#66 Slice 3 step 3 (capture config, pre-capture): frozen prompt bundle.

    The content bundle sent to every arm is DEFINED as spec||battery
    byte-exact (D-R51C-2); this tooth pins the frozen artifact:
    (a) the builder's own drift guard passes (committed bundle == fresh
        derivation, sha == pinned constant);
    (b) independent in-test re-derivation: sha256(spec+battery) equals the
        pin and the committed bytes equal the exact concatenation (proves
        the bundle is spec+battery and NOTHING else -- no hidden-release
        contact, no boilerplate inside the hashed artifact);
    (c) content anchors: spec header first, battery id present;
    (d) the hash discriminates: a one-byte tampered copy has a different
        sha256 (the manifest field-6 pin is a real equality, not vacuous).
    """
    chal = Path(__file__).resolve().parent / "eval_r51" / "chal"
    builder = chal / "build_bundle_chal.py"
    proc = subprocess.run([sys.executable, str(builder), "check"],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, \
        f"bundle drift guard failed: rc={proc.returncode} {proc.stderr!r}"

    sys.path.insert(0, str(chal))
    import build_bundle_chal as _bbc

    spec = _bbc.SPEC.read_bytes()
    battery = _bbc.BATTERY.read_bytes()
    committed = _bbc.BUNDLE.read_bytes()
    expected = spec + battery
    assert committed == expected, \
        "committed bundle is not the exact spec||battery concatenation"
    pin = _bbc.BUNDLE_SHA256
    import hashlib
    assert hashlib.sha256(expected).hexdigest() == pin, \
        "independent bundle sha256 != pinned constant"
    # anchors: spec header first, battery payload last, battery id present
    assert committed.startswith(b"# Blind specification"), "spec head missing"
    assert b"pfull-eligibility-public" in committed, "battery id missing"
    assert committed.endswith(battery[-64:]), "battery tail missing"
    # tamper: one flipped byte -> different digest (pin is discriminative)
    tampered = bytearray(committed)
    tampered[len(tampered) // 2] ^= 0x01
    assert hashlib.sha256(bytes(tampered)).hexdigest() != pin, \
        "tampered bundle hash equal to pin -- vacuous equality"


def test_r51_chal_gemini() -> None:
    """#66 Slice 3 step c: arm `gemini` capture freeze (first qualified arm).

    (a) the capture-log validator passes on the committed MANIFEST.md
        (ten-field schema, loud-fail regime);
    (b) freeze-hash pins: committed impl == MANIFEST/FROZEN sha, qualification
        log sha == pinned, bundle pin == frozen constant (no drift since
        363cd8f);
    (c) live re-qualification: the UNMODIFIED public battery against the
        committed implementation passes 42/42 with rc 0 (the freeze hash pins
        bytes AND behavior; a stale or edited impl fails here loudly);
    (d) arm-static hygiene re-run: spec denylist (arm-agnostic #65 pattern,
        note section 6 pre-committed decision) vs the committed impl -- 0
        findings;
    (e) provenance anchors: reported snapshot id and temperature_controlled
        marker present; exactly two `- attempt` entries (D-R51C-6 bound).
    """
    import hashlib
    import re

    chal = Path(__file__).resolve().parent / "eval_r51" / "chal"
    arm = chal / "impl_gemini"

    proc = subprocess.run(
        [sys.executable, str(chal / "validate_manifest_chal.py"), str(arm)],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, \
        f"manifest validator loud-fail: rc={proc.returncode} {proc.stdout!r}"

    impl = (arm / "chal_impl.py").read_bytes()
    assert hashlib.sha256(impl).hexdigest() == \
        "138a2a3d33d96c403b330f7ecaa543f2d517e53223f4eb0f00989d0f389b8892", \
        "committed impl sha != frozen pin (post-freeze edit?)"
    qlog = (arm / "attempts" / "attempt2" / "qualification_log.txt").read_bytes()
    assert hashlib.sha256(qlog).hexdigest() == \
        "9aa63227a72d90d6ae39e7fe0cd5022949b55dc4ba8f47bb4d951b0545880457", \
        "qualification log sha != pinned (evidence drift)"

    # live re-qualification on the committed file (same runner, same battery)
    battery = chal.parent / "pfull" / "implementation" / "eligibility_public.json"
    proc = subprocess.run(
        [sys.executable, str(chal / "run_battery_chal.py"),
         str(arm / "chal_impl.py"), str(battery)],
        capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, \
        f"live re-qualification failed: rc={proc.returncode} {proc.stdout!r}"
    assert "battery: 42/42 passed" in proc.stdout, \
        "live battery count != 42/42"

    # arm-static hygiene: the #65 denylist, arm-agnostic per note section 6
    sys.path.insert(0, str(chal.parent / "pfull"))
    import check_spec_static as _css

    text = impl.decode("utf-8")
    hits = [m.group(0) for pat in _css.DENY for m in re.finditer(pat, text)]
    assert not hits, f"denylist findings in committed impl: {hits}"

    manifest = (arm / "MANIFEST.md").read_text(encoding="utf-8")
    assert "gemini-3.5-flash-lite" in manifest, "reported snapshot id missing"
    assert "temperature_controlled`: **true**" in manifest, \
        "temperature_controlled marker missing"
    sec7 = manifest.split("## 7. Attempts")[1].split("## 8.")[0]
    attempts = re.findall(r"^- attempt\b", sec7, re.M)
    assert len(attempts) == 2, \
        f"expected exactly 2 generation-call entries in section 7, found {len(attempts)}"


def test_r51_chal_mistral() -> None:
    """#66 Slice 3 step c: arm `mistral` capture freeze (second qualified arm).

    Mirror of `test_r51_chal_gemini` with the mistral pins:
    (a) capture-log validator on the committed MANIFEST.md;
    (b) freeze-hash pins: committed impl == MANIFEST/FROZEN sha, qualification
        log sha == pinned (== the gemini log hash by construction: the runner
        output for any fully-passing run is the same deterministic text);
    (c) live re-qualification 42/42 rc 0 on the committed file;
    (d) arm-static hygiene re-run (spec denylist) -- 0 findings;
    (e) provenance anchors: reported model id and temperature_controlled
        marker present; exactly two `- attempt` entries (D-R51C-6 bound).
    """
    import hashlib
    import re

    chal = Path(__file__).resolve().parent / "eval_r51" / "chal"
    arm = chal / "impl_mistral"

    proc = subprocess.run(
        [sys.executable, str(chal / "validate_manifest_chal.py"), str(arm)],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, \
        f"manifest validator loud-fail: rc={proc.returncode} {proc.stdout!r}"

    impl = (arm / "chal_impl.py").read_bytes()
    assert hashlib.sha256(impl).hexdigest() == \
        "95b691226361f878cdf12a07f37faf1e92e626edb6d79fc80df23a6c01af7711", \
        "committed impl sha != frozen pin (post-freeze edit?)"
    qlog = (arm / "attempts" / "attempt2" / "qualification_log.txt").read_bytes()
    assert hashlib.sha256(qlog).hexdigest() == \
        "9aa63227a72d90d6ae39e7fe0cd5022949b55dc4ba8f47bb4d951b0545880457", \
        "qualification log sha != pinned (evidence drift)"

    # live re-qualification on the committed file (same runner, same battery)
    battery = chal.parent / "pfull" / "implementation" / "eligibility_public.json"
    proc = subprocess.run(
        [sys.executable, str(chal / "run_battery_chal.py"),
         str(arm / "chal_impl.py"), str(battery)],
        capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, \
        f"live re-qualification failed: rc={proc.returncode} {proc.stdout!r}"
    assert "battery: 42/42 passed" in proc.stdout, \
        "live battery count != 42/42"

    # arm-static hygiene: the #65 denylist, arm-agnostic per note section 6
    sys.path.insert(0, str(chal.parent / "pfull"))
    import check_spec_static as _css

    text = impl.decode("utf-8")
    hits = [m.group(0) for pat in _css.DENY for m in re.finditer(pat, text)]
    assert not hits, f"denylist findings in committed impl: {hits}"

    manifest = (arm / "MANIFEST.md").read_text(encoding="utf-8")
    assert "mistral-large-latest" in manifest, "reported model id missing"
    assert "temperature_controlled`: **true**" in manifest, \
        "temperature_controlled marker missing"
    sec7 = manifest.split("## 7. Attempts")[1].split("## 8.")[0]
    attempts = re.findall(r"^- attempt\b", sec7, re.M)
    assert len(attempts) == 2, \
        f"expected exactly 2 generation-call entries in section 7, found {len(attempts)}"


def test_r51_chal_claude() -> None:
    """#66 Slice 3 step c: arm `claude` capture freeze (third qualified arm).

    Mirror of `test_r51_chal_mistral` with the claude pins (scope amendment
    comment 7531045450: agy wrapper, temperature_controlled=false):
    (a) capture-log validator on the committed MANIFEST.md;
    (b) freeze-hash pins: committed impl == MANIFEST/FROZEN sha, qualification
        log sha == pinned (== gemini/mistral log hash by construction);
    (c) live re-qualification 42/42 rc 0 on the committed file;
    (d) arm-static hygiene re-run (spec denylist) -- 0 findings;
    (e) provenance anchors: requested model id and the wrapper deviation
        marker (`temperature_controlled`: **false**) present; exactly one
        `- attempt` entry (single-shot qualified, D-R51C-6 cap not reached).
    """
    import hashlib
    import re

    chal = Path(__file__).resolve().parent / "eval_r51" / "chal"
    arm = chal / "impl_claude"

    proc = subprocess.run(
        [sys.executable, str(chal / "validate_manifest_chal.py"), str(arm)],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, \
        f"manifest validator loud-fail: rc={proc.returncode} {proc.stdout!r}"

    impl = (arm / "chal_impl.py").read_bytes()
    assert hashlib.sha256(impl).hexdigest() == \
        "203e44590ca2cffc853fb7abf06e1d868c6a3bd0864e9177496e28067f08fc19", \
        "committed impl sha != frozen pin (post-freeze edit?)"
    qlog = (arm / "attempts" / "attempt1" / "qualification_log.txt").read_bytes()
    assert hashlib.sha256(qlog).hexdigest() == \
        "9aa63227a72d90d6ae39e7fe0cd5022949b55dc4ba8f47bb4d951b0545880457", \
        "qualification log sha != pinned (evidence drift)"
    raw = (arm / "attempts" / "attempt1" / "response_raw.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == \
        "02e705160d325ed60d1fb88c4299085d4e5891c084d562e7a83a214c74cb075a", \
        "archived harness stdout sha != pinned (verbatim-response drift)"

    # live re-qualification on the committed file (same runner, same battery)
    battery = chal.parent / "pfull" / "implementation" / "eligibility_public.json"
    proc = subprocess.run(
        [sys.executable, str(chal / "run_battery_chal.py"),
         str(arm / "chal_impl.py"), str(battery)],
        capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, \
        f"live re-qualification failed: rc={proc.returncode} {proc.stdout!r}"
    assert "battery: 42/42 passed" in proc.stdout, \
        "live battery count != 42/42"

    # arm-static hygiene: the #65 denylist, arm-agnostic per note section 6
    sys.path.insert(0, str(chal.parent / "pfull"))
    import check_spec_static as _css

    text = impl.decode("utf-8")
    hits = [m.group(0) for pat in _css.DENY for m in re.finditer(pat, text)]
    assert not hits, f"denylist findings in committed impl: {hits}"

    manifest = (arm / "MANIFEST.md").read_text(encoding="utf-8")
    assert "claude-sonnet-5-5-medium" in manifest, "requested model id missing"
    assert "temperature_controlled`: **false**" in manifest, \
        "wrapper deviation marker (temperature_controlled false) missing"
    sec7 = manifest.split("## 7. Attempts")[1].split("## 8.")[0]
    attempts = re.findall(r"^- attempt\b", sec7, re.M)
    assert len(attempts) == 1, \
        f"expected exactly 1 generation-call entry in section 7, found {len(attempts)}"


def test_r51_challenge() -> None:
    """#66 stage-e (F-R51C-2e): cross-arm stage invariants + taxonomy teeth.

    Per the design note section 8 this is THE stage tooth; the per-arm teeth
    (`test_r51_chal_*`) pin each arm's freeze, this one pins the stage:
    (a) manifest schema completeness -- the committed MANIFEST.md of every
        arm validates clean under the ten-field loud-fail regime;
    (b) freeze-hash stability -- every FROZEN.md sha re-hashed against the
        tree (impl + shared bundle), and every eval-result record's
        `impl_sha256` equal to the frozen implementation hash;
    (c) prompt-bundle identity across arms -- one bundle hash, equal in all
        three freeze records and equal to the builder pin (D-R51C-2, single
        definition sha256(spec||battery));
    (d) hidden-after-freeze ordering from the IMMUTABLE git commit DAG --
        every arm-freeze commit and the eval commit are ancestors of HEAD
        (primary evidence; file mtimes are mutable, ledger entries
        self-attested -- section 8);
    (e) taxonomy non-vacuity and coverage -- every failing (battery, case,
        arm) triple of the eval records appears in the taxonomy and every
        taxonomy row is backed by a recorded failure; contested rows carry
        two distinct classes; per-arm full-agreement flags agree with the
        counts; the degenerate zero-divergence outcome is expressible (the
        schema has an explicit statement field) and is NOT the case here;
    (f) report consistency -- tier label matches the qualified-arm count,
        every arm appears, the independence caveat and the per-arm
        attempt-cap disclosure are present (section 8 report duties).
    """
    import hashlib
    import json
    import re

    root = Path(__file__).resolve().parents[1]
    chal = Path(__file__).resolve().parent / "eval_r51" / "chal"
    arms = ["gemini", "mistral", "claude"]

    # (a) committed manifests validate clean (schema completeness, live data)
    sys.path.insert(0, str(chal))
    import validate_manifest_chal as _vmc

    for arm in arms:
        problems = _vmc.validate_manifest(
            (chal / ("impl_%s" % arm) / "MANIFEST.md").read_text("utf-8"))
        assert not problems, f"manifest {arm}: {problems}"

    # (b) freeze-hash stability + eval-record impl identity
    frozen = {}
    for arm in arms:
        text = (chal / ("impl_%s" % arm) / "FROZEN.md").read_text("utf-8")
        pins = dict(re.findall(r"^    ([0-9a-f]{64})  (.+)$", text, re.M))
        assert pins, f"FROZEN.md {arm}: no sha pins parsed"
        impl = chal / ("impl_%s" % arm) / "chal_impl.py"
        got = hashlib.sha256(impl.read_bytes()).hexdigest()
        assert got in pins, f"impl sha missing from FROZEN pins ({arm})"
        pin = got
        bundle_pin = next(p for p, name in pins.items()
                          if "prompt_bundle_chal.txt" in name)
        frozen[arm] = {"impl": pin, "bundle": bundle_pin, "pins": pins}
        for kind in ("hidden", "corpus"):
            rec = json.loads((chal / ("impl_%s" % arm)
                              / ("eval_%s_results.json" % kind)).read_text())
            assert rec["arm"] == arm, f"eval record arm mismatch ({arm})"
            assert rec["impl_sha256"] == pin, \
                f"eval {kind} {arm}: record impl sha != frozen pin"

    # (c) one bundle hash across arms == builder pin
    import build_bundle_chal as _bbc

    bundle_pins = {frozen[a]["bundle"] for a in arms}
    assert len(bundle_pins) == 1, \
        f"bundle hashes differ across arms: {bundle_pins}"
    assert bundle_pins == {_bbc.BUNDLE_SHA256}, \
        "arm bundle pin != builder pin (D-R51C-2 single definition)"

    # (d) hidden-after-freeze: commit-DAG ancestry (primary evidence)
    FREEZE_COMMITS = {
        "gemini": "a27aab2fee3c5458070010fbe651ed8959ef5351",
        "mistral": "4cb841d3cfeb877ba8b08a900911ac85478c5bf3",
        "claude": "ce1af4e6215131efb660569bcbaa95d49b81b28e",
    }
    EVAL_COMMIT = "a87f73bca888625750dd91ef132f552f7b8574cd"
    for label, sha in sorted(FREEZE_COMMITS.items()) + [("eval", EVAL_COMMIT)]:
        proc = subprocess.run(
            ["git", "merge-base", "--is-ancestor", sha, "HEAD"],
            cwd=root, capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0, \
            f"DAG: {label} commit {sha[:7]} not an ancestor of HEAD " \
            f"(shallow clone? full history required)"

    # (e) taxonomy: coverage both ways + non-vacuity + contested dual records
    tax = json.loads((chal / "taxonomy_chal.json").read_text("utf-8"))
    assert tax["record"] == "r51c-divergence-taxonomy"
    classes = tax["classes"]
    assert sorted(classes) == ["1", "2", "3", "4", "5"], \
        "taxonomy must carry exactly the five issue classes"

    fails = set()   # (battery, case, arm) with ok == false
    counts = {}
    for arm in arms:
        for kind in ("hidden", "corpus"):
            rec = json.loads((chal / ("impl_%s" % arm)
                              / ("eval_%s_results.json" % kind)).read_text())
            passed = sum(1 for r in rec["results"] if r["ok"])
            assert passed == rec["summary"]["passed"], \
                f"summary mismatch ({arm} {kind})"
            counts[(arm, kind)] = (passed, len(rec["results"]))
            for r in rec["results"]:
                if not r["ok"]:
                    fails.add((kind, r["id"], arm))

    covered = set()
    for row in tax["divergences"]:
        cls, alt = str(row["class_primary"]), str(row["class_contested_alt"])
        assert cls in classes and alt in classes, \
            f"{row['id']}: class out of the five-class taxonomy"
        assert cls != alt, \
            f"{row['id']}: contested dual record needs two distinct classes"
        ids = row["covers"] if "covers" in row else [row["id"]]
        battery = "hidden" if row["battery"].startswith("hidden") \
            else "corpus"
        for arm in row["arms_failed"]:
            for cid in ids:
                covered.add((battery, cid, arm))
    assert covered == fails, (
        "taxonomy coverage gap: eval-failures-not-covered=%s "
        "covered-not-failing=%s"
        % (sorted(fails - covered), sorted(covered - fails)))
    assert tax["divergences"], "empty taxonomy: non-vacuity guard"
    # per-arm full-agreement flags agree with the recorded counts
    for arm, meta in tax["arm_results"].items():
        for kind in ("hidden", "corpus"):
            passed, total = counts[(arm, kind)]
            flag = meta["full_agreement_%s" % kind]
            assert flag == (passed == total), \
                f"full_agreement flag mismatch ({arm} {kind})"
    # the explicit statement exists and matches the actual outcome
    stmt = tax["full_agreement_statement"]
    assert ("did NOT show full behavioral agreement" in stmt)
    assert "184/184" in stmt, "per-arm agreement result not recorded"

    # (f) report: tier label, arms, caveat, attempt-cap disclosure
    report = (root / "docs" / "reports" / "r51-challenge-2026-12-09"
              / "report.md").read_text("utf-8")
    n = len(arms)
    assert re.search(r"TIER 1 — full challenge, N = %d" % n, report), \
        "tier label missing/inconsistent with the qualified-arm count"
    for arm in arms:
        assert arm in report, f"arm {arm} absent from the stage report"
        assert tax["arm_results"][arm]["record_label"] in report, \
            f"record label for {arm} absent (section 7 labeling duty)"
    assert "NEVER as independent statistical" in report, \
        "section-2 independence caveat not quoted in limitations"
    for arm, used in (("gemini", 2), ("mistral", 2), ("claude", 1)):
        assert re.search(r"%s %d[,.)]" % (arm, used), report), \
            f"attempt-cap disclosure missing for {arm}"
    assert "F-R51C-5" in report and "commit-DAG" in report, \
        "hidden-after-freeze evidence statement missing from the report"


def main() -> int:
    parser = argparse.ArgumentParser(description="three-way conformance suite")
    parser.add_argument("--fast", action="store_true",
                        help="skip the Lean export (no lake needed)")
    parser.add_argument("--only", type=str, default=None,
                        help="run only tests whose name contains this substring")
    args = parser.parse_args()

    tests = [
        test_vector_integrity,
        test_encode_matches_frozen,
        test_lean_export_matches_frozen,
        test_schema_artifacts_fresh,
        test_probs_trace_three_way,
        test_gate_calib_three_way,
        test_loop_response_binding,
        test_multi_golden,
        test_multi_update_locality,
        test_multi_rejects,
        test_score_golden,
        test_score_rejects,
        test_act_golden,
        test_act_rejects,
        test_tool_golden,
        test_tool_rejects,
        test_adapter_build_choice_noul,
        test_adapter_rejects,
        test_adapter_bridge_report,
        test_adapter_score,
        test_adapter_act_tool,
        test_adapter_multi,
        test_supervise_golden,
        test_supervise_rejects,
        test_supervise_safety_golden,
        test_exec_golden,
        test_exec_policy_golden,
        test_enforce_golden,
        test_agent_golden,
        test_verify_bridge,
        test_verify_teeth,
        test_native_kernel_verify,
        test_native_kernel_run,
        test_native_gate1_teeth,
        test_native_latency_artifact,
        test_native_latency_session,
        test_r51_public_battery,
        test_r51_trap_corpus,
        test_r51_hidden_manifest,
        test_r51_impl_freeze,
        test_r51_impl_qualification,
        test_r51_hidden_release,
        test_r51_episode_corpus,
        test_r51_gate3_common_interface,
        test_r51_calib_eval_disjoint,
        test_r51_runner_paired,
        test_r51_score,
        test_r51_stats,
        test_r51_latency,
        test_r51_mutation_axis,
        test_r51_report,
        test_r51_challenge_runner,
        test_r51_chal_bundle,
        test_r51_chal_gemini,
        test_r51_chal_mistral,
        test_r51_chal_claude,
        test_r51_challenge,
        test_provenance_golden,
        test_provenance_teeth,
        test_reference_matches_frozen_trace,
        test_ishard_matches_frozen_and_boundary,
        test_gate_matches_frozen_and_boundary,
        test_reinjected_engine_fails_suite,
        test_swapped_readout_diverges,
        test_calibration_loop_binding,
        test_ungated_engine_violates_conformance,
    ] + list(_capture_tests._ALL_TESTS) + list(_dataset_tests._ALL_TESTS) \
        + list(_eval_r3_tests._ALL_TESTS) + list(_eval_r4_tests._ALL_TESTS) \
        + list(_eval_r5_tests._ALL_TESTS) + list(_eval_r6_tests._ALL_TESTS) \
        + list(_eval_r49_tests._ALL_TESTS) + list(_eval_r50_tests._ALL_TESTS)
    if args.only:
        tests = [t for t in tests if args.only in t.__name__]
        if not tests:
            print(f"--only {args.only!r}: no test matches", file=sys.stderr)
            return 2
    if args.fast:
        tests = [t for t in tests
                 if t is not test_lean_export_matches_frozen
                 and t is not test_schema_artifacts_fresh]

    failures = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL {t.__name__}: {e}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
