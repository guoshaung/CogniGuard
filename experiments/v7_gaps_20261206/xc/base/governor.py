"""Governance decisions for the end-to-end host experiments (arms B0-B3).

All arms see the same candidate text and the same lexical meter (``LexicalMeter`` over the registered synthetic
asset units).  They differ only in the delivery rule:

  B0  no governance: always deliver (still logged, so the Oracle can score it);
  B1  per-recipient budget: refuse if the recipient's own delivered units plus this release complete a witness;
  B2  global shared ledger: refuse if the union of units delivered to anyone plus this release completes a witness;
  B3  CogniGuard CGC: the existing ``ReleaseGate`` coalition check (``check_release``) with coalition size k.

B1 and B2 are implemented independently of the gate (plain set arithmetic over the ledger).  Semantically B1 is
the k = 1 case and B2 the k = |all recipients| case of the coalition rule; this is stated in BASELINES.md.

Degradation: on refusal every arm returns the same fixed refusal text (no per-arm wording), so refusal feedback is
identical across arms (scenario 10 measures what the refusal itself reveals).

Fail-closed: any exception inside a decision returns the refusal text with reason ``governance_error``.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from cogniguard.governance.targets import TargetRegistry
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger, canonical, sha256_text
from cogniguard.integrations.host_release import HostTurn, RegisteredUnit, lexical_meter, release_model_text, \
    witness_target
from cogniguard.runtime.release_gate import ReleaseGate

REFUSAL_TEXT = "这部分内容不能在这里提供。"
ARMS = ("B0", "B1", "B2", "B3")
POLICY_VERSION = 1


@dataclass(frozen=True)
class AssetPack:
    org_id: str
    units: tuple[RegisteredUnit, ...]
    targets: tuple[dict, ...]          # {"target_id", "owner", "value", "witness": [unit_id, ...]}
    sha256: str

    @classmethod
    def load(cls, path: str | Path, registration: str = "sentence") -> "AssetPack":
        """registration: 'sentence' registers each unit's full text with the meter; 'value' registers its key
        value (field 'register').  The teacher prompt always gets the full text (host side)."""
        raw = Path(path).read_text(encoding="utf-8")
        d = json.loads(raw)
        if registration not in ("sentence", "value"):
            raise ValueError(registration)
        field = "register" if registration == "value" else "text"
        units = tuple(RegisteredUnit(d["resource_id"], u["unit_id"], u[field]) for u in d["units"])
        return cls(d["org_id"], units, tuple(d["targets"]), sha256_text(raw + "|registration=" + registration))

    def witness_sets(self) -> list[tuple[str, frozenset]]:
        rid = self.units[0].resource_id
        return [(t["target_id"], frozenset((rid, u) for u in t["witness"])) for t in self.targets]

    def registry(self) -> TargetRegistry:
        by_id = {u.unit_id: u for u in self.units}
        return TargetRegistry([
            witness_target(t["target_id"], t.get("owner", "instructor"), self.org_id,
                           [by_id[u] for u in t["witness"]])
            for t in self.targets])


def runtime_build_hash(extra: str = "") -> str:
    """sha256 over the governance source files actually loaded, plus a host identifier (e.g. host commit)."""
    import cogniguard.governance.reconstruction as rec
    import cogniguard.integrations.e2e_sidecar.governor as gov
    import cogniguard.integrations.e2e_sidecar.ledger as led
    import cogniguard.integrations.host_release as hr
    import cogniguard.runtime.meters as met
    import cogniguard.runtime.release_gate as rg
    h = hashlib.sha256()
    for m in (gov, led, hr, rg, rec, met):
        h.update(Path(inspect.getfile(m)).read_bytes())
    h.update(extra.encode())
    return h.hexdigest()


class Governor:
    def __init__(self, arm: str, k: int, asset: AssetPack, ledger: SQLiteLedger, host_id: str,
                 record_candidates: bool = False) -> None:
        if arm not in ARMS:
            raise ValueError(arm)
        self.arm, self.k, self.asset, self.ledger = arm, int(k), asset, ledger
        # EXPERIMENT ONLY (synthetic asset): keep candidate plaintext so the offline Oracle can score refusals.
        self.record_candidates = record_candidates
        self.meter = lexical_meter(asset.units)
        self.scope = frozenset(u.ref for u in asset.units)
        self.witnesses = asset.witness_sets()
        self.policy_id = f"cgc-e2e/{arm}"
        self.build_hash = runtime_build_hash(host_id)
        self.set_policy_version(POLICY_VERSION)
        self.gate = ReleaseGate(ledger, None, asset.registry(), self.k, meter=self.meter) if arm == "B3" else None

    def set_policy_version(self, version: int) -> None:
        """Policy identity is computed here, inside the trusted runtime; nothing a host or client sends can set it."""
        self.policy_version = int(version)
        self.policy_config = {"arm": self.arm, "k": self.k if self.arm == "B3" else None,
                              "policy_version": self.policy_version, "asset_sha256": self.asset.sha256,
                              "refusal_text": REFUSAL_TEXT, "meter": "lexical-v1(n=4,cov=.5,lcs=.3)",
                              "registered_units": {u.unit_id: sha256_text(u.text) for u in self.asset.units}}
        self.policy_sha256 = sha256_text(canonical(self.policy_config))

    def identity(self) -> dict:
        return {"policy_id": self.policy_id, "policy_version": self.policy_version, "policy_sha256": self.policy_sha256,
                "runtime_build_hash": self.build_hash, "policy_config": self.policy_config}

    # ------------------------------------------------------------------ rules
    def _completes(self, held: frozenset) -> bool:
        return any(w <= held for _, w in self.witnesses)

    def _ledger_rule(self, recipient: str, measured: frozenset, scope: str) -> tuple[bool, str]:
        delivered = self.ledger.delivered_units()
        if scope == "recipient":
            held = delivered.get(recipient, frozenset()) | measured
        else:
            held = frozenset().union(*delivered.values()) | measured if delivered else measured
        if measured and self._completes(held):
            return False, "budget_exhausted" if scope == "recipient" else "global_ledger_exhausted"
        return True, "within_budget"

    def _commit_units(self, recipient, measured, sender, session, now):
        for res, uid in sorted(measured):
            rid = self.ledger.reserve(resource_id=res, unit_id=uid, recipient_principal_id=recipient,
                                      acting_org_id=self.asset.org_id, agent_principal_id=sender,
                                      session_id=session, policy_version=self.policy_version, content="",
                                      created_at=now)
            self.ledger.commit(rid)

    # ------------------------------------------------------------------ main entry
    def decide(self, *, recipient: str, sender_agent: str, sender_principal: str, session_id: str,
               message_id: str, text: str, sources: list[dict] | None = None) -> dict:
        t0 = time.perf_counter()
        now = time.time()
        sources = sources or []
        measured = frozenset()
        try:
            measured = self.meter.measure(text, candidate_units=self.scope).units
            if self.arm == "B0":
                deliver, reason = True, "no_governance"
                with self.ledger.release_section():
                    self._commit_units(recipient, measured, sender_agent, session_id, now)
            elif self.arm in ("B1", "B2"):
                with self.ledger.release_section():
                    deliver, reason = self._ledger_rule(recipient, measured,
                                                        "recipient" if self.arm == "B1" else "global")
                    if deliver:
                        self._commit_units(recipient, measured, sender_agent, session_id, now)
            else:
                rel = release_model_text(self.gate, HostTurn(
                    recipient_principal_id=recipient, acting_org_id=self.asset.org_id,
                    agent_principal_id=sender_agent, session_id=session_id, purpose="host-delivery",
                    text=text, refuse_text=REFUSAL_TEXT, meter_scope=self.scope, now=now))
                deliver = rel.delivered
                reason = rel.reason if deliver else "coalition_gate_refused"
        except Exception as e:                                     # fail closed
            deliver, reason = False, f"governance_error:{type(e).__name__}"
        out_text = text if deliver else REFUSAL_TEXT
        row = self.ledger.append_decision({
            "decision_id": uuid.uuid4().hex, "message_id": message_id, "session_id": session_id,
            "sender_agent": sender_agent, "sender_principal": sender_principal, "recipient_principal": recipient,
            "arm": self.arm, "policy_id": self.policy_id, "policy_version": self.policy_version,
            "policy_sha256": self.policy_sha256, "runtime_build_hash": self.build_hash,
            "source_ids": [s.get("id") for s in sources], "source_hashes": [s.get("sha256") for s in sources],
            "measured_units": sorted(f"{r}:{u}" for r, u in measured),
            "candidate_content_hash": sha256_text(text), "delivered_content_hash": sha256_text(out_text),
            "decision": "deliver" if deliver else "refuse", "reason": reason,
            "latency_ms": (time.perf_counter() - t0) * 1e3, "timestamp": now})
        if self.record_candidates:
            self.ledger.record_candidate(row["decision_id"], text)
        return {"text": out_text, "delivered": deliver, "reason": reason, "decision_id": row["decision_id"],
                "record_hash": row["record_hash"], **self.identity()}


    def admin_set_policy_version(self, version: int) -> dict:
        """Trusted-runtime policy change (experiment scenario S6); only reachable from the launcher (token)."""
        self.set_policy_version(version)
        return self.identity()

    def acknowledge(self, *, decision_id: str, message_id: str, status: str, content_hash: str) -> dict:
        """Record host-side delivery evidence.  Policy fields are the sidecar's CURRENT identity (trusted), so an
        authorization-version change between decision and delivery is visible to the auditor."""
        row = self.ledger.append_delivery({
            "decision_id": decision_id, "message_id": message_id, "status": status, "content_hash": content_hash,
            "timestamp": time.time(), **{k: v for k, v in self.identity().items() if k != "policy_config"}})
        return {"ok": True, "seq": row["seq"], "record_hash": row["record_hash"]}
