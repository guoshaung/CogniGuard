"""Report for gate_profile.py: a Markdown summary, a LaTeX table and a stacked bar chart of mean parts.

    python3 make_report.py results/gate_profile.json
Writes RESULT_GATE_PROFILE.md (this directory), paper/v6/results/gate_profile_table.tex and
paper/v6/figures/zh/v15_gate_profile.{pdf,png}. Stacked bars use per-part MEANS, which add up to the mean total;
medians and p95 values are tabulated per part and never added up.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
V6 = REPO / "paper" / "v6"
PARTS = [("meter", "计量（文本→单元）"), ("read", "账本读取"), ("merge", "合并持有集合"), ("check", "见证检查"),
         ("commit", "记账"), ("log", "决策日志"), ("other", "其他")]


def main(path):
    d = json.loads(Path(path).read_text())
    cells = d["cells"]
    by = {(c["arm"], c["witnesses"], c["accounts"]): c for c in cells}
    Ws = sorted({c["witnesses"] for c in cells})
    As = sorted({c["accounts"] for c in cells})

    # ---- Markdown
    L = ["# RESULT_GATE_PROFILE：单次组合判定的耗时构成（离线，不调用模型）", "",
         f"- 代码：冻结的旁路服务 `be2c8f7`（只读导入，外部计时）；脚本 `gate_profile.py`。",
         f"- 机器：{d['machine']['platform']}，Python {d['machine']['python']}；每格预热 {d['warmups']} 次、计时 {d['reps']} 次。",
         "- 合成设置：见证大小 8；账号数 A ∈ {2, 4, 8, 16, 32}；见证数 W ∈ {10, 100, 1000}；每次请求只披露一个未被持有的单元，所有判定都放行，两组走相同代码路径。",
         "- 与此前 C4 基准（Apple M1 Pro）机器不同、账本内容不同，绝对数值不可直接对比；本表只回答“同一次判定的时间花在哪里”。", "",
         "## 各部分平均耗时（ms；均值可加总为总耗时均值）", ""]
    hdr = "| 组 | W | A | 账本行数 | " + " | ".join(n for _, n in PARTS) + " | 总计 | 总计 p95 |"
    L += [hdr, "|" + "---|" * (len(PARTS) + 6)]
    for arm in ("B2", "B3"):
        for W in Ws:
            for A in As:
                c = by[(arm, W, A)]
                m = c["mean_ms"]
                L.append(f"| {arm} | {W} | {A} | {c['ledger_rows']} | " + " | ".join(
                    (f"{m[k]:.3f}" if k in m else "—") for k, _ in PARTS) + f" | {m['total']:.3f} | {c['p95_ms']['total']:.3f} |")
    L += ["", "## 各部分 p95（ms；单独报告，不相加）", "", "| 组 | W | A | " + " | ".join(n for _, n in PARTS) + " |",
          "|" + "---|" * (len(PARTS) + 3)]
    for arm in ("B2", "B3"):
        for W in Ws:
            for A in (As[0], As[-1]):
                p = by[(arm, W, A)]["p95_ms"]
                L.append(f"| {arm} | {W} | {A} | " + " | ".join((f"{p[k]:.3f}" if k in p else "—") for k, _ in PARTS) + " |")
    share = []
    for arm in ("B2", "B3"):
        for W in Ws:
            for A in As:
                m = by[(arm, W, A)]["mean_ms"]
                share.append((arm, W, A, m["meter"] / m["total"],
                              (m.get("read", 0) + m.get("merge", 0) + m.get("check", 0)) / m["total"],
                              m.get("read", 0) + m.get("merge", 0) + m.get("check", 0)))
    lo = min(s[3] for s in share if s[1] == Ws[-1])
    L += ["", "## 结论（只针对本设置）", "",
          f"- W = {Ws[-1]} 时，计量（把文本对应到已登记单元）占单次判定平均耗时的 {100 * lo:.1f}% 以上，并随登记单元数增长；B3 每次判定调用计量两次。",
          f"- 组合检查本身（账本读取 + 合并 + 见证检查）在全部格子里平均不超过 {max(s[5] for s in share):.3f} ms；账本读取随账号数（账本行数）缓慢增长。",
          "- 记账与决策日志是固定的写入开销，与 A、W 基本无关。",
          "- 因此此前“随账号数变慢”的观察不能归因于见证检查；在本设置下，可扩展性的主要瓶颈是计量。此前基准的脚本未入库，两者差异的原因无法逐项核对。"]
    (HERE / "RESULT_GATE_PROFILE.md").write_text("\n".join(L) + "\n")

    # ---- LaTeX table (means, W = 1000 and W = 10; A = 2 and 32)
    T = [r"\begin{table}[!tbp]", r"\centering",
         r"\caption{单次组合判定的平均耗时构成（ms，合成账本，见证大小 8，每格 100 次）。各部分均值相加等于总耗时均值；"
         r"组合检查指账本读取、合并持有集合与见证检查之和。B3 在一次判定中调用计量两次，其合并步骤包含在见证检查内。}",
         r"\label{tab:gate-profile}", r"\footnotesize", r"\setlength{\tabcolsep}{2.6pt}",
         r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
         r"方法 & $W$ & $A$ & 计量 & 组合检查 & 记账与日志 & 总计 \\", r"\midrule"]
    for arm, name in (("B2", "全局账本"), ("B3", "二人联盟闸门")):
        for W in (Ws[0], Ws[-1]):
            for A in (As[0], As[-1]):
                m = by[(arm, W, A)]["mean_ms"]
                comp = m.get("read", 0) + m.get("merge", 0) + m.get("check", 0)
                T.append(f"{name} & {W} & {A} & {m['meter']:.2f} & {comp:.3f} & {m.get('commit', 0) + m['log']:.2f} & {m['total']:.2f} \\\\")
        if arm == "B2":
            T.append(r"\midrule")
    T += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (V6 / "results" / "gate_profile_table.tex").write_text("\n".join(T) + "\n")

    # ---- stacked bars of means (W = largest), one group per arm
    sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
    import make_figs as MF
    import matplotlib.pyplot as plt
    plt.rcParams["pdf.fonttype"] = 3
    cols = {"meter": MF.GRAY, "read": MF.BLUE, "merge": MF.AQUA, "check": MF.VIOLET, "commit": MF.ORANGE,
            "log": "#f3b48c", "other": "#d9d9d9"}
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.3), sharey=False)
    for ax, (arm, name) in zip(axes, (("B2", "全局账本"), ("B3", "二人联盟闸门"))):
        xs = list(range(len(As)))
        bottom = [0.0] * len(As)
        for k, lab in PARTS:
            vals = [by[(arm, Ws[-1], A)]["mean_ms"].get(k, 0.0) for A in As]
            if not any(vals):
                continue
            ax.bar(xs, vals, bottom=bottom, color=cols[k], width=0.62, label=lab, edgecolor="white", lw=0.3)
            bottom = [b + v for b, v in zip(bottom, vals)]
        ax.set_xticks(xs, [str(A) for A in As])
        ax.set_xlabel("账号数 $A$")
        ax.set_title(f"{name}（$W$ = {Ws[-1]}）", fontsize=7.2, loc="left")
        MF.style(ax)
    axes[0].set_ylabel("单次判定平均耗时（ms）")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=7, fontsize=6.0, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    MF.save(fig, "v15_gate_profile")


if __name__ == "__main__":
    main(sys.argv[1])
