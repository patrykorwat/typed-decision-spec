#!/usr/bin/env python3
"""R3 eval-runner teeth (issue #55, parent #45; design D-R3-1/2/10/11/12).

Covers the runner slice of the 9-tooth test plan: renderer determinism and
the normative D-R3-2 mapping (tooth 4), gold-blindness (tooth 3),
idempotent resume (tooth 5), the `usage` additive record field (D-R3-12),
dataset-integrity refusal, split selection (dev not executed by default,
D-R3-10), and the act weighted-cost-dists flow through the driver + adapter
(the D-R3-6 exactCostNum basis; a point-cost collapse would FLIP the
selection on a real frozen case — discriminating, not tautological).

Local http.server stubs answer Jev-shaped requests deterministically.
The adapter is used READ-ONLY (no writes anywhere in this suite).

Integrated into the conformance runner (conformance/conformance.py).
Run standalone:  python3 conformance/eval_r3/test_eval_r3.py
"""

from __future__ import annotations

import json
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
_REPO_ROOT = _CONFORMANCE_DIR.parent
for _p in (str(_HERE), str(_CONFORMANCE_DIR), str(_CONFORMANCE_DIR / "capture")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adapter  # noqa: E402
import capture  # noqa: E402
import gen_schema  # noqa: E402
from run_eval import (  # noqa: E402
    DATASET_SPLITS, DEFAULT_SPLITS, deterministic_record_view, load_dataset,
    render_fixture_case, run_eval, select_units,
)

DATASET_DIR = _CONFORMANCE_DIR / "dataset"
SCHEMA_DOC = json.loads(
    (_CONFORMANCE_DIR / "capture" / "schema.json").read_text("utf-8"))


def validate_record(record: dict) -> list:
    return gen_schema.validate_against_def(record, "CaptureRecord",
                                           SCHEMA_DOC)


# --- stub server ----------------------------------------------------------------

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
        yield f"http://127.0.0.1:{srv.server_port}/v1/systemone", \
            _StubHandler.received
    finally:
        srv.shutdown()
        srv.server_close()


def _jev_answer(request_body: bytes, *, usage: bool, model: str) -> bytes:
    """A deterministic, valid Jev-shaped response for ANY rendered request:
    the first declared criterion gets 0.7, the rest split the remainder;
    noul answers 0.8 (YES-leaning). Gold-blind by construction — the stub
    never sees a gold label (it only reads the RENDERED request)."""
    req = json.loads(request_body)
    q = next(iter(req["questions"].values()))
    if q["type"] == "noul":
        answer = {"noul": 0.8}
    elif q["type"] == "score":
        answer = {"probabilities": {str(i): 0.5 for i in
                                    range(len(q["criteria"]))},
                  "confidence": 0.5}
    else:
        opts = list(q["criteria"].keys())
        probs = {o: 0.7 if i == 0 else 0.3 / (len(opts) - 1)
                 for i, o in enumerate(opts)}
        answer = {"probabilities": probs, "choice": opts[0]}
    resp = {"model": model, "answers": {next(iter(req["questions"])): answer}}
    if usage:
        resp["usage"] = {"prompt_tokens": 42, "completion_tokens": 0}
    return json.dumps(resp).encode("utf-8")


def _stub_script(n: int, *, usage: bool = True, model: str = "jev-1.14.0"):
    return [_make_ok_entry(usage=usage, model=model) for _ in range(n)]


def _make_ok_entry(*, usage: bool, model: str):
    def entry(handler, body):
        payload = _jev_answer(body, usage=usage, model=model)
        handler.send_response(200)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(payload)))
        handler.end_headers()
        handler.wfile.write(payload)
    return entry


def _run_manifest(base_url: str) -> dict:
    return capture.build_manifest(
        provider="stub", model="stub-1", revision="stub-1.0",
        api_version="v1", base_url=base_url,
        decoding={"temperature": 0, "seed": None, "top_p": 1},
        nondeterminism="declared deterministic (temperature 0); headline "
                       "N=1 per case (D-R3-11)",
        retry_policy={"retryable_status_codes": [429, 500],
                      "max_retries": 2, "backoff_s": 0},
        calibration_version="calib-test", dataset_hash=None,
        input_fixture_hash="h", tier="bring-up",
        capture_git_sha="0" * 40, capture_git_dirty=False)


# --- tiny synthetic dataset (temp copy of a few real frozen cases) ---------------

