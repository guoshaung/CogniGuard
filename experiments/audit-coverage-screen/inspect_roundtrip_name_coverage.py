"""Check restoration denominators and named-party coverage in saved summaries."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import unicodedata


LABEL = re.compile(r"\bPERSON_\d+\b")
NAME_WORD = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*", re.UNICODE)
MODELS = {"gemma4_12b": "gemma4:12b", "qwen3.5_9b": "qwen3.5:9b"}


def normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def read_rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def person_names(document):
    names = defaultdict(set)
    for entity in document["entities"]:
        if entity["type"] == "PERSON":
            names[entity["person_id"]].update(
                normalize(name) for name in (entity["value"], entity["canonical"]) if name
            )
    return names


def audit_language(root, language, stored_names):
    names = {doc["id"]: person_names(doc) for doc in read_rows(root / f"{language}.jsonl")}
    registry = defaultdict(dict)
    binding_counts = Counter()
    for record in stored_names[language]["names_list"]:
        document_id = record["id"]
        variants = {normalize(value) for value in [record["stored"], *record["mentions"]] if value}
        matches = {
            person for person, known_names in names[document_id].items() if variants & known_names
        }
        if len(matches) == 1:
            registry[document_id][record["label"].strip("[]")] = next(iter(matches))
        binding_counts[f"candidates_{len(matches)}"] += 1

    models = {}
    for filename_model, published_model in MODELS.items():
        counts = Counter()
        omitted = []
        for row in read_rows(root / f"{language}_{filename_model}.jsonl"):
            if row["task"] != "summary":
                continue
            counts["saved_summary_rows"] += 1
            document_id = row["id"]
            gold_names = names[document_id]
            labels = registry[document_id]
            if set(labels.values()) != gold_names.keys():
                counts["scope_unresolved"] += 1
                continue

            document_scope = set(gold_names)
            answer = row["answer"]
            output_labels = set(LABEL.findall(answer))
            by_label = {labels[label] for label in output_labels & labels.keys()}
            normalized_answer = normalize(answer)
            tokens = set(NAME_WORD.findall(normalized_answer))
            candidate_tokens = {
                person: {parts[-1] for name in known if len(parts := NAME_WORD.findall(name)) >= 2}
                for person, known in gold_names.items()
            }
            token_owners = Counter(token for terms in candidate_tokens.values() for token in terms)
            possible_by_name = {
                person for person, terms in candidate_tokens.items()
                if any(token_owners[token] == 1 for token in terms & tokens)
                or any(len(NAME_WORD.findall(name)) >= 2 and name in normalized_answer
                       for name in gold_names[person])
            }
            full_remaining = document_scope - by_label - possible_by_name
            unbound_labels = output_labels - labels.keys()

            counts["complete_registry_scope"] += 1
            counts["expected_people"] += len(document_scope)
            counts["people_in_mapped_tokens"] += len(by_label)
            counts["summaries_missing_mapped_people"] += by_label != document_scope
            counts["summaries_missing_after_literal_name_check"] += bool(full_remaining)
            counts["people_missing_after_literal_name_check"] += len(full_remaining)
            counts["summaries_with_unbound_person_token"] += bool(unbound_labels)
            counts["summaries_missing_with_all_output_labels_bound"] += bool(
                full_remaining and not unbound_labels
            )
            counts["full_answer_utf8_bytes"] += len(answer.encode("utf-8"))
            counts["distinct_person_tokens_utf8_bytes"] += len("\n".join(sorted(output_labels)).encode("utf-8"))
            if full_remaining:
                omitted.append({
                    "id": document_id, "unobserved_people": len(full_remaining),
                    "unbound_output_labels": len(unbound_labels),
                })

        models[published_model] = {
            "counts": counts,
            "published_name_restoration_all_tasks": stored_names["restoration"][
                f"{language}/{published_model}"
            ]["person"],
            "summary_examples": omitted,
        }
    return {"registry_bindings": binding_counts, "models": models}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    args = parser.parse_args()
    stored = json.loads((args.archives / "stored_names.holdout7.json").read_text(encoding="utf-8"))
    print(json.dumps({
        language: audit_language(args.archives, language, stored) for language in ("uk", "ru")
    }, sort_keys=True, indent=2))
