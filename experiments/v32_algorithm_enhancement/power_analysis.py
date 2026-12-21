"""Power and sample size from the fixed-threshold dev run (results/power_dev.jsonl) -> results/power_summary.json.
Unit = seed (both tau of a seed averaged).  Normal approximation + resampling power (2,000 draws of N seeds with
replacement from the dev seeds; one-sided t bounds; success rule of PREREG_A1J_R2_DRAFT)."""
import json
import math
import random
import statistics as S
from collections import defaultdict
from pathlib import Path

from scipy.stats import norm, t as tdist

HERE = Path(__file__).resolve().parent
rows = [json.loads(l) for l in (HERE / "results" / "power_dev.jsonl").read_text().splitlines()]
by = defaultdict(dict)
for r in rows:
    by[r["seed"]][r["tau"]] = r
seeds = sorted(s for s, d in by.items() if len(d) == 2)
DU, DR, ALPHA = 0.01, 0.005, 0.025


def seed_diff(s, m):
    return sum(by[s][tau]["A1-J"][m] - by[s][tau]["CG-C"][m] for tau in ("1/2", "3/4")) / 2


def per_tau(s, tau, m):
    return by[s][tau]["A1-J"][m] - by[s][tau]["CG-C"][m]


D = {m: [seed_diff(s, m) for s in seeds] for m in ("SU_task", "bgT_post", "bgS_post")}
D["dJ_same"] = [sum(by[s][tau]["QJ"]["dJ_same"] for tau in ("1/2", "3/4")) / 2 for s in seeds]
D["dJ_sel"] = [sum(by[s][tau]["QJ"]["dJ_sel"] for tau in ("1/2", "3/4")) / 2 for s in seeds]
D["dJ_cross"] = [sum(by[s][tau]["QJ"]["dJ_cross"] for tau in ("1/2", "3/4")) / 2 for s in seeds]
D["rescue_same"] = [sum(by[s][tau]["QJ"]["rescue_mass_same"] for tau in ("1/2", "3/4")) / 2 for s in seeds]
desc = {}
for m, v in D.items():
    desc[m] = {"n_seeds": len(v), "mean": S.mean(v), "sd": S.stdev(v) if len(v) > 1 else 0.0,
               "exact_zero": sum(1 for x in v if abs(x) < 1e-15), "positive": sum(1 for x in v if x > 1e-15),
               "negative": sum(1 for x in v if x < -1e-15)}
for tau in ("1/2", "3/4"):
    for m in ("SU_task", "bgT_post", "bgS_post"):
        v = [per_tau(s, tau, m) for s in seeds]
        desc[f"{m}@tau={tau}"] = {"mean": S.mean(v), "sd": S.stdev(v), "exact_zero": sum(1 for x in v if abs(x) < 1e-15)}
neg_theorem = sum(by[s][tau]["QJ"]["neg_same"] for s in seeds for tau in ("1/2", "3/4"))
cross_gt = sum(by[s][tau]["QJ"]["cross_gt_b5"] for s in seeds for tau in ("1/2", "3/4"))


def normal_power(N):
    out = {}
    z = norm.ppf(1 - ALPHA)
    zh = norm.ppf(1 - ALPHA / 2)
    se = lambda m: desc[m]["sd"] / math.sqrt(N) if desc[m]["sd"] > 0 else 1e-12          # noqa: E731
    out["A1_utility_NI"] = float(norm.cdf((desc["SU_task"]["mean"] + DU) / se("SU_task") - z))
    out["A2_asset_improve_holm_strict"] = float(norm.cdf(-desc["bgT_post"]["mean"] / se("bgT_post") - zh))
    out["A2_privacy_improve_holm_strict"] = float(norm.cdf(-desc["bgS_post"]["mean"] / se("bgS_post") - zh))
    out["NI_privacy_0.005"] = float(norm.cdf((DR - desc["bgS_post"]["mean"]) / se("bgS_post") - z))
    out["NI_asset_0.005"] = float(norm.cdf((DR - desc["bgT_post"]["mean"]) / se("bgT_post") - z))
    out["QJ_same"] = float(norm.cdf(desc["dJ_same"]["mean"] / se("dJ_same") - z))
    return out


def tbound(v, side):
    n = len(v)
    m = S.mean(v)
    sd = S.stdev(v)
    if sd == 0:
        return m
    q = tdist.ppf(1 - ALPHA, n - 1) * sd / math.sqrt(n)
    return m - q if side == "lower" else m + q


