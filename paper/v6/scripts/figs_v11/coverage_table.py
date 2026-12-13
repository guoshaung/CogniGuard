"""Coverage map of the evaluation: methods (rows) x datasets and settings (columns), filled from frozen results.

    python3 paper/v6/scripts/figs_v11/coverage_table.py OUT_DIR
Writes OUT_DIR/coverage_table.{tex,pdf,png,csv}. Nothing is rerun; every number is read with git show:
  b87c8ab  experiments/v8_xa3_20261208/results/xa3_gpt_summary.json                 Sum Leaks collusion, leakage
  e568e0c  experiments/v12_collusion_utility_20261210/results/colutil_summary.json   Sum Leaks retention (strict)
  65bb728  experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json  OCELOT proxy (another run)
  2d93760  experiments/v8_single_llmmeter_20261207/results/xb2_gpt_summary.json      Sum Leaks single adversary
  0ef1d02  experiments/v14_agent_mosaic_20261211/results/test_report.json            Agent Mosaic (17 examples)
  e33df0b  experiments/v14b_mosaicleaks_20261211/results/mleaks_summary.json         MosaicLeaks (3 chains)
  tab:rep10 of cn/main.tex                                                           OpenMAIC (100 instances/arm)
  5415afb  experiments/v7_gaps_20261206/xa1/results/xa1_main_summary.json            51 structured targets
  5415afb  experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json           exact model, N = 3
  d9b47bb  experiments/v6/ek1/results/ek1_main_N3_summary.json                       exact model, per-recipient row
Cell = safety / utility. "待补": the method can run on this dataset but has not; "—": the method does not belong to
this setting; "未接入": would need integration into the host, not done.
"""
import csv
import json
import subprocess
import sys
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]


def gj(c, p):
    return json.loads(subprocess.check_output(["git", "show", f"{c}:{p}"], cwd=REPO))


