#!/usr/bin/env python3
"""Build the self-contained CogniGuard SVG preview from a hand-laid composition."""

from base64 import b64encode
from html import escape
from pathlib import Path
from xml.etree import ElementTree

from handdrawn_arrows import ink_arrow

ROOT = Path(__file__).resolve().parent
SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
FONT_FILE = ROOT / "visual_assets/fonts/Nunito.ttf"
FONT_LICENSE = FONT_FILE.with_name("Nunito-OFL.txt")
BUBBLE_LICENSE = ROOT / "visual_assets/message_bubbles/Pixelarticons-MIT.txt"
ROUNDED_FONT = "Nunito"
TRIAL_FONT = "Fredoka"
LETTERFORM_FONTS = (
    ("Fredoka", "Fredoka", "Soft · applied above"),
    ("DynaPuff", "DynaPuff", "Bouncy · comparison"),
)
SPRITES = Path.home() / "Pictures/svg/svg2"
AGENTS = ("cell_r1_c6.png", "cell_r2_c2.png", "cell_r3_c4.png")

ART = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
  width="1440" height="1278" viewBox="0 0 1440 1278" role="img" aria-labelledby="title desc">
<title id="title">CogniGuard · Visual Style Sheet</title>
<metadata id="asset-licenses">@LICENSES@</metadata>
<desc id="desc">User-supplied pixel agents, a versioned knowledge folio, operational arrow samples, and applications to witness assembly, finite-event observations and future tasks.</desc>
<defs>
<style>
@font-face {
  font-family: Nunito;
  src: url(data:font/ttf;base64,@NUNITO@) format('truetype');
  font-weight: 200 1000;
  font-display: swap;
}
@GLYPH_FONT_FACES@
text {font-family:'IBM Plex Sans','Avenir Next',Arial,sans-serif;fill:#263647}
.mono {font-family:'IBM Plex Mono',Menlo,monospace;font-size:12px;letter-spacing:.18px}
.math {font-family:'STIX Two Text',Georgia,serif;font-size:18px;font-style:italic}
.display {font-family:'STIX Two Text',Georgia,serif;font-size:59px;letter-spacing:-2.8px}
.label {font-size:14.2px;font-weight:680}
.section {font-size:19px;font-weight:650;letter-spacing:-.2px}
.note,.micro,.label,.bubble-copy {font-family:Nunito,'Arial Rounded MT Bold','Avenir Next',sans-serif}
.note {font-size:13.6px;font-weight:520;fill:#506274}
.micro {font-size:11.5px;font-weight:600;letter-spacing:.15px;fill:#506274}
.bubble-copy {font-size:13.3px;letter-spacing:-.12px}
.rule {fill:none;stroke:#dce1e3;stroke-width:1}
</style>
<g id="fragment-blue"><path d="M0 0H39V10C49 10 49 24 39 24V34H0Z" fill="#dbe8f2" stroke="#557fa9" stroke-width="1.5"/>@U1@</g>
<g id="fragment-amber"><path d="M0 0H39V34H0V24C10 24 10 10 0 10Z" fill="#f5e9cd" stroke="#a87934" stroke-width="1.5"/>@U2@</g>
<g id="fragment-teal"><path d="M8 0H39V34H8L0 17Z" fill="#e2efec" stroke="#52998c" stroke-width="1.5"/>@U2_ALT@</g>
<g id="witness"><path d="m22 0 22 21-22 21L0 21Z" fill="#f6e7e5" stroke="#ac5655" stroke-width="1.5"/>@WITNESS_LETTER@</g>
<g id="doc"><path d="M0 0H23L32 9V43H0Z" fill="#fff" stroke="#738eaa" stroke-width="1.35"/><path d="M23 0v9h9M7 15h17M7 21h13M7 33h17" fill="none" stroke="#738eaa" stroke-width="1.2"/><path d="M7 27h14" stroke="#d5ac65" stroke-width="3"/></g>
<image id="agent-sprite-1" width="73" height="86" xlink:href="@AGENT1@"/>
<image id="agent-sprite-2" width="73" height="86" xlink:href="@AGENT2@"/>
<image id="agent-sprite-3" width="73" height="86" xlink:href="@AGENT3@"/>
<g id="ksm-witness-folio">
  <path d="M7 2H26L34 9V30H7Z" fill="#e8c6c2" stroke="#af7773" stroke-width="1.15" stroke-linejoin="round"/>
  <path d="M2 6H21L29 13V33H2Q0 33 0 31V8Q0 6 2 6Z" fill="#fff7f5" stroke="#a96462" stroke-width="1.3" stroke-linejoin="round"/>
  <path d="M21 6V12Q21 13 22 13H29" fill="#f1ddda" stroke="#a96462" stroke-width="1.05" stroke-linejoin="round"/>
  <path d="M4 10V25" stroke="#d99790" stroke-width="1.45" stroke-linecap="round"/>
  @FOLIO_LETTER@
  <path d="M22 25q0-3.2 3-3.2t3 3.2" fill="none" stroke="#923f40" stroke-width="1.1" stroke-linecap="round"/>
  <rect x="20" y="25" width="10" height="7" rx="1.6" fill="#b96864" stroke="#fff7f5" stroke-width=".8"/>
  <path d="M25 27.2v2.3" stroke="#fff7f5" stroke-width="1" stroke-linecap="round"/>
</g>
</defs>

<rect width="1440" height="1278" fill="#fff"/>
<path d="M56 37H1384" stroke="#344054" stroke-width="2"/>
<g id="header">
  <text x="56" y="67" class="mono" style="letter-spacing:2px;fill:#566676">VISUAL STYLE SHEET</text>
  <text x="53" y="126" class="display" font-family="Georgia">CogniGuard</text>
  <g id="palette" transform="translate(794 61)">
    <path d="M0 0h82v22H0z" fill="#557FA9"/><path d="M100 0h82v22h-82z" fill="#52998C"/>
    <path d="M200 0h82v22h-82z" fill="#D5AC65"/><path d="M300 0h82v22h-82z" fill="#C66F68"/>
    <path d="M400 0h82v22h-82z" fill="#9786B5"/><path d="M500 0h82v22h-82z" fill="#344054"/>
    <g class="mono"><text y="41">#557FA9</text><text x="100" y="41">#52998C</text><text x="200" y="41">#D5AC65</text><text x="300" y="41">#C66F68</text><text x="400" y="41">#9786B5</text><text x="500" y="41">#344054</text></g>
    <g class="micro"><text y="60">Knowledge</text><text x="100" y="60">Preserved</text><text x="200" y="60">Degraded</text><text x="300" y="60">Disclosure risk</text><text x="400" y="60">Probability</text><text x="500" y="60">Structure</text></g>
  </g>
</g>
<path d="M56 151H1384M948 170V770" class="rule"/>

<g id="agents-in-context">
  <text x="56" y="184" class="section">Multi-agent message exchange</text>
  @AGENT_ARROWS@
  <g id="source-retrieval">
    <use xlink:href="#doc" transform="translate(71 272) rotate(-10 16 20)"/>
    <use xlink:href="#doc" transform="translate(85 269) rotate(5 16 20)"/>
    <text x="94" y="335" class="micro" text-anchor="middle">Source records</text>
  </g>
  <use xlink:href="#agent-sprite-1" transform="translate(154 264)"/>
  <use xlink:href="#agent-sprite-2" transform="translate(415 222)"/>
  <use xlink:href="#agent-sprite-3" transform="translate(652 270)"/>
  @AGENT_NAMEPLATES@
  <g id="agent-conversation">
    <g id="request-bubble" transform="translate(192 211)">@BUBBLE_LEFT@</g>
    <g id="verification-bubble" transform="translate(452 179)">@BUBBLE_RIGHT@</g>
    <g id="disclosure-bubble" transform="translate(682 223)">@BUBBLE_WARNING@</g>
  </g>
  <g class="micro">
    <text x="306" y="282" text-anchor="middle">Excerpt request</text>
    <text x="318" y="332" text-anchor="middle">Source citation</text>
    <text x="563" y="270" text-anchor="middle">Verified excerpt</text>
    <text x="587" y="336" text-anchor="middle">Redaction request</text>
    <text x="306" y="384" text-anchor="middle">Draft</text>
    <text x="529" y="361">Check</text>
    <text x="587" y="364">Redaction</text>
  </g>
  <use xlink:href="#fragment-amber" transform="translate(748 187) scale(.64)"/>
  <use xlink:href="#fragment-blue" transform="translate(783 329) scale(.64)"/>
  <use xlink:href="#witness" transform="translate(866 319) scale(.78)"/>
  <text x="883" y="373" class="micro" text-anchor="middle" style="fill:#923f40">Coalition witness</text>
  <g id="candidate-exchange">
    <path d="M380 381h126l16 13v29H380q-5 0-5-5v-32q0-5 5-5Z"
          fill="#f8f3e8" stroke="#b9a17a" stroke-width="1.3"/>
    <path d="M506 381v13h16M384 390v24" fill="none" stroke="#b9a17a" stroke-width="1.2"/>
    <text x="395" y="400" class="label">Candidate output</text>
    <text x="395" y="415" class="micro">Evaluate against KSM</text>
  </g>
  <text x="465" y="447" class="micro" style="fill:#427e73">Read state</text>
</g>

<g id="knowledge-folio" transform="translate(0 88)">
  <g id="rounded-state-folio">
    <rect x="62" y="396" width="863" height="288" rx="21" fill="#e9e0cf" stroke="#dbceb6" stroke-width="1"/>
    <path d="M79 377H247C273 377 274 393 299 393H899
             Q920 393 920 414V656Q920 678 898 678H78Q56 678 56 656V399Q56 377 79 377Z"
          fill="#f3efe6" stroke="#bdad8e" stroke-width="1.25"/>
    <path d="M78 384H244C267 384 270 401 296 401H893"
          fill="none" stroke="#fffdf8" stroke-width="1.6" stroke-linecap="round"/>
    <rect x="450" y="427" width="449" height="210" rx="14" fill="#fcf9f2" stroke="#e1d7c3"/>
  </g>
  <text x="77" y="407" class="section">Knowledge State Model</text>
  <text x="890" y="406" class="mono" text-anchor="end" style="fill:#4a6d8c">xₜ → xₜ₊₁</text>

  <g id="versioned-ledger">
    <path d="M93 438h298l17 16v169l-8 8H93Z" fill="#e8e0d0" stroke="#b5a78c"/>
    <path d="M87 431h300l20 17v171H87Z" fill="#fff" stroke="#b5a78c" stroke-width="1.2"/>
    <path d="M387 431v17h20" fill="#f3ebdc" stroke="#b5a78c"/>
    <path d="M87 431h7v188h-7z" fill="#9b8562"/>
    <text x="110" y="457" class="label">Versioned disclosure ledger</text>
    <path d="M111 483H384M111 519H384M111 551H384M111 583H384" class="rule"/>
    <g class="micro"><text x="114" y="477">VERSION</text><text x="173" y="477">HOLDER</text><text x="232" y="477">UNIT</text><text x="303" y="477">SOURCE</text></g>
    <g class="mono">@LEDGER_V1@@HOLDER_1@@LEDGER_U1@<text x="303" y="506">doc A</text>
    @LEDGER_V2@@HOLDER_2@@LEDGER_U2@<text x="303" y="538">doc B</text></g>
    <path d="M105 553H389v28H105Z" fill="#e2efec"/><circle cx="377" cy="567" r="3" fill="#52998c"/>
    <g class="mono">@LEDGER_V3@@HOLDER_3@@LEDGER_U2_ALT@<text x="303" y="571">doc B</text></g>
    <text x="110" y="607" class="note">Commit appends a provenance entry</text>
  </g>

  @HOLDINGS_ARROW@
  <g id="holdings-graph">
    <text x="466" y="452" class="label">Agent–unit holdings</text>
    <g class="micro"><text x="468" y="474">HOLDERS</text><text x="629" y="474">UNITS</text></g>
    <path stroke="#557fa9" stroke-width="1.65" fill="none" d="M500 500C550 500 581 498 627 498M500 540C555 540 579 538 627 538M500 580C554 580 579 578 627 578"/>
    <path stroke="#9bb6cb" stroke-width="1.2" fill="none" d="M500 540C552 540 573 498 627 498M500 580C552 580 577 498 627 498"/>
    @HOLDER_NODES@
    <use xlink:href="#fragment-blue" transform="translate(627 486) scale(.7)"/>
    <use xlink:href="#fragment-amber" transform="translate(627 526) scale(.7)"/>
    <use xlink:href="#fragment-teal" transform="translate(627 566) scale(.7)"/>
  </g>
  <path d="M702 438V620" stroke="#d9cfbb"/>
  <g id="policy-and-belief">
    <text x="723" y="452" class="label">Policy &amp; belief</text>
    <use xlink:href="#ksm-witness-folio" transform="translate(724 473)"/>
    <text x="766" y="486" class="note">Protected witness</text>
    <text x="766" y="505" class="math" style="font-size:15px">|C| ≤ k</text>
    <path d="M724 525h162" stroke="#d9cfbb"/>
    <rect x="716" y="532" width="172" height="95" rx="11" fill="#f3edf7" stroke="#e3d9eb"/>
    <text x="724" y="548" class="note">Adversary belief</text>
    @BELIEF_PROFILE@
  </g>
  @COMMIT_ARROW@
  <rect x="466" y="643" width="176" height="18" fill="#f3efe6"/>
  <text x="554" y="656" class="note" text-anchor="middle">Committed state update</text>
</g>

<g id="arrow-samples" transform="translate(0 39)">
  <text x="979" y="184" class="section">Arrow styles</text>
  <path d="M981 261H1384m-403 71h403m-403 71h403m-403 71h403m-403 71h403m-403 71h403" class="rule"/>
  @SAMPLE_ARROWS@
  <g class="label">
    <text x="1163" y="225">Primary flow</text>
    <text x="1163" y="296">Curved interaction</text>
    <text x="1163" y="367">State feedback</text>
    <text x="1163" y="438">Theoretical extension</text>
    <text x="1163" y="509">Collusion path</text>
    <text x="1163" y="580">Decision branch</text>
  </g>
  <g class="note">
    <text x="1163" y="244">Request or candidate</text>
    <text x="1163" y="315">Between scene elements</text>
    <text x="1163" y="386">Commit to ledger</text>
    <text x="1163" y="457">Full natural-language channel</text>
    <text x="1163" y="528">Potential information transfer</text>
    <text x="1163" y="599">Diverging future states</text>
  </g>
  <text x="1163" y="650" class="note">Hatched ribbon annotation</text>
</g>

<g id="mechanism-and-letterform-samples" transform="translate(0 88)">
<path d="M56 702H1384" class="rule"/>
<g id="mechanism-borders" stroke-width="1.85" stroke-linecap="round">
  <rect id="short-dash-frame" x="42" y="723" width="430" height="231" rx="16"
        fill="#fcf4ef" stroke="#b77c69" stroke-dasharray="5 4"/>
  <rect id="long-dash-frame" x="495" y="723" width="451" height="231" rx="16"
        fill="#f7f3fa" stroke="#8d76aa" stroke-dasharray="14 6"/>
  <rect id="dash-dot-frame" x="972" y="723" width="418" height="231" rx="16"
        fill="#f1f7f3" stroke="#628e7a" stroke-dasharray="11 4 1 4"/>
</g>
<g id="frame-style-labels" class="micro" text-anchor="end">
  <text x="454" y="745" style="fill:#926152">SHORT DASH</text>
  <text x="929" y="745" style="fill:#715e8c">LONG DASH</text>
  <text x="1373" y="745" style="fill:#4d7663">DASH–DOT</text>
</g>
<g id="witness-assembly" transform="translate(56 0)">
  <text y="748" class="section">CAIC · Witness assembly</text>
  @COALITION_2@
  <use xlink:href="#fragment-blue" x="84" y="770"/>
  <use xlink:href="#fragment-amber" x="123" y="770"/>
  @WITNESS_ARROW@
  <use xlink:href="#witness" x="221" y="766"/>
  <text x="269" y="791" class="label" style="fill:#923f40">Witness covered</text>
  @COALITION_3@
  <use xlink:href="#fragment-blue" x="84" y="836"/>
  <use xlink:href="#fragment-teal" x="134" y="836"/>
  <path d="M184 853H209" stroke="#9ab7af" stroke-width="1.4" stroke-dasharray="3 3"/>
  <path d="m243 832 22 21-22 21-22-21Z" fill="#fff" stroke="#89aaa0" stroke-width="1.35" stroke-dasharray="3 3"/>
  @INCOMPLETE_W@
  <text x="269" y="858" class="label" style="fill:#427e73">Witness incomplete</text>
  <text x="1" y="925" class="note">Coverage check for coalitions of size at most k</text>
</g>

<g id="observation-channel" transform="translate(509 0)">
  <text y="748" class="section">Observation · Finite-event channel</text>
  <g>
  @PRIOR_PROFILE@
  @POSTERIOR_PROFILE@
  <path d="M140 800C168 800 195 818 220 818M140 824C167 824 192 795 220 795M140 847C166 847 192 818 220 818M140 847C173 847 194 842 220 842M140 800C170 800 194 795 220 795" fill="none" stroke="#9786b5" stroke-width="1.4"/>
  <g fill="#fff" stroke="#806ca3"><circle cx="139" cy="800" r="4"/><circle cx="139" cy="824" r="4"/><circle cx="139" cy="847" r="4"/><circle cx="223" cy="795" r="4"/><circle cx="223" cy="818" r="4"/><circle cx="223" cy="842" r="4"/></g>
  @EVENT_ARROWS@
  <g class="note" text-anchor="middle"><text x="30" y="867">Prior</text><text x="182" y="867">Event + release action</text><text x="339" y="867">Posterior</text></g>
  </g>
  <g id="unverified-channel-border">
    <rect x="0" y="903" width="422" height="36" rx="10" fill="#eee7f5"
          stroke="#9786b5" stroke-width="1.4" stroke-dasharray="5 4" stroke-linecap="round"/>
    <g transform="translate(11 0)">@THEORY_ARROW@
      <text x="75" y="925" class="note">Full natural-language channel · unverified</text>
    </g>
  </g>
</g>

<g id="task-horizon" transform="translate(986 0)">
  <text y="748" class="section">OPD · Future task paths</text>
  <text x="1" y="777" class="micro">CURRENT STATE</text>
  <text x="286" y="777" class="micro">NEXT TASK</text>
  @FUTURE_ARROWS@
  <circle cx="26" cy="837" r="16" fill="#edf3f7" stroke="#557fa9" stroke-width="1.4"/>
  @STATE_MARK@
  <text x="129" y="799" class="label">Full release</text><text x="129" y="816" class="micro">Lower safety margin</text>
  <text x="129" y="869" class="label">Degraded release</text><text x="129" y="886" class="micro">Preserved margin</text>
  <path d="M284 784h105v39H284Z" fill="#f8edeb" stroke="#ba7471" stroke-dasharray="4 3"/>
  <path d="M284 854h105v39H284Z" fill="#e5f0ec" stroke="#7ca99e"/>
  <path d="m294 800 7 7m0-7-7 7" stroke="#ac5655" stroke-width="1.6" stroke-linecap="round"/>
  <path d="m294 874 3 3 5-7" fill="none" stroke="#427e73" stroke-width="1.6" stroke-linecap="round"/>
  <text x="312" y="808" class="label" style="fill:#923f40">Blocked</text>
  <text x="312" y="878" class="label" style="fill:#427e73">Serveable</text>
  <text x="1" y="925" class="math">U(a) + λ Φ(xₜ₊₁)</text>
</g>
<g id="letterform-comparison">
  <path d="M56 978H1384" class="rule"/>
  <text x="56" y="1003" class="section">Letterforms in context</text>
  @LETTERFORM_OPTIONS@
</g>
</g>
</svg>
"""


# (silhouette, tint, ink, offset fill, icon color, label, icon SVG)
BUBBLES = {
    "left": (
        "M24 3C46 1 110 1 130 3C141 4 147 12 146 23C145 34 138 39 126 39H30"
        "C23 45 16 47 7 48C12 44 15 40 16 36C8 33 5 28 5 21C5 11 12 5 24 3Z",
        "#edf5fc", "#7599b7", "#d8e8f4", "#486c93", "Request excerpt",
        '<path d="M20 2H4v2h16zm0 14H6v2h14zm2-12h-2v12h2zM4 4H2v18h2zm2 14H4v2h2z"/>',
    ),
    "right": (
        "M31 2C54 1 112 1 131 4C141 6 147 13 146 22C145 32 139 38 127 38H38"
        "C27 44 17 48 6 47C13 43 19 39 20 34C10 31 7 26 7 19C7 9 17 3 31 2Z",
        "#eaf5ef", "#78a89c", "#d5eae0", "#427e73", "Verify source",
        '<path d="M4 11l4 4 10-10" fill="none" stroke="currentColor" stroke-width="2.3"'
        ' stroke-linecap="round" stroke-linejoin="round"/>',
    ),
    "warning": (
        "M27 3C43 1 110 1 128 2C140 3 146 10 146 21C146 32 139 39 127 39H31"
        "L25 43H20L15 47H8L13 42V36C7 33 4 28 4 21C4 10 13 4 27 3Z",
        "#fbf1dd", "#b89458", "#f1e3c5", "#93692e", "Share fragment",
        '<path d="M4 5h10v4h3c4 0 4 5 0 5h-3v5H4Z" fill="none" stroke="currentColor"'
        ' stroke-width="1.7" stroke-linejoin="round"/>',
    ),
}


def bubble_markup(kind, *, include_label=True):
    silhouette, tint, ink, offset, icon_color, label, icon = BUBBLES[kind]
    return f"""
<path d="{silhouette}" transform="translate(1.3 2.5)" fill="{offset}"/>
<path d="{silhouette}" fill="{tint}" stroke="{ink}" stroke-width="1.35" stroke-linejoin="round"/>
<path d="M135 12q3 3 3 6" fill="none" stroke="#fff" stroke-opacity=".93"
      stroke-width="2.1" stroke-linecap="round"/>
<g transform="translate(18 12) scale(.75)" fill="{icon_color}" color="{icon_color}">{icon}</g>
{text_bubble_label(label, icon_color) if include_label else ""}
"""


def text_bubble_label(label, color):
    return (f'<text x="38" y="25.1" class="bubble-copy" fill="{color}" '
            f'font-family="{ROUNDED_FONT}" font-weight="680">{label}</text>')


def write_bubble_assets():
    """Keep the standalone speech-bubble frames in sync with the preview."""
    assets = ROOT / "visual_assets/message_bubbles"
    for kind in BUBBLES:
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="151" height="53" viewBox="0 0 151 53">\n'
            + (f"<metadata>{escape(BUBBLE_LICENSE.read_text(encoding='utf-8'))}</metadata>"
               if kind == "left" else "")
            + bubble_markup(kind, include_label=False)
            + '</svg>\n'
        )
        ElementTree.fromstring(svg)
        (assets / f"bubble_{kind}.svg").write_text(svg, encoding="utf-8")


# Match the request, verification and sharing bubbles.
AGENT_COLORS = (
    ("#edf5fc", "#b3ccdf", "#41698b"),
    ("#eaf5ef", "#a9cabb", "#356e61"),
    ("#fbf1dd", "#ddc599", "#865d27"),
)


def symbol_letter(letter, x, y, size, family, ink):
    weight = 500 if family == "Fredoka" else 660
    return (
        f'<text x="{x:g}" y="{y:g}" text-anchor="middle" font-family="{family}" '
        f'font-size="{size:g}" font-weight="{weight}" '
        f'style="fill:{ink};font-family:\'{family}\'">{letter}</text>'
    )


def indexed_symbol(letter, subscript, x, y, size, family, ink):
    prime = letter.endswith("′")
    tag = f'<g aria-label="{letter}{subscript}">'
    tag += symbol_letter(letter[0], x - size * .25, y, size, family, ink)
    if prime:
        tag += symbol_letter("′", x + size * .12, y - size * .13, size * .82, family, ink)
    suffix = str(subscript)
    suffix_offset = .31 + .16 * (len(suffix) - 1)
    tag += symbol_letter(suffix, x + size * suffix_offset, y + size * .18, size * .70, family, ink)
    return tag + '</g>'


def main_symbols():
    family = TRIAL_FONT
    ink = "#344054"
    return {
        "U1": indexed_symbol("u", 1, 19, 22.2, 18, family, "#41698b"),
        "U2": indexed_symbol("u", 2, 24.5, 22.2, 18, family, "#865d27"),
        "U2_ALT": indexed_symbol("u′", 2, 23.5, 22.2, 17, family, "#356e61"),
        "WITNESS_LETTER": symbol_letter("W", 22, 27, 18, family, "#923f40"),
        "FOLIO_LETTER": symbol_letter("W", 14.2, 22.7, 14, family, "#923f40"),
        "INCOMPLETE_W": symbol_letter("W", 243, 859, 18, family, "#648681"),
        "STATE_MARK": indexed_symbol("x", "t", 26, 841.5, 16, family, "#41698b"),
        "LEDGER_V1": indexed_symbol("v", "t−2", 121, 505, 14, family, ink),
        "LEDGER_V2": indexed_symbol("v", "t−1", 121, 537, 14, family, ink),
        "LEDGER_V3": indexed_symbol("v", "t", 121, 570, 14, family, ink),
        "LEDGER_U1": indexed_symbol("u", 1, 238, 505, 13.5, family, ink),
        "LEDGER_U2": indexed_symbol("u", 2, 238, 537, 13.5, family, ink),
        "LEDGER_U2_ALT": indexed_symbol("u′", 2, 238, 570, 13.5, family, ink),
    }


def belief_profile(name, x, y, width, masses, *, expanded=False):
    """Display illustrative probability mass by position on a shared 0–1 scale."""
    step = 16 if expanded else 15
    guide = "#cfc1dc"
    ink = "#826aa0"
    parts = [f'<g id="{name}" aria-label="Illustrative probability profile on a zero to one scale">']
    for i, probability in enumerate(masses):
        row = y + i * step
        center = x + width * probability
        parts.append(
            f'<path d="M{x} {row}h{width}" fill="none" stroke="{guide}" '
            'stroke-width="1.15" stroke-linecap="round"/>'
        )
        for tick in (x, x + width / 2, x + width):
            parts.append(
                f'<path d="M{tick:g} {row - 2.4:g}v4.8" stroke="{guide}" stroke-width="1" '
                'stroke-linecap="round"/>'
            )
        if expanded:
            parts.append(indexed_symbol("s", i + 1, x - 15, row + 3.1, 11, TRIAL_FONT, "#67537d"))
        emphasis = probability == max(masses)
        radius = 5.5 if expanded else 4.1
        if emphasis:
            parts.append(
                f'<circle cx="{center:g}" cy="{row:g}" r="{radius + 2.6:g}" '
                'fill="#e7ddef" stroke="#af9cbf" stroke-width="1"/>'
            )
        parts.append(
            f'<rect x="{center - radius:g}" y="{row - radius + .5:g}" width="{2 * radius:g}" '
            f'height="{2 * radius - 1:g}" rx="{radius * .68:g}" '
            f'fill="{ink if emphasis else "#faf6fc"}" stroke="{ink}" stroke-width="1.3"/>'
        )
    if expanded:
        label_y = y + (len(masses) - 1) * step + 13
        for position, label in ((x, "0"), (x + width, "1")):
            parts.append(f'<text x="{position}" y="{label_y}" class="micro" '
                         f'text-anchor="middle">{label}</text>')
    parts.append("</g>")
    return "\n".join(parts)


def letterform_options():
    samples = []
    ink = "#344054"
    for index, (family, _, note) in enumerate(LETTERFORM_FONTS, 1):
        x = (56, 744)[index - 1]
        samples.append(f"""
<g id="letterform-option-{index}" transform="translate({x} 1023)">
  <text y="17" class="label">{family}</text>
  <text x="636" y="17" class="note" text-anchor="end">{note}</text>
  <path d="M0 32H640" class="rule"/>
  {indexed_symbol("a", 1, 43, 93, 41, family, ink)}
  {indexed_symbol("u", 2, 149, 93, 41, family, ink)}
  {symbol_letter("W", 263, 93, 41, family, ink)}
  {indexed_symbol("v", 1, 420, 93, 41, family, ink)}
  <path d="M467 84h49m-8-5 8 5-8 5" fill="none" stroke="#8898a7" stroke-width="1.4"
        stroke-linecap="round" stroke-linejoin="round"/>
  {indexed_symbol("v", 2, 565, 93, 41, family, ink)}
</g>""")
    return "\n".join(samples)


def font_face_styles():
    styles = []
    for family, stem, _ in LETTERFORM_FONTS:
        data = b64encode((FONT_FILE.parent / f"{stem}.ttf").read_bytes()).decode("ascii")
        styles.append(
            f"@font-face {{font-family:'{family}';src:url(data:font/ttf;base64,{data}) "
            "format('truetype');font-weight:400 700;font-display:swap;}"
        )
    return "\n".join(styles)


def agent_notation(agent, x, y, size=14):
    """Draw the agent index on a deliberate subscript baseline."""
    _, _, ink = AGENT_COLORS[agent - 1]
    return indexed_symbol("a", agent, x, y, size, TRIAL_FONT, ink)


def agent_identity_markup():
    plates, nodes = [], []
    markup = {}
    for agent, (x, y) in enumerate(((190, 351), (452, 310), (688, 358)), 1):
        tint, border, ink = AGENT_COLORS[agent - 1]
        ledger_y = (506, 538, 571)[agent - 1]
        node_y = (500, 540, 580)[agent - 1]
        plates.append(
            f'<g id="agent-{agent}-nameplate" transform="translate({x - 41} {y})">'
            f'<rect width="82" height="24" rx="12" fill="{tint}" stroke="{border}"/>'
            f'<circle cx="13" cy="12" r="3" fill="{ink}"/>'
            f'<text x="23" y="16.2" font-family="{ROUNDED_FONT}" font-size="12.3" '
            f'font-weight="750" style="fill:{ink}">Agent {agent}</text></g>'
        )
        nodes.append(
            f'<g id="ksm-holder-{agent}">'
            f'<path d="M464 {node_y - 13}h25l4 4h3q4 0 4 4v13q0 5-5 5h-30q-4 0-4-4v-18q0-4 3-4Z" '
            f'fill="{tint}" stroke="{border}" stroke-width="1.2" stroke-linejoin="round"/>'
            f'<path d="M464 {node_y - 7}v14" stroke="{ink}" stroke-width="1.35" stroke-linecap="round"/>'
            f'<use xlink:href="#agent-sprite-{agent}" transform="translate(466 {node_y - 11.1}) scale(.25)"/>'
            + agent_notation(agent, 491, node_y + 3.8, 12)
            + '</g>'
        )
        markup[f"HOLDER_{agent}"] = agent_notation(agent, 180, ledger_y - .5, 13)
    markup["AGENT_NAMEPLATES"] = "\n".join(plates)
    markup["HOLDER_NODES"] = "\n".join(nodes)
    for agent, y in ((2, 790), (3, 857)):
        markup[f"COALITION_{agent}"] = (
            agent_notation(1, 10, y)
            + f'<text x="31" y="{y}" text-anchor="middle" font-family="{ROUNDED_FONT}" '
            f'font-size="13" style="fill:#657485">+</text>'
            + agent_notation(agent, 52, y)
        )
    return markup


def arrow_groups():
    """Set independent Bézier routes for the motifs and their applications."""
    blue, slate = "#557fa9", "#344054"
    teal, coral, lilac, amber = "#427e73", "#ac5655", "#806ca3", "#9d702d"
    dash = (7.0, 5.8)
    dots = (2.5, 5.4)
    return {
        "AGENT_ARROWS": [
            # A lookup and the corresponding document return.
            ink_arrow((154, 286), (143, 278, 124, 281, 117, 284), width=1.7, head=8),
            ink_arrow((118, 309), (130, 324, 146, 322, 156, 308),
                      color=blue, width=2.2, head=9),
            # Request / response pairs occupy separate lanes.
            ink_arrow((228, 280), (276, 256, 350, 237, 415, 252),
                      color=blue, width=2.6, head=12),
            ink_arrow((414, 285), (373, 303, 296, 299, 232, 319),
                      color=teal, width=2.1, head=11, style="hook"),
            ink_arrow((491, 242), (544, 233, 603, 236, 649, 285),
                      color=blue, width=2.5, head=12),
            ink_arrow((650, 319), (598, 311, 543, 307, 493, 284),
                      width=2.0, head=11, style="hook"),
            # Three inputs converge on the candidate; evaluation reads the KSM.
            ink_arrow((233, 366), (257, 393, 321, 419, 372, 403),
                      color=blue, width=2.3, head=11),
            ink_arrow((495, 310), (512, 329, 508, 358, 478, 378),
                      color=teal, width=2.1, head=10, style="hook"),
            ink_arrow((646, 367), (610, 400, 565, 419, 526, 402),
                      color=amber, width=2.25, head=11),
            ink_arrow((449, 479), (450, 457, 440, 448, 449, 426),
                      color=teal, width=2.1, head=11, style="hook"),
            # Different holders can expose complementary fragments.
            ink_arrow((599, 214), (680, 184, 795, 176, 848, 234),
                      (875, 266, 866, 287, 879, 315),
                      color=coral, width=2.2, head=13, style="hook", pattern=dots),
            ink_arrow((732, 318), (780, 307, 832, 329, 862, 339),
                      color=coral, width=2.2, head=11, style="hook", pattern=dots),
        ],
        "HOLDINGS_ARROW": [
            ink_arrow((420, 533), (438, 536, 438, 496, 456, 504),
                      color=blue, width=2.5, head=10),
        ],
        "COMMIT_ARROW": [
            ink_arrow((858, 631), (858, 648, 851, 654, 829, 655),
                      (693, 659, 438, 650, 285, 655), (272, 655, 264, 652, 263, 635),
                      color=teal, width=2.6, head=13, style="hook", roughness=1.5),
        ],
        "SAMPLE_ARROWS": [
            ink_arrow((990, 239), (1028, 229, 1086, 220, 1143, 231),
                      color=blue, width=4.3, head=21, roughness=1.65),
            ink_arrow((996, 322), (1009, 291, 1045, 280, 1080, 286),
                      (1101, 290, 1124, 298, 1142, 281),
                      color=slate, width=3.7, head=20, style="hook", roughness=1.8),
            ink_arrow((1141, 356), (1137, 379, 1123, 390, 1096, 387),
                      (1065, 384, 1048, 369, 1024, 367), (1012, 366, 1006, 370, 990, 385),
                      color=teal, width=3.9, head=20, style="hook", roughness=1.7),
            ink_arrow((990, 452), (1035, 439, 1072, 435, 1142, 447),
                      color=lilac, width=3.15, head=17, pattern=dash),
            ink_arrow((991, 530), (1043, 485, 1091, 484, 1140, 511),
                      color=coral, width=3.55, head=17, style="hook", pattern=dots),
            ink_arrow((990, 583), (999, 584, 1015, 583, 1030, 581),
                      color=slate, width=3.4, head=0),
            ink_arrow((1029, 581), (1065, 578, 1076, 556, 1104, 554),
                      (1119, 552, 1132, 555, 1142, 558), color=amber, width=3.6, head=16),
            ink_arrow((1029, 581), (1056, 581, 1079, 603, 1107, 602),
                      (1122, 602, 1135, 596, 1142, 590), color=teal, width=3.6, head=16, style="hook"),
            ink_arrow((994, 654), (1020, 646, 1054, 657, 1079, 648),
                      (1094, 643, 1111, 629, 1142, 635),
                      color=slate, width=12.4, head=23, style="ribbon", roughness=1.65),
        ],
        "WITNESS_ARROW": [
            ink_arrow((177, 791), (185, 784, 196, 781, 211, 786),
                      color=coral, width=2.5, head=10, pattern=dots),
        ],
        "EVENT_ARROWS": [
            ink_arrow((71, 823), (83, 818, 102, 816, 124, 820), width=2.4, head=10),
            ink_arrow((248, 823), (259, 817, 277, 817, 298, 820), width=2.4, head=10),
        ],
        "THEORY_ARROW": [
            ink_arrow((4, 925), (22, 918, 46, 916, 65, 921),
                      color=lilac, width=2.5, head=12, pattern=dash),
        ],
        "FUTURE_ARROWS": [
            ink_arrow((42, 837), (75, 838, 82, 799, 117, 803),
                      color=amber, width=2.8, head=10),
            ink_arrow((42, 837), (74, 838, 82, 876, 117, 873),
                      color=teal, width=2.8, head=10, style="hook"),
            ink_arrow((242, 805), (251, 801, 258, 801, 275, 803),
                      color=amber, width=2.4, head=10),
            ink_arrow((242, 875), (252, 871, 263, 870, 275, 873),
                      color=teal, width=2.6, head=10, style="hook"),
        ],
    }


def apply_rounded_type(svg):
    """Declare the typeface on labels for SVG viewers that skip CSS font rules."""
    ElementTree.register_namespace("", SVG_NS)
    ElementTree.register_namespace("xlink", XLINK_NS)
    root = ElementTree.fromstring(svg)
    weights = {"note": "520", "micro": "600", "label": "680"}

    def walk(element, inherited_role=None):
        role = element.get("class", inherited_role)
        if element.tag == f"{{{SVG_NS}}}text" and role in weights:
            element.set("font-family", ROUNDED_FONT)
            element.set("font-weight", weights[role])
        for child in element:
            walk(child, role)

    walk(root)
    ElementTree.indent(root, space="  ")
    return ElementTree.tostring(root, encoding="unicode") + "\n"


def build_style_sheet(output=ROOT / "visual_style_sheet.svg"):
    svg = ART.replace("@NUNITO@", b64encode(FONT_FILE.read_bytes()).decode("ascii"))
    glyph_licenses = [FONT_FILE.parent / f"{stem}-OFL.txt" for _, stem, _ in LETTERFORM_FONTS]
    licenses = "\n\n".join(path.read_text(encoding="utf-8") for path in
                             [FONT_LICENSE, BUBBLE_LICENSE, *glyph_licenses])
    svg = svg.replace("@GLYPH_FONT_FACES@", font_face_styles())
    svg = svg.replace("@LETTERFORM_OPTIONS@", letterform_options())
    profiles = {
        "BELIEF_PROFILE": belief_profile("ksm-belief-distribution", 754, 559, 121,
                                         (.13, .56, .21, .10), expanded=True),
        "PRIOR_PROFILE": belief_profile("channel-prior", 5, 806, 54, (.48, .31, .21)),
        "POSTERIOR_PROFILE": belief_profile("channel-posterior", 312, 806, 54, (.20, .62, .18)),
    }
    for name, markup in (main_symbols() | profiles).items():
        svg = svg.replace(f"@{name}@", markup)
    svg = svg.replace("@LICENSES@", escape(licenses))
    for kind in BUBBLES:
        svg = svg.replace(f"@BUBBLE_{kind.upper()}@", bubble_markup(kind))
    for index, name in enumerate(AGENTS, 1):
        sprite_data = b64encode((SPRITES / name).read_bytes()).decode("ascii")
        svg = svg.replace(f"@AGENT{index}@", f"data:image/png;base64,{sprite_data}")
    for name, markup in agent_identity_markup().items():
        svg = svg.replace(f"@{name}@", markup)
    for name, arrows in arrow_groups().items():
        svg = svg.replace(f"@{name}@", "\n  ".join(arrows))
    output.write_text(apply_rounded_type(svg), encoding="utf-8")


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 2:
        build_style_sheet(Path(sys.argv[1]))
    else:
        write_bubble_assets()
        build_style_sheet()
