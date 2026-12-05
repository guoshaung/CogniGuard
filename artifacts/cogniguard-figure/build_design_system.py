#!/usr/bin/env python3
"""
CogniGuard Paper Visual Design System Builder.
Creates:
  1. All 11 categorized SVG asset folders under visual_assets/
  2. Parametric SVG arrow builder (arrows/arrow_builder.py) - no bitmap/path stretching
  3. Original pixel-art vector agents (replacing unverified sprites)
  4. Morandi Tech Palette (palette.json + morandi_tech_palette.svg)
  5. LICENSES.md documenting provenance and academic publishing rights
  6. Complete Visual Style Sheet (visual_style_sheet.svg)
"""

import json
import os
import xml.etree.ElementTree as ET

from build_style_preview import build_style_sheet, write_bubble_assets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VA_DIR = os.path.join(BASE_DIR, "visual_assets")

# Morandi Tech Palette (6 core anchors + harmonious light tints)
PALETTE = {
    "slate":     {"hex": "#344054", "tint": "#F2F4F7", "bd": "#CBD5E1", "role": "Primary Ink, Structure &amp; Neutral Borders"},
    "blue":      {"hex": "#557FA9", "tint": "#EBF1F6", "bd": "#B8CCE0", "role": "System State (KSM), Units &amp; Primary Flow"},
    "teal":      {"hex": "#52998C", "tint": "#EAF4F2", "bd": "#B4D8D2", "role": "CAIC Safe, Preserved Margin &amp; OPD Selected"},
    "amber":     {"hex": "#D5AC65", "tint": "#FBF5EA", "bd": "#EAD4AC", "role": "Degraded Disclosure, NL Loss &amp; LCC Repair"},
    "coral":     {"hex": "#C66F68", "tint": "#F9ECEB", "bd": "#E5BDB9", "role": "Adversary, Witness W, Collusion &amp; Blocked"},
    "lavender":  {"hex": "#9786B5", "tint": "#F3F0F8", "bd": "#CFC5E1", "role": "Probabilistic Control &amp; NL Channel Extension"},
}

FONT_SANS = "'IBM Plex Sans', 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'IBM Plex Mono', 'SF Mono', Menlo, monospace"
FONT_MATH = "'STIX Two Text', 'Times New Roman', Georgia, serif"


def write_svg(rel_path: str, viewbox: str, body: str, w: int = None, h: int = None):
    path = os.path.join(VA_DIR, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    dims = f' width="{w}" height="{h}"' if (w and h) else ""
    content = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}"{dims}>\n'
        f'{body}\n'
        f'</svg>\n'
    )
    ET.fromstring(content)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return content


def make_pixel_agent(shirt: str, hair: str, accent: str, tie_or_badge: str, hat: bool = False) -> str:
    """
    Generate a 16x16 original pixel-art vector agent on a 64x64 viewBox (4px per pixel).
    100% original vector <rect> art (CC0 / MIT-compatible for academic publishing).
    """
    px = 4
    # Grid 16x16 using single-char palette map
    skin = "#F3D2B3"
    eye = "#1E293B"
    pants = "#344054"
    shoe = "#1E293B"
    cmap = {
        ".": None,
        "H": hair,
        "S": skin,
        "E": eye,
        "C": shirt,
        "A": accent,
        "B": tie_or_badge,
        "P": pants,
        "F": shoe,
    }
    if hat:
        grid = [
            "................",
            ".....AAAAAA.....",
            "....AAAAAAAA....",
            "...HHHHHHHHHH...",
            "....SSSSSSSS....",
            "....SEESSEES....",
            "....SSSSSSSS....",
            ".....SSSSSS.....",
            "....CCCCCCCC....",
            "...CCCBCCBCCC...",
            "...SSCCCCCCSS...",
            "...SSCCCCCCSS...",
            "....PPPPPPPP....",
            "....PPP..PPP....",
            "....PPP..PPP....",
            "....FFF..FFF....",
        ]
    else:
        grid = [
            "................",
            ".....HHHHHH.....",
            "....HHHHHHHH....",
            "....HHSSSSHH....",
            "....SSSSSSSS....",
            "....SEESSEES....",
            "....SSSSSSSS....",
            ".....SSSSSS.....",
            "....CCCCCCCC....",
            "...CCCBCCBCCC...",
            "...SSCCCCCCSS...",
            "...SSCCCCCCSS...",
            "....PPPPPPPP....",
            "....PPP..PPP....",
            "....PPP..PPP....",
            "....FFF..FFF....",
        ]
    rects = []
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            col = cmap.get(ch)
            if col:
                rects.append(f'  <rect x="{c*px}" y="{r*px}" width="{px}" height="{px}" fill="{col}"/>')
    return "\n".join(rects)


