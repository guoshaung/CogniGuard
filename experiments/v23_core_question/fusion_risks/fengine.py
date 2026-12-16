"""Exact (Fraction) finite-event engine for the fusion-risk study (v23 fusion_risks).

Semantics mirror experiments/cogniguard_ma_dual_20261130/ma.py (read-only reference, not imported):
  * global history tree: nodes (y, hist), hist = ((requester, output), ...), weight = prior(y) * prod mechanism probs;
  * view c (|c| <= k) observes the cell of its members' initial knowledge around y and the outputs sent to members;
  * requester r decides on its information set G = nodes with the same key_(r,) (I-measurable, simulatable);
  * menu for a task type (r, [u_0, u_1, ...]) -- same item kinds as ma.menu:
      LP  : single-step joint-channel LP maximising expected immediate utility subject to the posterior bound for every
            view c containing r and every hidden state of c inside G; R columns only if comb_ok (C->P synthesis = JS);
      R   : deterministic release, if prob-safe and comb_ok;
      D   : deterministic coarse class, if prob-safe (and, under metering "x1", comb_ok for metered classes);
      X   : refusal;
  * comb_ok(nodes, r, u): for every node in `nodes` and every view c containing r (|c|<=k_comb), holdings + metered(u)
    contain no witness (worst case over the hidden states compatible with G, paper eq. (9));
  * IMMEDIATE = max immediate value, tie order LP < R < D < X, then option index (ma.order_key);
  * OPD_UNI   = value + sum_o P(o) * Phi_UNI(requester's knowledge state extended by o)   (ma.phi, mode UNI);
  * audits: probabilistic (every view, every step it observes, every positive branch: V1(post) <= max(tau, V1(pre)));
    combinatorial (unit metering, frozen or x1); closure (information semantics: the view's observation pins the values
    of every unit of some witness on a positive branch although its initial cell did not).
Metering: "frozen" = only R counts as holding (ma.Ctx.holdings); "x1" = also D whose class contains a single value.
Modes: "joint" (both constraints), "comb" (combinatorial only), "prob" (probabilistic only).
"""
from __future__ import annotations

import itertools
from collections import defaultdict
from fractions import Fraction as F

from exact_lp import lp_max

ORDER = {"LP": 0, "R": 1, "D": 2, "X": 3}
XOUT = ("X",)


def V1(b, sec):
    z = sum(b.values())
    if z == 0:
        return F(0)
    acc = defaultdict(F)
    for y, w in b.items():
        acc[sec[y]] += w
    return max(acc.values()) / z


