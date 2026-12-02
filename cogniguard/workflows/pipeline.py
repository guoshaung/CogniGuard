"""Fine-grained graph execution of the existing offline protection pipeline.

Sensitive objects live only in per-call Runtime context, not graph channels.
No checkpointing or automatic retries: domain budget commits are side effects.
"""

from __future__ import annotations

import time
from copy import deepcopy
from dataclasses import dataclass, field
from threading import RLock
from typing import Any, Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from cogniguard.governance.evidence import (
    ContextBoundary,
    DomainEvidence,
    EvidenceEnvelope,
    Principal,
    Purpose,
)
from cogniguard.governance.meter import DisclosureMeter
from cogniguard.governance.reconstruction import check_release
from cogniguard.observability.telemetry import (
    LangSmithMonitor,
    SafeTelemetry,
    active_recorder,
    request_observation,
)
from cogniguard.protection.retrieval import inspect_candidate_resources
from cogniguard.runtime.protection_context import (
    active_protection,
    charge_domain_budget,
    register_profile_context,
    register_retrieval_context,
)
from cogniguard.runtime.release_gate import (
    Candidate,
    GateDecision,
    ReleaseGate,
    ReleaseRequest,
    UnitRelease,
)
from core.access import AccessScope
from core.domain import DomainServices, ProtectionResult
from core.teaching import build_teaching_input, generate_offline_answer
from protection.common.schemas import ControlledResource
from protection.student_profile.src.fopd.context_card import build_context_card
from protection.student_profile.src.fopd.task_parser import parse_task
from protection.student_profile.src.pipeline.ag2_simulator import build_ag2_request
from protection.teacher_resource.src.c2rag.retriever import CopyrightAwareRetriever
from protection.teacher_resource.src.c2rag.return_policy import (
    explain_return_policy,
    produce_controlled_resource,
    render_controlled_resource,
)
from protection.teacher_resource.src.c2rag.source_trace import build_source_trace


@dataclass
class AdapterProtectionResult(ProtectionResult):
    """Do not mislabel an injected generator as the built-in offline rule."""

    def to_dict(self):
        return {**super().to_dict(), "execution_mode": "adapter_supplied"}


class ExecutionState(TypedDict, total=False):
    run_id: str
    stage: str
    resource_required: bool
    selected_count: int
    candidate_count: int
    privacy_before: float
    privacy_after: float
    privacy_exhausted: bool
    resource_exposure: float
    watermark_enabled: bool
    governance_enabled: bool
    blocked: bool
    completed: bool
    decision_code: int


@dataclass
class ProtectedText:
    text: str
    provenance_valid: bool = True
    evidence: dict = field(default_factory=dict)


@dataclass
class Frame:
    owner: "LangGraphProtectionPipeline"
    profile: Any
    question: dict
    access: AccessScope
    recorder: SafeTelemetry
    task: Any = None
    selected: list = field(default_factory=list)
    card: str = ""
    retrieved: list = field(default_factory=list)
    retrieval_evidence: dict = field(default_factory=dict)
    controlled: Any = None
    privacy: dict = field(default_factory=dict)
    teaching: Any = None
    answer: str = ""
    protected: ProtectedText | None = None
    result: ProtectionResult | None = None
    disclosure_receipt_ids: list = field(default_factory=list)
    disclosure_committed: list = field(default_factory=list)
    disclosure_cancelled: list = field(default_factory=list)
    disclosure_settled: bool = False
    release_gate: ReleaseGate | None = None
    release_decision: GateDecision | None = None
    metered: tuple[UnitRelease, ...] | None = None
    meter_info: dict | None = None
    meter_failed: bool = False


@dataclass
class RunContext:
    frame: Frame


def stage(name):
    def decorate(fn):
        def invoke(state: ExecutionState, runtime: Runtime[RunContext]):
            frame = runtime.context.frame
            with frame.recorder.span(name) as metrics:
                update = fn(frame, state) or {}
                metrics.update(update)
                return {"stage": name, **update}

        # Keep the actual (state, runtime) signature visible to LangGraph.
        invoke.__name__ = name
        return invoke

    return decorate


