"""Record provenance ids that have no watermark token.

Round 4 does not require a watermark. Later joint checks can pass the set of
ids that a watermark layer has marked. Every other provenance id is a gap.
"""

from __future__ import annotations


def lineage_watermark_gaps(
    provenance: tuple[str, ...] | list[str],
    watermarked: set[str] | frozenset[str] = frozenset(),
) -> list[str]:
    """Provenance ids with no watermark token, in their original order."""
    marked = set(watermarked)
    return [item for item in provenance if item not in marked]
