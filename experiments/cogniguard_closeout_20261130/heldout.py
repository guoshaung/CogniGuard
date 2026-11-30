"""Close-out task 2: held-out results from EXISTING logs only (no rerun).

Formal seeds touched by earlier diagnosis / development / pre-checks are removed:
  - 200000-200199: C2 diagnosis (diag_c2.py 200000-200119, c2fix.py first-step and twostep.py 200000-200199) and the
    N = 1 regression test seeds (200000-200008) - built on the same base instances;
  - 200312, 200392: D1 safety-only pre-check before the rerun.
Held-out set = 200200-200399 minus {200312, 200392}. Same estimator as the frozen analyses: per (instance, tau)
mean over 12 sequences, paired differences, cluster bootstrap over seeds (5000, seed 20261129)."""
import gzip
import json
from pathlib import Path

import numpy as np

from experiments.cogniguard_ma_dual_20261130.analyze_ma import cluster_ci

ROOT = Path(__file__).parents[1]
HERE = Path(__file__).parent
EXCL = set(range(200000, 200200)) | {200312, 200392}


def table(util, arms, ref="OPD_UNI"):
    keys = sorted(util[ref])
    out = {"units": len(keys), "instances": len({s for s, _ in keys}),
           "utility": {a: cluster_ci([(s, util[a][(s, t)]) for s, t in keys], None) for a in arms}, "diff": {}}
    for a in arms:
        if a == ref:
            continue
        d = [(s, util[ref][(s, t)] - util[a][(s, t)]) for s, t in keys]
        m, lo, hi = cluster_ci(d, None)
        v = np.array([x for _, x in d])
        out["diff"][a] = {"mean": m, "ci95": [lo, hi], "wins": int((v > 1e-9).sum()), "losses": int((v < -1e-9).sum()),
                          "ties": int((np.abs(v) <= 1e-9).sum())}
    return out


def single(select):
    rows = json.load(gzip.open(ROOT / "cogniguard_dual_20261129" / "results" / "dual_raw.json.gz", "rt"))
    arms = ("IMMEDIATE", "MINLEAK", "MPC2", "OPD_UNI", "OPD_COMB", "OPD_PROB", "OPT_MENU")
    util = {a: {} for a in arms}
    for r in rows:
        if not select(r["seed"]):
            continue
        for tau, rr in r["res"].items():
            for a in arms:
                util[a][(r["seed"], tau)] = rr["arms"][a]["utility"]
    return table(util, arms)


def multi(select):
    rows = [r for r in json.load(gzip.open(ROOT / "cogniguard_ma_dual_20261130" / "results" / "ma_d1_main_raw.json.gz", "rt"))
            if "error" not in r]
    arms = ("IMMEDIATE", "MINLEAK", "OPD_UNI", "OPD_COMB", "OPD_PROB", "MPC2")
    util = {a: {} for a in arms}
    safety = {a: [0, 0, 0] for a in arms}
    for r in rows:
        if not select(r["seed"]):
            continue
        for tau, rr in r["res"].items():
            for a in arms:
                util[a][(r["seed"], tau)] = rr[a]["utility"]
                for p in rr[a]["per_episode"]:
                    safety[a][0] += sum(v["branches"] for v in p["audit"].values())
                    safety[a][1] += sum(v["viol"] for v in p["audit"].values())
                    safety[a][2] += p["comb"]["viol"]
    out = table(util, arms)
    out["safety_branches_probviol_combviol"] = safety
    return out


def main():
    res = {"excluded_seeds": "200000-200199, 200312, 200392",
           "single_attacker": {"all": single(lambda s: True), "heldout": single(lambda s: s not in EXCL)},
           "multi_principal_D1": {"all": multi(lambda s: True), "heldout": multi(lambda s: s not in EXCL)}}
    (HERE / "results" / "heldout.json").write_text(json.dumps(res, indent=1) + "\n")
    for k in ("single_attacker", "multi_principal_D1"):
        for sel in ("all", "heldout"):
            r = res[k][sel]
            print(k, sel, "units", r["units"], "inst", r["instances"])
            for a, d in r["diff"].items():
                print("   ", a, round(d["mean"], 4), [round(x, 4) for x in d["ci95"]], d["wins"], d["losses"], d["ties"])
            print("   util", {a: round(v[0], 3) for a, v in r["utility"].items()})
        print("   safety", res[k]["heldout"].get("safety_branches_probviol_combviol"))


if __name__ == "__main__":
    main()
