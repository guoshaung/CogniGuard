"""Privacy-side external comparison figure (figures/zh/compare_external.pdf), single column.

Run from paper/v6:  python3 scripts/make_compare_figure.py
Data are read unchanged from the frozen X-P summary (commit 5415afb on exp/cgc-v7-gaps):
  5415afb : experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json
  keys    : pairs, groups[<mechanism>].utility, groups[<mechanism>].prob_pairs_joint
Each budgeted method is drawn over its whole parameter grid (points = grid values, segments = randomised mixtures of
neighbouring budgets); the per-requester OCELOT ledger overlaps the shared one and is reported in the appendix table.
Colours, markers, sizes and legend follow the shared convention in scripts/figs_v8/make_figs.py (METHOD, MS, ANNOT).
"""

import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

plt = MF.plt
xp = MF.git_json("5415afb", "experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json")
g, n = xp["groups"], xp["pairs"]


def pt(key):
    return g[key]["utility"], 100.0 * g[key]["prob_pairs_joint"] / n


fig, ax = plt.subplots(figsize=(3.35, 2.75))


def curve(prefix, grid, key, lab, sym):
    pts = sorted((pt(f"{prefix}@{v}"), v) for v in grid)
    xs, ys = zip(*(p for p, _ in pts))
    ax.plot(xs, ys, label=lab, zorder=2, **MF.mkw(key))
    # parameter values: first and last grid point only, same offset rule for every curve
    for (x, y), v, off, ha in ((pts[0][0], pts[0][1], (5, -1), "left"), (pts[-1][0], pts[-1][1], (0, 5), "center")):
        ax.annotate(f"${sym}{{=}}{float(v):g}$", (x, y), xytext=off, textcoords="offset points", ha=ha,
                    va="center" if off[1] < 0 else "bottom", fontsize=MF.ANNOT, color=MF.MUTED)


for key in ("CG_IMM", "CG_OPD", "SA", "STATELESS"):
    lab, _, _ = MF.METHOD[key]
    x, y = pt(key)
    ax.plot([x], [y], label=lab, zorder=3, **MF.mkw(key, ls="none"))
curve("OCELOT_ME_S", ["0.0", "0.2", "0.5", "0.75", "1.0", "2.0", "3.0", "4.0"], "OCELOT",
      "OCELOT 计费代理（共用账本）", "B")
curve("DP_RR", ["0.1", "0.25", "0.5", "1.0", "2.0", "4.0", "8.0"], "DP", r"随机化回答（$\varepsilon$ 预算）", r"\varepsilon")
ax.set_xlim(0.35, 1.02)
ax.set_ylim(-4, 100)
ax.set_xlabel("每步平均效用")
ax.set_ylabel("联合视图上有概率违规的评测对（%）")
MF.style(ax)
ax.legend(loc="lower left", bbox_to_anchor=(-0.16, 1.01), ncol=2, fontsize=MF.LEGEND, columnspacing=0.8,
          handlelength=1.5, handletextpad=0.4, borderaxespad=0.0, labelspacing=0.35)
fig.tight_layout(pad=0.3)
MF.save(fig, "compare_external")
