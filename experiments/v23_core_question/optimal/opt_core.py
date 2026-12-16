"""Global optimum of the joint (combinatorial + probabilistic) safety problem on the frozen DS finite event model.

Policy space (single requester / attacker, k = 1, as in experiments/cogniguard_dual_20261129/dual.py):
  worlds  = the attacker's K0-cell (support of pi), prior = pi normalised;
  step t  = public task type ti (fixed sequence, or random with frequencies q in the non-anticipative variant);
  outputs = R(u, v)  release of option u (utility 1, adds u to the holdings) -- legal iff val(u, y) = v and the
                     holdings after the release contain no witness (combinatorial constraint, history-determined);
            D(u, C)  degrade (utility BETA, no holdings) -- legal iff val(u, y) in C, where C is a parity class of
                     AB.coarse_map on SOME value subset V' of u's values on the cell (this contains every coarse map
                     a frozen controller can use, since its support's values are such a V');
            X        refuse (utility 0), always legal.
  policy  = behaviour sigma(o | y, history), history-dependent and randomised (the system knows y and the public
            history; Kuhn: equivalent to realization plans rho(y, h) = P(world y and history h)).
Constraints (both linear in rho):
  probabilistic: for every history h of depth >= 1 and every secret value s:
                 sum_{y in s} rho(y, h) <= tau * sum_y rho(y, h);
                 (relative threshold max(tau, V1(pre)) equals tau on every branch here because V1(root) <= tau,
                  see OPTIMAL.md section 1.3);
  combinatorial: R outputs that would complete a witness are removed (rho = 0 on those histories).
Exactness reductions (each proved in OPTIMAL.md section 1.5; none changes the optimum):
  * worlds with the same secret and the same values on every unit appearing in the task options are merged
    (Bayes objective only);
  * outputs with the same (utility, holdings change, legal world set) are merged; a D output whose legal set is a
    strict subset of another D output's legal set is dropped (dominated);
  * a history whose legal worlds carry fewer than ceil(1/tau) distinct secrets is forced to 0 and pruned.
Verification: HiGHS solution -> (i) exact rational upper bound by weak duality (Fraction), (ii) exact rational
feasible primal (behaviour snapped and renormalised, rebuilt in Fraction, every constraint checked with zero
tolerance; if a check fails the LP is re-solved with tau - margin and checked against the true tau).
"""

from __future__ import annotations

import itertools
import math
from fractions import Fraction

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

BETA = Fraction(D.BETA).limit_denominator(1000)          # 0.5
UTIL = {"R": Fraction(1), "D": BETA, "X": Fraction(0)}


# ---------------------------------------------------------------- instance -> merged classes and output alphabet

def parity_classes(vals_sorted):
    """All maximal legal value-sets of degrade outputs: classes of coarse_map(V') over every non-empty V'."""
    cands = set()
    for r in range(1, len(vals_sorted) + 1):
        for sub in itertools.combinations(vals_sorted, r):        # sub keeps repr order (= coarse_map's order)
            cands.add(frozenset(sub[0::2]))
            if len(sub) > 1:
                cands.add(frozenset(sub[1::2]))
    return [c for c in cands if not any(c < d for d in cands)]


