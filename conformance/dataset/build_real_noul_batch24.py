#!/usr/bin/env python3
"""#44 R2 M2 batch 24: real-source noul cases, seventh batch (24 cases over 8 archived sources).

Same procedure as batches 1/2/3/4/7/11/15/23 (build_real_noul_batch1.py ..
_batch23.py), recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1-23 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on numeric thresholds, table rows,
  or explicit definitional sentences in the source.
* NON-SATURATION (R2-D6): questions target table-cell values and qualifier
  clauses (a digit-transposed Pluto mass 0.03103, a 85-mph-vs-58-mph gust
  threshold, a 5-year-vs-10-year photocard renewal, a 510-vs-255-octet
  domain-name limit, a CNAME-TYPE-value swap, an 2018-vs-2005 HGV cutoff),
  not facts a model repeats from memory with probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r49..r56 continue the batch-1..23 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch24.py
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
    "noul-r49.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/plutofact.html
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Pluto Fact Sheet - Pluto/Earth Comparison, Bulk parameters (excerpt of table rows):

|                              | Pluto    | Earth   | Ratio (Pluto/Earth) |
| Mass (10 24 kg)              | 0.01303  | 5.9722  | 0.0022              |
| Mean density (kg/m 3)        | 1,854    | 5,513   | 0.336               |
| Escape velocity (km/s)       | 1.21     | 11.19   | 0.108               |
| Black-body temperature (K)   | 37.5     | 254.0   | 0.147               |
| Solar irradiance (W/m 2)     | 0.873    | 1,361.0 | 0.00064             |
| Number of natural satellites | 5        | 1       |                     |
| Planetary ring system        | No       | No      |                     |
""",
    "noul-r50.txt": """Source: https://www.weather.gov/safety/thunderstorm
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Severe Thunderstorm Safety: Severe thunderstorms are officially defined as storms that are capable of producing hail that is an inch or larger or wind gusts over 58 mph. Hail this size can damage property such as plants, roofs and vehicles. Wind this strong is able to break off large branches, knock over trees or cause structural damage to trees. Some severe thunderstorms can produce hail larger than softballs or winds over 100 mph, so please pay attention to the weather so you know when severe storms are possible. Thunderstorms also produce tornadoes and dangerous lightning; heavy rain can cause flash flooding.
""",
    "noul-r51.txt": """Source: https://www.weather.gov/safety/coldwater
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Cold Water Hazards and Safety: Warm air doesn't always mean warm water in lakes, streams or oceans, and even water temperature that may not sound very cold can be deadly. Facts: Wearing a life jacket significantly increases chances of survival. Cold shock can be just as severe and dangerous from water temperatures of 50-60°F (10-15°C) as it is from water at 35°F (2°C). Gasping for a breath or rapid breathing from sudden immersion can be triggered by water as warm as 77°F (25°C).
""",
    "noul-r52.txt": """Source: https://www.ready.gov/pets
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Prepare Your Pets for Disasters: If you have a plan in place for you and your pets, you will likely encounter less difficulty, stress and worry when you need to make a decision during an emergency. If local officials ask you to evacuate, that means your pet should evacuate too. If you leave your pets behind, they may end up lost, injured or worse. Things to include in your plan: Have an evacuation plan for your pet. Many public shelters and hotels do not allow pets inside. Know a safe place where you can take your pets before disasters and emergencies happen. Develop a buddy system. Plan with neighbors, friends or relatives to make sure that someone is available to care for or evacuate your pets if you are unable to do so. Have your pet microchipped. Make sure to keep your address and phone number up-to-date and include contact information for an emergency contact outside of your immediate area.
""",
    "noul-r53.txt": """Source: https://www.rfc-editor.org/rfc/rfc793.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 793 - Transmission Control Protocol (September 1981) excerpt:

Reliability:

   The TCP must recover from data that is damaged, lost, duplicated, or
   delivered out of order by the internet communication system. This
   is achieved by assigning a sequence number to each octet
   transmitted, and requiring a positive acknowledgment (ACK) from the
   receiving TCP. If the ACK is not received within a timeout
   interval, the data is retransmitted. At the receiver, the sequence
   numbers are used to correctly order segments that may be received
   out of order and to eliminate duplicates. Damage is handled by
   adding a checksum to each segment transmitted, checking it at the
   receiver, and discarding damaged segments.

Flow Control:

   TCP provides a means for the receiver to govern the amount of data
   sent by the sender. This is achieved by returning a "window" with
   every ACK indicating a range of acceptable sequence numbers beyond
   the last segment successfully received. The window indicates an
   allowed number of octets that the sender may transmit before
   receiving further permission.
""",
    "noul-r54.txt": """Source: https://www.rfc-editor.org/rfc/rfc1035.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 1035 - Domain Names - Implementation and Specification (November 1987) excerpt:

The labels must follow the rules for ARPANET host names. They must
start with a letter, end with a letter or digit, and have as interior
characters only letters, digits, and hyphen. There are also some
restrictions on the length. Labels must be 63 characters or less.

To simplify implementations, the total length of a domain name (i.e.,
label octets and label length octets) is restricted to 255 octets or
less.

size limits: labels 63 octets or less; names 255 octets or less; TTL
positive values of a signed 32 bit number; UDP messages 512 octets or
less.

TYPE values (excerpt of the TYPE value table rows):

CNAME 5 the canonical name for an alias
PTR 12 a domain name pointer
MX 15 mail exchange
TXT 16 text strings
""",
    "noul-r55.txt": """Source: https://www.gov.uk/renew-driving-licence
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Renew your driving licence: It costs £14 when you apply online. You must renew a photocard licence every 10 years - you'll receive a reminder before your current licence ends. To renew your licence, you must: be a resident of Great Britain (there's a different service in Northern Ireland), not be disqualified from driving. After you renew online: Your new licence will be valid from the date your application is approved, not from the expiry date of your current licence.
""",
    "noul-r56.txt": """Source: https://www.gov.uk/check-mot-history
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Check the MOT history of a vehicle: Check the past results of a vehicle's MOT tests, including: if it passed or failed, the mileage recorded when it was tested, when the next MOT is due. Which test results you can get: For cars, motorcycles and vans you can only get results for tests done since 2005. For HGVs, trailers, buses and coaches you can only get results for tests done since 2018. If you got your test in Northern Ireland: You can only get results for tests done since 2017.
""",
}

