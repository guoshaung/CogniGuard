"""CG 系列控制器（v29，待冻结）：KM-v2 可能性复核 + 资产取值后验上限 + 个人隐私后验上限。

上限（对每个 |c| ≤ k_comb 的联盟视图 c、c 的每个信息集 g、每个资产 T 的每个取值 v、每个输出 o）：
    P(T = v | g, o) ≤ cap(p0),   p0 = P(T = v | c 的初始授权背景格)
    CG-A: cap = max(θ, p0)
    CG-B: cap = min(1, λ·p0)           （cap ≥ 1 时无概率约束，只剩可能性层）
    CG-C: cap = min{max(θ, p0), λ·p0}
通用概率基线 GP-A / GP-B / GP-C：相同的上限，但**不做** KM-v2 可能性复核（不加 κ 行、认证不调用 k2_ok）。

设计要点（与 v27/v26 冻结实现的差别，全部在本文件内实现，不修改冻结文件）：
1. 上限定义在**资产取值集合** Y_v = {y : T(y) = v} 上（由实例的目标函数给出），不在编译见证集合上，
   所以多个世界、多条推出路径、多个最小见证对应同一取值时，概率质量自动合并。
2. 阈值锚定初始先验 p0，不使用当前份额；若某信息集的当前份额已超过上限（按归纳不应发生），抛出 InvariantError。
3. 精确认证在**最终执行信道**（候选 ∘ 运行时回退 ρ→X ∘ 后过滤）上进行，覆盖菜单中所有候选
   （完整释放 R、降级 D、拒绝 X、LP 随机化候选、L1 混合候选）：隐私后验 p_ok + KM-v2 k2_ok（CG 组）+ 资产上限 cap_ok。
4. LP 中加入与 cap_ok 相同的线性行（使 LP 候选按构造满足上限）；CG 组保留冻结实现的 κ 行（κ = 0.999），
   使 LP 解在 cap ≥ 1（CG-B）时仍满足可能性复核（Lemma 4）。

实现方式：在 `using(policy)` 上下文中替换 algos_fast.lp_rows、algos.build_lp、algos_fast._cert 三个模块函数，退出时恢复。
冻结模块的文件内容不变；`tests/test_cgc.py` 检查恢复与 J2 路径不受影响。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import contextlib  # noqa: E402
from collections import defaultdict  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
for p in (EXP / "v27" / "scale", EXP / "v27" / "cases", EXP / "v27" / "prereg", EXP / "v26_algo" / "impl"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import algos_fast as FA  # noqa: E402
import run_phase1 as RP  # noqa: E402
from km2 import init_key  # noqa: E402

A = FA.A
XOUT = FA.XOUT
_ORIG = {"lp_rows": FA.lp_rows, "build_lp": A.build_lp, "_cert": FA._cert, "km2_groups": A.km2_groups}


def km2_groups_gp(ctx, nodes, r):
    """GP arms only: the frozen menu refuses to continue once a KM-v2 reconstruction exists (CG arms never reach one).
    A generic probabilistic controller has no possibilistic layer, so such states are legitimate: clear the flag;
    already-reconstructed witnesses are in `pre` and are skipped by the κ rows."""
    return [(c, ik, wy, pre, False) for c, ik, wy, pre, _ in _ORIG["km2_groups"](ctx, nodes, r)]
_STATE = {"policy": None, "stats": None}


@dataclass(frozen=True)
class Policy:
    kind: str                      # "A" | "B" | "C"
    theta: F | None = None
    lam: F | None = None
    possibilistic: bool = True     # True: CG-*（保留 KM-v2 可能性复核）；False: GP-*（通用概率基线）
    kappa_rows: bool | None = None # LP 中是否保留冻结实现的 κ 行；None = 与 possibilistic 相同。
                                   # GP-*K（kappa_rows=True）与 CG-* 的 LP 行系统完全相同，只差认证中的 k2_ok，用于隔离可能性层的作用

    @property
    def name(self):
        kr = self.possibilistic if self.kappa_rows is None else self.kappa_rows
        return ("CG-" if self.possibilistic else "GP-") + self.kind + ("K" if (kr and not self.possibilistic) else "")

    def cap(self, p0):
        if self.kind == "A":
            return max(self.theta, p0)
        if self.kind == "B":
            return min(F(1), self.lam * p0)
        if self.kind == "C":
            return min(max(self.theta, p0), self.lam * p0)
        raise ValueError(self.kind)


class Stats(dict):
    def bump(self, k, n=1):
        self[k] = self.get(k, 0) + n


# ------------------------------------------------------------------------------------------------ asset value sets
def value_sets(inst):
    """[(tid, v, frozenset Y_v)] from the instance's KM-v2 target atoms ('tgt', tid, v) -> world sets."""
    out = []
    for a, ys in inst.M.atoms.items():
        if isinstance(a, tuple) and a and a[0] == "tgt":
            out.append((a[1], a[2], frozenset(ys)))
    if not out:
        raise A.InvariantError("instance has no asset target atoms: CG caps need the asset as a function of the world")
    return sorted(out, key=lambda t: (repr(t[0]), repr(t[1])))


