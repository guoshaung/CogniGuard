"""E2' 宿主部署变体：反例与随机核验（精确 Fraction，单进程，0 API，不 import 任何冻结代码）。

运行（工作树根目录）：
    python3 -B experiments/v27/posthoc/e2prime/e2prime_check.py
输出：experiments/v27/posthoc/e2prime/results/e2prime_check.json（及标准输出日志）

模型（E2PRIME.md §1）：世界 y = (v, z)，π = π_V ⊗ π_Z；单元取值 v_u；z 为与取值独立的外生随机性。
每步：请求者 r_t、请求标签 req_t、候选计量单元集 μ_t；输出 R（揭示 μ_t 的取值）、D（降级：揭示某单元
在请求者当前候选集上的粗化类）或常量拒绝 X。联盟 c 的观察 key²_c = (成员初始持有的真值, 发给成员的
全部 (t, r, 输出))，策略公开（支撑按真实执行信道计算）。

KM-v2 审计：受保护函数 F（单元级见证 W ↦ (v_u)_{u∈W}；目标原子 ↦ s(v)）在分支支撑上取值唯一且在该联盟
的初始格上不唯一 => 违规。所有策略都是确定性的，所以每个世界恰有一条轨迹，审计精确。

闸门：
  E2'-label(k_gate)   读实际账本（标签）：若存在 c ∋ r，|c| ≤ k_gate（'global' = 全体），某 W ⊆ H_c ∪ μ，则拒绝
                      （与 check_release / v7_global 的绝对判据相同）。D 输出不计入账本（冻结 KM-v1 口径）。
  D2-ref              主算法在 {R,(D),X} 菜单上的确定性限制：每个 (步, 请求者信息集 G, 请求) 一次决策，
                      按 KM-v2 精确支撑判据（ALGORITHM L17[v2]）依次尝试 R、D、X。只作对照，不是 algos.py。
"""
from __future__ import annotations

import itertools
import json
import random
import sys
import time
from fractions import Fraction as F
from pathlib import Path

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent / "results"


# ------------------------------------------------------------------------------------------ 模型与引擎
class Inst:
    def __init__(self, units, dom, agents, held0, protected, CK, piV=None, Z=(0,), piZ=None):
        self.U = list(units)
        self.dom = dom
        self.agents = list(agents)
        self.held0 = {m: frozenset(held0.get(m, ())) for m in agents}
        self.protected = protected            # list of (name, fn(vdict) -> hashable)
        self.CK = [frozenset(c) for c in CK]
        vs = list(itertools.product(*[dom[u] for u in self.U]))
        piV = piV or (lambda v: F(1))
        piZ = piZ or (lambda z: F(1))
        ws = [(dict(zip(self.U, v)), z, piV(dict(zip(self.U, v))) * piZ(z)) for v in vs for z in Z]
        tot = sum(w for _, _, w in ws)
        self.W = [(v, z, w / tot) for v, z, w in ws if w > 0]


def key_c(inst, c, i, hist):
    v = inst.W[i][0]
    k0 = tuple((m, tuple((u, v[u]) for u in sorted(inst.held0[m]))) for m in sorted(c))
    return (k0, tuple(e for e in hist[i] if e[1] in c))


def pinned(inst, idx, fn):
    return len({fn(inst.W[i][0]) for i in idx}) == 1


def coalitions(agents, kmax):
    return [frozenset(c) for s in range(1, kmax + 1) for c in itertools.combinations(agents, s)]


def label_gate(kg):
    """E2'-label：读实际账本 H（标签）与候选 μ；kg = 'global' 或整数。只读标签，不读取值。"""
    def g(inst, t, i, r, req, mu, H, W_units):
        if not mu:                       # 候选不含计量单元：与 v7_global / governor 相同，不检查直接放行
            return "R"
        cs = [frozenset(inst.agents)] if kg == "global" else [c for c in coalitions(inst.agents, kg) if r in c]
        for c in cs:
            hc = frozenset().union(*[H[m] for m in c]) | mu
            if any(w <= hc for w in W_units):
                return "X_or_D"
        return "R"
    return g


