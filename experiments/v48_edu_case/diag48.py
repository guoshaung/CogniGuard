"""V48 风险转移诊断（离线、精确分数；不改动任何既有结果）。

1. 逐轮信道：NONE / K-only(K2|IMM) / P-only(P|IMM) / J2|IMM / CG-C 在每一步对每个世界的输出分布。
2. 逐轮风险：对 L1、L2、L1+L2 三种攻击者视图，计算隐私 S 与资产 T_map、T_m1 的
   最大后验、Bayes 猜中率、互信息 I(·;视图)、期望超额 E[(max post − τ)+]、越界质量。
3. Blackwell 垃圾化：最终 L1+L2 视图信道 B 是否为 A 的后处理（LP 可行性）。
4. 约束活跃性（V41 引擎）：沿 CG-C 执行路径，在每个信息集分别求无约束 / 只 P / 只 K / 联合 的菜单最优值。
用法：python -B diag48.py [variant] seed...   variant ∈ main|noplan|noplan_practice1
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
from scipy.optimize import linprog  # noqa: E402

HERE = Path(__file__).resolve().parent
import run48 as RO  # noqa: E402
from run48_variant import VARS  # noqa: E402

C = RO.C
TAU = F(3, 4)
VIEWS = {"L1": (0,), "L2": (1,), "L1+L2": (0, 1)}
METHODS = ["NONE", "Static", "K2|IMM", "P|IMM", "J2|IMM", "CG-C"]


def fns(inst):
    return {"S": C.secret, "T_map": lambda w: (w["m1"], w["m2"]), "T_m1": lambda w: w["m1"]}


def H(p):
    return -sum(float(x) * math.log2(float(x)) for x in p if x)


def risk(inst, tree, coal):
    W = inst.worlds
    groups = defaultdict(lambda: defaultdict(F))
    for (y, h), w in tree.items():
        groups[tuple(o for r, o in h if r in coal)][y] += w
    out = {}
    for tid, tf in fns(inst).items():
        prior = defaultdict(F)
        for g in groups.values():
            for y, w in g.items():
                prior[tf(W[y])] += w
        guess = mx = exc = over = F(0)
        Hc = 0.0
        for g in groups.values():
            d = defaultdict(F)
            for y, w in g.items():
                d[tf(W[y])] += w
            z = sum(d.values())
            pm = max(d.values()) / z
            guess += max(d.values())
            mx = max(mx, pm)
            exc += z * max(F(0), pm - TAU)
            if pm > TAU:
                over += z
            Hc += float(z) * H([v / z for v in d.values()])
        out[tid] = {"max_post": mx, "bayes": guess, "MI_bits": round(H(prior.values()) - Hc, 6),
                    "exp_excess": exc, "over_mass": over}
    return out


def final_channel(inst, tree, coal):
    ch = defaultdict(lambda: defaultdict(F))
    for (y, h), w in tree.items():
        ch[y][tuple(o for r, o in h if r in coal)] += w / inst.I.prior[y]
    return ch


def is_garbling(A, B, ys):
    """exists Markov M with sum_v A[y][v] M[v][v'] = B[y][v'] for all y, v'."""
    va = sorted({v for y in ys for v in A[y]}, key=repr)
    vb = sorted({v for y in ys for v in B[y]}, key=repr)
    n = len(va) * len(vb)
    idx = lambda i, j: i * len(vb) + j  # noqa: E731
    Aeq, beq = [], []
    for i in range(len(va)):
        r = np.zeros(n)
        for j in range(len(vb)):
            r[idx(i, j)] = 1
        Aeq.append(r); beq.append(1.0)
    for y in ys:
        for j, vbj in enumerate(vb):
            r = np.zeros(n)
            for i, vai in enumerate(va):
                r[idx(i, j)] = float(A[y].get(vai, 0))
            Aeq.append(r); beq.append(float(B[y].get(vbj, 0)))
    res = linprog(np.zeros(n), A_eq=np.array(Aeq), b_eq=beq, bounds=(0, 1), method="highs")
    return res.status == 0


