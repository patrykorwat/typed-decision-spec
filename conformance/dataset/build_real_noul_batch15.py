#!/usr/bin/env python3
"""#44 R2 M2 batch 15: real-source noul cases, fifth batch (24 cases over 8 archived sources).

Same procedure as batches 1-4 (build_real_noul_batch1.py .. _batch4.py),
recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1-4 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on numeric thresholds, table rows,
  or explicit definitional sentences in the source.
* NON-SATURATION (R2-D6): questions target table-cell values and qualifier
  clauses (a digit-transposed satellite count, a leading-vs-second-cause
  clause, a stated unit-replacement interval), not facts a model repeats
  from memory with probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r33..r40 continue the batch-1..4 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch15.py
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
    "noul-r33.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/neptunefact.html
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Neptune Fact Sheet - Neptune/Earth Comparison, Bulk parameters (excerpt of table rows):

|                              | Neptune  | Earth   | Ratio (Neptune/Earth) |
| Mass (10 24 kg)              | 102.409  | 5.9722  | 17.15                 |
| Mean density (kg/m 3)        | 1,638    | 5,513   | 0.297                 |
| Escape velocity (km/s)       | 23.5     | 11.19   | 2.10                  |
| Black-body temperature (K)   | 46.6     | 254.3   | 0.183                 |
| Number of natural satellites | 16       | 1       |                       |
| Planetary ring system        | Yes      | No      |                       |
""",
    "noul-r34.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/mercuryfact.html
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Mercury Fact Sheet - Mercury/Earth Comparison, Bulk parameters (excerpt of table rows):

|                              | Mercury  | Earth   | Ratio (Mercury/Earth) |
| Mass (10 24 kg)              | 0.33010  | 5.9722  | 0.0553                |
| Mean density (kg/m 3)        | 5,429    | 5,513   | 0.985                 |
| Surface gravity (mean) (m/s 2) | 3.70   | 9.82    | 0.378                 |
| Escape velocity (km/s)       | 4.3      | 11.2    | 0.384                 |
| Black-body temperature (K)   | 439.6    | 254.0   | 1.731                 |
| Number of natural satellites | 0        | 1       |                       |
| Planetary ring system        | No       | No      |                       |
""",
    "noul-r35.txt": """Source: https://www.weather.gov/safety/hurricane
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Hurricanes: Hurricanes are among nature's most powerful and destructive phenomena. On average, 14 tropical storms, 7 of which become hurricanes form over the Atlantic Ocean, Caribbean Sea, or Gulf of America during the hurricane season which runs from June 1 to November 30 each year. In the Central Pacific Ocean, an average of 3 tropical storms, 2 of which become hurricanes form or move over the area during the hurricane season, which runs from June 1 to November 30 each year. The dangers from these tropical cyclones (which include tropical depressions, tropical storms, and hurricanes) are storm surge flooding, inland flooding from heavy rains, destructive winds, tornadoes, and high surf and rip currents. Storm surge is the abnormal rise of water generated by a storm's winds. This hazard is historically the leading cause of hurricane related deaths in the United States. Flooding from heavy rains is the second leading cause of fatalities from landfalling tropical cyclones.
""",
    "noul-r36.txt": """Source: https://www.weather.gov/safety/flood
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Flood Safety Tips and Resources: Flooding is a coast-to-coast threat to some part of the United States and its territories nearly every day of the year. This site is designed to teach you how to stay safe in a flood event. If you know what to do before, during, and after a flood you can increase your chances of survival and better protect your property. For instance, it is vital to know what to do if you are driving and hit a flooded road. Here you will find an interactive flood map, information describing the different types of flooding and educational material. You will also learn how the National Weather Service keeps you aware of potentially dangerous flooding situations through alerts and warnings.
""",
    "noul-r37.txt": """Source: https://www.ready.gov/home-fires
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Home Fires: Fire is FAST! In less than 30 seconds a small flame can turn into a major fire. It only takes minutes for thick black smoke to fill a house or for it to be engulfed in flames. Fire is HOT! Heat is more threatening than flames. Room temperatures in a fire can be 100 degrees at floor level and rise to 600 degrees at eye level. Inhaling this super-hot air will scorch your lungs and melt clothes to your skin. Fire is DARK! Fire starts bright, but quickly produces black smoke and complete darkness. Fire is DEADLY! Smoke and toxic gases kill more people than flames do. Fire produces poisonous gases that make you disoriented and drowsy.