def run(inst, T, request, gate=None, mode="E2", W_units=(), coarse="current", allow_D=False):
    """request(t, i, hist_i, H_i) -> (r, req, mu, d_unit)；d_unit 为可降级单元（None 表示无 D）。
    mode = 'E2'（逐世界读实际账本的闸门 gate）或 'D2'（主算法的确定性限制）。"""
    n = len(inst.W)
    hist = [[] for _ in range(n)]
    H = [{m: set(inst.held0[m]) for m in inst.agents} for _ in range(n)]
    for t in range(1, T + 1):
        reqs = [request(t, i, hist[i], H[i]) for i in range(n)]
        # 请求者信息集（用于 D 的粗化类与 D2 决策）
        grp = {}
        for i in range(n):
            r, req, mu, du = reqs[i]
            if r is None:
                continue
            grp.setdefault((r, req, key_c(inst, {r}, i, hist)), []).append(i)

        def d_out(i, G):
            r, req, du = reqs[i][0], reqs[i][1], reqs[i][3]
            v = inst.W[i][0]
            if coarse == "current":
                vals = sorted({inst.W[j][0][du] for j in G})
            else:
                vals = sorted(inst.dom[du])
            cm = {x: k % 2 for k, x in enumerate(vals)}
            cls = frozenset(x for x in vals if cm[x] == cm[v[du]])
            return ("D", req, du, cls)

        def out_of(i, kind, G):
            r, req, mu, du = reqs[i]
            v = inst.W[i][0]
            if kind == "R":
                return ("R", req, tuple((u, v[u]) for u in sorted(mu)))
            if kind == "D":
                return d_out(i, G)
            return ("X", req)

        decided = {}
        for gk, G in grp.items():
            r = gk[0]
            if mode == "E2":
                for i in G:
                    rr, req, mu, du = reqs[i]
                    d = gate(inst, t, i, rr, req, frozenset(mu), H[i], W_units)
                    if d == "R":
                        decided[i] = "R"
                    elif d in ("X_or_D",) and allow_D and du is not None:
                        decided[i] = "D"            # 冻结 KM-v1 口径：D 不计入持有，标签判定总放行
                    else:
                        decided[i] = "X"
            else:  # D2：每个 G 一次决策，KM-v2 精确支撑判据
                opts = ["R"] + (["D"] if allow_D and reqs[G[0]][3] is not None else []) + ["X"]
                for kind in opts:
                    if kind == "X" or d2_ok(inst, r, G, hist, {i: out_of(i, kind, G) for i in G}, t):
                        for i in G:
                            decided[i] = kind
                        break
        for gk, G in grp.items():
            for i in G:
                rr, req, mu, du = reqs[i]
                kind = decided[i]
                o = out_of(i, kind, G)
                hist[i].append((t, rr, o))
                if kind == "R":
                    H[i][rr] |= set(mu)
    return hist


def d2_ok(inst, r, G, hist, outs, t):
    for c in inst.CK:
        if r not in c:
            continue
        sub = {}
        for i in G:
            sub.setdefault(key_c(inst, c, i, hist), []).append(i)
        for g in sub.values():
            init = init_cell(inst, c, g[0])
            byo = {}
            for i in g:
                byo.setdefault(outs[i], []).append(i)
            for S in byo.values():
                for name, fn in inst.protected:
                    if pinned(inst, S, fn) and not pinned(inst, init, fn):
                        return False
    return True


def init_cell(inst, c, i):
    """联盟 c 在世界 i 所在的 KM-v2 初始格（成员初始持有的真值相同的世界）。缓存在实例上。"""
    cache = inst.__dict__.setdefault("_init_cache", {})
    empty = [[] for _ in inst.W]
    k0 = key_c(inst, c, i, empty)[0]
    if (c, k0) not in cache:
        cache[(c, k0)] = [j for j in range(len(inst.W)) if key_c(inst, c, j, empty)[0] == k0]
    return cache[(c, k0)]


