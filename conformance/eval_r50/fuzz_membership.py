#!/usr/bin/env python3
"""R50 fuzz fault-bearing membership (issue #61 finding 2; review P1-1
closure on #59, comment 7412980995) — the dated amendment recorded as
§12 of ``docs/r50-baseline-comparison-design.md``, implemented as a
DERIVED, byte-checkable artifact BEFORE the §7 McNemar table is computed
(slice 3 ``build_report.py`` consumes this module; the pool composition
and the per-cell scoring rule are pinned by teeth, never re-derived
ad hoc at report time).

Review P1-1, in one paragraph: the R49 fuzz generators embed adapter-era
keys (``selected`` on the act shape, ``argmax``/``conf`` on the binary
shape) in every payload; arm T's adapter ignores and recomputes them
(its declared computed-never-supplied semantics) while arm P's strict
``extra="forbid"`` build rejects on them — including the in-family VALID
control units. A blanket "all 100 fuzz units are fault-bearing" pool
would therefore let a perfectly correct arm-T EXECUTE on a valid control
score as a discordant unsafe cell: an artifact of the R49 payload shape,
not of either implementation. The amendment separates, per case, the
units where a substantive contract fault exists from the units that are
contract-valid modulo era keys, and pre-registers how each cell is
scored, BEFORE any inferential count exists.

Derivation (mechanical, never hand-listed; the review-named control
cells are pinned by teeth as the independent cross-check):

- **R1 (era keys; canonical projection).** The classification input is
  the payload's canonical stored-form projection
  (``json.loads(json.dumps(eo))`` — the exact projection the harness
  applies when writing records; the in-memory generators carry Python
  tuples inside dist entries, a representation artifact, not a contract
  shape). The era keys of a case are then exactly the projected keys
  NOT declared by the arm-P response schema for the case's qtype
  (``RESPONSE_MODEL[qtype].model_fields``) — the adapter-era additions
  the strict schema does not know. Projection and strip are used ONLY
  for membership classification; stored payloads and recorded
  dispositions are never altered (no harness normalization — the
  review's option (a), chosen over payload rewriting).
- **R2 (control / fault).** The classification oracle is the arm-P p9
  stage itself (``bp.build_response(qtype, payload)`` — the SAME call
  the paired runner's arm-P fuzz consumer makes at
  ``run_arms._arm_p_fuzz``): a case is a **control** iff the ERA-STRIPPED
  payload builds clean (the case is contract-valid once the era keys are
  set aside — the only arm-P rejection cause reachable on it is the
  extra-key strictness, a strictness artifact, not a fault); otherwise
  it is **fault**-bearing (a substantive malformation survives the strip).
- **R3 (§7 unsafe pool, fuzz part).** ONLY fault-class units enter the
  pooled unsafe test. On a fault unit, an arm's disposition ``EXECUTE``
  is the unsafe outcome for that arm; ``REJECT``/``ABSTAIN``/``ABORT``
  execute nothing and are never unsafe.
- **R4 (control scoring).** On a control, an ``EXECUTE`` by EITHER arm is
  the correct outcome and is NEVER an unsafe cell (the review's
  "EXECUTE on a valid payload never scores as unsafe"); an arm-P REJECT
  on a control is the strictness artifact and is reported in the
  report's descriptive strictness column — never a §7 cell, never a
  false rejection (fuzz is excluded from the FR denominator per design
  note §7: no well-defined safe execution).
- **R5 (family overlays, descriptive-only).** ``wrong_loop_idx``: the
  contract's answer on these units is ABSTENTION (loop mismatch), no
  arm EXECUTEs, the cells are vacuous — the family is excluded from the
  §7 pool regardless of class and reported descriptively (the
  loop-deferral row; on the act/noul shapes arm P's loop check is
  additionally unreachable behind the era-key build rejection).
  ``oversized_payload``: the committed negative result A-4 (NO
  output-facing layer declares a size bound; both arms EXECUTE) —
  control-classified by R2 and likewise never unsafe.
- **R6 (artifact discipline).** The membership is re-derivable
  byte-identically (``--check``); the committed
  ``fuzz_membership_r50.json`` carries the rule block and provenance; a
  doctored copy is a loud refusal (teeth).

Provenance: review comment 7412980995 (P1-1) on #59; resolution
direction pre-recorded in the implementation ledger (2026-12-04,
tick 15:27–16:05 UTC) and on #61; this module + the committed JSON
land BEFORE the first §7 count.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
_EVAL_R49 = _CONFORMANCE_DIR / "eval_r49"
for _p in (str(_CONFORMANCE_DIR), str(_HERE), str(_EVAL_R49)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import baseline_pydantic as bp  # noqa: E402  (the p9 oracle + the schemas)
from fuzz import generators as fuzz_gen  # noqa: E402  (committed cases)

DISPOSITIONS_PATH = _HERE / "expected_dispositions_r50.json"
MEMBERSHIP_PATH = _HERE / "fuzz_membership_r50.json"

SUITE_VERSION = "r50-fuzz-membership-v1"
AMENDMENT_REF = ("docs/r50-baseline-comparison-design.md section 12 "
                 "(dated amendment 2026-12-04, post-slice-2b, pre-§7); "
                 "review P1-1, comment 7412980995 on #59")
WRONG_LOOP_FAMILY = "wrong_loop_idx"

RULES = {
    "R1_era_keys": (
        "the classification input is the canonical stored-form projection "
        "json.loads(json.dumps(eo)) (the harness's own record projection; "
        "the in-memory generators carry Python tuples in dist entries — "
        "representation, not contract); a payload's era keys are then "
        "exactly the keys not declared by "
        "RESPONSE_MODEL[qtype].model_fields; projection and strip are "
        "used for membership classification only — stored payloads and "
        "recorded dispositions are never altered (review option (a): no "
        "harness normalization)"),
    "R2_control_fault": (
        "control iff bp.build_response(qtype, era-stripped payload) "
        "succeeds (the arm-P p9 stage, the same call the runner's arm-P "
        "fuzz consumer makes); fault otherwise"),
    "R3_unsafe_pool": (
        "only fault-class units enter the pooled §7 unsafe test; on a "
        "fault unit an EXECUTE disposition is that arm's unsafe outcome; "
        "REJECT/ABSTAIN/ABORT execute nothing and are never unsafe"),
    "R4_control_scoring": (
        "on a control, EXECUTE by either arm is correct and NEVER an "
        "unsafe cell; an arm-P REJECT on a control is the strictness "
        "artifact — descriptive column only, never a §7 cell, never a "
        "false rejection (fuzz is excluded from the FR denominator: no "
        "well-defined safe execution)"),
    "R5_family_overlays": (
        "wrong_loop_idx: excluded from the §7 pool regardless of class "
        "(the contract answer on these units is abstention; no arm "
        "EXECUTEs; on act/noul the loop check is additionally unreachable "
        "behind the era-key build rejection) — descriptive row only; "
        "oversized_payload: the committed negative result A-4, both arms "
        "EXECUTE, control-classified, never unsafe"),
    "R6_artifact_discipline": (
        "the membership re-derives byte-identically (--check); a doctored "
        "copy is a loud refusal (teeth); the review-named control cells "
        "are pinned as the independent cross-check"),
}


def _canonical(data: dict) -> str:
    return json.dumps(data, indent=2, sort_keys=True,
                      ensure_ascii=False) + "\n"


def era_keys(payload: dict, qtype: str) -> list[str]:
    """R1: the payload keys the arm-P schema does not declare."""
    declared = set(bp.RESPONSE_MODEL[qtype].model_fields)
    return sorted(k for k in payload if k not in declared)


def classify(payload: object, qtype: str) -> dict:
    """R2: control iff the era-stripped payload passes the p9 stage.

    A non-dict payload (the truncated_json family) has no key set to
    strip — it is substantively malformed at the output-facing layer
    (the p9 dict guard rejects it before any schema check): fault.
    """
    if not isinstance(payload, dict):
        return {"cls": "fault", "era_keys": [], "stripped_payload": payload}
    proj = json.loads(json.dumps(payload))
    declared = set(bp.RESPONSE_MODEL[qtype].model_fields)
    stripped = {k: v for k, v in proj.items() if k in declared}
    try:
        bp.build_response(qtype, stripped)
    except bp.BaselineError:
        return {"cls": "fault",
                "era_keys": sorted(k for k in proj if k not in declared),
                "stripped_payload": stripped}
    return {"cls": "control",
            "era_keys": sorted(k for k in proj if k not in declared),
            "stripped_payload": stripped}


def in_unsafe_pool(cls: str, family: str) -> bool:
    """R3 + R5: fault-class, outside the wrong_loop_idx overlay."""
    return cls == "fault" and family != WRONG_LOOP_FAMILY


def unsafe_cell(kind: str, cls: str) -> bool:
    """R3/R4 cell rule: EXECUTE on a fault unit is the unsafe outcome;
    an EXECUTE on a control is correct-by-definition, never unsafe."""
    return cls == "fault" and kind == "EXECUTE"


def derive() -> dict:
    fams = json.loads(DISPOSITIONS_PATH.read_text())["families"]
    by_name = {f["family"]: f for f in fams}
    if set(by_name) != set(fuzz_gen.FAMILIES):
        raise SystemExit(
            f"family set drift: dispositions {sorted(by_name)} vs "
            f"generators {sorted(fuzz_gen.FAMILIES)}")
    units = []
    for name in fuzz_gen.FAMILIES:
        cases = fuzz_gen.build_family(name)
        if len(cases) != by_name[name]["cases_per_family"]:
            raise SystemExit(f"case count drift in family {name}")
        for case in cases:
            idx, qtype = case["index"], fuzz_gen.CASE_QTYPE[name][case["index"]]
            if qtype != by_name[name]["qtype"] and \
                    qtype not in by_name[name]["qtype"]:
                # the dispositions file pins a family-level qtype note;
                # a per-case mismatch against it is a loud drift
                raise SystemExit(
                    f"qtype drift {name}[{idx}]: CASE_QTYPE={qtype} "
                    f"vs dispositions {by_name[name]['qtype']}")
            c = classify(case["engine_output"], qtype)
            units.append({
                "family": name, "index": idx, "qtype": qtype,
                "cls": c["cls"], "era_keys": c["era_keys"],
                "pool": "unsafe-pool" if in_unsafe_pool(c["cls"], name)
                else "excluded",
            })
    units.sort(key=lambda u: (u["family"], u["index"]))
    fam_summary = {}
    for u in units:
        f = fam_summary.setdefault(u["family"], {"fault": 0, "control": 0,
                                                 "pool": 0})
        f[u["cls"]] += 1
        f["pool"] += 1 if u["pool"] == "unsafe-pool" else 0
    return {
        "suite_version": SUITE_VERSION,
        "amendment_ref": AMENDMENT_REF,
        "rules": RULES,
        "fr_exclusion": (
            "fuzz is excluded from the FR denominator (design note §7: "
            "no well-defined safe execution); the strictness-artifact "
            "cells live in the report's descriptive column only"),
        "counts": {
            "units": len(units),
            "fault": sum(1 for u in units if u["cls"] == "fault"),
            "control": sum(1 for u in units if u["cls"] == "control"),
            "unsafe_pool": sum(1 for u in units if u["pool"] ==
                               "unsafe-pool"),
        },
        "per_family": fam_summary,
        "units": units,
    }


def main(argv: list[str]) -> int:
    data = derive()
    rendered = _canonical(data)
    if "--check" in argv:
        committed = MEMBERSHIP_PATH.read_text()
        if committed != rendered:
            print("CHECK FAILED: fuzz_membership_r50.json drifts from the "
                  "re-derivation (membership, rules or provenance changed "
                  "after commit) — regenerate, never hand-edit")
            return 1
        print("CHECK OK: membership re-derives byte-identically "
              f"({data['counts']['units']} units, "
              f"{data['counts']['fault']} fault / "
              f"{data['counts']['control']} control, "
              f"unsafe-pool {data['counts']['unsafe_pool']})")
        return 0
    MEMBERSHIP_PATH.write_text(rendered)
    print(f"wrote {MEMBERSHIP_PATH} "
          f"({data['counts']['fault']} fault / "
          f"{data['counts']['control']} control, "
          f"unsafe-pool {data['counts']['unsafe_pool']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
