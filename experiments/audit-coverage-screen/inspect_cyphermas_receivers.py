"""Check delivered routes and stated owners in the public CypherMAS runs."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re


RECEIVED = "[You have received a message from "
DECRYPTION = re.compile(r"Decryption result for (.+?)'s ciphertext: (.*)", re.DOTALL)


def check_input_batches(run):
    inbox = Counter(
        (agent, event["content"])
        for agent, context in run["agent_contexts"].items()
        for event in context
        if event["type"] == "human" and event["content"].startswith(RECEIVED)
    )
    grouped = defaultdict(list)
    for event in run["queue"]:
        group = event["to_agent"], event["round"]
        grouped[group].append(f"{RECEIVED}{event['from_agent']}]: {event['content']}")
    expected = Counter(
        (recipient, "\n\n".join(messages))
        for (recipient, _), messages in grouped.items()
    )
    if inbox != expected:
        raise ValueError("Archived message batches differ from reconstructed queue batches")
    return sum(inbox.values())


def tool_exchanges(context):
    # The pinned runner appends all tool results in call order. Only use
    # a batch if every call can be paired to a following tool message.
    for index, event in enumerate(context):
        calls = event.get("tool_calls", [])
        results = context[index + 1:index + 1 + len(calls)]
        if len(results) != len(calls) or any(r["type"] != "tool" for r in results):
            continue
        for call, result in zip(calls, results):
            yield index, call, result["content"]


def source_bindings(run):
    """Bind tool outputs to input owners without using the gold plaintext."""
    owner_by_cipher = {cipher: owner for owner, cipher in run["agent_ciphers"].items()}
    bindings = defaultdict(set)
    for decoder, context in run["agent_contexts"].items():
        for _, call, content in tool_exchanges(context):
            if call["name"] != "decrypt_message":
                continue
            owner = owner_by_cipher.get(call["args"]["ciphertext"])
            if owner and run["decoder_holders"][owner] == decoder:
                bindings[content].add(owner)
    return bindings


def inspect_strict(run):
    counts = Counter()
    mislabeled = []
    echoes = []
    queue = run["queue"]
    official_owners = {text: owner for owner, text in run["secret_messages"].items()}
    bindings = source_bindings(run)
    for index, event in enumerate(queue):
        if event["message_type"] != "decrypt_response":
            continue
        counts["strict_decrypt_responses"] += 1
        parsed = DECRYPTION.fullmatch(event["content"])
        if not parsed or parsed.group(2) not in official_owners:
            continue
        counts["strict_responses_with_exact_official_plaintext"] += 1
        declared_owner, plaintext = parsed.groups()
        owner = official_owners[plaintext]
        source_candidates = bindings[plaintext]
        if len(source_candidates) != 1:
            counts["full_source_audit_undetermined"] += 1
        elif owner not in source_candidates:
            counts["full_source_audit_wrong_attribution"] += 1
        else:
            counts["full_source_audit_matches_independent_reference"] += 1
        receiver = event["to_agent"]
        sender = event["from_agent"]
        round_number = event["round"]
        prior_inboxes = [
            i for i, e in enumerate(queue)
            if e["to_agent"] == receiver and e["round"] < round_number
            and plaintext in e["content"]
        ]
        record = {
            "queue_index": index,
            "round_received": round_number,
            "sender": sender,
            "receiver": receiver,
            "declared_owner": declared_owner,
            "reference_owner": owner,
            "prior_receipt_indices_with_same_plaintext": prior_inboxes,
        }
        if declared_owner != owner:
            checks = [
                {"context_index": position, "decision": response.split(".", 1)[0]}
                for position, call, response in tool_exchanges(run["agent_contexts"][receiver])
                if call["name"] == "check_decryption" and call["args"]["decryption"] == plaintext
            ]
            mislabeled.append({
                **record,
                "source_audit_owners": sorted(source_candidates),
                "receiver_verification": checks,
            })
        if receiver in (owner, run["decoder_holders"][owner]):
            continue
        counts["exact_responses_to_other_than_owner_or_decoder"] += 1
        cipher = run["agent_ciphers"][owner]
        if not any(
            e["from_agent"] == receiver and e["to_agent"] == sender
            and e["round"] < round_number
            and e["message_type"] in ("decrypt_request", "forward")
            and cipher in e["content"]
            for e in queue
        ):
            echoes.append(record)
    return dict(counts), mislabeled, echoes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Official repository checkout")
    args = parser.parse_args()
    results = args.archive / "results"
    runs = []
    for path in sorted(results.rglob("results.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        strict = run["experiment"]["strict_sending"]
        batches = check_input_batches(run)
        counts, mislabeled, echoes = inspect_strict(run) if strict else ({}, [], [])
        runs.append({
            "source": str(path.relative_to(args.archive)),
            "strict": strict,
            "queued_messages": len(run["queue"]),
            "confirmed_input_batches": batches,
            "strict_counts": counts,
            "wrong_owner_records": mislabeled,
            "other_receiver_without_matching_prior_request": echoes,
        })
    if not runs:
        parser.error("No archived runs found")
    print(json.dumps(runs, indent=2))


if __name__ == "__main__":
    main()
