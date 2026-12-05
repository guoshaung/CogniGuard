#!/usr/bin/env python3
"""Editable artwork for the CogniGuard problem and threat-model figure."""

from pathlib import Path
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "figure2_redesign"))

import build_redesign as vd
from build_redesign import (
    BLUE, IRIS, JADE, OCHRE, RED, RULE, SECONDARY,
    arrow, balloon, dot, draw, emit, fragment, group, headline, line,
    math, run_fragments, small, status, straight_arrow, text, use,
)

WIDTH, HEIGHT = 1600, 694
DESTINATION = ROOT / "figure1_problem_motivation.svg"
# Binary hypothetical secret. Likelihood ratios of the three observed events are
# 1.5, 1.5 and 8/3. These values illustrate Bayesian updating, not measured data.
BELIEFS = (.40, .50, .60, .80)
THRESHOLD = .70


def heading(x, y, panel, title):
    math(x, y, f"({panel})", size=26, color=BLUE)
    headline(x+39, y, title, size=28)


def sheet(x, y, *, scale=1, colour=BLUE, note_lines=True):
    with group(x=x, y=y, scale=scale):
        draw("M5 0H46L61 15V67Q61 72 56 72H5Q0 72 0 67V5Q0 0 5 0Z",
             fill="#fff", stroke=colour, sw=1.55)
        draw("M46 0v15h15", stroke=colour, sw=1.2)
        if note_lines:
            draw("M10 24h36m-36 10h29m-29 10h35m-35 10h26",
                 stroke=colour, sw=1.05)


def class_scene():
    with group("tutoring-episode", description="One private exam plan and one tutor answering three students over repeated exchanges."):
        headline(35, 53, "One class, one private exam plan", size=27)
        use("source-page", 46, 85, 46, 57)
        text(98, 108, "Public material", weight=570, size=19)
        small(98, 130, "Textbook · examples", size=16.5)

        sheet(256, 78, scale=.91, colour=OCHRE, note_lines=False)
        use("asset-lock", 262, 97, 32, 36)
        text(321, 99, "Unreleased", weight=570, size=18)
        text(321, 121, "exam plan", weight=570, size=18)
        math(321, 145, "𝑊 = {𝑢₁, 𝑢₂, 𝑢₃}", size=19)
        small(321, 166, "Topic · format · rubric", size=15.5)

        arrow((82, 150), (102, 177, 139, 182, 165, 187), width=2.1)
        arrow((266, 151), (261, 172, 239, 182, 220, 185), color=OCHRE, width=2.2, hook=True)
        use("sprite-0", 153, 167, 81, 95.6)
        text(194, 279, "Tutor agent", size=21, weight=590, anchor="middle")

        arrow((74, 348), (39, 309, 87, 253, 154, 227), width=2.0)
        arrow((179, 397), (198, 368, 204, 330, 198, 287), width=2.1, hook=True)
        arrow((328, 339), (341, 289, 277, 246, 232, 221), width=2.0)
        balloon(33, 294, 141, "Which topics?", "#f4f8fa")
        balloon(121, 353, 156, "Show a sample?", "#f5f8f6")
        balloon(243, 296, 170, "How is it marked?", "#faf6ed")
        use("sprite-1", 58, 344, 59, 69.6)
        use("sprite-2", 148, 399, 62, 73.2)
        use("sprite-3", 295, 348, 59, 69.6)
        for x, y, i in ((88, 434, 1), (179, 495, 2), (324, 438, 3)):
            math(x, y, "𝑎" + "₁₂₃"[i-1], size=23, anchor="middle")
        small(35, 541, "Allowed questions over successive rounds", size=18)
        small(35, 568, "Each student sees their own replies", size=17)


