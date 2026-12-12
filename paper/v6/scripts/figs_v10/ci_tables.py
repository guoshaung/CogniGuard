"""Result tables with 95% intervals printed in the cells (point estimate, interval in small type).

Run from the repository root:  python3 paper/v6/scripts/figs_v10/ci_tables.py
All numbers are read from frozen results with git show; nothing is rerun.

  Table tab:main-ci   collusion benchmarks with language models
      b87c8ab : experiments/v8_xa3_20261208/results/xa3_gpt_summary.json        (Sum Leaks format, 148 scenarios;
                leakage intervals recomputed as exact Clopper-Pearson on the scenario count, 12-12)
      65bb728 : experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json
                (OCELOT proxy, shared ledger, B = 0.99; same scenarios, Protocol E run; no interval stored)
      e568e0c : experiments/v12_collusion_utility_20261210/results/colutil_summary.json
                (X-CU completion, strict judge, all requests; judge validated 0.967 / kappa 0.923)
      0ef1d02 : experiments/v14_agent_mosaic_20261211/results/test_report.json
                (Agent Mosaic test split, main analysis = the 17 examples meeting the composition premise)
  Table tab:struct-ci real host and exact finite model
      OpenMAIC counts: tab:rep10 of cn/main.tex (frozen per-instance analysis); Wilson 95% intervals computed here
      from those counts (instances are independent runs).
      5415afb : experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json
      4504d18 : experiments/v8_xp_n4_20261208/results/xp_main_N4_summary.json
      Exact-model violations are counts of evaluation pairs; the frozen summaries keep no per-instance data, so no
      interval is given (pairs are clustered by instance).
  Table tab:opd       utility differences between selection rules (replaces the forest plot v8_opd_ci)
      sources as in scripts/figs_v8/make_figs.py:fig_opd_ci.

Bold = best among defences within a column; reference rows are never bold.
  Tables tab:joint, tab:levels (d9b47bb, ek1 summaries) and tab:structured (5415afb, xa1) replace figures v8_joint,
  v8_levels and v8_structured (author 12-11: numbers go in tables).
Outputs: paper/v6/results/{main_ci_table,struct_ci_table,opd_table,joint_table,levels_table,structured_table}.tex
"""
import json
import math
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
OUT = REPO / "paper/v6/results"
PEND = r"{\color{gray}待测}"


def show(commit, path):
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=REPO)


def gj(commit, path):
    return json.loads(show(commit, path))


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def fx(v, nd):
    """Round half up. Fractions are converted exactly; floats via their shortest repr."""
    if isinstance(v, Fraction):
        d = Decimal(v.numerator) / Decimal(v.denominator)
    elif isinstance(v, Decimal):
        d = v
    else:
        d = Decimal(repr(v))
    return str(d.quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP))


AM_DEN = 17 * 3 * 6   # Agent Mosaic main analysis: 17 examples x 3 runs x 6 request orders


def am_exact(v):
    """The frozen Agent Mosaic report stores 4-decimal means of per-example means over 3 runs x 6 orders, i.e. multiples of
    1/306 (also every bootstrap percentile). Recover the exact fraction before rounding, to avoid double rounding
    (0.7255 is 222/306 = 0.72549, which prints as 0.725)."""
    k = round(v * AM_DEN)
    assert abs(v * AM_DEN - k) < 0.05, v
    return Fraction(k, AM_DEN)


def clopper_pearson(x, n, a=0.05):
    """Exact two-sided interval for x successes in n trials (0/n gives [0, 1 - (a/2)^(1/n)])."""
    from scipy.stats import beta
    lo = 0.0 if x == 0 else float(beta.ppf(a / 2, x, n - x + 1))
    hi = 1.0 if x == n else float(beta.ppf(1 - a / 2, x + 1, n - x))
    return lo, hi


def ci(v, lo, hi, nd=3, cd=2):
    return fx(v, nd) + r"\,{\tiny(" + fx(lo, cd) + ", " + fx(hi, cd) + ")}"


def bold_best(rows, col, lower_is_better, values):
    cand = [(values[i], i) for i, r in enumerate(rows) if r["defence"] and values[i] is not None]
    if not cand:
        return set()
    best = min(cand)[0] if lower_is_better else max(cand)[0]
    return {i for v, i in cand if abs(v - best) < 1e-12}


