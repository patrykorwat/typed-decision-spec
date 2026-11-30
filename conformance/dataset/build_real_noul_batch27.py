#!/usr/bin/env python3
"""#44 R2 M2 batch 27: real-source noul cases, tenth batch (24 cases over 8 archived sources).

Same procedure as batches 1-26 (build_real_noul_batch1.py .. _batch26.py),
recorded decisions:

* REAL SOURCES ONLY (R2-D5 M2): every excerpt is a VERBATIM byte-bounded
  quote from a fetched public source (fetched live 2026-11-30); the excerpt
  file carries the source URL, retrieval date, and license line above a
  `---` separator, then the verbatim text. The excerpt file bytes are the
  datum (sha256 in the case file and in the manifest's
  source_archive_hashes). All 8 URLs are DISTINCT from batches 1-26 and
  from each other (check 5's source_ref -> cluster many-to-one).
* OPEN-BOOK QUESTIONS (R2-D1b): answerable from the excerpt alone;
  UNAMBIGUOUS wording (R2-D6); anchored on numeric thresholds, protocol
  ports/states, benefit rates, or explicit definitional sentences in the
  source.
* NON-SATURATION (R2-D6): questions target threshold and qualifier clauses
  (a 90-vs-180-second route timeout, a 'DHCP client'-vs-'DHCP server'
  UDP-port swap, an xid-mismatch accept-vs-discard swap, an UPDATE-vs-
  AUTHORIZATION state swap, digit-transposed £67.70/£104.60-vs-£76.70/
  £114.60 rates, a related-to-the-person-qualifier, a July-vs-June season
  start, a cyclone-vs-typhoon naming swap, a stay-at-the-dock-vs-go-out-
  to-sea swap), not facts a model repeats from memory with probability
  ~1.0.
* LABELER HONESTY: construction labeling by the authoring agent;
  per-case identity `agent:glm` with `construction:excerpt-entailment`
  (disclosed_not_independent in the manifest; human review at the M3
  freeze per the R2-D5 SLA).
* CLUSTERS: one source = one cluster (<= 3 cases per cluster, R2-D4 max
  of 5); clusters noul-cluster-r73..r80 continue the batch-1..26 series.
* SPLIT ASSIGNMENT stays with the seeded mapping generator (R2-D4): the
  recorded seed is preserved; the table is REGENERATED for the grown
  cluster list and ALL case files (seed + real) are re-synced to the cut.
* BALANCE: exactly 12 YES / 12 NO in the batch (check 7 band verified
  post-mapping).

Run:  python3 conformance/dataset/build_real_noul_batch27.py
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
    "noul-r73.txt": """Source: https://www.rfc-editor.org/rfc/rfc826.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 826 - An Ethernet Address Resolution Protocol (November 1982), excerpt:

This protocol was originally designed for the DEC/Intel/Xerox 10Mbit Ethernet. It has been generalized to allow it to be used for other types of networks. Much of the discussion will be directed toward the 10Mbit Ethernet. Generalizations, where applicable, will follow the Ethernet-specific discussion. DOD Internet Protocol will be referred to as Internet. Numbers here are in the Ethernet standard, which is high byte first. This is the opposite of the byte addressing of machines such as PDP-11s and VAXes.

The implementation of protocol P on a sending host S decides, through protocol P's routing mechanism, that it wants to transmit to a target host T located some place on a connected piece of 10Mbit Ethernet cable. To actually transmit the Ethernet packet a 48.bit Ethernet address must be generated.
""",
    "noul-r74.txt": """Source: https://www.rfc-editor.org/rfc/rfc1058.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 1058 - Routing Information Protocol (June 1988), excerpt:

RIP is a UDP-based protocol. Each host that uses RIP has a routing process that sends and receives datagrams on UDP port number 520. All communications directed at another host's RIP processor are sent to port 520. All routing update messages are sent from port 520.

Suppose the current route for network N uses gateway G. If we don't hear from G for 180 seconds, we can assume that either the gateway has crashed or the network connecting us to it has become unusable. Thus, we mark the route as invalid. When we hear from another neighbor that has a valid route to N, the valid route will replace the invalid one.

Gateways one hop away from the original neighbors would end up with metrics of at least 17; gateways two hops away would end up with at least 18, etc. As these metrics are larger than the maximum metric value, they are all set to 16.
""",
    "noul-r75.txt": """Source: https://www.rfc-editor.org/rfc/rfc2131.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 2131 - Dynamic Host Configuration Protocol (March 1997), excerpt:

1. The client broadcasts a DHCPDISCOVER message on its local physical subnet. The DHCPDISCOVER message MAY include options that suggest values for the network address and lease duration. BOOTP relay agents may pass the message on to DHCP servers not on the same physical subnet.

