#!/usr/bin/env python3
"""Draw and verify the relationship between feasible future service and OPD selection."""
from build_figure4_editorial import (
    ROOT, vd, export_label_versions, outcome, math_unit, gate, D, TASKS, RELEASES,
    INK, MUTE, RULE, ACCENT, box, draw, emit, group, line, math, text, ET,
)

TASK_COLS = ((271, 413, (313, 366)), (413, 555, (456, 509)),
             (555, 659, (607,)), (659, 801, (702, 755)))
BAR_X = 870
BAR_W = 355
SCORE = 1349
ROW_TOPS = (201, 302, 403)
TASK_GREYS = ("#343a40", "#616970", "#8d959b", "#b8bfc4")
WIDTH, HEIGHT = 1416, 578


def panel(x, letter, title):
    text(x, 96, f"({letter})", size=20, weight=610)
    text(x+40, 96, title, size=24, weight=585)


def setup():
    vd.page(WIDTH, HEIGHT, "OPD: from safe future service to operator selection",
            "Aligned panels compare the same three jointly safe candidates. Full and degraded future options become weighted service contributions and an OPD score.")
    vd.OUT[:] = [node for node in vd.OUT if not node.startswith(
        ('<symbol id="sprite-', '<symbol id="source-page"', '<symbol id="asset-lock"')
    )]
    for i, node in enumerate(vd.OUT):
        if node.startswith("<metadata>"):
            vd.OUT[i] = ("<metadata>Computed example from main3.pdf, Section 6 and Figure 4. "
                         "See build_figure4_mechanism.py.</metadata>")
            break

    text(32, 32, "Protected assets", size=20, weight=580)
    math(200, 32, "𝒲 = {{𝑢₁, 𝑢₂}, {𝑢₁, 𝑢₃}, {𝑢₄, 𝑢₅}}", size=22)
    math(611, 32, "𝑇 ∼ Unif{1, 2, 3, 4},   𝜏ₚ = ½", size=22)
    math(1038, 32, "𝑝₁ = [𝑇 ≤ 2],   𝑝₂ = [𝑇 odd]", size=22)
    line(32, 53, 1384, 53, RULE)

    panel(32, "a", "Safe service in each successor state")
    panel(840, "b", "Weighted opportunity and operator score")
    text(32, 133, "Jointly safe candidates", size=19.5, weight=570)
    math(32, 164, "𝓜ₜ,   𝐾ₜ = ∅", size=21, color=MUTE)
    text(271, 130, "Task type and estimated frequency", size=19, color=MUTE)
    for index, ((left, right, xs), (frequency, options)) in enumerate(zip(TASK_COLS, TASKS), 1):
        cx = (left+right)/2
        math(cx, 160, "𝑗"+"₁₂₃₄"[index-1]+f" · {frequency:.2f}", size=22, anchor="middle")
        for x, unit in zip(xs, options):
            math(x, 188, math_unit(unit), size=21, anchor="middle")

    math(840, 132, "Φ(𝑥) = ∑", size=23)
    math(926, 140, "𝑗", size=14)
    math(942, 132, "𝑞̂ⱼ 𝜙ⱼ(𝑥)", size=23)
    math(SCORE, 132, "𝑢 + 𝜆 Φ", size=23, anchor="middle")
    text(SCORE, 160, "OPD score", size=18.5, anchor="middle", color=MUTE)
    math(SCORE, 187, "𝑢 = 1,   𝜆 = 1", size=17.5, anchor="middle", color=MUTE)
    line(BAR_X, 170, BAR_X+BAR_W, 170, "#858e94", sw=1.1)
    for value in (0, .25, .5, .75, 1):
        x = BAR_X+BAR_W*value
        line(x, 166, x, 174, "#858e94", sw=1)
        text(x, 190, f"{value:g}", size=17, anchor="middle", color=MUTE)
    line(32, 200, 1384, 200, "#7d868d", sw=1.25)
    line(819, 72, 819, 502, "#bec5ca", sw=1)