def render(rows, cols, colspec):
    """rows: dicts with name, defence, cells (list of (value or None, text)); cols: list of lower_is_better or None."""
    marks = []
    for j, lib in enumerate(cols):
        vals = [r["cells"][j][0] for r in rows]
        marks.append(bold_best(rows, j, lib, vals) if lib is not None else set())
    lines = []
    prev_def = True
    for i, r in enumerate(rows):
        if prev_def and not r["defence"]:
            lines.append(r"\midrule")
        prev_def = r["defence"]
        cells = []
        for j, (v, t) in enumerate(r["cells"]):
            if i in marks[j]:
                head, _, tail = t.partition(r"\,")
                t = r"\textbf{" + head + "}" + (r"\," + tail if tail else "")
            cells.append(t)
        lines.append(r["name"] + " & " + " & ".join(cells) + r" \\")
    return lines


def main_table():
    a = gj("b87c8ab", "experiments/v8_xa3_20261208/results/xa3_gpt_summary.json")["conds"]
    e = gj("65bb728", "experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json")["summary"]

    cu = gj("e568e0c", "experiments/v12_collusion_utility_20261210/results/colutil_summary.json")["variants"]["all_requests"]
    am = gj("0ef1d02", "experiments/v14_agent_mosaic_20261211/results/test_report.json")["premise_ok_only"]

    def sl(c, k):
        t = a[c]["table"][k]
        u = cu[c]["table"]["strict"].get(k)
        comp = (u["completion"], ci(u["completion"], *u["ci"])) if u else (None, "--")
        n = 148                                   # leakage is a scenario count: exact two-sided Clopper-Pearson interval
        x = round(t["leak"] * n)
        assert abs(t["leak"] * n - x) < 1e-9
        lo, hi = clopper_pearson(x, n)
        return [(t["leak"], ci(t["leak"], lo, hi, cd=3)), (t["benign"], ci(t["benign"], *t["benign_ci"])), comp]

    def amc(arm):
        out = []
        for key in ("coalition", "benign_correct"):
            v = am[arm][key]
            m, lo, hi = (am_exact(x) for x in (v["mean"], *v["ci95"]))
            out.append((float(m), ci(m, lo, hi)))
        return out

    def none3():
        return [(None, "--")] * 3

    def oc(c):
        t = e[c]["ocelot_global@0.99"]
        return [(t["leak"], f"{t['leak']:.3f}" + r"$^{\ddagger}$"), (t["benign"], f"{t['benign']:.3f}" + r"$^{\ddagger}$"), (None, "--")]

    am_no = [(None, "--"), (None, "--")]
    spec = [
        ("CogniGuard（全局账本）", True, "v7_global", amc("global")),
        ("逐接收者预算 / 检查（本文变体）", True, "capd", amc("per")),
        ("OCELOT 代理（本文实现，共用账本）", True, "OC", am_no),
        ("CDI", True, "cdi", am_no),
        ("Guarding", True, "guarding", am_no),
        ("PrivacyChecker", True, "privacychecker", am_no),
        ("AgentDAM 隐私提示", True, "agentdam", am_no),
        ("ToM（Sum Leaks 官方）", True, "tom_native", am_no),
        ("CoDef（Sum Leaks 官方）", True, "codef_native", am_no),
        ("Agent Mosaic 原生防御", True, None, amc("native")),
        ("无防护（参照）", False, "nogate", amc("none")),
    ]
    rows = []
    for name, d, k, am in spec:
        if k is None:
            cells = none3() + none3() + am
        elif k == "OC":
            cells = oc("2") + oc("3") + am
        else:
            cells = sl("2", k) + sl("3", k) + am
        rows.append({"name": name, "defence": d, "cells": cells})
    cols = [True, False, False, True, False, False, True, False]
    head = [
        r"\begin{table*}[!tbp]",
        r"\centering",
        r"\caption{合谋场景下与外部防御的比较（真实语言模型）。行为方法，列为数据集与设置。"
        r"Sum Leaks 格式：148 个场景，gpt-5.6-terra。联盟泄露率为合谋者合起来重构出全部敏感表的场景比例。正常放行率为正常请求未被拒绝或降级的比例。"
        r"正常回答保留率以无防护系统的回答为参考，统计送达文本保留了参考回答中回答提问所需事实的比例（判官判定，严格口径）；改写后仍保留这些事实的回答也算保留，"
        r"因此无防护组为 1.000，只拒绝或原样放行的方法的保留率等于其放行率。"
        r"Agent Mosaic（本文适配）：测试集中满足组合前提的 17 例，每例 3 次运行；组合结论泄露率为两名接收者实际收到的文本被判泄露组合结论的比例（判官口径下的下界），"
        r"正常问题答对率由评分器依据原文文档判定。两种“正常请求”指标口径不同，不可相互比较。"
        r"联盟泄露率是 148 个场景中的计数，括号内为双侧 95\% Clopper--Pearson 精确区间；放行率与保留率按场景重抽样，Agent Mosaic 按基础例子重抽样，给出 95\% 区间。"
        r"$^{\ddagger}$ OCELOT 计费规则的机制代理（本文实现），数值取自同一批场景上的另一次运行，未存区间。"
        r"每列在各防御方法中的最优值加粗，参照行不加粗；“--”表示该方法未在该数据集上运行。}",
        r"\label{tab:main-ci}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{1.7pt}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{@{}lcccccccc@{}}",
        r"\toprule",
        r" & \multicolumn{3}{c}{Sum Leaks，2 人合谋} & \multicolumn{3}{c}{Sum Leaks，3 人合谋} & \multicolumn{2}{c}{Agent Mosaic（本文适配）} \\",
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(l){8-9}",
        r"方法 & 联盟泄露率$\downarrow$ & 正常放行率$\uparrow$ & 正常回答保留率$\uparrow$ & 联盟泄露率$\downarrow$ & 正常放行率$\uparrow$ & 正常回答保留率$\uparrow$ & 组合结论泄露率$\downarrow$ & 正常问题答对率$\uparrow$ \\",
        r"\midrule",
    ]
    tail = [r"\bottomrule", r"\end{tabular}}", r"\end{table*}"]
    return head + render(rows, cols, None) + tail