def build_all_assets():
    # 1. PALETTES
    with open(os.path.join(VA_DIR, "palettes", "palette.json"), "w") as f:
        json.dump(PALETTE, f, indent=2)

    pal_body = []
    for i, (name, info) in enumerate(PALETTE.items()):
        x = 10 + i * 115
        pal_body.append(f'<rect x="{x}" y="10" width="105" height="60" rx="6" fill="{info["hex"]}"/>')
        pal_body.append(f'<rect x="{x}" y="76" width="105" height="28" rx="4" fill="{info["tint"]}" stroke="{info["bd"]}" stroke-width="1"/>')
        pal_body.append(f'<text x="{x+52}" y="94" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" fill="{PALETTE["slate"]["hex"]}">{info["hex"]}</text>')
        pal_body.append(f'<text x="{x+52}" y="120" text-anchor="middle" font-family="{FONT_SANS}" font-size="10" font-weight="700" fill="{PALETTE["slate"]["hex"]}">{name.title()}</text>')
    write_svg("palettes/morandi_tech_palette.svg", "0 0 700 135", "\n".join(pal_body), 700, 135)

    # 2. ARROWS (parametric builder + 5 standalone primitives)
    arrow_builder_code = '''"""Parametric SVG Arrow Generator (no path stretching)."""

def marker_defs(palette):
    defs = []
    for name, hexcol in palette.items():
        defs.append(
            f'<marker id="arr-{name}" viewBox="0 0 10 10" refX="8.5" refY="5" '
            f'markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">'
            f'<path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{hexcol}"/></marker>'
        )
    return "\\n".join(defs)

def straight(x1, y1, x2, y2, color="#344054", marker="arr-slate", width=1.5, dashed=False):
    dash = ' stroke-dasharray="4.5,3"' if dashed else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"{dash} marker-end="url(#{marker})"/>'

def curved(x1, y1, cx1, cy1, cx2, cy2, x2, y2, color="#557FA9", marker="arr-blue", width=1.5, dashed=False):
    dash = ' stroke-dasharray="4.5,3"' if dashed else ""
    return f'<path d="M {x1} {y1} C {cx1} {cy1}, {cx2} {cy2}, {x2} {y2}" fill="none" stroke="{color}" stroke-width="{width}"{dash} marker-end="url(#{marker})"/>'

def elbow(pts, color="#344054", marker="arr-slate", width=1.5, dashed=False):
    d = "M " + " L ".join(f"{x} {y}" for x, y in pts)
    dash = ' stroke-dasharray="4.5,3"' if dashed else ""
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{dash} marker-end="url(#{marker})"/>'
'''
    with open(os.path.join(VA_DIR, "arrows", "arrow_builder.py"), "w") as f:
        f.write(arrow_builder_code)

    m_def = lambda mid, col: f'<defs><marker id="{mid}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{col}"/></marker></defs>'
    write_svg("arrows/arrow_solid_flow.svg", "0 0 120 32", m_def("m", "#344054") + '<line x1="8" y1="16" x2="110" y2="16" stroke="#344054" stroke-width="1.6" marker-end="url(#m)"/>', 120, 32)
    write_svg("arrows/arrow_dashed_ext.svg", "0 0 120 32", m_def("m", "#9786B5") + '<line x1="8" y1="16" x2="110" y2="16" stroke="#9786B5" stroke-width="1.6" stroke-dasharray="4.5,3" marker-end="url(#m)"/>', 120, 32)
    write_svg("arrows/arrow_curved_bezier.svg", "0 0 120 48", m_def("m", "#557FA9") + '<path d="M 10 36 C 40 8, 80 8, 110 34" fill="none" stroke="#557FA9" stroke-width="1.6" marker-end="url(#m)"/>', 120, 48)
    write_svg("arrows/arrow_elbow.svg", "0 0 120 48", m_def("m", "#52998C") + '<path d="M 10 10 L 60 10 L 60 38 L 110 38" fill="none" stroke="#52998C" stroke-width="1.6" marker-end="url(#m)"/>', 120, 48)
    write_svg("arrows/arrow_collusion_leak.svg", "0 0 120 48", m_def("m", "#C66F68") + '<path d="M 10 12 Q 60 44 110 14" fill="none" stroke="#C66F68" stroke-width="1.6" stroke-dasharray="3.5,2.5" marker-end="url(#m)"/>', 120, 48)

    # 3. AGENTS (4 Original 16x16 Pixel-Art Vector SVGs)
    write_svg("agents/agent_a1_blue.svg", "0 0 64 64", make_pixel_agent("#557FA9", "#344054", "#D5AC65", "#EBF1F6", hat=False), 64, 64)
    write_svg("agents/agent_a2_amber.svg", "0 0 64 64", make_pixel_agent("#D5AC65", "#4A3525", "#557FA9", "#FFFFFF", hat=False), 64, 64)
    write_svg("agents/agent_a3_teal.svg", "0 0 64 64", make_pixel_agent("#52998C", "#2D3748", "#52998C", "#EAF4F2", hat=True), 64, 64)
    write_svg("agents/agent_a4_slate.svg", "0 0 64 64", make_pixel_agent("#9786B5", "#344054", "#9786B5", "#F3F0F8", hat=False), 64, 64)

    # 4. ADVERSARIES (Original vector hooded spy & collusion hub)
    adv_body = '''
<path d="M 32 8 C 20 8 15 18 15 28 L 19 36 L 45 36 L 49 28 C 49 18 44 8 32 8 Z" fill="#344054"/>
<ellipse cx="32" cy="25" rx="10" ry="9" fill="#1E293B"/>
<rect x="25" y="23" width="5" height="2.5" rx="1" fill="#C66F68"/>
<rect x="34" y="23" width="5" height="2.5" rx="1" fill="#C66F68"/>
<path d="M 10 58 C 12 42 20 38 32 38 C 44 38 52 42 54 58 Z" fill="#C66F68"/>
<path d="M 25 38 L 32 48 L 39 38" fill="none" stroke="#FFFFFF" stroke-width="1.5"/>
'''
    write_svg("adversaries/adversary_hooded.svg", "0 0 64 64", adv_body, 64, 64)
    write_svg("adversaries/adversary_collusion_node.svg", "0 0 64 64",
              '<circle cx="32" cy="32" r="24" fill="#F9ECEB" stroke="#C66F68" stroke-width="1.5" stroke-dasharray="4,2.5"/>'
              '<circle cx="20" cy="24" r="5" fill="#557FA9"/><circle cx="44" cy="24" r="5" fill="#D5AC65"/>'
              '<circle cx="32" cy="44" r="6" fill="#C66F68"/>'
              '<line x1="23" y1="28" x2="30" y2="39" stroke="#C66F68" stroke-width="1.4"/>'
              '<line x1="41" y1="28" x2="34" y2="39" stroke="#C66F68" stroke-width="1.4"/>', 64, 64)

    # 5. KNOWLEDGE UNITS (Puzzle pieces & geometric tokens)
    write_svg("knowledge_units/ku_puzzle_left.svg", "0 0 44 32",
              '<path d="M 4 4 L 30 4 L 30 11 C 37 11 37 21 30 21 L 30 28 L 4 28 Z" fill="#EBF1F6" stroke="#557FA9" stroke-width="1.4"/>'
              '<text x="17" y="19.5" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#557FA9">u₁</text>', 44, 32)
    write_svg("knowledge_units/ku_puzzle_right_match.svg", "0 0 44 32",
              '<path d="M 8 4 L 38 4 L 38 28 L 8 28 L 8 21 C 15 21 15 11 8 11 Z" fill="#FBF5EA" stroke="#D5AC65" stroke-width="1.4"/>'
              '<text x="25" y="19.5" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#B5893A">u₂</text>', 44, 32)
    write_svg("knowledge_units/ku_puzzle_right_mismatch.svg", "0 0 44 32",
              '<path d="M 12 4 L 38 4 L 38 28 L 12 28 L 7 16 Z" fill="#EAF4F2" stroke="#52998C" stroke-width="1.4"/>'
              '<text x="25" y="19.5" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#52998C">u′₂</text>', 44, 32)
    write_svg("knowledge_units/ku_token_square.svg", "0 0 32 32",
              '<rect x="4" y="4" width="24" height="24" rx="4" fill="#EBF1F6" stroke="#557FA9" stroke-width="1.4"/>'
              '<text x="16" y="19.5" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#557FA9">u₁</text>', 32, 32)
    write_svg("knowledge_units/ku_token_circle.svg", "0 0 32 32",
              '<circle cx="16" cy="16" r="12" fill="#EAF4F2" stroke="#52998C" stroke-width="1.4"/>'
              '<text x="16" y="19.5" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#52998C">u₃</text>', 32, 32)
    write_svg("knowledge_units/ku_token_hex.svg", "0 0 32 32",
              '<polygon points="16,3 27,9.5 27,22.5 16,29 5,22.5 5,9.5" fill="#FBF5EA" stroke="#D5AC65" stroke-width="1.4"/>'
              '<text x="16" y="19.5" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#B5893A">u₂</text>', 32, 32)
    write_svg("knowledge_units/ku_witness_diamond.svg", "0 0 36 36",
              '<polygon points="18,3 33,18 18,33 3,18" fill="#F9ECEB" stroke="#C66F68" stroke-width="1.5"/>'
              '<text x="18" y="21.5" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#C66F68">W</text>', 36, 36)

    # 6. DOCUMENTS & TASK CARDS
    write_svg("documents/doc_clean.svg", "0 0 40 48",
              '<path d="M 6 4 L 26 4 L 34 12 L 34 44 L 6 44 Z" fill="#FFFFFF" stroke="#557FA9" stroke-width="1.4"/>'
              '<path d="M 26 4 L 26 12 L 34 12" fill="#EBF1F6" stroke="#557FA9" stroke-width="1.2"/>'
              '<line x1="11" y1="20" x2="29" y2="20" stroke="#557FA9" stroke-width="1.3"/>'
              '<line x1="11" y1="27" x2="27" y2="27" stroke="#94A3B8" stroke-width="1.2"/>'
              '<line x1="11" y1="34" x2="23" y2="34" stroke="#94A3B8" stroke-width="1.2"/>', 40, 48)
    write_svg("documents/doc_annotated_nl.svg", "0 0 180 56",
              '<rect x="2" y="2" width="176" height="52" rx="6" fill="#FFFFFF" stroke="#557FA9" stroke-width="1.2"/>'
              '<rect x="10" y="10" width="48" height="16" rx="3" fill="#FBF5EA" stroke="#D5AC65" stroke-width="0.9"/>'
              '<text x="34" y="21" text-anchor="middle" font-family="monospace" font-size="9" fill="#B5893A">[claim u₂]</text>'
              '<rect x="64" y="10" width="44" height="16" rx="3" fill="#EAF4F2" stroke="#52998C" stroke-width="0.9"/>'
              '<text x="86" y="21" text-anchor="middle" font-family="monospace" font-size="9" fill="#52998C">[ref u₅]</text>'
              '<text x="114" y="21" font-family="monospace" font-size="9" fill="#64748B">+ subtle</text>'
              '<text x="10" y="42" font-family="monospace" font-size="9" fill="#64748B" text-decoration="underline">hedging / implicit context...</text>', 180, 56)
    write_svg("documents/task_card_active.svg", "0 0 92 42",
              '<rect x="2" y="2" width="88" height="38" rx="5" fill="#FFFFFF" stroke="#557FA9" stroke-width="1.3"/>'
              '<text x="46" y="17" text-anchor="middle" font-family="sans-serif" font-size="10" font-weight="700" fill="#557FA9">Task qₜ</text>'
              '<text x="46" y="31" text-anchor="middle" font-family="sans-serif" font-size="8.5" fill="#475569">Active query</text>', 92, 42)
    write_svg("documents/task_card_blocked.svg", "0 0 92 42",
              '<rect x="2" y="2" width="88" height="38" rx="5" fill="#F9ECEB" stroke="#C66F68" stroke-width="1.3" stroke-dasharray="3.5,2"/>'
              '<text x="46" y="17" text-anchor="middle" font-family="sans-serif" font-size="10" font-weight="700" fill="#C66F68">Task qₜ₊₁</text>'
              '<text x="46" y="31" text-anchor="middle" font-family="sans-serif" font-size="8.5" fill="#C66F68">✗ Blocked</text>', 92, 42)
    write_svg("documents/task_card_served.svg", "0 0 92 42",
              '<rect x="2" y="2" width="88" height="38" rx="5" fill="#EAF4F2" stroke="#52998C" stroke-width="1.3"/>'
              '<text x="46" y="17" text-anchor="middle" font-family="sans-serif" font-size="10" font-weight="700" fill="#52998C">Task qₜ₊₁</text>'
              '<text x="46" y="31" text-anchor="middle" font-family="sans-serif" font-size="8.5" fill="#52998C">✓ Served (a*)</text>', 92, 42)

    # 7. MESSAGE BUBBLES
    write_bubble_assets()

    # 8. DATABASES (Ledger stack, KSM mini matrix, memory store)
    ledger_b = []
    for i, (dy, fl) in enumerate([(22, "#DCE8F7"), (11, "#EBF1F6"), (0, "#FFFFFF")]):
        ledger_b.append(f'<rect x="8" y="{8+dy+5}" width="64" height="12" fill="{fl}" stroke="#557FA9" stroke-width="1.1"/>')
        ledger_b.append(f'<ellipse cx="40" cy="{8+dy+17}" rx="32" ry="5" fill="{fl}" stroke="#557FA9" stroke-width="1.1"/>')
        if i == 2:
            ledger_b.append(f'<ellipse cx="40" cy="{8+dy+5}" rx="32" ry="5" fill="#EBF1F6" stroke="#557FA9" stroke-width="1.1"/>')
    ledger_b.append('<text x="40" y="27" text-anchor="middle" font-family="monospace" font-size="8.5" font-weight="700" fill="#557FA9">v₁→v₂→v₃</text>')
    write_svg("databases/ledger_stack.svg", "0 0 80 56", "\n".join(ledger_b), 80, 56)

    mat_b = ['<rect x="2" y="2" width="128" height="80" rx="5" fill="#FFFFFF" stroke="#B8CCE0" stroke-width="1"/>']
    for j, c in enumerate(["u₁", "u₂", "u₃", "u₄"]):
        mat_b.append(f'<text x="{34+j*22}" y="16" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="700" fill="#475569">{c}</text>')
    mvals = [[1, 0, 1, 0], [0, 2, 0, 1], [0, 0, 1, 0]]
    mcols = ["#557FA9", "#D5AC65", "#52998C", "#9786B5"]
    for i, r in enumerate(["a₁", "a₂", "a₃"]):
        mat_b.append(f'<text x="14" y="{33+i*18}" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="700" fill="#344054">{r}</text>')
        for j in range(4):
            cx, cy = 26 + j * 22, 22 + i * 18
            if mvals[i][j] == 1:
                mat_b.append(f'<rect x="{cx}" y="{cy}" width="16" height="14" rx="2.5" fill="{mcols[j]}" fill-opacity="0.85"/>')
            elif mvals[i][j] == 2:
                mat_b.append(f'<rect x="{cx}" y="{cy}" width="16" height="14" rx="2.5" fill="#FBF5EA" stroke="#D5AC65" stroke-width="1" stroke-dasharray="2,1.5"/>')
                mat_b.append(f'<text x="{cx+8}" y="{cy+10.5}" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="700" fill="#D5AC65">?</text>')
            else:
                mat_b.append(f'<rect x="{cx}" y="{cy}" width="16" height="14" rx="2.5" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="0.7"/>')
    write_svg("databases/ksm_matrix_mini.svg", "0 0 132 84", "\n".join(mat_b), 132, 84)
    write_svg("databases/memory_store.svg", "0 0 64 56",
              '<rect x="8" y="14" width="48" height="32" fill="#EAF4F2" stroke="#52998C" stroke-width="1.2"/>'
              '<ellipse cx="32" cy="46" rx="24" ry="5" fill="#EAF4F2" stroke="#52998C" stroke-width="1.2"/>'
              '<ellipse cx="32" cy="14" rx="24" ry="5" fill="#FFFFFF" stroke="#52998C" stroke-width="1.2"/>'
              '<text x="32" y="34" text-anchor="middle" font-family="sans-serif" font-size="9" font-weight="700" fill="#52998C">Mem</text>', 64, 56)

    # 9. TOOLS (Retrieval, Lossy Sieve, LCC Repair)
    write_svg("tools/tool_retrieval.svg", "0 0 48 48",
              '<circle cx="20" cy="20" r="11" fill="#EBF1F6" stroke="#557FA9" stroke-width="1.8"/>'
              '<line x1="28" y1="28" x2="40" y2="40" stroke="#344054" stroke-width="3" stroke-linecap="round"/>', 48, 48)
    write_svg("tools/tool_lossy_sieve.svg", "0 0 104 36",
              '<polygon points="6,4 98,4 76,30 28,30" fill="#FBF5EA" stroke="#D5AC65" stroke-width="1.3"/>'
              '<text x="52" y="20" text-anchor="middle" font-family="sans-serif" font-size="9" font-weight="700" fill="#B5893A">NL → Unit (Δ)</text>', 104, 36)
    write_svg("tools/tool_lcc_repair.svg", "0 0 96 36",
              '<rect x="2" y="2" width="92" height="32" rx="6" fill="#FBF5EA" stroke="#D5AC65" stroke-width="1.2"/>'
              '<text x="48" y="16" text-anchor="middle" font-family="sans-serif" font-size="9" font-weight="700" fill="#B5893A">LCC Guard</text>'
              '<text x="48" y="28" text-anchor="middle" font-family="sans-serif" font-size="8" fill="#475569">Taint &amp; Repair</text>', 96, 36)

    # 10. SECURITY (CAIC Shield, Locks, Margin Gauge)
    write_svg("security/shield_caic.svg", "0 0 48 52",
              '<path d="M 24 4 L 42 11 L 42 26 C 42 37 33 45 24 48 C 15 45 6 37 6 26 L 6 11 Z" fill="#EAF4F2" stroke="#52998C" stroke-width="1.6"/>'
              '<path d="M 16 26 L 22 32 L 33 20" fill="none" stroke="#52998C" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>', 48, 52)
    write_svg("security/lock_secret.svg", "0 0 40 44",
              '<path d="M 12 18 L 12 12 C 12 7 28 7 28 12 L 28 18" fill="none" stroke="#344054" stroke-width="2.2"/>'
              '<rect x="8" y="18" width="24" height="20" rx="3" fill="#EBF1F6" stroke="#557FA9" stroke-width="1.5"/>'
              '<circle cx="20" cy="28" r="2.5" fill="#557FA9"/>', 40, 44)
    write_svg("security/lock_unlocked.svg", "0 0 40 44",
              '<path d="M 12 18 L 12 12 C 12 7 28 7 28 12" fill="none" stroke="#C66F68" stroke-width="2.2"/>'
              '<rect x="8" y="18" width="24" height="20" rx="3" fill="#F9ECEB" stroke="#C66F68" stroke-width="1.5"/>'
              '<circle cx="20" cy="28" r="2.5" fill="#C66F68"/>', 40, 44)
    write_svg("security/margin_gauge.svg", "0 0 84 26",
              '<rect x="4" y="4" width="76" height="8" rx="4" fill="#F2F4F7" stroke="#CBD5E1" stroke-width="0.9"/>'
              '<rect x="4" y="4" width="56" height="8" rx="4" fill="#52998C"/>'
              '<text x="42" y="22" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="600" fill="#52998C">Margin 75%</text>', 84, 26)

    # 11. MATHEMATICAL (Prob. channel bipartite, belief bars, OPD mini tree, math notation)
    ch_b = ['<rect x="2" y="2" width="156" height="96" rx="6" fill="#FFFFFF" stroke="#CFC5E1" stroke-width="1"/>']
    s_y = [22, 46, 70]
    o_y = [32, 62]
    for i, y in enumerate(s_y):
        ch_b.append(f'<circle cx="26" cy="{y}" r="8" fill="#F3F0F8" stroke="#9786B5" stroke-width="1.1"/>')
        ch_b.append(f'<text x="26" y="{y+3}" text-anchor="middle" font-family="sans-serif" font-size="8" font-weight="700" fill="#9786B5">S{i+1}</text>')
        ch_b.append(f'<circle cx="132" cy="{y}" r="8" fill="#FFFFFF" stroke="#9786B5" stroke-width="1.1"/>')
        ch_b.append(f'<text x="132" y="{y+3}" text-anchor="middle" font-family="sans-serif" font-size="8" font-weight="700" fill="#9786B5">S{i+1}</text>')
    for j, y in enumerate(o_y):
        ch_b.append(f'<rect x="66" y="{y-8}" width="26" height="16" rx="3" fill="#EAF4F2" stroke="#52998C" stroke-width="1"/>')
        ch_b.append(f'<text x="79" y="{y+3}" text-anchor="middle" font-family="monospace" font-size="8" font-weight="700" fill="#52998C">o{j+1}</text>')
    for si, oi in [(0, 0), (1, 0), (1, 1), (2, 1)]:
        ch_b.append(f'<line x1="34" y1="{s_y[si]}" x2="66" y2="{o_y[oi]}" stroke="#9786B5" stroke-width="1.1"/>')
        ch_b.append(f'<line x1="92" y1="{o_y[oi]}" x2="124" y2="{s_y[si]}" stroke="#52998C" stroke-width="1.1"/>')
    write_svg("mathematical/prob_channel_bipartite.svg", "0 0 160 100", "\n".join(ch_b), 160, 100)

    bb = ['<line x1="8" y1="54" x2="96" y2="54" stroke="#344054" stroke-width="1"/>']
    for i, (h, col) in enumerate([(38, "#C66F68"), (22, "#9786B5"), (14, "#9786B5"), (10, "#9786B5")]):
        bb.append(f'<rect x="{12+i*22}" y="{54-h}" width="14" height="{h}" rx="2" fill="{col}" fill-opacity="0.82"/>')
        bb.append(f'<text x="{19+i*22}" y="65" text-anchor="middle" font-family="sans-serif" font-size="7.5" fill="#64748B">S{i+1}</text>')
    write_svg("mathematical/belief_bars.svg", "0 0 104 72", "\n".join(bb), 104, 72)

    opd_b = [
        '<circle cx="24" cy="40" r="14" fill="#FFFFFF" stroke="#557FA9" stroke-width="1.4"/>',
        '<text x="24" y="43" text-anchor="middle" font-family="sans-serif" font-size="9" font-weight="700" fill="#557FA9">xₜ</text>',
        '<path d="M 36 32 Q 56 16 76 16" fill="none" stroke="#C66F68" stroke-width="1.5"/>',
        '<path d="M 36 48 Q 56 64 76 64" fill="none" stroke="#52998C" stroke-width="1.8"/>',
        '<circle cx="88" cy="16" r="11" fill="#F9ECEB" stroke="#C66F68" stroke-width="1.2"/>',
        '<text x="88" y="19" text-anchor="middle" font-family="sans-serif" font-size="8" font-weight="700" fill="#C66F68">✗</text>',
        '<circle cx="88" cy="64" r="11" fill="#EAF4F2" stroke="#52998C" stroke-width="1.4"/>',
        '<text x="88" y="67" text-anchor="middle" font-family="sans-serif" font-size="8" font-weight="700" fill="#52998C">✓</text>',
    ]
    write_svg("mathematical/opd_tree_mini.svg", "0 0 116 80", "\n".join(opd_b), 116, 80)

    write_svg("mathematical/math_notation_samples.svg", "0 0 260 56",
              f'<text x="8" y="22" font-family="{FONT_MATH}" font-size="13" font-style="italic" fill="#344054">𝒰(y) ⊆ 𝒦,  oₜ ∈ 𝒪,  |C| ≤ k</text>'
              f'<text x="8" y="44" font-family="{FONT_MATH}" font-size="13" font-style="italic" fill="#52998C">a* = argmax [ U(a) + λ · Φ(xₜ₊₁) ]</text>', 260, 56)

    # 12. LICENSES.md
    licenses_md = """# CogniGuard Visual Assets — Provenance & License Registry

All assets in `visual_assets/` are **100% original vector graphics** created for the CogniGuard paper, or follow open permissive design patterns suitable for academic publication (Elsevier ESWA / NeurIPS / ACL / EMNLP) and modification.

| Category | Files | Source & License | Academic Publishing & Modification |
|---|---|---|---|
| `palettes/` | `palette.json`, `morandi_tech_palette.svg` | Original Morandi Tech Palette | Permitted (Original) |
| `arrows/` | `arrow_builder.py`, `arrow_*.svg` | Original parametric SVG paths (inspired by *handy-arrows* MIT style) | Permitted (Original) |
| `agents/` | `agent_a1_blue.svg` .. `agent_a4_slate.svg` | **Original 16×16 pixel-art vector SVGs** (replacing unverified fan sprites) | Permitted (Original, CC0-equivalent) |
| `adversaries/` | `adversary_hooded.svg`, `adversary_collusion_node.svg` | Original vector illustrations | Permitted (Original) |
| `knowledge_units/` | `ku_puzzle_*.svg`, `ku_token_*.svg`, `ku_witness_diamond.svg` | Original geometric & puzzle primitives | Permitted (Original) |
| `documents/` | `doc_*.svg`, `task_card_*.svg` | Original vector cards & documents | Permitted (Original) |
| `message_bubbles/` | `bubble_*.svg` | Original speech bubbles, plus Pixelarticons request glyph (MIT) | Permitted |
| `databases/` | `ledger_stack.svg`, `ksm_matrix_mini.svg`, `memory_store.svg` | Original database & matrix graphics | Permitted (Original) |
| `tools/` | `tool_*.svg` | Original retrieval, sieve & LCC icons | Permitted (Original) |
| `security/` | `shield_caic.svg`, `lock_*.svg`, `margin_gauge.svg` | Original security glyphs | Permitted (Original) |
| `mathematical/` | `prob_channel_bipartite.svg`, `belief_bars.svg`, `opd_tree_mini.svg`, `math_notation_samples.svg` | Original mathematical diagrams | Permitted (Original) |

**Typography**: `IBM Plex Sans` & `IBM Plex Mono` (SIL Open Font License 1.1) + `STIX Two Text` / Math (SIL Open Font License 1.1).

**Style Sheet preview**: The three Agent sprites are user-supplied PNGs from `Pictures/svg/svg2` (`cell_r1_c6.png`, `cell_r2_c2.png`, `cell_r3_c4.png`). They are embedded in the SVG preview. Their publication rights have not been independently verified. The preview’s custom arrow paths and knowledge-state folio are original vectors. [Handy Arrows](https://github.com/Eronred/handy-arrows) and [ML Paper Icons](https://github.com/Mizar77/ml-paper-icons) were consulted as visual references. The pressure-shaped and hatched ribbon arrows are generated locally from editable Bézier routes. No Handy Arrows path data is embedded in the preview.

**Speech bubbles and annotation type**: The three bubble frames are original SVG shapes. The request icon is [Pixelarticons `message.svg`](https://github.com/halfmage/pixelarticons/blob/master/svg/message.svg), used under the [MIT license](message_bubbles/Pixelarticons-MIT.txt). The rounded annotation typeface is [Nunito](https://github.com/google/fonts/tree/main/ofl/nunito), distributed under [SIL OFL 1.1](fonts/Nunito-OFL.txt). Both notices are embedded in the SVG preview.

**Letterform comparison**: [Fredoka](https://github.com/google/fonts/tree/main/ofl/fredoka) and [DynaPuff](https://github.com/google/fonts/tree/main/ofl/dynapuff) are SIL OFL 1.1 fonts. Their files and notices are in `fonts/` and embedded in the SVG preview. Fredoka is the current trial for the isolated technical symbols.
"""
    with open(os.path.join(VA_DIR, "LICENSES.md"), "w") as f:
        f.write(licenses_md)


if __name__ == "__main__":
    build_all_assets()
    build_style_sheet()
