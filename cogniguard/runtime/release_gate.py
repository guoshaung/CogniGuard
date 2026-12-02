"""Domain-independent release gate. Callers pass resource and unit ids as strings."""

from __future__ import annotations

import math
import weakref
from dataclasses import dataclass, replace
from threading import Lock
from typing import Literal

from cogniguard.governance.meter import DisclosureMeter
from cogniguard.governance.reconstruction import check_release, residual_distance
from cogniguard.runtime.disclosure_store import ReleaseBusy

# One lock per store object. Every gate that shares that object must take it,
# including gates created by different pipelines. The guard lock only protects
# the table itself.
_store_locks: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()
_store_locks_guard = Lock()


def _lock_for_store(store) -> Lock:
    with _store_locks_guard:
        lock = _store_locks.get(store)
        if lock is None:
            lock = Lock()
            _store_locks[store] = lock
        return lock


@dataclass(frozen=True)
class UnitRelease:
    resource_id: str
    unit_id: str
    content: str
    exposure_delta: float = 0.0


@dataclass(frozen=True)
class Candidate:
    """One way to answer. units may be empty when nothing protected is disclosed."""

    name: str
    units: tuple[UnitRelease, ...]
    utility: float
    text: str | None = None
    meter_scope: frozenset[tuple[str, str]] = frozenset()


@dataclass(frozen=True)
class ReleaseRequest:
    recipient_principal_id: str
    acting_org_id: str
    agent_principal_id: str
    session_id: str
    purpose: str
    units: tuple[UnitRelease, ...]
    now: float
    text: str | None = None
    meter_scope: frozenset[tuple[str, str]] = frozenset()


@dataclass(frozen=True)
class CommitContext:
    """Who the commit-time authorization check is for. No unit text."""

    recipient_principal_id: str
    purpose: str
    acting_org_id: str


@dataclass(frozen=True)
class GateDecision:
    allowed: bool
    reason: Literal[
        "ok", "unauthorized", "reconstruction", "busy", "no_safe_candidate", "meter_error"
    ]
    receipt_ids: tuple[str, ...]
    evidence: dict
    # (resource_id, policy_version) captured for each reserved unit, same order.
    unit_versions: tuple[tuple[str, int], ...] = ()
    commit_context: CommitContext | None = None


def _targets_for_release(registry, release: frozenset):
    found = {}
    for unit in release:
        for target in registry.targets_for_unit(unit):
            found.setdefault(target.target_id, target)
    return tuple(found[target_id] for target_id in sorted(found))