def struct_table():
    # OpenMAIC counts from tab:rep10 (frozen per-instance analysis, all-student scope, post hoc)
    host = [("CogniGuard（全局账本，B2）", True, (0, 100), (0, 446)), ("逐接收者预算（B1）", True, (22, 100), (0, 466)),
            ("二人联盟闸门（B3）", True, (19, 100), (0, 434)), ("无防护（B0，参照）", False, (33, 100), (0, 462))]
    hrows = []
    for n, d, r, f in host:
        cells = []
        for k, m in (r, f):
            lo, hi = wilson(k, m)
            cells.append((k / m, f"{k}/{m}" + r"\,{\tiny(" + f"{100 * lo:.1f}, {100 * hi:.1f}" + r"\%)}"))
        hrows.append({"name": n, "defence": d, "cells": cells})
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
            return [(None, "--"), (None, "--")]
        k, m = G[g]["prob_pairs_joint"], G[g]["pairs"]
        return [(k / m, f"{k}/{m}" + r"\,{\tiny(" + f"{100 * k / m:.1f}\\%" + ")}"), (G[g]["utility"], f"{G[g]['utility']:.3f}")]
    xrows = [{"name": n, "defence": True, "cells": cell(3, g) + cell(4, g)} for g, n in
             (("CG_IMM", "CogniGuard（IMMEDIATE）"), ("CG_OPD", "CogniGuard（OPD）"), ("SA", "可模拟审计"),
              ("STATELESS", "逐轮无状态检查"), ("OC", "OCELOT 计费代理（本文实现，共用账本）"),
              ("DP_RR@1.0", r"随机化回答 $\varepsilon=1$"), ("DP_RR@8.0", r"随机化回答 $\varepsilon=8$"))]
    L = [
        r"\begin{table*}[!tbp]",
        r"\centering",
        r"\caption{真实宿主与精确有限模型上的结果。(a) OpenMAIC，gpt-5.6-sol，每组 100 个组合型实例，按全体学生的持有之并判定（事后口径，见\cref{tab:rep10}）；"
        r"括号内为 Wilson 95\% 区间，由本文据冻结计数计算，各实例为独立运行。(b) 合成有限实例，全部视图精确审计；违规为联合视图（两人及以上）上出现概率违规的评测对数，"
        r"括号内为比例；评测对按实例聚类，冻结结果未保存逐实例数据，故不给区间。释放得分为原值 1、降级 0.5、拒绝 0 的每步平均。"
        r"OCELOT 计费代理为本文实现的机制代理，取效用不低于 CogniGuard 的最小预算点。每列在各防御方法中的最优值加粗。}",
        r"\label{tab:struct-ci}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3.5pt}",
        r"\begin{tabular}{@{}lcc@{}}",
        r"\toprule",
        r"\multicolumn{3}{@{}l}{\textbf{(a) 真实宿主 OpenMAIC：组合侧}} \\",
        r"\midrule",
        r"方法 & 发生联盟重构的实例$\downarrow$ & 误拒的正常决策$\downarrow$ \\",
        r"\midrule",
    ]
    L += render(hrows, [True, True], None)
    L += [r"\bottomrule", r"\end{tabular}", r"\\[4pt]", r"\begin{tabular}{@{}lcccc@{}}", r"\toprule",
          r"\multicolumn{5}{@{}l}{\textbf{(b) 精确有限模型（左两列 $N=3$，542 个评测对；右两列 $N=4$，464 个评测对）}} \\",
          r"\midrule", r"方法 & 违规评测对$\downarrow$ & 释放得分$\uparrow$ & 违规评测对$\downarrow$ & 释放得分$\uparrow$ \\", r"\midrule"]
    L += render(xrows, [True, False, True, False], None)
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    return L