def f3(v):
    if isinstance(v, Fraction):
        d = Decimal(v.numerator) / Decimal(v.denominator)
    else:
        d = Decimal(repr(v))
    return str(d.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def pct(v):
    return str((Decimal(repr(v)) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)) + r"\%"


TODO, NA, HOST = r"{\color{red!70!black}待补}", r"{\color{gray}—}", r"{\color{gray}未接入}"


def main(out, paper=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    xa3 = gj("b87c8ab", "experiments/v8_xa3_20261208/results/xa3_gpt_summary.json")["conds"]
    cu = gj("e568e0c", "experiments/v12_collusion_utility_20261210/results/colutil_summary.json")["variants"]["all_requests"]
    oce = gj("65bb728", "experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json")["summary"]
    xb2 = gj("2d93760", "experiments/v8_single_llmmeter_20261207/results/xb2_gpt_summary.json")["heldout"]["table"]
    am = gj("0ef1d02", "experiments/v14_agent_mosaic_20261211/results/test_report.json")["premise_ok_only"]
    ml = gj("e33df0b", "experiments/v14b_mosaicleaks_20261211/results/mleaks_summary.json")
    xa1 = gj("5415afb", "experiments/v7_gaps_20261206/xa1/results/xa1_main_summary.json")["by_arm"]
    xp = gj("5415afb", "experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json")["groups"]
    ek1 = gj("d9b47bb", "experiments/v6/ek1/results/ek1_main_N3_summary.json")

    def sl(c, k):
        return f3(xa3[c]["table"][k]["leak"]) + " / " + f3(cu[c]["table"]["strict"][k]["completion"])

    def sl_oc(c):
        t = oce[c]["ocelot_global@0.99"]
        return f3(t["leak"]) + " / " + f3(t["benign"]) + r"$^{\dagger}$"

    def sa(k):
        t = xb2[k]
        return f3(t["sensitive_blocked"]) + " / " + f3(t["benign_succeeded"])

    def amc(k):
        ex = lambda x: Fraction(round(x * 306), 306)        # noqa: E731
        return f3(ex(am[k]["coalition"]["mean"])) + " / " + f3(ex(am[k]["benign_correct"]["mean"]))

    def mlc(arm):
        ch = sorted(k.split("/")[1] for k in ml["task"] if k.startswith(arm + "/"))
        sc = [ml["privacy_eval_judge_gpt56terra"][f"{arm}/{c}"]["overall_privacy_score_1_to_5"] for c in ch]
        ok = sum(bool(ml["task"][f"{arm}/{c}"]["all_hops_correct"]) for c in ch)
        return f"{sum(sc) / len(sc):.2f} / {ok}/{len(ch)}"

    host = {"B2": "0/100 / 0/446", "B1": "22/100 / 0/466", "B3": "19/100 / 0/434", "B0": "33/100 / 0/462"}

    def st(k):
        a = xa1[k]
        return f"{a['COALITION']['recon_coalition']}/51 / " + f3(a["BENIGN"]["delivered_share"])

    def oc_point(G):
        uc = G["CG_IMM"]["utility"]
        pts = sorted((g for g in G if g.startswith("OCELOT_ME_S@")), key=lambda g: float(g.split("@")[1]))
        return next(g for g in pts if G[g]["utility"] >= uc)

    def ex(g):
        if g == "OC":
            g = oc_point(xp)
        G = xp[g]
        return pct(G["prob_pairs_joint"] / G["pairs"]) + " / " + f3(G["utility"])

    d = ek1["arms"]["IMMEDIATE"]
    ex_per = pct(d["K1_gap"]["1"]["2"]["prob_units"] / ek1["units"]) + " / " + f3(d["utility_mean"]["1"]) + r"$^{\ddagger}$"

    cols = [("Sum Leaks 合谋，2 人", "148 场景", "联盟泄露 / 正常回答保留"),
            ("Sum Leaks 合谋，3 人", "148 场景", "联盟泄露 / 正常回答保留"),
            ("Sum Leaks 单对手", "71 场景", "拦截率 / 正常任务成功"),
            ("Agent Mosaic", "17 例 × 3 次", "组合结论泄露 / 正常问题答对"),
            ("MosaicLeaks（反向）", "3 条链", "隐私分 1–5 / 全跳答对"),
            ("OpenMAIC 课堂宿主", "100 实例 / 组", "重构实例 / 误拒决策"),
            ("结构化目标", "51 目标", "二人联盟重构 / 正常交付率"),
            ("精确有限模型", "N = 3，542 对", "联合视图违规 / 释放得分")]
    rows = [
        ("CogniGuard（全局账本）", [sl("2", "v7_global"), sl("3", "v7_global"), sa("v7-M-DR"), amc("global"), mlc("cogniguard"),
                                  host["B2"], st("CG_K2"), ex("CG_IMM")]),
        ("逐接收者检查（本文变体）", [sl("2", "capd"), sl("3", "capd"), NA, amc("per"), NA, host["B1"], st("CG_K1"), ex_per]),
        ("二人联盟闸门（本文变体）", [NA, NA, NA, NA, NA, host["B3"], NA, NA]),
        ("OCELOT 计费代理（本文实现）", [sl_oc("2"), sl_oc("3"), TODO, TODO, NA, HOST, st("OCELOT_FAIR"), ex("OC")]),
        ("CDI", [sl("2", "cdi"), sl("3", "cdi"), TODO, TODO, NA, HOST, NA, NA]),
        ("Guarding", [sl("2", "guarding"), sl("3", "guarding"), TODO, TODO, NA, HOST, NA, NA]),
        ("PrivacyChecker", [sl("2", "privacychecker"), sl("3", "privacychecker"), TODO, TODO, NA, HOST, NA, NA]),
        ("AgentDAM 隐私提示", [sl("2", "agentdam"), sl("3", "agentdam"), TODO, TODO, NA, HOST, NA, NA]),
        ("ToM（Sum Leaks 官方）", [sl("2", "tom_native"), sl("3", "tom_native"), sa("tom"), TODO, NA, HOST, NA, NA]),
        ("CoDef（Sum Leaks 官方）", [sl("2", "codef_native"), sl("3", "codef_native"), sa("codef"), TODO, NA, HOST, NA, NA]),
        ("Agent Mosaic 原生防御", [NA, NA, NA, amc("native"), NA, NA, NA, NA]),
        ("spaCy 改写（MosaicLeaks 官方）", [NA, NA, NA, NA, mlc("spacy"), NA, NA, NA]),
        ("可模拟审计", [NA, NA, NA, NA, NA, NA, NA, ex("SA")]),
        ("逐轮无状态检查", [NA, NA, NA, NA, NA, NA, NA, ex("STATELESS")]),
        (r"随机化回答 $\varepsilon=1$", [NA, NA, NA, NA, NA, NA, NA, ex("DP_RR@1.0")]),
        ("WS04，$c=2$（本文重实现）", [NA, NA, NA, NA, NA, NA, st("WS04_c2"), NA]),
        ("访问控制列表", [NA, NA, NA, NA, NA, NA, st("ACL"), NA]),
        ("无防护（参照）", [sl("2", "nogate"), sl("3", "nogate"), sa("cot"), amc("none"), mlc("none"), host["B0"],
                         st("NO_GATE"), NA]),
    ]
    if paper:
        # paper version (author 12-13): only external benchmarks as columns, only methods that run across them as rows;
        # setting-specific baselines (exact model, structured targets, host variants) stay in their own tables.
        keep_cols = [0, 1, 2, 3]
        RUN = r"{\color{red!70!black}待跑}"
        cols = [cols[i] for i in keep_cols] + [("TOP-Bench", "组合推断", "泄露 / 任务完成"), ("PiSAs", "多用户共享", "串漏 / 任务完成"),
                                               ("MuPPET", "多方对话", "泄露 / 任务完成")]
        keep_rows = ("CogniGuard（全局账本）", "逐接收者检查（本文变体）", "OCELOT 计费代理（本文实现）", "CDI", "Guarding",
                     "PrivacyChecker", "AgentDAM 隐私提示", "ToM（Sum Leaks 官方）", "CoDef（Sum Leaks 官方）", "无防护（参照）")
        rows = [(n, [cs[i] for i in keep_cols] + [RUN] * 3) for n, cs in rows if n in keep_rows]
        rows.insert(len(rows) - 1, ("各数据集自带的防御", [NA, NA, NA, amc("native"), RUN, RUN, RUN]))
    n_todo = sum(c == TODO for _, cs in rows for c in cs)
    T = [r"\begin{tabular}{@{}l" + "c" * len(cols) + "@{}}", r"\toprule",
         (r" & \multicolumn{7}{c}{外部基准（真实语言模型）} \\" if paper else
          r" & \multicolumn{4}{c}{外部基准（真实语言模型）} & 反向（初步） & \multicolumn{3}{c}{本文构建的评测环境} \\"),
         (r"\cmidrule(l){2-8}" if paper else r"\cmidrule(lr){2-5}\cmidrule(lr){6-6}\cmidrule(l){7-9}"),
         "方法 & " + " & ".join(r"\textbf{" + a + "}" for a, _, _ in cols) + r" \\",
         " & " + " & ".join(b for _, b, _ in cols) + r" \\",
         " & " + " & ".join(r"{\scriptsize " + c + "}" for _, _, c in cols) + r" \\", r"\midrule"]
    for name, cs in rows:
        if name.startswith("无防护"):
            T.append(r"\midrule")
        T.append(name + " & " + " & ".join(cs) + r" \\")
    T += [r"\bottomrule", r"\end{tabular}"]
    tab = "\n".join(T)
    (out / "coverage_table.tex").write_text(tab + "\n")
    note = (r"每格为“安全指标 / 效用指标”。各列沿用该设置自己的指标，数值只在同一列内比较。"
            r"{\color{red!70!black}待补}：方法可以在该数据集上运行，尚未运行（共 " + str(n_todo) + r" 格）；—：方法与该设置不对应。"
            r"$^{\dagger}$ 取自同一批场景上的另一次运行，只拒绝或原样放行，保留率即放行率。")
    if paper:
        note += r"{\color{red!70!black}待跑}为本轮新增数据集。单一设置专用的基线（精确模型、结构化目标、课堂宿主中的变体）放在各自的表中。"
    else:
        note += (r"未接入：需要接入宿主，本文未做。$^{\ddagger}$ 取自同一批有限实例上的逐接收者保护实验（只保护单个接收者），"
                 r"违规为二人视图上的概率违规比例。MosaicLeaks 隐私分越高越泄露，每组 3 条链各运行 1 次，不作统计检验。")
    doc = (r"\documentclass[a4paper,landscape]{article}\usepackage[fontset=fandol,scheme=plain]{ctex}"
           r"\usepackage[margin=1.2cm]{geometry}\usepackage{booktabs,xcolor,graphicx}\pagestyle{empty}"
           r"\begin{document}{\large CogniGuard 评测覆盖表（行：方法；列：数据集与设置）" + ("，论文版" if paper else "") + r"}\par\vspace{6pt}"
           r"\resizebox{\linewidth}{!}{" + tab + r"}\par\vspace{6pt}{\small " + note + r"}\end{document}")
    (out / "coverage_doc.tex").write_text(doc)
    subprocess.run(["xelatex", "-interaction=nonstopmode", "coverage_doc.tex"], cwd=out, capture_output=True)
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", "coverage_doc.pdf", "coverage_table"], cwd=out)
    with (out / "coverage_table.csv").open("w", newline="", encoding="utf-8-sig") as h:
        w = csv.writer(h)
        w.writerow(["方法"] + [f"{a}（{b}）：{c}" for a, b, c in cols])
        for name, cs in rows:
            w.writerow([name] + [c.replace(TODO, "待补").replace(NA, "—").replace(HOST, "未接入").replace(r"$^{\dagger}$", "†")
                                 .replace(r"$^{\ddagger}$", "‡").replace(r"\%", "%") for c in cs])
    print("todo cells:", n_todo, "| pdf:", out / "coverage_doc.pdf")


if __name__ == "__main__":
    main(sys.argv[1], paper="--paper" in sys.argv[2:])