class Model:
    def __init__(self, seed, tau, merge=True, no_comb=False, no_x=False, no_d=False, fixed_d=False):
        T, x, pi, types, q, W, held0 = D.make(seed)
        if no_comb:
            W = ()
        self.no_x, self.no_d = no_x, no_d
        self.seed, self.T, self.x, self.types, self.q, self.W, self.held0 = seed, T, x, types, q, W, held0
        self.tau = Fraction(str(tau))
        self.units = sorted({u for o in types for u in o})
        z = sum(Fraction(float(p)) for p in pi.values())
        cls = {}
        for y in sorted(pi):
            key = (int(T.sidx[y]),) + tuple(AB.val(T, u, y) for u in self.units) if merge else (int(T.sidx[y]), y)
            cls.setdefault(key, []).append(y)
        self.cls = list(cls)                                        # class index -> key
        self.members = [cls[k] for k in self.cls]
        self.p = [sum(Fraction(float(pi[y])) for y in m) / z for m in self.members]
        self.sec = [k[0] for k in self.cls]
        self.n = len(self.cls)
        rep = [m[0] for m in self.members]
        self.val = {u: [AB.val(T, u, y) for y in rep] for u in self.units}
        self.vals = {u: sorted(set(self.val[u]), key=repr) for u in self.units}
        self.dsets = {u: parity_classes(self.vals[u]) for u in self.units}
        if fixed_d:                                                 # frozen coarse_map on the whole cell only
            self.dsets = {u: [frozenset(v[0::2])] + ([frozenset(v[1::2])] if len(v) > 1 else [])
                          for u, v in self.vals.items()}
        self.need = math.ceil(1 / self.tau)                         # distinct secrets needed for a positive branch
        self.x_class = next(i for i, m in enumerate(self.members) if x in m)
        qs = [Fraction(float(a)) for a in q]
        self.qn = [a / sum(qs) for a in qs]

    def comb_ok(self, held, u):
        return not any(w <= (held | {u}) for w in self.W)

    def labels(self, ti, held):
        """[(kind, util, add, legal frozenset of classes, tag)] merged and dominance-pruned."""
        allc = frozenset(range(self.n))
        out = {}
        dl = []
        for u in self.types[ti]:
            if self.comb_ok(held, u):
                for v in self.vals[u]:
                    L = frozenset(i for i in range(self.n) if self.val[u][i] == v)
                    out.setdefault(("R", u, L), ("R", UTIL["R"], u, L, ("R", u, v)))
            for C in self.dsets[u]:
                L = frozenset(i for i in range(self.n) if self.val[u][i] in C)
                dl.append((L, ("D", u, tuple(sorted(C, key=repr)))))
        dsets = {}
        for L, tag in dl:
            dsets.setdefault(L, tag)
        if self.no_d:
            dsets = {}
        for L, tag in dsets.items():
            if not any(L < M for M in dsets):
                out[("D", None, L)] = ("D", UTIL["D"], None, L, tag)
        if allc not in dsets and not self.no_x:                     # X is dominated by a degrade legal everywhere
            out[("X", None, allc)] = ("X", UTIL["X"], None, allc, ("X",))
        return sorted(out.values(), key=lambda l: (l[0], repr(l[4])))


# ---------------------------------------------------------------- tree / LP