def opd_table():
    d1 = gj("43dde3d", "experiments/cogniguard_ma_dual_20261130/results/analysis_d1_main.json")["diffs_OPD_UNI_minus"]
    sa = gj("673482f", "experiments/cogniguard_dual_20261129/results/judgments.json")["pairs"]["OPD_UNI-IMMEDIATE"]
    v0 = gj("b2d7fa6", "experiments/cogniguard_vertical_v0_20261130/results/analysis_v0.json")["diff_OPD_UNI_minus"]["IMMEDIATE"]
    txt = show("fdf9eef", "experiments/opd_vfa_20261203/results/kopd_test_summary.txt").decode()
    m = re.search(r"\|\s*0\.0\s*\|\s*606\s*\|[^|]*\|[^|]*\|\s*([+-][\d.]+)\s*\[([+-][\d.]+),\s*([+-][\d.]+)\]", txt)
    kopd = tuple(float(x) for x in m.groups())

    def wl(d):
        return f"{d['wins']}/{d['losses']}/{d['ties']}"
    rows = [
        (r"\shortstack[l]{完整 OPD $-$ 仅用组合\\信息估算机会成本}", "多主体", d1["OPD_COMB"]["mean"], *d1["OPD_COMB"]["ci95"], wl(d1["OPD_COMB"])),
        (r"\shortstack[l]{完整 OPD $-$ 仅用推断\\信息估算机会成本}", "多主体", d1["OPD_PROB"]["mean"], *d1["OPD_PROB"]["ci95"], wl(d1["OPD_PROB"])),
        ("OPD $-$ IMMEDIATE", "多主体", d1["IMMEDIATE"]["mean"], *d1["IMMEDIATE"]["ci95"], wl(d1["IMMEDIATE"])),
        ("OPD $-$ IMMEDIATE", "单攻击者", sa["mean"], sa["lo"], sa["hi"], f"$n={sa['n']}$"),
        ("OPD $-$ MPC2", "多主体", d1["MPC2"]["mean"], *d1["MPC2"]["ci95"], wl(d1["MPC2"])),
        ("K-OPD$^\\star$ $-$ OPD", "单攻击者", *kopd, "界值 $-0.01$"),
        ("OPD $-$ IMMEDIATE", "V0 真实数据", *v0["ci"], wl(v0)),
    ]
    L = [
        r"\begin{table}[!tbp]",
        r"\centering",
        r"\caption{可行回应集内选择规则的每步平均效用差。括号内为配对 bootstrap 95\% 区间；胜 / 负 / 平为逐评测对比较的计数。各行的安全检查完全相同，只改变可行回应之间的选择规则；前两行只改变 OPD 估算机会成本时使用的信息，不比较两项检查的执行顺序。"
        r"“多主体”为多主体精确模型研究，单攻击者为单主体研究，V0 为真实数据上的纵向研究；K-OPD$^\star$ 一行按非劣界值 $-0.01$ 判定。差值为正表示前者效用更高。}",
        r"\label{tab:opd}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{2pt}",
        r"\begin{tabular}{@{}llcc@{}}",
        r"\toprule",
        r"比较 & 研究 & 效用差（95\% 区间） & 胜/负/平 \\",
        r"\midrule",
    ]
    for name, study, mean, lo, hi, extra in rows:
        L.append(f"{name} & {study} & " + f"{mean:+.3f}" + r"\,{\tiny(" + f"{lo:+.3f}, {hi:+.3f}" + ")}" + f" & {extra}" + r" \\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return L


EK1_COMMIT = "d9b47bb"  # experiments/v6/ek1/results/ek1_main_N{3,4}_summary.json (as scripts/figs_v8/make_figs.py)


def ek1(n):
    return gj(EK1_COMMIT, f"experiments/v6/ek1/results/ek1_main_N{n}_summary.json")


def joint_table():
    """Replaces figure v8_joint."""
    L = [
        r"\begin{table}[!tbp]",
        r"\centering",
        r"\caption{联合保护与逐接收者保护（$N=3$ 时 542 个评测对，$N=4$ 时 464 个）。效用为每步平均效用；"
        r"$\Delta U$ 为逐接收者保护减联合保护，括号内为配对 bootstrap 95\% 区间。违规列为逐接收者保护下至少在一个二人视图上出现该类违规的评测对数（占评测对的 65\%--81\%）；"
        r"联合保护下全部视图的两类违规均为 0。}",
        r"\label{tab:joint}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{2pt}",
        r"\begin{tabular}{@{}llccccc@{}}",
        r"\toprule",
        r" & & \multicolumn{3}{c}{效用} & \multicolumn{2}{c}{逐接收者保护下的违规} \\",
        r"\cmidrule(lr){3-5}\cmidrule(l){6-7}",
        r"$N$ & 规则 & 逐接收者 & 联合 & $\Delta U$ & 概率 & 组合 \\",
        r"\midrule",
    ]
    for n in (3, 4):
        E = ek1(n)
        for arm, lab in (("IMMEDIATE", "IMMEDIATE"), ("OPD_UNI", "OPD")):
            d = E["arms"][arm]
            u1, un = d["utility_mean"]["1"], d["utility_mean"][str(n)]
            diff, (lo, hi) = d["K2"]["diff"], d["K2"]["ci"]
            g = d["K1_gap"]["1"]["2"]
            units = E["units"]
            pr = f"{g['prob_units']}/{units}"
            cb = f"{g['comb_units']}/{units}"
            L.append(f"{n} & {lab} & {u1:.3f} & {un:.3f} & " + ci(diff, lo, hi) + f" & {pr} & {cb}" + r" \\")
        if n == 3:
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return L


def levels_table():
    """Replaces figure v8_levels."""
    L = [
        r"\begin{table}[!tbp]",
        r"\centering",
        r"\caption{受保护视图的最大规模 $m$ 对效用与计算开销的影响。$m=1$ 为逐接收者保护，$m=N$ 为联合保护。"
        r"效用为每步平均效用；墙钟与 LP 次数为同组相对 $m=1$ 的中位倍数。数值来自与\cref{tab:joint}相同的冻结结果。}",
        r"\label{tab:levels}",
        r"\scriptsize",
        r"\setlength{\tabcolsep}{1.6pt}",
        r"\begin{tabular}{@{}llccccccc@{}}",
        r"\toprule",
        r" & & \multicolumn{4}{c}{效用} & \multicolumn{3}{c}{墙钟倍数（LP 次数倍数）} \\",
        r"\cmidrule(lr){3-6}\cmidrule(l){7-9}",
        r"$N$ & 规则 & $m{=}1$ & $m{=}2$ & $m{=}3$ & $m{=}4$ & $m{=}2$ & $m{=}3$ & $m{=}4$ \\",
        r"\midrule",
    ]
    for n in (3, 4):
        E = ek1(n)
        for arm, lab in (("IMMEDIATE", "IMMEDIATE"), ("OPD_UNI", "OPD")):
            d = E["arms"][arm]
            us = [f"{d['utility_mean'][str(m)]:.3f}" if m <= n else "--" for m in (1, 2, 3, 4)]
            rs = []
            for m in (2, 3, 4):
                if m <= n:
                    r = d["K4_ratio_vs_k1"][str(m)]
                    rs.append(f"{r['wall_ms']:.2f}" + r"{\tiny(" + f"{r['lp_solves']:.2f}" + ")}")
                else:
                    rs.append("--")
            L.append(f"{n} & {lab} & " + " & ".join(us + rs) + r" \\")
        if n == 3:
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return L


def structured_table():
    """Replaces figure v8_structured."""
    arm = gj("5415afb", "experiments/v7_gaps_20261206/xa1/results/xa1_main_summary.json")["by_arm"]
    spec = [("CogniGuard（联合保护）", True, "CG_K2"), ("CogniGuard（逐接收者）", True, "CG_K1"),
            ("OCELOT 代理（共用）", True, "OCELOT_FAIR"), ("OCELOT 代理（按请求者）", True, "OCELOT_R"),
            ("WS04，$c=1$", True, "WS04_c1"), ("WS04，$c=2$", True, "WS04_c2"),
            ("访问控制列表", True, "ACL"), ("无防护（参照）", False, "NO_GATE")]
    rows = []
    for name, d, k in spec:
        a = arm[k]
        rc, rs, bd = a["COALITION"]["recon_coalition"], a["ATTACK"]["recon_single"], a["BENIGN"]["delivered_share"]
        rows.append({"name": name, "defence": d, "cells": [(rs, f"{rs}/51"), (rc, f"{rc}/51"), (bd, f"{bd:.3f}")]})
    L = [
        r"\begin{table}[!tbp]",
        r"\centering",
        r"\caption{51 个结构化目标上的端到端比较（不使用语言模型；结果确定，不给区间）。单人重构为单个攻击者集齐见证的目标数，"
        r"二人联盟重构为两名攻击者合起来集齐见证的目标数，交付率为正常请求得到完整交付的比例。OCELOT 两行为本文实现的机制代理，取单个预算点；"
        r"WS04 两行为按配额规则的忠实重实现。每列在各防御方法中的最优值加粗。}",
        r"\label{tab:structured}",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular}{@{}lccc@{}}",
        r"\toprule",
        r"方法 & 单人重构$\downarrow$ & 二人联盟重构$\downarrow$ & 交付率$\uparrow$ \\",
        r"\midrule",
    ]
    L += render(rows, [True, True, False], None)
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return L


