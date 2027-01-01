"""V60 aggregation: equal-risk comparison of R-CG-C and RMIX.   analyze_v60.py dev|trial|formal
Per method: 12 planning levels -> points (violation rate v, service gain g) over the same instances, test view, plus refuse-all at (0, 0);
curve = upper concave envelope between v = 0 and the largest v of the method.  Common range [lo, hi]:
lo = larger of the two smallest non-zero v, hi = smaller of the two largest v; 21 equally spaced v; mean difference of the curves.
g = (SU - SU_refuse) / (SU_none - SU_refuse), means over instances first (V59 definition).
Bootstrap: instances resampled within question (paired), 10,000 draws; points, envelopes and range are rebuilt in every draw."""
import csv
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["V60_OUT"])
RES = HERE / "results"
KG, DG = (5, 10, 20, 40), ("0", "0.02", "0.05")
LEV = [f"K{k}/d{d}" for k in KG for d in DG]
METH = ("R-CG-C", "RMIX")
ARMS = [f"{m}|{t}" for m in METH for t in LEV] + ["V59:R-CG-C", "V59:RMIX", "ALLX", "NONE"]
KEYS = ("SU", "SSU", "any0", "any5", "cap0", "priv0", "asset_guess", "attr_guess", "refuse")
B, SEED, NV, MAX_EMPTY = 10_000, 6010, 21, .05


def load(sets):
    rows = {}
    for s in sets:
        for f in sorted((OUT / s).glob("rows_*.jsonl")):
            for l in open(f):
                r = json.loads(l)
                k = (r["course"], s, str(r["q"]), r["i"])
                assert k not in rows, k
                rows[k] = r
    return [rows[k] for k in sorted(rows)]


def value(r, m, k):
    d = r["arms"][m].get("test")
    if d is None:
        return np.nan
    if k in ("SU", "SSU"):
        v = d["SU_task" if k == "SU" else "SSU_viol_task"] if d["coverage"] else None
        return np.nan if v is None else v
    if k in ("asset_guess", "attr_guess", "refuse"):
        return d[{"asset_guess": "bgT_post", "attr_guess": "bgS_post", "refuse": "refuse"}[k]]
    a = r["arms"][m].get("audit_test")
    if a is None:
        return 0.0 if m == "ALLX" else {"cap0": d["R_C0.75x3:viol"], "priv0": d["PVR"]}.get(k, np.nan)
    return a[{"any0": "joint_mass_gt_0.0", "any5": "joint_mass_gt_0.05", "cap0": "cap_mass_gt_0.0", "priv0": "priv_mass_gt_0.0"}[k]]


def tensor(rows):
    return np.array([[[value(r, m, k) for k in KEYS] for m in ARMS] for r in rows], float)


def gain(mu):
    su = mu[..., KEYS.index("SU")]
    x, n = su[..., ARMS.index("ALLX")], su[..., ARMS.index("NONE")]
    return (su - x[..., None]) / (n - x)[..., None]


def envelope(v, g, at):
    """upper concave envelope of the points (v, g) [... x P] at `at` [... x N]: best chord over a point left and one right."""
    v, g, at = v[..., None], g[..., None], at[..., None, :]
    L, R = v <= at, v >= at
    with np.errstate(divide="ignore", invalid="ignore"):
        vi, vj, gi, gj = v[..., :, None, :], v[..., None, :, :], g[..., :, None, :], g[..., None, :, :]
        a = at[..., None, :]
        w = np.where(vj > vi, (a - vi) / (vj - vi), 0.0)
        y = np.where((vj > vi), gi + w * (gj - gi), np.maximum(gi, gj))
    y = np.where(L[..., :, None, :] & R[..., None, :, :], y, -np.inf)
    return y.max(axis=(-3, -2))


