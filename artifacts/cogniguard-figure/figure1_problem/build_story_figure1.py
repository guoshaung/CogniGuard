#!/usr/bin/env python3
"""Figure 1 alternative: one classroom with two close-ups beneath it."""

from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import build_figure1 as core
import build_redesign as vd
from build_redesign import (
    BLUE, IRIS, JADE, OCHRE, RED, RULE, SECONDARY,
    arrow, balloon, dot, draw, emit, fragment, group, headline,
    line, math, run_fragments, small, status, straight_arrow, text, use,
)

OUTPUT = Path(__file__).with_name("figure1_story.svg")


def classroom():
    with group("shared-classroom", description="One tutor gives different legitimate pieces to different students. A student pair shares notes and completes a witness."):
        headline(41, 47, "A tutoring session", size=27)
        core.sheet(43, 66, scale=.70, colour=OCHRE, note_lines=False)
        use("asset-lock", 51, 79, 27, 29)
        text(96, 85, "Unreleased exam plan", size=20, weight=570)
        math(97, 110, "𝑊 = {𝑢₁, 𝑢₂, 𝑢₃}", size=20)
        small(97, 132, "Topic · format · rubric", size=16.5)

        use("source-page", 43, 206, 38, 48)
        small(45, 271, "Public", size=17.2)
        small(45, 290, "textbook", size=17.2)
        arrow((87, 119), (87, 144, 130, 171, 154, 179), color=OCHRE,
              width=1.6, head=8)
        arrow((83, 225), (102, 211, 132, 197, 156, 196), width=1.5, head=8)
        use("sprite-0", 151, 143, 93, 109.7)
        text(197, 268, "Tutor agent", size=21, weight=570, anchor="middle")

        # Continuous reply route splits into the students' individual observations.
        arrow((247, 189), (363, 171, 581, 193, 677, 189),
              (754, 186, 802, 195, 850, 190), width=1.9, head=0)
        arrow((393, 180), (416, 171, 420, 133, 452, 125), width=1.9, head=8)
        arrow((591, 190), (622, 195, 633, 220, 658, 227), width=1.8, head=8, hook=True)
        arrow((847, 190), (865, 180, 866, 140, 884, 131), width=1.85, head=8)
        small(295, 214, "Replies across several rounds", size=17, color=BLUE)

        balloon(337, 50, 145, "Which topics?", "#f4f8fa")
        balloon(475, 231, 172, "Show a sample?", "#f5f8f6")
        balloon(763, 46, 170, "How is it marked?", "#faf6ed")
        use("sprite-1", 457, 77, 72, 84.96)
        use("sprite-2", 660, 198, 76, 89.68)
        use("sprite-3", 889, 75, 73, 86.14)
        math(478, 177, "𝑎₁", size=21)
        math(696, 301, "𝑎₂", size=21)
        math(893, 177, "𝑎₃", size=21)
        fragment(1, 509, 154, scale=.96)
        run_fragments((2, 3), 924, 153, scale=.94)

        # A single share moves u1 to a3's notes, where the union becomes complete.
        arrow((534, 120), (613, 87, 784, 91, 884, 112), color="#677986",
              width=1.8, head=10, dash=(4.7, 4), hook=True)
        fragment(1, 681, 89, scale=.78)
        small(615, 81, "Share notes", size=16.5, color=SECONDARY)
        arrow((1000, 167), (1065, 166, 1067, 159, 1136, 158), color=SECONDARY,
              width=2.2, head=10)

        math(1050, 56, "(a)", size=25, color=BLUE)
        headline(1088, 56, "Pooling the pieces", size=28)
        small(1050, 86, "Compositional reconstruction", size=19)
        small(1050, 113, "Each student's own replies reveal only part of the plan.", size=17)
        run_fragments((1, 2, 3), 1147, 145, scale=1.14)
        draw("M1147 182v5q0 4 4 4h115q4 0 4-4v-5", stroke=RED, sw=1.3)
        math(1208, 217, "𝑊", size=23, anchor="middle", color=RED)
        straight_arrow(1279, 162, 1330, 162, color=SECONDARY, width=1.8, head=8)
        core.sheet(1339, 126, scale=.96, colour=RED)
        status(1411, 160, False)
        text(1430, 160, "Exam plan", size=19, color=RED, weight=580)
        text(1430, 183, "reconstructed", size=19, color=RED, weight=580)

        arrow((665, 279), (625, 309, 563, 319, 539, 361),
              (523, 379, 528, 390, 509, 402), color=IRIS, width=1.95, head=9, hook=True)
        small(622, 318, "Own replies", size=17, color=IRIS)


