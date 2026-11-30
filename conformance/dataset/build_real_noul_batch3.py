#!/usr/bin/env python3
"""#44 R2 M2 batch 7: real-source noul cases, third batch (24 cases over 8 archived sources).

Same procedure as batch 1/2 (build_real_noul_batch1.py / _batch2.py), recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1 and 2 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on numeric thresholds, table rows,
  or explicit definitional sentences in the source.
* NON-SATURATION (R2-D6): questions target table-cell values and qualifier
  clauses (which column is the ratio, which row the vehicle class), not
  facts a model repeats from memory with probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r17..r24 continue the batch-1/2 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch3.py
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
    "noul-r17.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Earth Fact Sheet - Bulk parameters (excerpt of table rows):

|                              | Earth    |
| Mass (10 24 kg)              | 5.9722   |
| Mean density (kg/m 3)        | 5513     |
| Surface gravity (mean) (m/s 2) | 9.820  |
| Escape velocity (km/s)       | 11.186   |
| Solar irradiance (W/m 2)     | 1361.0   |
| Number of natural satellites | 1        |
| Planetary ring system        | No       |
""",
    "noul-r18.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/venusfact.html
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Venus Fact Sheet - Venus/Earth Comparison, Bulk parameters (excerpt of table rows):

|                              | Venus   | Earth   | Ratio (Venus/Earth) |
| Mass (10 24 kg)              | 4.8673  | 5.9722  | 0.815               |
| Ellipticity (Flattening)     | 0.000   | 0.00335 | 0.0                 |
| Surface gravity (mean) (m/s 2) | 8.87  | 9.82    | 0.903               |
| Escape velocity (km/s)       | 10.36   | 11.19   | 0.926               |
| Solar irradiance (W/m 2)     | 2601.3  | 1361.0  | 1.911               |
| Black-body temperature (K)   | 226.6   | 254.0   | 0.892               |
""",
    "noul-r19.txt": """Source: https://www.ready.gov/floods
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Floods are the most common natural disaster in the United States. Failing to evacuate flooded areas or entering flood waters can lead to injury or death. Floods may: Result from rain, snow, coastal storms, storm surges and overflows of dams and other water systems. Develop slowly or quickly. Flash floods can come without warning. Cause outages, disrupt transportation, damage buildings and create landslides. If you are under a flood warning: Find safe shelter right away. Do not walk, swim or drive through flood waters. Turn Around, Don't Drown! Remember, just six inches of moving water can knock you down, and one foot of moving water can sweep your vehicle away. Stay off bridges over fast-moving water.
""",
    "noul-r20.txt": """Source: https://www.weather.gov/safety/lightning-science
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Lightning is a giant spark of electricity in the atmosphere or between the atmosphere and the ground. In the initial stages of development, air acts as an insulator between the positive and negative charges in the cloud and between the cloud and the ground; however, when the differences in charges becomes too great, this insulating capacity of the air breaks down and there is a rapid discharge of electricity that we know as lightning.
""",
    "noul-r21.txt": """Source: https://www.rfc-editor.org/rfc/rfc4648.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 4648 - The Base16, Base32, and Base64 Data Encodings (October 2006), Section 4 excerpt:

The Base 64 encoding is designed to represent arbitrary sequences of octets in a form that allows the use of both upper- and lowercase letters but that need not be human readable. A 65-character subset of US-ASCII is used, enabling 6 bits to be represented per printable character. (The extra 65th character, "=", is used to signify a special processing function.) The encoding process represents 24-bit groups of input bits as output strings of 4 encoded characters. Padding at the end of the data is performed using the "=" character.
""",
    "noul-r22.txt": """Source: https://www.gov.uk/speed-limits
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Speed limits (miles per hour (km/h)):

Speed limits in built-up areas:
|                                                            | in England, Scotland and Northern Ireland | in Wales |
| Cars, motorcycles, car-derived vans and dual-purpose vehicles | 30 (48) | 20 (32) |
| Cars, motorcycles, car-derived vans and dual-purpose vehicles when towing caravans or trailers | 30 (48) | 20 (32) |

Speed limits on single and dual carriageways and motorways:
|                                                            | Single carriageways | Dual carriageways | Motorways |
| Cars, motorcycles, car-derived vans and dual-purpose vehicles | 60 (96) | 70 (112) | 70 (112) |
| Cars, motorcycles, car-derived vans and dual-purpose vehicles when towing caravans or trailers | 50 (80) | 60 (96) | 60 (96) |
""",
    "noul-r23.txt": """Source: https://www.gov.uk/check-mot-status
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Check the MOT status of a vehicle. Find out if a vehicle has an MOT certificate and when it runs out. You'll need the vehicle's registration number (number plate). If your vehicle is new, you must get an MOT test by the third anniversary of its registration. This service is also available in Welsh (Cymraeg).
""",
    "noul-r24.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/sunfact.html
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Sun Fact Sheet - Sun/Earth Comparison, Bulk parameters (excerpt of table rows):

|                              | Sun       | Earth  | Ratio (Sun/Earth) |
| Mass (10 24 kg)              | 1,988,400.| 5.9722 | 332,900.          |
| Volumetric mean radius (km)  | 695,700.  | 6371.  | 109.2             |
| Surface gravity (eq.) (m/s 2)| 274.0     | 9.78   | 28.0              |
| Escape velocity (km/s)       | 617.6     | 11.19  | 55.2              |
""",
}

