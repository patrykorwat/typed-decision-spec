#!/usr/bin/env python3
"""R6 teeth (issue #57).

Slice 1: pre-registration presence (tooth 11). The comparison layer
refuses to run when the design note's amendment history lacks the
TBD-PIN / TBD-TEMPLATE fills (judge F2: presence checked, not
convention). Tooth 11 is discriminating both ways: the committed note
passes; a copy with either fill stripped (or with the fills placed ABOVE
the append-only header) refuses loudly.

Slice 3 (D-R6-5): per-arm calibration configs + the calibration drift
table — canonical-emit pin, drift determinism, tooth 6 (gating-
eligibility invariant guard: an elicited arm never renders eligible) and
tooth 9 in BOTH directions (judge A1/E1): a no-delta same-basis fixture
produces ZERO flags, a two-engines-shape fixture produces F3/F4 as
structural rows that are NOT counted as information-bearing.

Slice 3b (D-R6-4): per-arm metric cards — committed-card byte pins
(in-suite), gating rows from the arm's committed config + basis,
elicited-caption presence in BOTH directions, the cost-axis bridge
(discriminating fixture + independent recomputation of the committed
totals from the raw records) and the refusal battery.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_CONFORMANCE_DIR), str(_HERE),
           str(_CONFORMANCE_DIR / "eval_r3"),
           str(_CONFORMANCE_DIR / "eval_r4")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pincheck  # noqa: E402
from pincheck import PreRegistrationError  # noqa: E402
import per_arm_calibration as pac  # noqa: E402
import per_arm_cards as pcard  # noqa: E402
import select_thresholds  # noqa: E402

REPO_ROOT = _CONFORMANCE_DIR.parent
DESIGN_NOTE = REPO_ROOT / "docs" / "r6-multi-model-design.md"

RUN_A = _CONFORMANCE_DIR / "eval_r3" / "run_r3-2026-12-03"
CONFIG_A = _CONFORMANCE_DIR / "eval_r4" / "calibration_config.json"
RUN_B = _HERE / "run_r6-armB-2026-12-03"
CONFIG_B = _HERE / "calibration_config_armB-2026-12-03.json"
DRIFT = _HERE / "calibration_drift-2026-12-03.json"
COMMITTED_DATE = "2026-12-03"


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


# --- slice 3 (D-R6-5): per-arm calibration + drift table ------------------------

def test_arm_b_config_canonical_emit_and_roundtrip(tmp_path=None):
    """The per-arm config is the R4 artifact, emitted by the canonical
    path over the committed arm-B run — regeneration reproduces the
    committed bytes, and the R4 loader validates it (schema + mirror)."""
    fresh = select_thresholds.build_config_from_run(RUN_B,
                                                    _CONFORMANCE_DIR / "dataset")
    fresh_bytes = select_thresholds.config_json_bytes(fresh)
    committed = CONFIG_B.read_bytes()
    assert committed == fresh_bytes, (
        "arm-B calibration config is not reproducible from the committed "
        "run via the canonical R4 path (drift)")
    loaded = select_thresholds.load_config(CONFIG_B)
    assert loaded == json.loads(committed.decode("utf-8"))
    assert loaded["source"]["run_dir"] == RUN_B.name


def test_drift_committed_artifact_byte_identical(tmp_path=None):
    """Determinism: the committed drift artifact regenerates byte-for-byte
    from the committed inputs (renderer determinism, judge B5 — the
    renderer never calls an engine)."""
    fresh = pac.drift_json_bytes(pac.build_drift_from_paths(
        run_a=RUN_A, config_a=CONFIG_A, basis_a=pac.BASIS_DECLARED,
        run_b=RUN_B, config_b=CONFIG_B, basis_b=pac.BASIS_ELICITED,
        run_date=COMMITTED_DATE))
    assert DRIFT.read_bytes() == fresh, (
        "committed calibration drift artifact drifted from its inputs")
    # rebuild twice — identical bytes (fresh-interpreter determinism proxy)
    assert fresh == pac.drift_json_bytes(pac.build_drift_from_paths(
        run_a=RUN_A, config_a=CONFIG_A, basis_a=pac.BASIS_DECLARED,
        run_b=RUN_B, config_b=CONFIG_B, basis_b=pac.BASIS_ELICITED,
        run_date=COMMITTED_DATE))


def test_tooth9a_no_delta_same_basis_zero_flags(tmp_path=None):
    """Tooth 9 (a): a no-delta fixture — identical calibration rules on
    both sides, same confidence basis — produces ZERO flags of any kind
    (no structural rows, no computed rows, count 0)."""
    drift = pac.build_drift_from_paths(
        run_a=RUN_A, config_a=CONFIG_A, basis_a=pac.BASIS_DECLARED,
        run_b=RUN_A, config_b=CONFIG_A, basis_b=pac.BASIS_DECLARED,
        run_date=COMMITTED_DATE)
    assert drift["shape"] == pac.SHAPE_SAME_BASIS
    assert drift["flags"] == [], drift["flags"]
    assert drift["information_bearing_flag_count"] == 0
    # the rows are honest too: nothing moved
    for row in drift["rows"]:
        assert row["certification_downgrade"] is False
        assert row["rule_changed"] is False
        assert row["tau_move"] is None or row["tau_move"]["delta"] == 0


def test_tooth9b_two_engines_structural_not_information_bearing(tmp_path=None):
    """Tooth 9 (b): the two-engines-shape fixture (arm-B elicited,
    arm-A with certified contracts) produces F3/F4 as
    `structural (expected in two-engines shape)` rows and they are NOT
    counted as information-bearing flags."""
    drift = pac.build_drift_from_paths(
        run_a=RUN_A, config_a=CONFIG_A, basis_a=pac.BASIS_DECLARED,
        run_b=RUN_B, config_b=CONFIG_B, basis_b=pac.BASIS_ELICITED,
        run_date=COMMITTED_DATE)
    assert drift["shape"] == pac.SHAPE_TWO_ENGINES
    kinds = {f["flag"]: f for f in drift["flags"]}
    assert set(kinds) == {pac.F3_FLAG, pac.F4_FLAG}
    for flag in kinds.values():
        assert flag["kind"] == "structural"
        assert flag["note"] == pac.STRUCTURAL_NOTE
        assert flag["information_bearing"] is False
        assert flag["surface"], "a structural row must name its surface"
    # F3's surface = the arm-A certified contracts; F4's = every contract
    # arm-A gates (the elicited arm loses all of them, by construction)
    assert kinds[pac.F3_FLAG]["surface"] == ["tool"]
    assert kinds[pac.F4_FLAG]["surface"] == ["act", "noul", "tool"]
    assert drift["information_bearing_flag_count"] == 0


def test_tooth6_elicited_arm_never_renders_eligible(tmp_path=None):
    """Tooth 6 (invariant guard, judge E3): the gating-eligibility column
    never renders a distribution-less (elicited) arm eligible — on ANY
    contract, whatever its config entry says.  The descriptor also
    refuses a basis/disclosure mismatch in BOTH directions and an
    unknown basis."""
    drift = pac.build_drift_from_paths(
        run_a=RUN_A, config_a=CONFIG_A, basis_a=pac.BASIS_DECLARED,
        run_b=RUN_B, config_b=CONFIG_B, basis_b=pac.BASIS_ELICITED,
        run_date=COMMITTED_DATE)
    for row in drift["rows"]:
        assert row["eligibility"]["arm_B"] == pac.NOT_ELIGIBLE_NOTE, row
    # even a certified arm-B entry stays not-eligible (R1 rule is about
    # the confidence basis, not the selected tau)
    cfg_b = select_thresholds.load_config(CONFIG_B)
    tool_b = cfg_b["contracts"]["tool"]
    assert tool_b["certified"] is True
    assert pac._arm_eligibility(pac.BASIS_ELICITED, tool_b) \
        == pac.NOT_ELIGIBLE_NOTE
    # basis/disclosure mismatch refusals, both directions
    for basis, run in ((pac.BASIS_DECLARED, RUN_B),
                       (pac.BASIS_ELICITED, RUN_A)):
        try:
            pac.arm_descriptor("arm_X", run, CONFIG_A, basis)
            raise AssertionError(f"basis {basis!r} on {run.name} was accepted")
        except ValueError as e:
            assert "disclosure" in str(e) or "disagree" in str(e), e
    try:
        pac.arm_descriptor("arm_X", RUN_A, CONFIG_A, "vibes")
        raise AssertionError("an unknown basis was accepted")
    except ValueError as e:
        assert "unknown confidence basis" in str(e)


def test_drift_refusals_and_check(tmp_path=None):
    """Refusal battery: cross-arm dataset mismatch refuses; --check is
    byte-identical on the committed artifact and catches a mutated copy."""
    import json as _json
    import tempfile
    cfg_a = select_thresholds.load_config(CONFIG_A)
    other_dataset = "b" * 64
    assert other_dataset != cfg_a["source"]["dataset_sha256"]
    mutated = _json.loads(_json.dumps(cfg_a))
    mutated["source"]["dataset_sha256"] = other_dataset
    with tempfile.TemporaryDirectory(prefix="tds-eval-r6-") as td:
        bad_cfg = Path(td) / "bad_config.json"
        bad_cfg.write_bytes(select_thresholds.config_json_bytes(mutated))
        try:
            pac.build_drift_from_paths(
                run_a=RUN_A, config_a=bad_cfg, basis_a=pac.BASIS_DECLARED,
                run_b=RUN_B, config_b=CONFIG_B, basis_b=pac.BASIS_ELICITED,
                run_date=COMMITTED_DATE)
            raise AssertionError("a cross-dataset drift was accepted")
        except ValueError as e:
            assert "DIFFERENT datasets" in str(e)
        # --check on the committed artifact: clean
        drift = pac.check_drift(
            DRIFT, run_a=RUN_A, config_a=CONFIG_A,
            basis_a=pac.BASIS_DECLARED, run_b=RUN_B, config_b=CONFIG_B,
            basis_b=pac.BASIS_ELICITED, run_date=COMMITTED_DATE)
        assert drift == [], drift
        # --check catches a mutated committed copy
        mut_drift = Path(td) / "drift.json"
        obj = _json.loads(DRIFT.read_text("utf-8"))
        obj["information_bearing_flag_count"] = 7
        mut_drift.write_bytes(pac.drift_json_bytes(obj))
        drift = pac.check_drift(
            mut_drift, run_a=RUN_A, config_a=CONFIG_A,
            basis_a=pac.BASIS_DECLARED, run_b=RUN_B, config_b=CONFIG_B,
            basis_b=pac.BASIS_ELICITED, run_date=COMMITTED_DATE)
        assert len(drift) == 1 and "drift" in drift[0], drift
        # --check refuses a missing committed artifact
        drift = pac.check_drift(
            Path(td) / "nope.json", run_a=RUN_A, config_a=CONFIG_A,
            basis_a=pac.BASIS_DECLARED, run_b=RUN_B, config_b=CONFIG_B,
            basis_b=pac.BASIS_ELICITED, run_date=COMMITTED_DATE)
        assert len(drift) == 1 and "missing" in drift[0], drift


# --- slice 3b (D-R6-4): per-arm metric cards -------------------------------------

COMMITTED_CARDS = REPO_ROOT / "docs" / "reports" / "r6-comparison-2026-12-03"
DATASET_DIR = _CONFORMANCE_DIR / "dataset"


def _card_build_kwargs(label: str) -> dict:
    if label == "A":
        return dict(run_dir=RUN_A, arm_label="A",
                    confidence_basis=pac.BASIS_DECLARED, config_path=CONFIG_A)
    return dict(run_dir=RUN_B, arm_label="B",
                confidence_basis=pac.BASIS_ELICITED, config_path=CONFIG_B)


def test_arm_cards_committed_byte_identical(tmp_path=None):
    """In-suite pin: both committed cards regenerate byte-for-byte from
    the committed runs (renderer determinism, judge B5 — the card
    renderer never calls an engine)."""
    for label in ("A", "B"):
        kw = _card_build_kwargs(label)
        drift = pcard.check_card(
            kw["run_dir"], COMMITTED_DATE, COMMITTED_CARDS,
            arm_label=kw["arm_label"],
            confidence_basis=kw["confidence_basis"],
            config_path=kw["config_path"],
            dataset_dir=DATASET_DIR)
        assert drift == [], (label, drift)
        # rebuild twice — identical bytes (fresh-interpreter determinism proxy)
        fresh = pcard.build_arm_card(
            kw["run_dir"], COMMITTED_DATE, arm_label=kw["arm_label"],
            confidence_basis=kw["confidence_basis"],
            config_path=kw["config_path"], dataset_dir=DATASET_DIR,
            write=False)["files"]
        again = pcard.build_arm_card(
            kw["run_dir"], COMMITTED_DATE, arm_label=kw["arm_label"],
            confidence_basis=kw["confidence_basis"],
            config_path=kw["config_path"], dataset_dir=DATASET_DIR,
            write=False)["files"]
        assert fresh == again


def test_card_gating_rows_and_elicited_caption(tmp_path=None):
    """The card's gating rows come from the arm's committed config + the
    basis (tooth 6 inherited): arm-B never renders eligible, arm-A gates
    act/noul/tool at its config taus and score stays not_selectable.
    The elicited caption renders on confidence-reading groups (noul) and
    NOWHERE on arm-A's card."""
    card_a = json.loads((COMMITTED_CARDS / "arm_A-card.json").read_text("utf-8"))
    card_b = json.loads((COMMITTED_CARDS / "arm_B-card.json").read_text("utf-8"))
    rows_a = {r["contract"]: r for r in card_a["gating_rows"]}
    rows_b = {r["contract"]: r for r in card_b["gating_rows"]}
    assert set(rows_a) == set(rows_b) == {"act", "noul", "tool", "score"}
    for contract, row in rows_b.items():
        assert row["gating_eligibility"] == pac.NOT_ELIGIBLE_NOTE, row
    for contract in ("act", "noul", "tool"):
        assert rows_a[contract]["gating_eligibility"] == "eligible (tau=0)", \
            rows_a[contract]
    assert rows_a["score"]["gating_eligibility"] == "not eligible (not_selectable)"
    # caption both directions
    md_a = (COMMITTED_CARDS / "arm_A-card.md").read_text("utf-8")
    md_b = (COMMITTED_CARDS / "arm_B-card.md").read_text("utf-8")
    assert pcard.ELICITED_CAPTION not in md_a
    # noul groups read confidence -> captioned; act/tool do not -> not
    n_b = md_b.count(pcard.ELICITED_CAPTION)
    assert n_b == 2, f"expected exactly the two noul captions, got {n_b}"
    for head in ("### noul|test", "### noul|calibration"):
        idx = md_b.find(head)
        assert idx >= 0 and pcard.ELICITED_CAPTION in md_b[idx:idx + 600]
    for head in ("### act|test", "### tool|test", "### act|calibration",
                 "### tool|calibration"):
        idx = md_b.find(head)
        assert idx >= 0
        assert pcard.ELICITED_CAPTION not in md_b[idx:idx + 600], head


