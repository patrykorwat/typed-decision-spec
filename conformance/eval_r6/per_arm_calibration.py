#!/usr/bin/env python3
"""R6 slice 3 — per-arm calibration configs + the calibration drift table
(D-R6-5, issue #57).

The R4 selection machinery is reused VERBATIM: each arm's config artifact
is emitted by `select_thresholds.emit_config` over that arm's committed
run's calibration split (same pre-registered pins: r* = 1/20, delta =
1/10, fixed-sequence descending grid) and consumed through
`select_thresholds.load_config` — schema + semantic mirror validated.
This module adds ONLY the eval_r6 layer:

- the arm descriptor: which confidence basis the arm's config was selected
  over (`declared-distribution-derived` vs `elicited-self-report`), the
  gating-eligibility column (R1 rule: an elicited self-report NEVER gates),
  and the sha256 provenance of both configs and both run manifests;
- the calibration drift table: per-contract rows (tau / rule / certified /
  n_tau / eligibility per arm, deltas exact), plus the pre-registered
  regression flags F3 (certification downgrade) and F4 (gating-eligibility
  loss).  In the committed two-engines shape (the arms' confidence bases
  differ — judge A1/E1) F3/F4 fire BY CONSTRUCTION and render as
  `structural (expected in two-engines shape)` rows: visible, counted, but
  NOT information-bearing.  They become discriminating (information-bearing)
  flags only for same-basis shapes.

Zero changes to eval_r3/eval_r4 modules (D-R6-9); no engine calls; no
clock (the date is CLI-pinned); JSON canonical (sort_keys, indent=2).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_CONFORMANCE_DIR), str(_HERE), str(_CONFORMANCE_DIR / "eval_r3"),
           str(_CONFORMANCE_DIR / "eval_r4")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import select_thresholds  # noqa: E402  (R4 machinery, reused verbatim)

ARTIFACT_VERSION = "r6-calibration-drift-v1"
BASIS_DECLARED = "declared-distribution-derived"
BASIS_ELICITED = "elicited-self-report"
CONFIDENCE_BASES = (BASIS_DECLARED, BASIS_ELICITED)
SHAPE_TWO_ENGINES = "two-engines"
SHAPE_SAME_BASIS = "same-basis"
NOT_ELIGIBLE_NOTE = "not-eligible (no native distributions, R1 rule)"
ELIGIBLE_NOTE_PREFIX = "eligible (declared distributions; "
STRUCTURAL_NOTE = "structural (expected in two-engines shape)"
F3_FLAG = "F3_certification_downgrade"
F4_FLAG = "F4_gating_eligibility_loss"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def arm_descriptor(label: str, run_dir, config_path, confidence_basis: str) -> dict:
    """The eval_r6 arm descriptor for the drift table.

    `confidence_basis` is an explicit, pre-registered statement about the
    arm (NOT inferred): declared-distribution-derived = the engine returns
    native probability distributions the confidence derives from (arm-A,
    Jev); elicited-self-report = the confidence is the model's own
    elicited number, mapped into the normalized shapes (arm-B, Mistral
    driver).  The descriptor cross-checks the basis against the run
    manifest's authorship disclosure (arm-B manifests carry
    engine.labeling.authorship; arm-A predates the disclosure plumbing
    and must not carry it) — a basis/disclosure mismatch refuses loudly.
    """
    if confidence_basis not in CONFIDENCE_BASES:
        raise ValueError(
            f"{label}: unknown confidence basis {confidence_basis!r} "
            f"(expected one of {list(CONFIDENCE_BASES)})")
    run_dir = Path(run_dir)
    config_path = Path(config_path)
    manifest = json.loads(
        (run_dir / "run_manifest.json").read_text("utf-8"))
    labeling = manifest.get("engine", {}).get("labeling")
    if confidence_basis == BASIS_ELICITED:
        if not (isinstance(labeling, dict) and labeling.get("authorship")):
            raise ValueError(
                f"{label}: confidence basis {BASIS_ELICITED!r} requires an "
                "authorship disclosure in the run manifest's engine block "
                "(engine.labeling.authorship) — none found")
        authorship = labeling["authorship"]
        if not isinstance(authorship, dict) or not authorship:
            raise ValueError(
                f"{label}: engine.labeling.authorship is empty")
    else:
        if labeling:
            raise ValueError(
                f"{label}: confidence basis {BASIS_DECLARED!r} but the run "
                "manifest carries an authorship disclosure (engine.labeling) "
                "— basis and disclosure disagree")
    cfg = select_thresholds.load_config(config_path)
    eligible = confidence_basis == BASIS_DECLARED
    return {
        "label": label,
        "run_dir": run_dir.name,
        "confidence_basis": confidence_basis,
        "gating_eligibility": (
            ELIGIBLE_NOTE_PREFIX + "per-contract rows below)"
            if eligible else NOT_ELIGIBLE_NOTE),
        "config_sha256": _sha256_file(config_path),
        "run_manifest_sha256": _sha256_file(run_dir / "run_manifest.json"),
        "engine_revision": cfg["source"]["engine_revision"],
        "engine_calibration_version":
            cfg["source"]["engine_calibration_version"],
    }


def _entry_summary(entry: dict) -> dict:
    if entry.get("status") == "not_selectable":
        return {"status": "not_selectable"}
    return {
        "tau": entry["tau"],
        "rule_id": entry["rule_id"],
        "certified": entry["certified"],
        "n_decided_calib": entry["n_decided_calib"],
    }


def _has_tau(entry: dict) -> bool:
    return entry.get("status") != "not_selectable"


def _arm_eligibility(basis: str, entry: dict) -> str:
    """The gating-eligibility cell for one (arm, contract).

    Tooth 6 (invariant guard, judge E3): an elicited-self-report arm
    NEVER renders eligible — the R1 rule refuses gating on a
    self-reported confidence, whatever its numeric value.
    """
    if basis == BASIS_ELICITED:
        return NOT_ELIGIBLE_NOTE
    if _has_tau(entry):
        return f"eligible (tau={entry['tau']})"
    return "not eligible (not_selectable)"


def _row(contract: str, basis_a: str, entry_a: dict,
         basis_b: str, entry_b: dict) -> dict:
    a, b = _entry_summary(entry_a), _entry_summary(entry_b)
    if _has_tau(entry_a) and _has_tau(entry_b):
        tau_move = {"from": entry_a["tau"], "to": entry_b["tau"],
                    "delta": entry_b["tau"] - entry_a["tau"]}
    else:
        tau_move = None
    downgrade = bool(
        _has_tau(entry_a) and _has_tau(entry_b)
        and entry_a["certified"] and not entry_b["certified"])
    return {
        "contract": contract,
        "arm_A": a,
        "arm_B": b,
        "tau_move": tau_move,
        "rule_changed": (_has_tau(entry_a) and _has_tau(entry_b)
                         and entry_a["rule_id"] != entry_b["rule_id"]),
        "certification_downgrade": downgrade,
        "eligibility": {
            "arm_A": _arm_eligibility(basis_a, entry_a),
            "arm_B": _arm_eligibility(basis_b, entry_b),
        },
    }


def build_drift(cfg_a: dict, cfg_b: dict, desc_a: dict, desc_b: dict,
                run_date: str) -> dict:
    """The calibration drift artifact (D-R6-5): per-contract rows over the
    two loaded (validated) configs, plus the F3/F4 flag rows.  Deterministic:
    contracts sorted, JSON canonical at the writer."""
    if not run_date:
        raise ValueError("run_date is required (CLI-pinned; no clock in "
                         "artifact code paths)")
    sha_a = cfg_a["source"]["dataset_sha256"]
    sha_b = cfg_b["source"]["dataset_sha256"]
    if sha_a != sha_b:
        raise ValueError(
            "the two arms' configs were selected over DIFFERENT datasets "
            f"({sha_a} vs {sha_b}) — calibration drift is only defined "
            "over the same frozen dataset (D-R6-2)")
    basis_a = desc_a["confidence_basis"]
    basis_b = desc_b["confidence_basis"]
    contracts = sorted(set(cfg_a["contracts"]) | set(cfg_b["contracts"]))
    rows = [
        _row(c, basis_a, cfg_a["contracts"][c], basis_b, cfg_b["contracts"][c])
        for c in contracts
    ]
    shape = (SHAPE_TWO_ENGINES if basis_a != basis_b
             else SHAPE_SAME_BASIS)
    flags = []
    if shape == SHAPE_TWO_ENGINES:
        # Judge A1/E1: in the two-engines shape F3/F4 fire BY CONSTRUCTION
        # (an elicited arm never gates; its calibration basis is
        # structurally weaker) — rendered structural, NOT information-
        # bearing.  The surface lists the arm-A contracts at risk so the
        # row is auditable rather than a bare label.
        f3_surface = sorted(
            r["contract"] for r in rows
            if r["arm_A"].get("certified") is True)
        f4_surface = sorted(
            r["contract"] for r in rows
            if r["eligibility"]["arm_A"].startswith("eligible"))
        for flag, surface in ((F3_FLAG, f3_surface), (F4_FLAG, f4_surface)):
            flags.append({
                "flag": flag,
                "kind": "structural",
                "note": STRUCTURAL_NOTE,
                "surface": surface,
                "information_bearing": False,
            })
    else:
        # Same-basis shape: the flags are discriminating — computed from
        # the rows, counted when they fire, silent when they do not.
        f3_surface = sorted(
            r["contract"] for r in rows if r["certification_downgrade"])
        f4_surface = sorted(
            r["contract"] for r in rows
            if r["eligibility"]["arm_A"].startswith("eligible")
            and not r["eligibility"]["arm_B"].startswith("eligible"))
        for flag, surface in ((F3_FLAG, f3_surface), (F4_FLAG, f4_surface)):
            if surface:
                flags.append({
                    "flag": flag,
                    "kind": "computed",
                    "note": "pre-registered regression flag (D-R6-6)",
                    "surface": surface,
                    "information_bearing": True,
                })
    return {
        "artifact_version": ARTIFACT_VERSION,
        "design_note": "docs/r6-multi-model-design.md section 5 (D-R6-5)",
        "recorded_at": run_date,
        "shape": shape,
        "shape_basis": (
            "the arms' confidence bases differ: "
            f"{basis_a} vs {basis_b}" if shape == SHAPE_TWO_ENGINES
            else f"both arms: {basis_a}"),
        "dataset_sha256": sha_a,
        "arms": {"arm_A": desc_a, "arm_B": desc_b},
        "rows": rows,
        "flags": flags,
        "information_bearing_flag_count":
            sum(1 for f in flags if f["information_bearing"]),
        "flag_family_note":
            "F3/F4 are rule-based rows (no p-values); the F1+F2 statistical "
            "family with Holm-Bonferron adjustment lives in the comparison "
            "layer (D-R6-6, slice 4)",
    }


def drift_json_bytes(drift: dict) -> bytes:
    return (json.dumps(drift, indent=2, ensure_ascii=False, sort_keys=True)
            + "\n").encode("utf-8")


def build_drift_from_paths(run_a, config_a, basis_a, run_b, config_b,
                           basis_b, run_date: str) -> dict:
    desc_a = arm_descriptor("arm_A", run_a, config_a, basis_a)
    desc_b = arm_descriptor("arm_B", run_b, config_b, basis_b)
    cfg_a = select_thresholds.load_config(config_a)
    cfg_b = select_thresholds.load_config(config_b)
    return build_drift(cfg_a, cfg_b, desc_a, desc_b, run_date)


def check_drift(committed_path, **kwargs) -> list[str]:
    """Tooth: regenerate the drift artifact in memory from the committed
    inputs and compare bytes with the committed copy."""
    fresh = drift_json_bytes(build_drift_from_paths(**kwargs))
    path = Path(committed_path)
    if not path.exists():
        return [f"calibration drift artifact missing: {path}"]
    if path.read_bytes() != fresh:
        return [f"calibration drift artifact drift: regenerated bytes "
                f"differ from {path}"]
    return []


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(
        description="R6 calibration drift artifact (issue #57 slice 3, "
                    "D-R6-5): per-arm configs + drift rows + F3/F4 flags")
    ap.add_argument("--run-a", required=True)
    ap.add_argument("--config-a", required=True)
    ap.add_argument("--basis-a", required=True,
                    choices=list(CONFIDENCE_BASES))
    ap.add_argument("--run-b", required=True)
    ap.add_argument("--config-b", required=True)
    ap.add_argument("--basis-b", required=True,
                    choices=list(CONFIDENCE_BASES))
    ap.add_argument("--date", required=True,
                    help="CLI-pinned date (no clock in artifact paths)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--check", action="store_true",
                    help="regenerate in memory and compare byte-for-byte "
                         "with --out instead of writing")
    args = ap.parse_args()
    if args.check:
        drift = check_drift(args.out, run_a=args.run_a, config_a=args.config_a,
                            basis_a=args.basis_a, run_b=args.run_b,
                            config_b=args.config_b, basis_b=args.basis_b,
                            run_date=args.date)
        for line in drift:
            print("DRIFT:", line)
        return 1 if drift else 0
    artifact = build_drift_from_paths(
        run_a=args.run_a, config_a=args.config_a, basis_a=args.basis_a,
        run_b=args.run_b, config_b=args.config_b, basis_b=args.basis_b,
        run_date=args.date)
    Path(args.out).write_bytes(drift_json_bytes(artifact))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
