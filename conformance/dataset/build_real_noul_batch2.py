#!/usr/bin/env python3
"""#44 R2 M2 batch 4: real-source noul cases, second batch (24 cases over 8 archived sources).

Same procedure as batch 1 (build_real_noul_batch1.py), recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-29); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batch 1 (check 5's
  source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on numeric thresholds, explicit
  exception clauses, or stated rates in the source.
* NON-SATURATION (R2-D6): questions target edges and qualifier clauses
  ("some elections", "valid reasons to ignore", first-year apprentice
  rule), not facts a model repeats from memory with probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r09..r16 continue the batch-1 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch2.py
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
DATE = "2026-11-29"
LABELER = {
    "procedure": "construction:excerpt-entailment",
    "identity": "agent:glm",
    "date": DATE,
}

EXCERPTS = {
    "noul-r09.txt": """Source: https://www.archives.gov/founding-docs/bill-of-rights-transcript
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
Amendment III:

No Soldier shall, in time of peace be quartered in any house, without the consent of the Owner, nor in time of war, but in a manner to be prescribed by law.

Amendment VI:

In all criminal prosecutions, the accused shall enjoy the right to a speedy and public trial, by an impartial jury of the State and district wherein the crime shall have been committed, which district shall have been previously ascertained by law, and to be informed of the nature and cause of the accusation; to be confronted with the witnesses against him; to have compulsory process for obtaining witnesses in his favor, and to have the Assistance of Counsel for his defence.

Amendment VII:

In Suits at common law, where the value in controversy shall exceed twenty dollars, the right of trial by jury shall be preserved, and no fact tried by a jury, shall be otherwise re-examined in any Court of the United States, than according to the rules of the common law.
""",
    "noul-r10.txt": """Source: https://www.weather.gov/safety/heat-index
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
Heat Index

The Heat Index is a measure of how hot it really feels when relative humidity is factored in with the actual air temperature. To find the Heat Index temperature, look at the Heat Index Chart above or check our Heat Index Calculator. As an example, if the air temperature is 96°F and the relative humidity is 65%, the heat index--how hot it feels--is 121°F. The red area without numbers indicates extreme danger.

