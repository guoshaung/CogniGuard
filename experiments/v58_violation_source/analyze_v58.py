"""V58 aggregation: analyze_v58.py <dev|formal>.  dev prints correctness and shapes only (no value of any method).

Per draw s: mean over the instances that have an actual test view and whose support received >= 1 simulated test submission in
s (same instances for A and B; task metrics also need a judged task).  A, B = mean over draws, interval = 2.5-97.5 % of the
draws.  C = mean over all instances with an actual test view.  No pass criterion, no significance test.
"""
import csv
import json
import os
import sys
from pathlib import Path

import core_v58 as K
import numpy as np
from run_v58 import KEYS, OUT

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
NAME = {"V41-CG-C": "default (V41-CG-C)", K.ROB: "robust (R-CG-C, K=5, r=1/10)"}
f6 = lambda x: "" if x is None or not np.isfinite(x) else f"{x:.6g}"  # noqa: E731


def load(c, stage, scen):
    z = np.load(OUT / f"eval_{c}_{stage}_{scen}.npz")
    return {k: z[k] for k in z.files}


def mean(X, ok):
    """instances x draws -> per-draw mean over ok and defined instances."""
    k = ok & ~np.isnan(X)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(k, np.nan_to_num(X), 0).sum(0) / k.sum(0)


def table(Z, sel, m, met):
    """(A per draw, B per draw, C, n instances) of one metric for one method and one instance selection."""
    has = Z["has"] & sel
    ok = Z["use"] & has[:, None]

    def get(v, key, arm):
        X = Z[f"{arm}@{v}"][:, :, KEYS.index(key)]
        return mean(X, ok if v != "C" else has[:, None])
    if met == "gain":
        def g(v):
            a, b, d = (get(v, "SU", x) for x in (m, "ALLX", "NONE"))
            with np.errstate(invalid="ignore", divide="ignore"):
                return np.where(d - b >= .02, (a - b) / (d - b), np.nan)
        f = g
    elif met == "SSU_minus_ALLX":
        f = lambda v: get(v, "SSU", m) - get(v, "SSU", "ALLX")  # noqa: E731
    else:
        f = lambda v: get(v, met, m)  # noqa: E731
    base = "SU" if met in ("gain", "SSU_minus_ALLX", "SU", "SSU") else met
    n = int((has & ~np.isnan(Z[f"{m}@C"][:, 0, KEYS.index(base)])).sum())
    return f("A"), f("B"), float(f("C")[0]), n


def stats(A, B, C, n):
    def s(x):
        x = x[np.isfinite(x)]
        return (float(x.mean()), *map(float, np.percentile(x, [2.5, 97.5]))) if len(x) else (np.nan,) * 3
    a, b, d = s(A), s(B), s(B - A)
    k = np.isfinite(B)
    return {"n_instances": n, "C": C, "A": a[0], "A_lo": a[1], "A_hi": a[2], "B": b[0], "B_lo": b[1], "B_hi": b[2],
            "B_minus_A": d[0], "B_minus_A_lo": d[1], "B_minus_A_hi": d[2], "C_minus_B": C - b[0],
            "share_draws_B_ge_C": float((B[k] >= C - 1e-12).mean()) if k.any() and np.isfinite(C) else np.nan,
            "mc_se_A": float(np.nanstd(A) / np.sqrt(max(k.sum(), 1))), "mc_se_B": float(np.nanstd(B) / np.sqrt(max(k.sum(), 1)))}


def ci(Z, sel, m, seed):
    """registered resampling of V49B / V56 (question-stratified, instances resampled, 10,000)."""
    os.environ.setdefault("V49_RUN_DIR", os.environ["V58_RUNS_REFACTORY"])
    sys.path.insert(0, str(K.EXP / "v49_real_programs"))
    import analyze_v49b as A
    d = Z[f"{m}@C"][:, 0, KEYS.index("SSU")] - Z["ALLX@C"][:, 0, KEYS.index("SSU")]
    cl = {}
    for (q, _), x, h in zip(Z["units"], d, Z["has"] & sel):
        if h and not np.isnan(x):
            cl.setdefault(q, []).append([x])
    e = A.boot(cl, 10_000, seed)
    return [float(x) for x in np.percentile(e, [2.5, 97.5])]


