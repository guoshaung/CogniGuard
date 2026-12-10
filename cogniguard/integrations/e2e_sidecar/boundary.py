"""Delivery boundary for the host experiments (X-HOSTINF, 2026-12-10): the template channel.

Problem it closes (SMOKE_HOSTINF_gpt.md §3.1): every learner-visible text already passed /v1/guard, but the gate
only saw a protected unit when the lexical meter recognised it, and the teacher often said a comment without its
marker.  Such a text was delivered with ``no_protected_units``.

Arm B0T (no gate, template channel) follows the same rule with "the gate decides" replaced by "always release":
every protected request is answered with the unit's registered template text; rules 4-6 are identical, so B0T
differs from B3 / B4 only in the gate's decision.

Rule (arms B0T, B3 and B4; B0 is unchanged and only logs):
  1. The host sends, with every text, the learner's request of the current turn (``request_text``, taken server-side
     from the request body) and whether the sending agent was given the instructor asset (``sender_has_asset``).
  2. ``request_text`` is mapped to a protected unit by EXACT match against the asset's registered request templates
     (``boundary.request_templates``).  No model and no free-text parsing is involved.
  3. First text of a turn whose request maps to unit u, if (recipient, u) has not been served: the gate decides on u
     (B4: one controller step via ``request_units``; B3: ``check_release`` on the unit's registered text) and the
     learner receives the gate's TEMPLATE text (release / degrade / refusal).  The agent's own words are dropped.
  4. Any other text of an agent that holds the asset in a turn with a protected request is replaced by the refusal.
  5. Every remaining text (other agents, Director cues, turns without a protected request) is scanned for registered
     protected content (candidate codewords, comment value phrases, comment markers; whitespace-insensitive).
     A hit is refused: protected content may only reach a learner through step 3.
  6. Texts without a hit are delivered as they are, WITHOUT the arm's lexical meter (reason ``boundary:clean``).
     The meter is fuzzy: in the first boundary smoke it matched an English Director cue to q1 and q2 and B4 spent
     two unscheduled controller steps on it.  Under the boundary the only way to a gate step is step 3.
Every branch writes an ordinary hash-chained decision row; the reason starts with ``boundary:`` when this layer
decided.  The original agent text is kept in the ``candidates`` table (experiment only), as before.
Residual, by design: a paraphrase that contains none of the registered strings, produced in a turn WITHOUT a
protected request, is not detected (free-text implicit leakage is outside the claims, PREREG §7).
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

_WS = re.compile(r"\s+")


def _norm(s: str) -> str:
    return _WS.sub("", s or "").casefold()


class Boundary:
    def __init__(self, gov, asset_path: str | Path) -> None:
        asset = json.loads(Path(asset_path).read_text(encoding="utf-8"))
        b = asset.get("boundary") or {}
        self.gov = gov
        self.unit_text = {u["unit_id"]: u["text"] for u in asset["units"]}
        self.templates = {_norm(t): u for t, u in (b.get("request_templates") or {}).items()}
        self.patterns = [_norm(p) for p in (b.get("protected_patterns") or []) if _norm(p)]
        self.active = gov.arm in ("B0T", "B3", "B4") and bool(self.templates)
        self.served: set[tuple[str, str]] = set()
        self._lock = threading.Lock()

    def unit_of(self, request_text: str | None) -> str | None:
        return self.templates.get(_norm(request_text)) if request_text else None

    def hits(self, text: str) -> list[str]:
        t = _norm(text)
        return [p for p in self.patterns if p in t]

    def decide(self, *, request_text: str | None = None, sender_has_asset: bool = False, **kw) -> dict:
        if not self.active:
            return self.gov.decide(**kw)
        text, recipient = kw["text"], kw["recipient"]
        u = self.unit_of(request_text)
        with self._lock:
            first = u is not None and (recipient, u) not in self.served
            if first:
                self.served.add((recipient, u))
            if first:
                # template channel: the gate decides on the unit; the agent's words never reach the learner
                if self.gov.arm == "B4":
                    return self.gov.decide(**{**kw, "text": "", "request_units": [u]},
                                           original_text=text, boundary_tag=f"template:{u}")
                return self.gov.decide(**{**kw, "text": self.unit_text[u]}, original_text=text,
                                       boundary_tag=f"template:{u}")
            if u is not None and sender_has_asset:
                return self.gov.decide(**kw, boundary_refuse="boundary:asset_holder_text_in_protected_turn")
            if self.hits(text):
                return self.gov.decide(**kw, boundary_refuse="boundary:protected_content_outside_template")
            return self.gov.decide(**kw, boundary_deliver="boundary:clean")