Since heat index values were devised for shady, light wind conditions, exposure to full sunshine can increase heat index values by up to 15°F. Also, strong winds, particularly with very hot, dry air, can be extremely hazardous.
""",
    "noul-r11.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/moonfact.html
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
Moon Fact Sheet - Moon/Earth Comparison (bulk parameters, excerpt of table rows):

|                              | Moon    | Earth   | Ratio (Moon/Earth) |
| Mass (10 24 kg)              | 0.07346 | 5.9724  | 0.0123             |
| Surface gravity (m/s 2)      | 1.62    | 9.80    | 0.165              |
| Escape velocity (km/s)       | 2.38    | 11.2    | 0.213              |
| Solar irradiance (W/m 2)     | 1361.0  | 1361.0  | 1.000              |
""",
    "noul-r12.txt": """Source: https://www.gov.uk/national-minimum-wage-rates
Retrieved: 2026-11-29
License: Open Government Licence v3.0 (attribution required)
---
National Minimum Wage and National Living Wage rates

The rates change on 1 April every year. Current rates:

|              | 21 and over | 18 to 20 | Under 18 | Apprentice |
| April 2026   | £12.71      | £10.85   | £8       | £8         |
| April 2027   | £13.21      | £11.27   | £8.31    | £8.31      |

Apprentices

Apprentices are entitled to the apprentice rate if they're either:
- aged under 19
- aged 19 or over and in the first year of their apprenticeship

Example: An apprentice aged 21 in the first year of their apprenticeship is entitled to a minimum hourly rate of £8.
""",
    "noul-r13.txt": """Source: https://www.rfc-editor.org/rfc/rfc2119.html
Retrieved: 2026-11-29
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 2119 - Key words for use in RFCs to Indicate Requirement Levels (March 1997), definitions excerpt:

3. SHOULD - This word, or the adjective "RECOMMENDED", mean that there may exist valid reasons in particular circumstances to ignore a particular item, but the full implications must be understood and carefully weighed before choosing a different course.

4. SHOULD NOT - This phrase, or the phrase "NOT RECOMMENDED" mean that there may exist valid reasons in particular circumstances when the particular behavior is acceptable or even useful, but the full implications should be understood and the case carefully weighed before implementing any behavior described with this label.

5. MAY - This word, or the adjective "OPTIONAL", mean that an item is truly optional. One vendor may choose to include the item because a particular marketplace requires it or because the vendor feels that it enhances the product while another vendor may omit the same item.
""",
    "noul-r14.txt": """Source: https://www.gov.uk/voting-in-the-uk
Retrieved: 2026-11-29
License: Open Government Licence v3.0 (attribution required)
---
Overview

You need to be registered to vote before you can vote in UK elections or referendums.

You need to show photo ID when voting in person in some elections and referendums in England, Scotland and Wales. Check which elections you need photo ID for and which types of ID you can use before you go to vote. There are different rules if you vote in Northern Ireland.

Your eligibility to vote

Your eligibility to vote will depend on:
- your age
- your nationality
- where you live
- whether you're registered to vote

Different elections and referendums in the UK have different rules about who can vote. This means that not everyone can vote in every situation.

Ways of voting

Once registered, you can:
- vote in person at a polling station
- apply to vote by post
- apply to have someone else vote for you (voting by proxy)

You cannot vote online in any elections.
""",
    "noul-r15.txt": """Source: https://www.ready.gov/thunderstorms-lightning
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
Prepare for Thunderstorms & Lightning

Thunderstorms are common and can be dangerous. They can bring intense wind, flash flooding, hail and dangerous lightning.

Stay Safe During Thunderstorms & Lightning

If you are under a thunderstorm warning: When thunder roars, go indoors! Move from outdoors into a building or car with a roof. Pay attention to alerts and warnings. Avoid using electronic devices connected to an electrical outlet. Avoid running water. Turn Around. Don't Drown! Do not drive through flooded roadways. Just six inches of fast-moving water can knock you down, and one foot of moving water can sweep your vehicle away.
""",
    "noul-r16.txt": """Source: https://science.nasa.gov/moon/facts/
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
Moon Facts

If Earth were the size of a nickel, the Moon would be about as big as a coffee bean. The Moon is an average of 238,855 miles (384,400 kilometers) away. That means 30 Earth-sized planets could fit in between Earth and the Moon. The Moon is slowly moving away from Earth, getting about an inch farther away each year.

Orbit and Rotation

The Moon makes a complete orbit around Earth in 27 Earth days and rotates or spins at that same rate, or in that same amount of time.
""",
}

