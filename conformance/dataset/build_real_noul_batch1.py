#!/usr/bin/env python3
"""#44 R2 M2 batch 1: real-source noul cases (24 cases over 8 archived sources).

Design decisions (recorded BEFORE implementation):

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source; the excerpt file carries the source
  URL, retrieval date, and license line above a `---` separator, then the
  verbatim text. The excerpt file bytes are the datum (sha256 in the case
  file and in the manifest's source_archive_hashes).
* OPEN-BOOK QUESTIONS (R2-D1b): each question is answerable from the
  excerpt alone; wording is UNAMBIGUOUS (R2-D6 excludes ambiguous
  phrasings) and anchored on a boundary date / numeric threshold /
  explicit exception clause stated verbatim in the source.
* NON-SATURATION (R2-D6): questions target the edges of the stated
  thresholds and exception clauses, not facts a model repeats from
  memory with probability ~1.0.
* LABELER HONESTY: gold labels are constructed during authoring by the
  authoring agent; the per-case labeler identity is `agent:glm`, and the
  manifest's authorship block already discloses the glm authoring family
  as disclosed_not_independent=true (R2-D2 labeler independence;
  construction:excerpt-entailment procedure). Human review happens at
  the M3 freeze per the R2-D5 SLA.
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, under the
  R2-D4 max of 5); source_ref -> cluster is many-to-one per type
  (check 5).
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and the case files are written with the assigned split.
* BALANCE: the batch carries exactly 12 YES / 12 NO (check 7 runs the
  per-split YES share over seed + real cases; verified post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch1.py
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
DATE = "2026-11-29"
LABELER = {
    "procedure": "construction:excerpt-entailment",
    "identity": "agent:glm",
    "date": DATE,
}

EXCERPTS = {
    "noul-r01.txt": """Source: https://www.archives.gov/founding-docs/constitution-transcript
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
No Person shall be a Representative who shall not have attained to the Age of twenty five Years, and been seven Years a Citizen of the United States, and who shall not, when elected, be an Inhabitant of that State in which he shall be chosen.

Representatives and direct Taxes shall be apportioned among the several States which may be included within this Union, according to their respective Numbers [...]. The actual Enumeration shall be made within three Years after the first Meeting of the Congress of the United States, and within every subsequent Term of ten Years, in such Manner as they shall by Law direct. The Number of Representatives shall not exceed one for every thirty Thousand, but each State shall have at Least one Representative; [...]
""",
    "noul-r02.txt": """Source: https://nssdc.gsfc.nasa.gov/planetary/factsheet/marsfact.html
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
Mars Fact Sheet - Mars/Earth Comparison (bulk parameters, excerpt of table rows):

|                              | Mars    | Earth   | Ratio (Mars/Earth) |
| Mass (10 24 kg)              | 0.64169 | 5.9722  | 0.107              |
| Surface gravity (mean) (m/s 2)| 3.73   | 9.82    | 0.380              |
| Escape velocity (km/s)       | 5.03    | 11.19   | 0.450              |
| Number of natural satellites | 2       | 1       |                    |
| Sidereal rotation period (hrs)| 24.6229| 23.9345 | 1.029              |
""",
    "noul-r03.txt": """Source: https://www.nhc.noaa.gov/aboutsshws.php
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
The Saffir-Simpson Hurricane Wind Scale is a 1 to 5 rating based only on a hurricane's maximum sustained wind speed. [...] While all hurricanes produce life-threatening winds, hurricanes rated Category 3 and higher are known as major hurricanes*. [...]

| Category | Sustained Winds | Types of Damage Due to Hurricane Winds |
| 2 | 96-110 mph 83-95 kt 154-177 km/h | Extremely dangerous winds will cause extensive damage: [...] |
| 5 (major) | 157 mph or higher 137 kt or higher 252 km/h or higher | Catastrophic damage will occur: [...] |
""",
    "noul-r04.txt": """Source: https://www.gov.uk/income-tax-rates
Retrieved: 2026-11-29
License: Open Government Licence v3.0 (attribution required)
---
Your tax-free Personal Allowance

The standard Personal Allowance is £12,570, which is the amount of income you do not have to pay tax on.

If you earn more than £100,000