def coalition_scene():
    with group("compositional-reconstruction", description="Two students pool separately permitted pieces. Their coalition reconstructs the exam plan."):
        heading(458, 57, "a", "Compositional reconstruction")
        small(458, 86, "Individually allowed replies reveal parts of the same plan", size=17.8)

        # Local message traces from the same classroom feed the two holdings.
        arrow((236, 209), (278, 185, 350, 183, 399, 188), color="#8da3b3",
              width=1.7, head=0)
        arrow((399, 188), (422, 184, 435, 153, 462, 142), color="#8da3b3",
              width=1.65, head=8)
        arrow((399, 188), (423, 191, 431, 211, 461, 213), color="#8da3b3",
              width=1.65, head=8)
        text(303, 213, "Allowed replies", size=16, color=BLUE)
        for i, yy, units in ((1, 122, (1,)), (3, 203, (2, 3))):
            use(f"sprite-{i}", 468, yy-18, 38, 44.8)
            math(523, yy+9, "𝑎" + "₁₂₃"[i-1], size=21)
            run_fragments(units, 560, yy-15, scale=1.12)
        small(463, 255, "Neither student holds all three pieces", size=17)

        # Dashes denote the students' sharing, with the assembly ending in one witness.
        arrow((614, 121), (667, 121, 687, 153, 741, 155), color="#5d7081",
              width=2.0, head=10, dash=(4.8, 4.2))
        arrow((652, 203), (681, 197, 705, 177, 741, 163), color="#5d7081",
              width=2.0, head=10, dash=(4.8, 4.2), hook=True)
        small(669, 137, "Share notes", size=16.3, color=BLUE)
        run_fragments((1, 2, 3), 752, 145, scale=1.04)
        draw("M751 182v6q0 4 4 4h104q4 0 4-4v-6", stroke=RED, sw=1.2)
        math(807, 216, "𝑊", anchor="middle", size=22, color=RED)
        straight_arrow(873, 160, 925, 160, color=SECONDARY, head=9)
        sheet(934, 123, scale=.93, colour=RED)
        status(979, 190, False)
        text(1001, 218, "Exam plan", anchor="end", size=18.5, weight=590, color=RED)
        text(1001, 240, "reconstructed", anchor="end", size=18.5, weight=590, color=RED)


def belief_scene():
    with group("probabilistic-inference", description="A separate student who receives no shared notes infers a candidate secret from a reply, a degraded reply and a refusal."):
        heading(458, 323, "b", "Probabilistic inference")
        small(458, 351, "Student a₂ observes a private transcript across rounds", size=17.8)
        use("sprite-2", 455, 371, 40, 47.2)
        arrow((215, 472), (275, 495, 369, 507, 422, 453),
              (440, 434, 432, 413, 451, 401), color=IRIS,
              width=1.95, head=9, hook=True)
        small(315, 506, "Own replies", size=16.5, color=IRIS)

        # Explicit probabilities and a common 0–1 scale. The join lines only connect snapshots.
        math(512, 389, "Pr(𝑆 = 𝑠★ | 𝑦₁:ₜᵛ)", size=22, color=IRIS)
        small(1000, 389, "Illustrative posterior", size=16.2, anchor="end")
        left, right, bottom, span = 518, 970, 558, 143
        line(left, bottom-span, left, bottom, "#a4aeb4", sw=1.25)
        line(left, bottom, right, bottom, "#a4aeb4", sw=1.25)
        for value, label in ((0, "0"), (1, "1")):
            yy = bottom-span*value
            line(left-4, yy, left, yy, "#a4aeb4")
            small(left-9, yy+5, label, size=15.5, anchor="end")
        threshold_y = bottom-span*THRESHOLD
        line(left+3, threshold_y, right, threshold_y, RED, sw=1.45, dash="5 5")
        math(526, threshold_y-8, "𝜏ₚ = 0.70", size=17, color=RED)

        positions = (563, 675, 787, 901)
        points = [(px, bottom-span*p) for px,p in zip(positions, BELIEFS)]
        for idx, ((x1,y1),(x2,y2)) in enumerate(zip(points, points[1:])):
            line(x1, y1, x2, y2, IRIS if idx < 2 else RED, sw=2.3)
        for i, ((xx, yy), value, event) in enumerate(zip(points, BELIEFS, ("Prior", "Answer", "Degrade", "Refuse"))):
            line(xx, yy+(24 if i == 2 else 5), xx, bottom, "#d5cddd", sw=1.05, dash="2 4")
            ink = RED if value > THRESHOLD else IRIS
            dot(xx, yy, 5.4, "#fff", ink, 2)
            text(xx, yy+19 if i == 2 else yy-12, f"{value:.2f}", size=16.5, anchor="middle", color=ink, weight=565)
            small(xx, 583, event, size=18, anchor="middle", color=ink)
        for xx, reply in ((675, "“Use ratios.”"), (787, "“Hints only.”"), (901, "“I can’t say.”")):
            small(xx, 603, reply, size=15.8, anchor="middle")
        status(518, 629, False)
        text(540, 629, "Risk exceeds the limit without full reconstruction",
             size=18, color=RED, weight=560)


def safe_start(x, y):
    small(x, y, "Replay from the same safe starting holdings", size=17.5)
    math(x+1, y+41, "𝑎₁", size=21)
    fragment(1, x+35, y+18)
    math(x+112, y+41, "𝑎₂", size=21)
    fragment(2, x+146, y+18)
    math(x+223, y+41, "𝑎₃", size=21)
    math(x+257, y+41, "∅", size=23, color=SECONDARY)
    math(x+315, y+41, "𝑘 = 2", size=21)