def draw_weighted_bar(top, quality, selected):
    y = top+24
    cumulative = D(0)
    total = D(0)
    for i, ((frequency, _), phi, shade) in enumerate(zip(TASKS, quality, TASK_GREYS), 1):
        x = BAR_X+BAR_W*float(cumulative)
        width = BAR_W*float(frequency)
        opportunity = frequency*phi
        served = BAR_W*float(opportunity)
        total += opportunity
        cumulative += frequency
        box(x, y, width, 23, fill="#fff", stroke="#6c747a", radius=0, sw=1)
        box(x+.4, y+.4, served-.8, 22.2, fill=shade, radius=0)
        math(x+served/2, y+17, "𝑗"+"₁₂₃₄"[i-1], size=18.5,
             anchor="middle", color="#fff" if i <= 2 else INK)
        math(x+width/2, y+45, f"{opportunity:.3f}", size=17.5, anchor="middle")
        # A narrow diagonal line distinguishes unserved weight from the blank background.
        if phi < 1:
            empty_centre = x+(served+width)/2
            draw(f"M{empty_centre-6:g} {y+17:g}l12 -12", stroke="#6a7178", sw=1.15)
    maths = f"Φ = {total:.3f}"
    if selected:
        maths += "   ·   full service on all task types"
    text(BAR_X, y+68, maths, size=18, color=ACCENT if selected else MUTE,
         weight=580 if selected else 455)
    return total


def draw_row(top, index, release):
    selected = release == "u4"
    with group(f"candidate-{index}"):
        math(39, top+43, "𝑎"+"₁₂₃"[index-1], size=29)
        text(88, top+42, "Release", size=21, weight=535)
        math(166, top+42, math_unit(release), size=24)
        if selected:
            text(39, top+71, "Selected by OPD", size=17, weight=610, color=ACCENT)
            line(32, top+17, 32, top+78, ACCENT, sw=2.2)

        quality = []
        for (left, right, xs), (_, options) in zip(TASK_COLS, TASKS):
            line(left, top+9, left, top+90, "#d6dbdf")
            decisions = tuple(outcome(release, option) for option in options)
            for x, decision in zip(xs, decisions):
                gate(x, top+30, decision)
            phi = D(1) if "safe" in decisions else D(".5")
            quality.append(phi)
            math((left+right)/2, top+72, "𝜙 = 1" if phi == 1 else "𝜙 = ½",
                 size=20, color=MUTE, anchor="middle")
        total = draw_weighted_bar(top, quality, selected)
        score = D(1) + total
        text(SCORE, top+47, f"{score:.3f}", size=29, anchor="middle",
             weight=660 if selected else 485, color=ACCENT if selected else INK)
        if selected:
            line(SCORE-34, top+57, SCORE+34, top+57, ACCENT, sw=1.5)
        line(32, top+100, 1384, top+100, "#c2c8cd", sw=1)
    return score


def build():
    setup()
    scores = [draw_row(top, i, release) for i, (top, release) in enumerate(zip(ROW_TOPS, RELEASES), 1)]
    assert scores == [D("1.825"), D("2.000"), D("1.875")]
    for x, code, label in ((41, "safe", "Full release remains safe"),
                           (302, "witness", "Would complete a witness"),
                           (566, "posterior", "Posterior would exceed threshold")):
        gate(x, 529, code)
        text(x+18, 535, label, size=17.5)
    text(840, 535, "Segment width: task frequency · filled width: safe service contribution",
         size=17.5, color=MUTE)
    text(32, 560, "𝜙 = 1: full release available    ·    𝜙 = ½: degraded answer only",
         size=17.5, color=MUTE)
    text(840, 560, "Numbers below the segments give each task’s weighted contribution.",
         size=17.5, color=MUTE)
    emit("</svg>")
    svg = "\n".join(vd.OUT) + "\n"
    ET.fromstring(svg)
    dest = ROOT / "figure4_opd_mechanism.svg"
    dest.write_text(svg, encoding="utf-8")
    export_label_versions(dest, "figure4_opd_mechanism", ROOT)


if __name__ == "__main__":
    build()
