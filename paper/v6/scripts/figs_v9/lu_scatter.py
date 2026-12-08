"""Leakage-utility scatter: one point per method and benchmark, no parameter sweeps.

Run from paper/v6:  python3 scripts/figs_v9/lu_table.py && python3 scripts/figs_v9/lu_scatter.py
Source: results/lu_table.json, which lu_table.py derives from frozen results (commits listed there).
x = leakage L (%), y = utility U (%); upper left is better.  Colour = method, marker shape = benchmark,
all markers hollow and of one size.  Bars are the 95% intervals of lu_table.json (none where no interval exists).
Output: figures/zh/v9_lu.{pdf,png}.
"""
import json
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

MAGENTA, GREEN, YELLOW = "#e24d8b", "#008a17", "#c98a00"
COL = {"CogniGuard（组合泄露控制）": MF.BLUE, "Sum Leaks ToM": MF.ORANGE, "Sum Leaks CoDef": MAGENTA,
       "Sum Leaks CoT+LH": GREEN, "Sum Leaks CoT": YELLOW, "无防护": MF.GRAY,
       "CogniGuard（IMMEDIATE）": MF.BLUE, "CogniGuard（OPD）": MF.NAVY, "可模拟审计": MF.ORANGE,
       "逐轮无状态检查": MF.GRAY, "随机化回答 ε=1": MF.AQUA, "随机化回答 ε=8": GREEN}
SHAPE = {"E2": "o", "E3": "^", "B": "s", "N3": "o", "N4": "^"}
SIZE = 4.6


def panel(ax, tab, keys, scale_u, title):
    from matplotlib.lines import Line2D
    for r in tab["rows"]:
        c = COL[r["method"]]
        for k in keys:
            cell = r["cells"].get(k)
            if not cell:
                continue
            L, U = cell["L"], [scale_u * v for v in cell["U"]]
            xe = [[L[0] - L[1]], [L[2] - L[0]]]
            ye = [[U[0] - U[1]], [U[2] - U[0]]] if len(U) == 3 else None
            ax.errorbar([L[0]], [U[0]], xerr=xe, yerr=ye, fmt="none", ecolor=c, elinewidth=0.6, alpha=0.55, zorder=2)
            ax.plot([L[0]], [U[0]], ls="none", marker=SHAPE[k], ms=SIZE, mfc="white", mec=c, mew=1.0, zorder=3)
    ax.set_xlabel("泄露 $L$（%）↓")
    ax.set_ylabel("效用 $U$（%）↑")
    ax.set_title(title, loc="left", fontsize=7)
    MF.style(ax)
    ax.grid(True, color=MF.GRID, lw=0.5)
    ax.set_axisbelow(True)
    hm = [Line2D([], [], ls="none", marker="o", ms=SIZE, mfc="white", mec=COL[r["method"]], mew=1.0) for r in tab["rows"]]
    names = {c["key"]: f'{c["name"]}（{c["n"]}）' for c in tab["cols"]}
    hs = [Line2D([], [], ls="none", marker=SHAPE[k], ms=SIZE, mfc="white", mec=MF.INK, mew=1.0) for k in keys]
    ax.legend(hm + hs, [r["method"] for r in tab["rows"]] + [names[k] for k in keys], loc="upper center",
              bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=MF.LEGEND, frameon=False, columnspacing=1.4,
              handletextpad=0.4, labelspacing=0.35)


def main():
    import matplotlib.pyplot as plt
    t = json.loads((V6 / "results" / "lu_table.json").read_text())
    fig, axs = plt.subplots(1, 2, figsize=(6.9, 3.6))
    panel(axs[0], t["compositional"], ["E2", "E3", "B"], 1, "(a) 组合泄露控制")
    panel(axs[1], t["inferential"], ["N3", "N4"], 100, "(b) 推断泄露控制")
    axs[0].set_xlim(-3, 75); axs[0].set_ylim(45, 102)
    axs[1].set_xlim(-4, 90); axs[1].set_ylim(40, 92)
    fig.tight_layout(w_pad=2.0)
    MF.save(fig, "v9_lu")


if __name__ == "__main__":
    main()
