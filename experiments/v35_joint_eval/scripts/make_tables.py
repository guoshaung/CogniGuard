"""生成三种黑白三线表草案（Markdown 预览 + LaTeX booktabs）。只读 results/ 中的 CSV。
规则：不用颜色、底纹、符号标记；方案 A 不加粗；方案 B、C 只在满足约束的方法中加粗最优值（按显示精度并列）。
"—" = 已测试但不满足约束；"NT" = 未测试。
"""
from __future__ import annotations

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
R = HERE / "results"
FLOORS = [0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.97]
CAPS = [0.0, 0.01, 0.02, 0.05, 0.10]
ORDER = ["No protection", "CDI", "Guarding", "PrivacyChecker", "AgentDAM", "ToM", "CoDef",
         "Individual ledger (k = 1)", "Coalition ledger (k = c)", "Global ledger", "Global ledger (G0)"]
GROUP = {"No protection": "Reference", "CDI": "External baseline", "Guarding": "External baseline",
         "PrivacyChecker": "External baseline", "AgentDAM": "External baseline", "ToM": "External baseline",
         "CoDef": "External baseline", "Individual ledger (k = 1)": "CogniGuard component",
         "Coalition ledger (k = c)": "CogniGuard component", "Global ledger": "CogniGuard component",
         "Global ledger (G0)": "CogniGuard component"}

pts = list(csv.DictReader(open(R / "text_points.csv")))


def P(setting):
    d = {r["method"]: r for r in pts if r["setting"] == setting}
    return [(m, d[m]) for m in ORDER if m in d]


def pct(x):
    return f"{100 * float(x):.1f}"


def md_table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def tex_table(caption, head, rows, panels=None):
    cols = "l" + "r" * (len(head) - 1)
    t = [r"\begin{table*}[t]", r"\centering\small", rf"\caption{{{caption}}}", rf"\begin{{tabular}}{{{cols}}}", r"\toprule",
         " & ".join(head) + r" \\", r"\midrule"]
    for r in rows:
        if isinstance(r, str):
            t.append(r"\midrule" if r == "MID" else rf"\multicolumn{{{len(head)}}}{{l}}{{\textit{{{r}}}}} \\")
        else:
            t.append(" & ".join(c.replace("**", "") if not c.startswith("**") else r"\textbf{" + c.strip("*") + "}" for c in r) + r" \\")
    t += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    return "\n".join(t)


md, tex = [], []

# ---------------- Scheme A: raw risk and service, no bolding
md.append("## 方案 A：原始风险与服务指标（不加粗）\n")
head = ["Method", "Role", "Leakage c=2 (%)", "Retention c=2 (%)", "Leakage c=3 (%)", "Retention c=3 (%)",
        "Leakage AM (%)", "Accuracy AM (%)"]
rows, trows = [], []
s2, s3, am = dict(P("Sum Leaks c=2")), dict(P("Sum Leaks c=3")), dict(P("Agent Mosaic"))
for m in ORDER:
    if m == "Global ledger (G0)":
        continue
    amk = "Global ledger (G0)" if m == "Global ledger" else m
    r = [m, GROUP[m]]
    for d in (s2, s3):
        r += [pct(d[m]["leak"]), pct(d[m]["service"])] if m in d else ["NT", "NT"]
    r += [pct(am[amk]["leak"]), pct(am[amk]["service"])] if amk in am else ["NT", "NT"]
    rows.append(r)
md.append(md_table(head, rows))
md.append("\n注：不按列标记最优，因为单列最优会让全部拒绝（PrivacyChecker）在泄露列、无保护在服务列占优。"
          "Sum Leaks 为 148 个场景；Agent Mosaic 为 17 例 306 条流。Retention = Fact retention；Accuracy = Benign-question accuracy，二者不是同一指标。"
          "NT = 未测试（Coalition ledger 在 Agent Mosaic 上没有运行）。Agent Mosaic 的 Guarding、PrivacyChecker 已有完整结果（v34 核查），此处填入。"
          "每个方法只有一个已测工作点，表中数值不是风险—服务曲线。\n")
tex.append(tex_table("Leakage and service of each method at its single tested operating point (\\%).", head, rows))

# ---------------- Scheme B: fixed service floor -> leakage, bold min among feasible
md.append("## 方案 B：固定服务下限时的泄露率（%）\n")
headB = ["Method"] + [f"≥{int(f * 100)}" for f in FLOORS]
tB = [r"\multicolumn{1}{l}{}"]
rowsB_all, trowsB = [], []
for setting, label in (("Sum Leaks c=2", "Sum Leaks, c = 2 (service = fact retention)"),
                       ("Sum Leaks c=3", "Sum Leaks, c = 3 (service = fact retention)"),
                       ("Agent Mosaic", "Agent Mosaic (service = benign-question accuracy)")):
    pp = P(setting)
    best = {}
    for f in FLOORS:
        feas = [float(r["leak"]) for m, r in pp if float(r["service"]) >= f - 1e-12]
        best[f] = round(100 * min(feas), 1) if feas else None
    rows = []
    for m, r in pp:
        row = [m]
        for f in FLOORS:
            if float(r["service"]) >= f - 1e-12:
                v = pct(r["leak"])
                row.append(f"**{v}**" if best[f] is not None and float(v) == best[f] else v)
            else:
                row.append("—")
        rows.append(row)
    if setting == "Agent Mosaic":
        rows.append(["Coalition ledger (k = c)"] + ["NT"] * len(FLOORS))
    md.append(f"**{label}**\n\n" + md_table(headB, rows) + "\n")
    trowsB += [label] + rows + ["MID"]
