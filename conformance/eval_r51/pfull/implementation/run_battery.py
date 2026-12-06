#!/usr/bin/env python3
"""Battery runner for the public eligibility battery (eligibility_public.json).

Feeds each case's `lines` RAW (blank / malformed lines included) to a fresh
`pfull.py` session on stdin, parses every response line as JSON and compares
the parsed values against `expect` (key order free, REQ-WIRE-6).  The session
exit code must be 0 for every case (REQ-ERR-3).  Prints per-case PASS/FAIL
and a final count; exits 0 iff every case passed.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PFULL = os.path.join(HERE, "pfull.py")
BATTERY = os.path.join(HERE, "eligibility_public.json")


def run_case(case):
    """Run one battery case; returns (ok, note)."""
    payload = "".join(line + "\n" for line in case["lines"])
    proc = subprocess.run(
        [sys.executable, PFULL],
        input=payload, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        return False, "exit code %d (stderr: %s)" % (
            proc.returncode, proc.stderr.strip()[:300])
    got = []
    for ln, raw in enumerate(proc.stdout.splitlines()):
        try:
            got.append(json.loads(raw))
        except ValueError:
            return False, "response line %d is not valid JSON: %r" % (ln, raw)
    want = case["expect"]
    if got != want:
        for i in range(max(len(got), len(want))):
            g = got[i] if i < len(got) else "<missing>"
            w = want[i] if i < len(want) else "<extra>"
            if g != w:
                return False, "response %d differs\n  want: %s\n  got:  %s" % (
                    i, json.dumps(w, sort_keys=True),
                    json.dumps(g, sort_keys=True))
        return False, "response block differs"
    return True, "ok"


def main():
    with open(BATTERY, "r", encoding="utf-8") as fh:
        battery = json.load(fh)
    cases = battery["cases"]
    passed = 0
    for case in cases:
        ok, note = run_case(case)
        if ok:
            passed += 1
        print("%s %s%s" % ("PASS" if ok else "FAIL", case["name"],
                           "" if ok else " -- " + note))
    total = len(cases)
    print("battery: %d/%d passed" % (passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
