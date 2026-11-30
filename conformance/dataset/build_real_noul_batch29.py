#!/usr/bin/env python3
"""#44 R2 M2 batch 29: real-source noul cases, twelfth batch (24 cases over 8 archived sources).

Same procedure as batches 1-28 (build_real_noul_batch1.py .. _batch28.py),
recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1-28 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on protocol semantics, fee
  tables, tax thresholds, and explicit definitional sentences in the
  source.
* NON-SATURATION (R2-D6): questions target boundary clauses and
  qualifier clauses (an exactly-512-vs-less-than-512 termination
  boundary, a block-numbers-begin-with-one-vs-zero swap, an
  NVT-physical-vs-imaginary swap, a CR LF single-character clause, a
  generative-grammar-vs-superset-grammar swap, an online-£102-vs-free
  fee matrix, an online-vs-paper child fee transposition, a
  £450,000-vs-£500,000 threshold swap, a few-miles-vs-hundreds-of-miles
  direction swap, a reversed hypothermia definition, a covered-vs-
  uncovered skin swap, an immediate-vs-next-6-April timing clause, and
  an earnings-only qualifier swap) — anchored on protocol semantics,
  fee tables, tax thresholds, and definitional sentences, not facts a
  model repeats from memory with probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r89..r96 continue the batch-1..28 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch29.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))  # gen_schema sibling import path

import build_manifest  # noqa: E402
import gen_mapping  # noqa: E402
import gen_schema  # noqa: E402

PD_USGOV = "Public domain (U.S. Government work)"
OGL = "Open Government Licence v3.0 (attribution required)"
IETF_TLP = "IETF Trust Legal Provisions (unlimited distribution)"
DATE = "2026-11-30"
LABELER = {
    "procedure": "construction:excerpt-entailment",
    "identity": "agent:glm",
    "date": DATE,
}

EXCERPTS = {
    "noul-r89.txt": """Source: https://www.rfc-editor.org/rfc/rfc1350.txt
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 1350 - THE TFTP PROTOCOL (REVISION 2) (July 1992), excerpt:

TFTP is a simple protocol to transfer files, and therefore was named the Trivial File Transfer Protocol or TFTP. It has been implemented on top of the Internet User Datagram protocol (UDP or Datagram) so it may be used to move files between machines on different networks implementing UDP. The file is sent in fixed length blocks of 512 bytes. Each data packet contains one block of data, and must be acknowledged by an acknowledgment packet before the next packet can be sent. A data packet of less than 512 bytes signals termination of a transfer. Each data packet has associated with it a block number; block numbers are consecutive and begin with one.
""",
    "noul-r90.txt": """Source: https://www.rfc-editor.org/rfc/rfc854.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 854 - TELNET PROTOCOL SPECIFICATION (May 1983), excerpt:

The TELNET Protocol is built upon three main ideas: first, the concept of a "Network Virtual Terminal"; second, the principle of negotiated options; and third, a symmetric view of terminals and processes. When a TELNET connection is first established, each end is assumed to originate and terminate at a "Network Virtual Terminal", or NVT. An NVT is an imaginary device which provides a standard, network-wide, intermediate representation of a canonical terminal. Therefore, the sequence "CR LF" must be treated as a single "new line" character and used whenever their combined action is intended; the sequence "CR NUL" must be used where a carriage return alone is actually desired.
""",
    "noul-r91.txt": """Source: https://www.rfc-editor.org/rfc/rfc3986.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 3986 - Uniform Resource Identifier (URI): Generic Syntax (January 2005), excerpt:

A Uniform Resource Identifier (URI) is a compact sequence of characters that identifies an abstract or physical resource. The URI syntax defines a grammar that is a superset of all valid URIs, allowing an implementation to parse the common components of a URI reference without knowing the scheme-specific requirements of every possible identifier. This specification does not define a generative grammar for URIs; that task is performed by the individual specifications of each URI scheme. pct-encoded = "%" HEXDIG HEXDIG. The uppercase hexadecimal digits 'A' through 'F' are equivalent to the lowercase digits 'a' through 'f', respectively. If two URIs differ only in the case of hexadecimal digits used in percent-encoded octets, they are equivalent.
""",
    "noul-r92.txt": """Source: https://www.gov.uk/passport-fees
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Passport fees (GOV.UK), excerpt:

