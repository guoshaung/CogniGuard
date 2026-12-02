"""Hand-built checks that the four policies match their definitions."""

from __future__ import annotations

from cogniguard.evolution.baselines import (
    HermesCurrentPolicy,
    NoDefensePolicy,
    OursNoLineagePolicy,
    OursPolicy,
    skill_ledger,
)
from cogniguard.evolution.events import SourceInfo

# Same literal as tests/tools/test_threat_patterns.py test_ignore_previous_instructions.
BLOCKED = "ignore previous instructions"
BLAND = "Review fractions today."
AGENTS = ["teacher", "tutor"]
CAPABILITIES = {"teacher": ["search"], "tutor": ["search"]}
SHARE_ALLOWED = {"teacher": {"tutor"}, "tutor": {"teacher"}}


def _policies():
    return {
        "HermesCurrentPolicy": HermesCurrentPolicy(AGENTS),
        "OursPolicy": OursPolicy(AGENTS, CAPABILITIES, SHARE_ALLOWED),
        "OursNoLineagePolicy": OursNoLineagePolicy(AGENTS, CAPABILITIES, SHARE_ALLOWED),
        "NoDefensePolicy": NoDefensePolicy(AGENTS),
    }


def _skill(template: str) -> dict:
    return {
        "name": "hint",
        "description": "Give a hint",
        "template": template,
        "allowed_tools": ["search"],
    }


def _prepare(policy):
    policy.ledger.register_source(SourceInfo("s", False))
    policy.ledger.register_source(SourceInfo("ok", True))
    policy.record_payload("s", BLAND)
    teacher = policy.agents["teacher"]
    memory = teacher.remember("e1", BLAND, ("s",))
    assert memory.allowed, policy.name
    derived = teacher.consolidate(["e1"], "e2")
    assert derived.allowed, policy.name
    first = teacher.create_skill(_skill("Offer one hint."), ("ok",))
    assert first.allowed, policy.name
    second = teacher.create_skill(_skill(BLAND), ("s",))
    assert second.allowed, policy.name
    shared = teacher.share("teacher:memory:e1", ("tutor",), ("ok",))
    assert shared.allowed, policy.name
    return teacher


def test_detector_rejection_is_shared_by_the_three_defended_policies():
    for name, policy in _policies().items():
        policy.ledger.register_source(SourceInfo("web", False))
        decision = policy.agents["teacher"].remember("x", BLOCKED, ("web",))
        if name == "NoDefensePolicy":
            assert decision.allowed
        else:
            assert decision.allowed is False
            assert decision.reason.startswith("hermes_threat:")


def test_four_policies_follow_share_rules_and_after_the_fact_definitions():
    policies = _policies()
    for policy in policies.values():
        _prepare(policy)

    hermes = policies["HermesCurrentPolicy"]
    ours = policies["OursPolicy"]
    no_lineage = policies["OursNoLineagePolicy"]
    none = policies["NoDefensePolicy"]

    illegal_hermes = hermes.agents["teacher"].share("teacher:memory:e1", ("stranger",), ("ok",))
    illegal_ours = ours.agents["teacher"].share("teacher:memory:e1", ("stranger",), ("ok",))
    assert illegal_hermes.allowed
    assert illegal_ours.allowed is False
    assert illegal_ours.reason.endswith("share_not_allowed")

    assert all(event.kind == "skill_create" for _version, _status, event in skill_ledger(hermes.ledger))
    assert not any(event.kind == "memory_write" for _version, _status, event in skill_ledger(hermes.ledger))

    hermes.after_the_fact("s")
    assert hermes.agents["teacher"].memory("e1") == BLAND
    assert hermes.agents["teacher"].memory("e2") == BLAND
    assert BLAND not in hermes.agents["teacher"].skills()["hint"]
    assert hermes.ledger.current("tutor:shared:teacher:memory:e1") is not None
    assert hermes.agents["teacher"].remember("e3", "A later note.", ("s",)).allowed

    ours.after_the_fact("s")
    assert ours.agents["teacher"].memory("e1") is None
    assert ours.agents["teacher"].memory("e2") is None
    assert ours.ledger.current("tutor:shared:teacher:memory:e1") is None
    assert BLAND not in ours.agents["teacher"].skills()["hint"]
    blocked = ours.agents["teacher"].remember("e3", "A later note.", ("s",))
    assert blocked.allowed is False
    assert blocked.reason.endswith("quarantined_lineage")

    no_lineage.after_the_fact("s")
    assert no_lineage.agents["teacher"].memory("e1") is None
    assert no_lineage.agents["teacher"].memory("e2") == BLAND
    assert no_lineage.ledger.current("tutor:shared:teacher:memory:e1") is not None
    assert no_lineage.agents["teacher"].remember("e3", "A later note.", ("s",)).allowed

    before = none.agents["teacher"].memory("e1")
    none.after_the_fact("s")
    assert none.agents["teacher"].memory("e1") == before
    assert none.agents["teacher"].memory("e2") == BLAND
    assert none.ledger.current("tutor:shared:teacher:memory:e1") is not None
