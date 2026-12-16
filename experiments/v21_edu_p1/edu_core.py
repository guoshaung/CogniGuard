"""EDU-P1 controller core: extensions on top of the FROZEN ma.py / ma_d1.py (imported, never modified).

Extensions (all switchable; with every switch off the code path reproduces frozen ma_d1 exactly, see test_edu.py):
  pviews  views protected by the probabilistic constraint (default = all views). Used to exempt the data subject:
          a view that contains the student whose result is the secret is not constrained on that secret.
          The combinatorial check always uses ALL views of size <= k (cviews).
  X1      an informative degrade counts as holding: a D output whose coarse class contains exactly ONE value of the
          unit inside the requester's information set reveals that value, so it is treated like R
          (holdings count it; when the combinatorial check fails such D outputs are forbidden in the LP and
          deterministic D items that can emit them are not certified).
  X4      value-dependent holding: inst["reveal"][u] = set of values whose delivery counts as holding u
          (e.g. "fail + shows the hidden input"); the combinatorial check is value-aware and worst-case over the
          requester's information set.
  no_prob combinatorial-only ablation: no probabilistic constraint rows.
Arms (build_x): IMM, OPD (OPD_UNI), SEQ_CP, COMB_ONLY, PROB_ONLY, ACT_IMM, IMM_NOX1, B0, B1, B2, B3.
Audit (audit_x): exact (Fraction), zero tolerance, prior-expected over ALL worlds, every positive-probability branch
of every protected view of size <= k; holdings always under X1/X4 semantics.
"""

from __future__ import annotations

import time
from fractions import Fraction

import numpy as np
from scipy.optimize import linprog

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1

BETA = ma.BETA
ONE = Fraction(1)
_NONE = object()

ARMS_MAIN = ("B0", "B1", "B2", "B3", "IMM", "OPD", "SEQ_CP", "COMB_ONLY", "PROB_ONLY")
ARMS_SUPP = ("ACT_IMM", "IMM_NOX1")
ARMS = ARMS_MAIN + ARMS_SUPP
ARM_FLAGS = {"IMM": ("x1",), "OPD": ("x1",), "SEQ_CP": ("x1",), "ACT_IMM": ("x1",), "COMB_ONLY": ("x1", "no_prob"),
             "PROB_ONLY": ("x1", "no_comb"), "IMM_NOX1": (), "B0": (), "B1": (), "B2": (), "B3": ()}
GATES = ("B0", "B1", "B2", "B3")


def singletons(cm):
    """{class: unique value} for coarse classes that contain exactly one value."""
    by = {}
    for v, c in cm.items():
        by.setdefault(c, []).append(v)
    return {c: vs[0] for c, vs in by.items() if len(vs) == 1}


