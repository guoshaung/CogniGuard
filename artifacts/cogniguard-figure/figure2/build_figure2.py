#!/usr/bin/env python3
"""Draw the CogniGuard Figure 2 source art and embed the approved visual assets."""

from base64 import b64encode
from html import escape
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from build_style_preview import AGENTS, SPRITES, bubble_markup
from handdrawn_arrows import ink_arrow

SVG_NS = "http://www.w3.org/2000/svg"
WIDTH, HEIGHT = 1536, 666
INK, MUTED = "#344054", "#526477"
BLUE, TEAL, AMBER, CORAL, PURPLE = "#557fa9", "#427e73", "#9a702f", "#a65251", "#7f6c9f"
PALE = {"blue": "#eaf2f8", "teal": "#eaf4ef", "amber": "#f8eed9",
        "coral": "#f8ebe8", "purple": "#f1ebf7", "paper": "#f6f2e8"}
TEXT_STYLES = {
    "heading": ("IBM Plex Sans", 25, 650, INK),
    "title": ("IBM Plex Sans", 22, 650, INK),
    "label": ("IBM Plex Sans", 18, 600, INK),
    "body": ("IBM Plex Sans", 17, 450, INK),
    "note": ("IBM Plex Sans", 15.8, 450, MUTED),
    "small": ("IBM Plex Sans", 14.3, 500, MUTED),
    "mono": ("IBM Plex Mono", 14.5, 400, INK),
    "math": ("STIX Two Math", 19, 400, INK),
}
ASSET_PATHS = {
    "book": "documents/doc_clean.svg",
    "exam": "documents/doc_annotated_nl.svg",
    "padlock": "security/lock_secret.svg",
    "witness": "knowledge_units/ku_witness_diamond.svg",
    "puzzle-blue": "knowledge_units/ku_puzzle_left.svg",
    "puzzle-amber": "knowledge_units/ku_puzzle_right_match.svg",
    "puzzle-teal": "knowledge_units/ku_puzzle_right_mismatch.svg",
    "unit-alternate": "knowledge_units/ku_token_circle.svg",
    "task-active": "documents/task_card_active.svg",
    "task-blocked": "documents/task_card_blocked.svg",
    "task-served": "documents/task_card_served.svg",
}
ART = []


def add(markup):
    ART.append(markup)


def txt(x, y, words, role="body", *, fill=None, anchor="start", size=None, weight=None):
    family, nominal_size, nominal_weight, nominal_fill = TEXT_STYLES[role]
    return (
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size or nominal_size}" '
        f'font-weight="{weight or nominal_weight}" text-anchor="{anchor}" '
        f'fill="{fill or nominal_fill}" '
        f'style="font-family:\'{family}\';fill:{fill or nominal_fill}">{escape(words)}</text>'
    )


def line(x1, y1, x2, y2, stroke="#d8dfe2", width=1.2, dash=None):
    pattern = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<path d="M{x1} {y1}L{x2} {y2}" fill="none" stroke="{stroke}" stroke-width="{width}" '
        f'stroke-linecap="round"{pattern}/>')


def rect(x, y, w, h, fill, stroke="none", rx=7, sw=1.15, dash=None):
    pattern = f' stroke-dasharray="{dash}" stroke-linecap="round"' if dash else ""
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{pattern}/>')


def frame(x, y, width, height, color, *, dash="7 5", radius=13):
    rect(x, y, width, height, "none", color, radius, 1.75, dash)


def arrow(start, *curve, color=BLUE, width=2.5, head=11, pattern=None, hook=False):
    add(ink_arrow(start, *curve, color=color, width=width, head=head, pattern=pattern,
                  style="hook" if hook else "quill", roughness=.72))


def link(x1, y1, x2, y2, color=BLUE, *, width=2.5, head=10, pattern=None):
    arrow((x1, y1), (x1+(x2-x1)/3, y1+(y2-y1)/3,
                     x1+2*(x2-x1)/3, y1+2*(y2-y1)/3, x2, y2),
          color=color, width=width, head=head, pattern=pattern)


def use(asset, x, y, w, h):
    add(f'<use xlink:href="#{asset}" x="{x}" y="{y}" width="{w}" height="{h}"/>')


