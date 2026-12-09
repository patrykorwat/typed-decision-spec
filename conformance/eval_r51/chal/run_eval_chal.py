#!/usr/bin/env python3
"""Evaluation driver for the R51-C challenge stage-d step (F-R51C-2d, #66).

After ALL arms are frozen the challenge design (docs/r51-challenge-design.md
section 7) runs every qualified arm, UNMODIFIED, against

  (a) the hidden eligibility battery  -- `battery_hidden.json` (custody
      outside the main tree per #65 REQ-DEL-2; the repo carries only
      `hidden_manifest.json` + `hidden_release.json` sha pins), and
  (b) the Lean-derived counterexample corpora from #64 -- the Part I trap
      corpus `policy_trap_corpus.json` PLUS the Part II multistep episode
      corpus `multistep_episodes.json`, i.e. exactly the 184-item combined
      work list of the #64 paired run (`run_r51.work()`), with the frozen
      agreed outcome streams of `run_record_r51.json` (native==pfull
      184/184, mirror-agreed per the #64 teeth) as the reference.

Session protocol per item: one fresh `python3 IMPL` process, request lines
on stdin, every response line JSON-parsed, the parsed-value list compared
to the reference (key order free, REQ-WIRE-6).  This is the same per-case
protocol as `run_battery_chal.py` (its `run_case` is imported, not
re-derived) and the same work-item serialization as `run_r51.work()`
(imported, hash-paired by construction); the driver asserts corpus /
battery / request hashes against the frozen pins BEFORE trusting any
result.

Determinism: result records carry NO wall-clock fields -- `--check`
re-runs everything and requires byte-identical JSON.  Live timings and
capture dates live in the manifests, not here.

Usage:
    run_eval_chal.py ARM hidden|corpus [--hidden PATH]   # run + write JSON
    run_eval_chal.py ARM hidden|corpus --check [...]     # byte-identical re-run
"""

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CHAL = Path(__file__).resolve().parent
EVAL = REPO / "conformance" / "eval_r51"
HIDDEN_DEFAULT = Path(
    "/opt/data/workspace/tds-cron/r51_hidden/battery_hidden.json")

ARMS = ["gemini", "mistral", "claude"]


def _sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _sha_canon_doc(doc) -> str:
    """Canonical-json sha — the convention of the frozen pins (#65 S2b:
    sort_keys, ensure_ascii=False, compact separators)."""
    canon = json.dumps(doc, sort_keys=True, ensure_ascii=False,
                       separators=(",", ":"))
    return hashlib.sha256(canon.encode()).hexdigest()


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _runner():
    """The unmodified chal battery runner (protocol identity by import)."""
    return _load_module(CHAL / "run_battery_chal.py", "r51c_battery_runner")


def _r51():
    """The #64 paired-run work-list builder (serialization identity)."""
    return _load_module(EVAL / "run_r51.py", "r51c_run_builder")


def _pins():
    man = json.loads((EVAL / "pfull" / "hidden_manifest.json")
                     .read_text(encoding="utf-8"))
    rel = json.loads((EVAL / "pfull" / "implementation" / "hidden_release.json")
                     .read_text(encoding="utf-8"))
    rec = json.loads((EVAL / "run_record_r51.json").read_text(encoding="utf-8"))
    return man, rel, rec


def _check_pins(man, rel, rec, hidden_path, trap, eps):
    """Frozen-pin drift guards; loud-fail BEFORE any result is trusted."""
    body = _sha_canon_doc(json.loads(Path(hidden_path).read_text
                                     (encoding="utf-8")))
    assert body == man["body"]["sha256"], (
        "hidden battery drift vs hidden_manifest.json: %s" % body)
    assert body == rel["hidden_body"]["sha256"], (
        "hidden battery drift vs hidden_release.json: %s" % body)
    assert _sha_file(EVAL / "policy_trap_corpus.json") == \
        rec["runner_manifest"]["inputs"]["trap_sha256"], "trap corpus drifted"
    assert _sha_file(EVAL / "multistep_episodes.json") == \
        rec["runner_manifest"]["inputs"]["episodes_sha256"], "episodes drifted"


