#!/usr/bin/env python3
"""Compact Figure 5: show the stitched-channel counterexample before certification."""
import build_figure5 as original
from fig_style import vd, box, dot, draw, init, line, math, panel, save, straight_arrow, text

PURPLE, PALE_PURPLE = "#70528a", "#eee7f5"
AMBER, PALE_YELLOW = "#856022", "#fbf0cc"
BLUE, PALE_BLUE = "#375c84", "#e7eff8"
GREY, RULE = "#455159", "#cbd2d5"
INK = "#22292e"


def degradation_table():
    panel(33, 53, "a", "How the executed channel is stitched")
    math(35, 86, "𝑃(𝐷 | 𝑠)      𝑃(𝑋 | 𝑠) = 1 − 𝑃(𝐷 | 𝑠)", size=21, color=GREY)
    columns = (177, 312, 462, 605)
    for i,(x, primary, context) in enumerate(zip(columns, ("A","B","Stitched","Repair"),
                              ("Local channel","Local channel","Executed","Requester-measurable"))):
        if i <= 1:
            original.channel_symbol(x-13, 126, primary, size=22)
        else:
            text(x, 126, primary, size=20, weight=570, anchor="middle", color=AMBER if i == 2 else BLUE)
        text(x, 151, context, size=16.8, color=GREY, anchor="middle")
    box(409, 172, 106, 154, fill=PALE_YELLOW, stroke=AMBER, radius=3, sw=1.25)
    for key, yy, height in (("A",173,91),("B",265,61)):
        box(34, yy, 34, height-2, fill=PALE_PURPLE, stroke=PURPLE, radius=3, sw=1.03)
        text(51, yy+height/2+6, key, color=PURPLE, size=18, weight=600, anchor="middle")
    for i, suffix in enumerate("₁₂₃₄₅"):
        y = 194+30.5*i
        math(95, y, "𝑠"+suffix, size=21, anchor="middle")
        for j, (x, channel) in enumerate(zip(columns, original.CHANNELS)):
            math(x, y, str(channel[i]), color=AMBER if j==2 and i>=3 else INK,
                 size=21, anchor="middle")
    for a,b in ((84,407),(517,669)):
        line(a, 261, b, 261, RULE, sw=1)
    text(35, 361, "The partner knows cell A or B. The requester cannot tell them apart.",
         size=18.5, color=GREY)


def role_sequence():
    panel(734, 449, "d", "Only certified channels can execute")
    roles = ((795,"LP solver"), (1055,"Exact certifier"), (1325,"Menu and runtime"))
    for x, name in roles:
        text(x, 495, name, size=18.8, weight=590, anchor="middle")
        line(x, 511, x, 761, "#aab4ba", sw=1.1, dash="4 4")

    def message(start, end, y, words, color, *, label_x=None):
        straight_arrow(start, y, end, y, color=color, width=1.45, head=8)
        text((start+end)/2 if label_x is None else label_x, y-8, words, size=17.1,
             weight=530, color=color, anchor="middle")
    dot(795, 544, 3.6, INK)
    message(795, 1055, 544, "Floating-point candidate", INK)
    text(1067, 570, "Rationalise and check", size=17.3, color=GREY)
    message(1055, 795, 607, "Re-solve once if check fails", AMBER)
    text(809, 632, "3,053 first-pass failures", size=16.2, color=AMBER)
    message(795, 1055, 665, "Tightened LP candidate", INK)
    box(1048, 680, 14, 82, fill=PALE_BLUE, stroke=BLUE, radius=1, sw=1.1)
    text(1037, 686, "Re-check true thresholds", size=15.9, color=GREY, anchor="end")
    message(1062, 1325, 708, "Certified operator", BLUE)
    text(1339, 738, "Select", size=16.8, color=BLUE)
    text(1339, 757, "and run", size=16.8, color=BLUE)
    text(1068, 737, "3,052 repaired", size=16.2, color=GREY)
    line(1062, 752, 1079, 752, AMBER, sw=1.1)
    draw("M1077 748l8 8m0-8-8 8", stroke=AMBER, sw=1.4)
    text(1091, 759, "1 excluded", size=16.2, color=AMBER)
    # First-pass success and the successful retry converge on the same certified output.
    draw("M1055 574q0 12 11 12h150v110q0 12 13 12", stroke=BLUE, sw=1.15, dash="4 3")
    text(1227, 612, "First-pass", size=15.8, color=BLUE)
    text(1227, 631, "success", size=15.8, color=BLUE)
    line(734, 784, 1380, 784, RULE)
    text(734, 817, "D1, unified OPD · 479,645 menu items certified · 0.64% first-pass failures",
         size=17.2, weight=530)
    text(734, 849, "Exact audit · 557,555 branches, 6 views, 0 violations at zero tolerance",
         size=17.2, color=GREY)


def build():
    init(1416, 910, "Probabilistic protection across views",
         "The upper row isolates the stitched-channel counterexample. The lower row shows exact margins and how solver candidates are certified before execution.",
         "CogniGuard main3.pdf Section 7, Algorithm 3 and Figure 5.")
    line(711, 27, 711, 374, RULE, sw=1)
    line(33, 401, 1380, 401, RULE, sw=1)
    line(711, 424, 711, 889, RULE, sw=1)
    degradation_table()
    original.BLUE, original.RED = PURPLE, AMBER
    start = len(vd.OUT)
    original.posterior_plot()
    original.margins()
    for index in range(start, len(vd.OUT)):
        vd.OUT[index] = vd.OUT[index].replace("#a45349", PALE_YELLOW).replace("#f7efed", PALE_YELLOW)
    role_sequence()
    save("figure5_protection_clean")


if __name__ == "__main__":
    build()
