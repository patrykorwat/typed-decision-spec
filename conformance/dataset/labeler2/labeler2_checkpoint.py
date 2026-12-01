#!/usr/bin/env python3
"""Labeler-2 environment checkpoint validator (#44 M3-c, issue #54).

D-M3-3 commits the environment checkpoint BEFORE any labeling output:
the selected model per the pre-registered selection rule (with the branch
fired and why), the identity hash (HF revision for the local-vLLM
branches, harness version for the API-harness branch), the licence
identifier, the serving record, the decoding config, and the per-type
prompt templates.

v2 checkpoint (D-M3-3 v3 delta, 2026-12-01 user ruling): three branches —
* harness-primary: gemini-4-hydrogen via the Antigravity CLI (agy),
  print mode, single-shot, effort high; the harness exposes no sampling
  temperature, so the checkpoint records temperature_controlled=false
  with the harness version pinned instead of a greedy claim;
* primary: openai/gpt-oss-20b on local vLLM — greedy decoding asserted
  (temperature 0 / top_p 1);
* fallback: Qwen/Qwen3-32B-AWQ on local vLLM — same greedy assertion.

The committed files (labeler2/environment_checkpoint.json,
labeler2/prompt_templates.json) are the datum; this module is the
VALIDATOR: it checks the checkpoint's shape and invariants (allowed
model ids only, branch/model consistency, branch-appropriate decoding
and serving records, template variables present as placeholders) and is
loud on any tamper. The Labeler-2 runner must load the environment
through this module so the run cannot start from an unchecked checkpoint.

Run:  python3 conformance/dataset/labeler2/labeler2_checkpoint.py --check
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

CHECKPOINT_SCHEMA = "labeler2-environment-checkpoint"
TEMPLATES_SCHEMA = "labeler2-prompt-templates"

# D-M3-3 (v3 delta): three pre-registered branches. The harness branch
# rides the Antigravity CLI; the local branches ride vLLM on DGX Spark.
HARNESS_MODEL = "gemini-4-hydrogen"
LOCAL_PRIMARY_MODEL = "openai/gpt-oss-20b"
LOCAL_FALLBACK_MODEL = "Qwen/Qwen3-32B-AWQ"
CANDIDATE_TRANSPORT = {
    HARNESS_MODEL: "harness",
    LOCAL_PRIMARY_MODEL: "local-vllm",
    LOCAL_FALLBACK_MODEL: "local-vllm",
}
ALLOWED_BRANCHES = ("harness-primary", "primary", "fallback")
BRANCH_MODEL = {
    "harness-primary": HARNESS_MODEL,
    "primary": LOCAL_PRIMARY_MODEL,
    "fallback": LOCAL_FALLBACK_MODEL,
}
ALLOWED_EFFORTS = ("low", "medium", "high", "xhigh", "max")

# Labeler-2 types and the template variables each prompt consumes.
REQUIRED_TYPES = ("act", "tool", "noul")
TYPE_VARIABLES = {
    "act": ("scenario", "actions"),
    "tool": ("spec_excerpt", "current_state", "steps"),
    "noul": ("excerpt", "question"),
}

_RUN_REV_RE = re.compile(r"(?:agy-[0-9][0-9A-Za-z.\-]*|[0-9a-f]{40})$")


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"missing required file: {path}")
    except json.JSONDecodeError as exc:
        raise SystemExit(f"malformed JSON in {path}: {exc}")


def _is_nonempty_str(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_checkpoint(doc: dict) -> list:
    """Shape + invariants of the environment checkpoint. [] = valid."""
    fails: list = []

    def bad(msg: str) -> None:
        fails.append(msg)

    if doc.get("schema") != CHECKPOINT_SCHEMA:
        bad(f"schema must be {CHECKPOINT_SCHEMA!r}")
    if doc.get("version") != 2:
        bad("version must be 2 (v3 delta: three-branch selection rule)")
    for key in ("checkpoint_utc", "rule", "selection", "model", "serving",
                "decoding"):
        if key not in doc or not isinstance(doc.get(key), (str, dict)):
            bad(f"missing or empty field: {key}")

    sel = doc.get("selection", {})
    branch = sel.get("branch")
    if branch not in ALLOWED_BRANCHES:
        bad(f"selection.branch must be one of {sorted(ALLOWED_BRANCHES)}")
    model_id = sel.get("model_id")
    if model_id not in CANDIDATE_TRANSPORT:
        bad(f"selection.model_id {model_id!r} is not one of the "
            f"pre-registered candidates {sorted(CANDIDATE_TRANSPORT)}")
    if branch in BRANCH_MODEL and model_id != BRANCH_MODEL[branch]:
        bad(f"selection.branch {branch!r} must carry model_id "
            f"{BRANCH_MODEL[branch]!r}")
    rationale = sel.get("branch_rationale")
    if not (isinstance(rationale, list) and rationale
            and all(isinstance(r, str) and r.strip() for r in rationale)):
        bad("selection.branch_rationale must be a non-empty list of "
            "non-empty strings (the runner records which branch fired "
            "and why)")

    transport = CANDIDATE_TRANSPORT.get(model_id)

    model = doc.get("model", {})
    run_rev = model.get("run_revision", "")
    if not (isinstance(run_rev, str) and _RUN_REV_RE.fullmatch(run_rev)):
        bad("model.run_revision must be a 40-hex git revision or an "
            "agy-<version> harness revision")
    if not str(model.get("licence", "")).strip():
        bad("model.licence must be a non-empty licence identifier")
    if model.get("gated") is not False:
        bad("model.gated must be false (a gated candidate is not usable "
            "without credentials)")

    serving = doc.get("serving", {})
    if transport == "harness":
        if serving.get("mode") != "api-harness":
            bad("serving.mode must be 'api-harness' for the harness branch")
        if serving.get("harness") != "agy":
            bad("serving.harness must be 'agy' (the pre-registered "
                "API harness)")
        if not _is_nonempty_str(serving.get("harness_version")):
            bad("serving.harness_version must be recorded (identity "
                "pin in place of an HF revision)")
        if not _is_nonempty_str(serving.get("endpoint")):
            bad("serving.endpoint must record the exact invocation shape")
    else:
        if not str(serving.get("vllm_version", "")).strip():
            bad("serving.vllm_version must be recorded (D-M3-3 local path)")
        if not str(serving.get("vllm_image", "")).strip():
            bad("serving.vllm_image must be recorded")

    dec = doc.get("decoding", {})
    if transport == "harness":
        if dec.get("mode") != "harness":
            bad("decoding.mode must be 'harness' for the harness branch")
        if dec.get("single_shot") is not True:
            bad("decoding.single_shot must be true (print mode, one "
                "completion per unit)")
        if dec.get("effort") not in ALLOWED_EFFORTS:
            bad(f"decoding.effort must be one of {sorted(ALLOWED_EFFORTS)}")
        if dec.get("temperature_controlled") is not False:
            bad("decoding.temperature_controlled must be false (the "
                "harness exposes no sampling controls; recorded honestly, "
                "never claimed as greedy)")
    else:
        if dec.get("temperature") != 0:
            bad("decoding.temperature must be 0 (greedy, D-M3-3 local "
                "path)")
        if dec.get("greedy") is not True:
            bad("decoding.greedy must be true")
        if dec.get("top_p") != 1:
            bad("decoding.top_p must be 1 under greedy decoding")
        mt = dec.get("max_tokens")
        if not (isinstance(mt, int) and not isinstance(mt, bool) and mt > 0):
            bad("decoding.max_tokens must be a positive integer")
    return fails


def validate_templates(doc: dict) -> list:
    """Per-type prompt templates: present, variable-filled. [] = valid."""
    fails: list = []
    if doc.get("schema") != TEMPLATES_SCHEMA:
        fails.append(f"schema must be {TEMPLATES_SCHEMA!r}")
    if doc.get("version") != 1:
        fails.append("version must be 1")
    for qtype in REQUIRED_TYPES:
        t = doc.get(qtype)
        if not isinstance(t, dict):
            fails.append(f"missing prompt template for type {qtype!r}")
            continue
        for key in ("instruction", "input_template", "output_vocabulary",
                    "variables"):
            if not t.get(key):
                fails.append(f"{qtype}: template field {key!r} is missing "
                             f"or empty")
        input_template = str(t.get("input_template", ""))
        for var in TYPE_VARIABLES[qtype]:
            if "{" + var + "}" not in input_template:
                fails.append(f"{qtype}: input_template lacks the "
                             f"{{{var}}} placeholder")
        declared = t.get("variables")
        if isinstance(declared, list):
            for var in TYPE_VARIABLES[qtype]:
                if var not in declared:
                    fails.append(f"{qtype}: variables list misses "
                                 f"required {var!r}")
    return fails


def validate_all() -> list:
    """Validate both committed files; [] = checkpoint is well-formed."""
    ck = _load(HERE / "environment_checkpoint.json")
    tp = _load(HERE / "prompt_templates.json")
    return validate_checkpoint(ck) + validate_templates(tp)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Validate the committed Labeler-2 environment "
                    "checkpoint and prompt templates")
    ap.add_argument("--check", action="store_true",
                    help="validate the committed files and exit 1 on any "
                         "failure (loud)")
    args = ap.parse_args()
    fails = validate_all()
    for f in fails:
        print(f, file=sys.stderr)
    print(f"labeler2 checkpoint: {len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
