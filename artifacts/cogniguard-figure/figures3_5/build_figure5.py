#!/usr/bin/env python3
"""Figure 5 from main3.pdf §7: exact posterior risks and certification."""
from fractions import Fraction as F
from fig_style import (
    BLUE, GREY, GRID, INK, RED, box, dot, draw, group, init, line, math, panel,
    save, straight_arrow, text,
)

REFUSE = (F(0),)*5
MB = (F(7,10), F(7,10), F(0), F(28,85), F(28,85))
STITCH = (F(0), F(0), F(0), *MB[3:])
CHANNELS = (REFUSE, MB, STITCH, REFUSE)
CELL_A = (0,1,2)
CELL_B = (3,4)
ALL = (*CELL_A, *CELL_B)
VIEW = {"i": ALL, "ij|A": CELL_A, "ij|B": CELL_B}
TAU = F(17,50)


def posterior(channel, view, event):
    support = VIEW[view]
    weights = [channel[i] if event == "D" else 1-channel[i] for i in support]
    denominator = sum(weights)
    return tuple(w/denominator for w in weights) if denominator else ()


def channel_symbol(x, y, cell, *, size=24):
    math(x, y, "𝑀", size=size)
    math(x+size*.78, y+4, cell, size=size*.61)


def channel_matrices():
    panel(32, 56, "a", "From certified pieces to the executed channel")
    text(32, 88, "Channel probability for degraded answer (D) and refusal (X)", size=18, color=GREY)
    specs = ((116, "A", "Certified for A"), (259, "B", "Certified for B"),
             (402, "𝑀′", "Executed stitch"), (545, "Repair", "Requester-measurable"))
    for index, ((x, title, detail), channel) in enumerate(zip(specs, CHANNELS)):
        if index in (0,1):
            channel_symbol(x+41, 128, title)
        elif index==2:
            math(x+56, 128, title, size=24, anchor="middle", color=RED)
        else:
            text(x+56, 128, title, size=22, weight=550, anchor="middle", color=BLUE)
        text(x+56, 152, detail, size=16.7, anchor="middle", color=RED if index==2 else GREY)
        bx = x+56
        for cx, v in ((bx-28, "D"), (bx+28, "X")):
            text(cx, 179, v, size=18, anchor="middle", weight=575)
        for row, rate in enumerate(channel):
            yy = 190+31*row
            for j, value in enumerate((rate,1-rate)):
                cx = x+j*56
                shade = round(255 - 55*float(value))
                fill = f"#{shade:02x}{shade:02x}{shade:02x}"
                box(cx, yy, 56, 31, fill=fill, stroke="#ccd1d4", sw=.85, radius=0)
                text(cx+28, yy+21, str(value), size=17.5, anchor="middle", color=INK)
        if index==2:
            box(x-2, 188, 116, 159, stroke=RED, fill="none", radius=0, sw=1.5)
    for row, zz in enumerate("₁₂₃₄₅"):
        math(82, 211+31*row, "𝑠"+zz, size=20, anchor="middle")
    for name, y, height in (("A",190,93),("B",283,62)):
        draw(f"M64 {y}h-6v{height}h6", stroke=BLUE, sw=1.4)
        text(40, y+height/2+6, name, size=18, weight=590, color=BLUE)
    for x in (116,259,402,545):
        line(x, 283, x+112, 283, "#777e83", sw=1.1)
    text(33, 377, "The partner knows which cell contains the secret. The requester does not.", size=18, color=GREY)


def posterior_plot():
    panel(739, 56, "b", "What the requester infers from D")
    text(741, 88, "Posterior probability by secret value", size=18, color=GREY)
    base, top, x0, x1 = 330, 126, 801, 1365
    def py(value):
        return base-float(value)*(base-top)/.6
    for q in (0,.2,.4,.6):
        y = py(q)
        line(x0, y, x1, y, "#dfe3e5", sw=.95)
        text(x0-13, y+6, f"{q:.1f}", size=17, anchor="end", color=GREY)
    line(x0, top, x0, base, "#68747c")
    line(x0, base, x1, base, "#68747c")
    dashed = py(TAU)
    line(x0, dashed, x1, dashed, RED, sw=1.45, dash="6 4")
    text(1062, dashed-8, "Threshold 0.34", size=17.5, color=RED, anchor="middle")
    original = posterior(MB, "i", "D")
    stitched = posterior(STITCH, "i", "D")
    assert original == (F(17,50), F(17,50), F(0), F(4,25), F(4,25))
    assert stitched == (F(0),F(0),F(0),F(1,2),F(1,2))
    for i, (q, r) in enumerate(zip(original, stitched)):
        x = 857+i*99
        for shift, val, fill, edge in ((-29, q, "#fff", BLUE),(3, r, "#a45349", RED)):
            if val:
                box(x+shift, py(val), 24, base-py(val), fill=fill, stroke=edge, sw=1.35, radius=0)
        math(x, base+24, "𝑠"+"₁₂₃₄₅"[i], size=21, anchor="middle")
    text(1251, py(.5)-8, "0.50", size=19, weight=590, color=RED, anchor="middle")
    for x, fill, edge, label in ((809,"#fff",BLUE,"Channel B in all worlds"),(1088,"#a45349",RED,"Stitched M′ as executed")):
        box(x, 364, 17, 15, fill=fill, stroke=edge, radius=0, sw=1.35)
        text(x+25, 377, label, size=18)


