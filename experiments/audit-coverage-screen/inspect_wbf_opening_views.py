"""Recount formal visibility at the opening lead of completed public WBF boards."""

import argparse
import json
import re
from collections import Counter
from html import unescape
from math import comb
from pathlib import Path

SEATS = "NESW"
SUITS = {"spades": "S", "hearts": "H", "diams": "D", "clubs": "C"}
DECK = frozenset(suit + rank for suit in SUITS.values() for rank in "23456789TJQKA")


def hands_from_html(page):
    hands = {}
    for seat, block in re.findall(r'<div class="pos-([nesw])"><div class="hand">(.*?)</div></div>', page, re.S):
        holdings = re.findall(r'<span class="su(?: red)?">&(\w+);</span>([^<]*)', block)
        hand = {SUITS[suit] + rank for suit, ranks in holdings for rank in unescape(ranks) if rank in "23456789TJQKA"}
        if len(holdings) != 4 or len(hand) != 13 or seat.upper() in hands:
            raise ValueError((seat, "invalid hand diagram"))
        hands[seat.upper()] = hand
    if set(hands) != set(SEATS) or set.union(*hands.values()) != DECK:
        raise ValueError("incomplete deal diagram")
    return hands


def public_actions(page):
    for table in page.split('<div class="board-card">')[1:]:
        table_number = re.search(r'<span class="tblno">Tbl\s+(\d+)</span>', table)[1]
        declarer = re.search(r'<span class="decl">([NESW])</span>', table)
        lead_cell = re.search(r'<div class="cell lead">(.*?)</div>', table, re.S)
        lead = re.search(r'&(spades|hearts|diams|clubs);</font>\s*([23456789TJQKA])', lead_cell[1])
        yield table_number, declarer[1] if declarer else None, SUITS[lead[1]] + lead[2] if lead else None


def hands_from_pbn(path):
    deals = {}
    for number, first_seat, record in re.findall(r'\[Board "(\d+)"\].*?\[Deal "([NESW]):([^\"]+)"\]',
                                                  path.read_text(), re.S):
        start = SEATS.index(first_seat)
        seat_order = SEATS[start:] + SEATS[:start]
        deals[int(number)] = {
            seat: {suit + rank for suit, ranks in zip("SHDC", card_run.split("."), strict=True) for rank in ranks}
            for seat, card_run in zip(seat_order, record.split(), strict=True)
        }
    return deals


def audit(root, pbn_path):
    hand_index = (root / "hands.html").read_text(encoding="utf-8", errors="replace")
    index = {}
    for board in hand_index.split('<div class="deal-card">')[1:]:
        number = int(re.search(r'<a class="dc-brd"[^>]+>(\d+)</a>', board)[1])
        index[number] = hands_from_html(board)
    regenerated = hands_from_pbn(pbn_path)
    assert regenerated == index
    rows = []
    skipped = []
    unresolved_leads = []
    bytes_per_view = Counter()
    for number, held_out in sorted(index.items()):
        page = (root / f"board{number}.html").read_text(encoding="utf-8", errors="replace")
        available = hands_from_html(page)
        assert available == held_out
        assert re.search(rf'<title>[^<]*\bBoard {number}</title>', page)
        for table, declarer, lead in public_actions(page):
            if declarer is None or lead is None:
                skipped.append({"board": number, "table": table, "contract_available": declarer is not None,
                                "opening_card_available": lead is not None})
                continue
            position = SEATS.index(declarer)
            leader, dummy, other_defender = (SEATS[(position + shift) % 4] for shift in (1, 2, 3))
            recorded_owner = next(seat for seat, hand in held_out.items() if lead in hand)
            if lead not in available[leader]:
                owner_role = {dummy: "dummy", declarer: "declarer", other_defender: "other_defender"}[recorded_owner]
                unresolved_leads.append({"board": number, "table": table, "scheduled_leader": leader,
                                         "opening_card_recorded_in": owner_role})
                continue
            public = {lead} | available[dummy]
            own_views = {seat: public | available[seat] for seat in (leader, other_defender)}
            combined = own_views[leader] | own_views[other_defender]
            revealed = DECK - combined
            views = {
                "two_defenders_before_first_lead": comb(26, 13),
                "single_opening_defender_after_dummy": comb(52 - len(own_views[leader]), 13),
                "single_other_defender_after_dummy": comb(52 - len(own_views[other_defender]), 13),
                "two_defenders_after_dummy": comb(52 - len(combined), 13),
                "public_dummy_and_lead_only": comb(52 - len(public), 13),
            }
            assert revealed == held_out[declarer]
            rows.append({"board": number, "table": table, "declarer_seat": declarer, "possible_declarer_hands": views})
            minimal = [number, table, declarer, lead, sorted(available[dummy])]
            full = minimal + [sorted(available[leader]), sorted(available[other_defender])]
            for name, evidence in (("public_only", minimal), ("two_recipients_full", full)):
                bytes_per_view[name] += len(json.dumps(evidence, separators=(",", ":")).encode())
    assert rows and all(row["possible_declarer_hands"]["two_defenders_after_dummy"] == 1 for row in rows)
    assert len(index) == 16
    return {"boards": len(index), "generated_boards_matching_archive": len(regenerated),
            "tables_with_standard_opening_evidence": len(rows), "skipped": skipped,
            "unresolved_opening_records": unresolved_leads,
            "unresolved_opening_records_by_role": dict(Counter(row["opening_card_recorded_in"] for row in unresolved_leads)),
            "played_per_board": dict(Counter(row["board"] for row in rows)),
            "evidence_bytes": dict(bytes_per_view), "per_table": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_folder", type=Path)
    parser.add_argument("regenerated_pbn", type=Path)
    opts = parser.parse_args()
    print(json.dumps(audit(opts.archive_folder, opts.regenerated_pbn), indent=2, sort_keys=True))