SOURCES = {
    "noul-r49.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/plutofact.html", PD_USGOV, "noul-cluster-r49"),
    "noul-r50.txt": ("https://www.weather.gov/safety/thunderstorm", PD_USGOV, "noul-cluster-r50"),
    "noul-r51.txt": ("https://www.weather.gov/safety/coldwater", PD_USGOV, "noul-cluster-r51"),
    "noul-r52.txt": ("https://www.ready.gov/pets", PD_USGOV, "noul-cluster-r52"),
    "noul-r53.txt": ("https://www.rfc-editor.org/rfc/rfc793.html", IETF_TLP, "noul-cluster-r53"),
    "noul-r54.txt": ("https://www.rfc-editor.org/rfc/rfc1035.html", IETF_TLP, "noul-cluster-r54"),
    "noul-r55.txt": ("https://www.gov.uk/renew-driving-licence", OGL, "noul-cluster-r55"),
    "noul-r56.txt": ("https://www.gov.uk/check-mot-history", OGL, "noul-cluster-r56"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r145", "noul-r49.txt",
     "According to the excerpt, is the number of natural satellites of Pluto listed as 5?",
     "YES"),
    ("noul-r146", "noul-r49.txt",
     "According to the excerpt, is the mass of Pluto listed as 0.03103 x 10^24 kg?",
     "NO"),
    ("noul-r147", "noul-r49.txt",
     "According to the excerpt, is the planetary ring system of Pluto listed as Yes?",
     "NO"),
    ("noul-r148", "noul-r50.txt",
     "According to the excerpt, is a severe thunderstorm officially defined as a storm capable of producing hail that is an inch or larger or wind gusts over 58 mph?",
     "YES"),
    ("noul-r149", "noul-r50.txt",
     "According to the excerpt, is a severe thunderstorm officially defined as a storm with wind gusts over 85 mph?",
     "NO"),
    ("noul-r150", "noul-r50.txt",
     "According to the excerpt, can all severe thunderstorms produce hail larger than softballs?",
     "NO"),
    ("noul-r151", "noul-r51.txt",
     "According to the excerpt, can gasping for a breath or rapid breathing from sudden immersion be triggered by water as warm as 77°F (25°C)?",
     "YES"),
    ("noul-r152", "noul-r51.txt",
     "According to the excerpt, can cold shock be just as severe from water temperatures of 50-60°F (10-15°C) as it is from water at 35°F (2°C)?",
     "YES"),
    ("noul-r153", "noul-r51.txt",
     "According to the excerpt, does wearing a life jacket significantly decrease chances of survival?",
     "NO"),
    ("noul-r154", "noul-r52.txt",
     "According to the excerpt, if local officials ask you to evacuate, does that mean your pet should evacuate too?",
     "YES"),
    ("noul-r155", "noul-r52.txt",
     "According to the excerpt, do many public shelters and hotels allow pets inside?",
     "NO"),
    ("noul-r156", "noul-r52.txt",
     "According to the excerpt, does the page recommend having your pet microchipped?",
     "YES"),
    ("noul-r157", "noul-r53.txt",
     "According to the excerpt, must the TCP recover from data that is damaged, lost, duplicated, or delivered out of order?",
     "YES"),
    ("noul-r158", "noul-r53.txt",
     "According to the excerpt, is the data retransmitted if the ACK is not received within a timeout interval?",
     "YES"),
    ("noul-r159", "noul-r53.txt",
     "According to the excerpt, is damage handled by checking the checksum and keeping damaged segments for reassembly?",
     "NO"),
    ("noul-r160", "noul-r54.txt",
     "According to the excerpt, must labels be 63 characters or less?",
     "YES"),
    ("noul-r161", "noul-r54.txt",
     "According to the excerpt, is the total length of a domain name restricted to 510 octets or less?",
     "NO"),
    ("noul-r162", "noul-r54.txt",
     "According to the excerpt, is the TYPE value of CNAME 10?",
     "NO"),
    ("noul-r163", "noul-r55.txt",
     "According to the excerpt, does renewing your driving licence online cost £14?",
     "YES"),
    ("noul-r164", "noul-r55.txt",
     "According to the excerpt, must you renew a photocard licence every 5 years?",
     "NO"),
    ("noul-r165", "noul-r55.txt",
     "According to the excerpt, is your new licence valid from the expiry date of your current licence?",
     "NO"),
    ("noul-r166", "noul-r56.txt",
     "According to the excerpt, for cars, motorcycles and vans can you only get MOT results for tests done since 2005?",
     "YES"),
    ("noul-r167", "noul-r56.txt",
     "According to the excerpt, for HGVs, trailers, buses and coaches can you only get results for tests done since 2005?",
     "NO"),
    ("noul-r168", "noul-r56.txt",
     "According to the excerpt, does your MOT history show the mileage recorded when the vehicle was tested?",
     "YES"),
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
