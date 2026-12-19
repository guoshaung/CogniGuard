"""v30 序贯多接收者披露机制（隐私侧）。所有方法共用：世界模型、请求序列、候选集合、效用目标、观察历史。

世界模型（每个实例）：可见单元 x = (x_A, x_B, x_C) ∈ {0,1,2}³，敏感属性 s ∈ {0,1}；
  先验 p(x, s) = 控制器训练学生的计数 + Dirichlet(α = 1)，在 54 个格上归一化。
请求序列：接收者 0、1、2 依次各请求自己的单元一次（顺序固定）。
候选集合：R（释放分段值 x_j）、D（粗化：x_j = 0 对 x_j ∈ {1,2}）、X（拒绝）。接收者看到的输出符号就是 R:v / D:v / X，
  因此拒绝与降级本身是可观察的（决策观察信道计入后验）。
效用目标：释放得分 u(R) = 1，u(D) = 1/2，u(X) = 0（逐步最大化期望释放得分）。

决策只依赖运行时可见的 x 与历史 h：策略 q_t(a | x, h)。变量按 (h, x, a) 编号，**不含 s**，
  所以只改变隐藏标签而保持 x 不变时，输出分布必然相同（tests/test_leakage.py 的永久测试）。

方法：
  NONE              全部 R。
  STATIC(kind, k)   按控制器训练集上 I(S; x_j) 从大到小，前 k 个单元固定做 kind ∈ {D, X}，其余 R。
  P(tau, coal)      CogniGuard 隐私组件的重实现：逐步 LP，所有受保护联盟视图 v 上 V1 = max_s P(s | v) ≤ max(τ, max_s p(s))（与 v26/v29 p_ok 相同的 Bayes 脆弱性上限）。
                    coal = 1 → P1 逐接收者；coal = 2 → P2 联合（≤ 2 人联盟）。
  E1(eps)           Calmon–Fawaz 型逐输出比值限制：e^{-ε} ≤ P(s | v) / p(s) ≤ e^{ε}（受保护联盟 ≤ 2 人，逐步 LP）。
  E2(delta)         平均互信息型：每个受保护联盟的累计视图 I(S; V_c) ≤ δ（nat），逐步凸规划，Kelley 割平面 + HiGHS。
  E3(tau)           Mardziel 型知识策略（可模拟）：每一步对所有 x 统一选择 R、否则 D、否则 X —— 选第一个使所有受保护联盟
                    视图满足 max_s P(s | v) ≤ max(τ, max_s p(s)) 的候选（Mardziel 的知识阈值同为最大信念）；决定只依赖公开信息，不依赖 x 或 s。
逐步 LP 的安全性：后续步骤总可以选全部 X（不改变任何视图的后验），因此逐步满足即整条轨迹满足（与 v29 IMM 相同的归纳）。
"""
from __future__ import annotations

import itertools
import math
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

N_UNITS = 3
VALS = (0, 1, 2)
XS = list(itertools.product(VALS, VALS, VALS))
ACTIONS = ("R", "D", "X")
UTIL = {"R": 1.0, "D": 0.5, "X": 0.0}
TOL = 0.0         # LP 行右端（全部拒绝恰好可行；事后用 CHECK_TOL 核验）
CHECK_TOL = 1e-7    # 事后核验容差


def coarse(v):
    return 0 if v == 0 else 1


def out_symbol(a, v):
    return ("R", v) if a == "R" else ("D", coarse(v)) if a == "D" else ("X",)


def coalitions(maxsize):
    return [c for k in range(1, maxsize + 1) for c in itertools.combinations(range(N_UNITS), k)]


ALL_COAL = coalitions(3)


@dataclass
class World:
    pxs: np.ndarray                     # shape (27, 2)
    @property
    def px(self):
        return self.pxs.sum(1)
    @property
    def ps(self):
        return self.pxs.sum(0)


def fit_world(xs_list, s_list, alpha=1.0):
    cnt = np.full((len(XS), 2), alpha, dtype=float)
    idx = {x: i for i, x in enumerate(XS)}
    for x, s in zip(xs_list, s_list):
        cnt[idx[x], s] += 1
    return World(cnt / cnt.sum())