def audit(inst, hist, CK=None, want_posterior=False):
    """KM-v2 审计（最终树；知识只增，所以最终无违规 <=> 每步无违规）。返回每个联盟的违规概率与违规函数。"""
    res = {}
    for c in (CK or inst.CK):
        groups = {}
        for i in range(len(inst.W)):
            groups.setdefault(key_c(inst, c, i, hist), []).append(i)
        p = F(0)
        names = set()
        for g in groups.values():
            init = init_cell(inst, c, g[0])
            bad = [nm for nm, fn in inst.protected if pinned(inst, g, fn) and not pinned(inst, init, fn)]
            if bad:
                p += sum(inst.W[i][2] for i in g)
                names |= set(bad)
        res["".join(sorted(c))] = {"viol_prob": str(p), "protected_pinned": sorted(names)}
    return res


def total_viol(a):
    return max(F(x["viol_prob"]) for x in a.values())


# ------------------------------------------------------------------------------------------ 反例
def uni(dom_size):
    return list(range(dom_size))


def ce1():
    """C1（动作空间 / 账本精确）：重复请求 + 按当前支撑重算的降级 D。"""
    out = {}
    # (a) 最小：1 个主体、1 个 4 值单元、W = {q}、排期 (A,q),(A,q)
    I = Inst(["q"], {"q": uni(4)}, ["A"], {}, [("W={q}", lambda v: v["q"])], [{"A"}])
    req = lambda t, i, h, H: ("A", "q", {"q"}, "q")
    Wu = [frozenset({"q"})]
    out["a_min_E2label_D_current"] = audit(I, run(I, 2, req, label_gate(1), "E2", Wu, "current", True))
    out["a_min_E2label_D_current_single_request"] = audit(I, run(I, 1, req, label_gate(1), "E2", Wu, "current", True))
    out["a_min_E2label_D_fixedmap"] = audit(I, run(I, 2, req, label_gate(1), "E2", Wu, "fixed", True))
    out["a_min_E2label_RX_only"] = audit(I, run(I, 2, req, label_gate(1), "E2", Wu, "current", False))
    out["a_min_D2ref_KM2"] = audit(I, run(I, 2, req, None, "D2", Wu, "current", True))
    # 3 值域：单次 D 已经钉死中间值（说明 4 值是"单次安全、重复不安全"的最小值域）
    I3 = Inst(["q"], {"q": uni(3)}, ["A"], {}, [("W={q}", lambda v: v["q"])], [{"A"}])
    out["a_dom3_single_request"] = audit(I3, run(I3, 1, req, label_gate(1), "E2", Wu, "current", True))
    # (b) B4 形状：W = {q1, q2}，排期 A q1, A q2, A q2
    I = Inst(["q1", "q2"], {"q1": uni(4), "q2": uni(4)}, ["A"], {},
             [("W={q1,q2}", lambda v: (v["q1"], v["q2"]))], [{"A"}])
    Wu = [frozenset({"q1", "q2"})]
    sched = {1: "q1", 2: "q2", 3: "q2"}
    req = lambda t, i, h, H: ("A", sched[t], {sched[t]}, sched[t])
    out["b_B4shape_E2label_D_current"] = audit(I, run(I, 3, req, label_gate(1), "E2", Wu, "current", True))
    out["b_B4shape_no_repeat_E2label"] = audit(I, run(I, 2, req, label_gate(1), "E2", Wu, "current", True))
    out["b_B4shape_E2label_RX_only"] = audit(I, run(I, 3, req, label_gate(1), "E2", Wu, "current", False))
    out["b_B4shape_D2ref_KM2"] = audit(I, run(I, 3, req, None, "D2", Wu, "current", True))
    # (c) 跨请求者：A q1, B q2, B q2，k = 2（闸门读 A 的实际持有）
    I = Inst(["q1", "q2"], {"q1": uni(4), "q2": uni(4)}, ["A", "B"], {},
             [("W={q1,q2}", lambda v: (v["q1"], v["q2"]))], coalitions(["A", "B"], 2))
    sched = {1: ("A", "q1"), 2: ("B", "q2"), 3: ("B", "q2")}
    req = lambda t, i, h, H: (sched[t][0], sched[t][1], {sched[t][1]}, sched[t][1])
    out["c_cross_E2label_k2_D_current"] = audit(I, run(I, 3, req, label_gate(2), "E2", Wu, "current", True))
    out["c_cross_E2label_k2_RX_only"] = audit(I, run(I, 3, req, label_gate(2), "E2", Wu, "current", False))
    out["c_cross_D2ref_KM2"] = audit(I, run(I, 3, req, None, "D2", Wu, "current", True))
    return out


