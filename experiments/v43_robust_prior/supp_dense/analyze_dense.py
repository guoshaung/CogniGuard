"""V43-S analysis (PROTOCOL_V43S §5-7).  Written after the freeze, before any formal V43-S result was seen; not frozen.
Seed = the only resampling unit: every quantity is first averaged over the two tau of a seed; intervals are
seed-level percentile bootstrap (B = 10000, numpy seed 43).  No smoothing, no interpolation: CSV rows and SVG marks
are the sampled grid points only (survival curves: exact step-function values on the delta grid)."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUN = HERE / "results" / "runs"
OUT = HERE / "results" / "analysis"
OUT.mkdir(parents=True, exist_ok=True)
V43RUN = HERE.parent / "results" / "runs" / "formal"
B = 10000
METS = ("priv_mass_gt_0.0", "priv_mass_gt_0.01", "priv_mass_gt_0.05", "cap_mass_gt_0.0", "cap_mass_gt_0.01",
        "cap_mass_gt_0.05", "joint_mass_gt_0.0", "joint_mass_gt_0.01", "joint_mass_gt_0.05", "U_mean")
KEEP = METS + ("priv_max_excess", "cap_max_excess")
DELTA = np.round(np.arange(0, 101) * 0.0025, 6)
E_FIX = "1/10"


def load(d):
    return [json.loads(l) for w in range(4) if (d / f"units_w{w}.jsonl").exists() for l in open(d / f"units_w{w}.jsonl")]


rad = [r for r in load(RUN / "radius") if "setting" in r]
eps_rows = [r for r in load(RUN / "eps") if "setting" in r]
diag = [r for r in load(RUN / "diag") if r.get("job") == "diag"]
meta = [r for job in ("radius", "eps", "calib") for r in load(RUN / job) if "missing_eps" in r or r.get("excluded")]
res = {"n_radius_rows": len(rad), "n_eps_rows": len(eps_rows), "n_diag_rows": len(diag),
       "errors": sum(1 for r in rad + eps_rows + diag if r.get("error")),
       "missing_eps": sorted({(m["seed"], e) for m in meta for e in m.get("missing_eps", [])}),
       "excluded": sorted({m["seed"] for m in meta if m.get("excluded")})}

_C = {}


def counts(n):
    if n not in _C:
        rng = np.random.default_rng(43)
        idx = rng.integers(0, n, size=(B, n))
        C = np.zeros((B, n))
        np.add.at(C, (np.repeat(np.arange(B), n), idx.ravel()), 1.0)
        _C[n] = C / n
    return _C[n]


def boot(V):
    """V: (n_seeds, D) -> mean, lo, hi arrays."""
    V = np.asarray(V, float)
    if V.ndim == 1:
        V = V[:, None]
    M = counts(V.shape[0]) @ V
    return V.mean(0), np.percentile(M, 2.5, axis=0), np.percentile(M, 97.5, axis=0)


def ckey(r):
    return (r["eps"], r["method"], r["r"], r["rho"])


def seedlevel(rows, fn):
    """dict cell -> dict seed -> tau-mean of fn(row) (seeds with both tau only)."""
    tmp = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if not r.get("error"):
            tmp[ckey(r)][r["seed"]].append(fn(r))
    return {k: {s: (v[0] + v[1]) / 2 for s, v in d.items() if len(v) == 2} for k, d in tmp.items()}


ALL = rad + eps_rows
SL = {m: seedlevel(ALL, lambda r, m=m: r["true"][m]) for m in METS}
cells = sorted(set(SL["U_mean"]), key=repr)


def cellv(cell, met, seeds=None):
    d = SL[met][cell]
    ss = sorted(d) if seeds is None else [s for s in seeds if s in d]
    return ss, np.array([d[s] for s in ss])


def row_stats(cell, met):
    ss, v = cellv(cell, met)
    m, lo, hi = boot(v)
    return {"n": len(ss), "mean": float(m[0]), "lo": float(lo[0]), "hi": float(hi[0])}


def diff_stats(ca, cb, met):
    da, db = SL[met][ca], SL[met][cb]
    ss = sorted(set(da) & set(db))
    v = np.array([da[s] - db[s] for s in ss])
    m, lo, hi = boot(v)
    return {"n": len(ss), "mean": float(m[0]), "lo": float(lo[0]), "hi": float(hi[0]),
            "seeds_neg": int((v < -1e-12).sum()), "seeds_zero": int((abs(v) <= 1e-12).sum()),
            "seeds_pos": int((v > 1e-12).sum())}


def wcsv(name, rows):
    with open(OUT / name, "w", newline="") as fh:
        keys = []
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        w = csv.DictWriter(fh, fieldnames=keys, restval="")
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------- eps sweep
EPS_D = sorted({c[0] for c in cells if c[0] != "any"}, key=F)
EPS_D = [e for e in EPS_D if any(c[0] == e and c[1] == "UM-CG-C" for c in cells)]
rho_star = {}
for c in cells:
    if c[1] == "UM-CG-C":
        rho_star[c[0]] = c[3]
ORA = ("any", "Oracle", None, "0")


def eps_cell(e, m):
    if m == "Oracle":
        return ORA
    if m == "CG-C":
        return (e, "CG-C", None, "0")
    if m == "R-CG-C":
        return (e, "R-CG-C", "1/10", "0")
    return (e, "UM-CG-C", None, rho_star[e])


out = []
for e in EPS_D:
    for m in ("CG-C", "R-CG-C", "UM-CG-C", "Oracle"):
        c = eps_cell(e, m)
        for met in METS:
            out.append({"eps": e, "eps_value": float(F(e)), "method": m, "rho": c[3] if m == "UM-CG-C" else "",
                        "metric": met, **row_stats(c, met)})
wcsv("eps_dense.csv", out)
eps_tab = out
outd = []
for e in EPS_D:
    for a, b in (("R-CG-C", "CG-C"), ("R-CG-C", "UM-CG-C"), ("UM-CG-C", "CG-C")):
        for met in ("joint_mass_gt_0.01", "priv_mass_gt_0.01", "cap_mass_gt_0.01", "U_mean"):
            outd.append({"eps": e, "eps_value": float(F(e)), "a": a, "b": b, "metric": met,
                         **diff_stats(eps_cell(e, a), eps_cell(e, b), met)})
wcsv("eps_dense_paired.csv", outd)

# ---------------------------------------------------------------- radius and rho at eps = 0.1
RS = sorted({c[2] for c in cells if c[0] == E_FIX and c[1] == "R-CG-C"}, key=F)
RHOS = sorted({c[3] for c in cells if c[0] == E_FIX and c[1] == "CG-C+rho"}, key=F)
CG = (E_FIX, "CG-C", None, "0")
rr = []
for r_ in ["0"] + RS:
    c = CG if r_ == "0" else (E_FIX, "R-CG-C", r_, "0")
    rec = {"r": r_, "r_value": float(F(r_))}
    for met in METS:
        s = row_stats(c, met)
        rec.update({met: s["mean"], f"{met}_lo": s["lo"], f"{met}_hi": s["hi"]})
        rec["n"] = s["n"]
    if r_ != "0":
        for met in ("U_mean", "joint_mass_gt_0.01"):
            d = diff_stats(c, CG, met)
            rec.update({f"d_{met}_vs_CGC": d["mean"], f"d_{met}_vs_CGC_lo": d["lo"], f"d_{met}_vs_CGC_hi": d["hi"]})
    rr.append(rec)
wcsv("radius_dense.csv", rr)
ro = []
for rho in ["0"] + RHOS:
    c = CG if rho == "0" else (E_FIX, "CG-C+rho", None, rho)
    rec = {"rho": rho, "rho_value": float(F(rho)), "is_UM_rho_star": rho == rho_star.get(E_FIX)}
    for met in METS:
        s = row_stats(c, met)
        rec.update({met: s["mean"], f"{met}_lo": s["lo"], f"{met}_hi": s["hi"]})
        rec["n"] = s["n"]
    ro.append(rec)
wcsv("rho_dense.csv", ro)
pts = []
for m, c in (("Oracle", ORA), ("GP-C", (E_FIX, "GP-C", None, "0")), ("R-GP-C", (E_FIX, "R-GP-C", "1/10", "0")),
             ("UM-CG-C", (E_FIX, "UM-CG-C", None, rho_star[E_FIX]))):
    rec = {"method": m}
    for met in METS:
        s = row_stats(c, met)
        rec.update({met: s["mean"], f"{met}_lo": s["lo"], f"{met}_hi": s["hi"]})
    pts.append(rec)
wcsv("tradeoff_points_eps0.1.csv", pts)

# ---------------------------------------------------------------- trajectory survival curves (eps = 0.1)
IDX = {"priv": 0, "cap": 1, "joint": 2}


def surv_unit(leaves, k):
    w = np.array([l[3] for l in leaves if l[k] is not None])
    x = np.array([l[k] for l in leaves if l[k] is not None])
    if len(w) == 0:
        return np.zeros(len(DELTA))
    return (w[None, :] * (x[None, :] > DELTA[:, None])).sum(1)


SV = defaultdict(lambda: defaultdict(list))        # (cell, metric) -> seed -> [per-tau arrays]
chk_max = 0.0
for r in rad:
    if r.get("error") or r.get("leaves_true") is None:
        continue
    for nm, k in IDX.items():
        s = surv_unit(r["leaves_true"], k)
        SV[(ckey(r), nm)][r["seed"]].append(s)
        for dv, j in ((0.0, 0), (0.01, 4), (0.05, 20)):
            chk_max = max(chk_max, abs(s[j] - r["true"][f"{nm}_mass_gt_{dv}"]))
res["survival_vs_stored_max_abs_diff"] = chk_max


def curve_label(c):
    e, m, r_, rho = c
    if m == "R-CG-C" or m == "R-GP-C":
        return f"{m} r={r_}"
    if m == "CG-C+rho" or m == "UM-CG-C":
        return f"{m} rho={rho}"
    return m


sv_rows = []
SURV = {}
for (c, nm), d in sorted(SV.items(), key=lambda kv: repr(kv[0])):
    ss = sorted(s for s, v in d.items() if len(v) == 2)
    V = np.array([(d[s][0] + d[s][1]) / 2 for s in ss])
    m, lo, hi = boot(V)
    SURV[(curve_label(c), nm)] = (m, lo, hi)
    for j, dl in enumerate(DELTA):
        sv_rows.append({"curve": curve_label(c), "method": c[1], "r": c[2] or "", "rho": c[3], "metric": nm,
                        "delta": float(dl), "n": len(ss), "mean": float(m[j]), "lo": float(lo[j]), "hi": float(hi[j])})
wcsv("survival_traj.csv", sv_rows)

# seed-level max-excess survival (fraction of seeds whose worst single-step excess > delta, tau-averaged)
sm_rows = []
SMAX = {}
mx = defaultdict(lambda: defaultdict(list))
for r in rad:
    if r.get("error"):
        continue
    p, a = r["true"]["priv_max_excess"], r["true"]["cap_max_excess"]
    for nm, v in (("priv", p), ("cap", a), ("joint", max(p, a))):
        mx[(ckey(r), nm)][r["seed"]].append((v > DELTA).astype(float))
for (c, nm), d in sorted(mx.items(), key=lambda kv: repr(kv[0])):
    ss = sorted(s for s, v in d.items() if len(v) == 2)
    V = np.array([(d[s][0] + d[s][1]) / 2 for s in ss])
    m, lo, hi = boot(V)
    SMAX[(curve_label(c), nm)] = (m, lo, hi)
    for j, dl in enumerate(DELTA):
        sm_rows.append({"curve": curve_label(c), "metric": nm, "delta": float(dl), "n": len(ss),
                        "frac_seeds": float(m[j]), "lo": float(lo[j]), "hi": float(hi[j])})
wcsv("survival_seedmax.csv", sm_rows)

# ---------------------------------------------------------------- small-r diagnosis
dg = []
for r in diag:
    f = r.get("first") or {}
    dg.append({"seed": r["seed"], "tau": r["tau"], "r": r["r"], "error": r.get("error"), "kind": f.get("kind"),
               "t": f.get("t"), "gap": f.get("gap"), "jump": f.get("jump"),
               "fail_families": "+".join(f.get("fail_families", [])), "n_cands_fail": f.get("n_cands_fail"),
               "cg_choice_priv_excess": f.get("cg_choice_priv_excess"),
               "cg_choice_cap_excess": f.get("cg_choice_cap_excess")})
if dg:
    wcsv("diag_small_r.csv", dg)
dsum = {}
for r_ in sorted({d["r"] for d in dg}, key=F):
    sub = [d for d in dg if d["r"] == r_]
    bys = defaultdict(set)
    for d in sub:
        bys[d["seed"]].add(d["kind"])
    dsum[r_] = {"units": len(sub),
                "kind_units": dict(Counter(d["kind"] for d in sub)),
                "kind_by_t_units": dict(Counter(f"{d['kind']}@t{d['t']}" for d in sub)),
                "jump_units": sum(1 for d in sub if d["jump"]),
                "families_units": dict(Counter(d["fail_families"] for d in sub if d["kind"] == "CG_INFEASIBLE")),
                "seeds_any_CG_INFEASIBLE": sum(1 for k in bys.values() if "CG_INFEASIBLE" in k),
                "seeds_all_NONE": sum(1 for k in bys.values() if k == {"NONE"}),
                "seeds": len(bys),
                "priv_excess_over_r_median": float(np.median([d["cg_choice_priv_excess"] / float(F(r_)) for d in sub
                                                              if d["kind"] == "CG_INFEASIBLE"
                                                              and d["cg_choice_priv_excess"] is not None]))
                if any(d["kind"] == "CG_INFEASIBLE" for d in sub) else None}
res["diag"] = dsum

# ---------------------------------------------------------------- H4, reproduction, calib, cpu
res["inset_rows_checked"] = sum(1 for r in ALL if r.get("inset_max"))
res["inset_nonzero_rows"] = sum(1 for r in ALL if r.get("inset_max") and
                                any(r["inset_max"][m] > 0 for m in METS if m != "U_mean"))
v43 = {}
for r in load(V43RUN):
    if "setting" in r and not r.get("error"):
        v43[(r["seed"], r["tau"], r["eps"], r["method"], r["r"], r["rho"])] = r["true"]
match = mism = 0
mism_ex = []
for r in ALL:
    if r.get("error"):
        continue
    k = (r["seed"], r["tau"], r["eps"], r["method"], r["r"], r["rho"])
    if k in v43:
        same = all(v43[k][m] == r["true"][m] for m in KEEP if m in v43[k])
        match += same
        mism += not same
        if not same and len(mism_ex) < 20:
            mism_ex.append(list(k))
res["repro"] = {"overlapping_units": match + mism, "identical": match, "mismatch": mism, "mismatch_examples": mism_ex}
cal = HERE / "results" / "calib_rho_dense.json"
res["calib_new_eps"] = json.loads(cal.read_text()) if cal.exists() else None
res["rho_star_used"] = rho_star
res["cpu_h"] = {job: sum(json.loads((RUN / job / f"cpu_w{w}.json").read_text())["cpu_s"] for w in range(4)
                         if (RUN / job / f"cpu_w{w}.json").exists()) / 3600
                for job in ("radius", "diag", "calib", "eps", "smoke") if (RUN / job).exists()}
res["cpu_h_total"] = sum(res["cpu_h"].values())
res["stop_files"] = [job for job in ("radius", "diag", "calib", "eps") if (RUN / job / "STOP").exists()]
res["seeds_done"] = {job: len([p for p in (RUN / job / "claims").iterdir() if p.name.endswith(".done")])
                     for job in ("radius", "diag", "calib", "eps") if (RUN / job / "claims").exists()}
(OUT / "summary.json").write_text(json.dumps(res, indent=1, default=str))

# ---------------------------------------------------------------- SVG previews (sampled points only)
PAL = {"Oracle": "#555555", "GP-C": "#999999", "CG-C": "#0072B2", "R-GP-C": "#E69F00", "R-CG-C": "#D55E00",
       "UM-CG-C": "#009E73", "CG-C+rho": "#009E73"}
EXTRA = ["#CC79A7", "#56B4E9", "#F0E442"]


def svg(series, xlab, ylab, title, path, step=False, ylim=None, xlim=None):
    """series: list of (name, color, [(x, y, lo, hi)], dashed)."""
    W, H, L, Rm, T, Bm = 640, 400, 64, 200, 44, 52
    xs = [p[0] for _, _, ps, _ in series for p in ps]
    ys = [v for _, _, ps, _ in series for p in ps for v in (p[1], p[2], p[3]) if v is not None]
    x0, x1 = xlim or (min(xs), max(xs))
    y0, y1 = ylim or (0.0, max(ys) * 1.05 if ys and max(ys) > 0 else 1.0)
    X = lambda x: L + (x - x0) / ((x1 - x0) or 1) * (W - L - Rm)
    Y = lambda y: T + (1 - (y - y0) / ((y1 - y0) or 1)) * (H - T - Bm)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="sans-serif" font-size="11">',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="{L}" y="22" font-size="13" fill="#222">{title}</text>']
    for i in range(6):
        yv = y0 + (y1 - y0) * i / 5
        o.append(f'<line x1="{L}" y1="{Y(yv):.1f}" x2="{W-Rm}" y2="{Y(yv):.1f}" stroke="#eeeeee"/>')
        o.append(f'<text x="{L-6}" y="{Y(yv)+4:.1f}" text-anchor="end" fill="#666">{yv:.2f}</text>')
    for i in range(6):
        xv = x0 + (x1 - x0) * i / 5
        o.append(f'<text x="{X(xv):.1f}" y="{H-Bm+16}" text-anchor="middle" fill="#666">{xv:.4g}</text>')
    o += [f'<line x1="{L}" y1="{H-Bm}" x2="{W-Rm}" y2="{H-Bm}" stroke="#999"/>',
          f'<line x1="{L}" y1="{T}" x2="{L}" y2="{H-Bm}" stroke="#999"/>',
          f'<text x="{(L+W-Rm)/2}" y="{H-12}" text-anchor="middle" fill="#333">{xlab}</text>',
          f'<text x="16" y="{(T+H-Bm)/2}" transform="rotate(-90 16 {(T+H-Bm)/2})" text-anchor="middle" '
          f'fill="#333">{ylab}</text>']
    for i, (name, col, ps, dashed) in enumerate(series):
        ps = sorted(ps) if not step else ps
        band = [(p[0], p[2], p[3]) for p in ps if p[2] is not None]
        if band:
            up = " ".join(f"{X(x):.1f},{Y(h):.1f}" for x, _, h in band)
            dn = " ".join(f"{X(x):.1f},{Y(l):.1f}" for x, l, _ in reversed(band))
            o.append(f'<polygon points="{up} {dn}" fill="{col}" fill-opacity="0.12" stroke="none"/>')
        if step:
            pp = []
            for j, p in enumerate(ps):
                if j:
                    pp.append(f"{X(p[0]):.1f},{Y(ps[j-1][1]):.1f}")
                pp.append(f"{X(p[0]):.1f},{Y(p[1]):.1f}")
            pts_ = " ".join(pp)
        else:
            pts_ = " ".join(f"{X(p[0]):.1f},{Y(p[1]):.1f}" for p in ps)
        da = ' stroke-dasharray="5,3"' if dashed else ""
        o.append(f'<polyline fill="none" stroke="{col}" stroke-width="2"{da} points="{pts_}"/>')
        if not step:
            for p in ps:
                o.append(f'<circle cx="{X(p[0]):.1f}" cy="{Y(p[1]):.1f}" r="2.6" fill="{col}" stroke="#fff" '
                         f'stroke-width="1"/>')
        o.append(f'<line x1="{W-Rm+12}" y1="{T+i*18+5}" x2="{W-Rm+30}" y2="{T+i*18+5}" stroke="{col}" '
                 f'stroke-width="2"{da}/>')
        o.append(f'<text x="{W-Rm+36}" y="{T+i*18+9}" fill="#333">{name}</text>')
    o.append("</svg>")
    path.write_text("\n".join(o))


def eps_series(met):
    ser = []
    for m in ("CG-C", "R-CG-C", "UM-CG-C", "Oracle"):
        ps = [(r["eps_value"], r["mean"], r["lo"], r["hi"]) for r in eps_tab if r["method"] == m and r["metric"] == met]
        ser.append((m if m != "R-CG-C" else "R-CG-C (r=0.1)", PAL[m], ps, m == "Oracle"))
    return ser


for met, nm in (("joint_mass_gt_0.01", "joint"), ("priv_mass_gt_0.01", "priv"), ("cap_mass_gt_0.01", "cap"),
                ("U_mean", "utility")):
    svg(eps_series(met), "actual prior bias TV(pi_ref, pi_true)", met,
        f"V43-S preview: {met} vs eps (26 points, seed 95% CI)", OUT / f"fig_eps_{nm}.svg")


def rad_series(lim):
    sel = [r for r in rr if r["r_value"] <= lim]
    s1 = [(r["r_value"], r["U_mean"], r["U_mean_lo"], r["U_mean_hi"]) for r in sel]
    s2 = [(r["r_value"], r["joint_mass_gt_0.01"], r["joint_mass_gt_0.01_lo"], r["joint_mass_gt_0.01_hi"]) for r in sel]
    return [("utility U", PAL["CG-C"], s1, False), ("joint risk (>0.01)", PAL["R-CG-C"], s2, False)]


svg(rad_series(0.0251), "robust radius r (eps = 0.1; r = 0 is CG-C)", "value",
    "V43-S preview: R-CG-C near r = 0", OUT / "fig_radius_zoom.svg", ylim=(0, 1))
svg(rad_series(1.0), "robust radius r (eps = 0.1; r = 0 is CG-C)", "value",
    "V43-S preview: R-CG-C, full radius grid", OUT / "fig_radius_full.svg", ylim=(0, 1))
tr = [("R-CG-C by r", PAL["R-CG-C"], [(r["U_mean"], r["joint_mass_gt_0.01"], r["joint_mass_gt_0.01_lo"],
                                       r["joint_mass_gt_0.01_hi"]) for r in rr], False),
      ("CG-C + random refusal by rho", PAL["CG-C+rho"], [(r["U_mean"], r["joint_mass_gt_0.01"],
                                                          r["joint_mass_gt_0.01_lo"], r["joint_mass_gt_0.01_hi"])
                                                         for r in ro], False)]
for p, col in zip(pts, ("#555555", "#999999", "#E69F00", "#CC79A7")):
    tr.append((p["method"] + " (point)", col, [(p["U_mean"], p["joint_mass_gt_0.01"], p["joint_mass_gt_0.01_lo"],
                                                p["joint_mass_gt_0.01_hi"])], False))
svg(tr, "service utility U under pi_true", "joint risk (>0.01)",
    "V43-S preview: safety-utility trade-off at eps = 0.1", OUT / "fig_tradeoff.svg")
CURVES = [("Oracle", PAL["Oracle"], True), ("GP-C", PAL["GP-C"], False), ("CG-C", PAL["CG-C"], False),
          (f"UM-CG-C rho={rho_star[E_FIX]}", PAL["UM-CG-C"], False), ("R-GP-C r=1/10", PAL["R-GP-C"], False),
          ("R-CG-C r=1/10", PAL["R-CG-C"], False), ("R-CG-C r=1/10000", EXTRA[0], True),
          ("R-CG-C r=1/5", EXTRA[1], True)]
for nm in ("priv", "cap", "joint"):
    ser = []
    for lab, col, da in CURVES:
        if (lab, nm) in SURV:
            m, lo, hi = SURV[(lab, nm)]
            ser.append((lab, col, [(float(d), float(m[j]), float(lo[j]), float(hi[j])) for j, d in enumerate(DELTA)], da))
    svg(ser, "excess magnitude delta", "trajectory mass with worst excess > delta",
        f"V43-S preview: {nm} excess survival, eps = 0.1", OUT / f"fig_survival_{nm}.svg", step=True, ylim=(0, 1))
print(json.dumps({k: v for k, v in res.items() if k not in ("missing_eps",)}, indent=1, default=str)[:5000])
