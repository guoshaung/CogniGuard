"""V53 analysis.  Usage: analyze_v53.py <dev|formal>

Unit of analysis = instance (EduJoint: seed, both tau units one cluster; real programs: (q, i), all tau tags one
cluster).  Service gain = (SU(m) - SU(ALLX)) / (SU(NONE) - SU(ALLX)) on task-covered units (ratio of means).
Violation rates: asset R_C0.75x3:viol and privacy PVR (CogniGuard's own caps; secondary metrics in V52 terms).
Paired bootstrap over instances, B = 10,000, seed 20261228.

Primary comparisons (PREREG_V53 section 3):
  A1  EduJoint: enhanced A1J[l=3] - best external method, service gain.  For each external family, the parameter with
      both violation rates <= 1% and the highest service gain (selected on dev; if none, the smallest violation sum).
  A2  real programs, test view: robust enhanced R-A1J (lambda chosen on dev: both test-view violation rates <= 5%,
      highest service) - belief threshold (same rule, 5%), service gain.
  B1  EduJoint: service gain of A1J[l=3] minus PML-fav service linearly interpolated (between the two adjacent eps by
      asset guessing rate) at A1J[l=3]'s asset guessing rate; interpolation redone inside every bootstrap resample.
  B2  as B1 with PML2[...,attr=cap] (author decision 2026-12-28: PML2 with equal eps is identical to PML-fav).
dev    -> results/selection_v53.json and the dev values of the four comparisons (results/dev_primary.json)
formal -> results/joint_improve.csv and results/primary.json (Holm over the four)
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RAW = Path(os.environ["V53_RAW"])
B, SEED = 10_000, 20261228
EPS = ("ln1.5", "ln2", "ln2.5", "ln3", "ln4")
BT_A = [f"{k}/20" if k % 2 else None for k in range(10, 20)]


def fam_members(names):
    fams = defaultdict(list)
    for m in names:
        if m.startswith("BT"):
            fams["BT"].append(m)
        elif m.startswith("PML-fav"):
            fams["PML-fav"].append(m)
        elif m.startswith("PML2[") and m.endswith("attr=same]"):
            fams["PML2-same"].append(m)
        elif m.startswith("PML2[") and m.endswith("attr=cap]"):
            fams["PML2-cap"].append(m)
        elif m.startswith("OCB"):
            fams["OCB"].append(m)
    return fams


def load(ds, stage, view):
    tab = defaultdict(lambda: defaultdict(list))
    for f in sorted((RAW / ds / stage).glob("rows_w*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if r.get("error"):
                continue
            cl = r["seed"] if ds == "edu" else (r["q"], r["seed"])
            cov = (r["arms"]["NONE"].get(view) or {}).get("coverage")
            for m, d in r["arms"].items():
                v = d.get(view)
                if v is not None:
                    tab[cl][m].append({**v, "_cov": cov, "_tau": r["tau"], "_cpu": d["cpu_s"]})
    return tab


KEYS = ("bgT_post", "bgS_post", "refuse", "R_C0.75x3:viol", "PVR", "SSU_viol_task", "_cpu")


def arrays(tab, cl, m):
    o = {k: np.zeros(len(cl)) for k in ("su", "su0", "sux") + KEYS + tuple("n" + k for k in KEYS)}
    for j, c in enumerate(cl):
        none = {u["_tau"]: u for u in tab[c].get("NONE", [])}
        allx = {u["_tau"]: u for u in tab[c].get("ALLX", [])}
        for u in tab[c].get(m, []):
            for k in KEYS:
                if u.get(k) is not None:
                    o[k][j] += u[k]
                    o["n" + k][j] += 1
            t = u["_tau"]
            if (u["_cov"] or 0) > 0 and u.get("SU_task") is not None and t in none and t in allx:
                o["su"][j] += u["SU_task"]
                o["su0"][j] += none[t]["SU_task"]
                o["sux"][j] += allx[t]["SU_task"]
    return o


def st(o, k, idx=None):
    s = slice(None) if idx is None else idx
    if k == "gain":
        den = o["su0"][s].sum(-1) - o["sux"][s].sum(-1)
        return (o["su"][s].sum(-1) - o["sux"][s].sum(-1)) / np.where(den == 0, np.nan, den)
    n = o["n" + k][s].sum(-1)
    return o[k][s].sum(-1) / np.where(n == 0, np.nan, n)


def pick(tab, cl, members, lim):
    vals = {}
    for m in members:
        o = arrays(tab, cl, m)
        vals[m] = {"gain": float(st(o, "gain")), "rv": float(st(o, "R_C0.75x3:viol")), "pv": float(st(o, "PVR")),
                   "bgT": float(st(o, "bgT_post"))}
    ok = [m for m, v in vals.items() if v["rv"] <= lim and v["pv"] <= lim]
    if ok:
        best = max(ok, key=lambda m: (vals[m]["gain"], -members.index(m)))
        return {"method": best, "meets_limit": True, **vals[best]}, vals
    best = min(vals, key=lambda m: (vals[m]["rv"] + vals[m]["pv"], members.index(m)))
    return {"method": best, "meets_limit": False, **vals[best]}, vals


def interp_gain(tab, cl, fam, target_bgT, idx=None):
    """PML service gain at a given asset guessing rate, linear between adjacent eps (sorted by asset guessing)."""
    pts = []
    for e in EPS:
        m = fam.format(e)
        o = arrays(tab, cl, m)
        pts.append((st(o, "bgT_post", idx), st(o, "gain", idx)))
    xs = np.array([p[0] for p in pts]).T if idx is not None else np.array([p[0] for p in pts])
    ys = np.array([p[1] for p in pts]).T if idx is not None else np.array([p[1] for p in pts])
    tb = np.atleast_1d(target_bgT)
    xs, ys = np.atleast_2d(xs), np.atleast_2d(ys)
    out = np.full(len(tb), np.nan)
    for r in range(len(tb)):
        order = np.argsort(xs[r])
        x, y = xs[r][order], ys[r][order]
        if x[0] <= tb[r] <= x[-1]:
            out[r] = np.interp(tb[r], x, y)
    return out if idx is not None else float(out[0])


def comparisons(sel, et, rt):
    cle, clr = sorted(et), sorted(rt)
    rng = np.random.default_rng(SEED)
    ie = rng.integers(0, len(cle), size=(B, len(cle)))
    ir = rng.integers(0, len(clr), size=(B, len(clr))) if clr else None
    res = []

    def paired(tab, cl, idx, m1, m2, name):
        a1, a2 = arrays(tab, cl, m1), arrays(tab, cl, m2)
        d = float(st(a1, "gain") - st(a2, "gain"))
        bs = st(a1, "gain", idx) - st(a2, "gain", idx)
        return {"comparison": name, "enhanced": m1, "comparator": m2, "diff": d,
                "ci_lo": float(np.nanpercentile(bs, 2.5)), "ci_hi": float(np.nanpercentile(bs, 97.5)),
                "p_one_sided": max(float(np.mean(bs <= 0)), 1 / (B + 1)), "n_instances": len(cl)}

    best_ext = max((v for k, v in sel["edu_A"].items() if isinstance(v, dict) and "method" in v),
                   key=lambda v: v["gain"])
    res.append(paired(et, cle, ie, "A1J[l=3]", best_ext["method"], "A1 EduJoint, both caps: enhanced - best external"))
    if clr:
        res.append(paired(rt, clr, ir, sel["real_A2"]["enhanced"]["method"], sel["real_A2"]["BT"]["method"],
                          "A2 real programs test view, caps <= 5%: robust enhanced - belief threshold"))
    for name, fam in (("B1 EduJoint matched asset guessing: A1J[l=3] - PML-fav (interpolated)", "PML-fav[{}]"),
                      ("B2 EduJoint matched asset guessing: A1J[l=3] - PML2 attribute eps at the cap (interpolated)",
                       "PML2[{},attr=cap]")):
        a = arrays(et, cle, "A1J[l=3]")
        g, t = float(st(a, "gain")), float(st(a, "bgT_post"))
        pg = interp_gain(et, cle, fam, t)
        bg, bt = st(a, "gain", ie), st(a, "bgT_post", ie)
        bp = interp_gain(et, cle, fam, bt, ie)
        bs = bg - bp
        res.append({"comparison": name, "enhanced": "A1J[l=3]", "comparator": fam.format("*"), "diff": g - pg,
                    "enhanced_bgT": t, "ci_lo": float(np.nanpercentile(bs, 2.5)),
                    "ci_hi": float(np.nanpercentile(bs, 97.5)), "p_one_sided": max(float(np.mean(bs <= 0)), 1 / (B + 1)),
                    "n_instances": len(cle), "bootstrap_outside_range": int(np.isnan(bs).sum())})
    for r in res:
        r["success_lower_bound_gt_0"] = bool(r["ci_lo"] > 0)
    return res


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out, run = [0.0] * len(ps), 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


def select(stage):
    et = load("edu", stage, "model")
    cle = sorted(et)
    names = sorted({m for c in et for m in et[c]})
    sel = {"edu_A": {}}
    for fam, ms in fam_members(names).items():
        sel["edu_A"][fam], sel["edu_A"][fam + "_grid"] = pick(et, cle, sorted(ms), 0.01)
    rt = load("real", stage, "test")
    clr = sorted(rt)
    if clr:
        rnames = sorted({m for c in rt for m in rt[c]})
        bt = sorted(m for m in rnames if m.startswith("BT"))
        enh = [m for m in rnames if m.startswith("R-A1J")]
        sel["real_A2"] = {"BT": pick(rt, clr, bt, 0.05)[0], "enhanced": pick(rt, clr, enh, 0.05)[0]}
    return sel, et, rt


def summary(tab, cl):
    rows = []
    for m in sorted({m for c in tab for m in tab[c]}):
        o = arrays(tab, cl, m)
        rows.append({"method": m, "service_gain": float(st(o, "gain")),
                     **{k: float(st(o, k)) for k in KEYS}})
    return rows


def main():
    stage = sys.argv[1]
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    if stage == "dev":
        sel, et, rt = select("dev")
        (res / "selection_v53.json").write_text(json.dumps(sel, indent=1) + "\n")
        comp = comparisons(sel, et, rt)
        (res / "dev_primary.json").write_text(json.dumps(comp, indent=1) + "\n")
        print(json.dumps(comp, indent=1))
        return
    sel = json.loads((res / "selection_v53.json").read_text())
    et = load("edu", "formal", "model")
    rt = load("real", "formal", "test")
    comp = comparisons(sel, et, rt)
    for r, p in zip(comp, holm([r["p_one_sided"] for r in comp])):
        r["p_holm"] = p
    (res / "primary.json").write_text(json.dumps({"primary": comp, "selection": sel}, indent=1) + "\n")
    rows = []
    for ds, view in (("edu", "model"), ("real", "model"), ("real", "test")):
        tab = load(ds, "formal", view)
        for r in summary(tab, sorted(tab)):
            rows.append({"dataset": ds, "view": view, "n_instances": len(tab), **r})
    with open(res / "joint_improve.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(comp, indent=1))


if __name__ == "__main__":
    main()