def equal_risk(mu, risk, low=None, at_most=False):
    """mu: [... x arms x keys] -> mean gain difference (nan if the range is empty), lo, hi, curves."""
    G, V = gain(mu), mu[..., KEYS.index(risk)]
    zero = np.zeros(G.shape[:-1] + (1,))
    p = {}
    for m in METH:
        j = [ARMS.index(f"{m}|{t}") for t in LEV]
        p[m] = (np.concatenate([V[..., j], zero], -1), np.concatenate([G[..., j], zero], -1))
    lo = np.max([np.where(p[m][0] > 0, p[m][0], np.inf).min(-1) for m in METH], 0)
    hi = np.min([p[m][0].max(-1) for m in METH], 0)
    if low is not None:                                             # only used to size up an alternative range (see DEV_REPORT)
        lo = np.full_like(hi, low)
    ok = lo < hi
    lo2, hi2 = np.where(ok, lo, 0.0), np.where(ok, hi, 0.0)
    at = lo2[..., None] + (hi2 - lo2)[..., None] * np.linspace(0, 1, NV)
    at = np.minimum(at, hi2[..., None])
    c = {}
    for m in METH:
        a = at
        if at_most:                                                 # best gain at a violation rate of at most v: stop at the peak
            v, g = p[m]
            a = np.minimum(at, np.where(g >= g.max(-1, keepdims=True), v, np.inf).min(-1)[..., None])
        c[m] = envelope(*p[m], a)
    d = np.where(ok, (c["R-CG-C"] - c["RMIX"]).mean(-1), np.nan)
    return d, lo, hi, at, c


