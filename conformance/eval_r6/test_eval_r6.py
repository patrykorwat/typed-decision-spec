#!/usr/bin/env python3
"""R6 teeth, slice 1 (issue #57): pre-registration presence (tooth 11).

The comparison layer refuses to run when the design note's amendment
history lacks the TBD-PIN / TBD-TEMPLATE fills (judge F2: presence
checked, not convention). Tooth 11 is discriminating both ways: the
committed note passes; a copy with either fill stripped (or with the
fills placed ABOVE the append-only header) refuses loudly.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_CONFORMANCE_DIR), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pincheck  # noqa: E402
from pincheck import PreRegistrationError  # noqa: E402

REPO_ROOT = _CONFORMANCE_DIR.parent
DESIGN_NOTE = REPO_ROOT / "docs" / "r6-multi-model-design.md"


def test_preregistration_committed_note_passes(tmp_path=None):
    result = pincheck.assert_preregistration(DESIGN_NOTE)
    assert result["markers_present"] == list(pincheck._REQUIRED_MARKERS)


def test_preregistration_missing_fills_refused(tmp_path=None):
    text = DESIGN_NOTE.read_text(encoding="utf-8")
    import tempfile
    for marker in pincheck._REQUIRED_MARKERS:
        stripped = text.replace(marker, "TBD-REDACTED", 1)
        assert stripped != text  # the marker was really there
        try:
            pincheck.check_preregistration(stripped)
            raise AssertionError(f"missing {marker!r} was accepted")
        except PreRegistrationError as e:
            assert marker in str(e)
    # all fills stripped at once: every gap reported together
    bare = text
    for marker in pincheck._REQUIRED_MARKERS:
        bare = bare.replace(marker, "TBD-REDACTED", 1)
    try:
        pincheck.check_preregistration(bare)
        raise AssertionError("a fully un-filled history was accepted")
    except PreRegistrationError as e:
        for marker in pincheck._REQUIRED_MARKERS:
            assert marker in str(e)


def test_preregistration_fills_must_sit_in_the_history(tmp_path=None):
    """The scan reads only the append-only history: fills moved ABOVE the
    header (e.g. into the v1 prose) do not count."""
    text = DESIGN_NOTE.read_text(encoding="utf-8")
    idx = text.find(pincheck._HISTORY_HEADER)
    assert idx > 0
    headerless = (text[:idx] + text[idx:].replace(
        "TBD-PIN FILL", "TBD-REDACTED", 1))
    try:
        pincheck.check_preregistration(headerless)
        raise AssertionError("a fill outside the history was accepted")
    except PreRegistrationError as e:
        assert "TBD-PIN FILL" in str(e)


def test_preregistration_missing_note_refused(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory(prefix="tds-eval-r6-") as td:
        try:
            pincheck.assert_preregistration(Path(td) / "nope.md")
            raise AssertionError("a missing design note was accepted")
        except PreRegistrationError as e:
            assert "not found" in str(e)


_ALL_TESTS = [v for k, v in sorted(globals().items())
              if k.startswith("test_") and callable(v)]


def main() -> int:
    failures = 0
    for t in _ALL_TESTS:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL {t.__name__}: {e}")
        except Exception as e:
            failures += 1
            print(f"ERROR {t.__name__}: {type(e).__name__}: {e}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
