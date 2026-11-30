#!/usr/bin/env python3
"""#44 R2 M2 batch 11: real-source noul cases, fourth batch (24 cases over 8 archived sources).

Same procedure as batches 1-3 (build_real_noul_batch1.py / _batch2.py / _batch3.py),
recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1-3 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on numeric thresholds, table rows,
  or explicit definitional sentences in the source.
* NON-SATURATION (R2-D6): questions target table-cell values and qualifier
  clauses (a digit-transposed mass, a satellite count, a comparison row),
  not facts a model repeats from memory with probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r25..r32 continue the batch-1/2/3 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch4.py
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
    "noul-r25.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/jupiterfact.html
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Jupiter Fact Sheet - Jupiter/Earth Comparison, Bulk parameters (excerpt of table rows):

|                              | Jupiter  | Earth   | Ratio (Jupiter/Earth) |
| Mass (10 24 kg)              | 1,898.13 | 5.9722  | 317.83                |
| Mean density (kg/m 3)        | 1,326    | 5,513   | 0.241                 |
| Escape velocity (km/s)       | 59.5     | 11.19   | 5.32                  |
| Number of natural satellites | 95       | 1       |                       |
| Planetary ring system        | Yes      | No      |                       |
""",
    "noul-r26.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/saturnfact.html
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Saturn Fact Sheet - Saturn/Earth Comparison, Bulk parameters (excerpt of table rows):

|                              | Saturn   | Earth   | Ratio (Saturn/Earth) |
| Mass (10 24 kg)              | 568.32   | 5.9722  | 95.16                |
| Polar radius (1 bar level) (km) | 54,364 | 6,356.8 | 8.552               |
| Escape velocity (km/s)       | 35.5     | 11.19   | 3.172                |
| Black-body temperature (K)   | 81.0     | 254.0   | 0.319                |
| Number of natural satellites | 274      | 1       |                      |
""",
    "noul-r27.txt": """Source: https://www.weather.gov/safety/tornado
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Tornadoes, Wind, Hail: A tornado is a violently rotating column of air extending from the base of a thunderstorm down to the ground. Tornadoes are capable of completely destroying well-made structures, uprooting trees, and hurling objects through the air like deadly missiles. Tornadoes can occur at any time of day or night and at any time of the year. Although tornadoes are most common in the Central Plains and the southeastern United States, they have been reported in all 50 states.
""",
    "noul-r28.txt": """Source: https://www.weather.gov/safety/winter
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Winter Resources: Winter storms can bring snow, sleet, and freezing rain across the entire United States and its territories. Even Hawaii gets snow in its Big Island, and major cities as far south as Atlanta and Dallas have been paralyzed by snow and ice. Blizzards occur when strong wind causes blowing snow and whiteout conditions, making roads impassable.
""",
    "noul-r29.txt": """Source: https://www.ready.gov/wildfires
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Wildfires: Wildfires are unplanned fires that burn out of control in natural areas like forests, grasslands or prairies. These fires spread quickly and can devastate wildlife, natural areas and communities.
Prepare for Wildfires - Strengthen your Home: Use fire-resistant materials to build, renovate or make repairs. Create a fire-resistant zone that is free of leaves, debris or flammable materials for at least 30 feet from your home.
""",
    "noul-r30.txt": """Source: https://www.ready.gov/power-outages
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Power Outage Tips: A power outage is when the electrical power goes out unexpectedly. A power outage may: Disrupt communications, water and transportation. Close retail businesses, grocery stores, gas stations, ATMs, banks and other services. Cause food spoilage and water contamination. Prevent use of medical devices. Keep freezers and refrigerators closed. Use a generator, but ONLY outdoors and away from windows. Do not use a gas stove or oven to heat your home.
""",
    "noul-r31.txt": """Source: https://www.rfc-editor.org/rfc/rfc862.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 862 - Echo Protocol (May 1983) excerpt:

A very useful debugging and measurement tool is an echo service. An
echo service simply sends back to the originating source any data it
receives.

TCP Based Echo Service
 One echo service is defined as a connection based application on TCP.
 A server listens for TCP connections on TCP port 7. Once a
 connection is established any data received is sent back. This
 continues until the calling user terminates the connection.

UDP Based Echo Service
 Another echo service is defined as a datagram based application on
 UDP. A server listens for UDP datagrams on UDP port 7. When a
 datagram is received, the data from it is sent back in an answering
 datagram.
""",
    "noul-r32.txt": """Source: https://www.gov.uk/bank-holidays
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Upcoming bank holidays in England and Wales (excerpt of table rows):

2026
| Date         | Day of the week | Bank holiday                     |
| 25 December  | Friday          | Christmas Day                    |
| 28 December  | Monday          | Boxing Day (substitute day)      |
2027
| Date         | Day of the week | Bank holiday                     |
| 1 January    | Friday          | New Year's Day                   |
| 26 March     | Friday          | Good Friday                      |
| 29 March     | Monday          | Easter Monday                    |

