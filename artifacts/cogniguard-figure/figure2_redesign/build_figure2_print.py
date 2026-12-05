#!/usr/bin/env python3
"""Reflow Figure 2 for the manuscript's 470 pt full-width slot."""

import sys

import build_redesign as vd
from build_redesign import (
    BLUE, IRIS, JADE, OCHRE, RED, SECONDARY,
    arrow, balloon, box, draw, fragment, group, line, math,
    small, status, straight_arrow, text, use,
)

WIDTH, HEIGHT = 1560, 751
STATE_INK = "#617681"


def heading(x, y, words):
    text(x, y, words, size=25, weight=585)


def exchange():
    with group("tutoring-exchange", 37, 29):
        heading(0, 23, "Tutoring exchange")
        use("source-page", 0, 43, 37, 44)
        use("source-page", 183, 43, 36, 44)
        use("asset-lock", 205, 61, 21, 23)
        text(43, 69, "Public textbook", size=18.5, weight=565)
        text(230, 69, "Private assets", size=18.5, weight=565)
        arrow((68, 84), (74, 102, 99, 115, 121, 120), width=2.05, head=8)
        arrow((214, 84), (207, 105, 188, 112, 174, 120), color=OCHRE, width=1.9, head=8)
        use("sprite-0", 112, 100, 80, 93)
        text(152, 211, "Tutor agent", size=19.8, weight=595, anchor="middle")
        arrow((192, 144), (231, 142, 262, 140, 293, 145), width=2.2, head=8)
        use("source-page", 299, 121, 31, 39)
        text(348, 179, "Propose", size=18.5, weight=600, anchor="end", color=BLUE)
        text(348, 199, "Internal only", size=17, anchor="end", color=SECONDARY)

        # Questions go to the tutor. The response only returns through Serve.
        arrow((58, 249), (60, 221, 88, 189, 119, 177), width=1.8, head=8)
        arrow((170, 277), (175, 257, 170, 235, 164, 218), width=1.8, head=7)
        arrow((290, 251), (283, 220, 237, 189, 187, 166), width=1.8, head=8)
        balloon(0, 237, 121, "Why divide?", "#f2f6f8")
        balloon(107, 265, 127, "An example?", "#f2f7f5")
        balloon(228, 235, 131, "Check proof?", "#f8f4eb")
        for i, xx, yy in ((1, 28, 261), (2, 135, 289), (3, 260, 259)):
            use(f"sprite-{i}", xx, yy, 66, 78)
            math(xx+33, yy+91, "𝑎"+"₁₂₃"[i-1], anchor="middle", size=20)
        arrow((88, 340), (130, 383, 223, 403, 267, 354), color="#876b63",
              width=1.5, head=8, dash=(4, 4))
        small(306, 409, "Possible peer sharing", size=17, anchor="end", color="#745853")


def knowledge_state():
    with group("knowledge-state", 37, 453):
        draw("M0 18Q0 4 13 4H108L119 14H350Q362 14 362 27V214H0Z",
             fill="#f8f9f7", stroke="#b9c7c7")
        heading(16, 41, "Shared knowledge state")
        math(16, 68, "𝑥ₜ = (𝐾ₜ, {𝛽ₜᵛ}, 𝒫)", size=23)
        line(16, 76, 346, 76)
        text(16, 98, "Holdings", size=18, weight=590)
        text(198, 98, "Observer beliefs", size=18, weight=590)
        line(180, 88, 180, 171)
        for j, xx in enumerate((45, 77, 109, 141), 1):
            math(xx+9, 119, "𝑢"+"₁₂₃₄"[j-1], size=17, anchor="middle")
            for i, yy in enumerate((123, 140, 157), 1):
                active = (i, j) in ((1, 1), (2, 2))
                box(xx, yy, 18, 13, fill=vd.UNIT_FILL[j-1] if active else "#fff",
                    stroke=vd.UNIT_INK[j-1] if active else "#ced6d7", radius=1)
                if active:
                    line(xx+4, yy+3, xx+4, yy+10, vd.UNIT_INK[j-1], sw=1.5)
        for i, yy in enumerate((134, 151, 168), 1):
            math(16, yy, "𝑎"+"₁₂₃"[i-1], size=18)
        small(194, 122, "Individual", size=17)
        small(280, 122, "Coalition", size=17)
        vd.belief_spark(196, 166, vd.PRIORS[0], width=63)
        vd.belief_spark(282, 166, vd.PRIORS[1], width=63)
        line(16, 181, 346, 181)
        text(16, 203, "Policies", size=18, weight=590)
        math(93, 203, "𝒲, 𝑘, 𝜏ₚ", size=20)
        small(165, 203, "Witnesses, limits & grants", size=17)