Your personal allowance goes down by £1 for every £2 that your adjusted net income is above £100,000. This means your allowance is zero if your income is £125,140 or above.

Income Tax rates and bands
| Band              | Taxable income      | Tax rate |
| Personal Allowance| Up to £12,570       | 0%       |
| Basic rate        | £12,571 to £50,270  | 20%      |
| Higher rate       | £50,271 to £125,140 | 40%      |
| Additional rate   | over £125,140       | 45%      |
""",
    "noul-r05.txt": """Source: https://www.archives.gov/founding-docs/amendments-11-27
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
AMENDMENT XXII (ratified February 27, 1951), Section 1:

No person shall be elected to the office of the President more than twice, and no person who has held the office of President, or acted as President, for more than two years of a term to which some other person was elected President shall be elected to the office of the President more than once. [...]

AMENDMENT XXVI (ratified July 1, 1971), Section 1:

The right of citizens of the United States, who are eighteen years of age or older, to vote shall not be denied or abridged by the United States or by any State on account of age.

AMENDMENT XXVII (ratified May 7, 1992):

No law, varying the compensation for the services of the Senators and Representatives, shall take effect, until an election of Representatives shall have intervened.
""",
    "noul-r06.txt": """Source: https://www.rfc-editor.org/rfc/rfc3339.html
Retrieved: 2026-11-29
License: IETF Trust Legal Provisions (unlimited distribution; copyright notice preserved)
---
RFC 3339 - Date and Time on the Internet: Timestamps, Appendix C. Leap Years

   Here is a sample C subroutine to calculate if a year is a leap year:

   /* This returns non-zero if year is a leap year.  Must use 4 digit
      year.
    */
   int leap_year(int year)
   {
       return (year % 4 == 0 && (year % 100 != 0 || year % 400 == 0));
   }
""",
    "noul-r07.txt": """Source: https://www.weather.gov/safety/cold-wind-chill-chart
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
The wind chill temperature is how cold people and animals feel when outside. [...] If the temperature is 0°F and the wind is blowing at 15 mph, the wind chill is -19°F. At this wind chill temperature, exposed skin can freeze in 30 minutes.

Note: The Wind Chill Temperature is defined only for temperatures at or below 50°F and wind speeds above 3 mph.

### +Does wind chill apply only to people and animals?

- Yes, wind chill applies only to people and animals. The only effect wind chill has on inanimate objects, such as car radiators and water pipes, is to cool the object more quickly to the current air temperature. The inanimate object will NOT cool below the actual air temperature. [...]
""",
    "noul-r08.txt": """Source: https://www.nist.gov/pml/owm/metric-si/si-units
Retrieved: 2026-11-29
License: Public domain (U.S. Government work)
---
The SI rests on a foundation of seven (7) defining constants: the cesium hyperfine splitting frequency, the speed of light in vacuum, the Planck constant, the elementary charge (i.e. the charge on a proton), the Boltzmann constant, the Avogadro constant, and the luminous efficacy of a specified monochromatic source.

The SI is made up of 7 base units that define the 22 derived units with special names and symbols [...]

