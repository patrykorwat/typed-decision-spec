#!/usr/bin/env python3
"""#44 R2 M2 batch 26: real-source noul cases, ninth batch (24 cases over 8 archived sources).

Same procedure as batches 1-25 (build_real_noul_batch1.py .. _batch25.py),
recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1-25 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on numeric thresholds, registry
  tables, or explicit definitional sentences in the source.
* NON-SATURATION (R2-D6): questions target threshold and qualifier clauses
  (a 1970-vs-1900 epoch swap, a 2036-vs-2063 year transposition, a
  datagram-vs-virtual-circuit style swap, an OPEN(1)-vs-UPDATE(2) registry
  value swap, a £252-vs-£225 transposition, a 8,250kg-vs-8,520kg MAM
  transposition, an exterior-room-with-many-windows swap, a
  second-highest-vs-leading swap, the same-allowance-at-the-same-time
  entitlement clause), not facts a model repeats from memory with
  probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r65..r72 continue the batch-1..25 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch26.py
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
    "noul-r65.txt": """Source: https://www.rfc-editor.org/rfc/rfc868.txt
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 868 - Time Protocol (May 1983), excerpt:

   The server listens for a connection on port 37.  When the connection
   is established, the server returns a 32-bit time value and closes the
   connection.  If the server is unable to determine the time at its
   site, it should either refuse the connection or close it without
   sending anything.

   The time is the number of seconds since 00:00 (midnight) 1 January 1900
   GMT, such that the time 1 is 12:00:01 am on 1 January 1900 GMT; this
   base will serve until the year 2036.
""",
    "noul-r66.txt": """Source: https://www.rfc-editor.org/rfc/rfc1034.txt
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 1034 - Domain Names - Concepts and Facilities (November 1987), excerpt:

Each node has a label, which is zero to 63 octets in length.  Brother
nodes may not have the same label, although the same label can be used
for nodes which are not brothers.  One label is reserved, and that is
the null (i.e., zero length) label used for the root.

The two general approaches to dealing with this problem are "recursive",
in which the first server pursues the query for the client at another
server, and "iterative", in which the server refers the client to another
server and lets the client pursue the query.  Both approaches have
advantages and disadvantages, but the iterative approach is preferred for
the datagram style of access.
""",
    "noul-r67.txt": """Source: https://www.rfc-editor.org/rfc/rfc4271.txt
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 4271 - A Border Gateway Protocol 4 (BGP-4) (January 2006), excerpt:

   BGP uses TCP [RFC793] as its transport protocol.  This eliminates the
   need to implement explicit update fragmentation, retransmission,
   acknowledgement, and sequencing.  BGP listens on TCP port 179.

   All the BGP messages contain an 8-bit message type, for which IANA
   has created and is maintaining a registry entitled "BGP Message
   Types".  This document defines the following message types:

         Name             Value       Definition
         ----             -----       ----------
         OPEN             1           See Section 4.2
         UPDATE           2           See Section 4.3
         NOTIFICATION     3           See Section 4.5
         KEEPALIVE        4           See Section 4.4
