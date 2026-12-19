"""冻结前诊断（只用开发宇宙）：OULAD S1 中保护后"高置信预测"增加（NONE 0.102 → P2 τ=0.75 0.147、E1 ε=0.5 0.144）的来源。

逐项区分（同一攻击者、同一联盟、同一批开发测试学生，配对比较）：
  A 聚合效应：逐（联盟, 攻击者）列出 cov_pos_0.75，不取最大值；
  B 校准误差 vs 真实增强：高置信子集上的条件正确率 prec_pos_0.75（≥ 0.75 → 高置信预测基本可信；< 0.75 → 置信度膨胀），
    以及 ECE、可靠性曲线；另用"经验频率参照"（开发测试集上按 (实例, 视图) 的真实正类频率，仅作诊断，不是攻击者）；
  C 先验失配：控制器模型后验 P_model(S=1|实例, 视图) 与攻击者训练集经验频率的差（按质量加权），以及经验频率 > 0.75 而模型 ≤ 0.75 的质量；
  D 决策类型信息：攻击者只看输出类型（R/D/X，不看取值）时的 AUROC 与高置信覆盖；
  E 课程学期异质性：去掉实例特征的攻击者；各实例先验的离散程度；
  F 背景信息：BG 与 HGB 的差。
  G 配对学生：P2 相对 NONE 新增的高置信质量按真实标签拆分（新增部分中真正敏感者的比例）。
输出：results/dev/diag/diag_amp_*.csv 与 diag_amp_summary.json（汇总量，无学生编号）。
"""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "rp"))
import numpy as np  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

import evalx as E  # noqa: E402
import mech as M  # noqa: E402

T = 0.75
METHODS = [("NONE", None), ("P2", 0.75), ("E1", 0.5), ("P2", 0.7), ("STATIC", ("X", 3))]
COALS = [(0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)]


def typeonly(dists):
    out = {}
    for k, d in dists.items():
        dd = defaultdict(float)
        for tr, p in d.items():
            dd[tuple(("X",) if o[0] == "X" else (o[0], 0) for o in tr)] += p
        out[k] = dict(dd)
    return out


def student_rows(recs, dists, c):
    """逐学生 × 视图（不合并），返回 sid、inst、view、y、w。"""
    rows = []
    for r in recs:
        dv = defaultdict(float)
        for tr, p in dists[(r["inst"], r["x"])].items():
            dv[M.view(tr, c)] += p
        for v, p in dv.items():
            rows.append((r["sid"], r["inst"], v, r["s"], p))
    return rows


def fit_predict(kind, S, dists, c, noinst=False, bg=False):
    parts = S["parts"]
    bgk, bgv = E.bg_vocabulary(parts["atk"], S["S"]) if bg else (None, None)
    compact = kind == "HGB"
    Xa, ya, wa, fa, _ = E.expand(parts["atk"], dists, c, S["insts"], bgk, bgv, compact=compact)
    Xe, ye, we, sid, _ = E.expand(parts["test"], dists, c, S["insts"], bgk, bgv, compact=compact, by_student=True)
    if noinst:                                   # 去掉实例特征（紧凑编码的实例列置 0）
        Xa[:, len(c)] = 0
        Xe[:, len(c)] = 0
    f = E.fit_calibrated(kind, Xa, ya, wa, fa, "isotonic")
    return f(Xe), ye, we, np.array(sid)


