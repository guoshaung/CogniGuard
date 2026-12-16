"""Closure-aware single-step LP under KM-v2: exact supremum by support-pruning fixpoint, kappa rows, Z1 check.

ZERO_COST.md.  Exact Fraction LP (v23 exact_lp, read-only import).  Single step at one information set G of the
requester r (the menu LP of fengine), joint mode.

Feasible sets (x(y, o) = mechanism, y in the worlds of G):
  K        prob rows of fengine.Inst.lp (every view c ∋ r in views_prob, every hidden state, every output, every secret)
           + allowed outputs (content-consistent; R / D columns as given by `allowed`)
  S        KM-v2 support constraint: for every comb view c ∋ r, every KM-v2 group g of c inside G, every output o and every
           witness W not already reconstructed on g:   P_g(o) > 0  =>  P_g(o \\ Y_W) > 0
  F_kappa  K + rows P_g(o ∩ Y_W) <= kappa * P_g(o)      (linear inner approximation, kappa < 1)
Facts used (SEMANTICS_V2.md Prop. 3, ZERO_COST.md Thm. 1):
  K∩S is convex (supports of a mixture = union of supports) but not closed;
  sup_{K∩S} U = max_{K_{U*}} U where U* is the greatest fixpoint of support pruning (below);
  sup_{K∩S} U = lim_{kappa->1-} LP(F_kappa) = sup_kappa LP(F_kappa).
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction as F

from km2 import Model, Inst, V1, XOUT, lp_max, km2_key  # noqa: F401


class Step:
    """single-step LP data at information set G (dict node -> weight) for type ti; `allowed`: {y: [outputs]}"""

    def __init__(self, M: Model, G, ti, allowed, use_prob=True):
        self.M, self.I = M, M.I
        I = self.I
        self.r = I.types[ti][0]
        self.base = I.agg(G)
        self.xs = sorted(self.base, key=repr)
        self.allowed = allowed
        self.idx = {}
        for y in self.xs:
            for o in allowed[y]:
                self.idx[(y, o)] = len(self.idx)
        self.n = len(self.idx)
        self.outs = sorted({o for y in self.xs for o in allowed[y]}, key=repr)
        z = sum(self.base.values())
        self.c = [F(0)] * self.n
        for (y, o), j in self.idx.items():
            self.c[j] = self.base[y] / z * I.U(o)
        self.A_eq, self.b_eq = [], []
        for y in self.xs:
            row = [F(0)] * self.n
            for o in allowed[y]:
                row[self.idx[(y, o)]] = F(1)
            self.A_eq.append(row)
            self.b_eq.append(F(1))
        self.A_ub = []
        if use_prob:                                     # identical to fengine.Inst.lp
            seen = set()
            for _, b in I.cons(G, self.r):
                kb = tuple(sorted(b.items(), key=repr))
                if kb in seen:
                    continue
                seen.add(kb)
                thr = I.thr(b)
                for o in self.outs:
                    for s in I.S:
                        row = [F(0)] * self.n
                        nz = False
                        for y, w in b.items():
                            if (y, o) in self.idx:
                                row[self.idx[(y, o)]] = w * ((1 if I.sec[y] == s else 0) - thr)
                                nz = True
                        if nz:
                            self.A_ub.append(row)
        # KM-v2 groups: comb views containing r, grouped by the KM-v2 key (initial cells + held0 values + outputs)
        self.groups = []                                 # (view, {y: weight})
        for c in I.views_comb:
            if self.r not in c:
                continue
            gr = defaultdict(lambda: defaultdict(F))
            for nd, w in G.items():
                if w:
                    gr[km2_key(I, c, nd)][nd[0]] += w
            for g in gr.values():
                self.groups.append((c, dict(g)))
        # relevant (group, witness) pairs: W not yet reconstructed on the group's support, Y_W meets the support
        self.YW = [frozenset.intersection(*[M.atoms.get(a, frozenset()) for a in ws]) if ws else frozenset(I.Y)
                   for _, ws in M.wits]
        self.rel = []
        for gi, (c, g) in enumerate(self.groups):
            supp = frozenset(g)
            pre = M.reconstructed(supp)
            for wi, yw in enumerate(self.YW):
                if wi in pre or not (supp & yw):
                    continue
                self.rel.append((gi, wi))

    def solve(self, obj=None, extra=()):
        A = self.A_ub + list(extra)
        return lp_max(obj or self.c, A, [F(0)] * len(A), self.A_eq, self.b_eq)

    def zero_rows(self, banned):
        """rows forcing P_g(o) = 0 for banned (gi, o)."""
        rows = []
        for gi, o in banned:
            _, g = self.groups[gi]
            for y in g:
                if (y, o) in self.idx:
                    row = [F(0)] * self.n
                    row[self.idx[(y, o)]] = F(1)
                    rows.append(row)
        return rows

    def kappa_rows(self, kappa):
        rows = []
        for gi, wi in self.rel:
            _, g = self.groups[gi]
            yw = self.YW[wi]
            # relative threshold (same convention as thr = max(tau, V1(pre))): kappa_eff = max(kappa, P_g(Y_W))
            k_eff = max(kappa, sum((w for y, w in g.items() if y in yw), F(0)) / sum(g.values()))
            for o in self.outs:
                row = [F(0)] * self.n
                nz = False
                for y, w in g.items():
                    if (y, o) in self.idx:
                        row[self.idx[(y, o)]] = w * ((1 if y in yw else 0) - k_eff)
                        nz = True
                if nz:
                    rows.append(row)
        return rows

    def lp_plain(self):
        res = self.solve()
        return None if res is None else res[0]

    def lp_kappa(self, kappa):
        res = self.solve(extra=self.kappa_rows(kappa))
        return None if res is None else res[0]

    def exact_sup(self, trace=False):
        """greatest fixpoint U* of support pruning; returns (sup value, banned pairs, #LPs)."""
        pairs = [(gi, o) for gi, (_, g) in enumerate(self.groups) for o in self.outs
                 if any((y, o) in self.idx for y in g)]
        banned, n_lp = set(), 0
        rel_by_g = defaultdict(list)
        for gi, wi in self.rel:
            rel_by_g[gi].append(wi)
        changed = True
        while changed:
            changed = False
            zr = self.zero_rows(banned)
            for gi, o in pairs:
                if (gi, o) in banned:
                    continue
                _, g = self.groups[gi]
                for wi in rel_by_g[gi]:
                    yw = self.YW[wi]
                    obj = [F(0)] * self.n
                    nz = False
                    for y, w in g.items():
                        if y not in yw and (y, o) in self.idx:
                            obj[self.idx[(y, o)]] = w
                            nz = True
                    m = F(0)
                    if nz:
                        res = self.solve(obj=obj, extra=zr)
                        n_lp += 1
                        m = F(0) if res is None else res[0]
                    if m == 0:
                        banned.add((gi, o))
                        changed = True
                        break
                if changed:
                    break
        res = self.solve(extra=self.zero_rows(banned))
        return (None if res is None else res[0]), banned, n_lp

    def content_banned(self):
        """(gi, o) whose content-consistent worlds in the group all lie in some relevant Y_W: pinned whatever the
        mechanism (labels alone certify the reconstruction; KM-v1 x1 / unit metering catch a subset of these)."""
        ban = set()
        for gi, wi in self.rel:
            _, g = self.groups[gi]
            yw = self.YW[wi]
            for o in self.outs:
                em = {y for y in g if (y, o) in self.idx}
                if em and em <= yw:
                    ban.add((gi, o))
        return ban

    def lp_content(self):
        res = self.solve(extra=self.zero_rows(self.content_banned()))
        return None if res is None else res[0]

    def pinned_pairs(self, x):
        """(gi, o, wi) branches of solution x violating S."""
        out = []
        for gi, wi in self.rel:
            _, g = self.groups[gi]
            yw = self.YW[wi]
            for o in self.outs:
                sup = {y for y in g if (y, o) in self.idx and x[self.idx[(y, o)]] > 0}
                if sup and sup <= yw:
                    out.append((gi, o, wi))
        return out

    def z1_holds(self, x):
        """sufficient condition Z1 (same-secret, co-located swap) for every pinned branch of x.
        co-location is checked as: y and w appear in exactly the same prob-constraint beliefs and KM-v2 groups."""
        I = self.I
        sig = defaultdict(set)
        for k, (c, b) in enumerate(I.cons({nd: w for nd, w in self._G.items()}, self.r)):
            for y in b:
                sig[y].add(("p", k))
        for gi, (_, g) in enumerate(self.groups):
            for y in g:
                sig[y].add(("g", gi))
        for gi, o, wi in self.pinned_pairs(x):
            _, g = self.groups[gi]
            yw = self.YW[wi]
            ok = False
            for y in g:
                if not ((y, o) in self.idx and x[self.idx[(y, o)]] > 0):
                    continue
                for w in g:
                    if w in yw or (w, o) not in self.idx or I.sec[w] != I.sec[y] or sig[w] != sig[y]:
                        continue
                    if any(x[self.idx[(w, o2)]] > 0 and (y, o2) in self.idx and o2 != o
                           for o2 in self.allowed[w] if (w, o2) in self.idx):
                        ok = True
                        break
                if ok:
                    break
            if not ok:
                return False
        return True


def make_step(M, G, ti, columns):
    """columns: 'km1-frozen' | 'km1-x1' | 'km2' -> allowed outputs for every option of type ti.
    km1-*: R / D columns filtered by fengine.Inst.comb_ok_out under that metering (= fengine menu LP, but pooling all
    options of the type in ONE LP); km2: every content-consistent column (KM-v2 pruning decides)."""
    I = M.I
    r, opts = I.types[ti]
    base = I.agg(G)
    old = I.metering
    allowed = {y: [] for y in base}
    try:
        if columns.startswith("km1"):
            I.metering = columns.split("-")[1]
        for u in opts:
            for y in base:
                for o in (("R", u, I.val[u][y]), ("D", u, I.cls[u][y])):
                    if columns == "km2" or I.comb_ok_out(G, r, o):
                        allowed[y].append(o)
    finally:
        I.metering = old
    for y in base:
        allowed[y].append(XOUT)
    st = Step(M, G, ti, allowed)
    st._G = G
    return st
