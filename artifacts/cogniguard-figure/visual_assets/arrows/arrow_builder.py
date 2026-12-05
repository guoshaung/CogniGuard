"""Parametric SVG Arrow Generator (no path stretching)."""

def marker_defs(palette):
    defs = []
    for name, hexcol in palette.items():
        defs.append(
            f'<marker id="arr-{name}" viewBox="0 0 10 10" refX="8.5" refY="5" '
            f'markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">'
            f'<path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{hexcol}"/></marker>'
        )
    return "\n".join(defs)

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
