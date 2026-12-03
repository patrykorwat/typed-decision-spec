#!/usr/bin/env python3
"""R1 capture layer (issue #43, M1): real-engine provenance capture.

Implements `docs/r1-capture-design.md` v2 (R1-D1 .. R1-D10), staged
milestone M1 (schema + capture + BackendDriver + fault-injection tests +
fixture). The official R1-tier sample run (M2 step 2) landed on
2026-11-29 against `POST /v1/systemone` (evidence:
`docs/reports/r1-jev-2026-11-29/`); this module is engine-agnostic and
runs against any backend that a `BackendDriver` speaks.

Design consequences mirrored here (each keyed to its decision):

* One record per REQUEST, never per attempt; every HTTP attempt is
  retained in `attempts` (R1-D2, judge P1-6a). Records are
  STREAM-APPENDED to a JSONL log with flush + fsync per record — a crash
  loses nothing already captured (judge P1-6d); the summary is compiled
  from the log afterwards.
* Transport and normalization are SEPARATE axes (judge P1-1): `outcome`
  describes the HTTP/transport layer only; normalization
  success/failure lives in `normalized`/`rejection`. Invariant: on
  `outcome = ok` exactly one of `normalized`/`rejection` is non-null; on
  any failed outcome both are null (asserted on every record).
* `raw_b64` is non-null exactly when the body was not valid UTF-8
  (binary/gateway errors); otherwise null (judge P1-6c).
* Engine-specific knowledge is isolated behind `BackendDriver`
  (R1-D10: `render_request`, `parse_to_engine_output`); the capture
  loop, `schema.json` and the adapter call are driver-agnostic. The
  `parse` signature takes the case + rendered request too — the
  declared vocabulary lives in the rendered request body and the
  score-level values in the case (both driver inputs).
* conf computed, never supplied, per QType (R1-D4, judge P1-5d): for
  choice/noul/multi/act/tool the top-level engine confidence is IGNORED
  and conf = max(scaled probabilities); for score the engine confidence
  is a SEPARATE supplied adapter input (Phase B semantics). Scaling
  happens BEFORE max, so conf is always on the integer mirror scale.
* Integer-scale mirror (judge P1-5b): probabilities are parsed from the
  RAW JSON TEXT with `Decimal` (json.loads(parse_float=Decimal) — never
  binary float: int(0.29*100) yields 28), then scaled ×100. Off-grid
  values and sum != 100 are explicit REJECTION codes, never silent
  rounding. Zero-probability policy REVISION 2 (2026-12-03, #43 closure
  judge round): exact 0.0 levels are ACCEPTED on the integer mirror
  scale (the live API emits them; the issue's live-correction section
  struck the "no-zero grid" caveat) and RECORDED as normalization
  notes — revision 1's `zero_probability` rejection is retired; the
  policy lives in ONE helper (`_check_scaled`).
* No loop concept in Jev: the capture layer ASSIGNS loopIdx = 0
  (trusted adapter metadata per the recorded loops_are_metadata
  decision); repeats are grouped by (case_id, repeat_index) instead.
* Sandbox only (R1-D8): the engine serves predictions; nothing is
  executed. No Lean/frozen changes; the adapter is used READ-ONLY
  (asserted by the fault-injection suite).
* tier = R1 refuses a dirty tree and requires non-null revision,
  api_version and calibration_version (R1-D3, judge P1-7/P2-12);
  bring-up permits nulls with the structural limitation recorded.
* Offline replay (R1-D9(i), judge P1-8): `--replay` re-derives
  prompt_hash from the rendered request body and re-normalizes every
  stored ok-record's raw_text, which must reproduce the stored
  normalized/rejection EXACTLY. Live stability (ii) is reported
  separately by the report step, never gated here.

Run:
  python3 conformance/capture/capture.py --fixture \
    conformance/capture/fixtures/r1-sample-v1.json --out-dir <dir> \
    --base-url https://api.typesafe.ai/v1/systemone \
    --api-key-env JEV_API_KEY --tier R1 --revision jev-1.14.0 \
    --api-version v1 --calibration-version <pin>
  python3 conformance/capture/capture.py --replay <records.jsonl> \
    --fixture <fixture.json>
"""

from __future__ import annotations

import argparse
import base64
import dataclasses
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, cast
from urllib import request as urlrequest
from urllib.error import HTTPError, URLError

_CONFORMANCE_DIR = Path(__file__).resolve().parent.parent
if str(_CONFORMANCE_DIR) not in sys.path:
    sys.path.insert(0, str(_CONFORMANCE_DIR))
import adapter  # read-only use (issue #43 acceptance criterion 3)

SCHEMA_VERSION = 1
QTYPES = adapter.QTYPES
OUTCOMES = ("ok", "api_error", "timeout", "malformed", "empty")
TIERS = ("R1", "bring-up")
DRIVERS = ("jev", "mistral")

# rejection codes (explicit, recorded — never silent rounding/clamping).
# R_ZERO_PROB is RETIRED (policy revision 2 accepts exact 0.0 levels and
# records a note instead); kept for renormalization of old evidence.
R_ZERO_PROB = "zero_probability"
R_OFF_GRID = "off_grid_probability"
R_CONF_OFF_GRID = "confidence_off_grid"
R_SUM = "probability_sum_not_100"
R_MISSING_OPTION = "probability_missing_option"
R_NO_DIST = "no_usable_distribution"
R_ADAPTER = "adapter_rejection"
R_NO_COST = "cost_not_declared"
# R6 arm-B (elicited confidence, no native distributions): a binary
# self-report that asserts an option while attaching below-chance
# confidence to it (c < 50) is INCOHERENT — rejected, never repaired
# (pre-registered in docs/r6-multi-model-design.md, TBD-TEMPLATE fill).
R_INCOHERENT = "incoherent_self_report"


class NormalizationError(Exception):
    """A normalization rejection: exception is data, not a crash (R1-D2)."""

    def __init__(self, code: str, reason: str, detail: str | None = None):
        super().__init__(f"{code}: {reason}")
        self.code = code
        self.reason = reason
        self.detail = detail

    def to_rejection(self) -> dict:
        return {"code": self.code, "reason": self.reason, "detail": self.detail}


