#!/usr/bin/env python3
"""R4 threshold selection on calibration records (issue #46).

Implements the pre-registered selection rule of
`docs/r4-calibration-design.md`:

- **D-R4-2 (selection data / hygiene).** The only door into selection is
  `collect_calibration_units`, which consumes run records plus the
  frozen case map and REFUSES anything whose case split is not
  `calibration` — test-split records structurally cannot reach the
  selection API. The per-contract `loopIdx` is likewise observed from
  calibration records only (D-R4-8).
- **D-R4-1 (grid).** Candidate thresholds are the integers 0..100 on the
  Pct scale; the fixed sequence runs in the pinned DESCENDING order
  100, 99, ..., 0.
- **D-R4-3 (certification + multiplicity).** A candidate tau with n_tau
  decided / k_tau erroring calibration units is certified iff
  P(X <= k_tau) <= delta for X ~ Bin(n_tau, r*) — EXACT arithmetic via
  `certify`. Candidates are tested in the pinned descending order, each
  at level delta, and the sequence STOPS at the first non-certified
  candidate; the certified set is the contiguous suffix above the stop
  and the selected point is the SMALLEST tau in that suffix.
  Fixed-sequence testing controls the FWER at level delta without a
  multiplicity penalty; points below the stop are NOT certified even if
  their plug-in risk looks fine (conservativity, disclosed).
- **D-R4-4 (fallback).** Empty suffix -> empirical plug-in: the smallest
  tau whose plug-in selective risk k/n <= r* among candidates with
  n >= 30 (n = 0 ineligible — no 0/0); ties on risk -> smallest tau. If
  even that fails: `no_operating_point` — the contract's tau stays the
  Lean-pinned 75 as `carried_pinned: true`, clearly not selected by data.
- **D-R4-5 (decided/error semantics).** Reused VERBATIM from R3
  (`metrics.observe_unit`): decided = the gate's own classification at
  (qtype, tau) on the honest call-site; error = decided payload
  disagreeing with the computed gold; abstained/invalid units never
  enter n_tau, and an invalid calibration unit refuses loudly.
- **D-R4-7 (missing contracts).** A contract with zero calibration
  units is emitted as `not_selectable` (no tau anywhere in its subtree).
- **D-R4-10 (config artifact).** `build_config` emits the canonical
  config dict (STRICT ints; validated field-by-field before emission).
  The JSON artifact (`calibration_config.json`), its JSON schema
  (`config_schema.json`, draft 2020-12 subset validator) and the loader
  (`load_config` + `calib_for` — schema validation, then the mirror
  re-checks the schema cannot express: cross-field rule consistency,
  k <= n, the recomputed exact tail, the pinned r*/delta) live here; the
  loader's `calib_for` instantiates the adapter Calib objects from the
  loaded artifact (the "consumable by the adapter" acceptance
  criterion, tooth 4).

No engine calls; no test-split access; no floats on the selection path.
"""

from __future__ import annotations

import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

import certify

