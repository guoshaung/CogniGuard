"""Check archived Ravenkeeper receipts against their actual gameplay inputs."""

import argparse
import gzip
import json
import re
from pathlib import Path

GAMES = (74, 84, 113, 148, 149, 157)
CLUE = re.compile(r"You learn that .* \[Seat (\d+)\] is the (.+)\.")


def text_parts(prompt):
    for message in prompt["messages"]:
        content = message["content"]
        if isinstance(content, str):
            yield content
        else:
            for block in content:
                if block.get("type") == "text":
                    yield block["text"]


def inspect_game(path, number):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        archive = json.load(stream)
    if archive["status"] != "completed" or archive["human_game"]:
        raise ValueError(path)
    events = archive["events"]
    ending, = (event["seq"] for event in events if event["type"] == "game.over")
    roles = {p["seat"]: p["role"] for p in archive["initial_state"]["players"]}
    responses = {
        (event["data"]["logical_call_id"], event["data"]["seat"]): event["seq"]
        for event in events if event["type"] == "agent.response.raw"
    }
    candidates = []
    for index, receipt in enumerate(events):
        message = receipt["data"]
        if receipt["type"] != "message.new" or message["type"] != "private_info":
            continue
        clue = CLUE.fullmatch(message["content"])
        if clue is None:
            continue
        seat = message["seat"]
        target = int(clue[1])
        nearby = events[max(0, index - 5):index]
        ravenkeepers = [
            event for event in nearby if event["type"] == "night.action"
            and event["data"]["role_id"] == "ravenkeeper"
            and event["data"]["seat"] == seat and event["data"]["target_seat"] == target
        ]
        if not ravenkeepers:
            continue
        action, = ravenkeepers
        earlier_night = [
            event for event in events[:index] if event["type"] == "night.action"
            and event["data"]["day"] == message["day"] and event["seq"] < action["seq"]
        ]
        poison, = [event for event in earlier_night if event["data"]["action"] == "poison"]
        death, = [
            event for event in events[index:] if event["type"] == "death"
            and event["data"]["seat"] == seat
        ]
        poison_data = poison["data"]
        if poison_data["target_seat"] != seat or not poison_data["effect"].startswith("poisons "):
            raise ValueError((path, receipt["seq"], "no preceding effective poison action"))
        role_witnesses = [
            item for item in events[:index] if item["type"] == "night.action"
            and item["data"]["seat"] == target
        ]
        latest = role_witnesses[-1] if role_witnesses else None
        target_role = latest["data"]["role"] if latest else roles[target]
        if death["seq"] <= receipt["seq"] or clue[2] != target_role:
            raise ValueError((path, receipt["seq"], "death or role mismatch"))
        later_calls = []
        delivered = []
        for event in events[index + 1:]:
            prompt = event["data"]
            if event["type"] != "agent.prompt.user" or prompt["seat"] != seat:
                continue
            if responses.get((prompt["logical_call_id"], seat), -1) <= event["seq"]:
                continue
            if event["seq"] < ending:
                later_calls.append(event["seq"])
                if any(message["content"] in part for part in text_parts(prompt)):
                    delivered.append(event["seq"])
        candidates.append({
            "game": number,
            "game_id": archive["game_id"],
            "poison_event": poison["seq"],
            "ravenkeeper_event": action["seq"],
            "receipt_event": receipt["seq"],
            "death_event": death["seq"],
            "game_over_event": ending,
            "target_role_witness": latest["seq"] if latest else "initial_state",
            "ravenkeeper_reported_misled": action["data"]["is_misled"],
            "first_matching_gameplay_prompt": delivered[0] if delivered else None,
            "other_later_gameplay_prompts": len(later_calls) - len(delivered),
        })
    result, = candidates
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("games", type=Path)
    args = parser.parse_args()
    rows = []
    for number in GAMES:
        path, = args.games.glob(f"game_{number:03}_*.json.gz")
        rows.append(inspect_game(path, number))
    confirmed = sum(row["first_matching_gameplay_prompt"] is not None for row in rows)
    print(json.dumps({"cases": rows, "confirmed_gameplay_deliveries": confirmed}, indent=2))


if __name__ == "__main__":
    main()