The client then broadcasts the DHCPDISCOVER on the local hardware broadcast address to the 0xffffffff IP broadcast address and 'DHCP server' UDP port. If the 'xid' of an arriving DHCPOFFER message does not match the 'xid' of the most recent DHCPDISCOVER message, the DHCPOFFER message must be silently discarded. Any arriving DHCPACK messages must be silently discarded.
""",
    "noul-r76.txt": """Source: https://www.rfc-editor.org/rfc/rfc1939.html
Retrieved: 2026-11-30
License: IETF Trust Legal Provisions (unlimited distribution)
---
RFC 1939 - Post Office Protocol - Version 3 (May 1996), excerpt:

Initially, the server host starts the POP3 service by listening on TCP port 110. When a client host wishes to make use of the service, it establishes a TCP connection with the server host. When the connection is established, the POP3 server sends a greeting.

Once the TCP connection has been opened and the POP3 server has sent the greeting, the session enters the AUTHORIZATION state. In this state, the client must identify itself to the POP3 server. Once the client has successfully done this, the server acquires resources associated with the client's maildrop, and the session enters the TRANSACTION state.

When the client has issued the QUIT command, the session enters the UPDATE state. In this state, the POP3 server releases any resources acquired during the TRANSACTION state and says goodbye. The TCP connection is then closed.
""",
    "noul-r77.txt": """Source: https://www.gov.uk/attendance-allowance
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Attendance Allowance: Attendance Allowance helps with extra costs if you have a disability or health condition severe enough that you need someone to help look after you. It’s paid at 2 different rates and how much you get depends on the level of care that you need because of your disability or health condition. You could get £76.70 or £114.60 a week to help with personal support if both of the following apply: you have a physical disability, a mental disability, or a health condition you’re State Pension age or older It does not cover mobility needs.
""",
    "noul-r78.txt": """Source: https://www.gov.uk/carers-allowance
Retrieved: 2026-11-30
License: Open Government Licence v3.0 (attribution required)
---
Carer’s Allowance: How it works: You could get £86.45 a week if you care for someone at least 35 hours a week and they get certain benefits. You do not have to be related to, or live with, the person you care for. You do not get paid extra if you care for more than one person. If someone else also cares for the same person as you, only one of you can claim Carer’s Allowance. Your eligibility: All of the following must apply: you’re 16 or over you spend at least 35 hours a week caring for someone you’re not in full-time education you’re not studying for 21 hours a week or more
""",
    "noul-r79.txt": """Source: https://www.ready.gov/hurricanes
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Hurricanes: Hurricanes are dangerous and can cause major damage from storm surges, wind damage, rip currents and flooding. They can happen along any U.S. coast or in any territory in the Atlantic or Pacific oceans. Historically, storm surge is the leading cause of hurricane-related deaths in the United States. In parts of the western North Pacific, hurricanes are called typhoons. Eastern Pacific Hurricane Season: May 15-November 30. Atlantic Hurricane Season: June 1-November 30. Central Pacific Typhoon Season: June 1-November 30.
""",
    "noul-r80.txt": """Source: https://www.ready.gov/tsunamis