SOURCES = {
    "noul-r09.txt": ("https://www.archives.gov/founding-docs/bill-of-rights-transcript", PD_USGOV, "noul-cluster-r09"),
    "noul-r10.txt": ("https://www.weather.gov/safety/heat-index", PD_USGOV, "noul-cluster-r10"),
    "noul-r11.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/moonfact.html", PD_USGOV, "noul-cluster-r11"),
    "noul-r12.txt": ("https://www.gov.uk/national-minimum-wage-rates", OGL, "noul-cluster-r12"),
    "noul-r13.txt": ("https://www.rfc-editor.org/rfc/rfc2119.html", IETF_TLP, "noul-cluster-r13"),
    "noul-r14.txt": ("https://www.gov.uk/voting-in-the-uk", OGL, "noul-cluster-r14"),
    "noul-r15.txt": ("https://www.ready.gov/thunderstorms-lightning", PD_USGOV, "noul-cluster-r15"),
    "noul-r16.txt": ("https://science.nasa.gov/moon/facts/", PD_USGOV, "noul-cluster-r16"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r025", "noul-r09.txt",
     "According to the excerpt, may a Soldier, in time of peace, be quartered in any house without the consent of the Owner?",
     "NO"),
    ("noul-r026", "noul-r09.txt",
     "According to the excerpt, in a suit at common law where the value in controversy exceeds twenty dollars, is the right of trial by jury preserved?",
     "YES"),
    ("noul-r027", "noul-r09.txt",
     "According to the excerpt, may a fact tried by a jury be otherwise re-examined in any Court of the United States than according to the rules of the common law?",
     "NO"),
    ("noul-r028", "noul-r10.txt",
     "According to the excerpt, if the air temperature is 96°F and the relative humidity is 65%, is the heat index 121°F?",
     "YES"),
    ("noul-r029", "noul-r10.txt",
     "According to the excerpt, can exposure to full sunshine increase heat index values by up to 25°F?",
     "NO"),
    ("noul-r030", "noul-r10.txt",
     "According to the excerpt, were heat index values devised for direct-sun, high-wind conditions?",
     "NO"),
    ("noul-r031", "noul-r11.txt",
     "According to the excerpt, is the escape velocity of the Moon listed as 2.38 km/s?",
     "YES"),
    ("noul-r032", "noul-r11.txt",
     "Does the excerpt list the Moon's surface gravity as greater than 2 m/s2?",
     "NO"),
    ("noul-r033", "noul-r11.txt",
     "According to the excerpt, is the solar irradiance at the Moon listed at the same value as at Earth, with a ratio of 1.000?",
     "YES"),
    ("noul-r034", "noul-r12.txt",
     "According to the excerpt, is the April 2026 minimum wage rate for workers aged 21 and over £12.71 per hour?",
     "YES"),
    ("noul-r035", "noul-r12.txt",
     "According to the excerpt, is an apprentice aged 22 in the first year of their apprenticeship entitled to the apprentice rate?",
     "YES"),
    ("noul-r036", "noul-r12.txt",
     "According to the excerpt, is the April 2027 minimum wage rate for workers aged 18 to 20 £10.85 per hour?",
     "NO"),
    ("noul-r037", "noul-r13.txt",
     "According to the excerpt, does the word 'RECOMMENDED' mean that the item must never be ignored?",
     "NO"),
    ("noul-r038", "noul-r13.txt",
     "According to the excerpt, does the word 'MAY', or the adjective 'OPTIONAL', mean that an item is truly optional?",
     "YES"),
    ("noul-r039", "noul-r13.txt",
     "According to the excerpt, does 'MAY' mean that an item is mandatory?",
     "NO"),
    ("noul-r040", "noul-r14.txt",
     "According to the excerpt, can you vote online in any UK elections?",
     "NO"),
    ("noul-r041", "noul-r14.txt",
     "Does the excerpt state that you need to be registered to vote before you can vote in UK elections or referendums?",
     "YES"),
    ("noul-r042", "noul-r14.txt",
     "According to the excerpt, is photo ID required when voting in person in every election in England, Scotland and Wales?",
     "NO"),
    ("noul-r043", "noul-r15.txt",
     "According to the excerpt, can just six inches of fast-moving water knock you down?",
     "YES"),
    ("noul-r044", "noul-r15.txt",
     "According to the excerpt, during a thunderstorm warning should you avoid running water?",
     "YES"),
    ("noul-r045", "noul-r15.txt",
     "According to the excerpt, during a thunderstorm warning should you use electronic devices connected to an electrical outlet?",
     "NO"),
    ("noul-r046", "noul-r16.txt",
     "According to the excerpt, is the Moon an average of 384,400 kilometers away from Earth?",
     "YES"),
    ("noul-r047", "noul-r16.txt",
     "According to the excerpt, does the Moon get about a foot farther away from Earth each year?",
     "NO"),
    ("noul-r048", "noul-r16.txt",
     "According to the excerpt, does the Moon make a complete orbit around Earth in 27 Earth days?",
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