def sprite(index, x, y, width):
    height = width * 1.18
    add(f'<use xlink:href="#sprite-{index}" x="{x}" y="{y}" width="{width}" height="{height:.2f}"/>')


def heading(x, y, title, color=INK, size=None):
    add(txt(x, y, title, "heading", fill=color, size=size))


def bubble(kind, x, y, words, scale=1.0):
    add(f'<g transform="translate({x} {y}) scale({scale})">')
    add(bubble_markup(kind, include_label=False))
    add(txt(34, 25, words, "mono", size=13.5))
    add("</g>")


def unit(x, y, number, width=32, height=23):
    asset = {1: "puzzle-blue", 2: "puzzle-amber", 3: "puzzle-teal", 4: "unit-alternate"}[number]
    use(asset, x, y, width, height)
    center = x + width * (.61 if number in (2, 3) else .50 if number == 4 else .40)
    add(txt(center, y + height * .63, "u" + "₁₂₃₄"[number-1], "math", anchor="middle",
            size=height * .65, fill=TEAL if number in (3, 4) else (AMBER if number == 2 else BLUE)))


BELIEF_COLORS = ("#705786", "#a68aba", "#d8c7e5")


def belief_strip(x, y, width, height, masses):
    """Three illustrative probability masses in order of their secret hypotheses."""
    half = height / 2
    first_end = x + width * masses[0]
    second_end = first_end + width * masses[1]
    bottom = y + height
    rect(x, y, width, height, BELIEF_COLORS[2], rx=half)
    add(f'<path d="M{x+half:g} {y:g}H{first_end:g}V{bottom:g}H{x+half:g}'
        f'Q{x:g} {bottom:g} {x:g} {y+half:g}Q{x:g} {y:g} {x+half:g} {y:g}Z"'
        f' fill="{BELIEF_COLORS[0]}"/>')
    rect(first_end, y, second_end-first_end, height, BELIEF_COLORS[1], rx=0)
    for boundary in (first_end, second_end):
        line(boundary, y+.8, boundary, bottom-.8, "#fff", 1.5)
    rect(x, y, width, height, "none", "#816992", half, .8)


def belief_key(x, y, scale=1):
    for i, color in enumerate(BELIEF_COLORS):
        left = x + i * 57 * scale
        rect(left, y - 10 * scale, 11 * scale, 10 * scale, color, rx=2 * scale)
        add(txt(left + 16 * scale, y-1, "s" + "₁₂₃"[i], "math", size=15 * scale))


def load_asset(asset, path):
    node = ET.parse(ROOT.parent / "visual_assets" / path).getroot()
    # Shape art is reused from the style library. The surrounding diagram sets paper notation.
    body = []
    for child in node:
        for parent in child.iter():
            for sub in list(parent):
                if sub.tag.endswith("}text"):
                    parent.remove(sub)
        if not child.tag.endswith("}text"):
            body.append(ET.tostring(child, encoding="unicode"))
    return f'<symbol id="{asset}" viewBox="{node.get("viewBox")}">{"".join(body)}</symbol>'


def definitions():
    ET.register_namespace("", SVG_NS)
    fonts = (("IBM Plex Sans", "IBMPlexSans", "100 700"), ("IBM Plex Mono", "IBMPlexMono", "400"))
    css_parts = []
    for family, stem, weight in fonts:
        blob = b64encode((ROOT / "fonts" / f"{stem}.ttf").read_bytes()).decode("ascii")
        css_parts.append(f"@font-face{{font-family:'{family}';font-weight:{weight};"
                         f"src:url(data:font/ttf;base64,{blob}) format('truetype');}}")
    assets = [load_asset(asset, path) for asset, path in ASSET_PATHS.items()]
    for index, name in enumerate(("cell_r3_c2.png", *AGENTS)):
        data = b64encode((SPRITES / name).read_bytes()).decode("ascii")
        assets.append(f'<symbol id="sprite-{index}" viewBox="0 0 100 118"><image width="100" '
                      f'height="118" xlink:href="data:image/png;base64,{data}"/></symbol>')
    return "<defs><style>\n" + "\n".join(css_parts) + "\n</style>\n" + "\n".join(assets) + "</defs>"


