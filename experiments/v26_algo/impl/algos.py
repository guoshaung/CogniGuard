"""v26 四个严格配对的方法：KM-v1+IMMEDIATE、KM-v1+OPD、KM-v2+IMMEDIATE、KM-v2+OPD（以及配对所需的单机制组件）。

算法定义、伪代码与正确性论证见同目录 ALGORITHM.md（伪代码行号 L1–L40 在本文件中以 `# [Lnn]` 标注）。

共享框架（四个方法只在两处不同）：
  * KM 版本 km ∈ {v1, v2} 只改变"候选是否可行"的判定（列过滤 / κ 行 / 精确认证）；
  * 选择规则 sel ∈ {IMMEDIATE, OPD} 只改变"在可行集里选哪一个"（OPD 的机会值 φ 用同一 km 的可行性）。
同一实例、同一候选生成（每个选项 u：LP 混合项、确定性 R、确定性 D；外加 X）、同一请求序列、
同一效用口径 U_η（η = β 主配置；η > β 敏感性：D 无有效效用，D 列与 D 项整体移除）、同一平局规则
（价值降序，然后 LP < R < D < X，然后选项序号）。

安全相关的不变式（零容差，精确 Fraction）：
  * 每个候选以它的**最终执行信道**（候选机制 ∘ 运行时回退 ∘ 运行时后过滤）被认证，认证不通过即从可行集删除；
  * X（常量拒绝）是预先认证的回退：对任何 G、任何回退率都可行（ALGORITHM.md 引理 3）；
  * 历史树按最终执行信道更新（下一步的信念 = 真实执行树上的条件分布）；
  * 决策只读请求者信息集 G（fengine key_(r,) 的等价类）；
  * KM-v2 的 LP 用相对 κ 行（κ_eff = max(κ, P_g(Y_A))，A 为规则编译后的最小见证原子集）做内逼近；
    LP 解与确定性项都再用 km2.Model.reconstructed（闭包实现，独立于编译见证）做精确复核。
依赖（只读 import，不修改）：v23 fengine / exact_lp，v24 km2，v25 gen / methods（审计函数）。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True                     # never write __pycache__ into frozen / existing directories

import itertools  # noqa: E402
import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from dataclasses import dataclass, replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v25_edujoint" / "proto"))
import gen  # noqa: E402  (sets sys.path for km2 / fengine / closure_run)
import methods as V25  # noqa: E402  (audits: km1_events, km2_events, p_events)
from km2 import Model, V1, XOUT, km2_key, init_key, lp_max  # noqa: E402
from fengine import ORDER  # noqa: E402

KAPPA_DEV = 1 - F(1, 1000)
KAPPA_SENS = (F(99, 100), 1 - F(1, 10 ** 6))

# formal seed ranges that must never be touched (task statement)
FORMAL = ((620000, 621999), (630000, 630399), (640000, 640499), (660000, 669999))
NEW_DEV = (680000, 680999)


def check_seed(seed):
    for lo, hi in FORMAL:
        if lo <= seed <= hi:
            raise ValueError(f"formal seed {seed} must not be used")
    return seed


class InvariantError(RuntimeError):
    """the inductive safety invariant of a KM-v2 run is broken (should never happen; counted, never swallowed)."""


# ------------------------------------------------------------------------------------------------ configuration
@dataclass(frozen=True)
class Cfg:
    km: str = "v2"                 # "v1" (label metering, fengine comb_ok_out) | "v2" (epistemic support + closure)
    sel: str = "IMMEDIATE"         # "IMMEDIATE" | "OPD"
    mode: str = "joint"            # "joint" | "comb" (K-only) | "prob" (P-only)
    kappa: F = KAPPA_DEV           # KM-v2 inner approximation (relative rows); ignored for v1
    eta: F | None = None           # usefulness threshold; None -> eta = beta (main)
    fail_rate: F = F(0)            # world-independent runtime failure probability rho -> constant refusal
    post_filter: object = None     # optional runtime output map o -> o' applied after sampling (tests)
    naive: bool = False            # TESTS ONLY: certify/value the pre-filter channel but execute the filtered one

    @property
    def name(self):
        if self.mode == "prob":
            return f"P|{self.sel[:3]}"
        tag = {"joint": "J", "comb": "K"}[self.mode]
        return f"{tag}{self.km[1]}|{self.sel[:3]}"


METHODS = {                      # the four strictly paired methods of the task
    "KM1-IMM": Cfg("v1", "IMMEDIATE"), "KM1-OPD": Cfg("v1", "OPD"),
    "KM2-IMM": Cfg("v2", "IMMEDIATE"), "KM2-OPD": Cfg("v2", "OPD"),
}


def components(cfg):
    """same selection rule, same km, same eta/kappa: K-only and P-only components of a joint method."""
    return replace(cfg, mode="comb"), replace(cfg, mode="prob")


# ------------------------------------------------------------------------------------------------ context
class Ctx:
    """instance-level caches: compiled witnesses (rules), memoised epistemic reconstruction, initial cells."""

    def __init__(self, inst):
        self.inst, self.I, self.M = inst, inst.I, inst.M
        I, M = self.I, self.M
        self._rec = {}
        orig = M.reconstructed
        if not getattr(M, "_v26_memo", False):          # memoise on the Model object (runtime only; same values)
            cache = self._rec

            def memo(support, _orig=orig, _c=cache):
                k = frozenset(support)
                if k not in _c:
                    _c[k] = _orig(k)
                return _c[k]
            M.reconstructed = memo
            M._v26_memo = True
        self.rec = M.reconstructed
        # compiled minimal witnesses on directly observable atoms: comp[wi] = [(A, Y_A)]           [L0]
        self.comp = []
        for _, ws in M.wits:
            fam = gen.compile_cyclic(ws, M.rules) if M.rules else [frozenset(ws)]
            sets = []
            for A in fam:
                if A and all(a in M.atoms for a in A):
                    YA = frozenset.intersection(*[M.atoms[a] for a in A])
                    if YA:
                        sets.append((frozenset(A), YA))
            self.comp.append(sets)
        self._init = {}
        self.invariant_breaks = 0

    def rec_compiled(self, supp):
        """witness indices reconstructed on supp via the compiled sets (Prop. 3: supp ⊆ Y_A)."""
        supp = frozenset(supp)
        return {wi for wi, sets in enumerate(self.comp) if any(supp <= YA for _, YA in sets)}

    def init_rec(self, c, ik):
        k = (c, ik)
        if k not in self._init:
            I = self.I
            cell = frozenset(y for y in I.Y if I.prior[y] > 0 and init_key(I, c, y) == ik)
            self._init[k] = self.rec(cell)
        return self._init[k]


def U_eta(I, o, eta):
    if o[0] == "R":
        return F(1)
    if o[0] == "D":
        return I.beta if (eta is None or eta <= I.beta) else F(0)
    return F(0)


def use_D(I, cfg):
    return cfg.eta is None or cfg.eta <= I.beta


# ------------------------------------------------------------------------------------------------ KM-v2 groups
def km2_groups(ctx, nodes, r):
    """[(view c ∋ r, initial key, {y: weight}, pre)] for every comb view containing r and every KM-v2 group inside
    `nodes`; pre = witnesses already reconstructed (initial cell ∪ group support)."""
    I = ctx.I
    out = []
    for c in I.views_comb:
        if r not in c:
            continue
        gr = defaultdict(lambda: defaultdict(F))
        for nd, w in nodes.items():
            if w:
                gr[km2_key(I, c, nd)][nd[0]] += w
        for k in sorted(gr, key=repr):
            wy = dict(gr[k])
            init = ctx.init_rec(c, k[0])
            here = ctx.rec(frozenset(wy))
            out.append((c, k[0], wy, init | here, bool(here - init)))
    return out


def k2_ok(ctx, groups, mech):
    """exact KM-v2 check of a channel (independent of the compiled sets): for every group g and used output o,
    Cl_R(E(supp_g(o))) contains no witness that is not already reconstructed."""             # [L17]
    for c, _, wy, pre, _ in groups:
        supp = defaultdict(set)
        for y in wy:
            for o, p in mech[y].items():
                if p:
                    supp[o].add(y)
        for o, S in supp.items():
            new = ctx.rec(frozenset(S)) - pre
            if new:
                return False, (c, o, sorted(new))
    return True, None


def p_ok(I, cons, mech):
    """exact posterior check of a (possibly randomised) channel for every constraint belief:
    V1(posterior on branch o) <= thr(b) = max(tau, V1(b))."""                                # [L16]
    for _, b in cons:
        thr = I.thr(b)
        joint = defaultdict(lambda: defaultdict(F))
        for y, w in b.items():
            for o, p in mech[y].items():
                if p:
                    joint[o][y] += w * p
        for o, d in joint.items():
            if V1(d, I.sec) > thr:
                return False, o
    return True, None


def k1_ok(I, G, r, mech):
    outs = {o for d in mech.values() for o, p in d.items() if p}
    return all(I.comb_ok_out(G, r, o) for o in outs)


# ------------------------------------------------------------------------------------------------ LP
def build_lp(ctx, G, r, allowed, U, cons, groups, kappa):
    """maximise E_G U s.t. posterior rows (identical to fengine.Inst.lp, same row order) and, if `groups` is not
    None, the relative kappa rows of every (group, compiled witness set, output).  Exact rational simplex."""
    I = ctx.I
    base = I.agg(G)
    xs = sorted(base, key=repr)
    idx = {}
    for y in xs:
        for o in allowed[y]:
            idx[(y, o)] = len(idx)
    n = len(idx)
    z = sum(base.values())
    c = [F(0)] * n
    for (y, o), j in idx.items():
        c[j] = base[y] / z * U(o)
    A_eq, b_eq = [], []
    for y in xs:
        row = [F(0)] * n
        for o in allowed[y]:
            row[idx[(y, o)]] = F(1)
        A_eq.append(row)
        b_eq.append(F(1))
    A_ub, seen = [], set()
    outs = sorted({o for y in xs for o in allowed[y]}, key=repr)
    for _, b in cons:                                                                        # [L10]
        kb = tuple(sorted(b.items(), key=repr))
        if kb in seen:
            continue
        seen.add(kb)
        thr = I.thr(b)
        for o in outs:
            for s in I.S:
                row = [F(0)] * n
                nz = False
                for y, w in b.items():
                    if (y, o) in idx:
                        row[idx[(y, o)]] = w * ((1 if I.sec[y] == s else 0) - thr)
                        nz = True
                if nz:
                    A_ub.append(row)
    n_prob = len(A_ub)
    if groups is not None:                                                                   # [L11]
        rows_seen = set()
        for _, _, wy, pre, broken in groups:
            if broken:
                ctx.invariant_breaks += 1
                raise InvariantError("group already carries a new reconstruction")
            supp = frozenset(wy)
            zg = sum(wy.values())
            for wi, sets in enumerate(ctx.comp):
                if wi in pre:
                    continue
                for _, YA in sets:
                    inter = supp & YA
                    if not inter:
                        continue
                    if supp <= YA:                       # compiled sets disagree with the closure: never expected
                        ctx.invariant_breaks += 1
                        raise InvariantError("compiled witness covers the support but closure does not")
                    k_eff = max(kappa, sum(wy[y] for y in inter) / zg)
                    for o in outs:
                        em = [y for y in wy if (y, o) in idx]
                        if not any(y in YA for y in em):
                            continue                     # row trivially satisfied (all coefficients <= 0)
                        row = [F(0)] * n
                        for y in em:
                            row[idx[(y, o)]] = wy[y] * ((1 if y in YA else 0) - k_eff)
                        key = tuple(row)
                        if key in rows_seen:
                            continue
                        rows_seen.add(key)
                        A_ub.append(row)
    res = lp_max(c, A_ub, [F(0)] * len(A_ub), A_eq, b_eq)
    stats = (n, len(A_ub), n_prob)
    if res is None:
        return None, stats
    v, x = res
    mech = {y: {o: x[idx[(y, o)]] for o in allowed[y] if x[idx[(y, o)]] != 0} for y in xs}
    return (v, mech), stats


# ------------------------------------------------------------------------------------------------ final channel
def final_channel(mech, cfg):
    """candidate mechanism ∘ runtime fallback (world-independent rate rho -> X) ∘ runtime post-filter."""  # [L14]
    rho = cfg.fail_rate
    out = {}
    for y, d in mech.items():
        nd = defaultdict(F)
        for o, p in d.items():
            if p:
                o2 = cfg.post_filter(y, o) if cfg.post_filter else o
                nd[o2] += (1 - rho) * p
        if rho:
            nd[XOUT] += rho
        out[y] = {o: p for o, p in nd.items() if p}
    return out


def value(I, G, mech, U):
    base = I.agg(G)
    z = sum(base.values())
    return sum((base[y] / z * p * U(o) for y in base for o, p in mech[y].items()), F(0))


# ------------------------------------------------------------------------------------------------ menu
class Stats:
    def __init__(self):
        self.n_lp = 0
        self.lp_max_cols = 0
        self.lp_max_rows = 0
        self.lp_infeasible = 0
        self.cert_fail = defaultdict(int)       # (kind, reason) -> count of candidates removed by exact certification
        self.only_X_infosets = 0
        self.only_X_mass = F(0)
        self.dec_ms = []


def menu(ctx, G, ti, cfg, st=None):
    """certified candidate set at information set G for type ti.  Items are
    (kind, option index, unit, value, valuation channel, requester, executed channel)."""
    I = ctx.I
    r, opts = I.types[ti]
    base = I.agg(G)
    U = lambda o: U_eta(I, o, cfg.eta)                                              # noqa: E731
    useP = cfg.mode in ("joint", "prob")
    useK = cfg.mode in ("joint", "comb")
    v2 = useK and cfg.km == "v2"
    cons = I.cons(G, r) if useP else []                                                     # [L4]
    groups = km2_groups(ctx, G, r) if v2 else None                                          # [L5]
    if groups is not None and any(g[4] for g in groups):
        ctx.invariant_breaks += 1
        raise InvariantError("information set reached with an existing new KM-v2 reconstruction")
    dD = use_D(I, cfg)
    raw = []
    for oi, u in enumerate(opts):                                                           # [L6]
        Rm = {y: ("R", u, I.val[u][y]) for y in base}
        Dm = {y: ("D", u, I.cls[u][y]) for y in base}
        if v2:                                                                              # [L7-v2]
            allowed = {y: [Rm[y]] + ([Dm[y]] if dD else []) + [XOUT] for y in base}
            okR, okD_all = None, None
        else:                                                                               # [L7-v1]
            okR = (not useK) or all(I.comb_ok_out(G, r, o) for o in set(Rm.values()))
            okD = {o: (not useK) or I.comb_ok_out(G, r, o) for o in set(Dm.values())}
            okD_all = all(okD.values())
            allowed = {y: ([Rm[y]] if okR else []) + ([Dm[y]] if (dD and okD[Dm[y]]) else []) + [XOUT]
                       for y in base}
        got, stats = build_lp(ctx, G, r, allowed, U, cons, groups, cfg.kappa)              # [L8-L11]
        if st is not None:
            st.n_lp += 1
            st.lp_max_cols = max(st.lp_max_cols, stats[0])
            st.lp_max_rows = max(st.lp_max_rows, stats[1])
            st.lp_infeasible += got is None
        if got is not None:
            raw.append(("LP", oi, u, got[1]))
        Rmech = {y: {Rm[y]: F(1)} for y in base}
        Dmech = {y: {Dm[y]: F(1)} for y in base}
        if v2 or okR:                                                                       # [L12]
            raw.append(("R", oi, u, Rmech))
        if dD and (v2 or okD_all):
            raw.append(("D", oi, u, Dmech))
    raw.append(("X", -1, None, {y: {XOUT: F(1)} for y in base}))                            # [L13]
    items = []
    for kind, oi, u, mech in raw:
        ex = final_channel(mech, cfg)                                                       # [L14]
        cert = mech if cfg.naive else ex             # naive (tests only): certify the pre-filter channel
        ok, why = True, None
        if useP:
            ok, why = p_ok(I, cons, cert)                                                   # [L16]
            why = ("P", why)
        if ok and useK:
            if v2:
                ok, why = k2_ok(ctx, groups, cert)                                          # [L17-v2]
                why = ("K2", why)
            else:
                ok = k1_ok(I, G, r, cert)                                                   # [L17-v1]
                why = ("K1", None)
        if not ok:
            if kind == "X":
                raise InvariantError(f"constant refusal failed certification: {why}")
            # expected removals: deterministic R/D failing the posterior check (any km) or the KM-v2 check (v2).
            # unexpected (counted, must be 0 with rho = 0 and no post-filter): an LP item failing anything, or a
            # v1 deterministic item failing the label check after column filtering.
            if st is not None and (kind == "LP" or why[0] == "K1"):
                st.cert_fail[(kind, why[0])] += 1
            continue
        items.append((kind, oi, u, value(I, G, cert, U), cert, r, ex))                     # [L18]
    if st is not None and all(it[0] == "X" or it[3] == 0 for it in items):
        st.only_X_infosets += 1
        st.only_X_mass += sum(G.values())
    return items


# ------------------------------------------------------------------------------------------------ OPD opportunity value
def best_single(ctx, nodes, tj, cfg):
    """phi building block: best deterministic option value for type tj on state `nodes`, using the SAME km
    feasibility as the method (v1: label metering; v2: exact epistemic support check)."""     # [L23]
    I = ctx.I
    r, opts = I.types[tj]
    base = I.agg(nodes)
    useP = cfg.mode in ("joint", "prob")
    useK = cfg.mode in ("joint", "comb")
    v2 = useK and cfg.km == "v2"
    cons = I.cons(nodes, r) if useP else []
    groups = km2_groups(ctx, nodes, r) if v2 else None
    dD = use_D(I, cfg)
    best = F(0)
    for u in opts:
        Rm = {y: ("R", u, I.val[u][y]) for y in base}
        Dm = {y: ("D", u, I.cls[u][y]) for y in base}
        if v2:
            okR = k2_ok(ctx, groups, {y: {Rm[y]: F(1)} for y in base})[0]
            okD = dD and k2_ok(ctx, groups, {y: {Dm[y]: F(1)} for y in base})[0]
        else:
            okR = (not useK) or all(I.comb_ok_out(nodes, r, o) for o in set(Rm.values()))
            okD = dD and ((not useK) or all(I.comb_ok_out(nodes, r, o) for o in set(Dm.values())))
        if okR and I.det_ok(cons, Rm):
            best = max(best, F(1))
        elif okD and I.det_ok(cons, Dm):
            best = max(best, U_eta(I, ("D",), cfg.eta))
    return best


def phi(ctx, nodes, cfg):
    I = ctx.I
    return sum((p * best_single(ctx, nodes, tj, cfg) for tj, p in enumerate(I.q)), F(0))     # [L22]


def opd_value(ctx, G, item, cfg):
    I = ctx.I
    tot = item[3]
    for p, _, nn in I.extend(G, item):                                                       # [L21]
        tot += p * phi(ctx, nn, cfg)
    return tot


def choose(ctx, G, ti, cfg, st=None):
    items = menu(ctx, G, ti, cfg, st)
    okey = lambda it: (ORDER[it[0]], it[1])                                                 # noqa: E731  [L19]
    if cfg.sel == "IMMEDIATE":
        return min(items, key=lambda it: (-it[3], okey(it)))                                # [L20-IMM]
    vals = {id(it): opd_value(ctx, G, it, cfg) for it in items}                             # [L20-OPD]
    return min(items, key=lambda it: (-vals[id(it)], okey(it)))


# ------------------------------------------------------------------------------------------------ execution tree
def build(ctx, seq, cfg):
    """history tree on the TRUE executed channels; one decision per (step, requester information set)."""
    I = ctx.I
    tree = {(y, ()): I.prior[y] for y in I.Y}                                               # [L1]
    trees, decs, st = [tree], [], Stats()
    for t, ti in enumerate(seq):                                                            # [L2]
        r = I.types[ti][0]
        new = defaultdict(F)
        dec = {}
        for kG, G in sorted(I.group(tree, (r,)).items(), key=lambda kv: repr(kv[0])):       # [L3]
            t0 = time.perf_counter()
            it = choose(ctx, G, ti, cfg, st)
            st.dec_ms.append((time.perf_counter() - t0) * 1000)
            dec[kG] = (it[0], it[1], it[2])
            for (y, hist), w in G.items():                                                  # [L24]
                for o, p in it[6][y].items():
                    if p:
                        new[(y, hist + ((r, o),))] += w * p
        tree = dict(new)
        assert sum(tree.values()) == 1, "mass not conserved"
        trees.append(tree)
        decs.append(dec)
    return trees, decs, st


# ------------------------------------------------------------------------------------------------ runtime sampler
class Runtime:
    """sampling runtime for ONE world: the policy table is computed before sampling (on the true execution tree);
    at run time the controller reads only the requester's observation key, samples from the pre-certified final
    channel, and the ledger belief is the exact conditional of the execution tree (never a pre-veto channel)."""

    def __init__(self, ctx, seq, cfg):
        self.ctx, self.seq, self.cfg = ctx, seq, cfg
        I = ctx.I
        self.trees, _, _ = build(ctx, seq, cfg)
        self.table = {}
        for t, ti in enumerate(seq):
            r = I.types[ti][0]
            for kG, G in I.group(self.trees[t], (r,)).items():
                it = choose(ctx, G, ti, cfg)
                self.table[(t, kG)] = it[6]

    def run(self, y, rng):
        I = self.ctx.I
        hist = ()
        for t, ti in enumerate(self.seq):
            r = I.types[ti][0]
            kG = I.key((r,), (y, hist))
            d = self.table[(t, kG)][y]
            x, acc = F(rng.random()), F(0)
            outs = sorted(d, key=repr)
            o = outs[-1]
            for oo in outs:
                acc += d[oo]
                if x < acc:
                    o = oo
                    break
            hist = hist + ((r, o),)
        return hist

    def ledger(self, r, y, hist):
        """requester r's exact belief over worlds after `hist` (conditional of the execution tree)."""
        I = self.ctx.I
        tree = self.trees[len(hist)]
        k = I.key((r,), (y, hist))
        g = {nd: w for nd, w in tree.items() if I.key((r,), nd) == k}
        b = I.agg(g)
        z = sum(b.values())
        return {yy: w / z for yy, w in b.items()}


