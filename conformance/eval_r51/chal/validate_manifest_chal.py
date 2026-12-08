#!/usr/bin/env python3
"""Capture-log validator for R51-C arm manifests (#66, F-R51C-2b).

Validates `MANIFEST.md` of an arm directory against the ten-field schema of
the design note `docs/r51-challenge-design.md` section 5 (v2, commit
001c0b039280af7aa38f0286487d6c6e75371488).  LOUD-FAIL: every missing or empty
field is reported; the validator exits 0 only when all ten fields are present,
non-empty, and shape-valid.  A manifest without `api_version` (field 3) or
`tools_and_permissions` (field 4) does not pass (issue #66 AC 1 "complete
manifests").

Pinned manifest format (single source of truth = THIS file; arm authors follow
it verbatim): each field is a level-2 heading `## <num>. <Title>` with the
exact numbering and titles of REQUIRED below, followed by a non-empty body
(text up to the next `## ` heading).  Shape checks on top of presence:

  - field 6 (Prompt-bundle hash): body contains a 64-hex sha256 (the
    `spec || battery` bundle hash per note D-R51C-2);
  - field 7 (Attempts): body contains at least one attempt entry, a list item
    starting `- attempt` (every generation call is recorded, D-R51C-6);
  - field 8 (Final implementation): body contains a 64-hex sha256 (freeze
    hash, `FROZEN.md` pattern);
  - field 9 (Qualification evidence): body contains a 64-hex sha256 (battery
    42/42 exit-0 log hash).

Usage:  validate_manifest_chal.py ARM_DIR   (exits 0 clean / 1 loud-fail list)
"""

import re
import sys
from pathlib import Path

# (number, title) -- pinned; titles match design note section 1..10 wording.
REQUIRED = [
    (1, "Identity"),
    (2, "Harness"),
    (3, "API version"),
    (4, "Tools and permissions"),
    (5, "System prompt"),
    (6, "Prompt-bundle hash"),
    (7, "Attempts"),
    (8, "Final implementation"),
    (9, "Qualification evidence"),
    (10, "Operator disclosure"),
]

HEX64 = re.compile(r"[0-9a-f]{64}")
ATTEMPT = re.compile(r"^- attempt\b", re.MULTILINE)
HEADING = re.compile(r"^## (.+?)\s*$", re.MULTILINE)


def _sections(text):
    """Return {title_lower: body} for the level-2 headings of `text`."""
    out = {}
    matches = list(HEADING.finditer(text))
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end].strip()
        out[m.group(1).strip().lower()] = body
    return out


def validate_manifest(text):
    """Validate manifest text; returns the list of problems (empty == clean)."""
    problems = []
    sections = _sections(text)
    for num, title in REQUIRED:
        body = sections.get(("%d. %s" % (num, title)).lower())
        if body is None:
            problems.append("field %d (%s): heading '## %d. %s' missing"
                            % (num, title, num, title))
            continue
        if not body:
            problems.append("field %d (%s): heading present but body empty"
                            % (num, title))
            continue
        if num in (6, 8, 9) and not HEX64.search(body):
            problems.append("field %d (%s): no 64-hex sha256 in body"
                            % (num, title))
        if num == 7 and not ATTEMPT.search(body):
            problems.append("field %d (%s): no '- attempt ...' entry in body"
                            % (num, title))
    return problems


def main(argv):
    if len(argv) != 2:
        print("usage: validate_manifest_chal.py ARM_DIR", file=sys.stderr)
        return 2
    manifest = Path(argv[1]) / "MANIFEST.md"
    if not manifest.is_file():
        print("LOUD-FAIL: %s does not exist" % manifest)
        return 1
    problems = validate_manifest(manifest.read_text(encoding="utf-8"))
    if problems:
        print("LOUD-FAIL: %d manifest problem(s):" % len(problems))
        for p in problems:
            print("  - %s" % p)
        return 1
    print("manifest OK: all 10 fields present and shape-valid (%s)" % manifest)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