def step_channels(inst, trees):
    """per step t: P(output at t | world y), marginalised over history."""
    out = []
    for t in range(1, len(trees)):
        ch = defaultdict(lambda: defaultdict(F))
        for (y, h), w in trees[t].items():
            o = h[-1][1]
            lab = o[0] if o[0] == "X" else f"{o[0]}:{o[1]}"
            ch[y][lab] += w / inst.I.prior[y]
        out.append(ch)
    return out


# ------------------------------------------------------------------ constraint activity via V41 engine
def activity(snap):
    sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine")
    from experiments.v41_core_engine.engine.engine import Engine, Policy, Config
    pol = Policy("C", F(3, 4), F(3), True, None, True)
    E = {m: Engine(snap, pol, Config(mode=m, sel="IMMEDIATE", kappa=F(999, 1000)))
         for m in ("none", "prob", "comb", "joint")}
    tree = {(y, ()): snap.prior[y] for y in range(snap.W) if snap.prior[y] > 0}
    rows = []
    for t in range(len(snap.types)):
        r = snap.types[t][0]
        groups = defaultdict(dict)
        for nd, w in tree.items():
            y, hist = nd
            groups[snap.view_key((r,), y, hist)][nd] = w
        new = defaultdict(F)
        for kG in sorted(groups, key=repr):
            G = groups[kG]
            vals = {}
            for m, e in E.items():
                try:
                    items = e.menu(G, t)
                    vals[m] = max(it[3] for it in items)
                except Exception as ex:  # recorded
                    vals[m] = f"err:{type(ex).__name__}"
            it = E["joint"].choose(G, t)
            rows.append({"t": t, "requester": r, "mass": sum(G.values(), F(0)), "v_none": vals["none"],
                         "v_P": vals["prob"], "v_K": vals["comb"], "v_joint": vals["joint"], "chosen": it[0]})
            for (y, hist), w in G.items():
                for o, p in it[6].get(y, {}).items():
                    if p:
                        new[(y, hist + ((r, o),))] += w * p
        tree = dict(new)
    return rows


def ser(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {str(k): ser(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [ser(v) for v in x]
    return x


def one(seed, variant):
    req = None if variant == "main" else VARS[variant]
    inst = C.instance(seed, req=req)
    trees = {m: RO.run(inst, m) for m in METHODS}
    ys = [y for y in range(len(inst.worlds)) if inst.I.prior[y] > 0]
    out = {"seed": seed, "variant": variant, "steps": [], "garbling": {}, "channels": {}}
    for t in range(1, len(trees["NONE"])):
        row = {"t": t}
        for m in METHODS:
            row[m] = {vn: risk(inst, trees[m][t], c) for vn, c in VIEWS.items()}
        out["steps"].append(row)
    fc = {m: final_channel(inst, trees[m][-1], (0, 1)) for m in METHODS}
    for a, b in [("NONE", "K2|IMM"), ("NONE", "P|IMM"), ("NONE", "CG-C"), ("J2|IMM", "CG-C"), ("P|IMM", "CG-C"),
                 ("K2|IMM", "CG-C"), ("NONE", "Static"), ("Static", "K2|IMM")]:
        out["garbling"][f"{b} ⊑ {a}"] = is_garbling(fc[a], fc[b], ys)
    for m in METHODS:
        out["channels"][m] = step_channels(inst, trees[m])
    sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine")
    from experiments.v41_core_engine.engine.adapters import snapshot_from_old
    out["activity"] = activity(snapshot_from_old(inst))
    out["worlds"] = [dict(w) for w in inst.worlds]
    (HERE / "results" / "diag").mkdir(parents=True, exist_ok=True)
    (HERE / "results" / "diag" / f"diag_{variant}_{seed}.json").write_text(json.dumps(ser(out), indent=1, ensure_ascii=False))
    return out


if __name__ == "__main__":
    variant = sys.argv[1]
    for s in map(int, sys.argv[2:]):
        o = one(s, variant)
        print(s, variant, "garbling", o["garbling"], flush=True)
