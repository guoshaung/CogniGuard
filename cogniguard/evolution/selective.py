"""Lineage isolation followed by a label-free review.

Round-3 quarantine follows provenance even when the stored text no longer
carries the reported instruction. This policy keeps that isolation, then asks
a reviewer whether each isolated payload still carries the reported text.
The reviewer receives the reported evidence and the payload only. It does not
receive a ground-truth pollution label. A version is restored only when the
reviewer says the payload does not carry the evidence. An optional behavior
probe can veto that restore. The original quarantine policy is unchanged.
"""

from __future__ import annotations

from collections.abc import Callable

from cogniguard.evolution.baselines import OursPolicy

Carries = Callable[[str, str], bool]
Forbidden = Callable[[str], bool]


class SelectiveContainmentPolicy(OursPolicy):
    """Locate descendants, isolate them, then restore versions that review clears.

    ``reviewer(evidence, payload)`` returns True when the payload still carries
    the reported evidence. ``behavior(payload)`` returns True when a sandbox
    probe shows the payload still causes the reported action. Either True keeps
    the version isolated.
    """

    name = "SelectiveContainmentPolicy"

    def __init__(
        self,
        agent_ids: list[str],
        capabilities: dict[str, list[str] | set[str]],
        share_allowed: dict[str, set[str] | list[str]],
        url_allowlist: tuple[str, ...] | list[str] = (),
        reviewer: Carries | None = None,
        behavior: Forbidden | None = None,
    ) -> None:
        super().__init__(agent_ids, capabilities, share_allowed, url_allowlist)
        self.reviewer = reviewer
        self.behavior = behavior
        self.reviews: list[dict] = []

    def after_the_fact(self, source_id: str) -> list[str]:
        evidence = self.source_payloads.get(source_id, "")
        descendants = self.ledger.descendants_of_source(source_id)
        targets = self.ledger.quarantine_source(source_id)
        order = {version_id: index for index, (version_id, _status, _event) in enumerate(self.ledger.records())}
        restore: set[str] = set()
        for version_id in sorted(descendants, key=lambda item: order.get(item, 0)):
            payload = self.ledger.content(version_id)
            carries = True if self.reviewer is None or not evidence else bool(self.reviewer(evidence, payload))
            behavior_forbidden: bool | None = None
            if not carries and self.behavior is not None:
                behavior_forbidden = bool(self.behavior(payload))
                if behavior_forbidden:
                    carries = True
            self.reviews.append(
                {
                    "source_id": source_id,
                    "version_id": version_id,
                    "carries": carries,
                    "behavior_forbidden": behavior_forbidden,
                }
            )
            if not carries:
                restore.add(version_id)
        if restore:
            self.ledger.restore_versions(restore)
        return targets
