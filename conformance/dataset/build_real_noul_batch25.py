#!/usr/bin/env python3
"""#44 R2 M2 batch 25: real-source noul cases, eighth batch (24 cases over 8 archived sources).

Same procedure as batches 1-24 (build_real_noul_batch1.py .. _batch24.py),
recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1-24 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on numeric thresholds, table rows,
  or explicit definitional sentences in the source.
* NON-SATURATION (R2-D6): questions target threshold and qualifier clauses
  (a digit-transposed 52-million lightning-strike figure, a 200-vs-20
  annual-death count, a 13-vs-31 hot-car fatality count, the 24-bit-vs-20-bit
  block mix-up, a perishable-vs-non-perishable swap, the ".example"-for-testing
  channel swap, an end-of-life mobility-part entitlement), not facts a model
  repeats from memory with probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r57..r64 continue the batch-1..24 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch25.py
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
    "noul-r57.txt": """Source: https://www.rfc-editor.org/rfc/rfc1918.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 1918 - Address Allocation for Private Internets (February 1996), Section 3, excerpt:

   The Internet Assigned Numbers Authority (IANA) has reserved the
   following three blocks of the IP address space for private internets:

     10.0.0.0        -   10.255.255.255  (10/8 prefix)
     172.16.0.0      -   172.31.255.255  (172.16/12 prefix)
     192.168.0.0     -   192.168.255.255 (192.168/16 prefix)

   We will refer to the first block as "24-bit block", the second as
   "20-bit block", and to the third as "16-bit" block.
""",
    "noul-r58.txt": """Source: https://www.rfc-editor.org/rfc/rfc2606.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 2606 - Reserved Top Level DNS Names (June 1999), excerpt:

   To reduce the likelihood of conflict and confusion, a few top level
   domain names are reserved for use in private testing, as examples in
   documentation, and the like. In addition, a few second level domain
   names reserved for use as examples are documented.

   To safely satisfy these needs, four domain names are reserved as
   listed and described below.

      .test
      .example
      .invalid
      .localhost

   ".test" is recommended for use in testing of current or new DNS
   related code. ".example" is recommended for use in documentation or
   as examples. ".invalid" is intended for use in online construction
   of domain names that are sure to be invalid and which it is obvious
   at a glance are invalid.