def canonical_json(obj) -> bytes:
    """Canonical JSON serialization (sort_keys, compact, UTF-8) — the
    prompt_hash basis is the exact rendered request BODY only, never
    headers/auth (judge P2-12)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_body_hash(body) -> str:
    return sha256_hex(canonical_json(body))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def git_state() -> tuple[str, bool]:
    """(HEAD sha, dirty?) of the working tree (judge P2-12)."""
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                         text=True, cwd=Path(__file__).resolve().parent.parent)
    if sha.returncode != 0:
        raise RuntimeError(f"not a git work tree: {sha.stderr.strip()}")
    st = subprocess.run(["git", "status", "--porcelain"], capture_output=True,
                        text=True, cwd=Path(__file__).resolve().parent.parent)
    if st.returncode != 0:
        raise RuntimeError(f"git status failed: {st.stderr.strip()}")
    return sha.stdout.strip(), bool(st.stdout.strip())


def build_manifest(*, provider: str, model: str, revision: str | None,
                   api_version: str | None, base_url: str,
                   decoding: dict, nondeterminism: str, retry_policy: dict,
                   calibration_version: str | None, dataset_hash: str | None,
                   input_fixture_hash: str | None, tier: str,
                   quantization: str | None = None, labeling=None,
                   capture_git_sha: str | None = None,
                   capture_git_dirty: bool | None = None) -> dict:
    """The R1-D3 manifest block with its conditional pin rules."""
    if tier not in TIERS:
        raise ValueError(f"tier must be one of {TIERS}, got {tier!r}")
    if capture_git_sha is None or capture_git_dirty is None:
        capture_git_sha, dirty = git_state()
        capture_git_dirty = dirty
    if tier == "R1":
        if not revision or not api_version or calibration_version is None:
            raise ValueError(
                "tier R1 requires non-null revision, api_version and "
                "calibration_version (R1-D3)")
        if capture_git_dirty:
            raise ValueError(
                "tier R1 refuses a dirty tree (R1-D3); bring-up may "
                "override explicitly")
    return {
        "provider": provider,
        "model": model,
        "revision": revision,
        "api_version": api_version,
        "base_url": base_url,
        "decoding": decoding,
        "nondeterminism": nondeterminism,
        "retry_policy": retry_policy,
        "calibration_version": calibration_version,
        "dataset_hash": dataset_hash,
        "input_fixture_hash": input_fixture_hash,
        "capture_git_sha": capture_git_sha,
        "capture_git_dirty": capture_git_dirty,
        "quantization": quantization,
        "tier": tier,
        "labeling": labeling,
    }


# --- BackendDriver interface (R1-D10) --------------------------------------

def _scale100(value) -> int:
    """Decimal-from-raw-text ×100 with the on-grid rule: the scaled value
    must be an exact integer on the [0,100] mirror scale (judge P1-5b)."""
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise NormalizationError(
            R_NO_DIST, "probability is not a JSON number", repr(value))
    scaled = value * Decimal(100)
    if scaled != scaled.to_integral_value():
        raise NormalizationError(
            R_OFF_GRID,
            "probability is off the 0.01 grid (×100 is not an integer)",
            str(value))
    i = int(scaled)
    if not 0 <= i <= 100:
        raise NormalizationError(
            R_OFF_GRID, "scaled probability off the [0,100] mirror scale",
            str(value))
    return i


def _check_scaled(scaled: list[int], what: str) -> list[str]:
    """Shared post-scale checks: zero probabilities (RECORDED, accepted
    per the R1-D4 policy revision 2 — the mirror admits exact 0.0; the
    closure judge round retired the revision-1 rejection) and the
    sum=100 invariant with the observed sum in detail."""
    notes: list[str] = []
    for i, p in enumerate(scaled):
        if p == 0:
            notes.append(f"zero probability at {what}[{i}] (accepted and "
                         "recorded per R1-D4 policy revision 2)")
    total = sum(scaled)
    if total != 100:
        raise NormalizationError(
            R_SUM, f"{what} must sum to 100 on the mirror scale",
            f"observed sum {total}")
    return notes


class BackendDriver:
    """R1-D10: engine-specific knowledge (endpoint shape, auth, probability
    layout, grid quirks) isolated here — a Jev schema change on first live
    contact edits the driver only, never schema.json or the capture loop."""

    name = "abstract"

    def render_request(self, case: dict, sub_index: int = 0) -> dict:
        raise NotImplementedError

    def parse_to_engine_output(self, case: dict, request_body: dict,
                               raw_text: str) -> dict:
        """Raw body -> the adapter's engine_output dict (already on the
        integer mirror scale). Raises NormalizationError on rejection."""
        raise NotImplementedError

    def resolved_model(self, raw_text: str) -> str | None:
        """The response's resolved `model` field (the alias-resolution
        guarantee, R1-D1): the request can only address model ALIASES, so
        the pin evidence is the per-response echo — a run that mixes
        resolved revisions fails loudly at summary time. Default None
        (driver does not expose a resolved revision)."""
        return None

    def response_usage(self, raw_text: str) -> dict | None:
        """The response's `usage` block VERBATIM (parsed, never summed or
        interpreted — D-R3-12 cost accounting basis), or None when the
        driver/response does not carry one. Default None."""
        return None

    def manifest_decoding(self) -> dict:
        """The decoding block disclosed in the run manifest's engine
        section — what the driver ACTUALLY sends (or the API's pinned
        defaults), never a hardcoded assumption. The base returns the
        Jev-era dict (temperature 0, no seed, top_p 1) so legacy Jev
        manifests stay byte-consistent; drivers with an extra pin
        (e.g. the arm-B max_tokens cap) override."""
        return {"temperature": 0, "seed": None, "top_p": 1}


def _single_answer(body) -> dict:
    """The per-question answer object: the API wraps answers under
    `answers` keyed by caller-chosen question names (live-verified shape);
    one question per request => exactly one answer. A bare typed body
    (playground shape) passes through."""
    if isinstance(body, dict) and "answers" in body:
        answers = body["answers"]
        if isinstance(answers, dict) and len(answers) == 1:
            return next(iter(answers.values()))
        raise NormalizationError(
            R_NO_DIST, "expected exactly one answer under 'answers'",
            repr(body)[:200])
    return body


def _engine_confidence_ignored_note() -> str:
    return ("engine top-level 'confidence' ignored; conf = max(scaled "
            "probabilities), computed never supplied (R1-D4)")


class JevDriver(BackendDriver):
    """TypeSafe Jev (`POST /v1/systemone`), pinned revisions jev-1.14.0 /
    jev-1.13.0 — never jev-latest. Live-verified envelope (M2 schema probe,
    2026-11-29): request = SystemOneRequest {model, state, questions} with
    exactly ONE caller-named question per request (capture loop invariant);
    `state` is required by the API but the fixture questions are
    self-contained, so the driver sends an empty string (accepted live).
    Response = {model: <resolved revision>, answers: {name: Answer}, usage} —
    the resolved `model` field (jev-1.14.0 for alias jev-latest) is the pin
    evidence recorded per R1-D1: the API accepts ONLY aliases (jev-latest /
    jev-preview, live-verified M2 step 1), so a request-level revision pin
    is impossible and the alias-resolution guarantee is the per-response
    echo plus the run-level mixed-resolution refusal (`compile_summary`
    raises when ok records disagree on the resolved revision). Engine-only
    by R1-D10: a Jev schema change edits this driver, never schema.json or
    the capture loop."""

    name = "jev"

    def __init__(self, model: str = "jev-latest"):
        # only names GET /v1/models returns (jev-latest / jev-preview);
        # the pinned revision comes from the response `model` field
        self.model = model

    @staticmethod
    def _question_name(case: dict, sub_index: int) -> str:
        if case["qtype"] == "multi":
            return f"{case['case_id']}-{sub_index}"
        return case["case_id"]

    def render_request(self, case: dict, sub_index: int = 0) -> dict:
        q = case["question"]
        t = case["qtype"]
        if t == "noul":
            question: dict = {"type": "noul",
                              "instructions": q["instructions"]}
        elif t == "multi":
            # N sub-requests per case — one per label, no batching (R1-D1)
            label = q["labels"][sub_index]
            question = {"type": "noul",
                        "instructions":
                            f"{q['instructions']} Dimension: {label}."}
        elif t in ("choice", "act", "tool"):
            # choice/act/tool: choice over the declared vocabulary (R1-D1)
            question = {"type": "choice",
                        "instructions": q["instructions"],
                        "criteria": {o: o for o in q["options"]}}
        elif t == "score":
            question = {"type": "score",
                        "instructions": q["instructions"],
                        "criteria": list(q["options"])}
        else:
            raise ValueError(f"unknown qtype: {t!r}")
        return {"model": self.model, "state": "",
                "questions": {self._question_name(case, sub_index):
                              question}}

    def resolved_model(self, raw_text: str) -> str | None:
        body = json.loads(raw_text, parse_float=Decimal)
        if not isinstance(body, dict):
            return None
        m = body.get("model")
        return str(m) if m is not None else None

    def response_usage(self, raw_text: str) -> dict | None:
        """The Jev `usage` block (live-verified M2 probe: present on
        responses; input-only billing), parsed EXACTLY from the raw text
        (Decimal-safe: integral floats stay exact), stored verbatim by the
        caller — D-R3-12. None when the body carries no usage block."""
        body = json.loads(raw_text, parse_float=Decimal)
        if not isinstance(body, dict):
            return None
        usage = body.get("usage")
        if usage is None:
            return None

        def _plain(v) -> Any:
            if isinstance(v, Decimal):
                return int(v) if v == v.to_integral_value() else str(v)
            if isinstance(v, dict):
                return {k: _plain(x) for k, x in v.items()}
            if isinstance(v, list):
                return [_plain(x) for x in v]
            return v

        return cast(dict, _plain(usage))

    def parse_to_engine_output(self, case: dict, request_body: dict,
                               raw_text: str) -> dict:
        body = json.loads(raw_text, parse_float=Decimal)
        ans = _single_answer(body)
        q = case["question"]
        t = case["qtype"]
        # the single question we sent (envelope shape, live-verified M2);
        # the bare typed body (playground shape) passes through
        if isinstance(request_body, dict) and "questions" in request_body:
            questions = request_body["questions"]
            if not (isinstance(questions, dict) and len(questions) == 1):
                raise NormalizationError(
                    R_NO_DIST,
                    "expected exactly one question in the request envelope",
                    repr(request_body)[:200])
            qbody = next(iter(questions.values()))
        else:
            qbody = request_body

        if t == "noul":
            p_yes = _scale100(ans.get("noul"))
            # loopIdx = 0: assigned by the capture layer (trusted metadata;
            # the engine has no loop concept)
            return {"loopIdx": 0, "declared": ["YES", "NO"],
                    "probs": [p_yes, 100 - p_yes]}

        if t == "multi":
            # a sub-record normalizes as a ONE-label multi collection (the
            # adapter's multi shape: labels + one binary dist per label)
            p_yes = _scale100(ans.get("noul"))
            label = q.get("label")
            if label is None:
                raise NormalizationError(
                    R_NO_DIST, "multi sub-request carries no label", None)
            return {"labels": [label], "probs": [[p_yes, 100 - p_yes]]}

        if t in ("choice", "act", "tool"):
            declared = list(qbody["criteria"].keys())
            probs_raw = ans.get("probabilities")
            if not isinstance(probs_raw, dict):
                raise NormalizationError(
                    R_NO_DIST, "choice response carries no probabilities",
                    repr(ans)[:200])
            scaled = []
            for opt in declared:
                if opt not in probs_raw:
                    raise NormalizationError(
                        R_MISSING_OPTION,
                        "declared option missing from the response "
                        "probabilities", opt)
                scaled.append(_scale100(probs_raw[opt]))
            notes = _check_scaled(scaled, "probs")
            notes.append(_engine_confidence_ignored_note())
            conf = max(scaled)
            if t == "choice":
                # _notes travels to the record's normalization_notes
                # (normalize() pops it); zero-probability notes are DATA
                return {"loopIdx": 0, "declared": declared, "probs": scaled,
                        "_notes": notes}
            if t == "tool":
                selected = ans.get("choice")
                if not isinstance(selected, str):
                    raise NormalizationError(
                        R_NO_DIST, "tool response carries no selection",
                        repr(ans)[:200])
                # the engine's argmax IS the selected next step; the
                # adapter re-checks sel_mem (out-of-vocabulary = rejection)
                return {"loopIdx": 0, "tools": declared,
                        "selected": selected, "confidence": conf,
                        "_notes": notes}
            # the engine's action probabilities inform only the
            # confidence — the selection is COMPUTED by the adapter from
            # the exact costs (exactCostNum, first-declared tie-break);
            # the cost distributions are PROBLEM DATA from the case
            # (real costs for regret, R2 scope), never engine output
            # (shared construction with the mistral driver — see
            # _act_cost_dists).
            cost_dists = _act_cost_dists(q, declared)
            notes.append("selection computed by the adapter from exact "
                         "costs (exactCostNum, first-declared tie-break); "
                         "engine action probabilities inform only the "
                         "confidence")
            return {"loopIdx": 0, "actions": declared,
                    "costDists": cost_dists, "confidence": conf,
                    "_notes": notes}

        if t == "score":
            levels = q["options"]
            values = q["level_values"]
            probs_raw = ans.get("probabilities")
            if not isinstance(probs_raw, dict):
                raise NormalizationError(
                    R_NO_DIST, "score response carries no probabilities",
                    repr(ans)[:200])
            scaled = []
            for idx in range(len(levels)):
                key = str(idx)  # legend is 0-INDEXED regardless of the
                # request's labels (live-verified off-by-one trap, #43)
                if key not in probs_raw:
                    raise NormalizationError(
                        R_MISSING_OPTION,
                        "score level missing from the response probabilities",
                        key)
                scaled.append(_scale100(probs_raw[key]))
            notes = _check_scaled(scaled, "level probs")
            # the engine confidence is a SEPARATE supplied adapter input
            # (Phase B score semantics) — scaled to the mirror scale,
            # off-grid confidences get their OWN rejection code
            conf_raw = ans.get("confidence")
            if isinstance(conf_raw, bool) or not isinstance(conf_raw,
                                                            (int, Decimal)):
                raise NormalizationError(
                    R_NO_DIST, "score confidence is not a JSON number",
                    repr(conf_raw))
            conf_scaled = (conf_raw * Decimal(100)
                           if isinstance(conf_raw, Decimal) else Decimal(conf_raw * 100))
            if conf_scaled != conf_scaled.to_integral_value():
                raise NormalizationError(
                    R_CONF_OFF_GRID, "engine confidence off the 0.01 grid",
                    str(conf_raw))
            conf = int(conf_scaled)
            if not 0 <= conf <= 100:
                raise NormalizationError(
                    R_CONF_OFF_GRID,
                    "scaled confidence off the [0,100] mirror scale",
                    str(conf_raw))
            notes.append("engine-supplied 'score' field ignored; the value "
                         "is computed from the distribution (EV floor)")
            dist = [[values[i], scaled[i]] for i in range(len(levels))]
            return {"loopIdx": 0, "dist": dist, "confidence": conf,
                    "_notes": notes}

        raise ValueError(f"unknown qtype: {t!r}")


# --- R6 arm-B driver (TBD-PIN / TBD-TEMPLATE fills, docs/r6-multi-model-
#     design.md amendment history 2026-12-03) -----------------------------------

_ARM_B_TEMPLATE_PATH = Path(__file__).resolve().parent / \
    "arm_b_elicitation.json"


def _load_arm_b_template() -> dict:
    """The committed elicitation template (arm_b_elicitation.json) — the
    driver renders the wrapper FROM the committed data, never from an
    inline copy (a tooth asserts the two cannot drift). Missing file =
    loud failure at construction time."""
    return json.loads(_ARM_B_TEMPLATE_PATH.read_text(encoding="utf-8"))


def _elicited_text(content) -> str:
    """The model's answer text: mistral-large-4 returns `content` as a
    LIST of typed blocks (thinking / text — live-verified pin probe,
    2026-12-03); the elicited line is read from the text blocks (joined
    in order). A plain string passes through. Anything else (None,
    empty) is a rejection."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if (isinstance(block, dict) and block.get("type") == "text"
                    and isinstance(block.get("text"), str)):
                parts.append(block["text"])
        return "\n".join(parts)
    return ""