Smoke Alarms: A working smoke alarm significantly increases your chances of surviving a deadly home fire. Replace batteries twice a year, unless you are using 10-year lithium batteries. Install smoke alarms on every level of your home, including the basement. Replace the entire smoke alarm unit every 10 years or according to manufacturer's instructions. Never disable a smoke alarm while cooking - it can be a deadly mistake.
""",
    "noul-r38.txt": """Source: https://www.ready.gov/heat
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Extreme Heat: Extreme heat is a period of high heat and humidity with temperatures above 90 degrees for at least two to three days. In extreme heat your body works extra hard to maintain a normal temperature, which can lead to death. Extreme heat is responsible for the highest number of annual deaths among all weather-related hazards. Older adults, children and people with certain illnesses and chronic conditions are at greater risk from extreme heat. Humidity increases the feeling of heat.

Before Extreme Heat: Do not rely on a fan as your primary cooling device. Fans create air flow and a false sense of comfort, but do not reduce body temperature or prevent heat-related illnesses. Identify places in your community where you can go to get cool such as libraries and shopping malls or contact your local health department to find cooling options in your area.

During Extreme Heat: Never leave people or pets in a closed car on a warm day. If air conditioning is not available in your home find a cooling center. Take cool showers or baths. Drink plenty of fluids to stay hydrated.
""",
    "noul-r39.txt": """Source: https://www.rfc-editor.org/rfc/rfc768.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 768 - User Datagram Protocol (28 Aug 1980) excerpt:

Introduction
------------
This User Datagram Protocol (UDP) is defined to make available a
datagram mode of packet-switched computer communication in the
environment of an interconnected set of computer networks. This
protocol assumes that the Internet Protocol (IP) [ 1 ] is used as the
underlying protocol.

This protocol provides a procedure for application programs to send
messages to other programs with a minimum of protocol mechanism. The
protocol is transaction oriented, and delivery and duplicate protection
are not guaranteed. Applications requiring ordered reliable delivery of
streams of data should use the Transmission Control Protocol (TCP) [ 2 ].

Fields
------
Source Port is an optional field, when meaningful, it indicates the port
of the sending process, and may be assumed to be the port to which a
reply should be addressed in the absence of any other information. If
not used, a value of zero is inserted.
""",
    "noul-r40.txt": """Source: https://www.gov.uk/tax-free-childcare
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Tax-Free Childcare: What Tax-Free Childcare is - GOV.UK excerpt:

Tax-Free Childcare can help with the cost of paying for childcare.

You'll need to set up a childcare account, which both you and the
government will pay into. You can then use this money to pay your
childcare provider.

For every £8 you pay into the account, the government will top it up
by £2.

The total top up you can get for each child is £500 every 3 months
(up to £2,000 a year). This goes up to £1,000 every 3 months if your
child is disabled (up to £4,000 a year).

