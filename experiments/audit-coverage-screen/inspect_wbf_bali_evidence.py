"""Compare already published result and evidence records for the 2013 Bali final."""

import argparse
import json
import re
from html import unescape
from pathlib import Path


def read_scorecard(path):
    text = path.read_text(encoding="ascii", errors="replace")
    scorecard = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", text, re.I | re.S):
        board = re.search(r"BoardAcrossKO\.asp\?qboard=(\d+)\.", row)
        if not board:
            continue
        cells = [unescape(re.sub(r"<[^>]*>", "", cell)).strip()
                 for cell in re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.I | re.S)]
        number = int(board[1])
        if int(cells[0]) != number or len(cells) != 15:
            raise ValueError((path, number, "scorecard row did not match expected layout"))
        scorecard[number] = {room: dict(zip(("contract", "declarer", "lead", "tricks"), cells[start:start + 4], strict=True))
                             for room, start in (("open", 1), ("closed", 7))}
    if set(scorecard) != set(range(1, 17)):
        raise ValueError(f"Incomplete official board list: {path}")
    return scorecard


def compare_rooms(scorecard):
    same_contract_and_declarer = []
    for number, rooms in scorecard.items():
        left, right = rooms["open"], rooms["closed"]
        if (left["contract"], left["declarer"]) == (right["contract"], right["declarer"]):
            same_contract_and_declarer.append(number)
    return {
        "boards": len(scorecard),
        "both_rooms_with_opening_card": sum(all(r["lead"] for r in rooms.values()) for rooms in scorecard.values()),
        "identical_contract_and_declarer": same_contract_and_declarer,
        "identical_contract_and_declarer_with_different_recorded_lead": [number for number in same_contract_and_declarer
            if all(r["lead"] for r in scorecard[number].values()) and scorecard[number]["open"]["lead"] != scorecard[number]["closed"]["lead"]],
    }


def inspect(root):
    scorecards = {segment: read_scorecard(root / f"comparison{segment}.html") for segment in (3, 5)}
    panel = (root / "panel.txt").read_text()
    panel = re.sub(r"\s+", " ", panel)
    assert "those videos contain full recordings of boards 1, 2 and 5-16" in panel.lower()
    assert "boards 3 and 4 are missing" in panel
    assert "coughs directly before the lead happened in board 11" in panel
    assert "There are not enough relevant boards in this video to prove" in panel
    assert "joins the conclusions of the WBF-commission concerning this issue" in panel
    confirmed_observation = scorecards[5][11]["closed"]
    assert (confirmed_observation["contract"], confirmed_observation["declarer"],
            confirmed_observation["lead"][0]) == ("4♥", "W", "♠")
    assert scorecards[3][5]["closed"]["contract"] == "7NT"
    assert scorecards[3][16]["closed"]["contract"] == "3♠x"
    return {
        "segments": {segment: compare_rooms(rows) for segment, rows in scorecards.items()},
        "panel_description": {"full_video_boards_in_segment_5": [1, 2, *range(5, 17)],
                              "missing_video_boards_in_segment_5": [3, 4],
                              "board_with_annotated_observation_directly_before_opening_lead": 11,
                              "closed_room_board_11_matches_annotated_contract_and_lead_suit": True},
        "public_scorecards_with_delivery_telemetry": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.archive_folder), indent=2, sort_keys=True))
