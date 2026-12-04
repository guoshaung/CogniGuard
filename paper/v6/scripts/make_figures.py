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




# ---------------------------------------------------------------- Fig. 1: three-layer architecture
ACC = {1: "#44586f", 2: "#2b5c8a", 3: "#2f6b5e"}
ST = {"host": "-", "lib": (0, (4, 2)), "none": (0, (1, 1.6))}


def _comp(ax, x, y, w, h, title, lines, st="host", tcol=INK, fs=6.3, tfs=7.0, fc="white"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.5", fc=fc,
                                ec=INK if st != "none" else MID, lw=0.85, ls=ST[st], zorder=2))
    ax.text(x + 0.9, y + h - 1.5, title, ha="left", va="center", fontsize=tfs, weight="bold", color=tcol, zorder=3)
    for i, ln in enumerate(lines):
        ax.text(x + 0.9, y + h - 3.6 - 2.05 * i, ln, ha="left", va="center", fontsize=fs, color="#333333", zorder=3)


def _band(ax, y0, y1, n, name, acr):
    ax.add_patch(plt.Rectangle((0.3, y0), 96.4, y1 - y0, fc="#f5f6f8", ec="none", zorder=0))
    ax.add_patch(plt.Rectangle((0.3, y0), 0.9, y1 - y0, fc=ACC[n], ec="none", zorder=1))
    ym = (y0 + y1) / 2
    ax.text(2.2, ym + 3.2, f"L{n}", fontsize=12, weight="bold", color=ACC[n], va="center")
    ax.text(2.2, ym - 0.4, name, fontsize=7.0, weight="bold", color=INK, va="center", linespacing=1.15)
    ax.text(2.2, ym - 4.6, acr, fontsize=6.8, color=ACC[n], va="center", style="italic")