def transcript():
    with group("transcript-and-posterior", description="Student a2's successive observations shift the probability of one hypothesis above the stated threshold."):
        math(41, 368, "(b)", size=25, color=BLUE)
        headline(80, 368, "Reading between replies", size=28)
        small(42, 396, "Probabilistic inference from a₂’s own transcript", size=18)

        text(61, 433, "What a₂ observes", size=18, weight=560)
        math(381, 433, "Pr(𝑆 = 𝑠★ | 𝑦₁:ₜᵛ)", size=21, color=IRIS)

        base, width, bottom = 365, 365, 631
        limit = base + width * core.THRESHOLD
        line(limit, 445, limit, bottom, RED, sw=1.25, dash="4 4")
        math(limit+8, 450, "𝜏ₚ = 0.70", size=16.8, color=RED)
        line(base, bottom, base+width, bottom, "#a7b2b8", sw=1.1)
        for fraction, mark in ((0, "0"), (1, "1")):
            xx = base + fraction * width
            line(xx, bottom-3.8, xx, bottom+3.8, "#a7b2b8", sw=1.1)
            small(xx, 652, mark, size=15.5, anchor="middle")

        # Current trajectory: footprints are Bayesian snapshots, connected only in order.
        events = (
            ("Prior", "Before the exchange"),
            ("Answer", "“Use ratios.”"),
            ("Degrade", "“Hints only.”"),
            ("Refuse", "“I can’t say.”"),
        )
        points = [(base + width*p, 468 + 44*i) for i,p in enumerate(core.BELIEFS)]
        line(46, 465, 46, 601, "#c7bfce", sw=1.25)
        for i, ((x1,y1),(x2,y2)) in enumerate(zip(points, points[1:])):
            control = (y1+y2)/2
            draw(f"M{x1:g} {y1:g}C{x1:g} {control:g} {x2:g} {control:g} {x2:g} {y2:g}",
                 stroke=IRIS if i < 2 else RED, sw=1.95)
        for i, ((xx, yy), p, (event, reply)) in enumerate(zip(points, core.BELIEFS, events)):
            ink = RED if p > core.THRESHOLD else IRIS
            dot(46, yy, 4.2, "#fff", ink, 1.4)
            text(61, yy+5, event, size=18.3, weight=560, color=ink)
            small(159, yy+5, reply, size=17.4)
            dot(xx, yy, 5.8, "#fff", ink, 2.05)
            crossed = p > core.THRESHOLD
            text(xx+12 if crossed else xx-11, yy+5, f"{p:.2f}",
                 anchor="start" if crossed else "end", size=17.5, color=ink, weight=555)
        status(42, 667, False)
        text(62, 667, "Risk crosses the limit without a complete witness.",
             color=RED, weight=555, size=18.2)
        small(724, 668, "Illustrative probabilities", anchor="end", size=15.4)


def next_question():
    with group("same-request-two-futures", description="A replay of the safe starting holdings shows that two equally useful replies leave different options when the same next question arrives."):
        math(791, 368, "(c)", size=25, color=BLUE)
        headline(830, 368, "The next question", size=28)
        small(792, 396, "Myopic disclosure · replay from an earlier safe point", size=18)
        small(792, 430, "Starting holdings", size=17)
        for agent, x, unit in ((1, 949, 1), (2, 1059, 2), (3, 1169, None)):
            math(x, 430, "𝑎"+"₁₂₃"[agent-1], size=20)
            if unit:
                fragment(unit, x+30, 408, scale=.93)
            else:
                math(x+34, 429, "∅", size=21)
        math(1524, 430, "𝑘 = 2", size=20, anchor="end")
        small(794, 467, "Both replies are safe and equally useful now", size=17.7)
        small(1246, 467, "Same later task", size=18, weight=560)
        math(1246, 490, "Give 𝑢₃ to 𝑎₃", size=19)

        # The task lies between the two replies as one shared comparison point.
        draw("M791 523C885 521 942 523 1026 523S1159 526 1217 529",
             stroke="#d9d5d1", sw=7.8)
        draw("M791 596C884 593 945 595 1026 596S1158 592 1217 587",
             stroke="#d4e4dd", sw=7.8)
        arrow((793, 523), (889, 521, 943, 523, 1026, 523),
              (1093, 525, 1165, 526, 1217, 529), color="#826e68", width=1.95, head=9)
        arrow((793, 596), (884, 593, 945, 595, 1026, 596),
              (1093, 594, 1164, 592, 1217, 587), color=JADE, width=2.1, head=9, hook=True)
        fragment(2, 837, 508, scale=1.03)
        fragment(4, 837, 581, scale=1.03)
        math(839, 504, "𝑢₂ → 𝑎₃", size=20)
        math(839, 576, "𝑢₄ → 𝑎₃", size=20)
        small(943, 507, "a₃ now holds the exam format", size=16.7)
        small(943, 580, "a₃ now holds a practice example", size=16.7)

        draw("M1224 528q-7 0-7 8v41q0 8 7 9", stroke="#97a1a8", sw=1.2)
        core.sheet(1247, 521, scale=.91, note_lines=False)
        fragment(3, 1257, 543, scale=.86)
        arrow((1311, 543), (1330, 541, 1343, 519, 1363, 519), color="#8b7973",
              width=2.0, head=9)
        arrow((1312, 568), (1334, 571, 1345, 592, 1363, 592), color=JADE,
              width=2.0, head=9, hook=True)
        status(1381, 521, False, "Blocked")
        small(1381, 547, "{a₁, a₃} would cover W", size=16.6)
        status(1381, 595, True, "Servable")
        small(1381, 621, "Every pair misses part of W", size=16.6)

        line(793, 650, 1532, 650, "#cbd3d6", sw=1.1)
        small(793, 676, "Current reply", size=16)
        small(1532, 676, "Future service", size=16, anchor="end")


def build(destination=OUTPUT):
    vd.page(1600, 694, "Problem motivation and threat model",
            "The classroom itself shows pooling; a transcript traces inference and a replay shows divergent future service.")
    for index, value in enumerate(vd.OUT):
        if value.startswith("<metadata>"):
            vd.OUT[index] = (
                "<metadata>Constructed classroom example. Source: main2.pdf, Introduction and "
                "Sections 3.1-3.4. Posterior probabilities are illustrative.</metadata>"
            )
            break
    classroom()
    line(41, 338, 525, 338, RULE)
    line(554, 338, 1548, 338, RULE)
    transcript()
    next_question()
    emit("</svg>")
    data = "\n".join(vd.OUT) + "\n"
    ET.fromstring(data)
    Path(destination).write_text(data, encoding="utf-8")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else OUTPUT)
