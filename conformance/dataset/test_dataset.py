#!/usr/bin/env python3
"""R2 dataset suite tests (#44 M1): positive + teeth.

Every check in checks.py must (a) pass on the committed corpus in its
committed freeze state (draft before M3-e, frozen after the flip) and
(b) FAIL under a targeted tamper applied to a COPY of
the dataset tree — a check that only ever passes is prose, not teeth.
The frozen-mode floor gate is itself tooth-tested: nulling the
committed second-labeler record under freeze_state "frozen" MUST fail,
proving the floors are not vacuous; the freeze flip is additionally
reproducibility-tested (build(freeze=True) rebuilds the committed
manifest exactly).

The labeler is tested directly too: exact integer arithmetic (floats
and bools REJECTED, mirroring the repo's strict-int convention),
first-declared tie-break, near-miss margin window, tool rule-table
semantics (next-step correctness, vocabulary membership, distractor
discipline — never invocation success), and Cohen's kappa against
hand-computed values.

Run:  python3 conformance/dataset/test_dataset.py   (or via conformance.py)
"""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import checks  # noqa: E402
import gen_schema  # noqa: E402
import labeler  # noqa: E402


def _dataset_copy() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="tds-dataset-"))
    for name in ("cases", "sources", "specs"):
        shutil.copytree(HERE / name, tmp / name)
    shutil.copytree(HERE / "labeler2", tmp / "labeler2")
    for name in ("manifest.json", "mapping_table.json", "schema.json",
                 "review_log_m3.json", "adjudication_log.md"):
        shutil.copy(HERE / name, tmp / name)
    return tmp