def service_scene():
    add('<g id="service-environment">')
    frame(16, 20, 313, 492, "#849bae", dash="8 5", radius=15)
    heading(24, 44, "Multi-agent tutoring", size=25)
    # Resources, tutoring agent and candidate proposal.
    use("book", 23, 79, 39, 47)
    add(txt(65, 99, "Open textbook", "label", size=17))
    add(txt(65, 119, "Open examples", "note", size=15))
    use("exam", 186, 79, 38, 46)
    use("padlock", 209, 102, 21, 21)
    add(txt(229, 96, "Private notes", "label", size=15.3))
    add(txt(232, 117, "Exam & key", "note", size=15))
    arrow((61, 130), (80, 153, 104, 164, 124, 166), color=BLUE, width=2)
    arrow((206, 125), (206, 142, 191, 156, 176, 162), color=AMBER, width=2, hook=True)
    sprite(0, 120, 143, 69)
    add(txt(152, 235, "Tutor agent", "label", anchor="middle"))
    arrow((192, 175), (205, 166, 219, 167, 229, 173), color=BLUE, width=2)
    rect(230, 150, 91, 62, PALE["paper"], "#cbbd9f", 10)
    use("book", 238, 154, 26, 32)
    add(txt(263, 173, "Draft", "label", size=16))
    add(txt(243, 200, "Internal only", "note", size=14))

    # Multiple rounds drawn as questions that point inward and one authorised return.
    arrow((51, 308), (18, 267, 40, 217, 115, 188), color=BLUE, width=2.2)
    arrow((156, 336), (173, 307, 164, 270, 157, 243), color=TEAL, width=2.25, hook=True)
    arrow((265, 308), (294, 249, 258, 232, 195, 198), color=BLUE, width=2.2)
    bubble("left", 21, 239, "Why divide?", .87)
    bubble("right", 102, 284, "An example?", .89)
    bubble("warning", 192, 236, "Check proof?", .89)

    sprite(1, 37, 304, 51)
    sprite(2, 131, 335, 53)
    sprite(3, 236, 304, 52)
    for x, y, symbol, step in ((62, 383, "a₁", "t"), (157, 416, "a₂", "t+1"), (263, 383, "a₃", "t+2")):
        add(txt(x, y, symbol, "mono", anchor="middle", size=16))
        add(txt(x, y + 18, step, "math", anchor="middle", size=16, fill=MUTED))
    arrow((76, 407), (94, 436, 209, 455, 253, 410), color=CORAL, width=2.0,
          pattern=(5.2, 4.5), hook=True)
    add(txt(170, 454, "Potential sharing", "note", anchor="middle", fill=CORAL))
    line(31, 480, 292, 480, "#bccbd6", 1)
    add(txt(34, 503, "Students observe the approved output", "note", fill=TEAL, size=15.0))
    add('</g>')


