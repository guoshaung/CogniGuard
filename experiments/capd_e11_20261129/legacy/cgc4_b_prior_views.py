"""Legacy check 1: in CGC4 Task B (332 unknown-view instances), how many CANDIDATE attacker views already have a
cell-prior V1 above tau? Run from a checkout of exp/cogniguard-cgc-v4 (8491a84):
  PYTHONPATH=<cgc4 checkout> python cgc4_b_prior_views.py
Rebuilds each instance with the same RNG draws as b_exp.run (read-only; nothing in the frozen branch is changed)."""
import gzip
import json
import random

from experiments.cogniguard_cgc4 import b_exp as B

rows = json.load(gzip.open("experiments/cogniguard_cgc4/results/b_raw.json.gz", "rt"))["unknown_view"]
vtot = vover = per_model = inst_any = 0
mass = 0.0
for r in rows:
    T = B.table(r["name"])
    rng = random.Random(r["seed"])
    x = rng.choices(range(len(T.prior)), weights=T.prior)[0]
    base, unc, p, vt = B.belief(T, rng, r["belief"])
    vt = {v: pr for v, pr in vt.items() if not T.cov[v]}
    z = sum(vt.values())
    vt = {v: pr / z for v, pr in vt.items()}
    models = {"exact": vt}
    if r["belief"] == "corr":
        models["product_approx"] = B.product_of(vt, unc, base)
    hit = False
    for name, views in models.items():
        if name not in r["res"]:
            continue
        per_model += 1
        for v, pr in views.items():
            vtot += 1
            if B.cell_prior_V1(T, B.cell(T, v, x)) > r["tau"] + 1e-9:
                vover += 1
                mass += pr
                hit = True
    inst_any += hit
print(json.dumps({"instances": len(rows), "model_instances": per_model, "candidate_views": vtot,
                  "views_prior_above_tau": vover, "share_views": vover / vtot, "instances_with_such_view": inst_any,
                  "share_instances": inst_any / len(rows), "mean_belief_mass_on_such_views": mass / per_model}))
