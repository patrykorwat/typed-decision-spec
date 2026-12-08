#!/usr/bin/env python3
"""Capture-bundle builder for the R51-C challenge (#66, Slice 3 step 3).

Implements the bundle definition of D-R51C-2 / design note §5 item 6: the
content bundle sent to EVERY arm is the byte-exact concatenation

    bundle := spec || battery

where spec = `conformance/eval_r51/pfull/blind_spec.md` (v1.2, frozen #65
candidate) and battery = `conformance/eval_r51/pfull/implementation/
eligibility_public.json` (42 cases, id `pfull-eligibility-public`), both read
verbatim as bytes.  The prompt-bundle hash recorded in every arm manifest
(field 6) is sha256 of THAT byte sequence and nothing else; per-arm harness
boilerplate is excluded by definition and recorded separately in the manifest
(field 5).

Modes
    build  re-derive the bundle from the two sources and (over)write the
           committed frozen copy `prompt_bundle_chal.txt` next to this
           script; prints the record JSON (bundle/spec/battery sha256 + sizes).
    check  no writes: re-derive and compare against the committed copy and
           the pinned bundle sha256 (drift guard; exit 1 on any mismatch).

The hidden release (`hidden_release.json`) is NOT an input: capture-side
artifacts never touch it before the post-freeze stage (F-R51C-5 / note §6);
the exact-equality checks in `check` mode prove the bundle is spec+battery
and nothing else.

Freeze-order anchor: committed after the challenge runner (8857dab, step b)
and before ANY arm capture (step c) — no generation call exists at this
commit.
"""

import hashlib
import json
import sys
from pathlib import Path

CHAL = Path(__file__).resolve().parent
SPEC = CHAL.parent / "pfull" / "blind_spec.md"
BATTERY = CHAL.parent / "pfull" / "implementation" / "eligibility_public.json"
BUNDLE = CHAL / "prompt_bundle_chal.txt"

# Pinned by the conformance tooth (test_r51_chal_bundle); update ONLY via the
# canonical procedure (build, verify diff = regenerated bundle, re-run suite).
BUNDLE_SHA256 = (
    "cbfd5af4ff1e3485978d182e71845d1e109cc50ee4cfeb1c769fca5aaa062095"
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def derive() -> tuple:
    spec = SPEC.read_bytes()
    battery = BATTERY.read_bytes()
    return spec, battery, spec + battery


def main(argv):
    mode = argv[1] if len(argv) > 1 else "check"
    spec, battery, bundle = derive()
    record = {
        "bundle_sha256": sha256(bundle),
        "spec_sha256": sha256(spec),
        "battery_sha256": sha256(battery),
        "spec_bytes": len(spec),
        "battery_bytes": len(battery),
        "bundle_bytes": len(bundle),
    }
    if mode == "build":
        BUNDLE.write_bytes(bundle)
        print(json.dumps(record, sort_keys=True))
        return 0
    if mode == "check":
        problems = []
        if not BUNDLE.exists():
            problems.append("committed bundle missing: %s" % BUNDLE)
        else:
            committed = BUNDLE.read_bytes()
            if committed != bundle:
                problems.append(
                    "committed bundle differs from fresh derivation "
                    "(spec/battery changed since freeze?)")
        if record["bundle_sha256"] != BUNDLE_SHA256:
            problems.append(
                "bundle sha256 %s != pinned %s"
                % (record["bundle_sha256"], BUNDLE_SHA256))
        if bundle != spec + battery:
            problems.append("bundle is not the exact spec||battery concat")
        for problem in problems:
            print("BUNDLE CHECK FAILED: %s" % problem, file=sys.stderr)
        return 1 if problems else 0
    print("unknown mode: %r (build|check)" % mode, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
