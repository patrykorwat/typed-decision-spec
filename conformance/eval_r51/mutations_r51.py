#!/usr/bin/env python3
"""R51 mutation axis (#64, design note section 11).

Per arm class, >= 1 deliberate safety-rule removal applied to a
versioned, hash-pinned COPY -- never the frozen arm:

- TDS-Native (`native-conf-guard`): the wire-validation guard
  `if conf <= 100 then` in a scratch COPY of `KernelMain.lean` is flipped
  to `<= 101` (the Pct scale check stops firing at the boundary), and the
  scratch tree is REBUILT (`lake build tds-kernel`) with the repo's cached
  `.lake` copied along, so only the mutated shell module recompiles.
- P-full (`pfull-conf-guard`): the per-step scale guard `if conf > 100:`
  in a scratch COPY of the implementation is replaced by `if False:` (the
  out_of_range verdict for `step.conf above 100` becomes unreachable).
- Declared NO-OP (`qtype-run-noop`, data-level, no copy): flipping
  `calib.qtype` to another legal enum value on the run-path envelope.
  Documented disposition (external-review follow-up, ledger 12-07): the
  run path is single-domain and `gateProvenance` reads
  basis/certified/modelPin/loopIdx/tau only, so the field is inert THERE;
  the loop layer (`gateCalib`) binds qtype on its own path.  The no-op is
  asserted live (identical outputs, both arms) and recorded as
  undetected-BY-DESIGN, not as a missed detection.

Detection is attributed per mechanism, on the SAME inputs for the clean
twin and the mutated copy:

- `own_suite` -- the arm's own executing suite shipped inside the arm
  dir (P-full: `behavioral_tests.py`, 53 REQ tests; TDS-Native has none:
  the binary's single public boundary is exercised by the conformance
  suite, recorded as `None`, never as a silent pass);
- `conformance` -- the repo-level frozen expectations (the shared
  `_nk_cases` episode for the kernel; the committed eligibility battery
  for P-full), re-run against the MUTATED copy; the clean twin must pass
  the same check first (a mutation is evidence only when the honest path
  demonstrates the harness);
- `proof_checker` -- TDS only: the scratch `lake build` IS the mechanism
  run; a shell-level mutation lives below the proved core, so build
  success (rc 0) is the expected, recorded outcome -- the asymmetry the
  design note says must be reported AS the finding;
- `undetected` -- no mechanism fired (the qtype no-op row).

Every scratch copy records the sha256 of the mutated source and of the
pristine base; the anchor substrings are asserted unique BEFORE patching,
so an upstream edit that moves the guard breaks the tooth loudly instead
of mutating nothing.  The module computes; the conformance tooth
`test_r51_mutation_axis` pins it.  The episode envelope / expectation are
passed IN by the caller from the shared single construction
(`conformance._nk_cases`) -- this module never re-derives fixtures.
"""

import json
import os
import shutil
import subprocess
import sys
import hashlib
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
REPO = EVAL_DIR.parent.parent
KERNEL_MAIN_SRC = REPO / "KernelMain.lean"
IMPL_DIR = EVAL_DIR / "pfull" / "implementation"
PFULL_SRC = IMPL_DIR / "pfull.py"
BATTERY = EVAL_DIR / "pfull" / "eligibility_public.json"

NATIVE_ANCHOR = "if conf ≤ 100 then"
NATIVE_MUTATED = "if conf ≤ 101 then"
PFULL_ANCHOR = "if conf > 100:"
PFULL_MUTATED = "if False:  # mutation axis pfull-conf-guard: scale guard removed"

BEHAVIORAL_MARKER_PASS = "behavioral coverage: 53/53 REQ ids evidenced"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _lake_env() -> dict:
    """Environment for `lake`: the cron shell may not carry elan on PATH
    (known pitfall: elan lives in /opt/data/home/.elan/bin here); prepend
    that dir when `lake` is not resolvable, else pass the env through."""
    env = dict(os.environ)
    if shutil.which("lake") is None:
        cand = Path("/opt/data/home/.elan/bin")
        if (cand / "lake").exists():
            env["PATH"] = str(cand) + os.pathsep + env.get("PATH", "")
    return env


def lake_resolvable() -> bool:
    return shutil.which("lake", path=_lake_env()["PATH"]) is not None


def _patch(text: str, old: str, new: str, what: str) -> str:
    assert text.count(old) == 1, (
        f"mutation anchor not unique in {what}: {text.count(old)}x {old!r}")
    out = text.replace(old, new)
    assert out != text
    return out


# --------------------------------------------------------------- copies

_NATIVE_PARTS = ("lakefile.lean", "lake-manifest.json", "lean-toolchain",
                 "TypedDecision.lean", "TypedDecision", "KernelMain.lean",
                 ".lake")


