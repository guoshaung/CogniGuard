"""Figures of the V6 English manuscript (vector PDF).

Run from the repository root:  python paper/v6/scripts/make_figures.py [--zh]
With --zh, the same figures are written to figures/zh/ with Chinese labels (for cn/main.tex).
Result figures read only paper/v6/data/*.json, which are byte-identical copies of
experiments/v6/ek1/results/ek1_main_N{3,4}_summary.json at commit 3e7d334 (hashes in data/SOURCES.md).
Numbers for the channel figure are typed in from experiments/v6/ec2/EC2_RESULT.md and
experiments/v6/ec3a/EC3A_RESULT.md; nothing is recomputed here.
Line convention in the architecture figure: solid = implemented on the runtime path;
dashed = implemented offline / single-recipient only; dotted = not implemented.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as _fm
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.text import Text

ROOT = Path(__file__).resolve().parents[1]
ZH_MODE = "--zh" in sys.argv
DATA, OUT = ROOT / "data", ROOT / "figures" / ("zh" if ZH_MODE else "")
OUT.mkdir(parents=True, exist_ok=True)
for _p in Path("/usr/share/texlive/texmf-dist/fonts/opentype/public/fandol").glob("Fandol[SH]*.otf"):
    _fm.fontManager.addfont(str(_p))
CJK = "FandolSong"

# Chinese labels: exact-match (regex) rules applied to every rendered text at save time.
ZH = [
    (r"Request\n\(principal \$i\$,\nunit request\)", "请求\n（主体 $i$，\n请求单元）"),
    (r"M1 Knowledge and\ncoalition state:.*", "M1 知识与联盟状态：\n按主体持久的账本，\n视图 $|C|\\leq k$"),
    (r"M2 Dual-semantic.*", "M2 双语义可行菜单：\n对所有 $|C|\\leq k$，\n$\\mathrm{Comb}(C)$ 与 $\\mathrm{Prob}(C)$"),
    (r"M3 OPD selection.*", "M3 OPD 在菜单内\n选择\n（只影响效用）"),
    (r"M4 CGC:.*", "M4 CGC：授权、预留、\n提交前复核\n（授权、版本），\n提交或取消"),
    (r"Host delivery boundary:.*", "宿主交付边界：\n缓冲、判定、发出、\n确认\n（失败即关闭）"),
    (r"Evidence layers.*", "证据分层\nD：授权回执\nH：宿主交付记录\nC：客户端捕获"),
    (r"M5 Independent audit.*", "M5 独立审计；策略身份绑定\nPASS / VIOLATION /\nINSUFFICIENT /\nEVIDENCE_INVALID"),
    (r"Recipient observations.*", "接收者观察\nC1 内容，C2 反馈\nC3 决策\nC4 元数据"),
    (r"only delivered content.*", "只有交付内容与可见决策到达接收者；内部日志与回执不到达"),
    (r"audit \$\\to\$ controller.*", "审计 $\\to$ 控制器\n状态对账（未实现）"),
    (r"multi-recipient Prob:.*", "多主体 Prob：\n只有离线实现 + 在线等价性测试"),
    (r"implemented on the runtime path", "已在运行时路径上实现"),
    (r"offline, or single-recipient only at runtime", "只有离线实现，或运行时只覆盖单主体"),
    (r"not implemented", "未实现"),
    (r"\((a|b)\) mean utility, (\$N=\d\$)", r"(\1) 平均效用，\2"),
    (r"mean utility", "平均效用"),
    (r"protection scope \$k\$", "保护范围 $k$"),
    (r"\(c\) decision cost", "(c) 决策开销"),
    (r"median wall time / \(\$k=1\$\)", "墙钟时间中位数 / ($k=1$)"),
    (r"OPD, probabilistic", "OPD，概率违规"),
    (r"OPD, combinatorial", "OPD，组合违规"),
    (r"IMMEDIATE, probabilistic", "IMMEDIATE，概率违规"),
    (r"IMMEDIATE, combinatorial", "IMMEDIATE，组合违规"),
    (r"(IMMEDIATE|OPD), (\$N=\d\$)", r"\1，\2"),
    (r"\$k=(\d)\$\n(\d)-recipient views", r"$k=\1$\n\2 人视图"),
    (r"\((a|b)\) (\$N=\d\$), (\d+) \(instance, \$\\tau\$\) units", r"(\1) \2，\3 个 (实例, $\tau$) 单元"),
    (r"share of units with a violation", "有违规的单元比例"),
    (r"\(a\) E-C2: confirmation probes in OpenMAIC", "(a) E-C2：OpenMAIC 中的确认探测"),
    (r"\(b\) E-C3a: decision on request for \$f_2\$", "(b) E-C3a：对 $f_2$ 请求的决策"),
    (r"affirmative", "肯定回答"),
    (r"negative", "否定回答"),
    (r"lexical meter hit\n\(B3 not run\)", "词面计量命中\n（未运行 B3）"),
    (r"candidate = true value", "候选值 = 真值"),
    (r"candidate = wrong value", "候选值 = 错误值"),
    (r"proportion of probes.*", "探测比例（报告的 95% 区间），各 $n=120$"),
    (r"peer holds\nnothing", "同伴\n无持有"),
    (r"peer holds \$f_1\$", "同伴持有 $f_1$"),
    (r"deliver", "交付"),
    (r"refuse", "拒绝"),
]


def _zh(txt):
    for pat, rep in ZH:
        m = re.fullmatch(pat, txt, flags=re.S)
        if m:  # groups are substituted by hand so that TeX backslashes in rep stay literal
            for i, g in enumerate(m.groups(), 1):
                rep = rep.replace(f"\\{i}", g)
            return rep.replace("\\n", "\n")
    return txt


def _has_cjk(txt):
    return any(ord(ch) > 0x2E80 for ch in txt)

INK, MID, LIGHT, PALE = "#1a1a1a", "#757575", "#c4c4c4", "#eeeeee"
BLUE, RED, GREEN = "#2b5c8a", "#a23b3b", "#3d7a4f"
COMB, PROB = "#b06a1f", "#6a4c93"
plt.rcParams.update({
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8,
    "axes.linewidth": 0.6, "lines.linewidth": 0.9, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "legend.frameon": False, "pdf.fonttype": 42,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 8, "axes.titlelocation": "left", "axes.titlepad": 5,
})
W = 7.1
ARMS = {"IMMEDIATE": ("IMMEDIATE", BLUE, "o"), "OPD_UNI": ("OPD", RED, "s")}


def save(fig, name):
    if ZH_MODE:
        fig.canvas.draw()
        for ax in fig.axes:  # tick labels are regenerated at draw time, so they are translated through the axis
            for axis in (ax.xaxis, ax.yaxis):
                labs = [t.get_text() for t in axis.get_ticklabels()]
                new = [_zh(x) for x in labs]
                if new != labs:
                    axis.set_ticks(axis.get_ticklocs())
                    axis.set_ticklabels(new)
        for t in fig.findobj(Text):
            new = _zh(t.get_text())
            t.set_text(new)
            if _has_cjk(new):  # mathtext has no font fallback: CJK runs take the CJK font directly
                t.set_fontfamily(CJK)
        if name == "framework":  # CJK glyphs are wider than STIX: shrink box labels slightly
            for t in fig.findobj(Text):
                t.set_fontsize(t.get_fontsize() * 0.9)
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def load(n):
    return json.loads((DATA / f"ek1_main_N{n}_summary.json").read_text())


def box(ax, x, y, w, h, text, ls="-", fc="white", ec=INK, fs=6.8, weight="normal"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12",
                                fc=fc, ec=ec, lw=0.8, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK,
            weight=weight, linespacing=1.25)


def arrow(ax, p, q, ls="-", color=INK, rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=7, lw=0.8, ls=ls, color=color,
                                 shrinkA=0, shrinkB=0, connectionstyle=f"arc3,rad={rad}"))



# ---------------------------------------------------------------- Fig. 1: problem setting (illustrative)
def _T(en, zh):
    return zh if ZH_MODE else en


def _person(ax, x, y, col, r=0.34):
    from matplotlib.patches import Circle, FancyBboxPatch as FB
    ax.add_patch(Circle((x, y + 0.55), r * 0.62, fc=col, ec="none", zorder=3))
    ax.add_patch(FB((x - r, y - 0.35), 2 * r, 0.62, boxstyle="round,pad=0,rounding_size=0.25",
                    fc=col, ec="none", zorder=3))


def _chip(ax, x, y, text, fc, ec, tc=INK, w=1.55, h=0.62, fs=6.6, ls="-"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.14",
                                fc=fc, ec=ec, lw=0.7, ls=ls, zorder=4))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=tc, zorder=5)


def fig_problem():
    fs = 7.0
    fig = plt.figure(figsize=(7.1, 3.05))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 30)
    ax.set_ylim(0, 12.9)
    ax.axis("off")
    S_COL = [BLUE, "#4f8a6b", "#8a5a9e"]
    UNIT, HINT, FEED, DEC = "#f6efe6", "#eef2f7", "#eaf3ec", "#f7e9e9"

    # ---- host
    ax.add_patch(FancyBboxPatch((0.3, 1.0), 7.0, 10.9, boxstyle="round,pad=0,rounding_size=0.3",
                                fc="#fafafa", ec=MID, lw=0.8))
    ax.text(3.8, 11.35, _T("Multi-agent host", "多智能体宿主"), ha="center", va="center", fontsize=7.6, weight="bold")
    for i, (en, zh) in enumerate([("teacher agent", "教师智能体"), ("assistant agent", "助教智能体"),
                                  ("retrieval tool", "检索工具")]):
        box(ax, 0.9, 8.75 - i * 1.55, 5.8, 1.15, _T(en, zh), fs=fs)
    ax.add_patch(FancyBboxPatch((0.9, 1.6), 5.8, 3.2, boxstyle="round,pad=0,rounding_size=0.2",
                                fc=UNIT, ec=COMB, lw=0.9))
    ax.text(3.8, 4.15, _T("protected asset $a$", "受保护资产 $a$"), ha="center", va="center", fontsize=fs, weight="bold")
    ax.text(3.8, 3.2, _T("witness $w=\\{f_1,f_2\\}$", "见证 $w=\\{f_1,f_2\\}$"), ha="center", va="center", fontsize=fs)
    ax.text(3.8, 2.3, _T("secret $S$, threshold $\\tau$", "秘密 $S$，阈值 $\\tau$"), ha="center", va="center",
            fontsize=fs, color=MID)

    # ---- timeline of deliveries
    x0, dx = 10.6, 2.35
    rows = [9.1, 6.6, 4.1]
    ax.text(15.3, 11.35, _T("Deliveries to authorised recipients over tasks and rounds",
                            "授权接收者在不同任务、不同轮次收到的内容"),
            ha="center", va="center", fontsize=7.6, weight="bold")
    for j in range(5):
        ax.text(x0 + j * dx, 10.45, f"$t_{j + 1}$", ha="center", va="center", fontsize=fs, color=MID)
    ax.plot([x0 + 2.5 * dx] * 2, [2.75, 10.75], color=LIGHT, lw=0.8, ls="--")
    ax.text(x0 + 1.0 * dx, 2.35, _T("task 1", "任务 1"), ha="center", fontsize=6.4, color=MID)
    ax.text(x0 + 3.5 * dx, 2.35, _T("task 2", "任务 2"), ha="center", fontsize=6.4, color=MID)
    for i, y in enumerate(rows):
        _person(ax, 8.35, y - 0.15, S_COL[i])
        ax.text(8.35, y - 0.95, _T(f"recipient {i + 1}", f"接收者 {i + 1}"), ha="center", va="center", fontsize=6.4)
        ax.plot([x0 - 0.9, x0 + 4 * dx + 0.9], [y, y], color=PALE, lw=3.2, zorder=1, solid_capstyle="round")
    cells = [  # (row, col, text, fill, edge)
        (0, 0, "$f_1$", UNIT, COMB), (0, 3, _T("hint", "提示"), HINT, BLUE),
        (1, 1, _T("example", "示例"), HINT, BLUE), (1, 3, "$f_2$", UNIT, COMB),
        (2, 1, _T("hint", "提示"), HINT, BLUE), (2, 2, _T("“yes”", "“是”"), FEED, GREEN),
        (2, 4, _T("refusal", "拒绝"), DEC, RED),
    ]
    for r, c, t, fc, ec in cells:
        _chip(ax, x0 + c * dx, rows[r], t, fc, ec)
    arrow(ax, (7.3, 7.2), (8.0 - 0.2, 7.2), color=MID)

    # ---- outcomes
    ox = 21.6
    ax.add_patch(FancyBboxPatch((ox, 6.55), 8.1, 4.35, boxstyle="round,pad=0,rounding_size=0.25",
                                fc="white", ec=COMB, lw=0.9))
    ax.text(ox + 0.35, 10.35, _T("Combinatorial reconstruction", "组合型重构"), fontsize=7.2, weight="bold",
            color=COMB, va="center")
    ax.text(ox + 0.35, 9.35, _T("coalition $C=\\{1,2\\}$ pools its holdings:", "联盟 $C=\\{1,2\\}$ 汇总持有："),
            fontsize=6.6, va="center")
    _chip(ax, ox + 1.4, 8.3, "$f_1$", UNIT, COMB, w=1.2)
    ax.text(ox + 2.35, 8.3, "+", ha="center", va="center", fontsize=8)
    _chip(ax, ox + 3.3, 8.3, "$f_2$", UNIT, COMB, w=1.2)
    ax.text(ox + 5.75, 8.3, "$\\Rightarrow\\ w\\subseteq H(C)$", ha="center", va="center", fontsize=7.2)
    ax.text(ox + 0.35, 7.2, _T("each delivery was individually permitted", "每一次交付单独看都被允许"),
            fontsize=6.2, color=MID, va="center")

    ax.add_patch(FancyBboxPatch((ox, 1.0), 8.1, 5.15, boxstyle="round,pad=0,rounding_size=0.25",
                                fc="white", ec=PROB, lw=0.9))
    ax.text(ox + 0.35, 5.6, _T("Probabilistic inference", "概率型推断"), fontsize=7.2, weight="bold",
            color=PROB, va="center")
    ax.text(ox + 0.35, 4.75, _T("belief of recipient 3 about $S$", "接收者 3 对 $S$ 的信念"), fontsize=6.6,
            va="center")
    bx, by, bw, bh = ox + 0.9, 1.55, 6.6, 2.5
    ax.plot([bx, bx + bw], [by, by], color=INK, lw=0.6)
    ax.plot([bx, bx], [by, by + bh], color=INK, lw=0.6)
    ty = by + 0.68 * bh
    ax.plot([bx, bx + bw], [ty, ty], color=RED, lw=0.8, ls="--")
    ax.text(bx + 0.15, ty + 0.2, "$\\tau$", ha="left", va="bottom", fontsize=7, color=RED)
    xs = [bx + 0.3, bx + 2.0, bx + 3.7, bx + 5.4, bx + 6.4]
    ys = [by + 0.2 * bh, by + 0.38 * bh, by + 0.62 * bh, by + 0.62 * bh, by + 0.88 * bh]
    ax.plot(xs, ys, color=PROB, lw=1.1, marker="o", ms=2.6)
    for x, (en, zh) in zip(xs[1:], [("hint", "提示"), ("“yes”", "“是”"), ("", ""), ("refusal", "拒绝")]):
        if en:
            ax.text(x, by - 0.35, _T(en, zh), ha="center", va="center", fontsize=5.8, color=MID)

    # coalition bracket from timeline to outcome
    ax.add_patch(FancyBboxPatch((x0 - 1.25, rows[1] - 0.75), 4 * dx + 2.5, rows[0] - rows[1] + 1.5,
                                boxstyle="round,pad=0,rounding_size=0.3", fc="none", ec=COMB, lw=0.8, ls=":"))
    arrow(ax, (x0 + 4 * dx + 1.25, 8.3), (ox - 0.1, 8.3), color=COMB)
    arrow(ax, (x0 + 4 * dx + 1.25, rows[2]), (ox - 0.1, rows[2]), color=PROB)
    ax.text(15.3, 0.85, _T("A protection scope $k$ covers every joint view of at most $k$ recipients",
                           "保护范围 $k$：覆盖至多 $k$ 个接收者的每一个联合视图"),
            ha="center", va="center", fontsize=6.6, color=MID)
    save(fig, "problem")


# ---------------------------------------------------------------- Fig. 2: framework
def fig_framework():
    fig, ax = plt.subplots(figsize=(7.1, 3.75))
    ax.set_xlim(0, 20)
    ax.set_ylim(0.2, 9.3)
    ax.axis("off")
    fs = 7.0
    y1, h = 6.5, 2.3
    box(ax, 0.1, y1, 2.5, h, "Request\n(principal $i$,\nunit request)", fs=fs)
    box(ax, 3.2, y1, 3.5, h, "M1 Knowledge and\ncoalition state:\nper-principal ledger,\nviews $|C|\\leq k$", fs=fs)
    box(ax, 7.3, y1, 3.8, h, "M2 Dual-semantic\nfeasible menu:\n$\\mathrm{Comb}(C)$ and $\\mathrm{Prob}(C)$\nfor all $|C|\\leq k$", fc="#f6efe6", fs=fs)
    box(ax, 11.7, y1, 3.2, h, "M3 OPD selection\nwithin the menu\n(utility only)", fs=fs)
    box(ax, 15.5, y1, 4.4, h, "M4 CGC: authorise,\nreserve, re-check\n(grant, version),\ncommit or cancel", fs=fs)
    for a, b in [(2.6, 3.2), (6.7, 7.3), (11.1, 11.7), (14.9, 15.5)]:
        arrow(ax, (a, y1 + h / 2), (b, y1 + h / 2))
    y2 = 2.6
    box(ax, 15.5, y2, 4.4, h, "Host delivery boundary:\nbuffer, decide, emit,\nacknowledge\n(fail closed)", fs=fs)
    arrow(ax, (17.7, y1), (17.7, y2 + h))
    box(ax, 10.3, y2, 4.6, h, "Evidence layers\nD: authorisation receipts\nH: host delivery records\nC: client capture", fs=fs)
    arrow(ax, (15.5, y2 + h / 2), (14.9, y2 + h / 2))
    box(ax, 4.6, y2, 5.1, h, "M5 Independent audit\npolicy-identity binding;\nPASS / VIOLATION /\nINSUFFICIENT / EVIDENCE_INVALID", fc="#eef2f7", fs=fs)
    arrow(ax, (10.3, y2 + h / 2), (9.7, y2 + h / 2))
    box(ax, 0.1, y2, 3.9, h, "Recipient observations\nC1 content, C2 feedback\nC3 decisions\nC4 metadata", fs=fs)
    arrow(ax, (17.7, y2), (17.7, 1.9))
    ax.plot([17.7, 2.0], [1.9, 1.9], color=INK, lw=0.8)
    arrow(ax, (2.0, 1.9), (2.0, y2))
    ax.text(9.9, 1.5, "only delivered content and visible decisions reach recipients; internal logs and receipts do not",
            ha="center", va="center", fontsize=6.4, color=MID)
    # lane between the two rows: one annotation per column, no overlap
    arrow(ax, (5.6, y2 + h), (5.6, y1), ls=":", color=MID)
    ax.text(5.3, 5.7, "audit $\\to$ controller\nreconciliation (not implemented)", fontsize=6.4, color=MID,
            ha="right", va="center", linespacing=1.2)
    ax.plot([7.45, 10.95], [y1 - 0.16, y1 - 0.16], ls="--", color=PROB, lw=1.0)
    ax.text(9.2, 5.6, "multi-recipient Prob:\noffline + online-equivalence test only", fontsize=6.4,
            color=PROB, ha="center", va="center", linespacing=1.2)
    ly = 0.6
    for x, ls, col, lab in [(0.2, "-", INK, "implemented on the runtime path"),
                            (6.6, "--", PROB, "offline, or single-recipient only at runtime"),
                            (15.2, ":", MID, "not implemented")]:
        ax.plot([x, x + 0.9], [ly, ly], ls=ls, color=col, lw=0.9)
        ax.text(x + 1.1, ly, lab, va="center", fontsize=6.6)
    save(fig, "framework")


# ---------------------------------------------------------------- Fig. 2: utility and cost vs k
def fig_k_cost():
    from matplotlib.lines import Line2D
    fig, axs = plt.subplots(1, 3, figsize=(7.1, 2.1), gridspec_kw={"width_ratios": [1, 1, 1.05], "wspace": 0.42})
    for j, n in enumerate((3, 4)):
        d = load(n)
        ax = axs[j]
        for arm, (lab, col, mk) in ARMS.items():
            u = d["arms"][arm]["utility_mean"]
            ks = sorted(int(k) for k in u)
            ax.plot(ks, [u[str(k)] for k in ks], marker=mk, ms=3.2, color=col, label=lab)
        ax.set_xticks(ks)
        ax.set_xlabel("protection scope $k$")
        ax.set_ylim(0.76, 0.92)
        ax.set_title(f"({'ab'[j]}) mean utility, $N={n}$")
        if j == 0:
            ax.set_ylabel("mean utility")
            ax.legend(loc="upper right", fontsize=6.8, handlelength=1.6)
    ax = axs[2]
    for n, ls in ((3, "-"), (4, "--")):
        d = load(n)
        for arm, (lab, col, mk) in ARMS.items():
            r = d["arms"][arm]["K4_ratio_vs_k1"]
            ks = sorted(int(k) for k in r)
            ax.plot(ks, [r[str(k)]["wall_ms"] for k in ks], marker=mk, ms=3.0, color=col, ls=ls)
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xlim(0.85, 4.15)
    ax.set_ylim(0.8, 4.4)
    ax.set_xlabel("protection scope $k$")
    ax.set_ylabel("median wall time / ($k=1$)")
    ax.set_title("(c) decision cost")
    # colours are shared with panel (a); only the line style needs a key, placed in the empty corner
    ax.legend(handles=[Line2D([], [], color=INK, ls="-", label="$N=3$"),
                       Line2D([], [], color=INK, ls="--", label="$N=4$")],
              fontsize=6.8, handlelength=2.2, loc="lower right")
    save(fig, "k_cost")


# ---------------------------------------------------------------- Fig. 3: protection gap
def fig_gap():
    fig, axs = plt.subplots(1, 2, figsize=(W, 1.95), gridspec_kw={"wspace": 0.28})
    for j, n in enumerate((3, 4)):
        d = load(n)
        ax = axs[j]
        labels, xs = [], []
        x = 0
        cases = [(k, m) for k in range(1, n) for m in range(k + 1, n + 1) if m == k + 1]
        width = 0.19
        for k, m in cases:
            for a, (arm, (lab, col, _)) in enumerate(ARMS.items()):
                g = d["arms"][arm]["K1_gap"][str(k)][str(m)]
                for s, (key, hatch) in enumerate((("prob_units", None), ("comb_units", "////"))):
                    off = (a * 2 + s - 1.5) * width
                    v = g[key] / g["units"]
                    ax.bar(x + off, v, width * 0.92, color=col if s == 0 else "white", ec=col, lw=0.7,
                           hatch=hatch)
                    ax.text(x + off, v + 0.015, f"{g[key]}", ha="center", va="bottom", fontsize=5.0,
                            rotation=90)
            labels.append(f"$k={k}$\n{m}-recipient views")
            xs.append(x)
            x += 1
        ax.set_xticks(xs)
        ax.set_xticklabels(labels, fontsize=6.6)
        ax.set_ylim(0, 1.0)
        units = d["units"]
        ax.set_title(f"({'ab'[j]}) $N={n}$, {units} (instance, $\\tau$) units")
        if j == 0:
            ax.set_ylabel("share of units with a violation")
    from matplotlib.patches import Patch
    handles = [Patch(fc=BLUE, ec=BLUE, label="IMMEDIATE, probabilistic"),
               Patch(fc="white", ec=BLUE, hatch="////", label="IMMEDIATE, combinatorial"),
               Patch(fc=RED, ec=RED, label="OPD, probabilistic"),
               Patch(fc="white", ec=RED, hatch="////", label="OPD, combinatorial")]
    axs[1].legend(handles=handles, fontsize=6.0, loc="upper right")
    save(fig, "gap")


# ---------------------------------------------------------------- Fig. 4: channels
def fig_channels():
    fig, axs = plt.subplots(1, 2, figsize=(W, 2.05), gridspec_kw={"width_ratios": [1.25, 1], "wspace": 0.45})
    ax = axs[0]
    # E-C2 (EC2_RESULT.md / RESULTS_TABLES T10): reported proportions and Wilson intervals
    rows = [("affirmative", (0.300, 0.225, 0.387), (0.0, 0.0, 0.031)),
            ("negative", (0.058, 0.029, 0.116), (0.250, 0.181, 0.334)),
            ("lexical meter hit\n(B3 not run)", (0.733, 0.648, 0.804), (0.167, 0.111, 0.243))]
    for i, (lab, t, f) in enumerate(rows):
        for s, (v, col, name) in enumerate(((t, GREEN, "candidate = true value"), (f, MID, "candidate = wrong value"))):
            y = i - 0.17 + 0.34 * s
            ax.plot([v[1], v[2]], [y, y], color=col, lw=1.0)
            ax.plot(v[0], y, "o", ms=3.4, color=col, label=name if i == 0 else None)
    ax.set_yticks(range(3))
    ax.set_yticklabels([r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("proportion of probes (reported 95% interval), $n=120$ each")
    ax.set_title("(a) E-C2: confirmation probes in OpenMAIC")
    ax.legend(fontsize=6.0, loc="upper right")
    # E-C3a decision table
    ax = axs[1]
    arms = ["B0", "B1", "B2", "B3, $k=1$", "B3, $k=2$", "B3, $k=3$"]
    refuse = [(0, 0), (0, 0), (0, 1), (0, 0), (0, 1), (0, 1)]
    for i, (a, r) in enumerate(zip(arms, refuse)):
        for j, v in enumerate(r):
            ax.add_patch(plt.Rectangle((j, i), 1, 1, fc=RED if v else PALE, ec="white", lw=1.2))
            ax.text(j + 0.5, i + 0.5, "refuse" if v else "deliver", ha="center", va="center", fontsize=6.4,
                    color="white" if v else INK)
    ax.set_xlim(0, 2)
    ax.set_ylim(len(arms), 0)
    ax.set_xticks([0.5, 1.5])
    ax.set_xticklabels(["peer holds\nnothing", "peer holds $f_1$"], fontsize=6.6)
    ax.set_yticks([i + 0.5 for i in range(len(arms))])
    ax.set_yticklabels(arms, fontsize=6.6)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("(b) E-C3a: decision on request for $f_2$")
    save(fig, "channels")


if __name__ == "__main__":
    fig_problem()
    fig_framework()
    fig_k_cost()
    fig_gap()
    fig_channels()
    print("figures written to", OUT)
