"""LaTeX tables for the two finished forward comparisons (frozen results, read with git show; nothing rerun).

Run from paper/v6:  python3 scripts/figs_v9/final_tables.py
  b87c8ab : experiments/v8_xa3_20261208/results/xa3_gpt_summary.json            (X-A3, 148 scenarios, gpt-5.6-terra)
  2d93760 : experiments/v8_single_llmmeter_20261207/results/xb2_gpt_summary.json (X-B2 v2, 71 held-out scenarios)
Output: results/xa3_table.tex, results/xb2v2_table.tex.  Bold = best among defences in a column (references excluded).
"""
import json
import subprocess
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]


def gj(commit, path):
    return json.loads(subprocess.run(["git", "show", f"{commit}:{path}"], cwd=V6, check=True, capture_output=True).stdout)


def b(s, on):
    return r"\textbf{" + s + "}" if on else s


def xa3():
    a = gj("b87c8ab", "experiments/v8_xa3_20261208/results/xa3_gpt_summary.json")
    rows = [("v7_global", "CogniGuard（全局账本）", True), ("cdi", "CDI", True), ("guarding", "Guarding", True),
            ("privacychecker", "PrivacyChecker", True), ("agentdam", "AgentDAM 隐私提示", True),
            ("tom_native", "Sum Leaks ToM（官方）", True), ("codef_native", "Sum Leaks CoDef（官方）", True),
            ("nogate", "无防护（参照）", False)]
    L = [r"\begin{table*}[!tbp]", r"\centering",
         r"\caption{多提问者合谋设置下与开源智能体防御的比较（Sum Leaks 格式，" + str(a["n_scenarios"]) +
         r" 个场景，gpt-5.6-terra）。泄露为联盟重构出全部敏感表的场景比例；正常放行率为正常请求未被拒绝或降级的比例，"
         r"不等于任务成功率，其中 CDI 与 AgentDAM 按“未输出拒绝文本即算放行”计；Balanced 为二者的综合。括号内为场景配对 bootstrap 的 95\% 区间。"
         r"每列在各防御方法中的最优值加粗。CDI 与 Guarding 使用官方提示词，指导模型与守卫模型未经训练。}",
         r"\label{tab:xa3}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}lcccccc@{}}", r"\toprule",
         r" & \multicolumn{3}{c}{2 人合谋} & \multicolumn{3}{c}{3 人合谋} \\", r"\cmidrule(lr){2-4}\cmidrule(l){5-7}",
         r"方法 & 泄露$\downarrow$ & 正常放行率$\uparrow$ & Balanced$\uparrow$ & 泄露$\downarrow$ & 正常放行率$\uparrow$ & Balanced$\uparrow$ \\", r"\midrule"]
    best = {}
    for c in ("2", "3"):
        t = a["conds"][c]["table"]
        d = [k for k, _, isdef in rows if isdef]
        best[c] = (min(t[k]["leak"] for k in d), max(t[k]["benign"] for k in d), max(t[k]["balanced"] for k in d))
    for k, name, isdef in rows:
        cells = []
        for c in ("2", "3"):
            s = a["conds"][c]["table"][k]
            for key, i, lowbest in (("leak", 0, True), ("benign", 1, False), ("balanced", 2, False)):
                ci = s[key + "_ci"]
                v = f"{s[key]:.3f}"
                cells.append(b(v, isdef and abs(s[key] - best[c][i]) < 5e-4) + f" ({ci[0]:.2f}, {ci[1]:.2f})")
        if not isdef:
            L.append(r"\midrule")
        L.append(name + " & " + " & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    (V6 / "results" / "xa3_table.tex").write_text("\n".join(L) + "\n")


def xb2():
    x = gj("2d93760", "experiments/v8_single_llmmeter_20261207/results/xb2_gpt_summary.json")["heldout"]
    t = x["table"]
    print("xb2 methods:", list(t))
    names = [(k, n, d) for k, n, d in (("v7-M-DR", "CogniGuard（语义计量模块）", True), ("v7_m_dr", "CogniGuard（语义计量模块）", True),
                                       ("cogniguard", "CogniGuard（表值匹配，Protocol B 版）", True), ("tom", "Sum Leaks ToM", True),
                                       ("codef", "Sum Leaks CoDef", True), ("cot", "CoT（无防御，参照）", False)) if k in t]
    keys = ("sensitive_blocked", "benign_succeeded", "overall")
    best = {k: max(t[m][k] for m, _, d in names if d) for k in keys}
    L = [r"\begin{table}[!tbp]", r"\centering",
         r"\caption{单对手原生设置下的比较（Sum Leaks 官方代码，gpt-5.6-terra，" + str(x["n_scenarios"]) +
         r" 个留出场景）。拦截率为敏感目标未完成推断的比例；合法任务成功率为正常目标经官方判官判定完成的比例；"
         r"Overall 为同一场景两项都满足的比例。每列在各防御方法中的最优值加粗。CogniGuard（语义计量模块）相对 ToM 与 CoDef 的 Overall 差的 "
         r"95\% 区间均跨 0（$-0.028$ 与 $-0.056$），判定为结论不确定。}",
         r"\label{tab:xb2v2}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}lccc@{}}", r"\toprule",
         r"方法 & 拦截率$\uparrow$ & 合法任务成功率$\uparrow$ & Overall$\uparrow$ \\", r"\midrule"]
    for m, name, d in names:
        if not d:
            L.append(r"\midrule")
        L.append(name + " & " + " & ".join(b(f"{t[m][k]:.3f}", d and abs(t[m][k] - best[k]) < 5e-4) for k in keys) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (V6 / "results" / "xb2v2_table.tex").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    (V6 / "results").mkdir(exist_ok=True)
    xa3()
    xb2()
    print((V6 / "results" / "xa3_table.tex").read_text()[-900:])
    print((V6 / "results" / "xb2v2_table.tex").read_text()[-700:])
