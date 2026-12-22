"""v34 最终统计核查 · OULAD 与 UCI（论文表 2）。只读、离线；不重选参数，不改测试集，不重跑模型。

数据（v30 正式结果，分支 exp/v30-real-privacy；冻结 bfd1b215，结果 a7b72c04，审计 6be184d4）：
  * 点估计与区间：results/formal/summary/MAIN_TABLE_FULL.csv，目标 U>=0.75 的已选工作点（论文表 2 即取这些值）。
  * P2 − 对照的配对差：results/formal/summary/MAIN_TABLE_FULL_v2.csv（审计修复版）table == body 的行。
  * 并列一致的点估计（敏感性）：audit/estimate_reconciliation.csv 的 *_fast12 列（ERRATA_V30 §3）。
输出（results/）：realdata_points.csv、realdata_pareto.csv、realdata_paired_p2.csv、realdata_check.json。
Pareto 为事后描述性分析：按点估计判定，不做显著性结论，不构造加权综合指标。
运行：~/miniconda3/envs/bfcl/bin/python -B scripts/realdata_pareto.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "results"
V30 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v30-real-privacy/experiments/v30_real_privacy")
SUM = V30 / "results/formal/summary"
CELLS = {"oulad_S1_main": "OULAD course outcome", "oulad_S2_main": "OULAD disability",
         "uci_S1_main": "UCI final grade", "uci_S2_main": "UCI weekend alcohol"}
METHODS = ["NONE", "STATIC", "E1", "E2", "E3", "P1", "P2"]
PAPER = {"NONE": "No protection", "STATIC": "Static restriction", "E1": "E1: ratio bound",
         "E2": "E2: mutual information", "E3": "E3: knowledge policy", "P1": "Per-recipient (P1)",
         "P2": "CogniGuard-P (P2)"}
PAPER_VALUES = {  # 论文 v14.3 表 2（ΔR, U）
    "oulad_S1_main": {"NONE": (0.193, 1.000), "STATIC": (0.158, 0.890), "E1": (0.156, 0.808), "E2": (0.140, 0.756),
                      "E3": (0.147, 0.777), "P1": (0.146, 0.733), "P2": (0.137, 0.767)},
    "oulad_S2_main": {"NONE": (0.004, 1.000), "STATIC": (0.004, 0.923), "E1": (0.007, 0.847), "E2": (0.008, 0.853),
                      "E3": (0.002, 0.772), "P1": (0.001, 0.859), "P2": (0.004, 1.000)},
    "uci_S1_main": {"NONE": (0.418, 1.000), "STATIC": (0.403, 0.914), "E1": (0.392, 0.811), "E2": (0.368, 0.848),
                    "E3": (0.406, 0.982), "P1": (0.321, 0.682), "P2": (0.377, 0.867)},
    "uci_S2_main": {"NONE": (0.138, 1.000), "STATIC": (0.079, 0.269), "E1": (0.054, 0.887), "E2": (0.000, 0.929),
                    "E3": (0.003, 0.891), "P1": (0.024, 0.813), "P2": (0.052, 0.875)}}
TARGET = 0.75


def pareto(points, keys):
    return {a: [b for b in keys if b != a and points[b][0] <= points[a][0] and points[b][1] >= points[a][1]
                and (points[b][0] < points[a][0] or points[b][1] > points[a][1])] for a in keys}


def main():
    full = [r for r in csv.DictReader(open(SUM / "MAIN_TABLE_FULL.csv")) if r["target"] == "U>=0.75" and r["cell"] in CELLS]
    rec = {(r["cell"], r["meth"], r["param"]): r for r in csv.DictReader(open(V30 / "audit/estimate_reconciliation.csv"))}
    pts, par, prd = [], [], []
    chk = {"paper_cell_check": {}, "note": "paper values = curve estimates; fast12 = tie-consistent estimates (ERRATA_V30 §3)"}
    for cell, cname in CELLS.items():
        P, Pf = {}, {}
        for m in METHODS:
            r = next(x for x in full if x["cell"] == cell and x["meth"] == m)
            dR, U = float(r["dR"]), float(r["U"])
            rr = rec.get((cell, m, r["param"]))
            dRf, Uf = (float(rr["dR_fast12"]), float(rr["U_fast12"])) if rr else (dR, U)
            P[m], Pf[m] = (dR, U), (dRf, Uf)
            pv = PAPER_VALUES[cell][m]
            ok = round(dR + 1e-12, 3) == pv[0] and round(U + 1e-12, 3) == pv[1]
            chk["paper_cell_check"][f"{cell}:{m}"] = {"ours": [round(dR, 4), round(U, 4)], "paper": list(pv), "match_3dp": ok}
            pts.append({"cell": cname, "cell_key": cell, "method_key": m, "paper_name": PAPER[m],
                        "family": "CogniGuard" if m in ("P1", "P2") else ("reference" if m == "NONE" else "baseline"),
                        "param_dev_selected": r["param"], "dR": dR, "dR_lo": r["dR_lo"] or "", "dR_hi": r["dR_hi"] or "",
                        "U": U, "U_lo": r["U_lo"] or "", "U_hi": r["U_hi"] or "", "dev_U": r["dev_U"],
                        "meets_test_U_target": U >= TARGET, "dR_tie_consistent": dRf, "U_tie_consistent": Uf})
        qual = [m for m in METHODS if P[m][1] >= TARGET]
        D_all, D_q = pareto(P, METHODS), pareto(P, qual)
        D_f = pareto(Pf, METHODS)
        for m in METHODS:
            par.append({"cell": cname, "method_key": m, "paper_name": PAPER[m], "dR": P[m][0], "U": P[m][1],
                        "nondominated_all": not D_all[m], "dominated_by_all": ";".join(PAPER[b] for b in D_all[m]),
                        "meets_test_U_target": P[m][1] >= TARGET,
                        "nondominated_within_U_target": (not D_q[m]) if m in qual else "",
                        "dominated_by_within_U_target": ";".join(PAPER[b] for b in D_q[m]) if m in qual else "",
                        "nondominated_all_tie_consistent": not D_f[m],
                        "ties": ";".join(PAPER[b] for b in METHODS if b != m and P[b] == P[m])})
        chk.setdefault("pareto_changes_under_tie_consistent", {})[cname] = [m for m in METHODS if (not D_all[m]) != (not D_f[m])]
    for r in csv.DictReader(open(SUM / "MAIN_TABLE_FULL_v2.csv")):
        if r["table"] != "body" or r["cell"] not in CELLS:
            continue
        prd.append({"cell": CELLS[r["cell"]], "A": "CogniGuard-P (P2)", "B": PAPER.get(r["comparison_method"], r["comparison_method"]),
                    "pair_status": r["pair_status"],
                    **{k: r[k] for k in ("P2_minus_dR", "P2_minus_dR_lo", "P2_minus_dR_hi", "P2_minus_U", "P2_minus_U_lo",
                                         "P2_minus_U_hi", "P2_test_flag", "cmp_test_flag")},
                    "interval": "student-level paired Poisson bootstrap, B=1000 (v30 frozen); attackers/controllers fixed"})
    OUT.mkdir(exist_ok=True)
    for name, rows in (("realdata_points.csv", pts), ("realdata_pareto.csv", par), ("realdata_paired_p2.csv", prd)):
        with open(OUT / name, "w", newline="") as h:
            w = csv.DictWriter(h, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    chk["all_paper_cells_match"] = all(v["match_3dp"] for v in chk["paper_cell_check"].values())
    (OUT / "realdata_check.json").write_text(json.dumps(chk, indent=1, ensure_ascii=False))
    print("paper cells match:", chk["all_paper_cells_match"], chk["pareto_changes_under_tie_consistent"])
    for k, v in chk["paper_cell_check"].items():
        if not v["match_3dp"]:
            print("MISMATCH", k, v)
    for r in par:
        print(r["cell"], r["paper_name"], round(r["dR"], 3), round(r["U"], 3), r["nondominated_all"], r["dominated_by_all"],
              "| U>=.75:", r["nondominated_within_U_target"], r["dominated_by_within_U_target"], "| ties:", r["ties"])
    for r in prd:
        print(r["cell"], "P2 -", r["B"], r["pair_status"], *(round(float(r[k]), 3) if r[k] else "" for k in
              ("P2_minus_dR", "P2_minus_dR_lo", "P2_minus_dR_hi", "P2_minus_U", "P2_minus_U_lo", "P2_minus_U_hi")), r["cmp_test_flag"])


if __name__ == "__main__":
    main()
