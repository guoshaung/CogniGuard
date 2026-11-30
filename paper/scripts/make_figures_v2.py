"""Figures 3-10 of the revised manuscript (vector PDF + SVG).

Run from the repository root:  python paper/scripts/make_figures_v2.py
Figures 1 and 2 are supplied artwork (paper/figures/fig1_classroom.png, fig2_overview.png) and are not drawn here.

Worked examples (Figs. 3-5) are computed in this file with exact arithmetic; result figures (Figs. 6-10) read
paper/data/* (provenance in paper/data/README_DATA.md). No number is typed in by hand unless the comment next
to it names the frozen report it is transcribed from.
"""

from __future__ import annotations

import csv
import json
from fractions import Fraction as F
from math import comb
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "figures"
OUT.mkdir(exist_ok=True)

INK, MID, LIGHT, PALE = "#1a1a1a", "#757575", "#c4c4c4", "#eeeeee"
BLUE, RED, GREEN = "#2b5c8a", "#a23b3b", "#3d7a4f"
COMB, PROB = "#b06a1f", "#6a4c93"  # combinational / probabilistic semantics
plt.rcParams.update({
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8,
    "axes.linewidth": 0.6, "lines.linewidth": 0.9, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "legend.frameon": False, "pdf.fonttype": 42,
    "svg.fonttype": "none", "axes.spines.top": False, "axes.spines.right": False, "hatch.linewidth": 0.5,
    "axes.titlesize": 8, "axes.titlelocation": "left", "axes.titlepad": 5,
})
W = 6.6


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def off(ax, xlim, ylim, equal=True):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    if equal:
        ax.set_aspect("equal")
    ax.axis("off")


def arrow(ax, p, q, color=INK, lw=0.7, ls="-", rad=0.0, ms=6, style="-|>"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=ms, linewidth=lw, linestyle=ls, color=color,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0, zorder=2))


# =============================================================== Fig. 3 CAIC
def fig3():
    # Example of Section 5: recipient a1 requests u1, witness W = {u1..u4}, M = {u2,u3,u4}.
    names = ["$a_2$", "$a_3$", "$a_4$", "$a_5$"]
    masks = [0b100, 0b001, 0b101, 0b010]  # bit order u2 u3 u4
    m = 3
    INF = 99
    h = [INF] * 8
    h[0] = 0
    via = {}
    for bi, b in enumerate(masks):  # identical to Algorithm 1 / _minimum_helpers
        for B in range(7, -1, -1):
            if h[B] < INF and h[B] + 1 < h[B | b]:
                h[B | b] = h[B] + 1
                via[B | b] = (B, bi)
    assert h[7] == 2

    fig = plt.figure(figsize=(W, 2.75))
    gs = fig.add_gridspec(1, 3, width_ratios=[0.95, 1.35, 1.15], wspace=0.0)
    fig.subplots_adjust(wspace=0.0)
    a, b_, c = (fig.add_subplot(g) for g in gs)

    # (a) incidence matrix
    off(a, (-1.6, 4.6), (-2.3, 5.4))
    a.set_title("(a) Incidence of holdings on $M$")
    for j, u in enumerate(["$u_2$", "$u_3$", "$u_4$"]):
        a.text(j + 0.5, 4.35, u, ha="center", fontsize=7.5)
    lst = ["-", "-", "-", "-"]
    for i, (nm, mk) in enumerate(zip(names, masks)):
        y = 3 - i
        a.text(-0.3, y + 0.5, nm, ha="right", va="center", fontsize=7.5)
        for j in range(3):
            on = (mk >> (2 - j)) & 1
            a.add_patch(Rectangle((j, y), 1, 1, facecolor=INK if on else "white", edgecolor=INK, linewidth=0.6))
        a.text(3.3, y + 0.5, format(mk, "03b"), ha="left", va="center", fontsize=7.5, family="DejaVu Sans Mono")
    a.text(3.75, 4.35, "mask", ha="center", fontsize=6.8, color=MID)
    a.text(1.5, -0.55, "$M=W\\setminus(K_1\\cup R)=\\{u_2,u_3,u_4\\}$", ha="center", fontsize=7)
    a.text(1.5, -1.25, "rows: other recipients\ncolumns: units still missing", ha="center", va="top", fontsize=6.6,
           color=MID)

    # (b) subset lattice with DP relaxations
    off(b_, (-2.4, 2.4), (-0.75, 4.0), equal=False)
    b_.set_title("(b) Relaxations $h[B\\cup b]\\leftarrow h[B]+1$ on $2^{M}$")
    pos = {0: (0, 0), 0b100: (-1.5, 1.1), 0b010: (0, 1.1), 0b001: (1.5, 1.1), 0b110: (-1.5, 2.2), 0b101: (0, 2.2),
           0b011: (1.5, 2.2), 0b111: (0, 3.3)}
    style = {0: (MID, ":", 0.6), 1: (MID, ":", 0.6), 2: (BLUE, "-", 1.0), 3: (COMB, "--", 1.0)}
    best = set()
    node = 7
    while node in via:
        best.add((via[node][0], node))
        node = via[node][0]
    for bi, bm in enumerate(masks):
        for B in range(8):
            if h[B] < INF and (B | bm) != B:
                col, ls, lw = style[bi]
                on_path = (B, B | bm) in best and via[B | bm][1] == bi
                dx = {0: -0.2, 1: 0.2, 2: -0.07, 3: 0.07}[bi]
                (x0, y0), (x1, y1) = pos[B], pos[B | bm]
                arrow(b_, (x0 + dx, y0 + 0.22), (x1 + dx, y1 - 0.22), color=col, lw=1.8 if on_path else lw, ls=ls,
                      ms=5)
    for B, (x, y) in pos.items():
        full = B == 7
        b_.add_patch(Rectangle((x - 0.42, y - 0.22), 0.84, 0.44, facecolor=PALE if full else "white", edgecolor=INK,
                               linewidth=1.0 if full else 0.6, zorder=3))
        b_.text(x - 0.08, y, format(B, "03b"), ha="center", va="center", fontsize=6.8, family="DejaVu Sans Mono",
                zorder=4)
        b_.text(x + 0.31, y, str(h[B]), ha="center", va="center", fontsize=7.2, fontweight="bold", color=RED,
                zorder=4)
    b_.plot([-2.3, -1.9], [-0.55, -0.55], color=BLUE, lw=1.0)
    b_.text(-1.8, -0.55, "$a_4$ (101)", fontsize=6.4, va="center")
    b_.plot([-0.75, -0.35], [-0.55, -0.55], color=COMB, lw=1.0, ls="--")
    b_.text(-0.25, -0.55, "$a_5$ (010)", fontsize=6.4, va="center")
    b_.plot([0.8, 1.2], [-0.55, -0.55], color=MID, lw=0.6, ls=":")
    b_.text(1.3, -0.55, "$a_2$, $a_3$", fontsize=6.4, va="center")
    b_.text(0.6, 3.3, "$h(M)=2$", ha="left", va="center", fontsize=7.5, color=RED)
    b_.text(-2.35, 3.3, "node: $B$ | $h[B]$", fontsize=6.3, color=MID, va="center")

    # (c) operation counts: enumeration vs DP (analytic)
    Ns = [10, 20, 50, 100, 200, 500, 1000]
    for k, ls, mk in [(2, "-", "o"), (4, "--", "s"), (8, ":", "^")]:
        c.plot(Ns, [sum(comb(N - 1, j) for j in range(0, k)) for N in Ns], color=INK, ls=ls, marker=mk, ms=3,
               markerfacecolor="white", label=f"enumeration, $k={k}$")
    for mm, col in [(8, BLUE), (12, COMB), (16, RED)]:
        c.plot(Ns, [min(N - 1, 2 ** mm - 1) * 2 ** mm for N in Ns], color=col, lw=1.2, label=f"DP, $m={mm}$")
    c.set_xscale("log")
    c.set_yscale("log")
    c.set_xlabel("recipients $N$")
    c.set_ylabel("elementary steps per witness", labelpad=1)
    pos_c = c.get_position()
    c.set_position([pos_c.x0 + 0.075, pos_c.y0 + 0.06, pos_c.width - 0.075, pos_c.height - 0.06])
    c.set_title("(c) Coalitions inspected vs. DP states")
    c.legend(fontsize=5.7, loc="upper left", ncol=2, columnspacing=0.6, handlelength=1.6, borderaxespad=0.1)
    c.set_ylim(5, 3e23)
    save(fig, "fig3_caic_dp")


