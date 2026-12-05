#!/usr/bin/env python3
"""CogniGuard's two Figure 2 layouts and their mechanism design proofs."""

from base64 import b64encode
from contextlib import contextmanager
from html import escape
from pathlib import Path
from sys import argv, path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
LIBRARY = ROOT.parent
path.insert(0, str(LIBRARY))
from build_style_preview import AGENTS, SPRITES
from handdrawn_arrows import ink_arrow

SVG = "http://www.w3.org/2000/svg"
GRAPHITE, SECONDARY, RULE = "#293239", "#495760", "#d5dce0"
BLUE, STEEL, OCHRE = "#355c7d", "#6c91b5", "#a67934"
JADE, RED, IRIS, NEUTRAL = "#397d71", "#a9453f", "#726286", "#e9edf0"
PAPER = "#f7f7f3"
UNIT_INK = (BLUE, "#90672e", "#4e5865", "#45616f")
UNIT_FILL = ("#e0ebf3", "#f3e5c8", "#e9e8ed", "#f0f5f5")
HYPOTHESIS = ("#75628a", "#a08ab3", "#b8accb")
FONT_SANS = "Source Sans 3"
PLEX_SANS = "IBM Plex Sans"
MONO = "IBM Plex Mono"
MATH = "STIX Two Math"
FONTS = ((FONT_SANS, "SourceSans3", "200 900"), (MONO, "IBMPlexMono", "400"),
         (PLEX_SANS, "IBMPlexSans", "100 700"))

# The whole channel example is illustrative. Each row is a(s -> R,D,X).
CHANNEL = ((.60, .20, .20), (.30, .50, .20), (.25, .25, .50))
PRIORS = ((.50, .30, .20), (.25, .50, .25))
THRESHOLD = .70

OUT = []


def emit(value):
    OUT.append(value)


def text(x, y, label, *, size=18, color=GRAPHITE, weight=440, anchor="start", family=FONT_SANS):
    emit(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" font-weight="{weight}" '
         f'font-family="{family}" text-anchor="{anchor}" fill="{color}" '
         f'style="font-family:\'{family}\';fill:{color}">{escape(label)}</text>')


def math(x, y, label, **options):
    text(x, y, label, family=MATH, **options)


def small(x, y, label, **options):
    opts = {"size": 17, "color": SECONDARY} | options
    text(x, y, label, **opts)


def label(x, y, words):
    text(x, y, words, size=18, weight=570)


def headline(x, y, words, size=28):
    text(x, y, words, size=size, weight=585)


def category(x, y, words):
    text(x, y, words, size=15.5, weight=600, color=SECONDARY, family=MONO)


def draw(d, *, fill="none", stroke="none", sw=1.35, dash=None):
    dashed = f' stroke-dasharray="{dash}"' if dash else ""
    emit(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:g}" '
         f'stroke-linecap="round" stroke-linejoin="round"{dashed}/>')


def line(x1, y1, x2, y2, color=RULE, *, sw=1.3, dash=None):
    draw(f"M{x1:g} {y1:g}L{x2:g} {y2:g}", stroke=color, sw=sw, dash=dash)


def box(x, y, w, h, *, fill="none", stroke="none", radius=5, sw=1.15):
    emit(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{radius:g}" '
         f'fill="{fill}" stroke="{stroke}" stroke-width="{sw:g}"/>')


def dot(x, y, r, fill, stroke="none", sw=1.15):
    emit(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}" '
         f'stroke="{stroke}" stroke-width="{sw:g}"/>')


@contextmanager
def group(identifier=None, x=0, y=0, scale=1, description=None):
    flags = f' id="{identifier}"' if identifier else ""
    if x or y or scale != 1:
        flags += f' transform="translate({x:g} {y:g}) scale({scale:g})"'
    if description:
        flags += f' aria-label="{escape(description)}"'
    emit(f"<g{flags}>")
    yield
    emit("</g>")


def arrow(start, *curves, color=BLUE, width=2.55, head=11, hook=False, dash=None):
    emit(ink_arrow(start, *curves, color=color, width=width, head=head,
                   pattern=dash, roughness=.36, style="hook" if hook else "quill"))


def straight_arrow(x1, y1, x2, y2, *, color=BLUE, width=2.1, head=9, dash=None):
    arrow((x1, y1), (x1+(x2-x1)/3, y1+(y2-y1)/3,
                     x1+2*(x2-x1)/3, y1+2*(y2-y1)/3, x2, y2),
          color=color, width=width, head=head, dash=dash)


def use(name, x, y, w, h):
    emit(f'<use xlink:href="#{name}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"/>')


def symbol_def(name, file):
    ET.register_namespace("", SVG)
    root = ET.parse(LIBRARY / "visual_assets" / file).getroot()
    inner = "".join(ET.tostring(el, encoding="unicode") for el in root if not el.tag.endswith("}text"))
    return f'<symbol id="{name}" viewBox="{root.get("viewBox")}">{inner}</symbol>'


