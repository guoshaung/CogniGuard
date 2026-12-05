#!/usr/bin/env python3
"""
Build Academic Style & Collected Assets Reference Sheet
(academic_style_and_assets.svg / .png / .pdf)
Pure academic aesthetic (NeurIPS / ACL / ESWA / IEEE):
- Zero AI-slop (no neon gradients, no drop shadows, no SaaS cards)
- Local OFL fonts: Source Sans 3, IBM Plex Sans, IBM Plex Mono, STIX Two Text
- Real handdrawn_arrows.py strokes (quill, hook, ribbon)
- Booktabs-style academic table sample
- Complete visual inventory of all collected assets
"""

import base64
import os
import sys
import xml.etree.ElementTree as ET

BASE_DIR = "/Users/MBP/.gemini/antigravity/scratch/cogniguard-figure"
sys.path.insert(0, BASE_DIR)
from handdrawn_arrows import ink_arrow  # noqa: E402

SVG1_DIR = "/Users/MBP/Pictures/svg/svg1"
SVG2_DIR = "/Users/MBP/Pictures/svg/svg2"
LUCIDE_DIR = os.path.join(BASE_DIR, "visual_assets", "lucide_mit")
VA_DIR = os.path.join(BASE_DIR, "visual_assets")
FONTS_DIR = os.path.join(BASE_DIR, "figure2_redesign", "fonts")

FONT_SANS = "'Source Sans 3', 'IBM Plex Sans', 'Helvetica Neue', sans-serif"
FONT_MONO = "'IBM Plex Mono', 'SF Mono', monospace"
FONT_MATH = "'STIX Two Text', 'Times New Roman', serif"

C = {
    "bg": "#FFFFFF",
    "ink": "#1E293B",
    "ink2": "#475569",
    "muted": "#64748B",
    "rule": "#CBD5E1",
    "rule_dark": "#344054",
    "blue": "#557FA9",
    "blue_l": "#EBF1F6",
    "teal": "#52998C",
    "teal_l": "#EAF4F2",
    "amber": "#B58338",
    "amber_l": "#FBF5EA",
    "coral": "#C66F68",
    "coral_l": "#F9ECEB",
    "lav": "#7E6BA3",
    "lav_l": "#F3F0F8",
}


def png_b64(path: str) -> str:
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")


