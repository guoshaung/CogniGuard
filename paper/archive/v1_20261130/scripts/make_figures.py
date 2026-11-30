"""Build every figure of the manuscript as vector PDF and SVG.

Run from the repository root:  python paper/scripts/make_figures.py
Inputs: paper/data/*.json, paper/data/e9_summary.csv (see paper/data/README_DATA.md for provenance).
Schematic figures (1-4, 7) use worked examples whose numbers are computed in this file.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "figures"
OUT.mkdir(exist_ok=True)

INK, MID, LIGHT, PALE = "#1a1a1a", "#7a7a7a", "#c9c9c9", "#eeeeee"
BLUE, RED, GREEN = "#2b5c8a", "#a23b3b", "#3d7a4f"
plt.rcParams.update({
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8,
    "axes.linewidth": 0.6, "lines.linewidth": 0.9, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "legend.frameon": False, "pdf.fonttype": 42,
    "svg.fonttype": "none", "axes.spines.top": False, "axes.spines.right": False,
    "hatch.linewidth": 0.5,
})
W = 6.6  # full text width in inches


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def blank(ax, xlim, ylim):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.axis("off")


def box(ax, x, y, w, h, text="", fc="white", ec=INK, ls="-", lw=0.7, fs=7.5, hatch=None, color=INK, **kw):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linestyle=ls, linewidth=lw, hatch=hatch))
    if text:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color, **kw)


def arrow(ax, p, q, ls="-", color=INK, lw=0.7, style="-|>", rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=7, linewidth=lw, linestyle=ls,
                                 color=color, connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))


def holdings(ax, x0, y0, rows, cols, held, cell=0.5, witness=(), new=None, row_labels=None, col_labels=None,
             mark_rows=(), fs=7.5):
    """Agent-by-unit holding matrix. held: set of (row, col). witness: columns of one witness."""
    for r in range(rows):
        for c in range(cols):
            x, y = x0 + c * cell, y0 + (rows - 1 - r) * cell
            fc = "white"
            if (r, c) in held:
                fc = INK if c in witness else MID
            ax.add_patch(Rectangle((x, y), cell, cell, facecolor=fc, edgecolor=INK, linewidth=0.5))
            if new == (r, c):
                ax.add_patch(Rectangle((x, y), cell, cell, facecolor="white", edgecolor=RED, linewidth=1.1,
                                       hatch="////"))
    for c in range(cols):
        lab = col_labels[c] if col_labels else f"$u_{c + 1}$"
        ax.text(x0 + (c + 0.5) * cell, y0 + rows * cell + 0.12, lab, ha="center", va="bottom", fontsize=fs,
                color=INK if c in witness else MID)
    for r in range(rows):
        lab = row_labels[r] if row_labels else f"$a_{r + 1}$"
        ax.text(x0 - 0.12, y0 + (rows - 1 - r + 0.5) * cell, lab, ha="right", va="center", fontsize=fs,
                fontweight="bold" if r in mark_rows else "normal")
    if witness:
        lo, hi = min(witness), max(witness)
        ax.plot([x0 + lo * cell, x0 + (hi + 1) * cell], [y0 - 0.12, y0 - 0.12], color=INK, lw=0.8)
        ax.text(x0 + (lo + hi + 1) * cell / 2, y0 - 0.2, "witness $W$", ha="center", va="top", fontsize=fs)


# ------------------------------------------------------------------ Fig. 1
def fig1():
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 3.0), gridspec_kw={"width_ratios": [1, 1.45], "wspace": 0.04})
    blank(a, (-1.0, 5.4), (-2.0, 3.6))
    held = {(0, 0), (1, 1), (2, 2), (3, 4), (0, 3)}
    holdings(a, 0, 0, 4, 5, held, witness=(0, 1, 2))
    a.text(2.2, 3.2, "(a) Each view is harmless; a coalition is not", ha="center", fontsize=8, fontweight="bold")
    for r in range(4):
        a.text(2.7, 1.75 - r * 0.5, f"$K_{r + 1}\\not\\supseteq W$", ha="left", va="center", fontsize=7, color=MID)
    a.plot([-0.62, -0.74, -0.74, -0.62], [1.98, 1.98, 0.52, 0.52], color=RED, lw=0.9)
    a.text(-0.82, 1.25, "$C$", ha="right", va="center", fontsize=8, color=RED)
    a.text(2.2, -0.95, "$A_C=K_1\\cup K_2\\cup K_3\\supseteq W$,   $|C|=3$", ha="center", fontsize=7.5, color=RED)
    a.text(2.2, -1.45, "per-recipient check: safe", ha="center", fontsize=7)
    a.text(2.2, -1.85, "coalition check with $k\\geq 3$: violated", ha="center", fontsize=7)

    blank(b, (-0.2, 9.6), (-2.0, 3.6))
    b.text(4.7, 3.2, "(b) A safe release now can foreclose later tasks", ha="center", fontsize=8, fontweight="bold")
    b.text(4.7, 2.6, "$\\mathcal{W}=\\{\\{u_1,u_2\\},\\{u_1,u_3\\},\\{u_4,u_5\\}\\}$,    $K_t=\\emptyset$", fontsize=7.3,
           ha="center")
    box(b, 0.0, 0.1, 1.7, 1.1, "task $j_t$\n$\\{u_1\\}$ or $\\{u_4\\}$", fs=7)
    box(b, 2.7, 0.6, 1.8, 0.7, "release $u_1$", fs=7)
    box(b, 2.7, -0.6, 1.8, 0.7, "release $u_4$", fs=7)
    arrow(b, (1.7, 0.8), (2.7, 0.95))
    arrow(b, (1.7, 0.5), (2.7, -0.25))
    cols = ["task $j_1$\n$\\{u_2\\}$, $\\{u_3\\}$", "task $j_2$\n$\\{u_5\\}$, $\\{u_2\\}$", "task $j_3$\n$\\{u_3\\}$"]
    xs = [5.0, 6.55, 8.1]
    for x, c in zip(xs, cols):
        b.text(x + 0.65, 2.25, c, ha="center", va="top", fontsize=6.4)
    alive = {0.6: [(0, 2), (1, 2), (0, 1)], -0.6: [(2, 2), (1, 2), (1, 1)]}
    for y, cells in alive.items():
        for x, (n, tot) in zip(xs, cells):
            box(b, x, y, 1.3, 0.7, f"{n} of {tot} safe", fc="white" if n else LIGHT, fs=6.8, ec=RED if not n else INK,
                lw=1.0 if not n else 0.7, color=RED if not n else INK)
        arrow(b, (4.5, y + 0.35), (5.0, y + 0.35))
    b.text(7.2, -0.95, "options of future tasks that remain safe", ha="center", fontsize=6.6, color=MID)
    b.text(4.7, -1.45, "myopic rule: both releases are safe and equally useful", ha="center", fontsize=7)
    b.text(4.7, -1.85, "opportunity-preserving rule: release $u_4$", ha="center", fontsize=7)
    save(fig, "fig1_motivation")


# ------------------------------------------------------------------ Fig. 2
def fig2():
    fig, ax = plt.subplots(figsize=(W, 4.3))
    blank(ax, (0, 13.3), (-0.1, 8.1))
    bands = [(5.5, "Observation and\nrepresentation"), (2.85, "Security\nsemantics"), (0.2, "Governance\ndecision")]
    for y, name in bands:
        ax.add_patch(Rectangle((1.8, y), 11.2, 2.25, facecolor="none", edgecolor=LIGHT, linewidth=0.6))
        ax.text(0.88, y + 1.12, name, ha="center", va="center", fontsize=7.4, fontweight="bold")
    S, D, A = dict(ls="-"), dict(ls="--"), dict(ls=":")
    # observation layer
    box(ax, 2.05, 5.95, 2.0, 1.35, "full output $O_t$\n(text, wording,\naction, timing)", fs=6.7, **A)
    box(ax, 4.7, 6.8, 2.5, 0.75, "view projection\n$Y_t^v=h_v(O_t)$", fs=6.7, **A)
    box(ax, 4.7, 5.7, 2.5, 0.75, "unit extraction (meter)\n$Z_t=f(O_t)$", fs=6.7, **S)
    box(ax, 7.85, 5.95, 2.45, 1.35, "finite output events\n$(\\mathsf{R},v)$,  $(\\mathsf{D},c)$,  $\\mathsf{X}$", fs=6.7, **S)
    box(ax, 10.75, 5.95, 2.1, 1.35, "Assumption S\n$P(S\\mid Y^v)$\n$=P(S\\mid Z^v)$", fs=6.6, **A)
    arrow(ax, (4.05, 6.85), (4.7, 7.15), ls=":")
    arrow(ax, (4.05, 6.4), (4.7, 6.1))
    arrow(ax, (7.2, 6.1), (7.85, 6.4))
    arrow(ax, (10.75, 6.62), (10.3, 6.62), ls=":")
    # semantics layer
    box(ax, 2.05, 3.05, 3.2, 1.85, "", **S)
    ax.text(3.65, 4.6, "knowledge state $x_t$", ha="center", fontsize=7.2, fontweight="bold")
    ax.text(3.65, 3.75, "holdings $K_t$ with provenance\npublic posteriors $\\{\\beta_t^v\\}$\nasset policies $\\mathcal{P}$",
            ha="center", va="center", fontsize=6.7)
    box(ax, 6.0, 4.1, 3.5, 0.82, "combinational judge (CAIC)\n$\\forall\\,|C|\\leq k:\\ A_C\\not\\supseteq W$", fs=6.7, **S)
    box(ax, 6.0, 3.02, 3.5, 0.82, "probabilistic judge\n$V(\\beta^v_{t+1}\\mid y)\\leq\\max(\\tau_p,V(\\beta^v_t))$",
        fs=6.5, **D)
    box(ax, 10.2, 3.25, 2.65, 1.45, "safe menu $\\mathcal{M}_t$:\nactions satisfying\nevery attached policy", fs=6.7, **S)
    arrow(ax, (5.25, 4.25), (6.0, 4.5))
    arrow(ax, (5.25, 3.7), (6.0, 3.45))
    arrow(ax, (9.5, 4.5), (10.2, 4.2))
    arrow(ax, (9.5, 3.45), (10.2, 3.75))
    ax.plot([9.1, 9.1, 4.4], [5.95, 5.3, 5.3], color=INK, lw=0.7)
    arrow(ax, (4.4, 5.3), (4.4, 4.9))
    ax.text(6.9, 5.36, "recorded events", fontsize=6.2, color=MID, ha="center", va="bottom")
    # decision layer
    box(ax, 2.05, 0.45, 4.7, 1.75, "", **S)
    ax.text(4.4, 1.92, "opportunity-preserving disclosure (OPD)", ha="center", fontsize=7.1, fontweight="bold")
    ax.text(4.4, 1.12, "$a_t\\in\\arg\\max_{a\\in\\mathcal{M}_t}\\ \\mathbb{E}\\,[\\,u(j_t,o)"
            "+\\lambda\\,\\Phi(x_{t+1})\\,]$\n$\\Phi(x)=\\sum_j \\hat q_j\\,\\varphi_j(x)$", ha="center", va="center",
            fontsize=6.9)
    names = ["Propose", "Evaluate", "Commit", "Serve"]
    for i, n in enumerate(names):
        box(ax, 7.3 + i * 1.42, 1.25, 1.17, 0.62, n, fs=6.9, **S)
        if i:
            arrow(ax, (7.3 + i * 1.42 - 0.25, 1.56), (7.3 + i * 1.42, 1.56))
    ax.text(10.0, 0.75, "reserve receipt $\\rightarrow$ recheck authorization $\\rightarrow$ commit or cancel",
            ha="center", fontsize=6.3, color=MID)
    ax.plot([11.5, 11.5, 4.4], [3.25, 2.55, 2.55], color=INK, lw=0.7)
    arrow(ax, (4.4, 2.55), (4.4, 2.2))
    arrow(ax, (6.75, 1.56), (7.3, 1.56))
    ax.plot([12.73, 13.15, 13.15, 2.9], [1.56, 1.56, 5.15, 5.15], color=INK, lw=0.7)
    arrow(ax, (2.9, 5.15), (2.9, 4.9))
    ax.text(12.0, 5.2, "state update $x_{t+1}$", fontsize=6.2, color=MID, ha="center", va="bottom")
    # legend
    for lx, ls, lab in [(1.9, "-", "implemented and evaluated"), (5.4, "--", "evaluated on finite-event models only"),
                        (10.2, ":", "assumption / not implemented")]:
        ax.add_patch(Rectangle((lx, 7.86), 0.45, 0.2, facecolor="white", edgecolor=INK, linestyle=ls, linewidth=0.7))
        ax.text(lx + 0.55, 7.96, lab, fontsize=6.4, va="center")
    save(fig, "fig2_architecture")


# ------------------------------------------------------------------ Fig. 3
def fig3():
    fig, ax = plt.subplots(figsize=(W, 3.1))
    blank(ax, (-0.8, 14.6), (-2.2, 3.8))
    ax.text(1.5, 3.4, "(a) Holdings and request", ha="center", fontsize=8, fontweight="bold")
    held = {(0, 4), (1, 1), (1, 5), (2, 3), (3, 1), (3, 3), (4, 5)}
    holdings(ax, 0, 0, 5, 6, held, witness=(0, 1, 2, 3), new=(0, 0), mark_rows=(0,))
    ax.text(1.5, -0.95, "request: deliver $u_1$ to $a_1$", ha="center", fontsize=7, color=RED)
    ax.text(1.5, -1.45, "$M=W\\setminus(K_1\\cup\\{u_1\\})$", ha="center", fontsize=7)
    ax.text(1.5, -1.9, "$=\\{u_2,u_3,u_4\\}$", ha="center", fontsize=7)

    ax.text(6.4, 3.4, "(b) Coverage masks on $M$", ha="center", fontsize=8, fontweight="bold")
    rows = [("$a_2$", "100", "dominated by $a_4$"), ("$a_3$", "001", "dominated by $a_4$"), ("$a_4$", "101", "kept"),
            ("$a_5$", "000", "empty, dropped")]
    ax.text(5.4, 2.6, "$u_2$ $u_3$ $u_4$", ha="center", fontsize=6.6, color=MID)
    for i, (n, m, note) in enumerate(rows):
        y = 2.05 - i * 0.55
        ax.text(4.45, y, n, ha="center", va="center", fontsize=7.5)
        for b_i, ch in enumerate(m):
            ax.add_patch(Rectangle((4.9 + b_i * 0.33, y - 0.18), 0.33, 0.36, facecolor=INK if ch == "1" else "white",
                                   edgecolor=INK, linewidth=0.5))
        ax.text(6.15, y, note, ha="left", va="center", fontsize=6.4, color=MID)
    ax.text(6.4, -0.6, "no other agent holds $u_3$", ha="center", fontsize=7)
    ax.text(6.4, -1.1, "$h(M)=\\infty$", ha="center", fontsize=7.3)
    box(ax, 5.1, -2.1, 2.6, 0.62, "allow for every $k$", fs=6.9)

    ax.text(11.6, 3.4, "(c) Same request after $a_5$ obtains $u_3$", ha="center", fontsize=8, fontweight="bold")
    states = ["000", "100", "010", "001", "110", "101", "011", "111"]
    need = {"000": 0, "100": 1, "010": 1, "001": 1, "110": 2, "101": 1, "011": 2, "111": 2}
    for col in range(2):
        x = 9.3 + col * 2.9
        ax.text(x + 0.5, 2.6, "covered", fontsize=6.4, color=MID, ha="center")
        ax.text(x + 1.75, 2.6, "helpers", fontsize=6.4, color=MID, ha="center")
    for i, s in enumerate(states):
        col, row = divmod(i, 4)
        x, y = 9.3 + col * 2.9, 2.05 - row * 0.55
        for b_i, ch in enumerate(s):
            ax.add_patch(Rectangle((x + b_i * 0.33, y - 0.18), 0.33, 0.36, facecolor=INK if ch == "1" else "white",
                                   edgecolor=INK, linewidth=0.5))
        ax.text(x + 1.75, y, str(need[s]), fontsize=7.4, va="center", ha="center",
                fontweight="bold" if s == "111" else "normal")
    ax.text(11.6, -0.6, "$h(M)=2$   (helpers $a_4$ and $a_5$)", ha="center", fontsize=7.3)
    box(ax, 9.0, -1.7, 2.45, 0.92, "$k=2$:  $h>k-1$\nallow", fs=6.8)
    box(ax, 11.75, -1.7, 2.45, 0.92, "$k=3$:  $h\\leq k-1$\nrefuse", fs=6.8, ec=RED, color=RED, lw=1.0)
    ax.text(11.6, -2.1, "union ledger ($k=N$): refuse", ha="center", fontsize=6.8, color=MID)
    save(fig, "fig3_caic")


# ------------------------------------------------------------------ Fig. 4
def opd_example(gamma=0.3):
    wit = [{1, 2}, {1, 3}, {4, 5}]
    tasks = [(0.5, [{2}, {3}]), (0.3, [{5}, {2}]), (0.2, [{3}])]

    def alive(K, o):
        return not any(w <= (K | o) for w in wit)

    out = {}
    for first in (1, 4):
        K = {first}
        ns = [sum(alive(K, o) for o in opts) for _, opts in tasks]
        out[first] = (ns, sum(q * (1 - gamma ** n) for (q, _), n in zip(tasks, ns)))
    return out


def fig4():
    ex = opd_example()
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.9), gridspec_kw={"width_ratios": [3.3, 1], "wspace": 0.22})
    blank(a, (-0.1, 14.2), (-1.9, 4.3))
    a.text(6.6, 3.9, "$\\mathcal{W}=\\{\\{u_1,u_2\\},\\{u_1,u_3\\},\\{u_4,u_5\\}\\}$,   $K_t=\\emptyset$,   "
           "$\\gamma=0.3$,   $\\hat q=(0.5,\\,0.3,\\,0.2)$", fontsize=7.3, ha="center")
    box(a, 0, 0.35, 1.9, 1.7, "task $j_t$\noptions\n$\\{u_1\\}$, $\\{u_4\\}$", fs=6.6)
    hdr = ["$j_1$ ($\\hat q_1=0.5$)\n$\\{u_2\\}$, $\\{u_3\\}$", "$j_2$ ($\\hat q_2=0.3$)\n$\\{u_5\\}$, $\\{u_2\\}$",
           "$j_3$ ($\\hat q_3=0.2$)\n$\\{u_3\\}$"]
    xs = [5.2, 7.9, 10.6]
    for x, h in zip(xs, hdr):
        a.text(x + 0.9, 3.35, h, ha="center", va="top", fontsize=6.4)
    a.text(13.4, 3.15, "$\\Phi(x_{t+1})$", ha="center", fontsize=7.2)
    for y, first, lab in [(1.5, 1, "$a$: release $u_1$\n$K_{t+1}=\\{u_1\\}$"),
                          (-0.1, 4, "$a'$: release $u_4$\n$K_{t+1}=\\{u_4\\}$")]:
        box(a, 2.6, y - 0.12, 2.2, 1.2, lab, fs=6.6)
        arrow(a, (1.9, 1.2), (2.6, y + 0.48))
        ns, phi = ex[first]
        wit = [{1, 2}, {1, 3}, {4, 5}]
        opts = [[{2}, {3}], [{5}, {2}], [{3}]]
        for x, n, ol in zip(xs, ns, opts):
            for i, o in enumerate(ol):
                ok = not any(w <= ({first} | o) for w in wit)
                a.add_patch(Rectangle((x + i * 0.5, y + 0.28), 0.4, 0.4, facecolor="white" if ok else LIGHT,
                                      edgecolor=INK if ok else RED, linewidth=0.6 if ok else 1.0))
                if not ok:
                    a.plot([x + i * 0.5, x + i * 0.5 + 0.4], [y + 0.28, y + 0.68], color=RED, lw=0.7)
            a.text(x + 1.15, y + 0.48, f"$n_{{{xs.index(x) + 1}}}={n}$", fontsize=6.6, va="center")
        a.text(13.4, y + 0.48, f"{phi:.3f}", ha="center", va="center", fontsize=8,
               fontweight="bold" if first == 4 else "normal")
    a.add_patch(Rectangle((2.5, -1.25), 0.34, 0.34, facecolor="white", edgecolor=INK, linewidth=0.6))
    a.text(3.0, -1.08, "option still safe", fontsize=6.5, va="center")
    a.add_patch(Rectangle((6.0, -1.25), 0.34, 0.34, facecolor=LIGHT, edgecolor=RED, linewidth=1.0))
    a.plot([6.0, 6.34], [-1.25, -0.91], color=RED, lw=0.7)
    a.text(6.5, -1.08, "option would complete a witness", fontsize=6.5, va="center")
    a.text(6.6, -1.7, "Both actions are safe and have the same immediate utility $u(j_t,\\cdot)=1$.", fontsize=6.6,
           color=MID, ha="center")

    vals = [ex[1][1], ex[4][1]]
    bars = b.bar([0, 1], vals, width=0.55, color=["white", MID], edgecolor=INK, linewidth=0.7)
    bars[0].set_hatch("////")
    for i, v in enumerate(vals):
        b.text(i, v + 0.02, f"{v:.3f}", ha="center", fontsize=7)
    b.set_xticks([0, 1], ["release\n$u_1$", "release\n$u_4$"])
    b.set_ylabel("opportunity value $\\Phi$")
    b.set_ylim(0, 1.0)
    save(fig, "fig4_opd")


# ------------------------------------------------------------------ Fig. 5
def fig5():
    src = json.loads((DATA / "sources.json").read_text())
    dual = json.loads((DATA / "dual_cluster_bootstrap.json").read_text())
    fig, axs = plt.subplots(2, 2, figsize=(W, 4.9), gridspec_kw={"hspace": 0.5, "wspace": 0.3})
    # (a) Protocol E
    ax = axs[0, 0]
    marks = {"NoGate": ("x", INK), "CAIC(k=c)": ("o", BLUE), "Shared ledger (best)": ("s", INK),
             "Per-recipient ledger": ("^", MID), "ToM-R": ("D", RED), "CoDef-R": ("v", RED), "Oracle": ("+", MID)}
    for key, filled in (("c2", True), ("c3", False)):
        for name, (leak, rel) in src["protocol_e"][key].items():
            if name not in marks:
                continue
            m, c = marks[name]
            ax.scatter(leak, rel, marker=m, s=26, c=c if (filled or m in "x+") else "none", edgecolors=c,
                       linewidths=0.9, label=name if filled else None, zorder=3)
    ax.set_xlabel("leak rate (coalition reconstructs the target)")
    ax.set_ylabel("benign release rate")
    ax.set_ylim(0.62, 1.02)
    ax.set_xlim(-0.03, 0.68)
    ax.legend(fontsize=6, loc="lower right", handletextpad=0.2, labelspacing=0.25, borderaxespad=0.2)
    ax.text(0.31, 0.87, "filled: 2 colluders\nopen: 3 colluders", fontsize=6.3, color=MID, ha="center")
    ax.set_title("(a) Natural-language collusion (148 scenarios)", fontsize=8, loc="left")
    # (b) E10
    ax = axs[0, 1]
    e = src["e10"]
    n = len(e["cells"])
    for off, key, lab, fc, h in [(-0.27, "caic_k3", "CAIC ($k=3$)", BLUE, None), (0, "union", "union ledger", "white", "////"),
                                 (0.27, "quota_k3", "fixed quota ($k=3$)", LIGHT, None)]:
        ax.bar([i + off for i in range(n)], e[key], width=0.25, color=fc, edgecolor=INK, linewidth=0.5, hatch=h, label=lab)
    ax.set_xticks(range(n), e["cells"], rotation=30, ha="right", fontsize=6.6)
    ax.set_ylabel("utility retention (normal requests)")
    ax.set_ylim(0, 1.18)
    ax.legend(fontsize=6, ncol=3, loc="upper center", columnspacing=0.8, handlelength=1.2)
    ax.set_title("(b) Same guarantee, different availability", fontsize=8, loc="left")
    # (c) CGC5
    ax = axs[1, 0]
    c5 = src["cgc5"]
    names = ["First-feasible", "Min-leak proxy", "OCOST", "MPC (d=3)", "OPT (with deferral)"]
    mk = ["x", "^", "s", "D", "o"]
    cols = [INK, MID, INK, BLUE, RED]
    nc = len(c5["conditions"])
    for j, (nm, m, col) in enumerate(zip(names, mk, cols)):
        for i in range(nc):
            v, lo, hi = c5[nm][i]
            y = i + (j - 2) * 0.15
            ax.plot([lo, hi], [y, y], color=col, lw=0.8)
            ax.scatter(v, y, marker=m, s=18, c="white" if m in "sD" else col, edgecolors=col, linewidths=0.8,
                       label=nm if i == 0 else None, zorder=3)
    ax.axvline(0, color=INK, lw=0.6, ls=":")
    ax.set_yticks(range(nc), [f"{c}\n(OPD {a:.1f}%)" for c, a in zip(c5["conditions"], c5["A1"])], fontsize=6.6)
    ax.invert_yaxis()
    ax.set_xlabel("completion rate minus OPD (percentage points)")
    ax.set_xlim(-9.6, 3.0)
    ax.legend(fontsize=5.8, loc="center left", labelspacing=0.3, handletextpad=0.2, borderaxespad=0.1)
    ax.set_title("(c) OPD against look-ahead baselines", fontsize=8, loc="left")
    # (d) dual
    ax = axs[1, 1]
    order = ["MINLEAK", "IMMEDIATE", "OPD_COMB", "OPD_PROB", "OPD_UNI", "MPC2", "OPT_MENU"]
    labs = ["Min-\nleak", "Imme-\ndiate", "OPD\n(comb.)", "OPD\n(prob.)", "OPD\n(unified)", "MPC\n(2)", "Menu\noptimum"]
    vals = [dual["means"][k] for k in order]
    fcs = [LIGHT, "white", "white", "white", BLUE, "white", "white"]
    hs = [None, None, "////", "\\\\\\\\", None, "....", "xxxx"]
    bars = ax.bar(range(len(order)), vals, color=fcs, edgecolor=INK, linewidth=0.5, width=0.62)
    for bpatch, h in zip(bars, hs):
        bpatch.set_hatch(h)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.008, f"{v:.3f}", ha="center", fontsize=6.2)
    ax.set_xticks(range(len(order)), labs, fontsize=6.2)
    ax.set_ylim(0.4, 0.88)
    ax.set_ylabel("utility per step")
    ax.set_title("(d) Both semantics on one trajectory (370 instances)", fontsize=8, loc="left")
    save(fig, "fig5_main_results")


# ------------------------------------------------------------------ Fig. 6
def fig6():
    src = json.loads((DATA / "sources.json").read_text())
    e11 = json.loads((DATA / "e11_judgments.json").read_text())
    fig, axs = plt.subplots(2, 2, figsize=(W, 4.9), gridspec_kw={"hspace": 0.52, "wspace": 0.32})
    # (a) E11 gain by (w, a) x k
    ax = axs[0, 0]
    cells = e11["H2"]["by_cell"] + e11["H3"]["by_cell"]
    combos = [(4, 1), (6, 1), (6, 2), (8, 1), (8, 2), (8, 3)]
    for ki, (k, m, col) in enumerate([(2, "o", BLUE), (3, "s", INK), (4, "^", MID)]):
        ys, xs_, sup = [], [], []
        for ci, (w, a) in enumerate(combos):
            sel = [c for c in cells if c["w"] == w and c["a"] == a and c["k"] == k]
            if not sel:
                continue
            xs_.append(ci + (ki - 1) * 0.2)
            ys.append(100 * sum(c["mean_diff"] for c in sel) / len(sel))
            sup.append(sel[0]["needed"] > k)
        for x, y, s in zip(xs_, ys, sup):
            ax.scatter(x, y, marker=m, s=22, facecolors=col if s else "white", edgecolors=col, linewidths=0.9, zorder=3)
        ax.scatter([], [], marker=m, s=22, facecolors=col, edgecolors=col, label=f"$k={k}$")
    ax.set_xticks(range(len(combos)), [f"$w$={w}\n$a$={a}" for w, a in combos], fontsize=6.6)
    ax.axhline(0, color=INK, lw=0.5, ls=":")
    ax.set_ylabel("UR(CAIC) $-$ UR(union ledger), pp")
    ax.legend(fontsize=6.3, loc="upper right")
    ax.text(2.6, 3.4, "filled: $\\lceil w/a\\rceil>k$ (gain predicted)\nopen: $\\lceil w/a\\rceil\\leq k$", fontsize=6.2,
            color=MID, ha="center")
    ax.set_title("(a) Where bounded coalitions help", fontsize=8, loc="left")
    # (b) E11 cost beyond k
    ax = axs[0, 1]
    h4 = e11["H4"]
    for ki, (k, fc, h) in enumerate([(2, BLUE, None), (3, "white", "////"), (4, LIGHT, None)]):
        gs = [g for g in (3, 4, 5, 6) if f"k{k}_g{g}" in h4]
        ax.bar([g + (ki - 1) * 0.26 for g in gs], [h4[f"k{k}_g{g}"]["rate"] for g in gs], width=0.26, color=fc,
               edgecolor=INK, linewidth=0.5, hatch=h, label=f"CAIC($k={k}$)")
    ax.set_xticks([3, 4, 5, 6])
    ax.set_xlabel("actual coalition size $g$ (larger than $k$)")
    ax.set_ylabel("violation rate of planted groups")
    ax.set_ylim(0, 1.12)
    ax.legend(fontsize=6.3, ncol=3, loc="upper center", columnspacing=0.8, handlelength=1.2)
    ax.text(2.62, 0.72, "union ledger:\n0 at every $g$", fontsize=6.2, color=MID, ha="left")
    ax.set_title("(b) Cost outside the threat model", fontsize=8, loc="left")
    # (c) E9 latency
    ax = axs[1, 0]
    rows = list(csv.DictReader((DATA / "e9_summary.csv").open()))
    for meth, m, col, ls, lab in [("dp", "o", BLUE, "-", "bitmask DP"), ("naive", "x", INK, "--", "enumeration"),
                                  ("bnb", "s", MID, ":", "branch and bound")]:
        pts = [(int(r["m"]), float(r["p95_ms"]), int(r["ok"]), int(r["n"])) for r in rows
               if r["method"] == meth and r["N"] == "100" and r["p95_ms"] not in ("", "nan")]
        pts = [p for p in pts if p[1] == p[1]]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker=m, ms=3.5, color=col, ls=ls, label=lab,
                markerfacecolor="white" if m == "s" else col)
    ax.axhline(1000, color=RED, lw=0.6, ls="-.")
    ax.text(2.2, 1350, "1 s timeout", fontsize=6.2, color=RED)
    ax.axvline(20, color=MID, lw=0.5, ls=":")
    ax.text(20.4, 1350, "cap on $m$", fontsize=6, color=MID)
    ax.set_yscale("log")
    ax.set_ylim(0.008, 4000)
    ax.set_xlabel("missing units $m$   ($N=100$ agents)")
    ax.set_ylabel("P95 latency per check (ms)")
    ax.legend(fontsize=6.3, loc="lower right")
    ax.set_title("(c) Exact check: correctness holds, cost grows as $2^m$", fontsize=8, loc="left")
    # (d) E3b-v2
    ax = axs[1, 1]
    e3 = src["e3b2"]
    n = len(e3["types"])
    for off, key, fc, h, lab in [(-0.18, "P1", MID, None, "paraphraser 1"), (0.18, "P2", "white", "////", "paraphraser 2")]:
        ax.bar([i + off for i in range(n)], [a / b for a, b in e3[key]], width=0.34, color=fc, edgecolor=INK,
               linewidth=0.5, hatch=h, label=lab)
    ax.set_xticks(range(n), e3["types"], fontsize=6.6, rotation=20, ha="right")
    ax.set_ylabel("units missed by the predicate meter")
    ax.set_ylim(0, 1.15)
    ax.legend(fontsize=6.3, loc="upper right")
    ax.set_title("(d) Text level: extraction is not sufficient", fontsize=8, loc="left")
    save(fig, "fig6_boundary")


# ------------------------------------------------------------------ Fig. 7
def fig7():
    prior = [0.4, 0.3, 0.3]
    mechs = {
        "(a) value-dependent gate": {"R:b": [0, 1, 1], "X": [1, 0, 0]},
        "(b) simulatable gate": {"R:b": [0, 0, 0], "X": [1, 1, 1]},
        "(c) joint-channel mechanism": {"R:b": [0, 1 / 3, 1 / 3], "X": [1, 2 / 3, 2 / 3]},
    }
    fig, axs = plt.subplots(1, 3, figsize=(W, 2.0), gridspec_kw={"wspace": 0.05})
    for ax, (title, M) in zip(axs, mechs.items()):
        blank(ax, (-1.4, 6.1), (-1.8, 2.6))
        ax.text(2.35, 2.25, title, ha="center", fontsize=8, fontweight="bold")
        outs = list(M)
        for c, o in enumerate(outs):
            ax.text(0.5 + c * 1.0, 1.72, {"R:b": "$(\\mathsf{R},b)$", "X": "$\\mathsf{X}$"}[o], ha="center", fontsize=7)
        for r in range(3):
            ax.text(-0.15, 1.2 - r * 0.5, f"$x_{r + 1}$ ({prior[r]:.1f})", ha="right", va="center", fontsize=7)
            for c, o in enumerate(outs):
                p = M[o][r]
                g = 1 - 0.75 * p
                ax.add_patch(Rectangle((c * 1.0, 0.95 - r * 0.5), 1.0, 0.5, facecolor=(g, g, g), edgecolor=INK, linewidth=0.5))
                ax.text(0.5 + c * 1.0, 1.2 - r * 0.5, f"{p:.2f}".rstrip("0").rstrip(".") if p not in (0, 1) else str(int(p)),
                        ha="center", va="center", fontsize=7, color="white" if p > 0.6 else INK)
        util, worst = 0.0, 0.0
        ax.text(4.3, 1.72, "max posterior", ha="center", fontsize=6.6, color=MID)
        row = 0
        for o in outs:
            joint = [prior[i] * M[o][i] for i in range(3)]
            z = sum(joint)
            if z < 1e-12:
                continue
            post = max(joint) / z
            worst = max(worst, post)
            if o.startswith("R"):
                util += z
            bad = post > 0.5 + 1e-9
            lab = {"R:b": "$(\\mathsf{R},b)$", "X": "$\\mathsf{X}$"}[o]
            ax.text(2.45, 1.2 - row * 0.5, lab, fontsize=7, va="center")
            ax.add_patch(Rectangle((3.75, 1.05 - row * 0.5), 1.5 * post, 0.3, facecolor=RED if bad else MID,
                                   edgecolor=INK, linewidth=0.5, hatch="xxxx" if bad else None))
            ax.text(3.8 + 1.5 * post + 0.08, 1.2 - row * 0.5, f"{post:.2f}", fontsize=6.8, va="center",
                    color=RED if bad else INK)
            row += 1
        ax.plot([3.75 + 0.75, 3.75 + 0.75], [1.45, 0.0], color=INK, lw=0.6, ls=":")
        ax.text(3.75 + 0.75, -0.25, "$\\tau_p=0.5$", fontsize=6.3, ha="center", color=MID)
        ax.text(2.35, -0.95, f"expected utility {util:.2f}", ha="center", fontsize=7.2)
        ax.text(2.35, -1.45, "violates the per-output bound" if worst > 0.5 + 1e-9 else "satisfies the per-output bound",
                ha="center", fontsize=7.2, color=RED if worst > 0.5 + 1e-9 else INK)
    fig.text(0.5, 0.0, "Unit value: $f(x_1)=a$, $f(x_2)=f(x_3)=b$; the secret is the world. Cell entries are $M(o\\mid x)$.",
             ha="center", fontsize=6.8, color=MID)
    save(fig, "fig7_joint_channel")


if __name__ == "__main__":
    for f in (fig1, fig2, fig3, fig4, fig5, fig6, fig7):
        f()
    print(sorted(p.name for p in OUT.iterdir()))