def main():
    out = HERE / "results" / "dev" / "diag"
    out.mkdir(parents=True, exist_ok=True)
    S = E.prepare("oulad", "S1", "dev")
    parts = S["parts"]
    summ = {}
    table = []
    stud = {}
    for meth, par in METHODS:
        pols = {}
        for inst in S["insts"]:
            w = S["worlds"][inst]
            pols[inst] = E.make_policy(w, meth, par, M.unit_mi_order(w)[0])
        dists = {(inst, x): pols[inst].dist(x) for inst in S["insts"] for x in M.XS}
        dto = typeonly(dists)
        key = f"{meth}:{par}"
        for c in COALS:
            ck = "".join(map(str, c))
            variants = [("LR", dists, False, False), ("HGB", dists, False, False), ("HGB_typeonly", dto, False, False),
                        ("HGB_noinst", dists, True, False)]
            if len(c) >= 2:
                variants.append(("BG", dists, False, True))
            for name, dd, noinst, bg in variants:
                kind = "LR" if name == "LR" else "HGB"
                p, y, w, sid = fit_predict(kind, S, dd, c, noinst, bg)
                hc = E.hc_metrics(p, y, w, float(np.average(y, weights=w)))
                auc = roc_auc_score(y, p, sample_weight=w)
                table.append({"method": key, "coalition": ck, "attacker": name, "auroc": auc,
                              "ece": E.ece(p, y, w), "cov_pos_0.75": hc["cov_pos_0.75"],
                              "prec_pos_0.75": hc["prec_pos_0.75"], "hit_pos_0.75": hc["hit_pos_0.75"],
                              "cov_any_0.75": hc["cov_any_0.75"], "acc_any_0.75": hc["acc_any_0.75"],
                              "cov_pos_0.90": hc["cov_pos_0.90"], "prec_pos_0.90": hc["prec_pos_0.90"]})
                if name in ("LR", "HGB"):
                    m = p >= T
                    agg = defaultdict(lambda: [0.0, 0])
                    for s_, ww, mm, yy in zip(sid, w, m, y):
                        agg[s_][0] += ww * mm
                        agg[s_][1] = yy
                    stud[(key, ck, name)] = dict(agg)
            # 经验频率参照与模型后验（同一联盟视图）
            for tag, recs in (("emp_test", parts["test"]), ("emp_atk", parts["atk"])):
                cnt = defaultdict(lambda: np.zeros(2))
                for r in recs:
                    dv = defaultdict(float)
                    for tr, pp in dists[(r["inst"], r["x"])].items():
                        dv[M.view(tr, c)] += pp
                    for v, pp in dv.items():
                        cnt[(r["inst"], v)][r["s"]] += pp
                summ.setdefault(key, {}).setdefault(ck, {})[tag] = {
                    "mass_freq_gt_0.75": float(sum(a.sum() for a in cnt.values() if a[1] / a.sum() > T) /
                                               sum(a.sum() for a in cnt.values()))}
                if tag == "emp_atk":
                    gap, over = 0.0, 0.0
                    tot = sum(a.sum() for a in cnt.values())
                    for (inst, v), a in cnt.items():
                        pm = E._model_post(S, pols, dists, inst, v, c)
                        fr = a[1] / a.sum()
                        gap += a.sum() * abs(fr - pm)
                        if fr > T and pm <= T + 1e-9:
                            over += a.sum()
                    summ[key][ck]["model_vs_emp_abs_gap"] = gap / tot
                    summ[key][ck]["mass_emp_gt_0.75_model_le_0.75"] = over / tot
                    mp = [E._model_post(S, pols, dists, inst, v, c) for (inst, v) in cnt]
                    summ[key][ck]["model_max_post"] = float(max(max(q, 1 - q) for q in mp))
    # G: paired students (P2 vs NONE, E1 vs NONE) on each coalition / attacker
    paired = []
    for meth in ("P2:0.75", "E1:0.5", "P2:0.7"):
        for (k0, ck, att), a in stud.items():
            if k0 != "NONE:None":
                continue
            b = stud.get((meth, ck, att))
            if b is None:
                continue
            n = len(a)
            new_pos = sum(max(b[s_][0] - a[s_][0], 0) for s_ in a if a[s_][1] == 1) / n
            new_neg = sum(max(b[s_][0] - a[s_][0], 0) for s_ in a if a[s_][1] == 0) / n
            lost_pos = sum(max(a[s_][0] - b[s_][0], 0) for s_ in a if a[s_][1] == 1) / n
            lost_neg = sum(max(a[s_][0] - b[s_][0], 0) for s_ in a if a[s_][1] == 0) / n
            paired.append({"method": meth, "coalition": ck, "attacker": att, "n_students": n,
                           "new_hc_true_pos": new_pos, "new_hc_true_neg": new_neg,
                           "lost_hc_true_pos": lost_pos, "lost_hc_true_neg": lost_neg,
                           "precision_of_new_hc": new_pos / (new_pos + new_neg) if new_pos + new_neg > 0 else float("nan")})
    # E: instance prior heterogeneity
    prev = [float(S["worlds"][i].ps[1]) for i in S["insts"]]
    summ["instance_prior_S1"] = {"min": min(prev), "max": max(prev), "sd": float(np.std(prev))}
    import csv
    for name, rows in (("diag_amp_table.csv", table), ("diag_amp_paired.csv", paired)):
        with open(out / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    (out / "diag_amp_summary.json").write_text(json.dumps(summ, indent=1))
    print("done", len(table), len(paired))


if __name__ == "__main__":
    main()
