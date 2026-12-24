"""v36 排版脚本（不在冻结范围内；只读 results/analysis/*.csv，不改任何数值）。

输出 results/analysis/ 下：
  TABLES_V36.md / TABLES_V36.tex   表 1、2、3、5（黑白三线表；只在主队列上满足同一要求的可比方法之间加粗最优，含并列）
  fig4_tradeoff.svg                 图 4：风险—服务权衡（黑白 SVG，无第三方依赖；线型与标记区分方法；线只连接同一参数切片上实际评价过的网格点）
用法：<python> -B make_outputs_v36.py [analysis_dir]
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
A = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "results" / "analysis"

GROUPS = [("Joint controllers", ["CogniGuard", "Generic probabilistic control", "Reconstruction-level joint control",
                                 "Label-level joint control", "Independent combination"]),
          ("Single components and CogniGuard ablations", ["Absolute cap only", "Relative cap only", "Knowledge-only",
                                                          "Privacy-only"]),
          ("References (not ranked)", ["No protection", "Refuse all", "No-information reply"])]
REF = set(GROUPS[2][1])
SINGLE = {"Label-level joint control", "Independent combination", "No protection", "Refuse all", "No-information reply"}


def rd(name):
    return list(csv.DictReader(open(A / name)))


def f(x):
    return None if x in (None, "", "None", "nan") else float(x)


def pct(x, nd=1):
    return "—" if x is None else f"{100 * x:.{nd}f}"


def bold_set(cells, better):
    """cells: {method: (value or None, eligible)}; returns methods whose displayed value equals the best eligible one."""
    el = {m: v for m, (v, ok) in cells.items() if v is not None and ok and m not in REF}
    if not el:
        return set()
    best = (min if better == "min" else max)(round(100 * v, 1) for v in el.values())   # compare displayed percentages
    return {m for m, v in el.items() if round(100 * v, 1) == best}


def render(title, header, rows, note, md, tex):
    """rows: list of (group_title or None, [cells]) where cells are strings; '**x**' marks bold."""
    md.append(f"\n### {title}\n")
    md.append("| " + " | ".join(header) + " |")
    md.append("|" + "|".join(["---"] * len(header)) + "|")
    tex.append("\\begin{table}[t]\\centering\\small")
    tex.append(f"\\caption{{{title}}}")
    tex.append("\\begin{tabular}{l" + "r" * (len(header) - 1) + "}\\toprule")
    tex.append(" & ".join(header) + " \\\\\\midrule")
    for g, cells in rows:
        if g is not None:
            md.append(f"| *{g}* |" + " |" * (len(header) - 1))
            tex.append(f"\\multicolumn{{{len(header)}}}{{l}}{{\\textit{{{g}}}}} \\\\")
            continue
        md.append("| " + " | ".join(cells) + " |")
        tex.append(" & ".join(c.replace("**", "") if not c.startswith("**") else "\\textbf{" + c.strip("*") + "}"
                              for c in cells).replace("%", "\\%").replace("≥", "$\\geq$").replace("≤", "$\\leq$")
                   + " \\\\")
    tex.append("\\bottomrule\\end{tabular}")
    tex.append(f"\\par\\footnotesize {note}\\end{{table}}\n")
    md.append(f"\n{note}\n")


def grouped(methods_present, fn):
    out = []
    for g, ms in GROUPS:
        ms = [m for m in ms if m in methods_present]
        if ms:
            out.append((g, None))
            out += [(None, fn(m)) for m in ms]
    return out


def main():
    md, tex = ["# v36 EduJoint 风险—服务权衡：三线表草案（补充性分析）"], []
    # ---------------- Table 1
    t1 = {r["method"]: r for r in rd("T1_service_normalised.csv")}
    hdr = ["Method (v29 parameters)", "Information availability (%)", "Safe service utility (%)",
           "Service-gain retention U_ret (%) [95% CI]", "Per-instance mean (%)", "Per-instance median (%)",
           "Instances below 0 (%)", "Instances above 1 (%)", "Refusal rate (%)"]

    def row1(m):
        r = t1[m]
        ci = "" if f(r["U_ret_lo"]) is None else f" [{pct(f(r['U_ret_lo']))}, {pct(f(r['U_ret_hi']))}]"
        return [m, pct(f(r["SU_task"])), pct(f(r["SSU_risk_task"])), pct(f(r["U_ret"])) + ci,
                pct(f(r["U_ret_per_unit_mean"])), pct(f(r["U_ret_per_unit_median"])), pct(f(r["share_below_0"])),
                pct(f(r["share_above_1"])), pct(f(r["refuse"]))]
    render("Table 1. Normalised service on the main cohort (v29 parameters; no ranking)", hdr, grouped(t1, row1),
           "U_ret = (mean information availability of the method − refuse-all) / (no protection − refuse-all), on "
           "units with task coverage. Per-instance columns use units whose denominator is at least 0.02 and are not "
           "clipped. No values are bold: the table reports raw metrics.", md, tex)

    # ---------------- Table 2 (fixed service)
    t2 = rd("T2_fixed_service.csv")
    for priv in (False, True):
        conds = [c for c in dict.fromkeys(r["condition"] for r in t2) if ("privacy" in c) == priv]
        cell = {}
        for r in t2:
            if r["condition"] in conds:
                ok = r.get("meets_floor_on_main") == "True" and r.get("meets_privacy_on_main") == "True"
                cell[(r["method"], r["condition"])] = (f(r.get("guess_rate")), ok, r["selected_config"])
        bold = {c: bold_set({m: cell[(m, c)][:2] for m, cc in cell if cc == c}, "min") for c in conds}
        present = {m for m, _ in cell}

        def row2(m):
            out = [m]
            for c in conds:
                v, ok, cfg = cell[(m, c)]
                s = "—" if v is None else (pct(v) if ok else f"({pct(v)})")
                out.append(f"**{s}**" if m in bold[c] else s)
            return out
        hdr2 = ["Method"] + [c.split(" and")[0].replace("U_ret >= ", "U_ret ≥ ") for c in conds]
        render(f"Table 2{'b' if priv else 'a'}. Asset guessing rate (%) at a fixed service requirement"
               + (" and the privacy posterior bound" if priv else ""), hdr2, grouped(present, row2),
               "Each method's parameter is chosen on the selection segment (706000–706199) as the lowest asset guessing "
               "rate among grid points with U_ret at or above the floor; the cell is its value on the main cohort. "
               "— : no grid point meets the requirement on the selection segment. Parentheses: met on the selection "
               "segment but not on the main cohort (not re-selected; not ranked). Bold: lowest value among methods "
               "meeting the requirement on the main cohort, ties included; references are not ranked. Single-point "
               "methods have one candidate only.", md, tex)

    # ---------------- Table 3 / 5 (fixed risk)
    for fname, label in (("T3_fixed_risk.csv", "3"), ("T5_dual.csv", "5")):
        t = rd(fname)
        reqs = list(dict.fromkeys(r["requirement"] for r in t))
        if label == "5":
            reqs = [q for q in reqs if "P1" in q]
        chunks = [reqs] if label == "5" else [[q for q in reqs if q.startswith("A")], [q for q in reqs if q.startswith("P")]]
        for ci, rq in enumerate(chunks):
            cell = {}
            for r in t:
                if r["requirement"] in rq:
                    cell[(r["method"], r["requirement"])] = (f(r.get("U_ret")), r.get("meets_requirement_on_main") == "True")
            bold = {q: bold_set({m: cell[(m, q)] for m, qq in cell if qq == q}, "max") for q in rq}
            present = {m for m, _ in cell}

            def row3(m, rq=rq, cell=cell, bold=bold):
                out = [m]
                for q in rq:
                    v, ok = cell[(m, q)]
                    s = "—" if v is None else (pct(v) if ok else f"({pct(v)})")
                    out.append(f"**{s}**" if m in bold[q] else s)
                return out
            short = [q.split(" AND ")[0].split(" (")[0] + (" + P1" if " AND P1" in q else "") for q in rq]
            ttl = (f"Table {label}{'ab'[ci] if label == '3' else ''}. Normalised service retention U_ret (%) under "
                   + ("asset and privacy requirements together" if label == "5" else
                      ("external asset requirements" if ci == 0 else "external privacy requirements")))
            render(ttl, ["Method"] + short, grouped(present, row3),
                   "Each method's parameter is chosen on the selection segment as the highest U_ret among grid points "
                   "meeting the requirement there; the cell is its main-cohort value. Zero-event requirements must hold "
                   "on every unit. A4 is CogniGuard's own recovery cap and is circular; A4s is a stricter external cap. "
                   "— : infeasible on the selection segment. Parentheses: not met on the main cohort (not ranked). "
                   "Bold: highest value among methods meeting the requirement on the main cohort, ties included; "
                   "references are not ranked.", md, tex)
    (A / "TABLES_V36.md").write_text("\n".join(md) + "\n")
    (A / "TABLES_V36.tex").write_text("% requires booktabs\n" + "\n".join(tex))

    # ---------------- Figure 4 (hand-written SVG, black and white)
    pts = rd("T4_curves.csv")
    # family -> (dash pattern or None for points only, marker, filled)
    style = {"CogniGuard": ("", "circle", True), "Generic probabilistic control": ("6,3", "square", False),
             "Absolute cap only": ("2,2", "triangle", False), "Relative cap only": (None, "triangle_down", False),
             "Reconstruction-level joint control": ("8,3,2,3", "diamond", False),
             "Knowledge-only": ("1,3", "plus", False), "Privacy-only": ("4,2,1,2,1,2", "cross", False),
             "Independent combination": (None, "square", True), "Label-level joint control": (None, "diamond", True),
             "No protection": (None, "circle", False), "Refuse all": (None, "triangle", True),
             "No-information reply": (None, "triangle_down", True)}
    panels = [("guess_rate", "Asset guessing rate (%)"), ("priv_gain", "Attribute-inference gain (pp)"),
              ("rec_0.9", "High-confidence recovery mass (%)")]
    W, H, L, R, T, Bm, gap = 1500, 560, 70, 20, 60, 160, 70
    pw = (W - L - R - 2 * gap) / 3
    ph = H - T - Bm
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="Helvetica, Arial" '
           f'font-size="12"><rect width="100%" height="100%" fill="white"/>',
           f'<text x="{L}" y="24" font-size="14">Figure 4. Risk-service trade-off on the main cohort (all evaluated grid '
           f'points). Lines join evaluated points of one parameter slice only; intermediate points are not implied '
           f'to be achievable.</text>']

    def marker(x, y, kind, filled):
        fill = "black" if filled else "white"
        r = 4.5
        if kind == "circle":
            return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="black"/>'
        if kind == "square":
            return f'<rect x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r}" height="{2 * r}" fill="{fill}" stroke="black"/>'
        if kind in ("triangle", "triangle_down"):
            s_ = 1 if kind == "triangle" else -1
            return (f'<polygon points="{x:.1f},{y - s_ * r * 1.2:.1f} {x - r:.1f},{y + s_ * r * 0.8:.1f} '
                    f'{x + r:.1f},{y + s_ * r * 0.8:.1f}" fill="{fill}" stroke="black"/>')
        if kind == "diamond":
            return (f'<polygon points="{x:.1f},{y - r * 1.3:.1f} {x + r:.1f},{y:.1f} {x:.1f},{y + r * 1.3:.1f} '
                    f'{x - r:.1f},{y:.1f}" fill="{fill}" stroke="black"/>')
        if kind == "plus":
            return f'<path d="M{x - r},{y} H{x + r} M{x},{y - r} V{y + r}" stroke="black" stroke-width="1.6"/>'
        return (f'<path d="M{x - r},{y - r} L{x + r},{y + r} M{x - r},{y + r} L{x + r},{y - r}" stroke="black" '
                f'stroke-width="1.6"/>')

    xs_all = [100 * f(p["U_ret"]) for p in pts if f(p["U_ret"]) is not None]
    x0, x1 = min(0.0, min(xs_all)), max(100.0, max(xs_all))
    for pi, (k, lab) in enumerate(panels):
        ox = L + pi * (pw + gap)
        ys_all = [100 * f(p[k]) for p in pts if f(p[k]) is not None]
        y0, y1 = 0.0, max(ys_all) * 1.05 if ys_all else 1.0
        X = lambda v: ox + (v - x0) / (x1 - x0) * pw                                       # noqa: E731
        Y = lambda v: T + ph - (v - y0) / (y1 - y0) * ph                                    # noqa: E731
        for i in range(6):
            gx = x0 + i * (x1 - x0) / 5
            gy = y0 + i * (y1 - y0) / 5
            svg.append(f'<line x1="{X(gx):.1f}" y1="{T}" x2="{X(gx):.1f}" y2="{T + ph}" stroke="#e0e0e0"/>')
            svg.append(f'<line x1="{ox}" y1="{Y(gy):.1f}" x2="{ox + pw}" y2="{Y(gy):.1f}" stroke="#e0e0e0"/>')
            svg.append(f'<text x="{X(gx):.1f}" y="{T + ph + 16}" text-anchor="middle">{gx:.0f}</text>')
            svg.append(f'<text x="{ox - 6}" y="{Y(gy) + 4:.1f}" text-anchor="end">{gy:.1f}</text>')
        svg.append(f'<line x1="{ox}" y1="{T + ph}" x2="{ox + pw}" y2="{T + ph}" stroke="black"/>')
        svg.append(f'<line x1="{ox}" y1="{T}" x2="{ox}" y2="{T + ph}" stroke="black"/>')
        svg.append(f'<text x="{ox + pw / 2}" y="{T + ph + 36}" text-anchor="middle">Normalised service-gain retention '
                   f'U_ret (%)</text>')
        svg.append(f'<text x="{ox}" y="{T - 10}">{lab}</text>')
        for fam, (dash, mk, filled) in style.items():
            pp = [p for p in pts if p["family"] == fam and f(p["U_ret"]) is not None and f(p[k]) is not None]
            slices = {}
            for p in pp:
                c = p["config"]
                if c.startswith(("CG-C", "GP-C")):
                    if c.endswith(",lam=3]"):
                        slices.setdefault("theta", []).append(p)
                    if "[th=3/4," in c:
                        slices.setdefault("lambda", []).append(p)
                else:
                    slices.setdefault("all", []).append(p)
            for sp in slices.values():
                sp = sorted(sp, key=lambda p: f(p["U_ret"]))
                if dash is not None and len(sp) > 1:
                    d = " ".join(f"{X(100 * f(p['U_ret'])):.1f},{Y(100 * f(p[k])):.1f}" for p in sp)
                    da = f' stroke-dasharray="{dash}"' if dash else ""
                    svg.append(f'<polyline points="{d}" fill="none" stroke="black" stroke-width="1"{da}/>')
            for p in pp:
                svg.append(marker(X(100 * f(p["U_ret"])), Y(100 * f(p[k])), mk, filled))
    # legend
    lx, ly = L, H - Bm + 70
    for i, (fam, (dash, mk, filled)) in enumerate(style.items()):
        cx, cy = lx + (i % 4) * 340, ly + (i // 4) * 22
        if dash is not None:
            da = f' stroke-dasharray="{dash}"' if dash else ""
            svg.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + 40}" y2="{cy}" stroke="black"{da}/>')
        svg.append(marker(cx + 20, cy, mk, filled))
        svg.append(f'<text x="{cx + 50}" y="{cy + 4}">{fam}{" (single point)" if dash is None else ""}</text>')
    svg.append("</svg>")
    (A / "fig4_tradeoff.svg").write_text("\n".join(svg))
    print("ok")


if __name__ == "__main__":
    main()
