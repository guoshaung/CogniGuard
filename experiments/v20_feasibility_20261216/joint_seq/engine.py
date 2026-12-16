"""Exact finite-event engine for the joint-screening vs sequential-control study (Fraction arithmetic only).

Mirrors the semantics of experiments/cogniguard_ma_dual_20261130/ma.py (read-only reference, not imported):
  * global history tree: nodes (y, hist), hist = ((requester, output), ...), weight = prior(y) * prod mechanism probs;
  * view c (|c| <= k) observes: the cell of its members' initial knowledge around y, and the outputs sent to members;
  * requester r decides on its information set G = nodes with the same key_(r,);
  * menu for unit u (same as ma.menu): LP (joint-channel mechanism maximising expected utility s.t. the posterior
    bound for every view c containing r and every hidden state of c inside G; R columns only if comb_ok),
    deterministic R (if prob-safe and comb_ok), deterministic D (if prob-safe), X;
  * comb_ok(nodes): for every node in `nodes` and every view c containing r, holdings(c) + {u} contain no witness;
  * audit (same as ma.audit): every view, every step it observes, every positive-probability branch,
    V1(post) <= max(tau, V1(pre-step belief of that branch)), exact, tolerance 0; comb: every final node, every view.
"""
from __future__ import annotations

import itertools
from collections import defaultdict
from fractions import Fraction as F

from exact_lp import lp_max

ORDER = {"LP": 0, "R": 1, "D": 2, "X": 3}


def U(o, beta):
    return F(1) if o[0] == "R" else beta if o[0] == "D" else F(0)


