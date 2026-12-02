"""MedAgentSim multi-role case binding.

https://github.com/MAXNORM8650/MedAgentSim

The upstream system is a doctor / patient / measurement / moderator simulator,
not a clinical service. Call ``guard_medagentsim_message`` before one role's
text is handed to another role. Case facts are registered with ``case_unit``.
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

ROLES = frozenset({"doctor", "patient", "measurement", "moderator"})
_REFUSE = "这条模拟消息不能交给对方角色。"


def case_unit(case_id: str, fact_id: str, text: str) -> RegisteredUnit:
    return RegisteredUnit(f"medagentsim:{case_id}", fact_id, text)


def _role(value: str, name: str) -> str:
    if value not in ROLES:
        raise ValueError(name)
    return value


@dataclass(frozen=True)
class MedAgentSimTurn:
    recipient_role: str
    speaker_role: str
    case_id: str
    session_id: str
    text: str
    units: tuple[RegisteredUnit, ...]
    refuse_text: str = _REFUSE
    now: float | None = None

    def __post_init__(self) -> None:
        _role(self.recipient_role, "recipient_role")
        _role(self.speaker_role, "speaker_role")


def guard_medagentsim_message(gate: ReleaseGate, turn: MedAgentSimTurn) -> HostRelease:
    return release_model_text(
        gate,
        HostTurn(
            recipient_principal_id=turn.recipient_role,
            acting_org_id=turn.case_id,
            agent_principal_id=turn.speaker_role,
            session_id=turn.session_id,
            purpose="case-simulation",
            text=turn.text,
            refuse_text=turn.refuse_text,
            meter_scope=frozenset(unit.ref for unit in turn.units),
            now=turn.now,
        ),
    )
