#!/usr/bin/env python3
"""#44 R2 M2 batch 23: real-source noul cases, sixth batch (24 cases over 8 archived sources).

Same procedure as batches 1/2/3/4/15 (build_real_noul_batch1.py .. _batch15.py),
recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1-15 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on numeric thresholds, table rows,
  or explicit definitional sentences in the source.
* NON-SATURATION (R2-D6): questions target table-cell values and qualifier
  clauses (a digit-transposed Uranus mass, a 16-bit-vs-32-bit Router ID
  swap, a transposed Winter Storm Watch window, a swapped phone/Direct
  Debit channel), not facts a model repeats from memory with
  probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r41..r48 continue the batch-1..15 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch23.py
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
    "noul-r41.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/uranusfact.html
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Uranus Fact Sheet - Uranus/Earth Comparison, Bulk parameters (excerpt of table rows):

|                              | Uranus   | Earth   | Ratio (Uranus/Earth) |
| Mass (10 24 kg)              | 86.811   | 5.9722  | 14.54                |
| Mean density (kg/m 3)        | 1,270    | 5,513   | 0.230                |
| Escape velocity (km/s)       | 21.3     | 11.19   | 1.903                |
| Black-body temperature (K)   | 58.1     | 254.0   | 0.229                |
| Number of natural satellites | 28       | 1       |                      |
| Planetary ring system        | Yes      | No      |                      |
""",
    "noul-r42.txt": """Source: https://www.weather.gov/safety/tsunami
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Tsunami Safety: Tsunamis are among Earth's most infrequent hazards. But even though tsunamis do not occur very often, and most are small and nondestructive, they pose a major threat to coastal communities, particularly in the Pacific. A tsunami can strike any ocean coast at any time. There is no season for tsunamis. We cannot predict where, when or how destructive the next tsunami will be. However, while tsunamis cannot be prevented, there are things you can do before, during and after a tsunami that could save your life and the lives of your family and friends.
""",
    "noul-r43.txt": """Source: https://www.weather.gov/safety/ripcurrent
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
How to Avoid Getting Caught in a Rip Current: Check water conditions before going in by looking at the local beach forecast before you leave for the beach and talking to the lifeguard at the beach. Only swim at a beach with lifeguards. The chances of drowning at a beach with lifeguards are 1 in 18 million (U.S. Lifesaving Association). Don't assume! Great weather for the beach does not always mean it's safe to swim or even play in the shallows. Rip currents often form on calm, sunny days. Third party sources that promote rip current and beach safety information are listed on this page and on pages on this safety website. NWS does not endorse these non-federal sites.
""",
    "noul-r44.txt": """Source: https://www.ready.gov/winter
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Winter Weather: Know your winter weather terms: Winter Storm Warning - Issued when hazardous winter weather in the form of heavy snow, heavy freezing rain, or heavy sleet is imminent or occurring. Winter Storm Warnings are usually issued 12 to 24 hours before the event is expected to begin. Winter Storm Watch - Alerts the public to the possibility of a blizzard, heavy snow, heavy freezing rain, or heavy sleet. Winter Storm Watches are usually issued 12 to 48 hours before the beginning of a Winter Storm. Generator Safety: Generators and fuel should always be used outdoors and at least 20 feet away from windows, doors and attached garages. Install working carbon monoxide detectors on every level of your home.
""",
    "noul-r45.txt": """Source: https://www.rfc-editor.org/rfc/rfc791.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 791 - Internet Protocol (September 1981) excerpt:

The Type of Service is used to indicate the quality of the service
desired. The type of service is an abstract or generalized set of
parameters which characterize the service choices provided in the
networks that make up the internet. This type of service indication
is to be used by gateways to select the actual transmission parameters
for a particular network, the network to be used for the next hop, or
the next gateway when routing an internet datagram.

The Time to Live is an indication of an upper bound on the lifetime of
an internet datagram. It is set by the sender of the datagram and
reduced at the points along the route where it is processed. If the
time to live reaches zero before the internet datagram reaches its
destination, the internet datagram is destroyed.
""",
    "noul-r46.txt": """Source: https://www.rfc-editor.org/rfc/rfc2328.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 2328 - OSPF Version 2 (April 1998) excerpt:

Router ID
   A 32-bit number assigned to each router running the OSPF
   protocol. This number uniquely identifies the router within
   an Autonomous System.

AllDRouters
   This multicast address has been assigned the value
   224.0.0.6. Both the Designated Router and Backup Designated
   Router must be prepared to receive packets destined to this
   address.

o OSPF is IP protocol number 89. This number has been registered
  with the Network Information Center.
""",
    "noul-r47.txt": """Source: https://www.gov.uk/state-pension
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
The basic State Pension: Who gets the basic State Pension - Everyone eligible for the basic State Pension has now reached State Pension age. To get it you need to have enough National Insurance qualifying years. You also need to be either a: man born before 6 April 1951, woman born before 6 April 1953. If you were born on or after these dates, you'll claim the new State Pension instead.

Number of qualifying years you need: If you're a man you usually need: 1 qualifying year if you were born between 1945 and 1951, 11 qualifying years if you were born before 1945. If you're a woman you usually need: 1 qualifying year if you were born between 1950 and 1953, 10 qualifying years if were born before 1950.

You might be able to inherit State Pension from your spouse or civil partner if either: you're not eligible for the basic State Pension, your basic State Pension is less than £184.90 per week.
""",
    "noul-r48.txt": """Source: https://www.gov.uk/vehicle-tax
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Tax your vehicle: Apply by phone - DVLA vehicle tax service, Telephone: 0300 123 4321, 24-hour service. You cannot pay by Direct Debit over the phone. At a Post Office - Go to a Post Office that deals with vehicle tax. You need to take either the payment for your vehicle tax or your bank or building society account details to set up a Direct Debit. You also need to take one of the following: your vehicle log book (V5C) (it must be in your name), or the green 'new keeper' slip from a log book if you've just bought it. It can take up to 2 days for MOT information to be updated, so you might not be able to tax your vehicle immediately after it passes its test. If you live in Northern Ireland - To tax your vehicle at a Post Office in Northern Ireland, you'll also need both: a paper copy of an insurance certificate or cover note, an original MOT test certificate or evidence of a Temporary Exemption Certificate (TEC). If the vehicle is off the road - Register that your vehicle is off the road, for example you're keeping it in a garage. You do not need to tax your vehicle.
""",
}

