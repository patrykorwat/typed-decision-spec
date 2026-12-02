#!/usr/bin/env python3
"""#44 R2 M2 batch 28: real-source noul cases, eleventh batch (24 cases over 8 archived sources).

Same procedure as batches 1-27 (build_real_noul_batch1.py .. _batch27.py),
recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1-27 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on protocol codes/command
  semantics, planetary fact-sheet table cells, safety thresholds, and
  explicit definitional sentences in the source.
* NON-SATURATION (R2-D6): questions target code assignments and
  qualifier clauses (a codes-2-and-3 gateway-vs-host swap, a STOR-vs-RETR
  direction swap, a PASS-must-immediately-follow-USER qualifier, a
  MAIL-vs-RCPT sender-identification swap, a 404-vs-410 permanence-
  preference swap, an East-vs-Gulf-coast vulnerability clause, digit-
  transposed $150-vs-$510 billion illness costs, an improved-vs-worsened
  Clean Air Act swap, a zero-rate-vs-reduced-rate applicability swap, a
  £10-England-vs-£20-Scotland vs free-in-Wales cost matrix, a Wales-free-
  badge swap, a 3-year badge duration clause) — anchored on protocol
  codes, status-code definitions, hurricane fatality statistics, VAT
  rate bands, and badge cost/duration clauses, not facts a model repeats
  from memory with probability ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r81..r88 continue the batch-1..27 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch28.py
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
    "noul-r81.txt": """Source: https://www.rfc-editor.org/rfc/rfc792.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 792 - INTERNET CONTROL MESSAGE PROTOCOL (September 1981), excerpt:

Codes 0, 1, 4, and 5 may be received from a gateway. Codes 2 and 3 may be received from a host. [Page 5] September 1981 RFC 792 Time Exceeded Message 0 1 2 3 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+ | Type | Code | Checksum | +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+ | unused | +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+ | Internet Header + 64 bits of Original Data Datagram | +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+ IP Fields: Destination Address The source network and address from the original datagram's data. ICMP Fields: Type 11 Code 0 = time to live exceeded in transit; 1 = fragment reassembly time exceeded.
""",
    "noul-r82.txt": """Source: https://www.rfc-editor.org/rfc/rfc959.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 959 - FILE TRANSFER PROTOCOL (FTP) (October 1985), excerpt:

RETRIEVE (RETR) This command causes the server-DTP to transfer a copy of the file, specified in the pathname, to the server- or user-DTP at the other end of the data connection. The status and contents of the file at the server site shall be unaffected. STORE (STOR) This command causes the server-DTP to accept the data transferred via the data connection and to store the data as a file at the server site. If the file specified in the pathname exists at the server site, then its contents shall be replaced by the data being transferred. A new file is created at the server site if the file specified in the pathname does not already exist.

PASSWORD (PASS) The argument field is a Telnet string specifying the user's password. This command must be immediately preceded by the user name command, and, for some sites, completes the user's identification for access control.
""",
    "noul-r83.txt": """Source: https://www.rfc-editor.org/rfc/rfc5321.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 5321 - Simple Mail Transfer Protocol (October 2008), excerpt:

4.5.4.2. Receiving Strategy The SMTP server SHOULD attempt to keep a pending listen on the SMTP port (specified by IANA as port 25) at all times. This requires the support of multiple incoming TCP connections for SMTP. Some limit MAY be imposed, but servers that cannot handle more than one SMTP transaction at a time are not in conformance with the intent of this specification.

3.3. Mail Transactions There are three steps to SMTP mail transactions. The transaction starts with a MAIL command that gives the sender identification. (In general, the MAIL command may be sent only when no mail transaction is in progress.) A series of one or more RCPT commands follows, giving the receiver information. Then, a DATA command initiates transfer of the mail data and is terminated by the "end of mail" data indicator, which also confirms the transaction.
""",
    "noul-r84.txt": """Source: https://www.rfc-editor.org/rfc/rfc9110.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 9110 - HTTP Semantics (June 2022), excerpt:

