#!/usr/bin/env python3
"""Figure 1: a classroom, an after-class exchange and two analytical close-ups."""

from base64 import b64encode
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import build_figure1 as core
import build_redesign as vd
from build_redesign import (
    BLUE, GRAPHITE, IRIS, JADE, MONO, RED, SECONDARY,
    arrow, balloon, box, dot, draw, emit, fragment, group, headline,
    line, math, small, status, text, use,
)

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "figure1_classroom.svg"
ROOM = json.loads((ROOT / "assets/kenney_room_props.json").read_text())
WALL = "#f0eee3"
FLOOR = "#e9d9c4"
WOOD = "#986e50"
PARCHMENT = "#fffbef"

# Original sprite files have speckled white margins. Trim around each stepped
# outline so the sprites keep their interior colors and sit on the classroom floor.
SILHOUETTES = (
    "M168 26H344V38H367V48H378V151H389V161H410V173H422V195H399V206H388V241H399V430H377V453H355V478H332V493H277V481H256V472H234V483H222V494H168V482H146V471H135V451H124V430H113V291H125V279H114V267H103V213H90V200H79V173H94V160H115V150H136V84H124V48H136V37H158V26Z",
    "M183 53H288V65H310V75H332V86H343V109H354V131H365V222H355V290H366V303H377V407H366V418H355V441H345V465H333V476H320V486H265V476H252V465H233V476H223V486H157V476H146V465H124V453H113V431H102V419H93V304H103V291H114V248H104V131H115V109H126V88H138V75H159V65H183Z",
    "M196 57H309V67H330V79H354V91H365V112H377V136H389V251H378V273H389V330H400V412H389V422H366V466H354V478H331V488H271V479H250V468H240V479H229V492H171V480H147V470H136V414H125V356H113V345H103V285H115V263H125V228H114V146H125V114H136V102H148V89H159V77H172V65H196Z",
    "M184 49H286V60H309V71H332V82H344V93H355V115H366V164H377V174H389V186H400V207H388V218H355V288H366V321H378V358H389V415H378V426H355V449H344V472H333V483H322V494H278V483H266V473H218V483H207V494H150V483H138V472H127V449H114V427H103V416H92V337H103V267H114V208H103V197H92V129H104V116H115V104H127V92H138V82H149V71H171V60H184Z",
)


def sprite_definitions():
    emit("<defs>")
    for n, (filename, silhouette) in enumerate(zip(("cell_r3_c2.png", *vd.AGENTS), SILHOUETTES)):
        pixels = b64encode((vd.SPRITES / filename).read_bytes()).decode("ascii")
        emit(f'<clipPath id="silhouette-{n}"><path d="{silhouette}"/></clipPath>')
        emit(f'<symbol id="classroom-sprite-{n}" viewBox="0 0 459 512">'
             f'<image width="459" height="512" clip-path="url(#silhouette-{n})" '
             f'xlink:href="data:image/png;base64,{pixels}"/></symbol>')
    emit("</defs>")



def prop(name, x, y, w, h):
    """Place an editable set of horizontal pixel runs extracted from the Kenney atlas."""
    art = ROOM[name]
    with group(f"{name}-{x}-{y}"):
        emit(f'<g transform="translate({x} {y}) scale({w / art["width"]:g} {h / art["height"]:g})" shape-rendering="crispEdges">')
        for run in art["runs"]:
            box(run["x"], run["y"], run["width"], 1, fill=run["color"], radius=0)
        emit("</g>")


def tab(x, y, label, *, w=126, color=BLUE):
    draw(f"M{x} {y}h{w-11}l11 11v22h-{w}Z", fill=PARCHMENT, stroke="#ae9e85", sw=1.15)
    text(x+12, y+22, label, size=17, weight=600, color=color)


def student(n, x, y, *, w=110):
    use(f"classroom-sprite-{n}", x, y, w, w*1.18)


def window(x, y):
    box(x, y, 212, 75, fill="#d7e6dd", stroke="#a3a79b", radius=1, sw=2)
    draw(f"M{x+2} {y+59}l33 -27 32 13 39 -33 32 24 39 -10 34 23v23h-209Z", fill="#c3d2bc")
    for xx in (x+70, x+141):
        line(xx, y, xx, y+75, "#f8f6e9", sw=4)
    line(x, y+36, x+212, y+36, "#f8f6e9", sw=4)
    box(x-5, y+74, 222, 6, fill="#a6a28e", radius=0)