def test_cost_bridge_discriminating_and_committed_totals(tmp_path=None):
    """The bridge is discriminating: it fires ONLY on the R3 proxy
    fallback with O3-complete native usage.  The committed arm-B card's
    bridge totals are recomputed INDEPENDENTLY from the raw records (the
    test reads records.jsonl directly, never the card module); arm-A's
    card carries NO bridge (Jev usage is native to the R3 rule)."""
    # unit-level fixture: complete native usage -> exact sums
    recs = [{"usage": {"prompt_tokens": 10, "completion_tokens": 3}},
            {"usage": {"prompt_tokens": 20, "completion_tokens": 7}}]
    r3_cost = {"mode": "proxy_bytes", "n": 2}
    b = pcard.bridge_cost_axis(recs, r3_cost, decided_records=recs[:1])
    assert b["total_prompt_tokens"] == 30 and b["total_completion_tokens"] == 10
    assert b["n"] == 2 and b["decided_only"]["n"] == 1
    assert b["decided_only"]["total_prompt_tokens"] == 10
    # missing native usage in ONE record -> no bridge (proxy stands)
    recs_gap = recs + [{"usage": {"prompt_tokens": None,
                                  "completion_tokens": 5}}]
    assert pcard.bridge_cost_axis(recs_gap, r3_cost, recs_gap) is None
    # R3 already rendered tokens (Jev-shaped complete usage) -> no bridge
    assert pcard.bridge_cost_axis(recs, {"mode": "tokens", "n": 2}, recs) is None
    # empty group -> no bridge
    assert pcard.bridge_cost_axis([], r3_cost, []) is None
    # committed-data verification, independently recomputed
    card_b = json.loads((COMMITTED_CARDS / "arm_B-card.json").read_text("utf-8"))
    card_a = json.loads((COMMITTED_CARDS / "arm_A-card.json").read_text("utf-8"))
    assert card_a["bridged_cost"] == {}
    assert card_b["bridged_cost"], "arm-B usage is O3-complete: the bridge must fire"
    from run_eval import load_dataset  # the same loader metrics uses
    _, cases = load_dataset(DATASET_DIR)
    raw = [json.loads(l) for l in
           (RUN_B / "records.jsonl").read_text("utf-8").splitlines() if l.strip()]
    groups: dict = {}
    for r in raw:
        groups.setdefault((r["qtype"], cases[r["case_id"]]["split"]), []).append(r)
    assert set(card_b["bridged_cost"]) == {f"{q}|{s}" for q, s in groups}
    for (q, s), g in groups.items():
        got = card_b["bridged_cost"][f"{q}|{s}"]
        assert got["total_prompt_tokens"] == \
            sum(r["usage"]["prompt_tokens"] for r in g), (q, s)
        assert got["total_completion_tokens"] == \
            sum(r["usage"]["completion_tokens"] for r in g), (q, s)
        assert got["n"] == len(g)
        # the R3 summary the card embeds still shows the proxy fallback
        # for the same group (the bridge ADDS a row in eval_r6 only; it
        # never rewrites the R3 layer)
        assert card_b["summary"]["by_type_split"][f"{q}|{s}"]["shared"][
            "cost"]["mode"] == "proxy_bytes"


