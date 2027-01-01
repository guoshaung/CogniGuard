"""12-level points and upper envelopes, any-cap violation against service gain.  plot_v60.py <dev|formal>  -> results/<pre>_curve.svg"""
import csv
import json
import sys

import analyze_v60 as A

pre = sys.argv[1]
W, H, L, T, PW, PH = 760, 500, 70, 64, 640, 360
C = {"R-CG-C": "#2a78d6", "RMIX": "#d9622b"}
N = {"R-CG-C": "联合合成", "RMIX": "选项内混合"}
rows = {r["arm"]: r for r in csv.DictReader(open(A.RES / f"{pre}_levels.csv")) if r["set"] == "two courses"}
eq = next(x for x in json.load(open(A.RES / f"{pre}_equal_risk.json")) if x["set"] == "two courses" and x["risk"] == "any0")
X = lambda v: L + PW * v / .3  # noqa: E731
Y = lambda g: T + PH * (1 - g / .6)  # noqa: E731
o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="PingFang SC, Noto Sans CJK SC, sans-serif" font-size="13" fill="#333">',
     f'<rect width="{W}" height="{H}" fill="#fff"/><text x="{L}" y="26" font-size="16" font-weight="600">{"开发集" if pre == "dev" else "正式实例"}：实际越界率与服务增益（检验提交口径，n = {eq["n"]}）</text>',
     f'<rect x="{X(eq["range"][0]):.1f}" y="{T}" width="{X(eq["range"][1]) - X(eq["range"][0]):.1f}" height="{PH}" fill="#eeeeec"/>'
     f'<text x="{(X(eq["range"][0]) + X(eq["range"][1])) / 2:.1f}" y="{T + PH - 10}" text-anchor="middle" fill="#666" font-size="12">公共区间</text>']
for k in range(7):
    g = k / 10
    o.append(f'<line x1="{L}" x2="{L + PW}" y1="{Y(g):.1f}" y2="{Y(g):.1f}" stroke="#e3e3e0"/><text x="{L - 8}" y="{Y(g) + 4:.1f}" text-anchor="end" fill="#666">{k * 10}%</text>')
    o.append(f'<text x="{X(k / 20):.1f}" y="{T + PH + 20}" text-anchor="middle" fill="#666">{k * 5}%</text>')
o.append(f'<text x="{L + PW / 2}" y="{H - 30}" text-anchor="middle">任一上限的实际越界率</text><text transform="translate(20 {T + PH / 2}) rotate(-90)" text-anchor="middle">服务增益</text>')
for j, m in enumerate(A.METH):
    P = [(float(rows[f"{m}|{t}"]["any0"]), float(rows[f"{m}|{t}"]["gain"]), t) for t in A.LEV]
    h = []
    for p in sorted([(0.0, 0.0)] + [p[:2] for p in P]):
        while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) >= (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]):
            h.pop()
        h.append(p)
    o.append(f'<polyline fill="none" stroke="{C[m]}" stroke-width="2" points="{" ".join(f"{X(v):.1f},{Y(g):.1f}" for v, g in h)}"/>')
    for v, g, t in P:
        s = f'<circle cx="{X(v):.1f}" cy="{Y(g):.1f}" r="5"' if j == 0 else f'<rect x="{X(v) - 4.5:.1f}" y="{Y(g) - 4.5:.1f}" width="9" height="9"'
        o.append(f'{s} fill="{C[m]}" stroke="#fff" stroke-width="2"><title>{N[m]} {t}：越界 {100 * v:.1f}%，增益 {100 * g:.1f}%</title></{"circle" if j == 0 else "rect"}>')
    x = L + 14 + 120 * j
    o.append((f'<circle cx="{x}" cy="46" r="5" fill="{C[m]}"/>' if j == 0 else f'<rect x="{x - 4.5}" y="41.5" width="9" height="9" fill="{C[m]}"/>') + f'<text x="{x + 12}" y="50">{N[m]}</text>')
o.append("</svg>")
(A.RES / f"{pre}_curve.svg").write_text("\n".join(o))