class ReleaseGate:
    """Authorize, check reconstruction, and reserve under two locks.

    Gates for the same store object share a process lock. Inside that lock,
    a MySQL named lock covers every connection to the same database, so two
    store objects cannot both pass a coalition test against the same witness.
    """

    def __init__(
        self,
        store,
        access_registry=None,
        target_registry=None,
        coalition_k=None,
        registry_holder=None,
        *,
        meter: DisclosureMeter | None = None,
    ) -> None:
        self.store = store
        self.access_registry = access_registry
        self.target_registry = target_registry
        self.coalition_k = coalition_k
        self.registry_holder = registry_holder
        self.meter = meter
        self._lock = _lock_for_store(store)

    def _expand(
        self,
        units: tuple[UnitRelease, ...],
        text: str | None,
        scope: frozenset[tuple[str, str]],
    ) -> tuple[tuple[UnitRelease, ...], dict]:
        """Union declared units with units the meter discloses.

        Declared units stay in place. Newly disclosed units are appended in
        `(resource_id, unit_id)` order. Measurement uses only the text, so
        callers run this before taking the store lock.
        """
        if self.meter is None or text is None:
            return units, {}
        declared = frozenset((unit.resource_id, unit.unit_id) for unit in units)
        measured = self.meter.measure(text, candidate_units=scope | declared)
        extra = sorted(measured.units - declared)
        if extra:
            units = units + tuple(
                UnitRelease(resource_id, unit_id, content=text, exposure_delta=1.0)
                for resource_id, unit_id in extra
            )
        return units, {"meter_method": measured.method, "metered_unit_count": len(measured.units)}

    def evaluate_and_reserve(self, req: ReleaseRequest) -> GateDecision:
        try:
            units, meter_info = self._expand(req.units, req.text, req.meter_scope)
        except Exception:
            return GateDecision(False, "meter_error", (), {})
        if units is not req.units:
            req = replace(req, units=units)
        with self._lock:
            try:
                with self.store.release_section():
                    registry = self._registry()
                    denied = self._authorization(req, registry)
                    if denied is not None:
                        if meter_info:
                            denied.evidence.update(meter_info)
                        return denied
                    evidence, denied = self._reconstruction(req)
                    if meter_info:
                        evidence.update(meter_info)
                    if denied is not None:
                        return denied
                    unit_versions = tuple(
                        (unit.resource_id, _policy_version(registry, unit.resource_id))
                        for unit in req.units
                    )
                    receipt_ids = tuple(
                        self._reserve_unit(req, unit, version)
                        for unit, (_, version) in zip(req.units, unit_versions)
                    )
                    return GateDecision(
                        True,
                        "ok",
                        receipt_ids,
                        evidence,
                        unit_versions,
                        CommitContext(
                            req.recipient_principal_id,
                            req.purpose,
                            req.acting_org_id,
                        ),
                    )
            except ReleaseBusy:
                return GateDecision(False, "busy", (), {})

    def select_and_reserve(
        self,
        req_base: ReleaseRequest,
        candidates,
        price_lambda: float = 0.0,
        decay: float = 1.0,
    ) -> tuple[Candidate | None, GateDecision]:
        """Pick the highest-scoring safe candidate and reserve only that one."""
        offered = tuple(candidates)
        expanded: list[Candidate] = []
        meter_info: dict[int, dict] = {}
        errors = 0
        for candidate in offered:
            try:
                units, info = self._expand(candidate.units, candidate.text, candidate.meter_scope)
            except Exception:
                errors += 1
                continue
            if units is not candidate.units:
                candidate = replace(candidate, units=units)
            expanded.append(candidate)
            if info:
                meter_info[id(candidate)] = info
        with self._lock:
            try:
                with self.store.release_section():
                    chosen, decision = self._select_and_reserve(
                        req_base, tuple(expanded), price_lambda, decay
                    )
            except ReleaseBusy:
                return None, GateDecision(False, "busy", (), {})
        if errors:
            decision.evidence["meter_error_count"] = errors
            decision.evidence["candidate_count"] = len(offered)
        if chosen is not None:
            info = meter_info.get(id(chosen))
            if info:
                decision.evidence.update(info)
        return chosen, decision

    def commit(self, decision: GateDecision, now: float) -> bool:
        with self._lock:
            with self.store.release_section():
                registry = self._registry()
                if registry is not None and not _still_authorized(registry, decision, now):
                    for receipt_id in decision.receipt_ids:
                        self.store.cancel(receipt_id)
                    return False
                for receipt_id in decision.receipt_ids:
                    self.store.commit(receipt_id)
                return True

    def release_with_policy(
        self,
        req_base: ReleaseRequest,
        policy,
        ledger,
        key,
        task,
        world,
        rng,
        *,
        prior,
        held0,
        unit_ref,
        tol: float = 1e-7,
    ):
        """G5: probabilistic + combinatorial disclosure decision on the runtime path.

        ``policy`` (cogniguard.runtime.disclosure_policy.DisclosurePolicy) picks the operator from public state;
        the realised output is re-checked against BOTH bounds (fail closed); a released unit additionally passes the
        compositional check and is reserved/committed as a receipt. ``world`` is the data owner's true value and is
        used only to realise the chosen mechanism's output.
        """
        from cogniguard.runtime.disclosure_policy import PolicyRelease, posterior, realise

        model = policy.model
        belief, held = ledger.get(key, prior, held0)
        thr = model.threshold(belief)
        item = policy.choose(belief, held, task)
        out = realise(item, world, rng)
        post = posterior(belief, item, out)
        new_held = held | {item.unit} if out[0] == "R" else held
        evidence = {"arm": policy.arm, "kind": item.kind, "output_kind": out[0], "threshold": thr,
                    "vmax_before": model.vmax(belief), "vmax_after": model.vmax(post) if post else None,
                    "expected_utility": item.expected_utility}
        prob_ok = bool(post) and model.vmax(post) <= thr + tol
        comb_ok = model.comb_safe(new_held)
        evidence.update({"prob_ok": prob_ok, "comb_ok": comb_ok})
        if not (prob_ok and comb_ok):
            evidence["fail_closed"] = "bound"
            self._audit(req_base, evidence)
            return PolicyRelease(("X",), None, item, True, evidence)
        if out[0] == "R":
            resource_id, unit_id = unit_ref(item.unit)
            chosen, decision = self.select_and_reserve(
                req_base,
                (Candidate("release", (UnitRelease(resource_id, unit_id, repr(item.unit)),), 1.0),
                 Candidate("refuse", (), 0.0)),
            )
            committed = self.commit(decision, req_base.now) if decision.allowed else False
            evidence.update({"gate_reason": decision.reason, "receipt_ids": list(decision.receipt_ids)})
            if not (committed and chosen is not None and chosen.name == "release"):
                evidence["fail_closed"] = "composition_gate"
                self._audit(req_base, evidence)
                return PolicyRelease(("X",), None, item, True, evidence)
        ledger.put(key, post, new_held)
        self._audit(req_base, evidence)
        return PolicyRelease(out, item.unit if out[0] == "R" else None, item, False, evidence)

    def _audit(self, req_base: ReleaseRequest, evidence: dict) -> None:
        """G6: append the decision evidence to an optional persistent hash-chained log (``self.audit_log``)."""
        log = getattr(self, "audit_log", None)
        if log is not None:
            log.append({"recipient": req_base.recipient_principal_id, "session": req_base.session_id,
                        "now": req_base.now, **evidence})

    def cancel(self, decision: GateDecision) -> None:
        for receipt_id in decision.receipt_ids:
            self.store.cancel(receipt_id)

    def _select_and_reserve(
        self,
        req_base: ReleaseRequest,
        candidates: tuple[Candidate, ...],
        price_lambda: float,
        decay: float,
    ) -> tuple[Candidate | None, GateDecision]:
        registry = self._registry()
        authorized: list[tuple[Candidate, ReleaseRequest]] = []
        for candidate in candidates:
            req = replace(req_base, units=candidate.units)
            if self._authorization(req, registry) is not None:
                continue
            authorized.append((candidate, req))
        knowledge = self._knowledge_for(req for _, req in authorized)
        accepted: list[tuple[float, int, str, Candidate, ReleaseRequest]] = []
        for candidate, req in authorized:
            if not self._coalition_allows(req, knowledge):
                continue
            score = candidate.utility - price_lambda * self._release_price(req, knowledge, decay)
            accepted.append((score, len(candidate.units), candidate.name, candidate, req))
        evidence = {
            "candidate_count": len(candidates),
            "accepted_count": len(accepted),
            "selected": "",
        }
        if not accepted:
            return None, GateDecision(False, "no_safe_candidate", (), evidence)
        accepted.sort(key=lambda item: (-item[0], item[1], item[2]))
        _score, _count, _name, candidate, req = accepted[0]
        evidence["selected"] = candidate.name
        unit_versions = tuple(
            (unit.resource_id, _policy_version(registry, unit.resource_id)) for unit in req.units
        )
        receipt_ids = tuple(
            self._reserve_unit(req, unit, version)
            for unit, (_, version) in zip(req.units, unit_versions)
        )
        return candidate, GateDecision(
            True,
            "ok",
            receipt_ids,
            evidence,
            unit_versions,
            CommitContext(req.recipient_principal_id, req.purpose, req.acting_org_id),
        )

    def _knowledge_for(self, requests) -> dict:
        if self.target_registry is None or self.coalition_k is None:
            return {}
        units: set[tuple[str, str]] = set()
        for req in requests:
            release = frozenset((unit.resource_id, unit.unit_id) for unit in req.units)
            for target in _targets_for_release(self.target_registry, release):
                for witness in target.witness_sets:
                    units.update(witness)
        return self.store.holders_of(units)

    def _coalition_allows(self, req: ReleaseRequest, knowledge: dict) -> bool:
        if self.target_registry is None or self.coalition_k is None:
            return True
        release = frozenset((unit.resource_id, unit.unit_id) for unit in req.units)
        verdict = check_release(
            self.target_registry,
            req.recipient_principal_id,
            release,
            knowledge,
            self.coalition_k,
        )
        return verdict.safe

    def _release_price(self, req: ReleaseRequest, knowledge: dict, decay: float) -> float:
        if self.target_registry is None or self.coalition_k is None:
            return 0.0
        release = frozenset((unit.resource_id, unit.unit_id) for unit in req.units)
        distances = residual_distance(
            self.target_registry,
            req.recipient_principal_id,
            release,
            knowledge,
            self.coalition_k,
        )
        total = 0.0
        for target_id, distance in distances.items():
            value = float(self.target_registry.get(target_id).value)
            total += value * math.exp(-decay * distance)
        return total

    def _registry(self):
        if self.registry_holder is not None:
            return self.registry_holder.current()
        return self.access_registry

    def _authorization(self, req: ReleaseRequest, registry) -> GateDecision | None:
        if registry is None:
            return None
        for unit in req.units:
            if not registry.is_authorized(
                req.recipient_principal_id,
                unit.resource_id,
                req.purpose,
                req.acting_org_id,
                req.now,
            ):
                return GateDecision(False, "unauthorized", (), {})
        return None

    def _reconstruction(self, req: ReleaseRequest) -> tuple[dict, GateDecision | None]:
        if self.target_registry is None or self.coalition_k is None:
            return {}, None
        release = frozenset((unit.resource_id, unit.unit_id) for unit in req.units)
        targets = _targets_for_release(self.target_registry, release)
        units: set[tuple[str, str]] = set()
        for target in targets:
            for witness in target.witness_sets:
                units.update(witness)
        knowledge = self.store.holders_of(units)
        verdict = check_release(
            self.target_registry,
            req.recipient_principal_id,
            release,
            knowledge,
            self.coalition_k,
        )
        # Counts only. Holder ids and unit text stay out of the evidence.
        evidence = {
            "target_count": len(targets),
            "violation_count": len(verdict.violations),
        }
        if not verdict.safe:
            return evidence, GateDecision(False, "reconstruction", (), evidence)
        return evidence, None

    def _reserve_unit(self, req: ReleaseRequest, unit: UnitRelease, policy_version: int) -> str:
        return self.store.reserve(
            resource_id=unit.resource_id,
            unit_id=unit.unit_id,
            recipient_principal_id=req.recipient_principal_id,
            acting_org_id=req.acting_org_id,
            agent_principal_id=req.agent_principal_id,
            session_id=req.session_id,
            policy_version=policy_version,
            content=unit.content,
            created_at=req.now,
            exposure_delta=unit.exposure_delta,
        )


def _policy_version(registry, resource_id: str) -> int:
    if registry is None:
        return 0
    ownership = registry.owner_of(resource_id)
    if ownership is None:
        return 0
    return int(ownership.policy_version)


def _still_authorized(registry, decision: GateDecision, now: float) -> bool:
    context = decision.commit_context
    if context is None or len(decision.unit_versions) != len(decision.receipt_ids):
        return not decision.receipt_ids
    for resource_id, policy_version in decision.unit_versions:
        ownership = registry.owner_of(resource_id)
        if ownership is None or int(ownership.policy_version) != int(policy_version):
            return False
        if not registry.is_authorized(
            context.recipient_principal_id,
            resource_id,
            context.purpose,
            context.acting_org_id,
            now,
        ):
            return False
    return True