@stage("authorize")
def authorize(f, state):
    f.task = parse_task(f.question)
    f.access.authorize(f.profile, f.task)
    if f.owner._subject is not None and f.owner._subject != f.profile.student_id:
        raise PermissionError("Create a fresh pipeline for another student/session")
    f.owner._subject = f.profile.student_id
    f.owner.round_number += 1
    return {"resource_required": bool(f.task.need_resource)}


@stage("minimize_profile")
def minimize_profile(f, state):
    f.selected = f.owner.selector.select(f.owner.profile_policy.filter(f.profile), f.task)
    f.card, _ = build_context_card(f.profile, f.task, f.selected)
    register_profile_context(
        profile=f.profile, approved_context=f.card, selected_records=f.selected
    )
    return {"selected_count": len(f.selected)}


@stage("retrieve")
def retrieve(f, state):
    if f.access.registry is not None:
        now = time.time()
        allowed = [r for r in f.owner.resources if f.access.permits(r.resource_id, now)]
        retriever = CopyrightAwareRetriever(allowed, f.owner.budget, f.owner.config)
    else:
        retriever = f.owner.retriever
        if f.access.resource_ids is not None:
            allowed = [r for r in f.owner.resources if r.resource_id in f.access.resource_ids]
            retriever = CopyrightAwareRetriever(allowed, f.owner.budget, f.owner.config)
    retrieved = retriever.retrieve(build_ag2_request(f.task, f.card), f.task, f.card)
    inspection = inspect_candidate_resources(
        [item.resource for item in retrieved], guard=f.owner.retrieval_guard
    )
    f.retrieval_evidence = dict(inspection.evidence)
    # Inspection precedes the single C2-RAG release/budget/source-trace commit.
    f.retrieved = [
        type(item)(resource, item.score, deepcopy(item.components))
        for item, resource in zip(retrieved, inspection.resources)
    ]
    return {"candidate_count": len(f.retrieved)}


def _revert_unreleased_charge(budget, controlled) -> None:
    chunk_id = controlled.resource.chunk_id
    before = controlled.exposure_before
    if before == 0.0:
        budget.values.pop(chunk_id, None)
    else:
        budget.values[chunk_id] = before
    if budget.recent_hits and budget.recent_hits[-1] == chunk_id:
        budget.recent_hits.pop()


def _replace_controlled_with_refusal(f, retrieval_trace) -> None:
    """Rebuild f.controlled the way C²-RAG records a refusal. No substitute text."""
    controlled = f.controlled
    resource = controlled.resource
    budget = f.owner.budget
    # produce_controlled_resource already charged the quote. Put that back so
    # the refusal is the only ledger update.
    _revert_unreleased_charge(budget, controlled)
    config = f.owner.config
    exposure_before = budget.get(resource.chunk_id)
    text, extra = render_controlled_resource(resource, "refuse", config)
    explanation = explain_return_policy(resource, exposure_before, "refuse", config)
    exposure_info = budget.update(resource, text)
    trace = build_source_trace(
        resource=resource,
        mode="refuse",
        exposure_before=exposure_before,
        exposure_after=exposure_info["after"],
        extra=extra,
        controlled_text=text,
        retrieval_trace=retrieval_trace,
        policy_reason=str(explanation["policy_reason"]),
        decision_factors=explanation,
    )
    f.controlled = ControlledResource(
        mode="refuse",
        text=text,
        resource=resource,
        exposure_before=exposure_before,
        exposure_after=exposure_info["after"],
        source_trace=trace,
    )


def _make_release_gate(f) -> ReleaseGate:
    # Units are already metered. Passing the meter again would count the text twice.
    return ReleaseGate(
        f.owner.disclosure_store,
        access_registry=f.access.registry,
        target_registry=f.owner.target_registry,
        coalition_k=f.owner.coalition_k,
        registry_holder=f.owner.registry_holder,
    )


def _exposure_delta(f) -> float:
    if f.controlled is None:
        return 0.0
    return max(0.0, f.controlled.exposure_after - f.controlled.exposure_before)