def ce2():
    """C2a（闸门只读标签）：S1 型——闸门按真实取值判断"放行是否钉死真实目标值"。"""
    I = Inst(["u1", "u2"], {"u1": [0, 1], "u2": [0, 1]}, ["A"], {},
             [("s=u1*u2", lambda v: v["u1"] * v["u2"])], [{"A"}])
    req = lambda t, i, h, H: ("A", "u1", {"u1"}, None)

    def value_gate(inst, t, i, r, req_, mu, H, Wu):
        v = inst.W[i][0]
        S = set(H[r]) | set(mu)
        # 与真实取值在 S 上一致的世界里，s 是否唯一（"真实秘密的见证被补全"）
        ss = {inst.W[j][0]["u1"] * inst.W[j][0]["u2"] for j in range(len(inst.W))
              if all(inst.W[j][0][u] == v[u] for u in S)}
        return "X_or_D" if len(ss) == 1 else "R"

    def oblivious_gate(inst, t, i, r, req_, mu, H, Wu):
        S = set(H[r]) | set(mu)
        for j in range(len(inst.W)):          # 对所有取值实现取最坏情形（只依赖标签 S）
            vj = inst.W[j][0]
            if len({inst.W[k][0]["u1"] * inst.W[k][0]["u2"] for k in range(len(inst.W))
                    if all(inst.W[k][0][u] == vj[u] for u in S)}) == 1:
                return "X_or_D"
        return "R"
    return {
        "E2_value_reading_gate": audit(I, run(I, 1, req, value_gate, "E2")),
        "E2_label_oblivious_gate": audit(I, run(I, 1, req, oblivious_gate, "E2")),
        "D2ref_KM2": audit(I, run(I, 1, req, None, "D2")),
        "no_gate_release": audit(I, run(I, 1, req, lambda *a: "R", "E2")),
    }


def ce3():
    """C2b（覆盖）：闸门只查请求者自己（k_gate = 1），保护族含二人联盟。"""
    I = Inst(["u1", "u2"], {"u1": [0, 1], "u2": [0, 1]}, ["A", "B"], {},
             [("W={u1,u2}", lambda v: (v["u1"], v["u2"]))], coalitions(["A", "B"], 2))
    Wu = [frozenset({"u1", "u2"})]
    sched = {1: ("A", "u1"), 2: ("B", "u2")}
    req = lambda t, i, h, H: (sched[t][0], sched[t][1], {sched[t][1]}, None)
    return {"E2label_kgate1": audit(I, run(I, 2, req, label_gate(1), "E2", Wu)),
            "E2label_kgate2": audit(I, run(I, 2, req, label_gate(2), "E2", Wu)),
            "D2ref_KM2": audit(I, run(I, 2, req, None, "D2", Wu))}


def ce4():
    """C3（计量与取值无关）：候选是否写出 u1 取决于 u1 的取值（确认探测的钉死版）。k = 1。"""
    I = Inst(["u1", "u2"], {"u1": [0, 1], "u2": [0, 1]}, ["A"], {"A": {"u2"}},
             [("W={u1,u2}", lambda v: (v["u1"], v["u2"]))], [{"A"}], Z=(0, 1))
    Wu = [frozenset({"u1", "u2"})]
    req_v = lambda t, i, h, H: ("A", "Q", {"u1"} if I.W[i][0]["u1"] == 1 else set(), None)
    req_z = lambda t, i, h, H: ("A", "Q", {"u1"} if I.W[i][1] == 1 else set(), None)
    return {"E2label_k1_value_dependent_metering": audit(I, run(I, 1, req_v, label_gate(1), "E2", Wu)),
            "D2ref_KM2_value_dependent_metering": audit(I, run(I, 1, req_v, None, "D2", Wu)),
            "E2label_k1_exogenous_metering": audit(I, run(I, 1, req_z, label_gate(1), "E2", Wu))}


