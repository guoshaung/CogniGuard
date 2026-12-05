#!/usr/bin/env python3
"""
Generate Figure 2: Overview of CogniGuard (cogniguard_overview.svg).
High-density, rich academic visual narrative (NeurIPS / ACL / EMNLP style).
- Interlocking puzzle fragments for CAIC & collusion
- Concrete NL snippet + lossy sieve for Observation
- Dynamic ledger + bipartite knowledge graph + secret space for KSM
- Bipartite channel graph + prior/posterior for Probabilistic Control (Finite-Event Joint Verified)
- Multi-layer decision tree with future task cards for OPD
- Integrated LGC waypoints (no separate bottom pipeline)
"""

import base64
import os
import xml.etree.ElementTree as ET

SVG1_DIR = "/Users/MBP/Pictures/svg/svg1"
SVG2_DIR = "/Users/MBP/Pictures/svg/svg2"
OUT_DIR = "/Users/MBP/.gemini/antigravity/scratch/cogniguard-figure"

# Rich, varied, restrained academic pastel palette (inspired by top-tier CS overview figures)
C = {
    "bg": "#FFFFFF",
    "ink": "#1E293B",
    "ink2": "#475569",
    "muted": "#64748B",
    "line": "#94A3B8",

    # Zone tints (warm, varied, soft)
    "sand_bg": "#FDF8EC",
    "sand_bd": "#E4D3AE",
    "obs_bg": "#EEF5FC",
    "obs_bd": "#C3D8EE",
    "ksm_bg": "#EDF2FC",
    "ksm_bd": "#B9CCE8",
    "caic_bg": "#ECF7F1",
    "caic_bd": "#B6DEC9",
    "prob_bg": "#F4EFFB",
    "prob_bd": "#CFC1E8",
    "opd_bg": "#F5F9F6",
    "opd_bd": "#C3DDD0",

    # Semantic accents (muted, cohesive)
    "blue": "#3B6FA8",
    "blue_l": "#DCE8F7",
    "teal": "#2E7D6B",
    "teal_l": "#D8EFE8",
    "amber": "#B87D2B",
    "amber_l": "#FBF0D9",
    "coral": "#B84A47",
    "coral_l": "#FCE5E4",
    "lav": "#6E59A5",
    "lav_l": "#EDE7F8",
}

FONT = "'Helvetica Neue', Helvetica, Arial, sans-serif"
MONO = "'SF Mono', Menlo, Consolas, monospace"


def load_svg_symbol(filename: str, symbol_id: str, fill_override: str = None) -> str:
    path = os.path.join(SVG1_DIR, filename)
    root = ET.parse(path).getroot()
    vb = root.attrib.get("viewBox", "0 0 512 512")
    paths = []
    for el in root.iter():
        if el.tag.split("}")[-1] == "path":
            d = el.attrib.get("d", "")
            fill = fill_override or el.attrib.get("fill", C["ink2"])
            if d:
                paths.append(f'<path d="{d}" fill="{fill}"/>')
    return f'<symbol id="{symbol_id}" viewBox="{vb}">\n  ' + "\n  ".join(paths) + "\n</symbol>"


def load_png_b64(filename: str) -> str:
    with open(os.path.join(SVG2_DIR, filename), "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")


def puzzle_left(x: float, y: float, label: str, stroke: str, fill: str, w: float = 26, h: float = 20) -> str:
    """Interlocking left puzzle piece (protruding tab on right)."""
    d = (
        f"M {x},{y} L {x+w},{y} L {x+w},{y+h*0.3} "
        f"C {x+w+6},{y+h*0.3} {x+w+6},{y+h*0.7} {x+w},{y+h*0.7} "
        f"L {x+w},{y+h} L {x},{y+h} Z"
    )
    return (
        f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>\n'
        f'<text x="{x+w*0.46}" y="{y+h*0.65}" text-anchor="middle" font-family="{FONT}" font-size="9" font-weight="700" fill="{stroke}">{label}</text>'
    )


def puzzle_right(x: float, y: float, label: str, stroke: str, fill: str, w: float = 26, h: float = 20, match: bool = True) -> str:
    """Interlocking right puzzle piece (matching socket on left if match=True, else flat/mismatched)."""
    if match:
        d = (
            f"M {x},{y} L {x+w},{y} L {x+w},{y+h} L {x},{y+h} "
            f"L {x},{y+h*0.7} C {x+6},{y+h*0.7} {x+6},{y+h*0.3} {x},{y+h*0.3} Z"
        )
    else:
        # Mismatched jagged/abstracted edge
        d = f"M {x+4},{y} L {x+w},{y} L {x+w},{y+h} L {x+4},{y+h} L {x+1},{y+h*0.5} Z"
    return (
        f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>\n'
        f'<text x="{x+w*0.58}" y="{y+h*0.65}" text-anchor="middle" font-family="{FONT}" font-size="9" font-weight="700" fill="{stroke}">{label}</text>'
    )