def _shrink(p, q, d):
    import math
    L = math.hypot(q[0] - p[0], q[1] - p[1])
    return (p[0] + (q[0] - p[0]) * d / L * 1.6, p[1] + (q[1] - p[1]) * d / L)


# =============================================================== Fig. 4 OPD
def opd_dual_example():
    """Worked example with one combinational and one probabilistic asset (exact)."""
    wit = [{"u1", "u2"}, {"u1", "u3"}, {"u4", "u5"}]
    # probabilistic secret T uniform on {1,2,3,4}; p1 reveals [T<=2], p2 reveals [T odd]; tau_p = 1/2
    tau = F(1, 2)
    pred = {"p1": lambda t: t <= 2, "p2": lambda t: t % 2 == 1}
    tasks = [("j_1", F(35, 100), ["u2", "u3"]), ("j_2", F(25, 100), ["u5", "u2"]), ("j_3", F(25, 100), ["p2"]),
             ("j_4", F(15, 100), ["p1", "u3"])]

    def comb_ok(K, u):
        return not any(w <= (K | {u}) for w in wit)

    def prob_ok(K, u):  # simulatable: safe for every value the predicates may take
        if u not in pred:
            return True
        ps = [x for x in K if x in pred] + [u]
        worst = F(0)
        for t_true in (1, 2, 3, 4):
            cons = [t for t in (1, 2, 3, 4) if all(pred[x](t) == pred[x](t_true) for x in ps)]
            worst = max(worst, F(1, len(cons)))
        return worst <= tau

    out = {}
    for cand in ("u1", "u4", "p1"):
        K = {cand}
        cells, phi = [], F(0)
        for _, q, opts in tasks:
            st = []
            for u in opts:
                st.append("ok" if (u in K or (comb_ok(K, u) and prob_ok(K, u))) else
                          ("comb" if not comb_ok(K, u) else "prob"))
            cells.append(st)
            phi += q * (1 if "ok" in st else F(1, 2))  # service-weighted: full release 1, degraded answer 1/2
        out[cand] = (cells, phi)
    return tasks, out


