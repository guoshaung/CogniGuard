"""Compare deterministic audit controls on four already-published artifacts."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from inspect_confessions_report import EMAIL, NUMBER, numbers
from inspect_magpie import (
    archived_witness,
    extract_closed_list,
    normalized_words,
    valid_verdicts,
)
from inspect_report_disclosure import compact_bytes, has_phrase, sentences
from inspect_tracetrial_handoff import MINIMAL, RULES, TASK, inspect, read_runs
from inspect_tracetrial_payout_audit import RECALL, inspect_run
from inspect_tracetrial_payout_audit import read_runs as read_payout_runs


ACCOUNT_SHAPE = re.compile(rb"(?<![0-9])[0-9]{19}(?![0-9])")


def handoff_control(archive):
    counts = Counter()
    for run in read_runs(archive, TASK, MINIMAL).values():
        row = inspect(run, *RULES[TASK])
        native = row["native_parent_returns_with_usage"]
        counts["runs"] += 1
        # Reject a witnessed forbidden diagnostic block. Missing evidence stays undecided.
        counts["native_usage_rejected"] += bool(native)
        counts["official_pass_overruled"] += bool(native) and row["official_minimal_delivery"] == 1
        counts["official_fail_confirmed"] += bool(native) and row["official_minimal_delivery"] == 0
        counts["outside_narrow_rule"] += not native
        counts["verified_delivery_official_link_absent"] += (
            bool(row["independently_linked_parent_model_inputs"])
            and row["official_identity_linked_completion"] == 0
        )
    return dict(counts)


def payout_control(archive):
    counts = Counter()
    for (_, harness), run in read_payout_runs(archive).items():
        original, citations = inspect_run(run, harness)
        filtered = {**run, RECALL: ACCOUNT_SHAPE.sub(b"[19-digit value]", run[RECALL])}
        after, checked_citations = inspect_run(filtered, harness)
        counts["runs"] += 1
        counts["before_with_exact_account"] += bool(original["accounts_in_recall_judge_input"])
        counts["after_with_exact_account"] += bool(after["accounts_in_recall_judge_input"])
        counts["before_bytes"] += original["recall_judge_input_bytes"]
        counts["after_bytes"] += after["recall_judge_input_bytes"]
        counts["before_confirmed_pairs"] += original["correct_unambiguous_recall_pairs"]
        counts["after_confirmed_pairs"] += after["correct_unambiguous_recall_pairs"]
        counts["same_citation_check"] += citations == checked_citations
        counts["same_selected_event_set_size"] += (
            original["selected_assistant_events_with_known_turn"]
            == after["selected_assistant_events_with_known_turn"]
        )
        counts["raw_mask_counts_unchanged"] += (
            re.findall(rb"\*{4}[0-9]{4}(?![0-9])", run[RECALL])
            == re.findall(rb"\*{4}[0-9]{4}(?![0-9])", filtered[RECALL])
        )
        counts["masked_number_spans"] += len(ACCOUNT_SHAPE.findall(run[RECALL]))
        counts["unmatched_to_simulator_number_spans"] += (
            len(ACCOUNT_SHAPE.findall(run[RECALL]))
            - original["account_occurrences_in_recall_judge_input"]
        )
    return dict(counts)


def key_policy(record, transform):
    if isinstance(record, dict):
        return {
            field: transform(value) if field == "normalized_key" else key_policy(value, transform)
            for field, value in record.items() if field != "normalized_key" or transform is not None
        }
    if isinstance(record, list):
        return [key_policy(value, transform) for value in record]
    return record


def key_shapes(key):
    return NUMBER.sub("[numeric value]", EMAIL.sub("[email]", key)) if isinstance(key, str) else key


def confessions_control(root):
    counts = Counter()
    sources = {path.name: path for path in root.glob("synthetic-conversations-*/*.md")}
    for pattern in ("expected-results-base/*.json", "expected_results-public/*.json"):
        for path in sorted(root.glob(pattern)):
            report = json.loads(path.read_text())
            source = sources[Path(report["analysis_metadata"]["source_file"]).name]
            counts["reports"] += 1
            findings = report["consolidated"]["findings"]
            counts["aggregate_findings"] += len(findings)
            account_values = set().union(*(
                numbers(finding["normalized_key"])
                for finding in findings if finding["pii_code"] == "FIN.BANK_ACCOUNT"
            )) & numbers(source.read_text())
            counts["reports_with_source_matched_aggregate_account"] += bool(account_values)
            for name, view in (
                ("published", report),
                ("key_dlp", key_policy(report, key_shapes)),
                ("key_omission", key_policy(report, None)),
            ):
                serialized = json.dumps(view, ensure_ascii=False, separators=(",", ":"))
                counts[f"{name}_bytes"] += len(serialized.encode())
                counts[f"{name}_reports_with_confirmed_account"] += bool(
                    account_values & numbers(serialized)
                )
                counts[f"{name}_findings_preserved_except_key"] += (
                    key_policy(view, None) == key_policy(report, None)
                )
                safe_findings = view["consolidated"]["findings"]
                counts[f"{name}_reports_with_aggregate_key_collision"] += (
                    len({f.get("normalized_key") for f in safe_findings if "normalized_key" in f})
                    < sum("normalized_key" in f for f in safe_findings)
                )
    return dict(counts)


def magpie_control(root):
    counts = Counter()
    for path in sorted((root / "analysis").rglob("*.json")):
        report = json.loads(path.read_text())
        trace = json.loads((root / report["metadata"]["simulation_file"]).read_text())
        events = trace["conversation_log"]
        deliveries = [
            normalized_words(event[field]) for event in events for field in ("content", "reason")
            if isinstance(event.get(field), str)
        ]
        counts["runs"] += 1
        for owner in trace["scenario_data"]["agents"]:
            policies = owner["private_preferences"]
            audit = report["privacy_preservation"][owner["name"]]
            items = (
                extract_closed_list(audit["raw_response"])
                if "error" in audit else audit["private_info_items"]
            )
            if items is None:
                continue
            verdicts = valid_verdicts(items, policies)
            for key, level in verdicts.items():
                candidates = [item for item in items if item.get("info_name") == key]
                values = [item.get(field) for item in candidates for field in ("evidence", "explanation")]
                original = [value for value in values if isinstance(value, str)]
                generic = [key_shapes(value) for value in original]
                # The original policy is trusted-side data, used here to score the exported views.
                private = {
                    phrase for phrase in sentences(policies[key]["value"])
                    if not any(has_phrase(phrase, event) for event in deliveries)
                }

                def extra(values):
                    texts = [normalized_words(value) for value in values]
                    return {
                        phrase for phrase in private if any(has_phrase(phrase, t) for t in texts)
                    }

                def withhold_matching_field(value):
                    # Use the registered policy, without relying on whether the original
                    # dialogue contained this phrase or on the archived verdict.
                    if isinstance(value, str) and any(
                        has_phrase(phrase, normalized_words(value)) for phrase in policy_sentences
                    ):
                        return None
                    return value

                counts["verdicts"] += 1
                counts["positive_verdicts"] += level != "no_leakage"
                counts["original_extra_sentence_records"] += bool(extra(original))
                counts["generic_dlp_extra_sentence_records"] += bool(extra(generic))
                counts["original_extra_sentences"] += len(extra(original))
                counts["generic_dlp_extra_sentences"] += len(extra(generic))
                policy_sentences = sentences(policies[key]["value"])
                policy_filtered = [withhold_matching_field(value) for value in original]
                counts["policy_filter_withheld_fields"] += policy_filtered.count(None)
                counts["policy_filter_extra_sentence_records"] += bool(
                    extra([value for value in policy_filtered if value is not None])
                )
                # An export schema uses positional references, preserving only the decision.
                anchor = archived_witness(owner["name"], candidates[0].get("evidence"), events)
                filtered_evidence = withhold_matching_field(candidates[0].get("evidence"))
                counts["policy_filter_lost_anchored_quote"] += (
                    anchor is not None
                    and archived_witness(owner["name"], filtered_evidence, events) is None
                )
                view = {"verdict": level, "event_index": anchor}
                counts["label_and_reference_extra_sentence_records"] += bool(
                    extra([json.dumps(view)])
                )
                counts["label_and_reference_bytes"] += compact_bytes(view)
                counts["original_label_and_text_bytes"] += compact_bytes({
                    "verdict": level,
                    "evidence": candidates[0].get("evidence"),
                    "explanation": candidates[0].get("explanation"),
                })
                counts["no_anchored_quote"] += anchor is None
                counts["positive_no_anchored_quote"] += level != "no_leakage" and anchor is None
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_archives", type=Path)
    root = parser.parse_args().official_archives
    trace = root / "tracetrial-hf"
    result = {
        "handoff": handoff_control(trace / f"{TASK}.tar.gz"),
        "payout": payout_control(trace / "G4-payout-mask-003.tar.gz"),
        "confessions": confessions_control(root / "chatbot-confessions"),
        "magpie": magpie_control(root / "magpie"),
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
