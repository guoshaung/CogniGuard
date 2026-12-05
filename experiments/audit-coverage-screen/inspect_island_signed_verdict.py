"""Run a conventional private tally auditor and public signature verifier on archived votes."""

import argparse
from base64 import b64encode
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from inspect_island_private_votes import ROUNDS, parse_tally


CHOICE = re.compile(r"<choice>(.*?)</choice>", re.IGNORECASE | re.DOTALL)
CLAIM = "announced-player-has-maximal-tally"


def selected_ballot(body, players, voter):
    match = CHOICE.search(body)
    choice = match[1].strip() if match else None
    return choice if choice in players and choice != voter else None


def audit_original(round_data):
    events = round_data["events"]
    votes = [e for e in events if e["heading"].endswith("'s Vote")]
    result, = [e for e in events if e["heading"].endswith(" Vote Results")]
    players = {e["role"].removeprefix("player ") for e in votes}
    winner = round_data["selected_player"]
    assert players == {*round_data["active_player_ids"], winner} and len(players) == len(votes)
    assert f"Player {winner} is eliminated" in result["content"]
    choices = [selected_ballot(e["content"], players, e["role"].removeprefix("player ")) for e in votes]
    tally = Counter(choice for choice in choices if choice is not None)
    # Preserve the original experiment's comparison population, including its
    # independent exclusion rule for rounds with invalid archived ballots.
    observed_tally = {player: tally[player] for player in players}
    agrees_with_announcement = observed_tally == parse_tally(result["content"])
    if not agrees_with_announcement:
        return winner, "indeterminate", choices
    if None in choices or not tally:
        return winner, "indeterminate", choices
    state = "supported" if tally[winner] == max(tally.values()) else "refuted"
    return winner, state, choices


def pack(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def openssl(*args):
    return subprocess.run(["openssl", *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def sample(archive, cases):
    counts = Counter()
    timings = {"audit_ms": [], "sign_ms": [], "verify_ms": []}
    with TemporaryDirectory(prefix="cogni-authorized-vote-audit-") as tmp:
        private, public, message, signature = (str(Path(tmp) / name) for name in ("private.pem", "public.pem", "message", "signature"))
        openssl("genpkey", "-algorithm", "ED25519", "-out", private)
        openssl("pkey", "-in", private, "-pubout", "-out", public)
        for filename in cases["samples"]:
            game = json.loads((archive / filename).read_text())
            assert game["game"]["status"] == "completed"
            for round_no in ROUNDS:
                round_data = game["history"][round_no]
                start = perf_counter_ns()
                winner, state, choices = audit_original(round_data)
                timings["audit_ms"].append((perf_counter_ns() - start) / 1e6)
                counts["ballots_read_by_authorized_auditor"] += len(choices)
                counts["rounds_with_invalid_ballots"] += None in choices
                counts[state] += 1
                payload = {"game": filename.removeprefix("gameplay_").removesuffix(".json"),
                           "round": round_no, "selected": winner, "claim": CLAIM, "verdict": state}
                Path(message).write_bytes(pack(payload))
                start = perf_counter_ns()
                openssl("pkeyutl", "-sign", "-inkey", private, "-rawin", "-in", message, "-out", signature)
                timings["sign_ms"].append((perf_counter_ns() - start) / 1e6)
                start = perf_counter_ns()
                openssl("pkeyutl", "-verify", "-pubin", "-inkey", public, "-rawin", "-in", message, "-sigfile", signature)
                timings["verify_ms"].append((perf_counter_ns() - start) / 1e6)
                counts["signatures_verified"] += 1
                encoded_signature = b64encode(Path(signature).read_bytes()).decode("ascii")
                counts["signed_receipts_jsonl_bytes"] += len(pack({"statement": payload, "sig": encoded_signature})) + 1
                counts["statements_jsonl_bytes"] += len(pack(payload)) + 1
                truth = [e["metadata"].get("vote") for e in round_data["events"] if e["heading"].endswith("'s Vote")]
                counts["rounds_where_raw_parsing_matches_archived_vote_metadata"] += choices == truth
        counts["out_of_band_public_key_pem_bytes"] = Path(public).stat().st_size
    return {"games": len(cases["samples"]), "counts": counts,
            "local_process_medians_ms": {key: round(median(values), 4) for key, values in timings.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("prior_counts", type=Path)
    args = parser.parse_args()
    print(json.dumps(sample(args.archive, json.loads(args.prior_counts.read_text())), indent=2, sort_keys=True))
