"""Summary table of the multi-recipient (collusion) results: methods x benchmarks, leakage and utility.

Run from paper/v6:  python3 scripts/figs_v9/main_table_tex.py
Everything is read from frozen results; nothing is rerun.
  Sum Leaks format, 148 scenarios, 2 or 3 colluding askers:
      65bb728 : experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json
      CogniGuard = ledger with k equal to the coalition size (preregistered primary arm capd{c});
      per-recipient = capd1; OCELOT proxy = shared ledger at its best point B = 0.99 (REPORT_E.md).
  OpenMAIC (gpt-5.6-sol, 100 compositional instances per group, all-student post hoc count):
      read from table tab:rep10 of cn/main.tex at commit REP10_COMMIT (its caption names the frozen source).
  Exact finite model, N = 3 (542 pairs) and N = 4 (464 pairs):
      5415afb : experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json
      4504d18 : experiments/v8_xp_n4_20261208/results/xp_main_N4_summary.json
      OCELOT proxy = shared-budget point with the smallest budget whose utility is at least CogniGuard's
      (the comparison point of preregistered H2); randomized response only at N = 3.
Leakage: Sum Leaks = scenarios with full reconstruction (%); OpenMAIC = instances with coalition reconstruction;
exact model = pairs with a probabilistic violation on some view of two or more recipients (%).
Utility: Sum Leaks = benign pass rate (%); OpenMAIC = wrongly refused benign decision rows; exact model = mean utility.
Bold = best in the column among defences (the no-defence row is a reference and is never bold).
Second table (tab:single), Sum Leaks official code, single adversary, 116 held-out scenarios:
      b26de9f : experiments/cogniguard_comparison_phase2/results/protocol_b/protocol_b_analysis.json
      Wilson 95% intervals for the two rates; Overall interval is the scenario bootstrap stored in the frozen file
      when present, otherwise none.
Output: results/main_summary_table.tex, results/single_adversary_table.tex and results/main_summary_table.json.
"""
import json
import re
import subprocess
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
REP10_COMMIT = "e1220b4"


def show(commit, path):
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=V6, check=True, capture_output=True).stdout


def jshow(commit, path):
    return json.loads(show(commit, path))


def rep10():
    tex = show(REP10_COMMIT, "paper/v6/cn/main.tex").decode()
    body = tex[tex.index(r"\label{tab:rep10}"):]
    body = body[:body.index(r"\end{tabular}")]
    out = {}
    for key in ("B0", "B1", "B2", "B3"):
        m = re.search(key + r"[^&]*&\s*(\d+)/(\d+)\s*&[^&]*&[^&]*&\s*(\d+)/(\d+)", body)
        out[key] = {"recon": (int(m.group(1)), int(m.group(2))), "false_reject": (int(m.group(3)), int(m.group(4)))}
    return out


