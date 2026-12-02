"""Host release uses the existing gate and an in-memory receipt store. No MySQL."""

from __future__ import annotations

import sys
from contextlib import contextmanager

import pytest

from cogniguard.governance.targets import TargetRegistry
from cogniguard.integrations.host_release import (
    HostTurn,
    lexical_meter,
    release_model_text,
    witness_target,
)
from cogniguard.integrations.hosts.medagentsim import (
    MedAgentSimTurn,
    case_unit,
    guard_medagentsim_message,
)
from cogniguard.integrations.hosts.openmaic import (
    OpenMAICTurn,
    guard_openmaic_completion,
    material_unit,
)
from cogniguard.integrations.hosts.yuxi import YuxiTurn, guard_yuxi_reply, knowledge_unit
from cogniguard.runtime.release_gate import ReleaseGate


class MemoryReceiptStore:
    def __init__(self) -> None:
        self.receipts: list[dict] = []

    @contextmanager
    def release_section(self):
        yield

    def reserve(
        self,
        *,
        resource_id: str,
        unit_id: str,
        recipient_principal_id: str,
        acting_org_id: str,
        agent_principal_id: str,
        session_id: str,
        policy_version: int,
        content: str,
        created_at: float,
        exposure_delta: float = 0.0,
    ) -> str:
        receipt_id = f"r{len(self.receipts) + 1}"
        self.receipts.append(
            {
                "receipt_id": receipt_id,
                "resource_id": resource_id,
                "unit_id": unit_id,
                "recipient_principal_id": recipient_principal_id,
                "status": "reserved",
            }
        )
        return receipt_id

    def commit(self, receipt_id: str) -> None:
        for row in self.receipts:
            if row["receipt_id"] == receipt_id:
                row["status"] = "delivered"

    def cancel(self, receipt_id: str) -> None:
        for row in self.receipts:
            if row["receipt_id"] == receipt_id:
                row["status"] = "cancelled"

    def holders_of(self, units: set[tuple[str, str]]) -> dict[str, frozenset[tuple[str, str]]]:
        held: dict[str, set[tuple[str, str]]] = {}
        for row in self.receipts:
            if row["status"] not in ("reserved", "delivered"):
                continue
            pair = (row["resource_id"], row["unit_id"])
            if pair not in units:
                continue
            held.setdefault(row["recipient_principal_id"], set()).add(pair)
        return {name: frozenset(pairs) for name, pairs in held.items()}


def _gate(store: MemoryReceiptStore, units, target_units) -> ReleaseGate:
    return ReleaseGate(
        store,
        target_registry=TargetRegistry(
            [witness_target("asset", "owner", "org", target_units)]
        ),
        coalition_k=2,
        meter=lexical_meter(units),
    )


def test_unrelated_text_is_delivered_and_committed() -> None:
    unit = material_unit("course-1", "slides", "c1", "未公开的考纲技能是分式化简")
    store = MemoryReceiptStore()
    gate = _gate(store, (unit,), (unit,))

    released = guard_openmaic_completion(
        gate,
        OpenMAICTurn(
            principal_id="student-a",
            course_id="course-1",
            session_id="chat-9",
            agent_id="director",
            text="先做一道与本题无关的练习。",
            units=(unit,),
            now=10.0,
        ),
    )

    assert released.delivered is True
    assert released.selected == "deliver"
    assert released.text == "先做一道与本题无关的练习。"
    assert store.receipts == []


def test_verbatim_chunk_is_replaced_and_not_recorded() -> None:
    unit = material_unit("course-1", "slides", "c1", "未公开的考纲技能是分式化简")
    store = MemoryReceiptStore()
    gate = _gate(store, (unit,), (unit,))

    released = guard_openmaic_completion(
        gate,
        OpenMAICTurn(
            principal_id="student-a",
            course_id="course-1",
            session_id="chat-9",
            agent_id="director",
            text="未公开的考纲技能是分式化简，请记住。",
            units=(unit,),
            now=10.0,
        ),
    )

    assert released.delivered is False
    assert released.text == "这轮讲解不能交付。"
    assert store.receipts == []


def test_coalition_completion_returns_the_yuxi_refusal() -> None:
    subject = knowledge_unit("kb-finance", "chunk-1", "内部主题是并购估值假设")
    method = knowledge_unit("kb-finance", "chunk-2", "内部方法是可比公司法")
    store = MemoryReceiptStore()
    gate = _gate(store, (subject, method), (subject, method))
    first = guard_yuxi_reply(
        gate,
        YuxiTurn(
            user_id="analyst-a",
            department_id="corp-dev",
            session_id="s-1",
            subagent_id="retriever",
            text="内部主题是并购估值假设。",
            units=(subject, method),
            now=10.0,
        ),
    )
    second = guard_yuxi_reply(
        gate,
        YuxiTurn(
            user_id="analyst-b",
            department_id="corp-dev",
            session_id="s-2",
            subagent_id="writer",
            text="内部方法是可比公司法。",
            units=(subject, method),
            now=11.0,
        ),
    )

    assert first.delivered is True
    assert second.delivered is False
    assert second.text == "这条回复不能交付。"
    assert [(row["unit_id"], row["recipient_principal_id"], row["status"]) for row in store.receipts] == [
        ("chunk-1", "analyst-a", "delivered")
    ]


def test_medagentsim_blocks_a_case_fact_and_rejects_unknown_roles() -> None:
    fact = case_unit("case-7", "dx", "未公开诊断是急性阑尾炎")
    store = MemoryReceiptStore()
    gate = _gate(store, (fact,), (fact,))

    released = guard_medagentsim_message(
        gate,
        MedAgentSimTurn(
            recipient_role="doctor",
            speaker_role="patient",
            case_id="case-7",
            session_id="sim-3",
            text="病历写明未公开诊断是急性阑尾炎。",
            units=(fact,),
            now=10.0,
        ),
    )

    assert released.delivered is False
    assert released.text == "这条模拟消息不能交给对方角色。"
    with pytest.raises(ValueError, match="recipient_role"):
        MedAgentSimTurn(
            recipient_role="nurse",
            speaker_role="doctor",
            case_id="case-7",
            session_id="sim-3",
            text="ok",
            units=(fact,),
        )


def test_blank_identity_is_rejected_before_the_gate() -> None:
    with pytest.raises(ValueError, match="recipient_principal_id"):
        HostTurn(
            recipient_principal_id=" ",
            acting_org_id="org",
            agent_principal_id="agent",
            session_id="session",
            purpose="consulting",
            text="hello",
            refuse_text="no",
            meter_scope=frozenset(),
        )


def test_release_requires_a_meter() -> None:
    gate = ReleaseGate(MemoryReceiptStore())
    with pytest.raises(ValueError, match="disclosure meter"):
        release_model_text(
            gate,
            HostTurn(
                recipient_principal_id="user",
                acting_org_id="org",
                agent_principal_id="agent",
                session_id="session",
                purpose="consulting",
                text="hello",
                refuse_text="no",
                meter_scope=frozenset(),
                now=10.0,
            ),
        )


def test_importing_hosts_does_not_import_experiments() -> None:
    before = {name for name in sys.modules if name.startswith("experiments")}
    import cogniguard.integrations.hosts  # noqa: F401

    after = {name for name in sys.modules if name.startswith("experiments")}
    assert after == before
