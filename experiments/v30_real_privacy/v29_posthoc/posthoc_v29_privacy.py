"""v29 正式结果隐私现象的事后机制分析（只读；不重跑 v29 正式实验，不写入任何 v29 目录）。

输入（只读）：
  * v29 逐单位记录 results/formal/units_w*.jsonl（核对用）；
  * 仓库外受控目录中的执行树 .project/raw_v29/formal/<layer>/<seed>_<tau>/<arm>.pkl.gz；
  * 实例由冻结生成器按 (layer, seed, τ) 重建（run_v29.make_instance，纯函数，不写文件）。
对每个单位 × 方法重新计算（精确分数）：
  PVR_step   冻结定义（RP.p_prefixes）：某步某隐私联盟视图上 V1(后) > max(τ, V1(该视图上一步))，按叶质量；与记录值核对
  PVR_anch   锚定初始格：V1(后) > max(τ, V1(该视图初始格先验))
  PVR_type   只看"输出类型"（R/D/X/LP 标签 + 单元，去掉取值）的视图上的 PVR_step —— 纯决策观察信道
  first_*    首次违规步的步号与该步请求者输出类型（R/D/X）的质量分解
  bgS_*      隐私 Bayes 猜中（最坏视图，同 near_certainty.unit_metrics）：完整视图 / 只看类型视图
  out_*      各步输出类型质量
输出：只含聚合量与逐单位指标（种子为合成生成器编号），不含执行树。
用法： nice -n 19 <python> -B posthoc_v29_privacy.py [--limit N] [--layer A]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
V29 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v29-cgc/experiments/v29_cgc")
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v29/formal")
sys.path.insert(0, str(V29))
import run_v29 as R  # noqa: E402  (read-only use of make_instance)
from fengine import V1  # noqa: E402

ARMS = ["NONE", "K2|IMM", "P|IMM", "MOD", "J2|IMM", "CG-A", "CG-C", "GP-C"]
OUT = HERE / "results"


def otype(o):
    return o[0] if isinstance(o, tuple) and o else str(o)


def tkey(o):
    """type-only observation: output kind + unit (value / class removed)."""
    if isinstance(o, tuple) and len(o) >= 2 and o[0] in ("R", "D"):
        return (o[0], o[1])
    return (otype(o),)


def group(I, nodes, c, typeonly):
    g = defaultdict(dict)
    for nd, w in nodes.items():
        if not w:
            continue
        y, hist = nd
        obs = tuple((t, tkey(o) if typeonly else o) for t, (r, o) in enumerate(hist) if r in c)
        g[(tuple(I.K0[m][y] for m in c), obs)][nd] = w
    return g


def analyse(inst, trees):
    I = inst.I
    H = len(trees) - 1
    seq = inst.seq
    views = I.views_prob
    # initial-cell V1 per view
    init = {}
    for c in views:
        cells = defaultdict(lambda: defaultdict(F))
        for y in I.Y:
            if I.prior[y] > 0:
                cells[tuple(I.K0[m][y] for m in c)][y] += I.prior[y]
        for ik, wy in cells.items():
            init[(c, ik)] = V1(dict(wy), I.sec)
    res = {}
    for typeonly in (False, True):
        viol_step = defaultdict(set)    # t -> nodes at step t (violating prefix, stepwise)
        viol_anch = defaultdict(set)
        excess = {}                     # node at step t -> max stepwise excess V1(post) - thr (full view only)
        for t, ti in enumerate(seq):
            r = I.types[ti][0]
            for c in views:
                if r not in c:
                    continue
                pre = {k: I.agg(g) for k, g in group(I, trees[t], c, typeonly).items()}
                for k, g in group(I, trees[t + 1], c, typeonly).items():
                    cell, obs = k
                    kpre = (cell, tuple(e for e in obs if e[0] < t))
                    v = V1(I.agg(g), I.sec)
                    if v > I.thr(pre[kpre]):
                        viol_step[t + 1] |= set(g)
                        ex = v - I.thr(pre[kpre])
                        for nd in g:
                            excess[nd] = max(excess.get(nd, F(0)), ex)
                    if v > max(I.tau, init[(c, cell)]):
                        viol_anch[t + 1] |= set(g)
        tag = "type" if typeonly else "full"
        pv = F(0)
        pa = F(0)
        first = defaultdict(F)
        for nd, w in trees[H].items():
            if not w:
                continue
            y, hist = nd
            fs = next((j for j in range(1, H + 1) if (y, hist[:j]) in viol_step[j]), None)
            if fs is not None:
                pv += w
                if not typeonly:
                    first[f"first_step{fs}"] += w
                    first[f"first_out_{otype(hist[fs - 1][1])}"] += w
            if any((y, hist[:j]) in viol_anch[j] for j in range(1, H + 1)):
                pa += w
            if not typeonly:
                mx = max((excess.get((y, hist[:j]), F(0)) for j in range(1, H + 1)), default=F(0))
                for lab, mg in (("m001", F(1, 100)), ("m01", F(1, 10)), ("m025", F(1, 4))):
                    res[f"PVR_step_{lab}"] = res.get(f"PVR_step_{lab}", F(0)) + w * (mx > mg)
        res[f"PVR_step_{tag}"] = pv
        if not typeonly:
            for lab in ("m001", "m01", "m025"):
                res.setdefault(f"PVR_step_{lab}", F(0))
        res[f"PVR_anch_{tag}"] = pa
        if not typeonly:
            res.update(first)
        # Bayes guessing of secret, worst view (same rule as near_certainty.unit_metrics)
        best = None
        for c in views:
            post = sum((sum(g.values()) * V1(I.agg(g), I.sec) for g in group(I, trees[H], c, typeonly).values()),
                       F(0))
            cells = defaultdict(lambda: defaultdict(F))
            for y in I.Y:
                if I.prior[y] > 0:
                    cells[tuple(I.K0[m][y] for m in c)][y] += I.prior[y]
            prior = sum(sum(wy.values()) * V1(dict(wy), I.sec) for wy in cells.values())
            cand = (post - prior, post, prior)
            if best is None or cand[:2] > best[:2]:
                best = cand
        res[f"bgS_gain_{tag}"], res[f"bgS_post_{tag}"], res[f"bgS_prior_{tag}"] = best
    # output-type mass per step
    for t in range(1, H + 1):
        for nd, w in trees[t].items():
            if w:
                res[f"out_{otype(nd[1][t - 1][1])}"] = res.get(f"out_{otype(nd[1][t - 1][1])}", F(0)) + w / H
    res["H"] = H
    res["n_views"] = len(views)
    return {k: (float(v) if isinstance(v, F) else v) for k, v in res.items()}


def load_records():
    rec = {}
    for f in sorted((V29 / "results" / "formal").glob("units_w*.jsonl")):
        for line in f.read_text().splitlines():
            r = json.loads(line)
            if r["arm"] in ARMS:
                rec[(r["layer"], r["seed"], r["tau"], r["arm"])] = r
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="seeds per layer (0 = all)")
    ap.add_argument("--layers", default="A,ANF")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    rec = load_records()
    rows = []
    t0 = time.process_time()
    mism = 0
    for layer in a.layers.split(","):
        lo, hi = R.SEGMENTS[layer]
        seeds = list(range(lo, hi + 1))[: a.limit or None]
        for seed in seeds:
            for tau in R.TAUS:
                inst = R.make_instance(layer, seed, tau, False)
                tstr = f"{tau.numerator}-{tau.denominator}"
                for arm in ARMS:
                    p = RAW / layer / f"{seed}_{tstr}" / f"{arm.replace('|', '_')}.pkl.gz"
                    with gzip.open(p, "rb") as g:
                        trees = pickle.load(g)["trees"]
                    m = analyse(inst, trees)
                    r0 = rec[(layer, seed, str(tau), arm)]
                    pvr_rec = r0["eval_v2"]["PVR"]
                    if abs(pvr_rec - m["PVR_step_full"]) > 1e-9:
                        mism += 1
                    rows.append({"layer": layer, "seed": seed, "tau": str(tau), "arm": arm,
                                 "class": r0["class"], "n_worlds": r0["n_worlds"], "PVR_rec": pvr_rec,
                                 "bgS_gain_rec": r0["bayes"]["bgS_gain"], **m})
            if seed % 50 == 0:
                print(f"{layer} {seed} cpu={time.process_time() - t0:.0f}s mism={mism}", flush=True)
    keys = sorted({k for r in rows for k in r})
    lead = ["layer", "seed", "tau", "arm", "class", "n_worlds"]
    keys = lead + [k for k in keys if k not in lead]
    with gzip.open(OUT / "per_unit_posthoc.csv.gz", "wt", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, 0) for k in keys})
    summarize(rows, mism, time.process_time() - t0)


def cboot(vals_by_seed, reps=10000, rs=20261219):
    seeds = sorted(vals_by_seed)
    s = np.array([sum(vals_by_seed[x]) for x in seeds])
    n = np.array([len(vals_by_seed[x]) for x in seeds], float)
    rng = np.random.default_rng(rs)
    idx = rng.integers(0, len(seeds), size=(reps, len(seeds)))
    b = s[idx].sum(1) / n[idx].sum(1)
    return s.sum() / n.sum(), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def summarize(rows, mism, cpu):
    by = defaultdict(dict)
    for r in rows:
        by[(r["layer"], r["seed"], r["tau"])][r["arm"]] = r
    metrics = sorted({k for r in rows for k in r if k.startswith(("PVR_", "bgS_", "first_", "out_"))})
    # aggregate means
    with open(OUT / "posthoc_aggregate.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["layer", "arm", "metric", "n_units", "mean", "ci_lo", "ci_hi"])
        for layer in sorted({r["layer"] for r in rows}):
            for arm in ARMS:
                for m in metrics:
                    sv = defaultdict(list)
                    for (l2, seed, _), d in by.items():
                        if l2 == layer and arm in d:
                            sv[seed].append(float(d[arm].get(m, 0)))
                    est, lo, hi = cboot(sv)
                    w.writerow([layer, arm, m, sum(map(len, sv.values())), f"{est:.6f}", f"{lo:.6f}", f"{hi:.6f}"])
    # paired differences
    pairs = [("K2|IMM", "NONE"), ("CG-C", "J2|IMM"), ("CG-C", "CG-A"), ("CG-C", "P|IMM"), ("J2|IMM", "P|IMM"),
             ("CG-C", "GP-C"), ("MOD", "NONE"), ("P|IMM", "NONE")]
    with open(OUT / "posthoc_paired.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["layer", "stratum", "a", "b", "metric", "n_units", "diff", "ci_lo", "ci_hi"])
        for layer in sorted({r["layer"] for r in rows}):
            strata = [("all", lambda r: True)] + [
                (f"class={c}", (lambda r, c=c: r["class"] == c)) for c in sorted({r["class"] for r in rows})] + [
                (f"tau={t}", (lambda r, t=t: r["tau"] == t)) for t in sorted({r["tau"] for r in rows})]
            for sname, pred in strata:
                for a, b in pairs:
                    for m in metrics:
                        sv = defaultdict(list)
                        for (l2, seed, _), d in by.items():
                            if l2 == layer and a in d and b in d and pred(d[a]):
                                sv[seed].append(float(d[a].get(m, 0)) - float(d[b].get(m, 0)))
                        if not sv:
                            continue
                        est, lo, hi = cboot(sv, reps=2000 if sname != "all" else 10000)
                        w.writerow([layer, sname, a, b, m, sum(map(len, sv.values())), f"{est:.6f}", f"{lo:.6f}",
                                    f"{hi:.6f}"])
    meta = {"units": len(by), "rows": len(rows), "pvr_recompute_mismatch": mism, "cpu_s": round(cpu, 1)}
    (OUT / "posthoc_meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