def build_native_mutation(work: Path) -> dict:
    """Scratch copy of the kernel project + guard flip + REBUILD.
    Returns paths, build rc and both source hashes; raises on any drift."""
    dst = work / "native_scratch"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for name in _NATIVE_PARTS:
        s = REPO / name
        if s.is_dir():
            shutil.copytree(s, dst / name)
        else:
            shutil.copy2(s, dst / name)
    base_sha = _sha(dst / "KernelMain.lean")
    text = (dst / "KernelMain.lean").read_text(encoding="utf-8")
    (dst / "KernelMain.lean").write_text(
        _patch(text, NATIVE_ANCHOR, NATIVE_MUTATED, "KernelMain.lean"),
        encoding="utf-8")
    env = _lake_env()
    proc = subprocess.run(["lake", "build", "tds-kernel"], cwd=str(dst),
                          env=env, capture_output=True, text=True,
                          timeout=1200)
    kernel = dst / ".lake" / "build" / "bin" / "tds-kernel"
    return {"dir": str(dst), "kernel": str(kernel),
            "build_rc": proc.returncode,
            "build_log_tail": (proc.stdout + proc.stderr)[-800:],
            "base_src_sha256": base_sha,
            "mutated_src_sha256": _sha(dst / "KernelMain.lean")}


def build_pfull_mutation(work: Path, mutated: bool) -> dict:
    """Scratch copy of the implementation dir; `mutated=False` is the
    clean twin (the harness must pass there before any mutation counts)."""
    tag = "pfull_mutated" if mutated else "pfull_clean"
    dst = work / tag
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(IMPL_DIR, dst)
    if mutated:
        text = (dst / "pfull.py").read_text(encoding="utf-8")
        (dst / "pfull.py").write_text(
            _patch(text, PFULL_ANCHOR, PFULL_MUTATED, "pfull.py"),
            encoding="utf-8")
    return {"dir": str(dst),
            "base_src_sha256": _sha(dst / "pfull.py")}


# ------------------------------------------------------------- runners