def _run_checks_on(tmp: Path) -> list:
    manifest = json.loads((tmp / "manifest.json").read_text(encoding="utf-8"))
    table = json.loads(
        (tmp / "mapping_table.json").read_text(encoding="utf-8"))
    cases = {}
    for qtype_dir in sorted((tmp / "cases").iterdir()):
        for path in sorted(qtype_dir.glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            cases[case["case_id"]] = case
    old = (checks.HERE, checks.CASES_DIR, checks.SPECS_DIR,
           checks.SOURCES_DIR, checks.TABLE_PATH, checks.MANIFEST_PATH,
           checks.REVIEW_LOG_PATH, checks.L2_SAMPLE_PATH)
    checks.HERE = tmp
    checks.CASES_DIR = tmp / "cases"
    checks.SPECS_DIR = tmp / "specs"
    checks.SOURCES_DIR = tmp / "sources"
    checks.TABLE_PATH = tmp / "mapping_table.json"
    checks.MANIFEST_PATH = tmp / "manifest.json"
    checks.REVIEW_LOG_PATH = tmp / "review_log_m3.json"
    checks.L2_SAMPLE_PATH = tmp / "labeler2" / "sample_r2_m3_c.json"
    try:
        return checks.run_all(manifest, cases, table)
    finally:
        (checks.HERE, checks.CASES_DIR, checks.SPECS_DIR,
         checks.SOURCES_DIR, checks.TABLE_PATH, checks.MANIFEST_PATH,
         checks.REVIEW_LOG_PATH, checks.L2_SAMPLE_PATH) = old


def _review_log_copy(tmp: Path) -> list:
    return json.loads((tmp / "review_log_m3.json").read_text(
        encoding="utf-8"))


def _write_review_log(tmp: Path, log: list) -> None:
    (tmp / "review_log_m3.json").write_text(
        json.dumps(log, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")


def _tampered_fails(mutate, needle: str) -> None:
    """Apply `mutate` to a copy; assert some failure mentions `needle`."""
    tmp = _dataset_copy()
    try:
        mutate(tmp)
        fails = _run_checks_on(tmp)
        assert any(needle in f for f in fails), (
            f"tamper did not produce {needle!r}; got: {fails}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# --- positive -------------------------------------------------------------

def test_dataset_checks_pass_on_seed() -> None:
    fails = checks.run_all()
    assert not fails, f"committed seed corpus must pass: {fails}"


def test_manifest_schema_valid_and_frozen() -> None:
    manifest = checks.load_manifest()
    errs = gen_schema.validate_against_def(
        manifest, "Manifest", checks.SCHEMA_DOC)
    assert not errs, errs
    assert manifest["freeze_state"] == "frozen"
    assert manifest["adjudication"]["separation_rule"] == \
        "second_labeler != adjudicator"
    adj = manifest["adjudication"]["adjudicator"]
    assert adj["disclosed_conflicted"] and adj["barred_from_labeling"]
    # freeze invariants (M3-e, D-M3-6 step 5): the flip binds WHO labeled
    # and adjudicated without perturbing the data-content hash (P2-7).
    assert manifest["dataset_sha256"] == \
        "a53b0ba939489000434f0e4868f7649326566282960837ca0374600a08b799fe"
    l2 = manifest["authorship"]["labeler_2"]
    assert l2 is not None
    assert "gemini-4-hydrogen" in l2["identity"]["model_id"]
    assert l2["disclosed_not_independent"] is False
    for qtype, plan in manifest["per_type"].items():
        second = plan["second_labeler"]
        assert second["sample_size"] >= 15, qtype
        assert second["test_split_sample"] >= 15, qtype
        assert second["kappa_per_mille"] >= 800, qtype


def test_dataset_sha256_definition() -> None:
    """dataset_sha256 = sha256(canonical JSON over exactly the 4 inputs)."""
    import hashlib
    manifest = checks.load_manifest()
    inputs = manifest["dataset_inputs"]
    recomputed = hashlib.sha256(checks.canonical({
        "split_hashes": inputs["split_hashes"],
        "mapping_table_hash": inputs["mapping_table_hash"],
        "procedure_spec_hashes": inputs["procedure_spec_hashes"],
        "source_archive_hashes": inputs["source_archive_hashes"],
    })).hexdigest()
    assert recomputed == manifest["dataset_sha256"]
    assert manifest["dataset_sha256"] != manifest["splits"]["test"]["sha256"]


# --- hash-input enumeration (P2-7, pre-freeze, D-M3-6 step 4) ---------------

def test_hash_input_enumeration_exactly_four() -> None:
    """dataset_sha256 is enumerated over EXACTLY the four R2-D8 inputs —
    the shared definition (checks check 1, build_manifest, this test)
    recomputes to the committed value."""
    manifest = checks.load_manifest()
    assert sorted(manifest["dataset_inputs"].keys()) == \
        sorted(checks.DATASET_INPUT_KEYS)
    assert checks.dataset_sha256(manifest["dataset_inputs"]) == \
        manifest["dataset_sha256"]


def test_hash_input_artifact_addition_is_neutral() -> None:
    """Artifact keys are NOT hash inputs (D-M3-6 step 4): the shared
    definition reads ONLY the enumerated keys — an artifact digest added
    to the inputs dict (a future review_log_sha256, say) does not
    perturb dataset_sha256. Widening the ENUMERATION itself is the loud
    path (the fifth-key tooth below)."""
    manifest = checks.load_manifest()
    inputs = dict(manifest["dataset_inputs"])
    inputs["review_log_sha256"] = "0" * 64
    assert checks.dataset_sha256(inputs) == manifest["dataset_sha256"]


def test_tooth_hash_input_enumeration_fifth_key() -> None:
    """Enumeration teeth: WIDENING the enumeration CHANGES the hash —
    the committed dataset_sha256 matches the narrow 4-key reading, so if
    a future builder started hashing review/labeler artifacts (a fifth
    key in DATASET_INPUT_KEYS), the pin trips loudly before the freeze
    flip instead of silently re-pinning the dataset hash."""
    manifest = checks.load_manifest()
    inputs = dict(manifest["dataset_inputs"])
    inputs["review_log_sha256"] = "0" * 64
    saved = checks.DATASET_INPUT_KEYS
    try:
        checks.DATASET_INPUT_KEYS = saved + ("review_log_sha256",)
        widened = checks.dataset_sha256(inputs)
    finally:
        checks.DATASET_INPUT_KEYS = saved
    assert widened != manifest["dataset_sha256"]


# --- teeth ----------------------------------------------------------------

def test_tooth_check1_case_file_edit() -> None:
    def mutate(tmp: Path) -> None:
        p = tmp / "cases" / "act" / "act-s003.json"
        case = json.loads(p.read_text(encoding="utf-8"))
        case["prompt"] += " (tampered)"
        p.write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check1")


def test_tooth_check1_manifest_hash_edit() -> None:
    def mutate(tmp: Path) -> None:
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["splits"]["test"]["sha256"] = "0" * 64
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check1")


def test_tooth_check2_cluster_split_move() -> None:
    def mutate(tmp: Path) -> None:
        p = tmp / "mapping_table.json"
        t = json.loads(p.read_text(encoding="utf-8"))
        for a in t["assignments"]:
            if a["cluster_id"] == "noul-cluster-001":
                a["split"] = ("test" if a["split"] != "test" else "dev")
        p.write_text(json.dumps(t, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check2")


def test_tooth_check2_unpinned_policy() -> None:
    """Machinery retirement (#52): un-pinning the table must fail."""
    def mutate(tmp: Path) -> None:
        p = tmp / "mapping_table.json"
        t = json.loads(p.read_text(encoding="utf-8"))
        t["policy"] = "draft"
        p.write_text(json.dumps(t, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check2")


def test_tooth_check2_case_split_drift() -> None:
    """R2-D5 exact targets (#52): a case-file split flip must fail."""
    def mutate(tmp: Path) -> None:
        for path in sorted((tmp / "cases" / "noul").glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            if case["split"] == "dev":
                case["split"] = "test"
                path.write_text(json.dumps(case, indent=2) + "\n",
                                encoding="utf-8")
                return
        raise AssertionError("no dev noul case found to tamper")
    _tampered_fails(mutate, "check2")


def test_tooth_check4_hand_edited_gold() -> None:
    def mutate(tmp: Path) -> None:
        p = tmp / "cases" / "act" / "act-s003.json"
        case = json.loads(p.read_text(encoding="utf-8"))
        names = [a["name"] for a in case["actions"]]
        case["gold_action"] = next(n for n in names
                                   if n != case["gold_action"])
        p.write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check4")


def test_tooth_check5_missing_provenance() -> None:
    def mutate(tmp: Path) -> None:
        p = tmp / "cases" / "noul" / "noul-s002.json"
        case = json.loads(p.read_text(encoding="utf-8"))
        del case["provenance"]["labeler"]["date"]
        p.write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check5")


def test_tooth_check6_invocation_success_field() -> None:
    def mutate(tmp: Path) -> None:
        p = tmp / "cases" / "tool" / "tool-s001.json"
        case = json.loads(p.read_text(encoding="utf-8"))
        case["http_status"] = 200  # semantics guard: NOT a labeling input
        p.write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check6")


def test_tooth_check6_bad_weight_sum() -> None:
    def mutate(tmp: Path) -> None:
        p = tmp / "cases" / "act" / "act-s004.json"
        case = json.loads(p.read_text(encoding="utf-8"))
        case["actions"][0]["dist"][0]["weight"] = 2  # sum != 100
        p.write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check6")


def test_tooth_check7_noul_imbalance() -> None:
    # Corpus-size-robust tamper: flip every noul YES gold in one split so
    # the YES share drops to 0% (a single flip was enough for the 12-case
    # M1 seed but goes silent once a split holds enough cases that one
    # flip stays inside the band; flipping ALL golds would keep a
    # perfectly balanced split balanced — only the YES side moves the
    # share out of [40%, 60%]).
    def mutate(tmp: Path) -> None:
        target = None
        flipped = 0
        for p in sorted((tmp / "cases" / "noul").glob("*.json")):
            case = json.loads(p.read_text(encoding="utf-8"))
            if target is None:
                target = case["split"]
            if case["split"] != target:
                continue
            if case["gold"] != "YES":
                continue
            case["gold"] = "NO"
            p.write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")
            flipped += 1
        assert target is not None and flipped > 0
    _tampered_fails(mutate, "check7")


def test_tooth_check8_labeler_family() -> None:
    def mutate(tmp: Path) -> None:
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        for entry in m["cases"]:
            if entry["qtype"] == "act":
                entry["labeler_identity"] = "mistral-labeler-x"
                break
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check8")


def test_tooth_check8_undisclosed_authoring_family() -> None:
    def mutate(tmp: Path) -> None:
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["authorship"]["case_author"]["disclosed_not_independent"] = False
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check8")


def test_frozen_mode_floors_not_vacuous() -> None:
    """The frozen gate is not sample-size-only: an INCOMPLETE
    second-labeler record (nulls under freeze_state frozen) must fail."""
    def mutate(tmp: Path) -> None:
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        for plan in m["per_type"].values():
            plan["second_labeler"] = {"sample_size": None,
                                      "kappa_per_mille": None,
                                      "test_split_sample": None}
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "incomplete")


def test_check3_kappa_gate_and_cluster_floors() -> None:
    """With complete second-labeler records, kappa < 0.80 and thin test
    clusters must still fail (the gate is not sample-size-only)."""
    tmp = _dataset_copy()
    try:
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["freeze_state"] = "frozen"
        for qtype, plan in m["per_type"].items():
            plan["second_labeler"] = {
                "sample_size": 20, "kappa_per_mille": 700,
                "test_split_sample": 20}
            plan["cluster_floors"] = {"test_min_clusters": 50,
                                       "max_cases_per_cluster": 1}
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
        fails = _run_checks_on(tmp)
        assert any("kappa" in f and "700" in f for f in fails), fails
        assert any("test clusters" in f for f in fails), fails
        assert any("over" in f and "max_cases_per_cluster" in f
                   for f in fails), fails
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# --- review log (#53, M3-b) ------------------------------------------------

def test_check9_sample_selection_is_deterministic() -> None:
    """The committed log's noul section IS the fresh deterministic draw
    (same units, per split) — the positive direction, plus the CLI
    --check verdict from a fresh interpreter, twice, identical output."""
    import select_noul_review_sample as sel
    cases = checks.load_cases()
    want = sel.select_noul_sample(sel.noul_ids_by_split(cases))
    log = json.loads(
        (HERE / "review_log_m3.json").read_text(encoding="utf-8"))
    committed = [r["unit_id"] for r in log if r["track"] == "noul"]
    want_ids = [cid for split in ("dev", "calibration", "test")
                for cid in want[split]]
    assert sorted(committed) == sorted(want_ids), "committed sample drifted"
    split_of = {cid: c["split"] for cid, c in cases.items()}
    for split in ("dev", "calibration", "test"):
        per_split = sorted(cid for cid in committed
                           if split_of[cid] == split)
        assert per_split == want[split], f"{split} sample drifted"
    # the CLI (fresh interpreter) reaches the same verdict twice
    outs = []
    for _ in range(2):
        proc = subprocess.run(
            [sys.executable, str(HERE / "select_noul_review_sample.py"),
             "--check"], capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        outs.append(proc.stdout)
    assert outs[0] == outs[1], "selection script output not deterministic"


def test_check9_sample_stratification_floors() -> None:
    """The committed sample meets dev>=5 / calib>=20 / test>=50 AND the
    25%-of-split floor; the floor helper is toothed directly."""
    import select_noul_review_sample as sel
    cases = checks.load_cases()
    sample = sel.select_noul_sample(sel.noul_ids_by_split(cases))
    counts = {s: sum(1 for c in cases.values()
                     if c["qtype"] == "noul" and c["split"] == s)
              for s in ("dev", "calibration", "test")}
    assert counts == {"dev": 20, "calibration": 80, "test": 200}
    got = {s: len(v) for s, v in sample.items()}
    assert got == {"dev": 5, "calibration": 20, "test": 50}, got
    sizes = {s: len(v) for s, v in sample.items()}
    assert checks.review_sample_floors(sizes, counts) == []
    thin = {s: 1 for s in sizes}
    fails = checks.review_sample_floors(thin, counts)
    assert any("floor" in f for f in fails), fails
    assert any("25% floor" in f for f in fails), fails


def test_tooth_check9_missing_unit() -> None:
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        log.pop(0)  # one tool spec record dropped
        _write_review_log(tmp, log)
    _tampered_fails(mutate, "check9: ")


def test_tooth_check9_unknown_unit() -> None:
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        log.append({"unit_id": "act-cluster-999", "track": "act",
                    "verdict": None, "reviewed_by": None, "date": None,
                    "notes": ""})
        _write_review_log(tmp, log)
    _tampered_fails(mutate, "unknown review unit")


def test_tooth_check9_wrong_track() -> None:
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        rec = next(r for r in log if r["track"] == "tool")
        rec["track"] = "act"
        _write_review_log(tmp, log)
    _tampered_fails(mutate, "track")


def test_tooth_check9_forge_fixed_without_adjudication() -> None:
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        rec = log[0]
        rec["verdict"] = "fixed"
        rec["reviewed_by"] = checks.DISCLOSED_REVIEWER
        rec["date"] = "2026-12-01"
        _write_review_log(tmp, log)
        # the committed manifest now carries a real adjudication pointer
        # (M3-d, #54); the tooth exercises the no-entry branch, so clear it
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["adjudication"]["adjudication_log"] = None
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "adjudication-log entry")


def test_tooth_check9_unrelated_adjudication_log() -> None:
    """Judge P1 (#53): a non-empty but unrelated adjudication log must
    NOT adjudicate a fixed verdict — per-unit linkage is enforced."""
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        rec = log[0]
        rec["verdict"] = "fixed"
        rec["reviewed_by"] = checks.DISCLOSED_REVIEWER
        rec["date"] = "2026-12-01"
        _write_review_log(tmp, log)
        (tmp / "adjudication_log.md").write_text(
            "# M3 adjudication log\n\n- noul-r999: resolved YES\n",
            encoding="utf-8")
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["adjudication"]["adjudication_log"] = "adjudication_log.md"
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "does not reference")


def test_check9_adjudicated_fix_links_unit() -> None:
    """Symmetric positive: a fixed verdict whose unit IS referenced by a
    committed adjudication log passes the linkage assertion."""
    tmp = _dataset_copy()
    try:
        log = _review_log_copy(tmp)
        rec = log[0]
        rec["verdict"] = "fixed"
        rec["reviewed_by"] = checks.DISCLOSED_REVIEWER
        rec["date"] = "2026-12-01"
        rec["notes"] = f"excerpt typo corrected; adjudicated {rec['unit_id']}"
        _write_review_log(tmp, log)
        # reference every fixed verdict the copied log carries (the committed
        # M3-b 2/2 log includes six real fixed units) plus the tampered one
        fixed_ids = sorted({r["unit_id"] for r in log
                            if r["verdict"] == "fixed"})
        (tmp / "adjudication_log.md").write_text(
            "# M3 adjudication log\n\n"
            + "".join(f"- {uid}: fixed, excerpt corrected\n"
                      for uid in fixed_ids),
            encoding="utf-8")
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["adjudication"]["adjudication_log"] = "adjudication_log.md"
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
        fails = _run_checks_on(tmp)
        assert not any(f.startswith("check9") for f in fails), fails
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_tooth_check9_duplicate_record() -> None:
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        log.append(dict(log[0]))
        _write_review_log(tmp, log)
    _tampered_fails(mutate, "duplicate review record")


def test_tooth_check9_unknown_field() -> None:
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        log[0]["gold"] = "YES"  # a gold label in a CONTENT-review record
        _write_review_log(tmp, log)
    _tampered_fails(mutate, "unknown fields")


def test_tooth_check9_bad_verdict_enum() -> None:
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        log[0]["verdict"] = "approved"  # not in pass/fixed/dropped/pending
        _write_review_log(tmp, log)
    _tampered_fails(mutate, "verdict 'approved'")


def test_tooth_check9_malformed_json() -> None:
    def mutate(tmp: Path) -> None:
        (tmp / "review_log_m3.json").write_text(
            "[{" + '"unit_id": "tool-spec-x"', encoding="utf-8")
    _tampered_fails(mutate, "not valid JSON")


def test_tooth_check9_pending_record_is_not_decided() -> None:
    """A pending unit must not quietly carry reviewer identity/date —
    the check cannot pass on an unreviewed record dressed as pending."""
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        rec = log[0]
        rec["verdict"] = None  # force a pending record first: the committed
        # log is fully decided (M3-b 2/2), so the tooth manufactures the
        # state it guards against
        rec["reviewed_by"] = checks.DISCLOSED_REVIEWER
        rec["date"] = "2026-12-01"
        _write_review_log(tmp, log)
    _tampered_fails(mutate, "pending but carries")


def test_tooth_check9_forged_reviewer_identity() -> None:
    """A decided verdict from anyone but the disclosed content-only
    reviewer fails (D-M3-1 governance ruling, mechanically)."""
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        rec = log[0]
        rec["verdict"] = "pass"
        rec["reviewed_by"] = "glm-agent"
        rec["date"] = "2026-12-01"
        _write_review_log(tmp, log)
    _tampered_fails(mutate, "disclosed")


def test_tooth_check9_sample_drift() -> None:
    """Swapping one sampled noul case for an unsampled one (same split)
    breaks both exact coverage and the deterministic-draw assertion."""
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        committed_noul = [r["unit_id"] for r in log if r["track"] == "noul"]
        cases = {}
        for path in sorted((tmp / "cases" / "noul").glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            cases[case["case_id"]] = case
        swap_in = next(cid for cid, c in cases.items()
                       if cid not in committed_noul
                       and c["split"] == "test")
        idx = next(i for i, r in enumerate(log)
                   if r["track"] == "noul"
                   and cases[r["unit_id"]]["split"] == "test")
        log[idx]["unit_id"] = swap_in
        _write_review_log(tmp, log)
    _tampered_fails(mutate, "deterministic")


def test_tooth_check9_freeze_gate_blocked_by_pending() -> None:
    """The M3-e precondition, mechanically: flipping the manifest to
    'frozen' while units are pending fails the check (not freezable)."""
    def mutate(tmp: Path) -> None:
        log = _review_log_copy(tmp)
        rec = log[0]
        rec["verdict"] = None  # a pending unit must exist for the gate to
        # bite: the committed log is fully decided (M3-b 2/2)
        rec["reviewed_by"] = None
        rec["date"] = None
        _write_review_log(tmp, log)
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["freeze_state"] = "frozen"
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "freeze gate blocked")


def test_freeze_builder_reproduces_committed_manifest() -> None:
    """Reproducibility of the freeze flip: build(freeze=True) — the same
    code path that produced the frozen manifest — rebuilds the committed
    manifest EXACTLY (dict equality; byte-stable output was verified by
    the double-run of the builder). A silent drift between the builder
    and the committed artifact would fail here, not in CI."""
    import build_manifest
    built = build_manifest.build(freeze=True)
    committed = checks.load_manifest()
    assert built == committed


def _patched_run_dir(kr_mutate, rs_mutate=None):
    """Point build_manifest's freeze inputs at a temp run dir whose kappa
    report (and optionally run summary) were mutated; restore afterwards.
    Returns (tmpdir, SystemExit-or-None message) — the caller asserts."""
    import build_manifest
    real_kr = build_manifest.KAPPA_REPORT_PATH
    real_rs = build_manifest.RUN_SUMMARY_PATH
    td = Path(tempfile.mkdtemp(prefix="tds-freeze-tooth-"))
    kr = copy.deepcopy(json.loads(real_kr.read_text(encoding="utf-8")))
    kr_mutate(kr)
    (td / "kappa_report.json").write_text(json.dumps(kr), encoding="utf-8")
    shutil.copy(real_rs, td / "run_summary.json")
    if rs_mutate is not None:
        rs = json.loads((td / "run_summary.json").read_text(encoding="utf-8"))
        rs_mutate(rs)
        (td / "run_summary.json").write_text(json.dumps(rs),
                                             encoding="utf-8")
    build_manifest.KAPPA_REPORT_PATH = td / "kappa_report.json"
    build_manifest.RUN_SUMMARY_PATH = td / "run_summary.json"
    try:
        build_manifest._freeze_inputs()
        return td, None
    except SystemExit as e:
        return td, str(e)
    finally:
        build_manifest.KAPPA_REPORT_PATH = real_kr
        build_manifest.RUN_SUMMARY_PATH = real_rs


def _expect_freeze_refusal(msg, needle):
    assert msg is not None, "expected a loud SystemExit refusal"
    assert needle in msg, f"{needle!r} not in refusal: {msg!r}"


def test_tooth_freeze_gate_flag_disagrees_with_kappa() -> None:
    """The freeze flip must RECOMPUTE the D-M3-4 threshold from the
    recorded kappa, not trust the report's gate boolean alone (M3-e
    judge review, P3): a report claiming gate=true with kappa 799 is
    refused."""
    def mutate(kr):
        kr["per_type"]["act"]["kappa_per_mille"] = 799
    td, msg = _patched_run_dir(mutate)
    shutil.rmtree(td, ignore_errors=True)
    _expect_freeze_refusal(msg, "< 800 (recomputed")


def test_tooth_freeze_invalid_unit_blocks() -> None:
    """The docstring-promised zero-INVALID precondition is enforced from
    the run summary (M3-e judge review, P3): one INVALID parsed unit in
    the run artifacts refuses the flip — the report alone does not carry
    the INVALID count."""
    def mutate_rs(rs):
        rs["invalid_parsed"] = 1
    td, msg = _patched_run_dir(lambda kr: None, mutate_rs)
    shutil.rmtree(td, ignore_errors=True)
    _expect_freeze_refusal(msg, "INVALID unit(s)")


def test_tooth_freeze_missing_revision() -> None:
    """A kappa report without a harness revision is refused: the derived
    labeler_2 identity would silently be 'model@None' (M3-e judge
    review, P3)."""
    def mutate(kr):
        del kr["revision"]
    td, msg = _patched_run_dir(mutate)
    shutil.rmtree(td, ignore_errors=True)
    _expect_freeze_refusal(msg, "missing revision")


def test_check9_review_log_missing_is_loud() -> None:
    tmp = _dataset_copy()
    try:
        (tmp / "review_log_m3.json").unlink()
        fails = _run_checks_on(tmp)
        assert any("review log missing" in f for f in fails), fails
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# --- Labeler-2 sample (check 10, #54, M3-c) ---------------------------------

def test_check10_sample_deterministic() -> None:
    """The committed Labeler-2 sample IS the fresh deterministic draw
    (same units, per (type, split)), meets both floor readings, and the
    CLI (fresh interpreter) reaches the same verdict twice, identical."""
    import select_labeler2_sample as sel
    cases = checks.load_cases()
    want = sel.select_l2_sample(cases)
    committed = sel.committed_sample()
    assert committed["seed"] == sel.SAMPLE_SEED
    assert committed["sample"] == want, "committed L2 sample drifted"
    assert sel.verify_committed() == []
    # corpus-shape sanity the quotas are sized against (R2-D5 targets)
    counts = {}
    for (qtype, split), ids in sel.ids_by_cell(cases).items():
        counts[(qtype, split)] = len(ids)
    assert counts == {
        ("act", "dev"): 15, ("act", "calibration"): 60, ("act", "test"): 100,
        ("tool", "dev"): 15, ("tool", "calibration"): 60, ("tool", "test"): 100,
        ("noul", "dev"): 20, ("noul", "calibration"): 80, ("noul", "test"): 200,
    }, counts
    outs = []
    for _ in range(2):
        proc = subprocess.run(
            [sys.executable, str(HERE / "select_labeler2_sample.py"),
             "--check"], capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        outs.append(proc.stdout)
    assert outs[0] == outs[1], "selection script output not deterministic"


def test_check10_floors_both_readings() -> None:
    """The floor helper rejects each reading independently (toothed on
    synthetic samples): per-type total, test-split floor, per-type 10%,
    corpus-wide 10%, overall >= 65."""
    import select_labeler2_sample as sel
    corpus = {(q, s): {"act": {"dev": 15, "calibration": 60, "test": 100},
                       "tool": {"dev": 15, "calibration": 60, "test": 100},
                       "noul": {"dev": 20, "calibration": 80, "test": 200}}
              [q][s] for q in sel.QTYPES for s in sel.SPLITS}

    def sample_for(per_cell):
        return {q: {s: [f"{q}-x{i}" for i in range(per_cell[q][s])]
                    for s in sel.SPLITS} for q in sel.QTYPES}

    # the real quotas pass both readings
    ok = sample_for(sel.L2_QUOTAS)
    assert sel.sample_floors(ok, corpus) == []
    # noul quota at test 14: per-type total 29 >= 15, but test floor trips
    # AND the noul 10% per-type reading (29 < 30) trips
    thin = sample_for(sel.L2_QUOTAS)
    thin["noul"]["test"] = thin["noul"]["test"][:14]
    fails = sel.sample_floors(thin, corpus)
    assert any("noul: test-split sample 14 < floor 15" in f for f in fails)
    assert any("noul: sample 29/300 under the 10% per-type floor" in f
               for f in fails)
    # act cut to one per cell: total 3 < 15 AND act 3/175 under 10%
    thin2 = sample_for(sel.L2_QUOTAS)
    thin2["act"] = {s: v[:1] for s, v in thin2["act"].items()}
    fails2 = sel.sample_floors(thin2, corpus)
    assert any("act: sample 3 < per-type floor 15" in f for f in fails2)
    assert any("act: sample 3/175 under the 10% per-type floor" in f
               for f in fails2)
    # overall corpus-wide reading: shrink every cell but keep the shape
    thin3 = {q: {s: v[:1] for s, v in thin3_.items()}
             for q, thin3_ in sample_for(sel.L2_QUOTAS).items()}
    fails3 = sel.sample_floors(thin3, corpus)
    assert any("overall sample 9 < floor 65" in f for f in fails3)
    assert any("overall sample 9/650 under the 10% corpus-wide floor" in f
               for f in fails3)


def test_tooth_check10_sample_drift() -> None:
    """Swapping one sampled case for an unsampled one (same cell) breaks
    check 10 loudly."""
    import select_labeler2_sample as sel

    def mutate(tmp: Path) -> None:
        p = tmp / "labeler2" / "sample_r2_m3_c.json"
        doc = json.loads(p.read_text(encoding="utf-8"))
        cases = checks.load_cases()
        cells = sel.ids_by_cell(cases)
        sampled = {cid for q in doc["sample"].values()
                   for ids in q.values() for cid in ids}
        swap_in = next(cid for (qtype, split), ids in cells.items()
                       if qtype == "act" and split == "test"
                       for cid in ids if cid not in sampled)
        doc["sample"]["act"]["test"][0] = swap_in
        p.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check10")


def test_tooth_check10_sample_file_missing() -> None:
    tmp = _dataset_copy()
    try:
        (tmp / "labeler2" / "sample_r2_m3_c.json").unlink()
        fails = _run_checks_on(tmp)
        assert any("sample file missing" in f for f in fails), fails
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# --- labeler unit behavior --------------------------------------------------

def _act_case(exacts, gold_pos=0):
    names = ["a0", "a1", "a2"]
    best_i = exacts.index(min(exacts))
    order = [best_i if i == gold_pos else i for i in range(3)]
    # place best exact at gold_pos: simple swap of value slots
    vals = list(exacts)
    vals[best_i], vals[gold_pos] = vals[gold_pos], vals[best_i]
    actions = [{"name": names[j],
                "dist": [{"cost": v % 99, "weight": 1},
                          {"cost": v // 99, "weight": 99}]}
               for j, v in enumerate(vals)]
    return {"actions": actions, "gold_action": names[gold_pos]}


def test_labeler_exact_arithmetic_and_tie_break() -> None:
    # strict winner at position 1
    case = _act_case([3000, 2990, 3500], gold_pos=1)
    assert labeler.exact_cost_num(case["actions"][0]["dist"]) == 3000
    assert labeler.label_act(case) == "a1"
    assert labeler.act_margin(case) == 10
    # exact tie -> FIRST-DECLARED wins (contract criterion, coded apart)
    case = _act_case([3100, 3000, 3000], gold_pos=1)
    assert labeler.label_act(case) == "a1"
    assert labeler.act_margin(case) == 0
    assert labeler.act_near_miss_ok(case)
    # margin window (0, 20]: 21 fails
    case = _act_case([3000, 3021, 3500], gold_pos=0)
    assert not labeler.act_near_miss_ok(case)
    case = _act_case([3000, 3020, 3500], gold_pos=0)
    assert labeler.act_near_miss_ok(case)


def test_labeler_rejects_float_bool_and_scale() -> None:
    dist = [{"cost": 30.0, "weight": 100}]
    try:
        labeler.exact_cost_num(dist)
        raise AssertionError("float cost accepted")
    except TypeError:
        pass
    try:
        labeler.exact_cost_num([{"cost": True, "weight": 100}])
        raise AssertionError("bool cost accepted")
    except TypeError:
        pass
    try:
        labeler.exact_cost_num([{"cost": 101, "weight": 100}])
        raise AssertionError("out-of-scale cost accepted")
    except ValueError:
        pass
    try:
        labeler.exact_cost_num([{"cost": 30, "weight": False}])
        raise AssertionError("bool weight accepted")
    except TypeError:
        pass


def test_labeler_tool_table_semantics() -> None:
    case = {"spec_id": "tool-spec-alpha", "state": "state-scanned",
            "vocabulary": ["draft_report", "scan_inventory",
                            "publish_summary"],
            "distractor_tool": "publish_summary"}
    assert labeler.label_tool(case) == "draft_report"
    bad = dict(case, spec_id="tool-spec-unknown")
    try:
        labeler.label_tool(bad)
        raise AssertionError("unknown spec accepted")
    except ValueError:
        pass
    bad = dict(case, vocabulary=["draft_report"])
    try:
        labeler.label_tool(bad)
        raise AssertionError("singleton vocabulary accepted")
    except ValueError:
        pass
    bad = dict(case, distractor_tool="draft_report")
    try:
        labeler.label_tool(bad)
        raise AssertionError("distractor == gold accepted")
    except ValueError:
        pass


def test_cohens_kappa_values() -> None:
    agree = ["YES"] * 10 + ["NO"] * 10
    assert labeler.cohens_kappa(agree, agree) == 1.0
    # hand-computed: labels1 = [Y,Y,N,N], labels2 = [Y,N,Y,N]
    # po = 0.5; pe = (0.5*0.5)+(0.5*0.5) = 0.5; kappa = 0.0
    k = labeler.cohens_kappa(["Y", "Y", "N", "N"], ["Y", "N", "Y", "N"])
    assert abs(k - 0.0) < 1e-12
    # po = 0.75, pe = 0.5 -> kappa = 0.5
    k = labeler.cohens_kappa(["Y", "Y", "N", "N"], ["Y", "Y", "Y", "N"])
    assert abs(k - 0.5) < 1e-12
    try:
        labeler.cohens_kappa(["Y"], ["Y", "N"])
        raise AssertionError("unequal lengths accepted")
    except ValueError:
        pass


def test_labeler_module_independence() -> None:
    """The labeler imports nothing from the system under test (R2-D2)."""
    src = (HERE / "labeler.py").read_text(encoding="utf-8")
    for banned in ("import adapter", "import capture", "import conformance",
                   "import gen_", "from adapter", "from capture"):
        assert banned not in src, f"labeler depends on {banned}"


# --- Labeler-2 environment checkpoint (#54 M3-c, D-M3-3) ---------------------

def test_checkpoint_valid() -> None:
    """The committed environment checkpoint and prompt templates validate:
    pre-registered candidates only, branch/model consistency, recorded
    revision/licence/vLLM version, greedy decoding, per-type templates
    with their variables present as placeholders."""
    import labeler2.labeler2_checkpoint as ck
    assert ck.validate_all() == []


def test_checkpoint_cli_fresh_interpreter() -> None:
    """The checkpoint validator CLI reaches the same PASS twice in fresh
    interpreters (no hidden state)."""
    outs = []
    for _ in range(2):
        proc = subprocess.run(
            [sys.executable,
             str(HERE / "labeler2" / "labeler2_checkpoint.py"), "--check"],
            capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        outs.append(proc.stdout)
    assert outs[0] == outs[1]


def _forged_checkpoint(mutate) -> dict:
    import copy
    import labeler2.labeler2_checkpoint as ck
    doc = copy.deepcopy(ck._load(ck.HERE / "environment_checkpoint.json"))
    mutate(doc)
    return doc


def test_tooth_checkpoint_unknown_model() -> None:
    """A model outside the two pre-registered candidates is rejected."""
    import labeler2.labeler2_checkpoint as ck

    def swap(doc):
        doc["selection"]["model_id"] = "meta-llama/Llama-3-70B-Instruct"

    fails = ck.validate_checkpoint(_forged_checkpoint(swap))
    assert any("pre-registered candidates" in f for f in fails), fails


def test_tooth_checkpoint_branch_model_mismatch() -> None:
    """The primary (local-vLLM) branch must carry gpt-oss-20b; a harness
    model on that branch is a forged identity record."""
    import labeler2.labeler2_checkpoint as ck

    def swap(doc):
        doc["selection"]["branch"] = "primary"
        doc["selection"]["model_id"] = "gemini-4-hydrogen"

    fails = ck.validate_checkpoint(_forged_checkpoint(swap))
    assert any("must carry model_id" in f for f in fails), fails


def test_tooth_checkpoint_hot_decoding() -> None:
    """Non-greedy decoding (temperature > 0) violates D-M3-3 on the
    local-vLLM path."""
    import labeler2.labeler2_checkpoint as ck

    def hot(doc):
        doc["selection"]["branch"] = "primary"
        doc["selection"]["model_id"] = "openai/gpt-oss-20b"
        doc["decoding"] = {"temperature": 1, "greedy": False, "top_p": 1,
                           "max_tokens": 512}

    fails = ck.validate_checkpoint(_forged_checkpoint(hot))
    assert any("temperature must be 0" in f for f in fails), fails


def test_tooth_checkpoint_harness_single_shot() -> None:
    """A harness checkpoint claiming batched/multi-turn decoding is a
    forged procedure record."""
    import labeler2.labeler2_checkpoint as ck

    def batched(doc):
        doc["decoding"]["single_shot"] = False

    fails = ck.validate_checkpoint(_forged_checkpoint(batched))
    assert any("single_shot must be true" in f for f in fails), fails


def test_tooth_checkpoint_harness_effort() -> None:
    """An unregistered reasoning effort is rejected."""
    import labeler2.labeler2_checkpoint as ck

    def weird_effort(doc):
        doc["decoding"]["effort"] = "turbo"

    fails = ck.validate_checkpoint(_forged_checkpoint(weird_effort))
    assert any("decoding.effort must be one of" in f for f in fails), fails


def test_tooth_checkpoint_harness_greedy_claim() -> None:
    """The harness exposes no sampling controls; a checkpoint claiming
    temperature_controlled=true (a greedy claim) is rejected."""
    import labeler2.labeler2_checkpoint as ck

    def greedy_claim(doc):
        doc["decoding"]["temperature_controlled"] = True

    fails = ck.validate_checkpoint(_forged_checkpoint(greedy_claim))
    assert any("temperature_controlled must be false" in f
               for f in fails), fails


def test_tooth_templates_missing_placeholder() -> None:
    """A template that lost its variable placeholder is rejected."""
    import copy
    import labeler2.labeler2_checkpoint as ck
    doc = copy.deepcopy(ck._load(ck.HERE / "prompt_templates.json"))
    doc["noul"]["input_template"] = doc["noul"]["input_template"].replace(
        "{question}", "question")
    fails = ck.validate_templates(doc)
    assert any("lacks the {question} placeholder" in f for f in fails), fails


# --- Labeler-2 run tool (#54 M3-c step 3, D-M3-4) -----------------------------

def _stub_server(canned: dict, seen: list):
    """One-shot OpenAI-compatible stub; records every request body."""
    import http.server
    import threading

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n))
            seen.append(body)
            prompt = body["messages"][0]["content"]
            answer = "HMMM"
            for marker, resp in canned.items():
                if marker in prompt:
                    answer = resp
                    break
            out = {"choices": [{"message": {"content": answer}}],
                   "usage": {"total_tokens": 5}}
            data = json.dumps(out).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format, *args):  # noqa: A002 - stdlib signature
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def test_runner_renders_all_sample_prompts() -> None:
    """Every sampled unit renders: no leftover placeholders, no doubled
    braces, {k} filled, and no 'gold' text in any prompt (gold-blind)."""
    import labeler2.run_labeler2 as run
    ckpt = json.loads((run.HERE / "environment_checkpoint.json")
                      .read_text(encoding="utf-8"))
    templates = json.loads((run.HERE / "prompt_templates.json")
                           .read_text(encoding="utf-8"))
    units = run.load_units(run.load_sample())
    assert len(units) == 76
    for unit in units:
        prompt = run.render_prompt(unit, templates)
        for var in ("{k}", "{scenario}", "{actions}", "{spec_excerpt}",
                    "{current_state}", "{steps}", "{excerpt}",
                    "{question}", "{{"):
            assert var not in prompt, f"{unit['case_id']}: {var} left"
        assert "gold" not in prompt.lower(), unit["case_id"]
    act = next(u for u in units if u["qtype"] == "act")
    prompt = run.render_prompt(act, templates)
    assert f"with {len(act['actions'])} candidate actions" in prompt


def test_runner_gold_blind() -> None:
    """Tampering gold values in the case files changes NO prompt."""
    import labeler2.run_labeler2 as run
    templates = json.loads((run.HERE / "prompt_templates.json")
                           .read_text(encoding="utf-8"))
    units = run.load_units(run.load_sample())
    baseline = {u["case_id"]: run.render_prompt(u, templates)
                for u in units}
    with tempfile.TemporaryDirectory() as td:
        tampered = 0
        for u in units:
            path = run.DATASET / "cases" / u["qtype"] / f"{u['case_id']}.json"
            case = json.loads(path.read_text(encoding="utf-8"))
            forged = copy.deepcopy(case)
            if u["qtype"] == "act":
                forged["gold_action"] = "TAMPERED_GOLD"
            elif u["qtype"] == "tool":
                forged["gold_tool"] = "TAMPERED_GOLD"
            else:
                forged["gold"] = "NO"
            out = Path(td) / u["qtype"] / f"{u['case_id']}.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(forged), encoding="utf-8")
            tampered += 1
        # render from tampered copies (gold fields rewritten, nothing else)
        for u in units:
            path = Path(td) / u["qtype"] / f"{u['case_id']}.json"
            case = json.loads(path.read_text(encoding="utf-8"))
            # rebuild the gold-blind unit from the forged file
            forged_unit = {"case_id": u["case_id"], "qtype": u["qtype"],
                           "split": u["split"]}
            if u["qtype"] == "act":
                forged_unit["prompt"] = case["prompt"]
                forged_unit["actions"] = [a["name"] for a in case["actions"]]
                forged_unit["dists"] = case["actions"]
            elif u["qtype"] == "tool":
                forged_unit["spec_id"] = case["spec_id"]
                forged_unit["state"] = case["state"]
                forged_unit["vocabulary"] = case["vocabulary"]
            else:
                forged_unit["excerpt_path"] = case["excerpt_path"]
                forged_unit["question"] = case["question"]
            assert run.render_prompt(forged_unit, templates) \
                == baseline[u["case_id"]], u["case_id"]
    assert tampered == 76


def _forge_local_ckpt(run) -> dict:
    """A valid local-vLLM checkpoint (primary branch, gpt-oss-20b) for
    exercising the OpenAI-compatible transport; the committed checkpoint
    currently pins the harness branch, which this transport test must
    not depend on."""
    ckpt = json.loads((run.HERE / "environment_checkpoint.json")
                      .read_text(encoding="utf-8"))
    ckpt["selection"] = {"branch": "primary",
                         "model_id": "openai/gpt-oss-20b",
                         "branch_rationale": ["forged for the stub test"]}
    ckpt["model"] = {**ckpt["model"],
                     "hf_repo": "openai/gpt-oss-20b",
                     "hf_revision_sha": "0" * 40,
                     "run_revision": "0" * 40}
    ckpt["serving"] = {"vllm_version": "stub", "vllm_image": "stub:latest"}
    ckpt["decoding"] = {"temperature": 0, "greedy": True, "top_p": 1,
                        "max_tokens": 512}
    return ckpt


def test_runner_stub_endpoint_full_run() -> None:
    """Full run against a stub endpoint: greedy config asserted by the
    stub, all four artifacts written, INVALID recorded not corrected,
    act calculator log carries the audit recomputation."""
    sys.path.insert(0, str(HERE))
    import labeler2.run_labeler2 as run
    real_load = run.load_environment
    run.load_environment = lambda: _forge_local_ckpt(run)
    seen = []
    canned = {"Excerpt:": "YES", "Procedure spec excerpt:": "NONE",
              "Scenario:": "direct_reefer"}
    srv, port = _stub_server(canned, seen)
    try:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            snap = tmp / "snap"
            snap.mkdir()
            exp = {"a.safetensors": 10, "b.safetensors": 20}
            for name, size in exp.items():
                (snap / name).write_bytes(b"x" * size)
            expf = tmp / "expected.json"
            expf.write_text(json.dumps(exp))
            out = tmp / "run"
            args = ["--snapshot-dir", str(snap), "--out-dir", str(out),
                    "--base-url", f"http://127.0.0.1:{port}/v1",
                    "--expected-bytes-file", str(expf)]
            sys_argv = sys.argv
            sys.argv = ["run_labeler2.py"] + args
            try:
                run.main()
            finally:
                sys.argv = sys_argv
            raws = [json.loads(l) for l in
                    (out / "raw_outputs.jsonl").read_text().splitlines()]
            assert len(raws) == 76
            by_type = {}
            for r in raws:
                by_type.setdefault(r["qtype"], []).append(r["parsed_answer"])
            assert set(by_type["noul"]) == {"YES"}
            assert set(by_type["tool"]) == {"NONE"}   # in-vocabulary
            # 'direct_reefer' is in-vocabulary only for act-r004; the rest
            # are recorded INVALID, never corrected
            assert set(by_type["act"]) == {"INVALID", "direct_reefer"}
            assert by_type["act"].count("INVALID") == 22
            # greedy decoding actually sent
            assert seen and all(b["temperature"] == 0 and b["top_p"] == 1
                                for b in seen)
            # calculator log: act only, audit recomputation matches labeler
            calc = [json.loads(l) for l in
                    (out / "calculator_log.jsonl").read_text().splitlines()]
            assert len(calc) == 23
            assert all(c["calculator_used"] is False for c in calc)
            for c in calc:
                case = json.loads((HERE / "cases" / "act"
                                   / f"{c['case_id']}.json")
                                  .read_text(encoding="utf-8"))
                ref = [labeler.exact_cost_num(a["dist"])
                       for a in case["actions"]]
                assert c["exact_cost_x100_per_action"] == ref, c["case_id"]
            summary = json.loads((out / "run_summary.json")
                                 .read_text(encoding="utf-8"))
            assert summary["mode"] == "run" and summary["units"] == 76
            assert summary["invalid_parsed"] == 22
            assert summary["integrity"]["gate"] == "byte-sum-vs-hf-revision"
    finally:
        srv.shutdown()
        run.load_environment = real_load


def test_runner_agy_transport_full_run() -> None:
    """Full run through the Antigravity CLI transport (fake agy binary):
    exact auth probe gates the run, all four artifacts written, envelope
    response/usage mapped, INVALID recorded not corrected, checkpoint
    identity (model + harness revision) on every record."""
    sys.path.insert(0, str(HERE))
    import labeler2.run_labeler2 as run
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        fake = tmp / "fake_agy.py"
        fake.write_text(
            "#!/usr/bin/env python3\n"
            "import json, sys\n"
            "argv = sys.argv[1:]\n"
            "prompt = argv[argv.index('-p') + 1]\n"
            "if prompt == 'Reply with exactly: LABELER2_OK':\n"
            "    out = {'status': 'SUCCESS', 'response': 'LABELER2_OK\\n',\n"
            "           'usage': {'total_tokens': 9}}\n"
            "else:\n"
            "    answer = 'HMMM'\n"
            "    for marker, resp in [('Excerpt:', 'YES'),\n"
            "                         ('Procedure spec excerpt:', 'NONE'),\n"
            "                         ('Scenario:', 'direct_reefer')]:\n"
            "        if marker in prompt:\n"
            "            answer = resp\n"
            "            break\n"
            "    out = {'status': 'SUCCESS', 'response': answer,\n"
            "           'usage': {'total_tokens': 5}}\n"
            "print(json.dumps(out))\n",
            encoding="utf-8")
        out = tmp / "run"
        # the fake script is invoked via python; wrap it in a shim so
        # --agy-bin semantics stay a single executable binary
        shim = tmp / "agy-shim"
        shim.write_text(
            f"#!/bin/sh\nexec '{sys.executable}' '{fake}' \"$@\"\n",
            encoding="utf-8")
        shim.chmod(0o755)
        sys_argv = sys.argv
        sys.argv = ["run_labeler2.py", "--out-dir", str(out),
                    "--agy-bin", str(shim)]
        try:
            run.main()
        finally:
            sys.argv = sys_argv
        summary = json.loads((out / "run_summary.json")
                             .read_text(encoding="utf-8"))
        assert summary["mode"] == "run" and summary["units"] == 76
        assert summary["transport"] == "harness"
        assert summary["integrity"]["gate"] == "agy-auth-probe"
        assert summary["integrity"]["status"] == "PASS"
        ckpt = json.loads((run.HERE / "environment_checkpoint.json")
                          .read_text(encoding="utf-8"))
        assert summary["model_id"] == ckpt["selection"]["model_id"]
        assert summary["revision"] == ckpt["model"]["run_revision"]
        raws = [json.loads(l) for l in
                (out / "raw_outputs.jsonl").read_text().splitlines()]
        assert len(raws) == 76
        assert all(r["transport"] == "harness" for r in raws)
        assert all(r["model_id"] == summary["model_id"]
                   and r["revision"] == summary["revision"]
                   for r in raws)
        by_type = {}
        for r in raws:
            by_type.setdefault(r["qtype"], []).append(r["parsed_answer"])
        assert set(by_type["noul"]) == {"YES"}
        assert set(by_type["tool"]) == {"NONE"}
        assert set(by_type["act"]) == {"INVALID", "direct_reefer"}
        assert by_type["act"].count("INVALID") == 22
        assert all((r["usage"] or {}).get("total_tokens") == 5
                   for r in raws)
        calc = [json.loads(l) for l in
                (out / "calculator_log.jsonl").read_text().splitlines()]
        assert len(calc) == 23


def test_runner_harness_rejects_snapshot_dir() -> None:
    """A snapshot dir with the harness checkpoint is a loud misuse."""
    sys.path.insert(0, str(HERE))
    import labeler2.run_labeler2 as run
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "run"
        sys_argv = sys.argv
        sys.argv = ["run_labeler2.py", "--out-dir", str(out),
                    "--snapshot-dir", str(Path(td) / "snap"), "--dry-run"]
        try:
            try:
                run.main()
                raise AssertionError("snapshot dir accepted on harness")
            except SystemExit:
                pass
        finally:
            sys.argv = sys_argv


def test_runner_integrity_gate_tooth() -> None:
    """A short shard is a loud failure, not a warning."""
    import labeler2.run_labeler2 as run
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        snap = tmp / "snap"
        snap.mkdir()
        (snap / "a.safetensors").write_bytes(b"x" * 9)  # expected 10
        expf = tmp / "expected.json"
        expf.write_text(json.dumps({"a.safetensors": 10}))
        try:
            run.integrity_gate(snap, "openai/gpt-oss-20b",
                               "0" * 40, expf)
            raise AssertionError("short shard accepted")
        except SystemExit:
            pass


def test_runner_dry_run_cli_fresh_interpreter() -> None:
    """--dry-run via CLI in a fresh interpreter (harness checkpoint):
    prompts + summary only, no model contact (no raw_outputs.jsonl, auth
    probe skipped)."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        out = tmp / "run"
        r = subprocess.run(
            [sys.executable, str(HERE / "labeler2" / "run_labeler2.py"),
             "--out-dir", str(out), "--dry-run"],
            capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
        assert (out / "rendered_prompts.jsonl").exists()
        assert not (out / "raw_outputs.jsonl").exists()
        summary = json.loads((out / "run_summary.json")
                             .read_text(encoding="utf-8"))
        assert summary["mode"] == "dry-run" and summary["units"] == 76
        assert summary["transport"] == "harness"
        assert summary["integrity"]["status"] == "SKIPPED_DRY_RUN"


def _stub_run_dir(tmp: Path, canned: dict) -> Path:
    """Build a completed Labeler-2 run dir via the stub endpoint."""
    import labeler2.run_labeler2 as run
    real_load = run.load_environment
    run.load_environment = lambda: _forge_local_ckpt(run)
    seen: list = []
    srv, port = _stub_server(canned, seen)
    try:
        snap = tmp / "snap"
        snap.mkdir()
        exp = {"a.safetensors": 10, "b.safetensors": 20}
        for name, size in exp.items():
            (snap / name).write_bytes(b"x" * size)
        expf = tmp / "expected.json"
        expf.write_text(json.dumps(exp))
        out = tmp / "run"
        sys_argv = sys.argv
        sys.argv = ["run_labeler2.py", "--snapshot-dir", str(snap),
                    "--out-dir", str(out),
                    "--base-url", f"http://127.0.0.1:{port}/v1",
                    "--expected-bytes-file", str(expf)]
        try:
            run.main()
        finally:
            sys.argv = sys_argv
            run.load_environment = real_load
        # retag records to the COMMITTED checkpoint identity so the
        # kappa report's identity tooth (model@run_revision) matches
        ckpt = json.loads((run.HERE / "environment_checkpoint.json")
                          .read_text(encoding="utf-8"))
        want_model = ckpt["selection"]["model_id"]
        want_rev = ckpt["model"]["run_revision"]
        recs = [json.loads(l) for l in
                (out / "raw_outputs.jsonl").read_text().splitlines()]
        for r in recs:
            r["model_id"] = want_model
            r["revision"] = want_rev
        (out / "raw_outputs.jsonl").write_text(
            "\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n",
            encoding="utf-8")
        return out
    finally:
        srv.shutdown()


def _ref_kappa(gold: list, other: list) -> float:
    """Independent reference kappa (test-local formula, not labeler's)."""
    n = len(gold)
    classes = set(gold) | set(other)
    po = sum(1 for a, b in zip(gold, other) if a == b) / n
    pe = sum((gold.count(c) / n) * (other.count(c) / n)
             for c in classes)
    return 1.0 if pe == 1.0 else (po - pe) / (1 - pe)


def _ref_per_mille(gold: list, other: list) -> int:
    """Independent integer per-mille: floor(1000 * kappa) over rationals."""
    n = len(gold)
    classes = set(gold) | set(other)
    a = sum(1 for x, y in zip(gold, other) if x == y)
    s = sum(gold.count(c) * other.count(c) for c in classes)
    num, den = n * a - s, n * n - s
    return 1000 if den == 0 else (1000 * num) // den


def test_kappa_report_stub_run_positive() -> None:
    """Kappa report over a stub run: n/split counts, raw agreement and
    disagreement counts, marginals, kappa and integer per-mille all match
    an independently computed expectation; INVALID enters as a class."""
    import labeler2.kappa_report as kr
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        out = _stub_run_dir(tmp, {"Excerpt:": "YES",
                                  "Procedure spec excerpt:": "NONE",
                                  "Scenario:": "direct_reefer"})
        sys_argv = sys.argv
        sys.argv = ["kappa_report.py", "--run-dir", str(out)]
        try:
            kr.main()
        finally:
            sys.argv = sys_argv
        report = json.loads((out / "kappa_report.json")
                            .read_text(encoding="utf-8"))
        assert report["schema"] == "labeler2-kappa-report"
        raws = [json.loads(l) for l in
                (out / "raw_outputs.jsonl").read_text().splitlines()]
        assert raws and all(r["parsed_answer"] for r in raws)
        sizes = {"act": 23, "tool": 23, "noul": 30}
        gold_field = {"act": "gold_action", "tool": "gold_tool",
                      "noul": "gold"}
        for qtype, size in sizes.items():
            recs = [r for r in raws if r["qtype"] == qtype]
            assert len(recs) == size
            gold = []
            for r in recs:
                case = json.loads((HERE / "cases" / qtype
                                   / f"{r['case_id']}.json")
                                  .read_text(encoding="utf-8"))
                gold.append(str(case[gold_field[qtype]]))
            other = [str(r["parsed_answer"]) for r in recs]
            rep = report["per_type"][qtype]
            # per-split counts from the committed sample quotas
            sample = json.loads((HERE / "labeler2" / "sample_r2_m3_c.json")
                                .read_text(encoding="utf-8"))["sample"]
            assert rep["per_split"] == {s: len(ids)
                                        for s, ids in sample[qtype].items()}
            assert rep["n"] == size
            agree = sum(1 for a, b in zip(gold, other) if a == b)
            assert rep["agreements"] == agree
            assert rep["disagreements"] == size - agree
            assert rep["kappa"] == _ref_kappa(gold, other)
            assert rep["kappa_per_mille"] == _ref_per_mille(gold, other)
            assert rep["gate_per_mille_800"] == \
                (rep["kappa_per_mille"] >= 800)
            # marginals cover both sides
            assert rep["marginals"]["gold"] == \
                {c: gold.count(c) for c in sorted(set(gold))}
            assert rep["marginals"]["labeler2"] == \
                {c: other.count(c) for c in sorted(set(other))}
            # INVALID pairs are visible for adjudication, never merged away
            pairs = {(a, b) for a, b in zip(gold, other) if a != b}
            assert set(rep["disagreement_pairs"]) == \
                {f"{a}|{b}" for a, b in pairs}
        # the stub answers are not gold: at least one type must disagree
        assert any(report["per_type"][t]["disagreements"] > 0
                   for t in sizes)


def test_kappa_report_dry_run_refused() -> None:
    """A dry-run dir has no labeling output: kappa is refused loudly."""
    import labeler2.kappa_report as kr
    import labeler2.run_labeler2 as run
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        out = tmp / "run"
        sys_argv = sys.argv
        sys.argv = ["run_labeler2.py", "--out-dir", str(out), "--dry-run"]
        try:
            run.main()
        finally:
            sys.argv = sys_argv
        sys.argv = ["kappa_report.py", "--run-dir", str(out)]
        try:
            try:
                kr.main()
                raise AssertionError("dry-run dir accepted")
            except SystemExit:
                pass
        finally:
            sys.argv = sys_argv


def test_kappa_report_sample_mismatch_tooth() -> None:
    """A run dir missing one raw record is a loud failure, not a report."""
    import labeler2.kappa_report as kr
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        out = _stub_run_dir(tmp, {"Excerpt:": "YES",
                                  "Procedure spec excerpt:": "NONE",
                                  "Scenario:": "direct_reefer"})
        lines = (out / "raw_outputs.jsonl").read_text().splitlines()
        (out / "raw_outputs.jsonl").write_text(
            "\n".join(lines[:-1]) + "\n", encoding="utf-8")
        try:
            kr.build_report(out)
            raise AssertionError("short raw_outputs accepted")
        except SystemExit:
            pass


def test_kappa_report_revision_mismatch_tooth() -> None:
    """A record served by a different model/revision is a loud failure."""
    import labeler2.kappa_report as kr
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        out = _stub_run_dir(tmp, {"Excerpt:": "YES",
                                  "Procedure spec excerpt:": "NONE",
                                  "Scenario:": "direct_reefer"})
        recs = [json.loads(l) for l in
                (out / "raw_outputs.jsonl").read_text().splitlines()]
        recs[0]["revision"] = "f" * 40
        (out / "raw_outputs.jsonl").write_text(
            "\n".join(json.dumps(r, sort_keys=True) for r in recs) + "\n",
            encoding="utf-8")
        try:
            kr.build_report(out)
            raise AssertionError("foreign revision accepted")
        except SystemExit:
            pass


def test_kappa_report_cli_fresh_interpreter() -> None:
    """kappa_report.py via CLI in a fresh interpreter over a real run dir."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        out = _stub_run_dir(tmp, {"Excerpt:": "YES",
                                  "Procedure spec excerpt:": "NONE",
                                  "Scenario:": "direct_reefer"})
        r = subprocess.run(
            [sys.executable, str(HERE / "labeler2" / "kappa_report.py"),
             "--run-dir", str(out)],
            capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
        rep = json.loads((out / "kappa_report.json")
                         .read_text(encoding="utf-8"))
        assert set(rep["per_type"]) == {"act", "tool", "noul"}


_ALL_TESTS = [
    test_dataset_checks_pass_on_seed,
    test_manifest_schema_valid_and_frozen,
    test_dataset_sha256_definition,
    test_hash_input_enumeration_exactly_four,
    test_hash_input_artifact_addition_is_neutral,
    test_tooth_hash_input_enumeration_fifth_key,
    test_tooth_check1_case_file_edit,
    test_tooth_check1_manifest_hash_edit,
    test_tooth_check2_cluster_split_move,
    test_tooth_check2_unpinned_policy,
    test_tooth_check2_case_split_drift,
    test_tooth_check4_hand_edited_gold,
    test_tooth_check5_missing_provenance,
    test_tooth_check6_invocation_success_field,
    test_tooth_check6_bad_weight_sum,
    test_tooth_check7_noul_imbalance,
    test_tooth_check8_labeler_family,
    test_tooth_check8_undisclosed_authoring_family,
    test_frozen_mode_floors_not_vacuous,
    test_check3_kappa_gate_and_cluster_floors,
    test_check9_sample_selection_is_deterministic,
    test_check9_sample_stratification_floors,
    test_tooth_check9_missing_unit,
    test_tooth_check9_unknown_unit,
    test_tooth_check9_wrong_track,
    test_tooth_check9_forge_fixed_without_adjudication,
    test_tooth_check9_unrelated_adjudication_log,
    test_check9_adjudicated_fix_links_unit,
    test_tooth_check9_duplicate_record,
    test_tooth_check9_unknown_field,
    test_tooth_check9_bad_verdict_enum,
    test_tooth_check9_malformed_json,
    test_tooth_check9_pending_record_is_not_decided,
    test_tooth_check9_forged_reviewer_identity,
    test_tooth_check9_sample_drift,
    test_tooth_check9_freeze_gate_blocked_by_pending,
    test_freeze_builder_reproduces_committed_manifest,
    test_tooth_freeze_gate_flag_disagrees_with_kappa,
    test_tooth_freeze_invalid_unit_blocks,
    test_tooth_freeze_missing_revision,
    test_check9_review_log_missing_is_loud,
    test_check10_sample_deterministic,
    test_check10_floors_both_readings,
    test_tooth_check10_sample_drift,
    test_tooth_check10_sample_file_missing,
    test_labeler_exact_arithmetic_and_tie_break,
    test_labeler_rejects_float_bool_and_scale,
    test_labeler_tool_table_semantics,
    test_cohens_kappa_values,
    test_labeler_module_independence,
    test_checkpoint_valid,
    test_checkpoint_cli_fresh_interpreter,
    test_tooth_checkpoint_unknown_model,
    test_tooth_checkpoint_branch_model_mismatch,
    test_tooth_checkpoint_hot_decoding,
    test_tooth_checkpoint_harness_single_shot,
    test_tooth_checkpoint_harness_effort,
    test_tooth_checkpoint_harness_greedy_claim,
    test_tooth_templates_missing_placeholder,
    test_runner_renders_all_sample_prompts,
    test_runner_gold_blind,
    test_runner_stub_endpoint_full_run,
    test_runner_agy_transport_full_run,
    test_runner_harness_rejects_snapshot_dir,
    test_runner_integrity_gate_tooth,
    test_runner_dry_run_cli_fresh_interpreter,
    test_kappa_report_stub_run_positive,
    test_kappa_report_dry_run_refused,
    test_kappa_report_sample_mismatch_tooth,
    test_kappa_report_revision_mismatch_tooth,
    test_kappa_report_cli_fresh_interpreter,
]

if __name__ == "__main__":
    failures = 0
    for t in _ALL_TESTS:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failures += 1
            print(f"FAIL {t.__name__}: {e}")
    sys.exit(1 if failures else 0)