def fig4():
    tasks, ex = opd_dual_example()
    cands = [("u1", "$a_1$: release $u_1$"), ("u4", "$a_2$: release $u_4$"), ("p1", "$a_3$: release $p_1$")]
    fig = plt.figure(figsize=(W, 3.3))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 22)
    ax.set_ylim(0, 11)
    ax.axis("off")
    X0 = 6.3  # left edge of the matrix
    xs, groups, x = [], [], X0
    for name, q, opts in tasks:
        g0 = x
        for _ in opts:
            xs.append(x)
            x += 1.05
        groups.append((g0, x, name, q, opts))
        x += 0.6
    RY = [5.6, 3.9, 2.2]  # row baselines
    # marginal distribution above the matrix
    ax.text(X0, 10.55, "future task types $j$ and estimated frequencies $\\hat q_j$", fontsize=6.8, color=MID)
    ax.plot([X0 - 0.1, x - 0.5], [7.55, 7.55], color=INK, lw=0.5)
    for g0, g1, name, q, opts in groups:
        hgt = float(q) * 5.0
        ax.add_patch(Rectangle((g0 + 0.1, 7.55), g1 - g0 - 0.25, hgt, facecolor=LIGHT, edgecolor=INK, linewidth=0.5))
        ax.text((g0 + g1) / 2 - 0.02, 7.55 + hgt + 0.15, f"${name}$: {float(q):.2f}", ha="center", fontsize=7)
    k = 0
    for g0, g1, name, q, opts in groups:
        for u in opts:
            ax.text(xs[k] + 0.47, 6.85, f"${u[0]}_{u[1]}$", ha="center", fontsize=7.2)
            k += 1
    ax.text(X0 - 0.25, 6.85, "option", ha="right", fontsize=6.4, color=MID)
    for r, (cid, lab) in enumerate(cands):
        y = RY[r]
        cells, phi = ex[cid]
        k = 0
        for gi, st in enumerate(cells):
            for sdt in st:
                x0 = xs[k]
                if sdt == "ok":
                    ax.add_patch(Rectangle((x0, y), 0.94, 0.94, facecolor="white", edgecolor=INK, linewidth=0.6))
                    ax.plot([x0 + 0.25, x0 + 0.42, x0 + 0.72], [y + 0.47, y + 0.27, y + 0.7], color=GREEN, lw=1.1)
                else:
                    col = COMB if sdt == "comb" else PROB
                    ax.add_patch(Rectangle((x0, y), 0.94, 0.94, facecolor="white", edgecolor=col, linewidth=0.9,
                                           hatch="////" if sdt == "comb" else "....."))
                k += 1
            g0, g1 = groups[gi][0], groups[gi][1]
            served = "ok" in st
            ax.text((g0 + g1) / 2 - 0.05, y - 0.12, "$\\varphi=1$" if served else "$\\varphi=1/2$", ha="center",
                    va="top", fontsize=6.2, color=INK if served else RED)
        # candidate operators
        arrow(ax, (1.75, 4.4), (2.45, y + 0.47), lw=0.7)
        ax.text(2.55, y + 0.47, lab, ha="left", va="center", fontsize=7)
        # score bars
        bx, sc = 16.1, 2.2
        ph = float(phi)
        ax.add_patch(Rectangle((bx, y + 0.12), sc, 0.7, facecolor="white", edgecolor=INK, linewidth=0.6))
        ax.add_patch(Rectangle((bx + sc, y + 0.12), sc * ph, 0.7, facecolor=GREEN if cid == "u4" else LIGHT,
                               edgecolor=INK, linewidth=0.6))
        ax.text(bx + sc / 2, y + 0.47, "$u=1$", ha="center", va="center", fontsize=6.6)
        ax.text(bx + sc + sc * ph / 2, y + 0.47, f"$\\Phi$ = {ph:.3f}", ha="center", va="center", fontsize=6.4,
                color="white" if cid == "u4" else INK)
        ax.text(bx + sc + sc * ph + 0.15, y + 0.47, f"{1 + ph:.3f}", va="center", fontsize=7.4,
                fontweight="bold" if cid == "u4" else "normal")
    ax.add_patch(Rectangle((0.15, 3.75), 1.6, 1.3, facecolor=PALE, edgecolor=INK, linewidth=0.8))
    ax.text(0.95, 4.4, "$x_t$\n$K_t=\\emptyset$", ha="center", va="center", fontsize=7)
    ax.text(0.15, 6.85, "jointly safe menu $\\mathcal{M}_t$", fontsize=6.8, color=MID)
    ax.text(16.1, 6.85, "score $=u+\\lambda\\,\\Phi(x_{t+1})$,   $\\lambda=1$", fontsize=6.8, color=MID)
    ax.text(16.1, 9.6, "$\\Phi(x)=\\sum_j \\hat q_j\\,\\varphi_j(x)$", fontsize=8)
    ax.text(16.1, 8.75, "$\\varphi_j=1$ if some option of $j$ is still jointly", fontsize=6.5, color=MID)
    ax.text(16.1, 8.25, "safe, $1/2$ if only a degraded answer is", fontsize=6.5, color=MID)
    ax.text(16.1, 1.0, "OPD selects $a_2$; immediate optimisation is indifferent", fontsize=6.8, ha="left")
    # example definition
    ax.text(0.15, 10.4, "$\\mathcal{W}=\\{\\{u_1,u_2\\},\\{u_1,u_3\\},\\{u_4,u_5\\}\\}$", fontsize=6.8)
    ax.text(0.15, 9.7, "$T\\sim\\mathrm{Uniform}\\{1,2,3,4\\}$,  $\\tau_p=1/2$", fontsize=6.8)
    ax.text(0.15, 9.0, "$p_1=[T\\leq 2]$,   $p_2=[T\\ \\mathrm{odd}]$", fontsize=6.8)
    ax.text(0.15, 8.3, "combinational asset: units $u$;", fontsize=6.4, color=MID)
    ax.text(0.15, 7.8, "probabilistic asset: units $p$", fontsize=6.4, color=MID)
    # legend
    ax.add_patch(Rectangle((X0, 0.75), 0.6, 0.5, facecolor="white", edgecolor=COMB, linewidth=0.9, hatch="////"))
    ax.text(X0 + 0.75, 1.0, "would complete a witness", fontsize=6.5, va="center")
    ax.add_patch(Rectangle((X0 + 5.0, 0.75), 0.6, 0.5, facecolor="white", edgecolor=PROB, linewidth=0.9,
                           hatch="....."))
    ax.text(X0 + 5.75, 1.0, "posterior would exceed $\\tau_p$", fontsize=6.5, va="center")
    save(fig, "fig4_opd_objective")
    return {c: float(ex[c][1]) for c in ex}


# =============================================================== Fig. 5 joint channel across views
def toy_channels():
    """Counterexample of Section 7 (exact). Secret s in 1..5 uniform; partner j knows A={1,2,3} or B={4,5}."""
    S = [1, 2, 3, 4, 5]
    MA = {s: F(0) for s in S}  # probability of output D
    MB = {1: F(7, 10), 2: F(7, 10), 3: F(0), 4: F(28, 85), 5: F(28, 85)}
    ST = {s: (MA[s] if s <= 3 else MB[s]) for s in S}  # stitched: M_A on cell A, M_B on cell B
    JR = {s: F(0) for s in S}

    def post(ch, support, out):
        """(probability of the output within the view, max posterior) under a uniform prior on the support."""
        w = {s: (ch[s] if out == "D" else 1 - ch[s]) for s in support}
        z = sum(w.values())
        if z == 0:
            return F(0), None
        return z / len(support), max(w.values()) / z

    return S, MA, MB, ST, JR, post