class Inst:
    def __init__(self, Y, prior, sec, N, k, tau, W, val, cls, types, *, beta=F(1, 2), held0=None, K0=None, q=None,
                 metering="frozen", k_comb=None, k_prob=None):
        self.Y = list(Y)
        self.prior = {y: F(prior[y]) for y in self.Y}
        self.sec = dict(sec)
        self.N, self.k, self.tau, self.beta = N, k, F(tau), F(beta)
        self.W = [frozenset(w) for w in W]
        self.val, self.cls = val, cls
        self.types = types                              # list of (requester, [units])
        self.held0 = held0 or {m: frozenset() for m in range(N)}
        self.K0 = K0 or {m: {y: 0 for y in self.Y} for m in range(N)}
        self.q = q or [F(1, len(types))] * len(types)
        self.metering = metering
        self.k_comb = k_comb or k                       # protected family of the combinatorial side
        self.k_prob = k_prob or k                       # protected family of the probabilistic side
        self.views_comb = [c for r in range(1, self.k_comb + 1) for c in itertools.combinations(range(N), r)]
        self.views_prob = [c for r in range(1, self.k_prob + 1) for c in itertools.combinations(range(N), r)]
        self.S = sorted(set(sec.values()), key=repr)
        # values of each unit over all worlds -> class singletons for x1 metering
        self.cls_vals = {u: defaultdict(set) for u in val}
        for u in val:
            for y in self.Y:
                self.cls_vals[u][cls[u][y]].add(val[u][y])

    # ---------------------------------------------------------------- observation structure
    def key(self, c, node):
        y, hist = node
        return (tuple(self.K0[m][y] for m in c), tuple((t, o) for t, (r, o) in enumerate(hist) if r in c))

    def group(self, nodes, c):
        g = defaultdict(dict)
        for nd, w in nodes.items():
            g[self.key(c, nd)][nd] = w
        return dict(g)

    @staticmethod
    def agg(nodes):
        b = defaultdict(F)
        for (y, _), w in nodes.items():
            b[y] += w
        return dict(b)

    def thr(self, b):
        return max(self.tau, V1(b, self.sec))

    # ---------------------------------------------------------------- holdings / metering
    def metered(self, o):
        if o[0] == "R":
            return {o[1]}
        if o[0] == "D" and self.metering == "x1" and len(self.cls_vals[o[1]][o[2]]) == 1:
            return {o[1]}
        return set()

    def holdings(self, node, c):
        _, hist = node
        h = set()
        for m in c:
            h |= self.held0[m]
        for r, o in hist:
            if r in c:
                h |= self.metered(o)
        return h

    def comb_ok_out(self, nodes, r, o):
        add = self.metered(o)
        if not add:
            return True
        for nd in nodes:
            for c in self.views_comb:
                if r in c:
                    hc = self.holdings(nd, c) | add
                    if any(w <= hc for w in self.W):
                        return False
        return True

    # ---------------------------------------------------------------- constraint beliefs
    def cons(self, nodes, r):
        out = []
        for c in self.views_prob:
            if r in c:
                for grp in self.group(nodes, c).values():
                    out.append((c, self.agg(grp)))
        return out

    def det_ok(self, cons, omap):
        """deterministic mechanism y -> omap[y] is prob-safe for every constraint belief."""
        for _, b in cons:
            thr = self.thr(b)
            by = defaultdict(dict)
            for y, w in b.items():
                by[omap[y]][y] = w
            for bo in by.values():
                if V1(bo, self.sec) > thr:
                    return False
        return True

    def U(self, o):
        return F(1) if o[0] == "R" else self.beta if o[0] == "D" else F(0)

    # ---------------------------------------------------------------- single-step LP (exact)
    def lp(self, cons, base, allowed, extra_rows=None):
        """allowed: {y: [outputs]}. maximise E_base U s.t. posterior bounds for each constraint belief.
        extra_rows(idx) -> list of rows (<= 0). Returns (value, M) or None."""
        xs = sorted(base, key=repr)
        idx = {}
        for y in xs:
            for o in allowed[y]:
                idx[(y, o)] = len(idx)
        n = len(idx)
        z = sum(base.values())
        c = [F(0)] * n
        for (y, o), j in idx.items():
            c[j] = base[y] / z * self.U(o)
        A_eq, b_eq = [], []
        for y in xs:
            row = [F(0)] * n
            for o in allowed[y]:
                row[idx[(y, o)]] = F(1)
            A_eq.append(row)
            b_eq.append(F(1))
        A_ub, seen = [], set()
        outs = sorted({o for y in xs for o in allowed[y]}, key=repr)
        for _, b in cons:
            kb = tuple(sorted(b.items(), key=repr))
            if kb in seen:
                continue
            seen.add(kb)
            thr = self.thr(b)
            for o in outs:
                for s in self.S:
                    row = [F(0)] * n
                    nz = False
                    for y, w in b.items():
                        if (y, o) in idx:
                            row[idx[(y, o)]] = w * ((1 if self.sec[y] == s else 0) - thr)
                            nz = True
                    if nz:
                        A_ub.append(row)
        if extra_rows:
            A_ub += extra_rows(idx)
        res = lp_max(c, A_ub, [F(0)] * len(A_ub), A_eq, b_eq)
        if res is None:
            return None
        v, x = res
        M = {y: {o: x[idx[(y, o)]] for o in allowed[y] if x[idx[(y, o)]] != 0} for y in xs}
        return v, M

    # ---------------------------------------------------------------- menu
    def menu(self, G, ti, mode, comb_nodes=None):
        r, opts = self.types[ti]
        base = self.agg(G)
        cons = self.cons(G, r) if mode in ("joint", "prob") else []
        cn = comb_nodes if comb_nodes is not None else G
        use_comb = mode in ("joint", "comb")
        items = []
        for oi, u in enumerate(opts):
            Rm = {y: ("R", u, self.val[u][y]) for y in base}
            Dm = {y: ("D", u, self.cls[u][y]) for y in base}
            okR = (not use_comb) or all(self.comb_ok_out(cn, r, o) for o in set(Rm.values()))
            okD = {o: (not use_comb) or self.comb_ok_out(cn, r, o) for o in set(Dm.values())}
            r_prob = self.det_ok(cons, Rm)
            d_prob = self.det_ok(cons, Dm)
            allowed = {y: ([Rm[y]] if okR else []) + ([Dm[y]] if okD[Dm[y]] else []) + [XOUT] for y in base}
            got = self.lp(cons, base, allowed)
            if got is not None:
                items.append(("LP", oi, u, got[0], got[1], r))
            if r_prob and okR:
                items.append(("R", oi, u, F(1), {y: {Rm[y]: F(1)} for y in base}, r))
            if d_prob and all(okD.values()):
                items.append(("D", oi, u, self.beta, {y: {Dm[y]: F(1)} for y in base}, r))
        items.append(("X", -1, None, F(0), {y: {XOUT: F(1)} for y in base}, r))
        return items

    def best_single(self, nodes, ti, mode):
        """Phi building block (ma.phi): best deterministic option value for type ti on knowledge state `nodes`."""
        r, opts = self.types[ti]
        base = self.agg(nodes)
        cons = self.cons(nodes, r) if mode in ("joint", "prob") else []
        use_comb = mode in ("joint", "comb")
        best = F(0)
        for u in opts:
            Rm = {y: ("R", u, self.val[u][y]) for y in base}
            Dm = {y: ("D", u, self.cls[u][y]) for y in base}
            okR = (not use_comb) or all(self.comb_ok_out(nodes, r, o) for o in set(Rm.values()))
            okD = (not use_comb) or all(self.comb_ok_out(nodes, r, o) for o in set(Dm.values()))
            if okR and self.det_ok(cons, Rm):
                best = max(best, F(1))
            elif okD and self.det_ok(cons, Dm):
                best = max(best, self.beta)
        return best

    def phi(self, nodes, mode):
        return sum(p * self.best_single(nodes, tj, mode) for tj, p in enumerate(self.q))

    @staticmethod
    def extend(nodes, item):
        M, r = item[4], item[5]
        outs = sorted({o for d in M.values() for o in d}, key=repr)
        z = sum(nodes.values())
        res = []
        for o in outs:
            nn = {}
            for (y, hist), w in nodes.items():
                p = w * M[y].get(o, F(0))
                if p:
                    nn[(y, hist + ((r, o),))] = p
            if nn:
                res.append((sum(nn.values()) / z, o, nn))
        return res

    def phi_obs(self, ext, mode, q):
        """observer-consistent Phi: future type tj is evaluated on ITS requester's partition of the extended state."""
        tot = F(0)
        z = sum(ext.values())
        for tj, p in enumerate(q):
            if not p:
                continue
            rj = self.types[tj][0]
            for g in self.group(ext, (rj,)).values():
                tot += p * sum(g.values()) / z * self.best_single(g, tj, mode)
        return tot

    def choose(self, G, ti, policy, mode, comb_nodes=None, next_q=None):
        """IMMEDIATE, OPD_UNI (ma: Phi on the requester's own extended knowledge state, q = type distribution);
        variants for diagnosis: *_SEQ uses q = point mass on the actual next type; OPD_OBS evaluates Phi on the future
        requester's own partition (observer-consistent)."""
        items = self.menu(G, ti, mode, comb_nodes=comb_nodes)
        okey = lambda it: (ORDER[it[0]], it[1])
        if policy == "IMMEDIATE":
            return min(items, key=lambda it: (-it[3], okey(it)))
        q = next_q if (policy.endswith("_SEQ") and next_q is not None) else self.q
        if policy.startswith("OPD_UNI"):
            old = self.q
            self.q = q
            try:
                vals = {id(it): it[3] + sum(p * self.phi(nn, mode) for p, _, nn in self.extend(G, it)) for it in items}
            finally:
                self.q = old
            return min(items, key=lambda it: (-vals[id(it)], okey(it)))
        if policy.startswith("OPD_OBS"):
            def val(it):
                ext = {}
                for _, _, nn in self.extend(G, it):
                    ext.update(nn)
                return it[3] + self.phi_obs(ext, mode, q)
            vals = {id(it): val(it) for it in items}
            return min(items, key=lambda it: (-vals[id(it)], okey(it)))
        raise ValueError(policy)

    # ---------------------------------------------------------------- whole channel
    def build(self, seq, policy, mode, gate=None, fixed=None):
        """gate='actual': comb check per sub-group of G with identical ACTUAL holdings of every view containing r
        (ACT_COMB_IMM), constraint beliefs still from G. fixed: {t: item_fn(G)} overrides the decision at step t."""
        tree = {(y, ()): self.prior[y] for y in self.Y}
        trees, decs = [tree], []
        for t, ti in enumerate(seq):
            r = self.types[ti][0]
            new, dec = {}, {}
            nq = [F(0)] * len(self.types)
            if t + 1 < len(seq):
                nq[seq[t + 1]] = F(1)
            for kG, G in sorted(self.group(tree, (r,)).items(), key=lambda kv: repr(kv[0])):
                if fixed and t in fixed:
                    parts = [(G, fixed[t](G))]
                elif gate == "actual":
                    sub = defaultdict(dict)
                    for nd, w in G.items():
                        sk = tuple(frozenset(self.holdings(nd, c)) for c in self.views_comb if r in c)
                        sub[sk][nd] = w
                    parts = [(S, self.choose(G, ti, policy, mode, comb_nodes=S, next_q=nq)) for S in sub.values()]
                else:
                    parts = [(G, self.choose(G, ti, policy, mode, next_q=nq))]
                dec[kG] = [(it[0], it[2]) for _, it in parts]
                for S, it in parts:
                    for nd, w in S.items():
                        y, hist = nd
                        for o, p in it[4][y].items():
                            if p:
                                k2 = (y, hist + ((r, o),))
                                new[k2] = new.get(k2, F(0)) + w * p
            tree = new
            trees.append(tree)
            decs.append(dec)
        return trees, decs

    def utility(self, trees):
        tot = F(0)
        for tr in trees[1:]:
            for (y, hist), w in tr.items():
                tot += w * self.U(hist[-1][1])
        return tot

    # ---------------------------------------------------------------- audits
    def audit_prob(self, trees, seq, views=None):
        views = views or self.views_prob
        viol = []
        for t, ti in enumerate(seq):
            r = self.types[ti][0]
            for c in views:
                if r not in c:
                    continue
                pre = {k: self.agg(g) for k, g in self.group(trees[t], c).items()}
                for k, g in self.group(trees[t + 1], c).items():
                    cell, obs = k
                    kpre = (cell, tuple(e for e in obs if e[0] < t))
                    thr = self.thr(pre[kpre])
                    b = self.agg(g)
                    v = V1(b, self.sec)
                    if v > thr:
                        viol.append({"t": t, "view": c, "obs": repr(obs), "p": sum(g.values()), "V1": v, "thr": thr})
        return viol

    def audit_comb(self, tree, metering=None, views=None):
        views = views or self.views_comb
        old = self.metering
        if metering:
            self.metering = metering
        mass = F(0)
        for nd, w in tree.items():
            if any(any(wt <= self.holdings(nd, c) for wt in self.W) for c in views):
                mass += w
        self.metering = old
        return mass

    def audit_closure(self, tree, views=None, kappa=F(1)):
        """mass of final nodes on whose view-branch some witness's value tuple has posterior > kappa (kappa=1: pinned),
        while it was not already so in the view's initial cell."""
        views = views or self.views_comb
        bad = {}
        for c in views:
            init = defaultdict(lambda: defaultdict(F))
            for y in self.Y:
                for wi, wt in enumerate(self.W):
                    init[(tuple(self.K0[m][y] for m in c), wi)][tuple(self.val[u][y] for u in sorted(wt))] += self.prior[y]
            for k, g in self.group(tree, c).items():
                z = sum(g.values())
                for wi, wt in enumerate(self.W):
                    dist = defaultdict(F)
                    for (y, _), w in g.items():
                        dist[tuple(self.val[u][y] for u in sorted(wt))] += w
                    m = max(dist.values()) / z
                    d0 = init[(k[0], wi)]
                    m0 = max(d0.values()) / sum(d0.values())
                    pinned = (m >= kappa) if kappa == 1 else (m > kappa)
                    pinned0 = (m0 >= kappa) if kappa == 1 else (m0 > kappa)
                    if pinned and not pinned0:
                        for nd, w in g.items():
                            bad[nd] = w
        return sum(bad.values(), F(0))

    # ---------------------------------------------------------------- full-horizon centralized LP
    def horizon_lp(self, seq, mode, require_init_le_tau=True, return_solution=False):
        """max expected utility over ALL joint channels P(o_1..o_H | y) (centralized; may read hidden states),
        subject to: outputs consistent with content; comb on actual final holdings (views_comb, metering);
        prob for every view (views_prob) on its final observation with thr = tau (valid when every initial cell has
        V1 <= tau: then Lemma S1 keeps thr = tau and the per-step prefix constraints are implied by the final ones).
        For N = 1 this is exactly the optimum over I-measurable policies; for N > 1 it is an upper bound."""
        use_comb, use_prob = mode in ("joint", "comb"), mode in ("joint", "prob")
        if use_prob and require_init_le_tau:
            for c in self.views_prob:
                cells = defaultdict(dict)
                for y in self.Y:
                    cells[tuple(self.K0[m][y] for m in c)][y] = self.prior[y]
                for b in cells.values():
                    assert V1(b, self.sec) <= self.tau, "initial V1 > tau: horizon_lp not valid"
        reqs = [self.types[ti][0] for ti in seq]
        per_y = {}
        for y in self.Y:
            choices = []
            for ti in seq:
                _, opts = self.types[ti]
                cs = []
                for u in opts:
                    cs += [("R", u, self.val[u][y]), ("D", u, self.cls[u][y])]
                cs.append(XOUT)
                choices.append(cs)
            paths = []
            for path in itertools.product(*choices):
                if use_comb:
                    hist = tuple(zip(reqs, path))
                    if any(any(wt <= self.holdings((y, hist), c) for wt in self.W) for c in self.views_comb):
                        continue
                paths.append(path)
            per_y[y] = paths
        idx = {}
        for y in self.Y:
            for p in per_y[y]:
                idx[(y, p)] = len(idx)
        n = len(idx)
        c = [F(0)] * n
        for (y, p), j in idx.items():
            c[j] = self.prior[y] * sum(self.U(o) for o in p)
        A_eq, b_eq = [], []
        for y in self.Y:
            row = [F(0)] * n
            for p in per_y[y]:
                row[idx[(y, p)]] = F(1)
            A_eq.append(row)
            b_eq.append(F(1))
        A_ub = []
        if use_prob:
            for cv in self.views_prob:
                steps = [t for t, r in enumerate(reqs) if r in cv]
                groups = defaultdict(list)
                for (y, p), j in idx.items():
                    groups[(tuple(self.K0[m][y] for m in cv), tuple(p[t] for t in steps))].append((y, j))
                for g in groups.values():
                    for s in self.S:
                        row = [F(0)] * n
                        for y, j in g:
                            row[j] = self.prior[y] * ((1 if self.sec[y] == s else 0) - self.tau)
                        A_ub.append(row)
        res = lp_max(c, A_ub, [F(0)] * len(A_ub), A_eq, b_eq)
        if res is None:
            return None
        if return_solution:
            return res[0], {key: res[1][j] for key, j in idx.items() if res[1][j] != 0}
        return res[0]

    def horizon_check(self, seq, sol):
        """independent re-check of a horizon_lp solution: rebuild the history tree from x(y, path) and run the
        step-wise probabilistic audit, the combinatorial audit and the utility."""
        reqs = [self.types[ti][0] for ti in seq]
        trees = [defaultdict(F) for _ in range(len(seq) + 1)]
        for (y, path), x in sol.items():
            hist = tuple(zip(reqs, path))
            for t in range(len(seq) + 1):
                trees[t][(y, hist[:t])] += self.prior[y] * x
        trees = [dict(t) for t in trees]
        return {"prob_viol": len(self.audit_prob(trees, seq)), "comb_mass": self.audit_comb(trees[-1]),
                "U": self.utility(trees)}

    # ---------------------------------------------------------------- exhaustive optimum over menu choices
    def opt_menu(self, seq, mode, t=0, tree=None):
        """max utility over all policies that pick, at every information set, one item of the (I-measurable) menu."""
        if tree is None:
            tree = {(y, ()): self.prior[y] for y in self.Y}
        if t == len(seq):
            return F(0)
        ti = seq[t]
        r = self.types[ti][0]
        Gs = list(self.group(tree, (r,)).values())
        menus = [self.menu(G, ti, mode) for G in Gs]
        best = None
        for combo in itertools.product(*menus):
            new, u = {}, F(0)
            for G, it in zip(Gs, combo):
                for nd, w in G.items():
                    y, hist = nd
                    for o, p in it[4][y].items():
                        if p:
                            new[(y, hist + ((r, o),))] = w * p
                            u += w * p * self.U(o)
            v = u + self.opt_menu(seq, mode, t + 1, new)
            if best is None or v > best:
                best = v
        return best