def main():
    stage = sys.argv[1]
    out = RES if stage == "formal" else OUT / "dev_results"
    out.mkdir(exist_ok=True)
    mets = KEYS + ["gain", "SSU_minus_ALLX"]
    dec, svc, sen, info, seed = [], [], [], {}, 58000
    for c in K.COURSES:
        for scen in K.SCEN:
            Z = load(c, stage, scen)
            qs = list(dict.fromkeys(Z["units"][:, 0]))
            for q in ["all"] + qs:
                sel = np.ones(len(Z["has"]), bool) if q == "all" else Z["units"][:, 0] == q
                h = Z["has"] & sel
                info[f"{c}/{scen}/{q}"] = {"instances": int(sel.sum()), "with_test_view": int(h.sum()),
                                           "share_not_counted": float(1 - Z["use"][h].mean())}
                for m in K.METHODS:
                    for met in mets:
                        s = {"course": c, "question": q, "method": NAME.get(m, m), "metric": met, **stats(*table(Z, sel, m, met))}
                        if scen == "main" and met != "SSU_minus_ALLX":
                            dec.append(s)
                        elif scen == "main" and m != "ALLX":
                            seed += 1
                            lo, hi = ci(Z, sel, m, seed)
                            svc.append({**s, "C_ci_lo": lo, "C_ci_hi": hi})
                        if q == "all" and (scen != "main" or met in mets):
                            sen.append({"scenario": scen, **s})
    for n, rows in (("decomposition", dec), ("service_vs_refuse", svc), ("sensitivity", sen)):
        with open(out / f"{n}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, list(rows[0]))
            w.writeheader()
            w.writerows({k: f6(v) if isinstance(v, float) else v for k, v in r.items()} for r in rows)
    ident = max(abs(r["A"] + r["B_minus_A"] + r["C_minus_B"] - r["C"]) for r in dec if np.isfinite(r["C"]) and np.isfinite(r["A"]))
    chk = {"identity_max_error": ident, "coverage": info}
    for c in K.COURSES:
        parts = [json.loads(f.read_text()) for f in sorted(OUT.glob(f"check_{c}_{stage}_*of*.json"))]
        tot = {}
        for p in parts:
            for k, v in p.items():
                if isinstance(v, dict):
                    tot[k] = {a: tot.get(k, {}).get(a, 0) + b for a, b in v.items()}
                else:
                    tot[k] = max(tot.get(k, 0), v) if "max" in k else tot.get(k, 0) + v
        chk[c] = tot
        rp = OUT / f"reproduce_{c}.json"
        chk[c]["reproduce"] = {k: v for k, v in json.loads(rp.read_text()).items() if k != "any_mass"}
    (out / "checks.json").write_text(json.dumps(chk, indent=1))
    if stage == "formal":
        pub = {("refactory", "V41-CG-C"): (35.4, 24.6, 6.3), ("refactory", K.ROB): (11.6, 7.5, 2.3),
               ("introclass", "V41-CG-C"): (43.1, 37.6, 23.3), ("introclass", K.ROB): (30.8, 25.6, 13.9)}
        with open(out / "reproduce.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["course", "method", "excess_above", "published_percent", "recomputed_percent"])
            for (c, m), v in pub.items():
                x = json.loads((OUT / f"reproduce_{c}.json").read_text())["any_mass"][m]
                for d, a, b in zip(K.DEL, v, x):
                    w.writerow([c, NAME[m], d, a, f"{100 * b:.4f}"])
    print("rows", len(dec), len(svc), len(sen), "identity", ident)
    print(json.dumps({k: chk[k] for k in K.COURSES}))


if __name__ == "__main__":
    main()