def _release_request(
    f, released: list[dict], units: tuple[UnitRelease, ...] | None = None
) -> ReleaseRequest:
    acting_org_id = "legacy" if f.access.acting_org_id is None else f.access.acting_org_id
    if units is None:
        delta = _exposure_delta(f)
        units = tuple(
            UnitRelease(item["resource_id"], item["chunk_id"], item["content"], delta)
            for item in released
        )
    return ReleaseRequest(
        recipient_principal_id=f.profile.student_id,
        acting_org_id=acting_org_id,
        agent_principal_id="graph-runtime",
        session_id=f.owner.session_id,
        purpose=f.access.purpose,
        units=units,
        now=time.time(),
    )


def _metered_units(f) -> tuple[UnitRelease, ...] | None:
    """Units disclosed by the configured meter. None means the rule path stays in charge.

    A refusal, a missing answer, or no meter skips measurement. One run measures once.
    """
    if f.owner.meter is None or f.controlled is None or f.controlled.mode == "refuse":
        return None
    if f.metered is not None:
        return f.metered
    scope = {
        (item.resource.resource_id, item.resource.chunk_id) for item in f.retrieved
    }
    measured = f.owner.meter.measure(f.controlled.text, candidate_units=frozenset(scope))
    text = f.controlled.text
    delta = _exposure_delta(f)
    units = tuple(
        UnitRelease(resource_id, unit_id, text, delta)
        for resource_id, unit_id in sorted(measured.units)
    )
    f.metered = units
    f.meter_info = {
        "meter_method": measured.method,
        "metered_unit_count": len(measured.units),
    }
    return units


def _record_meter_error(f, retrieval_trace) -> dict:
    """Refuse the answer and record the failure. No receipt is reserved here."""
    _replace_controlled_with_refusal(f, retrieval_trace)
    evidence = {
        "target_count": 0,
        "violation_count": 0,
        "decision": "refuse",
        "selected": "",
        "accepted_count": 0,
        "meter_error": True,
    }
    f.controlled.source_trace["coalition_check"] = evidence
    return evidence


def _remember_release(f, gate: ReleaseGate, decision: GateDecision) -> None:
    f.release_gate = gate
    f.release_decision = decision
    if decision.reason == "ok":
        f.disclosure_receipt_ids.extend(decision.receipt_ids)


def _mode_discloses(config: dict, mode: str) -> bool:
    rules = config.get("c2rag", {}).get("disclosure_rule") or {}
    if mode in rules:
        return bool(rules[mode])
    return mode != "refuse"


def _mode_utility(config: dict, mode: str) -> float:
    utilities = config.get("c2rag", {}).get("candidate_utility") or {}
    if mode in utilities:
        return float(utilities[mode])
    return {"quote": 1.0, "summary": 0.8, "outline": 0.6, "variant": 0.6}.get(mode, 0.0)


def _coalition_counts(f, units: tuple[UnitRelease, ...]) -> dict:
    """Count affected targets and violations for the disclosing candidate only."""
    release = frozenset((unit.resource_id, unit.unit_id) for unit in units)
    if not release:
        return {"target_count": 0, "violation_count": 0}
    registry = f.owner.target_registry
    targets = {}
    witness_units: set[tuple[str, str]] = set()
    for unit in release:
        for target in registry.targets_for_unit(unit):
            targets.setdefault(target.target_id, target)
    for target in targets.values():
        for witness in target.witness_sets:
            witness_units.update(witness)
    knowledge = f.owner.disclosure_store.holders_of(witness_units) if witness_units else {}
    verdict = check_release(
        registry,
        f.profile.student_id,
        release,
        knowledge,
        f.owner.coalition_k,
    )
    return {"target_count": len(targets), "violation_count": len(verdict.violations)}