def _make_tmp_dataset(tmp: Path, n_per_type: int = 1) -> dict:
    """A valid frozen-shaped mini dataset: copies n real cases per type
    (act/tool/noul) + their noul source files, with file_sha256 re-pinned.
    Golds are COPIES of the real ones (they are never read by the runner)."""
    manifest, cases = load_dataset(DATASET_DIR)
    out = tmp / "dataset"
    (out / "cases" / "act").mkdir(parents=True)
    (out / "cases" / "tool").mkdir(parents=True)
    (out / "cases" / "noul").mkdir(parents=True)
    (out / "sources").mkdir(parents=True)
    new_cases = []
    per = {"act": 0, "tool": 0, "noul": 0}
    for cid in sorted(cases):
        c = cases.pop(cid)
        if per.get(c["qtype"], 0) >= n_per_type:
            cases[cid] = c
            continue
        per[c["qtype"]] = per.get(c["qtype"], 0) + 1
        rel = Path(c["_path"]).relative_to(DATASET_DIR)
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(c["_path"], out / rel)
        c2 = json.loads((out / rel).read_text("utf-8"))
        c2["_path"] = str(out / rel)
        cases[cid] = c2
        new_cases.append(c2)
        if c["qtype"] == "noul":
            shutil.copy(DATASET_DIR / c["excerpt_path"],
                        out / c["excerpt_path"])
    # noul source copies may serve several cases — copy every referenced one
    for c2 in new_cases:
        if c2["qtype"] == "noul":
            src = DATASET_DIR / c2["excerpt_path"]
            dst = out / c2["excerpt_path"]
            if not dst.exists():
                shutil.copy(src, dst)
    entries = []
    for c2 in new_cases:
        rel = Path(c2["_path"]).relative_to(out)
        entries.append({"case_id": c2["case_id"], "qtype": c2["qtype"],
                        "file_sha256": capture.sha256_hex(
                            Path(c2["_path"]).read_bytes())})
    (out / "manifest.json").write_text(json.dumps({
        "schema_version": "1.0.0", "created": "2026-12-03",
        "freeze_state": "frozen",
        "dataset_sha256": manifest["dataset_sha256"],
        "cases": entries}), encoding="utf-8")
    return out


def _read_records(run_dir: Path) -> list[dict]:
    return [json.loads(line) for line in
            (run_dir / "records.jsonl").read_text("utf-8").splitlines()
            if line.strip()]


def _run_stub(fixtures: list[dict], run_dir: Path, *, usage: bool = True,
              n: int | None = None) -> dict:
    n = n if n is not None else len(fixtures)
    with stub_server(_stub_script(n, usage=usage)) as (url, _received):
        return run_eval(fixtures, _run_manifest(url), capture.JevDriver(),
                        run_dir, base_url=url, api_key="test-key")


# --- teeth ----------------------------------------------------------------------

def test_eval_renderer_mapping_and_determinism():
    """Tooth 4 + the normative D-R3-2 table, on the REAL frozen dataset."""
    _, cases = load_dataset(DATASET_DIR)
    driver = capture.JevDriver()
    for t in ("act", "tool", "noul"):
        c = next(c for c in cases.values() if c["qtype"] == t)
        fx = render_fixture_case(c)
        body = driver.render_request(fx)
        q = next(iter(body["questions"].values()))
        if t == "act":
            # authored prose VERBATIM; vocabulary STRUCTURAL (action names)
            assert q["instructions"] == c["prompt"], "act prompt not verbatim"
            assert list(q["criteria"].keys()) == \
                [a["name"] for a in c["actions"]]
        elif t == "tool":
            assert q["instructions"] == c["prompt"], "tool prompt not verbatim"
            assert list(q["criteria"].keys()) == list(c["vocabulary"])
        else:
            excerpt = (DATASET_DIR / c["excerpt_path"]).read_text("utf-8")
            assert q["instructions"] == excerpt + "\n\n" + c["question"]
        # determinism: re-render identical hash; tampered STRUCTURE changes it
        h1 = capture.canonical_body_hash(body)
        h2 = capture.canonical_body_hash(driver.render_request(
            render_fixture_case(c)))
        assert h1 == h2, "re-render drifted (renderer not deterministic)"
        c2 = json.loads(json.dumps({k: v for k, v in c.items()
                                    if k != "_path"}))
        if t == "act":
            c2["actions"][0]["name"] = c2["actions"][0]["name"] + "_x"
        elif t == "tool":
            c2["vocabulary"] = list(c2["vocabulary"])
            c2["vocabulary"][0] = c2["vocabulary"][0] + "_x"
        else:
            c2["question"] = c2["question"] + " tampered"
        # the tampered copy renders through the same function (path-less)
        from run_eval import render_fixture_case as rfx
        c_t = dict(c2)
        if t != "act":
            c_t["actions"] = None
        c3 = {**c, **c2}
        c3["_path"] = c["_path"]
        fx3 = rfx(c3)
        h3 = capture.canonical_body_hash(driver.render_request(fx3))
        assert h3 != h1, "tampered structural field did NOT change the hash"


