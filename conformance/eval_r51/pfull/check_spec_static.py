#!/usr/bin/env python3
"""Static hygiene check for the blinded P-full specification.

Asserts (issue #65, AC 1):
1. zero reference-implementation identifiers in the spec body -- the
   spec must be readable by an implementer with no access to the
   reference sources. Denylist: the reference repo/module names, the
   proof-assistant vocabulary, and the known definition names of the
   reference sources (word-boundary match, case-sensitive where the
   identifier is camel-cased).
2. requirement-index coherence: every REQ id unique, every id in the
   index table occurs in the body, every body id occurs in the index.

Exit 0 = clean; any finding prints and exits 1.
"""
import re
import sys
from pathlib import Path

SPEC = Path(__file__).with_name("blind_spec.md")

# Word-boundary denylist: reference-project names, proof-assistant
# vocabulary, reference definition names.
DENY = [
    r"\bLean\b", r"\blean\b", r"\.lean\b", r"\btheorem\b", r"\blemma\b",
    r"\blake\b", r"TypedDecision", r"\bTDS\b", r"\btds\b",
    r"verifyPolicy", r"agentKernel", r"gateProvenance", r"PolicyConfig",
    r"AgentState", r"AgentAction", r"OpStatus", r"cfgV\d", r"agentCore",
    r"agentDebit", r"agentTransition", r"agentAdmissible", r"agentInterpret",
    r"agentExec", r"provCalib", r"confForm", r"KernelMain", r"conformance\.py",
    r"Pydantic", r"pydantic",
]

REQ_RE = re.compile(r"REQ-(DOM|CFG|CORE|WIRE|SCALAR|VER|RUN|PROV|ERR|DET|DEL)-\d+")


def main() -> int:
    text = SPEC.read_text(encoding="utf-8")
    failures = []

    for pat in DENY:
        for m in re.finditer(pat, text):
            line_no = text.count("\n", 0, m.start()) + 1
            line = text.splitlines()[line_no - 1].strip()
            failures.append(f"denylist '{m.group(0)}' at line {line_no}: {line[:80]}")

    # Split off the index table (last section) for cross-checking.
    idx = text.index("## 11. Requirement index")
    body, index = text[:idx], text[idx:]

    def ids_of(segment: str) -> list[str]:
        return [m.group(0) for m in REQ_RE.finditer(segment)]

    # Definition sites: `REQ-...` — (backticked header of the requirement);
    # cross-references in prose are unbackticked and excluded from the
    # uniqueness check.
    DEF_RE = re.compile(r"`(REQ-[A-Z]+-\d+)` —")
    def_ids = [m.group(1) for m in DEF_RE.finditer(body)]
    body_ids = ids_of(body)
    index_ids = ids_of(index)

    dup_b = {i for i in def_ids if def_ids.count(i) > 1}
    if dup_b:
        failures.append(f"duplicated ids in body: {sorted(dup_b)}")
    missing_in_index = sorted(set(def_ids) - set(index_ids))
    if missing_in_index:
        failures.append(f"defined in body, absent from index: {missing_in_index}")
    missing_in_body = sorted(set(index_ids) - set(def_ids))
    if missing_in_body:
        failures.append(f"in index, never defined in body: {missing_in_body}")

    # Gap check: per family, ids must be contiguous 1..max (no holes from
    # renumbering drift).
    fams: dict[str, list[int]] = {}
    for m in REQ_RE.finditer(text):
        fams.setdefault(m.group(1), []).append(int(m.group(0).rsplit("-", 1)[1]))
    for k, ns in fams.items():
        want = list(range(1, max(ns) + 1))
        if sorted(set(ns)) != want:
            failures.append(f"REQ-{k}: non-contiguous numbering {sorted(set(ns))}")

    if failures:
        print("STATIC CHECK FAILED")
        for f in failures:
            print(" -", f)
        return 1
    n_ids = len(set(body_ids))
    print(f"static check OK: {n_ids} unique requirement ids, denylist clean, index coherent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