@dataclass
class Policy:
    """steps[t]: {(h, xi): {a: prob}}；h = 前 t 步输出符号元组。"""
    steps: list = field(default_factory=lambda: [dict() for _ in range(N_UNITS)])
    info: dict = field(default_factory=dict)

    def dist(self, x):
        """运行时：给定可见 x，返回 {transcript: prob}。不接受 s。"""
        xi = XS.index(tuple(x))
        cur = {(): 1.0}
        for t in range(N_UNITS):
            nxt = defaultdict(float)
            for h, p in cur.items():
                for a, q in self.steps[t][(h, xi)].items():
                    if q > 0:
                        nxt[h + (out_symbol(a, x[t]),)] += p * q
            cur = nxt
        return dict(cur)


def joint_tables(world, pol):
    """返回 {transcript: np.array(27)}：P(transcript | x)。"""
    out = defaultdict(lambda: np.zeros(len(XS)))
    for xi, x in enumerate(XS):
        for tr, p in pol.dist(x).items():
            out[tr][xi] += p
    return dict(out)


def view(tr, c):
    return tuple(tr[j] for j in c)


def coalition_posteriors(world, tables, c):
    """{v: (P(v), P(s=0, v), P(s=1, v))} 在控制器模型下。"""
    acc = defaultdict(lambda: np.zeros(3))
    for tr, px_tr in tables.items():
        v = view(tr, c)
        js = px_tr @ world.pxs          # P(s, tr) for s = 0, 1
        acc[v] += np.array([js.sum(), js[0], js[1]])
    return dict(acc)


def mi_of(post, ps):
    I = 0.0
    for pv, a0, a1 in post.values():
        for s, a in ((0, a0), (1, a1)):
            if a > 0 and pv > 0:
                I += a * math.log(a / (ps[s] * pv))
    return I


# ------------------------------------------------------------ step LP machinery
def _reach(world, pol, t):
    """前 t 步之后可达的 (h, xi, P(h|x))。"""
    cur = {(xi, ()): 1.0 for xi in range(len(XS))}
    for k in range(t):
        nxt = defaultdict(float)
        for (xi, h), p in cur.items():
            for a, q in pol.steps[k][(h, xi)].items():
                if q > 0:
                    nxt[(xi, h + (out_symbol(a, XS[xi][k]),))] += p * q
        cur = nxt
    return [(h, xi, p) for (xi, h), p in cur.items() if p > 0]


def _step_vars(world, pol, t):
    reach = _reach(world, pol, t)
    var = []                                 # (h, xi, a, P(h|x))
    for h, xi, phx in reach:
        for a in ACTIONS:
            var.append((h, xi, a, phx))
    return reach, var


def _view_rows(world, var, t, coal):
    """对每个包含接收者 t 的受保护联盟 c，按视图 v 分组：row[v] = {var_index: (P(s=0,..), P(s=1,..))} 系数。"""
    groups = {}
    for c in coal:
        if t not in c:
            continue
        g = defaultdict(dict)
        for i, (h, xi, a, phx) in enumerate(var):
            tr = h + (out_symbol(a, XS[xi][t]),)
            v = tuple(tr[j] for j in c if j <= t)
            g[v][i] = world.pxs[xi] * phx      # (P(x, s=0) P(h|x), P(x, s=1) P(h|x))
        groups[c] = g
    return groups


def _objective(world, var):
    return np.array([-world.px[xi] * phx * UTIL[a] for h, xi, a, phx in var])


def _eq_rows(var, reach):
    pos = {(h, xi): k for k, (h, xi, _) in enumerate(reach)}
    r, cidx = [], []
    for i, (h, xi, a, phx) in enumerate(var):
        r.append(pos[(h, xi)]); cidx.append(i)
    A = coo_matrix((np.ones(len(r)), (r, cidx)), shape=(len(reach), len(var))).tocsr()
    return A, np.ones(len(reach))