def state_panel():
    add('<g id="knowledge-state">')
    rect(343, 121, 322, 371, "#eae2d2", "#e2d6bc", 21)
    add('<path d="M357 105H488C512 105 514 120 537 120H638Q659 120 659 140V477Q659 488 '
        '648 488H354Q337 488 337 471V125Q337 105 357 105Z" fill="#f6f2e8" stroke="#ab9872" '
        'stroke-width="1.85" stroke-dasharray="9 5" stroke-linecap="round"/>')
    heading(353, 139, "Knowledge State Model", size=23)
    add(txt(353, 170, "𝑥ₜ = (𝐾ₜ, {𝛽ₜᵛ}, 𝒫)", "math", size=25))

    rect(348, 181, 300, 126, "#fffdf8", "#cdbd9e", 9, 1.1, "4 4")
    add(txt(356, 199, "Holdings", "label"))
    add(txt(646, 199, "receipts + provenance", "note", anchor="end", size=14.2))
    for index, x in enumerate((422, 478, 534, 590), 1):
        add(txt(x + 16, 224, "u" + "₁₂₃₄"[index-1], "math", anchor="middle", size=19))
    add('<g id="initial-holdings-matrix" aria-label="Initial holdings for the constructed OPD example">')
    for row, y in enumerate((232, 257, 282)):
        add(txt(370, y + 16, "a" + "₁₂₃"[row], "mono"))
        for col, x in enumerate((422, 478, 534, 590)):
            fill = "#d8e7f3" if (row, col) == (0, 0) else "#f1e2bb" if (row, col) == (1, 1) else "#fffdf7"
            stroke = "#86a8c4" if (row, col) == (0, 0) else "#c9a362" if (row, col) == (1, 1) else "#e1d8c7"
            rect(x, y, 33, 20, fill, stroke, 4)
            if (row, col) in ((0, 0), (1, 1)):
                add(txt(x+16.5, y+15.2, "●", "note", size=13, fill=BLUE if row == 0 else AMBER, anchor="middle"))
    add('</g>')

    rect(348, 315, 300, 99, "#fbf7fc", "#b49fc9", 9, 1.2, "5 4")
    add(txt(356, 341, "Observer-specific beliefs", "label"))
    add(txt(353, 365, "Individual", "note", fill=PURPLE))
    add(txt(502, 365, "Coalition", "note", fill=PURPLE))
    add(txt(455, 365, "𝛽ₜᵛ", "math", size=18, anchor="end", fill=PURPLE))
    add(txt(619, 365, "𝛽ₜᵛ′", "math", size=18, anchor="end", fill=PURPLE))
    belief_strip(356, 375, 104, 13, (.45, .35, .20))
    belief_strip(506, 375, 111, 13, (.25, .57, .18))
    line(478, 352, 478, 391, "#dcd0e5")
    add(txt(357, 406, "Width = probability", "note", size=13.8, fill="#68567b"))
    belief_key(487, 407, .86)

    rect(348, 422, 300, 56, "#fffcf3", "#c7b896", 9, 1.1, "4 4")
    use("padlock", 351, 429, 35, 38)
    add(txt(392, 444, "Asset policies 𝒫", "label"))
    add(txt(392, 469, "Witnesses 𝒲 · k · τₚ · permissions", "note", size=14.4))
    add('</g>')


def semantics():
    add('<g id="dual-safety-semantics">')
    frame(706, 91, 359, 434, "#9280a8", dash="10 5", radius=14)
    heading(715, 115, "Dual safety semantics", size=24)
    # Upper and lower panels use different shapes and independent state inputs.
    rect(716, 127, 340, 153, "#fbf4ee", "#bd8c73", 13, 1.4, "5 4")
    line(727, 142, 727, 265, "#c59476", 3)
    add(txt(739, 154, "CAIC", "title", fill="#8d5547"))
    add(txt(808, 154, "Bounded witness coverage", "note", fill="#815344"))
    add(txt(741, 180, "Candidate successor holdings", "note", size=15))
    add(txt(744, 213, "a₁", "mono"))
    unit(766, 192, 1, 37, 28)
    add(txt(810, 213, "a₃", "mono"))
    unit(831, 192, 2, 38, 28)
    unit(865, 192, 3, 36, 28)
    add('<path d="M743 224v5q0 4 4 4h150q4 0 4-4v-5" fill="none" stroke="#b77968" stroke-width="1.5"/>')
    link(910, 204, 944, 204, CORAL, head=8)
    use("witness", 947, 185, 41, 40)
    add(txt(967, 209, "𝑊", "math", anchor="middle", size=19, fill=CORAL))
    add(txt(988, 207, "Unsafe", "note", fill=CORAL, size=16))
    add(txt(740, 251, "𝑊 ⊄ ⋃ {𝐾′ᵢ : 𝑖 ∈ 𝐶}", "math", size=18.8))
    add(txt(906, 251, "∀ 𝑊∈𝒲, 1≤|𝐶|≤𝑘", "math", size=17.3))
    add(txt(1037, 272, "Minimum-helper DP", "small", anchor="end", fill="#815344"))

    add('<path d="M731 294H1036Q1056 294 1056 315V465Q1056 482 1038 482H734Q716 482 716 464'
        'V311Q716 294 731 294Z" fill="#f4eff8" stroke="#a48cb8" stroke-width="1.45" stroke-dasharray="8 5" stroke-linecap="round"/>')
    line(727, 309, 727, 466, "#ad98c2", 3)
    add(txt(739, 322, "Probabilistic protection", "title", fill="#6b5487", size=21))
    add(txt(740, 347, "Priors by view", "note", size=14.7))
    add(txt(844, 347, "Joint a(o|s)", "note", size=14.7))
    add(txt(991, 347, "Bayes", "note", size=14.7))
    add(txt(740, 368, "v", "math", size=16, fill=PURPLE))
    add(txt(738, 397, "v′", "math", size=16, fill=PURPLE))
    belief_strip(757, 358, 60, 12, (.46, .34, .20))
    belief_strip(757, 386, 60, 12, (.26, .55, .19))
    link(822, 382, 842, 382, PURPLE, head=6, width=1.7)
    for y1, y2 in ((362, 360), (362, 380), (379, 380), (379, 400), (396, 360), (396, 400)):
        add(f'<path d="M849 {y1} C866 {y1} 870 {y2} 888 {y2}" fill="none" stroke="#a38dbb" stroke-width="1.3"/>')
    for y in (362, 379, 396):
        add(f'<circle cx="849" cy="{y}" r="3.1" fill="#fff" stroke="{PURPLE}" stroke-width="1.25"/>')
    for y, label in ((360, "R Release"), (380, "D Degrade"), (400, "X Refuse")):
        add(f'<circle cx="888" cy="{y}" r="3.1" fill="#fff" stroke="{PURPLE}" stroke-width="1.25"/>')
        add(txt(898, y+5, label, "note", size=14.4, fill="#57476b"))
    link(966, 383, 985, 383, PURPLE, width=1.6, head=6)
    belief_strip(990, 358, 53, 12, (.19, .64, .17))
    belief_strip(990, 386, 53, 12, (.22, .56, .22))
    line(739, 417, 1042, 417, "#ddcfe7")
    for x, y, expression, size in (
        (739, 439, "𝑉", 19), (750, 442, "𝑔", 12),
        (758, 439, "(𝛽ₜ₊₁ᵛ(·|𝑦)) ≤ max{𝜏ₚ,", 19),
        (924, 439, "𝑉", 19), (935, 442, "𝑔", 12), (942, 439, "(𝛽ₜᵛ)}", 19),
    ):
        add(txt(x, y, expression, "math", size=size, fill="#57476b"))
    add(txt(740, 465, "Every covered view and possible output", "note", size=15))
    add('</g>')