If a bank holiday is on a weekend, a 'substitute' weekday becomes a bank holiday, normally the following Monday. Your employer does not have to give you paid leave on bank or public holidays.
""",
}

SOURCES = {
    "noul-r25.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/jupiterfact.html", PD_USGOV, "noul-cluster-r25"),
    "noul-r26.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/saturnfact.html", PD_USGOV, "noul-cluster-r26"),
    "noul-r27.txt": ("https://www.weather.gov/safety/tornado", PD_USGOV, "noul-cluster-r27"),
    "noul-r28.txt": ("https://www.weather.gov/safety/winter", PD_USGOV, "noul-cluster-r28"),
    "noul-r29.txt": ("https://www.ready.gov/wildfires", PD_USGOV, "noul-cluster-r29"),
    "noul-r30.txt": ("https://www.ready.gov/power-outages", PD_USGOV, "noul-cluster-r30"),
    "noul-r31.txt": ("https://www.rfc-editor.org/rfc/rfc862.html", IETF_TLP, "noul-cluster-r31"),
    "noul-r32.txt": ("https://www.gov.uk/bank-holidays", OGL, "noul-cluster-r32"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r073", "noul-r25.txt",
     "According to the excerpt, is the mass of Jupiter listed as 1,889.13 x 10^24 kg?",
     "NO"),
    ("noul-r074", "noul-r25.txt",
     "According to the excerpt, is the escape velocity of Jupiter listed as 59.5 km/s?",
     "YES"),
    ("noul-r075", "noul-r25.txt",
     "According to the excerpt, is the mean density of Jupiter listed as greater than that of Earth?",
     "NO"),
    ("noul-r076", "noul-r26.txt",
     "According to the excerpt, is the number of natural satellites of Saturn listed as 247?",
     "NO"),
    ("noul-r077", "noul-r26.txt",
     "According to the excerpt, is the polar radius of Saturn listed as 54,364 km?",
     "YES"),
    ("noul-r078", "noul-r26.txt",
     "According to the excerpt, is the black-body temperature of Saturn listed as higher than that of Earth?",
     "NO"),
    ("noul-r079", "noul-r27.txt",
     "According to the excerpt, can tornadoes occur at any time of day or night?",
     "YES"),
    ("noul-r080", "noul-r27.txt",
     "According to the excerpt, have tornadoes been reported in all 50 states?",
     "YES"),
    ("noul-r081", "noul-r27.txt",
     "According to the excerpt, are tornadoes most common in the Pacific Northwest?",
     "NO"),
    ("noul-r082", "noul-r28.txt",
     "According to the excerpt, can winter storms bring snow, sleet, and freezing rain across the entire United States and its territories?",
     "YES"),
    ("noul-r083", "noul-r28.txt",
     "According to the excerpt, does the excerpt say even Alaska gets snow in its Big Island?",
     "NO"),
    ("noul-r084", "noul-r28.txt",
     "According to the excerpt, do blizzards occur when strong wind causes blowing snow and whiteout conditions?",
     "YES"),
    ("noul-r085", "noul-r29.txt",
     "According to the excerpt, are wildfires unplanned fires that burn out of control in natural areas like forests, grasslands or prairies?",
     "YES"),
    ("noul-r086", "noul-r29.txt",
     "According to the excerpt, does the excerpt recommend using flammable materials to build, renovate or make repairs?",
     "NO"),
    ("noul-r087", "noul-r29.txt",
     "According to the excerpt, does the excerpt say a fire-resistant zone must be free of leaves, debris or flammable materials for at least 30 feet from your home?",
     "YES"),
    ("noul-r088", "noul-r30.txt",
     "According to the excerpt, may a power outage prevent use of medical devices?",
     "YES"),
    ("noul-r089", "noul-r30.txt",
     "According to the excerpt, does the excerpt say a generator may be used indoors?",
     "NO"),
    ("noul-r090", "noul-r30.txt",
     "According to the excerpt, may a power outage cause food spoilage and water contamination?",
     "YES"),
    ("noul-r091", "noul-r31.txt",
     "According to the excerpt, does a TCP echo server listen for TCP connections on TCP port 7?",
     "YES"),
    ("noul-r092", "noul-r31.txt",
     "According to the excerpt, does a UDP echo server listen for TCP connections?",
     "NO"),
    ("noul-r093", "noul-r31.txt",
     "According to the excerpt, does a UDP echo server listen on TCP port 7?",
     "NO"),
    ("noul-r094", "noul-r32.txt",
     "According to the excerpt, is 28 December 2026 listed as Boxing Day (substitute day) for England and Wales?",
     "YES"),
    ("noul-r095", "noul-r32.txt",
     "According to the excerpt, does the excerpt say your employer has to give you paid leave on bank or public holidays?",
     "NO"),
    ("noul-r096", "noul-r32.txt",
     "According to the excerpt, is 26 March 2027 listed as Easter Monday?",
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