Twenty-four prefixes ranging from 10^30 to 10^-30, are currently recognized for use.
""",
}

SOURCES = {
    "noul-r01.txt": ("https://www.archives.gov/founding-docs/constitution-transcript", PD_USGOV, "noul-cluster-r01"),
    "noul-r02.txt": ("https://nssdc.gsfc.nasa.gov/planetary/factsheet/marsfact.html", PD_USGOV, "noul-cluster-r02"),
    "noul-r03.txt": ("https://www.nhc.noaa.gov/aboutsshws.php", PD_USGOV, "noul-cluster-r03"),
    "noul-r04.txt": ("https://www.gov.uk/income-tax-rates", "Open Government Licence v3.0 (attribution required)", "noul-cluster-r04"),
    "noul-r05.txt": ("https://www.archives.gov/founding-docs/amendments-11-27", PD_USGOV, "noul-cluster-r05"),
    "noul-r06.txt": ("https://www.rfc-editor.org/rfc/rfc3339.html", "IETF Trust Legal Provisions (unlimited distribution)", "noul-cluster-r06"),
    "noul-r07.txt": ("https://www.weather.gov/safety/cold-wind-chill-chart", PD_USGOV, "noul-cluster-r07"),
    "noul-r08.txt": ("https://www.nist.gov/pml/owm/metric-si/si-units", PD_USGOV, "noul-cluster-r08"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r001", "noul-r01.txt",
     "According to the excerpt, may a person who is twenty-four years old serve as a Representative?",
     "NO"),
    ("noul-r002", "noul-r01.txt",
     "Does the excerpt require a Representative to have been a Citizen of the United States for seven Years?",
     "YES"),
    ("noul-r003", "noul-r01.txt",
     "According to the excerpt, may the Number of Representatives exceed one for every thirty Thousand?",
     "NO"),
    ("noul-r004", "noul-r02.txt",
     "Does the excerpt list the mean surface gravity of Mars as greater than 4 m/s2?",
     "NO"),
    ("noul-r005", "noul-r02.txt",
     "Does the excerpt state that Mars has exactly two natural satellites?",
     "YES"),
    ("noul-r006", "noul-r02.txt",
     "Is the escape velocity of Mars listed as at least 5 km/s?",
     "YES"),
    ("noul-r007", "noul-r03.txt",
     "According to the excerpt, does a hurricane with sustained winds of 100 mph fall within Category 2?",
     "YES"),
    ("noul-r008", "noul-r03.txt",
     "According to the excerpt, is a hurricane rated Category 2 classified as a major hurricane?",
     "NO"),
    ("noul-r009", "noul-r03.txt",
     "According to the excerpt, are sustained winds of 157 mph sufficient for a Category 5 rating?",
     "YES"),
    ("noul-r010", "noul-r04.txt",
     "Is the standard Personal Allowance stated as £12,000?",
     "NO"),
    ("noul-r011", "noul-r04.txt",
     "According to the excerpt, does a person whose income is £130,000 receive a Personal Allowance?",
     "NO"),
    ("noul-r012", "noul-r04.txt",
     "According to the excerpt, is taxable income of £60,000 taxed at 40% under the Higher rate band?",
     "YES"),
    ("noul-r013", "noul-r05.txt",
     "According to the excerpt, may a person who has held the office of President for more than two years of a term to which some other person was elected President be elected to the office of the President more than once?",
     "NO"),
    ("noul-r014", "noul-r05.txt",
     "Does the excerpt protect the right of citizens of the United States who are nineteen years of age to vote?",
     "YES"),
    ("noul-r015", "noul-r05.txt",
     "According to the excerpt, may a law varying the compensation of Senators and Representatives take effect before an election of Representatives shall have intervened?",
     "NO"),
    ("noul-r016", "noul-r06.txt",
     "According to the leap-year rule in the excerpt, is the year 2000 a leap year?",
     "YES"),
    ("noul-r017", "noul-r06.txt",
     "According to the leap-year rule in the excerpt, is the year 1900 a leap year?",
     "NO"),
    ("noul-r018", "noul-r06.txt",
     "Does the excerpt's leap-year subroutine require a 4 digit year?",
     "YES"),
    ("noul-r019", "noul-r07.txt",
     "According to the excerpt, is the Wind Chill Temperature defined for a wind speed of 2 mph?",
     "NO"),
    ("noul-r020", "noul-r07.txt",
     "Does the excerpt state that at a wind chill of -19°F exposed skin can freeze in 30 minutes?",
     "YES"),
    ("noul-r021", "noul-r07.txt",
     "According to the excerpt, can a car radiator cool below the actual air temperature because of wind chill?",
     "NO"),
    ("noul-r022", "noul-r08.txt",
     "Does the excerpt state that the SI rests on a foundation of seven defining constants?",
     "YES"),
    ("noul-r023", "noul-r08.txt",
     "Does the excerpt state that the SI has more base units than derived units with special names?",
     "NO"),
    ("noul-r024", "noul-r08.txt",
     "According to the excerpt, does the SI recognize prefixes for magnitudes greater than 10^24?",
     "YES"),
]


def main() -> int:
    if len(QUESTIONS) != 24:
        raise SystemExit("batch size drift")
    yes = sum(1 for _, _, _, g in QUESTIONS if g == "YES")
    if yes != 12:
        raise SystemExit(f"batch balance drift: {yes} YES / {24 - yes} NO")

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
    #     re-cut moves seed clusters too (mechanical, visible diff).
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