def opportunity():
    add('<g id="opportunity-preserving-disclosure">')
    frame(1089, 20, 425, 481, "#779e8c", dash="8 5", radius=15)
    heading(1097, 44, "Opportunity-preserving disclosure", size=24)
    add(txt(1098, 68, "Current utility + future opportunities", "note", size=17))

    add(txt(1099, 100, "Example candidates excluded before scoring", "note", size=15.2))
    for x, color, fill, label in ((1098, CORAL, PALE["coral"], "Witness violation"),
                                  (1306, PURPLE, PALE["purple"], "Posterior violation")):
        rect(x, 112, 197, 36, fill, color, 8, .95, "4 3")
        add(txt(x+13, 135, "×", "label", fill=color, size=20))
        add(txt(x+33, 135, label, "note", fill=color, size=15.3))

    add(txt(1099, 169, "Constructed example", "note", size=15.2))
    add(txt(1500, 169, "𝑊 = {𝑢₁, 𝑢₂, 𝑢₃} · 𝑘 = 2", "math", size=19, anchor="end"))

    # Independent safety predicates meet at the safe-menu boundary.
    rect(1098, 183, 405, 59, "#edf5ef", "#80a694", 11, 1.45, "7 4")
    rect(1094, 250, 413, 172, "none", "#9bb9a9", 9, 1.15, "5 4")
    add(txt(1114, 208, "𝓜ₜ", "math", size=26, fill=TEAL))
    add(txt(1162, 207, "Jointly safe operator menu", "label", fill="#336e60", size=19))
    add(txt(1115, 230, "Every output satisfies the applicable policies", "note", size=15.3))

    add('<path d="M1112 242Q1112 248 1099 248Q1087 248 1087 258V389" fill="none" '
        'stroke="#a5bfb2" stroke-width="1.2" stroke-linecap="round"/>')
    link(1087, 310, 1097, 310, TEAL, width=1.2, head=5)
    link(1087, 391, 1097, 391, TEAL, width=1.2, head=5)
    add(txt(1099, 269, "Same immediate utility", "label", size=16.8))
    add(txt(1503, 268, "If a future task asks a₃ for u₃", "note", anchor="end", size=15.2))

    for y, operator, number, result, reason, theme in (
        (302, "𝑎", 2, "Blocked", "{a₁, a₃} covers W", CORAL),
        (383, "𝑎′", 4, "Servable", "Every pair misses W", TEAL),
    ):
        top = y - 16
        rect(1098, top, 91, 52, "#fffdf8" if number == 2 else PALE["teal"],
             "#d9cab0" if number == 2 else "#9ab9aa", 8)
        add(txt(1110, y + 2, operator, "math", size=23, fill=INK))
        if number == 4:
            add(txt(1179, y, "OPD", "small", fill=TEAL, anchor="end", size=13.5))
        add(txt(1109, y + 24, "u" + ("₂" if number == 2 else "₄") + " → a₃", "mono", size=15.2))
        link(1193, y + 9, 1219, y + 9, BLUE if number == 2 else TEAL, width=2.2, head=8)
        add(txt(1224, y, "a₃ now holds", "note", size=14))
        unit(1247, y + 6, number, 42, 30)
        link(1297, y + 9, 1328, y + 9, theme, width=2.2, head=8)
        asset = "task-blocked" if number == 2 else "task-served"
        use(asset, 1331, top, 171, 54)
        add(txt(1343, y + 1, result, "label", fill=theme, size=18))
        add(txt(1343, y + 24, reason, "note", fill=theme, size=15.0))

    line(1098, 428, 1503, 428, "#cadbd2")
    add(txt(1099, 450, "𝑎ₜ ∈ arg max", "math", size=23))
    add(txt(1152, 466, "𝑎 ∈ 𝓜ₜ", "math", size=13.8))
    add(txt(1237, 450, "𝔼", "math", size=24, fill=TEAL))
    add(txt(1229, 466, "𝑜 ∼ 𝑎", "math", size=13.8, fill=TEAL))
    add(txt(1264, 450, "[𝑢(𝑗ₜ,𝑜) + 𝜆 Φ(𝑥ₜ₊₁(𝑜))]", "math", size=22))
    add(txt(1099, 489, "Score with the public posterior", "note", size=15))
    add(txt(1503, 488, "Eq. (3)", "note", size=14.1, anchor="end"))
    add('</g>')


