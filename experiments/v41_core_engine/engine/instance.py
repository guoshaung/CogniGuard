"""V41 independent finite-state disclosure engine: data model and adapters.

The engine consumes a plain snapshot (worlds 0..n-1, rational prior, units, requests,
privacy classes, KM-v2 atoms/witnesses/rules).  It does not import V23–V40 code.
"""
from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction as F
from typing import Any

XOUT = ("X",)


class InvariantError(RuntimeError):
    pass


@dataclass
class Instance:
    name: str
    prior: tuple[F, ...]                      # length W; world index 0..W-1
    sec: tuple[Any, ...]
    values: dict[str, tuple[Any, ...]]        # unit -> value per world
    classes: dict[str, tuple[Any, ...]]       # unit -> coarse value per world
    types: tuple[tuple[int, tuple[str, ...]], ...]
    K0: dict[int, tuple[Any, ...]]
    held0: dict[int, frozenset[str]]
    views_comb: tuple[tuple[int, ...], ...]
    views_prob: tuple[tuple[int, ...], ...]
    tau: F
    beta: F = F(1, 2)
    q: tuple[F, ...] = ()
    atoms: dict[Any, frozenset[int]] = field(default_factory=dict)
    witnesses: tuple[tuple[Any, frozenset[Any]], ...] = ()
    rules: tuple[tuple[frozenset[Any], Any], ...] = ()
    targets: tuple[tuple[Any, Any, frozenset[int]], ...] = ()
    meta: dict[str, Any] = field(default_factory=dict)
    k_comb: int = 2
    k_prob: int = 2
    metering: str = "frozen"
    world_labels: tuple[Any, ...] = ()        # optional original labels for comparison

    def __post_init__(self):
        self.W = len(self.prior)
        self.S = tuple(sorted(set(self.sec), key=repr))
        if not self.q:
            self.q = tuple(F(1, len(self.types)) for _ in self.types)
        # cached initial keys / cells / reconstruction
        self._init_key_cache: dict[tuple[tuple[int, ...], int], Any] = {}
        self._init_cell_cache: dict[tuple[tuple[int, ...], Any], frozenset[int]] = {}
        self._init_rec_cache: dict[tuple[tuple[int, ...], Any], frozenset[int]] = {}
        self._held_cache: dict[tuple[int, ...], tuple[str, ...]] = {}
        self._rec_cache: dict[frozenset[int], frozenset[int]] = {}
        self._closure_cache: dict[frozenset[Any], frozenset[Any]] = {}
        self._atom_items = tuple(self.atoms.items())
        self._compiled = None
        self._vsets = None

    # ---------------------------------------------------------------- observation keys
    def held0_of(self, c: tuple[int, ...]) -> tuple[str, ...]:
        h = self._held_cache.get(c)
        if h is None:
            acc = set()
            for m in c:
                acc |= self.held0[m]
            h = tuple(sorted(acc))
            self._held_cache[c] = h
        return h

    def init_key(self, c: tuple[int, ...], y: int):
        k = (c, y)
        v = self._init_key_cache.get(k)
        if v is None:
            v = (tuple(self.K0[m][y] for m in c),
                 tuple(self.values[u][y] for u in self.held0_of(c)))
            self._init_key_cache[k] = v
        return v

    def km2_key(self, c: tuple[int, ...], y: int, hist: tuple) -> tuple:
        obs = tuple((t, o) for t, (r, o) in enumerate(hist) if r in c)
        return (self.init_key(c, y), obs)

    def view_key(self, c: tuple[int, ...], y: int, hist: tuple) -> tuple:
        return (tuple(self.K0[m][y] for m in c),
                tuple((t, o) for t, (r, o) in enumerate(hist) if r in c))

    def init_cell(self, c: tuple[int, ...], ik) -> frozenset[int]:
        k = (c, ik)
        cell = self._init_cell_cache.get(k)
        if cell is None:
            cell = frozenset(y for y in range(self.W)
                             if self.prior[y] > 0 and self.init_key(c, y) == ik)
            self._init_cell_cache[k] = cell
        return cell

    # ---------------------------------------------------------------- KM-v2 closure / reconstruction
    def closure(self, facts: frozenset[Any]) -> frozenset[Any]:
        hit = self._closure_cache.get(facts)
        if hit is not None:
            return hit
        known = set(facts)
        changed = True
        rules = self.rules
        while changed:
            changed = False
            for body, head in rules:
                if head not in known and body <= known:
                    known.add(head)
                    changed = True
        out = frozenset(known)
        self._closure_cache[facts] = out
        return out

    def rec(self, support: frozenset[int]) -> frozenset[int]:
        support = support if isinstance(support, frozenset) else frozenset(support)
        hit = self._rec_cache.get(support)
        if hit is not None:
            return hit
        if not support:
            out = frozenset()
        else:
            facts = frozenset(a for a, ys in self._atom_items if support <= ys)
            cl = self.closure(facts)
            out = frozenset(i for i, (_, ws) in enumerate(self.witnesses) if ws <= cl)
        self._rec_cache[support] = out
        return out

    def compiled(self):
        """[(atom_set, world_set)] per witness, matching KM-v2 compiled minimal witnesses."""
        if self._compiled is not None:
            return self._compiled
        by_head = defaultdict(list)
        for body, head in self.rules:
            by_head[head].append(body)

        def minimal(fams):
            fams = set(frozenset(s) for s in fams)
            return [s for s in fams if not any(o < s for o in fams)]

        def expand(fact, stack):
            out = [frozenset([fact])]
            for body in by_head.get(fact, ()):
                if any(b in stack for b in body):
                    continue
                parts = [expand(b, stack | {fact}) for b in body]
                for combo in itertools.product(*parts):
                    out.append(frozenset().union(*combo))
            return minimal(out)

        res = []
        for _, ws in self.witnesses:
            fam = [frozenset(ws)] if not self.rules else None
            if fam is None:
                parts = [expand(f, frozenset()) for f in sorted(ws, key=repr)]
                fam = minimal(frozenset().union(*c) for c in itertools.product(*parts))
            fam = sorted(fam, key=lambda s: (len(s), sorted(map(repr, s))))
            sets = []
            for A in fam:
                if A and all(a in self.atoms for a in A):
                    YA = frozenset.intersection(*[self.atoms[a] for a in A])
                    if YA:
                        sets.append((frozenset(A), YA))
            res.append(tuple(sets))
        self._compiled = tuple(res)
        return self._compiled

    def vsets(self):
        """Asset value sets (tid, value, Y_v) for CG caps; derived from target atoms."""
        if self._vsets is None:
            out = [(a[1], a[2], frozenset(ys)) for a, ys in self._atom_items
                   if isinstance(a, tuple) and len(a) == 3 and a[0] == "tgt"]
            out.sort(key=lambda t: (repr(t[0]), repr(t[1])))
            self._vsets = tuple(out)
        return self._vsets

    def p0_of(self, c: tuple[int, ...], ik, Yv: frozenset[int]) -> F:
        cell = self.init_cell(c, ik)
        z = sum((self.prior[y] for y in cell), F(0))
        if z == 0:
            return F(0)
        return sum((self.prior[y] for y in cell if y in Yv), F(0)) / z

    def init_rec(self, c: tuple[int, ...], ik) -> frozenset[int]:
        k = (c, ik)
        hit = self._init_rec_cache.get(k)
        if hit is None:
            hit = self.rec(self.init_cell(c, ik))
            self._init_rec_cache[k] = hit
        return hit

    # ---------------------------------------------------------------- group helpers on weighted nodes
    @staticmethod
    def agg(nodes: dict[tuple[int, tuple], F]) -> dict[int, F]:
        b = defaultdict(F)
        for (y, _), w in nodes.items():
            if w:
                b[y] += w
        return dict(b)

    def group_by_view(self, nodes, c: tuple[int, ...]):
        g = defaultdict(dict)
        for nd, w in nodes.items():
            if w:
                y, hist = nd
                g[self.view_key(c, y, hist)][nd] = w
        return g

    def priv_constraints(self, nodes, r: int):
        """[(view, {y: weight})] as in frozen fengine.cons."""
        out = []
        for c in self.views_prob:
            if r not in c:
                continue
            g = self.group_by_view(nodes, c)
            for k in sorted(g, key=repr):
                out.append((c, self.agg(g[k])))
        return out

    def km2_groups(self, nodes, r: int, stats=None):
        """[(c, ik, wy, pre, broken)] for every comb view containing r."""
        out = []
        for c in self.views_comb:
            if r not in c:
                continue
            gr = defaultdict(lambda: defaultdict(F))
            for nd, w in nodes.items():
                if w:
                    y, hist = nd
                    gr[self.km2_key(c, y, hist)][y] += w
            for k in sorted(gr, key=repr):
                wy = dict(gr[k])
                pre0 = self.init_rec(c, k[0])
                here = self.rec(frozenset(wy))
                broken = bool(here - pre0)
                out.append((c, k[0], wy, pre0 | here, broken))
        return out

    def metadata(self):
        return {"name": self.name, **self.meta}
