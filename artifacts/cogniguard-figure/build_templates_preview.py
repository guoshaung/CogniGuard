#!/usr/bin/env python3
"""
Build a Multi-Archetype CS & Multi-Agent Paper Architecture Preview
(architecture_templates_preview.svg / .png / .pdf)
Showcasing 4 distinct publication-grade figure templates using:
- MIT-licensed Lucide vector icons (visual_assets/lucide_mit/)
- User's original pixel agents (cropped cleanly or from /Users/MBP/Pictures/svg/svg2/)
- Morandi Tech Palette + IBM Plex Sans/Mono + STIX Math
- Hand-drawn / parametric arrows
"""

import base64
import os
import xml.etree.ElementTree as ET

BASE_DIR = "/Users/MBP/.gemini/antigravity/scratch/cogniguard-figure"
LUCIDE_DIR = os.path.join(BASE_DIR, "visual_assets", "lucide_mit")
SVG2_DIR = "/Users/MBP/Pictures/svg/svg2"

FONT_SANS = "'IBM Plex Sans', 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'IBM Plex Mono', 'SF Mono', Menlo, monospace"
FONT_MATH = "'STIX Two Text', 'Times New Roman', serif"

C = {
    "bg": "#FFFFFF",
    "ink": "#1E293B",
    "ink2": "#475569",
    "muted": "#64748B",
    "line": "#94A3B8",
    "blue": "#557FA9",
    "blue_l": "#EBF1F6",
    "teal": "#52998C",
    "teal_l": "#EAF4F2",
    "amber": "#D5AC65",
    "amber_l": "#FBF5EA",
    "coral": "#C66F68",
    "coral_l": "#F9ECEB",
    "lav": "#9786B5",
    "lav_l": "#F3F0F8",
    "slate_l": "#F8FAFC",
    "bd": "#CBD5E1",
}


def lucide(name: str, x: float, y: float, size: float, color: str) -> str:
    """Embed an MIT-licensed Lucide SVG icon cleanly recolored."""
    p = os.path.join(LUCIDE_DIR, f"{name}.svg")
    if not os.path.exists(p):
        return ""
    root = ET.parse(p).getroot()
    vb = root.attrib.get("viewBox", "0 0 24 24")
    inner = []
    for child in root:
        tag = child.tag.split("}")[-1]
        attrs = dict(child.attrib)
        attrs["stroke"] = color
        attrs.setdefault("fill", "none")
        attrs["stroke-width"] = "1.9"
        attr_str = " ".join(f'{k}="{v}"' for k, v in attrs.items())
        inner.append(f"<{tag} {attr_str}/>")
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="{vb}">' + "".join(inner) + "</svg>"


def png_b64(filename: str) -> str:
    with open(os.path.join(SVG2_DIR, filename), "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")