# Import the R3 classification layer from the sibling package (same
# join/decided/error semantics — D-R4-5 reuses them verbatim).
_HERE = Path(__file__).resolve().parent
_CONFORMANCE_DIR = _HERE.parent
for _p in (str(_CONFORMANCE_DIR), str(_CONFORMANCE_DIR / "eval_r3")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import metrics  # noqa: E402

CONTRACTS = ("noul", "act", "tool", "score")
GRID = tuple(range(100, -1, -1))          # D-R4-1/D-R4-3 pinned order
FALLBACK_FLOOR = 30                       # D-R4-4: n_tau >= 30 eligibility
CARRIED_PINNED_TAU = 75                   # D-R4-4: the Lean-pinned carry

RULE_CERTIFIED = "fixed-sequence-smallest-certified"
RULE_FALLBACK = "empirical-plug-in"
RULE_CARRIED = "carried-pinned"

EXCHANGE_NOTE = (
    "holds under unit-level exchangeability of calibration units")
FALLBACK_NOTE = (
    "not certified; empirical plug-in point on the calibration split")
CARRIED_NOTE = (
    "not certified; carried Lean-pinned tau, not selected by data")
CONFIG_VERSION = "r4-config-v1"


def _strict_int(x, name: str) -> int:
    if type(x) is not int:
        raise TypeError(
            f"{name} must be a strict int (bool/float/str refused), got "
            f"{type(x).__name__}: {x!r}")
    return x


# --- the selection door (D-R4-2) -------------------------------------------------

def calibration_records(records: list, cases: dict) -> list:
    """Loader-side filter: only the run records whose frozen case carries
    split == "calibration" (the split map lives in the dataset, not in
    the records). Callers pass its OUTPUT to `build_config`; handing the
    full record set to the selection door itself is a loud refusal (see
    `collect_calibration_units`)."""
    out = []
    for record in records:
        case_id = record["case_id"]
        case = cases.get(case_id)
        if case is None:
            raise ValueError(
                f"{case_id}: record without a frozen case (selection "
                "refuses to join golds outside the frozen dataset)")
        if case.get("split") == "calibration":
            out.append(record)
    return out


def collect_calibration_units(records: list, cases: dict) -> dict:
    """Group run records into per-contract calibration unit lists.

    `cases` maps case_id -> frozen case (with golds, as produced by
    `run_eval.load_dataset`). Every consumed case must carry
    split == "calibration" — anything else is a LOUD refusal, which is
    the structural form of the frozen-before-held-out hygiene: the
    selection API cannot receive test (or dev) records."""
    out: dict[str, list] = {c: [] for c in CONTRACTS}
    for record in records:
        case_id = record["case_id"]
        case = cases.get(case_id)
        if case is None:
            raise ValueError(
                f"{case_id}: record without a frozen case (selection "
                "refuses to join golds outside the frozen dataset)")
        split = case.get("split")
        if split != "calibration":
            raise ValueError(
                f"{case_id}: selection consumes CALIBRATION records only, "
                f"got split {split!r} (D-R4-2)")
        qtype = record["qtype"]
        if qtype not in out:
            raise ValueError(f"{case_id}: unknown contract {qtype!r}")
        out[qtype].append((record, case))
    return out


def observed_loop_idx(qtype: str, units: list) -> int:
    """D-R4-8: the config's loopIdx is OBSERVED, not chosen — the loop
    index carried by 100% of the contract's calibration records. A
    loop-inconsistent (or loop-unobservable) slice is a loud refusal."""
    loops = set()
    for record, _case in units:
        if record.get("outcome") != "ok" or record.get("normalized") is None:
            continue
        d = record["normalized"]
        if qtype in ("noul", "choice", "multi"):
            key = "loopIdx" if qtype != "multi" else None
            if key is None:
                continue  # multi decisions carry no loop binding
        else:
            key = "confidenceLoopIdx"
        val = d.get(key)
        if type(val) is not int or val < 0:
            raise ValueError(
                f"{record['case_id']}: calibration record lacks a valid "
                f"{key} (got {val!r}); loop binding unobservable")
        loops.add(val)
    if len(loops) != 1:
        raise ValueError(
            f"{qtype}: calibration records are loop-inconsistent "
            f"({sorted(loops)}); no config emitted (D-R4-8 refuses loudly)")
    return next(iter(loops))


# --- the sweep -------------------------------------------------------------------

def sweep_contract(units: list) -> dict:
    """Per-candidate (n_tau, k_tau) over the pinned grid, decided/error
    semantics reused verbatim from R3 (D-R4-5). Invalid calibration
    units refuse loudly; abstained units enter neither count."""
    out = {}
    for tau in GRID:
        n = k = 0
        for record, case in units:
            obs = metrics.observe_unit(record, case, tau)
            if obs["cls"] == "invalid":
                raise ValueError(
                    f"{record['case_id']}#{record.get('sub_index')}: "
                    f"invalid unit in the calibration slice at tau={tau} "
                    "(D-R4-5 refuses the run slice loudly)")
            if obs["cls"] == "decided":
                n += 1
                if obs["correct"] is not True:
                    k += 1
        out[tau] = (n, k)
    return out


def _entry(tau: int, loop_idx: int, n: int, k: int, certified: bool,
           rule_id: str, carried: bool, note: str) -> dict:
    tau = _strict_int(tau, "tau")
    loop_idx = _strict_int(loop_idx, "loopIdx")
    n = _strict_int(n, "n_decided_calib")
    k = _strict_int(k, "k_errors_calib")
    if not (0 <= tau <= 100):
        raise ValueError(f"tau outside the Pct grid: {tau}")
    if loop_idx < 0:
        raise ValueError(f"negative loopIdx: {loop_idx}")
    if not (0 <= k <= n):
        raise ValueError(f"k={k} outside [0, n={n}]")
    tail = certify.binom_tail(n, k, certify.R_STAR)
    entry = {
        "tau": tau,
        "loopIdx": loop_idx,
        "n_decided_calib": n,
        "k_errors_calib": k,
        "certified": bool(certified),
        "tail_num": _strict_int(tail.numerator, "tail_num"),
        "tail_den": _strict_int(tail.denominator, "tail_den"),
        "rule_id": rule_id,
        "carried_pinned": bool(carried),
        "guarantee_note": note,
    }
    if certified and rule_id != RULE_CERTIFIED:
        raise ValueError("a certified row must carry the fixed-sequence rule id")
    if carried and tau != CARRIED_PINNED_TAU:
        raise ValueError("a carried row must carry the Lean-pinned tau")
    return entry


def select_entry(qtype: str, units: list) -> dict:
    """The per-contract config entry (D-R4-3 + D-R4-4)."""
    loop_idx = observed_loop_idx(qtype, units)
    sweep = sweep_contract(units)

    # Fixed sequence (D-R4-3): descending grid, stop at first failure.
    suffix = []
    for tau in GRID:
        n, k = sweep[tau]
        if certify.is_certified(n, k):
            suffix.append(tau)
        else:
            break
    if suffix:
        tau_sel = min(suffix)
        n, k = sweep[tau_sel]
        return _entry(tau_sel, loop_idx, n, k, True, RULE_CERTIFIED,
                      False, EXCHANGE_NOTE)

    # Empirical plug-in fallback (D-R4-4): n >= 30, risk <= r*, smallest tau.
    eligible = [
        tau for tau in GRID
        if sweep[tau][0] >= FALLBACK_FLOOR
        and Fraction(sweep[tau][1], sweep[tau][0]) <= certify.R_STAR
    ]
    if eligible:
        tau_sel = min(eligible)
        n, k = sweep[tau_sel]
        return _entry(tau_sel, loop_idx, n, k, False, RULE_FALLBACK,
                      False, FALLBACK_NOTE)

    # no_operating_point: the Lean-pinned 75 rides along, clearly not
    # selected by data.
    n, k = sweep[CARRIED_PINNED_TAU]
    return _entry(CARRIED_PINNED_TAU, loop_idx, n, k, False, RULE_CARRIED,
                  True, CARRIED_NOTE)


# --- the config artifact (D-R4-10) ------------------------------------------------

def _not_selectable() -> dict:
    # D-R4-7: no tau anywhere in this subtree (tooth 7 greps for it).
    return {"status": "not_selectable",
            "reason": "no calibration units in source run"}


def build_config(source: dict, records: list, cases: dict) -> dict:
    """The canonical R4 config dict over the committed run's calibration
    split. `source` carries the run provenance (all strings):
    run_dir, engine_revision, engine_calibration_version, dataset_sha256,
    run_manifest_sha256."""
    for key in ("run_dir", "engine_revision", "engine_calibration_version",
                "dataset_sha256", "run_manifest_sha256"):
        val = source.get(key)
        if not isinstance(val, str) or not val:
            raise ValueError(f"source.{key} must be a non-empty string")
    grouped = collect_calibration_units(records, cases)
    contracts = {}
    for qtype in CONTRACTS:
        units = grouped[qtype]
        if not units:
            contracts[qtype] = _not_selectable()
        else:
            contracts[qtype] = select_entry(qtype, units)
    return {
        "config_version": CONFIG_VERSION,
        "source": dict(source),
        "selection": {
            "rule_ids": [RULE_CERTIFIED, RULE_FALLBACK, RULE_CARRIED],
            "r_star": {"num": certify.R_STAR.numerator,
                       "den": certify.R_STAR.denominator},
            "delta": {"num": certify.DELTA.numerator,
                      "den": certify.DELTA.denominator},
            "grid": {"min": 0, "max": 100, "step": 1},
            "sequence_order": "descending tau",
        },
        "contracts": contracts,
    }


# --- the config artifact on disk (D-R4-10): emit + load + adapter calib -----------

CONFIG_SCHEMA_PATH = _HERE / "config_schema.json"
_HEX = frozenset("0123456789abcdef")


def build_config_from_run(run_dir, dataset_dir) -> dict:
    """The canonical config over a committed run's calibration split:
    records from `run_dir/records.jsonl`, golds + splits from the frozen
    `dataset_dir` (integrity re-asserted), provenance from the run
    manifest. `run_dir` is recorded by NAME only (paths must not travel
    in the committed artifact)."""
    import metrics  # deferred: the R3 loader layer (same sys.path setup)

    run_dir = Path(run_dir)
    manifest = json.loads(
        (run_dir / "run_manifest.json").read_text("utf-8"))
    records = metrics.load_records(run_dir)
    cases = metrics.load_golds_dataset(Path(dataset_dir), manifest)
    source = {
        "run_dir": run_dir.name,
        "engine_revision": manifest["engine"]["revision"],
        "engine_calibration_version":
            manifest["engine"]["calibration_version"],
        "dataset_sha256": manifest["dataset_sha256"],
        "run_manifest_sha256": hashlib.sha256(
            (run_dir / "run_manifest.json").read_bytes()).hexdigest(),
    }
    return build_config(source, calibration_records(records, cases), cases)


def config_json_bytes(cfg: dict) -> bytes:
    """The canonical serialization (pinned formatting — the artifact pin
    test compares bytes, so this must stay deterministic)."""
    return (json.dumps(cfg, indent=2, ensure_ascii=False)
            + "\n").encode("utf-8")


def emit_config(run_dir, dataset_dir, out_path) -> dict:
    """Regenerate the committed config artifact from the committed run."""
    cfg = build_config_from_run(run_dir, dataset_dir)
    Path(out_path).write_bytes(config_json_bytes(cfg))
    return cfg


def _validate_entry(qtype: str, e: dict) -> None:
    """The mirror layer the schema cannot express: strict ints, cross-
    field rule consistency, k <= n, and the RECOMPUTED exact tail (the
    loader re-derives tail_num/tail_den from (n, k, r*) instead of
    trusting the recorded fraction)."""
    for key in ("tau", "loopIdx", "n_decided_calib", "k_errors_calib",
                "tail_num", "tail_den"):
        if type(e[key]) is not int:
            raise TypeError(
                f"{qtype}: {key} must be a strict int (bool/float/str "
                f"refused), got {type(e[key]).__name__}: {e[key]!r}")
    tau, loop = e["tau"], e["loopIdx"]
    n, k = e["n_decided_calib"], e["k_errors_calib"]
    if not 0 <= tau <= 100:
        raise ValueError(f"{qtype}: tau outside the Pct grid: {tau}")
    if loop < 0:
        raise ValueError(f"{qtype}: negative loopIdx: {loop}")
    if not 0 <= k <= n:
        raise ValueError(f"{qtype}: k={k} outside [0, n={n}]")
    tail = certify.binom_tail(n, k, certify.R_STAR)
    if Fraction(e["tail_num"], e["tail_den"]) != tail:
        raise ValueError(
            f"{qtype}: recorded tail {e['tail_num']}/{e['tail_den']} "
            f"!= recomputed exact binomial tail {tail} at (n={n}, k={k})")
    rule, certified, carried, note = (
        e["rule_id"], e["certified"], e["carried_pinned"],
        e["guarantee_note"])
    if certified:
        if rule != RULE_CERTIFIED or carried:
            raise ValueError(
                f"{qtype}: a certified row must carry the fixed-sequence "
                "rule id and no carried flag")
        if note != EXCHANGE_NOTE:
            raise ValueError(f"{qtype}: a certified row must carry the "
                             "exchangeability guarantee note")
    if rule == RULE_FALLBACK and (certified or carried
                                  or note != FALLBACK_NOTE):
        raise ValueError(f"{qtype}: inconsistent empirical-plug-in row")
    if rule == RULE_CARRIED or carried:
        if rule != RULE_CARRIED or not carried or certified:
            raise ValueError(
                f"{qtype}: carried_pinned must coincide with the "
                "carried-pinned rule id and a non-certified row")
        if tau != CARRIED_PINNED_TAU:
            raise ValueError(
                f"{qtype}: a carried row must carry the Lean-pinned "
                f"tau={CARRIED_PINNED_TAU}, got {tau}")
        if note != CARRIED_NOTE:
            raise ValueError(f"{qtype}: a carried row must carry the "
                             "carried guarantee note")


def _validate_config(cfg: dict) -> None:
    """Semantic pins beyond the schema (D-R4-10): the pre-registered
    r*/delta/grid/order, hash-shaped provenance, the contract set, the
    no-tau-anywhere subtree for `not_selectable`, and per-entry mirror
    validation."""
    if cfg.get("config_version") != CONFIG_VERSION:
        raise ValueError(
            f"config_version must be {CONFIG_VERSION!r}, "
            f"got {cfg.get('config_version')!r}")
    sel = cfg["selection"]
    if sel["rule_ids"] != [RULE_CERTIFIED, RULE_FALLBACK, RULE_CARRIED]:
        raise ValueError("selection.rule_ids drifted from the pinned list")
    if Fraction(sel["r_star"]["num"], sel["r_star"]["den"]) != \
            certify.R_STAR:
        raise ValueError("selection.r_star is not the pinned r* = 1/20")
    if Fraction(sel["delta"]["num"], sel["delta"]["den"]) != certify.DELTA:
        raise ValueError("selection.delta is not the pinned delta = 1/10")
    if sel["grid"] != {"min": 0, "max": 100, "step": 1}:
        raise ValueError("selection.grid drifted from the pinned 0..100/1")
    if sel["sequence_order"] != "descending tau":
        raise ValueError("selection.sequence_order must be the pinned "
                         "descending-tau fixed sequence")
    src = cfg["source"]
    for key in ("dataset_sha256", "run_manifest_sha256"):
        v = src[key]
        if len(v) != 64 or any(c not in _HEX for c in v):
            raise ValueError(
                f"source.{key} must be a 64-hex digest, got {v!r}")
    contracts = cfg["contracts"]
    if set(contracts) != set(CONTRACTS):
        raise ValueError(
            f"contracts must be exactly {sorted(CONTRACTS)}, "
            f"got {sorted(contracts)}")
    for qtype, entry in contracts.items():
        if entry.get("status") == "not_selectable":
            if "tau" in entry or "rule_id" in entry or "loopIdx" in entry:
                raise ValueError(
                    f"{qtype}: a not_selectable subtree must carry no tau "
                    "anywhere (D-R4-7)")
            continue
        _validate_entry(qtype, entry)


def load_config(path) -> dict:
    """Load + fully validate the config artifact: JSON parse, the draft
    2020-12 schema (repo subset validator, loud on unknown keywords),
    then the semantic mirror. Returns the validated dict."""
    import gen_schema

    try:
        cfg = json.loads(Path(path).read_text("utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"config is not valid JSON: {e}") from e
    schema_doc = json.loads(CONFIG_SCHEMA_PATH.read_text("utf-8"))
    errors = gen_schema.validate_against_def(cfg, "CalibrationConfig",
                                             schema_doc)
    if errors:
        raise ValueError("calibration config fails schema (D-R4-10): "
                         + "; ".join(errors))
    _validate_config(cfg)
    return cfg


def calib_for(qtype: str, entry: dict):
    """The adapter calibration object for one loaded config entry (the
    mirror of the Lean `Calib` / `ActCalib` / `ToolCalib` / `ScoreCalib`
    shapes): `noul` carries the binary `{qtype, loopIdx, tau}`; the
    loop-bearing scalar contracts carry `{tau, loopIdx}` (NO qtype —
    separate objects, the response type enforces the pairing); a
    `not_selectable` entry yields None — the honest "no calibration
    record" (`gateOptCalib none`), never a fabricated tau."""
    if entry.get("status") == "not_selectable":
        return None
    tau = _strict_int(entry["tau"], f"{qtype} tau")
    loop = _strict_int(entry["loopIdx"], f"{qtype} loopIdx")
    if not 0 <= tau <= 100:
        raise ValueError(f"{qtype}: tau outside the Pct grid: {tau}")
    if loop < 0:
        raise ValueError(f"{qtype}: negative loopIdx: {loop}")
    if qtype == "noul":
        return {"qtype": "noul", "loopIdx": loop, "tau": tau}
    if qtype in ("act", "tool", "score"):
        return {"tau": tau, "loopIdx": loop}
    raise ValueError(f"unknown contract: {qtype!r}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(
        description="Emit the D-R4-10 calibration config from a "
                    "committed run's calibration split")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--dataset-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    emit_config(args.run_dir, args.dataset_dir, args.out)
    print(f"wrote {args.out}")