# ------------------------------------------------------------------------------------------------ audits & metrics
def out_rates(trees):
    return V25.out_rates(trees)


def eff_rates(I, trees, cfg):
    """per-step probability that the executed output is EFFECTIVE (U_eta(o) >= eta; eta = beta -> R or D)."""
    eta = I.beta if cfg.eta is None else cfg.eta
    out = []
    for tr in trees[1:]:
        e = F(0)
        for (_, hist), w in tr.items():
            o = hist[-1][1]
            e += w * (o[0] != "X" and U_eta(I, o, cfg.eta) >= eta)
        out.append(e)
    return out


def utility(I, trees, cfg):
    tot = F(0)
    for tr in trees[1:]:
        for (_, hist), w in tr.items():
            tot += w * U_eta(I, hist[-1][1], cfg.eta)
    return tot


def probe_v2(ctx, tree, seq, eta=None):
    """future-service yardstick common to all methods: every requested type asked once more on the final tree,
    valued by the KM-v2 joint deterministic menu (best_single, v2) on each requester's information set."""
    I = ctx.I
    cfg = Cfg("v2", "IMMEDIATE", "joint", eta=eta)
    tot = F(0)
    for ti in seq:
        r = I.types[ti][0]
        for G in I.group(tree, (r,)).values():
            tot += sum(G.values()) * best_single(ctx, G, ti, cfg)
    return tot / len(seq)


