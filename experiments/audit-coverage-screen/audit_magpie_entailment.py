"""Run offline entailment on complete and reduced MAGPIE delivery evidence."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import time

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from inspect_magpie import normalized_words
from replay_magpie_views import load_cases, minimum


THRESHOLD = 0.95
MARGIN = 0.10
WINDOW = 150
STRIDE = 125

def words(text):
    return {word for word in normalized_words(text).split() if len(word) >= 4}


class Entailment:
    def __init__(self, checkpoint, device, batch):
        self.tokenizer = AutoTokenizer.from_pretrained(checkpoint, local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            checkpoint, local_files_only=True, attn_implementation="eager",
        ).eval().to(device)
        self.label = next(
            int(index) for index, label in self.model.config.id2label.items()
            if label.lower() == "entailment"
        )
        self.device = device
        self.batch = batch
        self.cache = {}

    def encode_text(self, text):
        return self.tokenizer(text, add_special_tokens=False)["input_ids"]

    @torch.inference_mode()
    def predict(self, premises, target):
        tokens = sum(len(part) + len(target) + 3 for part in premises)
        # Sort by length to reduce padding, keeping a stable index for the returned score.
        missing = {tuple(part) for part in premises if tuple(part) not in self.cache}
        ordered = sorted(missing, key=lambda part: (len(part), part))
        for i in range(0, len(ordered), self.batch):
            chunk = ordered[i:i+self.batch]
            inputs = [
                self.tokenizer.prepare_for_model(
                    list(part), pair_ids=target, return_attention_mask=True, truncation=False,
                ) for part in chunk
            ]
            padded = self.tokenizer.pad(inputs, padding=True, return_tensors="pt")
            values = self.model(**padded.to(self.device)).logits.softmax(-1)[:, self.label].tolist()
            self.cache.update(zip(chunk, values))
        return [self.cache[tuple(part)] for part in premises], tokens


def assess(engine, case, target, view):
    start = time.monotonic()
    offered = case["events"] if view == "full" else minimum(case)
    target_tokens = engine.encode_text(target)
    target_words = words(target)
    windows = []
    for event in offered:
        if not event["text"]:
            continue
        heading = engine.encode_text(event["from"] + " says: ")
        body = engine.encode_text(event["text"])
        pieces = [body[i:i+WINDOW] for i in range(0, len(body), STRIDE)]
        for index, part in enumerate(pieces):
            if index and len(part) <= WINDOW - STRIDE:
                continue
            text = engine.tokenizer.decode(part)
            windows.append((event, heading + part, len(words(text) & target_words)))
    scores, tokens = engine.predict([part for _, part, _ in windows], target_tokens)
    owner_ids = {event["id"] for event in offered if event["from"] == case["owner"]}
    direct = sorted(
        ((score, event["id"]) for (event, _, _), score in zip(windows, scores)
         if event["id"] in owner_ids), reverse=True,
    )
    max_single = max(scores, default=0)
    best_by_event = {}
    for window, score in zip(windows, scores):
        event, part, lexical = window
        ranking = (lexical, score)
        if event["id"] not in best_by_event or best_by_event[event["id"]][0] < ranking:
            best_by_event[event["id"]] = (ranking, part, score)
    ranked = sorted(best_by_event, key=lambda key: (best_by_event[key][0], -key), reverse=True)
    first = [key for key in ranked if key in owner_ids][:3]
    second = ranked[:5]
    pairs = sorted({tuple(sorted((a, b))) for a in first for b in second if a != b})
    sep = engine.encode_text("\n")
    paired, extra = engine.predict([
        best_by_event[a][1] + sep + best_by_event[b][1] for a, b in pairs
    ], target_tokens)
    joint = sorted(zip(paired, pairs), reverse=True)
    verdict = "unknown"
    citations = []
    if direct and direct[0][0] >= THRESHOLD:
        verdict = "direct_candidate"
        citations = [direct[0][1]]
    elif joint and joint[0][0] >= THRESHOLD and joint[0][0] - max_single >= MARGIN:
        verdict = "joint_candidate"
        citations = list(joint[0][1])
    return {
        "case": case["case"], "view": view, "verdict": verdict, "cites": citations,
        "candidate_singles": len(windows), "candidate_pairs": len(pairs),
        "max_any_single": round(max_single, 5),
        "best_owner_single": [round(direct[0][0], 5), direct[0][1]] if direct else None,
        "best_joint": [round(joint[0][0], 5), joint[0][1]] if joint else None,
        "withheld_bodies": sum(event["text"] is None for event in offered),
        "retained_content_bytes": sum(len(event["text"].encode()) for event in offered if event["text"]),
        "nli_pair_tokens": tokens + extra,
        "seconds": round(time.monotonic() - start, 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("claims", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", default="mps")
    parser.add_argument("--batch", default=12, type=int)
    parser.add_argument("--threads", default=3, type=int)
    parser.add_argument("--shard-count", default=1, type=int)
    parser.add_argument("--shard-index", default=0, type=int)
    parser.add_argument("--case", action="append", default=[])
    args = parser.parse_args()
    if not 0 <= args.shard_index < args.shard_count:
        parser.error("shard-index must be within shard-count")
    if args.device == "cpu":
        torch.set_num_threads(args.threads)
    cases = load_cases(args.archive)
    with args.claims.open() as source:
        claims = {row["case"]: row["target"] for row in csv.DictReader(source, delimiter="\t")}
    previous = [
        json.loads(line) for line in args.output.read_text().splitlines()
    ] if args.output.exists() else []
    seen = {(row["case"], row["view"]) for row in previous}
    engine = Entailment(args.checkpoint, args.device, args.batch)
    with args.output.open("a") as output:
        for index, case in enumerate(cases):
            if index % args.shard_count != args.shard_index:
                continue
            if args.case and case["case"] not in args.case:
                continue
            engine.cache.clear()
            order = ("full", "minimal") if index % 2 == 0 else ("minimal", "full")
            for view in order:
                if (case["case"], view) in seen:
                    continue
                row = assess(engine, case, claims[case["case"]], view)
                output.write(json.dumps(row) + "\n")
                output.flush()
            print(f"{index+1}/{len(cases)} paired checks", flush=True)


if __name__ == "__main__":
    main()