You'll usually need to be working (or returning to work) and your
child must be 11 or younger (16 or younger if they're disabled).
""",
}

SOURCES = {
    "noul-r33.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/neptunefact.html", PD_USGOV, "noul-cluster-r33"),
    "noul-r34.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/mercuryfact.html", PD_USGOV, "noul-cluster-r34"),
    "noul-r35.txt": ("https://www.weather.gov/safety/hurricane", PD_USGOV, "noul-cluster-r35"),
    "noul-r36.txt": ("https://www.weather.gov/safety/flood", PD_USGOV, "noul-cluster-r36"),
    "noul-r37.txt": ("https://www.ready.gov/home-fires", PD_USGOV, "noul-cluster-r37"),
    "noul-r38.txt": ("https://www.ready.gov/heat", PD_USGOV, "noul-cluster-r38"),
    "noul-r39.txt": ("https://www.rfc-editor.org/rfc/rfc768.html", IETF_TLP, "noul-cluster-r39"),
    "noul-r40.txt": ("https://www.gov.uk/tax-free-childcare", OGL, "noul-cluster-r40"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r097", "noul-r33.txt",
     "According to the excerpt, is the mass of Neptune listed as 102.409 x 10^24 kg?",
     "YES"),
    ("noul-r098", "noul-r33.txt",
     "According to the excerpt, is the number of natural satellites of Neptune listed as 61?",
     "NO"),
    ("noul-r099", "noul-r33.txt",
     "According to the excerpt, is the mean density of Neptune listed as greater than that of Earth?",
     "NO"),
    ("noul-r100", "noul-r34.txt",
     "According to the excerpt, is the mean density of Mercury listed as 5,429 kg/m^3?",
     "YES"),
    ("noul-r101", "noul-r34.txt",
     "According to the excerpt, is the escape velocity of Mercury listed as 4.3 km/s?",
     "YES"),
    ("noul-r102", "noul-r34.txt",
     "According to the excerpt, is the surface gravity of Mercury listed as greater than that of Earth?",
     "NO"),
    ("noul-r103", "noul-r35.txt",
     "According to the excerpt, does the Atlantic hurricane season run from June 1 to November 30 each year?",
     "YES"),
    ("noul-r104", "noul-r35.txt",
     "According to the excerpt, is storm surge historically the leading cause of hurricane related deaths in the United States?",
     "YES"),
    ("noul-r105", "noul-r35.txt",
     "According to the excerpt, is flooding from heavy rains the leading cause of fatalities from landfalling tropical cyclones?",
     "NO"),
    ("noul-r106", "noul-r36.txt",
     "According to the excerpt, is flooding a threat limited to coastal regions of the United States?",
     "NO"),
    ("noul-r107", "noul-r36.txt",
     "According to the excerpt, does the National Weather Service keep you aware of potentially dangerous flooding situations through alerts and warnings?",
     "YES"),
    ("noul-r108", "noul-r36.txt",
     "According to the excerpt, is it unnecessary to know what to do if you are driving and hit a flooded road?",
     "NO"),
    ("noul-r109", "noul-r37.txt",
     "According to the excerpt, can room temperatures in a fire rise to 600 degrees at eye level?",
     "YES"),
    ("noul-r110", "noul-r37.txt",
     "According to the excerpt, does it say to replace the entire smoke alarm unit every 5 years?",
     "NO"),
    ("noul-r111", "noul-r37.txt",
     "According to the excerpt, do flames kill more people than smoke and toxic gases do?",
     "NO"),
    ("noul-r112", "noul-r38.txt",
     "According to the excerpt, is extreme heat a period of high heat and humidity with temperatures above 90 degrees for at least two to three days?",
     "YES"),
    ("noul-r113", "noul-r38.txt",
     "According to the excerpt, should you rely on a fan as your primary cooling device?",
     "NO"),
    ("noul-r114", "noul-r38.txt",
     "According to the excerpt, should you never leave people or pets in a closed car on a warm day?",
     "YES"),
    ("noul-r115", "noul-r39.txt",
     "According to the excerpt, does UDP guarantee ordered reliable delivery of streams of data?",
     "NO"),
    ("noul-r116", "noul-r39.txt",
     "According to the excerpt, is a value of zero inserted in the Source Port field when it is not used?",
     "YES"),
    ("noul-r117", "noul-r39.txt",
     "According to the excerpt, are delivery and duplicate protection guaranteed by UDP?",
     "NO"),
    ("noul-r118", "noul-r40.txt",
     "According to the excerpt, for every £8 you pay into the childcare account, does the government top it up by £2?",
     "YES"),
    ("noul-r119", "noul-r40.txt",
     "According to the excerpt, is the total top up you can get for each child £500 every 3 months (up to £2,000 a year)?",
     "YES"),
    ("noul-r120", "noul-r40.txt",
     "According to the excerpt, must your child be 13 or younger to qualify (16 or younger if they're disabled)?",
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
