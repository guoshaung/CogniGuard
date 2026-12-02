"""Probabilistic + combinatorial disclosure decisions on the runtime path (G5 integration).

This module ports the decision rules that were validated in the dual-semantics and multi-principal experiments
(experiments/cogniguard_dual_20261129/dual.py, PREREG_DUAL; D1) into the runtime. It does not change them:

  * the action MENU (per requested task: LP_u joint-channel mechanism, R_u deterministic release, D_u degrade,
    X refuse) is produced by an application-supplied ``FiniteEventModel``. Every menu item already satisfies BOTH
    the probabilistic bound (posterior max_s P(s|.) <= max(tau, V1(prior))) and the combinatorial bound (no witness
    completed by released units), exactly as in the experiments;
  * the OPERATOR is chosen from public quantities only (belief, held units, task frequencies) by one of the
    validated rules: OPD_UNI (default), OPD_PROB, OPD_COMB, IMMEDIATE, MINLEAK, MPC2;
  * the gate then ENFORCES both bounds again on the realised output (fail closed) and, for a released unit, runs
    the existing compositional check and receipt reservation (ReleaseGate.select_and_reserve / commit).

What the runtime does NOT provide (documented gap): mapping free text to the model's finite events. Callers must
supply the finite-event model and the true-world oracle (the data owner's value), as in the structured experiments.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Protocol

ARMS = ("OPD_UNI", "OPD_PROB", "OPD_COMB", "IMMEDIATE", "MINLEAK", "MPC2")
_MECH_ORDER = {"LP": 0, "R": 1, "D": 2, "X": 3}


@dataclass(frozen=True)
class MenuItem:
    kind: str                 # "LP" | "R" | "D" | "X"
    option: int               # index of the option within the task (-1 for X)
    unit: Any                 # unit released by an "R" output (None for X)
    expected_utility: float
    mechanism: Any            # world -> {output: probability}; outputs are tuples whose first field is "R"/"D"/"X"


class FiniteEventModel(Protocol):
    def menu(self, belief, held, task) -> list[MenuItem]: ...
    def branches(self, belief, held, item: MenuItem) -> list[tuple[float, Any, frozenset]]: ...
    def opportunity(self, belief, held, mode: str) -> float: ...
    def leak_risk(self, belief, held, item: MenuItem) -> tuple[float, float]: ...
    def task_frequencies(self) -> list[float]: ...
    def vmax(self, belief) -> float: ...
    def threshold(self, belief) -> float: ...
    def comb_safe(self, held) -> bool: ...


def _order(item: MenuItem):
    return (_MECH_ORDER[item.kind], item.option)


class DisclosurePolicy:
    """Operator selection; identical rules to the validated experiment (dual.choose), OPT_MENU excluded."""

    def __init__(self, model: FiniteEventModel, arm: str = "OPD_UNI") -> None:
        if arm not in ARMS:
            raise ValueError(arm)
        self.model, self.arm = model, arm

    def _mpc2(self, belief, held, item):
        v = item.expected_utility
        for p, g, h in self.model.branches(belief, held, item):
            nxt = 0.0
            for j, pj in enumerate(self.model.task_frequencies()):
                nxt += pj * max(it.expected_utility for it in self.model.menu(g, h, j))
            v += p * nxt
        return v

    def choose(self, belief, held, task) -> MenuItem:
        m = self.model
        items = m.menu(belief, held, task)
        if self.arm == "IMMEDIATE":
            return min(items, key=lambda it: (-it.expected_utility, _order(it)))
        if self.arm == "MINLEAK":
            serving = [it for it in items if it.expected_utility > 0] or items
            return min(serving, key=lambda it: (*m.leak_risk(belief, held, it), -it.expected_utility, _order(it)))
        if self.arm == "MPC2":
            return min(items, key=lambda it: (-self._mpc2(belief, held, it), _order(it)))
        mode = self.arm.split("_")[1]

        def score(it):
            return it.expected_utility + sum(p * m.opportunity(g, h, mode) for p, g, h in m.branches(belief, held, it))

        return min(items, key=lambda it: (-score(it), _order(it)))


@dataclass
class BeliefLedger:
    """KSM belief half: per (recipient, target) public belief over worlds and held units. In-memory; snapshots are
    written into gate evidence for audit (G6)."""

    states: dict = field(default_factory=dict)

    def get(self, key, default_belief, default_held):
        return self.states.setdefault(key, (dict(default_belief), frozenset(default_held)))

    def put(self, key, belief, held) -> None:
        self.states[key] = (dict(belief), frozenset(held))


@dataclass(frozen=True)
class PolicyRelease:
    output: tuple
    delivered_unit: Any
    item: MenuItem
    fail_closed: bool
    evidence: dict


def realise(item: MenuItem, world, rng: random.Random) -> tuple:
    dist = item.mechanism[world]
    outs = list(dist)
    return outs[rng.choices(range(len(outs)), weights=[dist[o] for o in outs])[0]]


def posterior(belief, item: MenuItem, output) -> dict:
    return {y: p * item.mechanism[y].get(output, 0.0) for y, p in belief.items()
            if p * item.mechanism[y].get(output, 0.0) > 1e-15}