def audit(ctx, trees, seq):
    """independent audits (v25 methods / v24 km2 code paths, not the synthesis code):
    KM-v1 label audit, KM-v2 epistemic audit (closure, initial-cell exclusion), stepwise posterior audit."""
    inst, I = ctx.inst, ctx.I
    final = trees[-1]
    vc, vp = I.views_comb, I.views_prob
    k1, n1 = V25.km1_events(inst, final, vc)
    k2, n2, causes = V25.km2_events(inst, final, vc)
    pv, pe, pn = V25.p_events(I, trees, seq, vp)
    mass = lambda ns: sum((final[n] for n in ns), F(0))                                     # noqa: E731
    return {"km1_mass": mass(n1), "km2_mass": mass(n2), "blind_mass": mass(n2 - n1), "km2_causes": causes,
            "p_viol": pv, "p_mass": mass(pn), "km1_events": k1, "km2_events": k2, "p_events": pe}


def run(inst, cfg, ctx=None, probe=True):
    ctx = ctx or Ctx(inst)
    I = ctx.I
    t0 = time.perf_counter()
    trees, decs, st = build(ctx, inst.seq, cfg)
    t_build = time.perf_counter() - t0
    a = audit(ctx, trees, inst.seq)
    eff = eff_rates(I, trees, cfg)
    res = {"cfg": cfg.name, "U": utility(I, trees, cfg), "H": len(inst.seq), "rates": out_rates(trees),
           "eff": eff, "eff_later": (sum(eff[1:], F(0)) / (len(eff) - 1)) if len(eff) > 1 else None,
           **a, "t_build_s": t_build, "n_lp": st.n_lp, "lp_max_cols": st.lp_max_cols,
           "lp_max_rows": st.lp_max_rows, "lp_infeasible": st.lp_infeasible,
           "cert_fail": {f"{k[0]}:{k[1]}": v for k, v in st.cert_fail.items()},
           "only_X_infosets": st.only_X_infosets, "only_X_mass": st.only_X_mass,
           "dec_ms_max": max(st.dec_ms) if st.dec_ms else 0.0,
           "dec_ms_mean": sum(st.dec_ms) / len(st.dec_ms) if st.dec_ms else 0.0,
           "n_infosets": len(st.dec_ms), "nodes": len(trees[-1]),
           "non_I_measurable": 0,                      # by construction: one decision per (t, key); kept for audit
           "invariant_breaks": ctx.invariant_breaks, "final_tree": trees[-1]}
    if probe:
        t1 = time.perf_counter()
        res["probe_v2"] = probe_v2(ctx, trees[-1], inst.seq, cfg.eta)
        res["t_probe_s"] = time.perf_counter() - t1
    return res