Retrieved: 2026-11-30
License: Public domain (U.S. Government work)
---
Tsunamis: A tsunami can kill or injure people and damage or destroy buildings and infrastructure as waves come in and go out. Tsunamis can: Travel 20-30 miles per hour with waves 10-100 feet high. Cause flooding and disrupt transportation, power, communications and the water supply. Happen anywhere along U.S. coasts. Coasts that border the Pacific Ocean or Caribbean have the greatest risk. IF YOU ARE UNDER A TSUNAMI WARNING: If caused by an earthquake, Drop, Cover, then Hold On to protect yourself from the earthquake first. Get to high ground as far inland as possible Evacuate: DO NOT wait! Leave as soon as you see any natural signs of a tsunami or receive an official tsunami warning. If you are in a boat, go out to sea.
""",
}

SOURCES = {
    "noul-r73.txt": ("https://www.rfc-editor.org/rfc/rfc826.html", IETF_TLP, "noul-cluster-r73"),
    "noul-r74.txt": ("https://www.rfc-editor.org/rfc/rfc1058.html", IETF_TLP, "noul-cluster-r74"),
    "noul-r75.txt": ("https://www.rfc-editor.org/rfc/rfc2131.html", IETF_TLP, "noul-cluster-r75"),
    "noul-r76.txt": ("https://www.rfc-editor.org/rfc/rfc1939.html", IETF_TLP, "noul-cluster-r76"),
    "noul-r77.txt": ("https://www.gov.uk/attendance-allowance", OGL, "noul-cluster-r77"),
    "noul-r78.txt": ("https://www.gov.uk/carers-allowance", OGL, "noul-cluster-r78"),
    "noul-r79.txt": ("https://www.ready.gov/hurricanes", PD_USGOV, "noul-cluster-r79"),
    "noul-r80.txt": ("https://www.ready.gov/tsunamis", PD_USGOV, "noul-cluster-r80"),
}

# (case_id, excerpt_file, question, gold) — 3 per cluster, 12 YES / 12 NO.
QUESTIONS = [
    ("noul-r217", "noul-r73.txt",
     "According to the excerpt, must a 48.bit Ethernet address be generated to actually transmit the Ethernet packet?",
     "YES"),
    ("noul-r218", "noul-r73.txt",
     "According to the excerpt, is the protocol usable only for the DEC/Intel/Xerox 10Mbit Ethernet and not for other types of networks?",
     "NO"),
    ("noul-r219", "noul-r73.txt",
     "According to the excerpt, are numbers in the Ethernet standard given high byte first?",
     "YES"),
    ("noul-r220", "noul-r74.txt",
     "According to the excerpt, does each host that uses RIP send and receive datagrams on UDP port number 520?",
     "YES"),
    ("noul-r221", "noul-r74.txt",
     "According to the excerpt, does RIP mark a route as invalid if you don't hear from the gateway for 90 seconds?",
     "NO"),
    ("noul-r222", "noul-r74.txt",
     "According to the excerpt, are metrics larger than the maximum metric value all set to 16?",
     "YES"),
    ("noul-r223", "noul-r75.txt",
     "According to the excerpt, may BOOTP relay agents pass the DHCPDISCOVER message on to DHCP servers not on the same physical subnet?",
     "YES"),
    ("noul-r224", "noul-r75.txt",
     "According to the excerpt, is an arriving DHCPOFFER whose 'xid' does not match the 'xid' of the most recent DHCPDISCOVER accepted by the client?",
     "NO"),
    ("noul-r225", "noul-r75.txt",
     "According to the excerpt, does the client broadcast the DHCPDISCOVER on the local hardware broadcast address to the 'DHCP client' UDP port?",
     "NO"),
    ("noul-r226", "noul-r76.txt",
     "According to the excerpt, does the POP3 server start the service by listening on TCP port 110?",
     "YES"),
    ("noul-r227", "noul-r76.txt",
     "According to the excerpt, does a POP3 session enter the UPDATE state when the TCP connection has been opened?",
     "NO"),
    ("noul-r228", "noul-r76.txt",
     "According to the excerpt, does a POP3 session enter the TRANSACTION state once the client has successfully identified itself?",
     "YES"),
    ("noul-r229", "noul-r77.txt",
     "According to the excerpt, does Attendance Allowance help with extra costs if you have a disability or health condition severe enough that you need someone to help look after you?",
     "YES"),
    ("noul-r230", "noul-r77.txt",
     "According to the excerpt, could you get £67.70 or £104.60 a week to help with personal support?",
     "NO"),
    ("noul-r231", "noul-r77.txt",
     "According to the excerpt, does Attendance Allowance cover mobility needs?",
     "NO"),
    ("noul-r232", "noul-r78.txt",
     "According to the excerpt, could you get £86.45 a week if you care for someone at least 35 hours a week and they get certain benefits?",
     "YES"),
    ("noul-r233", "noul-r78.txt",
     "According to the excerpt, do you get paid extra if you care for more than one person?",
     "NO"),
    ("noul-r234", "noul-r78.txt",
     "According to the excerpt, do you have to be related to the person you care for to claim Carer’s Allowance?",
     "NO"),
    ("noul-r235", "noul-r79.txt",
     "According to the excerpt, is storm surge historically the leading cause of hurricane-related deaths in the United States?",
     "YES"),
    ("noul-r236", "noul-r79.txt",
     "According to the excerpt, does the Atlantic Hurricane Season run from July 1 to November 30?",
     "NO"),
    ("noul-r237", "noul-r79.txt",
     "According to the excerpt, in parts of the western North Pacific are hurricanes called cyclones?",
     "NO"),
    ("noul-r238", "noul-r80.txt",
     "According to the excerpt, can tsunamis travel 20-30 miles per hour with waves 10-100 feet high?",
     "YES"),
    ("noul-r239", "noul-r80.txt",
     "According to the excerpt, if you are in a boat under a tsunami warning, should you stay at the dock?",
     "NO"),
    ("noul-r240", "noul-r80.txt",
     "According to the excerpt, should you get to high ground as far inland as possible?",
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
