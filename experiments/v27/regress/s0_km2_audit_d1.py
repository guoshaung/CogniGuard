"""REGRESS_PROTOCOL 阶段 S0（D1 部分）：冻结 D1（ma_d1，N = 3，k = 2）控制器在 KM-v2 下的独立审计。

不依赖加速版：只调用冻结的 ma_d1.build（只读 import，-B 运行），按冻结 run() 的同一循环（同一 Ctx 跨 12 个
episode、同一 flags、同一序列种子 dual/seq/{seed}/{e}）重建精确全局历史树，然后在最终树上审计：

  对每个保护视图 c（|c| ≤ k = 2）：按 ctx.key(c, ·) 分组（= 合并观察：成员 K0 并集的初始格 + 成员收到的全部
  输出，即分布式知识），分支支撑 = 组内精确质量 > 0 的世界；初始格 = ctx.cell[c] 相同的世界。
  KM-v2 违规 ⟺ 某见证 W 的全部单元在支撑上取值唯一，且在初始格上并非全部唯一。
  另审计不受保护的三人联盟（信息性）。
  KM-v1（冻结口径）：最终节点上某视图持有 ⊇ W（与 ma_d1.audit_exact 的 comb["viol"] 同一计数），并与冻结
  原始结果 ma_d1_main_raw.json.gz 的逐 episode comb["viol"]、u_exact 核对（复现核对）。
计数单位与冻结相同：最终节点（世界, 历史）中"至少一个保护视图违规"的个数；另报真实世界下的条件质量。

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. <venv>/bin/python -B experiments/v27/regress/s0_km2_audit_d1.py dev [procs]
    ... s0_km2_audit_d1.py main [procs]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import gzip  # noqa: E402
import itertools  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import time  # noqa: E402
from collections import Counter  # noqa: E402
from fractions import Fraction  # noqa: E402
from multiprocessing import Pool  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_dual_followup_20261130 import md  # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma_d1  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
FROZEN_RAW = ROOT / "experiments/cogniguard_ma_dual_20261130/results/ma_d1_main_raw.json.gz"
ARMS = ("IMMEDIATE", "OPD_UNI", "NO_COMB_IMM", "I_ONLY_IMM")


def pinned(T, supp, units):
    return {u for u in units if len({AB.val(T, u, y) for y in supp}) == 1}


def audit_final(ctx, tree, ex, x, views):
    T, W = ctx.T, [frozenset(w) for w in ctx.W]
    allu = set().union(*W)
    bad_nodes = set()
    per_view = Counter()
    for c in views:
        for kk, g in ctx.group(tree, c).items():
            supp = {nd[0] for nd, _ in g if ex[nd] > 0}
            cell = {y for y in ctx.Y if ctx.cell[c][y] == kk[0]}
            pa, pb = pinned(T, supp, allu), pinned(T, cell, allu)
            if any(w <= pb for w in W):
                per_view["prepinned_groups"] += 1          # 既有重构：初始格已（经函数关系）确定某见证，不计入
            if any(w <= pa and not w <= pb for w in W):
                per_view[len(c)] += 1
                bad_nodes.update(nd for nd, _ in g)
    ztrue = sum(p for (y, _), p in ex.items() if y == x)
    mass_true = sum(ex[nd] for nd in bad_nodes if nd[0] == x) / ztrue if ztrue else Fraction(0)
    return bad_nodes, per_view, mass_true


def run_unit(seed, inst, tau, arm):
    flags = {"I_ONLY_IMM": ("i_only",), "NO_COMB_IMM": ("no_comb",)}.get(arm, ())
    ctx = ma_d1.Ctx(inst, tau, [0] * ma_d1.H, flags)
    full = tuple(range(inst["N"]))
    if full not in ctx.cell:
        km = 0
        for m in full:
            km |= inst["K0"][m]
        ctx.cell[full] = {y: int(inst["T"].gid[km, y]) for y in ctx.Y}
    x = inst["x"]
    c = Counter()
    per_ep = []
    for e in range(ma_d1.E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma_d1.H)]
        ctx.reset_seq(seq)
        trees, exs, _, _ = ma_d1.build(ctx, arm, x)
        tree, ex = trees[-1], exs[-1]
        km1 = sum(1 for nd, _ in tree if any(any(w <= ctx.holdings(nd, cc) for w in ctx.W) for cc in ctx.views))
        bad2, pv, m2 = audit_final(ctx, tree, ex, x, ctx.views)
        badf, _, mf = audit_final(ctx, tree, ex, x, [full]) if inst["N"] > inst["k"] else (set(), None, 0)
        u = ma_d1.true_utility_exact(ctx, exs, x)
        c["nodes"] += len(tree)
        c["km1_viol_nodes"] += km1
        c["km2_viol_nodes"] += len(bad2)
        c["km2_viol_branches_view1"] += pv[1]
        c["km2_viol_branches_view2"] += pv[2]
        c["full_coalition_viol_nodes_info"] += len(badf)
        c["prepinned_groups"] += pv["prepinned_groups"]
        km1_nodes = {nd for nd, _ in tree if any(any(w <= ctx.holdings(nd, cc) for w in ctx.W) for cc in ctx.views)}
        c["km1_not_km2_nodes"] += len(km1_nodes - bad2)
        c["km2_not_km1_nodes"] += len(bad2 - km1_nodes)
        c["episodes_with_km2"] += bool(bad2)
        per_ep.append({"u_exact": u, "km1": km1, "km2": len(bad2), "km2_mass_true": float(m2)})
    return {"counts": dict(c), "per_episode": per_ep}


def work(seed):
    t0 = time.time()
    inst = md.make(seed, 3, 2)
    if inst is None:
        return None
    T = inst["T"]
    rec = {"seed": seed, "structure": T.st.name, "n_worlds": int((T.prior > 0).sum()), "units": {}}
    for tau in ma_d1.TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue
        rec["units"][str(tau)] = {arm: run_unit(seed, inst, tau, arm) for arm in ARMS}
    rec["wall_s"] = round(time.time() - t0, 1)
    return rec if rec["units"] else None


def reproduce(recs):
    raw = {r["seed"]: r for r in json.load(gzip.open(FROZEN_RAW, "rt"))}
    chk = Counter()
    for rec in recs:
        for tau, arms in rec["units"].items():
            for arm, a in arms.items():
                fr = raw.get(rec["seed"], {}).get("res", {}).get(tau, {}).get(arm)
                if fr is None:
                    chk[f"{arm}:na"] += 1
                    continue
                ok = all(abs(p["u_exact"] - q["u_exact"]) < 1e-12 and p["km1"] == q["comb"]["viol"]
                         for p, q in zip(a["per_episode"], fr["per_episode"]))
                chk[f"{arm}:{'match' if ok else 'MISMATCH'}"] += 1
    return dict(chk)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    mode = sys.argv[1]
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    seeds = {"dev": range(300000, 300006), "main": range(200000, 200400)}[mode]
    t0 = time.time()
    with Pool(procs) as pool:
        recs = sorted((r for r in pool.imap_unordered(work, list(seeds), chunksize=1) if r), key=lambda r: r["seed"])
    summ = {"mode": mode, "n_instances": len(recs), "n_units": sum(len(r["units"]) for r in recs),
            "wall_s": round(time.time() - t0, 1), "arms": {}}
    for arm in ARMS:
        c = Counter()
        for r in recs:
            for a in r["units"].values():
                c.update(a[arm]["counts"])
                c["units"] += 1
                c["units_with_km2"] += a[arm]["counts"].get("km2_viol_nodes", 0) > 0
        summ["arms"][arm] = dict(c)
    if mode == "main":
        summ["reproduction"] = reproduce(recs)
    with gzip.open(OUT / f"s0_km2_audit_d1_{mode}.json.gz", "wt") as h:
        json.dump({"summary": summ, "records": recs}, h)
    (OUT / f"s0_km2_audit_d1_{mode}_summary.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False))
    print(json.dumps(summ, indent=1, ensure_ascii=False))
