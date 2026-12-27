"""V43 analysis (PROTOCOL_V43 §6-7).  Seed is the unit: tau (and test priors) are averaged inside a seed first.
Writes results/analysis/{summary.json, fig_ab.csv, fig_c.csv, paired_main.csv, sens.csv, fig_*.svg}."""
from __future__ import annotations

import csv
import json
import random
import statistics as st
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
RUN = HERE / "results" / "runs"
OUT = HERE / "results" / "analysis"
OUT.mkdir(parents=True, exist_ok=True)
B = 10000
METS = ("priv_mass_gt_0.0", "priv_mass_gt_0.01", "priv_mass_gt_0.05", "cap_mass_gt_0.0", "cap_mass_gt_0.01",
        "cap_mass_gt_0.05", "joint_mass_gt_0.0", "joint_mass_gt_0.01", "joint_mass_gt_0.05", "U_mean")
EPS = ("0", "1/40", "1/20", "3/40", "1/10", "3/20", "1/5")


def load(job):
    d = RUN / job
    return [json.loads(l) for w in range(4) if (d / f"units_w{w}.jsonl").exists() for l in open(d / f"units_w{w}.jsonl")]


def boot(v, seed=43):
    if not v:
        return None, None
    rng = random.Random(seed)
    n = len(v)
    ms = sorted(sum(v[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return ms[int(0.025 * B)], ms[int(0.975 * B) - 1]


def summ(v):
    lo, hi = boot(v)
    return {"n": len(v), "mean": st.mean(v) if v else None, "lo": lo, "hi": hi,
            "pos": sum(x > 1e-12 for x in v), "zero": sum(abs(x) <= 1e-12 for x in v), "neg": sum(x < -1e-12 for x in v)}


def wil(v):
    if sum(abs(x) > 1e-12 for x in v) == 0:
        return 1.0
    return float(wilcoxon(v).pvalue)


rows = load("formal")
excluded = sorted(r["seed"] for r in rows if r.get("excluded"))
prior_rows = [r for r in rows if "priors_attempts" in r]
rows = [r for r in rows if "setting" in r]
errors = [r for r in rows if r.get("error")]
seeds_ok = sorted({r["seed"] for r in prior_rows})


def key(r):
    return (r["setting"], r["eps"], r["r"], r["method"], r["rho"])


# seed-level values: S[(setting, eps, r, method, rho)][evaluation][metric][seed] = mean over tau
S = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
tmp = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(list))))
for r in rows:
    if r.get("error"):
        continue
    for evn in ("true", "test_mean", "test_max"):
        if r.get(evn):
            for m in METS:
                tmp[key(r)][evn][m][r["seed"]].append(r[evn][m])
for k, a in tmp.items():
    for evn, b in a.items():
        for m, c in b.items():
            for s, v in c.items():
                if len(v) == 2:                      # both tau present
                    S[k][evn][m][s] = sum(v) / 2


def get(setting, eps, r, method, rho="0"):
    if method == "Oracle":
        return S[("main", "any", None, "Oracle", "0")]
    return S[(setting, eps, r, method, rho)]


MAIN_R = "1/10"
MAIN = {"GP-C": ("main", None), "CG-C": ("main", None), "R-GP-C": ("main", MAIN_R), "R-CG-C": ("main", MAIN_R),
        "Oracle": ("main", None)}


def main_cell(method, eps):
    if method == "UM-CG-C":
        rho = next(k[4] for k in S if k[0] == "main" and k[1] == eps and k[3] == "UM-CG-C")
        return S[("main", eps, None, "UM-CG-C", rho)]
    st_, r = MAIN[method]
    return get(st_, eps, r, method)


METHODS = ("GP-C", "CG-C", "R-GP-C", "R-CG-C", "UM-CG-C", "Oracle")
res = {"n_rows": len(rows), "n_errors": len(errors), "excluded_seeds": excluded, "n_seeds": len(seeds_ok)}

# ---------------- H4 in-set must be exactly 0
ins_bad = [(key(r), r["seed"], r["tau"]) for r in rows if r.get("inset_max") and
           any(r["inset_max"][m] > 0 for m in METS if m != "U_mean")]
res["H4_inset_nonzero_rows"] = len(ins_bad)
res["H4_inset_rows_checked"] = sum(1 for r in rows if r.get("inset_max"))

