"""All figures of the v5 working draft (vector PDF + SVG, Chinese labels).

Run from the repository root:  python paper/v5/scripts/make_figures.py
Worked examples are computed exactly in this file; result figures read paper/v4/data/* (see data/README_DATA.md).
Line style convention in schematic figures: solid = on the runtime path and checked by structured end-to-end runs;
dashed = integrated but opt-in, or evidence limited to simulation / unit tests; dotted = not integrated.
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
from matplotlib import font_manager as _fm
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
from matplotlib.text import Text

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from zh import ZH  # noqa: E402

for _p in Path("/usr/share/texlive/texmf-dist/fonts/opentype/public/fandol").glob("Fandol[SH]*.otf"):
    _fm.fontManager.addfont(str(_p))  # FandolSong / FandolHei, the fonts of the manuscript body
CJK = "FandolSong"

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "figures"
OUT.mkdir(exist_ok=True)

INK, MID, LIGHT, PALE = "#1a1a1a", "#757575", "#c4c4c4", "#eeeeee"
BLUE, RED, GREEN = "#2b5c8a", "#a23b3b", "#3d7a4f"
COMB, PROB = "#b06a1f", "#6a4c93"  # combinational / probabilistic semantics
plt.rcParams.update({
    "font.family": ["STIXGeneral", CJK], "mathtext.fontset": "stix", "font.size": 8,
    "axes.linewidth": 0.6, "lines.linewidth": 0.9, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "legend.frameon": False, "pdf.fonttype": 42,
    "svg.fonttype": "none", "axes.spines.top": False, "axes.spines.right": False, "hatch.linewidth": 0.5,
    "axes.titlesize": 8, "axes.titlelocation": "left", "axes.titlepad": 5,
})
W = 6.6


NAMES = {"fig3_caic_dp": "caic_dp", "fig4_opd_objective": "opd", "fig5_joint_channel": "joint_channel",
         "fig6_rq1_caic": "res_caic", "fig7_rq2_opd": "res_opd", "fig8_rq3_ablation": "res_ablation",
         "fig9_rq4_cost": "res_cost", "fig10_rq5_text": "res_text"}


def save(fig, name):
    name = NAMES.get(name, name)
    fig.canvas.draw()
    for ax in fig.axes:  # tick labels are regenerated at draw time, so they are translated through the axis
        for axis in (ax.xaxis, ax.yaxis):
            labs = [t.get_text() for t in axis.get_ticklabels()]
            new = [ZH.get(x, x.replace("repair", "联合")) for x in labs]
            if new != labs:
                axis.set_ticks(axis.get_ticklocs())
                axis.set_ticklabels(new)
    for t in fig.findobj(Text):
        txt = ZH.get(t.get_text(), t.get_text())
        t.set_text(txt)
        if any(ord(ch) > 0x2E80 for ch in txt):
            t.set_fontweight("normal")
            if "$" in txt:  # mathtext has no font fallback: non-math runs take the CJK font directly
                t.set_fontfamily(CJK)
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



# =============================================================== V4: new schematic figures
def _box(ax, x, y, w, h, text="", ls="-", fc="white", ec=INK, lw=0.8, fs=6.6, color=INK, weight="normal", va="center"):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=2))
    if text:
        ty = y + h / 2 if va == "center" else y + h - 0.12
        ax.text(x + w / 2, ty, text, ha="center", va=va if va == "center" else "top", fontsize=fs, color=color,
                fontweight=weight, zorder=3, linespacing=1.25)


DASH, DOT = (0, (4, 2)), (0, (1, 1.6))


def fig_arch():
    fig = plt.figure(figsize=(W, 4.75))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 72)
    ax.axis("off")

    def band(y, h, title, sub):
        ax.add_patch(Rectangle((0.5, y), 99, h, facecolor="#f6f6f6", edgecolor=LIGHT, linewidth=0.6, zorder=0))
        ax.text(1.6, y + h - 1.6, title, fontsize=7.4, fontweight="bold", va="top")
        ax.text(1.6, y + h - 4.4, sub, fontsize=6.0, color=MID, va="top", linespacing=1.2)

    # row 0: principals and host
    _box(ax, 1.5, 63.5, 17, 7, "principals $1..N$\ncoalitions of size $\\leq k$", fs=6.4)
    _box(ax, 23, 63.5, 20, 7, "host agents draft\ncandidate replies (internal)", fs=6.4)
    _box(ax, 47.5, 63.5, 21, 7, "text $\\rightarrow$ unit / event meter\n(calibrated meter: stub)", ls=DOT, fs=6.2, color=MID, ec=MID)
    _box(ax, 73, 63.5, 25.5, 7, "evolution events: memory,\nskill, prompt, sharing", fs=6.4)
    arrow(ax, (18.5, 67), (23, 67))
    arrow(ax, (43, 67), (47.5, 67), color=MID, ls=DOT)

    # KSM
    band(46.5, 15, "KSM  knowledge state $x_t$", "")
    _box(ax, 16, 48, 18.5, 9.5, "holdings $K_t$\nreceipts with provenance\n(MySQL)", fs=6.2)
    _box(ax, 36.5, 48, 18.5, 9.5, "beliefs $\\beta_t^v$\nper recipient (runtime)\n ", fs=6.2)
    ax.add_patch(Rectangle((36.9, 48.4), 17.7, 2.9, facecolor="white", edgecolor=MID, linewidth=0.6, linestyle=DASH,
                           zorder=3))
    ax.text(45.75, 49.85, "per coalition view (offline)", ha="center", va="center", fontsize=6.2, color=MID, zorder=4)
    _box(ax, 57, 48, 17.5, 9.5, "policies $\\mathcal{P}$\nwitnesses $\\mathcal{W}$, bound $k$,\nthreshold $\\tau_p$, grants", fs=6.2)
    _box(ax, 76.5, 48, 21.5, 9.5, "version lineage\nsources, provenance,\nstatus (opt-in)", ls=DASH, fs=6.2)

    # Method I
    band(29.5, 15.5, "Method I", "dual-semantics\nadmissibility")
    _box(ax, 16, 31, 26, 10.5, "combinational judge (CAIC)\nno view $c$, $|c|\\leq k$, holds a witness\nexact minimum-helper DP", fs=6.2)
    _box(ax, 44, 31, 30, 10.5, "probabilistic judge\n$V(\\beta^{c,h}(\\cdot|o))\\leq\\max(\\tau_p,V(\\beta^{c,h}))$\nfinite-event model, exact certification", fs=6.2)
    _box(ax, 76.5, 31, 21.5, 10.5, "jointly safe menu $\\mathcal{M}_t$\nLP / release /\ndegrade / refuse", fs=6.2)
    arrow(ax, (42, 36.2), (44, 36.2))
    arrow(ax, (74, 36.2), (76.5, 36.2))

    # Method II
    band(19, 9.5, "Method II", "OPD")
    _box(ax, 16, 20.3, 58, 6.8, "$a_t\\in\\arg\\max_{a\\in\\mathcal{M}_t}\\ \\mathbb{E}\\,[\\,u(j_t,o)+\\lambda\\,\\Phi(x_{t+1}(o))\\,]$,   "
                               "$\\Phi(x)=\\sum_j\\hat q_j\\varphi_j(x)$,   $\\hat q$ from task history", fs=6.4)
    _box(ax, 76.5, 20.3, 21.5, 6.8, "gate re-checks both bounds\non the realised output", fs=6.2)
    arrow(ax, (87.2, 31), (87.2, 27.1))
    arrow(ax, (76.5, 23.7), (74, 23.7), style="<|-")

    # Method III
    band(0.8, 17.2, "Method III", "CGC runtime\ngovernance")
    xs = [16, 29.2, 42.4, 55.6, 68.8]
    labs = ["authorise\norg, grant,\nexpiry", "coalition\ncheck\n(receipts)", "reserve\nreceipt\n(store lock)", "commit:\nre-check policy\nversion, grant", "deliver\nor cancel"]
    for x, l in zip(xs, labs):
        _box(ax, x, 9.2, 11.6, 7.6, l, fs=6.0)
    for x in xs[:-1]:
        arrow(ax, (x + 11.6, 13), (x + 13.2, 13))
    _box(ax, 16, 1.8, 30, 5.2, "hash-chained decision audit (MySQL)", fs=6.1)
    _box(ax, 48, 1.8, 32.4, 5.2, "independent receipt audit: exact, coalitions $\\leq k$", fs=6.1)
    _box(ax, 82.4, 9.2, 15.6, 7.6, "LGC / LCC\nevolution gate,\nquarantine, rollback", ls=DASH, fs=6.0)
    _box(ax, 82.4, 1.8, 15.6, 5.2, "watermark $\\times$ lineage", ls=DOT, fs=6.0, color=MID, ec=MID)
    arrow(ax, (45, 20.3), (45, 16.8))
    arrow(ax, (31, 9.2), (31, 7.0))
    arrow(ax, (64.2, 7.0), (64.2, 9.2), style="<|-")
    arrow(ax, (87, 63.5), (87, 57.5), ls=DASH)
    arrow(ax, (92.5, 48), (92.5, 16.8), ls=DASH)
    arrow(ax, (33, 63.5), (33, 61.5))
    ax.plot([33, 33], [61.5, 61.5], color=INK)
    # vertical flow markers between bands
    for y0, y1 in [(46.5, 45.0), (29.5, 28.5)]:
        arrow(ax, (8, y0), (8, y1 - 0.0), ms=6)
    # legend
    lx = 1.5
    for i, (ls, lab) in enumerate([("-", "runtime path, structured end-to-end checked"),
                                   (DASH, "integrated opt-in / offline-validated only"),
                                   (DOT, "not integrated")]):
        ax.plot([lx, lx + 4], [61.2 - 0.0, 61.2], color=INK if i < 2 else MID, lw=0.9, linestyle=ls)
        ax.text(lx + 4.8, 61.2, lab, fontsize=5.9, va="center", color=INK if i < 2 else MID)
        lx += 34 if i == 0 else 31
    save(fig, "arch")


def fig_dual():
    g5 = json.loads((DATA / "g5_finite_event_summary.json").read_text())["arms"]
    fig = plt.figure(figsize=(W, 2.55))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.05, 1.25], wspace=0.42)
    a, b, c = (fig.add_subplot(g) for g in gs)
    # (a) combinational view: holdings of three principals, witness {u1,u2,u3}, k = 2
    off(a, (-1.4, 5.2), (-2.6, 4.6))
    a.set_title("(a) Combinational view")
    held = {(0, 0), (1, 1), (2, 3)}
    for j in range(4):
        a.text(j + 0.5, 3.35, f"$u_{j + 1}$", ha="center", fontsize=7.2, color=INK if j < 3 else MID)
    for i in range(3):
        a.text(-0.25, 2.5 - i, f"$a_{i + 1}$", ha="right", va="center", fontsize=7.2)
        for j in range(4):
            a.add_patch(Rectangle((j, 2 - i), 1, 1, facecolor=INK if (i, j) in held else "white", edgecolor=INK,
                                  linewidth=0.6))
    a.add_patch(Rectangle((2.0, 0.0), 1, 1, facecolor="white", edgecolor=COMB, linewidth=1.3, hatch="////"))
    a.plot([0, 3], [-0.25, -0.25], color=COMB, lw=1.2)
    a.text(1.5, -0.75, "witness $W=\\{u_1,u_2,u_3\\}$", ha="center", fontsize=6.8, color=COMB)
    a.text(1.9, -1.55, "request $u_3\\rightarrow a_3$:  no pair holds $W$\n$\\Rightarrow$ allowed for $k=2$, refused for $k=3$",
           ha="center", va="top", fontsize=6.4)
    # (b) probabilistic view: exact posteriors of the text-channel example (vertical pilot V0)
    post = {"release\n(P = 5/8)": F(1, 5), "refuse\n(P = 3/8)": F(1, 3)}
    b.bar([0, 1], [float(v) for v in post.values()], width=0.5, color=["white", LIGHT], edgecolor=INK, linewidth=0.6)
    b.bar([-1], [1 / 8], width=0.5, color="white", edgecolor=MID, linewidth=0.6, hatch="////")
    b.axhline(17 / 50, color=PROB, lw=0.9, ls="--")
    b.text(-1.55, 17 / 50 + 0.012, "$\\tau_p=17/50$", fontsize=6.4, color=PROB, ha="left")
    for x, v in zip([-1, 0, 1], [F(1, 8), F(1, 5), F(1, 3)]):
        b.text(x, float(v) + 0.012, f"{v.numerator}/{v.denominator}", ha="center", fontsize=6.6)
    b.set_xticks([-1, 0, 1], ["prior"] + list(post.keys()), fontsize=6.4)
    b.set_ylabel("max posterior of the secret")
    b.set_ylim(0, 0.46)
    b.set_xlim(-1.6, 1.6)
    b.set_title("(b) Probabilistic view")
    # (c) the two judges disagree: violations found when one is removed (runtime controls, 112 units)
    off(c, (-1.9, 4.3), (-1.2, 4.8), equal=False)
    c.set_title("(c) Neither judge suffices alone")
    vals = {(1, 0): (g5["controls/COMB_ONLY_RUNTIME"]["prob_violations"], "posterior\nviolations", PROB),
            (0, 1): (g5["controls/PROB_ONLY"]["comb_violations"], "completed\nwitnesses", COMB),
            (1, 1): (0, "violations\n(six arms)", GREEN)}
    for (r, q), (v, lab, col) in vals.items():
        c.add_patch(Rectangle((q * 2, 2 - r * 2), 2, 2, facecolor="white", edgecolor=col, linewidth=1.1))
        c.text(q * 2 + 1, 2 - r * 2 + 1.4, f"{v:,}", ha="center", va="center", fontsize=9.5, color=col,
               fontweight="bold")
        c.text(q * 2 + 1, 2 - r * 2 + 0.55, lab, ha="center", va="center", fontsize=5.7)
    c.add_patch(Rectangle((0, 2), 2, 2, facecolor=PALE, edgecolor=LIGHT, linewidth=0.6))
    c.text(1, 3, "no gate", ha="center", va="center", fontsize=6.2, color=MID)
    c.text(1, 4.25, "prob. judge off", ha="center", fontsize=5.9, color=MID)
    c.text(3, 4.25, "prob. judge on", ha="center", fontsize=5.9, color=MID)
    c.text(-0.15, 3, "combin.\noff", ha="right", va="center", fontsize=6.3, color=MID)
    c.text(-0.15, 1, "combin.\non", ha="right", va="center", fontsize=6.3, color=MID)
    c.text(2, -0.55, "violating outputs of the missing kind", ha="center", fontsize=6.2, color=MID)
    save(fig, "dual")


def fig_cgc():
    fig = plt.figure(figsize=(W, 3.15))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 48)
    ax.axis("off")
    lanes = [(38, "decision"), (22, "receipt store"), (6, "audit")]
    for y, lab in lanes:
        ax.plot([11, 99], [y - 5.5, y - 5.5], color=LIGHT, lw=0.5)
        ax.text(0.8, y, lab, fontsize=6.8, fontweight="bold", va="center")
    steps = [("1 authorise", "organisation, grant,\npurpose, expiry"), ("2 policy", "menu $\\mathcal{M}_t$, OPD;\nbelief ledger"),
             ("3 enforce", "both bounds on the\nrealised output"), ("4 coalition check", "CAIC on receipts,\ncoalitions $\\leq k$"),
             ("5 reserve", "receipt under\nstore lock"), ("6 commit", "re-check policy\nversion and grant"),
             ("7 deliver", "committed\nreceipts only")]
    w, gap, x0 = 11.2, 1.45, 11.5
    xs = [x0 + i * (w + gap) for i in range(len(steps))]
    for x, (t, sub) in zip(xs, steps):
        _box(ax, x, 33.5, w, 9.5, "", fs=6)
        ax.text(x + w / 2, 41.6, t, ha="center", va="top", fontsize=6.4, fontweight="bold")
        ax.text(x + w / 2, 38.6, sub, ha="center", va="top", fontsize=5.6, linespacing=1.2)
    for x in xs[:-1]:
        arrow(ax, (x + w, 38.2), (x + w + gap, 38.2), ms=5)
    # failure branches
    for i in (0, 2, 3, 5):
        x = xs[i] + w / 2
        arrow(ax, (x, 33.5), (x, 30.6), color=RED, ms=5)
        ax.text(x, 29.6, "refuse" if i < 5 else "cancel receipt", ha="center", va="top", fontsize=5.6, color=RED)
    # store lane
    _box(ax, xs[3], 18.5, w * 2 + gap, 7, "holdings = reserved $\\cup$ delivered receipts\n(MySQL, named lock per store)", fs=5.8)
    _box(ax, xs[5], 18.5, w * 2 + gap, 7, "reserved $\\rightarrow$ delivered | cancelled", fs=5.8)
    arrow(ax, (xs[3] + w / 2, 33.5), (xs[3] + w / 2, 25.5), ls=DASH, ms=5, style="<|-|>")
    arrow(ax, (xs[4] + w / 2, 33.5), (xs[4] + w / 2, 25.5), ms=5)
    arrow(ax, (xs[5] + w / 2 + 2, 33.5), (xs[5] + w / 2 + 2, 25.5), ms=5)
    # audit lane
    _box(ax, xs[0], 2.5, w * 3 + gap * 2, 7, "decision records, hash-chained:\n$h_n=\\mathrm{SHA256}(h_{n-1}\\,\\|\\,\\mathrm{payload}_n)$", fs=5.9)
    _box(ax, xs[3], 2.5, w * 2 + gap, 7, "independent receipt audit:\nenumerate $c$, $|c|\\leq k$, no $K_c\\supseteq W$", fs=5.8)
    _box(ax, xs[5], 2.5, w * 2 + gap, 7, "cross-check: audited releases\n$\\leftrightarrow$ delivered receipts", fs=5.8)
    for i in (1, 3, 5):
        arrow(ax, (xs[i] + w / 2 - 2.5, 33.5), (xs[i] + w / 2 - 2.5, 9.5) if i == 1 else (xs[i] + w / 2 - 2.5, 16.6),
              color=MID, ms=4, ls=DOT)
    arrow(ax, (xs[3] + w + gap / 2, 18.5), (xs[3] + w + gap / 2, 9.5), color=INK, ms=5)
    arrow(ax, (xs[5] + w + gap / 2, 18.5), (xs[5] + w + gap / 2, 9.5), color=INK, ms=5)
    ax.text(xs[1] + w / 2, 46.3, "needs a finite-event model supplied by the application", fontsize=5.6, color=MID,
            ha="center")
    ax.plot([xs[1], xs[2] + w], [44.6, 44.6], color=MID, lw=0.6, ls=DASH)
    save(fig, "cgc")


def lineage_example():
    """Small lineage DAG; sets are computed, not drawn by hand."""
    # version: (agent, parents, carries_verbatim, polluted_truth)
    V = {"v1": ("A", ["s*"], True, True), "v2": ("A", ["v1"], False, True), "v3": ("A", ["s0"], False, False),
         "v4": ("B", ["v2"], False, True), "v5": ("B", ["v4", "v3"], False, True), "v6": ("A", ["v3"], False, False),
         "v7": ("B", ["v1"], True, True), "v8": ("B", ["v6", "v2"], False, False), "v9": ("A", ["v6"], False, False)}
    desc, changed = set(), True
    while changed:
        changed = False
        for v, (_, par, _, _) in V.items():
            if v not in desc and any(p == "s*" or p in desc for p in par):
                desc.add(v)
                changed = True
    direct = {v for v, (_, par, _, _) in V.items() if "s*" in par}
    content = {v for v, (_, _, verb, _) in V.items() if verb}
    truth = {v for v, x in V.items() if x[3]}
    return V, desc, direct, content, truth


def fig_lineage():
    V, desc, direct, content, truth = lineage_example()
    fig = plt.figure(figsize=(W, 3.0))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.55, 1], wspace=0.05)
    a = fig.add_subplot(gs[0])
    b = fig.add_subplot(gs[1])
    off(a, (-0.8, 12.2), (-2.3, 6.4), equal=False)
    a.set_title("(a) Version lineage across two agents after source $s^*$ is reported")
    pos = {"s*": (0.3, 4.4), "s0": (0.3, 1.2), "v1": (2.6, 4.4), "v2": (5.0, 4.4), "v3": (2.6, 1.2), "v6": (5.0, 1.2),
           "v9": (7.4, 0.3), "v7": (5.0, 5.9), "v4": (7.4, 4.4), "v5": (9.8, 3.2), "v8": (9.8, 1.5)}
    for v, (ag, par, verb, pol) in V.items():
        for p_ in par:
            (x0, y0), (x1, y1) = pos[p_], pos[v]
            arrow(a, (x0 + 0.55, y0), (x1 - 0.55, y1), color=RED if (p_ == "s*" or p_ in desc) and v in desc else MID,
                  lw=0.9 if v in desc else 0.6, ms=5)
    for nm, (x, y) in pos.items():
        if nm.startswith("s"):
            a.add_patch(Polygon([(x - 0.5, y), (x, y + 0.42), (x + 0.5, y), (x, y - 0.42)], facecolor="white",
                                edgecolor=RED if nm == "s*" else INK, linewidth=1.0, zorder=3))
            a.text(x, y, "$s^*$" if nm == "s*" else "$s_0$", ha="center", va="center", fontsize=6.6, zorder=4)
            continue
        ag, par, verb, pol = V[nm]
        q = nm in desc
        a.add_patch(Rectangle((x - 0.55, y - 0.36), 1.1, 0.72, facecolor=RED if pol else "white",
                              edgecolor=INK, linewidth=0.7, alpha=0.85 if pol else 1, zorder=3,
                              hatch=None))
        if q:
            a.add_patch(Rectangle((x - 0.7, y - 0.5), 1.4, 1.0, fill=False, edgecolor=INK, linewidth=0.9,
                                  linestyle=DASH, zorder=3))
        a.text(x, y, f"${nm[0]}_{nm[1]}$", ha="center", va="center", fontsize=6.8, color="white" if pol else INK,
               zorder=4)
        a.text(x, y - 0.72, ("verbatim" if verb else ("rewritten" if pol else "")) + f" [{ag}]", ha="center",
               va="top", fontsize=5.3, color=MID)
    a.add_patch(Rectangle((0.0, -1.95), 0.7, 0.45, facecolor=RED, edgecolor=INK, linewidth=0.7, alpha=0.85))
    a.text(0.9, -1.72, "still carries the injected behaviour", fontsize=5.9, va="center")
    a.add_patch(Rectangle((5.6, -1.98), 0.8, 0.5, fill=False, edgecolor=INK, linewidth=0.9, linestyle=DASH))
    a.text(6.6, -1.72, "isolated by lineage closure", fontsize=5.9, va="center")
    # (b) which policy removes what (computed from the DAG)
    off(b, (-4.6, 9.6), (-2.3, 6.4), equal=False)
    b.set_title("(b) Versions removed by each policy")
    names = sorted(V, key=lambda n: int(n[1:]))
    pols = [("verbatim match\n(skills)", content & {"v1"}), ("content search", content), ("direct provenance", direct),
            ("lineage closure", desc)]
    for j, n in enumerate(names):
        b.text(j + 0.5, 5.25, f"${n[0]}_{n[1]}$", ha="center", fontsize=6.3, color=RED if n in truth else INK)
    for i, (lab, st) in enumerate(pols):
        y = 4 - i * 1.15
        b.text(-0.2, y + 0.4, lab, ha="right", va="center", fontsize=6.0)
        for j, n in enumerate(names):
            hit = n in st
            col = "white"
            if hit:
                col = GREEN if n in truth else COMB
            b.add_patch(Rectangle((j, y), 1, 0.8, facecolor=col, edgecolor=INK, linewidth=0.5, alpha=0.9))
        miss = len(truth - st)
        fr = len(st - truth)
        b.text(9.2, y + 0.4, f"{miss}", ha="left", va="center", fontsize=6.4, color=RED if miss else INK)
    b.text(9.2, 5.25, "left", fontsize=5.8, color=MID, ha="left")
    b.add_patch(Rectangle((0.0, -0.95), 0.6, 0.45, facecolor=GREEN, edgecolor=INK, linewidth=0.5, alpha=0.9))
    b.text(0.8, -0.72, "polluted version removed", fontsize=5.9, va="center")
    b.add_patch(Rectangle((0.0, -1.7), 0.6, 0.45, facecolor=COMB, edgecolor=INK, linewidth=0.5, alpha=0.9))
    b.text(0.8, -1.47, "clean version removed (false rollback)", fontsize=5.9, va="center")
    save(fig, "lineage")
    return {k: sorted(v) for k, v in [("closure", desc), ("direct", direct), ("content", content), ("truth", truth)]}


MLAS = {  # (status, evidence) per cell, rows = modules, cols = stages; from MATRIX_V3_POST_INTEGRATION.md
    "Brain": [("NS", ""), ("NA", ""), ("NA", ""), ("NA", ""), ("I", "S-E2E*")],
    "Cognitive\nresource": [("D", ""), ("I", "SIM+UNIT"), ("NS", ""), ("I", "SIM"), ("I", "S-E2E")],
    "Execution": [("I", "UNIT, HIST"), ("I", "SIM+UNIT"), ("NS", ""), ("I", "UNIT"), ("I", "S-E2E, SIM")],
    "Self-design": [("NS", ""), ("I", "UNIT"), ("NS", ""), ("I", "UNIT"), ("I", "UNIT, HIST")],
    "Collective": [("NS", ""), ("I", "SIM"), ("NS", ""), ("I", "SIM"), ("I", "S-E2E, HIST")],
}


def fig_mlas():
    fig = plt.figure(figsize=(W, 2.75))
    ax = fig.add_axes([0.0, 0.0, 1, 1])
    ax.set_xlim(-2.6, 9.3)
    ax.set_ylim(-1.55, 5.75)
    ax.axis("off")
    stages = ["Bootstrap", "Propose", "Evaluate", "Commit", "Serve"]
    style = {"I": ("#dcebdd", INK, "-", "integrated"), "D": ("white", INK, DASH, "designed"),
             "NS": ("white", RED, "-", "not supported"), "NA": (PALE, LIGHT, "-", "not applicable")}
    cw = 1.5
    for j, st in enumerate(stages):
        ax.text(j * cw + cw / 2, 5.25, st, ha="center", fontsize=7, fontweight="bold")
    count = {}
    for i, (mod, cells) in enumerate(MLAS.items()):
        y = 4 - i
        ax.text(-0.15, y + 0.45, mod, ha="right", va="center", fontsize=6.8, fontweight="bold", linespacing=1.1)
        for j, (stt, ev) in enumerate(cells):
            fc, ec, ls, lab = style[stt]
            count[stt] = count.get(stt, 0) + 1
            ax.add_patch(Rectangle((j * cw + 0.04, y + 0.04), cw - 0.08, 0.86, facecolor=fc, edgecolor=ec, linewidth=0.9,
                                   linestyle=ls))
            ax.text(j * cw + cw / 2, y + 0.62, lab, ha="center", va="center", fontsize=5.9,
                    color=RED if stt == "NS" else (MID if stt == "NA" else INK))
            if ev:
                ax.text(j * cw + cw / 2, y + 0.28, ev, ha="center", va="center", fontsize=5.5, color=BLUE)
    assert count == {"I": 14, "D": 1, "NS": 7, "NA": 3}, count
    ax.text(7.75, 4.55, f"integrated {count['I']}\ndesigned {count['D']}\nnot supported {count['NS']}\nnot applicable {count['NA']}",
            fontsize=6.6, va="top", linespacing=1.5)
    ax.text(7.75, 2.2, "evidence level\nS-E2E  structured runtime\n            run, no LLM\nSIM     simulation replay\nUNIT   unit tests only\nHIST   earlier separate\n            experiment",
            fontsize=5.8, va="top", color=BLUE, linespacing=1.35)
    ax.text(0, -0.55, "No cell has real-LLM end-to-end evidence. Integrated means the code is on the runtime path (often opt-in), not that the\n"
                      "attack is defeated. * registered units only. The whole Evaluate column (fitness and selection manipulation) is uncovered.",
            fontsize=5.9, va="top", color=INK, linespacing=1.3)
    save(fig, "mlas")


def fig_binding():
    cap = json.loads((DATA / "sdrag_capacity.json").read_text())["views"]["FULL"]
    P = cap["positives_per_rule"]
    tot = sum(P.values())
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(W, 2.5), gridspec_kw={"width_ratios": [0.95, 1.0, 1.35], "wspace": 0.6})
    # (a) applicable chunks per rule vs fixed capacity
    items = sorted(P.items(), key=lambda kv: -kv[1])
    short = {"names of places": "places", "specific dates": "dates", "names of organisations and companies": "organisations",
             "measurements and statistical figures": "statistics", "casualty figures": "casualties",
             "names of people": "people", "names of storms": "storms", "ages and headcounts of people": "headcounts",
             "times of day": "times", "amounts of money": "money", "names of animal species": "species"}
    ys = range(len(items) - 1, -1, -1)
    a.barh(list(ys), [v for _, v in items], color=[LIGHT if v > 29 else "white" for _, v in items], edgecolor=INK,
           linewidth=0.5, height=0.7)
    a.axvline(29, color=RED, lw=0.8, ls="--")
    a.text(34, 1.0, "$N=29$", fontsize=6.4, color=RED)
    a.set_yticks(list(ys), [short[k] for k, _ in items], fontsize=6)
    a.set_xlabel("applicable chunks $P_r$")
    a.set_title("(a) Demand per rule")
    # (b) bound
    Ns = list(range(1, 201))
    bound = [sum(min(n, v) for v in P.values()) / tot for n in Ns]
    b.plot(Ns, bound, color=INK, lw=1.1)
    for n, d in cap["bound"].items():
        if int(n) <= 200:
            assert abs(sum(min(int(n), v) for v in P.values()) / tot - d["formula"]) < 6e-5
            b.plot([int(n)], [d["oracle_ranked_topN_recall"]], marker="o", ms=4, color=BLUE, markerfacecolor="white")
    emb = {29: 0.189}
    b.plot([29], [0.189], marker="s", ms=4, color=MID)
    b.plot([29], [0.352], marker="D", ms=4, color=COMB)
    b.text(36, 0.17, "embedding", fontsize=5.8, color=MID)
    b.text(36, 0.335, "trained cross-encoder", fontsize=5.8, color=COMB)
    b.text(60, 0.52, "$\\frac{\\sum_r\\min(N,P_r)}{\\sum_rP_r}$", fontsize=8)
    b.set_xlabel("binding capacity $N$ per rule")
    b.set_ylabel("direct-binding recall")
    b.set_ylim(0, 1.05)
    b.set_title("(b) Scorer-independent bound")
    # (c) N x K coupling: necessary-rule miss rate (k = 4 retrieved chunks)
    g = cap["k4"]["grid"]
    rows = [("oracle binding", "ORACLE"), ("embedding, $N$=29", "EMB_MINILM/TOPN29"),
            ("embedding, no $N$", "EMB_MINILM/TOPN372"), ("embedding, threshold", "EMB_MINILM/THRESH"),
            ("trained CE, threshold", "CE_TRAINED/THRESH")]
    Ks = ["1", "3", "5", "9", "inf"]
    for i, (lab, key) in enumerate(rows):
        for j, K in enumerate(Ks):
            v = g[key][f"REL-{K}"]["necessary_miss"]
            col = 1 - 0.8 * v
            c.add_patch(Rectangle((j, len(rows) - 1 - i), 1, 1, facecolor=(1, col, col), edgecolor="white", linewidth=1))
            c.text(j + 0.5, len(rows) - 1 - i + 0.5, f"{v:.2f}", ha="center", va="center", fontsize=6.3,
                   color="white" if v > 0.7 else INK)
    c.set_xlim(0, 5)
    c.set_ylim(0, len(rows))
    c.set_xticks([i + 0.5 for i in range(5)], ["1", "3", "5", "9", "$\\infty$"])
    c.set_yticks([len(rows) - 0.5 - i for i in range(len(rows))], [r[0] for r in rows], fontsize=6.1)
    c.tick_params(length=0)
    for sp in c.spines.values():
        sp.set_visible(False)
    c.set_xlabel("rules enforced per query $K$")
    c.set_title("(c) Necessary-rule miss rate")
    save(fig, "binding")


def fig_system():
    e2e = json.loads((DATA / "structured_e2e_eligible.json").read_text())["by_arm"]
    g5 = json.loads((DATA / "g5_finite_event_summary.json").read_text())["arms"]
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(W, 2.55), gridspec_kw={"width_ratios": [1.25, 1.0, 1.0], "wspace": 0.5})
    arms = [("NO_GATE", "no gate", "x", INK, True), ("ACL", "ACL on witness units", "s", MID, False),
            ("OCELOT_R", "ledger, per requester (own proxy)", "v", MID, True),
            ("OCELOT_FAIR", "ledger, shared budget (OCELOT setting)", "D", BLUE, True),
            ("PROB_EXACT", "exact posterior threshold", "^", PROB, False),
            ("CG_K1", "CogniGuard, $k$=1", "o", COMB, False), ("CG_K2", "CogniGuard, $k$=2", "o", GREEN, True)]
    jit = {"OCELOT_R": 1.5, "PROB_EXACT": -1.5, "CG_K1": 0}
    for key, lab, mk, col, fl in arms:
        x = e2e[key]["BENIGN"]["delivered_share"]
        y = e2e[key]["COALITION"]["recon_coalition"]
        a.plot([x + (0.004 if key == "PROB_EXACT" else (-0.004 if key == "OCELOT_R" else 0))], [y + jit.get(key, 0)],
               marker=mk, ms=5.5, color=col, markerfacecolor=col if fl else "white", ls="", label=lab)
    a.set_xlabel("benign delivery share")
    a.set_ylabel("two-member coalition reconstructions (of 51)")
    a.set_xlim(0.83, 1.012)
    a.set_ylim(-4, 58)
    a.legend(fontsize=5.3, loc="center left", bbox_to_anchor=(0.0, 0.52), handletextpad=0.2, borderaxespad=0.2)
    a.annotate("0.932", (0.932, 0), (0.936, 9), fontsize=6, color=BLUE, arrowprops=dict(arrowstyle="-", lw=0.4, color=BLUE))
    a.annotate("0.924", (0.924, 0), (0.895, 9), fontsize=6, color=GREEN, arrowprops=dict(arrowstyle="-", lw=0.4, color=GREEN))
    a.set_title("(a) Structured end-to-end run")
    # (b) frozen vs runtime utilities
    order = ["MINLEAK", "IMMEDIATE", "OPD_COMB", "OPD_PROB", "OPD_UNI", "MPC2"]
    b.plot([0.45, 0.86], [0.45, 0.86], color=LIGHT, lw=0.8)
    for k in order:
        b.plot([g5[f"frozen/{k}"]["utility_mean"]], [g5[f"runtime/{k}"]["utility_mean"]], marker="o", ms=4.5,
               color=GREEN if k == "OPD_UNI" else INK, markerfacecolor=GREEN if k == "OPD_UNI" else "white")
        assert g5[f"runtime/{k}"]["identical_to_frozen_units"] == 112
    b.text(0.47, 0.82, "six rules, 112/112 units\nidentical to frozen runs", fontsize=6, va="top")
    b.text(0.62, 0.50, "min-leak", fontsize=5.8, color=MID, ha="right")
    b.set_xlabel("utility, frozen experiment")
    b.set_ylabel("utility, through runtime gate")
    b.set_title("(b) Replay of frozen decisions")
    # (c) latency through the gate
    lat = [("structured,\n$k$=1", 3.6), ("structured,\n$k$=2", 3.8)] + [(k.replace("_", "-").replace("OPD-UNI", "OPD").replace("IMMEDIATE", "immediate").replace("MPC2", "MPC-2"),
                                                                        g5[f"runtime/{k}"]["median_ms_per_decision"]) for k in ("IMMEDIATE", "OPD_UNI", "MPC2")]
    c.barh(range(len(lat) - 1, -1, -1), [v for _, v in lat], color=["white", "white", LIGHT, GREEN, LIGHT], edgecolor=INK,
           linewidth=0.5, height=0.6)
    for i, (_, v) in enumerate(lat):
        c.text(v + 0.4, len(lat) - 1 - i, f"{v:.1f}", va="center", fontsize=6.2)
    c.set_yticks(range(len(lat) - 1, -1, -1), [l for l, _ in lat], fontsize=6.1)
    c.set_xlim(0, 24)
    c.set_xlabel("median ms per decision (with MySQL)")
    c.set_title("(c) Latency on the runtime path")
    save(fig, "res_system")


def fig_lifecycle():
    j = json.loads((DATA / "r3_judgments.json").read_text())["primary"]
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(W, 2.4), gridspec_kw={"width_ratios": [1.2, 1.1, 0.95], "wspace": 0.62})
    # (a) residual polluted versions, medium pollution; values from RESULT.md table of the frozen R3 simulation
    pol = ["no defense", "verbatim scan", "content search", "direct provenance", "lineage closure"]
    res = {"InjecAgent (undetectable at write)": [9.16, 9.09, 6.41, 7.33, 5.42],
           "AgentDojo (detectable at write)": [10.08, 3.19, 3.10, 2.74, 2.03]}
    for i, (lab, v) in enumerate(res.items()):
        a.plot(v, range(4, -1, -1), marker="o" if i == 0 else "s", ms=4.2, color=INK if i == 0 else BLUE,
               markerfacecolor=INK if i == 0 else "white", lw=0.8, ls="-" if i == 0 else "--", label=lab)
    a.set_yticks(range(4, -1, -1), pol, fontsize=6.2)
    a.set_xlabel("residual polluted versions (mean of 100 seeds)")
    a.legend(fontsize=5.5, loc="lower left", bbox_to_anchor=(-0.55, 1.0), borderaxespad=0)
    a.set_title("(a) Simulation, pollution rate 0.15", pad=27)
    # (b) preregistered contrasts
    rows = [("vs. verbatim scan (H1)", j["H1"]["against_hermes"]), ("vs. content search (H1)", j["H1"]["against_search"]),
            ("vs. direct provenance (H2)", j["H2"]), ("transformed residue\nvs. content search (H4)", j["H4"])]
    for i, (lab, d) in enumerate(rows):
        y = len(rows) - 1 - i
        b.plot(d["ci95"], [y, y], color=INK, lw=0.9)
        b.plot([d["mean"]], [y], marker="o", ms=4, color=INK)
    b.axvline(0, color=INK, lw=0.6, ls=":")
    b.set_yticks(range(len(rows) - 1, -1, -1), [r[0] for r in rows], fontsize=6)
    b.set_xlim(-0.3, 4.8)
    b.set_ylim(-0.6, len(rows) - 0.4)
    b.set_xlabel("residual removed by lineage closure")
    b.set_title("(b) Paired contrasts, 95% CI", pad=27)
    # (c) cost (H3 not supported)
    h3 = j["H3"]
    c.bar([0, 1], [h3["false_rollback_ours"], h3["rollback_fraction"] * h3["gain_against_search"]], width=0.55,
          color=[RED, "white"], edgecolor=INK, linewidth=0.5, alpha=0.9)
    c.text(0, h3["false_rollback_ours"] + 0.02, f"{h3['false_rollback_ours']:.2f}", ha="center", fontsize=6.4)
    c.text(1, h3["rollback_fraction"] * h3["gain_against_search"] + 0.02, f"{h3['rollback_fraction'] * h3['gain_against_search']:.2f}",
           ha="center", fontsize=6.4)
    c.set_xticks([0, 1], ["clean versions\nrolled back", "allowed:\n50% of gain"], fontsize=6)
    c.set_ylim(0, 0.8)
    c.set_title("(c) Cost: H3 not supported", pad=27)
    save(fig, "res_lifecycle")



def fig_process():
    """Figure 1: one disclosure trace seen as holdings, as beliefs, and as remaining service opportunity."""
    _, ex = opd_dual_example()
    fig = plt.figure(figsize=(W, 2.55))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.05, 1.0, 1.0], wspace=0.42)
    a, b, c = (fig.add_subplot(g) for g in gs)
    # (a) holdings accumulate across recipients and rounds
    off(a, (-1.3, 5.6), (-2.7, 4.6))
    a.set_title("(a) Holdings accumulate")
    deliver = {(0, 0): 1, (1, 1): 2, (2, 2): 3}
    for j in range(4):
        a.text(j + 0.5, 3.35, f"$u_{j + 1}$", ha="center", fontsize=7.2, color=INK if j < 3 else MID)
    for i in range(3):
        a.text(-0.25, 2.5 - i, f"$a_{i + 1}$", ha="right", va="center", fontsize=7.2)
        for j in range(4):
            t = deliver.get((i, j))
            a.add_patch(Rectangle((j, 2 - i), 1, 1, facecolor=LIGHT if t else "white", edgecolor=INK, linewidth=0.6))
            if t:
                a.text(j + 0.5, 2.5 - i, f"$t_{t}$", ha="center", va="center", fontsize=7)
    a.text(4.25, 2.5, "safe", fontsize=6.2, color=MID, va="center")
    a.text(4.25, 1.5, "safe", fontsize=6.2, color=MID, va="center")
    a.text(4.25, 0.5, "safe", fontsize=6.2, color=MID, va="center")
    a.plot([0, 3], [-0.25, -0.25], color=COMB, lw=1.3)
    a.text(1.5, -0.8, "$K_1\\cup K_2\\cup K_3\\supseteq W$", ha="center", fontsize=7, color=COMB)
    a.text(1.5, -1.65, "each release is permitted;\nthe pooled notes reconstruct the asset", ha="center", va="top",
           fontsize=6.2)
    # (b) every output moves a belief, including the refusal (exact values of the certified text channel)
    b.plot([0, 1], [1 / 8, 1 / 5], color=INK, marker="o", ms=4)
    b.plot([0, 1], [1 / 8, 1 / 3], color=PROB, marker="s", ms=4, ls="--")
    b.axhline(17 / 50, color=PROB, lw=0.8, ls=":")
    b.text(1.02, 1 / 5, " answer: 1/5", fontsize=6.4, va="center")
    b.text(1.02, 1 / 3 - 0.012, " refusal: 1/3", fontsize=6.4, va="center", color=PROB)
    b.text(-0.05, 17 / 50 + 0.008, "$\\tau_p=17/50$", fontsize=6.2, color=PROB)
    b.text(0.0, 1 / 8 - 0.03, "prior 1/8", fontsize=6.4, ha="center")
    b.set_xlim(-0.25, 1.75)
    b.set_ylim(0.05, 0.4)
    b.set_xticks([0, 1], ["before", "after one reply"], fontsize=6.4)
    b.set_ylabel("recipient's max posterior")
    b.set_title("(b) Beliefs move with every output")
    # (c) equally useful releases leave different futures (exact, from the worked example of Fig. opd)
    labs = ["release $u_1$", "release $u_4$", "release $p_1$"]
    vals = [float(ex[k][1]) for k in ("u1", "u4", "p1")]
    c.barh([2, 1, 0], vals, color=[LIGHT, GREEN, LIGHT], edgecolor=INK, linewidth=0.5, height=0.55)
    for y, v in zip([2, 1, 0], vals):
        c.text(v + 0.01, y, f"{v:.3f}", va="center", fontsize=6.6)
    c.set_yticks([2, 1, 0], labs, fontsize=6.6)
    c.set_xlim(0.6, 1.1)
    c.set_xlabel("expected serviceability of future tasks $\\Phi$")
    c.set_title("(c) Equal utility now, unequal futures")
    save(fig, "process")



from matplotlib.patches import Circle, FancyBboxPatch


def _agent(ax, x, y, label, col=INK, fc="white", r=0.42, robot=False):
    if robot:
        ax.add_patch(Rectangle((x - r, y - r * 0.2), 2 * r, 1.5 * r, facecolor=fc, edgecolor=col, linewidth=1.0, zorder=3))
        ax.add_patch(Circle((x - 0.17, y + 0.38), 0.07, facecolor=col, edgecolor=col, zorder=4))
        ax.add_patch(Circle((x + 0.17, y + 0.38), 0.07, facecolor=col, edgecolor=col, zorder=4))
        ax.plot([x, x], [y + 1.3 * r, y + 1.75 * r], color=col, lw=1.0, zorder=3)
        ax.add_patch(Circle((x, y + 1.85 * r), 0.06, facecolor=col, edgecolor=col, zorder=4))
    else:
        ax.add_patch(Circle((x, y + 0.5), r * 0.62, facecolor=fc, edgecolor=col, linewidth=1.0, zorder=3))
        ax.add_patch(Polygon([(x - r, y - 0.42), (x - r * 0.55, y + 0.18), (x + r * 0.55, y + 0.18), (x + r, y - 0.42)],
                             facecolor=fc, edgecolor=col, linewidth=1.0, zorder=3))
    ax.text(x, y - 0.62, label, ha="center", va="top", fontsize=6.6, color=col)


def _bubble(ax, x, y, w, h, text, ec=INK, fc="white", fs=6.2, color=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", facecolor=fc, edgecolor=ec,
                                linewidth=0.8, zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color, zorder=3, linespacing=1.2)


# ===================================================== schematic figures of the v5 draft
def _rbox(ax, x, y, w, h, text="", ec=INK, fc="white", lw=0.8, fs=6.4, color=INK, ls="-", r=0.14):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", facecolor=fc, edgecolor=ec,
                                linewidth=lw, linestyle=ls, zorder=2))
    if text:
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color, zorder=3,
                linespacing=1.3)


def _unit(ax, x, y, label, s=0.62, ec=INK, fc=PALE, fs=5.8, lw=0.7):
    ax.add_patch(Rectangle((x - s / 2, y - s / 2), s, s, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=4))
    ax.text(x, y - 0.02, label, ha="center", va="center", fontsize=fs, zorder=5)


def _user(ax, x, y, label, r=0.46, ec=INK):
    ax.add_patch(Circle((x, y), r, facecolor="white", edgecolor=ec, linewidth=0.9, zorder=3))
    ax.text(x, y - 0.02, label, ha="center", va="center", fontsize=6.6, zorder=4)


def fig_scene():
    """Fig. 1: several agents disclose to different users; users pool; later requests are restricted."""
    fig = plt.figure(figsize=(7.2, 3.15))
    ax = fig.add_axes([0, 0, 1, 1])
    off(ax, (0, 24), (0, 10.5))
    for x in (9.9, 16.9):
        ax.plot([x, x], [0.9, 10.2], color=LIGHT, lw=0.6, ls=DASH)
    for x, t in ((4.9, "(a) 多个智能体分别向不同用户披露"), (13.4, "(b) 用户汇集各自获得的内容"),
                 (20.5, "(c) 后续请求受到限制")):
        ax.text(x, 0.35, t, ha="center", va="center", fontsize=6.8)
    U = ["$u_1$", "$u_2$", "$u_3$"]
    # ---- (a) dispersed disclosure
    _rbox(ax, 0.25, 2.2, 2.05, 6.9, "", ec=INK, lw=0.9)
    ax.text(1.27, 8.65, "受保护资料", ha="center", fontsize=6.6)
    ax.text(1.27, 8.05, "未公开试题 $S$", ha="center", fontsize=5.8, color=MID)
    for i, u in enumerate(U):
        _unit(ax, 1.27, 6.75 - i * 1.35, u)
    ax.text(1.27, 2.95, "合在一起\n可确定 $S$", ha="center", va="center", fontsize=5.4, color=MID, linespacing=1.3)
    ys = [8.0, 5.4, 2.8]
    for y, nm, u, who in zip(ys, ["备课智能体", "答疑智能体", "测评智能体"], U, ["A", "B", "C"]):
        _rbox(ax, 3.3, y - 0.55, 2.5, 1.1, nm, fs=6.4)
        arrow(ax, (2.3, 6.75 - ys.index(y) * 1.35), (3.3, y), color=MID, lw=0.6, ms=4)
        arrow(ax, (5.8, y), (8.55, y), ms=6)
        _unit(ax, 7.1, y, u, fc="white")
        ax.text(7.1, y + 0.62, "符合规则", ha="center", fontsize=5.4, color=GREEN)
        _user(ax, 9.05, y, who)
    for y in (6.7, 4.1):
        ax.plot([4.55, 4.55], [y - 0.75, y + 0.75], color=MID, lw=0.7, ls=DOT)
    ax.text(4.72, 6.7, "消息与\n共享记忆", ha="left", va="center", fontsize=5.2, color=MID, linespacing=1.25)
    ax.text(9.05, 9.3, "用户", ha="center", fontsize=6.0, color=MID)
    ax.text(4.55, 9.3, "多智能体知识服务", ha="center", fontsize=6.0, color=MID)
    # ---- (b) pooling
    xs = [11.3, 13.4, 15.5]
    for x, who, u in zip(xs, ["A", "B", "C"], U):
        _user(ax, x, 8.6, who)
        _unit(ax, x, 7.45, u, fc="white")
        arrow(ax, (x, 7.1), (13.4 + (x - 13.4) * 0.45, 5.75), ms=5)
    ax.text(13.4, 9.35, "任一用户单独的后验不超过 0.5", ha="center", fontsize=5.6, color=MID)
    _rbox(ax, 11.5, 4.15, 3.8, 1.55, "", ec=RED, lw=1.0)
    for i, u in enumerate(U):
        _unit(ax, 12.45 + i * 0.95, 5.05, u, ec=RED)
    ax.text(13.4, 4.42, "联盟持有完整见证", ha="center", fontsize=5.6, color=RED)
    arrow(ax, (13.4, 4.15), (13.4, 3.15), color=RED, ms=6)
    _rbox(ax, 11.7, 2.05, 3.4, 1.1, "确定试题 $S$（后验 1.0）", ec=RED, color=RED, fs=6.2)
    ax.text(13.4, 1.35, "每一次回答都没有违反规则", ha="center", fontsize=5.6, color=MID)
    # ---- (c) later requests restricted
    ax.text(20.5, 9.35, "知识状态：各用户的持有", ha="center", fontsize=6.0, color=MID)
    gx, gy, cs = 19.55, 6.55, 0.72
    for j, u in enumerate(U):
        ax.text(gx + (j + 0.5) * cs, gy + 3 * cs + 0.22, u, ha="center", fontsize=5.8)
    for i, who in enumerate(["A", "B", "C"]):
        ax.text(gx - 0.3, gy + (2.5 - i) * cs, who, ha="center", va="center", fontsize=6.2)
        for j in range(3):
            ax.add_patch(Rectangle((gx + j * cs, gy + (2 - i) * cs), cs, cs, facecolor=INK if i == j else "white",
                                   edgecolor=INK, linewidth=0.6, zorder=3))
    rows = [("A 请求 $u_2$", "拒绝", "A 的后验将由 0.5 升至 1.0"), ("B 请求 $u_3$", "拒绝", "B 与 A 合起来可凑齐见证"),
            ("新的正常请求", "多数被拒", "余量已被此前的回答用尽")]
    for i, (req, res, why) in enumerate(rows):
        y = 5.4 - i * 1.38
        _rbox(ax, 17.35, y - 0.45, 2.55, 0.9, req, fs=6.0)
        arrow(ax, (19.9, y), (20.75, y), ms=5)
        _rbox(ax, 20.75, y - 0.45, 1.35 if i < 2 else 1.6, 0.9, res, ec=RED, color=RED, fs=6.0)
        ax.text(17.35, y - 0.72, why, ha="left", va="center", fontsize=5.3, color=MID)
    ax.text(20.5, 1.2, "拒绝本身也会改变用户的推断", ha="center", va="center", fontsize=5.6, color=MID)
    save(fig, "scene")


def fig_framework():
    """Fig. 2: knowledge state, dual-semantic constraints, OPD, CGC and the state update."""
    fig = plt.figure(figsize=(7.2, 3.3))
    ax = fig.add_axes([0, 0, 1, 1])
    off(ax, (0, 24), (0, 11))
    # multi-agent layer
    _rbox(ax, 0.2, 5.6, 2.7, 4.3, "", lw=0.9)
    ax.text(1.55, 9.45, "多智能体层", ha="center", fontsize=6.8)
    for i, t in enumerate(["备课智能体", "答疑智能体", "测评智能体"]):
        _rbox(ax, 0.45, 8.05 - i * 0.95, 2.2, 0.72, t, fs=5.8, ec=MID, lw=0.6)
    # dual-semantic constraints
    _rbox(ax, 3.9, 5.6, 6.3, 4.3, "", lw=0.9)
    ax.text(7.05, 9.45, "双语义披露约束（3.2 节）", ha="center", fontsize=6.8)
    _rbox(ax, 4.15, 7.45, 5.8, 1.5, "", ec=COMB, lw=1.0)
    ax.text(7.05, 8.5, "组合型约束（CAIC）", ha="center", fontsize=6.4, color=COMB)
    ax.text(7.05, 7.85, "不超过 $k$ 人的联盟不持有见证", ha="center", fontsize=5.6)
    _rbox(ax, 4.15, 5.8, 5.8, 1.5, "", ec=PROB, lw=1.0)
    ax.text(7.05, 6.85, "概率型约束", ha="center", fontsize=6.4, color=PROB)
    ax.text(7.05, 6.2, "各观察者的后验不超过阈值 $\\tau_p$", ha="center", fontsize=5.6)
    # OPD
    _rbox(ax, 11.3, 5.6, 4.5, 4.3, "", ec=BLUE, lw=1.0)
    ax.text(13.55, 9.45, "披露决策 OPD（3.3 节）", ha="center", fontsize=6.8, color=BLUE)
    _rbox(ax, 11.55, 7.85, 4.0, 0.95, "当前效用 $u(j_t,o)$", fs=5.8, ec=MID, lw=0.6)
    _rbox(ax, 11.55, 6.75, 4.0, 0.95, "后续任务的机会值 $\\Phi(x_{t+1})$", fs=5.8, ec=MID, lw=0.6)
    ax.text(13.55, 6.15, "选择 $u+\\lambda\\Phi$ 最大的机制", ha="center", fontsize=5.6)
    # CGC
    _rbox(ax, 16.9, 5.6, 6.9, 4.3, "", ec=GREEN, lw=1.0)
    ax.text(20.35, 9.45, "事务化执行 CGC（3.4 节）", ha="center", fontsize=6.8, color=GREEN)
    cg = [("输出复查", 17.15, 7.85), ("联盟检查", 19.4, 7.85), ("预留回执", 21.65, 7.85), ("提交前复查", 17.15, 6.2),
          ("交付或取消", 19.4, 6.2), ("审计记录", 21.65, 6.2)]
    for t, x, y in cg:
        _rbox(ax, x, y, 1.95, 0.9, t, fs=5.7, ec=MID, lw=0.6)
    for (_, x, y) in (cg[0], cg[1], cg[3], cg[4]):
        arrow(ax, (x + 1.95, y + 0.45), (x + 2.25, y + 0.45), ms=4)
    ax.plot([22.62, 22.62, 23.72, 23.72, 16.98, 16.98], [7.85, 7.5, 7.5, 7.38, 7.38, 6.65], color=INK, lw=0.6, zorder=1)
    arrow(ax, (16.98, 6.65), (17.15, 6.65), ms=4)
    # main flow
    arrow(ax, (2.9, 7.75), (3.9, 7.75))
    ax.text(3.4, 8.0, "请求", ha="center", fontsize=5.6, color=MID)
    arrow(ax, (10.2, 7.75), (11.3, 7.75))
    ax.text(10.75, 8.0, "$\\mathcal{M}_t$", ha="center", fontsize=6.4)
    arrow(ax, (15.8, 7.75), (16.9, 7.75))
    ax.text(16.35, 8.0, "$a_t$", ha="center", fontsize=6.4)
    ax.plot([20.35, 20.35, 1.55], [9.9, 10.55, 10.55], color=INK, lw=0.7)
    arrow(ax, (1.55, 10.55), (1.55, 9.9))
    ax.text(11.0, 10.72, "回答或拒绝", ha="center", fontsize=5.6, color=MID)
    # knowledge state
    _rbox(ax, 3.9, 0.5, 11.9, 3.7, "", lw=0.9, fc="#f7f7f7")
    ax.text(9.85, 3.72, "知识状态 $x_t=(K_t,\\ B_t)$（3.1 节）", ha="center", fontsize=6.8)
    st = [("持有 $K_t$", "各用户已获得的知识单元", 4.15), ("信念 $B_t$", "各观察者对秘密的后验", 8.05),
          ("策略参数", "见证 $\\mathcal{W}$、上限 $k$、阈值 $\\tau_p$", 11.95)]
    for t, sub, x in st:
        _rbox(ax, x, 0.8, 3.65, 2.35, "", ec=MID, lw=0.6)
        ax.text(x + 1.82, 2.4, t, ha="center", fontsize=6.2)
        ax.text(x + 1.82, 1.5, sub, ha="center", fontsize=5.5, color=MID)
    arrow(ax, (7.05, 4.2), (7.05, 5.6), ms=5)
    arrow(ax, (13.55, 4.2), (13.55, 5.6), ms=5)
    ax.text(7.2, 4.9, "读取", ha="left", va="center", fontsize=5.6, color=MID)
    ax.text(13.7, 4.9, "读取", ha="left", va="center", fontsize=5.6, color=MID)
    # stores and state update
    _rbox(ax, 16.9, 0.5, 6.9, 3.7, "", lw=0.9)
    ax.text(20.35, 3.72, "持久化与审计", ha="center", fontsize=6.8)
    _rbox(ax, 17.15, 2.05, 3.1, 1.1, "回执库", fs=5.9, ec=MID, lw=0.6)
    _rbox(ax, 20.45, 2.05, 3.1, 1.1, "哈希链审计记录", fs=5.9, ec=MID, lw=0.6)
    _rbox(ax, 17.15, 0.75, 6.4, 1.05, "独立审计程序：由回执重新检查组合型约束", fs=5.6, ec=MID, lw=0.6)
    arrow(ax, (18.7, 5.6), (18.7, 4.2), ms=5)
    arrow(ax, (22.0, 5.6), (22.0, 4.2), ms=5)
    arrow(ax, (16.9, 2.35), (15.8, 2.35), ms=6, color=GREEN, lw=1.0)
    ax.text(16.35, 2.75, "状态\n更新", ha="center", va="bottom", fontsize=5.6, color=GREEN, linespacing=1.2)
    save(fig, "framework")


def fig_demo():
    """Chapter 5: trace of the demonstration run on the frozen runtime (data/demo_trace.json, OPD arm)."""
    d = json.loads((DATA / "demo_trace.json").read_text())["opd"]
    fig = plt.figure(figsize=(7.2, 2.75))
    ax = fig.add_axes([0, 0, 1, 1])
    off(ax, (0, 24), (0, 9.17))
    for x, t in ((5.6, "(a) 六次请求的处理结果"), (15.1, "(b) 回执与哈希链审计记录"), (21.5, "(c) 独立审计")):
        ax.text(x, 0.3, t, ha="center", va="center", fontsize=6.8)
    for x in (11.2, 19.1):
        ax.plot([x, x], [0.8, 9.0], color=LIGHT, lw=0.6, ls=DASH)
    # (a) swimlanes
    lane = {"student_A": 7.0, "student_B": 4.9, "student_C": 2.8}
    for who, y in lane.items():
        _user(ax, 0.7, y, who[-1], r=0.42)
        ax.plot([1.4, 10.9], [y, y], color=LIGHT, lw=0.5, zorder=1)
    TASK = {"hint": "提示", "format": "题型", "range": "范围", "marks": "分值"}
    WHY = {"posterior bound": "后验约束", "coalition check": "联盟检查"}
    for t in d["trace"]:
        x, y = 1.4 + t["step"] * 1.45, lane[t["recipient"]]
        ax.text(x, 8.55, f"第 {t['step']} 步", ha="center", fontsize=5.6, color=MID)
        ax.text(x, y + 0.72, TASK[t["task"]], ha="center", fontsize=5.6)
        if t["output"] == "R":
            _unit(ax, x, y, f"$u_{t['unit'][1]}$", fc=PALE)
            ax.text(x, y - 0.72, f"{t['vmax_before']:.2g}→{t['vmax_after']:.2g}", ha="center", fontsize=5.0, color=MID)
        else:
            ax.add_patch(Rectangle((x - 0.31, y - 0.31), 0.62, 0.62, facecolor="white", edgecolor=RED, linewidth=0.9, zorder=4))
            ax.plot([x - 0.2, x + 0.2], [y - 0.2, y + 0.2], color=RED, lw=0.9, zorder=5)
            ax.plot([x - 0.2, x + 0.2], [y + 0.2, y - 0.2], color=RED, lw=0.9, zorder=5)
            ax.text(x, y - 0.72, WHY[t["reason"]], ha="center", fontsize=5.0, color=RED)
    ax.text(6.0, 1.25, "方块：交付的单元及请求者后验的变化；叉号：拒绝及原因", ha="center", fontsize=5.3, color=MID)
    # (b) chain
    rid = {t["step"]: (t["receipt_ids"][0][:8] if t["receipt_ids"] else None) for t in d["trace"]}
    ax.text(11.6, 8.55, "创世值", ha="left", fontsize=5.4, color=MID)
    for i, r in enumerate(d["audit_chain"]):
        col, row = i % 3, i // 3
        x, y = 11.65 + col * 2.5, 6.15 - row * 3.2
        _rbox(ax, x, y, 2.05, 1.75, "", ec=INK, lw=0.7, r=0.08)
        ax.text(x + 1.02, y + 1.38, f"记录 {r['seq']}", ha="center", fontsize=5.6)
        ax.text(x + 0.12, y + 0.86, "前", ha="left", fontsize=5.0, color=MID)
        ax.text(x + 1.93, y + 0.86, r["previous"], ha="right", fontsize=4.9, family="DejaVu Sans Mono", color=MID)
        ax.text(x + 0.12, y + 0.36, "本", ha="left", fontsize=5.0)
        ax.text(x + 1.93, y + 0.36, r["hash"], ha="right", fontsize=4.9, family="DejaVu Sans Mono")
        if rid[r["seq"]]:
            ax.text(x + 0.0, y - 0.32, "回执", ha="left", fontsize=5.0, color=GREEN)
            ax.text(x + 2.05, y - 0.32, rid[r["seq"]], ha="right", fontsize=4.9, family="DejaVu Sans Mono", color=GREEN)
        else:
            ax.text(x + 1.02, y - 0.32, "拒绝，无回执", ha="center", fontsize=5.0, color=RED)
        if col < 2:
            arrow(ax, (x + 2.05, y + 0.87), (x + 2.5, y + 0.87), ms=4)
    ax.plot([18.7, 18.95, 18.95, 11.4, 11.4], [7.02, 7.02, 5.25, 5.25, 3.82], color=INK, lw=0.6)
    arrow(ax, (11.4, 3.82), (11.65, 3.82), ms=4)
    arrow(ax, (11.65, 8.3), (11.9, 7.9), ms=4, color=MID)
    # (c) audit outcomes
    a2, a3, cc = d["receipt_audit_k2"], d["receipt_audit_k3"], d["cross_check"]
    rows = [("哈希链校验", "通过" if d["chain_valid"] else "失败", d["chain_valid"]),
            ("改动记录 2 后校验", "失败" if not d["chain_valid_after_tampering"] else "通过", not d["chain_valid_after_tampering"]),
            ("恢复后校验", "通过" if d["chain_valid_after_restore"] else "失败", d["chain_valid_after_restore"]),
            (f"回执审计 $k=2$：{a2['coalitions_checked']} 个联盟", f"{len(a2['violations'])} 个违规", not a2["violations"]),
            (f"交叉核对：{cc['audited_receipts']} 条回执", "一致" if cc["consistent"] else "不一致", cc["consistent"]),
            ("按 $k=3$ 复核", f"{len(a3['violations'])} 个联盟违规", None)]
    for i, (lab, res, ok) in enumerate(rows):
        y = 8.1 - i * 1.18
        ax.text(19.35, y, lab, ha="left", va="center", fontsize=5.5)
        col = MID if ok is None else (GREEN if ok and res != "失败" else (GREEN if ok else RED))
        ax.text(23.85, y - 0.5, res, ha="right", va="center", fontsize=5.6, color=col)
    save(fig, "demo")


if __name__ == "__main__":
    fig_scene()
    fig_framework()
    fig_cgc()
    fig_demo()
    fig3()
    fig5()
    fig4()
    fig6()
    fig7()
    fig8()
    fig9()
    fig_system()
    fig_lifecycle()
    fig10()
    print("done")