def safety():
    with group("dual-safety-constraints"):
        heading(460, 86, "CAIC")
        small(528, 86, "Bounded coalition coverage", size=20)
        line(460, 100, 976, 100)
        vd.witness_assembly(460, 136, compact=True)
        math(461, 247, "𝑊 ⊄ ⋃ {𝐾′ᵢ : 𝑖 ∈ 𝐶}", size=25)
        math(715, 247, "1 ≤ |𝐶| ≤ 𝑘,  𝑊 ∈ 𝒲", size=23)
        small(460, 276, "Exact coalition check", size=18.5)
        heading(1004, 86, "Probabilistic protection")
        line(1004, 100, 1526, 100)
        vd.channel(1004, 129, mode="braid", scale=1.02, slim=True)

        # Independent state inputs and a shared proposal bus.
        arrow((371, 172), (407, 167, 392, 81, 421, 54),
              (438, 40, 454, 44, 479, 44), color=BLUE, width=1.85, head=0)
        arrow((479, 44), (624, 44, 845, 44, 1001, 44),
              (1013, 44, 1021, 51, 1021, 62), color=BLUE, width=1.85, head=7)
        straight_arrow(480, 44, 480, 62, color=BLUE, width=1.8, head=7)
        small(507, 33, "Candidate operators · evaluate under lock", size=18, color=BLUE)

        arrow((400, 542), (429, 538, 418, 352, 424, 219),
              (425, 182, 435, 166, 454, 165), color=STATE_INK, width=1.7, head=8)
        math(428, 200, "𝐾ₜ, 𝒫", size=18.5, color=STATE_INK)
        arrow((402, 612), (448, 608, 438, 512, 439, 373),
              (439, 353, 470, 348, 500, 348),
              (660, 348, 944, 349, 982, 348),
              (996, 348, 991, 160, 999, 155), color=IRIS, width=1.65, head=8)
        math(480, 341, "𝛽ₜᵛ, 𝒫", size=19, color=IRIS)

        # Constraints converge only at the jointly admissible menu.
        # The CAIC line crosses the belief-state route with an explicit gap.
        arrow((928, 255), (930, 275, 934, 310, 938, 341),
              color=STATE_INK, width=1.8, head=0)
        arrow((940, 356), (944, 375, 954, 383, 980, 383),
              color=STATE_INK, width=1.8, head=8)
        arrow((1519, 295), (1540, 314, 1545, 367, 1519, 383),
              (1514, 386, 1508, 384, 1501, 383), color=IRIS, width=1.8, head=8)


