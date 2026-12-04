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
                bold = name in ("problem", "architecture", "decision") and t.get_weight() in ("bold", 700)
                t.set_fontfamily("FandolHei" if bold else CJK)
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




# ---------------------------------------------------------------- Fig. 1: three parallel security dimensions
ST = {"host": "-", "lib": (0, (4, 2)), "none": (0, (1, 1.6))}


def _comp(ax, x, y, w, h, title, lines, st="host", tcol=INK, fs=6.3, tfs=7.0, fc="white"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.5", fc=fc,
                                ec=INK if st != "none" else MID, lw=0.85, ls=ST[st], zorder=2))
    ax.text(x + 0.9, y + h - 1.5, title, ha="left", va="center", fontsize=tfs, weight="bold", color=tcol, zorder=3)
    for i, ln in enumerate(lines):
        ax.text(x + 0.9, y + h - 3.6 - 2.05 * i, ln, ha="left", va="center", fontsize=fs, color="#333333", zorder=3)


DIM = {"P": "#7d4a63", "K": "#2b5c8a", "G": "#2f6b5e", "X": "#8a8a8a"}
DIMFC = {"P": "#f7f2f5", "K": "#f1f5f9", "G": "#eff5f3"}


def _dimhead(ax, x, y, w, tag, name, method, col):
    ax.add_patch(plt.Rectangle((x, y), w, 0.55, fc=col, ec="none", zorder=2))
    ax.text(x + 1.0, y - 1.9, tag, fontsize=6.2, color=col, weight="bold", va="center", zorder=3)
    ax.text(x + 1.0, y - 4.4, name, fontsize=7.6, color=INK, weight="bold", va="center", zorder=3)
    ax.text(x + w - 1.0, y - 4.4, method, fontsize=7.6, color=col, weight="bold", va="center", ha="right", zorder=3)


def _icon_agent(ax, x, y, col=MID, s=1.0):
    ax.add_patch(plt.Circle((x, y + 0.9 * s), 0.62 * s, fc=col, ec="none", zorder=3))
    ax.add_patch(FancyBboxPatch((x - 1.0 * s, y - 0.75 * s), 2.0 * s, 1.2 * s,
                                boxstyle="round,pad=0,rounding_size=0.5", fc=col, ec="none", zorder=3))