# ---------------- fig (a)(b): levels by eps, method
fab = []
for evn in ("true", "test_mean"):
    for e in EPS:
        for m in METHODS:
            cell = main_cell(m, e)
            if evn not in cell and not (m == "Oracle"):
                continue
            ev = "true" if m == "Oracle" else evn
            for met in METS:
                v = [cell[ev][met][s] for s in seeds_ok if s in cell[ev][met]]
                if not v:
                    continue
                lo, hi = boot(v)
                fab.append({"eval": evn, "eps": e, "eps_value": float(F(e)), "method": m, "metric": met,
                            "n": len(v), "mean": st.mean(v), "lo": lo, "hi": hi})
with open(OUT / "fig_ab.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(fab[0]))
    w.writeheader()
    w.writerows(fab)

# ---------------- paired main
pairs, prim = [], []
CMP = (("R-CG-C", "CG-C"), ("R-CG-C", "UM-CG-C"), ("R-GP-C", "GP-C"), ("R-CG-C", "R-GP-C"), ("R-CG-C", "Oracle"),
       ("UM-CG-C", "CG-C"), ("CG-C", "Oracle"))
for evn in ("true", "test_mean"):
    for e in EPS:
        for a, b in CMP:
            ca, cb = main_cell(a, e), main_cell(b, e)
            for met in METS:
                ea = "true" if a == "Oracle" else evn
                eb = "true" if b == "Oracle" else evn
                if b == "Oracle" and evn != "true":
                    continue
                v = [ca[ea][met][s] - cb[eb][met][s] for s in seeds_ok
                     if s in ca[ea][met] and s in cb[eb][met]]
                if not v:
                    continue
                row = {"eval": evn, "eps": e, "a": a, "b": b, "metric": met, **summ(v), "p_wilcoxon": wil(v)}
                pairs.append(row)
                if evn == "true" and met == "joint_mass_gt_0.01" and e in ("1/20", "1/10", "1/5") and \
                        (a, b) in (("R-CG-C", "CG-C"), ("R-CG-C", "UM-CG-C")):
                    prim.append(row)
# Holm over the 6 primary tests
prim_sorted = sorted(prim, key=lambda r: r["p_wilcoxon"])
m = len(prim_sorted)
run = 0.0
for i, r in enumerate(prim_sorted):
    run = max(run, min(1.0, (m - i) * r["p_wilcoxon"]))
    r["p_holm"] = run
    r["primary"] = True
with open(OUT / "paired_main.csv", "w", newline="") as fh:
    fields = list(pairs[0]) + ["p_holm", "primary"]
    w = csv.DictWriter(fh, fieldnames=fields)
    w.writeheader()
    w.writerows(pairs)
res["primary"] = [{k: r[k] for k in ("eps", "a", "b", "mean", "lo", "hi", "pos", "zero", "neg", "p_wilcoxon", "p_holm")}
                  for r in prim_sorted]

# utility retention vs Oracle (refuse-all utility is 0, so retention = U / U_Oracle, ratio of seed means)
ret = {}
for e in EPS:
    uo = st.mean(main_cell("Oracle", e)["true"]["U_mean"][s] for s in seeds_ok)
    ret[e] = {mm: st.mean(main_cell(mm, e)["true"]["U_mean"][s] for s in seeds_ok) / uo for mm in METHODS}
res["U_retention_vs_oracle"] = ret

# R-GP-C vs R-CG-C identical (true eval, both tau) per seed
ident = {}
raw = defaultdict(dict)
for r in rows:
    if r["setting"] == "main" and r["method"] in ("R-GP-C", "R-CG-C") and not r.get("error"):
        raw[(r["eps"], r["seed"], r["tau"])][r["method"]] = r["true"]
for e in EPS:
    same = [all(raw[(e, s, t)].get("R-GP-C") == raw[(e, s, t)].get("R-CG-C") for t in ("1/2", "3/4")) for s in seeds_ok]
    ident[e] = f"{sum(same)}/{len(same)}"
res["RGP_RCG_identical_seeds"] = ident

# ---------------- sensitivity
sens = []
for lab in ("sens:r=eps", "sens:r=eps/2"):
    for e in ("1/20", "1/10", "1/5"):
        r_ = e if lab.endswith("r=eps") else str(F(e) / 2)
        for mth in ("R-GP-C", "R-CG-C"):
            cell = S[(lab, e, r_, mth, "0")]
            base = main_cell("CG-C", e)
            for evn in ("true", "test_mean"):
                for met in ("priv_mass_gt_0.01", "cap_mass_gt_0.01", "joint_mass_gt_0.01", "U_mean"):
                    v = [cell[evn][met][s] for s in seeds_ok if s in cell[evn][met]]
                    d = [cell[evn][met][s] - base[evn][met][s] for s in seeds_ok if s in cell[evn][met]]
                    if v:
                        sens.append({"setting": lab, "eps": e, "r": r_, "method": mth, "eval": evn, "metric": met,
                                     "mean": st.mean(v), **{f"d_vs_CGC_{k}": x for k, x in summ(d).items()}})
with open(OUT / "sens.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(sens[0]))
    w.writeheader()
    w.writerows(sens)

# ---------------- fig (c): eps = 0.1 tradeoff
E = "1/10"
pts = [("R-CG-C", "0", main_cell("CG-C", E)), ("R-CG-C", "1/10", main_cell("R-CG-C", E))]
for r_ in ("1/40", "1/20", "3/20", "1/5"):
    pts.append(("R-CG-C", r_, S[("trade", E, r_, "R-CG-C", "0")]))
pts.append(("CG-C+rho", "0", main_cell("CG-C", E)))
for rho in ("1/20", "1/10", "3/20", "1/5", "3/10"):
    pts.append(("CG-C+rho", rho, S[("trade", E, None, "CG-C+rho", rho)]))
um = main_cell("UM-CG-C", E)
umrho = next(k[4] for k in S if k[0] == "main" and k[1] == E and k[3] == "UM-CG-C")
pts.append(("UM-CG-C", umrho, um))
pts.append(("Oracle", "-", main_cell("Oracle", E)))
fc = []
for curve, par, cell in pts:
    for evn in ("true", "test_mean"):
        ev = "true" if curve == "Oracle" else evn
        rec = {"curve": curve, "param": par, "param_value": float(F(par)) if par != "-" else None, "eval": evn}
        for met in ("U_mean", "joint_mass_gt_0.01", "priv_mass_gt_0.01", "cap_mass_gt_0.01", "joint_mass_gt_0.0"):
            v = [cell[ev][met][s] for s in seeds_ok if s in cell[ev][met]]
            lo, hi = boot(v)
            rec.update({met: st.mean(v), f"{met}_lo": lo, f"{met}_hi": hi, "n": len(v)})
        fc.append(rec)
with open(OUT / "fig_c.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(fc[0]))
    w.writeheader()
    w.writerows(fc)

# ---------------- cpu
cpu = {}
for job in ("calib", "formal"):
    d = RUN / job
    cpu[job] = sum(json.loads((d / f"cpu_w{w}.json").read_text())["cpu_s"] for w in range(4)
                   if (d / f"cpu_w{w}.json").exists()) / 3600
cpu_m = defaultdict(list)
for r in rows:
    if not r.get("cached") and r.get("cpu_plan_s") is not None:
        cpu_m[(r["setting"].split(":")[0], r["method"])].append(r["cpu_plan_s"])
res["cpu_h"] = cpu
res["cpu_plan_s_mean"] = {f"{a}|{b}": st.mean(v) for (a, b), v in cpu_m.items()}
res["cpu_plan_s_max"] = {f"{a}|{b}": max(v) for (a, b), v in cpu_m.items()}
res["lp_rows_max"] = {m_: max(r["stats"]["lp_max_rows"] for r in rows if r["method"] == m_ and r.get("stats"))
                      for m_ in ("GP-C", "CG-C", "R-GP-C", "R-CG-C", "UM-CG-C")}
res["exact_fallback_total"] = sum(r["stats"]["n_exact_fallback"] for r in rows if r.get("stats") and not r.get("cached"))
res["calib"] = json.loads((HERE / "results" / "calib_rho.json").read_text())["rho_star"]
(OUT / "summary.json").write_text(json.dumps(res, indent=1))


# ---------------- SVG drafts (data drafts only; final figures drawn elsewhere)
COL = {"GP-C": "#8c8c8c", "CG-C": "#1f4e79", "R-GP-C": "#d08c2c", "R-CG-C": "#b33a3a", "UM-CG-C": "#2e8b57",
       "Oracle": "#555555", "CG-C+rho": "#2e8b57"}


def svg_lines(series, xlab, ylab, title, path, xmax=None, ymax=None):
    W, H, L, Rm, T, Bm = 560, 360, 60, 150, 40, 50
    xs = [x for s in series.values() for x, *_ in s]
    ys = [v for s in series.values() for _, y, lo, hi in s for v in (y, lo if lo is not None else y, hi if hi is not None else y)]
    x0, x1 = min(xs), xmax or max(xs)
    y0, y1 = 0.0, ymax or max(max(ys) * 1.05, 1e-6)
    X = lambda x: L + (x - x0) / ((x1 - x0) or 1) * (W - L - Rm)
    Y = lambda y: T + (1 - (y - y0) / ((y1 - y0) or 1)) * (H - T - Bm)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="sans-serif" font-size="11">',
         f'<text x="{L}" y="20" font-size="13">{title}</text>',
         f'<line x1="{L}" y1="{Y(0)}" x2="{W-Rm}" y2="{Y(0)}" stroke="#999"/>',
         f'<line x1="{L}" y1="{T}" x2="{L}" y2="{H-Bm}" stroke="#999"/>',
         f'<text x="{(L+W-Rm)/2}" y="{H-12}" text-anchor="middle">{xlab}</text>',
         f'<text x="14" y="{(T+H-Bm)/2}" transform="rotate(-90 14 {(T+H-Bm)/2})" text-anchor="middle">{ylab}</text>']
    for i in range(5):
        yv = y0 + (y1 - y0) * i / 4
        o.append(f'<text x="{L-6}" y="{Y(yv)+4}" text-anchor="end" fill="#666">{yv:.2f}</text>')
        o.append(f'<line x1="{L}" y1="{Y(yv)}" x2="{W-Rm}" y2="{Y(yv)}" stroke="#eee"/>')
    for xv in sorted(set(xs)):
        o.append(f'<text x="{X(xv)}" y="{H-Bm+14}" text-anchor="middle" fill="#666">{xv:g}</text>')
    for i, (name, pts_) in enumerate(series.items()):
        c = COL.get(name.split(" ")[0], "#333")
        pts_ = sorted(pts_)
        o.append('<polyline fill="none" stroke="{}" stroke-width="2" points="{}"/>'.format(
            c, " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y, _, _ in pts_)))
        for x, y, lo, hi in pts_:
            if lo is not None:
                o.append(f'<line x1="{X(x):.1f}" y1="{Y(lo):.1f}" x2="{X(x):.1f}" y2="{Y(hi):.1f}" stroke="{c}"/>')
            o.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="3" fill="{c}"/>')
        o.append(f'<rect x="{W-Rm+12}" y="{T+i*18}" width="10" height="10" fill="{c}"/>')
        o.append(f'<text x="{W-Rm+26}" y="{T+i*18+9}">{name}</text>')
    o.append("</svg>")
    path.write_text("\n".join(o))


for met, fn, lab in (("priv_mass_gt_0.01", "fig_a_priv.svg", "privacy violation mass (>0.01)"),
                     ("cap_mass_gt_0.01", "fig_b_asset.svg", "asset-cap violation mass (>0.01)")):
    ser = defaultdict(list)
    for r in fab:
        if r["eval"] == "true" and r["metric"] == met:
            ser[r["method"]].append((r["eps_value"], r["mean"], r["lo"], r["hi"]))
    svg_lines(ser, "TV(pi_ref, pi_true)", lab, f"V43 draft: {lab} under pi_true (seed-level 95% CI)", OUT / fn)


def svg_c(path):
    ser = defaultdict(list)
    for r in fc:
        if r["eval"] != "true":
            continue
        ser[r["curve"]].append((r["U_mean"], r["joint_mass_gt_0.01"], r["joint_mass_gt_0.01_lo"], r["joint_mass_gt_0.01_hi"]))
    svg_lines(ser, "service utility U under pi_true", "joint violation mass (>0.01)",
              "V43 draft: eps=0.1, R-CG-C by radius r vs CG-C with random refusal", path)


svg_c(OUT / "fig_c_tradeoff.svg")
print(json.dumps({k: v for k, v in res.items() if k not in ("cpu_plan_s_max",)}, indent=1, default=str)[:6000])