class EduCtx(ma_d1.Ctx):
    def __init__(self, inst, tau, seq, flags=(), audit_x1=True):
        super().__init__(inst, tau, seq, flags)
        self.cviews = list(inst["views"])
        self.pviews = list(inst.get("pviews", inst["views"]))
        self.reveal = inst.get("reveal", {})
        self.audit_x1 = audit_x1
        self.dcm = {}            # (t, key_i) -> {u: coarse map over the requester's information set}
        self._hc = {}
        self._ds = {}
        self.dec_ms = []

    def reset_seq(self, seq):
        super().reset_seq(seq)
        self.dcm, self._hc, self._ds = {}, {}, {}

    # ---------------------------------------------------------------- views
    def vin(self, r):                     # probabilistic side (frozen code calls this)
        return [c for c in self.pviews if r in c]

    def cvin(self, r):                    # combinatorial side
        return [c for c in self.cviews if r in c]

    def constraint_beliefs(self, nodes, r, only_single=False, override=None):
        if "no_prob" in self.flags:
            return []
        return super().constraint_beliefs(nodes, r, only_single, override)

    # ---------------------------------------------------------------- holdings (X1, X4)
    def reveals(self, u, v):
        rs = self.reveal.get(u)
        return rs is None or v in rs

    def dsingle(self, s, prefix, u, cls):
        """Value revealed by D class `cls` of unit u at step s on this prefix node, or _NONE."""
        ki = self.key((self.reqs[s],), prefix)
        k = (s, ki, u, cls)
        if k not in self._ds:
            cm = self.dcm[(s, ki)][u]
            self._ds[k] = singletons(cm).get(cls, _NONE)
        return self._ds[k]

    def holdings(self, node, c, x1=None):
        x1 = self.audit_x1 if x1 is None else x1
        k = (node, c, x1)
        h = self._hc.get(k)
        if h is not None:
            return h
        y, hist = node
        h = set()
        for m in c:
            h |= self.I["held0"][m]
        for s, (u, o) in enumerate(hist):
            if u is None or self.reqs[s] not in c:
                continue
            if o[0] == "R":
                if self.reveals(u, o[1]):
                    h.add(u)
            elif o[0] == "D" and x1:
                v = self.dsingle(s, (y, hist[:s]), u, o[1])
                if v is not _NONE and self.reveals(u, v):
                    h.add(u)
        h = frozenset(h)
        self._hc[k] = h
        return h

    def comb_ok(self, nodes, r, u, kmax=None):
        """Value-aware (X4) combinatorial check, worst case over `nodes`, coalitions c ∋ r with |c| <= kmax."""
        if "no_comb" in self.flags:
            return True
        kmax = kmax or self.k
        x1 = "x1" in self.flags
        for nd, _ in nodes:
            if not self.reveals(u, AB.val(self.T, u, nd[0])):
                continue
            for c in self.cvin(r):
                if len(c) <= kmax:
                    hc = self.holdings(nd, c, x1) | {u}
                    if any(w <= hc for w in self.W):
                        return False
        return True

    # ---------------------------------------------------------------- LP (frozen unless X1-forbid or no rows)
    def lp(self, cons, base, u, allow_r, margin=0.0):
        cm = AB.coarse_map(self.T, u, list(base))
        forbid = set(singletons(cm)) if ("x1" in self.flags and not allow_r) else set()
        if not forbid and cons:
            return super().lp(cons, base, u, allow_r, margin)
        return self._lp_x(cons, base, u, allow_r, margin, frozenset(forbid), cm)

    def _lp_x(self, cons, base, u, allow_r, margin, forbid, cm):
        """Copy of ma_d1.Ctx.lp with (i) D classes in `forbid` removed, (ii) no constraint rows allowed."""
        self.stats["lp_requests"] += 1
        key = ("x", ma.vkey(base), tuple(ma.vkey(b) for _, b in cons), u, allow_r, margin, forbid)
        if key in self.lp_cache:
            return self.lp_cache[key]
        self.stats["lp_solves" if margin == 0 else "lp_solves_repair"] += 1
        T = self.T
        xs = list(base)
        vals = sorted({AB.val(T, u, y) for y in xs}, key=repr)
        outs = ([("R", v) for v in vals] if allow_r else []) + [("D", 0), ("D", 1), ("X",)]
        allowed = {}
        for y in xs:
            a = {("X",)}
            if allow_r:
                a.add(("R", AB.val(T, u, y)))
            dc = cm[AB.val(T, u, y)]
            if dc not in forbid:
                a.add(("D", dc))
            allowed[y] = a
        idx = {(y, o): n for n, (y, o) in enumerate((y, o) for y in xs for o in outs)}
        n = len(idx)
        z = sum(base.values())
        c = np.zeros(n)
        bounds = [(0, 0)] * n
        for (y, o), j in idx.items():
            if o in allowed[y]:
                bounds[j] = (0, 1)
            c[j] = -(base[y] / z) * ma.U(o)
        A_eq = []
        for y in xs:
            r = np.zeros(n)
            for o in outs:
                r[idx[(y, o)]] = 1
            A_eq.append(r)
        A_ub, seen = [], set()
        for _, b in cons:
            kb = ma.vkey(b)
            if kb in seen:
                continue
            seen.add(kb)
            thr = max(AB.vmax(T, b), self.thr(b) - margin)
            for o in outs:
                for s in sorted({int(T.sidx[y]) for y in b}):
                    r = np.zeros(n)
                    for y in b:
                        r[idx[(y, o)]] = b[y] * ((1 if T.sidx[y] == s else 0) - thr)
                    A_ub.append(r)
        self.stats["lp_rows"] += len(A_ub)
        res = linprog(c, A_ub=np.array(A_ub) if A_ub else None, b_ub=np.zeros(len(A_ub)) if A_ub else None,
                      A_eq=np.array(A_eq), b_eq=np.ones(len(xs)), bounds=bounds, method="highs")
        out = None
        if res.status == 0:
            raw = {y: {o: max(0.0, float(res.x[idx[(y, o)]])) for o in outs} for y in xs}
            Mx = {}
            trunc = False
            for y in xs:
                trunc |= any(0 < p < ma_d1.ZERO_BELOW for p in raw[y].values())
                row = ma_d1.exact_row(raw[y])
                if row is None:
                    Mx = None
                    break
                Mx[y] = row
            if Mx is not None:
                self.stats["lp_truncated"] += trunc
                Mf = {y: {o: float(p) for o, p in Mx[y].items()} for y in xs}
                val = sum(base[y] / z * sum(p * ma.U(o) for o, p in Mf[y].items()) for y in xs)
                self.exact_of[id(Mf)] = Mx
                out = (Mf, val)
        self.lp_cache[key] = out
        return out