SOURCES = {
    "noul-r41.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/uranusfact.html", PD_USGOV, "noul-cluster-r41"),
    "noul-r42.txt": ("https://www.weather.gov/safety/tsunami", PD_USGOV, "noul-cluster-r42"),
    "noul-r43.txt": ("https://www.weather.gov/safety/ripcurrent", PD_USGOV, "noul-cluster-r43"),
    "noul-r44.txt": ("https://www.ready.gov/winter", PD_USGOV, "noul-cluster-r44"),
    "noul-r45.txt": ("https://www.rfc-editor.org/rfc/rfc791.html", IETF_TLP, "noul-cluster-r45"),
    "noul-r46.txt": ("https://www.rfc-editor.org/rfc/rfc2328.html", IETF_TLP, "noul-cluster-r46"),
    "noul-r47.txt": ("https://www.gov.uk/state-pension", OGL, "noul-cluster-r47"),
    "noul-r48.txt": ("https://www.gov.uk/vehicle-tax", OGL, "noul-cluster-r48"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r121", "noul-r41.txt",
     "According to the excerpt, is the number of natural satellites of Uranus listed as 28?",
     "YES"),
    ("noul-r122", "noul-r41.txt",
     "According to the excerpt, is the mass of Uranus listed as 68.811 x 10^24 kg?",
     "NO"),
    ("noul-r123", "noul-r41.txt",
     "According to the excerpt, is the planetary ring system of Uranus listed as No?",
     "NO"),
    ("noul-r124", "noul-r42.txt",
     "According to the excerpt, is there no season for tsunamis?",
     "YES"),
    ("noul-r125", "noul-r42.txt",
     "According to the excerpt, can a tsunami strike any ocean coast at any time?",
     "YES"),
    ("noul-r126", "noul-r42.txt",
     "According to the excerpt, are most tsunamis large and destructive?",
     "NO"),
    ("noul-r127", "noul-r43.txt",
     "According to the excerpt, are the chances of drowning at a beach with lifeguards 1 in 18 million?",
     "YES"),
    ("noul-r128", "noul-r43.txt",
     "According to the excerpt, do rip currents often form on calm, sunny days?",
     "YES"),
    ("noul-r129", "noul-r43.txt",
     "According to the excerpt, does the NWS endorse the non-federal sites listed on the page?",
     "NO"),
    ("noul-r130", "noul-r44.txt",
     "According to the excerpt, are Winter Storm Warnings usually issued 12 to 24 hours before the event is expected to begin?",
     "YES"),
    ("noul-r131", "noul-r44.txt",
     "According to the excerpt, are Winter Storm Watches usually issued 48 to 72 hours before the beginning of a Winter Storm?",
     "NO"),
    ("noul-r132", "noul-r44.txt",
     "According to the excerpt, should generators always be used indoors at least 20 feet away from windows?",
     "NO"),
    ("noul-r133", "noul-r45.txt",
     "According to the excerpt, is the Time to Live an indication of an upper bound on the lifetime of an internet datagram?",
     "YES"),
    ("noul-r134", "noul-r45.txt",
     "According to the excerpt, is the Time to Live increased at the points along the route where the datagram is processed?",
     "NO"),
    ("noul-r135", "noul-r45.txt",
     "According to the excerpt, is the Type of Service used to indicate the quality of the service desired?",
     "YES"),
    ("noul-r136", "noul-r46.txt",
     "According to the excerpt, is OSPF IP protocol number 89?",
     "YES"),
    ("noul-r137", "noul-r46.txt",
     "According to the excerpt, is a Router ID a 16-bit number?",
     "NO"),
    ("noul-r138", "noul-r46.txt",
     "According to the excerpt, is the AllDRouters multicast address assigned the value 224.0.0.5?",
     "NO"),
    ("noul-r139", "noul-r47.txt",
     "According to the excerpt, did a man have to be born before 6 April 1951 to be eligible for the basic State Pension?",
     "YES"),
    ("noul-r140", "noul-r47.txt",
     "According to the excerpt, does a man born before 1945 usually need 11 qualifying years?",
     "YES"),
    ("noul-r141", "noul-r47.txt",
     "According to the excerpt, did a woman have to be born before 6 April 1951 to be eligible for the basic State Pension?",
     "NO"),
    ("noul-r142", "noul-r48.txt",
     "According to the excerpt, do you not need to tax your vehicle if it is registered as off the road?",
     "YES"),
    ("noul-r143", "noul-r48.txt",
     "According to the excerpt, can you pay by Direct Debit over the phone?",
     "NO"),
    ("noul-r144", "noul-r48.txt",
     "According to the excerpt, in Northern Ireland do you need to take only the payment for your vehicle tax to a Post Office?",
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