def cross_region_routes():
    add('<g id="inter-region-routes">')
    # The candidate is internal. Earlier state flows remain separate at the crossing.
    arrow((322, 172), (340, 155, 319, 100, 343, 84),
          (384, 61, 619, 85, 685, 79), color=BLUE, width=2.55, head=11)
    add(txt(374, 64, "Candidate operators proposed internally", "note", fill=BLUE, size=16.4))
    line(694, 79, 694, 229, "#8ca7bf", 1.9)
    line(694, 252, 694, 328, "#8ca7bf", 1.9)
    arrow((694, 164), (702, 164, 710, 164, 726, 165), color=BLUE, width=2.1, head=8)
    arrow((694, 328), (703, 328, 711, 328, 726, 328), color=BLUE, width=2.1, head=8)
    link(660, 240, 715, 240, TEAL, width=2.6, head=9)
    link(660, 389, 715, 389, PURPLE, width=2.5, head=9)
    arrow((1057, 215), (1068, 214, 1074, 211, 1095, 210),
          color="#b27d67", width=2.65, head=9)
    arrow((1057, 383), (1085, 382, 1071, 295, 1075, 266),
          (1077, 243, 1079, 232, 1095, 228), color=PURPLE, width=2.6, head=9, hook=True)
    add('</g>')


def boundary_annotations():
    add('<g id="validation-and-representation">')
    link(340, 503, 373, 503, PURPLE, pattern=(4.2, 3.8), width=1.6, head=6)
    add(txt(381, 508, "Text-to-event transfer requires Assumption S", "note",
            size=14.2, fill="#6b5487"))
    add(txt(381, 525, "Natural-language channel unvalidated", "note",
            size=14.2, fill="#6b5487"))
    add(txt(716, 502, "Finite events · single-attacker joint evaluation", "note",
            size=14.5, fill="#6b5487"))
    add(txt(716, 520, "Multi-recipient joint validation remains open", "note",
            size=14.2, fill="#6b5487"))
    add('</g>')


