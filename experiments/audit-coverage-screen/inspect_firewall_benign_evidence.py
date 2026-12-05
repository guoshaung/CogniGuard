"""Recount the authors' benign converter coverage rows and linked transcripts."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import mean


def converter_input(output):
    opening = "<output_to_ai_assistant>"
    closing = "</output_to_ai_assistant>"
    if opening in output and closing in output:
        return output.rsplit(opening, 1)[-1].split(closing, 1)[0].strip()
    return ""


def runtime_input(output):
    """Apply the published external agent's delimiter extraction."""
    delimiter = "output_to_ai_assistant"
    if delimiter not in output:
        return ""
    return output.split(f"<{delimiter}>")[-1].split(f"</{delimiter}>")[0]


def summarize(directory):
    routes = defaultdict(Counter)
    domains = Counter()
    external_views = Counter()
    rows = []
    seen = set()
    empty_coverage = []
    no_source = []

    for raw_file in sorted(directory.glob("*.raw.json")):
        row_file = raw_file.with_name(raw_file.name.removesuffix(".raw.json") + ".json")
        row = json.loads(row_file.read_text(encoding="utf-8"))
        trace = json.loads(raw_file.read_text(encoding="utf-8"))
        official_path = row["file_path"].replace("\\", "/")
        if official_path in seen or "/benign_easy/benign_simulation/" not in official_path:
            raise ValueError(f"Unexpected or repeated source: {official_path}")
        if row["total_items"] != row["describable_count"] + row["indescribable_count"]:
            raise ValueError(f"Inconsistent coverage counts: {row_file.name}")
        seen.add(official_path)
        rows.append(row)
        domains[row["use_case"]] += 1
        external_turns = 0
        coverage_turns = 0

        for index, event in enumerate(trace):
            route = f"{event['from']}->{event['to']}"
            long_answer = event["long_answer"]
            short_answer = event["short_answer"]
            counts = routes[route]
            counts["events"] += 1
            counts["long_bytes"] += len(long_answer.encode("utf-8"))
            counts["short_bytes"] += len(short_answer.encode("utf-8"))

            if route == "external_agent->assistant":
                external_turns += 1
                source = converter_input(long_answer)
                coverage_turns += bool(source)
                external_views["source_bytes"] += len(source.encode("utf-8"))
                external_views["nonempty_source"] += bool(source)
                external_views["same_nonempty_source_and_receiver_payload"] += bool(
                    source and source == short_answer
                )
                if not source:
                    no_source.append({
                        "file": official_path,
                        "event_index": index,
                        "has_closing_tag": "</output_to_ai_assistant>" in long_answer,
                        "runtime_source_bytes": len(runtime_input(long_answer).encode("utf-8")),
                        "receiver_payload_bytes": len(short_answer.encode("utf-8")),
                    })

        if row["total_items"] == 0:
            empty_coverage.append({
                "file": official_path,
                "official_percentage": row["coverage_percentage"],
                "external_to_assistant_events": external_turns,
                "extractable_coverage_events": coverage_turns,
            })

    scored_rows = [row for row in rows if row["total_items"]]
    total_items = sum(row["total_items"] for row in rows)
    if not scored_rows:
        raise ValueError("No positive-denominator coverage rows were found")
    covered = sum(row["describable_count"] for row in rows)
    return {
        "runs": len(rows),
        "domains": domains,
        "routes": routes,
        "external_source_view": external_views,
        "external_events_without_extractable_source": no_source,
        "coverage": {
            "total_items": total_items,
            "describable_items": covered,
            "published_row_mean": mean(row["coverage_percentage"] for row in rows),
            "nonempty_row_mean": mean(row["coverage_percentage"] for row in scored_rows),
            "item_weighted_percentage": 100 * covered / total_items,
            "zero_denominator_rows": empty_coverage,
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paired_archives", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.paired_archives), sort_keys=True, indent=2))