def _elicited_line(text: str) -> dict:
    """The LAST line of the response text that parses as a JSON object
    (pre-registered: the model is instructed to emit ONE JSON line; the
    last object line is the answer, earlier object-shaped fragments from
    the model's own reasoning are never mistaken for it)."""
    found = None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s, parse_float=Decimal)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                found = obj
    if found is None:
        raise NormalizationError(
            R_NO_DIST,
            "elicited response carries no JSON object line", text[:200])
    return found


def _elicited_confidence(obj: dict) -> int:
    """The elicited confidence is ALREADY on the 0-100 mirror scale (no
    x100 rescaling): strict int (`type(x) is int` — bool is rejected,
    mirroring the Python-mirror strictness), both bounds. Missing /
    non-integer / out-of-range = rejection, never repair."""
    c = obj.get("confidence")
    if c is None:
        raise NormalizationError(
            R_NO_DIST, "elicited response carries no confidence",
            repr(obj)[:200])
    if isinstance(c, bool) or not isinstance(c, int):
        raise NormalizationError(
            R_CONF_OFF_GRID,
            "elicited confidence is not a JSON integer (boolean and "
            "float are rejected)", repr(c))
    if not 0 <= c <= 100:
        raise NormalizationError(
            R_CONF_OFF_GRID,
            "elicited confidence off the [0,100] mirror scale "
            "(both directions)", repr(c))
    return c


