#!/usr/bin/env python3
"""R2 mapping-table generator + pin manager (#44 M1, re-cut #52, R2-D4).

Design decisions (recorded BEFORE implementation):

* NON-CHERRY-PICKABLE SPLITS (R2-D4): the cluster->split assignment is
  computed by this documented deterministic script; the GENERATED table
  is committed (mapping_table.json). Reproducing from the recorded
  inputs (seed + algorithm_version + cluster-inventory hash) reproduces
  the table byte-for-byte; any hand edit is a visible diff, and the
  suite re-runs the reproduction and compares (R2-D9 check 2).
* EXACT R2-D5 TARGETS (#52 re-cut; supersedes the M1 draft 1:1:1 and
  the batch-time cluster-proportional re-cuts): per QType the corpus is
  cut to the exact case-count targets noul 20/80/200, act 15/60/100,
  tool 15/60/100 (the 1:4:10 ratio). Per type the clusters are ranked
  by sha256(seed + "|" + cluster_id) (seed recorded in the table; NO
  fresh random draw at the re-cut) and the dev subset is the subset
  whose case sizes sum EXACTLY to the dev target, chosen by the
  canonical tie-break: the lexicographically MAXIMAL indicator vector
  in rank order (greedily include the earliest-ranked cluster whenever
  the remainder stays feasible — integer DP over the ranked list).
  Calibration is chosen the same way from the remaining clusters;
  test is the remainder. The per-type corpus totals MUST equal the
  per-type target totals (asserted) — that equality is what makes
  "test = the remainder" exact.
* LEAKAGE KEY = CLUSTER: all cases of one cluster land in the SAME
  split by construction (the assignment is per cluster, not per case).
* MACHINERY-SEED RETIREMENT (#52): after the one-shot re-cut the table
  carries policy "pinned" and becomes the DATUM. The per-batch workflow
  of mechanically re-cutting every cluster on corpus growth ENDS:
  --write refuses to overwrite a pinned table; a deliberate re-pin must
  go through --new-pin (bumps pin_revision, requires a design-note
  reference) and leaves a committed cut-log entry. Reproduction stays
  available as a tamper alarm: adding/removing cases or clusters after
  the pin trips the reproduction check LOUDLY instead of silently
  re-cutting the splits.
* INVENTORY HASH: the table records a hash over the full cluster
  inventory (cluster_id -> size -> member-case file sha256s), so
  reproduction is keyed by the exact committed inputs, not just the
  current cluster set — a generator code change that would silently
  alter the mapping is caught by algorithm_version + the reproduction
  comparison.

Run:  python3 conformance/dataset/gen_mapping.py --check     # reproduce + compare
      python3 conformance/dataset/gen_mapping.py --write     # write (draft tables only)
      python3 conformance/dataset/gen_mapping.py --new-pin --design-ref <ref>
                                                             # deliberate re-pin of a pinned table
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES_DIR = HERE / "cases"
TABLE_PATH = HERE / "mapping_table.json"

SCHEMA_VERSION = 2
ALGORITHM_VERSION = "r2-d5-exact-v1"
# Recorded re-cut seed (lineage of r2-m1-seed-4; NO fresh draw at the pin).
DEFAULT_SEED = "r2-m1-seed-4"
# The R2-D5 ratio, realized as exact per-type case-count targets (#52).
R2D5_TARGETS = {
    "noul": {"dev": 20, "calibration": 80, "test": 200},
    "act": {"dev": 15, "calibration": 60, "test": 100},
    "tool": {"dev": 15, "calibration": 60, "test": 100},
}
PROPORTIONS = {"dev": 1, "calibration": 4, "test": 10}
SPLITS = ("dev", "calibration", "test")
PINNED_NOTE = (
    "R2-D5 exact-target re-cut at M2 volume completion (#52); machinery "
    "retired — this table is the datum, re-cuts require a new pin."
)


def load_committed() -> dict | None:
    """The committed table when present, else None."""
    if TABLE_PATH.exists():
        return json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    return None


def current_seed(table: dict | None = None) -> str:
    """The committed table's seed when present, else the default."""
    table = table if table is not None else load_committed()
    if table and table.get("seed"):
        return str(table["seed"])
    return DEFAULT_SEED


def _case_content_sha256(case: dict) -> str:
    """Hash of the case's canonical content EXCLUDING the split field.

    The mapping table DEFINES the split, so the pinned inventory must be
    split-independent: re-syncing the per-case split fields to a new
    assignment must not change the inventory hash (#52).
    """
    content = {k: v for k, v in case.items() if k != "split"}
    return hashlib.sha256(canonical(content)).hexdigest()