How much a passport costs depends on how you apply for it. You cannot get a refund if you cancel your application or you're not entitled to a passport. Adult (16 and over) standard 34-page passport: £102 apply online, £115.50 apply by paper form. Adult (16 and over) 54-page frequent traveller passport: £116 apply online, £129.50 apply by paper form. Child (under 16) standard 34-page passport: £66.50 apply online, £80 apply by paper form. Child (under 16) 54-page frequent traveller passport: £80.50 apply online, £94 apply by paper form. Passport for people born on or before 2 September 1929: Free, Free.
""",
    "noul-r93.txt": """Source: https://www.gov.uk/inheritance-tax
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Inheritance Tax (GOV.UK), excerpt:

Inheritance Tax is a tax on the estate (the property, money and possessions) of someone who's died. There's normally no Inheritance Tax to pay if either: the value of your estate is below the £325,000 threshold, or you leave everything above the £325,000 threshold to your spouse, civil partner, a charity or a community amateur sports club. If you give away your home to your children (including adopted, foster or stepchildren) or grandchildren your threshold can increase to £500,000. The standard Inheritance Tax rate is 40%. It's only charged on the part of your estate that's above the threshold.
""",
    "noul-r94.txt": """Source: https://www.ready.gov/volcanoes
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Volcanoes (Ready.gov), excerpt:

A volcano is an opening in the Earth's crust that allows molten rock, gases and debris to escape to the surface. During a volcanic eruption, lava and other debris can flow at speeds of up to 100 mph, destroying everything in their path. Volcanic ash can travel hundreds of miles and cause severe health problems. There are 161 potentially active volcanoes in the United States. Alaska, Hawaii, California, Washington and Oregon have the largest number of active volcanoes, but other states and territories also have active volcanoes.
""",
    "noul-r95.txt": """Source: https://www.weather.gov/safety/cold
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Cold Weather Safety (NWS), excerpt:

Extremely cold air comes every winter into at least part of the country and affects millions of people across the United States. The arctic air can be dangerous. Combined with brisk winds, dangerously cold wind chill values can result. People exposed to extreme cold are susceptible to frostbite and can succumb to hypothermia in a matter of minutes. Areas most prone to frostbite are uncovered skin and the extremities, such as hands and feet. Hypothermia occurs when the body loses heat faster than it can produce it. A freeze occurs when the temperature drops below 32°F. Freezes and their effects are significant during the growing season. Frost develops on clear, calm nights and can occur when the air temperature is in the mid-30s.
""",
    "noul-r96.txt": """Source: https://www.gov.uk/national-insurance
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
National Insurance: introduction (GOV.UK), excerpt:

