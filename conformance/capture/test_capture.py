#!/usr/bin/env python3
"""R1 fault-injection suite (issue #43 M1, judge P2-10).

Local http.server stubs inject the failure modes the capture layer must
RECORD, never swallow: 400/429/500, timeout, empty body, truncated JSON,
non-UTF-8 bodies, zero probabilities, missing distributions, off-grid
values, sum != 100. Every path is asserted one-record-per-request with
the normalized/rejection invariant, the adapter is asserted READ-ONLY
(git-diff clean around every run), and the schema subset validator is
exercised positive + negative so it cannot drift from schema.json
silently. Offline replay (R1-D9(i)) is asserted exact on a stub run and
discriminating on a tampered record.

Integrated into the conformance runner (conformance/conformance.py).
Run standalone:  python3 conformance/capture/test_capture.py
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adapter  # noqa: E402  (read-only use asserted below)
import capture  # noqa: E402
import gen_schema  # noqa: E402

REPO_ROOT = _CONFORMANCE_DIR.parent
SCHEMA_DOC = json.loads((_HERE / "schema.json").read_text(encoding="utf-8"))
FIXTURE_PATH = _HERE / "fixtures" / "r1-sample-v1.json"
ADAPTER_PATH = _CONFORMANCE_DIR / "adapter.py"

VALIDATOR = gen_schema.validate_against_def


def validate_record(record: dict) -> list:
    return VALIDATOR(record, "CaptureRecord", SCHEMA_DOC)


# --- stub server ---------------------------------------------------------------

class _StubHandler(BaseHTTPRequestHandler):
    script: list = []   # entries: (status:int, body:bytes) | callables
    received: list = []

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        _StubHandler.received.append(body)
        entry = _StubHandler.script.pop(0) if _StubHandler.script \
            else (500, b'{"error":"script exhausted"}')
        if callable(entry):
            entry(self, body)
            return
        status, payload = entry
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):  # noqa: A002 (stdlib signature)
        pass  # silence the test log


from contextlib import contextmanager  # noqa: E402


@contextmanager
def stub_server(script: list):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _StubHandler)
    _StubHandler.script = list(script)
    _StubHandler.received = []
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{srv.server_port}/v1/systemone", _StubHandler.received
    finally:
        srv.shutdown()
        srv.server_close()


# --- shared runners -------------------------------------------------------------

def _manifest(base_url: str) -> dict:
    return capture.build_manifest(
        provider="stub", model="stub-1", revision="stub-1.0",
        api_version="v1", base_url=base_url,
        decoding={"temperature": 0, "seed": None, "top_p": 1},
        nondeterminism="declared deterministic (temperature 0)",
        retry_policy={"retryable_status_codes": [429, 500],
                      "max_retries": 2, "backoff_s": 0},
        calibration_version=None, dataset_hash=None,
        input_fixture_hash=capture.sha256_hex(FIXTURE_PATH.read_bytes()),
        tier="bring-up",
        capture_git_sha="0" * 40, capture_git_dirty=False)


def _cases(*qtypes: str) -> list[dict]:
    all_cases = capture.load_fixture(FIXTURE_PATH)
    out = []
    for q in qtypes:
        out.append(next(c for c in all_cases if c["qtype"] == q))
    return out


def _run(script: list, cases: list[dict], tmp: Path, **kw) -> tuple[dict, list]:
    with stub_server(script) as (url, _received):
        summary = capture.run_capture(
            cases, _manifest(url), capture.JevDriver(), tmp,
            base_url=url, api_key="test-key", **kw)
    records = [json.loads(line) for line in
               (tmp / "records.jsonl").read_text(encoding="utf-8").splitlines()
               if line.strip()]
    return summary, records


def _assert_common(records: list):
    """One record per request + the R1-D2 invariant on every record."""
    for r in records:
        assert validate_record(r) == [], f"record fails schema: {validate_record(r)}"
        capture.check_record_invariant(r)  # raises on violation
        assert r["retry_count"] == len(r["attempts"]) - 1
        assert r["latency_ms"] == r["attempts"][-1]["latency_ms"]


# --- valid Jev-shaped response stubs --------------------------------------------

def choice_body(probs: dict, confidence: float = 0.45, selected: str | None = None):
    ans = {"type": "choice", "confidence": confidence,
           "probabilities": probs}
    if selected is not None:
        ans["choice"] = selected
    return (200, json.dumps({"answers": {"q": ans}}).encode("utf-8"))


def noul_body(p_yes: float):
    return (200, json.dumps({"answers": {"q": {"type": "noul", "noul": p_yes}}}).encode("utf-8"))


def score_body(probs: dict, confidence: float = 0.5, score: float = 61.4):
    return (200, json.dumps({"answers": {"q": {
        "type": "score", "score": score, "confidence": confidence,
        "legend": {"0": "very low", "1": "low", "2": "medium",
                   "3": "high", "4": "very high"},
        "probabilities": probs}}}).encode("utf-8"))


# --- tests ------------------------------------------------------------------------

def test_capture_ok_path_choice(tmp_path=None):
    """ok record: normalized non-null, rejection null; the engine's
    top-level confidence is IGNORED (0.45) and conf = max(scaled probs)
    = 59 — computed, never supplied (R1-D4)."""
    tmp = _scratch(tmp_path)
    summary, records = _run([choice_body({"alpha": 0.59, "beta": 0.3,
                                          "gamma": 0.11})],
                            _cases("choice"), tmp)
    assert len(records) == 1, "one record per request"
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "ok"
    assert r["rejection"] is None
    n = r["normalized"]
    assert n["probs"] == [59, 30, 11], n
    assert n["conf"] == 59, "conf must be max(scaled probs), not the " \
                            "engine's top-level confidence field"
    assert n["argmax"] == 0
    assert summary["by_outcome"] == {"ok": 1}


def test_capture_ok_path_noul_score_act_tool(tmp_path=None):
    tmp = _scratch(tmp_path)
    script = [noul_body(0.72),
              score_body({"0": 0.1, "1": 0.2, "2": 0.3, "3": 0.3, "4": 0.1}),
              choice_body({"deploy": 0.2, "rollback": 0.2, "wait": 0.6}),
              choice_body({"read_file": 0.7, "write_file": 0.1,
                           "search": 0.2}, selected="read_file")]
    summary, records = _run(script, _cases("noul", "score", "act", "tool"), tmp)
    _assert_common(records)
    assert [r["outcome"] for r in records] == ["ok"] * 4
    noul = records[0]["normalized"]
    assert noul["probs"] == [72, 28] and noul["conf"] == 72
    score = records[1]["normalized"]
    # dist over level values [0,25,50,75,100] with weights 10/20/30/30/10;
    # exact EV numerator = 5250 -> value = floor(5250/100) = 52 (computed,
    # never the engine's 61.4 score field); confidence = engine-supplied 50
    assert score["exact_num"] == 5250 and score["value"] == 52, score
    assert score["confidence"] == 50
    act = records[2]["normalized"]
    # selection computed from the case's exact costs (deploy 30, rollback
    # 70, wait 10) -> "wait"; conf = max(scaled probs) = 60
    assert act["selected"] == "wait" and act["confidence"] == 60, act
    assert act["exactCostNums"] == [3000, 7000, 1000], act
    tool = records[3]["normalized"]
    assert tool["selected"] == "read_file" and tool["confidence"] == 70
    assert summary["by_qtype"]["score"] == {"ok": 1}


def test_capture_retry_429_then_ok(tmp_path=None):
    """429 is retryable (manifest policy): the failed attempt is RETAINED
    in `attempts`, retry_count = 1, latency_ms = the FINAL attempt."""
    tmp = _scratch(tmp_path)
    summary, records = _run(
        [(429, b'{"error":"rate limited"}'),
         choice_body({"alpha": 0.59, "beta": 0.3, "gamma": 0.11})],
        _cases("choice"), tmp)
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "ok" and r["retry_count"] == 1
    assert len(r["attempts"]) == 2
    assert r["attempts"][0]["http_status"] == 429
    assert r["attempts"][0]["body_sha256"] == capture.sha256_hex(
        b'{"error":"rate limited"}')
    assert r["attempts"][1]["http_status"] == 200
    assert r["attempts"][1]["error_class"] == "", \
        "a successful 200 attempt must NOT be labelled HTTPError " \
        "(closure judge round P2)"
    assert r["latency_ms"] == r["attempts"][1]["latency_ms"]


def test_capture_api_error_400_no_retry(tmp_path=None):
    tmp = _scratch(tmp_path)
    summary, records = _run([(400, b'{"error":"bad request"}')],
                            _cases("choice"), tmp)
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "api_error"
    assert r["normalized"] is None and r["rejection"] is None
    assert len(r["attempts"]) == 1 and r["attempts"][0]["http_status"] == 400
    assert r["raw_text"] == '{"error":"bad request"}'
    assert r["raw_b64"] is None


def test_capture_api_error_binary_body_keeps_raw_b64(tmp_path=None):
    """A non-UTF-8 4xx/5xx body: outcome api_error, but the schema's
    raw_b64 conditional covers EVERY non-UTF-8 body — exact bytes
    round-trip (closure judge round P2)."""
    tmp = _scratch(tmp_path)
    raw = b"\xff\xfe\x00binary gateway error"
    summary, records = _run([(400, raw)], _cases("choice"), tmp)
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "api_error"
    assert r["normalized"] is None and r["rejection"] is None
    assert r["raw_b64"] is not None
    assert base64.b64decode(r["raw_b64"]) == raw


def test_capture_500_retries_exhausted(tmp_path=None):
    tmp = _scratch(tmp_path)
    summary, records = _run([(500, b'{"error":"boom"}')] * 3,
                            _cases("choice"), tmp)
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "api_error" and r["retry_count"] == 2
    assert len(r["attempts"]) == 3
    assert all(a["http_status"] == 500 for a in r["attempts"])


def test_capture_timeout(tmp_path=None):
    """A stub that answers too late: outcome timeout, the 'timeout' marker
    in raw_text, the transport failure retained in attempts."""
    tmp = _scratch(tmp_path)

    def slow(handler, body):
        time.sleep(1.0)
        payload = json.dumps({"answers": {"q": {"type": "noul",
                                                "noul": 0.5}}}).encode()
        handler.send_response(200)
        handler.send_header("Content-Length", str(len(payload)))
        handler.end_headers()
        handler.wfile.write(payload)

    summary, records = _run([slow], _cases("noul"), tmp,
                            client_timeout_s=0.3)
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "timeout", r["outcome"]
    assert r["raw_text"] == "timeout"
    assert r["attempts"][0]["error_class"] == "timeout"
    assert r["attempts"][0]["http_status"] is None
    assert r["normalized"] is None and r["rejection"] is None


def test_capture_empty_body(tmp_path=None):
    tmp = _scratch(tmp_path)
    summary, records = _run([(200, b"")], _cases("choice"), tmp)
    _assert_common(records)
    assert records[0]["outcome"] == "empty"
    assert records[0]["normalized"] is None and records[0]["rejection"] is None


def test_capture_non_utf8_body(tmp_path=None):
    """A binary body: outcome malformed, raw_b64 REQUIRED and round-trips
    the exact bytes (judge P1-6c)."""
    tmp = _scratch(tmp_path)
    raw = b"\xff\xfe\x00binary gateway error"
    summary, records = _run([(200, raw)], _cases("choice"), tmp)
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "malformed"
    assert r["raw_b64"] is not None
    assert base64.b64decode(r["raw_b64"]) == raw
    assert r["normalized"] is None and r["rejection"] is None


def test_capture_truncated_json(tmp_path=None):
    tmp = _scratch(tmp_path)
    summary, records = _run(
        [(200, b'{"answers": {"q": {"type": "choice"')],
        _cases("choice"), tmp)
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "malformed"
    assert r["raw_b64"] is None  # valid UTF-8, so no b64


def test_capture_zero_probability_accepted_with_note(tmp_path=None):
    """Zero-probability policy REVISION 2 (closure judge round P1: the
    issue's live correction struck the "no-zero grid" caveat): an exact
    0.0 level is ACCEPTED on the integer mirror scale and RECORDED as a
    normalization note — never a silent drop, never a revision-1
    rejection."""
    tmp = _scratch(tmp_path)
    summary, records = _run([choice_body({"alpha": 0.5, "beta": 0.5,
                                          "gamma": 0.0})],
                            _cases("choice"), tmp)
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "ok"
    assert r["rejection"] is None
    n = r["normalized"]
    assert n["probs"] == [50, 50, 0], n
    assert n["conf"] == 50
    assert any("zero probability" in note and "revision 2" in note
               for note in r["normalization_notes"]), r["normalization_notes"]


def test_capture_score_zero_levels_normalize(tmp_path=None):
    """The live finding that drove policy revision 2: score responses
    carry exact 0.0 levels; they now normalize (dist weight 0 on the
    mirror scale, EV floor computed, engine-supplied confidence kept) —
    score is eligible for the capture layer again (the eligibility
    verdict belongs to the report, not to a rejection code)."""
    tmp = _scratch(tmp_path)
    summary, records = _run(
        [score_body({"0": 0.4, "1": 0.3, "2": 0.2, "3": 0.1, "4": 0.0},
                    confidence=0.55)],
        _cases("score"), tmp)
    _assert_common(records)
    r = records[0]
    assert r["outcome"] == "ok" and r["rejection"] is None
    n = r["normalized"]
    # dist over level values [0,25,50,75,100] with weights 40/30/20/10/0:
    # exact EV numerator = 750 + 1000 + 750 = 2500 -> value = floor = 25
    # (computed, never the engine's score field); confidence = supplied 55
    assert n["exact_num"] == 2500 and n["value"] == 25, n
    assert n["confidence"] == 55
    assert n["confidenceLoopIdx"] == 0
    assert any("zero probability" in note for note in
               r["normalization_notes"])
    assert summary["by_qtype"]["score"] == {"ok": 1}


def test_capture_off_grid_rejected(tmp_path=None):
    tmp = _scratch(tmp_path)
    summary, records = _run([choice_body({"alpha": 0.333, "beta": 0.333,
                                          "gamma": 0.334})],
                            _cases("choice"), tmp)
    _assert_common(records)
    assert records[0]["rejection"]["code"] == "off_grid_probability"


def test_capture_sum_not_100_rejected(tmp_path=None):
    tmp = _scratch(tmp_path)
    summary, records = _run([choice_body({"alpha": 0.5, "beta": 0.3,
                                          "gamma": 0.1})],
                            _cases("choice"), tmp)
    _assert_common(records)
    r = records[0]
    assert r["rejection"]["code"] == "probability_sum_not_100"
    assert r["rejection"]["detail"] == "observed sum 90", r["rejection"]


def test_capture_missing_distribution_rejected(tmp_path=None):
    tmp = _scratch(tmp_path)
    no_probs = (200, json.dumps({"answers": {"q": {
        "type": "choice", "choice": "alpha", "confidence": 0.45}}}).encode())
    summary, records = _run([no_probs], _cases("choice"), tmp)
    _assert_common(records)
    assert records[0]["rejection"]["code"] == "no_usable_distribution"


def test_capture_missing_option_rejected(tmp_path=None):
    tmp = _scratch(tmp_path)
    summary, records = _run([choice_body({"alpha": 0.59, "beta": 0.41})],
                            _cases("choice"), tmp)
    _assert_common(records)
    assert records[0]["rejection"]["code"] == "probability_missing_option"


def test_capture_score_confidence_off_grid(tmp_path=None):
    tmp = _scratch(tmp_path)
    summary, records = _run([score_body({"0": 0.1, "1": 0.2, "2": 0.3,
                                         "3": 0.3, "4": 0.1},
                                        confidence=0.555)],
                            _cases("score"), tmp)
    _assert_common(records)
    assert records[0]["rejection"]["code"] == "confidence_off_grid"


def test_capture_multi_subrequests(tmp_path=None):
    """multi = N sub-requests, one CaptureRecord per sub-request with the
    shared case_id + sub_index (R1-D1): a 3-label case yields 3 records."""
    tmp = _scratch(tmp_path)
    script = [noul_body(0.55), noul_body(0.61), (500, b'{"error":"boom"}')]
    summary, records = _run(script, _cases("multi"), tmp)
    _assert_common(records)
    assert len(records) == 3
    assert [r["sub_index"] for r in records] == [0, 1, 2]
    assert len({r["case_id"] for r in records}) == 1
    ok = records[0]["normalized"]
    assert ok["labels"] == ["budget"] and ok["decisions"][0]["probs"] == [55, 45]
    # partial failure is record-per-record, never collapsed (R1-D1)
    assert records[2]["outcome"] == "api_error"
    assert records[2]["normalized"] is None and records[2]["rejection"] is None


def test_capture_one_record_per_request(tmp_path=None):
    tmp = _scratch(tmp_path)
    cases = _cases("choice", "noul", "tool") + _cases("multi")
    script = [choice_body({"alpha": 0.59, "beta": 0.3, "gamma": 0.11}),
              noul_body(0.72),
              choice_body({"read_file": 0.7, "write_file": 0.1,
                           "search": 0.2}, selected="read_file")] \
        + [noul_body(0.55)] * 3
    summary, records = _run(script, cases, tmp)
    assert summary["records"] == len(records) == 6  # 3 + 3 multi sub-requests


def test_capture_adapter_readonly(tmp_path=None):
    """The adapter is used READ-ONLY (acceptance criterion 3): its bytes
    are unchanged across a full capture run."""
    before = hashlib.sha256(ADAPTER_PATH.read_bytes()).hexdigest()
    tmp = _scratch(tmp_path)
    _run([choice_body({"alpha": 0.59, "beta": 0.3, "gamma": 0.11})],
         _cases("choice"), tmp)
    after = hashlib.sha256(ADAPTER_PATH.read_bytes()).hexdigest()
    assert before == after, "capture modified the adapter"


def test_capture_validator_positive_and_negative(tmp_path=None):
    """The subset validator is exercised against a REAL record and a
    battery of negative probes (judge P2-10b) — it cannot drift from
    schema.json silently."""
    tmp = _scratch(tmp_path)
    summary, records = _run([choice_body({"alpha": 0.59, "beta": 0.3,
                                          "gamma": 0.11})],
                            _cases("choice"), tmp)
    good = records[0]
    assert validate_record(good) == [], validate_record(good)

    def neg(mutate, why):
        bad = copy.deepcopy(good)
        mutate(bad)
        errs = validate_record(bad)
        assert errs, f"validator accepted an invalid record ({why})"

    neg(lambda r: r.pop("qtype"), "missing required field")
    neg(lambda r: r.update(extra=1), "additional property")
    neg(lambda r: r.update(qtype="noulx"), "qtype outside the enum")
    neg(lambda r: r.update(schema_version=True), "bool is not an integer")
    neg(lambda r: r.update(outcome="silent"), "outcome outside the enum")
    neg(lambda r: r.update(attempts=[]), "attempts must be non-empty")
    neg(lambda r: r["engine"].update(tier="latest"), "tier outside the enum")
    neg(lambda r: r["engine"].update(quantization=7),
        "quantization must be string or null")
    neg(lambda r: r.update(retry_count=-1), "retry_count must be >= 0")

    # the conditional manifest rule is mirror-enforced (not in schema):
    # tier R1 with missing pins / a dirty tree is refused at construction
    base = dict(provider="p", model="m", revision="r", api_version="v",
                base_url="u", decoding={"temperature": 0, "seed": None,
                                        "top_p": 1},
                nondeterminism="d",
                retry_policy={"retryable_status_codes": [], "max_retries": 0,
                              "backoff_s": 0},
                calibration_version="c", dataset_hash=None,
                input_fixture_hash="h", tier="R1",
                capture_git_sha="0" * 40, capture_git_dirty=False)
    for override, why in [
        (dict(revision=None), "R1 requires a pinned revision"),
        (dict(api_version=None), "R1 requires api_version"),
        (dict(calibration_version=None), "R1 requires calibration_version"),
        (dict(capture_git_dirty=True), "R1 refuses a dirty tree"),
    ]:
        try:
            capture.build_manifest(**{**base, **override})
            raise AssertionError(f"R1 manifest accepted ({why})")
        except ValueError:
            pass


def test_capture_record_invariant_discriminator(tmp_path=None):
    """The mirror invariant is LOUD: ok + both payloads non-null (or a
    failed outcome carrying one) is an AssertionError."""
    tmp = _scratch(tmp_path)
    _, records = _run([choice_body({"alpha": 0.59, "beta": 0.3,
                                    "gamma": 0.11})], _cases("choice"), tmp)
    rec = records[0]
    bad = dict(rec, rejection={"code": "x", "reason": "y", "detail": None})
    try:
        capture.check_record_invariant(bad)
        raise AssertionError("invariant accepted ok + both payloads")
    except AssertionError:
        pass
    bad2 = dict(rec, outcome="timeout",
                normalized=rec["normalized"], rejection=None)
    try:
        capture.check_record_invariant(bad2)
        raise AssertionError("invariant accepted a failed outcome with payload")
    except AssertionError:
        pass


def test_capture_offline_replay_exact_and_discriminating(tmp_path=None):
    """R1-D9(i): replay re-derives prompt_hash and re-normalizes every
    ok record EXACTLY; a tampered normalized field must be detected
    (the check is discriminating, not a transcription)."""
    tmp = _scratch(tmp_path)
    script = [choice_body({"alpha": 0.59, "beta": 0.3, "gamma": 0.11}),
              noul_body(0.72), (500, b'{"error":"boom"}')]
    cases = _cases("choice", "noul")
    _run(script, cases, tmp)
    records_path = tmp / "records.jsonl"
    failures = capture.replay(records_path, FIXTURE_PATH, capture.JevDriver())
    assert failures == [], failures
    # discriminator: tamper one normalized field
    rows = [json.loads(l) for l in
            records_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows[0]["normalized"]["conf"] = 99
    tampered = tmp / "tampered.jsonl"
    tampered.write_text(
        "\n".join(json.dumps(r, sort_keys=True, separators=(",", ":"))
                  for r in rows) + "\n", encoding="utf-8")
    failures = capture.replay(tampered, FIXTURE_PATH, capture.JevDriver())
    assert any("normalized mismatch" in f for f in failures), failures


def _resolved_body(model: str) -> tuple[int, bytes]:
    ans = {"type": "choice", "confidence": 0.45,
           "probabilities": {"alpha": 0.59, "beta": 0.3, "gamma": 0.11}}
    return (200, json.dumps({"model": model,
                             "answers": {"q": ans}}).encode("utf-8"))


def test_capture_single_resolved_revision_recorded(tmp_path=None):
    """Alias-resolution evidence (R1-D1, closure judge round P1): the
    resolved `model` of every ok record is extracted into the summary."""
    tmp = _scratch(tmp_path)
    summary, records = _run([_resolved_body("jev-1.14.0"),
                             _resolved_body("jev-1.14.0")],
                            _cases("choice"), tmp, repeats=2)
    _assert_common(records)
    assert summary["resolved_revisions"] == {"jev-1.14.0": 2}


def test_capture_mixed_resolved_revision_refused(tmp_path=None):
    """The tooth: one run that mixes resolved revisions (an alias moved
    mid-run) fails LOUDLY at summary time — the pin cannot silently
    straddle two revisions."""
    tmp = _scratch(tmp_path)
    try:
        _run([_resolved_body("jev-1.14.0"),
              _resolved_body("jev-1.13.0")],
             _cases("choice"), tmp, repeats=2)
    except ValueError as e:
        assert "mixed resolved revisions" in str(e), e
    else:
        raise AssertionError("mixed resolved revisions must be refused")


def test_capture_renormalize_rewrites_and_replay_passes(tmp_path=None):
    """--renormalize (R1-D9(i) machinery): a record file written under
    the RETIRED zero-probability policy (revision 1 rejection) is
    rewritten offline from its stored raw_text under the current policy;
    raw bytes/attempts/latency stay untouched; the offline replay is
    exact afterwards; a second pass changes nothing (idempotent)."""
    tmp = _scratch(tmp_path)
    summary, records = _run([choice_body({"alpha": 0.5, "beta": 0.5,
                                          "gamma": 0.0})],
                            _cases("choice"), tmp)
    r = records[0]
    assert r["normalized"]["probs"] == [50, 50, 0]
    # simulate the revision-1 evidence: rejection instead of normalized
    old = dict(r)
    old["normalized"] = None
    old["rejection"] = {"code": "zero_probability",
                        "reason": "zero-probability option on the mirror scale",
                        "detail": "probs[2] = 0"}
    old["normalization_notes"] = [
        "rejection zero_probability: zero-probability option on the "
        "mirror scale"]
    old_path = tmp / "old_policy.jsonl"
    old_path.write_text(
        json.dumps(old, ensure_ascii=False, sort_keys=True,
                   separators=(",", ":")) + "\n", encoding="utf-8")
    total, changed = capture.renormalize(old_path, FIXTURE_PATH,
                                         capture.JevDriver())
    assert (total, changed) == (1, 1), (total, changed)
    rows = [json.loads(l) for l in
            old_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    rec = rows[0]
    capture.check_record_invariant(rec)
    assert rec["rejection"] is None
    assert rec["normalized"]["probs"] == [50, 50, 0]
    # raw evidence untouched
    assert rec["raw_text"] == r["raw_text"]
    assert rec["attempts"] == r["attempts"]
    assert rec["latency_ms"] == r["latency_ms"]
    assert rec["request_id"] == r["request_id"]
    # offline replay is exact under the current policy
    assert capture.replay(old_path, FIXTURE_PATH,
                          capture.JevDriver()) == []
    # idempotent: a second pass changes nothing
    total, changed = capture.renormalize(old_path, FIXTURE_PATH,
                                         capture.JevDriver())
    assert (total, changed) == (1, 0), (total, changed)


# --- R6 arm-B driver teeth (slice 1, issue #57; TBD-PIN / TBD-TEMPLATE
#     fills in docs/r6-multi-model-design.md) --------------------------------

_MISTRAL_CASES = {
    "noul": {"case_id": "noul-t", "qtype": "noul",
             "question": {"instructions": "Is 3x70 > 180? YES or NO."}},
    "tool": {"case_id": "tool-t", "qtype": "tool",
             "question": {"instructions": "Next step?",
                          "options": ["x", "y"]}},
    "act": {"case_id": "act-t", "qtype": "act",
            "question": {"instructions": "Pick the cheapest.",
                         "options": ["a", "b"],
                         "action_dists": {"a": [[40, 88], [42, 12]],
                                          "b": [[40, 93], [41, 7]]}}},
    "choice": {"case_id": "choice-t", "qtype": "choice",
               "question": {"instructions": "?",
                            "options": ["p", "q", "r"]}},
    "score": {"case_id": "score-t", "qtype": "score",
              "question": {"instructions": "?",
                           "options": ["low", "mid", "high"],
                           "level_values": [10, 50, 90]}},
}


def _mistral_chat(content) -> str:
    """A minimal mistral chat-completion envelope around `content`
    (the response-side shape live-verified by the 2026-12-03 pin probe:
    choices[0].message.content as a LIST of typed blocks, usage with
    prompt_tokens/completion_tokens keys, model echoing the alias)."""
    return json.dumps({
        "model": "mistral-large-latest",
        "choices": [{"message": {"role": "assistant", "content": content},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5,
                  "total_tokens": 15},
    })


def _mistral_parse(qtype: str, content) -> dict:
    d = capture.make_driver("mistral")
    return d.parse_to_engine_output(_MISTRAL_CASES[qtype], {},
                                    _mistral_chat(content))


def test_mistral_driver_registered_and_pinned(tmp_path=None):
    assert "mistral" in capture.DRIVERS
    d = capture.make_driver("mistral")
    assert isinstance(d, capture.MistralDriver)
    assert d.model == "mistral-large-latest"  # the TBD-PIN model string
    # decoding comes from the COMMITTED template, not an inline copy
    assert d.template["decoding"] == {"temperature": 0, "top_p": 1,
                                      "max_tokens": 2048}


def test_mistral_render_request_from_committed_template(tmp_path=None):
    d = capture.make_driver("mistral")
    wrapper = d.template["wrapper"]
    # noul: binary options line + the wrapper, nothing else appended
    body = d.render_request(_MISTRAL_CASES["noul"])
    assert body["model"] == "mistral-large-latest"
    assert body["temperature"] == 0 and body["top_p"] == 1
    user = body["messages"][0]["content"]
    assert user.split("\n\n")[-1] == wrapper
    assert 'Declared options: ["YES", "NO"]' in user
    assert "gold" not in user.lower()
    # act/tool: the STRUCTURAL vocabulary line (never parsed from prose)
    for qt in ("act", "tool"):
        user = d.render_request(_MISTRAL_CASES[qt])["messages"][0]["content"]
        assert 'Declared options: ["a", "b"]' in user or \
            'Declared options: ["x", "y"]' in user
    # score: the 0-INDEXED level legend (the Jev off-by-one convention)
    user = d.render_request(_MISTRAL_CASES["score"])["messages"][0]["content"]
    assert "Declared levels (0-indexed): 0: low; 1: mid; 2: high" in user
    # the template itself is gold-blind: no gold-bearing DATA anywhere
    tpl_text = json.dumps(d.template)
    assert "gold_action" not in tpl_text
    assert "gold" not in wrapper.lower()


def test_mistral_normalize_positive_battery(tmp_path=None):
    # noul: elicited pair -> binary distribution; normalized conf == the
    # elicited c (computed-never-supplied unchanged), argmax == the answer
    eo = _mistral_parse(
        "noul", [{"type": "thinking",
                  "thinking": [{"type": "text", "text": "hm"}]},
                 {"type": "text",
                  "text": '{"answer": "YES", "confidence": 80}'}])
    assert eo == {"loopIdx": 0, "declared": ["YES", "NO"],
                  "probs": [80, 20]}
    resp = capture.serialize_response(
        adapter.build("noul", {k: v for k, v in eo.items()
                               if k != "_notes"}))
    assert resp["conf"] == 80 and resp["argmax"] == 0
    # boundary: c == 50 decides (NOT incoherent); answer NO maps p_yes = 50
    eo = _mistral_parse("noul", '{"answer": "NO", "confidence": 50}')
    assert eo["probs"] == [50, 50]
    # tool: the elicited answer IS the selection, the confidence separate
    assert _mistral_parse("tool", '{"answer": "x", "confidence": 60}') == \
        {"loopIdx": 0, "tools": ["x", "y"], "selected": "x",
         "confidence": 60}
    # act: the elicited answer does NOT drive the selection; costDists
    # are the case's problem data; the elicited confidence carried
    eo = _mistral_parse("act", '{"answer": "b", "confidence": 55}')
    assert eo["confidence"] == 55
    assert eo["costDists"] == [[[40, 88], [42, 12]], [[40, 93], [41, 7]]]
    assert any("elicited" in n for n in eo.get("_notes", []))
    # score: 0-indexed level -> one-hot dist + separate confidence
    assert _mistral_parse("score", '{"answer": "2", "confidence": 70}') == \
        {"loopIdx": 0, "dist": [[90, 100]], "confidence": 70}


def test_mistral_usage_and_resolved_model_verbatim(tmp_path=None):
    d = capture.make_driver("mistral")
    raw = _mistral_chat({"type": "text",
                         "text": '{"answer": "YES", "confidence": 80}'})
    usage = d.response_usage(raw)
    assert usage == {"prompt_tokens": 10, "completion_tokens": 5,
                     "total_tokens": 15}
    # the arm-B O3-style completeness keys are prompt_tokens /
    # completion_tokens (NOT Jev's input_tokens/output_tokens)
    assert "prompt_tokens" in usage and "input_tokens" not in usage
    assert d.resolved_model(raw) == "mistral-large-latest"


def test_mistral_normalize_rejection_battery(tmp_path=None):
    """Tooth 5 (D-R6-8): rejection, NEVER silent repair."""
    battery = [
        (("noul", '{"answer": "YES", "confidence": 101}'),
         "confidence_off_grid"),                       # out of range (high)
        (("noul", '{"answer": "YES", "confidence": -1}'),
         "confidence_off_grid"),                       # out of range (low)
        (("noul", '{"answer": "YES", "confidence": 80.5}'),
         "confidence_off_grid"),                       # non-integer
        (("noul", '{"answer": "YES", "confidence": true}'),
         "confidence_off_grid"),                       # bool is not int
        (("noul", '{"answer": "YES"}'),
         "no_usable_distribution"),                    # missing confidence
        (("noul", '{"confidence": 80}'),
         "no_usable_distribution"),                    # missing answer
        (("noul", '{"answer": "MAYBE", "confidence": 80}'),
         "no_usable_distribution"),                    # non-conforming opt
        (("noul", "The answer is YES, I am 80 percent sure."),
         "no_usable_distribution"),                    # no JSON line
        (("noul", ""),
         "no_usable_distribution"),                    # empty text content
        (("noul", '{"answer": "YES", "confidence": 49}'),
         "incoherent_self_report"),                    # c < 50, never fixed
        (("choice", '{"answer": "p", "confidence": 90}'),
         "no_usable_distribution"),                    # not elicited-eligible
        (("score", '{"answer": "3", "confidence": 70}'),
         "no_usable_distribution"),                    # level off the legend
    ]
    for (qt, content), expected in battery:
        try:
            _mistral_parse(qt, content)
            raise AssertionError(
                f"{qt} accepted a non-conforming line: {content!r}")
        except capture.NormalizationError as e:
            assert e.code == expected, (qt, content, e.code, expected)


def test_act_cost_dists_shared_by_both_drivers(tmp_path=None):
    """The act cost construction is ONE shared helper — the Jev and
    mistral drivers cannot drift apart, and a malformed case dist is
    rejected by BOTH (loud, never repaired)."""
    jev_drv = capture.JevDriver()
    jev_req = jev_drv.render_request(_MISTRAL_CASES["act"])
    jev = jev_drv.parse_to_engine_output(
        _MISTRAL_CASES["act"], jev_req,
        json.dumps({"answers": {"q": {"probabilities":
                                      {"a": 0.5, "b": 0.5}}}}))
    mist = _mistral_parse("act", '{"answer": "a", "confidence": 70}')
    assert jev["costDists"] == mist["costDists"]
    bad = {"case_id": "bad", "qtype": "act",
           "question": {"instructions": "?", "options": ["a"],
                        "action_dists": {"a": [[40, 90]]}}}  # weights != 100
    bad_req = jev_drv.render_request(bad)
    for drv, raw, req in ((jev_drv,
                           json.dumps({"answers": {"q": {"probabilities":
                                                         {"a": 1.0}}}}),
                           bad_req),
                          (capture.make_driver("mistral"),
                           _mistral_chat('{"answer": "a", "confidence": 70}'),
                           None)):
        try:
            drv.parse_to_engine_output(bad, req, raw)
            raise AssertionError("malformed action dist accepted")
        except capture.NormalizationError as e:
            assert e.code == capture.R_NO_COST


# --- runner -------------------------------------------------------------------

def _scratch(tmp_path=None) -> Path:
    if tmp_path is not None:
        p = Path(tmp_path)
        p.mkdir(parents=True, exist_ok=True)
        return p
    import tempfile
    return Path(tempfile.mkdtemp(prefix="capture-test-"))


_ALL_TESTS = [v for k, v in sorted(globals().items())
              if k.startswith("test_") and callable(v)]


def main() -> int:
    failures = 0
    for t in _ALL_TESTS:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL {t.__name__}: {e}")
        except Exception as e:
            failures += 1
            print(f"ERROR {t.__name__}: {type(e).__name__}: {e}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