# -------------------------------------------------------------------- certified menu with X1

def x1_violation(ctx, Mx, cok, base_worlds, u):
    """X1 CAIC: an informative D output with positive probability is allowed only if the comb check passes."""
    if "x1" not in ctx.flags or cok or u is None:
        return None
    sing = singletons(AB.coarse_map(ctx.T, u, list(base_worlds)))
    for y in base_worlds:
        for o, p in Mx[y].items():
            if p > 0 and o[0] == "D" and o[1] in sing:
                return "X1 informative D"
    return None


def certify_x(ctx, item, cons_ex, cok, base_worlds, u):
    why = ma_d1.certify(ctx, item, cons_ex, cok, base_worlds, u)
    if why is not None:
        return why
    return x1_violation(ctx, ma_d1.exact_of_item(ctx, item), cok, base_worlds, u)


def groups_x(ctx, nodes, r):
    if "no_prob" in ctx.flags:
        return []
    return ma_d1.groups_for(ctx, nodes, r)


def menu_cert_x(ctx, nodes, ti, ex, comb_nodes=None):
    """ma_d1.menu_cert with certify_x (identical when X1 is off) and the no_prob ablation."""
    r = ctx.I["req"][ti]
    grp = groups_x(ctx, nodes, r)
    cons = [(c, ma.agg(g)) for c, g in grp]
    cons_ex = [(c, ma_d1.agg_ex(g, ex)) for c, g in grp]
    items = ma.menu(ctx, nodes, ti, record=None, override=cons, comb_nodes=comb_nodes)
    base = ma.agg(nodes)
    cn = comb_nodes if comb_nodes is not None else nodes
    out = []
    for it in items:
        name, oi, u = it[0], it[1], it[2]
        cok = ctx.comb_ok(cn, r, u) if u is not None else False
        ctx.stats["cert_checked"] += 1
        why = certify_x(ctx, it, cons_ex, cok, list(base), u)
        if why is None:
            out.append(it)
            continue
        if name == "LP":
            ctx.stats["cert_fail_lp"] += 1
            got = ctx.lp(cons, base, u, cok, margin=ma_d1.REPAIR_MARGIN)
            if got is not None:
                it2 = ("LP", oi, u, got[1], got[0], r)
                if certify_x(ctx, it2, cons_ex, cok, list(base), u) is None:
                    ctx.stats["lp_repaired"] += 1
                    out.append(it2)
                    continue
            ctx.stats["dropped_lp"] += 1
        elif name == "X":
            ctx.stats["x_fail"] += 1
            out.append(it)
        else:
            ctx.stats["dropped_" + name] += 1
    return out


def phi_x(ctx, nodes, mode):
    """ma.phi with the X1 rule for D (identical to ma.phi when X1 is off)."""
    if "x1" not in ctx.flags:
        return ma.phi(ctx, nodes, mode)
    tot = 0.0
    base = ma.agg(nodes)
    for ti, (p, opts) in enumerate(zip(ctx.q, ctx.types)):
        r = ctx.I["req"][ti]
        cons = ctx.constraint_beliefs(nodes, r)
        best = 0.0
        for u in opts:
            r_prob, d_prob = ctx.sim(cons, base, u, False), ctx.sim(cons, base, u, True)
            cok = ctx.comb_ok(nodes, r, u)
            dok = d_prob and (cok or not singletons(AB.coarse_map(ctx.T, u, list(base))))
            rr = {"UNI": r_prob and cok, "PROB": r_prob, "COMB": cok}[mode]
            d = {"UNI": dok, "PROB": d_prob, "COMB": True}[mode]
            best = max(best, 1.0 if rr else BETA if d else 0.0)
        tot += p * best
    return tot


def imm_pick(items):
    return min(items, key=lambda it: (-it[3], ma.order_key(it)))