The 404 (Not Found) status code indicates that the origin server did not find a current representation for the target resource or is not willing to disclose that one exists. A 404 status code does not indicate whether this lack of representation is temporary or permanent; the 410 (Gone) status code is preferred over 404 if the origin server knows, presumably through some configurable means, that the condition is likely to be permanent.

The 410 (Gone) status code indicates that access to the target resource is no longer available at the origin server and that this condition is likely to be permanent. If the origin server does not know, or has no facility to determine, whether or not the condition is permanent, the status code 404 (Not Found) ought to be used instead.
""",
    "noul-r85.txt": """Source: https://www.nhc.noaa.gov/surge/
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Introduction to Storm Surge (NOAA National Hurricane Center), excerpt:

Storm surge from tropical cyclones poses a significant threat to life and property along the coast and is currently the leading cause of fatalities from hurricanes. All locations along the U.S. East and Gulf coasts are vulnerable to storm surges. Storm surge can even travel up rivers and canals, reaching well inland from the coastline.
""",
    "noul-r86.txt": """Source: https://www.weather.gov/safety/airquality
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Why Air Quality Is Important (NWS), excerpt:

The National Oceanic and Atmospheric Administration (NOAA), in partnership with the Environmental Protection Agency (EPA), issues daily air quality forecast guidance as part of a national Air Quality Forecasting Capability. Air quality has improved significantly since the passage of the Clean Air Act in 1970; however, there are still many areas of the country where the public is exposed to unhealthy levels of air pollutants and sensitive ecosystems are damaged by air pollution. Poor air quality is responsible for an estimated more than 100,000 premature deaths in the United States each year. Costs from air pollution-related illness are estimated at $150 billion per year.
""",
    "noul-r87.txt": """Source: https://www.gov.uk/vat-rates
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
VAT rates (GOV.UK), excerpt:

The standard VAT rate is 20%. VAT rates for goods and services % of VAT What the rate applies to Standard rate 20% Most goods and services Reduced rate 5% Some goods and services, for example, children’s car seats and home energy Zero rate 0% Zero-rated goods and services, for example, most food and children’s clothes The standard rate of VAT increased to 20% on 4 January 2011 (from 17.5%).
""",
    "noul-r88.txt": """Source: https://www.gov.uk/apply-blue-badge
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Apply for or renew a Blue Badge (GOV.UK), excerpt:

