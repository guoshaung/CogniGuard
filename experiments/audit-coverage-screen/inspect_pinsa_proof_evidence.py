"""Compare PINSA publication evidence to the result predicates in its public code."""

import argparse
import ast
from html.parser import HTMLParser
import json
from pathlib import Path
import re


class TableRows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.cells = None
        self.cell_text = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.cells = []
        if tag in ("td", "th") and self.cells is not None:
            self.cell_text = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell_text is not None:
            self.cells.append("".join(self.cell_text).strip())
            self.cell_text = None
        if tag == "tr" and self.cells is not None:
            self.rows.append(self.cells)
            self.cells = None

    def handle_data(self, data):
        if self.cell_text is not None:
            self.cell_text.append(data)


def read_table(path):
    parser = TableRows()
    parser.feed(path.read_text())
    return [row for row in parser.rows if row and row[0].isdigit()]


def read_figures(path):
    lines = path.read_text().splitlines()
    boundaries = {
        int(match[1]): idx for idx, line in enumerate(lines)
        if (match := re.fullmatch(r"fig(28|29)\.png", line))
    }
    return lines[boundaries[28] + 1:boundaries[29]], lines[boundaries[29] + 1:]


def number(lines, label):
    pattern = re.compile(label + r":\s*(\d+)\s*", re.I)
    matches = [int(match[1]) for line in lines if (match := pattern.fullmatch(line))]
    if len(matches) != 1:
        raise ValueError(f"Expected one figure value for {label}")
    return matches[0]


def function(tree, name):
    matches = [
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
    ]
    result, = matches
    return result


def increment(node, name):
    return (
        isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name)
        and node.target.id == name and isinstance(node.op, ast.Add)
        and isinstance(node.value, ast.Constant) and node.value.value == 1
    )


def inspect(archive):
    selective = read_table(archive / "table7.html")
    unlinkability = read_table(archive / "table8.html")
    figure28, figure29 = read_figures(archive / "figure_ocr.txt")
    selective_runner = ast.parse((archive / "Selective.py").read_text())
    unlinkability_runner = ast.parse((archive / "Unlikability.py").read_text())
    manager = ast.parse((archive / "manager.py").read_text())
    track_unlinkability = function(unlinkability_runner, "track_presentations")
    track_selective = function(selective_runner, "track_presentations")
    unlinkability_check = function(unlinkability_runner, "check_attribute_privacy")
    unlinkability_loop, = [node for node in track_unlinkability.body if isinstance(node, ast.For)]
    selective_loop, = [node for node in track_selective.body if isinstance(node, ast.For)]
    selective_branch, = [node for node in selective_loop.body if isinstance(node, ast.If)]
    verify_pres = function(manager, "verify_pres")

    return {
        "published_table_7": {
            "conditions": len(selective),
            "issued": sum(int(row[0]) for row in selective),
            "reported_verified": sum(int(row[1]) for row in selective),
            "reported_failed": sum(int(row[2]) for row in selective),
            "verified_in_five_case_row": int(selective[0][1]),
        },
        "published_table_8": {
            "conditions": len(unlinkability),
            "issued": sum(int(row[0]) for row in unlinkability),
            "reported_verified": sum(int(row[1]) for row in unlinkability),
            "reported_failed": sum(int(row[2]) for row in unlinkability),
            "reported_unlinkable": sum(int(row[3]) for row in unlinkability),
        },
        "published_figure_28": {
            "requested": number(figure28, "Presentations requested"),
            "displayed_attribute_rows": sum(
                bool(re.match(r"presentation\s+\S+:\s*Revealed 2\s*/\s*10", line, re.I))
                for line in figure28
            ),
            "displayed_verified": number(figure28, "Presentations verified"),
            "displayed_failed": number(figure28, "Presentations failed"),
        },
        "published_figure_29": {
            "requested": number(figure29, "Presentations requested"),
            "displayed_verified": number(figure29, "Verified presentations"),
            "displayed_failed": number(figure29, "Failed presentations"),
            "displayed_unlinkable_rows": sum(
                bool(re.match(r"presentation\s+\S+:\s*Fully unlinkable", line, re.I))
                for line in figure29
            ),
        },
        "source_checks": {
            "unlinkability_summary_increments_verified_unconditionally": any(
                increment(node, "verified") for node in unlinkability_loop.body
            ),
            "selective_summary_uses_presence_of_revealed_attributes": (
                ast.unparse(selective_branch.test) == "revealed"
                and any(increment(node, "verified") for node in selective_branch.body)
            ),
            "unlinkability_display_reads_verifier_result": any(
                isinstance(node, ast.Attribute) and node.attr == "verified"
                for node in ast.walk(unlinkability_check)
            ),
            "native_manager_checks_verifier_result": any(
                isinstance(node, ast.Attribute) and node.attr == "verified"
                for node in ast.walk(verify_pres)
            ),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.archive), indent=2))


if __name__ == "__main__":
    main()
