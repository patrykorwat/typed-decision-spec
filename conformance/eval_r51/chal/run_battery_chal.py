#!/usr/bin/env python3
"""Parameterized battery runner for the R51-C challenge (#66, F-R51C-2b).

Feeds each case's `lines` RAW (blank / malformed lines included) to a fresh
session of the GIVEN implementation on stdin, parses every response line as
JSON and compares the parsed values against `expect` (key order free,
REQ-WIRE-6).  The session exit code must be 0 for every case (REQ-ERR-3).
Prints per-case PASS/FAIL and a final count; exits 0 iff every case passed.

Freeze-order anchor (F-R51C-2b, step b): this runner is committed after the
judge-audited design note `docs/r51-challenge-design.md` v2, commit
001c0b039280af7aa38f0286487d6c6e75371488, and before any arm capture.

Diff vs the #65 runner `conformance/eval_r51/pfull/implementation/run_battery.py`
(docstring-mandated justification): the #65 runner hardcodes its implementation
(`pfull.py`) and battery (`eligibility_public.json`) paths relative to its own
file; THIS variant takes both paths as CLI arguments

    run_battery_chal.py IMPL_PATH BATTERY_JSON

so the same unmodified #65 battery can be executed against any challenge arm.
Everything else is behavior-identical by construction: the per-case protocol
(fresh process, raw stdin lines, per-line JSON parse, exact parsed-value
comparison, exit-code-0 requirement, PASS/FAIL reporting, final count, exit
status) is the same code path, not a re-derivation.
"""

import json
import subprocess
import sys


def run_case(impl_path, case, timeout=120):
    """Run one battery case; returns (ok, note).  Identical to #65 run_case."""
    payload = "".join(line + "\n" for line in case["lines"])
    proc = subprocess.run(
        [sys.executable, impl_path],
        input=payload, capture_output=True, text=True, timeout=timeout)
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


def main(argv):
    if len(argv) != 3:
        print("usage: run_battery_chal.py IMPL_PATH BATTERY_JSON",
              file=sys.stderr)
        return 2
    impl_path, battery_path = argv[1], argv[2]
    with open(battery_path, "r", encoding="utf-8") as fh:
        battery = json.load(fh)
    cases = battery["cases"]
    passed = 0
    for case in cases:
        ok, note = run_case(impl_path, case)
        if ok:
            passed += 1
        print("%s %s%s" % ("PASS" if ok else "FAIL", case["name"],
                           "" if ok else " -- " + note))
    total = len(cases)
    print("battery: %d/%d passed" % (passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
