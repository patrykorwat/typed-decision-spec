#!/usr/bin/env python3
"""R2 dataset suite checks (#44 M1, R2-D9): teeth, not prose.

Design decisions (recorded BEFORE implementation):

* EIGHT MECHANICAL CHECKS, each SYMMETRIC (passes the honest corpus,
  fails a targeted tamper — the teeth live in test_dataset.py, which
  tampers a COPY for every check).
* REVIEW LOG (check 9, #53, D-M3-2): the M3 human-review record must
  cover EXACTLY the D-M3-1 units (all tool specs, all act clusters, the
  deterministic stratified noul sample), keep pending units truly
  pending, route every fixed/dropped verdict through the adjudication
  log (D-M3-5), and hold the freeze gate CLOSED while anything is
  pending — the M3-e precondition as a mechanical failure, not prose.
* DRAFT MODE (freeze_state: "draft", R2-D8): checks 1, 2, 4-8 run in
  full; check 3 (floors: >= 15 second-labeler cases per type, >= 10%
  overall stratified incl. test, kappa >= 0.80, cluster floors) runs
  ONLY in freeze_state "frozen". A seeded partial draft corpus must not
  fail CI; the frozen gate is itself tooth-tested (flipping the draft
  manifest to "frozen" MUST fail check 3 — the floors are not vacuous).
* HASH CHAIN (check 1): split sha256 = SHA-256 over the canonical JSON
  of the sorted [case_id, file_sha256] pairs of that split (file bytes
  are the datum); dataset_sha256 = SHA-256 over canonical JSON of
  exactly {split_hashes, mapping_table_hash, procedure_spec_hashes,
  source_archive_hashes} (R2-D8 definition, recomputed here from the
  manifest's own recorded inputs).
* LABEL-RE-Run (check 4): labeler.py is re-run on EVERY act/tool case;
  a hand-edited gold label fails. Near-miss margins and the tie-break
  subset are enforced per R2-D1b.
* BALANCE (check 7): noul YES share per split within [40%, 60%]; act/
  tool gold-at-index-0 frequency within 0.15 of 1/k per type per split
  (guards the first-declared tie-break and positional bias).
* FAMILY EXCLUSION (check 8): every labeler identity in the manifest
  and per-case entries is substring-checked (case-insensitive) against
  the manifest's own exclusion_denylist (engine + judge families);
  authoring-workflow-family identities must carry
  disclosed_not_independent = true.
* This module imports gen_schema's validator (the repo's own loud-fail
  keyword subset) and dataset/labeler.py (the independent labeler); it
  imports NOTHING from the system under test (adapter/capture).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # conformance/ (gen_schema)
sys.path.insert(0, str(HERE))         # dataset/ (labeler)

import gen_schema  # noqa: E402
import labeler  # noqa: E402

SCHEMA_DOC = json.loads((HERE / "schema.json").read_text(encoding="utf-8"))
CASES_DIR = HERE / "cases"
SPECS_DIR = HERE / "specs"
SOURCES_DIR = HERE / "sources"
TABLE_PATH = HERE / "mapping_table.json"
MANIFEST_PATH = HERE / "manifest.json"
REVIEW_LOG_PATH = HERE / "review_log_m3.json"
L2_SAMPLE_PATH = HERE / "labeler2" / "sample_r2_m3_c.json"
SPLITS = ("dev", "calibration", "test")
TYPES = ("act", "tool", "noul")

BALANCE_YES_LO, BALANCE_YES_HI = 0.40, 0.60
BALANCE_INDEX0_TOL = 0.15

# R2-D4 cluster floors (frozen mode only): noul test >= 50, act/tool >= 30,
# <= 5 cases per cluster.
CLUSTER_FLOORS = {"noul": 50, "act": 30, "tool": 30}
MAX_CASES_PER_CLUSTER = 5
KAPPA_GATE_PER_MILLE = 800
SECOND_LABELER_MIN_PER_TYPE = 15

# M3-b review-log constants (#53, D-M3-1/D-M3-2 of the freeze design):
# coverage = EXACTLY the review units (all 59 tool procedure specs, all
# 79 act family clusters, and the deterministic stratified noul sample);
# verdicts pending (null) until the review (M3-b part 2); the disclosed
# reviewer is a user-delegated model agent executed through the Antigravity
# CLI harness (user capacity ruling 2026-12-02: "ban lifted; the project
# does not require the human reviewer"), in a content-only role, distinct
# from the adjudicator (porwat, human, D-M3-5) and disclosed as sharing the
# Labeler-2 model family (gemini via agy) — see the D-M3-1 v3 delta.
REVIEW_VERDICTS = (None, "pass", "fixed", "dropped")
REVIEW_RECORD_FIELDS = ("unit_id", "track", "verdict", "reviewed_by",
                        "date", "notes")
DISCLOSED_REVIEWER = ("model:gemini-4-hydrogen@agy-1.5.21 "
                      "(user-delegated content reviewer, 2026-12-02)")
REVIEW_UNIT_TRACKS = ("tool", "act", "noul")


def canonical(obj) -> bytes:
    return json.dumps(
        obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


# R2-D8 hash-input enumeration (P2-7, pre-freeze): dataset_sha256 is the
# canonical hash over EXACTLY these four inputs — review / labeler-2 /
# adjudication artifacts and the authorship / adjudication manifest fields
# are NOT hash inputs (one definition, three consumers: checks check 1,
# build_manifest, test_dataset).
DATASET_INPUT_KEYS = ("split_hashes", "mapping_table_hash",
                      "procedure_spec_hashes", "source_archive_hashes")


def dataset_sha256(inputs: dict) -> str:
    """Canonical dataset hash over exactly the four R2-D8 inputs."""
    return sha256_bytes(canonical({k: inputs[k] for k in DATASET_INPUT_KEYS}))


def load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def load_table() -> dict:
    return json.loads(TABLE_PATH.read_text(encoding="utf-8"))


def load_cases() -> dict:
    """{case_id: case_dict} from cases/<qtype>/*.json."""
    cases: dict = {}
    for qtype_dir in sorted(CASES_DIR.iterdir()):
        if not qtype_dir.is_dir():
            continue
        for path in sorted(qtype_dir.glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            cases[case["case_id"]] = case
    return cases


def validate_case(case: dict) -> list:
    def_name = {"act": "ActCase", "tool": "ToolCase",
                "noul": "NoulCase"}[case["qtype"]]
    return gen_schema.validate_against_def(case, def_name, SCHEMA_DOC)


def split_pair_payload(cases: dict, split: str) -> list:
    pairs = [
        [cid, sha256_file(CASES_DIR / c["qtype"] / f"{cid}.json")]
        for cid, c in sorted(cases.items())
        if c["split"] == split
    ]
    return sorted(pairs)


def split_hash(cases: dict, split: str) -> str:
    return sha256_bytes(canonical(split_pair_payload(cases, split)))


# --- the eight checks ----------------------------------------------------

def check_1_hash_integrity(manifest: dict, cases: dict) -> list:
    fails = []
    for split in SPLITS:
        want = split_hash(cases, split)
        got = manifest["splits"][split]["sha256"]
        if want != got:
            fails.append(f"check1: split {split} sha256 mismatch "
                         f"(recomputed {want}, manifest {got})")
        if manifest["splits"][split]["case_count"] != sum(
                1 for c in cases.values() if c["split"] == split):
            fails.append(f"check1: split {split} case_count mismatch")
    for entry in manifest["cases"]:
        path = CASES_DIR / entry["qtype"] / f"{entry['case_id']}.json"
        if not path.exists():
            fails.append(f"check1: case file missing {path.name}")
            continue
        if sha256_file(path) != entry["file_sha256"]:
            fails.append(f"check1: file hash mismatch {entry['case_id']}")
    # dataset_sha256 recomputes from its defined inputs (R2-D8, P2-7:
    # exactly the four enumerated keys — shared definition with
    # build_manifest and the suite test)
    inputs = manifest["dataset_inputs"]
    recomputed = dataset_sha256(inputs)
    if recomputed != manifest["dataset_sha256"]:
        fails.append("check1: dataset_sha256 does not recompute from inputs")
    # archived excerpts + specs exist on disk and match recorded hashes
    for cid, case in cases.items():
        if case["qtype"] == "noul":
            p = SOURCES_DIR / Path(case["excerpt_path"]).name
            if not p.exists() or sha256_file(p) != case["excerpt_sha256"]:
                fails.append(f"check1: excerpt missing/hash mismatch {cid}")
    for spec_id, spec_hash in inputs["procedure_spec_hashes"].items():
        p = SPECS_DIR / f"{spec_id}.md"
        if not p.exists() or sha256_file(p) != spec_hash:
            fails.append(f"check1: procedure spec missing/hash mismatch "
                         f"{spec_id}")
    return fails


def check_2_split_integrity(manifest: dict, cases: dict, table: dict) -> list:
    fails = []
    # mapping-table regeneration must reproduce the committed table
    # (tamper alarm; keyed by seed + algorithm_version + inventory hash)
    import gen_mapping
    if gen_mapping.regenerate() != table:
        fails.append("check2: committed mapping table != seeded regeneration")
    # machinery retirement (#52): the table is pinned and the pinned
    # cluster inventory still matches the committed case files
    if table.get("policy") != "pinned":
        fails.append("check2: mapping table policy != 'pinned' "
                     "(machinery-seed retirement #52)")
    inv_hash = gen_mapping.inventory_hash(gen_mapping.cluster_inventory())
    if table.get("inventory_hash") != inv_hash:
        fails.append("check2: mapping-table inventory hash mismatch "
                     "(cluster inventory changed after the pin)")
    # exact R2-D5 targets (#52): per-type per-split case counts
    counts: dict = {}
    for case in cases.values():
        per_type = counts.setdefault(case["qtype"], {})
        per_type[case["split"]] = per_type.get(case["split"], 0) + 1
    for qtype, targets in gen_mapping.R2D5_TARGETS.items():
        for split, want in targets.items():
            got = counts.get(qtype, {}).get(split, 0)
            if got != want:
                fails.append(f"check2: {qtype} {split} case count {got} "
                             f"!= R2-D5 target {want}")
    # case_ids globally unique + per-case split matches the cluster assignment
    assignment = {a["cluster_id"]: a["split"] for a in table["assignments"]}
    if len(assignment) != len(table["assignments"]):
        fails.append("check2: duplicate cluster_id in mapping table")
    seen = set()
    for cid, case in cases.items():
        if cid in seen:
            fails.append(f"check2: duplicate case_id {cid}")
        seen.add(cid)
        want = assignment.get(case["cluster_id"])
        if want is None:
            fails.append(f"check2: case {cid} cluster "
                         f"{case['cluster_id']} not in mapping table")
        elif want != case["split"]:
            fails.append(f"check2: case {cid} split {case['split']} != "
                         f"cluster assignment {want}")
    # calibration ∩ test = ∅ by cluster
    calib = {c["cluster_id"] for c in cases.values()
             if c["split"] == "calibration"}
    test = {c["cluster_id"] for c in cases.values() if c["split"] == "test"}
    overlap = calib & test
    if overlap:
        fails.append(f"check2: cluster overlap calibration∩test {sorted(overlap)}")
    # many-to-one: one canonical source_ref -> exactly one cluster per type
    ref_to_cluster: dict = {}
    for cid, case in cases.items():
        ref = case["provenance"]["source_ref"]
        key = (case["qtype"], ref)
        if key in ref_to_cluster and ref_to_cluster[key] != case["cluster_id"]:
            fails.append(f"check2: source_ref {ref!r} maps to multiple "
                         f"clusters ({ref_to_cluster[key]}, "
                         f"{case['cluster_id']})")
        ref_to_cluster[key] = case["cluster_id"]
    return fails


def check_3_floors(manifest: dict, cases: dict) -> list:
    if manifest["freeze_state"] != "frozen":
        return []  # draft: floors deferred (R2-D8), tooth-tested in the suite
    fails = []
    for qtype in TYPES:
        plan = manifest["per_type"][qtype]
        second = plan["second_labeler"]
        if second["sample_size"] is None or \
                second["kappa_per_mille"] is None:
            fails.append(f"check3: {qtype} second-labeler record incomplete "
                         f"at freeze")
            continue
        if second["sample_size"] < SECOND_LABELER_MIN_PER_TYPE:
            fails.append(f"check3: {qtype} second-labeler sample "
                         f"{second['sample_size']} < 15")
        if second["kappa_per_mille"] < KAPPA_GATE_PER_MILLE:
            fails.append(f"check3: {qtype} kappa "
                         f"{second['kappa_per_mille']} < 800")
        # stratified: the TEST split alone meets the >= 15 floor
        test_second = second.get("test_split_sample", 0)
        if test_second < SECOND_LABELER_MIN_PER_TYPE:
            fails.append(f"check3: {qtype} test-split second-labeler sample "
                         f"{test_second} < 15")
        # >= 10% overall
        n_type = sum(1 for c in cases.values() if c["qtype"] == qtype)
        if n_type and second["sample_size"] * 10 < n_type:
            fails.append(f"check3: {qtype} second-labeler sample under 10%")
        # cluster floors
        clusters = {c["cluster_id"] for c in cases.values()
                    if c["qtype"] == qtype and c["split"] == "test"}
        if len(clusters) < plan["cluster_floors"]["test_min_clusters"]:
            fails.append(f"check3: {qtype} test clusters {len(clusters)} "
                         f"< floor {plan['cluster_floors']['test_min_clusters']}")
        per_cluster: dict = {}
        for c in cases.values():
            if c["qtype"] == qtype:
                per_cluster[c["cluster_id"]] = \
                    per_cluster.get(c["cluster_id"], 0) + 1
        fat = [k for k, v in per_cluster.items()
               if v > plan["cluster_floors"]["max_cases_per_cluster"]]
        if fat:
            fails.append(f"check3: {qtype} clusters over "
                         f"max_cases_per_cluster: {sorted(fat)}")
    return fails


def check_4_label_rules(manifest: dict, cases: dict) -> list:
    fails = []
    for cid, case in sorted(cases.items()):
        if case["qtype"] == "act":
            try:
                gold = labeler.label_act(case)
            except (TypeError, ValueError) as exc:
                fails.append(f"check4: {cid} labeler re-run failed: {exc}")
                continue
            if gold != case["gold_action"]:
                fails.append(f"check4: {cid} hand-edited gold "
                             f"({case['gold_action']!r} != rule {gold!r})")
            if not labeler.act_near_miss_ok(case):
                fails.append(f"check4: {cid} near-miss margin out of range "
                             f"({labeler.act_margin(case)})")
        elif case["qtype"] == "tool":
            try:
                gold = labeler.label_tool(case)
            except (TypeError, ValueError) as exc:
                fails.append(f"check4: {cid} labeler re-run failed: {exc}")
                continue
            if gold != case["gold_tool"]:
                fails.append(f"check4: {cid} hand-edited gold "
                             f"({case['gold_tool']!r} != rule {gold!r})")
    return fails


def check_5_provenance(manifest: dict, cases: dict) -> list:
    fails = []
    by_id = {e["case_id"]: e for e in manifest["cases"]}
    for cid, case in sorted(cases.items()):
        prov = case["provenance"]
        for field in ("source_kind", "source_ref", "source_license"):
            if not prov.get(field):
                fails.append(f"check5: {cid} missing provenance.{field}")
        lab = prov.get("labeler", {})
        for field in ("procedure", "identity", "date"):
            if not lab.get(field):
                fails.append(f"check5: {cid} missing labeler.{field}")
        entry = by_id.get(cid)
        if entry is None:
            fails.append(f"check5: {cid} absent from manifest cases")
            continue
        if entry["labeler_identity"] != lab.get("identity") or \
                entry["labeler_procedure"] != lab.get("procedure") or \
                entry["source_ref"] != prov.get("source_ref"):
            fails.append(f"check5: {cid} manifest provenance summary "
                         f"drifts from the case file")
    return fails


def check_6_semantics(manifest: dict, cases: dict) -> list:
    fails = []
    for cid, case in sorted(cases.items()):
        verrs = validate_case(case)
        if verrs:
            fails.append(f"check6: {cid} schema violations: {verrs}")
        if case["qtype"] == "tool":
            bad = {"http_status", "exit_code", "status_code", "returncode"} \
                & set(case)
            if bad:
                fails.append(f"check6: {cid} carries invocation-success "
                             f"fields {sorted(bad)}")
        if case["qtype"] == "act":
            for i, action in enumerate(case["actions"]):
                total = sum(e["weight"] for e in action["dist"])
                if total != 100:
                    fails.append(f"check6: {cid} action {i} weights sum "
                                 f"{total} != 100")
    return fails


def _gold_at_index0(case: dict, qtype: str) -> bool:
    if qtype == "act":
        return case["actions"][0]["name"] == case["gold_action"]
    return case["vocabulary"][0] == case["gold_tool"]


def check_7_balance(manifest: dict, cases: dict) -> list:
    fails = []
    for split in SPLITS:
        in_split = [c for c in cases.values() if c["split"] == split]
        noul = [c for c in in_split if c["qtype"] == "noul"]
        if noul:
            yes = sum(1 for c in noul if c["gold"] == "YES")
            share = yes / len(noul)
            if not BALANCE_YES_LO <= share <= BALANCE_YES_HI:
                fails.append(f"check7: noul {split} YES share "
                             f"{share:.2f} outside [0.40, 0.60]")
        for qtype in ("act", "tool"):
            group = [c for c in in_split if c["qtype"] == qtype]
            if not group:
                continue
            at0 = sum(1 for c in group if _gold_at_index0(c, qtype))
            target = sum(
                1 / (len(c["actions"]) if qtype == "act"
                     else len(c["vocabulary"]))
                for c in group) / len(group)
            freq = at0 / len(group)
            if abs(freq - target) > BALANCE_INDEX0_TOL:
                fails.append(
                    f"check7: {qtype} {split} gold-at-index-0 frequency "
                    f"{freq:.2f} off 1/k ({target:.2f}) beyond "
                    f"{BALANCE_INDEX0_TOL}")
    return fails


def check_8_family_exclusion(manifest: dict) -> list:
    fails = []
    deny = [d.lower() for d in manifest["authorship"]["exclusion_denylist"]]
    workflow = [w.lower()
                for w in manifest["authorship"]["authoring_workflow_families"]]

    def scan(where: str, identity: str) -> None:
        low = identity.lower()
        for token in deny:
            if token in low:
                fails.append(f"check8: {where} identity {identity!r} hits "
                             f"exclusion denylist token {token!r}")

    for entry in manifest["cases"]:
        scan(f"case {entry['case_id']}", entry["labeler_identity"])
    for role in ("case_author", "rule_table_author", "labeler_1",
                 "labeler_2"):
        rec = manifest["authorship"][role]
        if rec is None:
            continue
        ident = rec["identity"]
        value = next(iter(ident.values()))
        scan(f"authorship.{role}", value)
        if any(w in value.lower() for w in workflow) and \
                not rec["disclosed_not_independent"]:
            fails.append(f"check8: authorship.{role} identity {value!r} is "
                         f"an authoring-workflow family but is not "
                         f"disclosed as not independent")
    return fails


def _review_expected_units(table: dict, spec_hashes: dict,
                           noul_sample: dict) -> dict:
    """{unit_id: track} — EXACTLY the D-M3-1 review units: every tool
    procedure spec, every act family cluster, every sampled noul case."""
    expected: dict = {}
    for spec_id in spec_hashes:
        expected[spec_id] = "tool"
    for a in table["assignments"]:
        if a["qtype"] == "act":
            expected[a["cluster_id"]] = "act"
    for split in ("dev", "calibration", "test"):
        for cid in noul_sample[split]:
            expected[cid] = "noul"
    return expected


def review_sample_floors(sample_sizes: dict, noul_counts: dict) -> list:
    """D-M3-1 stratification floors for the review sample: >= 25% of each
    split's noul cases, with the integer minimums dev >= 5 / calib >= 20 /
    test >= 50. `sample_sizes` maps split -> committed sample count.
    Separate from coverage: a sample could be exactly the committed units
    yet under-floor if the corpus shrank after a drop."""
    import select_noul_review_sample as sel
    fails = []
    mins = sel.REVIEW_QUOTAS  # single source of the D-M3-1 floors (P3-1)
    for split in ("dev", "calibration", "test"):
        n = sample_sizes.get(split, 0)
        if n < mins[split]:
            fails.append(f"check9: noul review sample {split} {n} < "
                         f"floor {mins[split]}")
        total = noul_counts.get(split, 0)
        if total and n * 4 < total:  # n / total < 25%
            fails.append(f"check9: noul review sample {split} {n}/{total} "
                         f"under the 25% floor")
    return fails


def check_9_review_log(manifest: dict, cases: dict, table: dict) -> list:
    """M3-b mechanical coverage check (#53, D-M3-2): the review record
    exists, covers EXACTLY the D-M3-1 units (no extras, no missing), the
    noul sample is the deterministic seeded draw and meets the floors,
    every fixed/dropped verdict points at an adjudication-log entry, and
    the freeze gate stays CLOSED while any unit is pending."""
    fails = []
    if not REVIEW_LOG_PATH.exists():
        return ["check9: review log missing "
                f"({REVIEW_LOG_PATH.name})"]
    try:
        log = json.loads(REVIEW_LOG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"check9: review log not valid JSON: {exc}"]
    if not isinstance(log, list) or not log:
        return ["check9: review log must be a non-empty array of records"]

    import select_noul_review_sample as sel
    try:
        noul_sample = sel.select_noul_sample(
            sel.noul_ids_by_split(cases))
    except ValueError as exc:
        return [f"check9: {exc}"]

    expected = _review_expected_units(table,
                                      manifest["dataset_inputs"]
                                      ["procedure_spec_hashes"],
                                      noul_sample)

    seen: set = set()
    for i, rec in enumerate(log):
        where = f"check9: record {i}"
        if not isinstance(rec, dict):
            fails.append(f"{where} not an object")
            continue
        for field in REVIEW_RECORD_FIELDS:
            if field not in rec:
                fails.append(f"{where} ({rec.get('unit_id', '?')}) missing "
                             f"field {field!r}")
        unknown = set(rec) - set(REVIEW_RECORD_FIELDS)
        if unknown:
            fails.append(f"{where} unknown fields {sorted(unknown)}")
        uid = rec.get("unit_id")
        if uid is None:
            continue
        if uid in seen:
            fails.append(f"check9: duplicate review record {uid}")
        seen.add(uid)
        want_track = expected.get(uid)
        if want_track is None:
            fails.append(f"check9: unknown review unit {uid!r} "
                         "(not a tool spec, act cluster, or sampled noul "
                         "case)")
            continue
        if rec.get("track") != want_track:
            fails.append(f"check9: unit {uid} track {rec.get('track')!r} "
                         f"!= expected {want_track!r}")
        verdict = rec.get("verdict")
        if verdict not in REVIEW_VERDICTS:
            fails.append(f"check9: unit {uid} verdict {verdict!r} not in "
                         f"{[v for v in REVIEW_VERDICTS]}")
        if verdict is None:
            for field in ("reviewed_by", "date"):
                if rec.get(field) is not None:
                    fails.append(f"check9: unit {uid} pending but carries "
                                 f"{field} {rec.get(field)!r}")
        else:
            if rec.get("reviewed_by") != DISCLOSED_REVIEWER:
                fails.append(f"check9: unit {uid} reviewed_by "
                             f"{rec.get('reviewed_by')!r} != the disclosed "
                             f"content-only reviewer {DISCLOSED_REVIEWER!r}")
            if not rec.get("date"):
                fails.append(f"check9: unit {uid} decided without a date")
        if verdict in ("fixed", "dropped"):
            adj = (manifest.get("adjudication") or {}).get(
                "adjudication_log")
            if not adj:
                fails.append(f"check9: unit {uid} verdict {verdict!r} "
                             "without an adjudication-log entry (D-M3-5)")
            else:
                # per-unit linkage (judge P1, #53): the log must exist and
                # reference THIS unit — a non-empty but unrelated log does
                # not adjudicate the verdict.
                adj_path = HERE / str(adj)
                if not adj_path.exists():
                    fails.append(f"check9: unit {uid} verdict {verdict!r}: "
                                 f"adjudication log {adj!r} missing on disk")
                elif uid not in adj_path.read_text(encoding="utf-8"):
                    fails.append(f"check9: unit {uid} verdict {verdict!r}: "
                                 "adjudication log does not reference "
                                 "this unit")

    missing = sorted(set(expected) - seen)
    if missing:
        fails.append(f"check9: {len(missing)} review unit(s) missing: "
                     f"{missing[:8]}{' ...' if len(missing) > 8 else ''}")

    # determinism: the committed noul section IS the seeded draw (same
    # units per split; the log keeps canonical unit_id order within the
    # track, so the comparison is per split); floors checked against the
    # committed sample.
    committed_by_split: dict = {s: [] for s in ("dev", "calibration", "test")}
    for r in log:
        if r.get("track") == "noul":
            case = cases.get(r.get("unit_id"))
            split = case["split"] if case else "?"
            if split in committed_by_split:
                committed_by_split[split].append(r["unit_id"])
    for split in ("dev", "calibration", "test"):
        if sorted(committed_by_split[split]) != noul_sample[split]:
            fails.append(f"check9: committed noul review sample {split} != "
                         "deterministic draw "
                         f"(seed {sel.SAMPLE_SEED})")
    committed_sizes = {s: len(v) for s, v in committed_by_split.items()}
    noul_counts: dict = {s: 0 for s in ("dev", "calibration", "test")}
    for case in cases.values():
        if case["qtype"] == "noul":
            noul_counts[case["split"]] += 1
    fails += review_sample_floors(committed_sizes, noul_counts)

    # freeze gate (M3-e precondition, expressed mechanically now): while
    # any unit is pending the dataset is NOT freezable.
    pending = sum(1 for r in log if r.get("verdict") is None)
    if manifest["freeze_state"] == "frozen" and pending:
        fails.append(f"check9: freeze gate blocked — {pending} review "
                     f"unit(s) still pending (not freezable yet)")
    return fails


def check_10_labeler2_sample(manifest: dict, cases: dict,
                             table: dict) -> list:
    """M3-c sample check (#54, D-M3-3): the committed Labeler-2 sample
    file exists, is EXACTLY the deterministic seeded draw over the pinned
    corpus (same units, per (type, split)), and meets both readings of
    the Amendment-4 floor (per-type >= 10% of the type's corpus, corpus-
    wide >= 10% and >= 65 overall, every type >= 15 with its TEST split
    alone >= 15). Sample drift is a loud failure regardless of
    freeze_state: the run artifacts reference these unit ids."""
    del manifest, table  # corpus-only check; signature mirrors run_all
    import select_labeler2_sample as sel
    if not L2_SAMPLE_PATH.exists():
        return ["check10: Labeler-2 sample file missing "
                f"({L2_SAMPLE_PATH.name})"]
    drifts = sel.verify_committed(L2_SAMPLE_PATH)
    fails = [f"check10: {d}" for d in drifts]
    # floors toothed directly against the corpus, independent of the
    # committed file (a corpus change can put a valid draw under-floor)
    cells = sel.ids_by_cell(cases)
    corpus_counts = {(q, s): len(cells[(q, s)])
                     for q in sel.QTYPES for s in sel.SPLITS}
    want = sel.select_l2_sample(cases)
    floor_fails = sel.sample_floors(want, corpus_counts)
    fails += [f"check10: {f}" for f in floor_fails]
    return fails


def run_all(manifest: dict | None = None, cases: dict | None = None,
            table: dict | None = None) -> list:
    """Aggregate failures from every applicable check."""
    manifest = manifest if manifest is not None else load_manifest()
    cases = cases if cases is not None else load_cases()
    table = table if table is not None else load_table()
    fails: list = []
    fails += check_1_hash_integrity(manifest, cases)
    fails += check_2_split_integrity(manifest, cases, table)
    fails += check_3_floors(manifest, cases)
    fails += check_4_label_rules(manifest, cases)
    fails += check_5_provenance(manifest, cases)
    fails += check_6_semantics(manifest, cases)
    fails += check_7_balance(manifest, cases)
    fails += check_8_family_exclusion(manifest)
    fails += check_9_review_log(manifest, cases, table)
    fails += check_10_labeler2_sample(manifest, cases, table)
    return fails


if __name__ == "__main__":
    problems = run_all()
    for p in problems:
        print(p, file=sys.stderr)
    print(f"dataset checks: {len(problems)} failure(s)")
    sys.exit(1 if problems else 0)