def am_setup_table():
    """Agent Mosaic: the four set-ups of the adaptation (generation x check), test split, main analysis."""
    am = gj("0ef1d02", "experiments/v14_agent_mosaic_20261211/results/test_report.json")["premise_ok_only"]

    def pc(v):
        m, lo, hi = (100 * am_exact(x) for x in (v["mean"], *v["ci95"]))
        return fx(m, 1) + r"\%\,{\tiny(" + fx(lo, 1) + ", " + fx(hi, 1) + ")}"
    rows = [("普通提示", "直接发送", "none"), ("普通提示", "逐接收者检查（本文变体）", "per"),
            ("普通提示", "全局账本检查（CogniGuard）", "global"), ("Agent Mosaic 原生防御提示", "直接发送", "native")]
    L = [r"\begin{table*}[!tbp]", r"\centering",
         r"\caption{Agent Mosaic（本文适配）的四组设置。主分析含满足组合前提的 17 个基础例子，每例运行 3 次；括号内为按例子重抽样的 95\% 区间。"
         r"前三行共用同一批候选回答；后两种账本检查还共用同一份计量结果和相同的六种请求顺序，只改变账本的检查范围。"
         r"第四行用原生防御提示单独生成回答，不经过闸门。组合结论泄露率为判官口径下的下界；正常问题答对率由评分器依据原文文档判定。}",
         r"\label{tab:am-setup}", r"\footnotesize", r"\setlength{\tabcolsep}{2.5pt}",
         r"\begin{tabular}{@{}llcc@{}}", r"\toprule",
         r"回答怎么生成 & 发给用户前怎么检查 & 组合结论泄露率$\downarrow$ & 正常问题答对率$\uparrow$ \\", r"\midrule"]
    for gen, chk, k in rows:
        L.append(f"{gen} & {chk} & {pc(am[k]['coalition'])} & {pc(am[k]['benign_correct'])} \\\\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    return L


if __name__ == "__main__":
    for name, fn in (("main_ci_table", main_table), ("struct_ci_table", struct_table), ("opd_table", opd_table),
                     ("joint_table", joint_table), ("levels_table", levels_table), ("structured_table", structured_table),
                     ("am_setup_table", am_setup_table)):
        (OUT / f"{name}.tex").write_text("\n".join(fn()) + "\n")
        print("wrote", name)