""",
    "noul-r59.txt": """Source: https://www.weather.gov/safety/lightning
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Lightning Safety Tips and Resources: Lightning strikes the United States about 25 million times a year. Although most lightning occurs in the summer, people can be struck at any time of year. Lightning kills about 20 people in the United States each year, and hundreds more are severely injured.
""",
    "noul-r60.txt": """Source: https://www.weather.gov/safety/heat
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Heat Safety: NWS Safety information on Children, Pets and Vehicles: It is NEVER safe to leave a child, disabled person or pet locked in a car, even in the winter. If you have a toddler in your household, lock your cars, even in your own driveway. Kids may play in cars or wander outside and get into a car and can die in 10 minutes! A reported 31 children died in hot cars in 2025.
""",
    "noul-r61.txt": """Source: https://www.ready.gov/earthquakes
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Earthquakes: Expect aftershocks to follow the main shock of an earthquake. Be ready to Drop, Cover and Hold On if you feel an aftershock. If you are in a damaged building, go outside and quickly move away from the building. Do not enter damaged buildings. If you are trapped, send a text or bang on a pipe or wall. If you are in bed, turn face down and cover your head and neck with a pillow.
""",
    "noul-r62.txt": """Source: https://www.ready.gov/kit
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Build A Kit: To assemble your kit store items in airtight plastic bags and put your entire disaster supplies kit in one or two easy-to-carry containers such as plastic bins or a duffel bag. A basic emergency supply kit could include the following recommended items: Water (one gallon per person per day for several days, for drinking and sanitation) Food (at least a several-day supply of non-perishable food) Battery-powered or hand crank radio and a NOAA Weather Radio with tone alert Flashlight First aid kit Extra batteries Whistle (to signal for help) Dust mask (to help filter contaminated air).
""",
    "noul-r63.txt": """Source: https://www.gov.uk/child-benefit
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Child Benefit: You get Child Benefit if you're responsible for bringing up a child who is: under 16; under 20 if they stay in approved education or training. Only one person can get Child Benefit for a child. There's no limit to how many children you can claim for. Child Benefit and protecting your State Pension: You'll get National Insurance credits automatically if you claim Child Benefit and your child is under 12. These credits count towards your State Pension, so you do not have gaps in your National Insurance record if either: you're not working; you do not earn enough to pay National Insurance contributions.
""",
    "noul-r64.txt": """Source: https://www.gov.uk/pip
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Personal Independence Payment (PIP): PIP can help with extra living costs if you have both: a long-term physical or mental health condition or disability; difficulty doing certain everyday tasks or getting around because of your condition. You can get PIP even if you're working, have savings or are getting most other benefits. How PIP works: There are 2 parts to PIP: a daily living part - if you need help with everyday tasks; a mobility part - if you need help with getting around. If you're nearing the end of life (for example, due to a life-limiting illness), you'll automatically get the daily living part. Whether you get the mobility part depends on your needs.
""",
}

SOURCES = {
    "noul-r57.txt": ("https://www.rfc-editor.org/rfc/rfc1918.html", IETF_TLP, "noul-cluster-r57"),
    "noul-r58.txt": ("https://www.rfc-editor.org/rfc/rfc2606.html", IETF_TLP, "noul-cluster-r58"),
    "noul-r59.txt": ("https://www.weather.gov/safety/lightning", PD_USGOV, "noul-cluster-r59"),
    "noul-r60.txt": ("https://www.weather.gov/safety/heat", PD_USGOV, "noul-cluster-r60"),
    "noul-r61.txt": ("https://www.ready.gov/earthquakes", PD_USGOV, "noul-cluster-r61"),
    "noul-r62.txt": ("https://www.ready.gov/kit", PD_USGOV, "noul-cluster-r62"),
    "noul-r63.txt": ("https://www.gov.uk/child-benefit", OGL, "noul-cluster-r63"),
    "noul-r64.txt": ("https://www.gov.uk/pip", OGL, "noul-cluster-r64"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r169", "noul-r57.txt",
     "According to the excerpt, has IANA reserved the block 192.168.0.0 - 192.168.255.255 (192.168/16 prefix) for private internets?",
     "YES"),
    ("noul-r170", "noul-r57.txt",
     "According to the excerpt, is the first block (10/8 prefix) referred to as the \"20-bit block\"?",
     "NO"),
    ("noul-r171", "noul-r57.txt",
     "According to the excerpt, has IANA reserved the block 192.168.0.0 - 192.169.255.255 for private internets?",
     "NO"),
    ("noul-r172", "noul-r58.txt",
     "According to the excerpt, are four domain names reserved as top level domain names?",
     "YES"),
    ("noul-r173", "noul-r58.txt",
     "According to the excerpt, is \".example\" recommended for use in testing of current or new DNS related code?",
     "NO"),
    ("noul-r174", "noul-r58.txt",
     "According to the excerpt, is \".invalid\" intended for use in construction of domain names that are sure to be invalid?",
     "YES"),
    ("noul-r175", "noul-r59.txt",
     "According to the excerpt, does lightning strike the United States about 25 million times a year?",
     "YES"),
    ("noul-r176", "noul-r59.txt",
     "According to the excerpt, does lightning kill about 200 people in the United States each year?",
     "NO"),
    ("noul-r177", "noul-r59.txt",
     "According to the excerpt, can people be struck by lightning only in the summer?",
     "NO"),
    ("noul-r178", "noul-r60.txt",
     "According to the excerpt, can kids get into a car and die in 10 minutes?",
     "YES"),
    ("noul-r179", "noul-r60.txt",
     "According to the excerpt, did a reported 13 children die in hot cars in 2025?",
     "NO"),
    ("noul-r180", "noul-r60.txt",
     "According to the excerpt, is it sometimes safe to leave a pet locked in a car in the winter?",
     "NO"),
    ("noul-r181", "noul-r61.txt",
     "According to the excerpt, should you be ready to Drop, Cover and Hold On if you feel an aftershock?",
     "YES"),
    ("noul-r182", "noul-r61.txt",
     "According to the excerpt, should you enter damaged buildings to check on people after an earthquake?",
     "NO"),
    ("noul-r183", "noul-r61.txt",
     "According to the excerpt, if you are in bed during an earthquake, should you turn face down and cover your head and neck with a pillow?",
     "YES"),
    ("noul-r184", "noul-r62.txt",
     "According to the excerpt, does a basic emergency supply kit include water (one gallon per person per day for several days)?",
     "YES"),
    ("noul-r185", "noul-r62.txt",
     "According to the excerpt, does the recommended kit include at least a several-day supply of perishable food?",
     "NO"),
    ("noul-r186", "noul-r62.txt",
     "According to the excerpt, does the page recommend storing kit items in airtight plastic bags?",
     "YES"),
    ("noul-r187", "noul-r63.txt",
     "According to the excerpt, can you get Child Benefit if you're responsible for a child under 16?",
     "YES"),
    ("noul-r188", "noul-r63.txt",
     "According to the excerpt, is there a limit to how many children you can claim Child Benefit for?",
     "NO"),
    ("noul-r189", "noul-r63.txt",
     "According to the excerpt, do the National Insurance credits you get with Child Benefit count towards your State Pension?",
     "YES"),
    ("noul-r190", "noul-r64.txt",
     "According to the excerpt, are there 2 parts to PIP: a daily living part and a mobility part?",
     "YES"),
    ("noul-r191", "noul-r64.txt",
     "According to the excerpt, can you get PIP only if you're not working?",
     "NO"),
    ("noul-r192", "noul-r64.txt",
     "According to the excerpt, if you're nearing the end of life, do you automatically get the mobility part of PIP?",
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