def build_preview():
    W, H = 1600, 1080
    ag1 = png_b64("cell_r1_c6.png")
    ag2 = png_b64("cell_r2_c2.png")
    ag3 = png_b64("cell_r3_c4.png")

    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        f"""<defs>
  <marker id="a-ink" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['ink2']}"/></marker>
  <marker id="a-blue" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['blue']}"/></marker>
  <marker id="a-teal" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['teal']}"/></marker>
  <marker id="a-coral" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['coral']}"/></marker>
  <marker id="a-lav" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{C['lav']}"/></marker>
</defs>""",
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="{C["bg"]}"/>',
    ]

    # Header
    s.append(f'<text x="24" y="34" font-family="{FONT_SANS}" font-size="18" font-weight="700" fill="{C["ink"]}">CS / Multi-Agent Paper Figure Archetypes — Style &amp; Template Preview</text>')
    s.append(f'<text x="24" y="54" font-family="{FONT_SANS}" font-size="11" fill="{C["muted"]}">Four distinct templates (Layered System · Multi-Turn Protocol · Algorithmic Zoom-In · Hybrid Narrative) using MIT Lucide icons + Pixel Agents + Morandi Palette</text>')
    s.append(f'<line x1="24" y1="66" x2="1576" y2="66" stroke="{C["bd"]}" stroke-width="1"/>')

    # =========================================================================
    # TEMPLATE 1 (TOP-LEFT): LAYERED SYSTEM ARCHITECTURE (AutoGen / LangGraph / IEEE style)
    # =========================================================================
    s.append(f'<rect x="24" y="82" width="764" height="476" rx="8" fill="{C["slate_l"]}" stroke="{C["bd"]}" stroke-width="1"/>')
    s.append(f'<text x="40" y="106" font-family="{FONT_SANS}" font-size="13" font-weight="700" fill="{C["blue"]}">Template A: Layered System Architecture (Best for Method Overview)</text>')
    s.append(f'<text x="40" y="122" font-family="{FONT_SANS}" font-size="9.5" fill="{C["muted"]}">Clear horizontal/vertical functional tiers, orthogonal routing, Lucide system icons + compact state bus</text>')

    # Tier 1: Multi-Agent Environment Band
    s.append(f'<rect x="40" y="136" width="732" height="82" rx="6" fill="#FFFFFF" stroke="{C["bd"]}" stroke-width="1"/>')
    s.append(f'<text x="54" y="154" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{C["muted"]}">LAYER 1 · MULTI-AGENT INTERACTION</text>')
    for idx, (ag, lbl, col) in enumerate([(ag1, "Agent a₁", C["blue"]), (ag2, "Agent a₂", C["amber"]), (ag3, "Agent a₃", C["teal"])]):
        ax = 70 + idx * 136
        s.append(f'<image href="{ag}" x="{ax}" y="162" width="40" height="40" image-rendering="pixelated"/>')
        s.append(f'<text x="{ax+48}" y="182" font-family="{FONT_SANS}" font-size="10" font-weight="700" fill="{col}">{lbl}</text>')
        s.append(f'<text x="{ax+48}" y="196" font-family="{FONT_SANS}" font-size="8.5" fill="{C["muted"]}">K(a{idx+1})</text>')
    s.append(lucide("network", 488, 166, 28, C["blue"]))
    s.append(f'<text x="524" y="180" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{C["ink"]}">Shared Task &amp; Retrieval Bus</text>')
    s.append(f'<text x="524" y="195" font-family="{FONT_SANS}" font-size="8.5" fill="{C["coral"]}">Collusion risk across {C["ink"] and "agents"}</text>')

    # Tier 2: Observation & Abstraction
    s.append(f'<line x1="250" y1="218" x2="250" y2="236" stroke="{C["blue"]}" stroke-width="1.5" marker-end="url(#a-blue)"/>')
    s.append(f'<rect x="40" y="238" width="732" height="66" rx="6" fill="{C["blue_l"]}" stroke="{C["blue"]}" stroke-width="0.9"/>')
    s.append(f'<text x="54" y="256" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{C["blue"]}">LAYER 2 · OBSERVATION &amp; LOSSY PROJECTION</text>')
    s.append(lucide("file-text", 56, 264, 24, C["blue"]))
    s.append(f'<text x="88" y="280" font-family="{FONT_SANS}" font-size="10" font-weight="700" fill="{C["ink"]}">Candidate y → Structured Units U(y)  +  Event oₜ ∈ O</text>')
    s.append(lucide("alert-triangle", 494, 266, 20, C["amber"]))
    s.append(f'<text x="520" y="280" font-family="{FONT_SANS}" font-size="9" font-weight="600" fill="{C["amber"]}">NL→Unit loss (Δ) · NL channel unverified</text>')

    # Tier 3: Dual Safety Gateways + KSM Store
    s.append(f'<line x1="200" y1="304" x2="200" y2="324" stroke="{C["teal"]}" stroke-width="1.5" marker-end="url(#a-teal)"/>')
    s.append(f'<line x1="450" y1="304" x2="450" y2="324" stroke="{C["lav"]}" stroke-width="1.5" stroke-dasharray="4,2.5" marker-end="url(#a-lav)"/>')

    s.append(f'<rect x="40" y="326" width="234" height="114" rx="6" fill="{C["teal_l"]}" stroke="{C["teal"]}" stroke-width="1"/>')
    s.append(lucide("shield-check", 52, 336, 22, C["teal"]))
    s.append(f'<text x="80" y="352" font-family="{FONT_SANS}" font-size="10.5" font-weight="700" fill="{C["teal"]}">CAIC Coverage Guard</text>')
    s.append(f'<text x="54" y="376" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">Checks ≤ k-coalition assembly</text>')
    s.append(f'<text x="54" y="394" font-family="{FONT_MATH}" font-size="10.5" font-style="italic" fill="{C["teal"]}">W ⊈ ∪ K′(i)  ∀ |C| ≤ k</text>')
    s.append(f'<text x="54" y="422" font-family="{FONT_SANS}" font-size="8.5" font-weight="600" fill="{C["teal"]}">✓ Combinatorial Witness Filter</text>')

    s.append(f'<rect x="288" y="326" width="234" height="114" rx="6" fill="{C["lav_l"]}" stroke="{C["lav"]}" stroke-width="1"/>')
    s.append(lucide("eye", 300, 336, 22, C["lav"]))
    s.append(f'<text x="328" y="352" font-family="{FONT_SANS}" font-size="10.5" font-weight="700" fill="{C["lav"]}">Probabilistic Control</text>')
    s.append(f'<text x="302" y="376" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">Action-aware channel P(oₜ | S, πₜ)</text>')
    s.append(f'<text x="302" y="394" font-family="{FONT_MATH}" font-size="10.5" font-style="italic" fill="{C["lav"]}">bₜ₊₁(S | oₜ) ≤ 1 − δ</text>')
    s.append(f'<text x="302" y="422" font-family="{FONT_SANS}" font-size="8.5" font-weight="600" fill="{C["teal"]}">✓ Finite-Event Joint Verified</text>')

    s.append(f'<rect x="536" y="326" width="236" height="114" rx="6" fill="#FFFFFF" stroke="{C["blue"]}" stroke-width="1"/>')
    s.append(lucide("database", 548, 336, 22, C["blue"]))
    s.append(f'<text x="576" y="352" font-family="{FONT_SANS}" font-size="10.5" font-weight="700" fill="{C["blue"]}">KSM + LCC Ledger</text>')
    s.append(f'<text x="550" y="376" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">Holdings, provenance &amp; beliefs</text>')
    s.append(f'<text x="550" y="394" font-family="{FONT_MONO}" font-size="9" fill="{C["blue"]}">xₜ = (Kₜ, bₜ, P) · v₃</text>')
    s.append(f'<text x="550" y="422" font-family="{FONT_SANS}" font-size="8.5" font-weight="600" fill="{C["amber"]}">LCC: Taint Isolation &amp; Repair</text>')

    # Tier 4: OPD Decision & Delivery
    s.append(f'<line x1="200" y1="440" x2="200" y2="462" stroke="{C["teal"]}" stroke-width="1.5" marker-end="url(#a-teal)"/>')
    s.append(f'<line x1="400" y1="440" x2="400" y2="462" stroke="{C["lav"]}" stroke-width="1.5" marker-end="url(#a-lav)"/>')
    s.append(f'<rect x="40" y="464" width="732" height="76" rx="6" fill="#FFFFFF" stroke="{C["teal"]}" stroke-width="1.2"/>')
    s.append(lucide("git-branch", 54, 478, 24, C["teal"]))
    s.append(f'<text x="86" y="492" font-family="{FONT_SANS}" font-size="10.5" font-weight="700" fill="{C["teal"]}">LAYER 4 · OPD LOOKAHEAD &amp; DISCLOSURE</text>')
    s.append(f'<text x="86" y="512" font-family="{FONT_MATH}" font-size="11" font-style="italic" fill="{C["ink"]}">a* = argmax [ U(a) + λ·Φ(xₜ₊₁) ]</text>')
    s.append(f'<rect x="410" y="480" width="106" height="28" rx="14" fill="{C["teal_l"]}" stroke="{C["teal"]}" stroke-width="1"/>')
    s.append(f'<text x="463" y="498" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{C["teal"]}">Full</text>')
    s.append(f'<rect x="528" y="480" width="114" height="28" rx="14" fill="{C["amber_l"]}" stroke="{C["amber"]}" stroke-width="1"/>')
    s.append(f'<text x="585" y="498" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{C["amber"]}">Degraded a*</text>')
    s.append(f'<rect x="654" y="480" width="104" height="28" rx="14" fill="{C["coral_l"]}" stroke="{C["coral"]}" stroke-width="1"/>')
    s.append(f'<text x="706" y="498" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{C["coral"]}">Rejection</text>')

    # =========================================================================
    # TEMPLATE 2 (TOP-RIGHT): MULTI-TURN PROTOCOL & SEQUENCE (ACL / Security style)
    # =========================================================================
    s.append(f'<rect x="812" y="82" width="764" height="476" rx="8" fill="#FFFFFF" stroke="{C["bd"]}" stroke-width="1"/>')
    s.append(f'<text x="828" y="106" font-family="{FONT_SANS}" font-size="13" font-weight="700" fill="{C["teal"]}">Template B: Multi-Turn Protocol &amp; Lifecycle Sequence (Best for LGC)</text>')
    s.append(f'<text x="828" y="122" font-family="{FONT_SANS}" font-size="9.5" fill="{C["muted"]}">Swimlane timeline across turns t → t+1 showing Propose · Evaluate · Commit · Deliver &amp; side-channel</text>')

    lanes = [
        (890, "Agents (a₁..a₃)", C["amber"]),
        (1060, "Observation", C["blue"]),
        (1230, "CAIC + Prob.", C["teal"]),
        (1400, "OPD + KSM", C["lav"]),
    ]
    for lx, ltitle, lcol in lanes:
        s.append(f'<rect x="{lx-64}" y="138" width="128" height="30" rx="5" fill="{C["slate_l"]}" stroke="{lcol}" stroke-width="1.1"/>')
        s.append(f'<text x="{lx}" y="157" text-anchor="middle" font-family="{FONT_SANS}" font-size="10" font-weight="700" fill="{lcol}">{ltitle}</text>')
        s.append(f'<line x1="{lx}" y1="168" x2="{lx}" y2="532" stroke="{C["bd"]}" stroke-width="1.2" stroke-dasharray="4,3"/>')

    # Sequence messages
    seq = [
        (206, 890, 1060, "1. Propose y_cand", C["blue"], "a-blue", False),
        (248, 1060, 1230, "U(y), oₜ (Δ_loss)", C["blue"], "a-blue", False),
        (292, 1230, 1400, "2. Safe set A_safe", C["teal"], "a-teal", False),
        (338, 1400, 1400, "OPD: select a*", C["teal"], "a-teal", False),
        (382, 1400, 890, "4. Deliver πₜ (Degraded)", C["amber"], "a-ink", False),
        (426, 890, 1230, "Action πₜ leaks into oₜ", C["lav"], "a-lav", True),
        (472, 1400, 1060, "3. Commit KSM + LCC", C["blue"], "a-blue", True),
    ]
    for sy, x1, x2, lbl, col, mk, dsh in seq:
        dash = 'stroke-dasharray="4,2.5"' if dsh else ""
        if x1 == x2:
            s.append(f'<rect x="{x1-54}" y="{sy-12}" width="108" height="24" rx="4" fill="{C["teal_l"]}" stroke="{col}" stroke-width="1"/>')
            s.append(f'<text x="{x1}" y="{sy+4}" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" font-weight="700" fill="{col}">{lbl}</text>')
        else:
            s.append(f'<line x1="{x1}" y1="{sy}" x2="{x2}" y2="{sy}" stroke="{col}" stroke-width="1.5" {dash} marker-end="url(#{mk})"/>')
            s.append(f'<rect x="{(x1+x2)/2 - 64}" y="{sy-16}" width="128" height="14" fill="#FFFFFF"/>')
            s.append(f'<text x="{(x1+x2)/2}" y="{sy-5}" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" font-weight="600" fill="{col}">{lbl}</text>')

    s.append(f'<rect x="836" y="498" width="716" height="30" rx="5" fill="{C["teal_l"]}" stroke="{C["teal"]}" stroke-width="0.9"/>')
    s.append(f'<text x="1194" y="517" text-anchor="middle" font-family="{FONT_SANS}" font-size="9.5" font-weight="600" fill="{C["teal"]}">Turn t+1: Margin preserved → Future task qₜ₊₁ remains serviceable under updated KSM state xₜ₊₁</text>')

    # =========================================================================
    # TEMPLATE 3 (BOTTOM-LEFT): ALGORITHMIC & MATHEMATICAL ZOOM-IN (NeurIPS / ICML style)
    # =========================================================================
    s.append(f'<rect x="24" y="578" width="764" height="478" rx="8" fill="#FFFFFF" stroke="{C["bd"]}" stroke-width="1"/>')
    s.append(f'<text x="40" y="602" font-family="{FONT_SANS}" font-size="13" font-weight="700" fill="{C["lav"]}">Template C: Algorithmic Mechanism Zoom-In (Best for CAIC / Prob. / OPD Details)</text>')
    s.append(f'<text x="40" y="618" font-family="{FONT_SANS}" font-size="9.5" fill="{C["muted"]}">Three synchronized mathematical panels: Coalition Graph · Bayesian Channel Curve · Multi-Step Game Tree</text>')

    # Panel C1: Coalition Graph
    s.append(f'<rect x="40" y="634" width="228" height="404" rx="6" fill="{C["teal_l"]}" fill-opacity="0.45" stroke="{C["teal"]}" stroke-width="1"/>')
    s.append(f'<text x="154" y="656" text-anchor="middle" font-family="{FONT_SANS}" font-size="11" font-weight="700" fill="{C["teal"]}">(i) CAIC Hypergraph</text>')
    # Triangle of agents sharing fragments
    pts = [(100, 720, "a₁: u₁"), (208, 720, "a₂: u₂"), (154, 810, "a₃: u₄")]
    s.append(f'<polygon points="100,720 208,720 154,810" fill="{C["coral_l"]}" fill-opacity="0.5" stroke="{C["coral"]}" stroke-width="1.3" stroke-dasharray="4,2"/>')
    for px, py, pl in pts:
        s.append(f'<circle cx="{px}" cy="{py}" r="22" fill="#FFFFFF" stroke="{C["blue"]}" stroke-width="1.3"/>')
        s.append(f'<text x="{px}" y="{py+4}" text-anchor="middle" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{C["ink"]}">{pl}</text>')
    s.append(f'<text x="154" y="860" text-anchor="middle" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{C["coral"]}">Edge &#123;a₁, a₂&#125; covers W</text>')
    s.append(f'<text x="154" y="882" text-anchor="middle" font-family="{FONT_MATH}" font-size="11" font-style="italic" fill="{C["ink"]}">|C| ≤ k = 2</text>')
    s.append(lucide("lock", 138, 916, 32, C["teal"]))
    s.append(f'<text x="154" y="968" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">Degrading u₂→u′₂ breaks cover</text>')

    # Panel C2: Bayesian Curve
    s.append(f'<rect x="284" y="634" width="236" height="404" rx="6" fill="{C["lav_l"]}" fill-opacity="0.45" stroke="{C["lav"]}" stroke-width="1"/>')
    s.append(f'<text x="402" y="656" text-anchor="middle" font-family="{FONT_SANS}" font-size="11" font-weight="700" fill="{C["lav"]}">(ii) Posterior Trajectory</text>')
    # Coordinate axes
    s.append(f'<line x1="316" y1="840" x2="496" y2="840" stroke="{C["ink"]}" stroke-width="1.2"/>')
    s.append(f'<line x1="316" y1="690" x2="316" y2="840" stroke="{C["ink"]}" stroke-width="1.2"/>')
    s.append(f'<line x1="316" y1="730" x2="496" y2="730" stroke="{C["coral"]}" stroke-width="1.1" stroke-dasharray="4,2.5"/>')
    s.append(f'<text x="492" y="722" text-anchor="end" font-family="{FONT_SANS}" font-size="8.5" font-weight="700" fill="{C["coral"]}">Threshold 1−δ</text>')
    s.append(f'<path d="M 326 818 Q 380 796 420 754 T 484 704" fill="none" stroke="{C["coral"]}" stroke-width="1.8"/>')
    s.append(f'<path d="M 326 818 Q 380 806 420 784 T 484 762" fill="none" stroke="{C["teal"]}" stroke-width="1.8"/>')
    s.append(f'<text x="484" y="696" text-anchor="end" font-family="{FONT_SANS}" font-size="8" font-weight="700" fill="{C["coral"]}">Myopic</text>')
    s.append(f'<text x="484" y="754" text-anchor="end" font-family="{FONT_SANS}" font-size="8" font-weight="700" fill="{C["teal"]}">Guarded</text>')
    s.append(f'<text x="406" y="860" text-anchor="middle" font-family="{FONT_SANS}" font-size="9" fill="{C["ink2"]}">Turns t → t+1 → t+2</text>')
    s.append(f'<text x="402" y="920" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.5" font-weight="700" fill="{C["teal"]}">✓ Finite-Event Joint Verified</text>')
    s.append(f'<text x="402" y="940" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.5" fill="{C["lav"]}">◌ NL Channel: Unverified</text>')

    # Panel C3: OPD Lookahead Tree
    s.append(f'<rect x="536" y="634" width="236" height="404" rx="6" fill="{C["amber_l"]}" fill-opacity="0.45" stroke="{C["amber"]}" stroke-width="1"/>')
    s.append(f'<text x="654" y="656" text-anchor="middle" font-family="{FONT_SANS}" font-size="11" font-weight="700" fill="{C["ink"]}">(iii) OPD Lookahead Tree</text>')
    s.append(f'<circle cx="654" cy="702" r="18" fill="#FFFFFF" stroke="{C["blue"]}" stroke-width="1.4"/>')
    s.append(f'<text x="654" y="706" text-anchor="middle" font-family="{FONT_SANS}" font-size="10" font-weight="700" fill="{C["blue"]}">xₜ</text>')
    s.append(f'<line x1="642" y1="718" x2="594" y2="778" stroke="{C["coral"]}" stroke-width="1.5" marker-end="url(#a-coral)"/>')
    s.append(f'<line x1="666" y1="718" x2="714" y2="778" stroke="{C["teal"]}" stroke-width="1.8" marker-end="url(#a-teal)"/>')
    s.append(f'<circle cx="586" cy="798" r="18" fill="{C["coral_l"]}" stroke="{C["coral"]}" stroke-width="1.2"/>')
    s.append(f'<text x="586" y="802" text-anchor="middle" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{C["coral"]}">x′ₜ₊₁</text>')
    s.append(f'<circle cx="722" cy="798" r="18" fill="{C["teal_l"]}" stroke="{C["teal"]}" stroke-width="1.4"/>')
    s.append(f'<text x="722" y="802" text-anchor="middle" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{C["teal"]}">x″ₜ₊₁</text>')
    s.append(f'<text x="586" y="840" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.5" font-weight="700" fill="{C["coral"]}">✗ qₜ₊₁ Blocked</text>')
    s.append(f'<text x="722" y="840" text-anchor="middle" font-family="{FONT_SANS}" font-size="8.5" font-weight="700" fill="{C["teal"]}">✓ qₜ₊₁, qₜ₊₂</text>')
    s.append(f'<text x="654" y="910" text-anchor="middle" font-family="{FONT_MATH}" font-size="10.5" font-style="italic" fill="{C["teal"]}">U(a*) + λ·Φ(x″) &gt; U(a)</text>')

    # =========================================================================
    # TEMPLATE 4 (BOTTOM-RIGHT): HYBRID NARRATIVE + TECHNICAL ZOOM (AI-Feynman / AgentLab style)
    # =========================================================================
    s.append(f'<rect x="812" y="578" width="764" height="478" rx="8" fill="{C["amber_l"]}" fill-opacity="0.35" stroke="{C["amber"]}" stroke-width="1"/>')
    s.append(f'<text x="828" y="602" font-family="{FONT_SANS}" font-size="13" font-weight="700" fill="{C["amber"]}">Template D: Hybrid Narrative + Technical Callout (Best for Problem / Teaser)</text>')
    s.append(f'<text x="828" y="618" font-family="{FONT_SANS}" font-size="9.5" fill="{C["muted"]}">Combines pixel-agent scenario storytelling at top with clean technical mechanism callouts below</text>')

    # Scenario strip
    s.append(f'<rect x="828" y="634" width="732" height="170" rx="6" fill="#FFFFFF" stroke="{C["bd"]}" stroke-width="1"/>')
    s.append(f'<text x="842" y="654" font-family="{FONT_SANS}" font-size="10" font-weight="700" fill="{C["ink"]}">Scenario: Multi-Agent Workspace / Collaborative Querying</text>')
    s.append(f'<image href="{ag1}" x="870" y="680" width="48" height="48" image-rendering="pixelated"/>')
    s.append(f'<image href="{ag2}" x="1030" y="680" width="48" height="48" image-rendering="pixelated"/>')
    s.append(f'<image href="{ag3}" x="1190" y="680" width="48" height="48" image-rendering="pixelated"/>')
    s.append(lucide("shield-alert", 1370, 682, 44, C["coral"]))
    s.append(f'<text x="1392" y="746" text-anchor="middle" font-family="{FONT_SANS}" font-size="9.5" font-weight="700" fill="{C["coral"]}">Collusion Risk</text>')
    s.append(f'<line x1="926" y1="704" x2="1022" y2="704" stroke="{C["blue"]}" stroke-width="1.3" marker-end="url(#a-blue)"/>')
    s.append(f'<line x1="1086" y1="704" x2="1182" y2="704" stroke="{C["blue"]}" stroke-width="1.3" marker-end="url(#a-blue)"/>')
    s.append(f'<line x1="1246" y1="704" x2="1360" y2="704" stroke="{C["coral"]}" stroke-width="1.3" stroke-dasharray="4,2.5" marker-end="url(#a-coral)"/>')
    s.append(f'<text x="1194" y="782" text-anchor="middle" font-family="{FONT_SANS}" font-size="9.5" fill="{C["ink2"]}">Individual agent replies appear benign, yet combine into protected witness W</text>')

    # Two zoom-in callout trapezoids
    s.append(f'<polygon points="940,804 1140,804 1170,836 828,836" fill="{C["blue_l"]}" fill-opacity="0.6"/>')
    s.append(f'<polygon points="1220,804 1440,804 1560,836 1200,836" fill="{C["teal_l"]}" fill-opacity="0.6"/>')

    s.append(f'<rect x="828" y="836" width="342" height="200" rx="6" fill="#FFFFFF" stroke="{C["blue"]}" stroke-width="1"/>')
    s.append(lucide("layers", 842, 848, 20, C["blue"]))
    s.append(f'<text x="870" y="863" font-family="{FONT_SANS}" font-size="10.5" font-weight="700" fill="{C["blue"]}">Callout 1: KSM State &amp; Observation</text>')
    s.append(f'<text x="844" y="892" font-family="{FONT_SANS}" font-size="9.5" fill="{C["ink2"]}">• Tracks per-agent knowledge holdings</text>')
    s.append(f'<text x="844" y="914" font-family="{FONT_SANS}" font-size="9.5" fill="{C["ink2"]}">• Models NL→Unit projection loss (Δ)</text>')
    s.append(f'<text x="844" y="936" font-family="{FONT_SANS}" font-size="9.5" fill="{C["ink2"]}">• Tracks adversary belief bₜ(S) over turns</text>')

    s.append(f'<rect x="1200" y="836" width="360" height="200" rx="6" fill="#FFFFFF" stroke="{C["teal"]}" stroke-width="1"/>')
    s.append(lucide("check-circle-2", 1214, 848, 20, C["teal"]))
    s.append(f'<text x="1242" y="863" font-family="{FONT_SANS}" font-size="10.5" font-weight="700" fill="{C["teal"]}">Callout 2: Joint Guard + OPD</text>')
    s.append(f'<text x="1216" y="892" font-family="{FONT_SANS}" font-size="9.5" fill="{C["ink2"]}">• Enforces ≤ k coalition witness safety</text>')
    s.append(f'<text x="1216" y="914" font-family="{FONT_SANS}" font-size="9.5" fill="{C["ink2"]}">• Preserves future legitimate task margin</text>')
    s.append(f'<text x="1216" y="936" font-family="{FONT_SANS}" font-size="9.5" fill="{C["ink2"]}">• Outputs Full / Degraded / Rejection</text>')

    s.append('</svg>')
    svg_str = "\n".join(s)
    ET.fromstring(svg_str)
    out_svg = os.path.join(BASE_DIR, "architecture_templates_preview.svg")
    with open(out_svg, "w", encoding="utf-8") as f:
        f.write(svg_str)
    print(f"Wrote {out_svg} ({len(svg_str)} bytes) - XML validated OK")

    html = '''<!DOCTYPE html>
<html>
<head>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;600;700&display=swap" rel="stylesheet">
<style>
@page { size: 1600px 1080px; margin: 0; }
html, body { margin: 0; padding: 0; width: 1600px; height: 1080px; background: #fff; overflow: hidden; }
img { display: block; width: 1600px; height: 1080px; }
</style>
</head>
<body><img src="architecture_templates_preview.svg"/></body>
</html>'''
    with open(os.path.join(BASE_DIR, "templates_wrapper.html"), "w") as f:
        f.write(html)


if __name__ == "__main__":
    build_preview()
