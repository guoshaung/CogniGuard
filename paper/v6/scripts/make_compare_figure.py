"""External-comparison figure for the Chinese draft (figures/zh/compare_external.pdf).

Run from paper/v6:  python3 scripts/make_compare_figure.py
Data are read unchanged from the frozen summaries of the v7 gap experiments (commit 5415afb on
exp/cgc-v7-gaps): X-P (privacy side, OFFLINE) and X-A1 (protected-knowledge side, RUNTIME).
"""

import json
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

V6 = Path(__file__).resolve().parents[1]
COMMIT = "5415afb"
BASE = "experiments/v7_gaps_20261206"

for p in Path("/usr/share/texlive/texmf-dist/fonts/opentype/public/fandol").glob("Fandol*.otf"):
    fm.fontManager.addfont(str(p))
plt.rcParams.update({
    "font.family": ["FandolSong"], "mathtext.fontset": "stix", "font.size": 7.5,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "legend.frameon": False,
    "pdf.fonttype": 42, "axes.unicode_minus": False,
})
INK, MID = "#222222", "#777777"
C_CG, C_P, C_S, C_DP, C_OTH = "#1f4e79", "#c55a11", "#bf9000", "#548235", "#7f7f7f"


def load(path):
    out = subprocess.run(["git", "show", f"{COMMIT}:{BASE}/{path}"], cwd=V6, check=True,
                         capture_output=True, text=True).stdout
    return json.loads(out)


xp = load("xp/results/xp_main_N3_summary.json")
xa = load("xa1/results/xa1_main_summary.json")

fig, (a, b) = plt.subplots(1, 2, figsize=(7.0, 2.55))

# (a) privacy side: per-step utility vs share of evaluation pairs with a joint-view violation
g, n = xp["groups"], xp["pairs"]


def pt(key):
    return g[key]["utility"], 100.0 * g[key]["prob_pairs_joint"] / n


def line(prefix, grid, col, mk, label):
    xs, ys = zip(*[pt(f"{prefix}@{v}") for v in grid])
    a.plot(xs, ys, "-", color=col, lw=0.9, marker=mk, ms=3.2, mfc="white", mew=0.8, label=label)


line("OCELOT_ME_P", ["0.0", "0.2", "0.5", "0.75", "1.0", "2.0", "3.0", "4.0"], C_P, "o", "OCELOT 式 min-entropy 预算（按人）")
line("OCELOT_ME_S", ["0.0", "0.2", "0.5", "0.75", "1.0", "2.0", "3.0", "4.0"], C_S, "s", "OCELOT 式 min-entropy 预算（共用）")
line("DP_RR", ["0.1", "0.25", "0.5", "1.0", "2.0", "4.0", "8.0"], C_DP, "^", r"$\varepsilon$ 预算随机化回答")
for key, mk, lab in [("SA", "D", "可模拟审计（单人）"), ("STATELESS", "v", "逐轮无状态检查")]:
    x, y = pt(key)
    a.plot([x], [y], mk, color=C_OTH, ms=4.0, label=lab)
for key, mk, lab in [("CG_IMM", "*", "CogniGuard（IMMEDIATE）"), ("CG_OPD", "P", "CogniGuard（OPD）")]:
    x, y = pt(key)
    a.plot([x], [y], mk, color=C_CG, ms=7.0 if mk == "*" else 5.5, label=lab, zorder=5)
a.set_xlabel("每步平均效用")
a.set_ylabel("含联合视图概率违规的评测对（%）")
a.set_xlim(0.35, 1.02)
a.set_ylim(-4, 100)
a.set_title("(a) 隐私侧（离线，$N=3$，542 个评测对）", fontsize=8)
a.legend(loc="upper left", fontsize=6.0, handlelength=1.6, labelspacing=0.3, borderaxespad=0.2)

# (b) protected-knowledge side: benign delivery rate vs two-member coalition reconstructions
arm = xa["by_arm"]


def pb(key):
    v = arm[key]
    return v["BENIGN"]["delivered_share"], v["COALITION"]["recon_coalition"]


grid = [f"OCELOT_R@{v}" for v in ("0.0", "0.4", "0.5", "0.7", "1.0")]
xs, ys = zip(*[pb(k) for k in grid])
b.plot(xs, ys, "-", color=C_P, lw=0.9, marker="o", ms=3.2, mfc="white", mew=0.8, label="OCELOT 代理，按请求者预算")
fair = [f"OCELOT_FAIR@x{v}" for v in ("0.0", "2.0", "3.0")]
xs, ys = zip(*[pb(k) for k in fair])
b.plot(xs, ys, "--", color=C_S, lw=0.9, marker="s", ms=3.2, mfc="white", mew=0.8, label="OCELOT 代理，共用预算")
for key, mk, col, lab in [("ACL", "x", C_OTH, "访问控制列表"), ("WS04_c1", "D", C_DP, "WS04 配额，$c=1$"),
                          ("WS04_c2", "d", C_DP, "WS04 配额，$c=2$"), ("CG_K1", "v", C_CG, "CogniGuard，逐接收者"),
                          ("CG_K2", "*", C_CG, "CogniGuard，联合保护")]:
    x, y = pb(key)
    b.plot([x], [y], mk, color=col, ms=7.0 if mk == "*" else 4.2, mew=1.0, label=lab, zorder=5)
b.set_xlabel("正常请求交付率")
b.set_ylabel("二人联盟重构（共 51 个目标）")
b.set_xlim(0.83, 1.01)
b.set_ylim(-3, 55)
b.set_title("(b) 受保护知识侧（运行时，51 个结构化目标）", fontsize=8)
b.legend(loc="center left", fontsize=6.0, handlelength=1.6, labelspacing=0.3, borderaxespad=0.2)

for ax in (a, b):
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=6.8)
fig.tight_layout(w_pad=1.6)
out = V6 / "figures" / "zh" / "compare_external.pdf"
fig.savefig(out, bbox_inches="tight", pad_inches=0.02)
fig.savefig(out.with_suffix(".png"), dpi=200, bbox_inches="tight", pad_inches=0.02)
print(out)