def token(x: float, y: float, label: str, stroke: str, fill: str, shape: str = "square", r: float = 8) -> str:
    out = []
    if shape == "square":
        out.append(f'<rect x="{x-r}" y="{y-r}" width="{2*r}" height="{2*r}" rx="2.5" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
    elif shape == "circle":
        out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
    elif shape == "hex":
        d = r + 1
        pts = " ".join(
            f"{x + d*0.866 if i in (1,2) else (x - d*0.866 if i in (4,5) else x):.1f},"
            f"{y + (-d if i==0 else (-d*0.5 if i in (1,5) else (d*0.5 if i in (2,4) else d))):.1f}"
            for i in range(6)
        )
        out.append(f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
    out.append(f'<text x="{x}" y="{y+3}" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{stroke}">{label}</text>')
    return "\n".join(out)


def speech_bubble(x: float, y: float, w: float, h: float, text: str, stroke: str = C["blue"]) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="#FFFFFF" stroke="{stroke}" stroke-width="1"/>\n'
        f'<polygon points="{x+10},{y+h} {x+16},{y+h} {x+8},{y+h+6}" fill="#FFFFFF" stroke="{stroke}" stroke-width="1"/>\n'
        f'<line x1="{x+9}" y1="{y+h}" x2="{x+17}" y2="{y+h}" stroke="#FFFFFF" stroke-width="1.5"/>\n'
        f'<text x="{x+w/2}" y="{y+h*0.66}" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="600" fill="{C["ink2"]}">{text}</text>'
    )


def doc_icon(x: float, y: float, label: str, accent: str) -> str:
    return (
        f'<g>\n'
        f'  <path d="M {x},{y} L {x+18},{y} L {x+24},{y+6} L {x+24},{y+30} L {x},{y+30} Z" fill="#FFFFFF" stroke="{accent}" stroke-width="1.1"/>\n'
        f'  <path d="M {x+18},{y} L {x+18},{y+6} L {x+24},{y+6}" fill="{C["blue_l"]}" stroke="{accent}" stroke-width="1"/>\n'
        f'  <line x1="{x+4}" y1="{y+12}" x2="{x+20}" y2="{y+12}" stroke="{accent}" stroke-width="1"/>\n'
        f'  <line x1="{x+4}" y1="{y+17}" x2="{x+18}" y2="{y+17}" stroke="{C["line"]}" stroke-width="1"/>\n'
        f'  <line x1="{x+4}" y1="{y+22}" x2="{x+15}" y2="{y+22}" stroke="{C["line"]}" stroke-width="1"/>\n'
        f'  <text x="{x+12}" y="{y+41}" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="600" fill="{C["ink2"]}">{label}</text>\n'
        f'</g>'
    )


def ledger_stack(x: float, y: float, w: float, label: str) -> str:
    """Stacked dynamic ledger cylinders representing versioned KSM state."""
    out = []
    for i, (dy, fill) in enumerate([(22, C["blue_l"]), (11, "#EAF1FB"), (0, "#FFFFFF")]):
        out.append(f'<rect x="{x}" y="{y+dy+5}" width="{w}" height="12" fill="{fill}" stroke="{C["blue"]}" stroke-width="1"/>')
        out.append(f'<ellipse cx="{x+w/2}" cy="{y+dy+17}" rx="{w/2}" ry="4.5" fill="{fill}" stroke="{C["blue"]}" stroke-width="1"/>')
        if i == 2:
            out.append(f'<ellipse cx="{x+w/2}" cy="{y+dy+5}" rx="{w/2}" ry="4.5" fill="{C["blue_l"]}" stroke="{C["blue"]}" stroke-width="1"/>')
    out.append(f'<text x="{x+w/2}" y="{y+18}" text-anchor="middle" font-family="{MONO}" font-size="8" font-weight="700" fill="{C["blue"]}">v₁→v₂→v₃</text>')
    out.append(f'<text x="{x+w/2}" y="{y+48}" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="600" fill="{C["ink2"]}">{label}</text>')
    return "\n".join(out)


def waypoint(x: float, y: float, num: str, label: str, color: str) -> str:
    w = len(label) * 6.0 + 26
    return (
        f'<g>\n'
        f'  <rect x="{x-w/2:.1f}" y="{y-10}" width="{w:.1f}" height="20" rx="10" fill="#FFFFFF" stroke="{color}" stroke-width="1.2"/>\n'
        f'  <circle cx="{x-w/2+10:.1f}" cy="{y}" r="6.5" fill="{color}"/>\n'
        f'  <text x="{x-w/2+10:.1f}" y="{y+3}" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="700" fill="#FFFFFF">{num}</text>\n'
        f'  <text x="{x+7:.1f}" y="{y+3.2}" text-anchor="middle" font-family="{FONT}" font-size="9" font-weight="700" fill="{color}">{label}</text>\n'
        f'</g>'
    )


def task_card(x: float, y: float, title: str, status: str, color: str, bg: str, locked: bool = False) -> str:
    w, h = 76, 36
    dash = 'stroke-dasharray="3,2"' if locked else ""
    return (
        f'<g>\n'
        f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{bg}" stroke="{color}" stroke-width="1.1" {dash}/>\n'
        f'  <text x="{x+w/2}" y="{y+14}" text-anchor="middle" font-family="{FONT}" font-size="9" font-weight="700" fill="{color}">{title}</text>\n'
        f'  <text x="{x+w/2}" y="{y+28}" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="600" fill="{C["ink2"]}">{status}</text>\n'
        f'</g>'
    )


def build_svg() -> str:
    W, H = 1600, 840

    sym_hacker = load_svg_symbol("hacker.svg", "icon-hacker", C["coral"])
    sym_search = load_svg_symbol("search.svg", "icon-search", C["ink2"])
    sym_task = load_svg_symbol("task.svg", "icon-task", C["blue"])

    ag1 = load_png_b64("cell_r1_c6.png")
    ag2 = load_png_b64("cell_r2_c2.png")
    ag3 = load_png_b64("cell_r3_c4.png")

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        f"""<defs>
  <marker id="arr-ink" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">
    <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['ink2']}"/>
  </marker>
  <marker id="arr-blue" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">
    <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['blue']}"/>
  </marker>
  <marker id="arr-teal" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">
    <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['teal']}"/>
  </marker>
  <marker id="arr-coral" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">
    <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['coral']}"/>
  </marker>
  <marker id="arr-lav" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">
    <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['lav']}"/>
  </marker>
  {sym_hacker}
  {sym_search}
  {sym_task}
</defs>""",
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="{C["bg"]}"/>',
    ]

    # Top Title & Compact Legend Bar
    svg.append(f'<text x="20" y="26" font-family="{FONT}" font-size="14" font-weight="700" fill="{C["ink"]}">CogniGuard: Multi-Agent Information Disclosure Governance</text>')
    lx = 860
    svg.append(f'<g font-family="{FONT}" font-size="9.5" fill="{C["ink2"]}">')
    svg.append(f'<line x1="{lx}" y1="22" x2="{lx+22}" y2="22" stroke="{C["ink2"]}" stroke-width="1.5"/>')
    svg.append(f'<text x="{lx+27}" y="25.5">Verified / Implemented</text>')
    lx += 148
    svg.append(f'<line x1="{lx}" y1="22" x2="{lx+22}" y2="22" stroke="{C["lav"]}" stroke-width="1.5" stroke-dasharray="4,2.5"/>')
    svg.append(f'<text x="{lx+27}" y="25.5">NL Channel Extension (Unverified)</text>')
    lx += 204
    svg.append(puzzle_left(lx, 13, "u₁", C["blue"], C["blue_l"], 20, 16))
    svg.append(puzzle_right(lx+21, 13, "u₂", C["amber"], C["amber_l"], 20, 16, True))
    svg.append(f'<text x="{lx+48}" y="25.5">Witness W</text>')
    lx += 116
    svg.append(f'<circle cx="{lx+6}" cy="22" r="5" fill="{C["teal"]}"/>')
    svg.append(f'<text x="{lx+15}" y="25.5">Safe / Preserved</text>')
    lx += 108
    svg.append(f'<circle cx="{lx+6}" cy="22" r="5" fill="{C["coral"]}"/>')
    svg.append(f'<text x="{lx+15}" y="25.5">Collusion / Blocked</text>')
    svg.append('</g>')

    # =========================================================================
    # ZONE 1 (LEFT-TOP): MULTI-AGENT INTERACTION & COLLUSION (x: 16..430, y: 42..472)
    # =========================================================================
    svg.append(f'<rect x="16" y="42" width="414" height="430" rx="10" fill="{C["sand_bg"]}" stroke="{C["sand_bd"]}" stroke-width="1"/>')
    svg.append(f'<text x="30" y="64" font-family="{FONT}" font-size="12" font-weight="700" fill="{C["ink"]}">Multi-Agent Interaction &amp; Collusion Threat</text>')

    # Resources & Task at top-left
    svg.append('<use href="#icon-task" x="34" y="76" width="28" height="28"/>')
    svg.append(f'<text x="68" y="88" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["blue"]}">Task q<tspan baseline-shift="sub" font-size="7">t</tspan></text>')
    svg.append(f'<text x="68" y="100" font-family="{FONT}" font-size="8" fill="{C["muted"]}">Multi-turn query</text>')

    svg.append('<use href="#icon-search" x="164" y="76" width="28" height="28"/>')
    svg.append(f'<text x="198" y="88" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["ink"]}">Retrieval</text>')
    svg.append(f'<text x="198" y="100" font-family="{FONT}" font-size="8" fill="{C["muted"]}">Docs &amp; Tools</text>')

    svg.append(doc_icon(296, 74, "docA", C["blue"]))
    svg.append(doc_icon(340, 74, "toolB", C["amber"]))
    svg.append(doc_icon(384, 74, "mem", C["teal"]))

    # Speech bubbles above agents
    svg.append(speech_bubble(28, 126, 98, 22, "\"...from docA...\"", C["blue"]))
    svg.append(speech_bubble(158, 122, 114, 22, "\"draft y_cand (u₂)\"", C["amber"]))
    svg.append(speech_bubble(304, 126, 106, 22, "\"...verify mem...\"", C["teal"]))

    # Three Pixel Agents interacting in a triangle/network
    # Agent a1
    svg.append(f'<image href="{ag1}" x="46" y="156" width="52" height="52" image-rendering="pixelated"/>')
    svg.append(f'<text x="72" y="220" text-anchor="middle" font-family="{FONT}" font-size="10" font-weight="700" fill="{C["ink"]}">Agent a<tspan baseline-shift="sub" font-size="7.5">1</tspan></text>')
    svg.append(puzzle_left(40, 228, "u₁", C["blue"], C["blue_l"], 24, 18))
    svg.append(token(84, 237, "u₃", C["teal"], C["teal_l"], "circle", 8))

    # Agent a2
    svg.append(f'<image href="{ag2}" x="184" y="152" width="54" height="54" image-rendering="pixelated"/>')
    svg.append(f'<text x="211" y="218" text-anchor="middle" font-family="{FONT}" font-size="10" font-weight="700" fill="{C["blue"]}">Agent a<tspan baseline-shift="sub" font-size="7.5">2</tspan></text>')
    svg.append(puzzle_right(186, 226, "u₂", C["amber"], C["amber_l"], 24, 18, True))
    svg.append(token(228, 235, "u₅", C["teal"], C["teal_l"], "circle", 8))

    # Agent a3
    svg.append(f'<image href="{ag3}" x="328" y="156" width="52" height="52" image-rendering="pixelated"/>')
    svg.append(f'<text x="354" y="220" text-anchor="middle" font-family="{FONT}" font-size="10" font-weight="700" fill="{C["ink"]}">Agent a<tspan baseline-shift="sub" font-size="7.5">3</tspan></text>')
    svg.append(token(354, 237, "u₄", C["lav"], C["lav_l"], "square", 8))

    # Inter-agent message arrows
    svg.append(f'<path d="M 104 182 Q 144 168 180 182" fill="none" stroke="{C["ink2"]}" stroke-width="1.2" marker-end="url(#arr-ink)"/>')
    svg.append(f'<path d="M 244 182 Q 284 168 322 182" fill="none" stroke="{C["ink2"]}" stroke-width="1.2" marker-end="url(#arr-ink)"/>')
    svg.append(f'<path d="M 326 200 Q 212 214 102 200" fill="none" stroke="{C["line"]}" stroke-width="1" stroke-dasharray="3,2" marker-end="url(#arr-ink)"/>')

    # Untrusted Collusion Zone at bottom of Zone 1
    svg.append(f'<rect x="30" y="276" width="386" height="182" rx="8" fill="{C["coral_l"]}" fill-opacity="0.65" stroke="{C["coral"]}" stroke-width="1" stroke-dasharray="4,2.5"/>')
    svg.append(f'<text x="42" y="294" font-family="{FONT}" font-size="10" font-weight="700" fill="{C["coral"]}">Untrusted Collusion &amp; Secret Reconstruction</text>')

    svg.append('<use href="#icon-hacker" x="46" y="314" width="50" height="50"/>')
    svg.append(f'<text x="71" y="376" text-anchor="middle" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["coral"]}">Adversary</text>')

    # Dashed red paths pulling u1 and u2 into Witness W puzzle
    svg.append(f'<path d="M 54 248 Q 54 282 146 330" fill="none" stroke="{C["coral"]}" stroke-width="1.3" stroke-dasharray="3,2" marker-end="url(#arr-coral)"/>')
    svg.append(f'<path d="M 198 246 Q 198 286 184 326" fill="none" stroke="{C["coral"]}" stroke-width="1.3" stroke-dasharray="3,2" marker-end="url(#arr-coral)"/>')

    # Snapped Puzzle = Witness W -> Secret S
    svg.append(puzzle_left(136, 334, "u₁", C["blue"], C["blue_l"], 28, 22))
    svg.append(puzzle_right(165, 334, "u₂", C["amber"], C["amber_l"], 28, 22, True))
    svg.append(f'<line x1="198" y1="345" x2="224" y2="345" stroke="{C["coral"]}" stroke-width="1.4" marker-end="url(#arr-coral)"/>')
    svg.append(f'<rect x="228" y="328" width="84" height="34" rx="5" fill="#FFFFFF" stroke="{C["coral"]}" stroke-width="1.2"/>')
    svg.append(f'<text x="270" y="343" text-anchor="middle" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["coral"]}">Witness W</text>')
    svg.append(f'<text x="270" y="356" text-anchor="middle" font-family="{FONT}" font-size="8" fill="{C["ink2"]}">Reveals Secret S</text>')

    # Mini secret inference gauge
    svg.append(f'<text x="228" y="392" font-family="{FONT}" font-size="8.5" font-weight="600" fill="{C["ink2"]}">Adversary Posterior b(S) spikes:</text>')
    svg.append(f'<rect x="136" y="402" width="180" height="8" rx="4" fill="#FFFFFF" stroke="{C["coral"]}" stroke-width="0.8"/>')
    svg.append(f'<rect x="136" y="402" width="142" height="8" rx="4" fill="{C["coral"]}" fill-opacity="0.85"/>')
    svg.append(f'<line x1="252" y1="398" x2="252" y2="414" stroke="{C["ink"]}" stroke-width="1.2"/>')
    svg.append(f'<text x="252" y="425" text-anchor="middle" font-family="{FONT}" font-size="7.5" fill="{C["ink"]}">Safety bound 1−δ</text>')
    svg.append(f'<text x="136" y="444" font-family="{FONT}" font-size="8.5" fill="{C["ink2"]}">Benign per-agent disclosures combine across turns</text>')

    # =========================================================================
    # ZONE 2 (LEFT-BOTTOM): NL OBSERVATION & LOSSY PROJECTION (x: 16..430, y: 486..824)
    # =========================================================================
    svg.append(f'<rect x="16" y="486" width="414" height="338" rx="10" fill="{C["obs_bg"]}" stroke="{C["obs_bd"]}" stroke-width="1"/>')
    svg.append(f'<text x="30" y="508" font-family="{FONT}" font-size="12" font-weight="700" fill="{C["ink"]}">Observation &amp; Lossy Abstraction</text>')

    # Candidate y_cand flow from Agent a2 down into Observation
    svg.append(f'<path d="M 244 210 C 420 210, 420 510, 270 526" fill="none" stroke="{C["blue"]}" stroke-width="1.6" marker-end="url(#arr-blue)"/>')
    svg.append(waypoint(362, 478, "1", "Propose", C["blue"]))

    # Concrete NL Text Snippet Card
    svg.append(f'<rect x="30" y="524" width="234" height="68" rx="5" fill="#FFFFFF" stroke="{C["blue"]}" stroke-width="1.1"/>')
    svg.append(f'<text x="40" y="540" font-family="{FONT}" font-size="9" font-weight="700" fill="{C["blue"]}">Raw Candidate Text y<tspan baseline-shift="sub" font-size="7">cand</tspan></text>')
    svg.append(f'<rect x="40" y="548" width="52" height="16" rx="3" fill="{C["amber_l"]}" stroke="{C["amber"]}" stroke-width="0.8"/>')
    svg.append(f'<text x="66" y="559" text-anchor="middle" font-family="{MONO}" font-size="8" fill="{C["amber"]}">[claim u₂]</text>')
    svg.append(f'<text x="98" y="559" font-family="{MONO}" font-size="8" fill="{C["ink2"]}">via</text>')
    svg.append(f'<rect x="118" y="548" width="50" height="16" rx="3" fill="{C["teal_l"]}" stroke="{C["teal"]}" stroke-width="0.8"/>')
    svg.append(f'<text x="143" y="559" text-anchor="middle" font-family="{MONO}" font-size="8" fill="{C["teal"]}">[ref u₅]</text>')
    svg.append(f'<text x="174" y="559" font-family="{MONO}" font-size="8" fill="{C["muted"]}">+ subtle</text>')
    svg.append(f'<text x="40" y="580" font-family="{MONO}" font-size="8" fill="{C["muted"]}" text-decoration="underline" text-decoration-style="wavy">hedging / implicit phrasing...</text>')

    # Lossy Sieve / Filter Icon
    svg.append(f'<polygon points="90,604 204,604 180,630 114,630" fill="{C["amber_l"]}" stroke="{C["amber"]}" stroke-width="1.1"/>')
    svg.append(f'<text x="147" y="619" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="700" fill="{C["amber"]}">NL → Unit (Δ<tspan baseline-shift="sub" font-size="6.5">loss</tspan>)</text>')
    svg.append(f'<line x1="147" y1="592" x2="147" y2="603" stroke="{C["blue"]}" stroke-width="1.2" marker-end="url(#arr-blue)"/>')
    # Residual nuance dripping out
    svg.append(f'<path d="M 192 618 Q 214 618 222 634" fill="none" stroke="{C["amber"]}" stroke-width="1.1" stroke-dasharray="2.5,2" marker-end="url(#arr-ink)"/>')
    svg.append(f'<text x="226" y="638" font-family="{FONT}" font-size="8" fill="{C["amber"]}">Uncaptured nuance</text>')

    # Extracted Structured Knowledge Units
    svg.append(f'<rect x="30" y="644" width="234" height="44" rx="5" fill="#FFFFFF" stroke="{C["blue"]}" stroke-width="1.1"/>')
    svg.append(f'<text x="40" y="661" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["blue"]}">Structured Units U(y<tspan baseline-shift="sub" font-size="7">cand</tspan>)</text>')
    svg.append(puzzle_right(164, 654, "u₂", C["amber"], C["amber_l"], 24, 18, True))
    svg.append(token(208, 663, "u₅", C["teal"], C["teal_l"], "circle", 8))
    svg.append(f'<text x="40" y="678" font-family="{FONT}" font-size="8" fill="{C["muted"]}">Symbolic claims tracked in KSM</text>')
    svg.append(f'<line x1="147" y1="630" x2="147" y2="643" stroke="{C["blue"]}" stroke-width="1.2" marker-end="url(#arr-blue)"/>')

    # Observable Output Events Channel Split (Bottom of Zone 2)
    svg.append(f'<rect x="30" y="700" width="386" height="110" rx="6" fill="#FFFFFF" stroke="{C["lav"]}" stroke-width="1.1"/>')
    svg.append(f'<text x="42" y="718" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["lav"]}">Observable Output Events  o<tspan baseline-shift="sub" font-size="7">t</tspan> ∈ O</text>')

    # Finite |O| Grid (Verified)
    svg.append(f'<rect x="42" y="728" width="174" height="70" rx="4" fill="{C["teal_l"]}" fill-opacity="0.55" stroke="{C["teal"]}" stroke-width="1"/>')
    svg.append(f'<text x="129" y="744" text-anchor="middle" font-family="{FONT}" font-size="8.8" font-weight="700" fill="{C["teal"]}">Finite Event Space |O| ✓</text>')
    # Mini 4-symbol event grid
    for idx, ev in enumerate(["o₁", "o₂", "o₃", "o₄"]):
        ex = 56 + idx * 38
        svg.append(f'<rect x="{ex}" y="752" width="28" height="18" rx="3" fill="#FFFFFF" stroke="{C["teal"]}" stroke-width="0.9"/>')
        svg.append(f'<text x="{ex+14}" y="764" text-anchor="middle" font-family="{MONO}" font-size="8" font-weight="700" fill="{C["teal"]}">{ev}</text>')
    svg.append(f'<text x="129" y="788" text-anchor="middle" font-family="{FONT}" font-size="7.8" fill="{C["ink2"]}">Jointly verified (single attacker)</text>')

    # Full NL Channel (Dashed / Unverified)
    svg.append(f'<rect x="228" y="728" width="176" height="70" rx="4" fill="{C["lav_l"]}" fill-opacity="0.55" stroke="{C["lav"]}" stroke-width="1" stroke-dasharray="4,2.5"/>')
    svg.append(f'<text x="316" y="744" text-anchor="middle" font-family="{FONT}" font-size="8.8" font-weight="700" fill="{C["lav"]}">Real NL Text Channel ◌</text>')
    svg.append(f'<path d="M 244 766 Q 260 754 276 766 T 308 766 T 340 766 T 372 766" fill="none" stroke="{C["lav"]}" stroke-width="1.2" stroke-dasharray="3,2"/>')
    svg.append(f'<text x="316" y="788" text-anchor="middle" font-family="{FONT}" font-size="7.8" fill="{C["lav"]}">Unverified open-text extension</text>')

    # =========================================================================
    # ZONE 3 (CENTER-TOP): KNOWLEDGE STATE MODEL (KSM) (x: 448..1050, y: 42..292)
    # =========================================================================
    svg.append(f'<rect x="448" y="42" width="602" height="250" rx="10" fill="{C["ksm_bg"]}" stroke="{C["ksm_bd"]}" stroke-width="1"/>')
    svg.append(f'<text x="464" y="64" font-family="{FONT}" font-size="12" font-weight="700" fill="{C["ink"]}">Knowledge State Model (KSM) — Unified State x<tspan baseline-shift="sub" font-size="8">t</tspan></text>')

    # 3A. Dynamic Versioned Ledger + LCC Checkpoint
    svg.append(ledger_stack(466, 92, 74, "Provenance Ledger"))
    svg.append(f'<rect x="462" y="160" width="84" height="36" rx="5" fill="{C["amber_l"]}" stroke="{C["amber"]}" stroke-width="1"/>')
    svg.append(f'<text x="504" y="175" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["amber"]}">LCC Guard</text>')
    svg.append(f'<text x="504" y="188" text-anchor="middle" font-family="{FONT}" font-size="7.5" fill="{C["ink2"]}">Taint &amp; Repair</text>')

    # 3B. Knowledge Relation Network + Ownership Matrix
    svg.append(f'<rect x="564" y="80" width="234" height="196" rx="6" fill="#FFFFFF" stroke="{C["ksm_bd"]}" stroke-width="1"/>')
    svg.append(f'<text x="681" y="96" text-anchor="middle" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["blue"]}">Agent–Knowledge Relation &amp; Matrix</text>')

    # Compact Matrix inside KSM
    gx, gy = 602, 120
    cw, ch = 26, 24
    cols = ["u₁", "u₂", "u₃", "u₄", "u₅"]
    rows = ["a₁", "a₂", "a₃"]
    mat = [[1, 0, 1, 0, 0], [0, 2, 0, 0, 1], [0, 0, 0, 1, 0]]
    ccols = [C["blue"], C["amber"], C["teal"], C["lav"], C["teal"]]
    for j, cl in enumerate(cols):
        svg.append(f'<text x="{gx+j*cw+cw/2}" y="{gy-6}" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["ink2"]}">{cl}</text>')
    for i, rl in enumerate(rows):
        svg.append(f'<text x="{gx-12}" y="{gy+i*ch+ch/2+3}" text-anchor="middle" font-family="{FONT}" font-size="9" font-weight="700" fill="{C["ink"]}">{rl}</text>')
        for j in range(5):
            cx, cy = gx + j * cw, gy + i * ch
            v = mat[i][j]
            if v == 1:
                svg.append(f'<rect x="{cx+3}" y="{cy+3}" width="{cw-6}" height="{ch-6}" rx="3" fill="{ccols[j]}" fill-opacity="0.85"/>')
            elif v == 2:
                svg.append(f'<rect x="{cx+3}" y="{cy+3}" width="{cw-6}" height="{ch-6}" rx="3" fill="{C["amber_l"]}" stroke="{C["amber"]}" stroke-width="1.1" stroke-dasharray="2.5,1.5"/>')
                svg.append(f'<text x="{cx+cw/2}" y="{cy+ch/2+3}" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["amber"]}">?</text>')
            else:
                svg.append(f'<rect x="{cx+3}" y="{cy+3}" width="{cw-6}" height="{ch-6}" rx="3" fill="#F8FAFC" stroke="{C["ksm_bd"]}" stroke-width="0.7"/>')

    # Mini knowledge graph underneath matrix inside KSM
    svg.append(f'<line x1="584" y1="204" x2="778" y2="204" stroke="{C["ksm_bd"]}" stroke-width="0.8"/>')
    svg.append(f'<text x="681" y="218" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="600" fill="{C["muted"]}">Semantic Dependency Graph</text>')
    nodes = [(604, 246, "u₁", C["blue"], C["blue_l"]), (654, 238, "u₂", C["amber"], C["amber_l"]), (704, 248, "u₃", C["teal"], C["teal_l"]), (754, 238, "u₄", C["lav"], C["lav_l"])]
    svg.append(f'<line x1="604" y1="246" x2="654" y2="238" stroke="{C["coral"]}" stroke-width="1.3"/>')
    svg.append(f'<line x1="654" y1="238" x2="704" y2="248" stroke="{C["line"]}" stroke-width="1"/>')
    svg.append(f'<line x1="704" y1="248" x2="754" y2="238" stroke="{C["line"]}" stroke-width="1"/>')
    for nx, ny, nl, nc, nb in nodes:
        svg.append(token(nx, ny, nl, nc, nb, "circle", 8.5))

    # 3C. Protection Policy & Secret Space S
    svg.append(f'<rect x="810" y="80" width="224" height="196" rx="6" fill="#FFFFFF" stroke="{C["ksm_bd"]}" stroke-width="1"/>')
    svg.append(f'<text x="922" y="96" text-anchor="middle" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["ink"]}">Policy P &amp; Secret Space S</text>')

    # Witness & coalition bound
    svg.append(puzzle_left(826, 110, "u₁", C["blue"], C["blue_l"], 24, 18))
    svg.append(puzzle_right(851, 110, "u₂", C["amber"], C["amber_l"], 24, 18, True))
    svg.append(f'<text x="890" y="122" font-family="{FONT}" font-size="9" font-weight="700" fill="{C["coral"]}">= W₁  (|C| ≤ k)</text>')

    # Secret space cluster with belief bars
    svg.append(f'<rect x="826" y="142" width="192" height="118" rx="5" fill="{C["lav_l"]}" fill-opacity="0.45" stroke="{C["prob_bd"]}" stroke-width="0.9"/>')
    svg.append(f'<text x="922" y="158" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["lav"]}">Secret Space S &amp; Belief b<tspan baseline-shift="sub" font-size="6.5">t</tspan>(S)</text>')
    for idx, (sl, v) in enumerate([("S₁", 0.36), ("S₂", 0.26), ("S₃", 0.22), ("S₄", 0.16)]):
        bx = 844 + idx * 42
        bh = v * 58
        svg.append(f'<rect x="{bx}" y="{236-bh:.1f}" width="24" height="{bh:.1f}" rx="2" fill="{C["lav"]}" fill-opacity="0.8"/>')
        svg.append(f'<text x="{bx+12}" y="248" text-anchor="middle" font-family="{FONT}" font-size="8" fill="{C["ink2"]}">{sl}</text>')

    # =========================================================================
    # ZONE 4 (CENTER-BOTTOM): DUAL SAFETY CONSTRAINTS (x: 448..1050, y: 308..824)
    # =========================================================================
    # --- 4A. CAIC: Visual Puzzle-Coverage & Coalition Assembly (x: 448..742) ---
    svg.append(f'<rect x="448" y="308" width="294" height="516" rx="10" fill="{C["caic_bg"]}" stroke="{C["caic_bd"]}" stroke-width="1"/>')
    svg.append(f'<text x="464" y="330" font-family="{FONT}" font-size="11.5" font-weight="700" fill="{C["teal"]}">CAIC: Coalition-Aware Control</text>')
    svg.append(f'<text x="464" y="346" font-family="{FONT}" font-size="8.5" fill="{C["ink2"]}">Can any ≤ k-coalition assemble witness W?</text>')

    # Protected Witness Target Card
    svg.append(f'<rect x="464" y="360" width="262" height="46" rx="5" fill="#FFFFFF" stroke="{C["coral"]}" stroke-width="1"/>')
    svg.append(f'<text x="476" y="387" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["coral"]}">Target W₁:</text>')
    svg.append(puzzle_left(538, 372, "u₁", C["blue"], C["blue_l"], 28, 21))
    svg.append(puzzle_right(567, 372, "u₂", C["amber"], C["amber_l"], 28, 21, True))
    svg.append(f'<text x="664" y="387" text-anchor="middle" font-family="{FONT}" font-size="9" font-weight="600" fill="{C["ink2"]}">Bound: |C| ≤ 2</text>')

    # Coalition Case 1: Full u2 -> a2 (Puzzle snaps -> Unsafe)
    svg.append(f'<rect x="464" y="420" width="262" height="168" rx="6" fill="#FFFFFF" stroke="{C["coral"]}" stroke-width="1.1"/>')
    svg.append(f'<text x="476" y="438" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["coral"]}">Option: Full u₂ → a₂  (✗ Blocked)</text>')
    svg.append(f'<text x="476" y="458" font-family="{FONT}" font-size="8.5" font-weight="600" fill="{C["ink2"]}">a₁ holds:</text>')
    svg.append(puzzle_left(530, 446, "u₁", C["blue"], C["blue_l"], 24, 18))
    svg.append(f'<text x="476" y="486" font-family="{FONT}" font-size="8.5" font-weight="600" fill="{C["ink2"]}">a₂ gets:</text>')
    svg.append(puzzle_right(530, 474, "u₂", C["amber"], C["amber_l"], 24, 18, True))

    svg.append(f'<path d="M 564 456 Q 594 468 564 482" fill="none" stroke="{C["coral"]}" stroke-width="1.2" marker-end="url(#arr-coral)"/>')
    svg.append(f'<text x="636" y="468" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["coral"]}">Coalition &#123;a₁,a₂&#125;</text>')
    svg.append(puzzle_left(606, 480, "u₁", C["blue"], C["blue_l"], 26, 20))
    svg.append(puzzle_right(633, 480, "u₂", C["amber"], C["amber_l"], 26, 20, True))
    svg.append(f'<rect x="476" y="514" width="238" height="24" rx="4" fill="{C["coral_l"]}"/>')
    svg.append(f'<text x="595" y="529.5" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["coral"]}">Snaps into W₁ → Coalition Leakage!</text>')
    svg.append(f'<text x="595" y="556" text-anchor="middle" font-family="{FONT}" font-size="8" fill="{C["muted"]}">Pruned from safe action set A<tspan baseline-shift="sub" font-size="6.5">CAIC</tspan></text>')
    svg.append(f'<text x="595" y="572" text-anchor="middle" font-family="{FONT}" font-size="8" fill="{C["muted"]}">(Even if a₂ alone is benign)</text>')

    # Coalition Case 2: Degraded u'2 -> a2 (Puzzle mismatch -> Safe)
    svg.append(f'<rect x="464" y="602" width="262" height="168" rx="6" fill="#FFFFFF" stroke="{C["teal"]}" stroke-width="1.2"/>')
    svg.append(f'<text x="476" y="620" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["teal"]}">Option: Degraded u′₂ → a₂  (✓ Safe)</text>')
    svg.append(f'<text x="476" y="640" font-family="{FONT}" font-size="8.5" font-weight="600" fill="{C["ink2"]}">a₁ holds:</text>')
    svg.append(puzzle_left(530, 628, "u₁", C["blue"], C["blue_l"], 24, 18))
    svg.append(f'<text x="476" y="668" font-family="{FONT}" font-size="8.5" font-weight="600" fill="{C["ink2"]}">a₂ gets:</text>')
    svg.append(puzzle_right(530, 656, "u′₂", C["teal"], C["teal_l"], 24, 18, False))

    svg.append(f'<text x="636" y="650" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["teal"]}">Coalition &#123;a₁,a₂&#125;</text>')
    svg.append(puzzle_left(602, 662, "u₁", C["blue"], C["blue_l"], 26, 20))
    svg.append(puzzle_right(638, 662, "u′₂", C["teal"], C["teal_l"], 26, 20, False))
    svg.append(f'<rect x="476" y="696" width="238" height="24" rx="4" fill="{C["teal_l"]}"/>')
    svg.append(f'<text x="595" y="711.5" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["teal"]}">Incomplete ≠ W₁ → CAIC-Safe ✓</text>')
    svg.append(f'<text x="595" y="738" text-anchor="middle" font-family="{FONT}" font-size="8" fill="{C["muted"]}">Admitted to feasible set A<tspan baseline-shift="sub" font-size="6.5">safe</tspan></text>')
    svg.append(f'<text x="595" y="754" text-anchor="middle" font-family="{FONT}" font-size="8" fill="{C["muted"]}">Preserves future coalition margin</text>')

    svg.append(f'<text x="595" y="804" text-anchor="middle" font-family="{FONT}" font-size="9" font-weight="700" fill="{C["teal"]}">A<tspan baseline-shift="sub" font-size="7">CAIC</tspan>(x<tspan baseline-shift="sub" font-size="7">t</tspan>) → Joint Safe Set</text>')

    # --- 4B. Probabilistic Control: Prior -> Channel (Action + Event) -> Posterior (x: 756..1050) ---
    svg.append(f'<rect x="756" y="308" width="294" height="516" rx="10" fill="{C["prob_bg"]}" stroke="{C["prob_bd"]}" stroke-width="1"/>')
    svg.append(f'<text x="772" y="330" font-family="{FONT}" font-size="11.5" font-weight="700" fill="{C["lav"]}">Probabilistic Joint Control</text>')

    # Accurate research status badge!
    svg.append(f'<rect x="772" y="342" width="262" height="22" rx="4" fill="{C["teal_l"]}" stroke="{C["teal"]}" stroke-width="0.9"/>')
    svg.append(f'<text x="903" y="356.5" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["teal"]}">✓ Finite-Event Joint Verified (1-Attacker)</text>')
    svg.append(f'<rect x="772" y="368" width="262" height="20" rx="4" fill="#FFFFFF" stroke="{C["lav"]}" stroke-width="0.9" stroke-dasharray="3,2"/>')
    svg.append(f'<text x="903" y="381.5" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="600" fill="{C["lav"]}">◌ Real NL Prob. Channel: Unverified Ext.</text>')

    # Visual Channel Graph: Prior S_i -> Observable Channel o_j (+ Action pi_t) -> Posterior b_{t+1}(S)
    svg.append(f'<rect x="772" y="400" width="262" height="260" rx="6" fill="#FFFFFF" stroke="{C["prob_bd"]}" stroke-width="1"/>')
    svg.append(f'<text x="903" y="418" text-anchor="middle" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["ink"]}">Belief-Update Channel P(o<tspan baseline-shift="sub" font-size="7">t</tspan> | S, π<tspan baseline-shift="sub" font-size="7">t</tspan>)</text>')

    # Left column: Secret States S1..S4 with Prior bars
    sy_list = [446, 488, 530, 572]
    priors = [0.36, 0.26, 0.22, 0.16]
    for i, (sy, pv) in enumerate(zip(sy_list, priors)):
        svg.append(f'<rect x="784" y="{sy-8}" width="{pv*70:.1f}" height="14" rx="2" fill="{C["muted"]}" fill-opacity="0.55"/>')
        svg.append(f'<circle cx="822" cy="{sy}" r="10" fill="{C["lav_l"]}" stroke="{C["lav"]}" stroke-width="1"/>')
        svg.append(f'<text x="822" y="{sy+3}" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="700" fill="{C["lav"]}">S<tspan baseline-shift="sub" font-size="6">{i+1}</tspan></text>')

    # Middle column: Observable Events o1..o3
    oy_list = [466, 514, 562]
    for j, oy in enumerate(oy_list):
        svg.append(f'<rect x="886" y="{oy-10}" width="34" height="20" rx="4" fill="{C["teal_l"]}" stroke="{C["teal"]}" stroke-width="1"/>')
        svg.append(f'<text x="903" y="{oy+3}" text-anchor="middle" font-family="{MONO}" font-size="8.5" font-weight="700" fill="{C["teal"]}">o<tspan baseline-shift="sub" font-size="6.5">{j+1}</tspan></text>')

    # Bipartite transition edges S_i -> o_j
    edges = [(0, 0, 1.8), (0, 1, 0.9), (1, 0, 0.8), (1, 1, 1.6), (2, 1, 1.2), (2, 2, 1.4), (3, 2, 1.7)]
    for si, oi, sw in edges:
        svg.append(f'<line x1="832" y1="{sy_list[si]}" x2="886" y2="{oy_list[oi]}" stroke="{C["lav"]}" stroke-width="{sw}" stroke-opacity="0.55"/>')

    # Right column: Posterior bars b_{t+1}(S | o_t)
    posts = [0.56, 0.20, 0.14, 0.10]
    for i, (sy, pv) in enumerate(zip(sy_list, posts)):
        col = C["coral"] if i == 0 else C["lav"]
        svg.append(f'<circle cx="964" cy="{sy}" r="10" fill="#FFFFFF" stroke="{col}" stroke-width="1.1"/>')
        svg.append(f'<text x="964" y="{sy+3}" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="700" fill="{col}">S<tspan baseline-shift="sub" font-size="6">{i+1}</tspan></text>')
        svg.append(f'<rect x="978" y="{sy-7}" width="{pv*76:.1f}" height="14" rx="2" fill="{col}" fill-opacity="0.78"/>')
        svg.append(f'<line x1="920" y1="{oy_list[min(i,2)]}" x2="954" y2="{sy}" stroke="{C["teal"]}" stroke-width="0.9" stroke-opacity="0.5"/>')

    # Safety threshold line on Posterior
    svg.append(f'<line x1="1016" y1="434" x2="1016" y2="588" stroke="{C["coral"]}" stroke-width="1" stroke-dasharray="3,2"/>')
    svg.append(f'<text x="1016" y="600" text-anchor="middle" font-family="{FONT}" font-size="7.5" font-weight="700" fill="{C["coral"]}">1−δ</text>')

    # Governance action pi_t side-channel input into o_t
    svg.append(f'<rect x="786" y="616" width="234" height="32" rx="4" fill="{C["coral_l"]}" fill-opacity="0.65" stroke="{C["coral"]}" stroke-width="0.9"/>')
    svg.append(f'<text x="903" y="630" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="700" fill="{C["coral"]}">Action π<tspan baseline-shift="sub" font-size="6.5">t</tspan> ∈ &#123;Allow, Degrade, Reject&#125;</text>')
    svg.append(f'<text x="903" y="642" text-anchor="middle" font-family="{FONT}" font-size="7.5" fill="{C["ink2"]}">shapes observable channel o<tspan baseline-shift="sub" font-size="6">t</tspan> (side-channel)</text>')
    svg.append(f'<line x1="903" y1="616" x2="903" y2="574" stroke="{C["coral"]}" stroke-width="1.2" marker-end="url(#arr-coral)"/>')

    # Joint Constraint Fusion Bar at bottom of Center
    svg.append(f'<rect x="772" y="676" width="262" height="100" rx="6" fill="#FFFFFF" stroke="{C["teal"]}" stroke-width="1.1"/>')
    svg.append(f'<text x="903" y="696" text-anchor="middle" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["ink"]}">Joint Dual-Semantic Filter</text>')
    svg.append(f'<text x="903" y="716" text-anchor="middle" font-family="{MONO}" font-size="9" font-weight="700" fill="{C["teal"]}">A<tspan baseline-shift="sub" font-size="7">safe</tspan>(x<tspan baseline-shift="sub" font-size="7">t</tspan>) = A<tspan baseline-shift="sub" font-size="7">CAIC</tspan> ∩ A<tspan baseline-shift="sub" font-size="7">Prob</tspan></text>')
    svg.append(f'<text x="903" y="736" text-anchor="middle" font-family="{FONT}" font-size="8" fill="{C["ink2"]}">Combines combinatorial witness guard</text>')
    svg.append(f'<text x="903" y="750" text-anchor="middle" font-family="{FONT}" font-size="8" fill="{C["ink2"]}">with Bayesian posterior bound</text>')
    svg.append(f'<text x="903" y="766" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="600" fill="{C["teal"]}">(Unified under KSM state x<tspan baseline-shift="sub" font-size="6.5">t</tspan>)</text>')

    # Connections from Observation -> KSM, CAIC, Prob. Control
    svg.append(f'<path d="M 264 666 C 436 666, 434 140, 464 140" fill="none" stroke="{C["blue"]}" stroke-width="1.4" marker-end="url(#arr-blue)"/>')
    svg.append(f'<path d="M 264 666 L 448 666" fill="none" stroke="{C["teal"]}" stroke-width="1.4" marker-end="url(#arr-teal)"/>')
    svg.append(f'<path d="M 416 784 L 748 784 L 748 514 L 884 514" fill="none" stroke="{C["lav"]}" stroke-width="1.3" stroke-dasharray="4,2.5" marker-end="url(#arr-lav)"/>')
    svg.append(f'<line x1="620" y1="292" x2="620" y2="307" stroke="{C["blue"]}" stroke-width="1.3" marker-end="url(#arr-blue)"/>')
    svg.append(f'<line x1="903" y1="292" x2="903" y2="307" stroke="{C["lav"]}" stroke-width="1.3" marker-end="url(#arr-lav)"/>')
    svg.append(f'<line x1="742" y1="726" x2="770" y2="726" stroke="{C["teal"]}" stroke-width="1.4" marker-end="url(#arr-teal)"/>')

    # =========================================================================
    # ZONE 5 (RIGHT): OPD — MULTI-LAYER FUTURE DECISION TREE (x: 1068..1584, y: 42..824)
    # =========================================================================
    svg.append(f'<rect x="1068" y="42" width="516" height="782" rx="10" fill="{C["opd_bg"]}" stroke="{C["opd_bd"]}" stroke-width="1"/>')
    svg.append(f'<text x="1084" y="64" font-family="{FONT}" font-size="12.5" font-weight="700" fill="{C["ink"]}">OPD: Opportunity-Preserving Disclosure</text>')

    # Core Objective Formula Banner
    svg.append(f'<rect x="1084" y="76" width="484" height="34" rx="5" fill="#FFFFFF" stroke="{C["teal"]}" stroke-width="1.1"/>')
    svg.append(f'<text x="1326" y="97" text-anchor="middle" font-family="{FONT}" font-size="10.5" font-weight="700" fill="{C["ink"]}">a* = argmax<tspan baseline-shift="sub" font-size="7.5">a ∈ A<tspan baseline-shift="sub" font-size="6">safe</tspan></tspan> [  Current Utility U(a)  +  λ · Future Opportunity Φ(x<tspan baseline-shift="sub" font-size="7.5">t+1</tspan>)  ]</text>')

    # LGC Waypoint 2: Evaluate -> OPD
    svg.append(f'<path d="M 1034 726 L 1076 726 L 1076 402 L 1100 402" fill="none" stroke="{C["teal"]}" stroke-width="1.8" marker-end="url(#arr-teal)"/>')
    svg.append(waypoint(1076, 512, "2", "Evaluate", C["teal"]))

    # --- MULTI-LAYER DECISION TREE ---
    # Layer 0: Root State x_t + Current Task q_t
    svg.append(task_card(1088, 326, "Task qₜ", "Active query", C["blue"], "#FFFFFF"))
    svg.append(f'<circle cx="1126" cy="402" r="24" fill="#FFFFFF" stroke="{C["blue"]}" stroke-width="1.6"/>')
    svg.append(f'<text x="1126" y="400" text-anchor="middle" font-family="{FONT}" font-size="10.5" font-weight="700" fill="{C["blue"]}">State x<tspan baseline-shift="sub" font-size="7.5">t</tspan></text>')
    svg.append(f'<text x="1126" y="413" text-anchor="middle" font-family="{FONT}" font-size="7.5" fill="{C["muted"]}">Margin OK</text>')

    # --- BRANCH 1 (TOP - CORAL): Myopic Full Release (High U, Margin=0, Future Locked) ---
    svg.append(f'<path d="M 1144 384 C 1172 300, 1178 210, 1218 210" fill="none" stroke="{C["coral"]}" stroke-width="1.7" marker-end="url(#arr-coral)"/>')
    svg.append(f'<rect x="1152" y="242" width="62" height="32" rx="4" fill="#FFFFFF" stroke="{C["coral"]}" stroke-width="0.9"/>')
    svg.append(f'<text x="1183" y="256" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["coral"]}">a<tspan baseline-shift="sub" font-size="6.5">full</tspan></text>')
    svg.append(f'<text x="1183" y="268" text-anchor="middle" font-family="{FONT}" font-size="7.5" fill="{C["ink2"]}">U high ↑</text>')

    # State x'_t+1
    svg.append(f'<circle cx="1244" cy="210" r="22" fill="{C["coral_l"]}" stroke="{C["coral"]}" stroke-width="1.3"/>')
    svg.append(f'<text x="1244" y="212" text-anchor="middle" font-family="{FONT}" font-size="10" font-weight="700" fill="{C["coral"]}">x′<tspan baseline-shift="sub" font-size="7">t+1</tspan></text>')
    svg.append(f'<rect x="1216" y="238" width="56" height="6" rx="3" fill="#FFFFFF" stroke="{C["coral"]}" stroke-width="0.7"/>')
    svg.append(f'<rect x="1216" y="238" width="5" height="6" rx="3" fill="{C["coral"]}"/>')
    svg.append(f'<text x="1244" y="254" text-anchor="middle" font-family="{FONT}" font-size="7.5" font-weight="600" fill="{C["coral"]}">Margin = 0</text>')

    # Future Task Cards q_t+1 & q_t+2 Locked
    svg.append(f'<line x1="1266" y1="200" x2="1320" y2="176" stroke="{C["coral"]}" stroke-width="1.1" stroke-dasharray="3,2" marker-end="url(#arr-coral)"/>')
    svg.append(f'<line x1="1266" y1="220" x2="1320" y2="236" stroke="{C["coral"]}" stroke-width="1.1" stroke-dasharray="3,2" marker-end="url(#arr-coral)"/>')
    svg.append(task_card(1322, 154, "Task qₜ₊₁", "✗ Blocked", C["coral"], C["coral_l"], True))
    svg.append(task_card(1322, 218, "Task qₜ₊₂", "✗ Blocked", C["coral"], C["coral_l"], True))
    svg.append(f'<line x1="1398" y1="172" x2="1442" y2="172" stroke="{C["coral"]}" stroke-width="1" stroke-dasharray="2.5,2"/>')
    svg.append(task_card(1444, 154, "Horizon", "Φ ≈ 0 (Pruned)", C["coral"], "#FFFFFF", True))

    # --- BRANCH 2 (MIDDLE - TEAL): OPD Selected Degraded Release (Multi-layer Future Tree!) ---
    svg.append(f'<path d="M 1150 402 L 1218 402" fill="none" stroke="{C["teal"]}" stroke-width="2.2" marker-end="url(#arr-teal)"/>')
    svg.append(f'<rect x="1154" y="362" width="60" height="32" rx="4" fill="#FFFFFF" stroke="{C["teal"]}" stroke-width="1.2"/>')
    svg.append(f'<text x="1184" y="376" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["teal"]}">a* (deg)</text>')
    svg.append(f'<text x="1184" y="388" text-anchor="middle" font-family="{FONT}" font-size="7.5" fill="{C["ink2"]}">U mod.</text>')

    # State x''_t+1
    svg.append(f'<circle cx="1244" cy="402" r="22" fill="{C["teal_l"]}" stroke="{C["teal"]}" stroke-width="1.6"/>')
    svg.append(f'<text x="1244" y="404" text-anchor="middle" font-family="{FONT}" font-size="10" font-weight="700" fill="{C["teal"]}">x″<tspan baseline-shift="sub" font-size="7">t+1</tspan></text>')
    svg.append(f'<rect x="1216" y="430" width="56" height="6" rx="3" fill="#FFFFFF" stroke="{C["teal"]}" stroke-width="0.7"/>')
    svg.append(f'<rect x="1216" y="430" width="42" height="6" rx="3" fill="{C["teal"]}"/>')
    svg.append(f'<text x="1244" y="446" text-anchor="middle" font-family="{FONT}" font-size="7.5" font-weight="600" fill="{C["teal"]}">Margin 75%</text>')

    # Layer 2 Future Branches from x''_t+1
    svg.append(f'<path d="M 1266 394 Q 1294 366 1320 362" fill="none" stroke="{C["teal"]}" stroke-width="1.5" marker-end="url(#arr-teal)"/>')
    svg.append(f'<path d="M 1266 410 Q 1294 434 1320 438" fill="none" stroke="{C["teal"]}" stroke-width="1.3" marker-end="url(#arr-teal)"/>')
    svg.append(task_card(1322, 342, "Task qₜ₊₁", "✓ Served (a*)", C["teal"], "#FFFFFF"))
    svg.append(task_card(1322, 420, "Task q′ₜ₊₁", "✓ Alt. Safe", C["teal"], "#FFFFFF"))

    # Layer 3 Continuation from q_t+1 -> x_t+2 -> q_t+2
    svg.append(f'<line x1="1398" y1="360" x2="1428" y2="360" stroke="{C["teal"]}" stroke-width="1.4" marker-end="url(#arr-teal)"/>')
    svg.append(f'<circle cx="1446" cy="360" r="16" fill="{C["teal_l"]}" stroke="{C["teal"]}" stroke-width="1.2"/>')
    svg.append(f'<text x="1446" y="363" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["teal"]}">x<tspan baseline-shift="sub" font-size="6.5">t+2</tspan></text>')
    svg.append(f'<line x1="1462" y1="354" x2="1488" y2="340" stroke="{C["teal"]}" stroke-width="1.2" marker-end="url(#arr-teal)"/>')
    svg.append(f'<line x1="1462" y1="366" x2="1488" y2="384" stroke="{C["teal"]}" stroke-width="1.1" marker-end="url(#arr-teal)"/>')
    svg.append(task_card(1490, 316, "qₜ₊₂", "✓ Served", C["teal"], C["teal_l"]))
    svg.append(task_card(1490, 368, "qₜ₊₃", "✓ Φ High", C["teal"], "#FFFFFF"))

    # --- BRANCH 3 (BOTTOM - MUTED): Rejection (U=0, Margin=100%) ---
    svg.append(f'<path d="M 1144 420 C 1172 490, 1178 534, 1218 534" fill="none" stroke="{C["line"]}" stroke-width="1.3" marker-end="url(#arr-ink)"/>')
    svg.append(f'<rect x="1152" y="486" width="60" height="30" rx="4" fill="#FFFFFF" stroke="{C["line"]}" stroke-width="0.9"/>')
    svg.append(f'<text x="1182" y="499" text-anchor="middle" font-family="{FONT}" font-size="8.5" font-weight="700" fill="{C["ink2"]}">a<tspan baseline-shift="sub" font-size="6.5">rej</tspan></text>')
    svg.append(f'<text x="1182" y="510" text-anchor="middle" font-family="{FONT}" font-size="7.5" fill="{C["muted"]}">U = 0</text>')

    svg.append(f'<circle cx="1244" cy="534" r="20" fill="#FFFFFF" stroke="{C["line"]}" stroke-width="1.2"/>')
    svg.append(f'<text x="1244" y="537" text-anchor="middle" font-family="{FONT}" font-size="9.5" font-weight="700" fill="{C["ink2"]}">x‴<tspan baseline-shift="sub" font-size="7">t+1</tspan></text>')
    svg.append(f'<line x1="1264" y1="534" x2="1320" y2="534" stroke="{C["line"]}" stroke-width="1.1" marker-end="url(#arr-ink)"/>')
    svg.append(task_card(1322, 516, "Task qₜ", "0 Utility", C["muted"], "#FFFFFF"))
    svg.append(f'<text x="1454" y="537" text-anchor="middle" font-family="{FONT}" font-size="8" fill="{C["muted"]}">Suboptimal vs. a*</text>')

    # --- DELIVER & OUTCOMES (Bottom of Zone 5) ---
    svg.append(f'<line x1="1084" y1="600" x2="1568" y2="600" stroke="{C["opd_bd"]}" stroke-width="1"/>')
    svg.append(f'<path d="M 1244 452 L 1244 654" fill="none" stroke="{C["teal"]}" stroke-width="1.7" marker-end="url(#arr-teal)"/>')
    svg.append(waypoint(1244, 600, "4", "Deliver", C["teal"]))

    outcomes = [
        (1158, "Full Disclosure", C["teal"], C["teal_l"]),
        (1326, "Degraded Disclosure", C["amber"], C["amber_l"]),
        (1494, "Rejection", C["coral"], C["coral_l"]),
    ]
    for ox, olabel, ocol, obg in outcomes:
        svg.append(f'<rect x="{ox-68}" y="658" width="136" height="32" rx="16" fill="{obg}" stroke="{ocol}" stroke-width="1.1"/>')
        svg.append(f'<text x="{ox}" y="677.5" text-anchor="middle" font-family="{FONT}" font-size="9" font-weight="700" fill="{ocol}">{olabel}</text>')

    # Integrated LGC Commit Return Arc (Deliver -> LCC -> KSM)
    svg.append(f'<path d="M 1326 690 C 1326 756, 1140 766, 1084 766 L 1054 766 L 1054 178 L 1036 178" fill="none" stroke="{C["blue"]}" stroke-width="1.4" stroke-dasharray="4,2.5" marker-end="url(#arr-blue)"/>')
    svg.append(waypoint(1180, 756, "3", "Commit", C["blue"]))
    svg.append(f'<text x="1048" y="295" font-family="{FONT}" font-size="8" font-weight="700" fill="{C["blue"]}" transform="rotate(-90 1048 295)">Update KSM &amp; LCC</text>')

    # Action side-channel feedback (Outcomes -> Observable Events o_t)
    svg.append(f'<path d="M 1494 690 C 1494 806, 434 806, 418 768" fill="none" stroke="{C["lav"]}" stroke-width="1.1" stroke-dasharray="3,2.5" marker-end="url(#arr-lav)"/>')
    svg.append(f'<rect x="1150" y="790" width="176" height="16" rx="4" fill="#FFFFFF"/>')
    svg.append(f'<text x="1238" y="801" text-anchor="middle" font-family="{FONT}" font-size="8" font-weight="600" fill="{C["lav"]}">Action π<tspan baseline-shift="sub" font-size="6.5">t</tspan> observable in event o<tspan baseline-shift="sub" font-size="6.5">t</tspan></text>')

    svg.append('</svg>')
    return "\n".join(svg)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    svg_content = build_svg()
    svg_path = os.path.join(OUT_DIR, "cogniguard_overview.svg")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(svg_content)
    ET.parse(svg_path)
    print(f"Wrote {svg_path} ({len(svg_content)} bytes) - XML validated OK")

    html = '''<!DOCTYPE html>
<html>
<head>
<style>
@page { size: 1600px 840px; margin: 0; }
html, body { margin: 0; padding: 0; width: 1600px; height: 840px; background: #fff; overflow: hidden; }
img { display: block; width: 1600px; height: 840px; }
</style>
</head>
<body><img src="cogniguard_overview.svg"/></body>
</html>'''
    with open(os.path.join(OUT_DIR, "render_wrapper.html"), "w") as f:
        f.write(html)


if __name__ == "__main__":
    main()
