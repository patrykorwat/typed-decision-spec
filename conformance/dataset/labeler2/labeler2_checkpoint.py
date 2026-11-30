#!/usr/bin/env python3
"""Labeler-2 environment checkpoint validator (#44 M3-c, issue #54).

D-M3-3 commits the environment checkpoint BEFORE any labeling output:
the selected model per the pre-registered selection rule (with the branch
fired and why), the exact checkpoint hash (HF revision), the licence
identifier, the vLLM version, the decoding config (temperature 0 /
greedy), and the per-type prompt templates.

The committed files (labeler2/environment_checkpoint.json,
labeler2/prompt_templates.json) are the datum; this module is the
VALIDATOR: it checks the checkpoint's shape and invariants (allowed
model ids only, branch/model consistency, greedy decoding, template
variables present as placeholders) and is loud on any tamper. The
Labeler-2 runner (the next M3-c step) must load the environment through
this module so the run cannot start from an unchecked checkpoint.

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

# D-M3-3: deterministic selection rule with exactly one named fallback.
PRIMARY_MODEL = "openai/gpt-oss-20b"
FALLBACK_MODEL = "Qwen/Qwen3-32B-AWQ"
ALLOWED_MODELS = {PRIMARY_MODEL, FALLBACK_MODEL}
ALLOWED_BRANCHES = {"primary", "fallback"}
BRANCH_MODEL = {"primary": PRIMARY_MODEL, "fallback": FALLBACK_MODEL}

# Labeler-2 types and the template variables each prompt consumes.
REQUIRED_TYPES = ("act", "tool", "noul")
TYPE_VARIABLES = {
    "act": ("scenario", "actions"),
    "tool": ("spec_excerpt", "current_state", "steps"),
    "noul": ("excerpt", "question"),
}


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"missing required file: {path}")
    except json.JSONDecodeError as exc:
        raise SystemExit(f"malformed JSON in {path}: {exc}")


def validate_checkpoint(doc: dict) -> list:
    """Shape + invariants of the environment checkpoint. [] = valid."""
    fails: list = []

    def bad(msg: str) -> None:
        fails.append(msg)

    if doc.get("schema") != CHECKPOINT_SCHEMA:
        bad(f"schema must be {CHECKPOINT_SCHEMA!r}")
    if doc.get("version") != 1:
        bad("version must be 1")
    for key in ("checkpoint_utc", "rule", "selection", "model", "serving",
                "decoding"):
        if key not in doc or not isinstance(doc.get(key), (str, dict)):
            bad(f"missing or empty field: {key}")

    sel = doc.get("selection", {})
    branch = sel.get("branch")
    if branch not in ALLOWED_BRANCHES:
        bad(f"selection.branch must be one of {sorted(ALLOWED_BRANCHES)}")
    model_id = sel.get("model_id")
    if model_id not in ALLOWED_MODELS:
        bad(f"selection.model_id {model_id!r} is not one of the two "
            f"pre-registered candidates {sorted(ALLOWED_MODELS)}")
    if branch in BRANCH_MODEL and model_id != BRANCH_MODEL[branch]:
        bad(f"selection.branch {branch!r} must carry model_id "
            f"{BRANCH_MODEL[branch]!r}")
    rationale = sel.get("branch_rationale")
    if not (isinstance(rationale, list) and rationale
            and all(isinstance(r, str) and r.strip() for r in rationale)):
        bad("selection.branch_rationale must be a non-empty list of "
            "non-empty strings (the runner records which branch fired "
            "and why)")

    model = doc.get("model", {})
    rev = model.get("hf_revision_sha", "")
    if not (isinstance(rev, str) and re.fullmatch(r"[0-9a-f]{40}", rev)):
        bad("model.hf_revision_sha must be a 40-hex git revision")
    if not str(model.get("licence", "")).strip():
        bad("model.licence must be a non-empty licence identifier")
    if model.get("gated") is not False:
        bad("model.gated must be false (a gated candidate is not "
            "downloadable without credentials)")

    serving = doc.get("serving", {})
    if not str(serving.get("vllm_version", "")).strip():
        bad("serving.vllm_version must be recorded (D-M3-3)")
    if not str(serving.get("vllm_image", "")).strip():
        bad("serving.vllm_image must be recorded")

    dec = doc.get("decoding", {})
    if dec.get("temperature") != 0:
        bad("decoding.temperature must be 0 (greedy, D-M3-3)")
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
