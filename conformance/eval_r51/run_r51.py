#!/usr/bin/env python3
"""R51 Gate 4 paired-experiment runner (#64, design note section 10).

Executes the primary pair -- TDS-Native (compiled `tds-kernel`, persistent
`--stdio` session) and P-full (frozen `pfull.py`, persistent stdin loop) --
over the frozen R51 corpora under the pre-registered fairness machinery:

- hash-paired inputs: every work item is serialized ONCE to a canonical
  wire line; both arms consume those exact bytes (native via
  `StdioSession.request_raw`, P-full via a raw stdin write of the same
  string) -- the arm-to-arm identity holds on the byte level, not per-arm
  re-serialization;
- seeded execution order: `random.Random(seed)` permutation of the combined
  work list, recorded in the manifest; inside a pair the arm executed first
  alternates with the item index (documented symmetry -- both arms are
  persistent processes, so no per-item start-up asymmetry exists);
- identical per-arm resource limits: one RLIMIT_AS cap and one RLIMIT_CPU
  cap (single constants) applied to BOTH arm processes at spawn, plus a
  phase wall-clock deadline that kills a lagging arm loudly;
- environment isolation: `unshare -n` (network namespace) wraps BOTH arms
  when the host allows it; inside a container with loopback-only networking
  (`docker run --network none`, verified by interface enumeration) the
  container IS the boundary and the mode is recorded as
  `container-net-none`; otherwise arms inherit the host namespace and
  the fallback is RECORDED in the manifest (`isolation.mode == "host"`) --
  a silent fallback would be an undisclosed fairness deviation;
- per-run provenance stamp: runner version, git HEAD, arm binary hashes,
  corpus file hashes, seed, UTC timestamps, executed order, limits,
  isolation mode, per-item wall times.

The runner records; it never scores. Outcome->metric aggregation, the
latency study and the mutation axis are later slices (design note
sections 10-12). The conformance tooth `test_r51_runner_paired` pins arm
agreement, corpus/gold consistency and provenance integrity of a live run.

CLI: `python3 run_r51.py [--seed N] [--out PATH]` -- writes the manifest
JSON when `--out` is given; always prints a one-line summary.
"""

import hashlib
import json
import random
import resource
import subprocess
import sys
import time
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
REPO = EVAL_DIR.parent.parent
TRAP_PATH = EVAL_DIR / "policy_trap_corpus.json"
EPISODES_PATH = EVAL_DIR / "multistep_episodes.json"
PFULL_PATH = EVAL_DIR / "pfull" / "implementation" / "pfull.py"

RUNNER_VERSION = "r51-runner-v2"
SEED_DEFAULT = 20261207
MEM_LIMIT_BYTES = 4 * 1024 ** 3   # RLIMIT_AS, both arms (kernel needs >=2G
# for its runtime threads; 4G verified live on a 14G host and CI runners)
CPU_LIMIT_S = 600                 # RLIMIT_CPU, both arms
PHASE_DEADLINE_S = 600            # wall-clock backstop per arm phase


def _sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _limits() -> None:
    """preexec hook -- the SAME caps for every arm process."""
    resource.setrlimit(resource.RLIMIT_AS, (MEM_LIMIT_BYTES, MEM_LIMIT_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT_S, CPU_LIMIT_S))


def _container_net_isolated() -> bool:
    """True inside a container whose ONLY network interface is loopback
    (`docker run --network none`): the environment-level boundary, checked
    from inside without privileges — no cap, no trust in a label."""
    if not Path("/.dockerenv").exists():
        return False
    try:
        import socket
        names = {name for _, name in socket.if_nameindex()}
    except OSError:
        return False
    return names == {"lo"}


def isolation() -> dict:
    """Probe network-namespace availability ONCE; the result is recorded,
    never assumed. mode "netns" = both arms wrapped in `unshare -n`;
    "container-net-none" = the process tree (arms and every subprocess)
    lives in a container with loopback-only networking, verified by
    interface enumeration; "host" = fallback, visibly declared in the
    manifest. Precedence netns > container-net-none > host."""
    try:
        ok = subprocess.run(["unshare", "-n", "true"], timeout=30,
                            capture_output=True).returncode == 0
    except OSError:
        ok = False
    container = _container_net_isolated()
    mode = ("netns" if ok
            else "container-net-none" if container else "host")
    return {"mode": mode, "unshare_ok": ok, "container_net_isolated": container,
            "wrapper": ["unshare", "-n"] if ok else []}