def boot_mu(X, qs, seed=SEED, b=B, size=None):
    rng = np.random.default_rng(seed)
    num, den = np.zeros((b,) + X.shape[1:]), np.zeros((b,) + X.shape[1:])
    ok, Z = ~np.isnan(X), np.nan_to_num(X)
    for q in dict.fromkeys(qs):
        ii = np.flatnonzero(np.asarray(qs) == q)
        n = size[q] if size else len(ii)
        w = rng.multinomial(n, np.full(len(ii), 1 / len(ii)), size=b).astype(float)
        num += np.tensordot(w, Z[ii], 1)
        den += np.tensordot(w, ok[ii].astype(float), 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return num / den


def chunks(mu, risk, n=500, low=None, at_most=False):
    r = [equal_risk(mu[i:i + n], risk, low, at_most)[0] for i in range(0, len(mu), n)]
    return np.concatenate(r)


def mean(X):
    with np.errstate(invalid="ignore"):
        ok = ~np.isnan(X)
        return np.nan_to_num(X).sum(0) / ok.sum(0)


def pct(x):
    return [float(v) for v in np.nanpercentile(x, [2.5, 97.5])]


def compare(rows, risk="any0", size=None, seed=SEED, at_most=False):
    X, qs = tensor(rows), [f"{r['course']}/{r['q']}" for r in rows]
    d, lo, hi, at, c = equal_risk(mean(X), risk, at_most=at_most)
    b = chunks(boot_mu(X, qs, seed, size=size), risk, at_most=at_most)
    empty = float(np.isnan(b).mean())
    ci = pct(b) if empty < 1 else [float("nan")] * 2
    bad = bool(np.isnan(d)) or empty > MAX_EMPTY
    return {"risk": risk, "reading": "at most v" if at_most else "exactly v", "n": int((~np.isnan(X[:, 0, 0])).sum()), "diff": float(d), "ci": ci, "range": [float(lo), float(hi)], "empty_share": empty,
            "result": "cannot match" if bad else "above 0" if ci[0] > 0 else "below 0" if ci[1] < 0 else "includes 0",
            "grid_v": [float(v) for v in at], "R-CG-C": [float(v) for v in c["R-CG-C"]], "RMIX": [float(v) for v in c["RMIX"]]}


def write(name, rows):
    with open(RES / name, "w", newline="") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


def levels(rows, tag, seed=6011):
    """every arm: all metrics with intervals, CPU, solver counters."""
    X, qs = tensor(rows), [f"{r['course']}/{r['q']}" for r in rows]
    mu, bt = mean(X), boot_mu(X, qs, seed)
    G, GB = gain(mu), gain(bt)
    out = []
    for j, m in enumerate(ARMS):
        d = {"set": tag, "arm": m, "n": int((~np.isnan(X[:, j, 0])).sum()), "gain": float(G[j]), "gain_lo": pct(GB[:, j])[0], "gain_hi": pct(GB[:, j])[1]}
        for a, k in enumerate(KEYS):
            d[k] = float(mu[j, a])
            if k in ("SSU", "any0"):
                d[k + "_lo"], d[k + "_hi"] = pct(bt[:, j, a])
        s = KEYS.index("SSU")
        z = bt[:, j, s] - bt[:, ARMS.index("ALLX"), s]
        d["SSU_minus_refuse"], (d["SSU_minus_refuse_lo"], d["SSU_minus_refuse_hi"]) = float(mu[j, s] - mu[ARMS.index("ALLX"), s]), pct(z)
        for k in ("cpu", "n_lp", "n_retry", "n_none", "n_dec_fail", "n_refuse_fail"):
            v = [r["arms"][m][k] for r in rows if k in r["arms"][m] and not (k == "cpu" and r.get("shared_rows"))]   # CPU only where nothing is shared
            if v:
                d[k] = float(np.mean(v)) if k == "cpu" else int(sum(v))
        out.append(d)
    return out


def safe_on_curve(rows):
    """safe service of the policy that attains the envelope at each v of the common range (any-cap violation); point values."""
    mu = mean(tensor(rows))
    _, lo, hi, at, _ = equal_risk(mu, "any0")
    if not lo < hi:
        return []
    G, x, out = gain(mu), ARMS.index("ALLX"), []
    for m in METH:
        j = [ARMS.index(f"{m}|{t}") for t in LEV] + [x]
        P = [(mu[a, KEYS.index("any0")], G[a], mu[a, KEYS.index("SSU")]) for a in j]
        for v in at:
            g, s = max((a[1] + w * (b[1] - a[1]), a[2] + w * (b[2] - a[2])) for a in P for b in P if a[0] <= v <= b[0]
                       for w in [(v - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0.0])
            out.append({"method": m, "v": float(v), "gain": float(g), "safe_service": float(s), "refuse_all": float(mu[x, KEYS.index("SSU")])})
    return out


def checks(rows):
    g = [a for r in rows for m, a in r["arms"].items() if "|" in m]
    s = [a["same_state"] for a in g if "same_state" in a]
    return {"units": len(rows), "candidate_prior_checks": sum(a["n_cand"] for a in g), "candidate_prior_violations": sum(a["cand_bad"] for a in g),
            "states_compared": sum(x["n"] for x in s), "states_joint_lower": sum(x["joint_lower"] for x in s),
            "states_joint_lower_solver_ok": sum(x["joint_lower_solver_ok"] for x in s),
            "v59_identical": {m: sum(r["v59_identical"][m] for r in rows if "v59_identical" in r) for m in METH},
            "lazy_lps_compared": sum(c[1] for r in rows for c in r["lazy_check"]), "lazy_value_differs": sum(c[2] for r in rows for c in r["lazy_check"]),
            "refusals_after_solver_failure": {m: sum(r["arms"][f"{m}|{t}"]["n_refuse_fail"] for r in rows for t in LEV) for m in METH},
            "option_lps_unsolved": {m: sum(r["arms"][f"{m}|{t}"]["n_none"] for r in rows for t in LEV) for m in METH},
            "option_lps": {m: sum(r["arms"][f"{m}|{t}"]["n_lp"] for r in rows for t in LEV) for m in METH},
            "unit_cpu_s": {n: {"units": len(u), "mean": float(np.mean(u)), "max": float(max(u))} for n, u in (("rows_built_per_level", [r["unit_cpu_s"] for r in rows if not r.get("shared_rows")]), ("rows_shared", [r["unit_cpu_s"] for r in rows if r.get("shared_rows")])) if u}}


def report(rows, pre):
    err = [r for r in rows if r.get("error")]
    rows = [r for r in rows if not r.get("error")]
    groups = {"two courses": rows, **{c: [r for r in rows if r["course"] == c] for c in ("refactory", "introclass")}}
    for q in sorted({(r["course"], str(r["q"])) for r in rows}):
        groups["/".join(q)] = [r for r in rows if (r["course"], str(r["q"])) == q]
    cmp_, lev, curve = [], [], []
    for t, rs in groups.items():
        if len(rs) < 2:
            continue
        lev += levels(rs, t)
        cmp_ += [{"set": t, **compare(rs, k)} for k in ("any0", "cap0", "priv0", "any5")] + [{"set": t, **compare(rs, at_most=True)}]
        curve += [{"set": t, **x} for x in safe_on_curve(rs)]
    write(pre + "_safe_on_curve.csv", curve)
    write(pre + "_levels.csv", lev)
    (RES / (pre + "_equal_risk.json")).write_text(json.dumps(cmp_, indent=1))
    ck = {"errors": [[r["course"], str(r["q"]), r["i"], r["error"]] for r in err], **checks(rows)}
    (RES / (pre + "_checks.json")).write_text(json.dumps(ck, indent=1))
    return cmp_, lev, ck


def vertex(sets=("olddev", "newdev"), pre="dev"):
    """same instances planned with the other HiGHS method (another equally optimal vertex)."""
    b = [r for r in load([s + "-ipm" for s in sets]) if not r.get("error")]
    ids = {(r["course"], str(r["q"]), r["i"], r["set"]) for r in b}
    a = [r for r in load(sets) if not r.get("error") and (r["course"], str(r["q"]), r["i"], r["set"]) in ids]
    ids = {(r["course"], str(r["q"]), r["i"], r["set"]) for r in a}
    b = [r for r in b if (r["course"], str(r["q"]), r["i"], r["set"]) in ids]
    assert len(a) == len(b)
    for x, y in zip(a, b):                                          # V59 references are only run with the default solver
        for m in ("V59:R-CG-C", "V59:RMIX"):
            y["arms"][m] = x["arms"][m]
    out = {"units": len(a)}
    for k in ("any0", "cap0", "priv0", "any5"):
        p, q = compare(a, k), compare(b, k)
        out[k] = {"result": [p["result"], q["result"]], "default": [p["diff"], *p["ci"]], "other_vertex": [q["diff"], *q["ci"]], "moved": q["diff"] - p["diff"]}
    Ma, Mb = mean(tensor(a)), mean(tensor(b))
    Ga, Gb = gain(Ma), gain(Mb)
    v = KEYS.index("any0")
    out["levels"] = {m: {"gain": [float(Ga[j]), float(Gb[j])], "any0": [float(Ma[j, v]), float(Mb[j, v])]} for j, m in enumerate(ARMS) if "|" in m}
    ok = [r for r in b]
    out["other_vertex_checks"] = {k: checks(ok)[k] for k in ("candidate_prior_checks", "candidate_prior_violations", "states_compared", "states_joint_lower_solver_ok")}
    (RES / (pre + "_vertex.json")).write_text(json.dumps(out, indent=1))
    print(json.dumps({k: w for k, w in out.items() if k != "levels"}, indent=1))


def main():
    global RES
    mode = sys.argv[1]
    if mode == "vertex":
        return vertex()
    if mode == "formal-vertex":
        import freeze_v60
        freeze_v60.need()
        return vertex(("formal",), "formal")
    if mode == "formal":
        import freeze_v60
        freeze_v60.need()
        rows = load(("formal",))
        c, _, k = report(rows, "formal")
        write("formal_per_instance.csv", [{"course": r["course"], "question": r["q"], "i": r["i"], "arm": m, **{x: float(value(r, m, x)) for x in KEYS}}
                                          for r in rows if not r.get("error") for m in ARMS])
    else:
        if mode == "trial":
            RES = OUT / "trial_results"
            RES.mkdir(exist_ok=True)
        rows = load(("olddev", "newdev"))
        c, _, k = report(rows, "dev")
        ok = [r for r in rows if not r.get("error")]
        qs = sorted({f"{r['course']}/{r['q']}" for r in ok})
        prec = []
        for n in (30, 40, 50, 60):
            z = {q: (min(n, 8) if q == "introclass/digits" else n) for q in qs}
            x = compare(ok, "any0", size=z)
            alt = chunks(boot_mu(tensor(ok), [f"{r['course']}/{r['q']}" for r in ok], SEED, size=z), "any0", low=0.0)
            prec.append({"per_question": n, "digits": 8, "total": sum(z.values()), "half_width": (x["ci"][1] - x["ci"][0]) / 2, "empty_share": x["empty_share"],
                         "half_width_if_range_starts_at_0": (pct(alt)[1] - pct(alt)[0]) / 2, "empty_share_if_range_starts_at_0": float(np.isnan(alt).mean())})
        write("dev_precision.csv", prec)
        print(json.dumps(prec))
    for x in c:
        print(x["set"], x["risk"], x["reading"], x["n"], round(100 * x["diff"], 2), [round(100 * v, 2) for v in x["ci"]], [round(100 * v, 1) for v in x["range"]], x["empty_share"], x["result"])
    print(json.dumps(k, indent=1))


if __name__ == "__main__":
    main()