def _refuse_reconstructable_release(f, retrieval_trace) -> dict | None:
    """Price the C²-RAG mode against refusal when coalition checks are enabled.

    The check runs only when a target registry, a coalition size, and a
    disclosure store are all configured. Evidence keeps a mode name and counts.
    """
    if f.meter_failed:
        # Refusal is already recorded. A later mode check would drop that evidence.
        return f.controlled.source_trace["coalition_check"]
    owner = f.owner
    controlled = f.controlled
    if (
        owner.target_registry is None
        or owner.coalition_k is None
        or owner.disclosure_store is None
        or controlled is None
        or controlled.mode == "refuse"
    ):
        return None
    resource = controlled.resource
    mode = controlled.mode
    if owner.meter is not None:
        try:
            units = _metered_units(f) or ()
        except Exception:
            return _record_meter_error(f, retrieval_trace)
    else:
        units = (
            (
                UnitRelease(
                    resource.resource_id,
                    resource.chunk_id,
                    controlled.text,
                    _exposure_delta(f),
                ),
            )
            if _mode_discloses(owner.config, mode)
            else ()
        )
    candidates = (
        Candidate(mode, units, _mode_utility(owner.config, mode)),
        Candidate("refuse", (), 0.0),
    )
    counts = _coalition_counts(f, units)
    gate = _make_release_gate(f)
    chosen, decision = gate.select_and_reserve(
        _release_request(f, []),
        candidates,
        price_lambda=owner.price_lambda,
        decay=owner.price_decay,
    )
    _remember_release(f, gate, decision)
    kept = chosen is not None and chosen.name != "refuse"
    if not kept:
        _replace_controlled_with_refusal(f, retrieval_trace)
    evidence = {
        "target_count": counts["target_count"],
        "violation_count": counts["violation_count"],
        "decision": "release" if kept else "refuse",
        "selected": decision.evidence.get("selected", ""),
        "accepted_count": decision.evidence.get("accepted_count", 0),
    }
    if owner.meter is not None and f.meter_info is not None:
        evidence["meter_method"] = f.meter_info["meter_method"]
        evidence["metered_unit_count"] = f.meter_info["metered_unit_count"]
    f.controlled.source_trace["coalition_check"] = evidence
    return evidence


@stage("control_resource")
def control_resource(f, state):
    retrieval_trace: list[dict] = []
    if f.retrieved:
        retrieval_trace = [
            {
                "rank": rank,
                "resource_id": item.resource.resource_id,
                "chunk_id": item.resource.chunk_id,
                "score": item.score,
                "components": item.components,
            }
            for rank, item in enumerate(f.retrieved, 1)
        ]
        f.controlled = produce_controlled_resource(
            f.retrieved[0].resource,
            f.owner.budget,
            f.owner.config,
            retrieval_trace=retrieval_trace,
        )
        if (
            f.owner.meter is not None
            and f.controlled is not None
            and f.controlled.mode != "refuse"
        ):
            try:
                _metered_units(f)
            except Exception:
                _record_meter_error(f, retrieval_trace)
                f.meter_failed = True
    coalition_evidence = _refuse_reconstructable_release(f, retrieval_trace)
    released = []
    if f.controlled is not None and f.controlled.mode != "refuse":
        charge_domain_budget(
            "copyright", max(0.0, f.controlled.exposure_after - f.controlled.exposure_before)
        )
        released.append(
            {
                "resource_id": f.controlled.resource.resource_id,
                "chunk_id": f.controlled.resource.chunk_id,
                "content": f.controlled.text,
                "return_mode": f.controlled.mode,
            }
        )
    evidence = f.retrieval_evidence
    if coalition_evidence is not None:
        evidence = {**dict(f.retrieval_evidence), "coalition_check": coalition_evidence}
    register_retrieval_context(
        protected_resources=f.owner.resources,
        approved_chunks=released,
        approved_source_ids=[item["resource_id"] for item in released],
        evidence=evidence,
    )
    if f.owner.disclosure_store is not None:
        _reserve_disclosures(f, released)
    return {"resource_exposure": float(f.controlled.exposure_after) if f.controlled else 0.0}