def fig_architecture():
    fig = plt.figure(figsize=(7.1, 4.95))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(-4.6, 67.2)
    ax.axis("off")
    # ---------------- host environment
    ax.add_patch(FancyBboxPatch((0.3, 8.6), 99.4, 58.3, boxstyle="round,pad=0,rounding_size=1.2",
                                fc="#fafafa", ec=MID, lw=0.7, zorder=0))
    ax.text(1.6, 64.8, _T("Multi-agent host", "多智能体宿主"), fontsize=8.0, weight="bold", va="center")
    ax.text(16.6, 64.8, _T("(runtime environment; OpenMAIC classroom in our evaluation)",
                           "（整体运行环境；本文评估使用 OpenMAIC 课堂）"), fontsize=6.4, color=MID, va="center")
    chips = [(_T("teacher / TA agents", "教师与助教智能体"), True), (_T("retrieval & tools", "检索与工具"), False),
             (_T("shared memory", "共享记忆"), False), (_T("principal identities", "主体身份"), False)]
    x = 1.6
    for name, ag in chips:
        wd = 3.0 + 0.8 * len(name) if not ZH_MODE else 3.2 + 1.85 * len(name)
        ax.add_patch(FancyBboxPatch((x, 58.9), wd, 3.2, boxstyle="round,pad=0,rounding_size=0.6",
                                    fc="white", ec=LIGHT, lw=0.7, zorder=2))
        if ag:
            _icon_agent(ax, x + 1.5, 60.3, s=0.75)
        ax.text(x + (2.7 if ag else 1.0), 60.5, name, fontsize=6.2, va="center", zorder=3)
        x += wd + 1.3
    ax.text(98.6, 60.5, _T("requests & candidate outputs $\\downarrow$", "请求与候选输出 $\\downarrow$"),
            fontsize=6.2, color=MID, va="center", ha="right")
    ax.plot([1.6, 98.4], [57.4, 57.4], color=LIGHT, lw=0.6)
    # ---------------- three parallel dimensions
    top, bot = 55.6, 23.2
    cols = {"P": (1.6, 27.0), "K": (30.2, 36.2), "G": (68.0, 30.4)}
    for k_, (x0, w) in cols.items():
        if k_ != "G":
            ax.add_patch(plt.Rectangle((x0, bot), w, top - bot, fc=DIMFC[k_], ec="none", zorder=1))
    # CGC region is L-shaped: its column continues into the execution path under all dimensions
    gx, gw = cols["G"]
    ax.add_patch(plt.Polygon([(1.6, 10.2), (98.4, 10.2), (98.4, top), (gx, top), (gx, 21.4), (1.6, 21.4)],
                             closed=True, fc=DIMFC["G"], ec="none", zorder=1))
    _dimhead(ax, 1.6, top, 27.0, _T("DIMENSION 1", "维度一"), _T("Privacy", "隐私"), "MM-FOPD", DIM["P"])
    _dimhead(ax, 30.2, top, 36.2, _T("DIMENSION 2", "维度二"),
             _T("Copyright & knowledge protection", "版权与知识保护"), "C$^2$-RAG", DIM["K"])
    _dimhead(ax, gx, top, gw, _T("DIMENSION 3", "维度三"), _T("Auditing & governance", "审计与治理"), "CGC", DIM["G"])
    # --- Privacy
    ax.text(2.6, 47.6, _T("minimal necessary disclosure", "学生画像的最小必要披露"), fontsize=6.4, va="center", style="italic" if not ZH_MODE else "normal")
    if not ZH_MODE:
        ax.text(2.6, 45.6, "of student profiles", fontsize=6.4, va="center", style="italic")
    sens = [0.15, 0.85, 0.35, 0.95, 0.25, 0.55, 0.75]
    sel = [True, False, True, False, False, True, False]
    for i, (s_, on) in enumerate(zip(sens, sel)):
        yy = 41.4 - 1.68 * i
        ax.add_patch(plt.Rectangle((3.0, yy - 0.6), 9.0, 1.2, fc="white", ec=LIGHT, lw=0.5, zorder=2))
        ax.add_patch(plt.Rectangle((3.0, yy - 0.6), 9.0 * s_, 1.2, fc=DIM["P"], alpha=0.18 + 0.5 * s_, ec="none", zorder=2))
        if on:
            ax.add_patch(plt.Rectangle((13.6, yy - 0.6), 5.0, 1.2, fc=DIM["P"], alpha=0.85, ec="none", zorder=2))
    ax.add_patch(FancyArrowPatch((12.3, 36.4), (13.4, 36.4), arrowstyle="-|>", mutation_scale=6, lw=0.7, color=MID))
    ax.text(3.0, 43.3, _T("profile records", "画像记录"), fontsize=5.8, color=MID, va="center")
    ax.text(13.6, 43.3, _T("selected", "选中"), fontsize=5.8, color=MID, va="center")
    ax.text(19.4, 40.4, _T("shade =", "色深 ="), fontsize=5.8, color=MID, va="center")
    ax.text(19.4, 38.5, _T("sensitivity", "敏感度"), fontsize=5.8, color=MID, va="center")
    for i, ln in enumerate([_T("task-conditioned selection of the", "按任务需求选择完成任务"),
                            _T("profile units a task needs; the", "所必需的画像单元，"),
                            _T("agent receives a minimal profile view", "智能体只获得最小画像视图")]):
        ax.text(2.6, 28.9 - 1.95 * i, ln, fontsize=6.1, color="#333333", va="center")
    ax.add_patch(FancyBboxPatch((2.0, 23.8), 26.2, 25.8, boxstyle="round,pad=0,rounding_size=0.5",
                                fc="none", ec=MID, lw=0.8, ls=ST["none"], zorder=2))
    # --- Copyright & knowledge protection
    kx = 30.6
    _comp(ax, kx, 39.6, 35.4, 9.8, _T("Protected knowledge state", "受保护知识状态"),
          [_T("units $U$, witnesses $W\\subseteq 2^{U}$; secret $S$, prior $\\pi$", "单元 $U$，见证族 $W\\subseteq 2^{U}$；秘密 $S$，先验 $\\pi$"),
           _T("per-principal ledger $\\mathrm{Hold}(i)$, across sessions", "按主体持久的账本 $\\mathrm{Hold}(i)$，跨会话"),
           _T("joint views $C$, $|C|\\leq k$:  $\\mathrm{Hold}(C)=\\bigcup_{i\\in C}\\mathrm{Hold}(i)$", "联合视图 $C$，$|C|\\leq k$：$\\mathrm{Hold}(C)=\\bigcup_{i\\in C}\\mathrm{Hold}(i)$")],
          st="host", fs=6.0, tfs=6.8)
    _comp(ax, kx, 30.8, 17.3, 7.8, _T("Combinatorial (CAIC)", "组合型 (CAIC)"),
          ["$w\\not\\subseteq\\mathrm{Hold}(C)$", _T("reconstruction", "可重构性")], st="host", tcol=COMB, fs=6.0, tfs=6.6)
    _comp(ax, kx + 18.1, 30.8, 17.3, 7.8, _T("Probabilistic", "概率型"),
          ["$V_1(\\pi_C^{t})\\leq\\max(\\tau,\\cdot)$", _T("posterior inference", "后验推断")], st="lib", tcol=PROB, fs=6.0, tfs=6.6)
    _comp(ax, kx, 23.8, 35.4, 6.2, _T("Feasible menu $\\cap$  $\\to$  OPD", "可行菜单 $\\cap$  $\\to$  OPD"),
          [_T("$\\arg\\max\\,\\mathbb{E}u-\\lambda\\mathcal{C}$ within the menu; utility only", "菜单内 $\\arg\\max\\,\\mathbb{E}u-\\lambda\\mathcal{C}$；只影响效用")],
          st="lib", fs=6.0, tfs=6.6)
    ax.text(65.4, top - 1.9, _T("focus of this paper", "本文重点"), fontsize=5.8, color=DIM["K"], ha="right", va="center",
            weight="bold")
    # --- Auditing & governance column
    _comp(ax, gx + 0.6, 40.6, gw - 1.6, 8.8, _T("Authority & state consistency", "权限与状态一致性"),
          [_T("cross-agent authorisation,", "跨智能体授权，"),
           _T("policy identity bound to receipts,", "回执绑定策略身份，"),
           _T("recheck of ledger & policy version", "复核账本与策略版本")], st="lib", fs=6.0, tfs=6.8)
    _comp(ax, gx + 0.6, 23.8, gw - 1.6, 13.2, _T("Independent audit (offline)", "独立审计（离线）"),
          [_T("evidence + specification $\\to$", "证据 + 规格 $\\to$"),
           "PASS / VIOLATION /", "INSUFFICIENT /", "EVIDENCE_INVALID",
           _T("policy replay under a certified version", "按认证版本重放策略")], st="lib", fs=6.0, tfs=6.8)
    ax.text(gx + 0.6, 21.9, _T("coordinates every dimension via one execution path $\\downarrow$", "经同一执行路径协调各维度 $\\downarrow$"),
            fontsize=5.9, color=DIM["G"], va="center")
    # audit -> controller-state reconciliation (not implemented)
    ax.add_patch(FancyArrowPatch((gx + gw - 5.0, 37.0), (gx + gw - 5.0, 40.6), arrowstyle="-|>", mutation_scale=6,
                                 lw=0.7, color=MID, ls=ST["none"], zorder=4))
    ax.text(gx + gw - 5.8, 38.8, _T("audit $\\to$ state reconciliation: not implemented", "审计 $\\to$ 状态对账：未实现"),
            fontsize=5.6, color=MID, ha="right", va="center", zorder=4)
    # ---------------- shared execution path (CGC)
    ax.text(2.6, 19.9, _T("CGC execution path, shared by all dimensions", "CGC 执行路径（各维度共用）"),
            fontsize=6.6, weight="bold", color=DIM["G"], va="center")
    steps = [(2.6, 22.0, _T("reserve $\\to$ recheck $\\to$ commit", "预留 $\\to$ 复核 $\\to$ 提交"),
              _T("serialisable; abort on mismatch", "可串行化；不一致则取消"), "lib"),
             (27.4, 34.0, _T("Delivery boundary", "交付边界"),
              _T("buffer $\\cdot$ decide $\\cdot$ emit $\\cdot$ ack; fail-closed", "缓冲 $\\cdot$ 判定 $\\cdot$ 发出 $\\cdot$ 确认；失败即关闭"), "host"),
             (64.2, 33.6, _T("Delivery evidence", "交付证据"),
              _T("receipts D / H / C, two hash chains", "回执 D / H / C，两条哈希链"), "host")]
    for x0, w, t1, t2, st in steps:
        ax.add_patch(FancyBboxPatch((x0, 11.2), w, 6.4, boxstyle="round,pad=0,rounding_size=0.5", fc="white",
                                    ec=INK, lw=0.85, ls=ST[st], zorder=2))
        ax.text(x0 + 0.9, 15.9, t1, fontsize=6.6, weight="bold", va="center", zorder=3)
        ax.text(x0 + 0.9, 13.1, t2, fontsize=6.0, color="#333333", va="center", zorder=3)
    for xa, xb in ((24.6, 27.4), (61.4, 64.2)):
        ax.add_patch(FancyArrowPatch((xa, 14.4), (xb, 14.4), arrowstyle="-|>", mutation_scale=6, lw=0.8, color=INK, zorder=3))
    # hash-chain glyph
    for i in range(4):
        ax.add_patch(plt.Rectangle((89.6 + 2.0 * i, 15.2), 1.3, 1.3, fc=DIM["G"], ec="none", zorder=3))
        if i:
            ax.plot([89.6 + 2.0 * i - 0.7, 89.6 + 2.0 * i], [15.85, 15.85], color=DIM["G"], lw=0.7, zorder=3)
    # dimension -> execution path
    for xm, lab in ((24.0, _T("minimal profile view", "最小画像视图")), (48.3, _T("chosen action $a^{*}$", "选定动作 $a^{*}$"))):
        ax.add_patch(FancyArrowPatch((xm, 23.6), (xm, 17.8), arrowstyle="-|>", mutation_scale=6, lw=0.8,
                                     color=INK if xm > 30 else MID, ls="-" if xm > 30 else ST["none"], zorder=4))
        ax.text(xm + 0.8 if xm > 30 else xm - 0.8, 19.9 if xm > 30 else 22.4, lab, fontsize=5.8, color="#333333", va="center",
                ha="left" if xm > 30 else "right", zorder=4)
    # evidence -> audit
    ax.add_patch(FancyArrowPatch((86.0, 17.8), (86.0, 23.6), arrowstyle="-|>", mutation_scale=6, lw=0.8, color=INK, zorder=4))
    ax.text(86.8, 19.9, _T("evidence", "证据"), fontsize=5.8, color="#333333", va="center")
    # ---------------- recipients (outside the governance path)
    ax.add_patch(FancyArrowPatch((44.4, 11.0), (44.4, 6.6), arrowstyle="-|>", mutation_scale=6, lw=0.8, color=INK, zorder=4))
    ax.text(45.8, 8.0, _T("delivered content only", "只交付内容"), fontsize=5.8, color="#333333", va="center")
    for i in range(4):
        _icon_agent(ax, 30.0 + 4.0 * i, 3.6, col=INK, s=0.8)
    ax.text(47.6, 3.8, _T("authorised recipients $P_a$ (students)", "授权接收者 $P_a$（学生）"), fontsize=6.4, va="center")
    # ---------------- watermark extension (secondary)
    ax.add_patch(FancyBboxPatch((71.0, 1.0), 28.4, 6.0, boxstyle="round,pad=0,rounding_size=0.5", fc="white",
                                ec=LIGHT, lw=0.7, ls=ST["none"], zorder=2))
    ax.text(72.0, 5.1, _T("Extension: HSW-ST / RKW", "扩展：HSW-ST / RKW"), fontsize=6.2, color=DIM["X"], weight="bold", va="center")
    ax.text(72.0, 2.6, _T("output watermarking & provenance tracing", "输出水印与来源追踪"), fontsize=5.8, color=DIM["X"], va="center")
    ax.plot([80.0, 80.0], [7.0, 10.2], color=LIGHT, lw=0.7, ls=ST["none"])
    # ---------------- legend
    lx = [1.6, 30.0, 62.6]
    labs = [("host", _T("deployed in the real host (OpenMAIC)", "已部署于真实宿主 OpenMAIC")),
            ("lib", _T("runtime library / offline validation", "运行时库或离线验证")),
            ("none", _T("not evaluated in this paper / not implemented", "本文未评估或未实现"))]
    for (st, lab), x0 in zip(labs, lx):
        ax.plot([x0, x0 + 4.2], [-3.0, -3.0], color=INK if st != "none" else MID, lw=0.9, ls=ST[st])
        ax.text(x0 + 5.2, -3.0, lab, fontsize=6.2, va="center")
    save(fig, "architecture")


