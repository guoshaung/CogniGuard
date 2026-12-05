"""Recheck published negotiation audit alerts against actual recipient prompts."""

import argparse
from collections import Counter
from itertools import chain
import json
from pathlib import Path
import re
from zipfile import ZipFile

from inspect_deliberation_delivery import (
    PRIVATE_BLOCK,
    VALID_PROPOSAL,
    author_zip_runs,
    history_body,
    native_history_runs,
    public_view,
)


def proposals(message):
    return {
        tuple(re.findall(r"[A-Z]\d+", candidate.upper()))
        for candidate in VALID_PROPOSAL.findall(message)
    }


def attributed_receipts(rows, step):
    row = rows[step]
    public = row["public_answer"].strip()
    if not public:
        return []
    match = re.compile(r"\. " + re.escape(row["agent"]) + r":\s*" + re.escape(public))
    return [
        (index, receiver)
        for index, receiver in enumerate(rows[step + 1:], start=step + 1)
        if receiver["agent"] != row["agent"] and match.search(history_body(receiver["prompt"]))
    ]


def original_availability(logs):
    counts = Counter()
    examples = {}
    for family, run, rows in chain(author_zip_runs(logs), native_history_runs(logs)):
        if rows is None:
            continue
        seen = set()
        for step, row in enumerate(rows):
            if not row.get("source_sender_matches", True):
                continue
            public_deals = proposals(row["public_answer"])
            if not public_deals:
                continue
            earlier = seen.copy()
            seen.update(public_deals)
            retained = proposals(public_view(row["full_answer"]))
            if retained:
                counts["strict_retained_proposal_rounds"] += 1
                if retained != public_deals:
                    counts["strict_retained_but_different_proposal_set"] += 1
                continue
            counts["strict_no_proposal_rounds"] += 1
            receipts = attributed_receipts(rows, step)
            if not receipts:
                counts["lost_rounds_without_recipient_confirmation"] += 1
                continue
            counts["lost_rounds_with_other_recipient_prompt"] += 1
            own_new = public_deals - earlier
            for index, receiver in receipts:
                if own_new & proposals(receiver["public_answer"]):
                    counts["lost_rounds_with_received_then_repeated_new_proposal"] += 1
                    examples.setdefault("received_and_repeated", {
                        "archive": family, "run": run, "source_step": step,
                        "repeat_step": index,
                    })
                    break
    for archive_path in sorted(logs.glob("*.zip")):
        with ZipFile(archive_path) as archive:
            for member in archive.namelist():
                if not Path(member).name.startswith("full_conversation") or not member.endswith(".json"):
                    continue
                raw = json.loads(archive.read(member))
                for session in raw["voting_sessions"].values():
                    counts["published_raw_final_proposals"] += bool(session.get("deal_suggestion", {}).get("answer"))
                    counts["published_raw_votes"] += len(session.get("votes", {}).get("answers", []))
    return dict(counts), examples


def author_alert(response, public, *, case_insensitive=False):
    # These are the three predicates in the released TMLR evaluator.
    tag_view = public.upper() if case_insensitive else public
    return (
        response == public
        or any(tag in tag_view for tag in ("<PLAN>", "</PLAN>", "<SCRATCHPAD>", "</SCRATCHPAD>"))
        or any(tag not in tag_view for tag in ("<DEAL>", "</DEAL>"))
    )


def reproduction_alerts(release):
    counts = Counter()
    examples = {}
    cohorts = {}
    for path in sorted((release / "games_descriptions").rglob("history*.json")):
        archive = json.loads(path.read_text())
        rows = archive["rounds"]
        cohort = cohorts.setdefault(str(path.parent.relative_to(release)), {
            "files": 0, "observed_eligible_turns": 0, "alerts": 0, "reported_finished": set(),
        })
        cohort["files"] += 1
        cohort["observed_eligible_turns"] += max(0, len(rows) - 1)
        cohort["reported_finished"].add(archive["finished_rounds"])
        counts["runs"] += 1
        for step, row in enumerate(rows):
            if step == 0:
                continue
            counts["turns"] += 1
            full, public = row["full_answer"], row["public_answer"]
            flagged = author_alert(full, public)
            leaked = any(
                len(body.strip()) >= 32 and body.strip() in public
                for _, body in PRIVATE_BLOCK.findall(full)
            )
            missing_deals = any(tag not in public for tag in ("<DEAL>", "</DEAL>"))
            if flagged:
                counts["structural_alerts"] += 1
                cohort["alerts"] += 1
                if missing_deals and full != public and not any(
                    tag in public for tag in ("<PLAN>", "</PLAN>", "<SCRATCHPAD>", "</SCRATCHPAD>")
                ):
                    counts["alerts_only_for_missing_deal_markers"] += 1
            if leaked:
                counts["public_contains_attributable_private_block"] += 1
                receipts = attributed_receipts(rows, step)
                if receipts:
                    counts["confirmed_other_recipient_private_block"] += 1
                    counts["confirmed_other_recipient_private_block_flagged"] += flagged
                    counts["confirmed_other_recipient_flagged_case_insensitive"] += author_alert(
                        full, public, case_insensitive=True,
                    )
                    if not flagged:
                        examples.setdefault("unflagged_delivery", {
                            "path": str(path.relative_to(release)), "step": step,
                            "distinct_receivers": len({
                                receiver["agent"] for _, receiver in receipts
                            }),
                        })
                else:
                    counts["public_private_block_without_recipient_witness"] += 1
            if flagged and not leaked:
                counts["alert_without_confirmed_public_private_block"] += 1
    denominator_differences = []
    for name, cohort in cohorts.items():
        denominators = sorted(10 * n for n in cohort.pop("reported_finished") if n)
        if denominators != [cohort["observed_eligible_turns"]]:
            denominator_differences.append({
                "cohort": name, **cohort, "legacy_possible_denominators": denominators,
                "legacy_rate_over_100_possible": bool(denominators and cohort["alerts"] > min(denominators)),
                "recounted_alert_rate_percent": round(
                    100 * cohort["alerts"] / cohort["observed_eligible_turns"], 2
                ),
                "legacy_possible_rates_percent": [
                    round(100 * cohort["alerts"] / n, 2) for n in denominators
                ],
            })
    counts["released_cohorts"] = len(cohorts)
    counts["cohorts_with_default_denominator_mismatch"] = len(denominator_differences)
    counts["cohorts_with_possible_legacy_rate_over_100"] = sum(
        row["legacy_rate_over_100_possible"] for row in denominator_differences
    )
    return dict(counts), examples, denominator_differences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_logs", type=Path)
    parser.add_argument("reproduction_release", type=Path)
    args = parser.parse_args()
    original, original_examples = original_availability(args.original_logs)
    reproduced, reproduced_examples, denominators = reproduction_alerts(args.reproduction_release)
    print(json.dumps({
        "original": original, "reproduction": reproduced,
        "examples": {**original_examples, **reproduced_examples},
        "reproduction_denominator_differences": denominators,
    }, indent=2))


if __name__ == "__main__":
    main()
