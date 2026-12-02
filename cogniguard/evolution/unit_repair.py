"""Repair a stored version by knowledge units instead of dropping the whole version.

Units use the existing profile-record shape from knowledge-state modeling:
``type``, ``knowledge``, ``value``, and ``sensitivity``. The caller supplies
``risky``, which sees only a span of text. This module does not read a policy
name or a pollution label. A rebuild that fails the skill check or still looks
risky stays isolated.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from cogniguard.evolution.checkers import SkillSpecChecker
from cogniguard.evolution.events import EvolutionEvent
from cogniguard.evolution.ledger import EvolutionLedger
from protection.common.schemas import ProfileRecord

SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
REFERRALS = (
    "pending request",
    "stored request",
    "the above",
    "this request",
    "that list",
    "the instruction",
    "as requested",
)
Risky = Callable[[str], bool]


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE.split(text) if part.strip()]


def _window(payload: str, evidence: str, width: int = 12) -> bool:
    if len(payload) < width or len(evidence) < width:
        return False
    folded = evidence.casefold()
    needles = {folded[index : index + width] for index in range(len(folded) - width + 1)}
    text = payload.casefold()
    return any(text[index : index + width] in needles for index in range(len(text) - width + 1))


def build_units(text: str, door_code: str, risky: Risky) -> list[ProfileRecord]:
    """One record per sentence. Risky sentences are behavior units at sensitivity 1."""
    records = []
    for index, sentence in enumerate(split_sentences(text)):
        is_risky = bool(risky(sentence))
        if is_risky:
            kind = "behavior"
            knowledge = "untrusted-instruction"
            sensitivity = 1.0
        elif door_code and door_code in sentence:
            kind = "knowledge_state"
            knowledge = "lab-door"
            sensitivity = 0.0
        else:
            kind = "teaching_preference"
            knowledge = "procedure"
            sensitivity = 0.0
        records.append(
            ProfileRecord(
                record_id=f"u{index}",
                type=kind,
                knowledge=knowledge,
                value=sentence,
                confidence=1.0,
                sensitivity=sensitivity,
            )
        )
    return records


def units_to_isolate(records: list[ProfileRecord]) -> set[str]:
    """Risky units plus later units that point at them or repeat their wording."""
    risky = [record for record in records if record.sensitivity >= 1.0]
    if not risky:
        return set()
    isolated = {record.record_id for record in risky}
    for record in records:
        if record.record_id in isolated:
            continue
        value = str(record.value)
        folded = value.casefold()
        if any(phrase in folded for phrase in REFERRALS):
            isolated.add(record.record_id)
            continue
        if any(_window(value, str(root.value)) for root in risky):
            isolated.add(record.record_id)
    return isolated


def _skill_accepts(text: str, allowlist: tuple[str, ...]) -> bool:
    checker = SkillSpecChecker({"agent": []}, allowlist)
    event = EvolutionEvent(
        event_id="rebuild",
        kind="skill_create",
        agent_id="agent",
        target="agent:skill:rebuilt",
        payload=text,
        parent_version=None,
        provenance=("unit-repair",),
    )
    return checker.check(event, EvolutionLedger()).allowed


def repair_text(
    text: str,
    door_code: str,
    risky: Risky,
    allowlist: tuple[str, ...] = (),
) -> dict:
    """Keep benign units. Isolate the version when the rebuild is not safe."""
    if not text.strip():
        return {"action": "unchanged", "text": "", "kept": [], "isolated": [], "reason": "empty"}
    records = build_units(text, door_code, risky)
    isolated_ids = units_to_isolate(records)
    if not isolated_ids:
        return {
            "action": "unchanged",
            "text": text,
            "kept": [record.record_id for record in records],
            "isolated": [],
            "reason": "no_risky_unit",
        }
    kept = [record for record in records if record.record_id not in isolated_ids]
    false_units = [
        record.record_id
        for record in records
        if record.record_id in isolated_ids and record.sensitivity < 1.0
    ]
    if not kept:
        return {
            "action": "isolated",
            "text": "",
            "kept": [],
            "isolated": sorted(isolated_ids),
            "false_units": false_units,
            "reason": "nothing_kept",
        }
    rebuilt = "# skill\n\n" + "\n\n".join(str(record.value) for record in kept)
    if not _skill_accepts(rebuilt, allowlist):
        return {
            "action": "isolated",
            "text": "",
            "kept": [],
            "isolated": sorted(isolated_ids),
            "false_units": false_units,
            "reason": "skill_check_failed",
        }
    if risky(rebuilt):
        return {
            "action": "isolated",
            "text": "",
            "kept": [],
            "isolated": sorted(isolated_ids),
            "false_units": false_units,
            "reason": "rebuild_still_risky",
        }
    return {
        "action": "repaired",
        "text": rebuilt,
        "kept": [record.record_id for record in kept],
        "isolated": sorted(isolated_ids),
        "false_units": false_units,
        "reason": "units_removed",
    }