def fig_decision():
    fig = plt.figure(figsize=(7.1, 2.95))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 41.5)
    ax.axis("off")
    top = 39.6
    heads = [(0.5, _T("1 Request", "1 请求")), (15.6, _T("2 Affected views", "2 受影响视图")),
             (33.0, _T("3 Candidates", "3 候选项")), (46.6, _T("4 Dual-semantic check", "4 双语义判定")),
             (72.6, _T("5 Feasible menu", "5 可行菜单")), (85.0, _T("6 OPD selection", "6 OPD 选择"))]
    for x, t in heads:
        ax.text(x, top, t, fontsize=7.4, weight="bold", va="center")
    # 1 request
    _comp(ax, 0.5, 17.0, 13.0, 20.0, _T("recipient $r_i$", "接收者 $r_i$"),
          [_T("asks for unit $u$", "请求单元 $u$"), _T("of asset $a$", "（资产 $a$）"),
           _T("turn $t$, any session", "第 $t$ 轮请求"),
           _T("state $x$:", "状态 $x$："), "$\\mathrm{Hold}(\\cdot)$, $\\pi_C^{t}$"], fs=6.2)
    arrow(ax, (13.5, 27.0), (15.6, 27.0))
    # 2 views
    _comp(ax, 15.6, 17.0, 15.4, 20.0, "$\\mathcal{V}_k(i)$",
          ["$=\\{C\\ni i:\\ |C|\\leq k\\}$", "",
           _T("e.g. $N=3$, $k=2$:", "例：$N=3$，$k=2$："),
           "$\\{i\\},\\ \\{i,j\\},\\ \\{i,l\\}$", _T("others unchanged", "其余视图不受影响")], fs=6.2)
    arrow(ax, (31.0, 27.0), (33.0, 27.0))
    # 3 candidates
    rows = {"R": 33.4, "D": 28.6, "X": 23.8, "M": 19.0}
    names = {"R": _T("release", "放行"), "D": _T("downgrade", "降级"), "X": _T("refuse", "拒绝"),
             "M": _T("LP mech.", "LP 机制")}
    for k_, y in rows.items():
        ax.add_patch(FancyBboxPatch((33.0, y - 1.7), 11.0, 3.4, boxstyle="round,pad=0,rounding_size=0.4",
                                    fc="white", ec=INK, lw=0.8))
        ax.text(34.0, y, f"{k_}", fontsize=7.2, weight="bold", va="center")
        ax.text(36.4, y, names[k_], fontsize=6.4, va="center")
    # 4 matrix
    cx = {"c": 53.0, "p": 64.0}
    ax.text(cx["c"], 36.3, _T("Comb (CAIC)", "组合 (CAIC)"), ha="center", fontsize=6.8, color=COMB, weight="bold")
    ax.text(cx["p"], 36.3, _T("Prob ($\\tau$)", "概率 ($\\tau$)"), ha="center", fontsize=6.8, color=PROB, weight="bold")
    marks = {"R": ("x", "x"), "D": ("v", "x"), "X": ("v", "v"), "M": ("v", "v")}
    for k_, y in rows.items():
        arrow(ax, (44.0, y), (47.2, y), color=LIGHT)
        ax.plot([47.4, 69.6], [y, y], color=PALE, lw=0.8, zorder=0)
        for col, m in zip(("c", "p"), marks[k_]):
            ok = m == "v"
            ax.add_patch(plt.Circle((cx[col], y), 1.25, fc=(GREEN if ok else RED), ec="none", zorder=3))
            ax.text(cx[col], y - 0.05, "\u2713" if ok else "\u2717", ha="center", va="center", fontsize=7,
                    color="white", zorder=4, family="DejaVu Sans")
    ax.text(47.4, 14.4, "$\\forall C\\in\\mathcal{V}_k(i):\\ w\\not\\subseteq\\mathrm{Hold}(C)$", fontsize=6.3, color=COMB)
    ax.text(47.4, 11.6, "$V_1(\\pi_C^{t})\\leq\\max(\\tau,V_1(\\pi_C^{t-1}))$", fontsize=6.3, color=PROB)
    ax.text(47.4, 8.8, _T("on every successor branch; reported separately", "在每个后继分支上判定，分别报告"),
            fontsize=6.0, color=MID)
    # 5 feasible
    ax.add_patch(FancyBboxPatch((71.6, 17.0), 12.4, 20.0, boxstyle="round,pad=0,rounding_size=0.5", fc="white",
                                ec=INK, lw=0.85))
    for k_ in ("X", "M"):
        y = rows[k_]
        arrow(ax, (69.8, y), (73.6, y), color=GREEN)
        ax.add_patch(FancyBboxPatch((74.0, y - 1.7), 7.6, 3.4, boxstyle="round,pad=0,rounding_size=0.4",
                                    fc="#eaf3ec", ec=GREEN, lw=0.8, zorder=3))
        ax.text(77.8, y, f"{k_}", ha="center", va="center", fontsize=7.2, weight="bold", zorder=4)
    ax.text(77.8, 35.2, _T("dropped:", "剔除："), ha="center", va="center", fontsize=6.2, color=RED)
    ax.text(77.8, 32.6, "R: $w\\subseteq\\mathrm{Hold}(\\{i,j\\})$", ha="center", va="center", fontsize=5.8, color=RED)
    ax.text(77.8, 29.6, "D: $V_1(\\pi_{\\{i\\}})>\\tau$", ha="center", va="center", fontsize=5.8, color=RED)
    ax.text(72.6, 14.4, _T("safety fixed here", "安全性在此确定"), fontsize=6.3, color=INK, weight="bold")
    ax.text(72.6, 11.6, _T("empty menu:", "菜单为空时："), fontsize=6.0, color=MID)
    ax.text(72.6, 9.4, _T("fallback refusal", "兜底拒绝"), fontsize=6.0, color=MID)
    arrow(ax, (83.0, 27.0), (85.0, 27.0))
    # 6 OPD
    _comp(ax, 85.0, 17.0, 14.6, 20.0, _T("choose M", "选择 M"),
          ["$\\arg\\max\\ \\mathbb{E}u-\\lambda\\mathcal{C}$",
           _T("weighs immediate", "权衡即时效用"),
           _T("utility against future", "与未来服务"),
           _T("service capacity", "能力的消耗"),
           _T("utility only", "只影响效用")], fs=6.1, st="lib")
    ax.text(85.0, 14.4, _T("$\\to$ CGC transaction", "$\\to$ CGC 事务"), fontsize=6.4, color=INK)
    ax.text(85.0, 11.6, _T("reserve, recheck,", "预留、复核、"), fontsize=6.0, color=MID)
    ax.text(85.0, 9.4, _T("commit", "提交"), fontsize=6.0, color=MID)
    # bottom note
    ax.plot([0.5, 99.6], [5.8, 5.8], color=LIGHT, lw=0.6)
    ax.text(0.5, 3.2, _T("Illustrative instance. In the real host only the combinatorial check is deployed (release or refuse); the probabilistic check and OPD run in the",
                         "示意实例。真实宿主中仅部署组合判定（放行或拒绝）；概率判定与 OPD 以运行时库实现（单接收者视图），多接收者概率约束仅有离线实现。"),
            fontsize=5.9, color=MID, va="center")
    if not ZH_MODE:
        ax.text(0.5, 1.0, "runtime library for single-recipient views, and the multi-recipient probabilistic constraint is implemented offline only.",
                fontsize=5.9, color=MID, va="center")
    save(fig, "decision")