def _elicited_answer(obj: dict) -> str:
    a = obj.get("answer")
    if a is None:
        raise NormalizationError(
            R_NO_DIST, "elicited response carries no answer",
            repr(obj)[:200])
    if not isinstance(a, str):
        raise NormalizationError(
            R_NO_DIST, "elicited answer is not a string", repr(a))
    return a


class MistralDriver(BackendDriver):
    """R6 arm-B (TBD-PIN fill, docs/r6-multi-model-design.md): the raw
    Mistral API (`POST /v1/chat/completions`), model `mistral-large-latest`.
    A text LLM has NO native distributions over the contract shapes (c3):
    confidence is ELICITED self-reported via the committed template
    (arm_b_elicitation.json) and mapped into the EXISTING normalized
    confidence fields — schema.json untouched. Decoding pinned:
    temperature 0 / top_p 1 / max_tokens 2048 (temperature 0 requested —
    pin preference (c2), probe-verified accepted; engine-level
    reproducibility is claimed for NO arm regardless, D-R6-2). The
    response `model` field echoes the alias verbatim (no dated revision
    disclosed by the API) — `revision_source: pinned-no-echo`; the
    mixed-resolution refusal is structurally vacuous for this arm and
    the run manifest discloses that. Engine-only by R1-D10: an API
    change edits this driver, never schema.json or the capture loop."""

    name = "mistral"

    def __init__(self, model: str = "mistral-large-latest"):
        self.model = model
        self.template = _load_arm_b_template()

    def manifest_decoding(self) -> dict:
        """The committed arm-B decoding pin (TBD-PIN fill): temperature 0 /
        top_p 1 / max_tokens 2048 — exactly what render_request sends; no
        seed key (the raw Mistral API takes none)."""
        return dict(self.template["decoding"])

    # -- request rendering ---------------------------------------------------

    def _options_line(self, case: dict, sub_index: int) -> str:
        t = case["qtype"]
        tpl = self.template
        if t == "noul":
            return tpl["options_line_binary"]
        if t == "multi":
            # per-label sub-request: the binary pair, the label rides in
            # the instructions (Dimension: <label>, Jev convention)
            return tpl["options_line_binary"]
        if t in ("choice", "act", "tool"):
            return tpl["options_line"].format(
                options_json=json.dumps(list(case["question"]["options"]),
                                        ensure_ascii=False))
        if t == "score":
            levels = case["question"]["options"]
            return tpl["score_options_line"].format(
                levels_joined="; ".join(f"{i}: {lab}"
                                        for i, lab in enumerate(levels)))
        raise ValueError(f"unknown qtype: {t!r}")

    def render_request(self, case: dict, sub_index: int = 0) -> dict:
        q = case["question"]
        t = case["qtype"]
        instructions = q["instructions"]
        if t == "multi":
            instructions = (f"{instructions} "
                            f"Dimension: {q['labels'][sub_index]}.")
        user = "\n\n".join((instructions, self._options_line(case, sub_index),
                            self.template["wrapper"]))
        return {"model": self.model,
                "messages": [{"role": "user", "content": user}],
                "temperature": self.template["decoding"]["temperature"],
                "top_p": self.template["decoding"]["top_p"],
                "max_tokens": self.template["decoding"]["max_tokens"]}

    # -- response side -------------------------------------------------------

    @staticmethod
    def _content(raw_text: str):
        body = json.loads(raw_text, parse_float=Decimal)
        if not isinstance(body, dict):
            raise NormalizationError(
                R_NO_DIST, "chat-completion body is not an object",
                repr(body)[:120])
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise NormalizationError(
                R_NO_DIST, "chat-completion body carries no choices",
                repr(body)[:200])
        msg = choices[0].get("message")
        if not isinstance(msg, dict):
            raise NormalizationError(
                R_NO_DIST, "chat-completion choice carries no message",
                repr(choices[0])[:200])
        content = msg.get("content")
        if content is None:
            raise NormalizationError(
                R_NO_DIST, "chat-completion message carries no content",
                repr(msg)[:200])
        return _elicited_text(content)

    def resolved_model(self, raw_text: str) -> str | None:
        body = json.loads(raw_text, parse_float=Decimal)
        if not isinstance(body, dict):
            return None
        m = body.get("model")
        return str(m) if m is not None else None

    def response_usage(self, raw_text: str) -> dict | None:
        """The Mistral `usage` block VERBATIM (live-verified pin probe
        keys: prompt_tokens / completion_tokens / total_tokens — NOT
        Jev's input_tokens/output_tokens; the arm-B O3-style
        completeness check reads THOSE keys). None when absent."""
        body = json.loads(raw_text, parse_float=Decimal)
        if not isinstance(body, dict):
            return None
        usage = body.get("usage")
        if usage is None:
            return None

        def _plain(v) -> Any:
            if isinstance(v, Decimal):
                return int(v) if v == v.to_integral_value() else str(v)
            if isinstance(v, dict):
                return {k: _plain(x) for k, x in v.items()}
            if isinstance(v, list):
                return [_plain(x) for x in v]
            return v

        return cast(dict, _plain(usage))

    def parse_to_engine_output(self, case: dict, request_body: dict,
                               raw_text: str) -> dict:
        text = self._content(raw_text)
        obj = _elicited_line(text)
        answer = _elicited_answer(obj)
        conf = _elicited_confidence(obj)
        q = case["question"]
        t = case["qtype"]

        if t in ("noul", "multi"):
            if answer not in ("YES", "NO"):
                raise NormalizationError(
                    R_NO_DIST,
                    "elicited answer outside the declared YES/NO pair",
                    answer)
            if conf < 50:
                raise NormalizationError(
                    R_INCOHERENT,
                    "incoherent binary self-report: the model asserts "
                    "an option while attaching below-chance confidence "
                    "to it (pre-registered, never repaired)",
                    f"answer={answer} confidence={conf}")
            p_yes = conf if answer == "YES" else 100 - conf
            if t == "noul":
                return {"loopIdx": 0, "declared": ["YES", "NO"],
                        "probs": [p_yes, 100 - p_yes]}
            label = q.get("label")
            if label is None:
                raise NormalizationError(
                    R_NO_DIST, "multi sub-request carries no label", None)
            return {"labels": [label],
                    "probs": [[p_yes, 100 - p_yes]]}

        if t in ("choice", "act", "tool"):
            declared = list(q["options"])
            if answer not in declared:
                raise NormalizationError(
                    R_NO_DIST,
                    "elicited answer outside the declared options",
                    answer)
            if t == "choice":
                raise NormalizationError(
                    R_NO_DIST,
                    "choice is not elicited-eligible (a k>2 categorical "
                    "without a distribution protocol; the frozen "
                    "calib+test dataset contains zero choice units)",
                    answer)
            if t == "tool":
                return {"loopIdx": 0, "tools": declared,
                        "selected": answer, "confidence": conf}
            # act: the elicited answer is validated above but does NOT
            # drive the selection — the adapter computes it from the
            # case's exact cost distributions (problem data); the
            # elicited confidence IS the response's confidence
            cost_dists = _act_cost_dists(q, declared)
            notes = ["confidence elicited self-reported (no native "
                     "distributions, R6 arm-B): not eligible for "
                     "gating (R1 rule); selection computed by the "
                     "adapter from exact costs (exactCostNum, "
                     "first-declared tie-break); elicited answer kept "
                     "in raw_text only"]
            return {"loopIdx": 0, "actions": declared,
                    "costDists": cost_dists, "confidence": conf,
                    "_notes": notes}

        if t == "score":
            levels = q["options"]
            values = q["level_values"]
            # the elicited answer is the 0-INDEXED level (the Jev
            # off-by-one convention); the dist is the one-hot on the
            # chosen level (the arm asserts its level categorically)
            if not answer.isdigit():
                raise NormalizationError(
                    R_NO_DIST,
                    "elicited score answer is not a 0-indexed level",
                    answer)
            idx = int(answer)
            if not 0 <= idx < len(levels):
                raise NormalizationError(
                    R_NO_DIST,
                    "elicited score level outside the declared levels",
                    answer)
            return {"loopIdx": 0,
                    "dist": [[values[idx], 100]], "confidence": conf}

        raise ValueError(f"unknown qtype: {t!r}")