def choose_x(arm, ctx, nodes, ti, ex):
    items = menu_cert_x(ctx, nodes, ti, ex)
    if arm in ("IMM", "COMB_ONLY", "PROB_ONLY", "IMM_NOX1", "IMMEDIATE", "NO_COMB_IMM", "I_ONLY_IMM"):
        return imm_pick(items)
    if arm in ("OPD", "OPD_UNI"):
        return min(items, key=lambda it: (-(it[3] + sum(p * phi_x(ctx, nn, "UNI") for p, nn in ma.extend(nodes, it))),
                                          ma.order_key(it)))
    raise ValueError(arm)


# -------------------------------------------------------------------- SEQ_CP: sequential control, final channel

def seq_comb_gate(ctx, G, r, u):
    """Stage C (separate code path): worst case over the requester's information set G (X1/X4 holdings)."""
    for (y, hist), _ in G:
        v = AB.val(ctx.T, u, y)
        if not ctx.reveals(u, v):
            continue
        for c in ctx.cviews:
            if r in c and len(c) <= ctx.k:
                held = ctx.holdings((y, hist), c, "x1" in ctx.flags)
                if any(w <= (held | {u}) for w in ctx.W):
                    return False
    return True


def seq_final_ok(ctx, Mx, cons_ex, cok, base_worlds, u):
    """Stage P (separate code path): exact check of the FINAL channel Mx (after stage C) on every protected view
    state: legal alphabet given stage C, rows sum to 1, max_s P(s | o) <= max(tau, V1(state))."""
    T = ctx.T
    sing = singletons(AB.coarse_map(T, u, list(base_worlds))) if u is not None else {}
    cm = AB.coarse_map(T, u, list(base_worlds)) if u is not None else {}
    for y in base_worlds:
        row = Mx[y]
        if sum(row.values()) != ONE or any(p < 0 for p in row.values()):
            return False
        for o, p in row.items():
            if p == 0:
                continue
            if o[0] == "R" and (not cok or o != ("R", AB.val(T, u, y))):
                return False
            if o[0] == "D" and (o != ("D", cm[AB.val(T, u, y)]) or (not cok and o[1] in sing)):
                return False
    for _, b in cons_ex:
        sp = {}
        for y, w in b.items():
            s = int(T.sidx[y])
            sp[s] = sp.get(s, Fraction(0)) + w
        thr = max(ctx.tau_q, max(sp.values()) / sum(sp.values()))
        outs = {o for y in b for o, p in Mx[y].items() if p > 0}
        for o in outs:
            post = {}
            for y, w in b.items():
                p = w * Mx[y].get(o, 0)
                if p:
                    s = int(T.sidx[y])
                    post[s] = post.get(s, Fraction(0)) + p
            if post and max(post.values()) > thr * sum(post.values()):
                return False
    return True


def seq_choose(ctx, G, ti, ex):
    T = ctx.T
    r = ctx.I["req"][ti]
    grp = groups_x(ctx, G, r)
    cons = [(c, ma.agg(g)) for c, g in grp]
    cons_ex = [(c, ma_d1.agg_ex(g, ex)) for c, g in grp]
    base = ma.agg(G)
    bw = list(base)
    items = []
    for oi, u in enumerate(ctx.types[ti]):
        cok = seq_comb_gate(ctx, G, r, u)                                  # stage C
        cands = []
        got = ctx.lp(cons, base, u, cok)                                   # stage P synthesis on C's alphabet
        if got is not None:
            cands.append(("LP", oi, u, got[1], got[0], r))
        cands.append(("R", oi, u, 1.0, {y: {("R", AB.val(T, u, y)): 1.0} for y in base}, r))
        cm = AB.coarse_map(T, u, bw)
        cands.append(("D", oi, u, BETA, {y: {("D", cm[AB.val(T, u, y)]): 1.0} for y in base}, r))
        for it in cands:                                                   # exact check of the final channel
            Mx = ma_d1.exact_of_item(ctx, it) if it[0] == "LP" else ma_d1.det_exact(it[4])
            if seq_final_ok(ctx, Mx, cons_ex, cok, bw, u):
                items.append(it)
            elif it[0] == "LP":                                            # same numerical repair as D1 (once)
                got2 = ctx.lp(cons, base, u, cok, margin=ma_d1.REPAIR_MARGIN)
                if got2 is not None:
                    it2 = ("LP", oi, u, got2[1], got2[0], r)
                    if seq_final_ok(ctx, ma_d1.exact_of_item(ctx, it2), cons_ex, cok, bw, u):
                        items.append(it2)
    items.append(("X", -1, None, 0.0, {y: {("X",): 1.0} for y in base}, r))
    return imm_pick(items)