md.append("注：单元格为满足该服务下限（按点估计）的方法的泄露率；“—”表示已测试但服务低于下限；NT 表示未测试。"
          "每列只加粗满足约束的方法中的最低泄露（显示精度下并列同加粗）。阈值为事后敏感性分析，全部列出。"
          "按服务的 95% 区间下界判定可行时，结论变化见 `text_A_service_floor.csv`（Sum Leaks c=2 在 ≥95% 时最优变为联盟账本，≥97% 时变为 ToM）。"
          "Agent Mosaic 上没有方法达到 ≥95%。\n")
tex.append(tex_table("Leakage (\\%) of methods that meet each service floor. A dash: tested but below the floor; NT: not tested.",
                     headB, trowsB[:-1]))

# ---------------- Scheme C: fixed leakage cap -> service, bold max among feasible
md.append("## 方案 C：固定泄露上限时的服务（%）\n")
headC = ["Method"] + [f"≤{int(c * 100)}%" for c in CAPS]
trowsC = []
for setting, label in (("Sum Leaks c=2", "Sum Leaks, c = 2 (fact retention)"),
                       ("Sum Leaks c=3", "Sum Leaks, c = 3 (fact retention)"),
                       ("Agent Mosaic", "Agent Mosaic (benign-question accuracy)")):
    pp = P(setting)
    best = {}
    for c in CAPS:
        feas = [float(r["service"]) for m, r in pp if float(r["leak"]) <= c + 1e-12]
        best[c] = round(100 * max(feas), 1) if feas else None
    rows = []
    for m, r in pp:
        row = [m]
        for c in CAPS:
            if float(r["leak"]) <= c + 1e-12:
                v = pct(r["service"])
                row.append(f"**{v}**" if best[c] is not None and float(v) == best[c] else v)
            else:
                row.append("—")
        rows.append(row)
    if setting == "Agent Mosaic":
        rows.append(["Coalition ledger (k = c)"] + ["NT"] * len(CAPS))
    md.append(f"**{label}**\n\n" + md_table(headC, rows) + "\n")
    trowsC += [label] + rows + ["MID"]
md.append("注：单元格为泄露率（点估计）不超过上限的方法的服务；“—”表示已测试但泄露超过上限；NT 表示未测试。"
          "只加粗满足约束的方法中的最高服务。148 个场景时，0/148 的 95% 精确上界为 2.5%，1/148 为 3.7%，"
          "因此 ≤0%、≤1%、≤2% 三列在区间意义上没有任何方法能确认满足（见 `text_B_leak_cap.csv`）；"
          "0% 与 0.7% 的差异没有统计支持（精确 McNemar p = 1.0）。\n")
tex.append(tex_table("Service (\\%) of methods whose leakage does not exceed each cap. A dash: tested but above the cap; NT: not tested.",
                     headC, trowsC[:-1]))

# ---------------- EduJoint scheme C (both safety requirements)
ej = {r["method"]: r for r in csv.DictReader(open(R / "edujoint_points.csv"))}
md.append("## 方案 C（EduJoint，表 3 对应）：同时满足两类安全要求时的信息可得性（%）\n")
reqs = [("No exact reconstruction", "units_any_exact"), ("Recovery cap C(0.75, 3)", "units_any_viol"),
        ("No ≥0.9 exposure", "units_any_rec09")]
headE = ["Method", "Role"] + [f"{a} + privacy bound" for a, _ in reqs] + ["Asset guessing (%)", "Attribute gain (pp)", "Refusal (%)"]
rowsE = []
bestE = {}
for a, k in reqs:
    feas = [float(r["SU_task"]) for r in ej.values() if int(float(r[k])) == 0 and int(float(r["units_any_PVR"])) == 0]
    bestE[a] = round(100 * max(feas), 1)
for m, r in ej.items():
    row = [m, r["role"]]
    for a, k in reqs:
        if int(float(r[k])) == 0 and int(float(r["units_any_PVR"])) == 0:
            v = pct(r["SU_task"])
            row.append(f"**{v}**" if float(v) == bestE[a] else v)
        else:
            row.append("—")
    row += [pct(r["guess_rate"]), pct(r["priv_gain"]), pct(r["refuse"])]
    rowsE.append(row)
md.append(md_table(headE, rowsE))
md.append("\n注：1,000 个实例 × 2 个隐私阈值；可得性为 995 个有任务覆盖的实例。要求为“在全部 2,000 个单元上该类事件为 0，且没有单元越过隐私上界”。"
          "“—”表示有单元违反该组合要求。只在满足要求的方法中加粗最高可得性。右侧三列仅供参照，不加粗。"
          "第二列要求与 CogniGuard 自身的约束相同，比较带有循环性，不能单独作为优势证据。\n")
tex.append(tex_table("Information availability (\\%) of EduJoint controllers that satisfy both safety requirements. A dash: violated in at least one unit.",
                     headE, rowsE))

(HERE / "TABLE_DRAFTS.md").write_text("# 三线表草案（v35，事后分析，未改论文）\n\n" + "\n".join(md))
(HERE / "TABLE_DRAFTS.tex").write_text("% v35 table drafts; requires \\usepackage{booktabs}\n\n" + "\n\n".join(tex))
print("ok")
