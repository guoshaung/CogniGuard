"""Post-hoc diagnosis of the H0 failure (formal run). Not part of the frozen analysis; read-only on raw data.
For every main-arm (seed, tau, episode) with an audited violation, rebuild that episode with the frozen code and
record, for each violating branch: the view, step, the branch's probability mass under the joint law and under the
true world, the probability M(o|y) that created it, and the item type that produced it."""
import gzip
import json
import random
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma

HERE = Path(__file__).parent
MAIN = ("IMMEDIATE", "MINLEAK", "OPD_UNI", "OPD_COMB", "OPD_PROB", "MPC2")


def main():
    rows = json.load(gzip.open(HERE / "results" / "ma_main_raw.json.gz", "rt"))
    todo = set()
    for r in rows:
        for tau, a in r["res"].items():
            for arm in MAIN + ("MD_IMM",):
                for e, p in enumerate(a[arm]["per_episode"]):
                    if any(s["viol"] for s in p["audit"].values()):
                        todo.add((r["seed"], tau, arm, e))
    out = []
    md_cases = sorted(t for t in todo if t[2] == "MD_IMM")
    main_cases = sorted(t for t in todo if t[2] != "MD_IMM")
    for seed, tau, arm, e in main_cases + md_cases[:40]:
        inst = md.make(seed, 3, 2)
        T, x = inst["T"], inst["x"]
        srng = random.Random(f"dual/seq/{seed}/{e}")
        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
        ctx = ma.Ctx(inst, float(tau), seq)
        trees, dec, _ = ma.build(ctx, arm, x)
        total = sum(w for _, w in trees[0])
        for t in range(ma.H):
            i = ctx.reqs[t]
            for c in ctx.vin(i):
                gp = {kk: ma.agg(g) for kk, g in ctx.group(trees[t], c).items()}
                for kk, g in ctx.group(trees[t + 1], c).items():
                    b = ma.agg(g)
                    pre = gp[(kk[0], kk[1][:-1])]
                    ex = AB.vmax(T, b) - ctx.thr(pre)
                    if ex > 1e-7:
                        u, o = kk[1][-1][1]
                        # probability of this output in the world(s) of the branch, relative to the pre-step weight
                        rel = sum(b.values()) / sum(pre[y] for y in b)
                        out.append({"arm": arm, "seed": seed, "tau": tau, "episode": e, "step": t, "view": "/".join(map(str, c)),
                                    "requester": i, "output": [u, list(o)], "excess": ex,
                                    "branch_mass_joint": sum(b.values()) / total,
                                    "branch_mass_true_world": sum(w for (y, _), w in g if y == x) / float(T.prior[x]),
                                    "M(o|y)_on_branch": rel, "post_support": sorted(b)})
    res = {"main_arm_violating_branches": [v for v in out if v["arm"] != "MD_IMM"],
           "md_control_sample": [v for v in out if v["arm"] == "MD_IMM"]}
    mv = res["main_arm_violating_branches"]
    res["summary"] = {
        "main_branches": len(mv),
        "main_max_branch_mass_joint": max((v["branch_mass_joint"] for v in mv), default=0.0),
        "main_max_M(o|y)": max((v["M(o|y)_on_branch"] for v in mv), default=0.0),
        "main_max_mass_true_world": max((v["branch_mass_true_world"] for v in mv), default=0.0),
        "md_sample_branches": len(res["md_control_sample"]),
        "md_min_M(o|y)": min((v["M(o|y)_on_branch"] for v in res["md_control_sample"]), default=None),
        "md_median_branch_mass_joint": sorted(v["branch_mass_joint"] for v in res["md_control_sample"])[len(res["md_control_sample"]) // 2]
        if res["md_control_sample"] else None}
    (HERE / "results" / "diag_violation.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps(res["summary"], indent=1))
    for v in mv:
        print(v["arm"], v["seed"], v["tau"], v["episode"], v["step"], v["view"], v["output"], round(v["excess"], 3),
              "%.2e" % v["branch_mass_joint"], "%.2e" % v["M(o|y)_on_branch"], v["post_support"])


if __name__ == "__main__":
    main()