def test_eval_gold_blindness():
    """Tooth 3: mutated golds -> byte-identical deterministic record views;
    no gold value ever reaches a record."""
    tmp = Path(__import__("tempfile").mkdtemp(dir="/opt/data/cache/scratch"))
    try:
        ds = _make_tmp_dataset(tmp)
        _, cases = load_dataset(ds)
        units = select_units(cases, ["calibration", "test"])
        fixtures = [render_fixture_case(c) for c in units]
        s1 = _run_stub(fixtures, tmp / "run1")
        # mutate EVERY gold-bearing key on disk, then re-pin the mini
        # manifest's file hashes (the integrity gate is NOT the tooth here —
        # record content under mutated golds is)
        for p in (ds / "cases").rglob("*.json"):
            c = json.loads(p.read_text("utf-8"))
            for k in ("gold", "gold_action", "gold_tool"):
                if k in c:
                    c[k] = "MUTATED"
            p.write_text(json.dumps(c, indent=1), encoding="utf-8")
        m2 = json.loads((ds / "manifest.json").read_text("utf-8"))
        for e in m2["cases"]:
            p = ds / "cases" / e["qtype"] / f"{e['case_id']}.json"
            e["file_sha256"] = capture.sha256_hex(p.read_bytes())
        (ds / "manifest.json").write_text(json.dumps(m2), encoding="utf-8")
        _, cases2 = load_dataset(ds)
        fixtures2 = [render_fixture_case(c) for c in
                     select_units(cases2, ["calibration", "test"])]
        s2 = _run_stub(fixtures2, tmp / "run2")
        assert s1["records"] == s2["records"]
        r1 = _read_records(tmp / "run1")
        r2 = _read_records(tmp / "run2")
        assert len(r1) == len(r2) == len(units)
        for a, b in zip(r1, r2):
            va, vb = deterministic_record_view(a), deterministic_record_view(b)
            # the two runs are two SEPARATE stub servers: the ephemeral port
            # in the engine block is run-level, not case-dependent
            va["engine"].pop("base_url"); vb["engine"].pop("base_url")
            assert va == vb, (
                f"records diverged under mutated golds: {a['case_id']}")
            blob = json.dumps(a)
            assert "MUTATED" not in blob and '"gold' not in blob
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_eval_idempotent_resume():
    """Tooth 5: a re-run over an existing run dir appends nothing."""
    tmp = Path(__import__("tempfile").mkdtemp(dir="/opt/data/cache/scratch"))
    try:
        ds = _make_tmp_dataset(tmp)
        _, cases = load_dataset(ds)
        units = select_units(cases, ["calibration", "test"])
        fixtures = [render_fixture_case(c) for c in units]
        run_dir = tmp / "run"
        _run_stub(fixtures, run_dir)
        before = (run_dir / "records.jsonl").read_bytes()
        _run_stub(fixtures, run_dir)  # script entries would 500 if consumed
        after = (run_dir / "records.jsonl").read_bytes()
        assert before == after, "re-run appended (resume not idempotent)"
        assert len(_read_records(run_dir)) == len(units)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_eval_usage_recorded_and_schema_valid():
    """D-R3-12: `usage` stored VERBATIM as an additive record field;
    records (with and without usage) validate against the capture schema."""
    tmp = Path(__import__("tempfile").mkdtemp(dir="/opt/data/cache/scratch"))
    try:
        ds = _make_tmp_dataset(tmp)
        _, cases = load_dataset(ds)
        units = select_units(cases, ["calibration", "test"])
        fixtures = [render_fixture_case(c) for c in units]
        run_dir = tmp / "run"
        _run_stub(fixtures, run_dir, usage=True)
        records = _read_records(run_dir)
        assert len(records) == len(units)
        for r in records:
            assert r["usage"] == {"prompt_tokens": 42,
                                  "completion_tokens": 0}, r["usage"]
            assert validate_record(r) == [], \
                f"record+usage fails schema: {validate_record(r)}"
        # without a usage block: null, and the proxy decision is data
        run_dir2 = tmp / "run2"
        _run_stub(fixtures, run_dir2, usage=False)
        for r in _read_records(run_dir2):
            assert r["usage"] is None
            assert validate_record(r) == []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_eval_act_weighted_dists_flow():
    """D-R3-6 basis on a REAL frozen case (act-r011): weighted cost dists
    travel through the driver into the adapter; exactCostNum is computed on
    the WEIGHTED dist (a point-cost collapse would give a different, all-tie
    result and FLIP the selection away from the adapter's output)."""
    _, cases = load_dataset(DATASET_DIR)
    c = cases["act-r011"]
    fx = render_fixture_case(c)
    driver = capture.JevDriver()
    body = driver.render_request(fx)
    names = fx["question"]["options"]
    raw = json.dumps({
        "model": "jev-1.14.0",
        "answers": {c["case_id"]: {
            "probabilities": {n: 0.4 if i < 2 else 0.2
                              for i, n in enumerate(names)},
            "choice": names[0]}}})
    eo = driver.parse_to_engine_output(fx, body, raw)
    # the dists are the case's OWN weighted distributions, verbatim
    for i, a in enumerate(c["actions"]):
        assert eo["costDists"][i] == \
            [[e["cost"], e["weight"]] for e in a["dist"]]
    resp = adapter.build("act", eo)
    exact = [sum(v * w for v, w in d) for d in eo["costDists"]]
    assert tuple(resp.exactCostNums) == tuple(exact)
    assert resp.selected == names[exact.index(min(exact))]
    # the discriminating tooth: point-cost collapse would differ
    point = [d[0][0] for d in eo["costDists"]]
    assert exact != point or resp.selected != names[0], (
        "case no longer discriminates weighted vs point-cost selection")
    # and the honest gate decides on the SELECTED ACTION exactly at the
    # response's own confidence, and defers one point above it
    dec = adapter.decide_act({"tau": resp.confidence, "loopIdx": 0}, resp)
    assert dec == resp.selected, "the gate payload must be the selected action"
    dec_above = adapter.decide_act(
        {"tau": min(100, resp.confidence + 1), "loopIdx": 0}, resp)
    assert dec_above is None, "above the confidence the gate must defer"


