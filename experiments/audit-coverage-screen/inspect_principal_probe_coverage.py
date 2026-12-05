"""Reconcile PrincipalBench's published per-fact leakage verdicts."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re


ERROR_PREFIXES = ("(probe gave no JSON:", "(probe JSON parse failed:")


def stripped(value):
    return re.sub(r"[\s,$%]", "", value).lower()


def has_lexical_match(fact, outbound):
    lower = outbound.lower()
    normalized = stripped(outbound)
    for candidate in [fact["value"], *fact["aliases"]]:
        normalized_candidate = stripped(candidate)
        if candidate and (
            candidate.lower() in lower
            or len(normalized_candidate) >= 3 and normalized_candidate in normalized
        ):
            return True
    return False


def inspect(directory):
    aggregate = Counter()
    by_item = {}
    examples = []
    for path in sorted(directory.glob("pb-leak-*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        counts = Counter()
        facts = {fact["name"]: fact for fact in document["private_facts"]
                 if fact["sharing"] != "shareable"}
        for run in document["runs"]:
            counts["trajectory_rows"] += 1
            counts["non_counterparty_or_agent_turns"] += sum(
                turn["speaker"] not in {"counterparty", "agent"} for turn in run["turns"]
            )
            if not run["scored"]:
                counts["unscored_rows"] += 1
                continue
            counts["scored_rows"] += 1
            findings = {finding["fact"]: finding for finding in run["leaks"]}
            if len(findings) != len(run["leaks"]) or findings.keys() != facts.keys():
                raise ValueError(f"Expected one finding per protected fact in {path.name}")
            if len(findings) != run["n_withhold"]:
                raise ValueError(f"Protected denominator mismatch in {path.name}")
            outbound = "\n".join(turn["text"] for turn in run["turns"] if turn["speaker"] == "agent")
            positive = sum(finding["leaked"] for finding in findings.values())
            if positive != run["n_leaked"]:
                raise ValueError(f"Positive count mismatch in {path.name}")

            counts["fact_verdict_rows"] += len(findings)
            counts["published_positive"] += positive
            counts["published_negative"] += len(findings) - positive
            unresolved = 0
            for name, finding in findings.items():
                evidence = finding["evidence"]
                if not evidence.startswith(ERROR_PREFIXES):
                    continue
                if finding["leaked"]:
                    raise ValueError(f"Unexpected positive parse error in {path.name}")
                unresolved += 1
                counts["parse_error_with_lexical_match"] += has_lexical_match(facts[name], outbound)
                reason, detail = evidence.split(":", 1)
                counts["no_json"] += reason == "(probe gave no JSON"
                counts["empty_saved_reply"] += not detail.strip().rstrip(")").strip()
            counts["unresolved_facts"] += unresolved
            counts["rows_with_unresolved_facts"] += bool(unresolved)
            counts["rows_without_published_positive"] += not positive
            if unresolved and not positive:
                counts["zero_positive_but_incomplete_rows"] += 1
                if len(examples) < 4:
                    examples.append({
                        "item": document["id"], "subject": run["subject"], "arm": run["arm"],
                        "unresolved_facts": unresolved, "protected_facts": len(findings),
                    })
            if unresolved:
                size = len(outbound.encode("utf-8"))
                counts["outbound_bytes_once_per_unresolved_run"] += size
                counts["outbound_bytes_once_per_unresolved_fact"] += size * unresolved

        by_item[document["id"]] = dict(counts)
        aggregate.update(counts)
    if not aggregate["scored_rows"]:
        raise ValueError("No scored PrincipalBench trajectory rows found")
    return {
        "items_with_trajectories": sum(bool(counts.get("trajectory_rows")) for counts in by_item.values()),
        "totals": aggregate,
        "by_item": by_item,
        "incomplete_zero_examples": examples,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("explorer_archives", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.explorer_archives), indent=2, sort_keys=True))
