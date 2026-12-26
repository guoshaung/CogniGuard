"""v40 P1 analysis (PROTOCOL_V40.md).  Reads results/runs/{beta,beta_repro,misspec,nu}; frozen v32 tier-1 records for
beta = 1/2.  Writes results/analysis/*.csv|json.  Unrounded values; seed-bootstrap 95% CI (B = 10,000, seed 20261226).

    nice -n 19 env PYTHONPATH=. <python> -B experiments/v40_redteam_audit/analyze_v40.py [--audit-sigma0]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
import argparse  # noqa: E402
import csv  # noqa: E402
import glob  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import statistics as st  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
RUNS = HERE / "results" / "runs"
OUT = HERE / "results" / "analysis"
ROOT = Path("/Users/MBP/Exp/CogniGuard")
EPS = 1e-10
B = 10000


def load(job):
    rows = []
    for f in sorted((RUNS / job).glob("units_w*.jsonl")):
        rows += [json.loads(x) for x in open(f)]
    return rows


def boot(v, seed=20261226):
    rng = random.Random(seed)
    n = len(v)
    if n == 0:
        return (None, None)
    ms = sorted(sum(v[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return ms[int(0.025 * B)], ms[int(0.975 * B) - 1]


def signs(v):
    c = Counter("+" if x > EPS else "-" if x < -EPS else "=" for x in v)
    return {"pos": c["+"], "zero": c["="], "neg": c["-"]}


def summ(v):
    lo, hi = boot(v)
    return {"n": len(v), "mean": st.mean(v) if v else None, "lo": lo, "hi": hi, **signs(v)}


def dj(res, other="B4mix-same"):
    return sum(d["mass"] * (d["B5"] - d[other]) for d in res["per_decision"]) / res["H"]


def lvl(res, m):
    return sum(d["mass"] * d[m] for d in res["per_decision"]) / res["H"]


def write(name, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(OUT / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


MR = ("SU_task", "refuse", "bgT_post", "bgS_post")


# ------------------------------------------------------------------------------------------------ P1-1
def p11(audit):
    frozen = {}
    for f in glob.glob(str(ROOT / "raw_v32_formal/tier1/*QJ_main*.json")):
        z = json.load(open(f))
        frozen[(int(z["seed"]), z["tau"])] = z
    rep = load("beta_repro")
    audit["beta_repro"] = {"n": len(rep), "errors": sum(r.get("error") is not None for r in rep)}
    ok = 0
    for r in rep:
        if r.get("error"):
            continue
        z = frozen[(r["seed"], r["tau"])]["result"]
        same = (r["result"]["CG-C"]["tree"] == z["CG-C"]["tree"] and r["result"]["B4mix-same"]["tree"] == z["B4mix-same"]["tree"]
                and len(r["result"]["per_decision"]) == len(z["per_decision"])
                and all(abs(a[k] - b[k]) < 1e-12 for a, b in zip(r["result"]["per_decision"], z["per_decision"])
                        for k in a if isinstance(a[k], float)))
        ok += same
    audit["beta_repro"]["identical_to_frozen"] = ok
    runs = load("beta")
    audit["beta"] = {"n": len(runs), "errors": sum(r.get("error") is not None for r in runs)}
    data = defaultdict(dict)                         # beta -> {(seed, tau): result}
    for (s, t), z in frozen.items():
        data["1/2"][(s, t)] = (z["result"], F(z["V1_prior"]))
    for r in runs:
        if r.get("error") is None:
            data[r["beta"]][(r["seed"], r["tau"])] = (r["result"], F(r["V1_prior"]))
    per_seed, out = [], {}
    for b in ("1/4", "1/2", "3/4"):
        seeds = sorted({s for s, _ in data[b]})
        comp = [s for s in seeds if all((s, t) in data[b] for t in ("1/2", "3/4"))]
        audit["beta"][f"complete_seeds_{b}"] = len(comp)
        rows = []
        for s in comp:
            ra, rb = data[b][(s, "1/2")][0], data[b][(s, "3/4")][0]
            m = data[b][(s, "3/4")][1]
            e = {"beta": b, "seed": s, "m": str(m), "m_ge_3/4": m >= F(3, 4),
                 "dJ_vs_SepMix": (dj(ra) + dj(rb)) / 2, "dJ_vs_SEPSelect": (dj(ra, "SEP-Select") + dj(rb, "SEP-Select")) / 2,
                 "J_CGC": (lvl(ra, "B5") + lvl(rb, "B5")) / 2, "J_SepMix": (lvl(ra, "B4mix-same") + lvl(rb, "B4mix-same")) / 2,
                 "dJ_tau_1/2": dj(ra), "dJ_tau_3/4": dj(rb)}
            for k in MR:
                vals = [x["CG-C"][k] - x["B4mix-same"][k] for x in (ra, rb)
                        if x["CG-C"].get(k) is not None and x["B4mix-same"].get(k) is not None]
                e[f"mr_{k}"] = st.mean(vals) if len(vals) == 2 else None
            rows.append(e)
        per_seed += rows
        o = {"dJ_vs_SepMix": summ([e["dJ_vs_SepMix"] for e in rows]),
             "dJ_vs_SEPSelect": summ([e["dJ_vs_SEPSelect"] for e in rows]),
             "J_CGC": st.mean(e["J_CGC"] for e in rows), "J_SepMix": st.mean(e["J_SepMix"] for e in rows),
             "dJ_tau_1/2": summ([e["dJ_tau_1/2"] for e in rows]), "dJ_tau_3/4": summ([e["dJ_tau_3/4"] for e in rows])}
        for g, sel in (("m>=3/4", True), ("m<3/4", False)):
            o[f"dJ_vs_SepMix_{g}"] = summ([e["dJ_vs_SepMix"] for e in rows if e["m_ge_3/4"] == sel])
        for k in MR:
            o[f"mr_{k}"] = summ([e[f"mr_{k}"] for e in rows if e[f"mr_{k}"] is not None])
        out[b] = o
    # paired change versus beta = 1/2
    base = {e["seed"]: e for e in per_seed if e["beta"] == "1/2"}
    for b in ("1/4", "3/4"):
        v = [e["dJ_vs_SepMix"] - base[e["seed"]]["dJ_vs_SepMix"] for e in per_seed if e["beta"] == b and e["seed"] in base]
        out[b]["change_vs_beta_1/2"] = summ(v)
    write("P1_1_beta_per_seed.csv", per_seed)
    return out


# ------------------------------------------------------------------------------------------------ P1-2
MIS_MET = ("cap_mass_gt_0.0", "cap_mass_gt_0.01", "cap_mass_gt_0.05", "priv_mass_gt_0.0", "priv_mass_gt_0.01",
           "priv_mass_gt_0.05", "cap_max_excess", "priv_max_excess", "SU_task", "refuse", "guess_rate", "priv_gain")


def cp_upper(k, n, a=0.05):
    if k == n:
        return 1.0
    lo, hi = 0.0, 1.0
    from math import comb
    for _ in range(60):
        mid = (lo + hi) / 2
        cdf = sum(comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(k + 1))
        if cdf > a / 2:
            lo = mid
        else:
            hi = mid
    return hi


def p12(audit):
    rows = [r for r in load("misspec") if r.get("job") == "misspec"]
    audit["misspec"] = {"n": len(rows), "errors": sum(r.get("error") is not None for r in rows),
                        "reweight_ok": sum(bool(r.get("reweight_ok")) for r in rows),
                        "sigma0_prior_changed": sum(bool(r.get("prior_changed")) for r in rows if r.get("sigma") == "0"),
                        "sigma0_tree_raw_eq_reweighted": sum(r.get("tree_sha_raw") == r.get("tree_sha") for r in rows if r.get("sigma") == "0"),
                        "sigma0_rows": sum(r.get("sigma") == "0" for r in rows)}
    by = defaultdict(dict)
    for r in rows:
        if r.get("error") is None:
            by[(r["sigma"], r["config"], r["tau"])][r["seed"]] = r
    table, pairs = [], []
    for (sg, cfg, tau), d in sorted(by.items()):
        e = {"sigma": sg, "config": cfg, "tau": tau, "n_units": len(d),
             "mean_tv_pihat": st.mean(r["tv_pihat"] for r in d.values())}
        for k in MIS_MET:
            v = [r[k] for r in d.values() if r.get(k) is not None]
            e[k] = st.mean(v) if v else None
            if k.endswith(("gt_0.0", "gt_0.01", "gt_0.05")):
                nu = sum(x > 0 for x in v)
                e[f"units_{k}"] = nu
                e[f"units_{k}_cp_hi"] = cp_upper(nu, len(v))
                lo, hi = boot(v)
                e[f"{k}_lo"], e[f"{k}_hi"] = lo, hi
            if k.endswith("max_excess"):
                e[f"{k}_max"] = max(v) if v else None
        table.append(e)
    # paired: each sigma vs sigma 0 (same config, tau), CG-C vs GP-C at each sigma
    for (sg, cfg, tau), d in by.items():
        if sg == "0":
            continue
        d0 = by.get(("0", cfg, tau), {})
        for k in ("cap_mass_gt_0.01", "priv_mass_gt_0.01", "cap_mass_gt_0.0", "priv_mass_gt_0.0", "SU_task"):
            v = [d[s][k] - d0[s][k] for s in d if s in d0 and d[s].get(k) is not None and d0[s].get(k) is not None]
            pairs.append({"compare": "sigma_vs_0", "sigma": sg, "config": cfg, "tau": tau, "metric": k, **summ(v)})
    for sg in ("0", "1/4", "1/2", "1"):
        for tau in ("1/2", "3/4"):
            a, b = by.get((sg, "CG-C[th=3/4,lam=3]", tau), {}), by.get((sg, "GP-C[th=3/4,lam=3]", tau), {})
            for k in ("cap_mass_gt_0.0", "cap_mass_gt_0.01", "priv_mass_gt_0.0", "priv_mass_gt_0.01", "SU_task", "guess_rate"):
                v = [a[s][k] - b[s][k] for s in a if s in b and a[s].get(k) is not None and b[s].get(k) is not None]
                pairs.append({"compare": "CGC_minus_GPC", "sigma": sg, "config": "", "tau": tau, "metric": k, **summ(v)})
    write("P1_2_misspec_table.csv", table)
    write("P1_2_misspec_paired.csv", pairs)
    return {"table_rows": len(table)}


def audit_sigma0(audit):
    sys.path.insert(0, str(HERE))
    import run_v40 as RV
    R = RV.v29_stack()
    rows = {(r["seed"], r["tau"], r["config"]): r for r in load("misspec") if r.get("sigma") == "0" and r.get("error") is None}
    ok = n = 0
    for seed in range(708000, 708010):
        for tau in ("1/2", "3/4"):
            for cfg in RV.MIS_CONFIGS:
                inst = RV.make_mis(R, seed, tau)
                trees, _ = R.run_cfg(inst, cfg)
                n += 1
                ok += R.tree_sha(trees) == rows[(seed, tau, cfg)]["tree_sha"]
    audit["misspec"]["sigma0_vs_plain_run_first10"] = f"{ok}/{n}"


# ------------------------------------------------------------------------------------------------ P1-3
def p13(audit):
    rows = load("nu")
    audit["nu"] = {"n": len(rows), "errors": sum(r.get("error") is not None for r in rows),
                   "excluded_nonempty": sum(bool(r.get("excluded")) for r in rows)}
    per = []
    for r in rows:
        if r.get("error") is not None:
            continue
        res = r["result"]
        e = {"seed": r["seed"], "tau": r["tau"], "tau_value": r["tau_value"], "m": r["V1_prior"], "n_worlds": r["n_worlds"],
             "class": r.get("class"), "dJ_vs_SepMix": dj(res), "dJ_vs_SEPSelect": dj(res, "SEP-Select"),
             "J_CGC": lvl(res, "B5"), "J_SepMix": lvl(res, "B4mix-same"),
             "CGC_viol_C0.75x3": res["CG-C"].get("R_C0.75x3:viol"), "CGC_PVR": res["CG-C"].get("PVR"),
             "SepMix_viol_C0.75x3": res["B4mix-same"].get("R_C0.75x3:viol"), "SepMix_PVR": res["B4mix-same"].get("PVR")}
        for k in MR:
            a, b = res["CG-C"].get(k), res["B4mix-same"].get(k)
            e[f"mr_{k}"] = None if a is None or b is None else a - b
        per.append(e)
    write("P1_3_nu_per_unit.csv", per)
    out = {}
    for tau in ("mid", "3/4"):
        g = [e for e in per if e["tau"] == tau]
        o = {"dJ_vs_SepMix": summ([e["dJ_vs_SepMix"] for e in g]), "dJ_vs_SEPSelect": summ([e["dJ_vs_SEPSelect"] for e in g]),
             "J_CGC": st.mean(e["J_CGC"] for e in g) if g else None, "J_SepMix": st.mean(e["J_SepMix"] for e in g) if g else None,
             "CGC_units_viol": sum((e["CGC_viol_C0.75x3"] or 0) > 0 for e in g), "CGC_units_PVR": sum((e["CGC_PVR"] or 0) > 0 for e in g),
             "m_dist": dict(Counter(e["m"] for e in g))}
        for k in MR:
            o[f"mr_{k}"] = summ([e[f"mr_{k}"] for e in g if e[f"mr_{k}"] is not None])
        out[tau] = o
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit-sigma0", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    audit = {}
    res = {"P1_1_beta": p11(audit), "P1_2_misspec": p12(audit), "P1_3_nu": p13(audit)}
    if a.audit_sigma0:
        audit_sigma0(audit)
    cpu = {}
    for j in ("beta_repro", "beta", "misspec", "nu", "smoke_repro", "smoke_beta", "smoke_mis", "smoke_nu"):
        cpu[j] = sum(json.loads(f.read_text())["cpu_s"] for f in (RUNS / j).glob("cpu_w*.json")) / 3600
    res["cpu_h"] = cpu
    res["audit"] = audit
    (OUT / "summary.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