You can apply for yourself, someone else or an organisation. There’s a different way to apply if you’re in Northern Ireland. A Blue Badge costs up to £10 in England and £20 in Scotland. It’s free in Wales. They usually last up to 3 years. You must reapply for a Blue Badge before your current one expires.
""",
}

SOURCES = {
    "noul-r81.txt": ("https://www.rfc-editor.org/rfc/rfc792.html", IETF_TLP, "noul-cluster-r81"),
    "noul-r82.txt": ("https://www.rfc-editor.org/rfc/rfc959.html", IETF_TLP, "noul-cluster-r82"),
    "noul-r83.txt": ("https://www.rfc-editor.org/rfc/rfc5321.html", IETF_TLP, "noul-cluster-r83"),
    "noul-r84.txt": ("https://www.rfc-editor.org/rfc/rfc9110.html", IETF_TLP, "noul-cluster-r84"),
    "noul-r85.txt": ("https://www.nhc.noaa.gov/surge/", PD_USGOV, "noul-cluster-r85"),
    "noul-r86.txt": ("https://www.weather.gov/safety/airquality", PD_USGOV, "noul-cluster-r86"),
    "noul-r87.txt": ("https://www.gov.uk/vat-rates", OGL, "noul-cluster-r87"),
    "noul-r88.txt": ("https://www.gov.uk/apply-blue-badge", OGL, "noul-cluster-r88"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r241", "noul-r81.txt",
     "According to the excerpt, is 'time to live exceeded in transit' assigned time exceeded code 0?",
     "YES"),
    ("noul-r242", "noul-r81.txt",
     "According to the excerpt, is 'fragment reassembly time exceeded' assigned time exceeded code 0?",
     "NO"),
    ("noul-r243", "noul-r81.txt",
     "According to the excerpt, may destination unreachable codes 2 and 3 be received from a gateway?",
     "NO"),
    ("noul-r244", "noul-r82.txt",
     "According to the excerpt, does the RETR command leave the status and contents of the file at the server site unaffected?",
     "YES"),
    ("noul-r245", "noul-r82.txt",
     "According to the excerpt, does the STOR command cause the server-DTP to transfer a copy of the file to the other end of the data connection?",
     "NO"),
    ("noul-r246", "noul-r82.txt",
     "According to the excerpt, may the PASS command be issued without being immediately preceded by the user name command?",
     "NO"),
    ("noul-r247", "noul-r83.txt",
     "According to the excerpt, is the SMTP port specified by IANA as port 25?",
     "YES"),
    ("noul-r248", "noul-r83.txt",
     "According to the excerpt, does the RCPT command give the sender identification to start the mail transaction?",
     "NO"),
    ("noul-r249", "noul-r83.txt",
     "According to the excerpt, does a series of one or more RCPT commands follow the MAIL command?",
     "YES"),
    ("noul-r250", "noul-r84.txt",
     "According to the excerpt, does the 404 (Not Found) status code indicate that the origin server did not find a current representation for the target resource or is not willing to disclose that one exists?",
     "YES"),
    ("noul-r251", "noul-r84.txt",
     "According to the excerpt, is the 404 (Not Found) status code preferred over 410 (Gone) if the origin server knows the condition is likely to be permanent?",
     "NO"),
    ("noul-r252", "noul-r84.txt",
     "According to the excerpt, does the 404 status code indicate whether the lack of representation is temporary or permanent?",
     "NO"),
    ("noul-r253", "noul-r85.txt",
     "According to the excerpt, is storm surge currently the leading cause of fatalities from hurricanes?",
     "YES"),
    ("noul-r254", "noul-r85.txt",
     "According to the excerpt, are only locations along the U.S. Gulf coast vulnerable to storm surges?",
     "NO"),
    ("noul-r255", "noul-r85.txt",
     "According to the excerpt, can storm surge travel up rivers and canals, reaching well inland from the coastline?",
     "YES"),
    ("noul-r256", "noul-r86.txt",
     "According to the excerpt, is poor air quality responsible for an estimated more than 100,000 premature deaths in the United States each year?",
     "YES"),
    ("noul-r257", "noul-r86.txt",
     "According to the excerpt, are costs from air pollution-related illness estimated at $510 billion per year?",
     "NO"),
    ("noul-r258", "noul-r86.txt",
     "According to the excerpt, has air quality worsened significantly since the passage of the Clean Air Act in 1970?",
     "NO"),
    ("noul-r259", "noul-r87.txt",
     "According to the excerpt, is the standard VAT rate 20%?",
     "YES"),
    ("noul-r260", "noul-r87.txt",
     "According to the excerpt, do children's clothes fall under the reduced VAT rate of 5%?",
     "NO"),
    ("noul-r261", "noul-r87.txt",
     "According to the excerpt, did the standard rate of VAT increase to 20% on 4 January 2011?",
     "YES"),
    ("noul-r262", "noul-r88.txt",
     "According to the excerpt, does a Blue Badge cost up to £10 in England?",
     "YES"),
    ("noul-r263", "noul-r88.txt",
     "According to the excerpt, is a Blue Badge free in Scotland?",
     "NO"),
    ("noul-r264", "noul-r88.txt",
     "According to the excerpt, do Blue Badges usually last up to 3 years?",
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
