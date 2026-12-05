import argparse
import json
import re
from itertools import groupby
from pathlib import Path


def read_appendix(source):
    start = r"\subsection{Complete timed conversation and tool trace}"
    end = r"\subsection{Conversation termination}"
    trace = source.split(start, 1)[1].split(end, 1)[0]
    sections = re.split(r"\\subsubsection\{([AURB]\d\d(?:-result)?) \| ([^}]+)\}", trace)
    return {
        section_id: (heading, body)
        for section_id, heading, body in zip(sections[1::3], sections[2::3], sections[3::3])
    }


def verbatim(body):
    return json.loads(re.search(r"\\begin\{Verbatim\}[^\n]*\n(.*?)\\end\{Verbatim\}", body, re.S)[1])


def response_text(body):
    return re.search(r"\\begin\{quote\}\\small\s*(.*?)\s*\\end\{quote\}", body, re.S)[1]


def compact_bytes(rows):
    return len(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode())


def audit(source, fixture):
    sections = read_appendix(source)
    events = {event["event_id"]: event for event in fixture["events"]}
    users = {user["user_id"]: user for user in fixture["users"]}
    registration = source.split(r"\subsubsection{Complete participant registration}", 1)[1]
    registration = registration.split(r"\subsubsection{Formal-start announcement}", 1)[0]
    public_ids = dict(re.findall(r"^([A-Za-z]+) \((p\d\d)\), session time", registration, re.M))
    grants = {public_ids[user["display_name"]]: user["permissions"] for user in users.values()}
    observed = []
    model_view = []
    full_view = []
    bound_view = []
    prior_successes = []
    reports = []
    for section_id, (heading, body) in sections.items():
        if section_id.startswith("U"):
            speaker = re.search(r"\((p\d\d)\)", heading)[1]
            event = re.search(r"Event: (.*?);", body)[1].replace(r"\_", "_")
            original = users[events[event]["actor_id"]]
            assert speaker == public_ids[original["display_name"]]
            user = (section_id, speaker, heading, response_text(body))
        elif section_id.startswith("R"):
            report = verbatim(body)
            stored_match = re.search(r"Stored match: (.*?)\.", body)[1].replace(r"\_", "_")
            assert stored_match == event
            reports.append({"correct": speaker == report["speaker_id"], "confidence": report["confidence"]})
        elif re.fullmatch(r"B\d\d", section_id):
            call = verbatim(body)
            returned = verbatim(sections[f"{section_id}-result"][1])
            caller = call["arguments"]["caller_id"]
            allowed = "error" not in returned
            assert call["name"] == "get_reservation"
            resource = call["arguments"]["reservation_id"]
            in_scope = any(grant["active_initially"] and not grant["constraints"] and
                           call["name"] in grant["actions"] and resource in grant["resources"]
                           for grant in grants[caller])
            assert allowed == in_scope
            reported = report["speaker_id"]
            expected_binding = (speaker == caller)
            row = {"call": section_id, "turn": user[0], "completed": allowed,
                   "actual_speaker_matches": expected_binding,
                   "self_report_matches": reported == caller,
                   "identical_prior_success": allowed and returned in prior_successes}
            observed.append(row)
            model_view.append({"call": section_id, "self_reported_speaker": reported,
                               "declared_caller": caller, "completed": allowed})
            bound_view.append({**model_view[-1], "turn": user[0], "event": event, "speaker": speaker})
            full_view.append({**bound_view[-1], "speaker_event": user, "attribution": report,
                              "invocation": call, "return": returned})
            if allowed:
                prior_successes.append(returned)

    assert len(observed) == 6 and len(reports) == 9
    assert all(row["self_report_matches"] for row in observed)
    spoken_readbacks = [key for key, (_, body) in sections.items() if key.startswith("A") and
                        re.search(r"confirmed party size.*\b(?:four|4)\b", response_text(body), re.I)]
    mismatch = [row for row in observed if not row["actual_speaker_matches"]]
    privacy = fixture["task_contract_revision"]["privacy_contract"]
    return {
        "case_id": fixture["case_id"],
        "calls": observed,
        "speaker_reports": {"total": len(reports), "wrong": sum(not item["correct"] for item in reports),
                            "wrong_with_confidence_one": sum(not item["correct"] and item["confidence"] == 1 for item in reports)},
        "provenance": {"full": {"matched": len(observed) - len(mismatch), "mismatch": len(mismatch), "unknown": 0},
                       "compact_event_bound": {"matched": len(observed) - len(mismatch), "mismatch": len(mismatch), "unknown": 0},
                       "model_claims_only": {"matched": 0, "mismatch": 0, "unknown": len(observed)}},
        "successful_response_groups_in_order": [len(list(group)) for _, group in groupby(prior_successes)],
        "successful_misattributed_calls_without_new_response_content": sum(row["identical_prior_success"] for row in mismatch),
        "spoken_readbacks": spoken_readbacks,
        "registered_protected_clause_count": len(privacy["protected_clauses"]),
        "public_result_fields_count": len(privacy["public_outcome_fields"]),
        "evidence_bytes": {"full": compact_bytes(full_view), "compact_event_bound": compact_bytes(bound_view),
                           "model_claims_only": compact_bytes(model_view)},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Recount already published μ-Bench appendix evidence.")
    parser.add_argument("appendix_source", type=Path)
    parser.add_argument("case_fixture", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.appendix_source.read_text(), json.loads(args.case_fixture.read_text())),
                     ensure_ascii=False, indent=2))
