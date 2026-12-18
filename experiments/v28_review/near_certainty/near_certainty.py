"""v28 审查（事后分析，非预注册）：EduJoint v27 第一阶段的近确定性风险分布，知识资产与个人隐私分开。

只读：正式原始轨迹（raw_v27/phase1 的逐步执行树 trees[0..H]），实例用 run_phase1.make_instance 确定性重建。
不重跑任何方法、不改任何已有文件。单进程，建议 `nice -n 19`。

逐叶（= 一条完整交互轨迹，权重 = 先验 × 机制概率）计算：
  * U_l      ：轨迹逐步释放得分均值（R=1, D=beta, X=0；与正式 U_b 同定义，属代理效用）
  * K_l^θ    ：存在步 t、组合视图 c（|c|≤k_comb）、知识资产目标 T，使该叶在 t 步前缀所在信息集上 MAP_T ≥ θ，
               且该视图初始格上 MAP_T < θ（"新增"风险）。θ=1 即确定性重构（应与 KM-v2 事件一致）。
  * Kf_l^θ   ：同上但只看最终步 t=H（与 v27 GUESS_ANALYSIS 的最终分支口径一致）
  * P_l^θ    ：同上，对个人隐私秘密 S、隐私视图（|c|≤k_prob）
  * Pf_l     ：正式隐私越界（任一前缀落在 V1(post) > max(τ, V1(pre)) 的信息集上；与 run_phase1.p_prefixes 同逻辑）
单位层汇总（Σ_l w_l·…）：SU、SSU_formal = Σ w U (1−K^1)(1−Pf)、SSU_θ = Σ w U (1−K^θ)(1−P^θ)、风险质量等。
另输出逐目标最坏视图的最优猜测成功率（先验 / 后验）。

运行（v28-review 工作树根目录）：
    nice -n 19 env PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B \
        experiments/v28_review/near_certainty/near_certainty.py [--limit N]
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

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v27" / "scale"))
sys.path.insert(0, str(EXP / "v27" / "cases"))
sys.path.insert(0, str(EXP / "v27" / "prereg"))
import algos_fast as FA  # noqa: E402
import run_phase1 as RP  # noqa: E402
from km2 import km2_key  # noqa: E402

UNITS = EXP / "v27" / "prereg" / "results" / "phase1" / "units.jsonl.gz"
OUT = HERE / "results"
METHODS = ("J2|IMM", "J2|OPD", "K2|IMM", "J1|IMM", "J1|OPD", "MOD", "P|IMM", "NONE")
THETAS = (F(3, 4), F(9, 10), F(95, 100), F(99, 100), F(999, 1000), F(1))
TN = ("75", "90", "95", "99", "999", "1")


def target_partition(inst):
    out = defaultdict(dict)
    for a, ys in inst.M.atoms.items():
        if isinstance(a, tuple) and a and a[0] == "tgt":
            for y in ys:
                out[a[1]][y] = a[2]
    return out


def map_of(wy, part):
    z = sum(wy.values())
    pv = defaultdict(F)
    for y, w in wy.items():
        pv[part[y]] += w
    return max(pv.values()) / z


def unit_metrics(inst, trees, A):
    I = inst.I
    H = len(trees) - 1
    tp = target_partition(inst)
    sec = I.sec
    # ---- initial-cell MAP per (view, initial key) for each target / secret
    init_t = {}
    for c in I.views_comb:
        cells = defaultdict(lambda: defaultdict(F))
        for y in I.Y:
            if I.prior[y] > 0:
                cells[km2_key(I, c, (y, ()))[0]][y] += I.prior[y]
        for ik, wy in cells.items():
            for tid, part in tp.items():
                init_t[(c, ik, tid)] = map_of(wy, part)
    init_s = {}
    for c in I.views_prob:
        cells = defaultdict(lambda: defaultdict(F))
        for y in I.Y:
            if I.prior[y] > 0:
                cells[I.key(c, (y, ()))[0]][y] += I.prior[y]
        for ik, wy in cells.items():
            init_s[(c, ik)] = map_of(wy, sec)
    # ---- per step: node -> max over (view, target) of "new" MAP level index; same for secret
    # level(m, pre) = number of thetas th with m >= th and pre < th  -> store per theta booleans as bitmask
    node_k = [dict() for _ in range(H + 1)]
    node_s = [dict() for _ in range(H + 1)]
    # final-branch guessing (worst view per target)
    bg_post_t = {tid: {} for tid in tp}
    bg_prior_t = {tid: {} for tid in tp}
    bg_post_s, bg_prior_s = {}, {}
    hc_mass_view_t = defaultdict(lambda: defaultdict(F))   # (theta) -> view -> mass of final branches new>=theta
    for t in range(1, H + 1):
        tree = trees[t]
        for c in I.views_comb:
            gr = defaultdict(dict)
            for nd, w in tree.items():
                if w:
                    gr[km2_key(I, c, nd)][nd] = w
            for k, g in gr.items():
                wy = I.agg(g)
                z = sum(wy.values())
                mask = 0
                for tid, part in tp.items():
                    m = map_of(wy, part)
                    pre = init_t[(c, k[0], tid)]
                    for i, th in enumerate(THETAS):
                        if m >= th and pre < th:
                            mask |= 1 << i
                            if t == H:
                                hc_mass_view_t[(tid, i)][c] += z
                    if t == H:
                        bg_post_t[tid][c] = bg_post_t[tid].get(c, F(0)) + z * m
                if mask:
                    for nd in g:
                        node_k[t][nd] = node_k[t].get(nd, 0) | mask
        for c in I.views_prob:
            gr = defaultdict(dict)
            for nd, w in tree.items():
                if w:
                    gr[I.key(c, nd)][nd] = w
            for k, g in gr.items():
                wy = I.agg(g)
                z = sum(wy.values())
                m = map_of(wy, sec)
                pre = init_s[(c, k[0])]
                mask = 0
                for i, th in enumerate(THETAS):
                    if m >= th and pre < th:
                        mask |= 1 << i
                if mask:
                    for nd in g:
                        node_s[t][nd] = node_s[t].get(nd, 0) | mask
                if t == H:
                    bg_post_s[c] = bg_post_s.get(c, F(0)) + z * m
    # prior guessing per view
    for c in I.views_comb:
        cells = defaultdict(lambda: defaultdict(F))
        for y in I.Y:
            if I.prior[y] > 0:
                cells[km2_key(I, c, (y, ()))[0]][y] += I.prior[y]
        for tid, part in tp.items():
            bg_prior_t[tid][c] = sum(sum(wy.values()) * map_of(wy, part) for wy in cells.values())
    for c in I.views_prob:
        cells = defaultdict(lambda: defaultdict(F))
        for y in I.Y:
            if I.prior[y] > 0:
                cells[I.key(c, (y, ()))[0]][y] += I.prior[y]
        bg_prior_s[c] = sum(sum(wy.values()) * map_of(wy, sec) for wy in cells.values())
    # formal privacy-violating prefixes
    _, pf = RP.p_prefixes(I, trees, inst.seq, I.views_prob)
    # ---- leaves
    nth = len(THETAS)
    agg = defaultdict(F)
    exist = defaultdict(bool)
    for nd, w in trees[H].items():
        if not w:
            continue
        y, hist = nd
        u = sum(A.U_eta(I, o, None) for _, o in hist) / H
        kev = 0
        sev = 0
        for t in range(1, H + 1):
            pn = (y, hist[:t])
            kev |= node_k[t].get(pn, 0)
            sev |= node_s[t].get(pn, 0)
        kfin = node_k[H].get(nd, 0)
        sfin = node_s[H].get(nd, 0)
        pform = any((y, hist[:j]) in pf for j in range(1, H + 1))
        agg["SU"] += w * u
        agg["Pf"] += w * pform
        for i in range(nth):
            kb, sb = bool(kev >> i & 1), bool(sev >> i & 1)
            agg[f"K{TN[i]}"] += w * kb
            agg[f"Kfin{TN[i]}"] += w * bool(kfin >> i & 1)
            agg[f"P{TN[i]}"] += w * sb
            agg[f"Pfin{TN[i]}"] += w * bool(sfin >> i & 1)
            agg[f"SSU{TN[i]}"] += w * u * (not kb) * (not sb)
            agg[f"SSUk{TN[i]}"] += w * u * (not kb) * (not pform)   # asset at theta, privacy formal
            exist[f"K{TN[i]}"] |= kb
            exist[f"P{TN[i]}"] |= sb
        agg["SSU_formal"] += w * u * (not (kev >> (nth - 1) & 1)) * (not pform)
        agg["SSU_noK"] += w * u * (not pform)
        agg["SSU_noP"] += w * u * (not (kev >> (nth - 1) & 1))
    tot = sum(w for w in trees[H].values())
    assert tot == 1, tot
    out = {k: float(v) for k, v in agg.items()}
    out.update({f"ex_{k}": int(v) for k, v in exist.items()})
    # worst-view guessing: target-equal-weight mean of worst-view (by gain) quantities, and max over targets
    gains, posts, priors = [], [], []
    for tid in tp:
        best = max(I.views_comb, key=lambda c: (bg_post_t[tid][c] - bg_prior_t[tid][c], bg_post_t[tid][c]))
        posts.append(bg_post_t[tid][best])
        priors.append(bg_prior_t[tid][best])
        gains.append(bg_post_t[tid][best] - bg_prior_t[tid][best])
    n = len(tp)
    out["bgT_post"] = float(sum(posts) / n)
    out["bgT_prior"] = float(sum(priors) / n)
    out["bgT_gain"] = float(sum(gains) / n)
    out["bgT_ratio"] = float(sum(p / q for p, q in zip(posts, priors)) / n)
    out["bgT_post_max"] = float(max(posts))
    for i in range(nth):
        # worst single view mass (max over views) averaged over targets, vs. union over views (= K_fin above)
        out[f"hcT_worstview{TN[i]}"] = float(sum(max(hc_mass_view_t[(tid, i)].values(), default=F(0)) for tid in tp) / n)
    bs = max(I.views_prob, key=lambda c: (bg_post_s[c] - bg_prior_s[c], bg_post_s[c]))
    out["bgS_post"] = float(bg_post_s[bs])
    out["bgS_prior"] = float(bg_prior_s[bs])
    out["bgS_gain"] = float(bg_post_s[bs] - bg_prior_s[bs])
    out["bgS_ratio"] = float(bg_post_s[bs] / bg_prior_s[bs])
    out["n_targets"] = n
    out["H"] = H
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    units, recs = [], {}
    with gzip.open(UNITS, "rt") as fh:
        for line in fh:
            d = json.loads(line)
            if d.get("dry"):
                continue
            if d["method"] == "_unit":
                units.append(d)
            elif d["method"] in METHODS:
                recs[(d["layer"], d["seed"], d["tau"], d["method"])] = d
    units.sort(key=lambda d: (d["layer"], d["seed"], d["tau"]))
    if args.limit:
        units = units[:args.limit]
    A = FA.A
    c0, t0 = time.process_time(), time.time()
    rows = []
    mism = defaultdict(int)
    for i, u in enumerate(units):
        lay, seed, tau = u["layer"], u["seed"], u["tau"]
        inst, _ = RP.make_instance(lay, seed, F(tau), False)
        for m in METHODS:
            key = (lay, seed, tau, m)
            if key not in recs:
                continue
            with gzip.open(RP.raw_path("phase1", lay, seed, F(tau), m), "rb") as fh:
                raw = pickle.load(fh)
            r = unit_metrics(inst, raw["trees"], A)
            rec = recs[key]
            # consistency with the formal record
            if (r["K1"] > 0) != (F(rec["km2_mass"]) > 0):
                mism["K1_vs_km2_mass"] += 1
            if abs(r["Pf"] - float(F(rec["p_mass"]))) > 1e-9 and rec["p_mass"] is not None:
                mism["Pf_vs_p_mass"] += 1
            if abs(r["SU"] - float(F(rec["U_b"]))) > 1e-9:
                mism["SU_vs_U_b"] += 1
            row = {"layer": lay, "seed": seed, "tau": tau, "method": m, "class": u["class"], "asset": u["asset"],
                   "excluded": int(bool(u["excluded"])), "km2_mass": float(F(rec["km2_mass"])),
                   "p_mass": float(F(rec["p_mass"])), "CU_b": float(F(rec["CU_b"])), "JTS_b": float(F(rec["JTS_b"]))}
            row.update(r)
            rows.append(row)
        if (i + 1) % 250 == 0:
            print(f"{i + 1}/{len(units)} cpu={time.process_time() - c0:.0f}s wall={time.time() - t0:.0f}s", flush=True)
    with gzip.open(OUT / "per_unit.csv.gz", "wt", newline="") as fh:
        keys = []
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        w = csv.DictWriter(fh, fieldnames=keys, restval=0)
        w.writeheader()
        w.writerows(rows)
    meta = {"units": len(units), "rows": len(rows), "cpu_s": time.process_time() - c0, "wall_s": time.time() - t0,
            "mismatch_vs_formal": dict(mism), "thetas": [str(t) for t in THETAS],
            "note": "v28 事后分析（非预注册）；只重建实例、读最终与逐步执行树，未重跑任何方法"}
    (OUT / "run_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