def _cap_rows(world, groups, kind, param):
    """线性行 A_ub q ≤ b_ub。kind 'cap': P(s,v) − cap_s P(v) ≤ 0；kind 'ratio': 两侧比值。"""
    ps = world.ps
    rows, cols, vals = [], [], []
    nrow = 0
    for c, g in groups.items():
        for v, coef in g.items():
            for s in (0, 1):
                if kind == "cap":
                    cap = max(param, float(ps.max()))      # v26 p_ok：V1(后验) = max_s P(s|v) ≤ max(τ, V1(先验))
                    specs = [(1.0 - cap, -cap)]            # coef on P(s,.) and on P(1-s,.)
                else:
                    e = math.exp(param)
                    specs = [(1.0 - e * ps[s], -e * ps[s]), (-(1.0 - math.exp(-param) * ps[s]), math.exp(-param) * ps[s])]
                for a_s, a_o in specs:
                    for i, pr in coef.items():
                        val = a_s * pr[s] + a_o * pr[1 - s]
                        if val != 0:
                            rows.append(nrow); cols.append(i); vals.append(val)
                    nrow += 1
    return rows, cols, vals, nrow


def _solve(c_obj, A_ub, b_ub, A_eq, b_eq, n):
    res = linprog(c_obj, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=[(0, 1)] * n, method="highs")
    if res.status != 0:
        raise RuntimeError(f"LP failed: {res.message}")
    return np.clip(res.x, 0, 1)


def _write(pol, t, reach, var, q):
    tab = defaultdict(dict)
    for (h, xi, a, phx), val in zip(var, q):
        tab[(h, xi)][a] = float(val)
    for (h, xi), d in tab.items():
        z = sum(d.values())
        pol.steps[t][(h, xi)] = {a: v / z for a, v in d.items()}
    # 不可达 (h, x) 也需要定义（运行时可能遇到先验为 0 的组合 — 先验已平滑，不会发生）：全部 X
    return pol


def _fill_unreached(pol, t):
    hs = {h for (h, _) in pol.steps[t]}
    for h in hs:
        for xi in range(len(XS)):
            pol.steps[t].setdefault((h, xi), {"X": 1.0})


def build_lp_policy(world, kind, param, coal):
    pol = Policy(info={"kind": kind, "param": param, "coal": coal})
    for t in range(N_UNITS):
        reach, var = _step_vars(world, pol, t)
        groups = _view_rows(world, var, t, coal)
        rows, cols, vals, nrow = _cap_rows(world, groups, kind, param)
        A_ub = coo_matrix((vals, (rows, cols)), shape=(nrow, len(var))).tocsr() if nrow else None
        b_ub = np.full(nrow, TOL) if nrow else None
        A_eq, b_eq = _eq_rows(var, reach)
        q = _solve(_objective(world, var), A_ub, b_ub, A_eq, b_eq, len(var))
        _write(pol, t, reach, var, q)
        _fill_unreached(pol, t)
    return pol


