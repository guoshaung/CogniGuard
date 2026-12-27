"""V43-S paper-candidate figures (pure SVG, no plotting library).  Reads only the analysis CSVs:
  results/analysis/{eps_dense.csv, survival_traj.csv, radius_dense.csv, rho_dense.csv, tradeoff_points_eps0.1.csv}
  ../results/analysis/fig_ab.csv  (frozen V43 formal: GP-C / R-GP-C at the 7 original eps points, pi_true)
Writes results/figures/fig1_risk_vs_eps.svg, fig2_survival_eps0.1.svg, fig3_tradeoff_eps0.1.svg.
Marks = sampled points only; bands = seed-level 95% bootstrap CI; no smoothing or interpolation
(survival curves are exact step functions on the delta grid)."""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE / "results" / "analysis"
OUT = HERE / "results" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
# Okabe-Ito (colour-blind safe); identity also carried by dash pattern / marker shape and the legend
COL = {"Oracle": "#000000", "GP-C": "#999999", "CG-C": "#0072B2", "R-GP-C": "#E69F00", "R-CG-C": "#D55E00",
       "UM-CG-C": "#009E73", "rand": "#009E73"}
DASH = {"Oracle": "2,3", "GP-C": "6,3", "R-GP-C": "6,3"}
FONT = 'font-family="Helvetica, Arial, sans-serif"'


def rd(p):
    with open(p) as fh:
        return list(csv.DictReader(fh))


class Panel:
    def __init__(self, x, y, w, h, xr, yr, xlab, ylab, title, xt=None, yt=None, fmt="{:g}"):
        self.x, self.y, self.w, self.h, self.xr, self.yr = x, y, w, h, xr, yr
        self.o = []
        X0, X1 = xr
        Y0, Y1 = yr
        xt = xt or [X0 + (X1 - X0) * i / 4 for i in range(5)]
        yt = yt or [Y0 + (Y1 - Y0) * i / 4 for i in range(5)]
        for v in yt:
            self.o.append(f'<line x1="{x}" y1="{self.Y(v):.1f}" x2="{x+w}" y2="{self.Y(v):.1f}" stroke="#e6e6e6"/>')
            self.o.append(f'<text x="{x-5}" y="{self.Y(v)+3.5:.1f}" text-anchor="end" fill="#555">{v:.2f}</text>')
        for v in xt:
            self.o.append(f'<text x="{self.X(v):.1f}" y="{y+h+14}" text-anchor="middle" fill="#555">{fmt.format(v)}</text>')
        self.o += [f'<line x1="{x}" y1="{y+h}" x2="{x+w}" y2="{y+h}" stroke="#888"/>',
                   f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y+h}" stroke="#888"/>',
                   f'<text x="{x+w/2}" y="{y+h+32}" text-anchor="middle" fill="#222">{xlab}</text>',
                   f'<text x="{x-40}" y="{y+h/2}" transform="rotate(-90 {x-40} {y+h/2})" text-anchor="middle" '
                   f'fill="#222">{ylab}</text>',
                   f'<text x="{x}" y="{y-8}" font-weight="bold" fill="#222">{title}</text>']

    def X(self, v):
        return self.x + (v - self.xr[0]) / (self.xr[1] - self.xr[0]) * self.w

    def Y(self, v):
        return self.y + (1 - (v - self.yr[0]) / (self.yr[1] - self.yr[0])) * self.h

    def band(self, pts, col):
        if not pts:
            return
        up = " ".join(f"{self.X(x):.1f},{self.Y(h):.1f}" for x, _, _, h in pts)
        dn = " ".join(f"{self.X(x):.1f},{self.Y(l):.1f}" for x, _, l, _ in reversed(pts))
        self.o.append(f'<polygon points="{up} {dn}" fill="{col}" fill-opacity="0.14" stroke="none"/>')

    def line(self, pts, col, dash=None, step=False, width=1.8):
        if step:
            pp = []
            for j, (x, y, *_) in enumerate(pts):
                if j:
                    pp.append(f"{self.X(x):.1f},{self.Y(pts[j-1][1]):.1f}")
                pp.append(f"{self.X(x):.1f},{self.Y(y):.1f}")
        else:
            pp = [f"{self.X(x):.1f},{self.Y(y):.1f}" for x, y, *_ in pts]
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'<polyline fill="none" stroke="{col}" stroke-width="{width}"{da} points="{" ".join(pp)}"/>')

    def marks(self, pts, col, shape="o", r=2.4, hollow=False):
        for x, y, *_ in pts:
            fill = "#fff" if hollow else col
            if shape == "o":
                self.o.append(f'<circle cx="{self.X(x):.1f}" cy="{self.Y(y):.1f}" r="{r}" fill="{fill}" stroke="{col}" '
                              f'stroke-width="1.2"/>')
            elif shape == "s":
                self.o.append(f'<rect x="{self.X(x)-r:.1f}" y="{self.Y(y)-r:.1f}" width="{2*r}" height="{2*r}" '
                              f'fill="{fill}" stroke="{col}" stroke-width="1.2"/>')
            else:  # triangle
                X, Y = self.X(x), self.Y(y)
                self.o.append(f'<polygon points="{X:.1f},{Y-r-1:.1f} {X-r-1:.1f},{Y+r:.1f} {X+r+1:.1f},{Y+r:.1f}" '
                              f'fill="{fill}" stroke="{col}" stroke-width="1.2"/>')

    def errbar(self, x, y, lo, hi, col):
        self.o.append(f'<line x1="{self.X(x):.1f}" y1="{self.Y(lo):.1f}" x2="{self.X(x):.1f}" y2="{self.Y(hi):.1f}" '
                      f'stroke="{col}" stroke-width="1.2"/>')

    def text(self, x, y, s, col="#222", anchor="start", dx=0, dy=0):
        self.o.append(f'<text x="{self.X(x)+dx:.1f}" y="{self.Y(y)+dy:.1f}" text-anchor="{anchor}" fill="{col}">{s}</text>')