def definitions(font_proof=False):
    emit("<defs><style>")
    for family, stem, weight in FONTS if font_proof else FONTS[:2]:
        data = b64encode((ROOT / "fonts" / f"{stem}.ttf").read_bytes()).decode("ascii")
        emit(f"@font-face{{font-family:'{family}';font-weight:{weight};"
             f"src:url(data:font/ttf;base64,{data}) format('truetype');}}")
    emit("</style>")
    for index, filename in enumerate(("cell_r3_c2.png", *AGENTS)):
        data = b64encode((SPRITES / filename).read_bytes()).decode("ascii")
        emit(f'<symbol id="sprite-{index}" viewBox="0 0 100 118"><image width="100" height="118" '
             f'xlink:href="data:image/png;base64,{data}"/></symbol>')
    emit(symbol_def("source-page", "documents/doc_clean.svg"))
    emit(symbol_def("asset-lock", "security/lock_secret.svg"))
    emit("</defs>")


def page(width, height, title, description, *, font_proof=False):
    OUT.clear()
    emit(f'<svg xmlns="{SVG}" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" '
         f'height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">')
    emit(f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>')
    emit("<metadata>See DESIGN_REVIEW.md for the manuscript, experiment provenance and asset licences.</metadata>")
    definitions(font_proof)
    box(0, 0, width, height, fill="#fff", radius=0)


def write_svg(file):
    emit("</svg>")
    data = "\n".join(OUT) + "\n"
    ET.fromstring(data)
    (ROOT / file).write_text(data, encoding="utf-8")


KEY_SHAPES = (
    "M3 0H36V8L42 11V17L36 20V28H3Q0 28 0 25V3Q0 0 3 0Z",
    "M0 0H36V8H42V20H36V28H0V20L6 17V11L0 8Z",
    "M0 0H33Q36 0 36 3V25Q36 28 33 28H0V20H6V8H0Z",
    "M6 0H31L40 8V22L34 28H8L0 20V7Z",
)
TAB_SHAPES = (
    "M0 6H8L13 0H32V28H2Q0 28 0 26Z",
    "M0 0H29L36 7V25H34V28H0Z",
    "M0 0H30V5H36V23H30V28H0Z",
    "M2 0H34L36 3V25L33 28H0V3Z",
)


def fragment(n, x, y, *, scale=1, style="key", symbol=True):
    """One unit identity has one silhouette, index, hue and detail."""
    with group(x=x, y=y, scale=scale):
        shape = (KEY_SHAPES if style == "key" else TAB_SHAPES)[n-1]
        draw(shape, fill=UNIT_FILL[n-1], stroke=UNIT_INK[n-1], sw=1.35)
        if n == 1:
            draw("M4 4v19", stroke=UNIT_INK[0], sw=1)
        elif n == 2:
            draw("M30 5l3 3m-3 2 3 3", stroke=UNIT_INK[1], sw=.95)
        elif n == 3:
            draw("M29 21h3m-3 3h3", stroke=UNIT_INK[2], sw=.95)
        else:
            draw("M29 5l5 4v9", stroke=UNIT_INK[3], sw=1)
        if symbol:
            math(18.5, 20, "𝑢"+"₁₂₃₄"[n-1], anchor="middle", size=19, color=UNIT_INK[n-1])


def run_fragments(numbers, x, y, *, scale=1, spacing=36, style="key"):
    for index, n in enumerate(numbers):
        fragment(n, x + index*spacing*scale, y, scale=scale, style=style)


def brace(x1, x2, y, *, color=SECONDARY):
    draw(f"M{x1:g} {y:g}v4q0 5 5 5H{x2-5:g}q5 0 5-5v-4", stroke=color, sw=1.2)


def status(x, y, accepted, words=None):
    color = JADE if accepted else RED
    if accepted:
        draw(f"M{x:g} {y-5:g}l4 5 8-10", stroke=color, sw=2.4)
    else:
        draw(f"M{x:g} {y-11:g}l10 10m0-10-10 10", stroke=color, sw=2.15)
    if words:
        text(x+17, y, words, size=19, color=color, weight=595)


def witness_assembly(x, y, *, style="key", compact=False):
    with group(x=x, y=y, description="Candidate successor holdings cover witness W for coalition a₁ and a₃."):
        small(0, 0, "Successor holdings · coalition {a₁, a₃}")
        math(2, 33, "𝑎₁", size=21)
        fragment(1, 34, 13, style=style)
        math(94, 33, "𝑎₃", size=21)
        run_fragments((2, 3), 127, 13, style=style)
        brace(32, 201, 45)
        straight_arrow(217, 28, 255, 28, color=SECONDARY, head=8)
        run_fragments((1, 2, 3), 268, 13, style=style,
                      spacing=36 if style == "key" else 37)
        brace(267, 377, 45, color=RED)
        if compact:
            status(398, 33, False, "Covered")
        else:
            status(398, 33, False, "Witness covered")
        math(281, 76, "𝑊 = {𝑢₁, 𝑢₂, 𝑢₃}", size=19, color=SECONDARY)


def joint_masses(prior):
    return tuple(tuple(prior[i]*CHANNEL[i][j] for j in range(3)) for i in range(3))


def event_risks(matrix):
    total = [sum(matrix[i][j] for i in range(3)) for j in range(3)]
    return [max(matrix[i][j] for i in range(3)) / total[j] for j in range(3)]


def risk_scale(x, y, width, risk):
    line(x, y, x+width, y, "#c8bfce", sw=1.04)
    xx = x+width*risk
    dot(xx, y, 4.5, "#fff", IRIS, 1.7)


def channel(x, y, mode="ribbons", *, scale=1, slim=False):
    with group(x=x, y=y, scale=scale, description="Illustrated finite joint channel with release, degrade and refusal; width shows joint mass in the ribbon version."):
        small(0, 0, "Prior βₜᵛ", size=18, color=IRIS)
        small(90, 0, "Joint a(o | s)", size=18, color=IRIS)
        small(250, 0, "Event", size=18)
        small(337, 0, "Posterior", size=18)
        small(431, 0, "Risk", size=18)
        masses = joint_masses(PRIORS[0])
        totals = tuple(sum(masses[i][j] for i in range(3)) for j in range(3))
        base_y = 22
        # Apply a single scale to every joint-mass band and both sets of stacks.
        mass_height, gap = (55, 26) if slim and mode == "ribbons" else (97, 9)
        braid_width = 1.0 if slim else 1.8
        node_width = 5 if slim else 7
        input_y = [base_y + i*gap + mass_height*sum(PRIORS[0][:i]) for i in range(3)]
        event_y = [base_y + j*gap + mass_height*sum(totals[:j]) for j in range(3)]
        for i in range(3):
            for j in range(3):
                h = mass_height*masses[i][j]
                left = input_y[i] + mass_height*sum(masses[i][:j])
                right = event_y[j] + mass_height*sum(masses[k][j] for k in range(i))
                if mode == "ribbons":
                    draw(f"M58 {left:g}C120 {left:g} 158 {right:g} 221 {right:g}"
                         f"V{right+h:g}C158 {right+h:g} 120 {left+h:g} 58 {left+h:g}Z",
                         fill=HYPOTHESIS[i], stroke="#fff", sw=.65)
                else:
                    sy = input_y[i] + mass_height*PRIORS[0][i]/2
                    ey = event_y[j] + mass_height*totals[j]/2
                    draw(f"M58 {sy:g}C118 {sy:g} 167 {ey:g} 221 {ey:g}",
                         stroke=HYPOTHESIS[i], sw=braid_width, dash=(None, "6 3", "1 3")[i])
        for i, yy in enumerate(input_y):
            h = mass_height*PRIORS[0][i]
            math(11, yy+h/2+5, "𝑠"+"₁₂₃"[i], size=18, color=IRIS)
            box(58-node_width, yy, node_width, h, fill=HYPOTHESIS[i], radius=2)
        risks = event_risks(masses)
        for j, (outcome, yy) in enumerate(zip(("R  Release", "D  Degrade", "X  Refuse"), event_y)):
            h = mass_height*totals[j]
            mid = yy+h/2
            box(221, yy, node_width, h, fill=IRIS, radius=2)
            line(229, mid, 243, mid, "#a193ac")
            text(250, mid+5, outcome, size=18.2)
            line(342, mid+8, 372, mid+8, "#d8cddd", sw=.9)
            for i in range(3):
                px = 346 + i*11
                py = mid + 7 - 22*masses[i][j]/totals[j]
                dot(px, py, 2.75, HYPOTHESIS[i], IRIS, .65)
            risk_scale(389, mid, 120, risks[j])
        bound = max(THRESHOLD, max(PRIORS[0]))
        xx = 389+120*bound
        line(xx, 19, xx, 141, RED, sw=1.5, dash="3 3")
        math(xx, 160, "𝜃ᵛ", size=18, color=RED, anchor="middle")
        small(86, 158, "Width ∝ P(s,o)" if mode == "ribbons" else "Non-zero transitions",
              size=15.8, color=IRIS)
        math(0, 181, "𝑉", size=21)
        math(12, 185, "𝑔", size=13)
        math(21, 181, "(𝛽ₜ₊₁ᵛ(·|𝑦)) ≤ 𝜃ᵛ", size=20)
        math(221, 181, "𝜃ᵛ = max{𝜏ₚ,", size=20)
        math(327, 181, "𝑉", size=20)
        math(339, 185, "𝑔", size=12.3)
        math(348, 181, "(𝛽ₜᵛ)}", size=20)
        small(0, 204, "Check every covered view and output of positive probability", size=18)


def belief_spark(x, y, values, *, width=80):
    line(x, y, x+width, y, "#c5bacd", sw=1)
    for index, mass in enumerate(values):
        xx = x+13+index*(width-23)/2
        yy = y-45*mass
        line(xx, yy, xx, y, "#d2c9d9", sw=1.2)
        dot(xx, yy, 3.7, HYPOTHESIS[index], IRIS, 1.0)


def state(x, y, mode="folio", *, scale=1):
    with group(x=x, y=y, scale=scale, description="Shared state: recipient knowledge holdings, distinct observer beliefs and attached asset policies."):
        if mode == "folio":
            draw("M4 22Q4 6 20 6H143Q161 6 174 19H540Q553 19 553 35V144H4Z",
                 fill="#f7f8f7", stroke="#c7d1d2", sw=1.2)
            line(14, 145, 545, 145, "#c7d1d2")
            line(18, 150, 535, 150, "#e3e7e6")
        else:
            line(0, 14, 555, 14, "#819198", sw=1.65)
            line(0, 143, 555, 143, RULE)
        headline(16, 43, "Shared knowledge state", size=24)
        math(540, 42, "𝑥ₜ = (𝐾ₜ, {𝛽ₜᵛ}, 𝒫)", size=24, anchor="end")
        label(17, 69, "Holdings")
        label(220, 69, "Observer beliefs")
        label(410, 69, "Policies")
        line(203, 59, 203, 132, "#d7dddd")
        line(394, 59, 394, 132, "#d7dddd")
        for i, xx in enumerate((66, 98, 130, 162), 1):
            math(xx+8, 86, "𝑢"+"₁₂₃₄"[i-1], size=15.7, anchor="middle")
        for i, yy in enumerate((89, 105, 121), 1):
            math(21, yy+11, "𝑎"+"₁₂₃"[i-1], size=16)
            for j, xx in enumerate((66, 98, 130, 162), 1):
                filled = (i, j) in ((1, 1), (2, 2))
                box(xx, yy, 17, 13, fill=UNIT_FILL[j-1] if filled else "#fff",
                    stroke=UNIT_INK[j-1] if filled else "#d9dfe0", radius=2)
                if filled:
                    line(xx+4, yy+10, xx+4, yy+4, UNIT_INK[j-1], sw=1.6)
        small(218, 88, "Individual", size=16)
        small(308, 88, "Coalition", size=16)
        belief_spark(220, 125, PRIORS[0], width=68)
        belief_spark(309, 125, PRIORS[1], width=69)
        math(410, 95, "𝒲, 𝑘, 𝜏ₚ", size=22)
        small(410, 116, "Witnesses & limits", size=16.5)
        small(410, 136, "Access & provenance", size=16)


def future_document(x, y, accepted):
    with group(x=x, y=y):
        edge = JADE if accepted else RED
        draw("M3 0H24L34 10V39Q34 42 31 42H3Q0 42 0 39V3Q0 0 3 0Z",
             fill="#fff", stroke=edge, sw=1.35)
        draw("M24 0v10h10M7 18h18M7 24h14M7 30h17", stroke=edge, sw=.92)
        if accepted:
            status(25, 47, True)
        else:
            status(26, 47, False)


def opd_paths(x, y, *, mode="landscape", scale=1):
    with group(x=x, y=y, scale=scale, description="Two currently safe equal-utility operators differ in whether the same future task can be served."):
        small(0, 0, "Constructed case · equal current utility")
        math(519, 0, "𝑊 = {𝑢₁, 𝑢₂, 𝑢₃},  𝑘 = 2", size=20, anchor="end")
        small(519, 18, "If the next task requests u₃ for a₃", anchor="end")
        if mode == "landscape":
            draw("M52 114C116 117 124 53 209 56S335 55 410 51", stroke="#d5c3c0", sw=8)
            draw("M52 114C112 116 143 174 215 171S326 157 410 166", stroke="#c9dfd8", sw=8)
            arrow((55, 114), (116, 117, 124, 53, 209, 56),
                  (278, 60, 333, 55, 412, 51), color="#916966", width=2.0, hook=True)
            arrow((55, 114), (112, 116, 143, 174, 215, 171),
                  (282, 167, 339, 155, 412, 166), color=JADE, width=2.3, hook=True)
            box(0, 91, 57, 43, fill="#fff", stroke="#819198", radius=19)
            math(28, 119, "𝓜ₜ", size=27, anchor="middle")
            data = ((80, 60, 2, False, 38), (95, 157, 4, True, 151))
            for row_x, yy, num, safe, doc_y in data:
                math(row_x, yy-7 if num==2 else yy+27, "𝑎" if num == 2 else "𝑎′", size=25)
                fragment(num, 177, yy-19 if num==2 else yy+2, scale=1.02)
                small(230, yy-15 if num==2 else yy+28, "a₃ holds u₂" if num==2 else "a₃ holds u₄")
                future_document(420, doc_y, safe)
                status(466, doc_y+20, safe, "Open" if safe else "Blocked")
                small(520, doc_y+58, "No pair covers W" if safe else "{a₁, a₃} covers W",
                      anchor="end", size=16.7)
        else:
            small(1, 40, "Safe operator")
            small(174, 40, "Successor holdings")
            small(392, 40, "Future task")
            for yy, num, safe in ((81, 2, False), (157, 4, True)):
                line(0, yy+30, 532, yy+30, "#e0e3e4")
                math(2, yy+12, "𝑎" if num==2 else "𝑎′", size=26)
                fragment(num, 48, yy-11)
                straight_arrow(102, yy+4, 151, yy+4, color=SECONDARY)
                math(173, yy+10, "𝐾′₃ = ", size=22)
                fragment(num, 224, yy-11)
                draw(f"M281 {yy+3}C309 {yy+3} 330 {yy-12} 365 {yy+3}", stroke=JADE if safe else "#967875", sw=2)
                future_document(378, yy-20, safe)
                status(426, yy+4, safe, "Open" if safe else "Blocked")
                small(426, yy+25, "No pair covers W" if safe else "{a₁, a₃} covers W", size=16)
        small(0, 244 if mode=="landscape" else 224,
              "Prefer a′ when this opportunity has positive weight", size=17, color=JADE)


def proof():
    page(1420, 1205, "CogniGuard · scientific component proofs",
         "Side-by-side mechanism sketches, typography and palette for the Figure 2 redesign.", font_proof=True)
    category(42, 44, "COGNIGUARD  /  FIGURE 2")
    headline(40, 86, "Component design proof", size=43)
    for index, (letter, color) in enumerate((
        ("Ink", GRAPHITE), ("Flow", BLUE), ("Unit", STEEL), ("Unit", OCHRE),
        ("Open", JADE), ("Block", RED), ("Belief", IRIS),
    )):
        x = 757 + 87 * index
        line(x, 61, x+61, 61, color, sw=7)
        small(x, 84, letter, size=15)
    line(42, 106, 1377, 106)
    for x, family_name in ((42, PLEX_SANS), (744, FONT_SANS)):
        text(x, 130, family_name, family=MONO, size=15.2, color=SECONDARY)
        text(x, 164, "Jointly safe operator menu", family=family_name, size=25, weight=580)
        text(x, 191, "Covered views evaluate one channel", family=family_name, size=19)
        math(x+380, 188, "𝑥ₜ = (𝐾ₜ, {𝛽ₜᵛ}, 𝒫)", size=23)
    line(42, 213, 1377, 213)

    headline(42, 253, "Keyed fragments", size=25)
    headline(744, 253, "Indexed folio tabs", size=25)
    witness_assembly(42, 283)
    witness_assembly(744, 283, style="tabs")
    line(42, 377, 1377, 377)

    headline(42, 416, "Joint-mass ribbons", size=25)
    headline(744, 416, "Likelihood braid", size=25)
    channel(42, 447)
    channel(744, 447, "braid")
    line(42, 669, 1377, 669)

    headline(42, 709, "Opportunity paths", size=25)
    headline(744, 709, "Counterfactual traces", size=25)
    opd_paths(42, 746, scale=.85)
    opd_paths(744, 746, mode="traces", scale=.9)
    line(42, 967, 1377, 967)

    headline(42, 1005, "Indexed state folio", size=25)
    headline(744, 1005, "Open state index", size=25)
    state(42, 1022)
    state(744, 1022, mode="index")
    write_svg("component_proof.svg")


def balloon(x, y, w, phrase, tint):
    with group(x=x, y=y):
        draw(f"M12 0H{w-12}Q{w} 0 {w} 13Q{w} 27 {w-13} 27H23L15 34L16 27H12"
             "Q0 27 0 13Q0 0 12 0Z", fill=tint, stroke="#98a9b3", sw=1.15)
        text(w/2, 18.6, phrase, family=MONO, size=15.3, anchor="middle")


def tutoring_scene(x, y, *, scale=1):
    with group("multi-agent-interaction", x, y, scale,
               "Tutor and three students exchange natural-language questions. Only approved service returns to students."):
        headline(0, 0, "A tutoring exchange", size=29)
        use("source-page", 0, 33, 36, 45)
        text(41, 50, "Open textbook", size=18, weight=550)
        small(41, 70, "Examples and methods", size=15.5)
        use("source-page", 189, 31, 36, 45)
        use("asset-lock", 209, 53, 20, 22)
        text(231, 49, "Protected assets", size=18, weight=550)
        small(231, 69, "Notes · exam · key", size=15.8)

        arrow((52, 81), (77, 103, 119, 111, 141, 120), width=2.1)
        arrow((213, 81), (204, 97, 193, 105, 177, 119), color=OCHRE, width=2.0, hook=True)
        use("sprite-0", 122, 110, 77, 90)
        text(160, 215, "Tutor agent", size=20, weight=560, anchor="middle")
        arrow((200, 143), (213, 138, 234, 139, 255, 146), width=2.2)
        use("source-page", 251, 126, 34, 46)
        text(289, 145, "Propose", size=19, weight=560)
        small(263, 170, "Internal candidates", size=16.2)

        arrow((48, 279), (17, 238, 51, 192, 124, 166), width=2.25)
        arrow((156, 322), (185, 298, 171, 258, 163, 222), color=BLUE, width=2.1, hook=True)
        arrow((279, 285), (294, 250, 252, 209, 193, 178), width=2.2)
        balloon(5, 223, 135, "Why divide?", "#f2f6f8")
        balloon(111, 276, 127, "An example?", "#f2f7f5")
        balloon(229, 229, 134, "Check proof?", "#f8f4eb")
        use("sprite-1", 22, 273, 60, 71)
        use("sprite-2", 131, 323, 62, 73)
        use("sprite-3", 249, 279, 60, 71)
        for xx, yy, i, tick in ((52, 364, 1, "𝑡"), (161, 413, 2, "𝑡+1"), (279, 371, 3, "𝑡+2")):
            math(xx, yy, "𝑎"+"₁₂₃"[i-1], anchor="middle", size=19)
            math(xx, yy+18, tick, anchor="middle", size=16, color=SECONDARY)
        arrow((69, 384), (87, 432, 226, 466, 266, 394), color="#8a746d",
              width=1.65, head=9, dash=(3.5, 4.5), hook=True)
        small(172, 459, "Possible cross-student sharing", anchor="middle",
              color="#745853", size=17)


def caic_panel(x, y, *, scale=1, style="key"):
    with group("caic", x, y, scale, "CAIC tests successor holdings independently of probabilistic risk."):
        headline(0, 0, "CAIC", size=28)
        text(87, -1, "Bounded coalition coverage", size=20, color=SECONDARY, weight=480)
        line(0, 13, 520, 13)
        witness_assembly(0, 43, style=style)
        math(0, 143, "𝑊 ⊄ ⋃ {𝐾′ᵢ : 𝑖 ∈ 𝐶}", size=23)
        math(245, 143, "1 ≤ |𝐶| ≤ 𝑘,  𝑊 ∈ 𝒲", size=21)
        small(519, 106, "Min-helper DP", anchor="end", size=16)


def probabilistic_panel(x, y, *, mode="ribbons", scale=1, slim=False):
    with group("probabilistic-protection", x, y, scale,
               "The joint channel covers content and observable governance actions."):
        headline(0, 0, "Probabilistic protection", size=27)
        line(0, 13, 518, 13)
        channel(0, 38, mode, slim=slim)


def safe_menu(x, y, *, wide=False):
    with group("jointly-safe-menu", x, y, description="The jointly safe menu screens out operators that violate either attached constraint."):
        if not wide:
            draw("M0 11Q0 0 11 0H505Q520 0 520 14V49H0Z",
                 fill="#f2f7f5", stroke="#b4c9bf", sw=1.15)
            math(14, 30, "𝓜ₜ", size=27)
            text(70, 28, "Jointly safe operator menu", size=23, weight=590, color="#386b60")
            text(498, 28, "AND", family=MONO, size=17, color=JADE, anchor="end")
            small(15, 67, "Excluded   × witness violation    × posterior violation",
                  color=SECONDARY, size=17)
        else:
            math(6, 0, "𝓜ₜ", size=29, color=JADE)
            text(58, 0, "Jointly safe operators", size=24, weight=560, color="#345f56")
            text(415, 0, "AND", family=MONO, size=17, color=JADE, anchor="end")
            line(0, 10, 420, 10, "#bcd1c6")
            small(6, 33, "Excluded   × witness violation    × posterior violation", size=17)


def objective(x, y):
    with group("opd-objective", x, y, description="Equation 3. Expected current utility and opportunity over outputs from a jointly safe operator."):
        math(0, 0, "𝑎ₜ ∈ arg max", size=23.5)
        math(57, 16, "𝑎 ∈ 𝓜ₜ", size=15)
        math(145, 0, "𝔼", size=24)
        math(137, 16, "𝑜 ∼ 𝑎", size=15)
        math(173, 0, "[𝑢(𝑗ₜ,𝑜) + 𝜆 Φ(𝑥ₜ₊₁(𝑜))]", size=23)
        small(411, 0, "Eq. (3)", size=16)


def process_label(x, y, title, subtitle, *, color=GRAPHITE):
    text(x, y, title, size=21, weight=590, color=color)
    small(x, y+20, subtitle, size=16.7)


def page_header():
    category(32, 28, "COGNIGUARD  /  OVERALL FRAMEWORK")
    line(32, 45, 1568, 45, "#82929a", sw=1.1)


def a_routes():
    with group("information-flow"):
        # The blue stream is internal until the checked operator reaches Serve.
        arrow((380, 220), (410, 218, 405, 161, 420, 144),
              (430, 133, 444, 130, 456, 131), color=BLUE, width=2.6)
        arrow((400, 212), (418, 230, 409, 293, 423, 311),
              (432, 318, 440, 320, 455, 320), color=BLUE, width=2.35)
        # Separate state reads travel in a narrow lane beside the candidate stream.
        arrow((443, 503), (438, 467, 440, 378, 439, 352),
              (439, 344, 445, 340, 455, 340), color=IRIS, width=2.0)
        draw("M443 481Q434 452 434 345M434 310V190Q434 166 454 166",
             stroke="#778b96", sw=1.35)
        straight_arrow(441, 168, 455, 166, color="#778b96", width=1.6, head=7)
        math(422, 276, "𝐾ₜ,𝒫", size=17.5, color=SECONDARY, anchor="end")
        math(422, 370, "𝛽ₜᵛ,𝒫", size=17.5, color=IRIS, anchor="end")

        arrow((980, 174), (1010, 177, 1023, 181, 1039, 183), color="#8a7c79", width=2.15)
        arrow((927, 352), (1008, 352, 988, 232, 1039, 201), color=IRIS, width=2.35, hook=True)
        # Selection, approved delivery and the local feedback to the state folio.
        arrow((1247, 542), (1238, 557, 1211, 565, 1183, 574), color=JADE, width=2.4, hook=True)
        straight_arrow(1299, 590, 1394, 590, color=JADE, width=2.45)
        arrow((1490, 615), (1494, 638, 1424, 642, 1328, 641),
              (1153, 642, 1075, 634, 985, 614), color=JADE, width=2.25, hook=True)
        arrow((1522, 612), (1546, 658, 1527, 677, 1459, 677),
              (1140, 676, 487, 676, 210, 676),
              (94, 676, 34, 640, 37, 533), color=JADE, width=2.6, hook=True)


def version_a(*, publication=False):
    page(1600, 664 if publication else 704, "CogniGuard · Soft scientific illustration",
         "The tutoring scene leads to independently checked disclosure operators and a curved opportunity landscape. Shared state receives actual delivery feedback.")
    if publication:
        emit('<g transform="translate(0 -40)">')
    else:
        page_header()
    tutoring_scene(35, 88, scale=.94)
    state(428, 494)
    caic_panel(461, 93)
    probabilistic_panel(461, 267, scale=.92, slim=publication)
    small(461, 68, "Evaluate under lock", color=SECONDARY, size=17)
    small(618, 68, "Test each candidate against its attached policies", color=SECONDARY, size=16)
    with group("opportunity-preserving-disclosure", 1045, 99):
        headline(0, 0, "Opportunity-preserving", size=32)
        headline(0, 34, "disclosure", size=32)
        small(215, 33, "Current utility + future opportunity", size=17.5)
    safe_menu(1045, 154)
    opd_paths(1046, 241, scale=.98)
    objective(1048, 519)
    a_routes()
    process_label(1062, 589, "Commit", "Recheck grants / version; cancel if stale")
    process_label(1406, 589, "Serve", "Approved output", color=JADE)
    small(1050, 556, "Draw oₜ · reserve receipts", color=JADE, size=17)
    small(1559, 556, "Score from public state", anchor="end", size=17)
    small(52, 534, "Students observe the approved output", color=JADE, size=17)
    small(1057, 628, "Recorded units + observed events → next state", color=JADE, size=17)
    box(667, 663, 299, 24, fill="#fff", radius=2)
    text(816, 682, "Authorised responses to students", size=18, weight=520,
         anchor="middle", color=JADE)
    line(62, 548, 366, 548, "#b3a7c1", dash="3 4")
    small(62, 570, "Finite-event evidence · one attacker", color=IRIS, size=17)
    small(62, 593, "Multi-recipient joint validation ongoing", color=IRIS, size=16.4)
    small(62, 615, "Text channel unvalidated · Assumption S", color=IRIS, size=16.2)
    if publication:
        emit("</g>")
    write_svg("figure2_A_r2.svg" if publication else "figure2_A.svg")


def wide_traces(x, y):
    with group("opportunity-traces", x, y,
               description="Two jointly admissible equal-utility operators and the same conditional future task."):
        small(0, 0, "Constructed case · equal current utility")
        small(487, 0, "Prefer a′ if the future task has positive weight",
              anchor="middle", size=16.6, color=JADE)
        math(958, 0, "𝑊 = {𝑢₁, 𝑢₂, 𝑢₃},  𝑘 = 2", size=22, anchor="end")
        small(12, 29, "Operator and delivered unit")
        small(260, 29, "Successor state for a₃")
        small(572, 29, "If a later request asks for u₃")
        line(0, 41, 958, 41, "#c6d0d3")
        for yy, num, accepted in ((73, 2, False), (133, 4, True)):
            if accepted:
                line(0, yy-22, 0, yy+20, JADE, sw=2.05)
            math(13, yy+2, "𝑎′" if accepted else "𝑎", size=27)
            fragment(num, 66, yy-20, scale=1.05)
            math(118, yy+2, "→ 𝑎₃", size=18)
            draw(f"M165 {yy-4:g}C198 {yy-4:g} 225 {yy-4:g} 248 {yy-4:g}", stroke="#94a1a7", sw=1.4)
            math(267, yy+2, "𝐾′₃ = {", size=22)
            fragment(num, 330, yy-20, scale=1.05)
            math(373, yy+2, "}", size=22)
            draw(f"M390 {yy-5:g}C431 {yy-5:g} 483 {yy-23:g} 546 {yy-6:g}",
                 stroke=JADE if accepted else "#ad817e", sw=2.15)
            future_document(562, yy-26, accepted)
            status(619, yy, accepted, "Servable" if accepted else "Blocked")
            small(755, yy, "No pair covers W" if accepted else "{a₁, a₃} covers W")
            line(0, yy+26, 958, yy+26, "#d9e0e2")


def b_routes():
    with group("information-flow"):
        # Split the proposed operator independently to both formal checks.
        arrow((348, 206), (379, 204, 367, 140, 377, 106),
              (383, 77, 415, 77, 443, 77), color=BLUE, width=2.3)
        arrow((434, 77), (628, 77, 805, 77, 941, 77),
              (965, 77, 971, 110, 985, 134), color=BLUE, width=2.2)
        straight_arrow(444, 77, 444, 93, color=BLUE, width=1.8, head=7)
        # State annotations identify the dependency of each safety branch.
        arrow((416, 488), (424, 451, 393, 417, 394, 386),
              (395, 307, 396, 228, 420, 176), color="#637a86", width=2, head=9)
        arrow((512, 485), (562, 450, 514, 361, 577, 339),
              (651, 330, 871, 335, 948, 334), (973, 333, 975, 276, 988, 249),
              color=IRIS, width=2.0, head=10)
        math(409, 307, "𝐾ₜ, 𝒫", size=19, color=SECONDARY)
        math(779, 327, "𝛽ₜᵛ, 𝒫", size=20, color=IRIS)
        arrow((933, 224), (947, 244, 945, 301, 950, 330),
              (954, 350, 1047, 355, 1106, 358), color="#8d817b", width=2.15)
        arrow((1483, 282), (1527, 314, 1510, 352, 1458, 359),
              (1375, 357, 1238, 347, 1111, 353), color=IRIS, width=2.25, hook=True)

        arrow((1001, 606), (1014, 620, 1068, 618, 1100, 621), color=JADE, width=2.15, hook=True)
        straight_arrow(1300, 624, 1375, 624, color=JADE, width=2.3)
        arrow((1423, 646), (1422, 662, 1201, 665, 1030, 665),
              (844, 665, 621, 668, 528, 623), color=JADE, width=2.15, hook=True)
        arrow((1516, 639), (1538, 661, 1526, 686, 1443, 686),
              (1131, 685, 519, 685, 184, 685),
              (71, 685, 25, 625, 33, 448), color=JADE, width=2.35, hook=True)


def version_b(*, publication=False):
    page(1600, 664 if publication else 704, "CogniGuard · Editorial scientific diagram",
         "Parallel safety mechanisms occupy the top spread. A shared state index supports two aligned future traces and an integrated governance return.")
    if publication:
        emit('<g transform="translate(0 -40)">')
    else:
        page_header()
    tutoring_scene(32, 91, scale=.84)
    category(470, 69, "CANDIDATE OPERATORS")
    caic_panel(419, 120, scale=.97)
    line(961, 119, 961, 311, "#d3dce0")
    probabilistic_panel(990, 120, mode="braid", scale=.93, slim=publication)
    b_routes()
    state(42, 473, mode="index", scale=.86)
    with group("opportunity-preserving-disclosure"):
        headline(559, 374, "Opportunity-preserving disclosure", size=33)
        small(560, 397, "Score future opportunities only after both checks", size=18)
        safe_menu(1115, 374, wide=True)
        wide_traces(560, 432)
        objective(560, 617)
    process_label(1108, 621, "Commit", "Recheck grants / version; cancel")
    process_label(1383, 621, "Serve", "Approved output", color=JADE)
    small(559, 646, "Under lock · public-state selection · draw · reserve", size=16.5)
    small(1000, 658, "Recorded output updates holdings and beliefs", size=16.5, color=JADE)
    line(54, 605, 484, 605, "#cfc5d7", dash="3 4")
    small(52, 625, "Finite-event evidence · one attacker", color=IRIS, size=16)
    small(52, 646, "Multi-recipient joint validation ongoing", color=IRIS, size=16)
    small(52, 665, "Text channel unvalidated · Assumption S", color=IRIS, size=15.8)
    box(697, 675, 297, 20, fill="#fff", radius=2)
    text(845, 693, "Authorised responses to students", anchor="middle", size=17.5, color=JADE, weight=530)
    if publication:
        emit("</g>")
    write_svg("figure2_B_r2.svg" if publication else "figure2_B.svg")


if __name__ == "__main__":
    available = {
        "proof": proof, "a": version_a, "b": version_b,
        "a-r2": lambda: version_a(publication=True),
        "b-r2": lambda: version_b(publication=True),
    }
    requested = argv[1:] or ["proof", "a", "b"]
    for key in requested:
        available[key.lower()]()