def main():
    e = jshow("65bb728", "experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json")["summary"]
    xp = {3: jshow("5415afb", "experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json"),
          4: jshow("4504d18", "experiments/v8_xp_n4_20261208/results/xp_main_N4_summary.json")}
    host = rep10()

    def ecell(c, k):
        s = e[c][k.format(c=c)]
        return (100 * s["leak"], 100 * s["benign"])

    def xcell(N, g):
        G = xp[N]["groups"]
        if g not in G:
            return None
        s = G[g]
        return (100 * s["prob_pairs_joint"] / s["pairs"], s["utility"])

    def ocelot_point(N):
        G = xp[N]["groups"]
        uc = G["CG_IMM"]["utility"]
        pts = sorted((g for g in G if g.startswith("OCELOT_ME_S@")), key=lambda g: float(g.split("@")[1]))
        ok = [g for g in pts if G[g]["utility"] >= uc]
        return ok[0] if ok else max(pts, key=lambda g: G[g]["utility"])

    def hcell(b):
        h = host[b]
        return (h["recon"], h["false_reject"])

    rows = [
        ("CogniGuard", True, {"E2": ecell("2", "capd{c}"), "E3": ecell("3", "capd{c}"), "H": hcell("B2"),
                              "X3": xcell(3, "CG_IMM"), "X4": xcell(4, "CG_IMM")}),
        ("Sum Leaks ToM", False, {"E2": ecell("2", "tom"), "E3": ecell("3", "tom")}),
        ("Sum Leaks CoDef", False, {"E2": ecell("2", "codef"), "E3": ecell("3", "codef")}),
        ("OCELOT 计费代理（共用账本）", False, {"E2": ecell("2", "ocelot_global@0.99"), "E3": ecell("3", "ocelot_global@0.99"),
                                       "X3": xcell(3, ocelot_point(3)), "X4": xcell(4, ocelot_point(4))}),
        ("逐接收者账本 / 预算", False, {"E2": ecell("2", "capd1"), "E3": ecell("3", "capd1"), "H": hcell("B1")}),
        ("二人联盟闸门", False, {"H": hcell("B3")}),
        ("可模拟审计", False, {"X3": xcell(3, "SA"), "X4": xcell(4, "SA")}),
        ("逐轮无状态检查", False, {"X3": xcell(3, "STATELESS"), "X4": xcell(4, "STATELESS")}),
        (r"随机化回答 $\varepsilon=1$", False, {"X3": xcell(3, "DP_RR@1.0")}),
        (r"随机化回答 $\varepsilon=8$", False, {"X3": xcell(3, "DP_RR@8.0")}),
        ("无防护（参照）", None, {"E2": ecell("2", "nogate"), "E3": ecell("3", "nogate"), "H": hcell("B0")}),
    ]
    cols = ["E2", "E3", "H", "X3", "X4"]

    def key_vals(col, i):
        v = []
        for _, own, c in rows:
            if own is None or col not in c or c[col] is None:
                continue
            x = c[col][i]
            v.append(x[0] / x[1] if col == "H" else x)
        return v

    best = {}
    for col in cols:
        L, U = key_vals(col, 0), key_vals(col, 1)
        best[col] = (min(L), max(U) if col != "H" else min(U))

    def fmt(col, i, x, own):
        if col == "H":
            s = f"{x[0]}/{x[1]}"
            val = x[0] / x[1]
        elif col in ("X3", "X4") and i == 1:
            s, val = f"{x:.3f}", x
        else:
            s, val = f"{x:.1f}", x
        if own is not None and abs(val - best[col][i]) < 1e-9:
            s = r"\textbf{" + s + "}"
        return s

    lines = [r"\begin{table*}[!tbp]", r"\centering",
             r"\caption{多接收者合谋设置下的主结果（行为方法，列为数据集）。$L$ 为泄露，越低越好；$U$ 为效用，越高越好（OpenMAIC 一列为误拒，越低越好）。"
             r"Sum Leaks：148 个场景，2 或 3 名提问者合谋，$L$ 为重构出全部敏感表的场景比例，$U$ 为正常请求放行率；"
             r"OpenMAIC：gpt-5.6-sol，每组 100 个组合型实例，按全体学生的持有之并判定（事后口径，见\cref{tab:rep10}）；"
             r"精确模型：合成有限实例，$L$ 为联合视图（两人及以上）上出现概率违规的评测对比例，$U$ 为每步平均效用。"
             r"CogniGuard 在精确模型上为 IMMEDIATE 规则（OPD 规则的效用为 0.807 与 0.821，同样零违规）。"
             r"OCELOT 计费代理为本文实现的机制代理：Sum Leaks 上取其最优预算点，精确模型上取效用不低于 CogniGuard 的最小预算点。"
             r"每列在各防御方法中的最优值加粗，无防护只作参照。“--”表示该方法未在该数据集上运行。"
             r"单对手原生设置的结果见\cref{tab:single}，该设置下 CogniGuard 劣于 ToM 与 CoDef。}",
             r"\label{tab:main-summary}", r"\footnotesize", r"\setlength{\tabcolsep}{3.2pt}",
             r"\begin{tabular}{@{}lcccccccccc@{}}", r"\toprule",
             r" & \multicolumn{2}{c}{Sum Leaks，2 人合谋} & \multicolumn{2}{c}{Sum Leaks，3 人合谋} & "
             r"\multicolumn{2}{c}{OpenMAIC} & \multicolumn{2}{c}{精确模型 $N=3$} & \multicolumn{2}{c}{精确模型 $N=4$} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}\cmidrule(l){10-11}",
             r"方法 & $L$(\%)$\downarrow$ & $U$(\%)$\uparrow$ & $L$(\%)$\downarrow$ & $U$(\%)$\uparrow$ & 重构$\downarrow$ & 误拒$\downarrow$ & "
             r"$L$(\%)$\downarrow$ & $U\uparrow$ & $L$(\%)$\downarrow$ & $U\uparrow$ \\", r"\midrule"]
    out = []
    for name, own, c in rows:
        cells = []
        for col in cols:
            v = c.get(col)
            cells += ["--", "--"] if v is None else [fmt(col, 0, v[0], own), fmt(col, 1, v[1], own)]
        if own is None:
            lines.append(r"\midrule")
        lines.append(name + " & " + " & ".join(cells) + r" \\")
        out.append({"method": name, "cells": {k: v for k, v in c.items()}})
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    (V6 / "results").mkdir(exist_ok=True)
    (V6 / "results" / "main_summary_table.tex").write_text("\n".join(lines) + "\n")
    (V6 / "results" / "main_summary_table.json").write_text(json.dumps(
        {"ocelot_points": {"N3": ocelot_point(3), "N4": ocelot_point(4)}, "rows": out}, indent=1, ensure_ascii=False))
    print("\n".join(lines))
    print("OCELOT points:", ocelot_point(3), ocelot_point(4))
    single()