def legend(items, x, y, cols=1, dx=190):
    o = []
    for i, (name, col, dash, shape) in enumerate(items):
        cx, cy = x + (i % cols) * dx, y + (i // cols) * 16
        da = f' stroke-dasharray="{dash}"' if dash else ""
        o.append(f'<line x1="{cx}" y1="{cy}" x2="{cx+22}" y2="{cy}" stroke="{col}" stroke-width="2"{da}/>')
        if shape == "o":
            o.append(f'<circle cx="{cx+11}" cy="{cy}" r="2.6" fill="{col}"/>')
        elif shape == "o_h":
            o.append(f'<circle cx="{cx+11}" cy="{cy}" r="3" fill="#fff" stroke="{col}" stroke-width="1.2"/>')
        elif shape == "s":
            o.append(f'<rect x="{cx+8.5}" y="{cy-2.5}" width="5" height="5" fill="{col}"/>')
        o.append(f'<text x="{cx+28}" y="{cy+4}" fill="#222">{name}</text>')
    return o


def write(path, W, H, body, title):
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {FONT} '
         f'font-size="11">', f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="16" y="20" font-size="13" font-weight="bold" fill="#111">{title}</text>'] + body + ["</svg>"]
    path.write_text("\n".join(s))


# ------------------------------------------------------------------ Figure 1: risk vs actual prior bias
def fig1():
    rows = rd(A / "eps_dense.csv")
    v43 = rd(HERE.parent / "results" / "analysis" / "fig_ab.csv")
    mets = (("joint_mass_gt_0.01", "(a) joint risk"), ("priv_mass_gt_0.01", "(b) privacy"),
            ("cap_mass_gt_0.01", "(c) knowledge asset cap"))
    body = []
    ymax = 0.7
    for i, (met, ttl) in enumerate(mets):
        P = Panel(70 + i * 290, 50, 230, 200, (0, 0.2), (0, ymax), "actual bias TV(π_ref, π_true)",
                  "violating trajectory mass (excess > 0.01)" if i == 0 else "", ttl,
                  xt=[0, 0.05, 0.1, 0.15, 0.2], yt=[0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7])
        for m, shape in (("CG-C", "o"), ("UM-CG-C", "s"), ("R-CG-C", "t"), ("Oracle", "o")):
            pts = sorted((float(r["eps_value"]), float(r["mean"]), float(r["lo"]), float(r["hi"]))
                         for r in rows if r["method"] == m and r["metric"] == met)
            P.band(pts, COL[m])
            P.line(pts, COL[m], DASH.get(m))
            P.marks(pts, COL[m], shape, r=2.0)
        for m in ("GP-C", "R-GP-C"):   # frozen V43 formal results, 7 eps points, reused (not re-run)
            pts = sorted((float(r["eps_value"]), float(r["mean"]), float(r["lo"]), float(r["hi"]))
                         for r in v43 if r["eval"] == "true" and r["method"] == m and r["metric"] == met)
            P.marks(pts, COL[m], "o", r=3.4, hollow=True)
        body += P.o
    body += legend([("CG-C", COL["CG-C"], None, "o"), ("UM-CG-C (utility-matched random refusal)", COL["UM-CG-C"], None, "s"),
                    ("R-CG-C, r = 0.1", COL["R-CG-C"], None, None), ("Oracle (plans with π_true)", COL["Oracle"], DASH["Oracle"], None),
                    ("GP-C (V43 formal, 7 pts)", COL["GP-C"], "0,100", "o_h"),
                    ("R-GP-C r = 0.1 (V43 formal, 7 pts)", COL["R-GP-C"], "0,100", "o_h")], 70, 312, cols=3, dx=290)
    write(OUT / "fig1_risk_vs_eps.svg", 940, 350, body,
          "Risk vs actual prior bias (26 points; π_true evaluation; seed-level 95% CI, n = 200 seeds)")


# ------------------------------------------------------------------ Figure 2: excess-magnitude survival at eps=0.1
def fig2():
    rows = rd(A / "survival_traj.csv")
    by = defaultdict(list)
    for r in rows:
        by[(r["curve"], r["metric"])].append((float(r["delta"]), float(r["mean"]), float(r["lo"]), float(r["hi"])))
    um = next(c for c, _ in by if c.startswith("UM-CG-C"))
    curves = (("CG-C", "CG-C", None), ("GP-C", "GP-C", DASH["GP-C"]), (um, "UM-CG-C", None),
              ("R-CG-C r=1/10", "R-CG-C", None), ("R-GP-C r=1/10", "R-GP-C", DASH["R-GP-C"]),
              ("Oracle", "Oracle", DASH["Oracle"]))
    body = []
    for i, (met, ttl) in enumerate((("joint", "(a) joint"), ("priv", "(b) privacy"), ("cap", "(c) knowledge asset cap"))):
        P = Panel(70 + i * 290, 50, 230, 200, (0, 0.2), (0, 1), "excess magnitude δ",
                  "trajectory mass with worst excess > δ" if i == 0 else "", ttl, xt=[0, 0.05, 0.1, 0.15, 0.2])
        for lab, key, da in curves:
            pts = sorted(p for p in by[(lab, met)] if p[0] <= 0.2 + 1e-9)
            P.band(pts, COL[key])
            P.line(pts, COL[key], da, step=True)
        body += P.o
    body += legend([("CG-C", COL["CG-C"], None, None), ("GP-C", COL["GP-C"], DASH["GP-C"], None),
                    (f"UM-CG-C ({um.split(' ')[1]})", COL["UM-CG-C"], None, None),
                    ("R-CG-C, r = 0.1", COL["R-CG-C"], None, None), ("R-GP-C, r = 0.1", COL["R-GP-C"], DASH["R-GP-C"], None),
                    ("Oracle", COL["Oracle"], DASH["Oracle"], None)], 70, 312, cols=3, dx=290)
    write(OUT / "fig2_survival_eps0.1.svg", 940, 350, body,
          "Excess-magnitude survival at ε = 0.1 (per-trajectory worst excess; step functions; seed-level 95% CI)")


# ------------------------------------------------------------------ Figure 3: safety-utility trade-off at eps=0.1
def fig3():
    rr = rd(A / "radius_dense.csv")
    ro = rd(A / "rho_dense.csv")
    pt = {r["method"]: r for r in rd(A / "tradeoff_points_eps0.1.csv")}
    f = lambda r, k: float(r[k])
    J = "joint_mass_gt_0.01"
    body = []
    P = Panel(80, 50, 420, 300, (0.35, 0.75), (0, 0.6), "service utility U under π_true",
              "joint risk (violating trajectory mass, excess > 0.01)", "(a) trade-off curves",
              xt=[0.35, 0.45, 0.55, 0.65, 0.75])
    # random refusal: every rho point with its CI bar
    pts = sorted(((f(r, "U_mean"), f(r, J), f(r, J + "_lo"), f(r, J + "_hi"), f(r, "rho_value")) for r in ro),
                 key=lambda p: p[4])
    P.line(pts, COL["rand"])
    for x, y, lo, hi, _ in pts:
        P.errbar(x, y, lo, hi, COL["rand"])
    P.marks(pts, COL["rand"], "s", r=2.2)
    # R-CG-C: r = 0 -> smallest r drawn dashed (discontinuity, nothing in between exists);
    # CI bars only at r = 1/10000, 1/10, 1/5 to avoid overplotting (all CIs are in radius_dense.csv)
    pts = sorted(((f(r, "U_mean"), f(r, J), f(r, J + "_lo"), f(r, J + "_hi"), f(r, "r_value"), r["r"]) for r in rr),
                 key=lambda p: p[4])
    P.line(pts[:2], COL["R-CG-C"], "5,4")
    P.line(pts[1:], COL["R-CG-C"])
    for x, y, lo, hi, _, lab in pts:
        if lab in ("0", "1/10000", "1/10", "1/5"):
            P.errbar(x, y, lo, hi, COL["R-CG-C"])
    P.marks(pts, COL["R-CG-C"], "t", r=2.2)
    mx, my = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
    P.text(mx, my, "jump as r → 0+", COL["R-CG-C"], dx=8, dy=10)
    cg = next(r for r in rr if r["r"] == "0")
    P.text(f(cg, "U_mean"), f(cg, J), "CG-C (r = ρ = 0)", dx=-6, dy=-8, anchor="end")
    rmin = min((r for r in rr if r["r"] != "0"), key=lambda r: float(r["r_value"]))
    P.text(f(rmin, "U_mean"), f(rmin, J), f"r = {rmin['r']}", COL["R-CG-C"], dx=-8, dy=-10, anchor="end")
    rmax = max(rr, key=lambda r: float(r["r_value"]))
    P.text(f(rmax, "U_mean"), f(rmax, J), f"r = {rmax['r']}", COL["R-CG-C"], dx=-6, dy=14, anchor="end")
    romax = max(ro, key=lambda r: float(r["rho_value"]))
    P.text(f(romax, "U_mean"), f(romax, J), f"ρ = {romax['rho']}", COL["rand"], dx=6, dy=4)
    for m, col in (("GP-C", COL["GP-C"]), ("R-GP-C", COL["R-GP-C"])):
        p = pt[m]
        P.marks([(f(p, "U_mean"), f(p, J))], col, "o", r=3.6, hollow=True)
    po = pt["Oracle"]
    P.marks([(f(po, "U_mean"), f(po, J))], COL["Oracle"], "o", r=3.2)
    P.text(f(po, "U_mean"), f(po, J), "Oracle (π_true known)", "#222", dx=-6, dy=-8, anchor="end")
    body += P.o
    # (b) utility vs radius near 0 (linear axis, r <= 0.025)
    Q = Panel(590, 50, 300, 300, (0, 0.025), (0, 0.8), "robust radius r (ε = 0.1)", "value", "(b) near r = 0",
              xt=[0, 0.005, 0.01, 0.015, 0.02, 0.025], fmt="{:g}")
    sel = sorted((r for r in rr if float(r["r_value"]) <= 0.025 + 1e-12), key=lambda r: float(r["r_value"]))
    for k, col, shape in (("U_mean", COL["CG-C"], "o"), (J, COL["R-CG-C"], "t")):
        pts = [(f(r, "r_value"), f(r, k), f(r, k + "_lo"), f(r, k + "_hi")) for r in sel]
        Q.band(pts, col)
        Q.line(pts, col)
        Q.marks(pts, col, shape, r=2.2)
    c0 = sel[0]
    Q.text(0, f(c0, "U_mean"), "r = 0 (CG-C)", "#222", dx=8, dy=4)
    Q.text(0, f(c0, J), "r = 0 (CG-C)", "#222", dx=8, dy=4)
    body += Q.o
    body += legend([("R-CG-C, radius r = 0 … 0.2 (CI bars at r = 0, 1/10000, 1/10, 1/5)", COL["R-CG-C"], None, None),
                    ("CG-C + state-independent random refusal, ρ = 0 … 0.4", COL["rand"], None, "s"),
                    ("GP-C / R-GP-C (r = 0.1), hollow", "#999999", "0,100", "o_h")], 80, 405, cols=1)
    body += legend([("utility U", COL["CG-C"], None, "o"), ("joint risk", COL["R-CG-C"], None, None)], 590, 405, cols=1)
    write(OUT / "fig3_tradeoff_eps0.1.svg", 940, 460, body,
          "Safety–utility trade-off at ε = 0.1 (π_true evaluation; seed-level 95% CI, n = 200 seeds)")


if __name__ == "__main__":
    fig1()
    fig2()
    fig3()
    print("written:", sorted(p.name for p in OUT.iterdir()))