def _ctx_cache(ctx):
    d = ctx.__dict__.setdefault("_v29", {})
    if "vsets" not in d:
        d["vsets"] = value_sets(ctx.inst)
        d["cells"] = {}
    return d


def p0_of(ctx, c, ik, Yv):
    d = _ctx_cache(ctx)
    key = (c, ik)
    if key not in d["cells"]:
        I = ctx.I
        d["cells"][key] = {y: I.prior[y] for y in I.Y if I.prior[y] > 0 and init_key(I, c, y) == ik}
    cell = d["cells"][key]
    z = sum(cell.values())
    return sum(w for y, w in cell.items() if y in Yv) / z


def cap_constraints(ctx, groups):
    """[(wy, Yv, cap)] for every group of every comb view containing the requester and every asset value with
    0 < p0 < 1 and cap < 1.  Raises InvariantError if a group's current share already exceeds its cap."""
    pol = _STATE["policy"]
    st = _STATE["stats"]
    out = []
    for c, ik, wy, pre, _ in groups:
        zg = sum(wy.values())
        for tid, v, Yv in _ctx_cache(ctx)["vsets"]:
            inter = [y for y in wy if y in Yv]
            if not inter:
                continue
            p0 = p0_of(ctx, c, ik, Yv)
            if p0 >= 1:
                continue                     # already known from the authorised background (not a new reconstruction)
            cap = pol.cap(p0)
            cur = sum(wy[y] for y in inter) / zg
            if cur > cap:
                if st is not None:
                    st.bump("cur_above_cap")
                raise A.InvariantError(f"current share {cur} above cap {cap} (view {c}, {tid}={v})")
            if cap >= 1:
                if st is not None:
                    st.bump("cap_ge_1_skipped")
                continue
            out.append((wy, Yv, cap))
    return out


# ------------------------------------------------------------------------------------------------ LP rows
def lp_rows_cg(ctx, G, r, allowed, U, cons, groups, kappa):
    pol = _STATE["policy"]
    kr = pol.possibilistic if pol.kappa_rows is None else pol.kappa_rows
    base_groups = groups if kr else None
    xs, idx, c, A_eq, A_ub, xrow, wrow = _ORIG["lp_rows"](ctx, G, r, allowed, U, cons, base_groups, kappa)
    if groups is None:
        return xs, idx, c, A_eq, A_ub, xrow, wrow
    outs = sorted({o for y in xs for o in allowed[y]}, key=repr)
    seen = set()
    for wy, Yv, cap in cap_constraints(ctx, groups):
        for o in outs:
            em = [y for y in wy if (y, o) in idx]
            if not any(y in Yv for y in em):
                continue
            row, wr = {}, {}
            for y in em:
                row[idx[(y, o)]] = wy[y] * ((1 if y in Yv else 0) - cap)
                wr[idx[(y, o)]] = wy[y]
            key = tuple(sorted(row.items()))
            if key in seen:
                continue
            seen.add(key)
            A_ub.append(row)
            xrow.append(o == XOUT)
            wrow.append((wr, "kappa"))
    return xs, idx, c, A_eq, A_ub, xrow, wrow


def build_lp_cg(ctx, G, r, allowed, U, cons, groups, kappa):
    xs, idx, c, A_eq_d, A_ub_d, _, _ = lp_rows_cg(ctx, G, r, allowed, U, cons, groups, kappa)
    n = len(idx)
    A_eq = [[d.get(j, F(0)) for j in range(n)] for d in A_eq_d]
    A_ub = [[d.get(j, F(0)) for j in range(n)] for d in A_ub_d]
    res = A.lp_max(c, A_ub, [F(0)] * len(A_ub), A_eq, [F(1)] * len(A_eq))
    if res is None:
        return None, (n, len(A_ub), 0)
    v, x = res
    mech = {y: {o: x[idx[(y, o)]] for o in allowed[y] if x[idx[(y, o)]] != 0} for y in xs}
    return (v, mech), (n, len(A_ub), 0)


# ------------------------------------------------------------------------------------------------ exact certification
def cap_ok(ctx, groups, chan):
    """exact asset-cap check of an executed channel: for every constraint (group, Y_v, cap) and every output o with
    positive probability in the group, P(Y_v | group, o) <= cap.  Zero-probability outputs carry no posterior."""
    for wy, Yv, cap in cap_constraints(ctx, groups):
        num, den = defaultdict(F), defaultdict(F)
        for y, w in wy.items():
            for o, p in chan[y].items():
                if p:
                    den[o] += w * p
                    if y in Yv:
                        num[o] += w * p
        for o, d in den.items():
            if num[o] > cap * d:
                return False, (o, cap)
    return True, None