""",
    "noul-r68.txt": """Source: https://www.gov.uk/marriage-allowance
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Marriage Allowance: How it works: Marriage Allowance lets you transfer £1,260 of your Personal Allowance to your husband, wife or civil partner. Your Personal Allowance is the amount you can earn before paying tax. This reduces their tax by up to £252 in the tax year (6 April to 5 April the next year). Eligibility: you (as the lower earner) must normally have an income below your Personal Allowance - this is usually £12,570. If you or your partner were born before 6 April 1935, you might benefit more as a couple by applying for Married Couple’s Allowance instead. You cannot get Marriage Allowance and Married Couple’s Allowance at the same time.
""",
    "noul-r69.txt": """Source: https://www.gov.uk/driving-licence-categories
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Driving licence categories: Motorcycles Category A2 You can drive motorbikes with a: power output up to 35kW power to weight ratio not more than 0.2kW/ kg. Category A You can drive: motorbikes with a power output more than 35kW or a power to weight ratio more than 0.2kW/ kg motor tricycles with a power output more than 15kW You can also drive motorbikes in categories A1 and A2. Cars Category B - if you passed your test before 1 January 1997 You’re usually allowed to drive a vehicle and trailer combination up to 8,250kg maximum authorised mass ( MAM ).
""",
    "noul-r70.txt": """Source: https://www.ready.gov/evacuation
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Evacuation: Many states have designated evacuation zones and predetermined evacuation routes. Learn your state and local plans by visiting your state and county emergency management websites. If needed, identify a place to stay that will accept pets. Most public shelters allow only service animals. Be familiar with alternate routes and other means of transportation out of your area.
""",
    "noul-r71.txt": """Source: https://www.ready.gov/shelter
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Shelter: Bring your family and pets inside. Lock doors, close windows, air vents and fireplace dampers. Turn off fans, air conditioning and forced air heating systems. Take your emergency supply kit unless you have reason to believe it has been contaminated. Go into an interior room with few windows if possible. Seal all windows, doors and air vents with thick plastic sheeting and duct tape.
""",
    "noul-r72.txt": """Source: https://www.weather.gov/safety/beachhazards
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Beach Hazards and Safety: A surf zone is defined as the area of water between the beach/shore and the first line of breaking waves. Fatalities: Lightning At the Beach — Lightning is a real beach hazard. The second greatest cause for lightning fatalities are beach activities! Fishing is the leading cause of lightning fatalities: fishermen are on piers, large rocks and sandy beaches as well in boats. General beach activities such as sunbathing, playing ball, etc. is the second highest cause of lightning fatalities. Camping is the third highest cause of lightning activities.
""",
}

SOURCES = {
    "noul-r65.txt": ("https://www.rfc-editor.org/rfc/rfc868.txt", IETF_TLP, "noul-cluster-r65"),
    "noul-r66.txt": ("https://www.rfc-editor.org/rfc/rfc1034.txt", IETF_TLP, "noul-cluster-r66"),
    "noul-r67.txt": ("https://www.rfc-editor.org/rfc/rfc4271.txt", IETF_TLP, "noul-cluster-r67"),
    "noul-r68.txt": ("https://www.gov.uk/marriage-allowance", OGL, "noul-cluster-r68"),
    "noul-r69.txt": ("https://www.gov.uk/driving-licence-categories", OGL, "noul-cluster-r69"),
    "noul-r70.txt": ("https://www.ready.gov/evacuation", PD_USGOV, "noul-cluster-r70"),
    "noul-r71.txt": ("https://www.ready.gov/shelter", PD_USGOV, "noul-cluster-r71"),
    "noul-r72.txt": ("https://www.weather.gov/safety/beachhazards", PD_USGOV, "noul-cluster-r72"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r193", "noul-r65.txt",
     "According to the excerpt, does the time service listen on port 37?",
     "YES"),
    ("noul-r194", "noul-r65.txt",
     "According to the excerpt, is the time value the number of seconds since 00:00 (midnight) 1 January 1970 GMT?",
     "NO"),
    ("noul-r195", "noul-r65.txt",
     "According to the excerpt, does the time base serve until the year 2063?",
     "NO"),
    ("noul-r196", "noul-r66.txt",
     "According to the excerpt, is each node's label zero to 63 octets in length?",
     "YES"),
    ("noul-r197", "noul-r66.txt",
     "According to the excerpt, may brother nodes have the same label?",
     "NO"),
    ("noul-r198", "noul-r66.txt",
     "According to the excerpt, is the recursive approach preferred for the datagram style of access?",
     "NO"),
    ("noul-r199", "noul-r67.txt",
     "According to the excerpt, does BGP listen on TCP port 179?",
     "YES"),
    ("noul-r200", "noul-r67.txt",
     "According to the excerpt, does BGP use UDP as its transport protocol?",
     "NO"),
    ("noul-r201", "noul-r67.txt",
     "According to the excerpt, is the value of the OPEN message type 2 in the BGP Message Types registry?",
     "NO"),
    ("noul-r202", "noul-r68.txt",
     "According to the excerpt, does Marriage Allowance let you transfer £1,260 of your Personal Allowance to your husband, wife or civil partner?",
     "YES"),
    ("noul-r203", "noul-r68.txt",
     "According to the excerpt, does transferring your Personal Allowance reduce your partner's tax by up to £225 in the tax year?",
     "NO"),
    ("noul-r204", "noul-r68.txt",
     "According to the excerpt, can you get Marriage Allowance and Married Couple's Allowance at the same time?",
     "NO"),
    ("noul-r205", "noul-r69.txt",
     "According to the excerpt, can you drive motorbikes with a power output more than 35kW in category A?",
     "YES"),
    ("noul-r206", "noul-r69.txt",
     "According to the excerpt, if you passed your test before 1 January 1997, are you usually allowed to drive a vehicle and trailer combination up to 8,520kg maximum authorised mass?",
     "NO"),
    ("noul-r207", "noul-r69.txt",
     "According to the excerpt, in category A2 can you drive motorbikes with a power output up to 35kW?",
     "YES"),
    ("noul-r208", "noul-r70.txt",
     "According to the excerpt, do most public shelters allow only service animals?",
     "YES"),
    ("noul-r209", "noul-r70.txt",
     "According to the excerpt, do many states have designated evacuation zones and predetermined evacuation routes?",
     "YES"),
    ("noul-r210", "noul-r70.txt",
     "According to the excerpt, do most public shelters accept pets?",
     "NO"),
    ("noul-r211", "noul-r71.txt",
     "According to the excerpt, should you turn off fans, air conditioning and forced air heating systems?",
     "YES"),
    ("noul-r212", "noul-r71.txt",
     "According to the excerpt, should you go into an exterior room with many windows if possible?",
     "NO"),
    ("noul-r213", "noul-r71.txt",
     "According to the excerpt, should you seal all windows, doors and air vents with thick plastic sheeting and duct tape?",
     "YES"),
    ("noul-r214", "noul-r72.txt",
     "According to the excerpt, is a surf zone defined as the area of water between the beach/shore and the first line of breaking waves?",
     "YES"),
    ("noul-r215", "noul-r72.txt",
     "According to the excerpt, is fishing the second highest cause of lightning fatalities?",
     "NO"),
    ("noul-r216", "noul-r72.txt",
     "According to the excerpt, are general beach activities such as sunbathing and playing ball the second highest cause of lightning fatalities?",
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
