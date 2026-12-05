"""Shared publication typography and export for the mechanism figures."""
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent / "figure2_redesign"), str(ROOT.parent / "figure1_problem")]

import build_redesign as vd
from build_portable_story import build as export_labels
from build_redesign import box, dot, draw, emit, group, line, math, straight_arrow, text

INK = "#22292e"
GREY = "#47525a"
GRID = "#c7cdd1"
BLUE = "#294b6a"
RED = "#8a3c34"
WHITE = "#fff"


def init(width, height, title, desc, source):
    vd.page(width, height, title, desc)
    vd.OUT[:] = [node for node in vd.OUT if not node.startswith(
        ('<symbol id="sprite-', '<symbol id="source-page"', '<symbol id="asset-lock"')
    )]
    for i, node in enumerate(vd.OUT):
        if node.startswith("<metadata>"):
            vd.OUT[i] = f"<metadata>{source}</metadata>"
            break


def panel(x, y, key, title):
    text(x, y, f"({key})", size=20, weight=610)
    text(x+37, y, title, size=24, weight=585)


def save(stem):
    emit("</svg>")
    svg = "\n".join(vd.OUT) + "\n"
    ET.fromstring(svg)
    dest = ROOT / f"{stem}.svg"
    dest.write_text(svg, encoding="utf-8")
    export_labels(dest, stem, ROOT)
