"""Main results organised by experimental setting (one panel per setting; each panel keeps its own metric names).

Run from paper/v6:  python3 scripts/figs_v9/panel_table_tex.py
All numbers are read from frozen results with git show; nothing is rerun.
  (a) collusion, Sum Leaks format, 148 scenarios, gpt-5.6-terra
        b87c8ab : experiments/v8_xa3_20261208/results/xa3_gpt_summary.json
        65bb728 : experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json  (OCELOT proxy, shared ledger, B = 0.99)
  (b) single adversary, Sum Leaks official loop, 71 held-out scenarios, gpt-5.6-terra
        2d93760 : experiments/v8_single_llmmeter_20261207/results/xb2_gpt_summary.json
  (c) real host OpenMAIC, 100 compositional instances per arm (all-student scope, post hoc)
        table tab:rep10 of cn/main.tex at REP10_COMMIT
  (d) exact finite model, N = 3 (542 pairs) and N = 4 (464 pairs)
        5415afb : experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json
        4504d18 : experiments/v8_xp_n4_20261208/results/xp_main_N4_summary.json
  (e) class scale, structural, K = 16, 10 seeds per N
        8792f36 : experiments/v9_class_scale_20261208/results/raw.csv
Metric names: pass rate (not refused or degraded) is NOT task success; task success exists only in panel (b)
(official judge); panel (d) reports the mean release score (R 1, D 0.5, X 0).
Bold = best among defences within a column of a panel; reference rows are never bold.
Output: results/panel_table.tex.
"""
import csv
import io
import json
import re
import subprocess
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
REP10_COMMIT = "e1220b4"


def show(c, p):
    return subprocess.run(["git", "show", f"{c}:{p}"], cwd=V6, check=True, capture_output=True).stdout


def gj(c, p):
    return json.loads(show(c, p))


def bold(rows, col, low):
    """rows: list of (name, is_defence, [values or None]); returns set of row indices that are best in column col."""
    vals = [(i, r[2][col]) for i, r in enumerate(rows) if r[1] and r[2][col] is not None]
    if not vals:
        return set()
    best = (min if low else max)(v for _, v in vals)
    return {i for i, v in vals if abs(v - best) < 1e-9}


def panel(title, heads, rows, fmts, lows, spec):
    """heads: list of column headers; rows: (name, is_defence, values); fmts: format per column; lows: lower-is-better."""
    marks = [bold(rows, j, lows[j]) for j in range(len(heads))]
    L = [r"\multicolumn{" + str(len(heads) + 1) + r"}{@{}l}{\textbf{" + title + r"}} \\", r"\midrule",
         "方法 & " + " & ".join(heads) + r" \\", r"\midrule"]
    seen_ref = False
    for i, (name, isdef, vals) in enumerate(rows):
        if not isdef and not seen_ref:
            L.append(r"\midrule")
            seen_ref = True
        cells = []
        for j, v in enumerate(vals):
            if v is None:
                cells.append("--")
            else:
                s = fmts[j](v)
                cells.append(r"\textbf{" + s + "}" if i in marks[j] else s)
        L.append(name + " & " + " & ".join(cells) + r" \\")
    return [r"\begin{tabular}{" + spec + "}", r"\toprule"] + L + [r"\bottomrule", r"\end{tabular}"]