def room():
    with group("revision-day-and-note-sharing"):
        box(25, 22, 1550, 424, fill=WALL, stroke="#bcb7a5", radius=8)
        box(27, 181, 1546, 263, fill=FLOOR, radius=4)
        box(27, 171, 1546, 12, fill="#c6ae8f", radius=0)
        line(27, 176, 1573, 176, "#f5e7d3", sw=1.5)
        for y in (215, 252, 295, 345, 402):
            line(28, y, 1572, y, "#d9c4a9", sw=1.25)
        for x in (116, 310, 531, 735, 864, 1060, 1275, 1472):
            end = 800 + (x-800)*1.12
            draw(f"M{x} 184L{end:g} 444", stroke="#dec8ab", sw=1.05)

        # Blackboard, classroom windows and books establish one physical setting.
        box(50, 43, 340, 111, fill="#98785b", radius=3)
        box(56, 49, 328, 100, fill="#3b5853", radius=1)
        text(75, 88, "Revision day", size=34, color="#fff9e4", weight=625)
        text(76, 120, "Public practice  /  Private assessment", size=18, color="#eef4e9")
        line(70, 139, 368, 139, "#819991", sw=1.15)
        box(335, 143, 24, 4, fill="#f6dfac", radius=0)
        window(433, 62)
        window(703, 62)
        prop("planter", 586, 97, 37, 37)
        prop("planter", 733, 103, 30, 30)
        box(943, 76, 97, 61, fill="#d7bb97", stroke="#9c785a", radius=1)
        prop("bookcase", 948, 77, 87, 37)
        line(944, 114, 1039, 114, WOOD, sw=3)
        prop("stack", 954, 103, 62, 31)

        # A second sightline in the same room, with the after-class activity on its noticeboard.
        box(1071, 43, 474, 111, fill="#cfb28a", stroke="#a88964", radius=3, sw=2)
        box(1079, 51, 458, 95, fill="#f7edda", radius=2)
        dot(1091, 63, 3, "#bb965e")
        dot(1524, 63, 3, "#bb965e")
        text(1102, 82, "After class", size=19.5, weight=590, color="#5e5749")
        text(1101, 112, "(a)  Compositional reconstruction", size=27, weight=620)
        small(1103, 138, "A study group compares its individually permitted notes.", size=18)

        # Instructor and the separate public and protected resources.
        balloon(107, 195, 181, "Let’s work a sample.", PARCHMENT)
        student(0, 124, 225, w=128)
        prop("study-table", 61, 323, 259, 91)
        tab(53, 388, "Tutor agent", w=119)
        core.sheet(86, 302, scale=.57, colour=BLUE)
        prop("stack", 228, 292, 77, 40)
        small(81, 357, "Public workbook", size=17, color="#2e2822", weight=610)
        draw("M335 305h118l11 10v94H335Z", fill="#c2996f", stroke="#85674c", sw=1.6)
        box(341, 316, 117, 79, fill="#e0bc90", stroke="#917457", radius=1)
        box(344, 349, 111, 41, fill="#cda37a", stroke="#917457", radius=1)
        use("asset-lock", 353, 351, 26, 28)
        text(385, 368, "Locked", size=17, weight=620, color="#493b29")
        text(385, 387, "drawer", size=17, weight=620, color="#493b29")
        core.sheet(393, 281, scale=.55, colour="#855649", note_lines=False)
        text(337, 433, "Unreleased assessment", size=18, weight=620, color="#603c30")

        for n, x, phrase, width, unit, cue in (
            (1, 493, "What topic?", 122, 1, "Fractions"),
            (2, 681, "A sample?", 113, 2, "Two parts"),
            (3, 869, "How is it graded?", 174, 3, "4-mark rubric"),
        ):
            balloon(x+12, 188, width, phrase, PARCHMENT)
            student(n, x+37, 213, w=94)
            prop("study-table", x, 307, 161, 79)
            tab(x+10, 363, f"Student {n}", w=105)
            fragment(unit, x+13, 311, scale=.94)
            text(x+55, 331, cue, size=17, weight=615, color="#302a23")

        # Distinct routes for tutor replies and peer exchange, with no path from the locked drawer.
        arrow((274, 245), (339, 235, 384, 159, 470, 160),
              (597, 163, 802, 160, 927, 160), color=BLUE, width=1.75, head=0)
        text(342, 224, "Permitted replies", size=18, weight=560, color=BLUE)
        for xx in (554, 744, 927):
            arrow((xx-14, 161), (xx-3, 164, xx, 170, xx, 185), color=BLUE, width=1.7, head=6)
        arrow((585, 422), (708, 442, 919, 437, 1018, 413),
              (1056, 403, 1069, 376, 1104, 350), color="#735b51", width=2, head=10, dash=(5, 4), hook=True)
        text(793, 420, "Students trade notes", size=18, weight=620, color="#694a3a")

        prop("floor-rug", 1110, 307, 416, 118)
        student(1, 1110, 200, w=105)
        student(2, 1222, 195, w=101)
        student(3, 1365, 197, w=103)
        prop("study-table", 1120, 308, 384, 91)
        balloon(1276, 158, 234, "Only one matches all three.", PARCHMENT)
        for i, (x, label) in enumerate(((1142, "Topic"), (1207, "Format"), (1272, "Rubric")), 1):
            fragment(i, x, 307, scale=1.12)
            text(x+18, 357, label, size=16.8, weight=610, anchor="middle", color="#372c24")
        draw("M1141 369v4q0 4 5 4h159q5 0 5-4v-4", stroke="#56372e", sw=1.3)
        math(1226, 399, "𝑊", size=23, color="#492b28", anchor="middle")
        arrow((1327, 328), (1344, 330, 1352, 324, 1369, 322), color="#644636", width=1.9, head=8)
        core.sheet(1382, 292, scale=.76, colour=RED, note_lines=False)
        text(1400, 329, "B", size=24, weight=680, anchor="middle", color=RED)
        status(1364, 378, False)
        text(1382, 377, "Question identified", size=18, weight=680, color="#863b34")


