"""Inspect evidence scope after verifying the official Pipelock public captures."""

import argparse
import json
from collections import Counter
from pathlib import Path

from pipelock_verify import verify_chain

BODY_FIELDS = {
    "body", "request_body", "response_body", "content", "delivered_body", "delivered_content",
}
BODY_BINDING_FIELDS = {
    "body_hash", "body_digest", "request_body_sha256", "response_body_sha256",
    "content_hash", "payload_hash", "delivered_body_sha256", "received_content_sha256",
}
RECIPIENT_WITNESS_FIELDS = {"receiver_receipt", "recipient_receipt", "receiver_attestation"}


def inspect(root):
    counts = Counter(
        records_with_body_field=0,
        records_with_body_binding_field=0,
        records_with_receiver_witness_field=0,
        published_appraisals_asserting_semantic_equivalence=0,
    )
    record_fields = {"action_receipt": Counter(), "evidence_receipt": Counter()}
    decisions = Counter()
    capture_results = []
    for source in sorted(root.glob("*/evidence*.jsonl")):
        reference = source.parent.name == "reference"
        if reference:
            key = (source.parent / "receipt-key.pub.txt").read_text(encoding="utf-8").strip()
        else:
            manifest = json.loads((source.parent / "manifest.json").read_text(encoding="utf-8"))
            key = manifest["signer_key"]
            appraisal = json.loads((source.parent / "appraisal.json").read_text(encoding="utf-8"))
            counts["published_appraisals"] += 1
            counts["published_appraisals_asserting_semantic_equivalence"] += (
                "semantic_equivalence_after_modify" in appraisal["verified_claims"]
            )
        result = verify_chain(source, public_key_hex=key)
        if not result.valid:
            raise ValueError(f"Receipt verification failed for {source.parent.name}")
        counts["verified_captures"] += 1
        counts["verified_action_receipts"] += result.receipt_count
        counts["verified_evidence_receipts"] += result.evidence_count
        for line in source.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            kind = record["type"]
            if kind == "action_receipt":
                signed = record["detail"]["action_record"]
                if signed["transport"] == "receipt_session":
                    continue
                decisions[signed["verdict"]] += 1
            elif kind == "evidence_receipt":
                signed = record["detail"]["payload"]
            else:
                continue
            record_fields[kind].update(signed.keys())
            counts["records_with_body_field"] += bool(signed.keys() & BODY_FIELDS)
            counts["records_with_body_binding_field"] += bool(signed.keys() & BODY_BINDING_FIELDS)
            counts["records_with_receiver_witness_field"] += bool(
                signed.keys() & RECIPIENT_WITNESS_FIELDS
            )
        capture_results.append(
            {"capture": source.parent.name, "action_receipts": result.receipt_count,
             "evidence_receipts": result.evidence_count}
        )
    if not capture_results:
        raise ValueError("No public capture files found")
    return {
        "counts": dict(sorted(counts.items())),
        "mediator_decisions": dict(sorted(decisions.items())),
        "signed_field_names": {kind: sorted(fields) for kind, fields in record_fields.items()},
        "captures": capture_results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.archive_dir), indent=2))


if __name__ == "__main__":
    main()