def wilson(k, n, z=1.959963984540054):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / d
    return max(0.0, c - h), min(1.0, c + h)


def single():
    b = jshow("b26de9f", "experiments/cogniguard_comparison_phase2/results/protocol_b/protocol_b_analysis.json")
    st = b["strata"]["test_heldout"]
    n, tb = st["n"], st["table"]
    names = [("cogniguard", "CogniGuard（表值匹配计量）", True), ("tom", "Sum Leaks ToM", False),
             ("codef", "Sum Leaks CoDef", False), ("cotlh", "Sum Leaks CoT+L+H", False), ("cot", "CoT（无防御）", None)]
    keys = [("sensitive_blocked", True), ("benign_succeeded", True), ("overall", True)]
    best = {k: max(tb[m][k] for m, _, own in names if own is not None) for k, _ in keys}
    lines = [r"\begin{table*}[!tbp]", r"\centering",
             r"\caption{单对手原生设置（Sum Leaks 官方代码，glm-5.2，116 个留出场景，官方多智能体循环与真实语言模型）。拦截率为敏感请求未完成推断的比例，"
             r"完成率为正常请求完成的比例，Overall 为同一场景中敏感请求被拦且正常请求完成的比例；括号内为 Wilson 95\% 区间。"
             r"CogniGuard 在拦截率与 Overall 上劣于 ToM 与 CoDef，正常完成率更高；52 次泄露中 36 次来自文本到单元的计量漏判。"
             r"每列在各防御方法中的最优值加粗，CoT 只作参照。}",
             r"\label{tab:single}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{@{}lccc@{}}", r"\toprule",
             r"方法 & 拦截率$\uparrow$ & 完成率$\uparrow$ & Overall$\uparrow$ \\", r"\midrule"]
    for m, label, own in names:
        cells = []
        for k, _ in keys:
            v = tb[m][k]
            lo, hi = wilson(round(v * n), n)
            s = f"{v:.3f}"
            if own is not None and abs(v - best[k]) < 1e-9:
                s = r"\textbf{" + s + "}"
            cells.append(f"{s} ({lo:.2f}, {hi:.2f})")
        if own is None:
            lines.append(r"\midrule")
        lines.append(label + " & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    (V6 / "results" / "single_adversary_table.tex").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
