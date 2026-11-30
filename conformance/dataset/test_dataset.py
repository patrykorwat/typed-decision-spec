#!/usr/bin/env python3
"""R2 dataset suite tests (#44 M1): positive + teeth.

Every check in checks.py must (a) pass on the committed seed corpus in
draft mode and (b) FAIL under a targeted tamper applied to a COPY of
the dataset tree — a check that only ever passes is prose, not teeth.
The frozen-mode floor gate is itself tooth-tested: flipping the draft
manifest to "frozen" MUST fail (the seeded partial corpus has no
second-labeler record), proving the floors are not vacuous.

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
    for name in ("manifest.json", "mapping_table.json", "schema.json"):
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
           checks.SOURCES_DIR, checks.TABLE_PATH, checks.MANIFEST_PATH)
    checks.HERE = tmp
    checks.CASES_DIR = tmp / "cases"
    checks.SPECS_DIR = tmp / "specs"
    checks.SOURCES_DIR = tmp / "sources"
    checks.TABLE_PATH = tmp / "mapping_table.json"
    checks.MANIFEST_PATH = tmp / "manifest.json"
    try:
        return checks.run_all(manifest, cases, table)
    finally:
        (checks.HERE, checks.CASES_DIR, checks.SPECS_DIR,
         checks.SOURCES_DIR, checks.TABLE_PATH, checks.MANIFEST_PATH) = old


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


def test_manifest_schema_valid_and_draft() -> None:
    manifest = checks.load_manifest()
    errs = gen_schema.validate_against_def(
        manifest, "Manifest", checks.SCHEMA_DOC)
    assert not errs, errs
    assert manifest["freeze_state"] == "draft"
    assert manifest["adjudication"]["separation_rule"] == \
        "second_labeler != adjudicator"
    adj = manifest["adjudication"]["adjudicator"]
    assert adj["disclosed_conflicted"] and adj["barred_from_labeling"]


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
    def mutate(tmp: Path) -> None:
        p = tmp / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["freeze_state"] = "frozen"
        p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    _tampered_fails(mutate, "check3")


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


_ALL_TESTS = [
    test_dataset_checks_pass_on_seed,
    test_manifest_schema_valid_and_draft,
    test_dataset_sha256_definition,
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
    test_labeler_exact_arithmetic_and_tie_break,
    test_labeler_rejects_float_bool_and_scale,
    test_labeler_tool_table_semantics,
    test_cohens_kappa_values,
    test_labeler_module_independence,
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