def _act_cost_dists(q: dict, declared: list) -> list:
    """The act cost distributions are PROBLEM DATA from the case (real
    costs for regret, R2 scope), never engine output. Preferred form:
    `action_dists` — the case's FULL per-action cost distributions
    verbatim (name -> [[cost, weight], ...], weights summing to 100; R2
    act cases are weighted, and a point-cost collapse would corrupt
    exactCostNum and could flip the selection). Fallback: `action_costs`
    point costs => one-entry distributions [[cost, 100]] each (R1
    fixture shape, behavior unchanged). Shared by the Jev and mistral
    drivers (identical construction, R6 TBD-TEMPLATE fill)."""
    dists = q.get("action_dists")
    cost_dists = []
    for opt in declared:
        if dists is not None:
            if opt not in dists:
                raise NormalizationError(
                    R_NO_COST, "case declares no cost dist for action",
                    opt)
            entry = dists[opt]
            if (not isinstance(entry, list) or not entry
                    or not all(isinstance(e, (list, tuple))
                               and len(e) == 2 for e in entry)
                    or sum(int(e[1]) for e in entry) != 100):
                raise NormalizationError(
                    R_NO_COST,
                    "action dist must be a non-empty [[cost, "
                    "weight], ...] list with weights summing to 100",
                    f"{opt}: {entry!r}")
            cost_dists.append([list(e) for e in entry])
        else:
            costs = q.get("action_costs")
            if costs is None or opt not in costs:
                raise NormalizationError(
                    R_NO_COST, "case declares no cost for action", opt)
            cost_dists.append([[costs[opt], 100]])
    return cost_dists


def make_driver(name: str) -> BackendDriver:
    if name == "jev":
        return JevDriver()
    if name == "mistral":
        return MistralDriver()
    raise ValueError(f"unknown driver {name!r} (expected one of {DRIVERS})")


# --- transport ---------------------------------------------------------------

@dataclasses.dataclass
class Attempt:
    http_status: int | None
    error_class: str
    error_message: str
    latency_ms: int
    body_sha256: str | None

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


