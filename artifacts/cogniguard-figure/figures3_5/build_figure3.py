#!/usr/bin/env python3
"""Figure 3 from main3.pdf §5.1: exact CAIC on one touched witness."""
from math import comb, log10
from fig_style import (
    BLUE, GREY, GRID, INK, RED, box, dot, draw, group, init, line, math, panel,
    save, straight_arrow, text,
)

MASKS = (0b100, 0b001, 0b101, 0b010)
STATE = {
    0: (633, 409), 4: (500, 329), 2: (633, 329), 1: (766, 329),
    6: (500, 248), 5: (633, 248), 3: (766, 248), 7: (633, 167),
}


def min_helpers():
    count = [0] + [len(MASKS)+1]*7
    for mask in MASKS:
        for source in range(7, -1, -1):
            dest = source | mask
            count[dest] = min(count[dest], count[source]+1)
    return count


def holdings():
    panel(31, 92, "a", "Holdings on missing units")
    math(33, 131, "𝑀 = 𝑊 ∖ (𝐾₁ ∪ 𝑅)", size=22)
    text(35, 170, "Other recipients", size=18, color=GREY)
    for x, n in zip((155, 210, 265), "₂₃₄"):
        math(x, 206, "𝑢"+n, size=23, anchor="middle")
    text(342, 204, "Mask", size=18, anchor="middle", color=GREY)
    for i, mask in enumerate(MASKS, 2):
        y = 201+48*(i-1)
        bits = f"{mask:03b}"
        math(73, y+7, "𝑎"+"₂₃₄₅"[i-2], size=23, anchor="middle", color=BLUE if i >= 4 else INK)
        for x, bit in zip((155, 210, 265), bits):
            box(x-18, y-17, 36, 31, fill="#333b42" if bit=="1" else "#fff",
                stroke="#717c84", radius=0, sw=1.02)
        text(342, y+6, bits, size=20, anchor="middle", weight=560 if i >= 4 else 420)
    text(35, 431, "Read each row from left to right", size=18, color=GREY)


def lattice():
    panel(449, 92, "b", "Minimum-helper dynamic program")
    math(452, 126, "ℎ[𝐵 ∪ 𝑏] ← min{ℎ[𝐵 ∪ 𝑏], ℎ[𝐵] + 1}", size=19.5)
    highlighted = {(0, 5), (5, 7)}
    for a, (x1, y1) in STATE.items():
        for b, (x2, y2) in STATE.items():
            if b != a and a & b == a and (b ^ a).bit_count()==1 and (a,b) not in highlighted:
                straight_arrow(x1, y1-16, x2, y2+16, color="#b1bac0", width=1.03, head=5)
    # A two-bit relaxation skips the one-bit rank without touching its node.
    draw("M616 392C590 385 568 369 568 346V277Q568 248 584 248",
         stroke="#fff", sw=6)
    draw("M616 392C590 385 568 369 568 346V277Q568 248 584 248",
         stroke=BLUE, sw=2.3)
    straight_arrow(574, 248, 587, 248, color=BLUE, width=2.2, head=8)
    straight_arrow(633, 231, 633, 184, color=BLUE, width=2.3, head=8)
    for bits, count in enumerate(min_helpers()):
        x,y = STATE[bits]
        accent = bits in (0,5,7)
        box(x-45, y-16, 90, 32, fill="#fff", stroke=BLUE if accent else "#87939b",
            radius=2, sw=1.7 if accent else 1.02)
        text(x-34, y+6, f"{bits:03b}", size=19, weight=610 if accent else 470)
        line(x+14, y-10, x+14, y+10, GRID, sw=1)
        math(x+28, y+7, str(count), size=20, color=BLUE if accent else INK, anchor="middle")
    text(565, 377, "a₄ adds 101", size=18, anchor="end", color=BLUE)
    text(649, 209, "a₅ adds 010", size=18, color=BLUE)
    text(451, 449, "Node  subset mask | minimum helpers", size=18, color=GREY)


def chart():
    panel(915, 92, "c", "Analytic work per witness")
    x0, x1, y0, y1 = 963, 1374, 430, 155
    def px(n):
        return x0 + (log10(n)-log10(8))/(log10(1024)-log10(8))*(x1-x0)
    def py(value):
        return y0-log10(value)/22*(y0-y1)
    for n in (10, 100, 1000):
        x = px(n)
        line(x, y1, x, y0, "#e1e5e8", sw=.85)
        text(x, y0+24, str(n), size=17, anchor="middle", color=GREY)
    for exp in (0, 4, 8, 12, 16, 20):
        yy = py(10**exp)
        line(x0, yy, x1, yy, "#e1e5e8", sw=.85)
        text(x0-9, yy+6, "10"+str(exp).translate(str.maketrans("0123456789","⁰¹²³⁴⁵⁶⁷⁸⁹")), size=17, anchor="end", color=GREY)
    line(x0, y1, x0, y0, "#6b767e")
    line(x0, y0, x1, y0, "#6b767e")
    text(x0, 132, "Enumeration", size=18, weight=565)
    text(1170, 132, "DP upper bound", size=18, weight=565, color=BLUE)
    text(x1, 478, "Recipients N", size=18, anchor="end", color=GREY)

    patterns = ("2 4", "8 4", None)
    for i, (k, m) in enumerate(zip((2,4,8), (8,12,16))):
        pattern = patterns[i]
        for kind, color, x in (("enum", INK, 963), ("dp", BLUE, 1170)):
            lx = x+i*68
            line(lx, 149, lx+19, 149, color, sw=1.8, dash=pattern)
            text(lx+23, 154, str(k if kind=="enum" else m), size=15.5, color=color)
            steps = []
            for n in (8, 16, 32, 64, 128, 256, 512, 1024):
                cost = sum(comb(n-1, j) for j in range(k)) if kind=="enum" else min(n-1,2**m-1)*2**m
                steps.append((px(n),py(cost)))
            path = "M" + "L".join(f"{x:g} {y:g}" for x,y in steps)
            draw(path, stroke=color, sw=1.85, dash=pattern)
    text(1074, 132, "(k)", size=17, color=GREY)
    text(1299, 132, "(m)", size=17, color=GREY)


def build():
    init(1416, 538, "CAIC exact decision on one witness",
         "Holdings yield bitmasks. The highlighted path covers the missing units with two helpers. An analytic comparison shows the scaling of helper enumeration and the DP upper bound.",
         "CogniGuard main3.pdf Section 5.1, Algorithm 1 and Figure 3.")
    math(31, 33, "𝑅 = {𝑢₁}   ·   𝑊 = {𝑢₁, 𝑢₂, 𝑢₃, 𝑢₄}   ·   𝑀 = {𝑢₂, 𝑢₃, 𝑢₄}", size=23)
    line(31, 51, 1379, 51, GRID)
    line(420, 75, 420, 472, GRID, sw=.9)
    line(889, 75, 889, 472, GRID, sw=.9)
    holdings()
    lattice()
    chart()
    line(31, 492, 1379, 492, GRID)
    text(31, 522, "Two helpers cover M. The smallest violating coalition has three recipients, including a₁.", size=20)
    text(950, 522, "k = 2  Allow", size=20, weight=610, color=BLUE)
    text(1170, 522, "k ≥ 3  Refuse", size=20, weight=610, color=RED)
    assert min_helpers() == [0,1,1,2,1,1,2,2]
    save("figure3_caic")


if __name__ == "__main__":
    build()
