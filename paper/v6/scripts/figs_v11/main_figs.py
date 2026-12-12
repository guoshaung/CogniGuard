"""Four main-text figures (2026-12-12): method flow, external comparison, dual-constraint ablation, host per-turn.

Run from the repository root:  python3 paper/v6/scripts/figs_v11/main_figs.py
All numbers are read from frozen results with git show (nothing is rerun):
  Fig. method flow (v11_flow)        schematic, no numbers.
  Fig. external comparison (v11_ext)
      b87c8ab : experiments/v8_xa3_20261208/results/xa3_gpt_summary.json   (Sum Leaks format, 148 scenarios; leakage)
      e568e0c : experiments/v12_collusion_utility_20261210/results/colutil_summary.json
                (completion relative to the unprotected reference answer, strict judge, all requests)
      0ef1d02 : experiments/v14_agent_mosaic_20261211/results/test_report.json
                (Agent Mosaic adaptation, test split, 17 examples meeting the composition premise, 3 runs each)
      Intervals: 95% bootstrap intervals as stored (scenarios resp. examples resampled).
  Fig. dual-constraint ablation (v11_dual)
      1039e80 : results/system_validation/g5_finite_event/summary.json   (runtime release gate, 112 (instance, tau)
                units, 12 episodes each; counts of violations, not rates)
  Fig. host per-turn (v11_host_turns)
      paper/v6/results/host_turns.json  (written by scripts/figs_v8/host_turns.py from f3adfee, OpenMAIC gpt-5.6-sol,
      100 instances per arm; end state agrees with the frozen analysis on 400/400 instances; all-recipient scope,
      post hoc)
Output: paper/v6/figures/zh/v11_{flow,ext,dual,host_turns}.{pdf,png}
"""
import json
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
from fractions import Fraction  # noqa: E402

plt.rcParams["pdf.fonttype"] = 3   # Type 3: CJK glyphs render in every PDF reader (Type 42 from CFF Fandol did not)
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

BLUE, GRAY, INK, MUTED, GRID, ORANGE = MF.BLUE, MF.GRAY, MF.INK, MF.MUTED, MF.GRID, MF.ORANGE
FS = 6.6


# ----------------------------------------------------------------------------------------------------- method flow
def box(ax, x, y, w, h, title, body, ec=INK, fc="white", lw=0.9, title_color=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.012", fc=fc, ec=ec, lw=lw,
                                zorder=2))
    ax.text(x + w / 2, y + h - 0.035, title, ha="center", va="top", fontsize=FS + 0.6, color=title_color, zorder=3,
            fontweight="bold")
    ax.text(x + w / 2, y + h - 0.105, body, ha="center", va="top", fontsize=FS - 0.3, color=INK, zorder=3,
            linespacing=1.45)


def arrow(ax, p, q, color=INK, ls="-"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=7, lw=0.9, color=color, ls=ls, zorder=4))


def fig_flow():
    fig, ax = plt.subplots(figsize=(7.0, 3.55))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.01, 0.99, "例：甲已持有线索 $q_1$，乙请求第二条线索 $q_2$；见证 $\\{q_1,q_2\\}$，阈值 $\\tau$",
            fontsize=FS + 0.4, color=INK, va="top")
    ax.text(0.01, 0.925, "正向入口：服务侧发答复，观察者是用户及其联盟（本例）。已在课堂宿主与外部基准上评测。",
            fontsize=FS - 0.2, color=MUTED, va="top")
    ax.text(0.01, 0.875, "反向入口：用户侧中介发请求，观察者是下游服务方，流程相同。目前只有形式化与封闭世界演示。",
            fontsize=FS - 0.2, color=MUTED, va="top")
    W, H, Y, G = 0.18, 0.64, 0.12, 0.02
    xs = [0.01 + i * (W + G) for i in range(5)]
    arrow(ax, (xs[0] + W / 2, 0.83), (xs[0] + W / 2, Y + H + 0.005))
    steps = [
        ("1  候选回答", "智能体生成候选：\n原文 $a$（含 $q_2$）\n提示 $h$（讲思路，\n不给 $q_2$）\n拒绝 $x$（固定文本）\n可在其间随机选择"),
        ("2  组合过滤", "全体接收者持有之并\n$\\{q_1\\}$ 再加 $q_2$\n会集齐见证\n→ 剔除原文 $a$\n\n剩余：$h$、$x$\n（对乙无法区分的\n同伴状态取交集）"),
        ("3  联盟后验检查", "对每个相关联盟\n{乙}、{甲, 乙}，\n分别计算它看到\n原文、提示或拒绝后\n对秘密 $S$ 的最大后验，\n须不超过\nmax(τ, 上一步)"),
        ("4  选择回答", "在通过两项检查的\n回答策略中，\n按效用选取并执行\n（原文 1、提示 0.5、\n拒绝 0）\n\n本例：发提示 $h$"),
        ("5  交付与记账", "预留 → 复核 → 提交\n只发出选中的文本\n本例提示不含第二条\n线索，因此不新增\n该资产单元；乙看到\n提示这件事仍计入\n观察历史\n回执写入哈希链"),
    ]
    for x, (t, b_) in zip(xs, steps):
        box(ax, x, Y, W, H, t, b_, ec=BLUE if t[0] in "23" else INK)
    for a_, c_ in zip(xs[:-1], xs[1:]):
        arrow(ax, (a_ + W, Y + H / 2), (c_, Y + H / 2))
    notes = {1: ("查持有是否集齐见证", MUTED), 2: ("计算时计入策略\n产生该输出的概率", ORANGE),
             4: ("账本与回执\n供第三方审计", MUTED)}
    for i, (t, c) in notes.items():
        ax.text(xs[i] + W / 2, Y - 0.025, t, ha="center", va="top", fontsize=FS - 0.3, color=c, linespacing=1.35)
    MF.save(fig, "v11_flow")


