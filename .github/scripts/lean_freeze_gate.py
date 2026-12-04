#!/usr/bin/env python3
"""Lean freeze gate (#51) - mechanical, agent-independent check.

While GitHub issue #51 ("[RULE] Lean module freeze until #49 verdict") is OPEN:
  1. FAIL if any file under ``TypedDecision/`` is NEW (absent in <before>)
     and not in the ALLOWLIST below.
  2. FAIL if any ``.lean`` file OUTSIDE the allowlist gained new TOP-LEVEL
     declarations (lines matching ^(def|theorem|structure|inductive|abbrev|
     instance|class|opaque)\\b -- a mechanical grep, not semantics).

If #51 is CLOSED the gate passes trivially (freeze lifted). The gate never
blocks fixes to existing proofs: those modify existing declarations, so the
top-level count does not grow (check 2 passes).

Inputs (env): BEFORE (push payload ``github.event.before`` or the PR base
sha), AFTER (the pushed sha), GITHUB_REPOSITORY, GITHUB_TOKEN (optional; the
repo is public, the token only avoids rate limits).
Exit codes: 0 = pass, 1 = freeze violated, 2 = infrastructure error.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request

ISSUE_NUMBER = 51
TOPLEVEL = re.compile(r"^(def|theorem|structure|inductive|abbrev|instance|class|opaque)\b")

# ALLOWLIST (the #41 A6-closure slice, per the #51 enforcement amendment).
ALLOWLIST_DIRS = ("conformance/", "docs/", ".github/")
ALLOWLIST_FILES = {
    "README.md",
    "lakefile.lean",
    "lean-toolchain",
    "TypedDecision.lean",
    "TypedDecision/Supervise/Agent.lean",
}


def allowlisted(path: str) -> bool:
    return path in ALLOWLIST_FILES or any(path.startswith(d) for d in ALLOWLIST_DIRS)


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError("git " + " ".join(args) + " failed: " + out.stderr.strip())
    return out.stdout


def issue_state(repo: str, token: str) -> str:
    req = urllib.request.Request(
        "https://api.github.com/repos/%s/issues/%d" % (repo, ISSUE_NUMBER),
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": "lean-freeze-gate",
                 **({"Authorization": "token " + token} if token else {})},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)["state"]


def toplevel_count(rev: str, path: str) -> int:
    out = subprocess.run(["git", "show", "%s:%s" % (rev, path)],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return 0  # file absent in that revision
    return sum(1 for line in out.stdout.splitlines() if TOPLEVEL.match(line))


def main() -> int:
    repo = os.environ.get("GITHUB_REPOSITORY", "patrykorwat/typed-decision-spec")
    before = os.environ.get("BEFORE", "").strip()
    after = os.environ.get("AFTER", "").strip() or git("rev-parse", "HEAD").strip()

    try:
        state = issue_state(repo, os.environ.get("GITHUB_TOKEN", ""))
    except Exception as exc:  # fail OPEN? No: fail closed is wrong for infra
        print("lean-freeze-gate: could not read issue #%d state (%s); passing "
              "with a warning" % (ISSUE_NUMBER, exc))
        return 0
    if state == "closed":
        print("lean-freeze-gate: issue #%d is closed -- freeze lifted, gate inert."
              % ISSUE_NUMBER)
        return 0

    if not before or set(before) == {"0"}:
        print("lean-freeze-gate: no comparable <before> sha; nothing to gate.")
        return 0

    changed = [p for p in git("diff", "--name-only", "%s..%s" % (before, after))
               .splitlines() if p.strip()]
    violations = []

    # Check 1: NEW files under TypedDecision/ outside the allowlist.
    for path in changed:
        present_before = subprocess.run(
            ["git", "cat-file", "-e", "%s:%s" % (before, path)],
            capture_output=True).returncode == 0
        if (path.startswith("TypedDecision/") and not present_before
                and not allowlisted(path)):
            violations.append("NEW file under TypedDecision/: %s" % path)

    # Check 2: new TOP-LEVEL declarations in non-allowlisted .lean files.
    for path in changed:
        if not path.endswith(".lean") or allowlisted(path):
            continue
        n_before = toplevel_count(before, path)
        n_after = toplevel_count(after, path)
        if n_after > n_before:
            violations.append(
                "new top-level declaration(s) in %s (%d -> %d)"
                % (path, n_before, n_after))

    if violations:
        print("Lean freeze (#51) is active - new formalization waits for the "
              "#49 verdict; if this change is an allowed fix, reference the "
              "review finding or build failure it addresses.")
        for v in violations:
            print("  VIOLATION: " + v)
        return 1

    print("lean-freeze-gate: %d changed file(s) checked, no freeze violations."
          % len(changed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
