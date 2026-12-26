"""P0-2 read-only re-check of the threshold-effectiveness and risk-transfer groupings (TASK_V40.md).

Post hoc, descriptive: groups are defined by the initial best-guess success m = V1(prior) and, for the 154/177 figure,
by an outcome variable.  Nothing here replaces a preregistered result.
Inputs (frozen, read-only): raw_v32_formal/tier1 (Q-J, tau 1/2 and 3/4), raw_v32_formal/tier2 (Q-Jx, tau = (1+m)/2),
v29 formal units (CG-C and J2|IMM, layer A).  Standard library only.
"""
import csv
import glob
import json
import random
import statistics as st
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

ROOT = Path("/Users/MBP/Exp/CogniGuard")
OUT = Path(__file__).resolve().parent / "results"
EPS = 1e-10


def flag(x):
    return "+" if x > EPS else "-" if x < -EPS else "="


def delta(z, other="B4mix-same"):
    return sum(x["mass"] * (x["B5"] - x[other]) for x in z["result"]["per_decision"]) / z["result"]["H"]


def boot_ci(v, B=10000, seed=20261226):
    rng = random.Random(seed)
    n = len(v)
    ms = sorted(st.mean(rng.choice(v) for _ in range(n)) for _ in range(B))
    return ms[int(0.025 * B)], ms[int(0.975 * B) - 1]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    res = {}
    # ---------------- V32 tier 1 (tau 1/2, 3/4)
    r = [json.load(open(f)) for f in sorted(glob.glob(str(ROOT / "raw_v32_formal/tier1/*QJ_main*.json")))]
    pairs = {}
    for z in r:
        pairs.setdefault(z["seed"], {})[z["tau"]] = z
    assert len(pairs) == 300 and all(len(p) == 2 for p in pairs.values())
    rows = []
    for s, p in sorted(pairs.items()):
        m = F(p["3/4"]["V1_prior"])
        rows.append({"seed": s, "m": str(m), "m_ge_3/4": m >= F(3, 4),
                     "cg_tree_same": p["1/2"]["result"]["CG-C"]["tree"] == p["3/4"]["result"]["CG-C"]["tree"],
                     "sep_tree_same": p["1/2"]["result"]["B4mix-same"]["tree"] == p["3/4"]["result"]["B4mix-same"]["tree"],
                     "d_1/2": delta(p["1/2"]), "d_3/4": delta(p["3/4"])})
    tot = sum(x["d_1/2"] + x["d_3/4"] for x in rows)
    t1 = {}
    for ge in (True, False):
        g = [x for x in rows if x["m_ge_3/4"] == ge]
        t1["m>=3/4" if ge else "m<3/4"] = {
            "n": len(g), "cg_tree_same": sum(x["cg_tree_same"] for x in g), "sep_tree_same": sum(x["sep_tree_same"] for x in g),
            "mean_d_1/2": st.mean(x["d_1/2"] for x in g), "mean_d_3/4": st.mean(x["d_3/4"] for x in g),
            "share_of_total_gain": sum(x["d_1/2"] + x["d_3/4"] for x in g) / tot,
            "mean_d_avg": st.mean((x["d_1/2"] + x["d_3/4"]) / 2 for x in g),
            "ci_d_avg": boot_ci([(x["d_1/2"] + x["d_3/4"]) / 2 for x in g]),
            "signs_avg": dict(Counter(flag((x["d_1/2"] + x["d_3/4"]) / 2) for x in g))}
    t1["all"] = {"n": 300, "mean_d_avg": st.mean((x["d_1/2"] + x["d_3/4"]) / 2 for x in rows),
                 "ci_d_avg": boot_ci([(x["d_1/2"] + x["d_3/4"]) / 2 for x in rows])}
    # analytic check of tau_eff = max(tau, m): for m >= 3/4 both fixed taus give the same effective bound at the root
    t1["root_tau_eff_equal_count"] = sum(max(F(1, 2), F(x["m"])) == max(F(3, 4), F(x["m"])) for x in rows)
    res["v32_tier1"] = t1
    with open(OUT / "v32_tier1_per_seed.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    # ---------------- V32 tier 2 (tau = (1+m)/2)
    r2 = [json.load(open(f)) for f in sorted(glob.glob(str(ROOT / "raw_v32_formal/tier2/*QJx_main*.json")))]
    assert len(r2) == 300, len(r2)
    rows2 = []
    for z in r2:
        pd = z["result"]["per_decision"]
        others = [k for k in pd[0] if k not in ("t", "mass", "B5", "B5_kind")]
        e = {"seed": z["seed"], "m": z["V1_prior"], "tau": z["tau_value"], "m_ge_3/4": F(z["V1_prior"]) >= F(3, 4)}
        for o in ("B4mix-same", "SEP-Select", "SEP-Cert"):
            if o in others:
                e[f"d_vs_{o}"] = delta(z, o)
        rows2.append(e)
    t2 = {}
    for name, g in (("all", rows2), ("m>=3/4", [x for x in rows2 if x["m_ge_3/4"]]), ("m<3/4", [x for x in rows2 if not x["m_ge_3/4"]])):
        v = [x["d_vs_B4mix-same"] for x in g]
        t2[name] = {"n": len(g), "mean": st.mean(v), "ci_boot": boot_ci(v), "signs": dict(Counter(map(flag, v)))}
    res["v32_tier2_mid"] = t2
    with open(OUT / "v32_tier2_mid_per_seed.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows2[0]))
        w.writeheader()
        w.writerows(rows2)
    # ---------------- V29 risk transfer (CG-C minus J2|IMM, layer A)
    v = {}
    for f in glob.glob(str(ROOT / "worktrees/v29-cgc/experiments/v29_cgc/results/formal/units_w*.jsonl")):
        for line in open(f):
            if '"layer": "A"' not in line:
                continue
            a = json.loads(line)
            if a["arm"] in ("CG-C", "J2|IMM"):
                v.setdefault(a["seed"], {})[a["arm"].split("|")[0], a["tau"]] = a
    assert len(v) == 1000 and all(len(p) == 4 for p in v.values())
    t3 = {}
    for tau in ("1/2", "3/4"):
        c = Counter((flag(p["CG-C", tau]["bayes"]["bgT_post"] - p["J2", tau]["bayes"]["bgT_post"]),
                     flag(p["CG-C", tau]["bayes"]["bgS_post"] - p["J2", tau]["bayes"]["bgS_post"])) for p in v.values())
        t3[f"tau={tau}_asset_attr_signs"] = {f"{a}{b}": n for (a, b), n in c.items()}
    for ge in (True, False):
        s = [p for p in v.values() if (p["CG-C", "3/4"]["bayes"]["bgS_prior"] >= 0.75) == ge]
        sub = [p for p in s if p["CG-C", "3/4"]["bayes"]["bgT_post"] < p["J2", "3/4"]["bayes"]["bgT_post"] - EPS]
        t3["m>=3/4" if ge else "m<3/4"] = {
            "n": len(s), "asset_down": len(sub),
            "asset_down_and_attr_up": sum(p["CG-C", "3/4"]["bayes"]["bgS_post"] > p["J2", "3/4"]["bayes"]["bgS_post"] + EPS for p in sub),
            "mean_attr_diff_pp": 100 * st.mean(p["CG-C", "3/4"]["bayes"]["bgS_post"] - p["J2", "3/4"]["bayes"]["bgS_post"] for p in s),
            "cg_tree_same_across_tau": sum(p["CG-C", "1/2"]["tree_sha"] == p["CG-C", "3/4"]["tree_sha"] for p in s),
            "j2_tree_same_across_tau": sum(p["J2", "1/2"]["tree_sha"] == p["J2", "3/4"]["tree_sha"] for p in s),
            "cg_PVR_units": sum(p["CG-C", "3/4"]["eval"]["PVR"] > 0 for p in s),
            "j2_PVR_units": sum(p["J2", "3/4"]["eval"]["PVR"] > 0 for p in s)}
    t3["all_mean_attr_diff_pp"] = 100 * st.mean(p["CG-C", "3/4"]["bayes"]["bgS_post"] - p["J2", "3/4"]["bayes"]["bgS_post"] for p in v.values())
    res["v29_risk_transfer_tau_3/4"] = t3
    (OUT / "summary.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