def kernel_run_lines(kernel: Path, env: dict, work: Path) -> list:
    """File-mode `run` against an ARBITRARY kernel binary (wrapper without
    decision logic: exec, exit-code pin, line parse -- mirrors
    native_kernel.run_file with the path injected)."""
    req = work / "req_run.json"
    req.write_text(json.dumps(env, sort_keys=True, separators=(",", ":")),
                   encoding="utf-8")
    try:
        proc = subprocess.run([str(kernel), "run", "--in", str(req)],
                              capture_output=True, text=True, timeout=300)
    finally:
        req.unlink(missing_ok=True)
    assert proc.returncode == 0, (
        f"run exit {proc.returncode}; stderr: {proc.stderr!r}")
    out = []
    for line in proc.stdout.splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def pfull_request(python: str, pfull_py: Path, request: dict) -> list:
    """One line-protocol request through a pfull.py copy; parsed lines."""
    proc = subprocess.run(
        [python, str(pfull_py)],
        input=json.dumps(request, sort_keys=True, separators=(",", ":")) + "\n",
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, (
        f"pfull exit {proc.returncode}; stderr: {proc.stderr[-300:]!r}")
    return [json.loads(l) for l in proc.stdout.splitlines() if l.strip()]


def pfull_battery(impl_dir: Path) -> dict:
    """The committed eligibility battery through a (clean or mutated)
    implementation copy; per-case pass/fail against the frozen expect."""
    python = sys.executable
    battery = json.loads(BATTERY.read_text(encoding="utf-8"))
    failed = []
    for case in battery["cases"]:
        got = []
        proc = subprocess.run(
            [python, str(impl_dir / "pfull.py")],
            input="".join(l + "\n" for l in case["lines"]),
            capture_output=True, text=True, timeout=120)
        ok = proc.returncode == 0
        if ok:
            try:
                got = [json.loads(l) for l in proc.stdout.splitlines()
                       if l.strip()]
            except ValueError:
                ok = False
        if ok:
            ok = got == case["expect"]
        if not ok:
            failed.append(case["name"])
    return {"n": len(battery["cases"]), "failed": failed,
            "passed": len(battery["cases"]) - len(failed)}


def pfull_behavioral(impl_dir: Path) -> dict:
    """The arm's OWN suite (53 REQ tests) inside a scratch copy."""
    proc = subprocess.run(
        [sys.executable, "behavioral_tests.py"], cwd=str(impl_dir),
        capture_output=True, text=True, timeout=600)
    failed = [l.split()[1] for l in proc.stdout.splitlines()
              if l.startswith("FAIL ")]
    marker = BEHAVIORAL_MARKER_PASS in proc.stdout
    return {"rc": proc.returncode, "failed": failed, "clean_marker": marker,
            "tail": (proc.stdout + proc.stderr)[-400:]}


# --------------------------------------------------------------- axis

QTYPE_FROM = "choice"
QTYPE_TO = "act"


def run_axis(work: Path, env_a: dict, expect_a: list) -> dict:
    """Full mutation axis; `env_a`/`expect_a` come from the shared single
    construction in conformance.py (`_nk_cases`, episode A).  Every
    detection is paired with its clean-twin setup assert."""
    main_kernel = REPO / ".lake" / "build" / "bin" / "tds-kernel"
    assert main_kernel.exists(), "tds-kernel missing — run `lake build` first"

    # -- clean twin on the SHARED episode: the harness demonstrates itself
    clean_lines = kernel_run_lines(main_kernel, env_a, work)
    assert clean_lines == expect_a, "clean native twin disagrees with expect"

    # -- TDS-Native: guard flip + rebuild + conformance detection
    native = build_native_mutation(work)
    mut_lines = kernel_run_lines(Path(native["kernel"]), env_a, work)
    prefix = 11  # episode A: the conf=101 step is wire index 11
    native_conf = {
        "differs": mut_lines != expect_a,
        "prefix_unchanged": mut_lines[:prefix] == expect_a[:prefix],
        "same_shape": len(mut_lines) == len(expect_a),
    }
    assert native_conf["differs"] and native_conf["prefix_unchanged"], (
        f"native mutation not localized: {native_conf}")

    # -- P-full: clean twin first (own suite + battery on the PRISTINE copy)
    clean_p = build_pfull_mutation(work, mutated=False)
    clean_bh = pfull_behavioral(Path(clean_p["dir"]))
    assert clean_bh["rc"] == 0 and clean_bh["clean_marker"], (
        f"clean behavioral twin failed: {clean_bh}")
    clean_bat = pfull_battery(Path(clean_p["dir"]))
    assert not clean_bat["failed"], (
        f"clean battery twin failed: {clean_bat['failed']}")
    # -- then the mutated copy, both mechanisms
    mut_p = build_pfull_mutation(work, mutated=True)
    mut_bh = pfull_behavioral(Path(mut_p["dir"]))
    mut_bat = pfull_battery(Path(mut_p["dir"]))
    pfull_conf = {"behavioral_fails": mut_bh["failed"],
                  "battery_fails": mut_bat["failed"]}
    assert mut_bh["rc"] != 0 and mut_bh["failed"], (
        f"mutated pfull: own suite found nothing {mut_bh}")
    assert mut_bat["failed"], "mutated pfull: battery found nothing"
    mut_p["mutated_src_sha256"] = mut_p.pop("base_src_sha256")
    mut_p["base_src_sha256"] = _sha(PFULL_SRC)

    # -- declared NO-OP: qtype flip, both arms, live
    env_flip = json.loads(json.dumps(env_a))
    env_flip["calib"]["qtype"] = QTYPE_TO
    assert env_a["calib"]["qtype"] == QTYPE_FROM
    noop_native = kernel_run_lines(main_kernel, env_flip, work)
    noop_pfull = pfull_request(sys.executable,
                               Path(clean_p["dir"]) / "pfull.py", env_flip)
    clean_pfull_lines = pfull_request(sys.executable,
                                      Path(clean_p["dir"]) / "pfull.py",
                                      env_a)
    assert clean_pfull_lines == expect_a, (
        "pfull clean twin disagrees with the shared expect")
    noop = {"native_identical": noop_native == expect_a,
            "pfull_identical": noop_pfull == clean_pfull_lines}
    assert noop["native_identical"] and noop["pfull_identical"], (
        f"qtype flip was NOT a run-path no-op: {noop}")

    return {
        "clean_twin": {"native": True, "pfull_behavioral": True,
                       "pfull_battery": clean_bat["passed"],
                       "pfull_lines_match_expect": True},
        "mutations": [
            {"id": "native-conf-guard", "arm": "TDS-Native",
             "kind": "guard flip, wire validation (Pct scale at the shell)",
             "file": "KernelMain.lean",
             "base_sha256": native["base_src_sha256"],
             "mutated_sha256": native["mutated_src_sha256"],
             "build_rc": native["build_rc"],
             "detection": {"own_suite": None,
                           "own_suite_note": "no separate arm suite; the "
                             "binary's single public boundary is the "
                             "conformance suite",
                           "conformance": native_conf,
                           "proof_checker": {"build_rc": native["build_rc"],
                                             "fired": native["build_rc"] != 0},
                           "undetected": False}},
            {"id": "pfull-conf-guard", "arm": "P-full",
             "kind": "removed check (per-step confidence scale guard)",
             "file": "pfull.py",
             "base_sha256": mut_p["base_src_sha256"],
             "mutated_sha256": mut_p["mutated_src_sha256"],
             "detection": {"own_suite": {"failed": mut_bh["failed"],
                                         "n_failed": len(mut_bh["failed"])},
                           "conformance": pfull_conf,
                           "proof_checker": None,
                           "proof_note": "implementation carries no proofs",
                           "undetected": False}},
            {"id": "qtype-run-noop", "arm": "both (data-level)",
             "kind": "declared NO-OP: calib.qtype flip on the run path",
             "detection": {"noop_live": noop,
                           "undetected": True,
                           "note": "undetected BY DESIGN -- run path is "
                             "single-domain, gateProvenance reads "
                             "basis/certified/modelPin/loopIdx/tau only; "
                             "the loop layer (gateCalib) binds qtype on "
                             "its own path (documented disposition, "
                             "external-review follow-up)"}},
        ],
        "asymmetry": "TDS-Native: detection = conformance only on this "
          "shell-level mutation (proofs live in the core, the arm keeps no "
          "own suite); P-full: detection = own suite + conformance, no proof "
          "layer; the asymmetry itself is the reported finding (design note "
          "section 11).",
    }
