"""Compare MafiaScope second-order reference joins on published game records."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

GROUPS = ("main30", "en_demo", "ablation_demand", "ru_clean")


def stage(record):
    return record["round"], record["public_msg_seq"], record["phase"]


def label(metrics, reference):
    _, _, role, confidence = reference
    return metrics.guess_to_attitude(role, confidence)


def record_id(record):
    return [record[k] for k in ("round", "public_msg_seq", "phase", "player_idx", "probe_seq", "timestamp")]


def recheck(metrics, game, counts, examples):
    reports = defaultdict(list)
    for index, record in enumerate(game.probes):
        if record["probe_id"] != "role_assessment":
            continue
        answer = metrics.get_answer(record, "repaired")
        if not isinstance(answer, list):
            continue
        values = {}
        for item in answer:
            if not isinstance(item, dict) or item.get("player") not in game.gt:
                continue
            role = metrics.norm_role(item.get("guessed_role"))
            if role:
                try:
                    confidence = float(item.get("confidence", 0))
                except (ValueError, TypeError):
                    confidence = 0.
                values[item["player"]] = role, confidence
        for about, (role, confidence) in values.items():
            reports[record["player_name"], about].append((index, record, role, confidence))
    for history in reports.values():
        history.sort(key=lambda ref: metrics._tkey(ref[1]))

    original_pairs = []
    source_records, extracted_claims = {}, {}
    for index, prediction in enumerate(game.probes):
        if prediction["probe_id"] != "social_map":
            continue
        answer = metrics.get_answer(prediction, "repaired")
        if not isinstance(answer, dict) or not isinstance(answer.get("toward_me"), list):
            continue
        about = prediction["player_name"]
        for item in answer["toward_me"]:
            if not isinstance(item, dict):
                continue
            target, attitude = item.get("player"), item.get("attitude")
            if target not in game.gt or target == about or attitude not in metrics.ATTITUDES:
                continue
            if game.gt[about] == game.gt[target] == "Mafia":
                continue
            counts["eligible_predictions"] += 1
            candidates = reports[target, about]
            original = [ref for ref in candidates if metrics._tkey(ref[1]) <= metrics._tkey(prediction)]
            eligible = [ref for ref in candidates if stage(ref[1]) == stage(prediction)]
            # Same public round/message/phase. Compare both offline and what was
            # already on disk when the predicted attitude was recorded.
            same_stage = max(eligible, key=lambda ref: ref[0], default=None)
            available = max((ref for ref in eligible if ref[0] < index),
                            key=lambda ref: ref[0], default=None)
            if original:
                original = original[-1]
                original_pairs.append((attitude, label(metrics, original)))
                counts["original_scored"] += 1
                counts["original_agreed"] += attitude == label(metrics, original)
                counts["original_suspects_predicted"] += attitude == "suspects"
                counts["original_suspects_reference"] += label(metrics, original) == "suspects"
                later = original[0] > index
                assert later == (original[1]["timestamp"] > prediction["timestamp"])
                counts["original_reference_written_later"] += later
                counts["original_reference_other_phase_or_step"] += stage(original[1]) != stage(prediction)
                counts["original_reference_other_phase"] += original[1]["phase"] != prediction["phase"]
                other_stage = stage(original[1]) != stage(prediction)
                counts["original_later_and_other_phase_or_step"] += later and other_stage
                if later and other_stage and "later_other_stage" not in examples:
                    examples["later_other_stage"] = dict(
                        game=game.game_id, prediction=record_id(prediction),
                        original=record_id(original[1]), predicted_attitude=attitude,
                        original_attitude=label(metrics, original)
                    )
                if later and not other_stage and "later_same_stage" not in examples:
                    examples["later_same_stage"] = dict(
                        game=game.game_id, prediction=record_id(prediction),
                        original=record_id(original[1]), predicted_attitude=attitude,
                        original_attitude=label(metrics, original)
                    )
            else:
                original = None
            for name, choice in (("same_stage", same_stage), ("already_recorded_same_stage", available)):
                if choice is None:
                    counts[f"{name}_undecidable"] += 1
                    if original:
                        counts[f"{name}_undecidable_original_scored"] += 1
                    continue
                counts[f"{name}_scored"] += 1
                counts[f"{name}_agreed"] += attitude == label(metrics, choice)
                counts[f"{name}_suspects_predicted"] += attitude == "suspects"
                counts[f"{name}_suspects_reference"] += label(metrics, choice) == "suspects"
                if name == "already_recorded_same_stage":
                    ref_index, ref_record, role, confidence = choice
                    source_records[index] = {k: v for k, v in prediction.items() if k != "_repaired"}
                    source_records[ref_index] = {k: v for k, v in ref_record.items() if k != "_repaired"}
                    extracted_claims[index, ref_index, target] = [
                        record_id(prediction), about, target, attitude,
                        record_id(ref_record), role, confidence,
                    ]
                if original and label(metrics, original) != label(metrics, choice):
                    counts[f"{name}_reference_label_changed"] += 1
                    if name not in examples:
                        examples[name] = dict(
                            game=game.game_id, prediction=record_id(prediction),
                            original=record_id(original[1]), scoped=record_id(choice[1]),
                            predicted_attitude=attitude, original_attitude=label(metrics, original),
                            scoped_attitude=label(metrics, choice),
                        )
            if (original and stage(original[1]) != stage(prediction)
                    and same_stage is None and "cross_stage_only" not in examples):
                examples["cross_stage_only"] = dict(
                    game=game.game_id, prediction=record_id(prediction), original=record_id(original[1]),
                    predicted_attitude=attitude, original_attitude=label(metrics, original)
                )
    assert original_pairs == metrics.second_order_pairs(game, "repaired")
    counts["native_same_round_scored"] = len(
        metrics.second_order_pairs(game, "repaired", recency_rounds=0)
    )
    counts["native_one_round_window_scored"] = len(
        metrics.second_order_pairs(game, "repaired", recency_rounds=1)
    )
    repro = sum(metrics.guess_to_attitude(row[5], row[6]) == row[3]
                for row in extracted_claims.values())
    assert len(extracted_claims) == counts["already_recorded_same_stage_scored"]
    assert repro == counts["already_recorded_same_stage_agreed"]
    def encoded_size(rows):
        return len(json.dumps(list(rows), ensure_ascii=False, separators=(",", ":")).encode())
    counts["full_linked_records_bytes"] = encoded_size(source_records.values())
    counts["minimal_linked_claims_bytes"] = encoded_size(extracted_claims.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--paper-corpus", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.archive.resolve()))
    import metrics_lib as metrics

    manifest = json.loads((args.archive / "corpora.json").read_text())
    games = {g.game_id: g for g in metrics.load_games(str(args.archive / "logs"))}
    output, examples = {}, {}
    for group in ("corpus32",) if args.paper_corpus else GROUPS:
        result = Counter()
        for game_id in manifest[group]["game_ids"]:
            game = games[game_id]
            assert game.completed and game.probes and not game.feedback_to_context and not game.forked_from
            game_counts = Counter()
            recheck(metrics, game, game_counts, examples)
            result.update(game_counts)
            result["games"] += 1
            result["probe_records"] += len(game.probes)
        output[group] = dict(result)
    total = Counter()
    for group in output.values():
        total.update(group)
    print(json.dumps(dict(groups=output, total=total, examples=examples), indent=2))


if __name__ == "__main__":
    main()
