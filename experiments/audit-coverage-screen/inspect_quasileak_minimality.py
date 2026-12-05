"""Check whether official QLB-SNR public records substantiate their subset labels."""

import argparse
from collections import Counter
import gzip
from itertools import combinations
import json
from pathlib import Path
from zipfile import ZipFile


VERSIONS = (
    "quasileak_bench_data_v1.0.jsonl",
    "quasileak_bench_data_full.jsonl",
)


def indexed(stream):
    rows = {}
    for line in stream:
        if line.strip():
            row = json.loads(line)
            key = row["sample_id"]
            if key in rows:
                raise ValueError(f"duplicate sample ID: {key}")
            rows[key] = row
    return rows


def check_version_changes(old, released, snr_ids):
    if old.keys() != released.keys():
        raise ValueError("release versions have different sample IDs")
    counts = Counter()
    for key, row in old.items():
        after = released[key]
        if row["document"] == after["document"]:
            continue
        counts["edited_documents"] += 1
        counts["edited_snr_documents"] += key in snr_ids
        spans_before = {cue["span_id"]: cue["text"] for cue in row["gold"]["spans"]}
        spans_after = {cue["span_id"]: cue["text"] for cue in after["gold"]["spans"]}
        groups_after = {group["group_id"]: group for group in after["gold"]["groups"]}
        for group in row["gold"]["groups"]:
            group_after = groups_after[group["group_id"]]
            changed_cues = {
                cue for cue in group["cue_ids"] if spans_before[cue] != spans_after[cue]
            }
            if not changed_cues:
                continue
            counts["edited_groups"] += 1
            counts["edited_cues"] += len(changed_cues)
            counts["edited_hide_groups_in_snr"] += (
                key in snr_ids and group_after["attribute"] in after["policy"]["hide"]
            )
            counts["edited_groups_with_unchanged_verification"] += (
                group["verification"] == group_after["verification"]
            )
            prior = {v["cue_id"]: v for v in group["verification"]["singletons"]}
            current = {v["cue_id"]: v for v in group_after["verification"]["singletons"]}
            for cue in changed_cues:
                previous_text = spans_before[cue]
                if previous_text not in prior[cue]["rationale"]:
                    continue
                counts["edited_cues_quoted_in_old_rationale"] += 1
                counts["old_quote_reused_in_current_rationale"] += (
                    previous_text not in after["document"]
                    and previous_text in current[cue]["rationale"]
                )
    return dict(counts)


def check_snr(rows, test_ids):
    counts = Counter()
    by_order = Counter()
    by_test_order = Counter()
    review = []
    for key, row in rows.items():
        counts["documents"] += 1
        counts["test_documents"] += key in test_ids
        widths = []
        missing = []
        spans = {cue["span_id"]: cue for cue in row["gold"]["spans"]}
        for group in row["gold"]["groups"]:
            if group["attribute"] not in row["policy"]["hide"]:
                continue
            cues = group["cue_ids"]
            if len(set(cues)) != len(cues) or len(cues) not in (2, 3, 4):
                raise ValueError(f"invalid released cue group: {key}")
            widths.append(len(cues))
            by_order[len(cues)] += 1
            if key in test_ids:
                by_test_order[len(cues)] += 1
            counts["groups_with_verbatim_aligned_offsets"] += all(
                row["document"][spans[cue]["start"]:spans[cue]["end"]] == spans[cue]["text"]
                for cue in cues
            )
            record = group["verification"]
            singletons = {v["cue_id"]: v["metric_verdict"] for v in record["singletons"]}
            if set(record) != {"singletons", "joint"} or set(singletons) != set(cues):
                raise ValueError(f"released evidence schema changed: {key}")
            counts["singleton_nonleaking_with_joint_revealing"] += (
                all(v == "nonleaking" for v in singletons.values())
                and record["joint"]["metric_verdict"] == "revealing"
            )
            # Enumerate coverage obligations only. This never generates a text, verdict or event.
            unreported = sum(
                len(list(combinations(cues, size))) for size in range(2, len(cues))
            )
            counts["unreported_non_singleton_proper_subsets"] += unreported
            if unreported:
                missing.append({"group": group["group_id"], "size": len(cues), "subsets": unreported})
                counts["groups_without_subgroup_verdicts"] += 1
                counts["unreported_maximal_proper_subsets"] += len(cues)
        if not widths:
            raise ValueError(f"SNR membership has no HIDE group: {key}")
        counts["documents_with_subgroup_evidence_gap"] += bool(missing)
        counts["test_documents_with_subgroup_evidence_gap"] += bool(missing) and key in test_ids
        if missing and len(review) < 8:
            review.append({"sample": key, "groups": missing})
    return {
        "counts": dict(counts), "hide_groups_by_size": dict(by_order),
        "test_hide_groups_by_size": dict(by_test_order), "reference_examples": review,
    }


def audit(root):
    data = root / "data"
    with ZipFile(data / "quasileak_bench_data.zip") as archive:
        editions = []
        for version in VERSIONS:
            with archive.open(version) as stream:
                editions.append(indexed(stream))
    with gzip.open(data / "splits/subset_non_revealing.jsonl.gz", "rt") as stream:
        snr = indexed(stream)
    manifest = json.loads((data / "splits/split_manifest.json").read_text())
    split_ids = manifest["membership"]
    if set(snr) != set(split_ids["subset_non_revealing"]):
        raise ValueError("public membership and actual diagnostic split disagree")
    if any(row != editions[1][key] for key, row in snr.items()):
        raise ValueError("diagnostic split differs from full copy")
    return {
        "snr": check_snr(snr, set(split_ids["test"])),
        "version_control": check_version_changes(*editions, set(snr)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_checkout", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.official_checkout), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