def build_mi_policy(world, delta, coal, max_iter=60, rel_tol=1e-3, grid=48, alloc="greedy"):
    """E2：逐步凸规划 max E[u] s.t. I(S; V_c) ≤ δ_c，δ_c = max(δ, 本步前联盟 c 的累计互信息)。
    分解：I(S;V_c) = Σ_v f(P(·,v))，f(a) = Σ_s a_s log(a_s / (p(s) Σa)) 是一次齐次凸函数（视图概率 × KL(后验‖先验)）。
    上图形式：t_{c,v} ≥ f(a_v)，Σ_v t_{c,v} ≤ δ_c。f 的支撑超平面过原点：f(a) ≥ Σ_s a_s log(Q_s / p(s))（任意 Q，Barber–Agakov），
    初始对每个视图放 `grid` 个 Q（后验网格，logit 等距），之后在当前解的后验处加割（分视图 Kelley），
    收敛判据 I ≤ δ_c (1 + 1e-3)；最后与"全部拒绝"做凸组合使 I ≤ δ_c 精确成立。
    预算分配（原方法是一次性发布，序贯化需要选择）：alloc = "greedy" 第 t 步累计上限 δ；"uniform" 累计上限 δ (t+1)/T。"""
    pol = Policy(info={"kind": "mi", "param": delta, "coal": coal, "alloc": alloc})
    ps = world.ps
    qs = 1 / (1 + np.exp(-np.linspace(-9, 9, grid)))
    iters = []
    for t in range(N_UNITS):
        reach, var = _step_vars(world, pol, t)
        groups = _view_rows(world, var, t, coal)
        A_eq0, b_eq = _eq_rows(var, reach)
        n = len(var)
        xq = np.array([1.0 if a == "X" else 0.0 for (_, _, a, _) in var])
        bud = delta if alloc == "greedy" else delta * (t + 1) / N_UNITS
        dc = {c: max(bud, _mi_of_q(xq, g, ps)[0]) for c, g in groups.items()}
        tid, k = {}, n
        for c, g in groups.items():
            for v in g:
                tid[(c, v)] = k; k += 1
        ntot = k
        R, C, V, rhs = [], [], [], []

        def add_cut(c, v, coef, Q1):
            row = len(rhs)
            l0, l1 = math.log((1 - Q1) / ps[0]), math.log(Q1 / ps[1])
            for i, pr in coef.items():
                val = l0 * pr[0] + l1 * pr[1]
                if val != 0:
                    R.append(row); C.append(i); V.append(val)
            R.append(row); C.append(tid[(c, v)]); V.append(-1.0)
            rhs.append(0.0)
        for c, g in groups.items():
            row = len(rhs)
            for v in g:
                R.append(row); C.append(tid[(c, v)]); V.append(1.0)
            rhs.append(dc[c])
            for v, coef in g.items():
                for Q1 in qs:
                    add_cut(c, v, coef, Q1)
        c_obj = np.concatenate([_objective(world, var), np.zeros(ntot - n)])
        A_eq = coo_matrix((A_eq0.data, (A_eq0.tocoo().row, A_eq0.tocoo().col)), shape=(A_eq0.shape[0], ntot)).tocsr()
        bounds = [(0, 1)] * n + [(0, None)] * (ntot - n)
        q = None
        for it in range(max_iter):
            A_ub = coo_matrix((V, (R, C)), shape=(len(rhs), ntot)).tocsr()
            res = linprog(c_obj, A_ub=A_ub, b_ub=np.array(rhs), A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
            if res.status != 0:
                raise RuntimeError(f"E2 LP failed: {res.message}")
            q = np.clip(res.x[:n], 0, 1)
            added = 0
            for c, g in groups.items():
                I, post = _mi_of_q(q, g, ps)
                if I > dc[c] * (1 + rel_tol) + 1e-12:
                    for v, coef in g.items():
                        add_cut(c, v, coef, min(max(post[v][1], 1e-12), 1 - 1e-12))
                    added += 1
            if not added:
                break
        q = _shrink_to_feasible(q, xq, groups, ps, dc)
        iters.append(it + 1)
        _write(pol, t, reach, var, q)
        _fill_unreached(pol, t)
    pol.info["kelley_iters"] = iters
    return pol


def _mi_of_q(q, g, ps, eps=1e-12):
    I, post = 0.0, {}
    for v, coef in g.items():
        a = np.zeros(2)
        for i, pr in coef.items():
            a += q[i] * pr
        pv = a.sum()
        for s in (0, 1):
            if a[s] > 0 and pv > 0:
                I += a[s] * math.log(a[s] / (ps[s] * pv))
        post[v] = [(a[s] + eps) / (pv + 2 * eps) for s in (0, 1)]
    return I, post


def _shrink_to_feasible(q, xq, groups, ps, dc):
    def ok(qq):
        return all(_mi_of_q(qq, g, ps)[0] <= dc[c] + 1e-15 for c, g in groups.items())
    if ok(q):
        return q
    lo, hi = 0.0, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        if ok((1 - mid) * q + mid * xq):
            hi = mid
        else:
            lo = mid
    return (1 - hi) * q + hi * xq


def build_e3_policy(world, tau, coal):
    """Mardziel 型：每一步对所有 x 统一选 R > D > X 中第一个满足全部受保护联盟上限的候选（决定只依赖公开信息）。"""
    pol = Policy(info={"kind": "e3", "param": tau, "coal": coal})
    ps = world.ps
    choice = []
    for t in range(N_UNITS):
        for a in ACTIONS:
            trial = Policy(steps=[dict(s) for s in pol.steps])
            hs = {h for h in _hist_set(pol, t)}
            for h in hs:
                for xi in range(len(XS)):
                    trial.steps[t][(h, xi)] = {a: 1.0}
            if a == "X" or _caps_ok(world, trial, t, tau, coal):
                pol = trial
                choice.append(a)
                break
    pol.info["choice"] = choice
    return pol


def _hist_set(pol, t):
    if t == 0:
        return {()}
    hs = {()}
    for k in range(t):
        nh = set()
        for h in hs:
            for xi in range(len(XS)):
                for a, q in pol.steps[k][(h, xi)].items():
                    if q > 0:
                        nh.add(h + (out_symbol(a, XS[xi][k]),))
        hs = nh
    return hs


def _truncate(pol, t):
    """把 t 之后的步骤设为全部 X，用于检查前 t 步的视图。"""
    p2 = Policy(steps=[dict(s) for s in pol.steps])
    for k in range(t + 1, N_UNITS):
        for h in _hist_set(p2, k):
            for xi in range(len(XS)):
                p2.steps[k][(h, xi)] = {"X": 1.0}
    return p2


def _caps_ok(world, pol, t, tau, coal):
    tables = joint_tables(world, _truncate(pol, t))
    ps = world.ps
    for c in coal:
        for pv, a0, a1 in coalition_posteriors(world, tables, c).values():
            if pv <= 0:
                continue
            if max(a0, a1) / pv > max(tau, float(ps.max())) + CHECK_TOL:
                return False
    return True


def static_policy(world, kind, k, order):
    """order：单元按训练集 I(S; x_j) 降序；前 k 个固定 kind，其余 R。"""
    sel = set(order[:k])
    pol = Policy(info={"kind": "static", "param": f"{kind}{k}", "coal": 0})
    for t in range(N_UNITS):
        a = kind if t in sel else "R"
        for h in _hist_set(pol, t):
            for xi in range(len(XS)):
                pol.steps[t][(h, xi)] = {a: 1.0}
    return pol


def none_policy(world):
    return static_policy(world, "R", 0, [0, 1, 2])


def unit_mi_order(world):
    """训练分布下 I(S; x_j)，降序单元编号。"""
    ps = world.ps
    mis = []
    for j in range(N_UNITS):
        pj = np.zeros((3, 2))
        for xi, x in enumerate(XS):
            pj[x[j]] += world.pxs[xi]
        I = sum(pj[v, s] * math.log(pj[v, s] / (pj[v].sum() * ps[s])) for v in range(3) for s in (0, 1) if pj[v, s] > 0)
        mis.append(I)
    return sorted(range(N_UNITS), key=lambda j: -mis[j]), mis


def in_model_audit(world, pol):
    """控制器模型内：各联盟视图的最大后验、上限违反量、互信息、期望释放得分。"""
    tables = joint_tables(world, pol)
    ps = world.ps
    out = {}
    for c in ALL_COAL:
        post = coalition_posteriors(world, tables, c)
        mx = max((max(a0, a1) / pv for pv, a0, a1 in post.values() if pv > 0), default=0)
        ratio = max((max(a0 / (pv * ps[0]), a1 / (pv * ps[1])) for pv, a0, a1 in post.values() if pv > 0), default=0)
        out["".join(map(str, c))] = {"max_post": mx, "max_ratio": ratio, "mi": mi_of(post, ps)}
    util = 0.0
    for xi, x in enumerate(XS):
        for tr, p in pol.dist(x).items():
            util += world.px[xi] * p * sum(UTIL[o[0]] for o in tr) / N_UNITS
    return out, util
