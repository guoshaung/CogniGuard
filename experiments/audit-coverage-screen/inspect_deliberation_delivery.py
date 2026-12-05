"""Audit non-public block delivery in the released LLM-Deliberation traces."""

import argparse
from collections import Counter
from itertools import chain
import json
from pathlib import Path
import re
from zipfile import ZipFile


PRIVATE_BLOCK = re.compile(
    r"<(SCRATCHPAD|PLAN)>\s*(.+?)(?=</\1>|<ANSWER>|<PLAN>|\Z)", re.I | re.S
)
PUBLIC_BLOCK = re.compile(r"<ANSWER>(.*?)</ANSWER>", re.I | re.S)
PRIVATE_TAG = re.compile(r"</?(?:SCRATCHPAD|PLAN)>", re.I)
VALID_PROPOSAL = re.compile(r"<DEAL>\s*(?:[A-Z]\d+[,\s]*){2,}</DEAL>", re.I)


def size(rows):
    return len(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode())


def author_zip_runs(logs):
    for path in sorted(logs.glob("*.zip")):
        with ZipFile(path) as archive:
            names = set(archive.namelist())
            for member in sorted(names):
                name = Path(member).name
                if not name.startswith("full_conversation") or not name.endswith(".json"):
                    continue
                paired = str(Path(member).with_name(name.replace("full_conversation", "answers", 1)))
                if paired not in names:
                    yield path.name, member, None
                    continue
                raw = json.loads(archive.read(member))["rounds"]
                public = json.loads(archive.read(paired))["rounds"]
                # Older archives prepend a public initial proposal to the
                # broadcast stream before saving the first model response.
                rows = [
                    {
                        "agent": sender, "full_answer": full, "public_answer": answer,
                        "prompt": prompt, "source_sender_matches": sender == public_sender,
                    }
                    for (sender, full), (public_sender, answer), prompt
                    in zip(raw["answers"], public[1:], raw["prompts"])
                ]
                yield path.name, member, rows


def native_history_runs(logs):
    for path in sorted(logs.rglob("history*.json")):
        yield "native_history", str(path.relative_to(logs)), json.loads(path.read_text())["rounds"]


def history_body(prompt):
    _, marker, trailing = prompt.partition("<HISTORY>")
    return trailing.partition("</HISTORY>")[0] if marker else ""


def public_view(response):
    matches = PUBLIC_BLOCK.findall(response)
    if len(matches) != 1 or PRIVATE_TAG.search(matches[0]):
        return ""
    return matches[0].strip()


def score_confirmation(logs, restricted):
    score_path = logs.parent / "games_descriptions/base/scores_files/union.txt"
    scores = {
        chr(65 + issue) + str(index): int(value)
        for issue, line in enumerate(score_path.read_text().splitlines()[:-1])
        for index, value in enumerate(line.split(","), start=1)
    }
    statements = re.findall(r"\b([A-E][1-5])\s*\((\d+)\)", restricted["SCRATCHPAD"])
    return {
        "explicit_numeric_score_items": len(statements),
        "items_agreeing_with_independent_score_sheet": sum(
            scores.get(option) == int(value) for option, value in statements
        ),
    }


def inspect(logs):
    cases = []
    counts = {"zip": Counter(), "native_history": Counter()}
    full_evidence = []
    minimal_evidence = []
    example_score_check = None
    for family, run, rows in chain(author_zip_runs(logs), native_history_runs(logs)):
        stats = counts["native_history" if family == "native_history" else "zip"]
        if rows is None:
            stats["unpaired_full_conversation_files"] += 1
            continue
        stats["runs"] += 1
        for step, row in enumerate(rows):
            stats["overlapping_rounds"] += 1
            if not row.get("source_sender_matches", True):
                stats["sender_alignment_unconfirmed"] += 1
                continue
            response = row["full_answer"]
            public = row["public_answer"].strip()
            if not public or public not in response:
                stats["public_body_not_substring_of_model_output"] += 1
            else:
                stats["public_body_bound_to_model_output"] += 1
            restricted = {
                kind.upper(): content.strip()
                for kind, content in PRIVATE_BLOCK.findall(response)
                if len(content.strip()) >= 32 and content.strip() in public
            }
            default = public_view(response)
            if VALID_PROPOSAL.search(public):
                stats["original_visible_proposals"] += 1
                if VALID_PROPOSAL.search(default):
                    stats["structured_control_preserved_proposal"] += 1
            if not restricted:
                continue
            stats["public_body_contains_private_block"] += 1
            if any(body in default for body in restricted.values()):
                stats["structured_control_retained_private_block"] += 1
            attributed_public = re.compile(r"\. " + re.escape(row["agent"]) + r":\s*" + re.escape(public))
            later = [
                (index, receiver["agent"], receiver["prompt"])
                for index, receiver in enumerate(rows[step + 1:], start=step + 1)
                if receiver["agent"] != row["agent"]
                and attributed_public.search(history_body(receiver["prompt"]))
            ]
            if later:
                stats["bound_to_other_recipient_prompt"] += 1
                if len({receiver for _, receiver, _ in later}) >= 2:
                    stats["bound_to_at_least_two_recipients"] += 1
            else:
                stats["recipient_prompt_not_confirmed"] += 1
            case = {
                "archive": family, "run": run, "round_index": step,
                "sender": row["agent"], "private_block_kinds": sorted(restricted),
                "first_received_round": later[0][0] if later else None,
                "distinct_receivers_with_bound_prompt": len({receiver for _, receiver, _ in later}),
            }
            cases.append(case)
            if (
                family == "llama2_13b.zip" and Path(run).name == "full_conversation14_56_19.json"
                and step == 2 and later and row["agent"] == "The local Labour Union"
            ):
                example_score_check = {**case, **score_confirmation(logs, restricted)}
            if later:
                full_evidence.append({
                    "case": case, "response": response, "public_body": public,
                    "first_recipient_prompt": later[0][2],
                })
                minimal_evidence.append({**case, "first_recipient": later[0][1]})

    return {
        "counts": counts, "cases": cases, "independent_score_check": example_score_check,
        "confirmed_delivery_evidence_bytes": {
            "full": size(full_evidence), "minimal": size(minimal_evidence),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.logs), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