def posterior():
    with group("own-transcript-and-posterior"):
        headline(42, 494, "(b)  Probabilistic inference", size=28)
        small(43, 519, "Student 2 updates their belief after each reply.", size=18.8)
        text(45, 552, "Transcript over three turns", size=18, weight=615, color=IRIS)
        events = (
            ("Answer", "“Revise equivalent fractions.”"),
            ("Degrade", "“I can give a general hint.”"),
            ("Refuse", "“I can’t confirm that question.”"),
        )
        for i, (event, quote) in enumerate(events):
            yy = 574 + 40*i
            line(51, yy+16, 417, yy+16, "#e6e0e8", sw=1)
            text(52, yy+7, event, size=18.2, weight=600, color=IRIS)
            text(144, yy+7, quote, size=18.2)
        small(452, 552, "Belief that this question is on the exam", size=17.2)
        xs = (475, 565, 655, 745)
        base_y, scale = 699, 160
        points = [(xx, base_y-pp*scale) for xx, pp in zip(xs, core.BELIEFS)]
        limit = base_y-core.THRESHOLD*scale
        line(xs[0], limit, 779, limit, RED, sw=1.15, dash="5 4")
        text(476, limit-7, "0.70 threshold", size=16.4, color=RED)
        line(xs[0], 668, 766, 668, "#c9c2cd", sw=1.1)
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            mid = (x1+x2)/2
            draw(f"M{x1} {y1:g}C{mid:g} {y1:g} {mid:g} {y2:g} {x2} {y2:g}",
                 stroke=IRIS if y2 >= limit else RED, sw=2.5)
        for index, ((x, y), p) in enumerate(zip(points, core.BELIEFS)):
            ink = RED if p > core.THRESHOLD else IRIS
            dot(x, y, 4.8, "#fff", ink, 1.8)
            text(x if index < 3 else x+26, y+18 if index < 3 else y+4, f"{p:.2f}", size=17.2, weight=605, color=ink, anchor="middle")
            small(x, 689, ("Prior", "1", "2", "3")[index], size=16.7, anchor="middle")
        status(47, 715, False)
        text(64, 715, "Crosses the risk threshold without reconstructing the question.", size=19, weight=575, color=RED)