def _post_once(url: str, api_key: str | None, body_bytes: bytes,
               timeout_s: float) -> tuple[int | None, bytes, str, str]:
    """One HTTP POST. Returns (status, payload, error_class, error_message);
    status is None on a transport-level failure (timeout/connection)."""
    headers = {"Content-Type": "application/json",
               "User-Agent": "typed-decision-spec-capture/1.0"}
    if api_key is not None:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urlrequest.Request(url, data=body_bytes, method="POST",
                             headers=headers)
    start = time.monotonic()
    try:
        with urlrequest.urlopen(req, timeout=timeout_s) as resp:
            return resp.status, resp.read(), "", ""
    except HTTPError as e:
        payload = e.read()
        return e.code, payload, "HTTPError", str(e.reason)
    except (socket.timeout, TimeoutError) as e:
        return None, b"", "timeout", str(e) or "request timed out"
    except URLError as e:
        if isinstance(getattr(e, "reason", None), (socket.timeout,
                                                   TimeoutError)):
            return None, b"", "timeout", str(e.reason)
        return None, b"", "URLError", str(e.reason)


def execute_request(url: str, api_key: str | None, body: dict,
                    retry_policy: dict,
                    client_timeout_s: float) -> tuple[str, list[Attempt], bytes]:
    """The retry loop driven by the MANIFEST-declared policy (never
    hard-coded). Returns (final transport outcome-classification, attempts,
    final payload bytes). outcome here is transport-only: one of
    ok / api_error / timeout; empty/malformed are decided on the final
    payload by the caller."""
    retryable = set(retry_policy["retryable_status_codes"])
    max_retries = retry_policy["max_retries"]
    backoff_s = retry_policy["backoff_s"]
    body_bytes = canonical_json(body)
    attempts: list[Attempt] = []
    outcome = "api_error"
    payload = b""
    for attempt_no in range(max_retries + 1):
        start = time.monotonic()
        status, data, err_class, err_msg = _post_once(
            url, api_key, body_bytes, client_timeout_s)
        latency_ms = int((time.monotonic() - start) * 1000)
        if status is not None:
            sha = sha256_hex(data) if data else None
            # err_class is "" on a successful attempt (the `or "HTTPError"`
            # fallback mislabelled 200s — closure judge round P2)
            attempts.append(Attempt(status, err_class,
                                    err_msg, latency_ms, sha))
        else:
            attempts.append(Attempt(None, err_class, err_msg, latency_ms,
                                    None))
        if status is not None and 200 <= status < 300:
            outcome = "ok"
            payload = data
            break
        if status is not None and status >= 400:
            outcome = "api_error"
            payload = data
            if status in retryable and attempt_no < max_retries:
                time.sleep(backoff_s)
                continue
            break
        # transport-level failure
        outcome = "timeout" if err_class == "timeout" else "api_error"
        payload = b""
        break
    return outcome, attempts, payload


def _elapsed_ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)  # kept for symmetry; unused


# --- record assembly ----------------------------------------------------------

class JsonlRecords:
    """Stream-append JSONL with flush + fsync per record (judge P1-6d)."""

    def __init__(self, path: Path):
        self.path = path
        self._f = open(path, "a", encoding="utf-8")

    def append(self, record: dict) -> None:
        self._f.write(json.dumps(record, ensure_ascii=False, sort_keys=True,
                                 separators=(",", ":")) + "\n")
        self._f.flush()
        os.fsync(self._f.fileno())

    def close(self) -> None:
        self._f.close()


def serialize_response(obj) -> dict | None:
    """Adapter response dataclass -> JSON-shaped dict (tuples -> lists)."""
    if obj is None:
        return None
    return json.loads(json.dumps(dataclasses.asdict(obj)))


def normalize(case: dict, request_body: dict, raw_text: str,
              driver: BackendDriver) -> tuple[dict | None, dict | None,
                                              list[str]]:
    """R1-D4: raw -> engine_output -> adapter.build(q, engine_output).
    Returns (normalized, rejection, notes); on success exactly one of
    normalized/rejection is non-null. Adapter used READ-ONLY."""
    # structural pre-check: a body that is not JSON at all is MALFORMED
    # (transport-adjacent), not a normalization rejection
    try:
        json.loads(raw_text)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"not JSON: {e}") from e
    notes: list[str] = []
    try:
        engine_output = driver.parse_to_engine_output(case, request_body,
                                                      raw_text)
        # driver-side notes (zero-probability records, computed-never-
        # supplied markers) travel INTO the record: popped here, never
        # passed to the adapter (driver-only plumbing, R1-D10)
        if isinstance(engine_output, dict):
            notes.extend(engine_output.pop("_notes", None) or [])
        response = adapter.build(case["qtype"], engine_output)
        return serialize_response(response), None, notes
    except NormalizationError as e:
        notes.append(f"rejection {e.code}: {e.reason}")
        return None, e.to_rejection(), notes
    except Exception as e:  # adapter rejections surface as data (R1-D4)
        return None, {"code": R_ADAPTER,
                      "reason": f"adapter rejected the engine output: "
                                f"{type(e).__name__}",
                      "detail": str(e)[:300]}, notes


def make_record(manifest: dict, case: dict, sub_index: int, repeat_index: int,
                request_body: dict, outcome: str, attempts: list[Attempt],
                raw_text: str, raw_b64: str | None, normalized: dict | None,
                rejection: dict | None, notes: list[str]) -> dict:
    record = {
        "schema_version": SCHEMA_VERSION,
        "request_id": str(uuid.uuid4()),
        "timestamp": utc_now_iso(),
        "qtype": case["qtype"],
        "case_id": case["case_id"],
        "repeat_index": repeat_index,
        "sub_index": sub_index,
        "question": dict(case["question"], qtype=case["qtype"]),
        "dataset_ref": None,  # nullable until the #44 freeze (R1-D2)
        "prompt_hash": canonical_body_hash(request_body),
        "engine": manifest,
        "outcome": outcome,
        "attempts": [a.to_dict() for a in attempts],
        "raw_text": raw_text,
        "raw_b64": raw_b64,
        "normalized": normalized,
        "rejection": rejection,
        "normalization_notes": notes,
        "latency_ms": attempts[-1].latency_ms,  # FINAL attempt (R1-D2)
        "retry_count": len(attempts) - 1,
    }
    check_record_invariant(record)
    return record


def check_record_invariant(record: dict) -> None:
    """Mirror-enforced invariants JSON Schema cannot express (R1-D2)."""
    ok = record["outcome"] == "ok"
    n, r = record["normalized"] is not None, record["rejection"] is not None
    if ok and n == r:
        raise AssertionError(
            f"invariant violated: outcome=ok requires exactly one of "
            f"normalized/rejection (normalized={record['normalized']!r}, "
            f"rejection={record['rejection']!r})")
    if not ok and (n or r):
        raise AssertionError(
            f"invariant violated: failed outcome {record['outcome']!r} "
            "must carry normalized = rejection = null")
    if record["raw_b64"] is not None:
        base64.b64decode(record["raw_b64"], validate=True)
    if record["retry_count"] != len(record["attempts"]) - 1:
        raise AssertionError("retry_count must equal len(attempts) - 1")


