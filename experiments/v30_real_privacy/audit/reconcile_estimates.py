"""v30 交稿前审计 · 第 3 项：同一工作点的两种全样本点估计（曲线 vs 配对 bootstrap 的原样本值）为何不同。
只读：results/formal/summary/<cell>_curve.csv 与仓库外已保存的逐学生预测 .project/raw_v30/formal/preds_<cell>.pkl。
对每个已保存工作点，分别计算：
  curve      曲线文件中的值（run_config：合并行 + sklearn roc_auc_score，分数不取整）
  sk_raw     逐学生预测 + sklearn（分数不取整，浮点噪声差异视为不同分数）
  fast12     逐学生预测 + boot_v30 的 fast_auc（分数取整到 1e-12，近似并列合并为并列，记 1/2）—— 即 bootstrap 的原样本值
  sk_r9      逐学生预测 + sklearn，分数取整到 1e-9（检查取整位数是否敏感）
并检查 bootstrap 各重抽中 U 分母的最小值（曲线规则 < 0.02 不适用；bootstrap 只排除 |分母| ≤ 1e-12）。
输出 audit/estimate_reconciliation.csv 与 audit/denominator_check.json。
"""
import csv
import json
import pickle
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import boot_v30 as B  # noqa: E402

RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v30/formal")
CELLS = ["oulad_S1_main", "oulad_S2_main", "uci_S1_main", "uci_S2_main"]
EV = {"0", "1", "2", "01", "02", "12"}
IND = ("LR", "HGB", "BG")


def aucs(ent, how):
    out = {}
    for c, a, p, y, w, sid, pi in ent:
        if how == "fast12":
            u, nu = B._uniq(p)
            out[(c, a)] = B.fast_auc(u, y, w, nu)
        else:
            q = np.round(p, 9) if how == "sk_r9" else p
            out[(c, a)] = roc_auc_score(y, q, sample_weight=w)
    return out


def stats(A, F, N):
    d = [A[k] - F[k] for k in A if k[0] in EV and k[1] in IND]
    den = N[("svc", "LR")] - F[("svc", "LR")]
    return max(0.0, max(d)), (A[("svc", "LR")] - F[("svc", "LR")]) / den, den


def main():
    rows, dens = [], {}
    for cell in CELLS:
        P = pickle.loads((RAW / f"preds_{cell}.pkl").read_bytes())
        curve = {(r["meth"], r["param"]): r for r in csv.DictReader(open(HERE / f"results/formal/summary/{cell}_curve.csv"))}
        kx, kn = ("STATIC", "('X', 3)"), ("NONE", "None")
        res = {}
        for how in ("sk_raw", "fast12", "sk_r9"):
            A = {k: aucs(e, how) for k, e in P.items()}
            for k in P:
                res.setdefault(k, {})[how] = stats(A[k], A[kx], A[kn])
        for k, d in res.items():
            c = curve[k]
            rows.append({"cell": cell, "meth": k[0], "param": k[1],
                         "dR_curve": float(c["R"]), "dR_sk_raw": d["sk_raw"][0], "dR_fast12": d["fast12"][0], "dR_sk_r9": d["sk_r9"][0],
                         "U_curve": float(c["U"]), "U_sk_raw": d["sk_raw"][1], "U_fast12": d["fast12"][1], "U_sk_r9": d["sk_r9"][1],
                         "den_curve": float(c["U_den"]), "den_fast12": d["fast12"][2]})
        # bootstrap 分母：与 boot_v30 相同的乘子
        sids = sorted({s_ for ent in P.values() for e in ent for s_ in e[5]})
        idx = {s_: i for i, s_ in enumerate(sids)}
        Mm = np.random.default_rng(B.SEED).poisson(1.0, size=(B.B, len(sids))).astype(float)
        def svc(key, mv):
            for c, a, p, y, w, sid, pi in P[key]:
                if c == "svc":
                    u, nu = B._uniq(p)
                    si = np.array([idx[s_] for s_ in sid])
                    return B.fast_auc(u, y, w * mv[si], nu)
        dd = [svc(kn, Mm[b]) - svc(kx, Mm[b]) for b in range(B.B)]
        dens[cell] = {"min_bootstrap_den": float(min(dd)), "max_bootstrap_den": float(max(dd)),
                      "n_below_0.02": int(sum(x < 0.02 for x in dd)), "n_abs_le_1e-12": int(sum(abs(x) <= 1e-12 for x in dd))}
    with open(HERE / "audit/estimate_reconciliation.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (HERE / "audit/denominator_check.json").write_text(json.dumps(dens, indent=1))
    for nm in ("dR", "U"):
        for alt in ("sk_raw", "fast12", "sk_r9"):
            diffs = [abs(r[f"{nm}_curve"] - r[f"{nm}_{alt}"]) for r in rows]
            print(nm, "curve vs", alt, "max |diff| %.5f" % max(diffs), "median %.6f" % float(np.median(diffs)))
        diffs = [abs(r[f"{nm}_fast12"] - r[f"{nm}_sk_r9"]) for r in rows]
        print(nm, "fast12 vs sk_r9 max |diff| %.2e" % max(diffs))
    print(json.dumps(dens, indent=1))


if __name__ == "__main__":
    main()
