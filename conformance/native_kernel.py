#!/usr/bin/env python3
"""Subprocess harness for the native `tds-kernel` executable (#63 S3).

The binary is the PROVED decision core (`verifyPolicy`, `agentKernel`,
`gateProvenance`) behind a thin UNPROVEN shell — argv/file handling, JSON
decode/encode (docs/k1-provenance-kernel-design.md, D-K-11). This module is
the conformance harness that drives that shell exactly as a downstream
consumer would; it transports bytes and asserts the PROCESS contract:

  * file mode  — `tds-kernel verify|run --in FILE`: one JSON request document,
    canonical-JSON line(s) on stdout; exit 0 = a domain answer (including a
    well-formed `err_*` verdict or per-step rejection), 2 = malformed input;
  * stdio mode — `tds-kernel --stdio`: one request line in, the response block
    out, in lockstep; a malformed line yields a named-error line and the
    stream continues; EOF ends with exit 0.

NO decision logic lives here on purpose: every EXPECTED value in the
native-kernel teeth comes from the frozen vectors or the existing mirrors in
`conformance.py`. This file only knows how to invoke the binary, enforce exit
codes / line shapes, and parse stdout as canonical JSON lines — a wrapper that
re-derived verdicts would be a second decision mirror, exactly what the #63
amendment ("no separately maintained Python decision mirror in the critical
path") forbids.

The binary is built by `lake build tds-kernel` (CI conformance job builds it
explicitly); a missing binary is a loud harness error, never a silent skip.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
KERNEL = REPO_ROOT / ".lake" / "build" / "bin" / "tds-kernel"

# Pinned exit-code taxonomy (design note D-K-10): 0 = domain answer, 2 =
# malformed input / usage. Anything else is a harness-visible regression.
EXIT_OK = 0
EXIT_MALFORMED = 2


def _run(argv: list[str], stdin: str | None = None) -> subprocess.CompletedProcess:
    if not KERNEL.exists():
        raise AssertionError(
            f"tds-kernel binary missing at {KERNEL} — run `lake build tds-kernel`"
        )
    return subprocess.run(
        [str(KERNEL)] + argv,
        input=stdin,
        capture_output=True,
        text=True,
        timeout=300,
    )


def _parse_lines(stdout: str) -> list:
    """Every stdout line must be one JSON value; blank trailing lines are
    tolerated, anything unparseable is a tooth failure (the binary must never
    emit prose on stdout)."""
    out = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        out.append(json.loads(line))
    return out


def verify_file(envelope: dict) -> dict:
    """File-mode `verify`: the request is `{"cfg": <10-row>, "s0": <7-row>}`
    (raw frozen-shaped rows — the SAME rows the mirrors consume); the answer
    is exactly ONE verdict object (`{"result":"ok"}` or the frozen
    `{"path":...,"result":"err_vN","trapped":...}` shape)."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(envelope, f, sort_keys=True, separators=(",", ":"))
        path = f.name
    try:
        p = _run(["verify", "--in", path])
    finally:
        Path(path).unlink(missing_ok=True)
    assert p.returncode == EXIT_OK, (
        f"verify exit {p.returncode} (want {EXIT_OK}); stderr: {p.stderr!r}")
    lines = _parse_lines(p.stdout)
    assert len(lines) == 1, f"verify must emit exactly one line, got {len(lines)}"
    return lines[0]


def run_file(envelope: dict) -> list:
    """File-mode `run`: the request is the D-K-10 episode envelope
    `{"calib":..., "policy":..., "steps":[...]}`; the answer is the per-step
    lines plus the summary line LAST (lockstep shape asserted by the callers
    against the episode's step count)."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(envelope, f, sort_keys=True, separators=(",", ":"))
        path = f.name
    try:
        p = _run(["run", "--in", path])
    finally:
        Path(path).unlink(missing_ok=True)
    assert p.returncode == EXIT_OK, (
        f"run exit {p.returncode} (want {EXIT_OK}); stderr: {p.stderr!r}")
    return _parse_lines(p.stdout)


def run_file_raw(envelope: dict) -> str:
    """File-mode `run`, verbatim stdout — the determinism tooth compares
    BYTES, not parsed values (two runs agreeing as parsed data could still
    differ in serialization)."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(envelope, f, sort_keys=True, separators=(",", ":"))
        path = f.name
    try:
        p = _run(["run", "--in", path])
    finally:
        Path(path).unlink(missing_ok=True)
    assert p.returncode == EXIT_OK, (
        f"run exit {p.returncode} (want {EXIT_OK}); stderr: {p.stderr!r}")
    return p.stdout