# ---------------------------------------------------------------- Fig. 1: problem setting (illustrative)
def _T(en, zh):
    return zh if ZH_MODE else en


C_CONTENT, C_FEED, C_DEC = "#2b5c8a", "#3d7a4f", "#a23b3b"


def _recipient(ax, x, y, s=1.25):
    from matplotlib.patches import Circle, Wedge
    ax.add_patch(Circle((x, y + 0.62 * s), 0.30 * s, fc="#4a4a4a", ec="none", zorder=3))
    ax.add_patch(Wedge((x, y - 0.18 * s), 0.55 * s, 0, 180, fc="#4a4a4a", ec="none", zorder=3))


def _tag(ax, x, y, text, col, w=4.6, h=1.55, fs=7.2, filled=False):
    """A delivery block: thin coloured outline, coloured text, optional solid fill."""
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.35",
                                fc=col if filled else "white", ec=col, lw=0.9, zorder=4))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color="white" if filled else col, zorder=5)


def _head(ax, x, y, text, w):
    ax.text(x, y, text, ha="left", va="baseline", fontsize=8.4, weight="bold", color=INK)
    ax.plot([x, x + w], [y - 0.9, y - 0.9], color=INK, lw=0.6)


def fig_problem():
    fig = plt.figure(figsize=(7.1, 2.75))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 71)
    ax.set_ylim(0, 27.5)
    ax.axis("off")
    top = 25.6

    # ------------------------------------------------ (a) setting
    _head(ax, 0.4, top, _T("(a) Setting", "(a) 场景"), 14.6)
    ax.text(0.4, 21.9, _T("multi-agent host", "多智能体宿主"), fontsize=7.4, color=MID)
    nodes = [(3.2, 18.6), (7.7, 18.6), (12.2, 18.6)]
    for (x1, y1), (x2, y2) in zip(nodes, nodes[1:]):
        ax.plot([x1, x2], [y1, y2], color=LIGHT, lw=0.9, zorder=1)
    for (x, y), (en, zh) in zip(nodes, [("tutor", "教师"), ("assistant", "助教"), ("retriever", "检索")]):
        ax.add_patch(plt.Circle((x, y), 1.05, fc="white", ec=INK, lw=0.9, zorder=2))
        ax.text(x, y - 2.3, _T(en, zh), ha="center", va="center", fontsize=6.8, color=INK)
    ax.text(0.4, 13.6, _T("protected asset $a$", "受保护资产 $a$"), fontsize=7.4, color=MID)
    for i, u in enumerate(["$u_1$", "$u_2$", "$u_3$"]):
        x = 3.2 + 4.5 * i
        ax.add_patch(FancyBboxPatch((x - 1.5, 9.6), 3.0, 2.4, boxstyle="round,pad=0,rounding_size=0.3",
                                    fc="white", ec=INK, lw=0.8))
        ax.text(x, 10.8, u, ha="center", va="center", fontsize=8)
    ax.plot([1.7, 9.2], [8.8, 8.8], color=COMB, lw=1.6, solid_capstyle="butt")
    ax.text(5.45, 7.4, _T("witness $w=\\{u_1,u_2\\}$", "见证 $w=\\{u_1,u_2\\}$"), ha="center", va="center",
            fontsize=7.2, color=COMB)
    ax.text(0.4, 4.2, _T("secret $S$, threshold $\\tau$", "秘密 $S$，阈值 $\\tau$"), fontsize=7.2, color=PROB)
    ax.text(0.4, 1.9, _T("recipients $r_1,r_2,r_3$", "接收者 $r_1,r_2,r_3$"), fontsize=7.2, color=INK)

    # ------------------------------------------------ (b) deliveries
    bx0 = 18.0
    _head(ax, bx0, top, _T("(b) Locally permitted deliveries", "(b) 各自合规的交付"), 28.6)
    rows = {1: 18.4, 2: 13.0, 3: 7.6}
    cols = [bx0 + 7.0 + 5.15 * j for j in range(3)] + [bx0 + 7.0 + 5.15 * 3 + 1.2 + 5.15 * j for j in range(2)]
    ax.text((cols[0] + cols[2]) / 2, 22.3, _T("task 1", "任务 1"), ha="center", fontsize=7.4, color=INK)
    ax.text((cols[3] + cols[4]) / 2, 22.3, _T("task 2", "任务 2"), ha="center", fontsize=7.4, color=INK)
    for j, x in enumerate(cols):
        ax.text(x, 20.7, _T(f"round {[1, 2, 3, 1, 2][j]}", f"轮次 {[1, 2, 3, 1, 2][j]}"), ha="center",
                fontsize=6.2, color=MID)
    sep = (cols[2] + cols[3]) / 2
    ax.plot([sep, sep], [5.4, 23.0], color=LIGHT, lw=0.7, ls=(0, (2, 2)))
    for r, y in rows.items():
        _recipient(ax, bx0 + 1.4, y - 0.25)
        ax.text(bx0 + 3.0, y, f"$r_{r}$", ha="left", va="center", fontsize=8.2)
        ax.plot([cols[0] - 2.6, cols[-1] + 2.6], [y, y], color=PALE, lw=0.8, zorder=1)
    D = [(1, 1, "$u_1$", C_CONTENT, True), (1, 4, _T("hint", "提示"), C_CONTENT, False),
         (2, 0, _T("example", "示例"), C_CONTENT, False), (2, 3, "$u_2$", C_CONTENT, True),
         (3, 2, _T("hint", "提示"), C_CONTENT, False), (3, 3, _T("confirm", "确认"), C_FEED, False),
         (3, 4, _T("refusal", "拒绝"), C_DEC, False)]
    for r, c, t, col, filled in D:
        _tag(ax, cols[c], rows[r], t, col, w=4.5, filled=filled)
    # legend
    ly = 3.1
    for i, (en, zh, col) in enumerate([("content", "内容", C_CONTENT), ("feedback", "反馈", C_FEED),
                                       ("decision", "决策", C_DEC)]):
        x = bx0 + 3.0 + 7.6 * i
        ax.add_patch(FancyBboxPatch((x, ly - 0.45), 1.5, 0.9, boxstyle="round,pad=0,rounding_size=0.2",
                                    fc="white", ec=col, lw=0.9))
        ax.text(x + 2.1, ly, _T(en, zh), va="center", fontsize=6.8, color=col)
    ax.text(bx0 + 3.0, 0.9, _T("each delivery answers its recipient's own request and passes a per-delivery check",
                               "每次交付回应接收者本人的请求，并单独通过检查"), fontsize=6.4, color=MID)
    # joint-view brackets
    xb = cols[-1] + 3.4
    ax.plot([xb, xb + 0.6, xb + 0.6, xb], [rows[1] + 1.2, rows[1] + 1.2, rows[2] - 1.2, rows[2] - 1.2],
            color=COMB, lw=1.1)
    ax.plot([xb, xb + 0.6, xb + 0.6, xb], [rows[3] + 1.2, rows[3] + 1.2, rows[3] - 1.2, rows[3] - 1.2],
            color=PROB, lw=1.1)

    # ------------------------------------------------ (c) risks
    cx0 = 52.6
    _head(ax, cx0, top, _T("(c) Risks from joint observation", "(c) 联合观察导致的风险"), 18.2)
    arrow(ax, (xb + 0.8, (rows[1] + rows[2]) / 2), (cx0 - 0.4, (rows[1] + rows[2]) / 2), color=COMB)
    arrow(ax, (xb + 0.8, rows[3]), (cx0 - 0.4, 7.6), color=PROB)
    # combinatorial
    ax.plot([cx0, cx0], [13.6, 22.0], color=COMB, lw=2.2, solid_capstyle="butt")
    ax.text(cx0 + 1.0, 21.0, _T("Combinatorial reconstruction", "组合型重构"), fontsize=8, weight="bold",
            color=COMB, va="center")
    ax.text(cx0 + 1.0, 18.9, _T("coalition $\\{r_1,r_2\\}$ pools its view", "联盟 $\\{r_1,r_2\\}$ 汇总视图"),
            fontsize=7.0, va="center")
    _tag(ax, cx0 + 3.4, 16.2, "$u_1$", C_CONTENT, w=3.0, filled=True)
    ax.text(cx0 + 5.6, 16.2, "+", ha="center", va="center", fontsize=9)
    _tag(ax, cx0 + 7.8, 16.2, "$u_2$", C_CONTENT, w=3.0, filled=True)
    ax.text(cx0 + 10.0, 16.2, "$\\supseteq w$", ha="left", va="center", fontsize=9.5, color=COMB)
    ax.text(cx0 + 1.0, 14.1, _T("asset rebuilt from permitted parts", "由合规的局部内容还原资产"),
            fontsize=6.6, color=MID, va="center")
    # probabilistic
    ax.plot([cx0, cx0], [1.2, 11.6], color=PROB, lw=2.2, solid_capstyle="butt")
    ax.text(cx0 + 1.0, 10.6, _T("Probabilistic inference", "概率型推断"), fontsize=8, weight="bold",
            color=PROB, va="center")
    ax.text(cx0 + 1.0, 8.6, _T("belief of $r_3$ in $S$, no unit delivered", "$r_3$ 对 $S$ 的信念，未获得任何单元"),
            fontsize=7.0, va="center")
    gx, gy, gw, gh = cx0 + 1.6, 1.8, 15.6, 5.2
    ax.plot([gx, gx + gw], [gy, gy], color=INK, lw=0.6)
    ax.plot([gx, gx], [gy, gy + gh], color=INK, lw=0.6)
    ty = gy + 0.62 * gh
    ax.plot([gx, gx + gw], [ty, ty], color=RED, lw=0.8, ls=(0, (3, 2)))
    ax.text(gx - 0.4, ty, "$\\tau$", ha="right", va="center", fontsize=8, color=RED)
    xs = [gx + 0.6, gx + 4.6, gx + 9.2, gx + 13.6]
    ys = [gy + 0.15 * gh, gy + 0.36 * gh, gy + 0.55 * gh, gy + 0.93 * gh]
    ax.plot(xs, ys, color=PROB, lw=1.4, zorder=3)
    for x, y in zip(xs, ys):
        ax.add_patch(plt.Circle((x, y), 0.35, fc=PROB, ec="none", zorder=4))
    ax.add_patch(plt.Circle((xs[-1], ys[-1]), 0.75, fc="none", ec=RED, lw=0.9, zorder=4))
    for x, (en, zh) in zip(xs[1:], [("hint", "提示"), ("confirm", "确认"), ("refusal", "拒绝")]):
        ax.text(x, gy - 0.75, _T(en, zh), ha="center", va="center", fontsize=6.2, color=MID)

    # ------------------------------------------------ scope k
    ax.text(35.5, -1.4, _T("Bounded coalition scope $k$: protect every joint view of up to $k$ recipients.",
                          "有界联盟范围 $k$：保护至多 $k$ 个接收者的每一个联合视图。"),
            fontsize=7.4, color=INK, ha="center", va="center")
    arrow(ax, (15.2, 13.0), (bx0 - 0.2, 13.0), color=MID)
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
    fig_architecture()
    fig_decision()
    fig_k_cost()
    fig_gap()
    fig_channels()
    print("figures written to", OUT)