def corpus_items():
    """184-item work list + frozen reference streams (agreed native==pfull)."""
    mod = _r51()
    items = mod.work()
    rec = json.loads((EVAL / "run_record_r51.json").read_text(encoding="utf-8"))
    pins = rec["runner_manifest"]["inputs"]["request_sha256"]
    results = rec["runner_manifest"]["results"]
    for it in items:
        got = hashlib.sha256(it["req"].encode()).hexdigest()
        assert got == pins[it["id"]], "request drift for %s" % it["id"]
        ref = results[it["id"]]["pfull"]
        assert ref == results[it["id"]]["native"], (
            "reference not agreed for %s" % it["id"])
        it["expect"] = ref
    return items


def hidden_items(hidden_path):
    bat = json.loads(Path(hidden_path).read_text(encoding="utf-8"))
    return bat["cases"], {
        "battery_sha256": _sha_canon_doc(bat),
        "cases": len(bat["cases"]),
    }


def run_items(impl: Path, items):
    """One fresh-session run per item; per-item ok + first-diff note."""
    out = []
    runner = _runner()
    for it in items:
        case = {"name": it.get("id") or it["name"],
                "lines": it["lines"] if "lines" in it
                else it["req"].splitlines(),
                "expect": it["expect"]}
        ok, note = runner.run_case(str(impl), case)
        out.append({"id": case["name"], "ok": ok, "note": "" if ok else note})
    return out


def main(argv):
    args = [a for a in argv[1:] if a != "--check"]
    check = "--check" in argv
    if len(args) < 2 or args[0] not in ARMS or args[1] not in ("hidden",
                                                               "corpus"):
        print("usage: run_eval_chal.py ARM hidden|corpus [--hidden PATH] "
              "[--check]", file=sys.stderr)
        return 2
    arm, which = args[0], args[1]
    hidden_path = HIDDEN_DEFAULT
    if "--hidden" in argv:
        hidden_path = Path(argv[argv.index("--hidden") + 1])

    impl = CHAL / ("impl_%s" % arm) / "chal_impl.py"
    man, rel, rec = _pins()
    if which == "hidden":
        items, meta = hidden_items(hidden_path)
        _check_pins(man, rel, rec, Path(hidden_path),
                    EVAL / "policy_trap_corpus.json",
                    EVAL / "multistep_episodes.json")
        record_name = "r51c-eval-hidden"
        inputs = dict(meta)
    else:
        items = corpus_items()
        meta = {"trap_sha256": _sha_file(EVAL / "policy_trap_corpus.json"),
                "episodes_sha256": _sha_file(EVAL / "multistep_episodes.json"),
                "run_record_sha256": _sha_file(EVAL / "run_record_r51.json"),
                "items": len(items)}
        _check_pins(man, rel, rec, Path(hidden_path),
                    EVAL / "policy_trap_corpus.json",
                    EVAL / "multistep_episodes.json")
        record_name = "r51c-eval-corpus"
        inputs = dict(meta)

    res = run_items(impl, items)
    passed = sum(1 for r in res if r["ok"])
    doc = {
        "record": record_name,
        "record_version": 1,
        "arm": arm,
        "impl_sha256": _sha_file(impl),
        "inputs": inputs,
        "results": res,
        "summary": {"passed": passed, "total": len(res)},
    }
    text = json.dumps(doc, sort_keys=True, indent=1) + "\n"
    out_path = CHAL / ("impl_%s" % arm) / (
        "eval_hidden_results.json" if which == "hidden"
        else "eval_corpus_results.json")
    if check:
        prev = out_path.read_text(encoding="utf-8")
        print("CHECK_OK" if prev == text else "CHECK_DRIFT")
        return 0 if prev == text else 1
    out_path.write_text(text, encoding="utf-8")
    print("%s %s: %d/%d passed -> %s" % (arm, which, passed, len(res),
                                         out_path.relative_to(REPO)))
    return 0 if passed == len(res) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