def margins():
    panel(32, 449, "c", "Exact margins across protected views")
    math(34, 478, "𝑉(posterior) − max{𝜏ᵥ, 𝑉(prior)}", size=20)
    lo, hi = -.24, .18
    axis = lambda m: 275+(float(m)-lo)/(hi-lo)*391
    xzero = axis(0)
    box(xzero, 501, 666-xzero, 331, fill="#f7efed", radius=0)
    line(xzero, 501, xzero, 833, "#80868c", sw=1.15, dash="4 3")
    text(667, 519, "Violation", size=17.2, color=RED, anchor="end", weight=570)
    rows = (
        (0, "A", (("i","X"),("ij|A","X"))),
        (1, "B", (("i","D"),("i","X"),("ij|B","D"),("ij|B","X"))),
        (2, "Stitched M′", (("i","D"),("i","X"),("ij|A","X"),("ij|B","D"),("ij|B","X"))),
        (3, "Repair", (("i","X"),("ij|A","X"),("ij|B","X"))),
    )
    y = 528
    positives = []
    for index, name, checks in rows:
        if index < 2:
            channel_symbol(34, y+5, name, size=18)
        else:
            text(34, y+5, name, size=18, weight=560)
        for view, event in checks:
            p = posterior(CHANNELS[index], view, event)
            assert p
            margin = max(p)-max(TAU, F(1,len(VIEW[view])))
            if margin > 0:
                positives.append((name,view,event,margin))
            xx = axis(margin)
            text(145, y+6, f"{view}  ·  {event}", size=16.8, color=RED if margin>0 else GREY)
            line(min(xzero,xx), y, max(xzero,xx), y, "#c1c8cb" if margin<=0 else RED, sw=1.1)
            if margin > 0:
                draw(f"M{xx} {y-5}l5 5-5 5-5-5Z", fill=RED)
                text(xx-9, y-6, "+0.16", size=17, color=RED, anchor="end", weight=580)
            else:
                dot(xx, y, 4.4, INK if margin==0 else "#fff", INK, 1.3)
            y += 20.5
        line(33, y-8, 666, y-8, "#dce1e3", sw=.85)
        y += 7
    assert positives == [("Stitched M′","i","D",F(4,25))]
    for n in (-.2,-.1,0,.1):
        x = axis(n)
        line(x, 833, x, 839, "#68747c")
        text(x, 858, f"{n:g}", size=16.8, anchor="middle", color=GREY)
    line(275, 833, 666, 833, "#68747c")
    text(35, 884, "Filled circles: tight constraints. Open circles: strictly below the limit.", size=17.2, color=GREY)


def step(x, y, w, label, detail, accent=INK):
    box(x,y,w,46, fill="#fff", stroke="#99a5ac", sw=1.05, radius=2)
    text(x+w/2,y+19,label,size=17.8,weight=600,anchor="middle",color=accent)
    text(x+w/2,y+37,detail,size=15.8,anchor="middle",color=GREY)


def lanes():
    panel(738, 449, "d", "Certification and execution by role")
    text(740, 478, "Handoffs from an LP candidate to a certified operator.", size=18, color=GREY)
    columns = ((740,944,"LP solver"),(954,1160,"Exact certifier"),(1170,1379,"Menu and runtime"))
    for left,right,name in columns:
        box(left, 497, right-left, 294, fill="#f4f6f7", stroke="#dce1e3", sw=1, radius=0)
        text((left+right)/2, 520, name, size=18, anchor="middle", weight=585)
        line(left, 531, right, 531, GRID, sw=1)
    step(758, 546, 171, "Solve LP", "Floating-point candidate")
    step(968, 546, 179, "Rationalise and check", "Both safety semantics", BLUE)
    straight_arrow(930, 568, 966, 568, color=BLUE, width=1.65, head=7)

    step(758, 640, 171, "Tighten and re-solve", "One retry")
    draw("M1016 592V619H842V637", stroke=RED, sw=1.4)
    straight_arrow(842, 623, 842, 638, color=RED, width=1.45, head=7)
    text(851, 611, "3,053 failed first check", size=16.9, color=RED)
    step(968, 640, 179, "Re-certify", "Against true thresholds", BLUE)
    straight_arrow(930, 663, 966, 663, color=BLUE, width=1.55, head=7)

    step(1183, 640, 184, "Admit to safe menu", "Selection follows", BLUE)
    draw("M1104 593V602H1272V638", stroke=BLUE, sw=1.4)
    straight_arrow(1272, 622, 1272, 638, color=BLUE, width=1.5, head=7)
    text(1170, 594, "Pass", size=16.2, color=BLUE)
    straight_arrow(1148, 662, 1181, 662, color=BLUE, width=1.5, head=7)
    text(1150, 705, "3,052 repaired", size=16.7, color=BLUE, anchor="end")
    text(972, 753, "1 excluded", size=17, color=RED, weight=570)
    straight_arrow(1015, 687, 1015, 731, color=RED, width=1.5, head=7)
    step(1183, 731, 184, "Execute selected item", "Certified channel only", BLUE)
    straight_arrow(1272, 688, 1272, 729, color=BLUE, width=1.5, head=7)
    text(741, 821, "D1 unified-OPD arm", size=18.5, weight=580)
    text(741, 849, "479,645 menu items certified · 0.64% first-pass failures", size=17.5)
    text(741, 877, "Exact audit: 557,555 branches · 6 views · 0 violations (zero tolerance)", size=17.5)


def build():
    init(1416, 910, "Probabilistic protection across views",
         "Certified piecewise channels can violate a requester threshold when stitched. Exact posterior plots and margins locate the failure, and three swimlanes show handoffs for numerical certification.",
         "CogniGuard main3.pdf Section 7, Algorithm 3 and Figure 5. D1 counts from the unified-OPD arm.")
    line(711, 27, 711, 395, GRID)
    line(32, 403, 1380, 403, GRID)
    line(711, 424, 711, 891, GRID)
    channel_matrices()
    posterior_plot()
    margins()
    lanes()
    save("figure5_protection")


if __name__ == "__main__":
    build()