def cluster_inventory() -> dict:
    """{qtype: {cluster_id: {size, cases: {case_id: content_sha256}}}}."""
    inv: dict = {}
    for qtype_dir in sorted(CASES_DIR.iterdir()):
        if not qtype_dir.is_dir():
            continue
        for path in sorted(qtype_dir.glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            qtype = case["qtype"]
            cid = case["cluster_id"]
            cluster = inv.setdefault(qtype, {}).setdefault(
                cid, {"size": 0, "cases": {}})
            cluster["cases"][case["case_id"]] = _case_content_sha256(case)
            cluster["size"] += 1
    return inv


def inventory_hash(inv: dict) -> str:
    return hashlib.sha256(canonical(inv)).hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(
        obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _ranked(inv_one_type: dict, seed: str) -> list:
    """Cluster ids ranked by (sha256(seed|cluster), cluster_id)."""
    return sorted(
        inv_one_type,
        key=lambda c: (hashlib.sha256(f"{seed}|{c}".encode()).hexdigest(), c),
    )


def _exact_subset(ranked: list, sizes: dict, target: int) -> set:
    """Earliest-ranked-inclusive subset summing EXACTLY to target.

    reachable[i][rem] == True iff some subset of ranked[i:] sums to rem.
    Reconstruction greedily INCLUDES the earliest-ranked cluster whenever
    the remainder stays feasible — the lexicographically maximal
    indicator vector in rank order (canonical tie-break, #52 judge
    condition). Raises when no subset reaches the target.
    """
    n = len(ranked)
    # reachable[i] = set of remainders achievable from ranked[i:]
    reachable = [set() for _ in range(n + 1)]
    reachable[n].add(0)
    for i in range(n - 1, -1, -1):
        s = sizes[ranked[i]]
        reachable[i] = set(reachable[i + 1])
        for rem in reachable[i + 1]:
            if rem + s <= target:
                reachable[i].add(rem + s)
    if target not in reachable[0]:
        raise SystemExit(
            f"no cluster subset sums exactly to target {target} "
            f"(sizes {[sizes[c] for c in ranked]})")
    chosen: set = set()
    rem = target
    for i in range(n):
        s = sizes[ranked[i]]
        if rem - s in reachable[i + 1]:
            chosen.add(ranked[i])
            rem -= s
    assert rem == 0
    return chosen


def assign_clusters(inv: dict, seed: str) -> list:
    """Deterministic cluster->split assignment at the exact R2-D5 targets."""
    assignments = []
    for qtype in sorted(inv):
        targets = R2D5_TARGETS[qtype]
        sizes = {c: inv[qtype][c]["size"] for c in inv[qtype]}
        total = sum(sizes.values())
        want_total = sum(targets.values())
        if total != want_total:
            raise SystemExit(
                f"{qtype}: corpus {total} cases != R2-D5 target total "
                f"{want_total}; the re-cut runs once at target volume (#52)")
        ranked = _ranked(inv[qtype], seed)
        dev = _exact_subset(ranked, sizes, targets["dev"])
        rest = [c for c in ranked if c not in dev]
        calib = _exact_subset(rest, sizes, targets["calibration"])
        test = set(rest) - calib
        n_test = sum(sizes[c] for c in test)
        if n_test != targets["test"]:
            raise SystemExit(
                f"{qtype}: test remainder {n_test} != target "
                f"{targets['test']}")
        for split, clusters in (("dev", dev), ("calibration", calib),
                                ("test", test)):
            for cluster in sorted(clusters):
                assignments.append(
                    {"cluster_id": cluster, "qtype": qtype, "split": split})
    return sorted(assignments, key=lambda a: a["cluster_id"])


def build_table(seed: str, pin_revision: int = 1) -> dict:
    inv = cluster_inventory()
    table = {
        "schema_version": SCHEMA_VERSION,
        "seed": seed,
        "algorithm_version": ALGORITHM_VERSION,
        "inventory_hash": inventory_hash(inv),
        "proportions": PROPORTIONS,
        "targets": {q: dict(R2D5_TARGETS[q]) for q in sorted(R2D5_TARGETS)},
        "policy": "pinned",
        "pin_revision": pin_revision,
        "generated_by": "conformance/dataset/gen_mapping.py",
        "note": PINNED_NOTE,
        "assignments": assign_clusters(inv, seed),
    }
    if not table["assignments"]:
        raise SystemExit("no case files found under conformance/dataset/cases/")
    return table


def regenerate(table: dict | None = None) -> dict:
    """Rebuild the table from the recorded inputs (tamper alarm)."""
    table = table if table is not None else load_committed()
    seed = current_seed(table)
    rev = int(table["pin_revision"]) if table and table.get("pin_revision") else 1
    return build_table(seed, pin_revision=rev)


def table_hash(table: dict) -> str:
    return hashlib.sha256(canonical(table)).hexdigest()


def _write(table: dict) -> None:
    TABLE_PATH.write_text(
        json.dumps(table, indent=2, ensure_ascii=False, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="reproduce from recorded inputs and compare")
    ap.add_argument("--write", action="store_true",
                    help="write the regenerated table (refuses when pinned)")
    ap.add_argument("--new-pin", action="store_true",
                    help="deliberate re-pin of a pinned table (bumps pin_revision)")
    ap.add_argument("--design-ref", default="",
                    help="design-note/issue reference recorded for --new-pin")
    args = ap.parse_args()
    table = regenerate()
    committed = load_committed()
    if args.check or not (args.write or args.new_pin):
        if committed is None:
            print("mapping table: no committed table to compare",
                  file=sys.stderr)
            return 1
        if committed == table:
            print("mapping table: reproduction MATCHES committed table")
            return 0
        print("mapping table: reproduction DIFFERS from committed table "
              "(inputs changed after the pin — loud, by design)",
              file=sys.stderr)
        return 1
    if args.new_pin:
        if committed is None:
            rev = 1
        else:
            if committed.get("policy") != "pinned":
                raise SystemExit("--new-pin requires a pinned table; use --write")
            rev = int(committed["pin_revision"]) + 1
            print(f"re-pinning: pin_revision {rev} (design ref: "
                  f"{args.design_ref or 'MISSING — required'})")
            if not args.design_ref:
                return 1
        table = build_table(current_seed(committed), pin_revision=rev)
    elif committed is not None and committed.get("policy") == "pinned":
        print("mapping table is PINNED (#52): --write refuses to re-cut; "
              "use --new-pin --design-ref <ref> for a deliberate re-pin",
              file=sys.stderr)
        return 1
    _write(table)
    print(f"mapping table written: {TABLE_PATH} "
          f"({len(table['assignments'])} clusters, pin_revision "
          f"{table['pin_revision']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