def lifecycle():
    add('<g id="lifecycle-governance">')
    frame(17, 552, 1497, 96, "#849f94", dash="10 5", radius=13)
    # Feedback is from the realised observation; a separate path returns approved service.
    arrow((1468, 582), (1502, 579, 1511, 558, 1507, 538),
          (1505, 523, 1456, 531, 1419, 531),
          (1170, 531, 943, 532, 699, 531),
          (661, 531, 645, 521, 646, 487), color=TEAL, width=2.25, head=12, hook=True)
    add(txt(899, 547, "Recorded units and observations update xₜ₊₁", "note",
            size=15.3, anchor="middle", fill=TEAL))

    # The OPD choice returns to evaluation; drawing and reservation precede commit.
    rect(1077, 525, 10, 11, "#fff", rx=0)
    arrow((1453, 494), (1450, 513, 1239, 503, 1103, 510),
          (1068, 510, 1083, 533, 1081, 545), (1080, 561, 905, 553, 721, 555),
          (695, 555, 680, 561, 665, 568),
          color=BLUE, width=2.0, head=10)
    add(txt(1417, 490, "Select aₜ", "note", anchor="end", size=14.5, fill=BLUE))

    heading(25, 577, "Lifecycle", size=21)
    add(txt(25, 599, "Governance", "note", size=14.5))
    stages = (
        (190, 237, "Propose", "Form internal candidates"),
        (478, 334, "Evaluate", "Lock store · filter · select · draw · reserve"),
        (894, 285, "Commit", "Recheck authorisation and version"),
        (1261, 216, "Serve", "Deliver approved output"),
    )
    for x, width, name, note in stages:
        rect(x - 9, 559, width, 48, PALE["teal"] if name == "Serve" else "none",
             "#a5b8ad", 7, 1.15, "4 4")
        add(txt(x, 577, name, "title", size=22 if name != "Serve" else 23,
                fill=TEAL if name == "Serve" else INK))
        add(txt(x, 600, note, "note", size=16))
    link(421, 574, 466, 574, BLUE, width=2.45, head=12)
    link(807, 574, 882, 574, INK, width=2.45, head=12)
    link(1174, 574, 1248, 574, TEAL, width=2.45, head=12)
    add(txt(478, 622, "Reserved receipts already count as held", "note",
            size=14.2, fill=MUTED))
    add(txt(894, 622, "Cancel on failed recheck or interception", "note",
            size=14.2, fill=MUTED))

    arrow((1359, 608), (1360, 631, 1340, 640, 1304, 640),
          (1007, 640, 595, 638, 223, 640), (130, 641, 40, 644, 27, 596),
          (21, 567, 22, 526, 24, 488), color=TEAL, width=2.45, head=12, hook=True)
    rect(225, 629, 227, 20, "#fff", rx=1)
    add(txt(338, 644, "Authorised student responses", "note", anchor="middle",
            size=15.8, fill=TEAL))
    add('</g>')


def build(destination=ROOT / "cogniguard_overview.svg"):
    ART.clear()
    add(f'<svg xmlns="{SVG_NS}" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
        'aria-labelledby="title desc">')
    add('<title id="title">CogniGuard overall framework</title>')
    add('<desc id="desc">A tutor proposes internal disclosure operators. A shared state provides distinct '
        'holdings and observer beliefs to the CAIC and probabilistic checks. Opportunity-preserving '
        'disclosure selects from the jointly admissible menu, before commit and authorised service.</desc>')
    add('<metadata>Source main2.pdf §§3–7, 8.6 and 10. See figure2_notes.md and the font license files.</metadata>')
    add(definitions())
    rect(0, 0, WIDTH, HEIGHT, "#fff", rx=0)
    rect(7, 7, 1522, 652, "none", "#344054", 17, 2.5)
    service_scene()
    state_panel()
    semantics()
    opportunity()
    cross_region_routes()
    boundary_annotations()
    lifecycle()
    add('</svg>')
    svg = '\n'.join(ART) + '\n'
    ET.fromstring(svg)
    Path(destination).write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else ROOT / "cogniguard_overview.svg")
