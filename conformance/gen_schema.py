#!/usr/bin/env python3
"""Render the contract artifacts (JSON Schema + TypeScript) from Lean.

Issue #30 — Lean is the single source. The field lists, kinds and
samples come from `conformance/ExportSchemas.lean` (NAMED-FIELD
constructor patterns over the CONSTRUCTED demo responses — a renamed
Lean field breaks that build, so the schema cannot drift silently).
This script is a deterministic RENDERER: same descriptor in, same bytes
out; the committed artifacts must equal the regenerated ones (drift
test in the suite; a hand-edited artifact fails CI).

Kind semantics (stated in Lean, interpreted here):
  pct                integer on the [0,100] scale (a `Pct`; bound proven
                     on the structure) — JSON Schema `integer` rejects
                     booleans, mirroring the strict-int Python mirror
  nat                integer >= 0 (loop indices, argmax)
  declared_options   K >= 2 UNIQUE declared options (`k_ge_2` +
                     `declared_nodup` are constructor obligations)
  probs_dist         the integer distribution: K >= 2 entries on the
                     0..100 scale (per-entry bound proven; the SUM=100
                     normalization is NOT expressible in JSON Schema —
                     enforced by the mirror)
  list_pair_yesno    EXACTLY the ["YES", "NO"] pair (`declared_pair` is
                     a proven equality — exported as a `const`)
  list_string_unique duplicate-free non-empty string list (constructor
                     obligations `*_nodup` / `*_nonempty`)
  list_cost_nums     non-empty list of exact cost numerators (parallel
                     to the non-empty `actions`; the numerator VALUES
                     are the computed map `exactCostNum` — a list, not
                     a record)
  option_*           the gated payloads (`null` = the gate abstained);
                     `option_value` is the score result's payload = the
                     response's own `value` field, hence 0..100
  qtype_enum         the `QType` constructors, in declaration order

Supervisory kinds (issue #34, D-S6 of the #33 design note):

  vocab              unique non-empty string list with NON-EMPTY names
                     (`minLength: 1` — an empty string is not a state
                     name); constructor obligations in Wire.lean
  index_lists        proposals: array (minItems 1) of unique non-empty
                     arrays of integers >= 0 (the vocabulary-relative
                     bound index < len(observations) is NOT expressible
                     in JSON Schema — mirror-enforced)
  successor_lists    transition: array (minItems 1) of rows (minItems 1,
                     one per action) of cells that each carry their own
                     `uniqueItems` (depth-3 duplicate-freeness IS
                     expressible in draft 2020-12); cells may be EMPTY
                     (a non-licensed action has no successors)
  bool_matrix        admissible/safe: array (minItems 1) of non-empty
                     boolean rows (rectilinearity — row length = the
                     actions vocabulary — is NOT expressible)
  bool_vector        invariant: non-empty boolean vector
  option_index_matrix  interpret: array of non-empty rows of nullable
                     cells `anyOf[integer >= 0, null]` (null = no base
                     interpretation for that observation)
  option_action_index  the SupervisedVerdict payload: an action index
                     or `null` (the gate deferred)
  run_step_pair      a NON-OBJECT def (the CostEntry precedent — shape
                     lives in the generator, content computed in Lean):
                     the bare `[stateIndex, counterRemaining]` pair
  state_index_list   the other non-object def: a trace of state indices
                     >= 0, minItems 1 (`runTrace` always includes the
                     start state)

Not expressible in JSON Schema (enforced by the mirror instead, noted
in the README): cross-field bounds (argmax < len(declared)), the
normalization sums (probs.sum = 100, distCostSum = 100), the
selection rules (min exact cost + first-declared tie-break,
selected ∈ vocabulary), the loop-match rule between a calibration and
the response it gates, and per-entry cost weights summing to 100.
For the supervisory tables (#34, D-S7): the vocabulary-relative bounds
(proposal index < len(observations), successor/trace index <
len(states), a run step's state element < len(states) while its
counter element is bounded by the run budget, verdict action index <
len(actions), interpret index < len(actions)), the table length
matches (rows = states) and column rectilinearity (row length =
len(actions) / len(observations)), `admissible ⇒ non-empty transition
cell`, and the `safe` consistency (`safe[i][j] ↔ admissible ∧ ∀
successors invariant`) — the mirror validates an incoming `safe`
table against its recomputation (a forged `safe` fails the mirror
even though it passes the schema).

The schema is additionally CONFORMED against real objects: every
embedded sample (computed in Lean, both the deciding and the abstaining
branch) and every PRODUCTION ADAPTER output must validate, and a battery
of negative probes (booleans, floats, out-of-bounds ints, a swapped
YES/NO pair, extra fields) must be rejected — see
`conformance/conformance.py::test_schema_artifacts_fresh`.

Usage:
  python3 conformance/gen_schema.py           # regenerate + write
  python3 conformance/gen_schema.py --check   # drift check (exit 1 on drift)
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EXPORT_PATH = REPO_ROOT / "conformance" / "ExportSchemas.lean"
SCHEMA_PATH = REPO_ROOT / "schema" / "contracts.schema.json"
TS_PATH = REPO_ROOT / "schema" / "contracts.d.ts"

# Fixed $defs order (deterministic rendering; never sort dynamically).
CONTRACT_DEFS = ["ChoiceResponse", "NoulResponse", "MultiResponse",
                 "ScoreResponse", "ActResponse", "ToolResponse"]
RESULT_DEFS = ["BinaryGateDecision", "ScoreDecisionResult",
               "ActDecisionResult", "ToolDecisionResult", "MultiDecisionResult"]
CALIB_DEFS = ["BinaryCalib", "ScoreCalib", "ActCalib", "ToolCalib"]
SUPPORT_DEFS = ["BinaryDecision", "CostEntry", "CostDist"]
# Issue #34 (D-S6): appended AFTER the existing def groups — no
# reordering of existing keys, so the drift surface stays the new defs.
SUPERVISORY_DEFS = ["SupervisorySystem", "SupervisedVerdict",
                    "BoundedRunStep", "BoundedRunTrace"]

GENERATED_NOTE = (
    "GENERATED by conformance/gen_schema.py from the Lean export "
    "conformance/ExportSchemas.lean — do not hand-edit; the suite's "
    "drift test requires the committed artifacts to equal the "
    "regenerated ones."
)

# module-level shared state for the kind→schema mapping (set per render)
QTYPE_ENUM: list = ["act", "tool", "choice", "noul", "score", "multi"]


def lean_descriptor() -> dict:
    """Run the Lean schema export and parse its JSON descriptor."""
    try:
        proc = subprocess.run(
            ["lake", "env", "lean", "--run", str(EXPORT_PATH)],
            capture_output=True, text=True, cwd=REPO_ROOT, timeout=300,
        )
    except FileNotFoundError as e:
        raise RuntimeError(f"lake not found — build the Lean project first: {e}")
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"Lean schema export timed out after 300s: {e}")
    if proc.returncode != 0:
        raise RuntimeError(
            f"Lean schema export failed (rc={proc.returncode}): {proc.stderr[-2000:]}")
    return json.loads(proc.stdout)


def kind_schema(kind: str, qtype_enum: list) -> dict:
    """The JSON Schema subschema for one field kind."""
    integer = {"type": "integer"}
    pct = {"type": "integer", "minimum": 0, "maximum": 100}
    if kind == "string":
        return {"type": "string"}
    if kind == "list_string":
        return {"type": "array", "items": {"type": "string"}}
    if kind == "list_string_unique":
        return {"type": "array", "items": {"type": "string"},
                "minItems": 1, "uniqueItems": True}
    if kind == "declared_options":
        return {"type": "array", "items": {"type": "string"},
                "minItems": 2, "uniqueItems": True}
    if kind == "probs_dist":
        return {"type": "array", "items": pct, "minItems": 2}
    if kind == "list_pair_yesno":
        # declared_pair is a PROVEN EQUALITY: exactly YES then NO
        return {"type": "array", "prefixItems": [{"const": "YES"}, {"const": "NO"}],
                "items": False, "minItems": 2, "maxItems": 2}
    if kind == "pct":
        return dict(pct)
    if kind == "nat":
        return dict(integer, minimum=0)
    if kind == "list_pct":
        return {"type": "array", "items": pct}
    if kind == "list_cost_nums":
        return {"type": "array", "items": dict(integer, minimum=0), "minItems": 1}
    if kind == "cost_entry":
        return {"$ref": "#/$defs/CostEntry"}
    if kind == "list_cost_dist":
        return {"type": "array", "items": {"$ref": "#/$defs/CostDist"},
                "minItems": 1}
    if kind == "list_binary_decision":
        return {"type": "array", "items": {"$ref": "#/$defs/BinaryDecision"},
                "minItems": 1}
    if kind == "list_option_argmax":
        return {"type": "array", "items": {"enum": ["argmax", None]}}
    if kind == "option_argmax":
        return {"enum": ["argmax", None]}
    if kind == "option_value":
        # the score result's payload IS the response's own value (a Pct):
        # gateScore returns some r.value — the 0..100 bound is proven
        return {"anyOf": [dict(pct), {"type": "null"}]}
    if kind == "option_string":
        return {"anyOf": [{"type": "string"}, {"type": "null"}]}
    if kind == "vocab":
        return {"type": "array",
                "items": {"type": "string", "minLength": 1},
                "minItems": 1, "uniqueItems": True}
    if kind == "index_lists":
        return {"type": "array", "minItems": 1,
                "items": {"type": "array", "minItems": 1,
                          "uniqueItems": True,
                          "items": dict(integer, minimum=0)}}
    if kind == "successor_lists":
        # one row per action; each CELL carries its own uniqueItems
        # (depth-3 duplicate-freeness is expressible); cells may be empty
        return {"type": "array", "minItems": 1,
                "items": {"type": "array", "minItems": 1,
                          "items": {"type": "array", "uniqueItems": True,
                                    "items": dict(integer, minimum=0)}}}
    if kind == "bool_matrix":
        return {"type": "array", "minItems": 1,
                "items": {"type": "array", "minItems": 1,
                          "items": {"type": "boolean"}}}
    if kind == "bool_vector":
        return {"type": "array", "minItems": 1, "items": {"type": "boolean"}}
    if kind == "option_index_matrix":
        return {"type": "array", "minItems": 1,
                "items": {"type": "array", "minItems": 1,
                          "items": {"anyOf": [dict(integer, minimum=0),
                                              {"type": "null"}]}}}
    if kind == "option_action_index":
        return {"anyOf": [dict(integer, minimum=0), {"type": "null"}]}
    if kind == "qtype_enum":
        return {"enum": list(qtype_enum)}
    raise ValueError(f"unknown field kind: {kind!r}")


def object_def(fields: list, samples: list) -> dict:
    """A strict object def: every field required, nothing extra.
    `samples` are REAL objects (computed in Lean or built by the
    production adapter), embedded as `examples` and validated by the
    conformance test."""
    props = {}
    for name, kind in fields:
        props[name] = kind_schema(kind, QTYPE_ENUM)
    return {
        "type": "object",
        "properties": props,
        "required": [name for name, _ in fields],
        "additionalProperties": False,
        "examples": samples,
    }


def render_schema(d: dict) -> dict:
    """The full JSON Schema document (draft 2020-12)."""
    global QTYPE_ENUM
    QTYPE_ENUM = d["qtype_enum"]
    contracts, results, calibrations = d["contracts"], d["results"], d["calibrations"]

    defs = {}
    for name in CONTRACT_DEFS:
        key = name.removesuffix("Response").lower()
        defs[name] = object_def(contracts[key]["fields"],
                                [contracts[key]["sample"]])
    # support defs from the element_fields of the contract that carries them
    defs["BinaryDecision"] = object_def(
        contracts["multi"]["element_fields"],
        contracts["multi"]["sample"]["decisions"])
    defs["CostEntry"] = {
        # the WIRE form of the Lean CostEntry{cost, weight}: a
        # [cost, weight] PAIR (the Python mirror's encoding — conformed
        # by validating real adapter outputs in the drift test)
        "type": "array",
        "prefixItems": [
            {"type": "integer", "minimum": 0, "maximum": 100},
            {"type": "integer", "minimum": 0},
        ],
        "items": False,
        "minItems": 2,
        "maxItems": 2,
        "description": ("One cost entry as a [cost, weight] pair — the "
                        "Lean CostEntry structure's two fields in "
                        "declaration order; cost carries the per-entry "
                        "scale proof cost_le_max (MAX_COST = 100)."),
    }
    defs["CostDist"] = {
        "type": "array",
        "items": {"$ref": "#/$defs/CostEntry"},
        "minItems": 1,
        "description": "One action's cost distribution (weights normalized "
                       "to 100 — ActResponse.dists_normalized; the sum is "
                       "enforced by the mirror, not JSON Schema).",
    }
    defs["BinaryGateDecision"] = object_def(results["binary_gate"]["fields"], [])
    for name, key in [("ScoreDecisionResult", "score_result"),
                      ("ActDecisionResult", "act_result"),
                      ("ToolDecisionResult", "tool_result")]:
        defs[name] = object_def(results[key]["fields"],
                                [results[key]["sample"],
                                 results[key]["abstain_sample"]])
    defs["MultiDecisionResult"] = object_def(
        results["multi_result"]["fields"],
        [results["multi_result"]["sample"],
         results["multi_result"]["abstain_sample"]])
    calib_keys = {"BinaryCalib": "binary", "ScoreCalib": "score",
                  "ActCalib": "act", "ToolCalib": "tool"}
    for name, key in calib_keys.items():
        defs[name] = object_def(calibrations[key]["fields"],
                                [calibrations[key]["sample"]])

    # Supervisory defs (#34, D-S6) — appended after the existing groups,
    # in SUPERVISORY_DEFS order. The samples are the CONSTRUCTED
    # demoWire serialization / real gateLoop and boundedRun call sites
    # (the same computations the frozen sup_*/saf_gated_*/exec_* keys
    # carry), never hand-transcribed tables.
    sup = d["supervisory"]
    defs["SupervisorySystem"] = object_def(
        sup["supervisory_system"]["fields"],
        [sup["supervisory_system"]["sample"]])
    defs["SupervisedVerdict"] = object_def(
        sup["supervised_verdict"]["fields"],
        [sup["supervised_verdict"]["sample"],
         sup["supervised_verdict"]["abstain_sample"]])
    # non-object defs (the CostEntry precedent): the SHAPE lives here,
    # the CONTENT (samples) is computed in Lean
    integer = {"type": "integer"}
    defs["BoundedRunStep"] = {
        "type": "array",
        "prefixItems": [dict(integer, minimum=0) for _ in range(4)],
        "items": False,
        "minItems": 4,
        "maxItems": 4,
        "description": ("One bounded-run step record: the four-field "
                        "[stateIndex, executed, deferred, rejected] — the "
                        "enfPair encoding of a boundedRun result (A6-D7)."),
        "examples": sup["bounded_run_step"]["samples"],
    }
    defs["BoundedRunTrace"] = {
        "type": "array",
        "minItems": 1,
        "items": dict(integer, minimum=0),
        "description": ("A bounded-run trace: state indices, the start "
                        "state included (runTrace length = budget + 1)."),
        "examples": sup["bounded_run_trace"]["samples"],
    }
    assert list(defs)[-len(SUPERVISORY_DEFS):] == SUPERVISORY_DEFS

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": ("https://raw.githubusercontent.com/patrykorwat/"
                "typed-decision-spec/main/schema/contracts.schema.json"),
        "title": "typed-decision-spec contract schemas",
        "description": GENERATED_NOTE,
        "$defs": defs,
    }


# --- JSON Schema subset validator (stdlib-only; covers exactly the ---#
# --- keywords this generator emits; booleans are NOT integers) -------

# Every keyword an emitted def may carry. An UNRECOGNIZED keyword in an
# emitted def is a validator ERROR, not a silent no-op (issue #34 step 3,
# D-S7 validator teeth): a keyword the subset validator does not
# interpret would otherwise be silently ignored — the def would look
# narrower than it validates. `description`/`examples` are annotations
# (declared here so their presence never fails, they affect nothing).
KNOWN_KEYWORDS = frozenset({
    "$ref", "anyOf", "const", "enum", "type",
    "properties", "required", "additionalProperties",
    "items", "prefixItems", "minItems", "maxItems", "uniqueItems",
    "minimum", "maximum", "minLength",
    "description", "examples",
})


def js_validate(instance, schema: dict, path: str = "$") -> list:
    """Validate `instance` against our emitted keyword subset; returns a
    list of violation strings (empty = valid). Booleans are NOT integers
    (JSON Schema draft 2020-12). An unrecognized keyword in the schema is
    itself a violation (loud-fail guard, KNOWN_KEYWORDS above)."""
    errors: list = []
    unknown = set(schema) - KNOWN_KEYWORDS
    if unknown:
        errors.append(f"{path}: unrecognized schema keyword(s) "
                      f"{sorted(unknown)} — the validator subset is "
                      "loud, not silent")
    if "$ref" in schema:
        ref = schema["$ref"]
        assert ref.startswith("#/$defs/"), f"unsupported ref {ref}"
        target = SCHEMA_DEFS[ref[len("#/$defs/"):]]
        return js_validate(instance, target, path)
    if "anyOf" in schema:
        if not any(not js_validate(instance, s, path) for s in schema["anyOf"]):
            errors.append(f"{path}: matches none of anyOf")
        return errors
    if "const" in schema:
        if instance != schema["const"]:
            errors.append(f"{path}: expected const {schema['const']!r}, "
                          f"got {instance!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} not in enum {schema['enum']!r}")
    typ = schema.get("type")
    if typ == "object":
        if not isinstance(instance, dict):
            errors.append(f"{path}: expected object, got {type(instance).__name__}")
            return errors
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path}: missing required {req!r}")
        for key, sub in schema.get("properties", {}).items():
            if key in instance:
                errors += js_validate(instance[key], sub, f"{path}.{key}")
        if schema.get("additionalProperties") is False:
            extra = set(instance) - set(schema.get("properties", {}))
            if extra:
                errors.append(f"{path}: additional properties {sorted(extra)}")
    elif typ == "array":
        if not isinstance(instance, (list, tuple)):
            errors.append(f"{path}: expected array, got {type(instance).__name__}")
            return errors
        if len(instance) < schema.get("minItems", 0):
            errors.append(f"{path}: {len(instance)} items < minItems "
                          f"{schema['minItems']}")
        if len(instance) > schema.get("maxItems", 10**9):
            errors.append(f"{path}: {len(instance)} items > maxItems "
                          f"{schema['maxItems']}")
        if schema.get("uniqueItems") and len(
                {json.dumps(x, sort_keys=True) for x in instance}) != len(instance):
            errors.append(f"{path}: items not unique")
        if "prefixItems" in schema:
            for i, (sub, item) in enumerate(zip(schema["prefixItems"], instance)):
                errors += js_validate(item, sub, f"{path}[{i}]")
            if schema.get("items") is False and len(instance) != len(
                    schema["prefixItems"]):
                errors.append(f"{path}: expected exactly "
                              f"{len(schema['prefixItems'])} items")
        elif isinstance(schema.get("items"), dict):
            for i, item in enumerate(instance):
                errors += js_validate(item, schema["items"], f"{path}[{i}]")
    elif typ == "integer":
        if isinstance(instance, bool) or not isinstance(instance, int):
            errors.append(f"{path}: expected integer, got {instance!r} "
                          f"({type(instance).__name__})")
        else:
            if "minimum" in schema and instance < schema["minimum"]:
                errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
            if "maximum" in schema and instance > schema["maximum"]:
                errors.append(f"{path}: {instance} > maximum {schema['maximum']}")
    elif typ == "string":
        if not isinstance(instance, str):
            errors.append(f"{path}: expected string, got {type(instance).__name__}")
        elif len(instance) < schema.get("minLength", 0):
            errors.append(f"{path}: string shorter than minLength "
                          f"{schema['minLength']}")
    elif typ == "boolean":
        if not isinstance(instance, bool):
            errors.append(f"{path}: expected boolean, got {instance!r} "
                          f"({type(instance).__name__})")
    elif typ == "null":
        if instance is not None:
            errors.append(f"{path}: expected null")
    elif typ is not None:
        # a type value we do not interpret must be LOUD (same class as
        # the unknown-keyword guard — the #34 audit found `boolean`
        # silently ignored, which let 0/1 into a boolean table)
        errors.append(f"{path}: unsupported schema type {typ!r}")
    return errors


# populated by render_schema; used by $ref resolution in js_validate
SCHEMA_DEFS: dict = {}


def validate_against_def(instance, def_name: str, schema_doc: dict) -> list:
    """Public helper: validate one instance against a named $def."""
    global SCHEMA_DEFS
    SCHEMA_DEFS = schema_doc["$defs"]
    return js_validate(instance, {"$ref": f"#/$defs/{def_name}"})


# --- TypeScript rendering -------------------------------------------------

def ts_prop(name: str, kind: str, indent: str) -> str:
    """One interface member with its kind comment (strict-int semantics)."""
    simple = {
        "string": "string",
        "list_string": "string[]",
        "list_string_unique": "string[]",
        "declared_options": "string[]",
        "probs_dist": "number[]",
        "list_pct": "number[]",
        "list_cost_nums": "number[]",
        "list_cost_dist": "CostDist[]",
        "list_binary_decision": "BinaryDecision[]",
        "list_option_argmax": '("argmax" | null)[]',
        "option_argmax": '"argmax" | null',
        "option_value": "number | null",
        "option_string": "string | null",
        "option_action_index": "number | null",
        "vocab": "string[]",
        "index_lists": "number[][]",
        "successor_lists": "number[][][]",
        "bool_matrix": "boolean[][]",
        "bool_vector": "boolean[]",
        "option_index_matrix": "(number | null)[][]",
        "list_pair_yesno": '["YES", "NO"]',
        "cost_entry": "CostEntry",
    }
    if kind == "pct":
        return f"{indent}/** integer, 0..100 (Pct) */\n{indent}{name}: number;"
    if kind == "nat":
        return f"{indent}/** integer >= 0 */\n{indent}{name}: number;"
    if kind == "qtype_enum":
        union = " | ".join(f'"{q}"' for q in QTYPE_ENUM)
        return f"{indent}{name}: {union};"
    if kind not in simple:
        raise ValueError(f"unknown field kind: {kind!r}")
    return f"{indent}{name}: {simple[kind]};"


def ts_interface(name: str, fields: list, samples: list, indent: str = "") -> str:
    props = "\n".join(ts_prop(n, k, indent + "  ") for n, k in fields)
    sample_js = ", ".join(
        json.dumps(s, ensure_ascii=False, separators=(", ", ": ")) for s in samples)
    return (f"export interface {name} {{\n"
            f"{indent}  // samples (computed in Lean / built by the adapter): "
            f"{sample_js}\n"
            f"{props}\n"
            f"{indent}}}")


def render_ts(d: dict) -> str:
    """The TypeScript module mirroring the Python-mirror semantics."""
    global QTYPE_ENUM
    QTYPE_ENUM = d["qtype_enum"]
    contracts, results, calibrations = d["contracts"], d["results"], d["calibrations"]
    out = [
        "// GENERATED by conformance/gen_schema.py from the Lean export",
        "// conformance/ExportSchemas.lean — do not hand-edit (drift test in the suite).",
        "//",
        "// Integer semantics: at COMPILE TIME TypeScript's `number` rejects",
        "// boolean, but cannot express the int/float distinction, and types",
        '// are erased at runtime. Runtime integer/boolean rejection lives in',
        '// the JSON Schema ("type": "integer" rejects JSON booleans) and in',
        "// the Python mirror (strict `type(x) is int`, TypeError otherwise).",
        "// (No tsc step in CI: the image has no Node; the schema side is",
        "// validated by the suite's schema-conformance test instead.)",
        "",
    ]
    # support types first (referenced by the contracts); CostEntry is the
    # Lean CostEntry{cost, weight} on the WIRE: a [cost, weight] pair
    out.append("/** One cost entry: a [cost, weight] pair — the Lean\n"
               " *  CostEntry structure's two fields in declaration order\n"
               " *  (cost: integer 0..100 with the proven per-entry scale\n"
               " *  bound; weight: integer >= 0, normalized to sum 100 by\n"
               " *  ActResponse.dists_normalized). */\n"
               "export type CostEntry = [number, number];")
    out.append("\nexport type CostDist = CostEntry[];\n")
    out.append(ts_interface("BinaryDecision", contracts["multi"]["element_fields"],
                            contracts["multi"]["sample"]["decisions"]) + "\n")
    for name in CONTRACT_DEFS:
        key = name.removesuffix("Response").lower()
        out.append(ts_interface(name, contracts[key]["fields"],
                                [contracts[key]["sample"]]) + "\n")
    out.append("export type BinaryGateDecision = \"argmax\" | null;\n")
    ts_names = {"score_result": "ScoreDecisionResult",
                "act_result": "ActDecisionResult",
                "tool_result": "ToolDecisionResult"}
    for key, name in ts_names.items():
        out.append(ts_interface(name, results[key]["fields"],
                                [results[key]["sample"],
                                 results[key]["abstain_sample"]]) + "\n")
    out.append(ts_interface("MultiDecisionResult", results["multi_result"]["fields"],
                            [results["multi_result"]["sample"],
                             results["multi_result"]["abstain_sample"]]) + "\n")
    for name, key in [("BinaryCalib", "binary"), ("ScoreCalib", "score"),
                      ("ActCalib", "act"), ("ToolCalib", "tool")]:
        out.append(ts_interface(name, calibrations[key]["fields"],
                                [calibrations[key]["sample"]]) + "\n")
    # supervisory defs (#34, D-S6) — the two object shapes as interfaces,
    # the two non-object shapes as `export type` (the CostEntry precedent)
    sup = d["supervisory"]
    out.append(ts_interface("SupervisorySystem",
                            sup["supervisory_system"]["fields"],
                            [sup["supervisory_system"]["sample"]]) + "\n")
    out.append(ts_interface("SupervisedVerdict",
                            sup["supervised_verdict"]["fields"],
                            [sup["supervised_verdict"]["sample"],
                             sup["supervised_verdict"]["abstain_sample"]]) + "\n")
    out.append("/** One bounded-run step record: the four-field\n"
               " *  [stateIndex, executed, deferred, rejected] (the enfPair\n"
               " *  encoding of a boundedRun result, A6-D7). */\n"
               "export type BoundedRunStep = [number, number, number, number];")
    out.append("/** A bounded-run trace: state indices >= 0, the start\n"
               " *  state included (length = budget + 1). */\n"
               "export type BoundedRunTrace = number[];")
    return "\n".join(out).rstrip("\n") + "\n"


def render_artifacts(d: dict | None = None) -> tuple[str, str]:
    """Deterministically render both artifacts; returns (schema_text, ts_text)."""
    if d is None:
        d = lean_descriptor()
    schema_text = json.dumps(render_schema(d), indent=2,
                             ensure_ascii=False) + "\n"
    return schema_text, render_ts(d)


def check_artifacts_dir(directory: Path, schema_name: str, ts_name: str,
                        schema_text: str, ts_text: str) -> None:
    """Drift check against a directory (raises AssertionError on drift).
    This is the EXACT function the --check CLI path calls."""
    committed_schema = (directory / schema_name).read_text(encoding="utf-8")
    committed_ts = (directory / ts_name).read_text(encoding="utf-8")
    if committed_schema != schema_text:
        raise AssertionError(
            f"{directory / schema_name} has drifted from the Lean export "
            "(regenerate with `python3 conformance/gen_schema.py`) — a "
            "hand-edited artifact is not a source of truth")
    if committed_ts != ts_text:
        raise AssertionError(
            f"{directory / ts_name} has drifted from the Lean export "
            "(regenerate with `python3 conformance/gen_schema.py`)")


def main() -> int:
    if "--check" in sys.argv:
        schema_text, ts_text = render_artifacts()
        try:
            check_artifacts_dir(SCHEMA_PATH.parent, SCHEMA_PATH.name,
                                TS_PATH.name, schema_text, ts_text)
        except (AssertionError, FileNotFoundError) as e:
            print(f"DRIFT: {e}", file=sys.stderr)
            return 1
        print("schema artifacts match the Lean export")
        return 0
    schema_text, ts_text = render_artifacts()
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(schema_text, encoding="utf-8")
    TS_PATH.write_text(ts_text, encoding="utf-8")
    for p in (SCHEMA_PATH, TS_PATH):
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        print(f"wrote {p} sha256={digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