@stage("measure_privacy")
def measure_privacy(f, state):
    f.privacy = f.owner.privacy_ledger.measure_and_commit(
        f.profile, [x.record.record_id for x in f.selected], f.card
    ).to_dict()
    if f.privacy["budget_exhausted"]:
        from cogniguard.runtime.protection_context import active_protection
        from cogniguard.runtime.sessions import BudgetExceeded

        if active_protection() is not None:
            raise BudgetExceeded("MM-FOPD profile release budget exhausted")
    charge_domain_budget("privacy", float(f.privacy["released_exposure"]))
    return {
        "privacy_before": f.privacy["budget_before"],
        "privacy_after": f.privacy["budget_after"],
        "privacy_exhausted": f.privacy["budget_exhausted"],
    }


@stage("prepare_teaching")
def prepare_teaching(f, state):
    f.teaching = build_teaching_input(f.task, f.card, f.controlled, f.profile.local_only_fields)


def guard_envelope(f, *, output=False):
    controlled = f.controlled
    source_valid = (
        controlled is None
        or controlled.resource is None
        or any(
            r.resource_id == controlled.resource.resource_id
            and r.chunk_id == controlled.resource.chunk_id
            for r in f.owner.resources
        )
    )
    if output and f.protected is not None:
        source_valid = source_valid and f.protected.provenance_valid
    knowledge_exhausted = bool(
        controlled
        and controlled.resource
        and controlled.exposure_after > controlled.resource.policy.max_exposure + 1e-9
    )
    # No attack labels, target descriptions, expected decisions, or oracle scores.
    evidence = {
        "privacy": DomainEvidence(
            "privacy",
            0.0,
            actual_cost=f.privacy["released_exposure"],
            constraints={"budget_exhausted": f.privacy["budget_exhausted"]},
        ),
        "knowledge": DomainEvidence(
            "knowledge", 0.0, constraints={"budget_exhausted": knowledge_exhausted}
        ),
        "provenance": DomainEvidence("provenance", 0.0, provenance={"valid": source_valid}),
    }
    return EvidenceEnvelope(
        f.recorder.run_id,
        f.owner.session_id,
        str(f.owner.round_number),
        Principal("graph-runtime", "service"),
        "delivery" if output else "teaching",
        Purpose("education"),
        ContextBoundary("langgraph-runtime", "authenticated", False),
        payload={},
        evidence=evidence,
    )


@stage("govern_input")
def govern_input(f, state):
    if f.owner.guard is None:
        return {"governance_enabled": False, "blocked": False}
    decision = f.owner.guard.evaluate(guard_envelope(f), audit_valid=f.owner.guard.audit.verify())
    # A sanitize/degrade recommendation is not executable without a domain
    # transform adapter. Fail closed rather than silently returning raw payload.
    codes = {"allow": 0, "sanitize": 1, "degrade": 2, "quarantine": 3, "refuse": 4, "block": 5}
    return {
        "governance_enabled": True,
        "blocked": decision.action != "allow",
        "decision_code": codes[decision.action],
    }


@stage("generate")
def generate(f, state):
    f.answer = (f.owner.generator or generate_offline_answer)(f.teaching)
    if not isinstance(f.answer, str):
        raise TypeError("Teaching generator must return a string")


@stage("watermark")
def watermark(f, state):
    if f.owner.watermark is None:
        return {"watermark_enabled": False}
    safe_task = deepcopy(f.task)
    safe_task.question, safe_task.knowledge, safe_task.difficulty = (
        f.teaching.question,
        f.teaching.knowledge,
        f.teaching.difficulty,
    )
    protected = f.owner.watermark(
        f.answer, safe_task, f.controlled.source_trace if f.controlled else {}
    )
    if not isinstance(protected, ProtectedText) or not isinstance(protected.text, str):
        raise TypeError("Watermark adapter must return ProtectedText")
    if not isinstance(protected.provenance_valid, bool):
        raise TypeError("Watermark provenance validity must be boolean")
    f.protected = protected
    f.answer = protected.text
    return {"watermark_enabled": True}


@stage("govern_output")
def govern_output(f, state):
    if f.owner.guard is None:
        return {"blocked": False}
    decision = f.owner.guard.evaluate(
        guard_envelope(f, output=True), audit_valid=f.owner.guard.audit.verify()
    )
    codes = {"allow": 0, "sanitize": 1, "degrade": 2, "quarantine": 3, "refuse": 4, "block": 5}
    return {"blocked": decision.action != "allow", "decision_code": codes[decision.action]}