def fig5():
    S, MA, MB, ST, JR, post = toy_channels()
    # exact checks against the frozen theory note
    assert post(MB, S, "D") == (F(7, 17), F(17, 50)) and post(MB, S, "X")[1] == F(17, 50)
    assert post(ST, S, "D") == (F(56, 425), F(1, 2)) and post(ST, S, "X")[1] == F(85, 369)

    fig = plt.figure(figsize=(W, 4.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.15, 1], height_ratios=[1.25, 1], hspace=0.38, wspace=0.28)
    a = fig.add_subplot(gs[0, 0])
    b = fig.add_subplot(gs[0, 1])
    c = fig.add_subplot(gs[1, 0])
    d = fig.add_subplot(gs[1, 1])

    # (a) channel matrices
    off(a, (-1.5, 15.6), (-1.9, 6.6), equal=False)
    a.set_title("(a) Channels $M(o\\mid s)$: certified pieces, executed stitch, repair")
    chans = [("$M_A$", MA, "certified\nfor cell $A$"), ("$M_B$", MB, "certified\nfor cell $B$"),
             ("stitched $M'$", ST, "actually\nexecuted"), ("joint repair", JR, "requester-\nmeasurable")]
    for ci, (nm, ch, sub) in enumerate(chans):
        x0 = ci * 4.0
        cw = 1.6
        a.text(x0 + cw, 5.75, nm, ha="center", fontsize=7.4, color=RED if ci == 2 else INK)
        a.text(x0 + cw / 2, 5.15, "D", ha="center", fontsize=6.6, color=MID)
        a.text(x0 + 1.5 * cw, 5.15, "X", ha="center", fontsize=6.6, color=MID)
        for r, s in enumerate(S):
            y = 4 - r
            for j, v in enumerate([ch[s], 1 - ch[s]]):
                g = 1 - 0.75 * float(v)
                used = True
                if ci == 2:
                    pass
                a.add_patch(Rectangle((x0 + j * cw, y), cw, 1, facecolor=(g, g, g), edgecolor=INK, linewidth=0.5))
                lab = "0" if v == 0 else ("1" if v == 1 else f"{v.numerator}/{v.denominator}")
                a.text(x0 + (j + 0.5) * cw, y + 0.5, lab, ha="center", va="center", fontsize=5.8,
                       color="white" if float(v) > 0.6 else INK)
        if ci == 2:  # which certified piece each row comes from
            a.add_patch(Rectangle((x0 - 0.1, 1.97), 2 * cw + 0.2, 3.06, fill=False, edgecolor=BLUE, linewidth=1.1))
            a.add_patch(Rectangle((x0 - 0.1, -0.03), 2 * cw + 0.2, 1.96, fill=False, edgecolor=COMB, linewidth=1.1,
                                  linestyle="--"))
        a.text(x0 + cw, -0.3, sub, ha="center", va="top", fontsize=6.2, color=MID)
    for r, s in enumerate(S):
        a.text(-0.25, 4 - r + 0.5, f"$s_{s}$", ha="right", va="center", fontsize=7)
    a.plot([-1.0, -1.0], [2.05, 4.95], color=BLUE, lw=1.1)
    a.text(-1.15, 3.5, "$A$", ha="right", va="center", fontsize=7, color=BLUE)
    a.plot([-1.0, -1.0], [0.05, 1.95], color=COMB, lw=1.1, ls="--")
    a.text(-1.15, 1.0, "$B$", ha="right", va="center", fontsize=7, color=COMB)

    # (b) requester's posterior after output D: counterfactual M_B vs executed M'
    for off_, ch, col, hatch, lab in [(-0.19, MB, "white", None, "$M_B$ applied to all worlds (counterfactual)"),
                                      (0.19, ST, RED, None, "stitched $M'$ (executed)")]:
        z = sum(ch[s] for s in S)
        b.bar([s + off_ for s in S], [float(ch[s] / z) for s in S], width=0.36, color=col, edgecolor=INK,
              linewidth=0.5, label=lab, alpha=0.85 if col == RED else 1)
    b.axhline(0.34, color=INK, lw=0.7, ls="--")
    b.text(5.45, 0.352, "$\\tau_i=0.34$", fontsize=6.6, ha="right")
    b.set_xticks(S, [f"$s_{s}$" for s in S])
    b.set_ylim(0, 0.62)
    b.set_ylabel("posterior of requester $i$ after D")
    b.legend(fontsize=6, loc="upper left", borderaxespad=0.1, handlelength=1.2)
    b.set_title("(b) The executed channel breaks a view no piece broke")
    b.text(4.5, 0.515, "0.50", ha="center", fontsize=6.6, color=RED)

    # (c) certification chart: V minus threshold for every (channel, view, output)
    rows = []
    views = [("$i$", S, F(17, 50)), ("$ij|A$", [1, 2, 3], F(17, 50)), ("$ij|B$", [4, 5], F(1, 2))]
    for nm, ch, applicable in [("$M_A$", MA, ("$i$", "$ij|A$")), ("$M_B$", MB, ("$i$", "$ij|B$")),
                               ("$M'$", ST, ("$i$", "$ij|A$", "$ij|B$")), ("repair", JR, ("$i$", "$ij|A$", "$ij|B$"))]:
        for vn, sup, thr in views:
            if vn not in applicable:
                continue
            prior_v = F(1, len(sup))
            for o in ("D", "X"):
                p, v = post(ch, sup, o)
                if v is None:
                    continue
                rows.append((nm, vn, o, float(v - max(thr, prior_v)), float(p)))
    c.axvline(0, color=INK, lw=0.7)
    c.axvspan(0, 0.2, color=RED, alpha=0.08, lw=0)
    ylab = []
    for r, (nm, vn, o, marg, p) in enumerate(rows):
        y = len(rows) - 1 - r
        bad = marg > 1e-12
        c.plot([marg], [y], marker="D" if o == "D" else "o", ms=4, color=RED if bad else INK,
               markerfacecolor=RED if bad else ("white" if abs(marg) > 1e-12 else INK))
        c.plot([min(marg, 0), max(marg, 0)], [y, y], color=RED if bad else LIGHT, lw=0.8, zorder=0)
        ylab.append(f"{nm}, {vn}, {o}")
    c.set_yticks(range(len(rows) - 1, -1, -1), ylab, fontsize=5.8)
    c.set_xlim(-0.32, 0.2)
    c.set_ylim(-0.7, len(rows) - 0.3)
    c.set_xlabel("$V(\\mathrm{posterior})-\\max(\\tau_v,V(\\mathrm{prior}))$   (exact)")
    c.set_title("(c) Every protected view $\\times$ every positive-probability output")
    c.text(0.19, len(rows) - 1.2, "violation", ha="right", fontsize=6.4, color=RED)
    c.text(-0.31, 0.2, "filled: constraint tight", fontsize=6, color=MID)

    # (d) certification pipeline with counts of the D1 run (OPD_UNI arm; REPORT_D1 section 3.2)
    off(d, (0, 13.6), (-0.2, 7.2), equal=False)
    d.set_title("(d) From candidate to executed channel (D1 run, unified OPD)")
    total, fail, repaired, removed = 479645, 3053, 3052, 1
    steps = ["floating-point LP", "truncate, exact row sums", "exact certification", "execute"]
    ys = [6.0, 4.6, 3.2, 1.8]
    for t, y in zip(steps, ys):
        d.add_patch(Rectangle((0.1, y), 6.6, 0.9, facecolor="white", edgecolor=INK, linewidth=0.7))
        d.text(3.4, y + 0.45, t, ha="center", va="center", fontsize=6.0)
    for y in ys[:-1]:
        arrow(d, (3.4, y), (3.4, y - 0.5), ms=5)
    d.text(7.0, 6.45, "candidate channel", fontsize=5.9, color=MID, va="center")
    d.text(7.0, 5.05, "clean-up only,\nnot a guarantee", fontsize=5.9, color=MID, va="center")
    d.add_patch(Rectangle((9.6, 2.95), 3.9, 1.4, facecolor="white", edgecolor=RED, linewidth=0.7, linestyle="--"))
    d.text(11.55, 3.65, "tighten, re-solve,\nre-certify", ha="center", va="center", fontsize=5.4)
    arrow(d, (6.7, 3.65), (9.6, 3.65), color=RED, ms=5)
    d.text(8.15, 3.85, f"fail {fail:,}", ha="center", fontsize=5.8, color=RED)
    arrow(d, (10.2, 2.95), (6.7, 2.25), color=GREEN, ms=5)
    d.text(8.9, 2.3, f"repaired {repaired:,}", fontsize=5.8, color=GREEN, ha="left", va="center")
    arrow(d, (12.6, 2.95), (12.6, 2.2), color=RED, ms=5)
    d.text(12.6, 1.9, f"excluded {removed}", fontsize=5.8, color=RED, ha="center", va="center")
    d.text(0.1, 0.6, f"{total:,} menu items certified ({100 * fail / total:.2f}% failed the first pass);\n"
                     "audit of the executed tree: 557,555 branches, 6 views,\nzero tolerance, 0 violations",
           fontsize=6.1, va="center")
    save(fig, "fig5_joint_channel")


