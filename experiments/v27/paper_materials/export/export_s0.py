"""S0 表：旧版（KM-v1）冻结控制器在 KM-v2 下的独立审计（REGRESS_PROTOCOL §6 S0，J4 / J5）。只读；只用标准库。

数据：experiments/v27/regress/results/
  s0_km2_audit_{ds,g5}_summary.json     DS（370 实例 / 690 单位）、G5（前 60 实例 / 112 单位）
  s0_km2_audit_d1_main_summary.json     D1（285 实例 / 520 单位，N = 3，k = 2）
  s0_km2_audit_d1_main.json.gz          D1 逐单位记录（只用于"真实世界下违规概率"均值：per_episode.km2_mass_true）
口径：
  * DS / G5 "真实世界下违规概率（均值）" = km2_mass_true_x1e12 / 1e12 / (单位数 × 12 条序列)。
  * D1 同名量 = 全部 (单位, 序列) 的 km2_mass_true 平均。
  * 版本隔离：本表只含 KM-v2 审计数与 KM-v1 复现数（同一冻结决策），不与新版 KM2 组同表比较大小。
输出（export/out/）：s0_table.csv、s0_table_{en,cn}.tex、s0_causes.csv
运行：python3 -B experiments/v27/paper_materials/export/export_s0.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1] / "regress" / "results"
OUT = HERE / "out"
E = 12  # sequences per unit (frozen DS / D1)
DS_ARMS = ["IMMEDIATE", "OPD_UNI", "OPD_COMB", "OPD_PROB", "MINLEAK", "MPC2", "PROB_ONLY", "COMB_ONLY_RUNTIME"]
D1_ARMS = ["IMMEDIATE", "OPD_UNI", "NO_COMB_IMM", "I_ONLY_IMM"]
JOINT = {"IMMEDIATE", "OPD_UNI", "OPD_COMB", "OPD_PROB", "MINLEAK", "MPC2"}   # frozen "both checks" arms


def ds_like(fam):
    d = json.loads((RES / f"s0_km2_audit_{fam}_summary.json").read_text())
    rows = []
    for arm in DS_ARMS:
        a = d["arms"][arm]
        c = a["counts"]
        rows.append({"family": fam.upper(), "arm": arm, "joint_arm": arm in JOINT, "units": c["units"],
                     "units_km2": c["units_with_km2_violation"], "units_km2_frac": c["units_with_km2_violation"] / c["units"],
                     "count_unit": "terminal branches", "km2_count": c["km2_final"], "total_count": c["final_branches"],
                     "km1_count": c["km1_final"], "km2_not_km1": c["km2_not_km1"],
                     "samp_km2_steps": c["samp_km2_steps"], "samp_km1_steps": c["samp_km1_steps"],
                     "p_true_mean": c["km2_mass_true_x1e12"] / 1e12 / (c["units"] * E),
                     "first_R": a["first_violation_kind"].get("R", 0),
                     "first_D_singleton": a["first_violation_kind"].get("D_singleton", 0),
                     "first_D_nonsingleton": a["first_violation_kind"].get("D_nonsingleton", 0),
                     "first_X": a["first_violation_kind"].get("X", 0),
                     "cause_content": a["cause"].get("content", 0), "cause_decision": a["cause"].get("decision", 0),
                     "prepinned": c["prepinned_witnesses"],
                     "repro": d["reproduction"].get(f"{arm}:match")})
    return rows


def d1():
    d = json.loads((RES / "s0_km2_audit_d1_main_summary.json").read_text())
    recs = json.load(gzip.open(RES / "s0_km2_audit_d1_main.json.gz"))["records"]
    ptrue = {arm: [] for arm in D1_ARMS}
    for r in recs:
        for tau, u in r["units"].items():
            for arm in D1_ARMS:
                if arm in u:
                    ptrue[arm] += [ep["km2_mass_true"] for ep in u[arm]["per_episode"]]
    rows = []
    for arm in D1_ARMS:
        a = d["arms"][arm]
        p = ptrue[arm]
        rows.append({"family": "D1", "arm": arm, "joint_arm": arm in JOINT, "units": a["units"],
                     "units_km2": a["units_with_km2"], "units_km2_frac": a["units_with_km2"] / a["units"],
                     "count_unit": "final nodes", "km2_count": a["km2_viol_nodes"], "total_count": a["nodes"],
                     "km1_count": a["km1_viol_nodes"], "km2_not_km1": a["km2_not_km1_nodes"],
                     "km1_not_km2": a["km1_not_km2_nodes"], "prepinned": a["prepinned_groups"],
                     "p_true_mean": (sum(p) / len(p)) if p else None, "n_episodes": len(p),
                     "repro": d["reproduction"].get(f"{arm}:match")})
    return rows


def fmt(x, nd=3):
    return "--" if x is None else f"{x:.{nd}f}"


def tex(rows, lang):
    T = (lambda cn, en: cn if lang == "cn" else en)
    L = [r"\begin{table}[!t]", r"\centering",
         T(r"\caption{旧版（KM-v1）冻结控制器在 KM-v2 下的独立审计（S0；复核，非独立证据）。KM-v1 审计在全部完整组上为 0。}",
           r"\caption{Independent KM-v2 audit of the frozen KM-v1 controllers (S0; a re-check on the frozen seeds, not independent evidence). The KM-v1 audit is 0 on every complete arm.}"),
         r"\label{tab:s0}", r"\footnotesize", r"\begin{tabular}{ll rrr r}", r"\toprule",
         T(r"族 & 组 & KM-v2 违规单位 & KM-v2 违规计数 / 全部 & KM-v1 计数 & 真实世界违规概率 \\",
           r"Family & Arm & Units with KM-v2 violation & KM-v2 count / total & KM-v1 count & Mean violation prob. (true world) \\"),
         r"\midrule"]
    fam_prev = None
    for r in rows:
        if fam_prev and r["family"] != fam_prev:
            L.append(r"\midrule")
        fam_prev = r["family"]
        arm = r["arm"].replace("_", r"\_")
        L.append(f"{r['family']} & {arm} & {r['units_km2']}/{r['units']} ({100 * r['units_km2_frac']:.1f}\\%) & "
                 f"{r['km2_count']:,}/{r['total_count']:,} & {r['km1_count']:,} & {fmt(r['p_true_mean'])} \\\\")
    L += [r"\bottomrule", r"\end{tabular}",
          r"\vspace{2pt}\parbox{\linewidth}{\scriptsize " + T(
              "注：DS、G5 计数单位为终端分支，D1 为最终节点（与冻结 176,806 同一单位）；KM-v1 计数为冻结决策的复现值。PROB\\_ONLY、COMB\\_ONLY\\_RUNTIME 为 G5 对照，NO\\_COMB\\_IMM、I\\_ONLY\\_IMM 为 D1 消融。G5 抽样轨迹口径（与 1,009 同一单位）：PROB\\_ONLY 的 KM-v2 计数为 1,450。",
              "Note: counts are terminal branches for DS and G5 and final nodes for D1 (the unit of the frozen 176,806); KM-v1 counts reproduce the frozen decisions. PROB\\_ONLY and COMB\\_ONLY\\_RUNTIME are the G5 controls; NO\\_COMB\\_IMM and I\\_ONLY\\_IMM are the D1 ablations. On G5 sampled trajectories (the unit of the 1,009), PROB\\_ONLY has 1,450 KM-v2 violations.") + "}",
          r"\end{table}"]
    return "\n".join(L) + "\n"


def main():
    OUT.mkdir(exist_ok=True)
    rows = ds_like("ds") + ds_like("g5") + d1()
    fields = sorted({k for r in rows for k in r}, key=lambda k: list(rows[0]).index(k) if k in rows[0] else 99)
    with open(OUT / "s0_table.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    for lang in ("en", "cn"):
        (OUT / f"s0_table_{lang}.tex").write_text("% 生成：export_s0.py（草稿，未写入论文）\n" + tex(rows, lang))
    for r in rows:
        print(f"{r['family']:3s} {r['arm']:18s} units {r['units_km2']:4d}/{r['units']:<4d} "
              f"({100 * r['units_km2_frac']:5.1f}%)  km2 {r['km2_count']:>7,}/{r['total_count']:<7,} "
              f"km1 {r['km1_count']:>7,}  p_true {fmt(r['p_true_mean'], 4)}"
              + (f"  samp km2/km1 {r['samp_km2_steps']}/{r['samp_km1_steps']}" if "samp_km2_steps" in r else ""))


if __name__ == "__main__":
    main()