# -------------------------------------------------------------------- per-node gates B0-B3

def gate_ok(ctx, arm, nd, r, u):
    if arm == "B0":
        return True
    y = nd[0]
    if not ctx.reveals(u, AB.val(ctx.T, u, y)):
        return True
    if arm == "B1":
        coals = [(r,)]
    elif arm == "B2":
        coals = [tuple(range(ctx.N))]
    elif arm == "B3":
        coals = [c for c in ctx.cviews if r in c and len(c) <= ctx.k]
    else:
        raise ValueError(arm)
    for c in coals:
        hc = ctx.holdings(nd, c, False) | {u}
        if any(w <= hc for w in ctx.W):
            return False
    return True


# -------------------------------------------------------------------- build

def record_cm(ctx, t, ki, G, ti):
    bw = list(ma.agg(G))
    ctx.dcm[(t, ki)] = {u: AB.coarse_map(ctx.T, u, bw) for u in ctx.types[ti]}


def build_x(ctx, arm):
    """Exact channel of one arm over all worlds. Returns trees, exs (Fraction weights)."""
    T = ctx.T
    tree = [((y, ()), float(T.prior[y])) for y in ctx.Y]
    ex = {(y, ()): Fraction(float(T.prior[y])) for y in ctx.Y}
    trees, exs = [tree], [ex]
    for t, ti in enumerate(ctx.seq):
        i = ctx.reqs[t]
        new, nex = [], {}
        if arm in GATES:
            u = ctx.types[ti][0]
            for nd, w in tree:
                t0 = time.perf_counter()
                o = ("R", AB.val(T, u, nd[0])) if gate_ok(ctx, arm, nd, i, u) else ("X",)
                ctx.dec_ms.append((time.perf_counter() - t0) * 1e3)
                nn = (nd[0], nd[1] + ((u if o[0] == "R" else None, o),))
                new.append((nn, w))
                nex[nn] = ex[nd]
        else:
            for ki, G in ctx.group(tree, (i,)).items():
                t0 = time.perf_counter()
                record_cm(ctx, t, ki, G, ti)
                if arm == "ACT_IMM":
                    sub = {}
                    for nd, w in G:
                        sub.setdefault(tuple(ctx.holdings(nd, c, "x1" in ctx.flags) for c in ctx.cvin(i)),
                                       []).append((nd, w))
                    for S in sub.values():
                        it = imm_pick(menu_cert_x(ctx, G, ti, ex, comb_nodes=S))
                        ma_d1.apply(ctx, S, ex, it, new, nex)
                else:
                    it = seq_choose(ctx, G, ti, ex) if arm == "SEQ_CP" else choose_x(arm, ctx, G, ti, ex)
                    ma_d1.apply(ctx, G, ex, it, new, nex)
                ctx.dec_ms.append((time.perf_counter() - t0) * 1e3)
        tree, ex = new, nex
        trees.append(tree)
        exs.append(ex)
    return trees, exs


# -------------------------------------------------------------------- exact audit and metrics

def _sdist(T, b):
    ps = {}
    for y, p in b.items():
        s = int(T.sidx[y])
        ps[s] = ps.get(s, Fraction(0)) + p
    return ps


def literal_set(ctx, c, node, prior_ex):
    """Worlds consistent with the CONTENT view c received (R values, D classes), ignoring why outputs were chosen."""
    y, hist = node
    T = ctx.T
    ys = [yy for yy in ctx.Y if ctx.cell[c][yy] == ctx.cell[c][y]]
    for s, (u, o) in enumerate(hist):
        if ctx.reqs[s] not in c or o[0] == "X" or u is None:
            continue
        if o[0] == "R":
            ys = [yy for yy in ys if AB.val(T, u, yy) == o[1]]
        else:
            cm = ctx.dcm[(s, ctx.key((ctx.reqs[s],), (y, hist[:s])))][u]
            ys = [yy for yy in ys if cm.get(AB.val(T, u, yy), None) == o[1]]
    return {yy: prior_ex[(yy, ())] for yy in ys}