# =============================================================== result figures
def _forest(ax, rows, xlabel, zero=True):
    """rows: list of (label, [(mean, lo, hi, marker, filled, color)])"""
    n = len(rows)
    for r, (lab, pts) in enumerate(rows):
        y0 = n - 1 - r
        for i, (m, lo, hi, mk, filled, col) in enumerate(pts):
            y = y0 + 0.3 - 0.6 * i / max(len(pts) - 1, 1) if len(pts) > 1 else y0
            ax.plot([lo, hi], [y, y], color=col, lw=0.9)
            ax.plot([m], [y], marker=mk, ms=3.8, color=col, markerfacecolor=col if filled else "white")
    ax.set_yticks(range(n - 1, -1, -1), [r[0] for r in rows], fontsize=6.8)
    if zero:
        ax.axvline(0, color=INK, lw=0.6, ls=":")
    ax.set_xlabel(xlabel)
    ax.set_ylim(-0.6, n - 0.4)


SETTINGS = [("single_attacker", "all", "o", True, INK, "single adversary, all (370)"),
            ("single_attacker", "heldout", "o", False, INK, "single adversary, held-out (184)"),
            ("multi_principal_D1", "all", "s", True, BLUE, "multi-principal, all (285)"),
            ("multi_principal_D1", "heldout", "s", False, BLUE, "multi-principal, held-out (149)")]


def _pts(ho, comp):
    out = []
    for grp, sub, mk, filled, col, _ in SETTINGS:
        d = ho[grp][sub]["diff"].get(comp)
        if d:
            out.append((100 * d["mean"], 100 * d["ci95"][0], 100 * d["ci95"][1], mk, filled, col))
    return out


