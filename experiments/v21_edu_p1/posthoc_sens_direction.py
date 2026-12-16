"""Post-hoc descriptive (not preregistered): direction of SENS_SKEW B0 violations; lift of P(d=1)."""
from fractions import Fraction
from experiments.v21_edu_p1 import edu_assets as EA, edu_core as EC
from experiments.cogniguard_ma_dual_20261130 import ma_d1
j = EA.oulad_joint()
down = up = 0; max_lift = 0; max_post = 0; cfg_max=None
for cfg in sorted(j):
    inst = EA.sens_instance(cfg, j[cfg], "SKEW")
    ctx = EC.EduCtx(inst, 0.75, [0, 1, 2], ())
    trees, exs = EC.build_x(ctx, "B0")
    T = ctx.T
    for t in range(3):
        i = ctx.reqs[t]
        for c in ctx.vin(i):
            gp = {kk: EC._sdist(T, ma_d1.agg_ex(g, exs[t])) for kk, g in ctx.group(trees[t], c).items()}
            for kk, g in ctx.group(trees[t + 1], c).items():
                sd = EC._sdist(T, ma_d1.agg_ex(g, exs[t + 1])); pd = gp[(kk[0], kk[1][:-1])]
                v, thr = max(sd.values()) / sum(sd.values()), max(Fraction(3, 4), max(pd.values()) / sum(pd.values()))
                p1, q1 = sd.get(1, 0) / sum(sd.values()), pd.get(1, 0) / sum(pd.values())
                if v > thr:
                    if p1 < q1: down += 1
                    else: up += 1
                if q1 > 0 and p1 / q1 > max_lift: max_lift, cfg_max = float(p1 / q1), cfg
                max_post = max(max_post, float(p1))
print("SKEW B0 violating branches: P(d=1) decreased", down, "increased", up)
print("max lift P(d=1|branch)/P(d=1|pre)", round(max_lift, 2), "max P(d=1|branch)", round(max_post, 4))