def test_card_refusals(tmp_path=None):
    """Refusal battery: an unknown basis refuses (descriptor reuse), a
    missing config refuses, and --check catches a mutated committed
    card."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="tds-eval-r6-") as td:
        try:
            pcard.build_arm_card(
                RUN_B, COMMITTED_DATE, arm_label="X",
                confidence_basis="vibes", config_path=CONFIG_B,
                dataset_dir=DATASET_DIR, out_dir=Path(td), write=False)
            raise AssertionError("an unknown basis was accepted")
        except ValueError as e:
            assert "unknown confidence basis" in str(e), e
        try:
            pcard.build_arm_card(
                RUN_B, COMMITTED_DATE, arm_label="B",
                confidence_basis=pac.BASIS_ELICITED,
                config_path=Path(td) / "nope.json",
                dataset_dir=DATASET_DIR, out_dir=Path(td), write=False)
            raise AssertionError("a missing config was accepted")
        except (FileNotFoundError, ValueError) as e:
            assert "nope.json" in str(e) or "no such file" in str(e).lower(), e
        # a mutated committed copy drifts
        mut_dir = Path(td) / "committed"
        mut_dir.mkdir()
        for name in ("arm_B-card.md", "arm_B-card.json"):
            mut_dir.joinpath(name).write_bytes(
                (COMMITTED_CARDS / name).read_bytes())
        obj = json.loads((COMMITTED_CARDS / "arm_B-card.json").read_text("utf-8"))
        obj["arm"]["label"] = "doctored"
        (mut_dir / "arm_B-card.json").write_bytes(
            pcard.render_card_json(obj).encode("utf-8"))
        kw = _card_build_kwargs("B")
        drift = pcard.check_card(
            kw["run_dir"], COMMITTED_DATE, mut_dir,
            arm_label=kw["arm_label"],
            confidence_basis=kw["confidence_basis"],
            config_path=kw["config_path"], dataset_dir=DATASET_DIR)
        assert len(drift) == 1 and "differ" in drift[0], drift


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