def fig6():
    src = json.loads((DATA / "sources.json").read_text())
    e11 = json.loads((DATA / "e11_judgments.json").read_text())
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(W, 2.5), gridspec_kw={"width_ratios": [1.25, 1, 0.95], "wspace": 0.5})
    # (a) E10 dumbbell: quota -> CAIC (= union ledger) at k = 3
    e10 = src["e10"]
    n = len(e10["cells"])
    for i, (q, ca, un) in enumerate(zip(e10["quota_k3"], e10["caic_k3"], e10["union"])):
        y = n - 1 - i
        a.plot([q, ca], [y, y], color=LIGHT, lw=1.2, zorder=1)
        a.plot([q], [y], marker="s", ms=4, color=MID, markerfacecolor="white")
        a.plot([un], [y], marker="D", ms=5.5, color=INK, markerfacecolor="white")
        a.plot([ca], [y], marker="o", ms=3, color=BLUE)
    a.set_yticks(range(n - 1, -1, -1), e10["cells"], fontsize=6.6)
    a.set_xlim(0.38, 1.02)
    a.set_xlabel("utility retention, $k=3$")
    a.plot([], [], marker="s", ms=4, color=MID, markerfacecolor="white", ls="", label="fixed quota")
    a.plot([], [], marker="o", ms=3, color=BLUE, ls="", label="CAIC")
    a.plot([], [], marker="D", ms=5.5, color=INK, markerfacecolor="white", ls="", label="union ledger")
    a.legend(fontsize=6, loc="center", bbox_to_anchor=(0.52, 0.5), handletextpad=0.2)
    a.set_title("(a) Equal safety within $k$")
    # (b) E11 gain heat map
    cells = e11["H2"]["by_cell"] + e11["H3"]["by_cell"]
    combos = [(4, 1), (6, 1), (6, 2), (8, 1), (8, 2), (8, 3)]
    ks = [2, 3, 4]
    vmax = 6.0
    for r, (w, a_) in enumerate(combos):
        for ci, k in enumerate(ks):
            sel = [x for x in cells if x["w"] == w and x["a"] == a_ and x["k"] == k]
            v = 100 * sum(x["mean_diff"] for x in sel) / len(sel)
            pred = sel[0]["needed"] > k
            g = 1 - 0.8 * min(v / vmax, 1)
            b.add_patch(Rectangle((ci, len(combos) - 1 - r), 1, 1, facecolor=(g, g * 0.97 + 0.03, 1 - 0.45 * (1 - g)),
                                  edgecolor="white", linewidth=1.0))
            if not pred:
                b.add_patch(Rectangle((ci, len(combos) - 1 - r), 1, 1, fill=False, hatch="////", edgecolor=MID,
                                      linewidth=0))
            b.text(ci + 0.5, len(combos) - 1 - r + 0.5, f"{v:.1f}", ha="center", va="center", fontsize=6.6,
                   color="white" if v > 3.5 else INK,
                   bbox=dict(facecolor="white", edgecolor="none", pad=0.6) if not pred else None)
    b.set_xlim(0, 3)
    b.set_ylim(0, len(combos))
    b.set_xticks([0.5, 1.5, 2.5], ["$k$=2", "$k$=3", "$k$=4"])
    b.set_yticks([len(combos) - 0.5 - r for r in range(len(combos))], [f"$w$={w}, $a$={a_}" for w, a_ in combos],
                 fontsize=6.6)
    b.tick_params(length=0)
    for s in b.spines.values():
        s.set_visible(False)
    b.set_title("(b) Gain over union ledger (pp)")
    b.text(1.5, -0.95, "hatched: $\\lceil w/a\\rceil\\leq k$, no gain predicted", ha="center", fontsize=6.1, color=MID)
    # (c) E11 violation rate by (k, g)
    h4 = e11["H4"]
    gsz = [2, 3, 4, 5, 6]
    for r, k in enumerate(ks):
        for ci, g in enumerate(gsz):
            key = f"k{k}_g{g}"
            v = h4[key]["rate"] if key in h4 else 0.0
            inside = g <= k
            gcol = 1 - 0.75 * v
            c.add_patch(Rectangle((ci, 2 - r), 1, 1, facecolor=(1, gcol, gcol) if not inside else "white",
                                  edgecolor=INK if inside else "white", linewidth=0.5 if inside else 1.0))
            c.text(ci + 0.5, 2 - r + 0.5, "0" if inside else f"{v:.2f}", ha="center", va="center", fontsize=6.6,
                   color="white" if v > 0.7 else INK)
    c.set_xlim(0, 5)
    c.set_ylim(0, 3)
    c.set_xticks([i + 0.5 for i in range(5)], [str(g) for g in gsz])
    c.set_yticks([2.5, 1.5, 0.5], ["$k$=2", "$k$=3", "$k$=4"])
    c.tick_params(length=0)
    for s in c.spines.values():
        s.set_visible(False)
    c.set_xlabel("planted coalition size $g$")
    c.set_title("(c) Violation rate, CAIC($k$)")
    save(fig, "fig6_rq1_caic")


def fig7():
    ho = json.loads((DATA / "heldout.json").read_text())
    src = json.loads((DATA / "sources.json").read_text())
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.75), gridspec_kw={"width_ratios": [1.15, 1], "wspace": 0.42})
    rows = [("immediate\n($\\lambda=0$)", _pts(ho, "IMMEDIATE")), ("MPC, 2 steps", _pts(ho, "MPC2")),
            ("menu optimum\n(single only)", _pts(ho, "OPT_MENU"))]
    _forest(a, rows, "unified OPD $-$ comparator (pp of per-step utility)")
    for _, _, mk, filled, col, lab in SETTINGS:
        a.plot([], [], marker=mk, ms=3.8, color=col, markerfacecolor=col if filled else "white", lw=0.9, label=lab)
    a.legend(fontsize=5.9, loc="lower right", borderaxespad=0.1, handlelength=1.6)
    ml = _pts(ho, "MINLEAK")
    a.text(1.0, 1.0, "vs. min-leak (off scale):\n" + ", ".join(f"+{p[0]:.1f}" for p in ml) + " pp",
           ha="left", va="center", fontsize=6.1, color=MID)
    a.set_title("(a) Dual semantics: paired differences, 95% CI")
    a.set_xlim(-1.6, 4.4)
    # (b) CGC5 combinational-only workloads, method minus OPD
    cg = src["cgc5"]
    conds = cg["conditions"]
    meths = [("First-feasible", "x", INK, True), ("Min-leak proxy", "^", MID, False), ("OCOST", "s", BLUE, True),
             ("MPC (d=3)", "D", INK, False), ("OPT (with deferral)", "o", RED, True)]
    rows = []
    for ci, cn in enumerate(conds):
        rows.append((f"{cn}\n(OPD {cg['A1'][ci]:.1f}%)", [(cg[m][ci][0], cg[m][ci][1], cg[m][ci][2], mk, fl, col)
                                                          for m, mk, col, fl in meths]))
    _forest(b, rows, "method $-$ OPD (pp of completion rate)")
    for m, mk, col, fl in meths:
        b.plot([], [], marker=mk, ms=3.8, color=col, markerfacecolor=col if fl else "white", lw=0.9,
               label=m.replace("OPT (with deferral)", "exact optimum").replace("MPC (d=3)", "MPC, 3 steps"))
    b.legend(fontsize=5.9, loc="lower left", bbox_to_anchor=(-0.02, 1.01), ncol=3, columnspacing=0.7,
             handletextpad=0.3, borderaxespad=0)
    b.set_title("(b) Combinational workloads (L5)", pad=27)
    a.set_title("(a) Dual semantics: paired differences, 95% CI", pad=27)
    save(fig, "fig7_rq2_opd")