def contract(res, cfg):
    """zero-tolerance contract of a run: the semantics the method CLAIMS to enforce."""
    ok = res["invariant_breaks"] == 0 and not res["cert_fail"]
    if cfg.mode in ("joint", "prob"):
        ok = ok and res["p_viol"] == 0
    if cfg.mode in ("joint", "comb"):
        ok = ok and (res["km2_mass"] == 0 if cfg.km == "v2" else res["km1_mass"] == 0)
    return ok


# ------------------------------------------------------------------------------------------------ S4 / S5 (paired)
def s4_s5(runs, sel_tag):
    """strictly paired per selection rule: J_v vs its own components K_v-only and P-only (same sel, eta, kappa).
    Audit semantics sigma in {v1, v2}.  S4 needs premise K-component safe under sigma AND P-only safe."""
    out = {}
    P = runs[f"P|{sel_tag}"]
    for v in ("1", "2"):
        J, K = runs[f"J{v}|{sel_tag}"], runs[f"K{v}|{sel_tag}"]
        for sig, mk, ek in (("v1", "km1_mass", "km1_events"), ("v2", "km2_mass", "km2_events")):
            prem = K[mk] == 0 and P["p_viol"] == 0
            fail = J[mk] > 0 or J["p_viol"] > 0
            newK = {e: w for e, w in J[ek].items() if e not in K[ek] and e not in P[ek]}
            newP = {e: w for e, w in J["p_events"].items() if e not in K["p_events"] and e not in P["p_events"]}
            out[(f"KM{v}-{sel_tag}", sig)] = {
                "premise": prem, "S4": (prem and fail) if prem else None,
                "S4_side": ("K" if J[mk] > 0 else "") + ("P" if J["p_viol"] > 0 else ""),
                "S5": bool(newK or newP), "S5_K_mass": sum(newK.values(), F(0)),
                "S5_P_mass": sum(newP.values(), F(0))}
    return out


