"""EduJoint（V29 主段 A）风险转移实例的并列解依赖检验（只读；不改冻结结果）。

V40 P0-2 记录：τ=3/4 时 154/928 个实例 CG-C 相对 J2|IMM 资产猜中率下降、属性猜中率上升（均未越界）。
这里在前 N 个这样的实例上，用 V41 引擎分别运行：
  CG-C、J2|IMM               ：标准并列规则（与 V41 一致）
  CG-C/privmin、J2/privmin   ：词典序并列规则——在每个信息集的全部效用最优输出中，选一步隐私 Bayes 猜中率最小者
                               （对 LP 候选解一个附加 LP：效用 ≥ v*，最小化一步猜中率的上图形式）
若 CG-C/privmin 的属性猜中率仍高于 J2（两种规则），说明转移不是求解器并列选择造成的（贪心意义下稳健）。
另记录每个实例的结构特征：属性先验猜中率 m、首个分歧信息集上知识上限与隐私约束是否同时活跃。
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
from scipy.optimize import linprog  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP / "v29_cgc"))
import run_v29 as RV  # noqa: E402  read-only
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine")
from experiments.v41_core_engine.engine.adapters import snapshot_from_old  # noqa: E402
from experiments.v41_core_engine.engine.engine import Engine, Policy, Config  # noqa: E402
from experiments.v41_core_engine.engine.instance import XOUT  # noqa: E402

POL_CG = Policy("C", F(3, 4), F(3), True, None, True)
POL_J2 = Policy("C", F(3, 4), F(3), True, True, False)
CFG = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000))


def one_step_bayes(inst, cons, mech):
    tot = F(0)
    for _, b in cons:
        outs = defaultdict(lambda: defaultdict(F))
        for y, w in b.items():
            for o, p in mech.get(y, {}).items():
                if p:
                    outs[o][inst.sec[y]] += w * p
        tot += sum(max(d.values()) for d in outs.values())
    return tot


class PrivMin(Engine):
    def choose(self, G, ti):
        items = self.menu(G, ti)
        vstar = max(it[3] for it in items)
        inst = self.inst
        r = inst.types[ti][0]
        cons = inst.priv_constraints(G, r)
        cands = []
        for it in items:
            if it[3] != vstar:
                continue
            mech = it[6] if it[0] == "LP" else it[4]
            cands.append((one_step_bayes(inst, cons, mech), it))
            if it[0] == "LP":
                alt = self._privmin_lp(G, ti, it[2], vstar, cons)
                if alt is not None:
                    cands.append((one_step_bayes(inst, cons, alt), it[:4] + (alt, it[5], alt)))
        return min(cands, key=lambda z: (z[0], {"X": 0, "R": 1, "D": 2, "LP": 3}[z[1][0]], z[1][1]))[1]

    def _privmin_lp(self, G, ti, u, vstar, cons):
        inst = self.inst
        base = inst.agg(G)
        groups = inst.km2_groups(G, inst.types[ti][0], self.st)
        prob, idx, allowed, xs, cap_cons = self.build_problem(G, ti, option_u=u, base=base, cons=cons, groups=groups,
                                                              useP=True, useK=True, v2=True)
        n = prob.n
        epi = []  # (group b, output o) -> epigraph var
        outs = sorted({o for y in xs for o in allowed[y]}, key=repr)
        for gi, (_, b) in enumerate(cons):
            for o in outs:
                if any((y, o) in idx for y in b):
                    epi.append((gi, o))
        N = n + len(epi)
        A, bub = [], []
        for row in prob.ub_rows:
            a = np.zeros(N)
            for j, v in row.items():
                a[j] = float(v)
            A.append(a); bub.append(0.0)
        a = np.zeros(N)
        for j, v in enumerate(prob.c):
            a[j] = -float(v)
        A.append(a); bub.append(-float(vstar) + 1e-12)
        for k, (gi, o) in enumerate(epi):
            b = cons[gi][1]
            for s in set(inst.sec[y] for y in b):
                a = np.zeros(N)
                a[n + k] = -1
                for y, w in b.items():
                    if inst.sec[y] == s and (y, o) in idx:
                        a[idx[(y, o)]] = float(w)
                A.append(a); bub.append(0.0)
        Aeq, beq = [], []
        for row in prob.eq_rows:
            a = np.zeros(N)
            for j, v in row.items():
                a[j] = float(v)
            Aeq.append(a); beq.append(1.0)
        cobj = np.zeros(N)
        cobj[n:] = 1
        res = linprog(cobj, A_ub=np.array(A), b_ub=bub, A_eq=np.array(Aeq), b_eq=beq,
                      bounds=[(0, 1)] * n + [(0, None)] * len(epi), method="highs")
        if res.status != 0:
            return None
        mech = {}
        for y in xs:
            ps = {o: F(max(res.x[idx[(y, o)]], 0)).limit_denominator(10 ** 6) for o in allowed[y]}
            z = sum(ps.values())
            mech[y] = {o: p / z for o, p in ps.items() if p}
        return mech


def to_old(old, trees):
    Y = list(old.I.Y)
    return [{(Y[y], h): w for (y, h), w in t.items()} for t in trees]


def metrics(old, trees):
    nm = RV.NC.unit_metrics(old, to_old(old, trees), RV.A)
    return {k: float(nm[k]) for k in ("bgS_post", "bgT_post", "bgS_prior")}


def run(seed):
    old = RV.make_instance("A", seed, F(3, 4), False)
    snap = snapshot_from_old(old)
    out = {"seed": seed}
    for name, cls, pol in (("CG-C", Engine, POL_CG), ("J2", Engine, POL_J2),
                           ("CG-C/privmin", PrivMin, POL_CG), ("J2/privmin", PrivMin, POL_J2)):
        res = cls(snap, pol, CFG).run()
        m = metrics(old, res["trees"])
        m["U"] = float(res["U_mean"])
        m["audit"] = {k: str(v) for k, v in res["safety"].items() if not isinstance(v, (dict, list))}
        out[name] = m
    return out


if __name__ == "__main__":
    seeds = json.load(open(sys.argv[1]))[: int(sys.argv[2])]
    rows = []
    for s in seeds:
        try:
            r = run(s)
        except Exception as e:  # recorded
            r = {"seed": s, "error": repr(e)[:300]}
        rows.append(r)
        print(s, {k: (round(v["bgS_post"], 4), round(v["bgT_post"], 4), round(v["U"], 4)) for k, v in r.items()
                  if isinstance(v, dict) and "bgS_post" in v}, r.get("error", ""), flush=True)
    (HERE / "results" / "diag" / "edujoint_transfer_tie.json").write_text(json.dumps(rows, indent=1))
