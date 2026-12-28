"""V52 figures from results/external_joint.csv (aggregates only; written after the formal run, not frozen).
For each dataset: (a) asset guessing vs service gain, (b) attribute guessing vs service gain.  Every parameter point of
every external method family is drawn (original settings); CogniGuard, no protection and refuse-all are anchors."""
import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
T = defaultdict(dict)
for r in csv.DictReader(open(HERE / "results" / "external_joint.csv")):
    T[(r["dataset"], r["part"], r["view"], r["method"])][r["metric"]] = float(r["mean"])

FAM = [("BT (curve)", [f"BT-curve[{t}]" for t in ("3/5", "7/10", "3/4", "4/5", "9/10")], "#d97706"),
       ("PML-fav", [f"PML-fav[{e}]" for e in ("ln1.25", "ln1.5", "ln2", "ln3", "ln4")], "#0f8a5f"),
       ("PML-state", [f"PML-state[{e}]" for e in ("ln1.25", "ln1.5", "ln2", "ln3", "ln4")], "#7c3aed"),
       ("OCB bits", [f"OCB-b{b}" for b in ("0.25", "0.5", "1", "2", "4")], "#be185d")]
ANCH = [("CogniGuard (CG-C)", "CG-C", "#1d4ed8"), ("No protection", "NONE", "#6b7280"),
        ("Refuse all", "ALLX", "#6b7280"), ("BT main", "BT", "#d97706")]
W, H, L, R, TP, BT_ = 520, 380, 64, 170, 36, 52


def fig(ds, part, view, ykey, ylabel, title, out):
    pts = [T[(ds, part, view, m)] for _, ms, _ in FAM for m in ms] + [T[(ds, part, view, m)] for _, m, _ in ANCH]
    ys = [p[ykey] for p in pts if p]
    y0, y1 = min(ys) - 0.02, max(ys) + 0.02
    X = lambda v: L + (W - L - R) * v                      # noqa: E731  service gain 0..1
    Y = lambda v: TP + (H - TP - BT_) * (1 - (v - y0) / (y1 - y0))  # noqa: E731
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif" '
         f'font-size="11"><rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="{L}" y="20" font-size="13" fill="#111827">{title}</text>']
    for k in range(6):
        v = k / 5
        s.append(f'<line x1="{X(v)}" y1="{TP}" x2="{X(v)}" y2="{H - BT_}" stroke="#e5e7eb"/>'
                 f'<text x="{X(v)}" y="{H - BT_ + 14}" text-anchor="middle" fill="#4b5563">{int(v * 100)}%</text>')
    for k in range(6):
        v = y0 + (y1 - y0) * k / 5
        s.append(f'<line x1="{L}" y1="{Y(v)}" x2="{W - R}" y2="{Y(v)}" stroke="#e5e7eb"/>'
                 f'<text x="{L - 6}" y="{Y(v) + 4}" text-anchor="end" fill="#4b5563">{v * 100:.0f}%</text>')
    s.append(f'<text x="{(L + W - R) / 2}" y="{H - 14}" text-anchor="middle" fill="#111827">Service gain '
             f'(no protection = 100%)</text>')
    s.append(f'<text transform="translate(16,{(TP + H - BT_) / 2}) rotate(-90)" text-anchor="middle" '
             f'fill="#111827">{ylabel}</text>')
    ly = TP + 6
    for name, ms, col in FAM:
        p = [(X(T[(ds, part, view, m)]["service_gain"]), Y(T[(ds, part, view, m)][ykey])) for m in ms
             if T.get((ds, part, view, m))]
        s.append(f'<polyline fill="none" stroke="{col}" stroke-width="2" points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in p)}"/>')
        s += [f'<circle cx="{a:.1f}" cy="{b:.1f}" r="4" fill="{col}" stroke="#ffffff" stroke-width="2"/>' for a, b in p]
        s.append(f'<line x1="{W - R + 14}" y1="{ly}" x2="{W - R + 32}" y2="{ly}" stroke="{col}" stroke-width="2"/>'
                 f'<text x="{W - R + 38}" y="{ly + 4}" fill="#111827">{name}</text>')
        ly += 18
    for name, m, col in ANCH:
        d = T.get((ds, part, view, m))
        if not d:
            continue
        a, b = X(d["service_gain"]), Y(d[ykey])
        shape = (f'<rect x="{a - 5:.1f}" y="{b - 5:.1f}" width="10" height="10" fill="{col}" stroke="#ffffff" '
                 f'stroke-width="2"/>') if m == "CG-C" else (
            f'<path d="M{a:.1f},{b - 6:.1f} L{a + 6:.1f},{b + 5:.1f} L{a - 6:.1f},{b + 5:.1f} Z" fill="none" '
            f'stroke="{col}" stroke-width="2"/>')
        s.append(shape)
        s.append(f'<text x="{W - R + 38}" y="{ly + 4}" fill="#111827">{name}</text>' +
                 (f'<rect x="{W - R + 18}" y="{ly - 5}" width="10" height="10" fill="{col}"/>' if m == "CG-C" else
                  f'<path d="M{W - R + 23},{ly - 6} L{W - R + 29},{ly + 5} L{W - R + 17},{ly + 5} Z" fill="none" '
                  f'stroke="{col}" stroke-width="2"/>'))
        ly += 18
    s.append("</svg>")
    (HERE / "results" / out).write_text("\n".join(s) + "\n")


for ds, part, view, tag, lab in [("EduJoint", "A", "model", "edujoint_A", "EduJoint main segment"),
                                 ("real_programs", "all", "model", "real_model", "Real programs, registered prior"),
                                 ("real_programs", "all", "test", "real_test", "Real programs, test part")]:
    fig(ds, part, view, "bgT_post", "Asset guessing rate", f"{lab}: asset guessing", f"fig_{tag}_asset.svg")
    fig(ds, part, view, "bgS_post", "Attribute guessing rate", f"{lab}: attribute guessing", f"fig_{tag}_attribute.svg")
print("ok")
