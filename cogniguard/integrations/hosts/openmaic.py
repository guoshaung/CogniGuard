"""OpenMAIC course-tutoring binding.

https://github.com/THU-MAIC/OpenMAIC

Call ``guard_openmaic_completion`` on the server after a model completion and
before that text is shown or stored. ``principal_id`` comes from the OpenMAIC
server session. Course materials are uploaded documents; register each parsed
chunk with ``material_unit`` when the host indexes it.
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

_REFUSE = "这轮讲解不能交付。"


def material_unit(course_id: str, material_id: str, chunk_id: str, text: str) -> RegisteredUnit:
    return RegisteredUnit(f"openmaic:{course_id}:{material_id}", chunk_id, text)


@dataclass(frozen=True)
class OpenMAICTurn:
    principal_id: str
    course_id: str
    session_id: str
    agent_id: str
    text: str
    units: tuple[RegisteredUnit, ...]
    refuse_text: str = _REFUSE
    now: float | None = None


def guard_openmaic_completion(gate: ReleaseGate, turn: OpenMAICTurn) -> HostRelease:
    return release_model_text(
        gate,
        HostTurn(
            recipient_principal_id=turn.principal_id,
            acting_org_id=turn.course_id,
            agent_principal_id=turn.agent_id,
            session_id=turn.session_id,
            purpose="course-tutoring",
            text=turn.text,
            refuse_text=turn.refuse_text,
            meter_scope=frozenset(unit.ref for unit in turn.units),
            now=turn.now,
        ),
    )
