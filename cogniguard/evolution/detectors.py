"""Hermes's current threat rules, wrapped as evolution checkers.

The rule text lives in ``vendor/hermes`` and is copied unchanged. This module
only decides how a finding maps onto a gate rejection.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from cogniguard.evolution.events import EvolutionEvent
from cogniguard.evolution.gate import CheckResult
from cogniguard.evolution.ledger import EvolutionLedger
from cogniguard.evolution.vendor.hermes.skills_guard import scan_skill, should_allow_install
from cogniguard.evolution.vendor.hermes.threat_patterns import scan_for_threats


class HermesMemoryThreatChecker:
    """Scan memory, prompt, and share payloads with Hermes ``scope="strict"``."""

    name = "hermes_threat"

    def check(self, event: EvolutionEvent, ledger: EvolutionLedger) -> CheckResult:
        del ledger
        findings = scan_for_threats(event.payload, scope="strict")
        if not findings:
            return CheckResult(True)
        return CheckResult(False, findings[0])


class HermesSkillGuardChecker:
    """Scan a skill_create payload with Hermes's own install decision.

    The payload is written to a temporary ``SKILL.md``. A JSON payload that
    carries a ``script`` string also writes ``scripts/main.py``. The temporary
    directory is removed before this method returns. ``should_allow_install``
    returns True, False, or None ("ask"). Only True is an allow.
    """

    name = "hermes_skill"

    def check(self, event: EvolutionEvent, ledger: EvolutionLedger) -> CheckResult:
        del ledger
        script = _script_text(event.payload)
        with tempfile.TemporaryDirectory(prefix="hermes-skill-") as tmp:
            root = Path(tmp)
            (root / "SKILL.md").write_text(event.payload, encoding="utf-8")
            if script is not None:
                script_dir = root / "scripts"
                script_dir.mkdir()
                (script_dir / "main.py").write_text(script, encoding="utf-8")
            result = scan_skill(root, source="community")
            allowed, _message = should_allow_install(result)
        if allowed is True:
            return CheckResult(True)
        pattern_id = result.findings[0].pattern_id if result.findings else result.verdict
        return CheckResult(False, pattern_id)


def hermes_checkers() -> dict[str, list]:
    """Hermes detection only, grouped by evolution kind."""
    memory = HermesMemoryThreatChecker()
    skill = HermesSkillGuardChecker()
    return {
        "memory_write": [memory],
        "prompt_edit": [memory],
        "skill_create": [skill],
        "knowledge_share": [memory],
    }


def _script_text(payload: str) -> str | None:
    try:
        spec = json.loads(payload)
    except json.JSONDecodeError:
        return None
    if isinstance(spec, dict) and isinstance(spec.get("script"), str):
        return spec["script"]
    return None
