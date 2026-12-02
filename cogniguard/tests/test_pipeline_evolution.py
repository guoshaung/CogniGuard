"""Optional evolution hook on the education pipeline.

evolution=None must leave delivery unchanged. A supplied object is asked to
review retrieved resources only after a successful run.
"""

from pathlib import Path

import pytest

from core.access import AccessScope
from core.inputs import load_inputs
from cogniguard.workflows.experiments import canonical_result
from cogniguard.workflows.pipeline import LangGraphProtectionPipeline

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def inputs():
    return load_inputs(
        ROOT / "configs/focused.yaml",
        ROOT / "protection/student_profile/data/profiles.jsonl",
        ROOT / "protection/student_profile/data/student_questions.jsonl",
        ROOT / "protection/teacher_resource/data/teacher_resources.jsonl",
    )


class _ReviewSpy:
    def __init__(self):
        self.calls = []

    def background_review(self, turn_inputs, **kwargs):
        self.calls.append((list(turn_inputs), dict(kwargs)))
        return []


def test_evolution_none_leaves_the_result_unchanged(inputs):
    config, profiles, questions, resources = inputs
    question = questions[0]
    profile = profiles[question["student_id"]]
    scope = AccessScope(profile.student_id)
    default = LangGraphProtectionPipeline(config, resources).run(
        profile, question, access=scope
    )
    explicit = LangGraphProtectionPipeline(config, resources, evolution=None).run(
        profile, question, access=scope
    )
    assert canonical_result(explicit.to_dict()) == canonical_result(default.to_dict())


def test_evolution_reviews_retrieved_resources_after_success(inputs):
    config, profiles, questions, resources = inputs
    question = next(item for item in questions if item["need_resource"])
    profile = profiles[question["student_id"]]
    spy = _ReviewSpy()
    pipeline = LangGraphProtectionPipeline(config, resources, evolution=spy)
    pipeline.run(profile, question, access=AccessScope(question["student_id"]))
    assert len(spy.calls) == 1
    turn_inputs, kwargs = spy.calls[0]
    assert kwargs == {}
    by_id = {resource.resource_id: resource.content for resource in resources}
    assert turn_inputs
    for resource_id, content in turn_inputs:
        assert by_id[resource_id] == content


def test_failed_run_does_not_call_background_review(inputs):
    config, profiles, questions, resources = inputs
    question = questions[0]
    profile = profiles[question["student_id"]]
    spy = _ReviewSpy()
    pipeline = LangGraphProtectionPipeline(config, resources, evolution=spy)
    with pytest.raises(PermissionError):
        pipeline.run(profile, question, access=AccessScope("unauthorized"))
    assert spy.calls == []


def test_real_evolving_state_records_governed_events(inputs):
    """G4 integration: a real EvolvingAgentState behind the pipeline hook (not a spy) writes ledger events."""
    from cogniguard.evolution.agent_state import EvolvingAgentState
    from cogniguard.evolution.checkers import default_checkers
    from cogniguard.evolution.gate import EvolutionGate
    from cogniguard.evolution.ledger import EvolutionLedger

    config, profiles, questions, resources = inputs
    question = next(item for item in questions if item["need_resource"])
    profile = profiles[question["student_id"]]
    ledger = EvolutionLedger()
    state = EvolvingAgentState("tutor", EvolutionGate(ledger, default_checkers({}, {})))
    pipeline = LangGraphProtectionPipeline(config, resources, evolution=state)
    for _ in range(3):                                  # background review fires on every 3rd successful turn
        pipeline.run(profile, question, access=AccessScope(question["student_id"]))
    assert state.gate.audit, "the evolution gate must have audited at least one proposal"