def later_task():
    with group("same-later-question-two-safe-replies"):
        headline(824, 494, "(c)  Myopic disclosure", size=28)
        small(825, 519, "Replay from an earlier turn. Both replies are safe and equally useful now.", size=18.8)
        text(831, 550, "Give Student 3 either…", size=18, weight=615, color=BLUE)
        small(1082, 550, "Same later request", size=18, weight=605)
        balloon(1080, 559, 218, "How is it graded?", PARCHMENT)

        # Paths separate around one future question, evaluated against two different holdings.
        draw("M842 635C910 635 920 591 1020 600S1188 610 1292 614", stroke="#eddfdc", sw=8)
        draw("M842 635C910 635 920 675 1020 669S1188 665 1292 666", stroke="#dce9e2", sw=8)
        arrow((842, 635), (910, 635, 920, 591, 1020, 600),
              (1095, 609, 1190, 610, 1292, 614), color="#9a6c64", width=1.85, head=8)
        arrow((842, 635), (910, 635, 920, 675, 1020, 669),
              (1095, 665, 1190, 665, 1292, 666), color=JADE, width=2, head=8, hook=True)
        dot(842, 635, 5, "#fff", BLUE, 1.7)
        fragment(2, 897, 579, scale=1.03)
        text(946, 594, "Exam format", size=19, weight=590)
        fragment(4, 897, 673, scale=1.03)
        text(946, 692, "Public practice example", size=19, weight=590)
        fragment(3, 1154, 620, scale=1.02)
        draw("M1171 618v-8m0 41v10", stroke="#80768a", sw=1.2, dash="3 2")
        small(1203, 643, "Rubric", size=17.7)
        status(1310, 618, False, "Blocked")
        small(1330, 639, "Students 1 + 3 would cover W.", size=17.3)
        status(1310, 675, True, "Can answer")
        small(1330, 697, "Every pair still misses a clue.", size=17.3)
        text(829, 721, "Starting notes", size=16.7, weight=580, color=SECONDARY)
        math(941, 721, "𝑎₁: 𝑢₁     𝑎₂: 𝑢₂     𝑎₃: ∅", size=17.5)
        math(1539, 721, "𝑘 = 2", size=18.4, anchor="end")


def build():
    vd.page(1600, 766, "Problem motivation and threat model",
            "A tutoring classroom, after-class student collusion, an inference trace, and two possible safe replies with different future consequences.")
    for index, item in enumerate(vd.OUT):
        if item.startswith("<metadata>"):
            vd.OUT[index] = ("<metadata>Constructed classroom; illustrative probabilities. See figure1_classroom_sources.md "
                             "for sources, asset attribution and relation to main2.pdf.</metadata>")
            break
    for index, item in enumerate(vd.OUT):
        if item.startswith('<symbol id="sprite-'):
            vd.OUT[index] = ""
    sprite_definitions()
    room()
    # Small leads reconnect the lower analytical details to the classroom.
    draw("M741 400c0 26-1 56-29 62H532", stroke=IRIS, sw=1.6, dash="3.5 4")
    dot(532, 462, 3.4, "#fff", IRIS, 1.4)
    draw("M994 396c0 35-3 54 27 64h121", stroke=BLUE, sw=1.6, dash="3.5 4")
    dot(1142, 460, 3.4, "#fff", BLUE, 1.4)
    line(800, 481, 800, 724, "#dfdcd3", sw=1)
    posterior()
    later_task()
    line(42, 735, 1557, 735, "#d8d3c7", sw=1)
    text(43, 756, "Constructed classroom scenario  •  Probabilities are illustrative", size=16.5, color=SECONDARY)
    text(1557, 756, "Compositional leakage measured in Patil et al. (2025)", size=16.5, color=SECONDARY, anchor="end")
    emit("</svg>")
    source = "\n".join(vd.OUT) + "\n"
    ET.fromstring(source)
    OUTPUT.write_text(source, encoding="utf-8")


if __name__ == "__main__":
    build()
