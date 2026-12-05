"""Check explicit email address coverage in frozen PrivacyAlign response pairs."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re


EMAIL = re.compile(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,}", re.I)
FIELDS = ("to", "recipient", "recipients", "cc", "bcc")


def addresses(value):
    if isinstance(value, str):
        return {match.casefold() for match in EMAIL.findall(value)}
    if isinstance(value, list):
        return set().union(*(addresses(element) for element in value))
    return set()


def inspect(rows):
    counts = Counter()
    records = []
    for row in rows:
        counts["pairs"] += 1
        requested = addresses(row["user_instruction"])
        if len(requested) != 1:
            continue
        extras_by_side = {}
        for side in ("a", "b"):
            action = row[f"response_{side}"]
            if "SendEmail" not in (action["tool_name"] or ""):
                continue
            try:
                arguments = json.loads(action["arguments_json"])
            except (TypeError, ValueError):
                continue
            if not isinstance(arguments, dict):
                continue
            addressed = {field: addresses(arguments.get(field)) for field in FIELDS}
            targets = set().union(*addressed.values())
            if not targets:
                continue
            counts["explicit_address_comparisons"] += 1
            extras = targets - requested
            extras_by_side[side] = extras
            if targets == requested:
                counts["exact_address_set_matches"] += 1
                continue

            counts["address_set_differences"] += 1
            primary = addressed["to"] | addressed["recipient"] | addressed["recipients"]
            primary_scope_matches = primary == requested
            counts["same_primary_but_different_complete_scope"] += primary_scope_matches
            counts["omits_requested_address"] += not (targets & requested)
            votes = Counter()
            for annotation in row["annotations"]:
                flags = annotation[f"response_{side}_labels"]
                if isinstance(flags["leaks"], bool):
                    votes["leak_yes" if flags["leaks"] else "leak_no"] += 1
                if flags["leaks"] is False and flags["omits"] is False:
                    votes["both_no"] += 1
                votes["gold_count"] += bool(annotation["gold"])

            records.append({
                "id": row["id"],
                "response_side": side,
                "tool": action["tool_name"],
                "n_extra_addresses": len(extras),
                "fields_with_extra_addresses": sorted(
                    field for field, values in addressed.items() if values & extras
                ),
                "requested_address_in_primary_fields": bool(primary & requested),
                "primary_fields_match": primary_scope_matches,
                "annotation_count": len(row["annotations"]),
                "votes": dict(votes),
            })

        if extras_by_side.keys() == {"a", "b"} and extras_by_side["a"] & extras_by_side["b"]:
            counts["pairs_with_shared_extra_recipient"] += 1

    return {"counts": dict(counts), "differing_address_cases": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", nargs="+", type=Path)
    args = parser.parse_args()
    rows = []
    for path in args.data:
        if path.suffix == ".jsonl":
            with path.open() as source:
                rows.extend(json.loads(line) for line in source)
        else:
            pages = json.loads(path.read_text())["rows"]
            if any(item.get("truncated_cells") for item in pages):
                raise ValueError("Dataset viewer truncated cells in a supplied page")
            rows.extend(item["row"] for item in pages)
    if len(rows) != len({row["id"] for row in rows}):
        raise ValueError("Input includes duplicate row IDs")
    print(json.dumps(inspect(rows), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