def holm_improve(vT, vS):
    """one-sided improvement tests (mean < 0) with Holm m = 2 at ALPHA; returns set of improved sides."""
    def p(v):
        n, m, sd = len(v), S.mean(v), S.stdev(v)
        if sd == 0:
            return 1.0 if m >= 0 else 0.0
        return float(tdist.cdf(m / (sd / math.sqrt(n)), n - 1))
    ps = sorted([("T", p(vT)), ("S", p(vS))], key=lambda x: x[1])
    out = set()
    if ps[0][1] <= ALPHA / 2:
        out.add(ps[0][0])
        if ps[1][1] <= ALPHA:
            out.add(ps[1][0])
    return out


def resample_power(N, reps=2000, rng=random.Random(20261222)):
    succ = comp = defaultdict(int)
    comp = defaultdict(int)
    for _ in range(reps):
        idx = [rng.randrange(len(seeds)) for _ in range(N)]
        vU = [D["SU_task"][i] for i in idx]
        vT = [D["bgT_post"][i] for i in idx]
        vS = [D["bgS_post"][i] for i in idx]
        vJ = [D["dJ_same"][i] for i in idx]
        a1 = tbound(vU, "lower") > -DU
        imp = holm_improve(vT, vS)
        niT = tbound(vT, "upper") < DR
        niS = tbound(vS, "upper") < DR
        comp["A1"] += a1
        comp["A2_any"] += bool(imp)
        comp["A2_asset"] += "T" in imp
        comp["A2_privacy"] += "S" in imp
        comp["NI_asset"] += niT
        comp["NI_privacy"] += niS
        comp["success"] += a1 and bool(imp) and niT and niS
        comp["QJ"] += tbound(vJ, "lower") > 0
    return {k: v / reps for k, v in comp.items()}


cpu = {k: S.mean([by[s][tau][k] for s in seeds for tau in ("1/2", "3/4")]) for k in ("cpu_cgc", "cpu_a1j", "cpu_pd")}
power = {N: {"normal": normal_power(N), "resample": resample_power(N)} for N in (200, 300, 500, 1000)}
out = {"seeds_used": len(seeds), "seed_range": [seeds[0], seeds[-1]] if seeds else None, "describe": desc,
       "theorem_violations_B4mix_same_gt_B5": neg_theorem, "decisions_B4mix_cross_gt_B5": cross_gt,
       "cpu_per_unit_s": cpu, "power": power}
(HERE / "results" / "power_summary.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))


# ---------------------------------------------------------------- conservative scenarios (registered in round 4)
def scen(mean, sd, N, margin, kind):
    se = sd / math.sqrt(N)
    if kind == "NI_upper":          # H1: mean < margin  (upper bound below margin)
        return float(norm.cdf((margin - mean) / se - norm.ppf(1 - ALPHA)))
    if kind == "NI_lower":          # H1: mean > -margin
        return float(norm.cdf((mean + margin) / se - norm.ppf(1 - ALPHA)))
    if kind == "improve_holm":      # H1: mean < 0 at alpha/2
        return float(norm.cdf(-mean / se - norm.ppf(1 - ALPHA / 2)))


sdS, sdT, sdU = desc["bgS_post"]["sd"], desc["bgT_post"]["sd"], desc["SU_task"]["sd"]
scenarios = {}
for N in (200, 300, 500, 1000):
    scenarios[N] = {
        "privacy_NI_true_0": scen(0.0, sdS, N, DR, "NI_upper"),
        "privacy_NI_true_+0.0025": scen(0.0025, sdS, N, DR, "NI_upper"),
        "asset_NI_true_+0.0025": scen(0.0025, sdT, N, DR, "NI_upper"),
        "utility_NI_true_-0.005": scen(-0.005, sdU, N, DU, "NI_lower"),
        "utility_NI_true_-0.0075": scen(-0.0075, sdU, N, DU, "NI_lower"),
        "asset_improve_half_effect": scen(desc["bgT_post"]["mean"] / 2, sdT, N, None, "improve_holm"),
        "privacy_improve_half_effect": scen(desc["bgS_post"]["mean"] / 2, sdS, N, None, "improve_holm"),
    }
units_per_seed = 3                      # tau 1/2, 3/4 (main) + extension tau_mid
arm_s = 38.0                            # all registered arms + per-decision Q-J + A1-J certificates, per unit (est.)
cost = {N: {"cpu_h": N * units_per_seed * arm_s / 3600, "wall_h_4proc": N * units_per_seed * arm_s / 3600 / 4}
        for N in (200, 300, 500, 1000)}
out["scenarios"] = scenarios
out["cost_estimate"] = {"per_unit_s": arm_s, "units_per_seed": units_per_seed, "by_N": cost}
(HERE / "results" / "power_summary.json").write_text(json.dumps(out, indent=1))
print(json.dumps({"scenarios": scenarios, "cost": cost}, indent=1))
