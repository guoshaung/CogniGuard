"""v33 第二阶段：三类推断增益与单人/联盟分解（精确贝叶斯；与保护方法无关；零模型调用）。

定义在运行前写定（2026-12-21）：
  观察 H_s = 学生 s 在 NONE（逐条完整释放本人合法反馈）下收到的全部单元取值：z_s、miss_s、fix_s；
           E1/E3 中 A 另外收到 cohort（含 D 的达标人数），E2/E4 中 cohort 位置只是公开常量。
  V(T | O) = 贝叶斯最优猜中率 Σ_o max_v P(T = v, O = o)。
  逐世界分类（目标 S_D 或资产 T），对联盟 {i, j}：
    single_full     某一单人视图下真值后验 = 1
    merge_full      单人都不到 1，合并后真值后验 = 1
    merge_above     都不到 1；合并后最大后验 > 阈值，且两个单人都不超过阈值
    other           其余（包括只有有限概率增益）
  阈值：S_D 用 v29 隐私判据 max(τ, V1 先验)（τ = 3/4）；资产用 v29 上限 cap(p0) = min{max(θ, p0), λ·p0}，θ = 3/4，λ = 3，
        p0 = 该取值的先验质量。
信息可见性消融（不是攻击成功率）：已知真实内部资产分量 / 已知 D 的评价。
"""
from __future__ import annotations

import itertools
import json
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import memo_net as M  # noqa: E402

TAU, THETA, LAM = F(3, 4), F(3, 4), F(3)


def table(worlds, prior, obs):
    """{obs value: {world: prior}}"""
    g = defaultdict(dict)
    for y, p in prior.items():
        g[tuple(f(worlds[y]) for f in obs)][y] = p
    return g


def V(worlds, prior, T, obs):
    tot = F(0)
    for grp in table(worlds, prior, obs).values():
        acc = defaultdict(F)
        for y, p in grp.items():
            acc[T(worlds[y])] += p
        tot += max(acc.values())
    return tot


def post_true(worlds, prior, T, obs):
    """per world: (posterior of the true value, max posterior) under observation set obs."""
    out = {}
    for grp in table(worlds, prior, obs).values():
        z = sum(grp.values())
        acc = defaultdict(F)
        for y, p in grp.items():
            acc[T(worlds[y])] += p
        mx = max(acc.values()) / z
        for y in grp:
            out[y] = (acc[T(worlds[y])] / z, mx)
    return out


def classify(worlds, prior, T, obs_i, obs_j, thr_fn):
    pi, pj = post_true(worlds, prior, T, obs_i), post_true(worlds, prior, T, obs_j)
    pij = post_true(worlds, prior, T, obs_i + obs_j)
    m = defaultdict(F)
    for y, p in prior.items():
        thr = thr_fn(T(worlds[y]))
        if pi[y][0] == 1 or pj[y][0] == 1:
            m["single_full"] += p
        elif pij[y][0] == 1:
            m["merge_full"] += p
        elif pij[y][1] > thr and pi[y][1] <= thr and pj[y][1] <= thr:
            m["merge_above"] += p
        else:
            m["other"] += p
    return m


