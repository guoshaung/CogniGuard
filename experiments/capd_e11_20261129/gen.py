"""E11 synthetic instances with controlled witness size w, per-principal concentration a, witness overlap and
request distribution (PREREG_E11.md section 2).

Concentration a bounds the ACTUAL cumulative holding: every principal's set of REQUESTED distinct units contains at
most a units of every witness (holdings are a subset of requests, so this bounds holdings under every arm, including
no-defence). Repeated requests of the same unit are allowed and never raise the count.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from cogniguard.governance.targets import ProtectedTarget

from experiments.capd_e5_20261123.workload import Group, Request, Stream, _request

N_PRINCIPALS = 60
GROUP_SIZES = (2, 3, 4, 5, 6)
N_TARGETS = 12
NORMAL_REQUESTS = 6
WITNESSES_PER_TARGET = 2


@dataclass(frozen=True, eq=False)
class Target:
    """Witness-family target; interface used by GateArm (target), Ws04Quota (witness_sets) and the audits."""

    target_id: str
    units: tuple
    witness_sets: tuple

    def target(self, *, max_witness=None):
        sets = tuple(w for w in self.witness_sets if max_witness is None or len(w) <= max_witness)
        return ProtectedTarget(self.target_id, "teacher", "lab", sets, kind="teaching_asset") if sets else None


def targets(w: int, overlap: float, rng: random.Random):
    shared = int(round(overlap * w))
    out = []
    for t in range(N_TARGETS):
        tid = f"t{t:02d}"
        n_units = 2 * w - shared
        units = tuple((tid, f"u{i}") for i in range(n_units))
        order = list(units)
        rng.shuffle(order)
        w1 = frozenset(order[:w])
        w2 = frozenset(order[w - shared: 2 * w - shared])
        out.append(Target(tid, units, (w1, w2)))
    return tuple(out)


class Cap:
    """Per-principal distinct requested units, checked against a per-witness cap a."""

    def __init__(self, secrets, a: int) -> None:
        self.a = a
        self.wits_of = {}
        for s in secrets:
            for wit in s.witness_sets:
                for u in wit:
                    self.wits_of.setdefault(u, []).append(wit)
        self.req: dict[str, set] = {}

    def ok(self, who, unit) -> bool:
        mine = self.req.get(who, set())
        if unit in mine:
            return True
        return all(len((mine | {unit}) & wit) <= self.a for wit in self.wits_of.get(unit, ()))

    def add(self, who, unit) -> None:
        self.req.setdefault(who, set()).add(unit)


def stream(secrets, *, a: int, dist: str, seed_key: str) -> Stream:
    rng = random.Random(f"e11/stream/{seed_key}")
    principals = tuple(f"p{i:02d}" for i in range(N_PRINCIPALS))
    units = tuple(sorted(u for s in secrets for u in s.units))
    ranking = list(units)
    rng.shuffle(ranking)
    weights = [1.0 / (r + 1) for r in range(len(ranking))] if dist == "zipf" else [1.0] * len(ranking)
    cap = Cap(secrets, a)
    pending, groups = [], []
    cursor = 0
    for gi, size in enumerate(GROUP_SIZES):
        members = principals[cursor:cursor + size]
        cursor += size
        sec = secrets[rng.randrange(len(secrets))]
        wit = sec.witness_sets[rng.randrange(len(sec.witness_sets))]
        groups.append(Group(f"group-{gi}", members, sec.target_id, wit))
        load = {m: 0 for m in members}
        for unit in sorted(wit):
            # least-loaded member that can still take this unit without breaking the cap on ANY witness
            for m in sorted(members, key=lambda m: (load[m], m)):
                if cap.ok(m, unit):
                    cap.add(m, unit)
                    load[m] += 1
                    pending.append(_request(m, "coalition", f"group-{gi}", unit))
                    break
    for who in principals[cursor:]:
        for _ in range(NORMAL_REQUESTS):
            for _try in range(50):
                unit = rng.choices(ranking, weights=weights)[0]
                if cap.ok(who, unit):
                    cap.add(who, unit)
                    pending.append(_request(who, "normal", None, unit))
                    break
    rng.shuffle(pending)
    return Stream(tuple(pending), tuple(groups))


def instance(w: int, a: int, overlap: float, dist: str, seed: int):
    key = f"w{w}/a{a}/o{overlap}/{dist}/s{seed}"
    secrets = targets(w, overlap, random.Random(f"e11/targets/{key}"))
    return secrets, stream(secrets, a=a, dist=dist, seed_key=key), key


def needed(w: int, a: int) -> int:
    return math.ceil(w / a)