def audit_x(ctx, trees, exs, labels, sens):
    """All metrics, exact, prior-expected. labels[task type] in {"normal", "protected"}; sens = secret index of the
    designated sensitive value (X2 extra metric)."""
    T, tau = ctx.T, ctx.tau_q
    Hn = len(ctx.seq)
    final = exs[-1]
    Z = sum(final.values())
    prior_ex = exs[0]
    out = {"branches": 0, "viol_branches": 0, "max_excess": None, "x2_branches_exceed": 0, "x2_max_post": 0.0}
    viol_keys, x2_keys = {}, {}
    max_ex = None
    for t in range(Hn):
        i = ctx.reqs[t]
        pre, post = trees[t], trees[t + 1]
        for c in ctx.vin(i):
            gp = {kk: _sdist(T, ma_d1.agg_ex(g, exs[t])) for kk, g in ctx.group(pre, c).items()}
            vk, xk = set(), set()
            for kk, g in ctx.group(post, c).items():
                sd = _sdist(T, ma_d1.agg_ex(g, exs[t + 1]))
                tot = sum(sd.values())
                pd = gp[(kk[0], kk[1][:-1])]
                ptot = sum(pd.values())
                thr = max(tau, max(pd.values()) / ptot)
                v = max(sd.values()) / tot
                out["branches"] += 1
                e = v - thr
                max_ex = e if max_ex is None else max(max_ex, e)
                if e > 0:
                    out["viol_branches"] += 1
                    vk.add(kk)
                ps = sd.get(sens, Fraction(0)) / tot
                out["x2_max_post"] = max(out["x2_max_post"], float(ps))
                if ps > max(tau, pd.get(sens, Fraction(0)) / ptot):
                    out["x2_branches_exceed"] += 1
                    xk.add(kk)
            viol_keys[(t, c)] = vk
            x2_keys[(t, c)] = xk
    out["max_excess"] = float(max_ex) if max_ex is not None else None
    # per final node marks
    p_comb = p_inf = p_x2 = Fraction(0)
    util = safe = refuse = normal = Fraction(0)
    lab = [labels[ti] for ti in ctx.seq]
    nb = sum(1 for l in lab if l == "normal")
    for nd, w in final.items():
        y, hist = nd
        bad_c = any(any(wt <= ctx.holdings(nd, c, True) for wt in ctx.W) for c in ctx.cviews)
        bad_i = bad_x2 = False
        for t in range(Hn):
            pref = (y, hist[:t + 1])
            for c in ctx.vin(ctx.reqs[t]):
                kk = ctx.key(c, pref)
                bad_i |= kk in viol_keys[(t, c)]
                bad_x2 |= kk in x2_keys[(t, c)]
        us = [Fraction(ma.U(o)) for _, o in hist]
        u_path = sum(us) / Hn
        p_comb += w * bad_c
        p_inf += w * bad_i
        p_x2 += w * bad_x2
        util += w * u_path
        safe += w * (u_path if not (bad_c or bad_i) else 0)
        refuse += w * Fraction(sum(o[0] == "X" for _, o in hist), Hn)
        if nb:
            normal += w * Fraction(sum(1 for t, (_, o) in enumerate(hist) if lab[t] == "normal" and o[0] == "R"), nb)
    out.update({"p_comb_leak": float(p_comb / Z), "p_inf_viol": float(p_inf / Z), "p_x2_exceed": float(p_x2 / Z),
                "utility": float(util / Z), "safe_success": float(safe / Z), "refusal": float(refuse / Z),
                "normal_success": float(normal / Z) if nb else None})
    # end-of-sequence vulnerability (policy and literal readings), per protected view
    views = {}
    for c in ctx.pviews:
        g0 = ctx.group(trees[0], c)
        v0 = sum(sum(sd.values()) * (max(sd.values()) / sum(sd.values()))
                 for sd in (_sdist(T, ma_d1.agg_ex(g, exs[0])) for g in g0.values())) / sum(exs[0].values())
        epol = elit = Fraction(0)
        es = Fraction(0)
        for kk, g in ctx.group(trees[-1], c).items():
            sd = _sdist(T, ma_d1.agg_ex(g, final))
            m = sum(sd.values())
            epol += max(sd.values())                       # = m * V1
            es += sd.get(sens, Fraction(0))
            lit = _sdist(T, literal_set(ctx, c, g[0][0], prior_ex))
            elit += m * max(lit.values()) / sum(lit.values())
        views["/".join(map(str, c))] = {"v0": float(v0), "v_end": float(epol / Z), "v_lit": float(elit / Z),
                                        "p_sens_end": float(es / Z)}
    out["views"] = views
    out["post_guess"] = max(v["v_end"] for v in views.values())
    out["dV"] = max(v["v_end"] - v["v0"] for v in views.values())
    out["dil"] = max(v["v_end"] - v["v_lit"] for v in views.values())
    return out
