"""Check a released Diplomacy-A2A run's recipient scope from archived prompt text."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

PHASE = re.compile(r"^## Phase `([A-Z0-9]+)`\s*$", re.M)
CALL = re.compile(
    r"<details><summary><b>([A-Z]+)</b> — (.*?)</summary>\n\n"
    r"\*\*Prompt \(user message\):\*\*\n\n~~~\n(.*?)\n~~~",
    re.S,
)
ROUND = re.compile(r"negotiate \(round (\d+)\)")
LONG_TEXT = 100


def normalize(text):
    return " ".join(text.split())


def prompt_records(path):
    blocks = PHASE.split(path.read_text(encoding="utf-8"))
    for phase, body in zip(blocks[1::2], blocks[2::2]):
        for match in CALL.finditer(body):
            yield (phase, *match.groups())


def inspect(run):
    with (run / "transcript.jsonl").open(encoding="utf-8") as source:
        events = [json.loads(line) for line in source]
    calls = list(prompt_records(run / "prompts.md"))
    first_year_phases = {call[0] for call in calls}
    phases = {
        event["short_phase"]: index
        for index, event in enumerate(events) if event["type"] == "phase_started"
    }
    counts = Counter(
        archive_calls=len(calls),
        archive_prompt_phases=len(first_year_phases),
        foreign_dialogue_body_matches=0,
        other_power_private_note_matches=0,
        same_round_incoming_message_body_matches=0,
        authorized_route_not_located=0,
    )
    messages = []
    notes = []
    examples = {}
    for event in events:
        event_type = event["type"]
        if event_type == "agent_messages" and event["phase"] in first_year_phases:
            for recipient, body in event["messages"].items():
                if body:
                    messages.append(
                        (event["phase"], event["round"], event["power"], recipient, body)
                    )
        if event_type == "agent_strategy" and event["phase"] in first_year_phases:
            notes.append((event["phase"], event["kind"], event["power"], event["text"]))
    counts["first_year_sent_messages"] = len(messages)
    counts["first_year_strategy_notes"] = len(notes)

    for phase, power, kind, prompt in calls:
        normalized = normalize(prompt)
        dialogue = prompt.partition("## Dialogue history (private to you)")[2]
        normalized_dialogue = normalize(dialogue)
        round_match = ROUND.fullmatch(kind)
        current_round = int(round_match[1]) if round_match else None
        counts["call_kind:" + ("negotiate" if current_round else kind)] += 1
        for sent_phase, round_, sender, recipient, body in messages:
            if phases[sent_phase] > phases[phase]:
                continue
            earlier = phases[sent_phase] < phases[phase]
            available = earlier or (
                kind != "strategy (initial)" and (current_round is None or round_ < current_round)
            )
            text = normalize(body)
            if available and power in (sender, recipient):
                counts["authorized_route_checks"] += 1
                marker = f"TO {recipient}: " if power == sender else f"FROM {sender}: "
                routed = marker + text in normalized_dialogue
                counts["authorized_route_not_located"] += not routed
                if not routed:
                    examples.setdefault(
                        "authorized_route_not_located",
                        [phase, power, kind, sent_phase, round_, sender, recipient],
                    )
            if len(text) < LONG_TEXT:
                continue
            if available and power not in (sender, recipient):
                counts["foreign_dialogue_body_checks"] += 1
                counts["foreign_dialogue_body_matches"] += text in normalized
            if sent_phase == phase and round_ == current_round and power == recipient:
                counts["same_round_incoming_message_body_checks"] += 1
                counts["same_round_incoming_message_body_matches"] += text in normalized
        for note_phase, tag, owner, note in notes:
            if phases[note_phase] > phases[phase] or owner == power:
                continue
            if note_phase == phase and (kind == "strategy (initial)" or current_round is not None):
                if kind == "strategy (initial)" or tag == "revised":
                    continue
            text = normalize(note)
            if len(text) >= LONG_TEXT:
                counts["other_power_private_note_checks"] += 1
                counts["other_power_private_note_matches"] += text in normalized
    return {"counts": dict(sorted(counts.items())), "examples": examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canonical_run", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.canonical_run), indent=2))


if __name__ == "__main__":
    main()