def cert_cg(ctx, I, G, r, cons, groups, mech, cfg, useP, useK, v2):
    pol = _STATE["policy"]
    st = _STATE["stats"]
    useK2 = useK and pol.possibilistic
    ok, why, ex, cert = _ORIG["_cert"](ctx, I, G, r, cons, groups, mech, cfg, useP, useK2, v2 and useK2)
    if not ok:
        if st is not None:
            st.bump(f"cert_reject_{why}")
        return ok, why, ex, cert
    if groups is not None:
        ok2, _ = cap_ok(ctx, groups, cert)
        if not ok2:
            if st is not None:
                st.bump("cert_cap_reject")
            return False, "CAP", ex, cert
    return True, None, ex, cert


@contextlib.contextmanager
def using(policy, stats=None):
    if _STATE["policy"] is not None:
        raise RuntimeError("nested CG policy")
    _STATE["policy"], _STATE["stats"] = policy, stats
    FA.lp_rows, A.build_lp, FA._cert = lp_rows_cg, build_lp_cg, cert_cg
    if not policy.possibilistic:
        A.km2_groups = km2_groups_gp
    try:
        yield
    finally:
        FA.lp_rows, A.build_lp, FA._cert = _ORIG["lp_rows"], _ORIG["build_lp"], _ORIG["_cert"]
        A.km2_groups = _ORIG["km2_groups"]
        _STATE["policy"], _STATE["stats"] = None, None


def run(inst, policy, impl="fast"):
    """run one CG / GP arm (IMMEDIATE, joint: KM-v2 groups + privacy posterior rows).  Returns (rec, raw, stats)."""
    st = Stats()
    with using(policy, st):
        rec, raw = RP.run_method("J2|IMM", inst, impl)
    rec = dict(rec)
    rec["method"] = policy.name
    rec["policy"] = {"kind": policy.kind, "theta": str(policy.theta), "lam": str(policy.lam),
                     "possibilistic": policy.possibilistic}
    return rec, raw, st


MAIN = Policy("C", F(3, 4), F(3))
ARMS_CG = {"CG-A": Policy("A", F(3, 4), None), "CG-B": Policy("B", None, F(3)), "CG-C": MAIN}
ARMS_GP = {"GP-A": Policy("A", F(3, 4), None, False), "GP-B": Policy("B", None, F(3), False),
           "GP-C": Policy("C", F(3, 4), F(3), False)}
ARMS_GPK = {"GP-AK": Policy("A", F(3, 4), None, False, True), "GP-BK": Policy("B", None, F(3), False, True),
            "GP-CK": Policy("C", F(3, 4), F(3), False, True)}


def equiv_preconditions(inst):
    """per-instance check of the conditions of EQUIV_PROOF (GP-CK ≡ CG-C):
    (P1) every KM-v2 witness is a single asset-value atom ('tgt', T, v) registered as a world event;
    (P2) every Horn rule is valid in the world model (body true in y ⇒ head true in y), so closure adds nothing;
    (P3) the compiled family of each witness contains exactly the value set Y_v (LP rows coincide)."""
    M = inst.M
    p1 = all(len(ws) == 1 and isinstance(next(iter(ws)), tuple) and next(iter(ws))[0] == "tgt" for _, ws in M.wits)
    p2 = True
    for body, head in (M.rules or []):
        if head not in M.atoms or any(b not in M.atoms for b in body):
            p2 = False
            break
        both = frozenset.intersection(*[frozenset(M.atoms[b]) for b in body]) if body else frozenset(inst.I.Y)
        if not both <= frozenset(M.atoms[head]):
            p2 = False
            break
    ctx = A.Ctx(inst)
    p3 = True
    for wi, (_, ws) in enumerate(M.wits):
        a = next(iter(ws))
        Yv = frozenset(M.atoms.get(a, ()))
        fam = [YA for _, YA in ctx.comp[wi]]
        if Yv not in fam or any(not YA <= Yv for YA in fam):
            p3 = False
            break
    # (P5) no asset value has kappa < p0 < 1 in any comb-view initial cell (else the frozen kappa row can bind)
    I = inst.I
    p5 = True
    for c in I.views_comb:
        cells = defaultdict(dict)
        for y in I.Y:
            if I.prior[y] > 0:
                cells[init_key(I, c, y)][y] = I.prior[y]
        for wy in cells.values():
            z = sum(wy.values())
            for _, _, Yv in value_sets(inst):
                q = sum(w for y, w in wy.items() if y in Yv) / z
                if RP.KAPPA_MAIN < q < 1:
                    p5 = False
    return {"P1_value_atom_witnesses": p1, "P2_rules_valid": p2, "P3_compiled_family": p3, "P5_p0_le_kappa": p5,
            "n_witnesses": len(M.wits), "n_rules": len(M.rules or [])}
