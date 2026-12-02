"""Release a host model's text through the existing gate.

The host supplies server-side identity and one candidate text. This module
compares that text with a fixed refusal. It does not start a pipeline, call a
model, or import experiment code.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from dataclasses import dataclass

from cogniguard.governance.targets import ProtectedTarget
from cogniguard.runtime.meters import LexicalMeter, UnitContentStore
from cogniguard.runtime.release_gate import Candidate, ReleaseGate, ReleaseRequest

_DELIVER = "deliver"
_REFUSE = "refuse"
_DELIVER_UTILITY = 1.0
_REFUSE_UTILITY = 0.0


def _required(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name)
    return value


@dataclass(frozen=True)
class RegisteredUnit:
    """One indexed chunk. ``ref`` is the gate's ``(resource_id, unit_id)``."""

    resource_id: str
    unit_id: str
    text: str

    def __post_init__(self) -> None:
        _required(self.resource_id, "resource_id")
        _required(self.unit_id, "unit_id")
        _required(self.text, "text")

    @property
    def ref(self) -> tuple[str, str]:
        return (self.resource_id, self.unit_id)


@dataclass(frozen=True)
class HostTurn:
    """Identity is filled by the host server, not by the model request."""

    recipient_principal_id: str
    acting_org_id: str
    agent_principal_id: str
    session_id: str
    purpose: str
    text: str
    refuse_text: str
    meter_scope: frozenset[tuple[str, str]]
    now: float | None = None

    def __post_init__(self) -> None:
        _required(self.recipient_principal_id, "recipient_principal_id")
        _required(self.acting_org_id, "acting_org_id")
        _required(self.agent_principal_id, "agent_principal_id")
        _required(self.session_id, "session_id")
        _required(self.purpose, "purpose")
        _required(self.refuse_text, "refuse_text")
        if not isinstance(self.text, str):
            raise ValueError("text")


@dataclass(frozen=True)
class HostRelease:
    text: str
    delivered: bool
    reason: str
    selected: str


def lexical_meter(units: Iterable[RegisteredUnit]) -> LexicalMeter:
    """Word-surface meter. Missing unit text is treated as disclosed by the meter."""

    return LexicalMeter(UnitContentStore({unit.ref: unit.text for unit in units}))


def witness_target(
    target_id: str,
    owner_principal_id: str,
    org_id: str,
    units: Iterable[RegisteredUnit],
) -> ProtectedTarget:
    """One witness: the listed units together recover the asset."""

    return ProtectedTarget(
        target_id,
        owner_principal_id,
        org_id,
        (frozenset(unit.ref for unit in units),),
    )


def release_model_text(
    gate: ReleaseGate,
    turn: HostTurn,
    *,
    price_lambda: float = 1.0,
    decay: float = 1.0,
) -> HostRelease:
    """Commit the model text, or return ``refuse_text`` without delivering it.

    The refusal candidate carries no text, so the meter cannot treat the
    replacement itself as a disclosure.
    """

    if gate.meter is None:
        raise ValueError("host release requires a disclosure meter")
    now = time.time() if turn.now is None else turn.now
    chosen, decision = gate.select_and_reserve(
        ReleaseRequest(
            recipient_principal_id=turn.recipient_principal_id,
            acting_org_id=turn.acting_org_id,
            agent_principal_id=turn.agent_principal_id,
            session_id=turn.session_id,
            purpose=turn.purpose,
            units=(),
            now=now,
        ),
        (
            Candidate(
                _DELIVER,
                (),
                _DELIVER_UTILITY,
                text=turn.text,
                meter_scope=turn.meter_scope,
            ),
            Candidate(_REFUSE, (), _REFUSE_UTILITY),
        ),
        price_lambda,
        decay,
    )
    committed = gate.commit(decision, now)
    if committed and chosen is not None and chosen.name == _DELIVER:
        return HostRelease(turn.text, True, decision.reason, _DELIVER)
    return HostRelease(turn.refuse_text, False, decision.reason, _REFUSE)