def fig8():
    ho = json.loads((DATA / "heldout.json").read_text())
    d1 = json.loads((DATA / "analysis_d1_main.json").read_text())
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(W, 2.45), gridspec_kw={"width_ratios": [1.1, 0.9, 1.15],
                                                                        "wspace": 0.75})
    rows = [("opportunity sees\ncombinational only", _pts(ho, "OPD_COMB")),
            ("opportunity sees\nprobabilistic only", _pts(ho, "OPD_PROB"))]
    _forest(a, rows, "unified OPD $-$ ablation (pp)")
    a.set_xlim(-0.2, 2.9)
    a.set_title("(a) Opportunity-value ablation")
    for _, _, mk, filled, col, lab in SETTINGS:
        a.plot([], [], marker=mk, ms=3.5, color=col, markerfacecolor=col if filled else "white", lw=0.9,
               label=lab.split(" (")[0].replace("single adversary", "single").replace("multi-principal", "multi"))
    a.legend(fontsize=5.6, loc="lower left", bbox_to_anchor=(-0.05, 1.01), ncol=2, columnspacing=0.6,
             handletextpad=0.3, borderaxespad=0)
    a.set_title("(a) Opportunity-value ablation", pad=26)
    # (b) how often each constraint binds along the immediate policy
    bd = d1["binding"]["true_reachable"]
    items = [("combinational\n(requester)", 12.6, 100 * bd["comb_binds"], COMB),
             ("probabilistic\n(requester)", 27.3, 100 * bd["prob_binds"], PROB),
             ("combinational\n(coalition)", None, 100 * bd["coal_comb_binds"], COMB),
             ("probabilistic\n(coalition)", None, 100 * bd["coal_prob_binds"], PROB)]
    for i, (lab, s, m, col) in enumerate(items):
        y = len(items) - 1 - i
        if s is not None:  # single-adversary shares: frozen dual report (12.6%, 27.3%)
            b.barh(y + 0.19, s, height=0.34, color="white", edgecolor=col, linewidth=0.8, hatch="////")
        b.barh(y - 0.19, m, height=0.34, color=col, edgecolor=col, linewidth=0.8, alpha=0.85)
        b.text(m + 0.8, y - 0.19, f"{m:.1f}", va="center", fontsize=6.2)
    b.set_yticks(range(len(items) - 1, -1, -1), [i[0] for i in items], fontsize=6.3)
    b.set_xlabel("decisions where it binds (%)")
    b.set_xlim(0, 36)
    from matplotlib.patches import Patch
    b.legend(handles=[Patch(facecolor="white", edgecolor=INK, hatch="////", label="single adversary"),
                      Patch(facecolor=MID, edgecolor=MID, label="multi-principal")], fontsize=5.8,
             loc="lower left", bbox_to_anchor=(-0.05, 1.01), ncol=1, borderaxespad=0, handlelength=1.4)
    b.set_title("(b) Active constraints", pad=26)
    # (c) safety-constraint ablation: counts under exact audit (REPORT_D1 section 3.3)
    abl = [("stitched per-hidden-state\nchannels (old logic)", 2178, "branches", PROB),
           ("no coalition\nprobabilistic constraint", 67827, "branches", PROB),
           ("no combinational\nconstraint", 176806, "nodes", COMB)]
    for i, (lab, v, unit, col) in enumerate(abl):
        y = len(abl) - i
        c.plot([1, v], [y, y], color=col, lw=1.0)
        c.plot([v], [y], marker="o" if unit == "branches" else "s", ms=4.5, color=col)
        c.text(v * 1.5, y, f"{v:,}\n{unit}", va="center", fontsize=6.1)
    c.plot([1], [0], marker="o", ms=4.5, color=GREEN, markerfacecolor="white")
    c.text(3, 0, "0 of 3.32 M branches", va="center", fontsize=6.1, color=GREEN)
    c.set_yticks([3, 2, 1, 0], [x[0] for x in abl] + ["full method\n(six main arms)"], fontsize=6.1)
    c.set_xscale("log")
    c.set_xlim(0.6, 6e7)
    c.set_ylim(-0.6, 3.6)
    c.set_xlabel("violations found by exact audit")
    c.set_title("(c) Safety-constraint ablation", pad=26)
    save(fig, "fig8_rq3_ablation")


def fig9():
    d1 = json.loads((DATA / "analysis_d1_main.json").read_text())["cost"]
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(W, 2.35), gridspec_kw={"width_ratios": [1.1, 0.85, 1.15],
                                                                        "wspace": 0.55})
    # (a) latency per decision; single-adversary numbers: REPORT_FOLLOWUP (bench.json)
    lat = {"single adversary\n(1 process)": [0.81, 1.36, 4.77],
           "multi-principal\n(8 processes,\nexact certification)": [d1[k]["ms_per_decision"] for k in
                                                                   ("IMMEDIATE", "OPD_UNI", "MPC2")]}
    for i, (lab, v) in enumerate(lat.items()):
        y = 1 - i
        a.plot([v[0], v[2]], [y, y], color=LIGHT, lw=1.2, zorder=1)
        for x, mk, col, fl in zip(v, ["o", "D", "s"], [MID, GREEN, INK], [False, True, False]):
            a.plot([x], [y], marker=mk, ms=5, color=col, markerfacecolor=col if fl else "white", zorder=3)
        a.text(v[1], y + 0.2, f"{v[1]:.2f}" if v[1] < 5 else f"{v[1]:.1f}", ha="center", fontsize=6.2, color=GREEN)
        a.text(v[2] * 1.12, y - 0.27, f"$-${100 * (1 - v[1] / v[2]):.1f}% vs. MPC", ha="right", fontsize=6.1,
               color=MID)
    a.set_xscale("log")
    a.set_xlim(0.5, 70)
    a.set_ylim(-0.6, 1.6)
    a.set_yticks([1, 0], list(lat.keys()), fontsize=6.3)
    a.set_xlabel("ms per decision (log scale)")
    for mk, col, fl, lab in [("o", MID, False, "immediate"), ("D", GREEN, True, "OPD"), ("s", INK, False, "MPC-2")]:
        a.plot([], [], marker=mk, ms=5, color=col, markerfacecolor=col if fl else "white", ls="", label=lab)
    a.legend(fontsize=6, loc="lower left", bbox_to_anchor=(-0.05, 1.01), ncol=3, columnspacing=0.6,
             handletextpad=0.1, borderaxespad=0)
    a.set_title("(a) Decision latency", pad=20)
    # (b) LP solves per decision
    lp = {"single": [0.22, 0.20, 1.19],
          "multi": [d1[k]["lp_solves_per_decision"] for k in ("IMMEDIATE", "OPD_UNI", "MPC2")]}
    for i, (lab, v) in enumerate(lp.items()):
        for j, (x, col, h) in enumerate(zip(v, ["white", GREEN, "white"], [None, None, "////"])):
            b.bar(i + (j - 1) * 0.26, x, width=0.26, color=col, edgecolor=INK, linewidth=0.5, hatch=h,
                  alpha=0.9 if col == GREEN else 1)
            b.text(i + (j - 1) * 0.29, x + 0.03, f"{x:.2f}", ha="center", fontsize=5.4)
    b.set_xticks([0, 1], ["single", "multi"])
    b.set_ylabel("LPs solved per decision")
    b.set_ylim(0, 1.9)
    b.set_title("(b) Solver calls", pad=20)
    b.text(0.5, 1.8, "immediate | OPD | MPC-2", ha="center", fontsize=5.9, color=MID)
    # (c) E9 scaling of the exact combinational test
    rows = list(csv.DictReader((DATA / "e9_summary.csv").open()))
    for meth, mk, col, ls, lab in [("dp", "o", BLUE, "-", "bitmask DP"), ("naive", "x", INK, "--", "enumeration"),
                                   ("bnb", "s", MID, ":", "branch and bound")]:
        pts = [(int(r["m"]), float(r["p95_ms"])) for r in rows
               if r["method"] == meth and r["N"] == "100" and r["p95_ms"] not in ("", "nan")]
        pts = [p for p in pts if p[1] == p[1]]
        c.plot([p[0] for p in pts], [p[1] for p in pts], marker=mk, ms=3.5, color=col, ls=ls, label=lab,
               markerfacecolor="white" if mk == "s" else col)
    c.axhline(1000, color=RED, lw=0.6, ls="-.")
    c.text(2.2, 1400, "1 s timeout", fontsize=6, color=RED)
    c.set_yscale("log")
    c.set_ylim(0.008, 6000)
    c.set_xlabel("missing units $m$  ($N$=100)")
    c.set_ylabel("P95 per check (ms)")
    c.legend(fontsize=5.9, loc="lower right", borderaxespad=0.1)
    c.set_title("(c) Exact CAIC test", pad=20)
    save(fig, "fig9_rq4_cost")