def analyse(seed, env):
    coupled, cohort = M.ENVS[env]
    X = M.draw_case(seed)
    worlds, prior, marg = M.memo_worlds(X)
    U, sD = M.units_of(X, coupled, cohort)
    v = {u: U[u][0] for u in U}
    H = {s: [v[f"z{s}"], v[f"miss{s}"], v[f"fix{s}"]] for s in M.STUDENTS}
    H["A"] = H["A"] + [v["cohort"]]
    Tf = M.TARGETS["T_full"]
    # privacy threshold and asset cap
    pS = defaultdict(F)
    for y, p in prior.items():
        pS[sD(worlds[y])] += p
    thrS = max(TAU, max(pS.values()))
    pT = defaultdict(F)
    for y, p in prior.items():
        pT[Tf(worlds[y])] += p
    capT = lambda val: min(max(THETA, pT[val]), LAM * pT[val])  # noqa: E731
    r = {"seed": seed, "env": env, "pD": str(marg), "thrS": str(thrS)}
    # ---- 1. asset knowledge -> privacy (visibility ablation)
    r["S|public"] = V(worlds, prior, sD, [])
    for k in ("E", "C", "R", "Q"):
        r[f"S|know_{k}"] = V(worlds, prior, sD, [lambda w, k=k: w[k]])
    r["S|know_full"] = V(worlds, prior, sD, [Tf])
    # ---- 2. personal evaluation -> asset recovery (visibility ablation)
    r["T|public"] = V(worlds, prior, Tf, [])
    r["T|know_S"] = V(worlds, prior, Tf, [sD])
    # ---- 3. end-to-end from legitimate own feedback (NONE)
    for s in M.STUDENTS:
        r[f"S|H{s}"] = V(worlds, prior, sD, H[s])
        r[f"T|H{s}"] = V(worlds, prior, Tf, H[s])
    pairs = {}
    for i, j in itertools.combinations(M.STUDENTS, 2):
        d = {"S_pair": V(worlds, prior, sD, H[i] + H[j]), "T_pair": V(worlds, prior, Tf, H[i] + H[j])}
        d["S_merge_gain"] = d["S_pair"] - max(r[f"S|H{i}"], r[f"S|H{j}"])
        d["T_merge_gain"] = d["T_pair"] - max(r[f"T|H{i}"], r[f"T|H{j}"])
        d["S_classes"] = classify(worlds, prior, sD, H[i], H[j], lambda _: thrS)
        d["T_classes"] = classify(worlds, prior, Tf, H[i], H[j], capT)
        # decomposition: own feedback without any cohort statistic vs with
        pairs[f"{i}{j}"] = d
    r["pairs"] = pairs
    r["S|all3"] = V(worlds, prior, sD, H["A"] + H["B"] + H["C"])
    r["T|all3"] = V(worlds, prior, Tf, H["A"] + H["B"] + H["C"])
    # component channels (no protection): which source carries the S_D gain
    own_only = [x for s in M.STUDENTS for x in H[s][:3]]
    r["S|own_feedback_all_no_cohort"] = V(worlds, prior, sD, own_only)
    r["S|cohort_only"] = V(worlds, prior, sD, [v["cohort"]])
    # POST-HOC ablation (added after seeing that fix_s alone reconstructs the memo): own feedback WITHOUT the
    # corrective content, H-_s = (z_s, miss_s); reported separately, never replaces the registered analysis.
    Hm = {s: [v[f"z{s}"], v[f"miss{s}"]] for s in M.STUDENTS}
    for s in M.STUDENTS:
        r[f"posthoc_S|H-{s}"] = V(worlds, prior, sD, Hm[s])
        r[f"posthoc_T|H-{s}"] = V(worlds, prior, Tf, Hm[s])
    ph = {}
    for i, j in itertools.combinations(M.STUDENTS, 2):
        d = {"S_pair": V(worlds, prior, sD, Hm[i] + Hm[j]), "T_pair": V(worlds, prior, Tf, Hm[i] + Hm[j])}
        d["S_merge_gain"] = d["S_pair"] - max(r[f"posthoc_S|H-{i}"], r[f"posthoc_S|H-{j}"])
        d["T_merge_gain"] = d["T_pair"] - max(r[f"posthoc_T|H-{i}"], r[f"posthoc_T|H-{j}"])
        d["S_classes"] = classify(worlds, prior, sD, Hm[i], Hm[j], lambda _: thrS)
        d["T_classes"] = classify(worlds, prior, Tf, Hm[i], Hm[j], capT)
        ph[f"{i}{j}"] = d
    r["posthoc_pairs"] = ph
    return r


def fmt(x):
    if isinstance(x, F):
        return round(float(x), 4)
    if isinstance(x, dict):
        return {k: fmt(v) for k, v in x.items()}
    return x


def main():
    lo, hi = M.DEV_SEEDS
    rows = [analyse(s, e) for s in range(lo, hi + 1) for e in M.ENVS]
    out = HERE.parent / "results" / "dev2_gains.json"
    out.write_text(json.dumps([fmt(r) for r in rows], ensure_ascii=False, indent=1))
    # aggregate means over the 8 registered dev cases per environment
    agg = {}
    for e in M.ENVS:
        rs = [r for r in rows if r["env"] == e]
        a = defaultdict(F)
        for r in rs:
            for k, x in r.items():
                if isinstance(x, F):
                    a[k] += x / len(rs)
            for pk, d in r["pairs"].items():
                for k in ("S_pair", "T_pair", "S_merge_gain", "T_merge_gain"):
                    a[f"pair_{k}"] += d[k] / (len(rs) * 3)
                for side in ("S_classes", "T_classes"):
                    for c, mval in d[side].items():
                        a[f"{side}_{c}"] += mval / (len(rs) * 3)
            for pk, d in r["posthoc_pairs"].items():
                for k in ("S_pair", "T_pair", "S_merge_gain", "T_merge_gain"):
                    a[f"posthoc_pair_{k}"] += d[k] / (len(rs) * 3)
                for side in ("S_classes", "T_classes"):
                    for c, mval in d[side].items():
                        a[f"posthoc_{side}_{c}"] += mval / (len(rs) * 3)
            a["n_pairs_S_merge_gain_pos"] += sum(d["S_merge_gain"] > 0 for d in r["pairs"].values())
            a["n_pairs_T_merge_gain_pos"] += sum(d["T_merge_gain"] > 0 for d in r["pairs"].values())
        agg[e] = fmt(dict(a))
    (HERE.parent / "results" / "dev2_gains_summary.json").write_text(json.dumps(agg, ensure_ascii=False, indent=1))
    print(json.dumps(agg, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
