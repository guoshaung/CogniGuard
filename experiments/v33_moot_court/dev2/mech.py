"""v33 第二阶段：在实际执行信道（精确执行树）上测联盟合并增益。

问题：NONE 下单人本人反馈已经能恢复全部备忘录（gains.py），所以“合并是否必要”要在**每个单人都受保护**的机制下问。
比较两个都使用冻结 v29 CG-C 求解器的配置（不修改求解器）：
  CG-C(k=1)：只对单人视图施加资产上限与隐私约束（逐接收者保护）
  CG-C(k=2)：对 ≤2 人联盟视图施加（论文主配置）
两者都在 k=2 的统一评价器下审计（v29 evaluate_v2），并在执行树上计算：
  V(S | H_i)、V(S | H_i, H_j)、合并增益 V(S|H_i,H_j) − max{V(S|H_i), V(S|H_j)}；资产 T_full 同理；
  以及合并后超过阈值（S：max(τ, V1 先验)；资产：v29 cap）而单人都未超过的概率质量。
顺序：按种子轮转 E2、E4、E1、E3，单进程低优先级，CPU 上限 75 分钟，到上限即停并记录。
"""
from __future__ import annotations

import itertools
import json
import sys
import time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "offline"))
import memo_net as M  # noqa: E402
import offline_test as OT  # noqa: E402  (read-only reuse: run_arm, evaluator)
import gains as G  # noqa: E402

CPU_CAP = 75 * 60
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/dev2")


def view_stats(inst, trees, T, thr_fn):
    fin = trees[-1]
    keyf = lambda h, c: tuple((t, o) for t, (r, o) in enumerate(h) if r in c)  # noqa: E731
    out = {}
    views = [(0,), (1,), (2,)] + list(itertools.combinations(range(3), 2))
    post = {}
    for c in views:
        g = defaultdict(lambda: defaultdict(F))
        for (y, h), w in fin.items():
            g[keyf(h, c)][T(inst.worlds[y])] += w
        acc = F(0)
        pc = {}
        for k, d in g.items():
            z = sum(d.values())
            acc += max(d.values())
            pc[k] = (d, z)
        out[c] = acc
        post[c] = pc
    res = {}
    for i, j in itertools.combinations(range(3), 2):
        gain = out[(i, j)] - max(out[(i,)], out[(j,)])
        above = F(0)
        for (y, h), w in fin.items():
            tv = T(inst.worlds[y])
            thr = thr_fn(tv)
            def mx(c):
                d, z = post[c][keyf(h, c)]
                return max(d.values()) / z
            if mx((i, j)) > thr and mx((i,)) <= thr and mx((j,)) <= thr:
                above += w
        res["ABC"[i] + "ABC"[j]] = {"V_i": out[(i,)], "V_j": out[(j,)], "V_ij": out[(i, j)], "merge_gain": gain,
                                    "merge_only_above_thr": above}
    return res


def main():
    t0 = time.process_time()
    lo, hi = M.DEV_SEEDS
    order = [(s, e) for s in range(lo, hi + 1) for e in ("E2", "E4", "E1", "E3")]
    rows = []
    for seed, env in order:
        if time.process_time() - t0 > CPU_CAP:
            rows.append({"stopped_at_cap_before": [seed, env]})
            break
        inst2 = M.instance(seed, env, k=2)
        inst1 = M.instance(seed, env, k=1)
        X = inst2.X
        worlds, prior = inst2.worlds, inst2.I.prior
        pS = defaultdict(F)
        for y, p in prior.items():
            pS[inst2.sD(worlds[y])] += p
        thrS = max(G.TAU, max(pS.values()))
        pT = defaultdict(F)
        for y, p in prior.items():
            pT[M.TARGETS["T_full"](worlds[y])] += p
        capT = lambda v: min(max(G.THETA, pT[v]), G.LAM * pT[v])  # noqa: E731
        row = {"seed": seed, "env": env}
        for tag, inst in (("CGC_k2", inst2), ("CGC_k1", inst1)):
            c0 = time.process_time()
            rec, raw, st = OT.DX.run_arm(inst, "CG-C")
            cpu = time.process_time() - c0
            ev = OT.EV.evaluate_v2(inst2, raw["trees"], OT.A, OT.RP, None)     # always the k=2 evaluator
            row[tag] = {"cpu_s": round(cpu, 1), "rates": OT.DX.rates(raw["trees"]),
                        "eval_k2": {k: ev.get(k, 0.0) for k in ("R_exact", "R_C0.75x3:viol", "PVR", "R_abs0.9")},
                        "cur_above_cap": st.get("cur_above_cap", 0),
                        "S_views": {k: {a: str(b) for a, b in v.items()} for k, v in
                                    view_stats(inst2, raw["trees"], inst2.sD, lambda _: thrS).items()},
                        "T_views": {k: {a: str(b) for a, b in v.items()} for k, v in
                                    view_stats(inst2, raw["trees"], M.TARGETS["T_full"], capT).items()}}
        rows.append(row)
        print(seed, env, {t: (row[t]["cpu_s"], {k: round(v, 3) for k, v in row[t]["eval_k2"].items()},
                              {p: round(float(F(d["merge_gain"])), 3) for p, d in row[t]["S_views"].items()})
                          for t in ("CGC_k2", "CGC_k1")}, f"cpu={time.process_time() - t0:.0f}", flush=True)
        (HERE.parent / "results" / "dev2_mech.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    print("total cpu", round(time.process_time() - t0))


if __name__ == "__main__":
    main()