def _strip_ns(el) -> str:
    tag = el.tag.split("}")[-1]
    attrs = " ".join(f'{k.split("}")[-1]}="{v}"' for k, v in el.attrib.items())
    attr_part = f" {attrs}" if attrs else ""
    children = "".join(_strip_ns(c) for c in el)
    text = (el.text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if children or text:
        return f"<{tag}{attr_part}>{text}{children}</{tag}>"
    return f"<{tag}{attr_part}/>"


def embed_svg(path: str, x: float, y: float, w: float, h: float, stroke_override: str = None) -> str:
    root = ET.parse(path).getroot()
    vb = root.attrib.get("viewBox", "0 0 24 24")
    parts = []
    for child in root:
        tag = child.tag.split("}")[-1]
        if stroke_override:
            attrs = dict(child.attrib)
            attrs["stroke"] = stroke_override
            attrs.setdefault("fill", "none")
            attrs["stroke-width"] = "1.8"
            attr_s = " ".join(f'{k.split("}")[-1]}="{v}"' for k, v in attrs.items())
            parts.append(f"<{tag} {attr_s}/>")
        else:
            parts.append(_strip_ns(child))
    return f'<svg x="{x}" y="{y}" width="{w}" height="{h}" viewBox="{vb}">' + "".join(parts) + "</svg>"


def rule_header(x: float, y: float, w: float, num: str, title: str, subtitle: str = "") -> str:
    out = [
        f'<text x="{x}" y="{y}" font-family="{FONT_SANS}" font-size="12.5" font-weight="700" fill="{C["ink"]}">{num}  {title}</text>',
        f'<line x1="{x}" y1="{y+6}" x2="{x+w}" y2="{y+6}" stroke="{C["rule_dark"]}" stroke-width="0.9"/>',
    ]
    if subtitle:
        out.append(f'<text x="{x+w}" y="{y}" text-anchor="end" font-family="{FONT_SANS}" font-size="9.5" fill="{C["muted"]}">{subtitle}</text>')
    return "\n".join(out)


def build_svg():
    W, H = 1560, 1020
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="{C["bg"]}"/>',
    ]

    # Top Academic Header (no banner box — clean typographic hierarchy)
    s.append(f'<text x="28" y="34" font-family="{FONT_SANS}" font-size="18" font-weight="700" fill="{C["ink"]}">CogniGuard Academic Visual Style &amp; Collected Asset Inventory</text>')
    s.append(f'<text x="28" y="54" font-family="{FONT_SANS}" font-size="10.5" fill="{C["muted"]}">Publication-grade vector standard (ESWA / NeurIPS / ACL): pure white canvas, zero gradients/shadows, local OFL typography, and verified open-license assets</text>')
    s.append(f'<line x1="28" y1="64" x2="{W-28}" y2="64" stroke="{C["rule"]}" stroke-width="0.8"/>')

    # =========================================================================
    # SECTION 1: ANTI-AI-SLOP ACADEMIC RULES & COLOR PALETTE (y: 86..235)
    # =========================================================================
    s.append(rule_header(28, 88, 730, "1.", "Academic Visual Discipline (No AI-Generated Look)", "Strict Restraint"))
    rules = [
        ("White Canvas &amp; Open Whitespace", "Pure #FFFFFF ground; structure via thin 0.8–1.2px rules, not stacked rounded cards."),
        ("Zero Decorative Effects", "No drop shadows, no linear gradients, no 3D bevels, no glowing borders."),
        ("De-saturated Morandi Ink", "Color encodes semantics only (witness, safe, extended, degraded), never decoration."),
        ("Typography &amp; Math Parity", "Source Sans 3 / IBM Plex Sans (8–11pt at 470pt print), IBM Plex Mono, STIX Two Math."),
    ]
    for i, (rt, rd) in enumerate(rules):
        ry = 114 + i * 26
        s.append(f'<circle cx="34" cy="{ry-3.5}" r="2.5" fill="{C["blue"]}"/>')
        s.append(f'<text x="44" y="{ry}" font-family="{FONT_SANS}" font-size="9.8" font-weight="700" fill="{C["ink"]}">{rt}:</text>')
        s.append(f'<text x="224" y="{ry}" font-family="{FONT_SANS}" font-size="9.5" fill="{C["ink2"]}">{rd}</text>')

    # Palette swatches (right side of Row 1)
    s.append(rule_header(790, 88, 742, "2.", "Morandi Semantic Palette", "Colorblind-safe"))
    swatches = [
        ("Slate", "#344054", "#F2F4F7", "Text / Rules"),
        ("Steel Blue", "#557FA9", "#EBF1F6", "KSM / Holdings"),
        ("Sage Teal", "#52998C", "#EAF4F2", "CAIC / Safe"),
        ("Ochre Sand", "#D5AC65", "#FBF5EA", "Degraded / Loss"),
        ("Terracotta", "#C66F68", "#F9ECEB", "Witness / Blocked"),
        ("Lavender", "#9786B5", "#F3F0F8", "Prob. / Belief"),
    ]
    for i, (nm, hx, tn, role) in enumerate(swatches):
        sx = 790 + i * 124
        s.append(f'<rect x="{sx}" y="108" width="114" height="32" rx="3" fill="{hx}"/>')
        s.append(f'<rect x="{sx}" y="144" width="114" height="22" rx="2" fill="{tn}" stroke="{C["rule"]}" stroke-width="0.7"/>')
        s.append(f'<text x="{sx+57}" y="158.5" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.5" fill="{C["ink"]}">{hx}</text>')
        s.append(f'<text x="{sx+57}" y="180" text-anchor="middle" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{C["ink"]}">{nm}</text>')
        s.append(f'<text x="{sx+57}" y="194" text-anchor="middle" font-family="{FONT_SANS}" font-size="8" fill="{C["muted"]}">{role}</text>')

    # =========================================================================
    # SECTION 3: COLLECTED ASSETS INVENTORY (y: 224..640)
    # =========================================================================
    # 3A. User's Original Pixel Agents & SVG Icons
    s.append(rule_header(28, 232, 480, "3A.", "User-Provided Pixel Agents &amp; Line Icons", "Pictures/svg/"))
    agents = ["cell_r3_c2.png", "cell_r1_c6.png", "cell_r2_c2.png", "cell_r3_c4.png", "cell_r1_c1.png", "cell_r1_c2.png"]
    for i, ag in enumerate(agents):
        ax = 34 + i * 76
        b64 = png_b64(os.path.join(SVG2_DIR, ag))
        s.append(f'<image href="{b64}" x="{ax}" y="252" width="46" height="46" image-rendering="pixelated"/>')
        s.append(f'<text x="{ax+23}" y="310" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.5" fill="{C["muted"]}">{ag.replace(".png","")}</text>')

    svg1_icons = ["hacker.svg", "search.svg", "task.svg", "settings.svg", "user-groups.svg", "web-programming.svg"]
    for i, ic in enumerate(svg1_icons):
        ix = 38 + i * 76
        s.append(embed_svg(os.path.join(SVG1_DIR, ic), ix, 326, 36, 36))
        s.append(f'<text x="{ix+18}" y="374" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.2" fill="{C["muted"]}">{ic.replace(".svg","")[:10]}</text>')

    # 3B. MIT-Licensed Lucide System Icons (Clean Stroke Style)
    s.append(rule_header(540, 232, 480, "3B.", "Lucide System &amp; Security Icons (MIT)", "visual_assets/lucide_mit/"))
    lucide_list = [
        ("database", C["blue"]), ("shield-check", C["teal"]), ("shield-alert", C["coral"]),
        ("lock", C["ink"]), ("unlock", C["coral"]), ("file-text", C["blue"]),
        ("git-branch", C["teal"]), ("network", C["blue"]), ("layers", C["lav"]),
        ("eye", C["lav"]), ("search", C["ink2"]), ("alert-triangle", C["amber"]),
    ]
    for i, (ln, lc) in enumerate(lucide_list):
        col = i % 6
        row = i // 6
        lx = 552 + col * 78
        ly = 256 + row * 60
        s.append(embed_svg(os.path.join(LUCIDE_DIR, f"{ln}.svg"), lx, ly, 26, 26, stroke_override=lc))
        s.append(f'<text x="{lx+13}" y="{ly+40}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.5" fill="{C["muted"]}">{ln[:10]}</text>')

    # 3C. Handdrawn Parametric Arrows (handdrawn_arrows.py)
    s.append(rule_header(1052, 232, 480, "3C.", "Hand-Drawn Parametric Arrows", "handdrawn_arrows.py"))
    s.append(ink_arrow((1064, 268), (1120, 254, 1180, 254, 1244, 268), color=C["blue"], width=2.2, head=12, style="quill"))
    s.append(f'<text x="1264" y="272" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">Quill flow (solid)</text>')

    s.append(ink_arrow((1064, 304), (1120, 294, 1180, 314, 1244, 304), color=C["lav"], width=2.0, head=11, style="hook", pattern=(6, 4)))
    s.append(f'<text x="1264" y="308" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">Hook dashed (belief / ext.)</text>')

    s.append(ink_arrow((1064, 344), (1130, 336, 1180, 336, 1244, 344), color=C["teal"], width=4.2, head=13, style="ribbon"))
    s.append(f'<text x="1264" y="348" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">Hollow ribbon (major branch)</text>')

    s.append(ink_arrow((1064, 380), (1130, 392, 1180, 392, 1244, 380), color=C["coral"], width=1.9, head=11, style="quill", pattern=(4, 3)))
    s.append(f'<text x="1264" y="384" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">Collusion / leakage arc</text>')

    # =========================================================================
    # SECTION 4: ORIGINAL SCIENTIFIC & MATHEMATICAL MECHANISM ASSETS (y: 410..630)
    # =========================================================================
    s.append(rule_header(28, 420, 992, "4.", "Original Scientific Primitives (Puzzles, Channels, KSM Matrix, OPD Tree)", "visual_assets/"))
    va_items = [
        ("knowledge_units/ku_puzzle_left.svg", "Puzzle u₁", 38, 448, 44, 32),
        ("knowledge_units/ku_puzzle_right_match.svg", "Match u₂", 88, 448, 44, 32),
        ("knowledge_units/ku_puzzle_right_mismatch.svg", "Safe u′₂", 142, 448, 44, 32),
        ("knowledge_units/ku_witness_diamond.svg", "Witness W", 204, 446, 36, 36),
        ("databases/ledger_stack.svg", "Version Ledger", 264, 440, 76, 52),
        ("databases/ksm_matrix_mini.svg", "KSM Holdings", 360, 434, 124, 78),
        ("tools/tool_lossy_sieve.svg", "NL→Unit Loss", 506, 448, 96, 34),
        ("mathematical/prob_channel_bipartite.svg", "Bipartite Channel", 624, 432, 148, 92),
        ("mathematical/belief_bars.svg", "Belief b(S)", 792, 442, 98, 68),
        ("mathematical/opd_tree_mini.svg", "OPD Lookahead", 910, 438, 104, 72),
    ]
    for vp, vlbl, vx, vy, vw, vh in va_items:
        s.append(embed_svg(os.path.join(VA_DIR, vp), vx, vy, vw, vh))
        s.append(f'<text x="{vx+vw/2}" y="542" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.5" font-weight="600" fill="{C["ink2"]}">{vlbl}</text>')

    # Kenney CC0 Indoor Pixel Atlas preview
    s.append(rule_header(1052, 420, 480, "5.", "CC0 Pixel Environment Atlas (Kenney)", "figure1_problem/assets/"))
    atlas_b64 = png_b64(os.path.join(BASE_DIR, "figure1_problem", "assets", "kenney_indoors_atlas.png"))
    s.append(f'<image href="{atlas_b64}" x="1064" y="438" width="170" height="114" image-rendering="pixelated"/>')
    s.append(f'<text x="1250" y="460" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{C["ink"]}">CC0 Roguelike Indoors</text>')
    s.append(f'<text x="1250" y="478" font-family="{FONT_SANS}" font-size="8.8" fill="{C["ink2"]}">Desks, shelves, locked cabinets</text>')
    s.append(f'<text x="1250" y="494" font-family="{FONT_SANS}" font-size="8.8" fill="{C["ink2"]}">Used for Figure 1 problem story</text>')
    s.append(f'<text x="1250" y="512" font-family="{FONT_MONO}" font-size="8" fill="{C["teal"]}">License: CC0 1.0 Public Domain</text>')

    # =========================================================================
    # SECTION 6: ACADEMIC TABLE & FIGURE ARCHETYPE STANDARDS (y: 576..995)
    # =========================================================================
    s.append(rule_header(28, 594, 730, "6.", "Booktabs Academic Table Standard (For Paper Tables &amp; Summaries)", "LaTeX-compatible"))
    # Clean LaTeX Booktabs-style SVG table
    tx, ty, tw = 28, 616, 730
    s.append(f'<line x1="{tx}" y1="{ty}" x2="{tx+tw}" y2="{ty}" stroke="{C["ink"]}" stroke-width="1.5"/>')
    headers = [("Mechanism / Component", 10), ("Core Guarantee", 210), ("Observation Scope", 385), ("Empirical Status", 565)]
    for htxt, hx in headers:
        s.append(f'<text x="{tx+hx}" y="{ty+18}" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{C["ink"]}">{htxt}</text>')
    s.append(f'<line x1="{tx}" y1="{ty+26}" x2="{tx+tw}" y2="{ty+26}" stroke="{C["ink"]}" stroke-width="0.8"/>')

    rows = [
        ("CAIC (Coalition Control)", "≤ k-coalition witness safety", "Structured units U(y)", "Verified (multi-agent)", C["teal"]),
        ("Probabilistic Control", "Posterior risk Vg(bₜ₊₁) ≤ θ", "Finite events oₜ ∈ O", "Verified (1-attacker); MA ongoing", C["blue"]),
        ("OPD (Opportunity-Preserving)", "Max U(a) + λ·Φ(xₜ₊₁)", "Jointly safe menu Mₜ", "Implemented (lookahead)", C["teal"]),
        ("NL Text Channel", "End-to-end text leakage", "Open natural language", "Theoretical ext. (Assumption S)", C["lav"]),
    ]
    for i, (c1, c2, c3, c4, c4col) in enumerate(rows):
        ry = ty + 46 + i * 28
        if i % 2 == 1:
            s.append(f'<rect x="{tx}" y="{ry-15}" width="{tw}" height="24" fill="#F8FAFC"/>')
        s.append(f'<text x="{tx+10}" y="{ry}" font-family="{FONT_SANS}" font-size="9" font-weight="600" fill="{C["ink"]}">{c1}</text>')
        s.append(f'<text x="{tx+210}" y="{ry}" font-family="{FONT_MATH}" font-size="9.5" font-style="italic" fill="{C["ink2"]}">{c2}</text>')
        s.append(f'<text x="{tx+385}" y="{ry}" font-family="{FONT_MONO}" font-size="8.5" fill="{C["ink2"]}">{c3}</text>')
        s.append(f'<text x="{tx+565}" y="{ry}" font-family="{FONT_SANS}" font-size="8.8" font-weight="600" fill="{c4col}">{c4}</text>')
    s.append(f'<line x1="{tx}" y1="{ty+146}" x2="{tx+tw}" y2="{ty+146}" stroke="{C["ink"]}" stroke-width="1.5"/>')

    # SECTION 7: DIFFERENT FIGURE TYPES FOR DIFFERENT PAPER SECTIONS
    s.append(rule_header(790, 594, 742, "7.", "Figure Archetype Mapping (Different Figures ≠ Same Template)", "ESWA / NeurIPS"))
    archetypes = [
        ("Fig. 1 · Problem Motivation", "Pixel-scene narrative (classroom/workspace) + collusion &amp; margin loss callouts", C["amber"], C["amber_l"]),
        ("Fig. 2 · Overall Architecture", "Open-canvas flow: Scenario → KSM + Dual Constraints (CAIC/Prob.) → OPD Tree", C["blue"], C["blue_l"]),
        ("Fig. 3 · LGC Lifecycle &amp; LCC", "Swimlane / sequence protocol: Lock → Evaluate → Reserve → Commit → Deliver", C["teal"], C["teal_l"]),
        ("Fig. 4+ · Mechanism &amp; Results", "Clean matplotlib/vector plots, booktabs tables, &amp; mathematical hypergraphs", C["lav"], C["lav_l"]),
    ]
    for i, (at, ad, ac, ab) in enumerate(archetypes):
        ay = 620 + i * 38
        s.append(f'<rect x="790" y="{ay}" width="6" height="28" rx="1.5" fill="{ac}"/>')
        s.append(f'<rect x="802" y="{ay}" width="730" height="28" rx="3" fill="{ab}" fill-opacity="0.55"/>')
        s.append(f'<text x="814" y="{ay+18}" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{ac}">{at}</text>')
        s.append(f'<text x="1000" y="{ay+18}" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">{ad}</text>')

    # Bottom Export Specification Strip
    s.append(f'<line x1="28" y1="812" x2="{W-28}" y2="812" stroke="{C["rule"]}" stroke-width="0.8"/>')
    s.append(f'<text x="28" y="836" font-family="{FONT_SANS}" font-size="10.5" font-weight="700" fill="{C["ink"]}">Export &amp; Reproducibility Pipeline:</text>')
    s.append(f'<text x="236" y="836" font-family="{FONT_SANS}" font-size="9.8" fill="{C["ink2"]}">All figures authored in editable Python-SVG → validated XML → exported via Swift/Chrome to subset-embedded vector PDF (470 pt ESWA width) + 300+ DPI PNG.</text>')

    # Mini live example showing how Lucide + Pixel Agent + Handdrawn Arrow + Math combine cleanly (y: 860..995)
    s.append(f'<line x1="28" y1="858" x2="{W-28}" y2="858" stroke="{C["rule"]}" stroke-width="0.8"/>')
    s.append(f'<text x="28" y="880" font-family="{FONT_SANS}" font-size="11" font-weight="700" fill="{C["ink"]}">Live Mini-Composition (Zero-AI-Slop Academic Look):</text>')

    s.append(f'<image href="{png_b64(os.path.join(SVG2_DIR, "cell_r1_c6.png"))}" x="46" y="900" width="44" height="44" image-rendering="pixelated"/>')
    s.append(f'<text x="68" y="960" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{C["ink"]}">Agent a₁</text>')
    s.append(ink_arrow((102, 922), (140, 912, 180, 912, 224, 922), color=C["blue"], width=2.0, head=11, style="quill"))
    s.append(f'<text x="163" y="906" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.5" font-weight="600" fill="{C["blue"]}">Propose y</text>')

    s.append(embed_svg(os.path.join(LUCIDE_DIR, "shield-check.svg"), 238, 906, 30, 30, stroke_override=C["teal"]))
    s.append(f'<text x="253" y="960" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{C["teal"]}">CAIC + Prob.</text>')

    s.append(ink_arrow((280, 922), (320, 922, 360, 922, 398, 922), color=C["teal"], width=2.0, head=11, style="quill"))
    s.append(embed_svg(os.path.join(VA_DIR, "mathematical/opd_tree_mini.svg"), 410, 888, 108, 74))
    s.append(f'<text x="464" y="976" text-anchor="middle" font-family="{FONT_MATH}" font-size="9.5" font-style="italic" fill="{C["ink"]}">argmax [ U(a) + λ·Φ(xₜ₊₁) ]</text>')

    s.append(ink_arrow((530, 922), (570, 932, 610, 932, 646, 922), color=C["lav"], width=1.8, head=10, style="hook", pattern=(5, 3)))
    s.append(f'<text x="588" y="948" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.5" fill="{C["lav"]}">Commit oₜ</text>')
    s.append(embed_svg(os.path.join(LUCIDE_DIR, "database.svg"), 658, 906, 28, 28, stroke_override=C["blue"]))
    s.append(f'<text x="672" y="960" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{C["blue"]}">KSM + LCC</text>')

    s.append('</svg>')
    svg_str = "\n".join(s)
    ET.fromstring(svg_str)
    out_svg = os.path.join(BASE_DIR, "academic_style_and_assets.svg")
    with open(out_svg, "w", encoding="utf-8") as f:
        f.write(svg_str)
    print(f"Wrote {out_svg} ({len(svg_str)} bytes) - XML validated OK")

    html = f'''<!DOCTYPE html>
<html>
<head>
<style>
@font-face {{ font-family: 'Source Sans 3'; src: url('file://{FONTS_DIR}/SourceSans3.ttf') format('truetype'); font-weight: 100 900; }}
@font-face {{ font-family: 'IBM Plex Sans'; src: url('file://{FONTS_DIR}/IBMPlexSans.ttf') format('truetype'); font-weight: 100 900; }}
@font-face {{ font-family: 'IBM Plex Mono'; src: url('file://{FONTS_DIR}/IBMPlexMono.ttf') format('truetype'); font-weight: 100 900; }}
@page {{ size: {W}px {H}px; margin: 0; }}
html, body {{ margin: 0; padding: 0; width: {W}px; height: {H}px; background: #fff; overflow: hidden; }}
svg {{ display: block; width: {W}px; height: {H}px; }}
</style>
</head>
<body>{svg_str}</body>
</html>'''
    with open(os.path.join(BASE_DIR, "academic_summary_wrapper.html"), "w") as f:
        f.write(html)


if __name__ == "__main__":
    build_svg()