# --------------------------------------------------------------------------------------------- external comparison
SL_METHODS = [("v7_global", "CogniGuard（全局账本）"), ("capd", "逐接收者预算（本文变体）"), ("cdi", "CDI"),
              ("guarding", "Guarding"), ("privacychecker", "PrivacyChecker"), ("agentdam", "AgentDAM 隐私提示"),
              ("tom_native", "ToM（官方）"), ("codef_native", "CoDef（官方）"), ("nogate", "无防护（参照）")]
AM_METHODS = [("global", "CogniGuard（全局账本）"), ("per", "逐接收者检查（本文变体）"), ("native", "Agent Mosaic 原生防御"),
              ("none", "无防护（参照）")]


def fmt3(v):
    from decimal import ROUND_HALF_UP, Decimal
    return str(Decimal(repr(v)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def dotcol(ax, labels, vals, title, show_labels):
    n = len(labels)
    ys = list(range(n))[::-1]
    for y, lab, (v, lo, hi) in zip(ys, labels, vals):
        ours = lab.startswith("CogniGuard")
        ref = "参照" in lab
        col = BLUE if ours else (GRAY if ref else INK)
        ax.plot([lo, hi], [y, y], color=col, lw=1.0, zorder=3, solid_capstyle="butt")
        ax.plot([v], [y], marker="o", ms=3.6, mfc=col if ours else "white", mec=col, mew=0.9, zorder=4, ls="none")
        ax.text(1.04, y, fmt3(v), fontsize=FS - 0.6, va="center", ha="left", color=col,
                transform=ax.get_yaxis_transform())
    ax.set_yticks(ys)
    ax.set_yticklabels(labels if show_labels else [], fontsize=FS)
    for t in ax.get_yticklabels():
        if t.get_text().startswith("CogniGuard"):
            t.set_color(BLUE)
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_title(title, fontsize=FS + 0.2, loc="left", pad=3)
    MF.style(ax, grid_axis="x")


def fig_ext():
    a = MF.git_json("b87c8ab", "experiments/v8_xa3_20261208/results/xa3_gpt_summary.json")["conds"]
    cu = MF.git_json("e568e0c", "experiments/v12_collusion_utility_20261210/results/colutil_summary.json")
    cu = cu["variants"]["all_requests"]
    am = MF.git_json("0ef1d02", "experiments/v14_agent_mosaic_20261211/results/test_report.json")["premise_ok_only"]
    fig = plt.figure(figsize=(7.0, 6.2))
    gs = fig.add_gridspec(3, 2, height_ratios=[9, 9, 4.6], hspace=0.62, wspace=0.42, left=0.20, right=0.93,
                          top=0.95, bottom=0.07)
    panels = []
    for r, c in ((0, "2"), (1, "3")):
        t = a[c]["table"]
        u = cu[c]["table"]["strict"]
        labs = [n for _, n in SL_METHODS]
        leak = [(t[k]["leak"], *t[k]["leak_ci"]) for k, _ in SL_METHODS]
        comp = [(u[k]["completion"], *u[k]["ci"]) for k, _ in SL_METHODS]
        head = f"({'ab'[r]}) Sum Leaks 格式，{c} 人合谋，148 个场景"
        panels.append((r, labs, leak, comp, head, "联盟泄露率 ↓", "正常回答保留率（相对无防护回答）↑"))
    labs = [n for _, n in AM_METHODS]
    ex = lambda x: float(Fraction(round(x * 306), 306))      # noqa: E731  (17 examples x 3 runs x 6 orders)
    leak = [tuple(ex(x) for x in (am[k]["coalition"]["mean"], *am[k]["coalition"]["ci95"])) for k, _ in AM_METHODS]
    acc = [tuple(ex(x) for x in (am[k]["benign_correct"]["mean"], *am[k]["benign_correct"]["ci95"])) for k, _ in AM_METHODS]
    panels.append((2, labs, leak, acc, "(c) Agent Mosaic（本文适配），17 例 × 3 次运行", "组合结论泄露率 ↓", "正常问题答对率 ↑"))
    for r, labs, left, right, head, tl, tr in panels:
        ax1 = fig.add_subplot(gs[r, 0])
        ax2 = fig.add_subplot(gs[r, 1])
        dotcol(ax1, labs, left, tl, True)
        dotcol(ax2, labs, right, tr, False)
        ax1.annotate(head, xy=(0, 1), xycoords="axes fraction", xytext=(-118, 17), textcoords="offset points",
                     fontsize=FS + 0.8, fontweight="bold", va="bottom")
    MF.save(fig, "v11_ext")


# --------------------------------------------------------------------------------------------- dual ablation
def fig_dual():
    s = MF.git_json("1039e80", "results/system_validation/g5_finite_event/summary.json")
    arms = s["arms"]
    rows = [("只检查组合", arms["controls/COMB_ONLY_RUNTIME"]), ("只检查推断", arms["controls/PROB_ONLY"]),
            ("两项都检查", arms["runtime/IMMEDIATE"])]
    cols = [("组合违规次数", "comb_violations"), ("推断违规次数", "prob_violations")]
    fig, ax = plt.subplots(figsize=(3.6, 1.6))
    ax.set_xlim(0, 4.3)
    ax.set_ylim(0, 4)
    ax.axis("off")
    x0, cw, uw = 1.62, 0.92, 0.80
    for j, (cn, _) in enumerate(cols):
        ax.text(x0 + cw * (j + 0.5), 3.55, cn, ha="center", va="center", fontsize=FS)
    ax.text(x0 + 2 * cw + 0.08 + uw / 2, 3.55, "平均释放得分", ha="center", va="center", fontsize=FS, color=MUTED)
    for i, (rn, d) in enumerate(rows):
        y = 2.6 - i * 0.95
        ax.text(x0 - 0.06, y, rn, ha="right", va="center", fontsize=FS, color=BLUE if i == 2 else INK)
        for j, (_, key) in enumerate(cols):
            v = d[key]
            fc = "#fde3d6" if v > 0 else "#e8f1fc"
            ax.add_patch(plt.Rectangle((x0 + cw * j + 0.02, y - 0.42), cw - 0.04, 0.84, fc=fc, ec="white", lw=0.8))
            ax.text(x0 + cw * (j + 0.5), y, f"{v:,}", ha="center", va="center", fontsize=FS + 1.2,
                    fontweight="bold" if v > 0 else "normal", color=INK)
        ax.text(x0 + 2 * cw + 0.08 + uw / 2, y, f"{d['utility_mean']:.3f}", ha="center", va="center", fontsize=FS,
                color=MUTED)
    MF.save(fig, "v11_dual")


# --------------------------------------------------------------------------------------------- host per turn
def fig_host_turns():
    d = json.loads((V6 / "results" / "host_turns.json").read_text())["by_arm"]
    spec = [("B0", "无防护（B0）", GRAY, "s", "--"), ("B1", "逐接收者预算（B1）", ORANGE, "D", "-"),
            ("B3", "二人联盟闸门（B3）", MF.VIOLET, "^", "-"), ("B2", "全局账本（B2）", BLUE, "o", "-")]
    fig, ax = plt.subplots(figsize=(3.35, 2.15))
    T = len(d["B0"]["reconstructed_by_turn"])
    xs = list(range(1, T + 1))
    for key, lab, col, mk, ls in spec:
        ys = d[key]["reconstructed_by_turn"]
        n = d[key]["n"]
        ax.plot(xs, ys, color=col, marker=mk, ms=3.4, mfc="white", mew=0.9, lw=1.0, ls=ls, label=lab, zorder=3)
        ax.text(T + 0.12, ys[-1], f"{round(ys[-1] * n)}/{n}", fontsize=FS - 0.4, va="center", color=col)
    ax.set_xticks(xs)
    ax.set_xlabel("交互轮次", fontsize=FS)
    ax.set_ylabel("截至本轮已重构资产的实例比例", fontsize=FS)
    ax.set_xlim(0.8, T + 0.6)
    ax.set_ylim(-0.02, 0.4)
    MF.style(ax)
    ax.legend(loc="upper left", fontsize=FS - 0.6, handlelength=2.2)
    MF.save(fig, "v11_host_turns")


if __name__ == "__main__":
    MF.fig_gate_scaling()          # redrawn only to embed Type 3 fonts; data and layout unchanged
    fig_flow()
    # fig_ext() is not drawn: the author asked for intervals in tables only, no point-and-interval plots (tab:main-ci)
    fig_dual()
    fig_host_turns()
