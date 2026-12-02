"""G5: ReleaseGate.release_with_policy enforces both bounds and writes receipts (no MySQL: in-memory store)."""

from __future__ import annotations

import random

from cogniguard.governance.targets import ProtectedTarget, TargetRegistry
from cogniguard.runtime.disclosure_policy import BeliefLedger, DisclosurePolicy, MenuItem
from cogniguard.runtime.release_gate import ReleaseGate, ReleaseRequest
from cogniguard.tests.test_host_release import MemoryReceiptStore


class StubModel:
    """Two equally likely worlds; unit 'u' reveals the world exactly. tau = 0.5, so releasing 'u' breaks the bound.
    ``unsafe_menu`` makes the menu offer the unsafe release anyway (to test fail-closed enforcement)."""

    def __init__(self, unsafe_menu=False, witness=frozenset({"u", "v"})):
        self.unsafe_menu, self.W = unsafe_menu, (witness,)

    def _release(self, unit):
        return MenuItem("R", 0, unit, 1.0, {w: {("R", w): 1.0} for w in (0, 1)})

    def menu(self, belief, held, task):
        refuse = MenuItem("X", -1, None, 0.0, {w: {("X",): 1.0} for w in (0, 1)})
        if task == "safe":
            return [MenuItem("R", 0, "v", 1.0, {w: {("R", "same"): 1.0} for w in (0, 1)}), refuse]
        return ([self._release("u")] if self.unsafe_menu else []) + [refuse]

    def branches(self, belief, held, item):
        return [(1.0, dict(belief), held)]

    def opportunity(self, belief, held, mode):
        return 0.0

    def leak_risk(self, belief, held, item):
        return (0.0, 0.0)

    def task_frequencies(self):
        return [1.0]

    def vmax(self, belief):
        z = sum(belief.values())
        return max(belief.values()) / z

    def threshold(self, belief):
        return max(0.5, self.vmax(belief))

    def comb_safe(self, held):
        return not any(w <= held for w in self.W)


def _gate(store):
    t = ProtectedTarget("t", "owner", "org", (frozenset({("doc", "u"), ("doc", "v")}),))
    return ReleaseGate(store, target_registry=TargetRegistry([t]), coalition_k=1)


def _req():
    return ReleaseRequest("alice", "org", "agent", "s", "task", (), now=1.0)


def _call(gate, model, task, ledger):
    return gate.release_with_policy(_req(), DisclosurePolicy(model, "IMMEDIATE"), ledger, "alice", task, 0,
                                    random.Random(0), prior={0: 0.5, 1: 0.5}, held0=frozenset(),
                                    unit_ref=lambda u: ("doc", u))


def test_safe_release_is_committed_as_receipt() -> None:
    store = MemoryReceiptStore()
    rel = _call(_gate(store), StubModel(), "safe", BeliefLedger())
    assert rel.output[0] == "R" and not rel.fail_closed
    assert [(r["unit_id"], r["status"]) for r in store.receipts] == [("v", "delivered")]


def test_menu_without_safe_release_refuses() -> None:
    store = MemoryReceiptStore()
    rel = _call(_gate(store), StubModel(), "secret", BeliefLedger())
    assert rel.output == ("X",) and not rel.fail_closed and store.receipts == []


def test_unsafe_engine_choice_fails_closed_on_probabilistic_bound() -> None:
    store = MemoryReceiptStore()
    ledger = BeliefLedger()
    rel = _call(_gate(store), StubModel(unsafe_menu=True), "secret", ledger)
    assert rel.fail_closed and rel.output == ("X",)
    assert rel.evidence["prob_ok"] is False and store.receipts == []
    assert ledger.states["alice"][0] == {0: 0.5, 1: 0.5}       # belief not advanced on a blocked release


def test_combinatorial_bound_fails_closed() -> None:
    store = MemoryReceiptStore()
    ledger = BeliefLedger()
    ledger.put("alice", {0: 0.5, 1: 0.5}, frozenset({"u"}))     # already holds u; v would complete the witness
    rel = _call(_gate(store), StubModel(), "safe", ledger)
    assert rel.fail_closed and rel.evidence["comb_ok"] is False and store.receipts == []