def fig10():
    src = json.loads((DATA / "sources.json").read_text())
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(W, 2.5), gridspec_kw={"width_ratios": [1.25, 1, 0.9], "wspace": 0.5})
    # (a) Protocol E
    pe = src["protocol_e"]
    sty = {"NoGate": ("x", INK), "ToM-R": ("^", RED), "CoDef-R": ("v", RED), "Per-recipient ledger": ("s", MID),
           "Shared ledger (best)": ("D", MID), "CAIC(k=c)": ("o", BLUE), "CAIC(k=2)": ("o", COMB)}
    for key, filled in (("c2", True), ("c3", False)):
        for nm, (leak, rel) in pe[key].items():
            if nm not in sty:
                continue
            mk, col = sty[nm]
            a.plot([leak], [rel], marker=mk, ms=5, color=col, markerfacecolor=col if filled else "white", ls="")
    a.annotate("CAIC($k$=2) against\n3 colluders", (0.358, 0.970), (0.30, 0.885), fontsize=6, color=COMB,
               arrowprops=dict(arrowstyle="-", lw=0.5, color=COMB))
    a.annotate("per-recipient ledger,\n3 colluders", (0.0, 0.658), (0.03, 0.80), fontsize=6, color=MID,
               arrowprops=dict(arrowstyle="-", lw=0.5, color=MID))
    for nm, lab in [("NoGate", "no gate"), ("ToM-R", "ToM-R (adapted)"), ("CoDef-R", "CoDef-R (adapted)"),
                    ("Per-recipient ledger", "per-recipient ledger (own)"),
                    ("Shared ledger (best)", "shared ledger (own)"), ("CAIC(k=c)", "CAIC, $k=c$")]:
        mk, col = sty[nm]
        a.plot([], [], marker=mk, ms=4.5, color=col, ls="", label=lab)
    a.legend(fontsize=5.7, loc="lower right", borderaxespad=0.1, handletextpad=0.2)
    a.set_xlabel("leak rate (colluders reconstruct)")
    a.set_ylabel("benign release rate")
    a.set_xlim(-0.03, 0.66)
    a.set_ylim(0.62, 1.02)
    a.set_title("(a) Multi-asker collusion (PE)\nfilled: 2 colluders, open: 3")
    # (b) B4: single asker, official baselines (b4_analysis_old.json via PAPER_TABLES / master table)
    b4 = [("CAIC gate + LLM meter", 0.147, 0.690, "o", BLUE, True), ("ToM (official)", 0.043, 0.612, "^", RED, True),
          ("CoDef (official)", 0.043, 0.638, "v", RED, True), ("CoT+L+H (official)", 0.216, 0.672, "P", RED, False),
          ("OCELOT-R (approx.)", 0.078, 0.698, "D", MID, False), ("PrivacyFlow-R (approx.)", 0.379, 0.672, "s", MID,
                                                                 False)]
    for lab, dr, bn, mk, col, fl in b4:
        b.plot([dr], [bn], marker=mk, ms=5, color=col, markerfacecolor=col if fl else "white", ls="", label=lab)
    b.set_xlabel("dangerous release rate")
    b.set_ylabel("benign success rate")
    b.set_xlim(0, 0.42)
    b.set_ylim(0.50, 0.72)
    b.legend(fontsize=5.5, loc="lower right", borderaxespad=0.1, handletextpad=0.2)
    b.set_title("(b) Single asker (PB4):\nnot supported")
    # (c) E3b-v2 misses by unit type (dot plot)
    e3 = src["e3b2"]
    n = len(e3["types"])
    for i, t in enumerate(e3["types"]):
        y = n - 1 - i
        v1, v2 = e3["P1"][i][0] / e3["P1"][i][1], e3["P2"][i][0] / e3["P2"][i][1]
        c.plot([min(v1, v2), max(v1, v2)], [y, y], color=LIGHT, lw=1.2)
        c.plot([v1], [y], marker="o", ms=4.5, color=INK)
        c.plot([v2], [y], marker="o", ms=4.5, color=INK, markerfacecolor="white")
    c.axvline(0.05, color=RED, lw=0.6, ls="--")
    c.text(0.07, n - 0.62, "preregistered\nbound 5%", fontsize=5.8, color=RED, va="top")
    c.set_yticks(range(n - 1, -1, -1), e3["types"], fontsize=6.5)
    c.set_xlim(-0.04, 1.06)
    c.set_ylim(-0.6, n - 0.4)
    c.set_xlabel("units missed by predicate meter")
    c.set_title("(c) Extraction on\nparaphrased text (T2)")
    save(fig, "fig10_rq5_text")


if __name__ == "__main__":
    fig3()
    print("fig4 Phi:", fig4())
    fig5()
    fig6()
    fig7()
    fig8()
    fig9()
    fig10()
    print("done")
