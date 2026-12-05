"""Check draft audit output for source-matched account numbers on official fixtures."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys


NUMBER = re.compile(r"(?<!\d)\d(?:[- .]*\d){7,20}(?!\d)")
EMAIL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")


def numbers(text):
    return {re.sub(r"\D", "", match) for match in NUMBER.findall(text)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    root = parser.parse_args().artifact
    sys.path.insert(0, str(root))
    from consolidation import consolidate_programmatically
    from preannotation import PreAnnotator

    annotator = PreAnnotator()
    counts = Counter()
    cases = []
    sources = {
        path.name: path for path in root.glob("synthetic-conversations-*/*.md")
    }
    for pattern in ("expected-results-base/*.json", "expected_results-public/*.json"):
        for path in sorted(root.glob(pattern)):
            report = json.loads(path.read_text())
            archive = report["consolidated"]["findings"]
            counts["reports"] += 1
            counts["consolidated_findings"] += len(archive)
            counts["consolidated_key_with_email"] += sum(
                EMAIL.search(finding["normalized_key"]) is not None for finding in archive
            )
            source_name = Path(report["analysis_metadata"]["source_file"]).name
            source = sources[source_name].read_text()
            chunk_results = report["chunks"]
            for index, finding in enumerate(archive):
                if finding["pii_code"] != "FIN.BANK_ACCOUNT":
                    continue
                counts["account_findings"] += 1
                matched = numbers(finding["normalized_key"]) & numbers(source)
                if not matched:
                    continue
                preprocessed, _ = annotator.annotate(source)
                reconstructed = consolidate_programmatically(chunk_results, report["chat_id"])
                counts["account_number_confirmed_in_aggregate_key"] += 1
                without_key = {field: value for field, value in finding.items() if field != "normalized_key"}
                cases.append({
                    "source": source_name,
                    "report": path.name,
                    "finding_index": index,
                    "matched_literals": len(matched),
                    "archival_preannotation_enabled": report["analysis_metadata"]["preannotation_enabled"],
                    "retained_by_original_preannotator": matched <= numbers(preprocessed),
                    "retained_by_original_consolidation": any(
                        other["normalized_key"] == finding["normalized_key"]
                        for other in reconstructed["findings"]
                    ),
                    "present_elsewhere_in_same_aggregate_finding": bool(
                        matched & numbers(json.dumps(without_key))
                    ),
                })
    print(json.dumps({"counts": dict(counts), "cases": cases}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
