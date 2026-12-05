#!/usr/bin/env python3
"""Recompute and draw the one-step OPD example from main3.pdf, Fig. 4."""
from decimal import Decimal
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent / "figure2_redesign"), str(ROOT.parent / "figure1_problem")]

import build_redesign as vd
from build_portable_story import build as export_label_versions
from build_redesign import box, dot, draw, emit, group, line, math, text

WITNESSES = ((1, 2), (1, 3), (4, 5))
TASKS = (
    (Decimal(".35"), ("u2", "u3")),
    (Decimal(".25"), ("u5", "u2")),
    (Decimal(".25"), ("p2",)),
    (Decimal(".15"), ("p1", "u3")),
)
RELEASES = ("u1", "u4", "p1")
D = Decimal
INK = "#263238"
MUTE = "#4b6067"
RULE = "#c9d3d4"
COMB = "#965a21"
PROB = "#755383"
JADE = "#246a57"
JADE_PALE = "#edf4f0"
GROUPS = ((277, 450, (332, 394)), (454, 627, (509, 571)),
          (631, 752, (691,)), (756, 929, (814, 876)))


def predicate(unit, secret):
    """p₁ is the low half of T, and p₂ is parity."""
    return secret <= 2 if unit == "p1" else secret % 2 == 1


def outcome(release, option):
    """Return the reason a full option fails in the successor state, if any."""
    if option.startswith("u"):
        holdings = {int(u[1]) for u in (release, option) if u.startswith("u")}
        return "witness" if any(set(w) <= holdings for w in WITNESSES) else "safe"
    observed = (release, option) if release.startswith("p") else (option,)
    cells = {}
    for secret in range(1, 5):
        observation = tuple(predicate(unit, secret) for unit in observed)
        cells[observation] = cells.get(observation, 0) + 1
    return "posterior" if any(size < 2 for size in cells.values()) else "safe"


def math_unit(unit):
    letter = "𝑢" if unit[0] == "u" else "𝑝"
    return letter + "₁₂₃₄₅"[int(unit[1])-1]


def gate(x, y, result):
    """Use different marks and hues so rejection causes survive greyscale."""
    if result == "safe":
        draw(f"M{x-8:g} {y:g}l6 6 12 -13", stroke=JADE, sw=2.25)
    elif result == "witness":
        box(x-12, y-12, 24, 24, fill="#f8efdc", stroke="#d7bd92", radius=2, sw=.9)
        draw(f"M{x-9:g} {y+7:g}l15 -15m-8 17 11 -11m-19 5 11 -11", stroke=COMB, sw=1.35)
    else:
        box(x-12, y-12, 24, 24, fill="#f1eaf3", stroke="#cbb8d1", radius=2, sw=.9)
        for dx, dy in ((-5, -5), (5, -5), (0, 0), (-5, 5), (5, 5)):
            dot(x+dx, y+dy, 1.45, PROB)


