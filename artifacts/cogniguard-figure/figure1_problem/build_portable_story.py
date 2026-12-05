#!/usr/bin/env python3
"""Create font-independent artwork plus the text-editable version of Figure 1."""

from base64 import b64encode
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
STIX = Path("/System/Library/Fonts/Supplemental/STIXTwoMath.otf")
ET.register_namespace("", SVG)
ET.register_namespace("xlink", XLINK)


def tag(name):
    return f"{{{SVG}}}{name}"


def write_svg(root, path):
    path = Path(path)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
    return path


def label_record(node):
    return {
        "text": "".join(node.itertext()),
        "family": node.get("font-family", "Source Sans 3"),
        "size": float(node.get("font-size", "18")),
        "weight": float(node.get("font-weight", "400")),
        "anchor": node.get("text-anchor", "start"),
        "x": float(node.get("x", "0")),
        "y": float(node.get("y", "0")),
    }


def build(source=ROOT / "figure1_story.svg", stem="figure1_story", destination=ROOT):
    destination = Path(destination)
    tree = ET.parse(source)
    root = tree.getroot()
    style = root.find(f"{tag('defs')}/{tag('style')}")
    supplied = b64encode(STIX.read_bytes()).decode("ascii")
    style.text += (
        "\n@font-face{font-family:'STIX Two Math';font-weight:400;"
        f"src:url(data:font/otf;base64,{supplied}) format('opentype');}}\n"
    )
    meta = root.find(tag("metadata"))
    meta.text += "\n" + (ROOT / "STIXTwoMath-OFL.txt").read_text(encoding="utf-8")
    write_svg(root, destination / f"{stem}_editable.svg")

    sources = (
        ROOT / "fonts/SourceSans3.ttf",
        ROOT / "fonts/IBMPlexMono.ttf",
        STIX,
    )
    pairs = [
        (parent, element) for parent in root.iter()
        for element in parent if element.tag == tag("text")
    ]
    records = [label_record(element) for _, element in pairs]
    outlines = subprocess.run(
        ["swift", str(ROOT / "outline_labels.swift"), *(str(path) for path in sources)],
        input=json.dumps(records, ensure_ascii=False).encode("utf-8"),
        capture_output=True,
        check=True,
    )
    output = json.loads(outlines.stdout)
    for (parent, element), label, outline in zip(pairs, records, output, strict=True):
        if not outline["path"]:
            raise ValueError(f"No visible outlines for {label['text']}")
        path = ET.Element(tag("path"), {
            "d": outline["path"],
            "fill": element.get("fill", "#293239"),
            "aria-label": label["text"],
        })
        idx = list(parent).index(element)
        parent.remove(element)
        parent.insert(idx, path)
        path.tail = element.tail
    root.find(tag("defs")).remove(style)
    meta.text = (
        meta.text.split("\n", 1)[0] + "\n"
        "Font-independent SVG. Labels are vector outlines with accessible text. "
        "The editable sibling SVG carries Source Sans 3, IBM Plex Mono and STIX Two Math."
    )
    write_svg(root, destination / f"{stem}_portable.svg")
    print(f"Outlined {len(records)} labels using {sorted({font for row in output for font in row['fonts']})}.")


if __name__ == "__main__":
    build(*sys.argv[1:])