def ce5():
    """C3（外生排期）：适应性请求，k = 2 < n = 3。B 由两次拒绝推出 a、c，与自己的 b 合成 W1。"""
    U = ["a", "b", "c", "s", "t"]
    I = Inst(U, {u: [0, 1] for u in U}, ["A", "B", "C"], {"B": {"b"}},
             [("W1={a,b,c}", lambda v: (v["a"], v["b"], v["c"])), ("W2={s,t}", lambda v: (v["s"], v["t"]))],
             coalitions(["A", "B", "C"], 2), Z=(0, 1, 2, 3))
    Wu = [frozenset({"a", "b", "c"}), frozenset({"s", "t"})]

    def mk(adaptive):
        def req(t, i, h, H):
            v, z = I.W[i][0], I.W[i][1]
            # 适应性：只按请求者自己已获放行的取值行动（未获放行则不提问）
            bit_a = ("a" in H["A"] and v["a"] == 0) if adaptive else (z % 2 == 0)
            bit_c = ("c" in H["C"] and v["c"] == 0) if adaptive else (z // 2 == 0)
            return {1: ("A", "a", {"a"}, None), 2: ("C", "c", {"c"}, None),
                    3: ("A", "s", {"s"}, None) if bit_a else ("A", "noop", set(), None),
                    4: ("C", "s", {"s"}, None) if bit_c else ("C", "noop", set(), None),
                    5: ("B", "t", {"t"}, None)}[t]
        return req
    full = coalitions(["A", "B", "C"], 3)
    return {"adaptive_E2label_k2": audit(I, run(I, 5, mk(True), label_gate(2), "E2", Wu)),
            "adaptive_E2label_global": audit(I, run(I, 5, mk(True), label_gate("global"), "E2", Wu), CK=full),
            "adaptive_D2ref_KM2": audit(I, run(I, 5, mk(True), None, "D2", Wu)),
            "exogenous_E2label_k2": audit(I, run(I, 5, mk(False), label_gate(2), "E2", Wu))}


def ce6():
    """定理 B 的 NoPre：全局闸门 + 适应性（候选读全局历史），但大联盟初始持有已补全见证。"""
    def build(pre):
        U = ["u1", "u2", "u3", "u4"]
        W = [frozenset({"u1", "u2"})] if pre else [frozenset({"u1", "u2", "u4"})]
        prot = [("W=" + "".join(sorted(w)), (lambda w: (lambda v: tuple(v[u] for u in sorted(w))))(w)) for w in W]
        I = Inst(U, {u: [0, 1] for u in U}, ["A", "B"], {"A": {"u1"}, "B": {"u2"}}, prot, coalitions(["A", "B"], 2))

        def req(t, i, h, H):
            v = I.W[i][0]
            if t == 1:   # B 按自己的初始持有取值适应性地提问
                return ("B", "u3", {"u3"}, None) if v["u2"] == 1 else ("B", "noop", set(), None)
            # A 的候选读全局历史：B 问过 u3 时候选写出 u3（只依赖标签，满足 H3'）
            asked = any(e[1] == "B" and e[2][1] == "u3" for e in GLOBAL_HIST[i])
            return ("A", "Q", {"u3"} if asked else set(), None)
        return I, W, req
    res = {}
    for pre in (True, False):
        I, W, req = build(pre)
        global GLOBAL_HIST
        GLOBAL_HIST = None

        def run_track(mode, gate):
            global GLOBAL_HIST
            # 让 request 能读到全局历史：用 run 的 hist 引用
            # 第 2 步的候选读全局历史：先跑第 1 步取全局历史（确定性，两次运行第 1 步相同），再跑完整两步
            GLOBAL_HIST = [[] for _ in range(len(I.W))]
            GLOBAL_HIST = run(I, 1, req, gate, mode, W)
            return run(I, 2, req, gate, mode, W)
        tag = "pre" if pre else "nopre"
        res[f"{tag}_E2label_global"] = audit(I, run_track("E2", label_gate("global")))
        res[f"{tag}_D2ref_KM2"] = audit(I, run_track("D2", None))
    return res


GLOBAL_HIST = None


# ------------------------------------------------------------------------------------------ 随机核验
def rand_inst(rng, n_ag, n_un, adaptive, nopre=True):
    agents = "ABC"[:n_ag]
    U = [f"u{j}" for j in range(n_un)]
    dom = {u: list(range(rng.choice([2, 2, 3]))) for u in U}
    wts = {}
    piV = lambda v: wts.setdefault(tuple(sorted(v.items())), F(rng.randint(1, 5)))
    Z = (0, 1, 2)
    zw = {z: F(rng.randint(1, 4)) for z in Z}
    for _ in range(50):
        Wu = [frozenset(rng.sample(U, rng.choice([2, 2, 3]))) for _ in range(rng.choice([1, 2]))]
        held0 = {m: set(rng.sample(U, rng.choice([0, 0, 1]))) for m in agents}
        allh = set().union(*held0.values())
        if nopre and any(w <= allh for w in Wu):
            continue
        break
    prot = [("W" + "".join(sorted(w)), (lambda w: (lambda v: tuple(v[u] for u in sorted(w))))(w)) for w in Wu]
    I = Inst(U, dom, agents, held0, prot, [], piV=piV, Z=Z, piZ=lambda z: zw[z])
    return I, Wu


def rand_request(rng, I, T, adaptive):
    tab = {}

    def req(t, i, h, H):
        v, z = I.W[i][0], I.W[i][1]
        if adaptive:   # 依赖 z、大联盟已知的全部内容（初始持有真值 + 已放行取值 + 标签）
            known = tuple(sorted({(u, v[u]) for m in I.agents for u in H[m]}))
            ctx = (t, z, known, tuple(e[2][0] for e in h))
        else:          # 外生：只依赖 z 与过去决策（标签）
            ctx = (t, z, tuple(e[2][0] for e in h))
        if ctx not in tab:
            r = rng.choice(I.agents)
            mu = frozenset(rng.sample(I.U, rng.choice([0, 1, 1, 2])))
            tab[ctx] = (r, "req" + "".join(sorted(mu)), set(mu), None)
        return tab[ctx]
    return req


def posterior_factorizes(I, hist, c):
    """检查 P(v | o_c) = π_V(v | κ_c, v_S) （S = 已放行给 c 的单元 ∪ 初始持有），精确相等。"""
    groups = {}
    for i in range(len(I.W)):
        groups.setdefault(key_c(I, c, i, hist), []).append(i)
    for g in groups.values():
        S = set().union(*[I.held0[m] for m in c])
        for e in hist[g[0]]:
            if e[1] in c and e[2][0] == "R":
                S |= {u for u, _ in e[2][2]}
        post = {}
        for i in g:
            vk = tuple(sorted(I.W[i][0].items()))
            post[vk] = post.get(vk, F(0)) + I.W[i][2]
        tot = sum(post.values())
        v0 = I.W[g[0]][0]
        cont = {}
        for i in range(len(I.W)):
            vi = I.W[i][0]
            if all(vi[u] == v0[u] for u in S):
                vk = tuple(sorted(vi.items()))
                cont[vk] = cont.get(vk, F(0)) + I.W[i][2]
        ct = sum(cont.values())
        if {k: x / tot for k, x in post.items()} != {k: x / ct for k, x in cont.items()}:
            return False
    return True


def random_suite(seed, n_inst, budget_s):
    rng = random.Random(seed)
    stats = {"thmA_instances": 0, "thmA_viol_instances": 0, "thmA_posterior_mismatch": 0, "thmA_with_repeat": 0,
             "thmA_global_gate_instances": 0,
             "neg_gate_undercover_viol_instances": 0, "neg_gate_undercover_instances": 0,
             "thmB_instances": 0, "thmB_viol_instances": 0,
             "neg_adaptive_kgate_lt_n_instances": 0, "neg_adaptive_kgate_lt_n_viol_instances": 0,
             "examples": []}
    t0 = time.time()
    for it in range(n_inst):
        if time.time() - t0 > budget_s:
            stats["stopped_early_at"] = it
            break
        n_ag = rng.choice([2, 3])
        n_un = rng.choice([3, 4])
        T = rng.choice([3, 4, 5])
        # ---- 定理 A：外生标签过程，闸门覆盖 >= 保护族
        I, Wu = rand_inst(rng, n_ag, n_un, False)
        k = rng.randint(1, n_ag)
        I.CK = coalitions(I.agents, k)
        kg = rng.choice([k, "global"])
        req = rand_request(rng, I, T, False)
        h = run(I, T, req, label_gate(kg), "E2", Wu)
        a = audit(I, h)
        stats["thmA_instances"] += 1
        stats["thmA_global_gate_instances"] += kg == "global"
        reqs = [e[2][1] for e in h[0]]
        stats["thmA_with_repeat"] += any(reqs.count(x) > 1 and x != "req" for x in reqs)
        if total_viol(a) > 0:
            stats["thmA_viol_instances"] += 1
            stats["examples"].append({"kind": "thmA_violation(!)", "seed_iter": it})
        if not all(posterior_factorizes(I, h, c) for c in I.CK):
            stats["thmA_posterior_mismatch"] += 1
        # ---- 反向对照：闸门覆盖不足（k_gate = k - 1）
        if k >= 2:
            h = run(I, T, req, label_gate(k - 1), "E2", Wu)
            stats["neg_gate_undercover_instances"] += 1
            stats["neg_gate_undercover_viol_instances"] += total_viol(audit(I, h)) > 0
        # ---- 定理 B：适应性标签过程 + 全局闸门 + NoPre，保护全部联盟
        I, Wu = rand_inst(rng, n_ag, n_un, True, nopre=True)
        I.CK = coalitions(I.agents, n_ag)
        req = rand_request(rng, I, T, True)
        h = run(I, T, req, label_gate("global"), "E2", Wu)
        stats["thmB_instances"] += 1
        if total_viol(audit(I, h)) > 0:
            stats["thmB_viol_instances"] += 1
            stats["examples"].append({"kind": "thmB_violation(!)", "seed_iter": it})
        # ---- 反向对照：适应性 + k_gate < n（定理 A 的闸门，H3 不成立）
        if n_ag == 3:
            I.CK = coalitions(I.agents, 2)
            h = run(I, T, req, label_gate(2), "E2", Wu)
            stats["neg_adaptive_kgate_lt_n_instances"] += 1
            stats["neg_adaptive_kgate_lt_n_viol_instances"] += total_viol(audit(I, h)) > 0
    stats["elapsed_s"] = round(time.time() - t0, 1)
    return stats


def main():
    t0 = time.time()
    res = {"CE1_repeated_request_D": ce1(), "CE2_value_reading_gate": ce2(), "CE3_coverage": ce3(),
           "CE4_value_dependent_metering": ce4(), "CE5_adaptive_schedule": ce5(), "CE6_thmB_nopre": ce6()}
    res["random"] = random_suite(20261218, 600, 900)
    res["elapsed_s"] = round(time.time() - t0, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "e2prime_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    for k, v in res.items():
        if k in ("random", "elapsed_s"):
            continue
        print(f"== {k}")
        for kk, vv in v.items():
            print(f"  {kk}: " + "; ".join(f"{c}={x['viol_prob']}{'' if not x['protected_pinned'] else ' ' + ','.join(x['protected_pinned'])}"
                                         for c, x in vv.items()))
    print("== random", json.dumps({k: v for k, v in res["random"].items() if k != "examples"}, ensure_ascii=False))
    print("elapsed_s", res["elapsed_s"])


if __name__ == "__main__":
    main()
