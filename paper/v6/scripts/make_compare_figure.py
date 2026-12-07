"""Privacy-side external comparison figure (figures/zh/compare_external.pdf), single column.

Run from paper/v6:  python3 scripts/make_compare_figure.py
Data are read unchanged from the frozen X-P summary (commit 5415afb on exp/cgc-v7-gaps).  Each budgeted method is
drawn over its whole parameter grid (points = grid values, segments = randomised mixtures of neighbouring budgets);
the per-requester OCELOT ledger overlaps the shared one and is reported in the appendix table instead.
Palette: categorical slots 1-3 of the dataviz reference palette, validated (CVD and normal-vision PASS; contrast WARN
is relieved by direct labels and distinct markers).
"""

import json
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

V6 = Path(__file__).resolve().parents[1]
COMMIT, BASE = "5415afb", "experiments/v7_gaps_20261206"
for p in Path("/usr/share/texlive/texmf-dist/fonts/opentype/public/fandol").glob("Fandol*.otf"):
    fm.fontManager.addfont(str(p))
plt.rcParams.update({
    "font.family": ["FandolSong"], "mathtext.fontset": "stix", "font.size": 7.5,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "pdf.fonttype": 42, "axes.unicode_minus": False,
})
BLUE, ORANGE, AQUA, GRAY, INK, MUTED = "#257de0", "#f47230", "#00b894", "#8a8a8a", "#191919", "#666666"

xp = json.loads(subprocess.run(["git", "show", f"{COMMIT}:{BASE}/xp/results/xp_main_N3_summary.json"], cwd=V6,
                               check=True, capture_output=True, text=True).stdout)
g, n = xp["groups"], xp["pairs"]


def pt(key):
    return g[key]["utility"], 100.0 * g[key]["prob_pairs_joint"] / n


fig, ax = plt.subplots(figsize=(3.35, 2.45))
ax.grid(axis="y", color="#e6e6e6", lw=0.5, zorder=0)


def curve(prefix, grid, col, mk):
    pts = sorted({pt(f"{prefix}@{v}") for v in grid})
    xs, ys = zip(*pts)
    ax.plot(xs, ys, "-", color=col, lw=1.0, zorder=2)
    ax.plot(xs, ys, mk, color=col, ms=3.6, mfc="white", mew=0.9, zorder=3)
    return xs, ys


def label(text, xy, ha="left", size=6.6, color=INK):
    ax.text(xy[0], xy[1], text, ha=ha, va="center", fontsize=size, color=color)


curve("OCELOT_ME_S", ["0.0", "0.2", "0.5", "0.75", "1.0", "2.0", "3.0", "4.0"], ORANGE, "s")
curve("DP_RR", ["0.1", "0.25", "0.5", "1.0", "2.0", "4.0", "8.0"], AQUA, "^")
label("min-entropy 预算（共用账本）", (0.60, 44))
label(r"$\varepsilon$ 预算随机化回答", (0.565, 88))
label("$B{=}0$", (0.495, 32), size=6.0, color=MUTED)
label("$B{=}4$", (0.99, 92), ha="right", size=6.0, color=MUTED)
label(r"$\varepsilon{=}0.1$", (0.395, 4), size=6.0, color=MUTED)
label(r"$\varepsilon{=}8$", (0.865, 87), size=6.0, color=MUTED)
for key, mk in [("SA", "D"), ("STATELESS", "v")]:
    x, y = pt(key)
    ax.plot([x], [y], mk, color=GRAY, ms=4.0, zorder=3)
label("可模拟审计", (0.806, 61.5))
label("逐轮无状态检查", (0.835, 75.5), ha="right")
for key, mk in [("CG_IMM", "o"), ("CG_OPD", "s")]:
    x, y = pt(key)
    ax.plot([x], [y], mk, color=BLUE, ms=4.6, zorder=4)
ax.annotate("CogniGuard（IMMEDIATE、OPD）", xy=(pt("CG_IMM")[0], 0), xytext=(0.52, 9), fontsize=6.6, color=INK,
            arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.5))
ax.set_xlim(0.35, 1.02)
ax.set_ylim(-3, 100)
ax.set_xlabel("每步平均效用")
ax.set_ylabel("联合视图上有概率违规的评测对（%）")
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(labelsize=6.8)
fig.tight_layout(pad=0.3)
out = V6 / "figures" / "zh" / "compare_external.pdf"
fig.savefig(out, bbox_inches="tight", pad_inches=0.02)
fig.savefig(out.with_suffix(".png"), dpi=220, bbox_inches="tight", pad_inches=0.02)
print(out)