class Tree:
    """Histories as nodes. node = (depth, parent, label tag, classes, held, chance type or None).
    var (node, class) for every node of depth >= 1 and legal class."""

    def __init__(self, M, seq=None, H=None, qprob=None):
        self.M = M
        self.seq, self.H = seq, (len(seq) if seq is not None else H)
        self.nodes = [(0, -1, None, frozenset(range(M.n)), M.held0, None, Fraction(1))]   # root
        self.children = {0: []}
        self.var = {}
        self.util = []
        self.vlist = []
        frontier = [0]
        for t in range(self.H):
            nxt = []
            for nd in frontier:
                _, _, _, cl, held, _, _ = self.nodes[nd]
                types = [(self.seq[t], Fraction(1))] if seq is not None else \
                    list(enumerate(M.qn))
                for ti, qt in types:
                    for kind, ut, add, L, tag in M.labels(ti, held):
                        cc = cl & L
                        if len({M.sec[c] for c in cc}) < M.need:
                            continue                               # forced to zero: pruned
                        nh = held | {add} if add is not None else held
                        k = len(self.nodes)
                        self.nodes.append((t + 1, nd, (ti, tag), cc, nh, ti, qt))
                        self.children[nd].append(k)
                        self.children[k] = []
                        for c in sorted(cc):
                            self.var[(k, c)] = len(self.vlist)
                            self.vlist.append((k, c))
                            self.util.append(ut)
                        nxt.append(k)
            frontier = nxt
        self.nvar = len(self.vlist)

    # constraints: equality rows: for node nd (depth < H), class c in nd, chance type ti:
    #   sum_{children k of type ti containing c} rho(k, c) = q_ti * rho(nd, c)   (rho(root, c) = p_c)
    def build(self, tau):
        M = self.M
        rows, cols, vals, beq = [], [], [], []
        r = 0
        for nd, (d, _, _, cl, _, _, _) in enumerate(self.nodes):
            if d >= self.H:
                continue
            bytype = {}
            for k in self.children[nd]:
                bytype.setdefault(self.nodes[k][5], []).append(k)
            ttypes = {self.seq[d]: bytype.get(self.seq[d], [])} if self.seq is not None else \
                {ti: bytype.get(ti, []) for ti in range(len(M.q))}
            for ti, ks in ttypes.items():
                qt = Fraction(1) if self.seq is not None else M.qn[ti]
                for c in sorted(cl):
                    for k in ks:
                        if (k, c) in self.var:
                            rows.append(r); cols.append(self.var[(k, c)]); vals.append(Fraction(1))
                    if nd == 0:
                        beq.append(qt * M.p[c])
                    else:
                        rows.append(r); cols.append(self.var[(nd, c)]); vals.append(-qt)
                        beq.append(Fraction(0))
                    r += 1
        self.eq = (rows, cols, vals, r, beq)
        rows, cols, vals = [], [], []
        r = 0
        for k, (d, _, _, cl, _, _, _) in enumerate(self.nodes):
            if d == 0:
                continue
            for s in sorted({M.sec[c] for c in cl}):
                for c in sorted(cl):
                    rows.append(r); cols.append(self.var[(k, c)]); vals.append((1 if M.sec[c] == s else 0) - tau)
                r += 1
        self.ub_ = (rows, cols, vals, r)
        self.ubvar = [M.p[c] for (_, c) in self.vlist]

    def solve(self, objective="bayes", tau=None):
        tau = self.M.tau if tau is None else tau
        self.build(tau)
        M = self.M
        if self.nvar == 0:
            raise RuntimeError("infeasible: every history pruned")
        c = np.array([-(float(u) / self.H) for u in self.util])
        if objective == "x":
            xc = M.x_class
            c = np.array([-(float(u) / self.H / float(M.p[xc])) if cc == xc else 0.0
                          for u, (_, cc) in zip(self.util, self.vlist)])
        er, ec, ev, nr, beq = self.eq
        Aeq = csr_matrix((np.array([float(v) for v in ev]), (er, ec)), shape=(nr, self.nvar))
        ur, uc, uv, nu = self.ub_
        Aub = csr_matrix((np.array([float(v) for v in uv]), (ur, uc)), shape=(nu, self.nvar))
        res = linprog(c, A_ub=Aub if nu else None, b_ub=np.zeros(nu) if nu else None, A_eq=Aeq,
                      b_eq=np.array([float(b) for b in beq]), bounds=[(0, None)] * self.nvar, method="highs")
        if res.status != 0:
            raise RuntimeError(res.message)
        self.cvec = [Fraction(0) if objective == "x" and cc != M.x_class else
                     (u / self.H / (M.p[M.x_class] if objective == "x" else 1)) for u, (_, cc) in zip(self.util, self.vlist)]
        return res

    # ------------------------------------------------------------ exact certificates
    def dual_bound(self, res):
        """Exact upper bound: lam^T b_eq + sum_j max(0, r_j) * ub_j with r = c - Aeq^T lam - Aub^T mu, mu >= 0."""
        lam = [Fraction(-float(v)) for v in res.eqlin.marginals]
        mu = [max(Fraction(0), Fraction(-float(v))) for v in res.ineqlin.marginals] if self.ub_[3] else []
        r = list(self.cvec)
        er, ec, ev, _, beq = self.eq
        for i, j, v in zip(er, ec, ev):
            if lam[i]:
                r[j] -= v * lam[i]
        ur, uc, uv, _ = self.ub_
        for i, j, v in zip(ur, uc, uv):
            if mu[i]:
                r[j] -= v * mu[i]
        return sum(l * b for l, b in zip(lam, beq)) + sum(max(Fraction(0), rj) * u for rj, u in zip(r, self.ubvar))

    def exact_primal(self, xf, tau_true):
        """Snap/renormalise the behaviour, rebuild rho exactly, check every constraint with zero tolerance.
        Returns (exact objective, ok, max posterior excess)."""
        M = self.M
        rho = {}
        for c in range(M.n):
            rho[(0, c)] = M.p[c]
        order = sorted(range(1, len(self.nodes)), key=lambda k: self.nodes[k][0])
        # behaviour per (parent, class, type)
        for nd in [0] + order:
            d, _, _, cl, _, _, _ = self.nodes[nd]
            if d >= self.H:
                continue
            bytype = {}
            for k in self.children[nd]:
                bytype.setdefault(self.nodes[k][5], []).append(k)
            for ti, ks in bytype.items():
                qt = Fraction(1) if self.seq is not None else M.qn[ti]
                for c in cl:
                    base = rho.get((nd, c), Fraction(0))
                    if base == 0:
                        continue
                    fl = {k: max(0.0, float(xf[self.var[(k, c)]])) for k in ks if (k, c) in self.var}
                    tot = sum(fl.values())
                    keep = {k: v for k, v in fl.items() if tot > 0 and v / tot >= 1e-9}
                    if not keep:                                        # no float mass: put it on X / any child
                        keep = {sorted(fl)[0]: 1.0} if fl else {}
                    zz = sum(Fraction(v) for v in keep.values())
                    for k, v in keep.items():
                        rho[(k, c)] = base * qt * Fraction(v) / zz
        obj = sum(rho.get(self.vlist[j], Fraction(0)) * self.cvec[j] for j in range(self.nvar))
        worst = Fraction(-1)
        for k in order:
            cl = self.nodes[k][3]
            masses = {}
            tot = Fraction(0)
            for c in cl:
                v = rho.get((k, c), Fraction(0))
                if v:
                    masses[M.sec[c]] = masses.get(M.sec[c], Fraction(0)) + v
                    tot += v
            if tot:
                worst = max(worst, max(masses.values()) / tot - tau_true)
        return obj, worst <= 0, worst, rho

    def certify(self, objective="bayes", margins=(0, Fraction(1, 10 ** 7), Fraction(1, 10 ** 5))):
        out = {}
        res = self.solve(objective)
        out["float_value"] = -res.fun
        ub = self.dual_bound(res)
        out["ub_exact"] = ub
        for m in margins:
            r2 = res if m == 0 else self.solve(objective, tau=self.M.tau - m)
            obj, ok, worst, rho = self.exact_primal(r2.x, self.M.tau)
            if ok:
                out.update(lb_exact=obj, margin=m, worst_excess=worst)
                self.rho = rho
                return out
        out.update(lb_exact=None, margin=None, worst_excess=worst)
        return out


