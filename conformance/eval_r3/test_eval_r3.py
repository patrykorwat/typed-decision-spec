#!/usr/bin/env python3
"""R3 eval-runner teeth (issue #55, parent #45; design D-R3-1..D-R3-12).

Covers the runner slice of the 9-tooth test plan: renderer determinism and
the normative D-R3-2 mapping (tooth 4), gold-blindness (tooth 3),
idempotent resume (tooth 5), the `usage` additive record field (D-R3-12),
dataset-integrity refusal, split selection (dev not executed by default,
D-R3-10), and the act weighted-cost-dists flow through the driver + adapter
(the D-R3-6 exactCostNum basis; a point-cost collapse would FLIP the
selection on a real frozen case — discriminating, not tautological).
Plus the METRICS slice (teeth 1, 2, 7, 8, 9): known-answer fixtures over
hand-computed ECE/Brier/NLL/regret/error/MAE formulas, the
decided/abstained/invalid taxonomy reconciliation, the never-mixed
token-vs-byte-proxy cost axis, the 30-decided-unit headline floor, and the
adapter-call-site assertions (independent recomputation, loud refusals).

Local http.server stubs answer Jev-shaped requests deterministically.
The adapter is used READ-ONLY (no writes anywhere in this suite).

Integrated into the conformance runner (conformance/conformance.py).
Run standalone:  python3 conformance/eval_r3/test_eval_r3.py
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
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
import build_report  # noqa: E402
import capture  # noqa: E402
import gen_schema  # noqa: E402
import metrics  # noqa: E402
from run_eval import (  # noqa: E402
    DATASET_SPLITS, DEFAULT_SPLITS, build_run_manifest,
    deterministic_record_view, load_dataset,
    render_fixture_case, run_eval, select_units,
)
from types import SimpleNamespace  # noqa: E402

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
        resp["usage"] = {"input_tokens": 42, "output_tokens": 0}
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
    tmp = Path(tempfile.mkdtemp(prefix="tds-eval-r3-"))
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
    tmp = Path(tempfile.mkdtemp(prefix="tds-eval-r3-"))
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
    tmp = Path(tempfile.mkdtemp(prefix="tds-eval-r3-"))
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
            assert r["usage"] == {"input_tokens": 42,
                                  "output_tokens": 0}, r["usage"]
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
    tmp = Path(tempfile.mkdtemp(prefix="tds-eval-r3-"))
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


# --- metrics teeth (tooth plan §7: 1, 2, 7, 8, 9) --------------------------------

def _mk_rec(cid, qtype, normalized, *, outcome="ok", usage=None,
            latency=100, retries=0):
    return {"case_id": cid, "sub_index": 0, "repeat_index": 0,
            "qtype": qtype, "outcome": outcome, "latency_ms": latency,
            "retry_count": retries, "usage": usage, "request_bytes": 500,
            "normalized": normalized}


def _mk_case(cid, qtype, split, **extra):
    c = {"case_id": cid, "qtype": qtype, "split": split, "prompt": "p"}
    c.update(extra)
    return c


def test_metrics_known_answer_fixtures():
    """Tooth 1: hand-computed metrics on synthetic records, one case per
    formula where a naive implementation differs (exact integer ECE/Brier,
    NLL zero-policy, act regret structural zero, tool classes, score
    MAE/bias/RMSE, multi per-label Brier)."""
    import math
    recs, cases = [], {}

    # noul: decided-correct, decided-WRONG, abstained (conf 60 < tau),
    # invalid (timeout) — taxonomy + ECE/NLL/Brier in one table
    for cid, probs, argmax, gold, outcome in [
            ("noul-a", [80, 20], 0, "YES", "ok"),
            ("noul-b", [80, 20], 0, "NO", "ok"),
            ("noul-c", [60, 40], 0, "YES", "ok"),
            ("noul-d", None, None, "YES", "timeout")]:
        recs.append(_mk_rec(
            cid, "noul", None if outcome != "ok" else
            {"declared": ["YES", "NO"], "probs": probs, "argmax": argmax,
             "conf": max(probs), "loopIdx": 0}, outcome=outcome))
        cases[cid] = _mk_case(cid, "noul", "test", gold=gold)
    m = metrics.compute_metrics(recs, cases)
    g = m["by_type_split"]["noul|test"]
    assert g["counts"] == {"n": 4, "decided": 2, "abstained": 1, "invalid": 1,
                           "no_declared_distribution": 0}
    sm = g["metrics"]
    assert sm["accuracy"] == {"num": 1, "den": 2, "value": 0.5}
    # ECE noul5: both decided units conf 80 -> bin 3; |1-160| = 159/2
    assert (sm["ece"]["exact"]["num"], sm["ece"]["exact"]["den"]) == (159, 2)
    assert sm["ece"]["bins"][3]["n"] == 2 and sm["ece"]["bins"][3]["correct"] == 1
    # final edge INCLUSIVE: conf 100 lands in the last bin, not out of range
    assert metrics._percent_bin(100, "noul5") == 4
    # Brier: 800 (gold idx0) + 12800 (gold idx1 on (80,20)) = 13600 / 20000
    assert (sm["brier"]["exact"]["num"], sm["brier"]["exact"]["den"]) == \
        (13600, 20000)
    # NLL: p(gold) = .8 and .2 -> -log(.8)-log(.2); no clamps, no zero count
    assert sm["nll"]["zero_gold_on_probs"] == 0
    assert abs(sm["nll"]["sum_nll"] - (-(math.log(.8) + math.log(.2)))) < 1e-9
    # zero-on-gold is COUNTED and EXCLUDED from the mean (D-R3-4, no clamp)
    n0 = metrics._nll([[0, 100], [80, 20]], [0, 0])
    assert n0["zero_gold_on_probs"] == 1 and n0["n"] == 1
    assert abs(n0["sum_nll"] - (-math.log(.8))) < 1e-9

    # act: honest adapter output -> regret STRUCTURALLY zero (sel_min
    # invariant); a tie-break violation is refused loudly
    dists = [[(40, 24), (10, 76)], [(40, 1), (10, 99)]]  # exacts 1720/1030
    exact = [sum(v * w for v, w in d) for d in dists]
    recs2 = [_mk_rec("act-a", "act", {
        "actions": ["deploy", "rollback"], "costDists": dists,
        "exactCostNums": exact, "selected": "rollback",
        "confidence": 90, "confidenceLoopIdx": 0}, usage={"input_tokens": 42})]
    cases2 = {"act-a": _mk_case(
        "act-a", "act", "test", gold_action="deploy",
        actions=[{"name": n, "dist": [{"cost": v, "weight": w}
                                       for v, w in d]}
                 for n, d in zip(["deploy", "rollback"], dists)])}
    o = metrics.observe_unit(recs2[0], cases2["act-a"])
    assert o["cls"] == "decided" and o["regret_num"] == 0
    tie = dict(recs2[0])
    tie["normalized"] = {**recs2[0]["normalized"], "selected": "rollback",
                         "exactCostNums": [4000, 4000],
                         "costDists": [[(40, 100)], [(40, 100)]]}
    cases2["act-a"]["actions"] = [
        {"name": "deploy", "dist": [{"cost": 40, "weight": 100}]},
        {"name": "rollback", "dist": [{"cost": 40, "weight": 100}]}]
    try:
        metrics.observe_unit(tie, cases2["act-a"])
        raise AssertionError("tie-break violation NOT refused")
    except ValueError as e:
        assert "first-declared" in str(e)
    # and the exactCostNums-vs-case drift is refused too (tooth 9 basis)
    drift = dict(recs2[0])
    drift["normalized"] = {**recs2[0]["normalized"],
                           "exactCostNums": [1720, 999]}
    try:
        metrics.observe_unit(drift, cases2["act-a"])
        raise AssertionError("exactCostNums drift NOT refused")
    except ValueError as e:
        assert "recomputed" in str(e)

    # tool: correct + wrong_step classes (unlisted is adapter-defensive)
    recs3, cases3 = [], {}
    for cid, sel, gold in [("tool-a", "a", "a"), ("tool-b", "b", "a")]:
        recs3.append(_mk_rec(cid, "tool", {
            "tools": ["a", "b"], "selected": sel, "confidence": 90,
            "confidenceLoopIdx": 0}))
        cases3[cid] = _mk_case(cid, "tool", "test", gold_tool=gold,
                               vocabulary=["a", "b"])
    g3 = metrics.compute_metrics(recs3, cases3)["by_type_split"]["tool|test"]
    nse = g3["metrics"]["next_step_error"]
    assert (nse["correct"], nse["wrong_step"], nse["unlisted"]) == (1, 1, 0)
    assert nse["error_rate"] == {"num": 1, "den": 2, "value": 0.5}

    # score: MAE/bias/RMSE with the denominator traveling (values 50/30 vs
    # golds 50/70: errors 0 and -40)
    recs4, cases4 = [], {}
    for cid, v, gold in [("score-a", 50, 50), ("score-b", 30, 70)]:
        recs4.append(_mk_rec(cid, "score", {
            "value": v, "confidence": 90, "confidenceLoopIdx": 0,
            "exact_num": v}))
        cases4[cid] = _mk_case(cid, "score", "test", gold_value=gold)
    m4 = metrics.compute_metrics(recs4, cases4)
    sm4 = m4["by_type_split"]["score|test"]["metrics"]
    assert sm4["mae"] == {"num": 40, "den": 2, "value": 20.0}
    assert sm4["bias"]["num"] == -40
    assert abs(sm4["rmse"] - math.sqrt(800)) < 1e-9
    # score responses declare NO distribution but stay DECIDED (D-R3-9)
    assert m4["totals"]["no_declared_distribution"] == 2

    # multi (fixture-only): per-label Brier exact + per-label recall
    recs5, cases5 = [], {}
    for cid, probs, am, gold in [("multi-a", [80, 20], 0, "YES"),
                                  ("multi-b", [60, 40], 1, "YES")]:
        recs5.append(_mk_rec(cid, "multi", {
            "labels": ["cost"], "decisions": [
                {"declared": ["YES", "NO"], "probs": probs, "argmax": am,
                 "conf": max(probs)}]}))
        cases5[cid] = _mk_case(cid, "multi", "test", gold_labels=[gold],
                               labels=["cost"])
    g5 = metrics.compute_metrics(recs5, cases5)["by_type_split"]["multi|test"]
    assert g5["metrics"]["per_label"]["cost"]["n"] == 2
    assert g5["metrics"]["per_label"]["cost"]["correct"] == 1
    # Brier per label: 800 + 3200 = 4000 / 20000
    br = g5["metrics"]["per_label_brier"]["cost"]
    assert (br["exact"]["num"], br["exact"]["den"]) == (4000, 20000)


def test_metrics_taxonomy_reconciles():
    """Tooth 2: decided + abstained + invalid = n for every group and the
    totals; no unit is counted in two classes (each cls bucket is
    disjoint by construction and the sum is asserted)."""
    recs, cases = [], {}
    plan = [("ok", 80, "YES"), ("ok", 80, "NO"), ("ok", 60, "YES"),
            ("timeout", None, "YES"), ("api_error", None, "NO"),
            ("ok", 75, "YES")]  # conf == tau -> decided (gate is tau <= conf)
    for i, (outcome, conf, gold) in enumerate(plan):
        cid = f"noul-r{i}"
        norm = None if outcome != "ok" else {
            "declared": ["YES", "NO"], "probs": [conf, 100 - conf],
            "argmax": 0, "conf": conf, "loopIdx": 0}
        recs.append(_mk_rec(cid, "noul", norm, outcome=outcome))
        cases[cid] = _mk_case(cid, "noul", "calibration", gold=gold)
    m = metrics.compute_metrics(recs, cases)
    t = m["totals"]
    assert t["decided"] + t["abstained"] + t["invalid"] == t["n"] == 6
    assert (t["decided"], t["abstained"], t["invalid"]) == (3, 1, 2)
    for key, g in m["by_type_split"].items():
        c = g["counts"]
        assert c["decided"] + c["abstained"] + c["invalid"] == c["n"], key
    # conf == tau is DECIDED: the gate's own rule is tau <= conf
    units = [metrics.observe_unit(r, cases[r["case_id"]]) for r in recs]
    assert [u["cls"] for u in units] == ["decided", "decided", "abstained",
                                         "invalid", "invalid", "decided"]


def test_metrics_proxy_mixing_refusal():
    """Tooth 7: ANY usage-null record in a group flips the cost axis to the
    deterministic byte-proxy, loudly labeled — a token-based headline is
    never printed over a mixed group (D-R3-12: never silently mixed)."""
    full = [_mk_rec(f"t{i}", "tool", {"tools": ["a"], "selected": "a",
                                      "confidence": 90,
                                      "confidenceLoopIdx": 0},
                    usage={"input_tokens": 10}) for i in range(3)]
    c_axis = metrics.cost_axis(full)
    assert c_axis["mode"] == "tokens"
    assert c_axis["total_input_tokens"] == 30
    # one usage-null -> proxy over request_bytes, with the counts beside it
    mixed = [dict(full[0]), dict(full[1]),
             _mk_rec("tX", "tool", {"tools": ["a"], "selected": "a",
                                    "confidence": 90, "confidenceLoopIdx": 0},
                     usage=None)]
    p_axis = metrics.cost_axis(mixed)
    assert p_axis["mode"] == "proxy_bytes"
    assert p_axis["total_request_bytes"] == 1500
    assert (p_axis["usage_complete"], p_axis["usage_null"]) == (2, 1)
    assert "NEVER mixed" in p_axis["note"]
    # and the group-level metrics carry that mode through (no token number
    # is emitted for a mixed group)
    cases = {r["case_id"]: _mk_case(r["case_id"], "tool", "test",
                                    gold_tool="a", vocabulary=["a"])
             for r in mixed}
    g = metrics.compute_metrics(mixed, cases)["by_type_split"]["tool|test"]
    assert g["shared"]["cost"]["mode"] == "proxy_bytes"


def test_metrics_headline_floor():
    """Tooth 8: a headline metric below the PINNED 30-decided floor per
    (type x split) refuses loudly; exactly 30 passes."""
    try:
        metrics.check_headline_floor(29, "noul|test")
        raise AssertionError("29 decided units passed the headline floor")
    except ValueError as e:
        assert "30" in str(e) and "noul|test" in str(e)
    metrics.check_headline_floor(30, "noul|test")  # boundary passes
    assert metrics.HEADLINE_FLOOR == 30  # pinned (D-R3-16)


def test_metrics_adapter_call_site():
    """Tooth 9: decided payloads are asserted against an INDEPENDENT
    recomputation at the operating point — the gate call site is the REAL
    adapter code (adapter.decide*), and structural surprises refuse."""
    # the gate call site is the adapter's own decide (not a re-implementation)
    resp = {"declared": ["YES", "NO"], "probs": [80, 20], "argmax": 0,
            "conf": 80, "loopIdx": 0}
    calib = {"qtype": "noul", "loopIdx": 0, "tau": metrics.PINNED_TAU}
    # both call sites return the adapter's own payload (the argmax marker)
    assert metrics.gate_payload("noul", resp) == adapter.decide(
        calib, adapter.bind("noul", adapter.NoulResponse(
            declared=("YES", "NO"), probs=(80, 20), argmax=0, conf=80,
            loopIdx=0)))
    # one point below the confidence the gate defers — the operating point
    # genuinely discriminates (not a vacuous always-decide call site)
    below = dict(resp, conf=74, probs=[74, 26])
    assert metrics.gate_payload("noul", below) is None
    # gold outside the declared options refuses (mutated corpus would
    # otherwise silently corrupt correctness)
    rec = _mk_rec("noul-z", "noul", resp)
    case = _mk_case("noul-z", "noul", "test", gold="MAYBE")
    try:
        metrics.observe_unit(rec, case)
        raise AssertionError("gold outside declared options NOT refused")
    except ValueError as e:
        assert "not in the declared" in str(e)
    # record/case qtype mismatch refuses (the join is by id, types must agree)
    case2 = _mk_case("noul-z", "act", "test", gold_action="YES")
    try:
        metrics.observe_unit(rec, case2)
        raise AssertionError("qtype mismatch NOT refused")
    except ValueError as e:
        assert "qtype" in str(e)


# --- report teeth (tooth 6 + the D-R3-10/14/16 report discipline) ----------------

def _noul_norm(conf: int) -> dict:
    return {"declared": ["YES", "NO"], "probs": [conf, 100 - conf],
            "argmax": 0, "conf": conf, "loopIdx": 0}


def _mk_run_dir(tmp: Path, name: str, records: list[dict], *,
                splits=("calibration", "test", "dev"), repeats=1) -> Path:
    """A minimal R3-shaped run dir (run_manifest.json + records.jsonl) for
    the report teeth; the canonical path cross-checks the real dataset."""
    run_dir = tmp / name
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "run_tier": "R3",
        "engine": {"provider": "stub", "model": "stub-1",
                   "revision": "stub-1.0", "api_version": "v1",
                   "base_url": "http://stub/",
                   "decoding": {"temperature": 0, "seed": None, "top_p": 1},
                   "nondeterminism": "declared deterministic (temperature 0)",
                   "retry_policy": {"max_retries": 2, "backoff_s": 0},
                   "calibration_version": "calib-test"},
        "dataset_sha256": "f" * 64,
        "splits": list(splits), "repeats": repeats,
        "units": [{"case_id": r["case_id"], "qtype": r["qtype"]}
                  for r in records],
        "unit_count": len(records),
    }
    (run_dir / "run_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    (run_dir / "records.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return run_dir


def _report_fixture(tmp: Path):
    """93-unit noul fixture: every (type x split) group at/above the 30
    decided floor (boundary groups included); covers decided/abstained/
    invalid, BOTH cost modes (tokens with usage, byte-proxy without) and
    all three split roles (test headline, calibration, dev diagnostics)."""
    recs, made = [], []

    def add(cid, split, outcome, conf, *, usage):
        norm = _noul_norm(conf) if outcome == "ok" else None
        recs.append(_mk_rec(cid, "noul", norm, outcome=outcome, usage=usage))
        made.append(_mk_case(cid, "noul", split, gold="YES"))
    for i in range(30):  # test: decided, tokens cost axis
        add(f"r3t-{i}", "test", "ok", 80, usage={"input_tokens": 10})
    add("r3t-ab1", "test", "ok", 60, usage={"input_tokens": 10})
    add("r3t-inv1", "test", "timeout", 0, usage=None)
    for i in range(30):  # calibration: labeled, not evidence
        add(f"r3c-{i}", "calibration", "ok", 80, usage={"input_tokens": 10})
    add("r3c-ab1", "calibration", "ok", 60, usage={"input_tokens": 10})
    for i in range(30):  # dev: development-only diagnostics, NO usage -> proxy
        add(f"r3d-{i}", "dev", "ok", 80, usage=None)
    return _mk_run_dir(tmp, "run_fix", recs), {c["case_id"]: c for c in made}


def test_report_regeneration_byte_identical():
    """Tooth 6: build_report over a fixture run reproduces both files
    byte-identically across two writes and via check_report; the split
    roles are labeled per D-R3-10, both cost modes render (never mixed),
    and the known-answer ECE value appears with its denominator."""
    with tempfile.TemporaryDirectory(prefix="tds-eval-r3-report-") as td:
        tmp = Path(td)
        run_dir, cases = _report_fixture(tmp)
        out1, out2 = tmp / "rep1", tmp / "rep2"
        build_report.build_report(run_dir, "2026-12-03", cases=cases,
                                  out_dir=out1)
        build_report.build_report(run_dir, "2026-12-03", cases=cases,
                                  out_dir=out2)
        for name in ("report.md", "summary.json"):
            got = (out1 / name).read_bytes()
            assert got == (out2 / name).read_bytes(), f"{name} not byte-stable"
        assert build_report.check_report(run_dir, "2026-12-03", out1,
                                         cases=cases) == []
        md = (out1 / "report.md").read_text("utf-8")
        assert "Held-out (test) — headline" in md       # D-R3-10 headline
        assert "Calibration — tuning inputs, not evidence" in md
        assert "Development-only diagnostics" in md
        assert "mode=tokens" in md and "mode=proxy_bytes" in md
        # known answer: noul|test ECE = |30 correct - 30*80| / 30 = 79
        assert "2370/30 = 79.0000" in md, "known-answer ECE missing"
        # totals: 93 units -> 90 decided + 2 abstained + 1 invalid
        assert "n=93 decided=90 abstained=2 invalid=1" in md
        # determinism statements (tooth 6): CLI-pinned date in the report,
        # the full provenance note in summary.json
        assert "no clock in metric code paths" in md
        sj = (out1 / "summary.json").read_text("utf-8")
        assert "no clock, no RNG, no git SHA" in sj


def test_report_refusals_and_drift():
    """The report layer refuses loudly: sub-floor group (tooth 8), partial
    run (D-R3-16), unplanned unit, unknown split role, missing run_date
    (no clock in metric paths); and check_report catches a mutated
    committed report byte-for-byte."""
    with tempfile.TemporaryDirectory(prefix="tds-eval-r3-report-") as td:
        tmp = Path(td)
        run_dir, cases = _report_fixture(tmp)
        # floor: gut the calibration group to a single decided unit
        thin = [_mk_rec("r3t-a", "noul", _noul_norm(80),
                        usage={"input_tokens": 10}),
                _mk_rec("r3c-x", "noul", _noul_norm(80),
                        usage={"input_tokens": 10})]
        thin_dir = _mk_run_dir(tmp, "run_thin", thin,
                               splits=("calibration", "test"))
        thin_cases = {"r3t-a": _mk_case("r3t-a", "noul", "test", gold="YES"),
                      "r3c-x": _mk_case("r3c-x", "noul", "calibration",
                                        gold="YES")}
        try:
            build_report.build_summary(thin_dir, "2026-12-03",
                                       cases=thin_cases)
            raise AssertionError("sub-floor group did not refuse")
        except ValueError as e:
            assert "noul|calibration" in str(e) and "30" in str(e)
        # partial run: drop the last record while the manifest still plans
        # it -> completeness refusal (D-R3-16: never quiet-partial)
        run_dir2, cases2 = _report_fixture(tmp)  # fresh full fixture
        part_dir = tmp / "run_part"
        part_dir.mkdir()
        shutil.copy(run_dir2 / "run_manifest.json",
                    part_dir / "run_manifest.json")
        lines = (run_dir2 / "records.jsonl").read_text("utf-8").splitlines()
        (part_dir / "records.jsonl").write_text(
            "\n".join(lines[:-1]) + "\n", encoding="utf-8")
        try:
            build_report.build_summary(part_dir, "2026-12-03", cases=cases)
            raise AssertionError("partial run did not refuse")
        except ValueError as e:
            assert "run incomplete" in str(e)
        # unknown split refuses (the report does not guess roles)
        bad_dir = _mk_run_dir(
            tmp, "run_bad",
            [_mk_rec("r3t-a", "noul", _noul_norm(80),
                     usage={"input_tokens": 10})],
            splits=("smoke",))
        try:
            build_report.build_summary(bad_dir, "2026-12-03",
                                       cases={"r3t-a": _mk_case(
                                           "r3t-a", "noul", "smoke",
                                           gold="YES")})
            raise AssertionError("unknown split did not refuse")
        except ValueError as e:
            assert "smoke" in str(e)
        # missing run_date refuses (no clock in metric paths, tooth 6)
        try:
            build_report.build_summary(run_dir, "", cases=cases)
            raise AssertionError("empty run_date did not refuse")
        except ValueError as e:
            assert "run_date" in str(e)
        # drift: mutate the committed report -> check_report lists it
        out = tmp / "rep"
        build_report.build_report(run_dir, "2026-12-03", cases=cases,
                                  out_dir=out)
        (out / "report.md").write_text("# tampered\n", encoding="utf-8")
        drift = build_report.check_report(run_dir, "2026-12-03", out,
                                          cases=cases)
        assert any(d.startswith("report.md:") for d in drift), drift


_RUN_DIR = _HERE / "run_r3-2026-12-03"
_COMMITTED_REPORT_DIR = _REPO_ROOT / "docs" / "reports" / "r3-eval-2026-12-03"


def test_committed_report_reproducible_from_run():
    """Judge P2 (closure #55): the committed example report is pinned
    IN-SUITE, not only by a live --check invocation — a future metrics
    change that silently drifts the committed report fails CI."""
    drift = build_report.check_report(
        _RUN_DIR, "2026-12-03", _COMMITTED_REPORT_DIR,
        dataset_dir=DATASET_DIR)
    assert drift == [], drift


def test_gate_payload_matches_inline_rule_on_committed_units():
    """Judge P2 (closure #55): for the no-distribution types
    (act/tool/score) observe_unit uses the inline tau<=conf rule while
    gate_payload calls the REAL adapter — assert the two agree on every
    classified unit of the live run, so the adapter branches of
    gate_payload are not dead code without an equivalence witness."""
    manifest, records = build_report.load_run(_RUN_DIR)
    cases = metrics.load_golds_dataset(DATASET_DIR, manifest)
    checked = 0
    for rec in records:
        q = rec["qtype"]
        if q not in ("act", "tool", "score"):
            continue
        obs = metrics.observe_unit(rec, cases[rec["case_id"]])
        if obs["cls"] == "invalid":
            continue
        payload = metrics.gate_payload(q, rec["normalized"],
                                       metrics.PINNED_TAU)
        assert (obs["cls"] == "decided") == (payload is not None), (
            f"{rec['case_id']}#{rec['sub_index']}: the inline confidence "
            "rule and the real adapter gate disagree")
        checked += 1
    # the live run's composition (manifest): noul 280, act 160, tool 160;
    # score has no units in calib+test — every non-noul unit was checked
    assert len(records) == manifest["unit_count"], "run manifest mismatch"
    noul = sum(1 for rec in records if rec["qtype"] == "noul")
    assert checked == len(records) - noul, (
        f"gate-agreement check traversed {checked} of "
        f"{len(records) - noul} non-noul units")


# --- R6 arm-B manifest plumbing (slice 2, #57) ---------------------------------

_MISTRAL_DECODING_PIN = {"temperature": 0, "top_p": 1, "max_tokens": 2048}
_JEV_LEGACY_DECODING = {"temperature": 0, "seed": None, "top_p": 1}
_ARM_B_AUTHORSHIP = _CONFORMANCE_DIR / "eval_r6" / "arm_b_authorship.json"


def test_manifest_decoding_comes_from_driver_pin():
    """The manifest's decoding block is the driver's OWN pin, never a
    hardcoded assumption: the arm-B driver discloses the committed
    max_tokens-2048 cap; the Jev driver keeps the legacy dict so any
    future Jev re-run manifest stays byte-consistent with arm-A."""
    assert capture.make_driver("mistral").manifest_decoding() \
        == _MISTRAL_DECODING_PIN
    assert capture.make_driver("jev").manifest_decoding() \
        == _JEV_LEGACY_DECODING


def _arm_b_args(labeling_json):
    return SimpleNamespace(
        provider="mistral", model="mistral-large-latest",
        revision="mistral-large-latest", api_version="v1",
        base_url="https://api.mistral.ai/v1/chat/completions",
        repeats=1, max_retries=2, tier="R1",
        calibration_version="0" * 64, labeling_json=labeling_json)


def test_run_manifest_labeling_disclosure_and_decoding_pin():
    """Design-note v2 disclosure discipline: `authorship.arm_b` rides in
    the engine block's free-form `labeling` object AT RUN TIME (from a
    committed JSON FILE, never inline argv), and the decoding block is
    the driver pin. Without the flag the disclosure stays absent."""
    ds_manifest, _ = load_dataset(DATASET_DIR)
    driver = capture.make_driver("mistral")
    fixtures = [{"case_id": "act-r001", "qtype": "act",
                 "question": {"probe": True}}]
    rm = build_run_manifest(
        _arm_b_args(str(_ARM_B_AUTHORSHIP)), ds_manifest, "0" * 64, False,
        fixtures, driver, ["calibration", "test"])
    disclosure = json.loads(_ARM_B_AUTHORSHIP.read_text("utf-8"))
    assert rm["engine"]["labeling"] == disclosure, \
        "the labeling disclosure must ride verbatim from the committed file"
    assert rm["engine"]["decoding"] == _MISTRAL_DECODING_PIN
    assert rm["splits"] == ["calibration", "test"]
    arm_b = rm["engine"]["labeling"]["authorship"]["arm_b"]
    assert arm_b["model"] == "mistral-large-latest"
    assert arm_b["temperature_controlled"] is True
    rm2 = build_run_manifest(_arm_b_args(None), ds_manifest, "0" * 64,
                             False, fixtures, driver,
                             ["calibration", "test"])
    assert rm2["engine"]["labeling"] is None
    assert rm2["engine"]["decoding"] == _MISTRAL_DECODING_PIN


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