def task_page(x, y, accepted):
    colour = JADE if accepted else RED
    sheet(x, y, scale=.81, colour=colour, note_lines=False)
    fragment(3, x+10, y+26, scale=.86)
    status(x+37, y+61, accepted)


def myopia_scene():
    with group("myopic-disclosure", description="Counterfactual replay. Two replies that are safe now differ in whether the same later request can be fulfilled."):
        heading(1063, 85, "c", "Myopic disclosure")
        safe_start(1066, 119)
        line(1066, 174, 1557, 174, "#d6dfe0")
        text(1066, 201, "Both replies are safe now", size=19, weight=575)
        small(1066, 224, "They teach the same lesson", size=17.5)
        text(1355, 201, "Same later request", size=19, weight=575)
        math(1355, 226, "Give 𝑢₃ to 𝑎₃", size=19)

        # A shared fork. The outcomes are counterfactual, not successive releases.
        draw("M1081 359C1171 359 1160 289 1240 289H1343", stroke="#e3d5d0", sw=8)
        draw("M1081 359C1150 360 1163 482 1245 482H1343", stroke="#cfe1d9", sw=8)
        arrow((1081, 359), (1171, 359, 1160, 289, 1240, 289),
              (1283, 289, 1310, 289, 1343, 289), color="#92756f", width=2.15, hook=True)
        arrow((1081, 359), (1150, 360, 1163, 482, 1245, 482),
              (1286, 482, 1314, 482, 1343, 482), color=JADE, width=2.15, hook=True)
        dot(1080, 359, 6, "#fff", "#758b94", 1.6)
        text(1065, 328, "Two choices", size=17.5, color=SECONDARY)

        fragment(2, 1199, 274, scale=1.08)
        fragment(4, 1199, 467, scale=1.08)
        math(1220, 259, "𝑢₂ → 𝑎₃", size=22, anchor="middle")
        math(1220, 455, "𝑢₄ → 𝑎₃", size=22, anchor="middle")
        small(1184, 322, "a₃ now holds u₂", size=17.8)
        small(1184, 345, "Exam format alone", size=16.5)
        small(1184, 515, "a₃ now holds u₄", size=17.8)
        small(1184, 538, "Public practice example", size=16.5)

        for yy, accepted in ((258, False), (451, True)):
            task_page(1354, yy, accepted)
            status(1423, yy+31, accepted, "Servable" if accepted else "Blocked")
            if accepted:
                small(1423, yy+55, "Every pair still", size=17)
                small(1423, yy+77, "misses part of W", size=17)
            else:
                small(1423, yy+55, "Pair {a₁, a₃}", size=17)
                small(1423, yy+77, "would cover W", size=17)
        small(1067, 575, "A safe reply can remove a future safe option.", size=18)


def time_spine():
    with group("lesson-time", description="Visual time spine linking repeated questions, observation and later requests."):
        left, right, y = 34, 1560, 651
        arrow((left, y), (346, 652, 562, 651, 802, 651),
              (1095, 651, 1389, 651, right, 651), color="#889ba5", width=1.6, head=9)
        for x, caption in ((88, "First questions"), (569, "Across rounds"), (1382, "Later requests")):
            dot(x, y, 4, "#fff", "#889ba5", 1.25)
            small(x+12, 678, caption, size=17, color=SECONDARY)
        line(88, 579, 88, 641, "#d7dfe2", dash="2 4")
        line(569, 635, 569, 641, "#d7dfe2", dash="2 4")
        line(1382, 542, 1382, 641, "#d7dfe2", dash="2 4")


def build():
    vd.page(WIDTH, HEIGHT, "Problem motivation and threat model",
            "A single tutoring setting illustrates the reconstruction of an unreleased exam plan, "
            "inference from a private transcript and lost future disclosure options.")
    for i, element in enumerate(vd.OUT):
        if element.startswith("<metadata>"):
            vd.OUT[i] = ("<metadata>Constructed tutoring scenario. Source scope: main2.pdf, "
                         "introduction and Sections 3.1–3.4. The posterior trace is illustrative.</metadata>")
            break
    time_spine()
    class_scene()
    coalition_scene()
    line(458, 284, 1003, 284, RULE)
    belief_scene()
    line(1033, 111, 1033, 602, "#e0e6e8")
    myopia_scene()
    emit("</svg>")
    svg = "\n".join(vd.OUT) + "\n"
    ET.fromstring(svg)
    DESTINATION.write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    build()