def fig_architecture():
    fig = plt.figure(figsize=(7.1, 5.1))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 72)
    ax.axis("off")
    # ---------------- L1
    _band(ax, 54.0, 71.0, 1, _T("Observation &\nknowledge-state\nmodelling", "观察与\n知识状态建模"), "KSML")
    _comp(ax, 17.0, 55.5, 25.6, 14.0, _T("Interaction events", "交互事件"),
          ["$e=(i,c,t,\\mathrm{content})$",
           _T("principal $i$ resolved server-side,", "主体 $i$ 由服务端解析，"),
           _T("not per session", "而非按会话识别"),
           _T("C1 content $\\cdot$ C2 feedback", "C1 内容 $\\cdot$ C2 反馈"),
           _T("C3 decision $\\cdot$ C4 metadata", "C3 决策 $\\cdot$ C4 元数据")])
    _comp(ax, 44.0, 55.5, 25.6, 14.0, _T("Asset & belief state", "资产与信念状态"),
          [_T("units $U$, witnesses $W\\subseteq 2^{U}$", "单元 $U$，见证族 $W\\subseteq 2^{U}$"),
           _T("secret $S=s(Y)$, prior $\\pi$", "秘密 $S=s(Y)$，先验 $\\pi$"),
           _T("view beliefs $\\pi_C^{t}$", "视图信念 $\\pi_C^{t}$"),
           _T("threshold $\\tau$, scope $k$", "阈值 $\\tau$，保护范围 $k$"),
           _T("spec $(Y,\\pi,W,K^0,k,\\tau)$", "规格 $(Y,\\pi,W,K^0,k,\\tau)$")])
    _comp(ax, 71.0, 55.5, 25.4, 14.0, _T("Recipient holdings & views", "接收者持有与视图"),
          [_T("per-principal ledger, persistent", "按主体持久的账本，"),
           _T("across turns, tasks, sessions", "跨轮次、任务与会话"),
           "$\\mathrm{Hold}(C)=\\bigcup_{i\\in C}\\mathrm{Hold}(i)$",
           _T("views $C\\subseteq P_a$, $|C|\\leq k$", "视图 $C\\subseteq P_a$，$|C|\\leq k$"),
           _T("$\\sum_{j\\leq k}\\binom{N}{j}$ protected views", "受保护视图共 $\\sum_{j\\leq k}\\binom{N}{j}$ 个")])
    # ---------------- L2
    _band(ax, 30.0, 52.5, 2, _T("Dual-semantic\ndisclosure\ncontrol", "双语义\n披露控制"), "CA-PD")
    ax.text(44.0, 50.6, _T("bounded coalition scope $k$: every joint view $C\\subseteq P_a$ with $|C|\\leq k$ is protected",
                           "有界联盟范围 $k$：保护每一个满足 $|C|\\leq k$ 的联合视图 $C\\subseteq P_a$"),
            fontsize=6.6, color=ACC[2], va="center")
    _comp(ax, 17.0, 41.0, 25.6, 8.4, _T("Combinatorial constraint", "组合型约束"),
          [_T("CAIC: $\\forall w\\in W,\\ w\\not\\subseteq\\mathrm{Hold}(C)$", "CAIC：$\\forall w\\in W,\\ w\\not\\subseteq\\mathrm{Hold}(C)$"),
           _T("monotone: $k=N$ = one global ledger", "单调：$k=N$ 即一次全局账本检查")],
          st="host", tcol=COMB)
    _comp(ax, 17.0, 31.3, 25.6, 8.4, _T("Probabilistic constraint", "概率型约束"),
          ["$V_1(\\pi_C^{t})\\leq\\max(\\tau,V_1(\\pi_C^{t-1}))$",
           _T("exact, every view and branch", "精确计算，逐视图、逐分支")],
          st="lib", tcol=PROB)
    _comp(ax, 46.0, 33.2, 21.0, 14.2, _T("Feasible menu", "可行菜单"),
          [_T("R release $\\cdot$ D downgrade", "R 放行 $\\cdot$ D 降级"),
           _T("X refuse $\\cdot$ LP mechanism", "X 拒绝 $\\cdot$ LP 随机机制"),
           _T("item feasible iff every", "菜单项可行当且仅当"),
           _T("successor branch keeps $\\mathrm{Inv}_k$", "每个后继分支保持 $\\mathrm{Inv}_k$"),
           _T("safety is decided here", "安全性在此确定")], st="lib")
    _comp(ax, 70.4, 31.3, 26.0, 18.1, _T("OPD: utility-aware selection", "OPD：效用感知选择"),
          ["$a^\\star=\\arg\\max\\ \\mathbb{E}\\,u(a)-\\lambda\\,\\mathcal{C}(x,a)$",
           "$\\mathcal{C}(x,a)=V(x)-\\sum_o p_o V(x'_o)$",
           "$V(x)=\\sum_j q_j F_j(x)$",
           _T("K-OPD: stay in survival kernel", "K-OPD：保持在生存核内"),
           _T("affects utility only", "只影响效用，不改变安全性")], st="lib")
    arrow(ax, (42.6, 45.2), (46.0, 42.5), color=COMB)
    arrow(ax, (42.6, 35.5), (46.0, 38.0), color=PROB)
    arrow(ax, (67.0, 40.3), (70.4, 40.3))
    arrow(ax, (29.8, 55.5), (29.8, 49.4), color=MID)
    ax.text(30.6, 52.9, _T("state $x$, views", "状态 $x$、视图"), fontsize=6.0, color=MID, va="center")
    # ---------------- L3
    _band(ax, 11.0, 28.0, 3, _T("Transactional\nsecurity\ngovernance", "事务化\n安全治理"), "CGC")
    _comp(ax, 75.0, 12.5, 21.4, 13.6, _T("Transaction", "事务"),
          [_T("reserve $\\to$ recheck $\\to$", "预留 $\\to$ 复核 $\\to$"),
           _T("commit / abort", "提交 / 取消"),
           _T("recheck grant and", "提交前复核授权与"),
           _T("policy version", "策略版本"),
           _T("serialisable requests", "并发请求可串行化")], st="lib")
    _comp(ax, 56.5, 12.5, 16.6, 13.6, _T("Delivery boundary", "交付边界"),
          [_T("buffer $\\to$ decide", "缓冲 $\\to$ 判定"),
           _T("$\\to$ emit $\\to$ ack", "$\\to$ 发出 $\\to$ 确认"),
           _T("fail closed", "失败即关闭"),
           _T("sidecar on the", "宿主交付路径上的"),
           _T("host delivery path", "治理 sidecar")], st="host")
    _comp(ax, 37.6, 12.5, 17.0, 13.6, _T("Delivery evidence", "交付证据"),
          [_T("D authorisation receipts", "D 授权回执"),
           _T("H host delivery records", "H 宿主交付记录"),
           _T("C client capture", "C 客户端捕获"),
           _T("two hash chains", "两条哈希链"),
           _T("policy identity bound", "绑定策略身份")], st="host")
    _comp(ax, 17.0, 12.5, 18.8, 13.6, _T("Independent audit", "独立审计"),
          [_T("four-valued verdict:", "四值判定："),
           "PASS $\\cdot$ VIOLATION",
           "INSUFFICIENT",
           "EVIDENCE_INVALID",
           _T("policy replay, certain answers", "策略重放，确定答案语义")], st="lib")
    arrow(ax, (83.4, 31.3), (83.4, 26.1))
    ax.text(84.1, 28.9, "$a^\\star$", fontsize=7.2, va="center")
    arrow(ax, (75.0, 19.3), (73.1, 19.3))
    arrow(ax, (56.5, 19.3), (54.6, 19.3))
    arrow(ax, (37.6, 19.3), (35.8, 19.3))
    # commit updates holdings (right lane)
    ax.plot([96.4, 98.6, 98.6], [21.5, 21.5, 62.5], color=INK, lw=0.8)
    arrow(ax, (98.6, 62.5), (96.4, 62.5))
    ax.text(99.3, 42.0, _T("commit updates holdings", "提交后更新持有"), rotation=90, fontsize=6.0, color=MID,
            ha="center", va="center")
    # audit -> controller reconciliation (not implemented)
    arrow(ax, (26.4, 26.1), (26.4, 31.3), ls=(0, (1, 1.6)), color=MID)
    ax.text(27.2, 28.9, _T("audit $\\to$ controller-state reconciliation (not implemented)",
                           "审计 $\\to$ 控制器状态对账（未实现）"), fontsize=6.0, color=MID, va="center")
    # ---------------- host
    ax.add_patch(FancyBboxPatch((0.3, 3.2), 55.0, 6.2, boxstyle="round,pad=0,rounding_size=0.5", fc="white",
                                ec=INK, lw=0.9))
    ax.text(1.5, 7.4, _T("Multi-agent host", "多智能体宿主"), fontsize=7.2, weight="bold", va="center")
    ax.text(1.5, 5.0, _T("teacher / assistant agents $\\cdot$ tools $\\cdot$ shared memory $\\cdot$ requests across tasks and sessions",
                         "教师 / 助教智能体 $\\cdot$ 工具 $\\cdot$ 共享记忆 $\\cdot$ 跨任务、跨会话的请求"),
            fontsize=6.3, color="#333333", va="center")
    ax.add_patch(FancyBboxPatch((57.5, 3.2), 38.9, 6.2, boxstyle="round,pad=0,rounding_size=0.5", fc="white",
                                ec=INK, lw=0.9))
    ax.text(58.7, 7.4, _T("Authorised recipients $r_1,\\dots,r_N$", "授权接收者 $r_1,\\dots,r_N$"), fontsize=7.2,
            weight="bold", va="center")
    ax.text(58.7, 5.0, _T("receive content and visible decisions only", "只收到交付内容与可见决策"),
            fontsize=6.3, color="#333333", va="center")
    arrow(ax, (64.8, 12.5), (64.8, 9.4))
    # requests & events lane (left)
    ax.plot([15.6, 15.6], [9.4, 62.5], color=INK, lw=0.8)
    arrow(ax, (15.6, 62.5), (17.0, 62.5))
    ax.text(14.9, 9.9, "", fontsize=1)
    ax.text(16.2, 10.3, _T("requests, events", "请求与事件"), fontsize=6.0, color=MID, va="bottom")
    # ---------------- legend
    for lx, (st, (en, zh)) in zip((17.0, 47.0, 80.0),  [("host", ("deployed in the real host (OpenMAIC)", "已部署于真实宿主（OpenMAIC）")),
                         ("lib", ("runtime library or offline only; not in the host", "运行时库或离线实现，未接入宿主")),
                         ("none", ("not implemented", "未实现"))]):
        ax.add_patch(FancyBboxPatch((lx, 0.4), 3.4, 1.6, boxstyle="round,pad=0,rounding_size=0.3", fc="white",
                                    ec=INK if st != "none" else MID, lw=0.85, ls=ST[st]))
        ax.text(lx + 4.2, 1.2, _T(en, zh), fontsize=6.3, va="center")
    save(fig, "architecture")


# ---------------------------------------------------------------- Fig. 2: dual-semantic decision flow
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
    ax.text(85.0, 14.4, _T("$\\to$ L3 transaction", "$\\to$ L3 事务层"), fontsize=6.4, color=INK)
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
    fig_framework()
    fig_k_cost()
    fig_gap()
    fig_channels()
    print("figures written to", OUT)