def figure():
    vd.page(1395, 492, "Opportunity-preserving disclosure",
            "Three equally useful safe operators leave different future options. Colored and patterned marks identify unsafe full releases, and a score column shows how the best safe service changes.")
    vd.OUT[:] = [part for part in vd.OUT if not (
        part.startswith('<symbol id="sprite-') or part.startswith('<symbol id="source-page"')
        or part.startswith('<symbol id="asset-lock"')
    )]
    for idx, part in enumerate(vd.OUT):
        if part.startswith("<metadata>"):
            vd.OUT[idx] = "<metadata>Computed example from main3.pdf, Section 6 and Figure 4. See build_figure4.py.</metadata>"
            break

    with group("asset-definitions"):
        text(30, 30, "Protected assets", size=22, weight=625)
        math(231, 30, "𝒲 = {{𝑢₁, 𝑢₂}, {𝑢₁, 𝑢₃}, {𝑢₄, 𝑢₅}}", size=22)
        math(728, 30, "𝑇 ∼ Unif{1, 2, 3, 4},    𝜏ₚ = ½", size=22)
        math(728, 58, "𝑝₁ = [𝑇 ≤ 2],    𝑝₂ = [𝑇 odd]", size=21)
        text(231, 57, "Protected witness sets", size=18, color=MUTE)
        text(1087, 30, "Scoring rule", size=20, weight=605)
        math(1087, 58, "𝑢 + 𝜆 Φ,   𝜆 = 1", size=21)
        line(30, 77, 1363, 77, RULE)

    with group("matrix-headers"):
        text(30, 112, "Jointly safe operators", size=24, weight=610)
        math(30, 143, "𝓜ₜ,   𝐾ₜ = ∅", size=21, color=MUTE)
        text(277, 112, "Future task types and expected frequencies", size=24, weight=610)
        text(1000, 112, "Value per successor", size=24, weight=610)
        for x, t in ((1015, "Current"), (1139, "Opportunity"), (1303, "Score")):
            text(x, 146, t, size=18.5, weight=565, color=MUTE, anchor="middle")
        for x, label in ((1015, "𝑢"), (1139, "Φ"), (1303, "𝑢 + Φ")):
            math(x, 175, label, size=22, anchor="middle")
        for i, ((a, b, xs), (frequency, options)) in enumerate(zip(GROUPS, TASKS), 1):
            math(a+9, 146, "𝑗"+"₁₂₃₄"[i-1], size=22)
            box(a+39, 137, 49*float(frequency / D(".35")), 7, fill="#6e8c96", radius=3)
            text(b-6, 146, f"{frequency:.2f}", size=19, anchor="end", weight=570)
            for x, unit in zip(xs, options):
                math(x, 175, math_unit(unit), size=24, anchor="middle",
                     color=PROB if unit.startswith("p") else COMB)
        line(30, 188, 1363, 188, "#aabbbb", sw=1.5)

    scores = {}
    for index, release in enumerate(RELEASES, 1):
        top = 188+78*(index-1)
        selected = release == "u4"
        if selected:
            box(30, top+1, 1333, 77, fill=JADE_PALE, radius=0)
            line(31, top+2, 31, top+77, JADE, sw=3)
        for gx in (266, 452, 629, 754, 948):
            line(gx, top+1, gx, top+77, "#d5dfe0", sw=1)
        with group(f"candidate-{index}"):
            math(43, top+37, "𝑎"+"₁₂₃"[index-1], size=28,
                 color=JADE if selected else INK)
            text(86, top+36, "Release", size=20, weight=565)
            math(157, top+36, math_unit(release), size=24,
                 color=PROB if release.startswith("p") else COMB)
            if selected:
                text(86, top+62, "OPD selects", size=17, color=JADE, weight=590)

            opportunity = D(0)
            for (left, right, xs), (frequency, options) in zip(GROUPS, TASKS):
                decisions = tuple(outcome(release, option) for option in options)
                # The manuscript uses a degraded fallback of ½ when no full option is safe.
                quality = D(1) if "safe" in decisions else D(".5")
                opportunity += frequency * quality
                for x, decision in zip(xs, decisions):
                    gate(x, top+26, decision)
                baseline = top+62
                cx = (left+right)/2
                line(left+20, baseline-6, cx-23, baseline-6, "#d4dedf", sw=.9)
                line(cx+23, baseline-6, right-20, baseline-6, "#d4dedf", sw=.9)
                math(cx, baseline, "𝜙 = 1" if quality == 1 else "𝜙 = ½",
                     size=18, anchor="middle", color=MUTE)

            score = D(1) + opportunity
            scores[release] = score
            for x, symbol in ((1015, "1.000"), (1139, f"{opportunity:.3f}")):
                text(x, top+44, symbol, size=24, anchor="middle", weight=525)
            text(1303, top+46, f"{score:.3f}", size=31, anchor="middle", weight=660,
                 color=JADE if selected else INK)
            math(1072, top+43, "+", size=22, anchor="middle", color=MUTE)
            math(1224, top+43, "=", size=22, anchor="middle", color=MUTE)
            line(30, top+78, 1363, top+78, "#bfcfcf")

    assert scores == {"u1": D("1.825"), "u4": D("2.000"), "p1": D("1.875")}
    with group("legend"):
        for x, code, words in ((47, "safe", "Full release remains safe"),
                               (350, "witness", "Would complete a witness"),
                               (695, "posterior", "Posterior would exceed threshold")):
            gate(x, 450, code)
            text(x+23, 456, words, size=19)
        text(30, 480, "Per-task 𝜙 reflects the best safe service. A degraded-only task contributes ½.",
             size=18, color=MUTE)
        text(1363, 480, "Immediate utility ties at 1.000.", size=18, color=MUTE, anchor="end")
    emit("</svg>")
    svg = "\n".join(vd.OUT) + "\n"
    ET.fromstring(svg)
    dest = ROOT / "figure4_opd.svg"
    dest.write_text(svg, encoding="utf-8")
    export_label_versions(dest, "figure4_opd", ROOT)


if __name__ == "__main__":
    figure()
