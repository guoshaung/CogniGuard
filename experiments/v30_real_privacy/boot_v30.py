"""v30 区间与配对差（正式阶段用于事先选定的工作点；开发阶段只做功能测试）。
学生层 Poisson bootstrap：每个测试学生一个 Poisson(1) 乘子（B = 1000，随机种子 20261219），所有方法、联盟、攻击者共用
同一组乘子 → 方法间差值是配对的。不确定性只来自测试抽样（攻击者与控制器训练固定），报告中写明。
输入：run_v30.py --save-preds 写到仓库外 .project/raw_v30/<universe>/preds_<cell>.pkl 的逐学生预测。
输出：results/<universe>/summary/<cell>_boot.csv（各工作点主要指标的 95% 区间）与 <cell>_paired.csv（P2 − 其他方法）。
"""
import argparse
import csv
import pickle
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v30")
B, SEED = 1000, 20261219
IND = ("LR", "HGB", "BG")


def weighted_auc(p, y, w):
    try:
        return roc_auc_score(y, p, sample_weight=w)
    except ValueError:
        return float("nan")


def fast_auc(u, y, w, nu):
    """u: 分数的唯一值下标（升序）；按唯一值聚合正负权重后用累计和计算加权 AUROC（并列记 1/2），与 sklearn 一致。"""
    pos = np.bincount(u, weights=w * (y == 1), minlength=nu)
    neg = np.bincount(u, weights=w * (y == 0), minlength=nu)
    P, N = pos.sum(), neg.sum()
    if P <= 0 or N <= 0:
        return float("nan")
    cneg = np.cumsum(neg) - neg
    return float((pos * (cneg + 0.5 * neg)).sum() / (P * N))


def aucs(entries, mvec):
    """entries: [(coal, att, (u, nu), y, w, sid_idx, pi)]；mvec: 本次重抽的学生乘子（None = 原样本）。返回 {(coal, att): AUROC}。"""
    out = {}
    for coal, att, (u, nu), y, w, si, pi in entries:
        ww = w if mvec is None else w * mvec[si]
        out[(coal, att)] = fast_auc(u, y, ww, nu)
    return out


def stats(A, floor, none, evalset):
    """与 curves.py 相同的口径：ΔR = max over 评价集合 × 独立攻击者 [AUROC − AUROC(全部拒绝)]；ΔR_all3；服务保持 U。"""
    d = [A[k] - floor.get(k, 0.5) for k in A if k[0] in evalset and k[1] in IND and A[k] == A[k]]
    d3 = [A[k] - floor.get(k, 0.5) for k in A if k[0] == "012" and k[1] in IND and A[k] == A[k]]
    den = none[("svc", "LR")] - floor[("svc", "LR")]
    U = (A[("svc", "LR")] - floor[("svc", "LR")]) / den if abs(den) > 1e-12 else float("nan")
    return max(0.0, max(d)) if d else float("nan"), max(0.0, max(d3)) if d3 else float("nan"), U


def _uniq(p):
    vals, inv = np.unique(np.round(p, 12), return_inverse=True)
    return inv, len(vals)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="dev")
    ap.add_argument("--cell", required=True)
    ap.add_argument("--B", type=int, default=B)
    a = ap.parse_args()
    preds = pickle.loads((RAW / a.universe / f"preds_{a.cell}.pkl").read_bytes())   # {(meth, param): entries}
    sids = sorted({s_ for ent in preds.values() for e in ent for s_ in e[5]})
    rng = np.random.default_rng(SEED)
    M = rng.poisson(1.0, size=(a.B, len(sids))).astype(float)
    idx = {s_: i for i, s_ in enumerate(sids)}
    prot_of = lambda m: {"0", "1", "2", "01", "02", "12"}       # 所有方法共用的评价集合（与 curves.py 一致）
    ents = {key: [(c, at, _uniq(p), y, w, np.array([idx[s_] for s_ in sid]), pi) for c, at, p, y, w, sid, pi in ent]
            for key, ent in preds.items()}
    kx, kn = ("STATIC", "('X', 3)"), ("NONE", "None")
    assert kx in ents and kn in ents, "STATIC X3 与 NONE 必须在保存的工作点中（ΔR 与 U 的参照）"
    ev = prot_of(None)
    reps = {key: [None, []] for key in ents}
    for b in range(-1, a.B):
        mv = None if b < 0 else M[b]
        A = {key: aucs(ent, mv) for key, ent in ents.items()}
        for key in ents:
            st = stats(A[key], A[kx], A[kn], ev)
            if b < 0:
                reps[key][0] = st
            else:
                reps[key][1].append(st)
    reps = {k: (v[0], np.array(v[1])) for k, v in reps.items()}
    out = HERE / "results" / a.universe / "summary"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{a.cell}_boot.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["meth", "param", "stat", "est", "ci_lo", "ci_hi"])
        for (m, p), (base, bs) in reps.items():
            for j, nm in enumerate(("dR", "dR_all3", "U")):
                w.writerow([m, p, nm, base[j], np.nanpercentile(bs[:, j], 2.5), np.nanpercentile(bs[:, j], 97.5)])
    p2 = [k for k in reps if k[0] == "P2"]
    with open(out / f"{a.cell}_paired.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["a", "a_param", "b", "b_param", "stat", "diff", "ci_lo", "ci_hi"])
        for ka in p2:
            for kb in reps:
                if kb == ka:
                    continue
                for j, nm in enumerate(("dR", "dR_all3", "U")):
                    d = reps[ka][1][:, j] - reps[kb][1][:, j]
                    w.writerow([ka[0], ka[1], kb[0], kb[1], nm, reps[ka][0][j] - reps[kb][0][j],
                                np.nanpercentile(d, 2.5), np.nanpercentile(d, 97.5)])


if __name__ == "__main__":
    main()