# ---------------------------------------------------------------- frozen controllers, exact expectation

def controller_values(seed, tau, arm, seq=None, H=None, ctx=None, memo=None):
    """Exact Bayes (over pi) and at-x expected per-step utility of a frozen dual.py controller.
    seq given: fixed sequence. seq None: random task types with frequencies q over horizon H."""
    T, x, pi, types, q, W, held0 = D.make(seed)
    ctx = ctx or D.Ctx(T, W, types, q, tau)
    memo = {} if memo is None else memo
    Hh = len(seq) if seq is not None else H

    def U(o):
        return 1.0 if o[0] == "R" else D.BETA if o[0] == "D" else 0.0

    def rec(pi_, held, t, tx):
        """returns (Bayes value, value conditional on the true world x if tx else 0)."""
        if t == Hh:
            return 0.0, 0.0
        tis = [(seq[t], 1.0)] if seq is not None else list(enumerate(q))
        vb = vx = 0.0
        z = sum(pi_.values())
        for ti, qt in tis:
            it = D.choose(arm, ctx, pi_, held, ti, Hh - t, memo)
            M = it[4]
            sb = it[3]
            sx = sum(p * U(o) for o, p in M[x].items()) if tx else 0.0
            outs = {o for d in M.values() for o in d}
            for o in sorted(outs, key=repr):
                g = {y: p * M[y].get(o, 0.0) for y, p in pi_.items() if p * M[y].get(o, 0.0) > 1e-15}
                if not g:
                    continue
                nh = held | {it[2]} if o[0] == "R" else held
                tx2 = tx and x in g
                b2, x2 = rec(g, nh, t + 1, tx2)
                sb += sum(g.values()) / z * b2
                if tx2:
                    sx += M[x][o] * x2
            vb += qt * sb
            vx += qt * sx
        return vb, vx

    vb, vx = rec(dict(pi), held0, 0, True)
    return vb / Hh, vx / Hh