class Model:
    def __init__(self, worlds, prior, secret, N, k, tau, *, K0cell=None, held0=None, W=(), values=None,
                 coarse=None, beta=F(1, 2)):
        self.worlds, self.prior, self.secret = list(worlds), {y: F(p) for y, p in prior.items()}, dict(secret)
        self.N, self.k, self.tau, self.beta = N, k, F(tau), F(beta)
        self.K0cell = K0cell or {m: {y: 0 for y in worlds} for m in range(N)}
        self.held0 = held0 or {m: frozenset() for m in range(N)}
        self.W = [frozenset(w) for w in W]
        self.values = values or {}
        self.coarse = coarse or {}
        self.views = [c for r in range(1, k + 1) for c in itertools.combinations(range(N), r)]
        self.S = sorted(set(self.secret.values()))

    # ------------------------------------------------------------------ observation structure
    def key(self, c, node):
        y, hist = node
        return (tuple(self.K0cell[m][y] for m in c), tuple((t, o) for t, (r, o) in enumerate(hist) if r in c))

    def group(self, nodes, c):
        g = defaultdict(dict)
        for nd, w in nodes.items():
            g[self.key(c, nd)][nd] = w
        return dict(g)

    def vin(self, r):
        return [c for c in self.views if r in c]

    def holdings(self, node, c):
        _, hist = node
        h = set()
        for m in c:
            h |= self.held0[m]
        for r, o in hist:
            if r in c and o[0] == "R":
                h.add(o[1])
        return h

    def comb_ok(self, nodes, r, u):
        for nd in nodes:
            for c in self.vin(r):
                if any(w <= self.holdings(nd, c) | {u} for w in self.W):
                    return False
        return True

    # ------------------------------------------------------------------ beliefs
    @staticmethod
    def agg(nodes):
        b = defaultdict(F)
        for (y, _), w in nodes.items():
            b[y] += w
        return dict(b)

    def sbel(self, b):
        s = defaultdict(F)
        for y, p in b.items():
            s[self.secret[y]] += p
        return s

    def V1(self, b):
        s = self.sbel(b)
        z = sum(s.values())
        return max(s.values()) / z

    def thr(self, b):
        return max(self.tau, self.V1(b))

    def post_ok(self, b, mech):
        """Deterministic/randomized mechanism `mech` (y -> {o: p}) satisfies the bound for belief b."""
        thr = self.thr(b)
        outs = {o for y in b for o in mech[y]}
        for o in outs:
            g = {y: p * mech[y].get(o, F(0)) for y, p in b.items() if p * mech[y].get(o, F(0)) > 0}
            if g and self.V1(g) > thr:
                return False
        return True

    # ------------------------------------------------------------------ menu (ma.menu semantics)
    def outputs(self, u, xs, allow_r):
        vals = sorted({self.values[u][y] for y in xs}, key=repr)
        cls = sorted({self.coarse[u][self.values[u][y]] for y in xs}, key=repr)
        return ([("R", u, v) for v in vals] if allow_r else []) + [("D", u, c) for c in cls] + [("X",)]

    def lp_item(self, cons, base, u, allow_r):
        xs = sorted(base, key=repr)
        outs = self.outputs(u, xs, allow_r)
        allowed = {y: ({("R", u, self.values[u][y])} if allow_r else set())
                   | {("D", u, self.coarse[u][self.values[u][y]]), ("X",)} for y in xs}
        idx = [(y, o) for y in xs for o in outs if o in allowed[y]]
        pos = {p: i for i, p in enumerate(idx)}
        z = sum(base.values())
        c = [base[y] / z * U(o, self.beta) for y, o in idx]
        A_eq = []
        for y in xs:
            row = [F(0)] * len(idx)
            for o in outs:
                if (y, o) in pos:
                    row[pos[(y, o)]] = F(1)
            A_eq.append(row)
        A_ub, seen = [], set()
        for _, b in cons:
            kb = tuple(sorted(b.items(), key=repr))
            if kb in seen:
                continue
            seen.add(kb)
            thr = self.thr(b)
            for o in outs:
                for s in self.S:
                    row = [F(0)] * len(idx)
                    for y, p in b.items():
                        if (y, o) in pos:
                            row[pos[(y, o)]] = p * ((1 if self.secret[y] == s else 0) - thr)
                    if any(row):
                        A_ub.append(row)
        got = lp_max(c, A_ub, [F(0)] * len(A_ub), A_eq, [F(1)] * len(xs))
        if got is None:
            return None
        val, x = got
        mech = {y: {} for y in xs}
        for (y, o), v in zip(idx, x):
            if v > 0:
                mech[y][o] = v
        return ("LP", u, val, mech)

    def menu(self, G, r, u, comb_nodes=None, cons_nodes=None):
        """Menu for request (r, u) built from information set G. comb_nodes: nodes on which the compositional check
        is evaluated (default G = worst case over hidden states; a sub-group = actual-holdings gate).
        cons_nodes: nodes whose hidden-state groups carry the probabilistic constraints (default G)."""
        base = self.agg(G)
        cn = G if cons_nodes is None else cons_nodes
        cons = [(c, self.agg(g)) for c in self.vin(r) for g in self.group(cn, c).values()]
        cok = self.comb_ok(G if comb_nodes is None else comb_nodes, r, u)
        items = []
        lp = self.lp_item(cons, base, u, cok)
        if lp is not None:
            items.append(lp)
        R = {y: {("R", u, self.values[u][y]): F(1)} for y in base}
        D = {y: {("D", u, self.coarse[u][self.values[u][y]]): F(1)} for y in base}
        if cok and all(self.post_ok(b, R) for _, b in cons):
            items.append(("R", u, F(1), R))
        if all(self.post_ok(b, D) for _, b in cons):
            items.append(("D", u, self.beta, D))
        items.append(("X", None, F(0), {y: {("X",): F(1)} for y in base}))
        return items

    @staticmethod
    def immediate(items):
        return min(items, key=lambda it: (-it[2], ORDER[it[0]]))

    # ------------------------------------------------------------------ tree
    @staticmethod
    def extend(nodes, r, mech):
        new = {}
        for (y, hist), w in nodes.items():
            for o, p in mech[y].items():
                if p > 0:
                    new[(y, hist + ((r, o),))] = new.get((y, hist + ((r, o),)), F(0)) + w * p
        return new

    def root(self):
        return {(y, ()): self.prior[y] for y in self.worlds if self.prior[y] > 0}

    # ------------------------------------------------------------------ audit (ma.audit semantics, exact)
    def audit(self, trees, reqs):
        viol, branches = [], 0
        for t, r in enumerate(reqs):
            pre, post = trees[t], trees[t + 1]
            for c in self.vin(r):
                gp = {kk: self.agg(g) for kk, g in self.group(pre, c).items()}
                for kk, g in self.group(post, c).items():
                    b = self.agg(g)
                    prek = (kk[0], kk[1][:-1])
                    thr = self.thr(gp[prek])
                    v = self.V1(b)
                    branches += 1
                    if v > thr:
                        sb = self.sbel(b)
                        z = sum(sb.values())
                        viol.append({"step": t + 1, "view": c, "obs": repr(kk),
                                     "branch_prob": str(sum(g.values()) / sum(post.values())),
                                     "posterior": {str(s): str(m / z) for s, m in sorted(sb.items())},
                                     "V1": str(v), "thr": str(thr)})
        comb = []
        for nd, w in trees[-1].items():
            for c in self.views:
                if any(wt <= self.holdings(nd, c) for wt in self.W):
                    comb.append({"node": repr(nd), "view": c, "mass": str(w)})
        return {"branches": branches, "prob_viol": viol, "comb_viol": comb}

    def utility(self, trees):
        """Expected per-step utility under the prior (exact)."""
        tot = F(0)
        for t in range(1, len(trees)):
            tot += sum(w * U(nd[1][-1][1], self.beta) for nd, w in trees[t].items()) / sum(trees[t].values())
        return tot

    # ------------------------------------------------------------------ controllers
    def run_js(self, seq, rule="IMM"):
        """Joint screening (ma IMMEDIATE semantics): comb worst case over G, prob over every hidden state of G."""
        tree, trees, choices = self.root(), [], []
        trees.append(tree)
        for r, u in seq:
            new = {}
            for kk, G in self.group(tree, (r,)).items():
                it = self.immediate(self.menu(G, r, u))
                choices.append({"r": r, "u": u, "infoset": repr(kk), "item": it[0], "eu": str(it[2])})
                new.update(self.extend(G, r, it[3]))
            tree = new
            trees.append(tree)
        return trees, choices

    def run_seq_actual(self, seq, gate_steps=None):
        """Sequential control, 5th-scenario form: the probabilistic screen is computed on the requester's
        information set G as if the selected item applied to all of G (pre-gate channel); the compositional gate
        reads the ACTUAL holdings (host-gate / ReleaseGate.store.holders_of style), i.e. it is evaluated per
        sub-group of G with identical holdings of every coalition containing r."""
        tree, trees, choices = self.root(), [], []
        trees.append(tree)
        for t, (r, u) in enumerate(seq):
            new = {}
            for kk, G in self.group(tree, (r,)).items():
                if gate_steps is not None and t not in gate_steps:
                    it = self.immediate(self.menu(G, r, u))
                    new.update(self.extend(G, r, it[3]))
                    continue
                sub = defaultdict(dict)
                for nd, w in G.items():
                    sub[tuple(frozenset(self.holdings(nd, c)) for c in self.vin(r))][nd] = w
                for hk, S in sub.items():
                    it = self.immediate(self.menu(G, r, u, comb_nodes=S))
                    choices.append({"r": r, "u": u, "infoset": repr(kk), "holdings": repr(hk), "item": it[0],
                                    "eu": str(it[2])})
                    new.update(self.extend(S, r, it[3]))
            tree = new
            trees.append(tree)
        return trees, choices