def opportunity():
    with group("opportunity-preserving-disclosure"):
        heading(462, 390, "Opportunity-preserving disclosure")
        box(987, 367, 506, 34, fill="#eef5f1", stroke="#acc7bc", radius=7)
        math(1003, 390, "𝓜ₜ", size=24, color=JADE)
        text(1053, 390, "Jointly safe operators", size=21, weight=590, color="#305f53")
        text(1479, 390, "AND", size=18, weight=625, anchor="end", color=JADE)
        small(462, 426, "Illustrative case · equal utility now", size=19)
        math(1526, 426, "𝑊 = {𝑢₁, 𝑢₂, 𝑢₃},  𝑘 = 2", size=21, anchor="end")

        columns = ((469, "Candidate"), (649, "Successor holdings for a₃"),
                   (982, "If a later request needs u₃"), (1316, "Coalition outcome"))
        for x, label in columns:
            text(x, 459, label, size=18.5, color=SECONDARY, weight=565)
        line(462, 470, 1528, 470, "#bac8ca")

        for y, unit, possible in ((508, 2, False), (575, 4, True)):
            ink = JADE if possible else RED
            math(475, y+6, "𝑎′" if possible else "𝑎", size=26)
            fragment(unit, 519, y-22, scale=1.24)
            math(578, y+4, "→ 𝑎₃", size=19)
            straight_arrow(622, y-2, 643, y-2, color=SECONDARY, width=1.65, head=6)
            math(651, y+7, "𝐾′₃ = {", size=25)
            fragment(unit, 726, y-22, scale=1.24)
            math(778, y+7, "}", size=25)
            arrow((812, y-3), (864, y-8, 937, y-11, 975, y-3),
                  color=ink, width=1.8, head=8)
            vd.future_document(993, y-25, possible)
            status(1053, y+2, possible)
            text(1075, y+2, "Servable" if possible else "Blocked",
                 color=ink, size=21, weight=595)
            small(1316, y+2, "No pair covers W" if possible else "{a₁, a₃} covers W", size=19)
            line(462, y+28, 1528, y+28, "#dee4e4")

        vd.objective(468, 635)
        small(965, 634, "Prefer a′ if this future opportunity has positive weight.",
              size=18.5, color=JADE)


def lifecycle():
    with group("governance-and-feedback"):
        line(462, 653, 1528, 653, "#b9ccca")
        for x, title, detail in (
            (465, "Reserve", "Draw selected output under lock"),
            (860, "Commit", "Recheck grants and policy version"),
            (1310, "Serve", "Approved output only"),
        ):
            text(x, 675, title, size=20, weight=590, color="#32685d")
            small(x, 695, detail, size=18)
        straight_arrow(698, 670, 835, 670, color=JADE, width=1.85, head=8)
        straight_arrow(1110, 670, 1285, 670, color=JADE, width=1.85, head=8)
        arrow((1412, 701), (1372, 713, 1291, 712, 1178, 712),
              (986, 712, 615, 712, 490, 711),
              (457, 711, 444, 678, 405, 652), color=JADE, width=1.9, head=8)
        box(607, 699, 364, 17, fill="#fff", radius=1)
        text(789, 710, "Recorded units and observations update state",
             size=17.5, color="#32685d", weight=560, anchor="middle")
        arrow((1497, 700), (1492, 730, 1419, 731, 1320, 731),
              (929, 731, 287, 731, 83, 731),
              (5, 731, 15, 511, 21, 414),
              (24, 390, 35, 365, 53, 360), color=JADE, width=2.05, head=9)
        box(665, 719, 286, 23, fill="#fff", radius=1)
        text(808, 737, "Authorised responses to students", size=18.2, weight=555,
             color="#32685d", anchor="middle")
        small(71, 683, "Finite-event evidence · one attacker", size=16.5, color=IRIS)
        small(71, 701, "Multi-recipient validation ongoing", size=16.5, color=IRIS)
        small(71, 719, "Text channel unvalidated · Assumption S", size=16.5, color=IRIS)


def build():
    vd.page(WIDTH, HEIGHT, "CogniGuard overall framework",
            "A shared state and two independent safety checks feed an opportunity-preserving choice, followed by commit, approved delivery and state feedback.")
    exchange()
    knowledge_state()
    safety()
    opportunity()
    lifecycle()
    vd.write_svg("figure2_print.svg")
    # Use the same embedded-font and font-independent export as Figure 1.
    sys.path.insert(0, str(vd.LIBRARY / "figure1_problem"))
    from build_portable_story import build as export_label_versions
    export_label_versions(vd.ROOT / "figure2_print.svg", "figure2_print", vd.ROOT)


if __name__ == "__main__":
    build()