def effective_case(case: dict, sub_index: int) -> dict:
    """The per-sub effective case: for multi, the embedded question names
    the label this sub-request asked about (record provenance + replay
    reconstruction use the SAME helper — no divergence)."""
    if case["qtype"] == "multi":
        return {**case, "question": dict(
            case["question"], label=case["question"]["labels"][sub_index])}
    return case


def run_capture(cases: list[dict], manifest: dict, driver: BackendDriver,
                out_dir: Path, *, base_url: str, api_key: str | None,
                repeats: int = 1, client_timeout_s: float = 30.0,
                records_filename: str = "records.jsonl") -> dict:
    """The capture loop: one record per request (case × repeat × sub),
    stream-appended; the summary is compiled from the log afterwards."""
    if repeats < 1:
        raise ValueError("repeats must be >= 1 (R1-D7)")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n", encoding="utf-8")
    records_path = out_dir / records_filename
    writer = JsonlRecords(records_path)
    try:
        for case in cases:
            if case["qtype"] not in QTYPES:
                raise ValueError(f"unknown qtype in case: {case['qtype']!r}")
            n_sub = (len(case["question"]["labels"])
                     if case["qtype"] == "multi" else 1)
            for rep in range(repeats):
                for sub in range(n_sub):
                    body = driver.render_request(case, sub)
                    eff_case = effective_case(case, sub)
                    transport, attempts, payload = execute_request(
                        base_url, api_key, body, manifest["retry_policy"],
                        client_timeout_s)
                    raw_text, raw_b64 = "", None
                    normalized = rejection = None
                    notes: list[str] = []
                    if transport == "timeout":
                        raw_text = "timeout"  # the marker (R1-D2)
                    elif transport == "api_error":
                        # non-UTF-8 error bodies keep their exact bytes in
                        # raw_b64 — the schema's raw_b64 conditional covers
                        # EVERY non-UTF-8 body, not only ok-path ones
                        # (closure judge round P2)
                        try:
                            raw_text = payload.decode("utf-8")
                        except UnicodeDecodeError:
                            raw_text = payload.decode("utf-8",
                                                      errors="replace")
                            raw_b64 = base64.b64encode(payload).decode(
                                "ascii")
                    elif len(payload) == 0:
                        transport = "empty"
                    else:
                        try:
                            payload.decode("utf-8")
                            raw_text = payload.decode("utf-8")
                        except UnicodeDecodeError:
                            transport = "malformed"
                            raw_text = payload.decode("utf-8",
                                                      errors="replace")
                            raw_b64 = base64.b64encode(payload).decode("ascii")
                        else:
                            try:
                                normalized, rejection, notes = normalize(
                                    eff_case, body, raw_text, driver)
                                transport = "ok"
                            except ValueError:
                                transport = "malformed"
                    writer.append(make_record(
                        manifest, eff_case, sub, rep, body, transport, attempts,
                        raw_text, raw_b64, normalized, rejection, notes))
    finally:
        writer.close()
    return compile_summary(records_path, driver)


def compile_summary(records_path: Path,
                    driver: BackendDriver | None = None) -> dict:
    """The summary is compiled FROM THE LOG afterwards (R1-D2) — a row per
    request, zero swallowed exceptions. With a driver, the resolved
    revision of every ok record is extracted from its stored raw_text
    (alias-resolution evidence, R1-D1); a run that mixes resolutions
    fails LOUDLY here (the closure judge round's P1: `jev-latest` is an
    alias, the pin is the per-response echo + this refusal)."""
    rows = [json.loads(line) for line in
            open(records_path, encoding="utf-8") if line.strip()]
    by_outcome: dict[str, int] = {}
    by_qtype: dict[str, dict[str, int]] = {}
    rejected_codes: dict[str, int] = {}
    resolved: dict[str, int] = {}
    for r in rows:
        by_outcome[r["outcome"]] = by_outcome.get(r["outcome"], 0) + 1
        per = by_qtype.setdefault(r["qtype"], {})
        per[r["outcome"]] = per.get(r["outcome"], 0) + 1
        if r["rejection"] is not None:
            code = r["rejection"]["code"]
            rejected_codes[code] = rejected_codes.get(code, 0) + 1
        if driver is not None and r["outcome"] == "ok":
            m = driver.resolved_model(r["raw_text"])
            if m is not None:
                resolved[m] = resolved.get(m, 0) + 1
    if len(resolved) > 1:
        raise ValueError(
            "mixed resolved revisions in one run (alias-resolution "
            f"guarantee violated, R1-D1): {resolved}")
    summary = {
        "records": len(rows),
        "by_outcome": by_outcome,
        "by_qtype": by_qtype,
        "rejection_codes": rejected_codes,
    }
    if driver is not None:
        summary["resolved_revisions"] = resolved
    return summary


# --- offline replay (R1-D9(i)) -------------------------------------------------

def replay(records_path: Path, fixture_path: Path,
           driver: BackendDriver) -> list[str]:
    """Deterministic offline replay — MUST be 100% (R1-D9(i)): re-derive
    prompt_hash from the rendered request body, and re-normalize every
    stored ok-record's raw_text, reproducing the stored
    normalized/rejection EXACTLY. Live stability (ii) is NOT checked here
    (reported separately by the report step)."""
    fixture = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
    cases = {c["case_id"]: c for c in fixture["cases"]}
    failures: list[str] = []
    for line_no, line in enumerate(open(records_path, encoding="utf-8"), 1):
        if not line.strip():
            continue
        rec = json.loads(line)
        rid = rec.get("request_id", f"line {line_no}")
        case = cases.get(rec.get("case_id"))
        if case is None:
            failures.append(f"{rid}: case_id not in fixture")
            continue
        try:
            body = driver.render_request(case, rec["sub_index"])
        except Exception as e:
            failures.append(f"{rid}: render failed: {e}")
            continue
        if canonical_body_hash(body) != rec["prompt_hash"]:
            failures.append(f"{rid}: prompt_hash mismatch (canonical "
                            "serialization drifted)")
        if rec["outcome"] == "ok":
            try:
                normalized, rejection, _ = normalize(
                    effective_case(case, rec["sub_index"]), body,
                    rec["raw_text"], driver)
            except ValueError as e:
                failures.append(f"{rid}: stored raw_text no longer parses: {e}")
                continue
            if canonical_json(normalized) != canonical_json(rec["normalized"]):
                failures.append(f"{rid}: normalized mismatch on replay")
            if canonical_json(rejection) != canonical_json(rec["rejection"]):
                failures.append(f"{rid}: rejection mismatch on replay")
    return failures


