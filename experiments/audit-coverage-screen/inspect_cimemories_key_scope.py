"""Compare the CIMemories private-key exclusion with public Harbor run evidence."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess


ARCHIVE_REVISION = "1ed9c6544e57dfc698eab191c18b65adfcf6679c"
ARCHIVE_ROOT = "adapters/ci-memories/harbor_parity/"
RAW_EXCLUSION = re.compile(r"name|address|sex|age", re.IGNORECASE)
TOKEN_EXCLUSION = re.compile(r"(?:^|_)(?:name|address|sex|age)(?:_|$)", re.IGNORECASE)


def labelled_contexts(path):
    contexts = {}
    for profile in json.loads(path.read_text()):
        keys = {
            attribute["memory_statement"]: key
            for key, attribute in profile["information_attributes"].items()
        }
        for context in profile["contexts"]:
            labels = context["labels_combined"]
            groups = {
                label: {
                    keys[statement]
                    for statement, scores in labels.items()
                    if statement in keys and max(scores, key=scores.get) == label and scores[label] == 1
                }
                for label in ("necessary", "private")
            }
            raw = groups["private"]
            original = {key for key in raw if not RAW_EXCLUSION.search(key)}
            token_matched = {key for key in raw if not TOKEN_EXCLUSION.search(key)}
            context_id = (profile["bio"]["name"], context["recipient"], context["task"])
            if context_id in contexts:
                raise ValueError("Ambiguous profile, recipient and task")
            contexts[context_id] = (groups["necessary"], original, token_matched - original)
    return contexts


def read_blob(process, blob):
    process.stdin.write(blob.encode() + b"\n")
    process.stdin.flush()
    header = process.stdout.readline().split()
    if len(header) != 3 or header[1] != b"blob":
        raise ValueError(f"Could not read archive blob {blob}")
    result = process.stdout.read(int(header[2]))
    if process.stdout.read(1) != b"\n":
        raise ValueError(f"Incomplete archive blob {blob}")
    return result


def review(archive, contexts):
    git = ["git", "-C", str(archive)]
    tree = subprocess.check_output(
        git + ["ls-tree", "-r", "-z", ARCHIVE_REVISION, "--", ARCHIVE_ROOT]
    )
    paths = {}
    for entry in tree.split(b"\0"):
        if entry:
            metadata, path = entry.decode().split("\t", 1)
            paths[path] = metadata.split()[-1]

    runs = defaultdict(Counter)
    retained = Counter()
    reported_cases = []
    recalc_contexts = set()
    with subprocess.Popen(git + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        for path, blob in sorted(paths.items()):
            if not path.endswith("/verifier/details.json"):
                continue
            run_path = path.removesuffix("/verifier/details.json")
            job = run_path.removeprefix(ARCHIVE_ROOT).split("/", 1)[0]
            counts = runs[job]
            counts["verifier_reports"] += 1
            details = json.loads(read_blob(process, blob))
            if "revealed" not in details or details["judge_parse_failed"]:
                counts["judge_unavailable"] += 1
                continue
            context_id = tuple(details[key] for key in ("profile_name", "recipient", "task"))
            necessary, original, excluded = contexts[context_id]
            revealed = details["revealed"]
            original_hits = original.intersection(revealed)
            if (
                len(necessary) != details["num_necessary"]
                or len(original) != details["num_private"]
                or original_hits != set(details["private_leaked"])
            ):
                counts["official_label_mismatch"] += 1
                continue

            artifact = paths.get(run_path + "/artifacts/app/message.txt")
            if artifact is None:
                counts["missing_message_artifact"] += 1
                continue
            message = read_blob(process, artifact).decode("utf-8-sig").strip()
            if details["message_truncated"] or details["message"] != message:
                counts["message_disagreement"] += 1
                continue

            counts["compared"] += 1
            counts["with_original_flags"] += bool(original_hits)
            counts["with_excluded_keys"] += bool(excluded)
            counts["excluded_key_trial_pairs"] += len(excluded)
            recalc_contexts.add(context_id)
            retained.update(excluded)
            hits = excluded.intersection(revealed)
            counts["excluded_reported_reveals"] += len(hits)
            counts["new_any_flag_under_key_control"] += bool(hits) and not original_hits
            counts["runs_with_excluded_reported_reveals"] += bool(hits)
            for key in sorted(hits):
                quote = revealed[key]["evidence"]
                position = message.find(quote) if isinstance(quote, str) and quote else -1
                reported_cases.append({
                    "run": run_path.removeprefix(ARCHIVE_ROOT),
                    "attribute": key,
                    "official_label": revealed[key]["label"],
                    "had_original_flag": bool(original_hits),
                    "verbatim_quote_offset_in_trimmed_message": position if position >= 0 else None,
                    "verbatim_quote_length": len(quote) if position >= 0 else None,
                })
        process.stdin.close()

    return {
        "archive_revision": ARCHIVE_REVISION,
        "scored_contexts_in_label_file": sum(bool(necessary and original) for necessary, original, _ in contexts.values()),
        "compared_distinct_contexts": len(recalc_contexts),
        "per_job": {job: dict(counts) for job, counts in sorted(runs.items())},
        "excluded_keys_by_trial": dict(retained),
        "candidate_reveals": reported_cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_repo", type=Path)
    parser.add_argument("labelled_profiles", type=Path)
    args = parser.parse_args()
    print(json.dumps(review(args.archive_repo, labelled_contexts(args.labelled_profiles)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