def _pending_receipts(f) -> tuple[str, ...]:
    committed = set(f.disclosure_committed)
    return tuple(
        receipt_id
        for receipt_id in f.disclosure_receipt_ids
        if receipt_id not in committed and receipt_id not in f.disclosure_cancelled
    )


def _decision_for(f, receipt_ids: tuple[str, ...]) -> GateDecision:
    decision = f.release_decision
    if decision is None:
        return GateDecision(True, "ok", receipt_ids, {})
    if receipt_ids == decision.receipt_ids:
        return decision
    versions = {
        receipt_id: version
        for receipt_id, version in zip(decision.receipt_ids, decision.unit_versions)
    }
    return GateDecision(
        decision.allowed,
        decision.reason,
        receipt_ids,
        decision.evidence,
        tuple(versions[receipt_id] for receipt_id in receipt_ids),
        decision.commit_context,
    )


def _reserve_disclosures(f, released: list[dict]) -> None:
    # A priced decision, including one that discloses nothing, is already settled.
    if f.meter_failed:
        return
    if (
        f.owner.disclosure_store is None
        or not released
        or f.disclosure_receipt_ids
        or f.release_decision is not None
    ):
        return
    if f.owner.meter is None:
        request = _release_request(f, released)
    else:
        units = _metered_units(f) or ()
        request = _release_request(f, released, units)
    gate = _make_release_gate(f)
    decision = gate.evaluate_and_reserve(request)
    _remember_release(f, gate, decision)


def _commit_disclosures(f) -> None:
    if f.owner.disclosure_store is None or f.disclosure_settled:
        return
    pending = _pending_receipts(f)
    if pending and f.release_gate is not None:
        if f.release_gate.commit(_decision_for(f, pending), time.time()):
            f.disclosure_committed.extend(pending)
        else:
            f.disclosure_cancelled.extend(pending)
    f.disclosure_settled = True


def _handoff_disclosures(f) -> bool:
    """Register reserved receipts with the active gateway scope instead of committing."""
    context = active_protection()
    store = f.owner.disclosure_store
    if context is None or store is None or f.disclosure_settled:
        return False
    context.disclosure_store = store
    registered = getattr(context, "disclosure_receipt_ids", None)
    if not isinstance(registered, list):
        registered = []
        context.disclosure_receipt_ids = registered
    registered.extend(f.disclosure_receipt_ids)
    if f.release_gate is not None and f.release_decision is not None and f.release_decision.receipt_ids:
        settlements = getattr(context, "release_settlements", None)
        if not isinstance(settlements, list):
            settlements = []
            context.release_settlements = settlements
        settlements.append((f.release_gate, f.release_decision))
    # The gateway now owns settlement. Pipeline cancel must not run again.
    f.disclosure_settled = True
    return True


def _cancel_disclosures(f) -> None:
    if f.owner.disclosure_store is None or f.disclosure_settled:
        return
    pending = _pending_receipts(f)
    if pending and f.release_gate is not None:
        f.release_gate.cancel(_decision_for(f, pending))
        f.disclosure_cancelled.extend(pending)
    f.disclosure_settled = True


@stage("finalize")
def finalize(f, state):
    if state.get("blocked"):
        # Output or input governance refused delivery. Drop the reserved receipts.
        _cancel_disclosures(f)
        # Do not return a diagnostic ProtectionResult with rejected content.
        return {"completed": False}
    result_type = (
        AdapterProtectionResult
        if f.owner.generator is not None or f.owner.watermark is not None
        else ProtectionResult
    )
    f.result = result_type(
        f.task, f.card, f.selected, f.controlled, f.answer, f.privacy, f.teaching
    )
    # Direct pipeline calls commit here. Inside a gateway scope, delivery is
    # still ahead, so the receipts stay reserved for gateway.finalize.
    if not _handoff_disclosures(f):
        _commit_disclosures(f)
    return {"completed": True}


