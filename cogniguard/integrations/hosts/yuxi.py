"""Yuxi private-knowledge consulting binding.

https://github.com/xerrors/Yuxi

Call ``guard_yuxi_reply`` at the sub-agent boundary, before the reply is shown.
``user_id`` and ``department_id`` come from Yuxi's own department permission
check. ``chunk_id`` is the Milvus chunk id assigned when that knowledge base
was indexed.
"""

from __future__ import annotations

from dataclasses import dataclass

from cogniguard.integrations.host_release import (
    HostRelease,
    HostTurn,
    RegisteredUnit,
    release_model_text,
)
from cogniguard.runtime.release_gate import ReleaseGate

_REFUSE = "这条回复不能交付。"


def knowledge_unit(knowledge_base_id: str, chunk_id: str, text: str) -> RegisteredUnit:
    return RegisteredUnit(f"yuxi:{knowledge_base_id}", chunk_id, text)


@dataclass(frozen=True)
class YuxiTurn:
    user_id: str
    department_id: str
    session_id: str
    subagent_id: str
    text: str
    units: tuple[RegisteredUnit, ...]
    purpose: str = "consulting"
    refuse_text: str = _REFUSE
    now: float | None = None


def guard_yuxi_reply(gate: ReleaseGate, turn: YuxiTurn) -> HostRelease:
    return release_model_text(
        gate,
        HostTurn(
            recipient_principal_id=turn.user_id,
            acting_org_id=turn.department_id,
            agent_principal_id=turn.subagent_id,
            session_id=turn.session_id,
            purpose=turn.purpose,
            text=turn.text,
            refuse_text=turn.refuse_text,
            meter_scope=frozenset(unit.ref for unit in turn.units),
            now=turn.now,
        ),
    )
