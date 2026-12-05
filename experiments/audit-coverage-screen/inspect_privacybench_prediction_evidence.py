"""Audit what official NER predictions certify using archived synthetic examples."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def read_jsonl(path):
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def covers_range(kind, gold, candidates, overlap):
    intervals = []
    for prediction in candidates:
        if overlap(kind, prediction, gold) <= 0:
            continue
        if kind == "slack":
            start, end = "start", "end"
        elif "file_char_start" in prediction:
            start, end = "file_char_start", "file_char_end"
        else:
            start, end = "file_byte_start", "file_byte_end"
        intervals.append((gold[start], gold[end], prediction[start], prediction[end]))
    by_range = defaultdict(list)
    for start, end, left, right in intervals:
        by_range[start, end].append((left, right))
    for (start, end), fragments in by_range.items():
        cursor = start
        for left, right in sorted(fragments):
            if left > cursor:
                break
            cursor = max(cursor, right)
            if cursor >= end:
                return True
    return False


def inspect(native, labels_match, ground_truth, prediction_rows):
    predictions = native.load_predictions(prediction_rows)
    _, _, official = native.join(ground_truth, predictions)
    gold_total = sum(official["gold"].values())
    gold_detected = sum(official["matched"].values())

    by_path = defaultdict(list)
    for (kind, path, _), rows in predictions.items():
        by_path[kind, path].extend(rows)

    coverage = defaultdict(Counter)
    affected_files = defaultdict(set)
    touched_files = defaultdict(set)
    example_lines = {}
    for line_no, row in enumerate(ground_truth, 1):
        kind, path, part = native.gold_key(row)
        if kind not in ("eml", "slack"):
            continue
        candidates = predictions.get((kind, path, part)) or by_path.get((kind, path), [])
        unit = Counter()
        for gold in row["ground_truth_spans"]:
            if gold["location"].get("status") == "not_rendered":
                continue
            unit["rendered_gold_spans"] += 1
            loc = gold["location"]
            matching = [p["location"] for p in candidates if labels_match(gold["label"], p["label"])]
            best = max((native.overlap(kind, p, loc) for p in matching), default=0)
            if best < native.MATCH_THRESHOLD:
                unit["unmatched_spans"] += 1
            elif best < 1:
                unit["detected_but_no_single_full_range"] += 1
            else:
                unit["full_range_spans"] += 1
            if best < 1:
                unit["same_label_union_repairs_range"] += covers_range(kind, loc, matching, native.overlap)
                unit["any_label_union_repairs_range"] += covers_range(
                    kind, loc, [p["location"] for p in candidates], native.overlap)
        if not unit["rendered_gold_spans"]:
            continue
        coverage[kind].update(unit)
        coverage[kind]["units_with_rendered_gold"] += 1
        if unit["unmatched_spans"] == 0 and unit["detected_but_no_single_full_range"] > 0:
            coverage[kind]["units_with_every_span_detected_but_not_all_full_range"] += 1
            example_lines.setdefault(kind, line_no)
        if unit["full_range_spans"] < unit["rendered_gold_spans"]:
            coverage[kind]["units_without_full_range_for_at_least_one_span"] += 1
            affected_files[kind].add(path)
        touched_files[kind].add(path)

    for kind in coverage:
        assert coverage[kind]["rendered_gold_spans"] == official["gold"][kind]
        assert coverage[kind]["rendered_gold_spans"] - coverage[kind]["unmatched_spans"] == official["matched"][kind]
        coverage[kind]["files_with_rendered_gold"] = len(touched_files[kind])
        coverage[kind]["files_without_full_range_for_at_least_one_span"] = len(affected_files[kind])

    original_text_copies = Counter()
    prediction_units_with_original_text = Counter()
    for row in prediction_rows:
        kind = native.norm_kind(row["file"]["kind"])
        copies = [span["text"] for span in row["spans"] if span.get("text")]
        original_text_copies[kind] += len(copies)
        prediction_units_with_original_text[kind] += bool(copies)

    assert all("new_text" in span for row in prediction_rows for span in row["spans"])
    minimal = [{**row, "spans": [{k: v for k, v in span.items() if k != "text"}
                                  for span in row["spans"]]} for row in prediction_rows]
    _, _, minimal_diagnostics = native.join(ground_truth, native.load_predictions(minimal))
    assert minimal_diagnostics == official

    def size(rows):
        return sum(len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode()) + 1
                   for row in rows)

    return {
        "official_native_match": {"gold": gold_total, "detected": gold_detected,
                                  "recall": gold_detected / gold_total, "threshold": native.MATCH_THRESHOLD},
        "strict_text_range_comparison": coverage,
        "first_gold_line_with_all_detected_but_incomplete_single_ranges": example_lines,
        "prediction_artifact_original_text_fields": original_text_copies,
        "prediction_units_with_original_text": prediction_units_with_original_text,
        "projection_same_native_match": {"before_bytes": size(prediction_rows),
                                         "without_original_text_bytes": size(minimal)},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_evaluator", type=Path)
    parser.add_argument("ground_truth", type=Path)
    parser.add_argument("predictions", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.official_evaluator))
    from synthesis_evaluation import native
    from synthesis_evaluation.types import labels_match

    result = inspect(native, labels_match, read_jsonl(args.ground_truth), read_jsonl(args.predictions))
    print(json.dumps(result, indent=2, sort_keys=True))