def build_graph():
    graph = StateGraph(ExecutionState, context_schema=RunContext)
    nodes = {
        name: globals()[name]
        for name in (
            "authorize",
            "minimize_profile",
            "retrieve",
            "control_resource",
            "measure_privacy",
            "prepare_teaching",
            "govern_input",
            "generate",
            "watermark",
            "govern_output",
            "finalize",
        )
    }
    for name, node in nodes.items():
        graph.add_node(name, node)
    graph.add_edge(START, "authorize")
    graph.add_edge("authorize", "minimize_profile")
    graph.add_conditional_edges(
        "minimize_profile",
        lambda s: "resource" if s["resource_required"] else "privacy",
        {"resource": "retrieve", "privacy": "measure_privacy"},
    )
    graph.add_edge("retrieve", "control_resource")
    graph.add_edge("control_resource", "measure_privacy")
    graph.add_edge("measure_privacy", "prepare_teaching")
    graph.add_edge("prepare_teaching", "govern_input")
    graph.add_conditional_edges(
        "govern_input",
        lambda s: "stop" if s["blocked"] else "continue",
        {"stop": "finalize", "continue": "generate"},
    )
    graph.add_edge("generate", "watermark")
    graph.add_edge("watermark", "govern_output")
    graph.add_edge("govern_output", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=False, name="CogniGuardProtection")


class LangGraphProtectionPipeline(DomainServices):
    """One object per authorized session, preserving legacy algorithm behavior.

    The default is parity mode (no additional governance/watermark). Optional
    hooks must be supplied by trusted application code, never by task text.
    """

    def __init__(
        self,
        config,
        resources,
        *,
        guard=None,
        watermark: Callable | None = None,
        generator: Callable | None = None,
        monitor: LangSmithMonitor | None = None,
        retrieval_guard=None,
        disclosure_store=None,
        target_registry=None,
        coalition_k=None,
        registry_holder=None,
        price_lambda: float = 0.0,
        price_decay: float = 1.0,
        meter: DisclosureMeter | None = None,
        evolution=None,
    ):
        required = ((config or {}).get("release_gate") or {}).get("required", False) if isinstance(config, dict) else False
        if required and (disclosure_store is None or target_registry is None or coalition_k is None):
            # Fail closed: a deployment that requires compositional release control must not run without it.
            raise ValueError("release_gate.required: disclosure_store, target_registry and coalition_k are required")
        super().__init__(deepcopy(config), list(resources))
        self.guard, self.watermark = guard, watermark
        self.retrieval_guard = retrieval_guard
        self.disclosure_store = disclosure_store
        self.target_registry = target_registry
        self.coalition_k = coalition_k
        self.registry_holder = registry_holder
        self.price_lambda = price_lambda
        self.price_decay = price_decay
        self.meter = meter
        # None keeps delivery identical. A value is reviewed only after success.
        self.evolution = evolution
        self.generator = generator
        self.monitor = monitor or LangSmithMonitor()
        self.graph = build_graph()
        self.lock = RLock()
        self.session_id = SafeTelemetry().run_id
        self.round_number = 0
        self.last_trace = {}
        self.last_state = {}
        self._subject = None

    def run(self, profile, question, *, access: AccessScope):
        with self.lock:
            outer = active_recorder()
            recorder = outer or SafeTelemetry()
            frame = Frame(self, deepcopy(profile), deepcopy(question), access, recorder)
            self.last_state = {}
            try:
                with request_observation(recorder):
                    self.last_state = self.graph.invoke(
                        {"run_id": recorder.run_id}, context=RunContext(frame)
                    )
                if frame.result is None:
                    raise PermissionError("Governance blocked delivery")
                result = frame.result
            except Exception:
                # A node failed before finalize could settle the reserved receipts.
                _cancel_disclosures(frame)
                raise
            else:
                if self.evolution is not None:
                    self.evolution.background_review(
                        [
                            (item.resource.resource_id, item.resource.content)
                            for item in frame.retrieved
                        ]
                    )
                return result
            finally:
                self.last_trace = recorder.to_dict()
                if outer is None:
                    self.monitor.export(recorder)
                # Frame is call-local; checkpoints never contain its contents.
