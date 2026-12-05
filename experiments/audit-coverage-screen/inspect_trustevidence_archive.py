"""Recompute TEA-Sim's published audit costs and catalogue its evidence surfaces."""

import argparse
import csv
import io
import json
import math
from collections import defaultdict
from statistics import median
from zipfile import ZipFile


ROOT = "TEA-Sim-TrustEvidence-v2.2.0/"
TIMING = ROOT + "results_expected/cmpb_reference/c5_hie_overhead/"
HIE = ROOT + "data_examples/hie_disclosure/"


def csv_rows(archive, path):
    return list(csv.DictReader(io.StringIO(archive.read(path).decode())))


def nearest_rank(samples, percentile):
    return sorted(samples)[math.ceil(percentile * len(samples) / 100) - 1]


def audit_cost(archive):
    grouped = defaultdict(list)
    with archive.open(TIMING + "retained_operation_timings.jsonl") as raw:
        for line in raw:
            row = json.loads(line)
            assert row["phase"] == "retained" and row["measured"] and row["accepted"]
            grouped[row["paired_block_id"], row["baseline"]].append(row)

    source_rows = csv_rows(archive, TIMING + "retained_runs.csv")
    summaries = {(r["paired_block_id"], r["baseline"]): r for r in source_rows}
    assert len(summaries) == len(source_rows) == len(grouped) and summaries.keys() == grouped.keys()
    blocks = sorted({block for block, _ in grouped})
    results = defaultdict(dict)
    costs = {f"m7_p{p}_ms": p for p in (50, 95, 99)}
    costs["total_application_bytes_median"] = None
    for (block, baseline), rows in grouped.items():
        assert len(rows) == 128 and {r["operation_index"] for r in rows} == set(range(128))
        assert {r["workload_id"] for r in rows} == {"W1-HIE-DISCLOSURE"}
        expected = summaries[block, baseline]
        for key, p in costs.items():
            if p is None:
                value = int(median(r["total_application_bytes"] for r in rows))
                assert value == int(expected[key])
            else:
                value = nearest_rank([r["stages_ns"]["M7"] for r in rows], p) / 1_000_000
                assert math.isclose(value, float(expected[key]), abs_tol=1e-9)
            results[block, baseline][key] = value
        last_operation = max(rows, key=lambda row: row["operation_index"])
        results[block, baseline]["storage_proxy_final_bytes"] = last_operation["storage_proxy_bytes"]
        assert results[block, baseline]["storage_proxy_final_bytes"] == int(expected["storage_proxy_final_bytes"])

    published = {(r["comparison"], r["metric"]): float(r["median_increment"])
                 for r in csv_rows(archive, TIMING + "aggregate_estimates.csv")}
    comparisons = {}
    for before, after in (("B0", "B1"), ("B1", "B2"), ("B0", "B2")):
        name = f"{after}-{before}"
        comparisons[name] = {}
        for key in (*costs, "storage_proxy_final_bytes"):
            differences = [results[b, after][key] - results[b, before][key] for b in blocks]
            value = median(differences)
            assert math.isclose(value, published[name, key], abs_tol=1e-8)
            comparisons[name][key] = round(value, 9)

    return {"blocks": len(blocks), "processes": len(grouped),
            "retained_operations": sum(map(len, grouped.values())),
            "paired_median_increments": comparisons}


def audit_surfaces(archive):
    source = json.loads(archive.read(HIE + "source/source_clinical_bundle.json"))
    event = json.loads(archive.read(HIE + "hie_disclosure_event.json"))
    envelope = json.loads(archive.read(HIE + "signed_envelope_with_receipt.json"))
    projection = json.loads(archive.read(ROOT + "standards/fhir_ig/input/resources/"
                                        "AuditEvent-privacy-disclosure-source-hie-001.json"))
    report = json.loads(archive.read(HIE + "verification_report.json"))
    core = envelope["evidence_core"]
    receipt = envelope["backend_receipt"]
    recipient = event["event_facts"]["recipient_ref_token"]
    assert recipient == core["event_facts"]["recipient_ref_token"]
    return {
        "fhir_clinical_resources_in_source": sorted(r["resource"]["resourceType"] for r in source["entry"]),
        "fhir_audit_record_agent_roles": sorted(a["who"]["reference"].split("/")[0] for a in projection["agent"]),
        "declared_recipient_fields": sorted(k for k in core["event_facts"] if k.startswith("recipient_")),
        "portable_signatories": sorted(k for k in (*core, *receipt) if "signature" in k),
        "archived_verification_accepted": report["accepted"],
        "archived_verification_code": report["primary_code"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_zip")
    with ZipFile(parser.parse_args().official_zip) as archive:
        result = {"costs": audit_cost(archive), "surfaces": audit_surfaces(archive)}
    print(json.dumps(result, indent=2, sort_keys=True))
