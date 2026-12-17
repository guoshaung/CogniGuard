"""v27 加速版：浮点 LP 求解（scipy HiGHS）+ 精确有理数复核。

与 v26 `experiments/v26_algo/impl/algos.py`（只读 import，不修改）的关系：
  * 同一候选生成、同一 LP 行（逐行复制 v26 build_lp 的行构造，含相对 κ 行与后验行）、同一效用、同一平局规则、
    同一选择规则（IMMEDIATE / OPD 的 φ 直接调用 v26 函数）、同一最终执行信道（v26 final_channel）、
    同一精确认证（v26 p_ok / k2_ok / k1_ok，Fraction，零容差）、同一执行树更新。
  * 唯一不同：每个选项 LP 的求解路径。v26 用精确有理单纯形（Bland）；这里先用 HiGHS 浮点求解，再把解变成精确
    有理信道并精确复核，失败时按固定顺序修复：

      L0  浮点求解（行按最大系数归一化；HiGHS 对偶单纯形）→ 有理化：
          R0a 活跃面投影：在浮点支撑上，用"行和 = 1"与浮点紧约束行组成的线性系统做精确 Fraction 消元，
              得到精确顶点（支撑 ⊆ 浮点支撑）；若该点非负、行和精确为 1、且精确满足全部 LP 行，则采用；
          R0b 否则逐世界有理近似：截掉 < tol 的项、limit_denominator、余量并入该行最大项（行和精确为 1、
              非负、支撑不扩大）；
          → 精确认证最终执行信道（v26 L15–L17）。
      L1  修复 (1)：
          L1a 收紧：非 X 输出的后验阈值 thr → thr − δ、κ 行 κ_eff → κ_eff − δ（X 行不变，全 X 仍可行），
              先只收紧 κ 行、再全部收紧（δ ∈ margins），重解并重复 L0 的有理化与认证（可行性仍按原始行精确核对）；
              L1 的结果只在其精确价值 ≥ 浮点最优值 − gap 时采用（选择门槛，不是安全容差），否则进入 L2；
          L1b 凸组合：与已精确认证的可行点（确定性 R/D 项、常量拒绝 X）按 λ ∈ mix 混合后精确认证
              （可行集凸，ALGORITHM 引理 2）。
      L2  修复 (2)：退回 v26 精确有理单纯形（同一 build_lp，同一顶点），精确认证。
      L3  修复 (3)：丢弃该选项的 LP 项，只用已精确认证的确定性项与常量拒绝 X（预先认证的安全回退）。

安全只依赖精确认证（每个进入可行集的候选都以最终执行信道通过 v26 p_ok / k2_ok），不依赖浮点求解器。
没有增加任何容差：tol 只用于"从浮点解中选支撑与活跃行"（猜测），所有判定都在 Fraction 下零容差完成。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy.optimize import linprog  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v26_algo" / "impl"))
import algos as A  # noqa: E402  (v26, read-only)
import exact_bland as EB  # noqa: E402  (same Bland pivots as v23 exact_lp, integer arithmetic)
from km2 import XOUT  # noqa: E402
from fengine import ORDER  # noqa: E402

LEVELS = ("L0a", "L0b", "L1a", "L1b", "L2", "L3")


@dataclass(frozen=True)
class FastCfg:
    tol_supp: float = 1e-9          # float entries <= tol are not in the guessed support (support can only shrink)
    tol_tight: float = 1e-9         # normalised slack <= tol -> row guessed active
    max_den: int = 10 ** 6          # limit_denominator for R0b / free variables
    margins: tuple = ((1e-7, "kappa"), (1e-7, "all"), (1e-4, "all"))   # L1a tightened re-solves (δ, rows)
    gap: float = 1e-6               # L1 result accepted only if its exact value >= float optimum − gap (choice gate,
                                    # not a safety tolerance); otherwise continue to L2 (exact simplex)
    mix: tuple = (F(1, 10 ** 6), F(1, 10 ** 3), F(1, 10), F(1, 2))   # L1b mixing weights (ascending)
    use_l1: bool = True
    exact_fallback: bool = True     # L2 (False only in experiments measuring L3 cost)
    perturb: object = None          # TESTS ONLY: f(x_float, info) -> x_float' (numerical noise injection)
    method: str = "highs-ds"
    tie: str = "bland"              # "bland": every accepted LP item is the v26 exact (Bland) vertex — either the
                                    #   HiGHS vertex proven (exactly) to be the UNIQUE optimum, or the exact Bland
                                    #   replica's vertex; L1 is skipped (its points are not optimal vertices).
                                    # "none": accept the certified HiGHS vertex as is (pure float path; L1 active).
    tol_dual: float = 1e-9          # |HiGHS marginal| > tol -> dual variable guessed non-zero (guess only)
    exact_impl: str = "replica"     # L2 / tie: "replica" (exact_bland, same pivots as v26) | "v26" (algos.build_lp)


FAST = FastCfg()
AUDIT_UNIQUE = None                 # tests only: list -> every unique-optimum shortcut is compared with Bland


# ------------------------------------------------------------------------------------------------ statistics
class FStats(A.Stats):
    def __init__(self):
        super().__init__()
        self.float_status = defaultdict(int)     # HiGHS status of the first (L0) solve: 0 ok, 2 infeasible, other
        self.float_infeasible = 0                # L0 float solve says infeasible
        self.exact_infeasible = 0                # L2 exact simplex confirms infeasible
        self.numeric = defaultdict(int)          # 'status' (non-optimal non-infeasible), 'R0a_fail', 'R0b_fail'
        self.recheck_fail = defaultdict(int)     # L0 candidate failed exact certification: reason P/K2/K1
        self.level = defaultdict(int)            # level at which the LP item was finally accepted (or L3)
        self.l1_tries = 0
        self.l1_gate_reject = 0
        self.tie = defaultdict(int)              # tie rule: unique-optimum proofs vs Bland replica calls
        self.t = defaultdict(float)              # seconds: float, recon, cert, exact
        self.perturbed = 0


def _cert(ctx, I, G, r, cons, groups, mech, cfg, useP, useK, v2):
    """v26 L14-L17 on the final executed channel; returns (ok, reason, executed, certified)."""
    ex = A.final_channel(mech, cfg)
    cert = mech if cfg.naive else ex
    if useP:
        ok, _ = A.p_ok(I, cons, cert)
        if not ok:
            return False, "P", ex, cert
    if useK:
        if v2:
            ok, _ = A.k2_ok(ctx, groups, cert)
            if not ok:
                return False, "K2", ex, cert
        elif not A.k1_ok(I, G, r, cert):
            return False, "K1", ex, cert
    return True, None, ex, cert


# ------------------------------------------------------------------------------------------------ LP rows
def lp_rows(ctx, G, r, allowed, U, cons, groups, kappa):
    """exact rows of the v26 LP (copied row construction of algos.build_lp; same order, same de-duplication).
    Returns xs, idx, c, A_eq, A_ub (Fraction), xrow (bool per ub row: row belongs to output X), wrow (per ub row the
    branch-mass weights {j: w(y)}; row + δ·wrow ≤ 0 is the row with threshold thr − δ, resp. κ_eff − δ)."""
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
    A_eq = []
    for y in xs:
        A_eq.append({idx[(y, o)]: F(1) for o in allowed[y]})
    A_ub, xrow, wrow, seen = [], [], [], set()
    outs = sorted({o for y in xs for o in allowed[y]}, key=repr)
    for _, b in cons:                                                                        # [L10]
        kb = tuple(sorted(b.items(), key=repr))
        if kb in seen:
            continue
        seen.add(kb)
        thr = I.thr(b)
        for o in outs:
            for s in I.S:
                row, wr = {}, {}
                for y, w in b.items():
                    if (y, o) in idx:
                        row[idx[(y, o)]] = w * ((1 if I.sec[y] == s else 0) - thr)
                        wr[idx[(y, o)]] = w
                if row:
                    A_ub.append(row)
                    xrow.append(o == XOUT)
                    wrow.append((wr, "post"))
    if groups is not None:                                                                   # [L11]
        rows_seen = set()
        for _, _, wy, pre, broken in groups:
            if broken:
                ctx.invariant_breaks += 1
                raise A.InvariantError("group already carries a new reconstruction")
            supp = frozenset(wy)
            zg = sum(wy.values())
            for wi, sets in enumerate(ctx.comp):
                if wi in pre:
                    continue
                for _, YA in sets:
                    inter = supp & YA
                    if not inter:
                        continue
                    if supp <= YA:
                        ctx.invariant_breaks += 1
                        raise A.InvariantError("compiled witness covers the support but closure does not")
                    k_eff = max(kappa, sum(wy[y] for y in inter) / zg)
                    for o in outs:
                        em = [y for y in wy if (y, o) in idx]
                        if not any(y in YA for y in em):
                            continue
                        row, wr = {}, {}
                        for y in em:
                            row[idx[(y, o)]] = wy[y] * ((1 if y in YA else 0) - k_eff)
                            wr[idx[(y, o)]] = wy[y]
                        key = tuple(sorted(row.items()))
                        if key in rows_seen:
                            continue
                        rows_seen.add(key)
                        A_ub.append(row)
                        xrow.append(o == XOUT)
                        wrow.append((wr, "kappa"))
    return xs, idx, c, A_eq, A_ub, xrow, wrow


def _rowscale(row):
    m = max((abs(v) for v in row.values()), default=F(0))
    return m if m else F(1)


def tightened(A_ub, xrow, wrow, margin, scope="all"):
    """L1a rows: non-X rows with threshold thr − δ (posterior) / κ_eff − δ (κ rows); X rows unchanged (the constant
    refusal may sit exactly at the relative threshold).  Feasible at x = all-X, so never infeasible by construction."""
    if not margin:
        return A_ub
    d = F(margin).limit_denominator(10 ** 12)
    out = []
    for row, xr, (wr, kind) in zip(A_ub, xrow, wrow):
        if xr or (scope == "kappa" and kind != "kappa"):
            out.append(row)
        else:
            out.append({j: v + d * wr.get(j, F(0)) for j, v in row.items()})
    return out


def float_solve(n, c, A_eq, A_ub, scales, xrow, margin, method):
    cf = -np.array([float(v) for v in c])
    Aeq = np.zeros((len(A_eq), n))
    for i, row in enumerate(A_eq):
        for j, v in row.items():
            Aeq[i, j] = float(v)
    beq = np.ones(len(A_eq))
    if A_ub:
        Aub = np.zeros((len(A_ub), n))
        for i, row in enumerate(A_ub):
            s = scales[i]
            for j, v in row.items():
                Aub[i, j] = float(v / s)
        bub = np.zeros(len(A_ub))
    else:
        Aub, bub = None, None
    res = linprog(cf, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=(0, None), method=method)
    return res


# ------------------------------------------------------------------------------------------------ rationalisation
def _dot(row, x):
    return sum((v * x[j] for j, v in row.items() if x[j]), F(0))


def exact_feasible(x, A_eq, A_ub):
    """x >= 0, every row sum exactly 1, every LP inequality exactly <= 0 (zero tolerance)."""
    if any(v < 0 for v in x):
        return False
    if any(_dot(row, x) != 1 for row in A_eq):
        return False
    return all(_dot(row, x) <= 0 for row in A_ub)


def eliminate(eqs, target):
    """exact incremental Gauss-Jordan on sparse rows [(row dict, rhs)]; stops at rank `target`.  Dependent rows
    (and rows inconsistent with earlier ones) are skipped.  Returns [(pivot var, reduced row, rhs)]."""
    piv = []                                         # (pivot var, row dict normalised so row[pv] = 1, rhs)
    for row, rhs in eqs:
        if len(piv) == target:
            break
        row = dict(row)
        for pv, prow, prhs in piv:
            a = row.get(pv)
            if a:
                for j, v in prow.items():
                    nv = row.get(j, F(0)) - a * v
                    if nv:
                        row[j] = nv
                    else:
                        row.pop(j, None)
                rhs = rhs - a * prhs
        if not row:
            continue                                 # dependent (or falsely guessed active and inconsistent): skip
        pv = max(row, key=lambda j: abs(float(row[j])))
        a = row[pv]
        row = {j: v / a for j, v in row.items()}
        rhs = rhs / a
        # keep the pivot system in reduced form w.r.t. the new pivot
        new = []
        for qv, qrow, qrhs in piv:
            b = qrow.get(pv)
            if b:
                qrow = dict(qrow)
                for j, v in row.items():
                    nv = qrow.get(j, F(0)) - b * v
                    if nv:
                        qrow[j] = nv
                    else:
                        qrow.pop(j, None)
                qrhs = qrhs - b * rhs
            new.append((qv, qrow, qrhs))
        piv = new + [(pv, row, rhs)]
    return piv


def recon_active(xf, res, n, A_eq, A_ub, scales, xrow, margin, fc):
    """R0a: exact solve of {row sums = 1, guessed-active rows at their (tightened) bound} on the float support."""
    supp = [j for j in range(n) if xf[j] > fc.tol_supp]
    sset = set(supp)
    eqs = []                                         # (sparse row on support, rhs)
    for row in A_eq:
        eqs.append(({j: v for j, v in row.items() if j in sset and v}, F(1)))
    if A_ub:
        slack = np.asarray(res.slack)
        marg = np.abs(np.asarray(res.ineqlin.marginals))
        act = [i for i in range(len(A_ub)) if slack[i] <= fc.tol_tight]
        act.sort(key=lambda i: -marg[i])
        for i in act:
            rhs = F(0)
            eqs.append(({j: v for j, v in A_ub[i].items() if j in sset and v}, rhs))
    piv = eliminate(eqs, len(supp))
    x = [F(0)] * n
    pivset = {pv for pv, _, _ in piv}
    for j in supp:                                   # free variables (rank-deficient face): rationalised float
        if j not in pivset:
            x[j] = F(float(xf[j])).limit_denominator(fc.max_den)
    for pv, prow, prhs in piv:                       # reduced form: x_pv = rhs - sum_{free} a_j x_j
        x[pv] = prhs - sum((v * x[j] for j, v in prow.items() if j != pv), F(0))
    return x


def exact_lp_v26(ctx, G, r, allowed, U, cons, groups, kappa, impl):
    """the v26 exact LP (same rows, same order, same Bland pivots).  impl = 'replica' swaps only the arithmetic
    (exact_bland.lp_max, vertex-identical; runtime swap of the solver name inside the imported v26 module)."""
    if impl == "v26":
        return A.build_lp(ctx, G, r, allowed, U, cons, groups, kappa)
    old = A.lp_max
    A.lp_max = EB.lp_max
    try:
        return A.build_lp(ctx, G, r, allowed, U, cons, groups, kappa)
    finally:
        A.lp_max = old


def unique_opt(x, res, n, c, A_eq, A_ub, scales, fc):
    """exact proof that x is the UNIQUE optimum of max c.x s.t. A_eq x = 1, A_ub x <= 0, x >= 0.
    (1) dual y (eq rows free, ub rows >= 0) solved exactly from c_j = (A^T y)_j on supp(x), with unknowns restricted
        to the eq rows and the exactly-tight ub rows whose HiGHS marginal is non-zero (guess); free unknowns take the
        rationalised HiGHS duals;  (2) exact checks y_ub >= 0, A^T y >= c everywhere, equality on supp(x) -> x optimal;
    (3) uniqueness: every optimum x' satisfies x'_j = 0 where (A^T y - c)_j > 0 and A_i x' = 0 where y_i > 0; if that
        system restricted to the remaining columns has full column rank, x is the only optimum.
    Returns (optimal, unique)."""
    if any(v < 0 for v in x):
        return False, False
    supp = [j for j in range(n) if x[j]]
    mu = np.asarray(res.ineqlin.marginals) if A_ub else np.zeros(0)
    me = np.asarray(res.eqlin.marginals)
    unk = [("e", k) for k in range(len(A_eq))]
    unk += [("u", i) for i in range(len(A_ub)) if abs(mu[i]) > fc.tol_dual and _dot(A_ub[i], x) == 0]
    col = defaultdict(dict)
    for u in unk:
        row = A_eq[u[1]] if u[0] == "e" else A_ub[u[1]]
        for j, v in row.items():
            if v:
                col[j][u] = v
    eqs = [(dict(col[j]), c[j]) for j in supp]
    piv = eliminate(eqs, len(unk))
    pivset = {pv for pv, _, _ in piv}
    y = {}
    for u in unk:
        if u not in pivset:
            g = -float(me[u[1]]) if u[0] == "e" else -float(mu[u[1]]) / float(scales[u[1]])
            y[u] = F(g).limit_denominator(fc.max_den)
    for pv, prow, prhs in piv:
        y[pv] = prhs - sum((v * y[q] for q, v in prow.items() if q != pv), F(0))
    if any(y[u] < 0 for u in unk if u[0] == "u"):
        return False, False
    aty = [F(0)] * n
    for u, yu in y.items():
        if yu:
            row = A_eq[u[1]] if u[0] == "e" else A_ub[u[1]]
            for j, v in row.items():
                aty[j] += yu * v
    rc = [aty[j] - c[j] for j in range(n)]
    if any(v < 0 for v in rc) or any(rc[j] != 0 for j in supp):
        return False, False
    free = [j for j in range(n) if rc[j] == 0]
    fset = set(free)
    rows = [({j: v for j, v in row.items() if j in fset and v}, F(0)) for row in A_eq]
    rows += [({j: v for j, v in A_ub[u[1]].items() if j in fset and v}, F(0)) for u in unk
             if u[0] == "u" and y[u] > 0]
    rank = len(eliminate(rows, len(free)))
    return True, rank == len(free)


def recon_round(xf, xs, idx, allowed, fc):
    """R0b: per world, truncate, rationalise, put the residual on the row's largest entry (row sum exactly 1,
    non-negative, support inside the float support)."""
    x = [F(0)] * len(xf)
    for y in xs:
        js = [idx[(y, o)] for o in allowed[y]]
        keep = [j for j in js if xf[j] > fc.tol_supp]
        if not keep:
            return None
        for j in keep:
            x[j] = F(float(xf[j])).limit_denominator(fc.max_den)
        big = max(keep, key=lambda j: x[j])
        x[big] += 1 - sum(x[j] for j in keep)
        if x[big] < 0:
            return None
    return x


def to_mech(x, xs, idx, allowed):
    return {y: {o: x[idx[(y, o)]] for o in allowed[y] if x[idx[(y, o)]] != 0} for y in xs}


def check_mech(mech, allowed):
    """row sums exactly 1, non-negative, support inside the allowed columns."""
    for y, d in mech.items():
        if sum(d.values()) != 1 or any(p < 0 for p in d.values()) or any(o not in allowed[y] for o in d):
            return False
    return True


# ------------------------------------------------------------------------------------------------ fast LP item
def fast_lp_item(ctx, G, r, allowed, U, cons, groups, cfg, fc, st, certified_safe, flags):
    """returns (level, mech, executed, certified) for the LP item of one option, or (L3, None, None, None)."""
    I = ctx.I
    useP, useK, v2 = flags
    xs, idx, c, A_eq, A_ub, xrow, wrow = lp_rows(ctx, G, r, allowed, U, cons, groups, cfg.kappa)
    n = len(idx)
    if st is not None:
        st.n_lp += 1
        st.lp_max_cols = max(st.lp_max_cols, n)
        st.lp_max_rows = max(st.lp_max_rows, len(A_ub))
    scales = [_rowscale(row) for row in A_ub]

    vstar = [None]

    def attempt(margin, first, scope="all"):
        t0 = time.perf_counter()
        rows = tightened(A_ub, xrow, wrow, margin, scope)
        sc = scales if rows is A_ub else [_rowscale(row) for row in rows]
        res = float_solve(n, c, A_eq, rows, sc, xrow, margin, fc.method)
        if st is not None:
            st.t["float"] += time.perf_counter() - t0
        if first and st is not None:
            st.float_status[int(res.status)] += 1
            if res.status == 2:
                st.float_infeasible += 1
        if first and res.status == 0:
            vstar[0] = -float(res.fun)
        if res.status != 0 or res.x is None:
            if first and st is not None and res.status != 2:
                st.numeric["status"] += 1
            return None
        xf = np.asarray(res.x, dtype=float)
        if fc.perturb is not None:
            xf = fc.perturb(xf, {"xs": xs, "idx": idx, "allowed": allowed, "margin": margin})
            if st is not None:
                st.perturbed += 1
        t0 = time.perf_counter()
        x = recon_active(xf, res, n, A_eq, rows, sc, xrow, margin, fc)
        lvl = "a"
        if not exact_feasible(x, A_eq, A_ub):
            if first and st is not None:
                st.numeric["R0a_fail"] += 1
            x = recon_round(xf, xs, idx, allowed, fc)
            lvl = "b"
            if x is None:
                if first and st is not None:
                    st.numeric["R0b_fail"] += 1
                if st is not None:
                    st.t["recon"] += time.perf_counter() - t0
                return None
        mech = to_mech(x, xs, idx, allowed)
        assert check_mech(mech, allowed), "rationalised channel violates row sum / non-negativity / support"
        if st is not None:
            st.t["recon"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        ok, why, ex, cert = _cert(ctx, I, G, r, cons, groups, mech, cfg, useP, useK, v2)
        if st is not None:
            st.t["cert"] += time.perf_counter() - t0
        if not ok:
            if first and st is not None:
                st.recheck_fail[why] += 1
            return None if not first else ("fail", mech)
        return lvl, mech, ex, cert, x, res

    def replica(tag):
        t0 = time.perf_counter()
        got2, _ = exact_lp_v26(ctx, G, r, allowed, U, cons, groups, cfg.kappa, fc.exact_impl)
        if st is not None:
            st.t["exact"] += time.perf_counter() - t0
        if got2 is None:
            if st is not None:
                st.exact_infeasible += 1
            return None
        ok, why, ex, cert = _cert(ctx, I, G, r, cons, groups, got2[1], cfg, useP, useK, v2)
        if not ok:
            if st is not None:
                st.cert_fail[("LP", why)] += 1       # same counter as v26 (never expected)
            return None
        if st is not None:
            st.level[tag] += 1
        return tag, got2[1], ex, cert

    got = attempt(0.0, True)
    if got is not None and got[0] != "fail":
        lvl, mech, ex, cert, x, res = got
        if fc.tie == "bland":
            if lvl == "a":
                t0 = time.perf_counter()
                opt, uniq = unique_opt(x, res, n, c, A_eq, A_ub, scales, fc)
                if st is not None:
                    st.t["unique"] += time.perf_counter() - t0
                    st.tie[("optimal_proved" if opt else "optimal_not_proved")] += 1
                    st.tie["unique" if uniq else "not_unique_or_unproved"] += 1
                if uniq:
                    if AUDIT_UNIQUE is not None:     # tests only: compare with the exact Bland vertex
                        g_, _ = exact_lp_v26(ctx, G, r, allowed, U, cons, groups, cfg.kappa, fc.exact_impl)
                        AUDIT_UNIQUE.append(g_ is not None and g_[1] == mech)
                    if st is not None:
                        st.level["L0a"] += 1
                    return "L0a", mech, ex, cert
            got3 = replica("TIE")                    # deterministic tie rule: the v26 exact (Bland) vertex
            if got3 is not None:
                return got3
            if st is not None:
                st.level["L3"] += 1
            return "L3", None, None, None
        if st is not None:
            st.level["L0" + lvl] += 1
        return "L0" + lvl, mech, ex, cert
    failed_mech = got[1] if got is not None else None
    if fc.use_l1 and fc.tie != "bland":
        if st is not None:
            st.l1_tries += 1
        def gate(mech):
            if vstar[0] is None or A.value(I, G, mech, U) >= vstar[0] - fc.gap:
                return True
            if st is not None:
                st.l1_gate_reject += 1
            return False
        for mg, scope in fc.margins:                                                             # L1a
            g2 = attempt(mg, False, scope)
            if g2 is not None and gate(g2[1]):
                _, mech, ex, cert = g2[:4]
                if st is not None:
                    st.level["L1a"] += 1
                return "L1a", mech, ex, cert
        if failed_mech is not None:                                                              # L1b
            for lam in fc.mix:
                for safe in certified_safe:
                    mixed = {y: _mix(failed_mech[y], safe[y], lam) for y in failed_mech}
                    ok, _, ex, cert = _cert(ctx, I, G, r, cons, groups, mixed, cfg, useP, useK, v2)
                    if ok and gate(mixed):
                        if st is not None:
                            st.level["L1b"] += 1
                        return "L1b", mixed, ex, cert
    if fc.exact_fallback:                                                                        # L2
        got2 = replica("L2")
        if got2 is not None:
            return got2
    if st is not None:
        st.level["L3"] += 1
    return "L3", None, None, None


def _mix(d1, d2, lam):
    out = defaultdict(F)
    for o, p in d1.items():
        out[o] += (1 - lam) * p
    for o, p in d2.items():
        out[o] += lam * p
    return {o: p for o, p in out.items() if p}


# ------------------------------------------------------------------------------------------------ menu / choose / build
def menu(ctx, G, ti, cfg, st=None, fc=FAST):
    """same certified candidate set as v26 algos.menu, except the LP item comes from fast_lp_item."""
    I = ctx.I
    r, opts = I.types[ti]
    base = I.agg(G)
    U = lambda o: A.U_eta(I, o, cfg.eta)                                            # noqa: E731
    useP = cfg.mode in ("joint", "prob")
    useK = cfg.mode in ("joint", "comb")
    v2 = useK and cfg.km == "v2"
    cons = I.cons(G, r) if useP else []
    groups = A.km2_groups(ctx, G, r) if v2 else None
    if groups is not None and any(g[4] for g in groups):
        ctx.invariant_breaks += 1
        raise A.InvariantError("information set reached with an existing new KM-v2 reconstruction")
    dD = A.use_D(I, cfg)
    flags = (useP, useK, v2)
    items = []
    Xmech = {y: {XOUT: F(1)} for y in base}
    ok, why, ex, cert = _cert(ctx, I, G, r, cons, groups, Xmech, cfg, useP, useK, v2)
    if not ok:
        raise A.InvariantError(f"constant refusal failed certification: {why}")
    items.append(("X", -1, None, A.value(I, G, cert, U), cert, r, ex))
    safe_all = [Xmech]
    per_opt = []
    for oi, u in enumerate(opts):
        Rm = {y: ("R", u, I.val[u][y]) for y in base}
        Dm = {y: ("D", u, I.cls[u][y]) for y in base}
        if v2:
            allowed = {y: [Rm[y]] + ([Dm[y]] if dD else []) + [XOUT] for y in base}
            okR, okD_all = None, None
        else:
            okR = (not useK) or all(I.comb_ok_out(G, r, o) for o in set(Rm.values()))
            okD = {o: (not useK) or I.comb_ok_out(G, r, o) for o in set(Dm.values())}
            okD_all = all(okD.values())
            allowed = {y: ([Rm[y]] if okR else []) + ([Dm[y]] if (dD and okD[Dm[y]]) else []) + [XOUT]
                       for y in base}
        safe_here = []
        for kind, mech, cond in (("R", {y: {Rm[y]: F(1)} for y in base}, v2 or okR),
                                 ("D", {y: {Dm[y]: F(1)} for y in base}, dD and (v2 or okD_all))):
            if not cond:
                continue
            ok, why, ex, cert = _cert(ctx, I, G, r, cons, groups, mech, cfg, useP, useK, v2)
            if not ok:
                if st is not None and why == "K1":
                    st.cert_fail[(kind, why)] += 1
                continue
            items.append((kind, oi, u, A.value(I, G, cert, U), cert, r, ex))
            safe_here.append(mech)
        per_opt.append((oi, u, allowed, safe_here))
        safe_all += safe_here
    for oi, u, allowed, safe_here in per_opt:
        # mixing partners: certified deterministic items of this option first (same columns), then X
        partners = [m for m in safe_here] + [Xmech]
        lvl, mech, ex, cert = fast_lp_item(ctx, G, r, allowed, U, cons, groups, cfg, fc, st, partners, flags)
        if mech is None:
            continue
        items.append(("LP", oi, u, A.value(I, G, cert, U), cert, r, ex))
    if st is not None and all(it[0] == "X" or it[3] == 0 for it in items):
        st.only_X_infosets += 1
        st.only_X_mass += sum(G.values())
    return items


def choose(ctx, G, ti, cfg, st=None, fc=FAST):
    items = menu(ctx, G, ti, cfg, st, fc)
    okey = lambda it: (ORDER[it[0]], it[1])                                                 # noqa: E731
    if cfg.sel == "IMMEDIATE":
        return min(items, key=lambda it: (-it[3], okey(it)))
    vals = {id(it): A.opd_value(ctx, G, it, cfg) for it in items}
    return min(items, key=lambda it: (-vals[id(it)], okey(it)))


def build_rec(ctx, seq, cfg, chooser, st):
    """v26 algos.build with per-information-set records (executed channel, kind, timings).  `chooser(G, ti)`."""
    I = ctx.I
    tree = {(y, ()): I.prior[y] for y in I.Y}
    trees, recs = [tree], []
    for t, ti in enumerate(seq):
        r = I.types[ti][0]
        new = defaultdict(F)
        for kG, G in sorted(I.group(tree, (r,)).items(), key=lambda kv: repr(kv[0])):
            t0, c0 = time.perf_counter(), time.process_time()
            it = chooser(G, ti)
            ms, cms = (time.perf_counter() - t0) * 1000, (time.process_time() - c0) * 1000
            st.dec_ms.append(ms)
            recs.append({"t": t, "key": kG, "kind": it[0], "oi": it[1], "value": it[3], "mass": sum(G.values()),
                         "chan": it[6], "ms": ms, "cpu_ms": cms})
            for (y, hist), w in G.items():
                for o, p in it[6][y].items():
                    if p:
                        new[(y, hist + ((r, o),))] += w * p
        tree = dict(new)
        assert sum(tree.values()) == 1, "mass not conserved"
        trees.append(tree)
    return trees, recs


def build(ctx, seq, cfg, fc=FAST):
    st = FStats()
    trees, recs = build_rec(ctx, seq, cfg, lambda G, ti: choose(ctx, G, ti, cfg, st, fc), st)
    return trees, recs, st


def build_orig(ctx, seq, cfg):
    st = A.Stats()
    trees, recs = build_rec(ctx, seq, cfg, lambda G, ti: A.choose(ctx, G, ti, cfg, st), st)
    return trees, recs, st


def run(inst, cfg, ctx=None, version="fast", fc=FAST):
    """one method run (no probe): tree, utility, zero-tolerance audits (v26 audit = v25/v24 code paths)."""
    ctx = ctx or A.Ctx(inst)
    t0, c0 = time.perf_counter(), time.process_time()
    if version == "fast":
        trees, recs, st = build(ctx, inst.seq, cfg, fc)
    else:
        trees, recs, st = build_orig(ctx, inst.seq, cfg)
    t_build, c_build = time.perf_counter() - t0, time.process_time() - c0
    a = A.audit(ctx, trees, inst.seq)
    res = {"version": version, "cfg": cfg.name, "U": A.utility(ctx.I, trees, cfg), **a,
           "t_build_s": t_build, "cpu_build_s": c_build, "n_lp": st.n_lp, "lp_max_cols": st.lp_max_cols,
           "lp_max_rows": st.lp_max_rows, "lp_infeasible": getattr(st, "lp_infeasible", 0),
           "cert_fail": {f"{k[0]}:{k[1]}": v for k, v in st.cert_fail.items()},
           "only_X_infosets": st.only_X_infosets, "invariant_breaks": ctx.invariant_breaks,
           "final_tree": trees[-1], "trees": trees, "recs": recs}
    if version == "fast":
        res.update({"float_status": dict(st.float_status), "float_infeasible": st.float_infeasible,
                    "exact_infeasible": st.exact_infeasible, "numeric": dict(st.numeric),
                    "recheck_fail": dict(st.recheck_fail), "level": dict(st.level), "l1_tries": st.l1_tries, "l1_gate_reject": st.l1_gate_reject, "tie": dict(st.tie),
                    "t_split": dict(st.t), "perturbed": st.perturbed})
    res["contract_ok"] = A.contract(res, cfg)
    return res