There are different types of National Insurance (known as 'classes'). The type you pay depends on your employment status and how much you earn. When you stop paying: If you're employed, you stop paying Class 1 National Insurance when you reach State Pension age. If you're self-employed you stop paying Class 4 National Insurance from 6 April (start of the tax year) after you reach State Pension age.
""",
}

SOURCES = {
    "noul-r89.txt": ("https://www.rfc-editor.org/rfc/rfc1350.txt", IETF_TLP, "noul-cluster-r89"),
    "noul-r90.txt": ("https://www.rfc-editor.org/rfc/rfc854.html", IETF_TLP, "noul-cluster-r90"),
    "noul-r91.txt": ("https://www.rfc-editor.org/rfc/rfc3986.html", IETF_TLP, "noul-cluster-r91"),
    "noul-r92.txt": ("https://www.gov.uk/passport-fees", OGL, "noul-cluster-r92"),
    "noul-r93.txt": ("https://www.gov.uk/inheritance-tax", OGL, "noul-cluster-r93"),
    "noul-r94.txt": ("https://www.ready.gov/volcanoes", PD_USGOV, "noul-cluster-r94"),
    "noul-r95.txt": ("https://www.weather.gov/safety/cold", PD_USGOV, "noul-cluster-r95"),
    "noul-r96.txt": ("https://www.gov.uk/national-insurance", OGL, "noul-cluster-r96"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r265", "noul-r89.txt",
     "According to the excerpt, must each data packet be acknowledged by an acknowledgment packet before the next packet can be sent?",
     "YES"),
    ("noul-r266", "noul-r89.txt",
     "According to the excerpt, does a data packet of exactly 512 bytes signal termination of a transfer?",
     "NO"),
    ("noul-r267", "noul-r89.txt",
     "According to the excerpt, do TFTP block numbers begin with zero?",
     "NO"),
    ("noul-r268", "noul-r90.txt",
     "According to the excerpt, must the sequence 'CR LF' be treated as a single 'new line' character?",
     "YES"),
    ("noul-r269", "noul-r90.txt",
     "According to the excerpt, is the Network Virtual Terminal a physical device?",
     "NO"),
    ("noul-r270", "noul-r90.txt",
     "According to the excerpt, is the TELNET Protocol built upon the principle of negotiated options?",
     "YES"),
    ("noul-r271", "noul-r91.txt",
     "According to the excerpt, is the percent sign in a pct-encoded octet followed by two hexadecimal digits?",
     "YES"),
    ("noul-r272", "noul-r91.txt",
     "According to the excerpt, does the URI generic syntax specification define a generative grammar for URIs?",
     "NO"),
    ("noul-r273", "noul-r91.txt",
     "According to the excerpt, does the URI syntax define a grammar that is a superset of all valid URIs?",
     "YES"),
    ("noul-r274", "noul-r92.txt",
     "According to the excerpt, does an adult standard 34-page passport cost £102 when you apply online?",
     "YES"),
    ("noul-r275", "noul-r92.txt",
     "According to the excerpt, do people born on or before 2 September 1929 pay £102 for a passport when applying online?",
     "NO"),
    ("noul-r276", "noul-r92.txt",
     "According to the excerpt, does a child under-16 standard 34-page passport cost £80 when applying online?",
     "NO"),
    ("noul-r277", "noul-r93.txt",
     "According to the excerpt, is the standard Inheritance Tax rate 40%?",
     "YES"),
    ("noul-r278", "noul-r93.txt",
     "According to the excerpt, is there normally no Inheritance Tax to pay if the value of your estate is below the £325,000 threshold?",
     "YES"),
    ("noul-r279", "noul-r93.txt",
     "According to the excerpt, can your threshold increase to £450,000 if you give away your home to your children or grandchildren?",
     "NO"),
    ("noul-r280", "noul-r94.txt",
     "According to the excerpt, can lava and other debris flow at speeds of up to 100 mph during a volcanic eruption?",
     "YES"),
    ("noul-r281", "noul-r94.txt",
     "According to the excerpt, are there 161 potentially active volcanoes in the United States?",
     "YES"),
    ("noul-r282", "noul-r94.txt",
     "According to the excerpt, can volcanic ash travel only a few miles from the volcano?",
     "NO"),
    ("noul-r283", "noul-r95.txt",
     "According to the excerpt, does a freeze occur when the temperature drops below 32°F?",
     "YES"),
    ("noul-r284", "noul-r95.txt",
     "According to the excerpt, does hypothermia occur when the body produces heat faster than it loses it?",
     "NO"),
    ("noul-r285", "noul-r95.txt",
     "According to the excerpt, are areas most prone to frostbite the covered skin and the torso?",
     "NO"),
    ("noul-r286", "noul-r96.txt",
     "According to the excerpt, do employed people stop paying Class 1 National Insurance when they reach State Pension age?",
     "YES"),
    ("noul-r287", "noul-r96.txt",
     "According to the excerpt, do self-employed people stop paying Class 4 National Insurance immediately when they reach State Pension age?",
     "NO"),
    ("noul-r288", "noul-r96.txt",
     "According to the excerpt, does the type of National Insurance you pay depend only on how much you earn?",
     "NO"),
]


def main() -> int:
    if len(QUESTIONS) != 24:
        raise SystemExit("batch size drift")
    yes = sum(1 for _, _, _, g in QUESTIONS if g == "YES")
    if yes != 12:
        raise SystemExit(f"batch balance drift: {yes} YES / {24 - yes} NO")
    seen_urls = set()
    for excerpt, (url, _, cluster) in SOURCES.items():
        if url in seen_urls:
            raise SystemExit(f"duplicate source URL: {url}")
        seen_urls.add(url)

    # 1. Excerpt files are the datum (verbatim, byte-bounded).
    hashes: dict[str, str] = {}
    for name, text in EXCERPTS.items():
        data = text.encode("utf-8")
        (HERE / "sources" / name).write_bytes(data)
        hashes[name] = build_manifest.checks.sha256_bytes(data)

    # 2. Case dicts with placeholder split; sha256 from the written bytes.
    cases: dict[str, dict] = {}
    for cid, excerpt, question, gold in QUESTIONS:
        url, license_line, cluster = SOURCES[excerpt]
        cases[cid] = {
            "case_id": cid,
            "qtype": "noul",
            "split": "PLACEHOLDER",
            "cluster_id": cluster,
            "question": question,
            "excerpt_path": f"sources/{excerpt}",
            "excerpt_sha256": hashes[excerpt],
            "gold": gold,
            "provenance": {
                "source_kind": "archived-excerpt",
                "source_ref": url,
                "source_license": license_line,
                "labeler": dict(LABELER),
            },
        }

    # 3. Regenerate the seeded mapping over the GROWN cluster list (the
    #    recorded seed is preserved; hand edits are a visible diff).
    clusters_by_type: dict[str, list] = {}
    existing = build_manifest.checks.load_cases()
    for c in list(existing.values()) + list(cases.values()):
        clusters_by_type.setdefault(c["qtype"], []).append(c["cluster_id"])
    recorded = json.loads((HERE / "mapping_table.json").read_text(encoding="utf-8"))
    seed = recorded["seed"]
    assignments = gen_mapping.assign_clusters(clusters_by_type, seed=seed)
    table = {
        "schema_version": gen_mapping.SCHEMA_VERSION,
        "seed": seed,
        "proportions": gen_mapping.PROPORTIONS,
        "generated_by": "conformance/dataset/gen_mapping.py",
        "note": "Draft (M1) proportions; M2 regenerates with R2-D5 ratios.",
        "assignments": assignments,
    }
    (HERE / "mapping_table.json").write_text(
        json.dumps(table, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8")

    assignment = {a["cluster_id"]: a["split"] for a in assignments}
    for cid, case in cases.items():
        case["split"] = assignment[case["cluster_id"]]
        out = HERE / "cases" / "noul" / f"{cid}.json"
        out.write_text(
            json.dumps(case, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8")

    # 3b. Sync EVERY case file's split field to the regenerated cut — the
    #     re-cut moves earlier clusters too (mechanical, visible diff).
    for cid, case in sorted(existing.items()):
        want = assignment[case["cluster_id"]]
        if case["split"] == want:
            continue
        case["split"] = want
        out = HERE / "cases" / case["qtype"] / f"{cid}.json"
        out.write_text(
            json.dumps(case, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8")

    # 4. Canonical manifest rebuild + schema validation.
    manifest = build_manifest.build()
    errs = gen_schema.validate_against_def(
        manifest, "Manifest", build_manifest.checks.SCHEMA_DOC)
    if errs:
        print(f"manifest schema violations: {errs}", file=sys.stderr)
        return 1
    build_manifest.MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8")

    # 5. Suite checks over the grown corpus (draft mode: 1, 2, 4-8).
    fails = build_manifest.checks.run_all()
    for f in fails:
        print(f"CHECK FAIL: {f}", file=sys.stderr)
    per_split: dict[str, dict] = {}
    for cid, case in sorted(build_manifest.checks.load_cases().items()):
        if case["qtype"] != "noul":
            continue
        bucket = per_split.setdefault(case["split"], {"YES": 0, "NO": 0})
        bucket[case["gold"]] += 1
    print(f"dataset_sha256: {manifest['dataset_sha256']}")
    for split in ("dev", "calibration", "test"):
        b = per_split.get(split, {"YES": 0, "NO": 0})
        print(f"noul {split}: {b}")
    print("checks:", "PASS" if not fails else f"{len(fails)} FAILURES")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
