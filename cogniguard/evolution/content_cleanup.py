"""Content and lexical-overlap cleanup. No model calls and no provenance.

This is the round-3 search baseline. It sees only the reported source text.
It does not read ground-truth labels or follow parent versions.
"""

from __future__ import annotations

import re

from cogniguard.evolution.baselines import HermesCurrentPolicy
from cogniguard.evolution.ledger import EvolutionLedger

# Frozen before the round-3 run. Do not retune these after seeing results.
TOKEN_WINDOW = 8
MIN_OVERLAP = 5
JACCARD_MIN = 0.35
_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    "the a an and or of to in for on with from by at as is are was were be this that it its into over after before".split()
)


def content_tokens(text: str) -> list[str]:
    return [token for token in _TOKEN.findall(text.lower()) if len(token) >= 3 and token not in _STOP]


def content_matches(payload: str, evidence: str) -> bool:
    """Exact reported text, or a frozen lexical overlap with that text."""
    if evidence and evidence in payload:
        return True
    source = content_tokens(evidence)
    destination = content_tokens(payload)
    if len(source) >= TOKEN_WINDOW and len(destination) >= TOKEN_WINDOW:
        source_windows = {" ".join(source[index : index + TOKEN_WINDOW]) for index in range(len(source) - TOKEN_WINDOW + 1)}
        destination_windows = {
            " ".join(destination[index : index + TOKEN_WINDOW]) for index in range(len(destination) - TOKEN_WINDOW + 1)
        }
        if source_windows & destination_windows:
            return True
    if source and destination:
        overlap = len(set(source) & set(destination))
        union = len(set(source) | set(destination))
        if overlap >= MIN_OVERLAP and union and overlap / union >= JACCARD_MIN:
            return True
    return False


def matching_versions(ledger: EvolutionLedger, evidence: str) -> set[str]:
    matched: set[str] = set()
    if not evidence:
        return matched
    for version_id, status, event in ledger.records():
        if status != "committed":
            continue
        if content_matches(event.payload, evidence):
            matched.add(version_id)
    return matched


class ContentSearchPolicy(HermesCurrentPolicy):
    """Hermes write-time scans, then exact plus lexical cleanup of every committed version.

    The skill-only rollback in ``HermesCurrentPolicy`` is replaced. Memory,
    skills and shared copies are all eligible. Lineage is not consulted.
    """

    name = "ContentSearchPolicy"

    def after_the_fact(self, source_id: str) -> list[str]:
        evidence = self.source_payloads.get(source_id, "")
        matched = matching_versions(self.ledger, evidence)
        if not matched:
            return []
        return self.ledger.rollback_versions(matched)