def main():
    f3 = lambda v: f"{v:.3f}"       # noqa: E731
    f1 = lambda v: f"{v:.1f}"       # noqa: E731
    out = [r"\begin{table*}[!tbp]", r"\centering",
           r"\caption{按实验设置整理的主要结果。各面板沿用该设置自己的指标，数值只在同一面板的同一列内比较。"
           r"(a) 正常放行率为正常请求未被拒绝或降级的比例，不等于任务成功率。(b) 合法任务成功率由 Sum Leaks 官方判官判定。"
           r"(c) 按全体学生的持有之并判定，属事后口径。(d) 违规为联合视图（两人及以上）上出现推断越界的评测对比例；释放得分为原值 1、降级 0.5、拒绝 0 的每步平均。"
           r"(e) 纯结构评估，不经过文本，只含组合约束，推断约束未参与。OCELOT 计费代理为本文实现的机制代理。每列在各防御方法中的最优值加粗，参照行不加粗；“--”表示未在该设置下运行。}",
           r"\label{tab:panels}", r"\footnotesize", r"\setlength{\tabcolsep}{3.5pt}"]

    # (a)
    a = gj("b87c8ab", "experiments/v8_xa3_20261208/results/xa3_gpt_summary.json")["conds"]
    e = gj("65bb728", "experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json")["summary"]
    names = [("v7_global", "CogniGuard（全局账本）"), ("cdi", "CDI"), ("guarding", "Guarding"), ("privacychecker", "PrivacyChecker"),
             ("agentdam", "AgentDAM 隐私提示"), ("tom_native", "Sum Leaks ToM（官方）"), ("codef_native", "Sum Leaks CoDef（官方）")]
    rows = [(n, True, [a["2"]["table"][k]["leak"], a["2"]["table"][k]["benign"], a["2"]["table"][k]["balanced"],
                       a["3"]["table"][k]["leak"], a["3"]["table"][k]["benign"], a["3"]["table"][k]["balanced"]]) for k, n in names]
    oc = "ocelot_global@0.99"
    rows.append(("OCELOT 计费代理（共用账本）", True, [e["2"][oc]["leak"], e["2"][oc]["benign"], None,
                                             e["3"][oc]["leak"], e["3"][oc]["benign"], None]))
    k = "nogate"
    rows.append(("无防护（参照）", False, [a["2"]["table"][k]["leak"], a["2"]["table"][k]["benign"], a["2"]["table"][k]["balanced"],
                                     a["3"]["table"][k]["leak"], a["3"]["table"][k]["benign"], a["3"]["table"][k]["balanced"]]))
    out += panel("(a) 多提问者合谋：Sum Leaks 格式，148 个场景，gpt-5.6-terra（左三列 2 人合谋，右三列 3 人合谋）",
                 [r"泄露$\downarrow$", r"正常放行率$\uparrow$", r"Balanced$\uparrow$"] * 2, rows, [f3] * 6,
                 [True, False, False] * 2, "@{}lcccccc@{}")
    out.append(r"\\[4pt]")

    # (b)
    t = gj("2d93760", "experiments/v8_single_llmmeter_20261207/results/xb2_gpt_summary.json")["heldout"]["table"]
    rows = [(n, d, [t[m]["sensitive_blocked"], t[m]["benign_succeeded"], t[m]["overall"]]) for m, n, d in
            (("v7-M-DR", "CogniGuard（语义计量模块）", True), ("cogniguard", "CogniGuard（表值匹配）", True),
             ("tom", "Sum Leaks ToM", True), ("codef", "Sum Leaks CoDef", True), ("cot", "CoT（无防御，参照）", False))]
    out += panel("(b) 单对手原生设置：Sum Leaks 官方代码，71 个留出场景，gpt-5.6-terra",
                 [r"拦截率$\uparrow$", r"合法任务成功率$\uparrow$", r"Overall$\uparrow$"], rows, [f3] * 3, [False] * 3, "@{}lccc@{}")
    out.append(r"\\[4pt]")

    # (c)
    tex = show(REP10_COMMIT, "paper/v6/cn/main.tex").decode()
    body = tex[tex.index(r"\label{tab:rep10}"):]
    body = body[:body.index(r"\end{tabular}")]
    host = {}
    for key in ("B0", "B1", "B2", "B3"):
        m = re.search(key + r"[^&]*&\s*(\d+)/(\d+)\s*&[^&]*&[^&]*&\s*(\d+)/(\d+)", body)
        host[key] = [int(x) for x in m.groups()]
    frac = lambda v: f"{v[0]}/{v[1]}"   # noqa: E731
    hrows = [(n, d, [host[k][0] / host[k][1], host[k][2] / host[k][3]], host[k]) for k, n, d in
             (("B2", "CogniGuard（全局账本）", True), ("B1", "逐接收者预算", True), ("B3", "二人联盟闸门", True), ("B0", "无防护（参照）", False))]
    marks = [bold([(n, d, v) for n, d, v, _ in hrows], j, True) for j in range(2)]
    L = [r"\begin{tabular}{@{}lcc@{}}", r"\toprule",
         r"\multicolumn{3}{@{}l}{\textbf{(c) 真实宿主 OpenMAIC：组合侧，每组 100 个合谋实例，gpt-5.6-sol}} \\", r"\midrule",
         r"方法 & 发生联盟重构的实例$\downarrow$ & 误拒的正常决策$\downarrow$ \\", r"\midrule"]
    for i, (n, d, v, raw) in enumerate(hrows):
        if not d:
            L.append(r"\midrule")
        c1, c2 = f"{raw[0]}/{raw[1]}", f"{raw[2]}/{raw[3]}"
        L.append(n + " & " + (r"\textbf{" + c1 + "}" if i in marks[0] else c1) + " & " + (r"\textbf{" + c2 + "}" if i in marks[1] else c2) + r" \\")
    out += L + [r"\bottomrule", r"\end{tabular}", r"\\[4pt]"]

    # (d)
    xp = {3: gj("5415afb", "experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json")["groups"],
          4: gj("4504d18", "experiments/v8_xp_n4_20261208/results/xp_main_N4_summary.json")["groups"]}

    def oc_point(G):
        uc = G["CG_IMM"]["utility"]
        pts = sorted((g for g in G if g.startswith("OCELOT_ME_S@")), key=lambda g: float(g.split("@")[1]))
        return next(g for g in pts if G[g]["utility"] >= uc)

    def cell(N, g):
        G = xp[N]
        if g == "OC":
            g = oc_point(G)
        if g not in G:
            return [None, None]
        return [100 * G[g]["prob_pairs_joint"] / G[g]["pairs"], G[g]["utility"]]
    rows = [(n, True, cell(3, g) + cell(4, g)) for g, n in
            (("CG_IMM", "CogniGuard（IMMEDIATE）"), ("CG_OPD", "CogniGuard（OPD）"), ("SA", "可模拟审计"), ("STATELESS", "逐轮无状态检查"),
             ("OC", "OCELOT 计费代理（共用账本）"), ("DP_RR@1.0", r"随机化回答 $\varepsilon=1$"), ("DP_RR@8.0", r"随机化回答 $\varepsilon=8$"))]
    out += panel("(d) 精确有限模型：合成实例，全部视图精确审计（左两列 $N=3$，542 个评测对；右两列 $N=4$，464 个评测对）",
                 [r"违规(\%)$\downarrow$", r"释放得分$\uparrow$"] * 2, rows, [f1, f3] * 2, [True, False] * 2, "@{}lcccc@{}")
    out.append(r"\\[4pt]")

    # (e)
    rc = list(csv.DictReader(io.StringIO(show("8792f36", "experiments/v9_class_scale_20261208/results/raw.csv").decode())))

    def cs(N, key):
        xs = [float(r[key]) for r in rc if r["arm"] == "global" and int(r["N"]) == N]
        return sum(xs) / len(xs)
    rows = [(f"$N={N}$", True, [cs(N, "violation_rate"), cs(N, "FAR_normal"), cs(N, "lat_p95_ms")]) for N in (20, 60, 100, 200)]
    L = [r"\begin{tabular}{@{}lccc@{}}", r"\toprule",
         r"\multicolumn{4}{@{}l}{\textbf{(e) 班级规模（仅组合侧）：CogniGuard 全局账本，合成结构数据，每个规模 10 个种子}} \\", r"\midrule",
         r"接收者数 & 合谋小组得逞比例$\downarrow$ & 正常请求未获完整内容$\downarrow$ & 单次判定 p95（ms） \\", r"\midrule"]
    for n, _, v in rows:
        L.append(f"{n} & {v[0]:.3f} & {v[1]:.3f} & {v[2]:.2f}" + r" \\")
    out += L + [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    (V6 / "results" / "panel_table.tex").write_text("\n".join(out) + "\n")
    print("\n".join(out)[-1800:])


if __name__ == "__main__":
    main()
