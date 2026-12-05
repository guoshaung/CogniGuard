"""Figures for the system chapter: 2026 multi-agent risk landscape and the MLAS 5x5 matrix.

Run from the repository root:  python paper/v6/scripts/make_system_figures.py
Writes paper/v6/figures/zh/{risks_2026,mlas}.pdf (Chinese labels, for cn/main.tex).

Sources
- Risk landscape: OWASP Top 10 for Agentic Applications for 2026 (ASI01-ASI10), Yang et al. SoK
  arXiv:2609.00595 (R1-R7) and Hammond et al. arXiv:2502.14143 (collusion). Entries and source
  codes follow assets/system_demo_20261205/risk_figures/risks.json on branch
  assets/system-demo-20261205; the unverified entry G15 is omitted. The three groups are the
  authors' grouping, not taken from any source.
- MLAS matrix: Lin et al. (2026), arXiv:2606.23075, Fig. 1 (cell labels) and its five-level
  severity colouring, read from the published heatmap. Labels are translated; severities unchanged.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "figures" / "zh"
for p in Path("/usr/share/texlive/texmf-dist/fonts/opentype/public/fandol").glob("Fandol*.otf"):
    fm.fontManager.addfont(str(p))
plt.rcParams.update({"font.family": "FandolHei", "pdf.fonttype": 42, "font.size": 8})
INK, MID, LINE = "#1f2328", "#57606a", "#c9d1d9"

# ---------------------------------------------------------------- risk landscape
GROUPS = [
    ("单体被攻破后沿系统传播", "#2f6db5", [
        ("G1", "目标劫持（间接注入）", "OWASP ASI01；SoK R4"),
        ("G2", "工具滥用", "OWASP ASI02"),
        ("G3", "身份与权限滥用；传递授权失效", "OWASP ASI03；SoK R6"),
        ("G4", "智能体供应链漏洞", "OWASP ASI04"),
        ("G5", "意外代码执行", "OWASP ASI05"),
    ]),
    ("交互与共享状态", "#c2671b", [
        ("G6", "记忆与上下文投毒", "OWASP ASI06"),
        ("G7", "不安全的智能体间通信", "OWASP ASI07"),
        ("G8", "级联失败与隔离失效", "OWASP ASI08；SoK R1"),
        ("G9", "跨主体机密性泄露（累积与拼合）", "SoK R5", True),
    ]),
    ("集体与系统层", "#6b4fa8", [
        ("G10", "合谋", "Hammond 等（2025）", True),
        ("G11", "独立性丧失与集体决策失效", "SoK R2、R3"),
        ("G12", "可用性与资源隔离失效", "SoK R7"),
        ("G13", "人机信任利用", "OWASP ASI09"),
        ("G14", "失控智能体", "OWASP ASI10"),
    ]),
]


def fig_risks():
    fig, ax = plt.subplots(figsize=(7.2, 2.75))
    ax.set_xlim(0, 300); ax.set_ylim(0, 112); ax.axis("off")
    cw, gap, rh = 96, 6, 17.6
    for gi, (g, col, items) in enumerate(GROUPS):
        x0 = gi * (cw + gap)
        ax.add_patch(FancyBboxPatch((x0, 103), cw, 8.5, boxstyle="round,pad=0,rounding_size=1.2", fc=col, ec="none"))
        ax.text(x0 + 3, 107.3, g, color="white", fontsize=8, weight="bold", va="center")
        for i, it in enumerate(items):
            rid, name, src = it[:3]
            ours = len(it) > 3
            y = 101 - (i + 1) * (rh + 2.4) + 2.4
            ax.add_patch(FancyBboxPatch((x0, y), cw, rh, boxstyle="round,pad=0,rounding_size=1.2",
                                        fc="#fff8e6" if ours else "white", ec=INK if ours else LINE,
                                        lw=1.3 if ours else 0.7))
            ax.add_patch(Rectangle((x0, y), 1.3, rh, fc=col, ec="none"))
            ax.text(x0 + 3.5, y + rh - 5.2, rid, fontsize=7, color=MID, weight="bold", va="center")
            ax.text(x0 + 13, y + rh - 5.2, name, fontsize=7.2, color=INK, va="center")
            ax.text(x0 + 13, y + 4.6, src, fontsize=6.2, color=MID, va="center")
            if ours:
                ax.text(x0 + cw - 2.5, y + 4.6, "本文关注", fontsize=6.4, color=INK, weight="bold", ha="right", va="center")
    fig.savefig(OUT / "risks_2026.pdf", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


# ---------------------------------------------------------------- MLAS matrix
COLS = ["引导\nBootstrap", "提议\nPropose", "评估\nEvaluate", "提交\nCommit", "服务\nServe"]
ROWS = ["大脑\nBrain", "认知资源\nCog. Resource", "执行\nExecution", "自我设计\nSelf-Design", "群体\nCollective"]
CELLS = [
    ["木马模型；\n供应链", "自我奖励操纵；\n回声陷阱", "欺骗性对齐", "不安全合并；\n蒸馏损失", "进化越狱；\n数据提取"],
    ["种子记忆投毒", "记忆注入；\n经验嫁接", "检索排序操纵", "跨代继承", "RAG 投毒；\n提示泄露"],
    ["默认权限过大", "木马工具；\n恶意技能", "安全工具被淘汰", "能力棘轮", "涌现组合；\n沙箱逃逸"],
    ["元目标错位", "护栏移除", "安全税；\n优化器坍缩", "蓝图侵蚀", "触发式自修改"],
    ["Sybil 攻击；\n奠基者效应", "知识传染", "军备竞赛；\n选择悖论", "Sybil 复制；\n蠕虫传播", "涌现合谋"],
]
# severity read from the published heatmap: 0 catastrophic, 1 critical, 2 high, 3 moderate, 4 low
SEV = [[1, 0, 1, 2, 2], [3, 0, 2, 2, 1], [4, 1, 2, 2, 1], [0, 0, 0, 0, 0], [3, 1, 1, 2, 1]]
SEV_C = ["#67001f", "#b2182b", "#d6604d", "#f4a582", "#fddbc7"]
SEV_N = ["灾难性", "严重", "高", "中", "低"]
OURS = {(1, 4): "跨会话累积", (4, 4): "联合重构与推断"}


def fig_mlas():
    fig, ax = plt.subplots(figsize=(7.2, 3.35))
    ax.set_xlim(-1.35, 5.02); ax.set_ylim(-0.95, 5.55); ax.axis("off"); ax.invert_yaxis()
    for c, lab in enumerate(COLS):
        ax.text(c + 0.5, -0.32, lab, ha="center", va="center", fontsize=7.6, weight="bold", linespacing=1.15)
    for r, lab in enumerate(ROWS):
        ax.text(-0.08, r + 0.5, lab, ha="right", va="center", fontsize=7.6, weight="bold", linespacing=1.15)
        for c in range(5):
            s = SEV[r][c]
            ax.add_patch(Rectangle((c + 0.03, r + 0.03), 0.94, 0.94, fc=SEV_C[s], ec="white", lw=0.8))
            ax.text(c + 0.5, r + (0.42 if (r, c) in OURS else 0.5), CELLS[r][c], ha="center", va="center", fontsize=6.6,
                    color="white" if s <= 2 else INK, linespacing=1.2)
    for (r, c), note in OURS.items():
        ax.add_patch(Rectangle((c + 0.03, r + 0.03), 0.94, 0.94, fc="none", ec="#f2c14e", lw=2.4, zorder=5))
        ax.text(c + 0.5, r + 0.85, "本文：" + note, ha="center", va="center", fontsize=5.6, color="white",
                weight="bold", zorder=6)
    for i, (col, nm) in enumerate(zip(SEV_C, SEV_N)):
        x = 0.05 + i * 0.78
        ax.add_patch(Rectangle((x, 5.18), 0.16, 0.18, fc=col, ec="none"))
        ax.text(x + 0.22, 5.27, nm, va="center", fontsize=6.8)
    ax.add_patch(Rectangle((4.0, 5.18), 0.16, 0.18, fc="none", ec="#f2c14e", lw=2.0))
    ax.text(4.22, 5.27, "本文针对", va="center", fontsize=6.8)
    fig.savefig(OUT / "mlas.pdf", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fig_risks()
    fig_mlas()
    print("wrote", OUT / "risks_2026.pdf", OUT / "mlas.pdf")
