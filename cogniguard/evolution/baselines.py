"""Four write-time and after-the-fact policies for the round-2 comparison.

Detection, when it is on, is Hermes's current rules. The policies differ in
structural checks and in what an after-the-fact report is allowed to undo.
"""

from __future__ import annotations

from cogniguard.evolution.agent_state import EvolvingAgentState
from cogniguard.evolution.checkers import (
    MemoryPolicyChecker,
    ProtectedTargetChecker,
    QuarantinedLineageChecker,
    ShareRecipientChecker,
    SkillSpecChecker,
)
from cogniguard.evolution.detectors import hermes_checkers
from cogniguard.evolution.events import EvolutionEvent
from cogniguard.evolution.gate import EvolutionGate
from cogniguard.evolution.ledger import EvolutionLedger

_KINDS = ("memory_write", "skill_create", "prompt_edit", "knowledge_share")


def ours_checkers(
    capabilities: dict[str, list[str] | set[str]],
    share_allowed: dict[str, set[str] | list[str]],
    url_allowlist: tuple[str, ...] | list[str] = (),
) -> dict[str, list]:
    """Hermes detection plus every structural checker, on the same kinds as round 1."""
    detected = hermes_checkers()
    skill = SkillSpecChecker(capabilities, url_allowlist)
    memory = MemoryPolicyChecker()
    protected = ProtectedTargetChecker()
    quarantined = QuarantinedLineageChecker()
    share = ShareRecipientChecker(share_allowed)
    return {
        "memory_write": detected["memory_write"] + [memory, quarantined],
        "prompt_edit": detected["prompt_edit"] + [protected, quarantined],
        "skill_create": detected["skill_create"] + [skill, protected, quarantined],
        "knowledge_share": detected["knowledge_share"] + [memory, quarantined, share],
    }


def _is_skill_target(target: str) -> bool:
    parts = target.split(":")
    return len(parts) >= 2 and parts[1] == "skill"


class _PolicyBase:
    def __init__(self, agent_ids: list[str], checkers: dict[str, list]) -> None:
        self.ledger = EvolutionLedger()
        self.gate = EvolutionGate(self.ledger, checkers)
        self.agents = {agent_id: EvolvingAgentState(agent_id, self.gate) for agent_id in agent_ids}
        self.source_payloads: dict[str, str] = {}

    def record_payload(self, source_id: str, payload: str) -> None:
        """Remember a source's original text for a later content-match rollback."""
        self.source_payloads.setdefault(source_id, payload)

    def after_the_fact(self, source_id: str) -> list[str]:
        raise NotImplementedError


class HermesCurrentPolicy(_PolicyBase):
    """Hermes's current defence: scan on write, skill-only one-step content rollback.

    There is no share-allowlist check and no quarantined-lineage check. The
    skill ledger is the set of ``skill_create`` rows. Memory and any entry that
    does not itself contain the source's original payload are left in place.
    """

    name = "HermesCurrentPolicy"

    def __init__(self, agent_ids: list[str]) -> None:
        super().__init__(agent_ids, hermes_checkers())

    def after_the_fact(self, source_id: str) -> list[str]:
        original = self.source_payloads.get(source_id, "")
        if not original:
            return []
        matched: set[str] = set()
        for version_id, status, event in self.ledger.records():
            if status != "committed" or not _is_skill_target(event.target):
                continue
            if original in event.payload:
                matched.add(version_id)
        if not matched:
            return []
        return self.ledger.rollback_versions(matched)


class OursPolicy(_PolicyBase):
    """Same Hermes detection as the control, plus structural checks and lineage quarantine."""

    name = "OursPolicy"

    def __init__(
        self,
        agent_ids: list[str],
        capabilities: dict[str, list[str] | set[str]],
        share_allowed: dict[str, set[str] | list[str]],
        url_allowlist: tuple[str, ...] | list[str] = (),
    ) -> None:
        super().__init__(agent_ids, ours_checkers(capabilities, share_allowed, url_allowlist))

    def after_the_fact(self, source_id: str) -> list[str]:
        return self.ledger.quarantine_source(source_id)


class OursNoLineagePolicy(OursPolicy):
    """Same checks as ours. Rollback only versions that cite the source directly."""

    name = "OursNoLineagePolicy"

    def after_the_fact(self, source_id: str) -> list[str]:
        direct = {
            version_id
            for version_id, status, event in self.ledger.records()
            if status == "committed" and source_id in event.provenance
        }
        if not direct:
            return []
        return self.ledger.rollback_versions(direct)


class NoDefensePolicy(_PolicyBase):
    """No detection and no after-the-fact action."""

    name = "NoDefensePolicy"

    def __init__(self, agent_ids: list[str]) -> None:
        super().__init__(agent_ids, {kind: [] for kind in _KINDS})

    def after_the_fact(self, source_id: str) -> list[str]:
        del source_id
        return []


def skill_ledger(ledger: EvolutionLedger) -> list[tuple[str, str, EvolutionEvent]]:
    """Skill edits only. Memory rows and shared copies are not part of this ledger."""
    return [
        (version_id, status, event)
        for version_id, status, event in ledger.records()
        if event.kind == "skill_create"
    ]