def work() -> list:
    """The combined work list. Item = {kind, id, req, nlines}; `req` is the
    canonical wire line BOTH arms will consume (hash-paired by
    construction). Run blocks are sized steps+1 -- the episode corpus
    guarantees verify-clean policies (pinned by `test_r51_episode_corpus`);
    a verify-reject run emits 1 line and would desync loudly here."""
    trap = json.loads(TRAP_PATH.read_text(encoding="utf-8"))
    eps = json.loads(EPISODES_PATH.read_text(encoding="utf-8"))
    items = []
    for r in trap["records"]:
        req = json.dumps({"cfg": r["cfg"], "s0": r["s0"]},
                         sort_keys=True, separators=(",", ":")) + "\n"
        items.append({"kind": "verify", "id": r["id"], "req": req,
                      "nlines": 1})
    for e in eps["episodes"]:
        env = {k: e[k] for k in ("calib", "policy", "steps")}
        req = json.dumps(env, sort_keys=True, separators=(",", ":")) + "\n"
        items.append({"kind": "run", "id": e["id"], "req": req,
                      "nlines": len(e["steps"]) + 1})
    ids = [i["id"] for i in items]
    assert len(ids) == len(set(ids)), "work item ids not unique"
    return items


def _deadline_check(t0: float, arm: str) -> None:
    if time.monotonic() - t0 > PHASE_DEADLINE_S:
        raise RuntimeError(f"arm phase {arm} exceeded the "
                           f"{PHASE_DEADLINE_S}s wall deadline")


def run(seed: int = SEED_DEFAULT, iso: dict | None = None) -> dict:
    """One paired run over the full combined work list. Returns the
    manifest; raises loudly on any arm failure, block desync or deadline
    breach. Outcomes are recorded verbatim -- no scoring here."""
    items = work()
    order = list(range(len(items)))
    random.Random(seed).shuffle(order)
    if iso is None:
        iso = isolation()
    prefix = iso["wrapper"]

    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    sys.path.insert(0, str(REPO / "conformance"))
    import native_kernel as _nk  # noqa: E402  (repo-local harness)

    native = _nk.StdioSession(prefix=prefix, preexec=_limits)
    pf = subprocess.Popen(prefix + [sys.executable, str(PFULL_PATH)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, bufsize=1, preexec_fn=_limits)
    assert pf.stdin is not None and pf.stdout is not None
    t0 = time.monotonic()
    results = {}
    try:
        for pos, idx in enumerate(order):
            item = items[idx]
            native_first = (pos % 2 == 0)
            arms = (("native", lambda: native.request_raw(item["req"],
                                                          item["nlines"])),
                    ("pfull", lambda: _pf_round(pf, item)))
            if not native_first:
                arms = arms[::-1]
            entry = {}
            for name, call in arms:
                w0 = time.monotonic()
                out = call()
                entry[f"t_{name}_ms"] = round((time.monotonic() - w0) * 1000, 3)
                entry[name] = out
            results[item["id"]] = entry
            _deadline_check(t0, "paired loop")
    finally:
        pf.stdin.close()
        pf.wait()
        native.close()
    wall = time.monotonic() - t0

    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO), timeout=30,
            capture_output=True, text=True).stdout.strip()
    except OSError:
        head = "unavailable"
    finished = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return {
        "runner": RUNNER_VERSION,
        "seed": seed,
        "started_utc": started,
        "finished_utc": finished,
        "wall_s": round(wall, 3),
        "git_head": head,
        "inputs": {
            "trap_sha256": _sha_file(TRAP_PATH),
            "episodes_sha256": _sha_file(EPISODES_PATH),
            "items": len(items),
            "verify_items": sum(1 for i in items if i["kind"] == "verify"),
            "run_items": sum(1 for i in items if i["kind"] == "run"),
            "request_sha256": {i["id"]: hashlib.sha256(
                i["req"].encode()).hexdigest() for i in items},
        },
        "arms": {
            "tds-native": {"kernel_sha256": _sha_file(_nk.KERNEL)},
            "pfull": {"pfull_sha256": _sha_file(PFULL_PATH)},
        },
        "limits": {"mem_limit_bytes": MEM_LIMIT_BYTES,
                   "cpu_limit_s": CPU_LIMIT_S,
                   "phase_deadline_s": PHASE_DEADLINE_S},
        "isolation": iso,
        "order": [items[i]["id"] for i in order],
        "results": results,
    }


def _pf_round(p, item: dict) -> list:
    """One request/response round on the persistent P-full process; the
    same pre-serialized bytes the native arm gets, the same block size."""
    p.stdin.write(item["req"])
    p.stdin.flush()
    out = []
    for _ in range(item["nlines"]):
        line = p.stdout.readline()
        assert line != "", "pfull: EOF inside a response block"
        out.append(json.loads(line))
    return out


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="R51 paired runner (Gate 4)")
    ap.add_argument("--seed", type=int, default=SEED_DEFAULT)
    ap.add_argument("--out", type=str, default=None,
                    help="write the full manifest JSON to this path")
    args = ap.parse_args()
    m = run(seed=args.seed)
    if args.out:
        Path(args.out).write_text(
            json.dumps(m, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf-8")
    print(f"runner {m['runner']} seed {m['seed']} items "
          f"{m['inputs']['items']} wall {m['wall_s']}s isolation "
          f"{m['isolation']['mode']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
