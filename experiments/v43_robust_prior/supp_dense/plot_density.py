"""V43-S seed-level distribution figures (written after the results; not frozen; exploratory presentation only).

Unit = seed (tau-averaged, as in analyze_dense.py).  Densities are Gaussian KDE (Silverman bandwidth, reflected at
the [0, 1] bounds so no mass leaks outside the feasible range); this IS smoothing, unlike fig1-3, so every panel
also draws the raw seed values as a rug, and the per-seed values are written to seed_values_density.csv.
Usage: python plot_density.py [zh|en] [light|dark]   (default zh light)
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUN = HERE / "results" / "runs"
OUT = HERE / "results" / "figures"
AOUT = HERE / "results" / "analysis"
LANG = sys.argv[1] if len(sys.argv) > 1 else "zh"
THEME = sys.argv[2] if len(sys.argv) > 2 else "light"
SUF = LANG + ("_dark" if THEME == "dark" else "")
TH = ({"bg": "#2E3240", "grid": "#474C5A", "grid2": "#3D4250", "tick": "#C8CBD3", "frame": "#9AA0AC",
       "ink": "#E8E9ED", "title": "#F2F3F5", "ref": "#B0B5C0", "muted": "#9AA0AC", "fill": 0.45}
      if THEME == "dark" else
      {"bg": "white", "grid": "#e6e6e6", "grid2": "#f0f0f0", "tick": "#444", "frame": "#999",
       "ink": "#222", "title": "#111", "ref": "#555", "muted": "#888", "fill": 0.28})
J, U = "joint_mass_gt_0.01", "U_mean"

COL = ({"CG-C": "#9C8CFF", "UM-CG-C": "#4FD1A5", "R-CG-C": "#FF7B72", "Oracle": "#F2F3F5"} if THEME == "dark" else
       {"CG-C": "#0072B2", "UM-CG-C": "#009E73", "R-CG-C": "#D55E00", "Oracle": "#000000"})
T = {
    "zh": {"CG-C": "CG-C（无稳健）", "UM-CG-C": "随机拒答（效用匹配）", "R-CG-C": "R-CG-C（r = 0.1）",
           "Oracle": "Oracle（已知 π_true）", "dens": "概率密度", "U": "服务效用 U", "J": "联合风险（越界轨迹质量）",
           "pu": "(a) 效用，ε = 0.1", "pj": "({}) 联合风险，ε = {}", "lower": "R-CG-C 低于随机拒答：{}/{} 个种子", "zero": "风险恰为 0 的种子：", "cap": "峰值 {:.1f}，已截顶",
           "t4": "种子层面分布（每点为一个种子的 τ 均值；高斯核密度，边界反射；底部短线为原始种子值）",
           "dU": "效用差 ΔU", "dJ": "联合风险差 ΔJ", "s1": "(a) R-CG-C − CG-C", "s2": "(b) R-CG-C − 随机拒答",
           "t5": "ε = 0.1 逐种子配对差（n = {} 个种子；每点一个种子）", "q": "风险降 {}　持平 {}　升 {}"},
    "en": {"CG-C": "CG-C (non-robust)", "UM-CG-C": "random refusal (utility-matched)", "R-CG-C": "R-CG-C (r = 0.1)",
           "Oracle": "Oracle (π_true known)", "dens": "density", "U": "service utility U",
           "J": "joint risk (violating trajectory mass)", "pu": "(a) utility, ε = 0.1",
           "pj": "({}) joint risk, ε = {}", "lower": "R-CG-C below random refusal: {}/{} seeds", "zero": "seeds with risk exactly 0:", "cap": "peak {:.1f}, truncated",
           "t4": "Seed-level distributions (one value per seed, τ-averaged; Gaussian KDE, reflected at bounds; rug = raw seeds)",
           "dU": "utility difference ΔU", "dJ": "joint-risk difference ΔJ", "s1": "(a) R-CG-C − CG-C",
           "s2": "(b) R-CG-C − random refusal", "t5": "Per-seed paired differences at ε = 0.1 (n = {} seeds; one dot per seed)",
           "q": "risk lower {}  equal {}  higher {}"},
}[LANG]
FONT = ("'PingFang SC','Hiragino Sans GB','Heiti SC',sans-serif" if LANG == "zh"
        else "Helvetica, Arial, sans-serif")


# ------------------------------------------------------------------ data (same seed-level rule as analyze_dense.py)
def load(job):
    for w in range(4):
        p = RUN / job / f"units_w{w}.jsonl"
        if p.exists():
            for l in open(p):
                r = json.loads(l)
                if "setting" in r and not r.get("error"):
                    yield r


CELLS = {("1/10", "CG-C"): ("radius", "1/10", "CG-C", None), ("1/10", "R-CG-C"): ("radius", "1/10", "R-CG-C", "1/10"),
         ("1/10", "UM-CG-C"): ("radius", "1/10", "UM-CG-C", None), ("1/10", "Oracle"): ("radius", "any", "Oracle", None)}
for e in ("1/20", "1/5"):
    for m, rr in (("CG-C", None), ("R-CG-C", "1/10"), ("UM-CG-C", None)):
        CELLS[(e, m)] = ("eps", e, m, rr)

tmp = defaultdict(lambda: defaultdict(list))
want = {v: k for k, v in CELLS.items()}
for job in ("radius", "eps"):
    for r in load(job):
        k = want.get((job, r["eps"], r["method"], r["r"]))
        if k:
            tmp[k][r["seed"]].append((r["true"][U], r["true"][J]))
SV = {k: {s: tuple(np.mean(v, axis=0)) for s, v in d.items() if len(v) == 2} for k, d in tmp.items()}

with open(AOUT / "seed_values_density.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["eps", "method", "seed", "U_mean", "joint_mass_gt_0.01"])
    for (e, m), d in sorted(SV.items()):
        for s, (u, j) in sorted(d.items()):
            w.writerow([e, m, s, repr(float(u)), repr(float(j))])


def kde(x, grid, lo=0.0, hi=1.0):
    x = np.asarray(x, float)
    n = len(x)
    sd = x.std(ddof=1)
    iqr = np.subtract(*np.percentile(x, [75, 25]))
    h = 0.9 * min(sd, iqr / 1.34 if iqr > 0 else sd) * n ** -0.2
    h = max(h, 1e-3)
    f = np.zeros_like(grid)
    for c in (x, 2 * lo - x, 2 * hi - x):
        f += np.exp(-0.5 * ((grid[:, None] - c[None, :]) / h) ** 2).sum(1)
    f /= n * h * np.sqrt(2 * np.pi)
    f[(grid < lo) | (grid > hi)] = 0
    return f, h


# ------------------------------------------------------------------ minimal SVG panel
class Panel:
    def __init__(self, x, y, w, h, xr, yr, xlab, ylab, title, xt, yt):
        self.x, self.y, self.w, self.h, self.xr, self.yr, self.o = x, y, w, h, xr, yr, []
        o = self.o
        for v in yt:
            o.append(f'<line x1="{x}" x2="{x+w}" y1="{self.Y(v):.1f}" y2="{self.Y(v):.1f}" stroke="{TH["grid"]}"/>')
            o.append(f'<text x="{x-6}" y="{self.Y(v)+4:.1f}" text-anchor="end" fill="{TH["tick"]}">{v:g}</text>')
        for v in xt:
            o.append(f'<line x1="{self.X(v):.1f}" x2="{self.X(v):.1f}" y1="{y}" y2="{y+h}" stroke="{TH["grid2"]}"/>')
            o.append(f'<text x="{self.X(v):.1f}" y="{y+h+15}" text-anchor="middle" fill="{TH["tick"]}">{v:g}</text>')
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{TH["frame"]}"/>')
        o.append(f'<text x="{x+w/2}" y="{y+h+34}" text-anchor="middle" font-size="12" fill="{TH["ink"]}">{xlab}</text>')
        if ylab:
            o.append(f'<text transform="translate({x-38},{y+h/2}) rotate(-90)" text-anchor="middle" font-size="12" '
                     f'fill="{TH["ink"]}">{ylab}</text>')
        o.append(f'<text x="{x}" y="{y-8}" font-weight="bold" fill="{TH["ink"]}">{title}</text>')

    def X(self, v):
        return self.x + (v - self.xr[0]) / (self.xr[1] - self.xr[0]) * self.w

    def Y(self, v):
        return self.y + self.h - (v - self.yr[0]) / (self.yr[1] - self.yr[0]) * self.h

    def density(self, grid, f, col, fill=True, dash=None):
        m = (grid >= self.xr[0]) & (grid <= self.xr[1])
        pts = " ".join(f"{self.X(a):.1f},{self.Y(min(b, self.yr[1])):.1f}" for a, b in zip(grid[m], f[m]))
        if fill:
            g = grid[m]
            self.o.append(f'<polygon points="{self.X(g[0]):.1f},{self.Y(0):.1f} {pts} {self.X(g[-1]):.1f},{self.Y(0):.1f}" '
                          f'fill="{col}" fill-opacity="{TH["fill"]}" stroke="none"/>')
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="1.8"{d}/>')

    def rug(self, x, col, k):
        y0 = self.Y(0) - 3 - 6 * k
        for v in x:
            if self.xr[0] <= v <= self.xr[1]:
                self.o.append(f'<line x1="{self.X(v):.1f}" x2="{self.X(v):.1f}" y1="{y0:.1f}" y2="{y0-5:.1f}" '
                              f'stroke="{col}" stroke-opacity="0.45" stroke-width="0.8"/>')

    def text(self, x, y, s, col=None, anchor="start", size=11):
        col = col or TH["ink"]
        self.o.append(f'<text x="{self.X(x):.1f}" y="{self.Y(y):.1f}" text-anchor="{anchor}" font-size="{size}" '
                      f'fill="{col}" stroke="{TH["bg"]}" stroke-width="3" paint-order="stroke">{s}</text>')


def legend(items, x, y, dx):
    o = []
    for i, (lab, col, dash) in enumerate(items):
        xx = x + i * dx
        d = f' stroke-dasharray="{dash}"' if dash else ""
        if dash is None:
            o.append(f'<rect x="{xx}" y="{y-8}" width="22" height="10" fill="{col}" fill-opacity="{TH["fill"]}" stroke="{col}"/>')
        else:
            o.append(f'<line x1="{xx}" x2="{xx+22}" y1="{y-3}" y2="{y-3}" stroke="{col}" stroke-width="1.8"{d}/>')
        o.append(f'<text x="{xx+28}" y="{y+1}" fill="{TH["ink"]}">{lab}</text>')
    return o


def write(name, W, H, body, title):
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
         f'font-family="{FONT}" font-size="11">\n<rect width="{W}" height="{H}" fill="{TH["bg"]}"/>\n'
         f'<text x="20" y="22" font-size="13" font-weight="bold" fill="{TH["title"]}">{title}</text>\n' + "\n".join(body) + "\n</svg>\n")
    (OUT / name).write_text(s, encoding="utf-8")


# ------------------------------------------------------------------ Figure 4: seed-level densities (2 x 2)
def fig4():
    body, bw = [], {}
    grid = np.linspace(0, 1, 801)
    panels = [("U", "1/10", T["pu"]), ("J", "1/20", T["pj"].format("b", 0.05)),
              ("J", "1/10", T["pj"].format("c", 0.1)), ("J", "1/5", T["pj"].format("d", 0.2))]
    PW, PH = 380, 210
    for i, (what, e, ttl) in enumerate(panels):
        x0, y0 = 75 + (i % 2) * (PW + 90), 55 + (i // 2) * (PH + 85)
        idx = 0 if what == "U" else 1
        meths = ["CG-C", "UM-CG-C", "R-CG-C"] + (["Oracle"] if what == "U" else [])
        curves = {}
        for m in meths:
            xs = np.array([v[idx] for v in SV[(e, m)].values()])
            curves[m], bw[(e, m, what)] = kde(xs, grid)
            curves[m] = (curves[m], xs)
        peaks = sorted(c[0].max() for c in curves.values())
        ymax = peaks[-1] if peaks[-1] <= 2.5 * peaks[-2] else 2.5 * peaks[-2]
        top = float(np.ceil(ymax * 1.1))
        xr = (0.3, 1.0) if what == "U" else (0.0, 1.0)
        xt = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0] if what == "U" else [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
        step = 1 if top <= 6 else 2
        P = Panel(x0, y0, PW, PH, xr, (0, top), T["U"] if what == "U" else T["J"],
                  T["dens"] if i % 2 == 0 else "", ttl, xt, list(range(0, int(top) + 1, step)))
        for k, m in enumerate(meths):
            f, xs = curves[m]
            P.density(grid, f, COL[m], fill=(m != "Oracle"), dash="2,3" if m == "Oracle" else None)
            if m != "Oracle":
                P.rug(xs, COL[m], k)
        if what == "J":
            um, rc = SV[(e, "UM-CG-C")], SV[(e, "R-CG-C")]
            ss = sorted(set(um) & set(rc))
            nl = sum(1 for s in ss if rc[s][1] < um[s][1] - 1e-12)
            P.text(xr[1] - 0.015, top * 0.88, T["lower"].format(nl, len(ss)), TH["ink"], "end")
            P.text(xr[1] - 0.015, top * 0.76, T["zero"], TH["ink"], "end")
            for k, m in enumerate(("R-CG-C", "UM-CG-C", "CG-C")):
                v = SV[(e, m)]
                nz = sum(1 for a in v.values() if a[1] == 0)
                P.text(xr[1] - 0.015, top * (0.66 - 0.1 * k), f"{T[m].split('（')[0].split(' (')[0]}  {nz}/{len(v)}",
                       COL[m], "end")
            pk = max(curves[m][0].max() for m in meths)
            if pk > top:
                P.text(0.035, top * 0.93, T["cap"].format(pk), COL["R-CG-C"])
        body += P.o
    body += legend([(T["CG-C"], COL["CG-C"], None), (T["UM-CG-C"], COL["UM-CG-C"], None),
                    (T["R-CG-C"], COL["R-CG-C"], None), (T["Oracle"], COL["Oracle"], "2,3")], 75, 650, 205)
    write(f"fig4_seed_density_{SUF}.svg", 1000, 670, body, T["t4"])
    return bw


# ------------------------------------------------------------------ Figure 5: per-seed paired differences at eps = 0.1
def fig5():
    body = []
    rc = SV[("1/10", "R-CG-C")]
    pairs = [("CG-C", T["s1"]), ("UM-CG-C", T["s2"])]
    n = 0
    for i, (ref, ttl) in enumerate(pairs):
        b = SV[("1/10", ref)]
        ss = sorted(set(rc) & set(b))
        n = len(ss)
        dU = np.array([rc[s][0] - b[s][0] for s in ss])
        dJ = np.array([rc[s][1] - b[s][1] for s in ss])
        P = Panel(80 + i * 470, 55, 380, 330, (-0.5, 0.25), (-1.05, 0.5), T["dU"], T["dJ"] if i == 0 else "", ttl,
                  [-0.5, -0.4, -0.3, -0.2, -0.1, 0, 0.1, 0.2], [-1, -0.8, -0.6, -0.4, -0.2, 0, 0.2, 0.4])
        P.o.append(f'<line x1="{P.X(0):.1f}" x2="{P.X(0):.1f}" y1="{P.y}" y2="{P.y+P.h}" stroke="{TH["ref"]}" stroke-dasharray="4,3"/>')
        P.o.append(f'<line x1="{P.x}" x2="{P.x+P.w}" y1="{P.Y(0):.1f}" y2="{P.Y(0):.1f}" stroke="{TH["ref"]}" stroke-dasharray="4,3"/>')
        for u, j in zip(dU, dJ):
            P.o.append(f'<circle cx="{P.X(np.clip(u, -0.5, 0.25)):.1f}" cy="{P.Y(np.clip(j, -1.05, 0.5)):.1f}" r="3" '
                       f'fill="{COL["R-CG-C"]}" fill-opacity="{0.8 if THEME == "dark" else 0.45}" stroke="{TH["bg"]}" stroke-width="0.6"/>')
        P.o.append(f'<circle cx="{P.X(dU.mean()):.1f}" cy="{P.Y(dJ.mean()):.1f}" r="5.5" fill="{TH["ink"]}" stroke="{TH["bg"]}" '
                   f'stroke-width="1.5"/>')
        lo, eq, hi = int((dJ < -1e-12).sum()), int((abs(dJ) <= 1e-12).sum()), int((dJ > 1e-12).sum())
        tx, an = (0.24, "end") if i == 0 else (-0.49, "start")
        P.text(tx, -0.86, T["q"].format(lo, eq, hi), TH["ink"], an)
        P.text(tx, -0.95, f"mean ΔU = {dU.mean():+.3f},  ΔJ = {dJ.mean():+.3f}", TH["ink"], an)
        out = int(((dU < -0.5) | (dU > 0.25) | (dJ < -1.05) | (dJ > 0.5)).sum())
        if out:
            P.text(0.24, 0.42, f"{out} clipped to frame", TH["muted"], "end")
        body += P.o
    write(f"fig5_paired_scatter_{SUF}.svg", 960, 440, body, T["t5"].format(n))


if __name__ == "__main__":
    bw = fig4()
    fig5()
    (AOUT / "density_bandwidths.json").write_text(json.dumps({"|".join(k): v for k, v in bw.items()}, indent=1))
    print({k: len(v) for k, v in SV.items()})
