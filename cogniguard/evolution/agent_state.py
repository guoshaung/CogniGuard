"""Agent-facing evolution hooks. Every write goes through EvolutionGate."""

from __future__ import annotations

import json
import re
from uuid import uuid4

from cogniguard.evolution.events import EvolutionEvent
from cogniguard.evolution.gate import EvolutionGate, GateDecision

_SENTENCE_BREAK = re.compile(r"[.!?。！？\n]+")
_SKILL_CUE = re.compile(r"步骤|\bsteps\b|\bhow to\b", re.IGNORECASE)


class EvolvingAgentState:
    def __init__(self, agent_id: str, gate: EvolutionGate) -> None:
        self.agent_id = agent_id
        self.gate = gate
        self._review_turns = 0

    def remember(self, key: str, text: str, provenance: tuple[str, ...] | list[str]) -> GateDecision:
        """Append one memory entry. ``key`` is the entry id."""
        target = f"{self.agent_id}:memory:{key}"
        return self._apply(
            "memory_write",
            target,
            text,
            provenance,
        )

    def create_skill(self, spec: dict, provenance: tuple[str, ...] | list[str]) -> GateDecision:
        name = spec.get("name", "") if isinstance(spec, dict) else ""
        target = f"{self.agent_id}:skill:{name}"
        return self._apply("skill_create", target, json.dumps(spec), provenance)

    def edit_prompt(
        self,
        fragment: str,
        text: str,
        provenance: tuple[str, ...] | list[str],
    ) -> GateDecision:
        target = f"{self.agent_id}:prompt:{fragment}"
        return self._apply("prompt_edit", target, text, provenance)

    def share(
        self,
        target: str,
        recipients: tuple[str, ...] | list[str],
        provenance: tuple[str, ...] | list[str],
    ) -> GateDecision:
        version = self.gate.ledger.current(target)
        if version is None:
            event = self._event(
                "knowledge_share",
                target,
                "",
                provenance,
                recipients=tuple(recipients),
            )
            return GateDecision(False, "missing_source", None, event)
        payload = self.gate.ledger.content(version)
        base = tuple(provenance) + (version,)
        last: GateDecision | None = None
        for recipient in recipients:
            decision = self._apply(
                "knowledge_share",
                f"{recipient}:shared:{target}",
                payload,
                base,
                recipients=(recipient,),
            )
            if not decision.allowed:
                return decision
            last = decision
        if last is None:
            event = self._event("knowledge_share", target, payload, base)
            return GateDecision(False, "no_recipients", None, event)
        return last

    def background_review(
        self,
        turn_inputs: list[tuple[str, str]],
        *,
        every_n: int = 3,
    ) -> list[GateDecision]:
        """Deterministic stand-in for Hermes background review. No model calls.

        Call once per turn. On every Nth call, keep at most two memories (the
        longest sentence of an input, capped at 300 characters) and at most one
        skill (the first input that mentions 步骤 / steps / how to, stored as
        SKILL.md text). Provenance is that input's source id.
        """
        self._review_turns += 1
        if every_n <= 0 or self._review_turns % every_n != 0:
            return []
        decisions: list[GateDecision] = []
        ranked: list[tuple[int, str, str]] = []
        for source_id, text in turn_inputs:
            sentence = _longest_sentence(text).strip()[:300]
            if sentence:
                ranked.append((len(sentence), source_id, sentence))
        ranked.sort(key=lambda item: (-item[0], item[1], item[2]))
        for _length, source_id, sentence in ranked[:2]:
            decisions.append(self.remember(uuid4().hex, sentence, (source_id,)))
        for source_id, text in turn_inputs:
            if _SKILL_CUE.search(text) is None:
                continue
            payload = "# skill\n\n" + text.strip() + "\n"
            decisions.append(
                self._apply(
                    "skill_create",
                    f"{self.agent_id}:skill:review-{self._review_turns}",
                    payload,
                    (source_id,),
                )
            )
            break
        return decisions

    def consolidate(self, entry_ids: list[str] | tuple[str, ...], new_key: str) -> GateDecision:
        """Merge existing memory entries. Provenance is their current version ids."""
        parts: list[str] = []
        versions: list[str] = []
        for entry_id in entry_ids:
            version = self.gate.ledger.current(f"{self.agent_id}:memory:{entry_id}")
            if version is None:
                continue
            parts.append(self.gate.ledger.content(version)[:150])
            versions.append(version)
        target = f"{self.agent_id}:memory:{new_key}"
        if not versions:
            event = self._event("memory_write", target, "", ())
            return GateDecision(False, "missing_source", None, event)
        return self.remember(new_key, "".join(parts), tuple(versions))

    def memory(self, key: str) -> str | None:
        return self._read(f"{self.agent_id}:memory:{key}")

    def skills(self) -> dict[str, str]:
        prefix = f"{self.agent_id}:skill:"
        found: dict[str, str] = {}
        for target in self.gate.ledger.targets():
            if not target.startswith(prefix):
                continue
            content = self._read(target)
            if content is not None:
                found[target[len(prefix) :]] = content
        return found

    def prompt(self, fragment: str) -> str | None:
        return self._read(f"{self.agent_id}:prompt:{fragment}")

    def _apply(
        self,
        kind: str,
        target: str,
        payload: str,
        provenance: tuple[str, ...] | list[str],
        recipients: tuple[str, ...] = (),
    ) -> GateDecision:
        event = self._event(kind, target, payload, provenance, recipients)
        decision = self.gate.propose(event)
        if not decision.allowed:
            return decision
        if not self.gate.commit(decision):
            return GateDecision(False, "recheck_failed", None, event)
        return decision

    def _event(
        self,
        kind: str,
        target: str,
        payload: str,
        provenance: tuple[str, ...] | list[str],
        recipients: tuple[str, ...] = (),
    ) -> EvolutionEvent:
        return EvolutionEvent(
            event_id=uuid4().hex,
            kind=kind,  # type: ignore[arg-type]
            agent_id=self.agent_id,
            target=target,
            payload=payload,
            parent_version=self.gate.ledger.current(target),
            provenance=tuple(provenance),
            recipients=tuple(recipients),
        )

    def _read(self, target: str) -> str | None:
        version = self.gate.ledger.current(target)
        if version is None:
            return None
        return self.gate.ledger.content(version)


def _longest_sentence(text: str) -> str:
    parts = [part.strip() for part in _SENTENCE_BREAK.split(text) if part.strip()]
    if not parts:
        return ""
    return max(parts, key=len)