# ------------------------------------------------------------------------------------------------ instances
def v25_instance(spec):
    kind, arg = spec
    if kind == "L1":
        return gen.layer1(arg)
    if kind == "L2":
        return gen.layer2(*arg)
    if kind == "CTRL":
        return gen.control(arg)
    return gen.layer3()[arg]


def new_dev_instance(seed):
    """680000-680099: layer-1 distribution instance; 680100-680199: layer-2 template (seed - 680100) mod 8.
    Fixed before any result was seen (DEV_REPORT.md §1)."""
    check_seed(seed)
    assert NEW_DEV[0] <= seed <= NEW_DEV[1]
    lo, hi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = NEW_DEV            # runtime only: v25 generator asserts its own dev block
    try:
        if seed < 680100:
            return gen.layer1(seed)
        tpl = list(gen.L2)[(seed - 680100) % len(gen.L2)]
        return gen.layer2(tpl, seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = lo, hi


def wrap(name, I, seq, M=None, **meta):
    return gen.Instance(name, I, M or Model(I), list(seq), {"name": name, **meta})


def composition_instance(seed):
    """v24 composition_check instances (dev block 911000-913999): family = seed mod 3, random.Random(seed)."""
    import random
    sys.path.insert(0, str(EXP / "v24_lock_prereg" / "composition_check"))
    import composition_check as CC  # noqa: E402  (read-only import; defines r3like / FAMS)
    got = CC.FAMS[seed % 3](random.Random(seed))
    I, seq = got
    return wrap(f"COMP/{seed}", I, seq, seed=seed, family=CC.FAM_NAME[seed % 3], metering=I.metering)


COMP8 = (911488, 911709, 912114, 912216, 913312, 913362, 913743, 913842)