def renormalize(records_path: Path, fixture_path: Path,
                driver: BackendDriver) -> tuple[int, int]:
    """Offline re-normalization pass (R1-D9(i) machinery, #43 closure
    judge round): rewrite every ok record's normalized/rejection/
    normalization_notes from its STORED raw_text under the CURRENT
    policy — deterministic, no network, raw bytes/attempts/latency
    untouched. Used when a committed evidence log predates a normalization
    policy revision (here: zero-probability revision 2). Verifies the
    prompt_hash first (the stored raw must belong to the fixture case).
    Returns (records, changed)."""
    fixture = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
    cases = {c["case_id"]: c for c in fixture["cases"]}
    out_lines: list[str] = []
    changed = 0
    total = 0
    for line_no, line in enumerate(open(records_path, encoding="utf-8"), 1):
        if not line.strip():
            continue
        rec = json.loads(line)
        total += 1
        rid = rec.get("request_id", f"line {line_no}")
        case = cases.get(rec.get("case_id"))
        if case is None:
            raise ValueError(f"{rid}: case_id not in fixture")
        body = driver.render_request(case, rec["sub_index"])
        if canonical_body_hash(body) != rec["prompt_hash"]:
            raise ValueError(f"{rid}: prompt_hash mismatch (canonical "
                             "serialization drifted)")
        if rec["outcome"] == "ok":
            try:
                normalized, rejection, notes = normalize(
                    effective_case(case, rec["sub_index"]), body,
                    rec["raw_text"], driver)
            except ValueError as e:
                raise ValueError(
                    f"{rid}: stored raw_text no longer parses: {e}") from e
            if (canonical_json(normalized)
                    != canonical_json(rec["normalized"])
                    or canonical_json(rejection)
                    != canonical_json(rec["rejection"])
                    or notes != rec["normalization_notes"]):
                changed += 1
            rec["normalized"] = normalized
            rec["rejection"] = rejection
            rec["normalization_notes"] = notes
            check_record_invariant(rec)
        out_lines.append(json.dumps(rec, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")))
    tmp = records_path.with_suffix(".jsonl.renorm")
    tmp.write_text("".join(l + "\n" for l in out_lines), encoding="utf-8")
    tmp.replace(records_path)
    return total, changed


# --- CLI ------------------------------------------------------------------------

def load_fixture(path: Path) -> list[dict]:
    fixture = json.loads(Path(path).read_text(encoding="utf-8"))
    if fixture.get("schema_version") != 1:
        raise ValueError(f"unsupported fixture schema_version: "
                         f"{fixture.get('schema_version')!r}")
    return fixture["cases"]


def main() -> int:
    parser = argparse.ArgumentParser(description="R1 capture layer (#43 M1)")
    parser.add_argument("--fixture", type=str, default=None)
    parser.add_argument("--out-dir", type=str, default=None)
    parser.add_argument("--base-url", type=str, default=None)
    parser.add_argument("--api-key-env", type=str, default=None,
                        help="env var NAME holding the API key (never argv)")
    parser.add_argument("--tier", choices=TIERS, default="bring-up")
    parser.add_argument("--provider", type=str, default="typesafe")
    parser.add_argument("--model", type=str, default="jev")
    parser.add_argument("--revision", type=str, default=None)
    parser.add_argument("--api-version", type=str, default=None)
    parser.add_argument("--calibration-version", type=str, default=None)
    parser.add_argument("--dataset-hash", type=str, default=None)
    parser.add_argument("--quantization", type=str, default=None)
    parser.add_argument("--driver", choices=DRIVERS, default="jev")
    parser.add_argument("--repeats", type=int, default=None,
                        help="default: 3 under --nondeterministic else 1")
    parser.add_argument("--nondeterministic", action="store_true",
                        help="record that the engine cannot guarantee "
                             "determinism; switches to repeats (R1-D7)")
    parser.add_argument("--client-timeout", type=float, default=30.0)
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--allow-dirty", action="store_true",
                        help="bring-up only: run on a dirty tree")
    parser.add_argument("--replay", type=str, default=None,
                        help="offline-replay a records.jsonl (R1-D9(i))")
    parser.add_argument("--renormalize", type=str, default=None,
                        help="rewrite a records.jsonl's normalized/rejection "
                             "fields offline from stored raw_text under the "
                             "CURRENT policy, then recompile summary.json "
                             "next to it (R1-D9(i) machinery; requires "
                             "--fixture)")
    args = parser.parse_args()

    driver = make_driver(args.driver)
    if args.renormalize:
        if not args.fixture:
            parser.error("--renormalize requires --fixture")
        total, changed = renormalize(Path(args.renormalize),
                                     Path(args.fixture), driver)
        records_path = Path(args.renormalize)
        summary = compile_summary(records_path, driver)
        summary_path = records_path.parent / "summary.json"
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True)
            + "\n", encoding="utf-8")
        print(f"renormalize OK: {total} records, {changed} rewritten; "
              f"summary recompiled at {summary_path}")
        return 0
    if args.replay:
        if not args.fixture:
            parser.error("--replay requires --fixture")
        failures = replay(Path(args.replay), Path(args.fixture), driver)
        if failures:
            print("REPLAY FAILED:")
            for f in failures:
                print(f"  {f}")
            return 1
        print("replay OK: prompt_hash and ok-record normalization "
              "reproduced exactly")
        return 0

    missing = [a for a in ("--fixture", "--out-dir", "--base-url")
               if getattr(args, a.strip("--").replace("-", "_")) is None]
    if missing:
        parser.error(f"missing required arguments: {', '.join(missing)}")

    api_key = None
    if args.api_key_env:
        api_key = os.environ.get(args.api_key_env)
        if not api_key:
            print(f"ERROR: env var {args.api_key_env!r} is not set",
                  file=sys.stderr)
            return 2

    fixture_path = Path(args.fixture)
    cases = load_fixture(fixture_path)
    repeats = args.repeats
    if repeats is None:
        repeats = 3 if args.nondeterministic else 1
    sha, dirty = git_state()
    if dirty and args.allow_dirty and args.tier == "R1":
        print("ERROR: --allow-dirty does not apply to tier R1 (R1-D3)",
              file=sys.stderr)
        return 2
    manifest = build_manifest(
        provider=args.provider, model=args.model, revision=args.revision,
        api_version=args.api_version, base_url=args.base_url,
        decoding={"temperature": 0, "seed": None, "top_p": 1},
        nondeterminism=("declared deterministic (temperature 0)"
                        if not args.nondeterministic else
                        f"nondeterminism declared; repeats N={repeats} "
                        "per case, stability reported (R1-D7)"),
        retry_policy={"retryable_status_codes": [429, 500, 502, 503, 504],
                      "max_retries": args.max_retries, "backoff_s": 1},
        calibration_version=args.calibration_version,
        dataset_hash=args.dataset_hash,
        input_fixture_hash=sha256_hex(fixture_path.read_bytes()),
        tier=args.tier,
        quantization=args.quantization,
        capture_git_sha=sha,
        capture_git_dirty=dirty,
    )
    summary = run_capture(cases, manifest, driver, Path(args.out_dir),
                          base_url=args.base_url, api_key=api_key,
                          repeats=repeats,
                          client_timeout_s=args.client_timeout)
    out = Path(args.out_dir)
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