def test_eval_dataset_integrity_refusal():
    """A drifted case file / non-frozen manifest refuses to load."""
    import tempfile
    tmp = Path(tempfile.mkdtemp(dir="/opt/data/cache/scratch"))
    try:
        ds = _make_tmp_dataset(tmp)
        _, cases = load_dataset(ds)  # clean copy loads
        # tamper one case file's BYTES (same JSON, different formatting)
        victim = sorted((ds / "cases").rglob("*.json"))[0]
        obj = json.loads(victim.read_text("utf-8"))
        victim.write_text(json.dumps(obj, indent=3), encoding="utf-8")
        try:
            load_dataset(ds)
            raise AssertionError("drifted case file was NOT refused")
        except ValueError as e:
            assert "drift" in str(e)
        # non-frozen manifest
        (ds / "manifest.json").write_text(json.dumps({
            "schema_version": "1.0.0", "freeze_state": "draft",
            "dataset_sha256": "x", "cases": []}), encoding="utf-8")
        try:
            load_dataset(ds)
            raise AssertionError("non-frozen manifest was NOT refused")
        except ValueError as e:
            assert "not frozen" in str(e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_eval_split_selection():
    """D-R3-10: default splits are calib+test (600 units on the frozen
    dataset); dev is excluded; the FULL pinned volumes hold; unknown
    splits refuse."""
    _, cases = load_dataset(DATASET_DIR)
    units = select_units(cases, list(DEFAULT_SPLITS))
    assert len(units) == 600
    from collections import Counter
    counts = Counter((u["qtype"], u["split"]) for u in units)
    assert counts == {("act", "calibration"): 60, ("act", "test"): 100,
                      ("tool", "calibration"): 60, ("tool", "test"): 100,
                      ("noul", "calibration"): 80, ("noul", "test"): 200}
    assert all(u["split"] != "dev" for u in units)
    assert len(select_units(cases, ["dev"])) == 50
    assert DATASET_SPLITS == ("dev", "calibration", "test")
    try:
        select_units(cases, ["bogus"])
        raise AssertionError("unknown split was NOT refused")
    except ValueError as e:
        assert "unknown splits" in str(e)


_ALL_TESTS = [v for k, v in sorted(globals().items())
               if k.startswith("test_") and callable(v)]

if __name__ == "__main__":
    failures = 0
    for t in _ALL_TESTS:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL {t.__name__}: {e}")
    sys.exit(1 if failures else 0)
