#!/usr/bin/env python3
"""R6 pre-registration presence check (tooth 11, judge F2 — issue #57
slice 1).

The comparison layer (build_comparison_report.py, slice 4) refuses to run
when the R6 design note's amendment history lacks the TBD-PIN /
TBD-TEMPLATE fills. This module is that check, extracted early so its
presence is itself CI-checkable from slice 1: the fills happened
BEFORE the first arm-B request (docs/r6-multi-model-design.md, amendment
history 2026-12-03), and the check asserts PRESENCE of the fill markers
in the append-only history — not a convention, a scan.

Loud refusal (PreRegistrationError) when either fill is missing.
"""

from __future__ import annotations

import re
from pathlib import Path

DESIGN_NOTE = Path(__file__).resolve().parent.parent.parent / "docs" / \
    "r6-multi-model-design.md"

# The exact fill markers the amendment history MUST carry (the fills are
# dated and describe the pinned provider / template; the scan checks the
# markers' presence AFTER the append-only header, so moving them above it
# does not count).
_HISTORY_HEADER = "## Amendment history (append-only)"
_REQUIRED_MARKERS = ("TBD-PIN FILL", "TBD-TEMPLATE FILL",
                     "Budget estimate at pin time")


class PreRegistrationError(ValueError):
    """The amendment history lacks a required pre-registration fill."""


def _amendment_history(text: str) -> str:
    idx = text.find(_HISTORY_HEADER)
    if idx < 0:
        raise PreRegistrationError(
            f"design note has no {_HISTORY_HEADER!r} section")
    return text[idx:]


def check_preregistration(text: str) -> dict:
    """Pure check over the note text: returns the found fill markers.
    Raises PreRegistrationError listing every MISSING marker (all gaps
    reported at once — no silent partial passes)."""
    history = _amendment_history(text)
    missing = [m for m in _REQUIRED_MARKERS if m not in history]
    if missing:
        raise PreRegistrationError(
            "R6 pre-registration incomplete — amendment history lacks: "
            + "; ".join(missing)
            + " (no arm-B request may run before the fills)")
    return {"markers_present": list(_REQUIRED_MARKERS)}


def assert_preregistration(design_note_path: Path | str = DESIGN_NOTE) -> dict:
    """Read the design note and enforce the fills (loud refusal)."""
    path = Path(design_note_path)
    if not path.exists():
        raise PreRegistrationError(f"design note not found: {path}")
    return check_preregistration(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    import json
    import sys
    try:
        result = assert_preregistration(sys.argv[1] if len(sys.argv) > 1
                                        else DESIGN_NOTE)
    except PreRegistrationError as e:
        print(f"PRE-REGISTRATION REFUSED: {e}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(result, sort_keys=True))