def stdio_lines(requests: list[dict]) -> list:
    """stdio batch: one canonical-JSON line per request (blank separators
    allowed — the loop skips them); returns ALL response lines flat, in order.
    Response-block segmentation (1 line per verify, N+1 per run) is the
    CALLER's assertion — the wrapper never guesses shape from content."""
    payload = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n"
                      for r in requests)
    p = _run(["--stdio"], stdin=payload)
    assert p.returncode == EXIT_OK, (
        f"stdio exit {p.returncode} (want {EXIT_OK}); stderr: {p.stderr!r}")
    return _parse_lines(p.stdout)


class StdioSession:
    """PERSISTENT stdio consumer (#63 latency artifact, AC3): ONE kernel
    process held across many request/response rounds — the steady-state
    mode a long-lived supervisor would run. `request` writes one canonical
    JSON line, flushes, and reads EXACTLY `nlines` response lines (the
    caller supplies the block size from the request shape — verify 1, run
    steps+1 or the single reject line; the wrapper never guesses from
    content, same discipline as `stdio_lines`). The kernel flushes per
    response (KernelMain stdioLoop), so the round-trip is interactive over
    pipes; a hang here is a loud timeout, never a partial block."""

    def __init__(self, prefix=None, preexec=None) -> None:
        if not KERNEL.exists():
            raise AssertionError(
                f"tds-kernel binary missing at {KERNEL} — "
                "run `lake build tds-kernel`")
        argv = (list(prefix) if prefix else []) + [str(KERNEL), "--stdio"]
        self._p = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, bufsize=1, preexec_fn=preexec)

    def request(self, obj: dict, nlines: int) -> list:
        assert self._p.poll() is None, "stdio session: kernel exited early"
        assert self._p.stdin is not None and self._p.stdout is not None
        self._p.stdin.write(
            json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n")
        self._p.stdin.flush()
        out = []
        for _ in range(nlines):
            line = self._p.stdout.readline()
            assert line != "", "stdio session: EOF inside a response block"
            out.append(json.loads(line))
        return out

    def request_raw(self, line: str, nlines: int) -> list:
        """Hash-paired twin of `request` (R51 runner): the caller supplies
        the EXACT wire bytes, so two arms can be fed provably identical
        requests. Identical read discipline — never guess from content."""
        assert self._p.poll() is None, "stdio session: kernel exited early"
        assert self._p.stdin is not None and self._p.stdout is not None
        assert line.endswith("\n"), "request_raw: line must end with newline"
        self._p.stdin.write(line)
        self._p.stdin.flush()
        out = []
        for _ in range(nlines):
            got = self._p.stdout.readline()
            assert got != "", "stdio session: EOF inside a response block"
            out.append(json.loads(got))
        return out

    def close(self) -> int:
        assert self._p.stdin is not None
        self._p.stdin.close()
        rc = self._p.wait(timeout=60)
        assert rc == EXIT_OK, f"stdio session exit {rc} (want {EXIT_OK})"
        return rc


def file_call(mode: str, envelope: dict) -> tuple[int, list]:
    """File-mode invocation returning the RAW exit code next to the parsed
    lines — the Gate-1 negative teeth (#64) assert the exit taxonomy
    (0 = domain answer, 2 = malformed) on the compiled binary itself, which
    the OK-only helpers above cannot express. `mode` is the CLI subcommand
    ("verify" / "run"); the wire envelope is byte-identical to the stdio
    one (D-K-10), so a file/stdio disagreement is a kernel bug, never an
    encoding artifact."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(envelope, f, sort_keys=True, separators=(",", ":"))
        path = f.name
    try:
        p = _run([mode, "--in", path])
    finally:
        Path(path).unlink(missing_ok=True)
    return p.returncode, _parse_lines(p.stdout)


def usage_probe() -> tuple[int, str, str]:
    """No-args invocation: usage on stderr, nothing on stdout, exit 2
    (D-K-10: CLI misusage is a malformed condition, not a domain answer)."""
    p = _run([])
    return p.returncode, p.stdout, p.stderr