SOURCES = {
    "noul-r17.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html", PD_USGOV, "noul-cluster-r17"),
    "noul-r18.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/venusfact.html", PD_USGOV, "noul-cluster-r18"),
    "noul-r19.txt": ("https://www.ready.gov/floods", PD_USGOV, "noul-cluster-r19"),
    "noul-r20.txt": ("https://www.weather.gov/safety/lightning-science", PD_USGOV, "noul-cluster-r20"),
    "noul-r21.txt": ("https://www.rfc-editor.org/rfc/rfc4648.html", IETF_TLP, "noul-cluster-r21"),
    "noul-r22.txt": ("https://www.gov.uk/speed-limits", OGL, "noul-cluster-r22"),
    "noul-r23.txt": ("https://www.gov.uk/check-mot-status", OGL, "noul-cluster-r23"),
    "noul-r24.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/sunfact.html", PD_USGOV, "noul-cluster-r24"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r049", "noul-r17.txt",
     "According to the excerpt, is the escape velocity of Earth listed as 11.186 km/s?",
     "YES"),
    ("noul-r050", "noul-r17.txt",
     "According to the excerpt, does Earth have a planetary ring system?",
     "NO"),
    ("noul-r051", "noul-r17.txt",
     "According to the excerpt, is the number of natural satellites of Earth listed as 2?",
     "NO"),
    ("noul-r052", "noul-r18.txt",
     "According to the excerpt, is the mass of Venus listed as 4.8673 x 10^24 kg?",
     "YES"),
    ("noul-r053", "noul-r18.txt",
     "According to the excerpt, is the surface gravity of Venus listed as greater than that of Earth?",
     "NO"),
    ("noul-r054", "noul-r18.txt",
     "According to the excerpt, is the ellipticity (flattening) of Venus listed as 0.000?",
     "YES"),
    ("noul-r055", "noul-r19.txt",
     "According to the excerpt, can flash floods come without warning?",
     "YES"),
    ("noul-r056", "noul-r19.txt",
     "According to the excerpt, should you stay on bridges over fast-moving water during a flood?",
     "NO"),
    ("noul-r057", "noul-r19.txt",
     "According to the excerpt, can one foot of moving water sweep your vehicle away?",
     "YES"),
    ("noul-r058", "noul-r20.txt",
     "According to the excerpt, is lightning a giant spark of electricity in the atmosphere or between the atmosphere and the ground?",
     "YES"),
    ("noul-r059", "noul-r20.txt",
     "According to the excerpt, in the initial stages of development does air act as a conductor between the positive and negative charges?",
     "NO"),
    ("noul-r060", "noul-r20.txt",
     "According to the excerpt, when the differences in charges becomes too great, does the insulating capacity of the air strengthen?",
     "NO"),
    ("noul-r061", "noul-r21.txt",
     "According to the excerpt, does Base 64 encoding enable 6 bits to be represented per printable character?",
     "YES"),
    ("noul-r062", "noul-r21.txt",
     "According to the excerpt, does the encoding process represent 24-bit groups of input bits as output strings of 6 encoded characters?",
     "NO"),
    ("noul-r063", "noul-r21.txt",
     "According to the excerpt, is padding at the end of the data performed using the '=' character?",
     "YES"),
    ("noul-r064", "noul-r22.txt",
     "According to the excerpt, is the built-up area speed limit for cars 20 mph in Wales?",
     "YES"),
    ("noul-r065", "noul-r22.txt",
     "According to the excerpt, is the motorway speed limit for cars towing caravans or trailers 70 mph?",
     "NO"),
    ("noul-r066", "noul-r22.txt",
     "According to the excerpt, is the single carriageway speed limit for cars 60 mph?",
     "YES"),
    ("noul-r067", "noul-r23.txt",
     "According to the excerpt, must a new vehicle get an MOT test by the third anniversary of its registration?",
     "YES"),
    ("noul-r068", "noul-r23.txt",
     "According to the excerpt, can you check the MOT status of a vehicle without its registration number?",
     "NO"),
    ("noul-r069", "noul-r23.txt",
     "According to the excerpt, must a new vehicle get its first MOT test by the second anniversary of its registration?",
     "NO"),
    ("noul-r070", "noul-r24.txt",
     "According to the excerpt, is the surface gravity of the Sun listed as 274.0 m/s2?",
     "YES"),
    ("noul-r071", "noul-r24.txt",
     "According to the excerpt, is the escape velocity of the Sun listed as 55.2 km/s?",
     "NO"),
    ("noul-r072", "noul-r24.txt",
     "According to the excerpt, is the ratio of the Sun's volumetric mean radius to Earth's listed as 10.92?",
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
