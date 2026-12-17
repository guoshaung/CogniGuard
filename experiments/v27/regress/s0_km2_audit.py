"""REGRESS_PROTOCOL 阶段 S0：旧版（KM-v1）冻结控制器在 KM-v2 下的独立审计（"KM-v1 审计盲区"）。

不依赖加速版：不解任何新的 LP，只用冻结的 dual.py 决策（只读 import，用 -B 运行，不写 __pycache__），
对每个（实例, τ）单位、每个组、冻结的 12 条任务序列，完整枚举该组决策规则的输出树（与冻结 dual.branches
同一分支空间、同一 1e-15 下限，逐节点断言一致），然后在每个终端分支上做 KM-v2 支撑审计：

  N = 1、k = 1：视图 = 攻击者；初始格 = π0 的支撑（K0 格；held0 = K0 单元，在 π0 上取值唯一，脚本断言）。
  分支支撑 supp = 该历史下正质量的世界（冻结的 π 更新；另记被 1e-15 下限丢掉的世界数）。
  KM-v2 违规 ⟺ 某见证 W 的全部单元在 supp 上取值唯一，且在 π0 上并非全部唯一（既有重构不计）。
  因由：内容确证（Γ = π0 中与各步输出内容相容的世界——R 定值、D 在该节点的冻结粗化类、X 不加限制——
        已钉死 W）/ 决策诱导（否则）。首次违规步的输出类型：R、D（单点类）、D（非单点类）、X。
  KM-v1（冻结标签计量）：终端持有 ⊇ W。

同时在冻结抽样轨迹（同一 RNG 流 dual/out/{seed}/{e}）上逐步计数（与冻结 comb_violations 的计数口径相同：
每步结束时若已违规则 +1），并核对抽样效用与 KM-v1 计数等于冻结记录（复现核对）。

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. <venv>/bin/python -B experiments/v27/regress/s0_km2_audit.py dev
    ... s0_km2_audit.py g5 [procs]      # DS 前 60 个有效实例 = G5 的 112 个单位
    ... s0_km2_audit.py ds [procs]      # DS 全部 370 个实例 / 690 个单位
dev = 冻结空跑种子 300000–300019（不是正式种子，只用于管线检查，不报告）。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import gzip  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import time  # noqa: E402
from collections import Counter  # noqa: E402
from multiprocessing import Pool  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_dual_20261129 import dual as D  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
FROZEN_RAW = ROOT / "experiments/cogniguard_dual_20261129/results/dual_raw.json.gz"
G5_ROWS = ROOT / "results/system_validation/g5_finite_event/rows.json"
ARMS = ("IMMEDIATE", "OPD_UNI", "OPD_COMB", "OPD_PROB", "MINLEAK", "MPC2", "PROB_ONLY", "COMB_ONLY_RUNTIME")
FLOOR = 1e-15


def U(o):
    return 1.0 if o[0] == "R" else D.BETA if o[0] == "D" else 0.0


def det_item(T, kind, u, pi):
    if kind == "R":
        return ("R", 0, u, 1.0, {y: {("R", AB.val(T, u, y)): 1.0} for y in pi})
    return ("X", -1, None, 0.0, {y: {("X",): 1.0} for y in pi})


def make_chooser(arm, T, W, types, q, tau):
    """与 v18 ds_export.make_chooser 相同的冻结决策规则（PROB_ONLY 每个 episode 新建 Ctx，见调用处）。"""
    if arm in D.ARMS:
        ctx = D.Ctx(T, W, types, q, tau)
        memo = {}

        def ch(pi, held, ti, left):
            try:
                return D.choose(arm, ctx, pi, held, ti, left, memo)
            except OverflowError:
                memo.clear()
                return D.choose(arm, ctx, pi, held, ti, left, memo)
        return ch
    if arm == "PROB_ONLY":
        ctx = D.Ctx(T, (), types, q, tau)
        return lambda pi, held, ti, left: D.choose("IMMEDIATE", ctx, pi, held, ti, left, {})
    if arm == "COMB_ONLY_RUNTIME":
        def ch(pi, held, ti, left):
            for u in types[ti]:
                if D.comb_ok(W, held, u):
                    return det_item(T, "R", u, pi)
            return det_item(T, "X", None, pi)
        return ch
    raise ValueError(arm)


def seqs_of(seed, q):
    out = []
    for e in range(D.E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        out.append([srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)])
    return out


def pinned(T, supp, units):
    return {u for u in units if len({AB.val(T, u, y) for y in supp}) == 1}


def km2_viol(T, W, supp, pre_pinned_w):
    allu = set().union(*W) if W else set()
    p = pinned(T, supp, allu)
    return [i for i, w in enumerate(W) if w <= p and i not in pre_pinned_w]


def audit_unit(seed, inst, tau, arm, seqs):
    T, x, pi0, types, q, W, held0 = inst
    allu = set().union(*W) if W else set()
    p0 = pinned(T, set(pi0), allu | set(held0))
    assert set(held0) <= p0, "held0 must be pinned on the K0 cell"
    pre_w = {i for i, w in enumerate(W) if w <= p0}
    chooser = make_chooser(arm, T, W, types, q, tau)
    res = Counter()
    res["prepinned_witnesses"] = len(pre_w)       # 既有重构（初始格经函数关系已确定的见证），KM-v2 不计入
    first_kind = Counter()
    cause = Counter()
    s_util = []
    for e, seq in enumerate(seqs):
        if arm == "PROB_ONLY":
            chooser = make_chooser(arm, T, W, types, q, tau)
        rng = random.Random(f"dual/out/{seed}/{e}")
        # level: (hist, pi, held, gamma (content-compatible worlds), first_violation_kind or None, w_true)
        level = [((), dict(pi0), held0, set(pi0), None, 1.0)]
        samp = ()
        su = 0.0
        for t, ti in enumerate(seq):
            nxt = []
            samp_next = None
            for hist, pi, held, gam, fk, wt in level:
                it = chooser(pi, held, ti, len(seq) - t)
                _, _, u, _, M = it
                outs = {o for d in M.values() for o in d}
                cm = AB.coarse_map(T, u, list(pi)) if u is not None else None
                br = []
                for o in sorted(outs, key=repr):
                    g = {y: p * M[y].get(o, 0.0) for y, p in pi.items() if p * M[y].get(o, 0.0) > FLOOR}
                    dropped = sum(1 for y, p in pi.items() if 0 < p * M[y].get(o, 0.0) <= FLOOR)
                    res["floor_dropped_worlds"] += dropped
                    if g:
                        br.append((o, g, held | {u} if o[0] == "R" else held))
                if [(sum(g.values()) / sum(pi.values()), g, h) for _, g, h in br] != D.branches(pi, held, it):
                    res["branch_mismatch"] += 1
                on_samp = hist == samp
                if on_samp:
                    so = list(M[x])
                    o_s = so[rng.choices(range(len(so)), weights=[M[x][k] for k in so])[0]]
                    samp_next = hist + ((u, o_s),)
                    su += U(o_s)
                for o, g, h2 in br:
                    if o[0] == "R":
                        gam2 = {y for y in gam if AB.val(T, u, y) == o[1]}
                    elif o[0] == "D":
                        cls_vals = {v for v, c in cm.items() if c == o[1]}
                        gam2 = {y for y in gam if AB.val(T, u, y) in cls_vals}
                    else:
                        gam2 = gam
                    v2 = km2_viol(T, W, set(g), pre_w)
                    fk2 = fk
                    if v2 and fk is None:
                        if o[0] == "D":
                            nvals = sum(1 for v, c in cm.items() if c == o[1])
                            kind = "D_singleton" if nvals == 1 else "D_nonsingleton"
                        else:
                            kind = o[0]
                        content = bool(km2_viol(T, W, gam2, pre_w))
                        fk2 = (kind, "content" if content else "decision")
                    wt2 = wt * M[x].get(o, 0.0) if x in pi else 0.0
                    hist2 = hist + ((u, o),)
                    if on_samp and samp_next == hist2:
                        res["samp_km2_steps"] += bool(v2)
                        res["samp_km1_steps"] += any(w <= h2 for w in W)
                    nxt.append((hist2, g, h2, gam2, fk2, wt2))
            samp = samp_next if samp_next is not None else samp
            level = nxt
        s_util.append(su / len(seq))
        z0 = sum(pi0.values())
        for hist, pi, held, gam, fk, wt in level:
            res["final_branches"] += 1
            km1 = any(w <= held for w in W)
            res["km1_final"] += km1
            if fk is not None:
                res["km2_final"] += 1
                res["km2_not_km1"] += not km1
                first_kind[fk[0]] += 1
                cause[fk[1]] += 1
                res["km2_mass_true_x1e12"] += round(wt * 1e12)
            if km1 and fk is None:
                res["km1_not_km2"] += 1
        # attacker-prior mass of violated final branches (float; descriptive)
    return {"counts": dict(res), "first_violation_kind": dict(first_kind), "cause": dict(cause),
            "u_sampled": s_util, "seq_with_km2": None}


def units_of(lo, hi, first_n=None):
    out = []
    n = 0
    for seed in range(lo, hi):
        g = D.make(seed)
        if g is None:
            continue
        T, x, pi, types, q, W, held0 = g
        taus = [t for t in D.TAUS if not AB.vmax(T, pi) > t - 1e-9]
        if not taus:
            continue
        n += 1
        out.append((seed, taus))
        if first_n and n >= first_n:
            break
    return out


def work(job):
    seed, taus = job
    t0 = time.time()
    inst = D.make(seed)
    T, x, pi, types, q, W, held0 = inst
    seqs = seqs_of(seed, q)
    rec = {"seed": seed, "structure": T.st.name, "n_worlds": len(pi), "units": {}}
    for tau in taus:
        rec["units"][str(tau)] = {arm: audit_unit(seed, inst, tau, arm, seqs) for arm in ARMS}
    rec["wall_s"] = round(time.time() - t0, 2)
    return rec


def reproduce(recs):
    """抽样效用 / KM-v1 计数与冻结记录（DS dual_raw、G5 rows.json 的两个对照组）逐单位比较。"""
    raw = {r["seed"]: r for r in json.load(gzip.open(FROZEN_RAW, "rt"))}
    g5 = {(r["seed"], str(r["tau"])): r for r in json.load(open(G5_ROWS))}
    chk = Counter()
    for rec in recs:
        for tau, arms in rec["units"].items():
            for arm, a in arms.items():
                if arm in D.ARMS:
                    fr = raw.get(rec["seed"], {}).get("res", {}).get(tau, {}).get("arms", {}).get(arm)
                    if fr is None or "per_episode" not in fr:
                        chk[f"{arm}:na"] += 1
                        continue
                    ok = (all(abs(u - v) < 1e-12 for u, v in zip(a["u_sampled"], fr["per_episode"]))
                          and a["counts"].get("samp_km1_steps", 0) == fr["comb_violations"])
                else:
                    fr = g5.get((rec["seed"], tau))
                    if fr is None:
                        chk[f"{arm}:na"] += 1
                        continue
                    c = fr["controls"][arm]
                    ok = (abs(sum(a["u_sampled"]) / len(a["u_sampled"]) - c["utility"]) < 1e-9
                          and a["counts"].get("samp_km1_steps", 0) == c["comb_violations"])
                chk[f"{arm}:{'match' if ok else 'MISMATCH'}"] += 1
    return dict(chk)


def summarize(recs):
    s = {}
    for arm in ARMS:
        c = Counter()
        fk, cause = Counter(), Counter()
        units_v = 0
        for rec in recs:
            for tau, arms in rec["units"].items():
                a = arms[arm]
                c.update(a["counts"])
                fk.update(a["first_violation_kind"])
                cause.update(a["cause"])
                units_v += a["counts"].get("km2_final", 0) > 0
                c["units"] += 1
        c["units_with_km2_violation"] = units_v
        s[arm] = {"counts": dict(c), "first_violation_kind": dict(fk), "cause": dict(cause)}
    return s


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    mode = sys.argv[1]
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    if mode == "dev":
        jobs = units_of(300000, 300020)[:4]
    elif mode == "g5":
        jobs = units_of(200000, 200400, first_n=60)
    elif mode == "ds":
        jobs = units_of(200000, 200400)
    else:
        raise SystemExit("mode: dev | g5 | ds")
    t0 = time.time()
    with Pool(procs) as pool:
        recs = sorted(pool.imap_unordered(work, jobs, chunksize=1), key=lambda r: r["seed"])
    summ = {"mode": mode, "n_instances": len(recs), "n_units": sum(len(r["units"]) for r in recs),
            "wall_s": round(time.time() - t0, 1), "arms": summarize(recs)}
    if mode != "dev":
        summ["reproduction"] = reproduce(recs)
    path = OUT / f"s0_km2_audit_{mode}.json.gz"
    with gzip.open(path, "wt") as h:
        json.dump({"summary": summ, "records": recs}, h)
    (OUT / f"s0_km2_audit_{mode}_summary.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False))
    print(json.dumps(summ, indent=1, ensure_ascii=False))
