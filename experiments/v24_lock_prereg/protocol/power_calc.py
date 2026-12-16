"""Sample-size / power calculations for PROTOCOL_DRAFT.md (v24 lock pre-registration).

Read-only inputs: experiments/v23_core_question/optimal/results/ds_part{A,B,C}.json.gz (KM-v1, frozen DS seeds
200000-200399; used ONLY as variance / shape estimates, never as evidence for the v24 hypotheses).
No new instance is generated, no formal seed is touched.

    PYTHONPATH=. python experiments/v24_lock_prereg/protocol/power_calc.py      # -> power_calc.json + stdout tables

Sections
  1  exact binomial (Clopper-Pearson): zero-event upper bounds, one-sided test power p0 vs p1, STOP-rule power
  2  design effect of (seed x tau) clustering
  3  utility gap (U* - U_ctrl): per-seed cluster SDs from v23, n for one-sided tests / CI half-widths,
     plus a cluster-bootstrap simulation on the empirical (zero-inflated) distribution
  4  attributable lock loss E = mean over seeds of loss * 1{avoidable joint-specific lock}: GO / STOP rule power
     by simulation (incidence p x empirical conditional severity from v23)
  5  paired controller differences (recovery comparisons): SDs and MDEs
"""
from __future__ import annotations

import collections
import gzip
import json
import math
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
V23 = HERE.parents[1] / "v23_core_question" / "optimal" / "results"
RNG = np.random.default_rng(20261216)
ALPHA = 0.05
POWER = 0.80
Z = stats.norm.ppf

# expected number of base instances (seeds that pass the validity filter) per family; ratios from frozen runs
EXPECTED = {
    "a_frozen_DS": {"seeds": 400, "instances": 370, "units": 690},          # dual.run on 200000-200399
    "a_frozen_D1": {"seeds": 400, "instances": 357, "units": 520},          # v21_theory_d1fifth 'old'
    "b_new_DS_1000": {"seeds": 1000, "instances": 925, "units": 1725},      # 370/400, 690/370 extrapolated
    "b_new_D1_1000": {"seeds": 1000, "instances": 898, "units": 1345},      # v21_theory_d1fifth 'new' ratio
    "d_edu_500": {"seeds": 500, "instances": 2500, "units": 5000},          # 5 scenarios x 2 taus (P1: 0 filtered)
}


# ------------------------------------------------------------------------------------------------ 1 binomial
def cp_upper(k, n, conf=0.95, one_sided=True):
    a = 1 - conf if one_sided else (1 - conf) / 2
    return 1.0 if k >= n else stats.beta.ppf(1 - a, k + 1, n - k)


def cp_lower(k, n, conf=0.95, one_sided=True):
    a = 1 - conf if one_sided else (1 - conf) / 2
    return 0.0 if k == 0 else stats.beta.ppf(a, k, n - k + 1)


def n_zero_event(p_bound, conf=0.95, one_sided=True):
    a = 1 - conf if one_sided else (1 - conf) / 2
    return math.ceil(math.log(a) / math.log(1 - p_bound))


def exact_test_n(p0, p1, alpha=ALPHA, power=POWER, nmax=20000):
    """Smallest n such that the one-sided exact binomial test of H0: p <= p0 (reject if X >= c) has power >= power
    at p1 (power is saw-toothed in n; we report the first n from which power stays >= target for 20 more n)."""
    ok_run = 0
    for n in range(10, nmax):
        c = int(stats.binom.isf(alpha, n, p0)) + 1           # P(X >= c | p0) <= alpha
        while stats.binom.sf(c - 1, n, p0) > alpha:
            c += 1
        pw = stats.binom.sf(c - 1, n, p1)
        ok_run = ok_run + 1 if pw >= power else 0
        if ok_run == 20:
            return n - 19
    return None


def go_power(n, p_true, thr=0.01, conf=0.95):
    """P(two-sided-95% CP lower bound > thr) under p_true  (GO incidence gate)."""
    ks = np.arange(n + 1)
    ok = np.array([cp_lower(k, n, conf, one_sided=False) > thr for k in ks])
    return float(stats.binom.pmf(ks, n, p_true)[ok].sum())


def stop_power(n, p_true, thr=0.01, conf=0.95):
    """P(two-sided-95% CP upper bound < thr) under p_true  (STOP incidence gate)."""
    ks = np.arange(n + 1)
    ok = np.array([cp_upper(k, n, conf, one_sided=False) < thr for k in ks])
    return float(stats.binom.pmf(ks, n, p_true)[ok].sum())


# ------------------------------------------------------------------------------------------------ v23 inputs
def load_v23():
    out = {}
    for part in "ABC":
        rows = [r for r in json.load(gzip.open(V23 / f"ds_part{part}.json.gz", "rt"))["rows"] if "error" not in r]
        recs = []
        for r in rows:
            if part == "A":
                ps, ep = r["per_seq"], r["episodes"]
                ustar = float(np.mean([ps[e]["U_ub_f"] for e in ep]))
                ctrl = {a: float(np.mean([ps[e]["ctrl"][a]["bayes"] for e in ep]))
                        for a in ("IMMEDIATE", "OPD_UNI", "OPT_MENU")}
            else:
                ustar = r["U_NA_ub"]
                ctrl = {a: r["ctrl"][a]["bayes"] for a in ("IMMEDIATE", "OPD_UNI", "OPT_MENU")}
            recs.append({"seed": r["seed"], "tau": r["tau"], "U": ustar, **ctrl})
        out[part] = recs
    return out


def cluster_means(recs, f):
    by = collections.defaultdict(list)
    for r in recs:
        by[r["seed"]].append(f(r))
    return np.array([np.mean(v) for v in by.values()]), by


def icc_pairs(by):
    pairs = np.array([v for v in by.values() if len(v) == 2])
    if len(pairs) < 5 or pairs.std() == 0:
        return None
    return float(np.corrcoef(pairs[:, 0], pairs[:, 1])[0, 1])


def n_one_sample(sd, delta, alpha=ALPHA, power=POWER):
    return math.ceil(((Z(1 - alpha) + Z(power)) * sd / delta) ** 2)


def boot_power_mean(x, n, mu_target, thr, side, reps=400, B=800):
    """Scale the empirical cluster distribution x to mean mu_target (keeps the zero mass), draw n clusters,
    percentile bootstrap 95% two-sided CI; return P(lower > thr) if side=='go' else P(upper < thr)."""
    xs = x * (mu_target / x.mean())
    hit = 0
    for _ in range(reps):
        s = RNG.choice(xs, n)
        bm = RNG.choice(s, (B, n)).mean(1)
        lo, hi = np.percentile(bm, [2.5, 97.5])
        hit += (lo > thr) if side == "go" else (hi < thr)
    return hit / reps


# ------------------------------------------------------------------------------------------------ 4 lock loss
def sim_lock_rule(n, p, sev, E_thr=0.005, p_thr=0.01, reps=400, B=800):
    """Per seed: event ~ Bernoulli(p); loss ~ empirical severity distribution sev (given event), else 0.
    GO  = CP-lower(p) > p_thr  AND  boot-lower(E) >= E_thr
    STOP= CP-upper(p) < p_thr  OR   boot-upper(E) <  E_thr
    returns (P(GO), P(STOP), P(INCONCLUSIVE)), true E."""
    go = stop = 0
    for _ in range(reps):
        ev = RNG.random(n) < p
        loss = np.where(ev, RNG.choice(sev, n), 0.0)
        k = int(ev.sum())
        if loss.sum() == 0:
            lo = hi = 0.0
        else:
            bm = RNG.choice(loss, (B, n)).mean(1)
            lo, hi = np.percentile(bm, [2.5, 97.5])
        g = cp_lower(k, n, one_sided=False) > p_thr and lo >= E_thr
        s = cp_upper(k, n, one_sided=False) < p_thr or hi < E_thr
        go += g
        stop += (s and not g)
    return go / reps, stop / reps, 1 - (go + stop) / reps, p * float(sev.mean())


def sim_rule_v24(n, p, sev, s_thr=0.02, p_thr=0.01, reps=400, B=800):
    """Recommended rule (PROTOCOL_DRAFT.md 7.3), incidence x conditional-severity part only (G_J has no proxy):
    GO   = CP-lower(p) > p_thr AND boot-lower(mean loss | lock) >= s_thr
    STOP = CP-upper(p) < p_thr OR  boot-upper(mean loss | lock) <  s_thr   (needs >= 5 lock seeds, else by p only)
    INCONCLUSIVE otherwise."""
    go = stop = 0
    for _ in range(reps):
        ev = RNG.random(n) < p
        k = int(ev.sum())
        pl, pu = cp_lower(k, n, one_sided=False), cp_upper(k, n, one_sided=False)
        if k >= 5:
            ls = RNG.choice(sev, k)
            bm = RNG.choice(ls, (B, k)).mean(1)
            lo, hi = np.percentile(bm, [2.5, 97.5])
        else:
            lo, hi = 0.0, float("inf")
        g = pl > p_thr and lo >= s_thr
        st = (pu < p_thr or hi < s_thr) and not g
        go += g
        stop += st
    return go / reps, stop / reps, round(1 - (go + stop) / reps, 3)


def main():
    res = {"expected_units": EXPECTED}
    # ---- 1
    res["zero_event_n"] = {f"{b:.3f}": {"one_sided_95": n_zero_event(b), "two_sided_95": n_zero_event(b, one_sided=False)}
                           for b in (0.005, 0.01, 0.02, 0.03)}
    res["zero_event_upper_at_n"] = {n: {"one_sided_95": cp_upper(0, n), "two_sided_95": cp_upper(0, n, one_sided=False)}
                                    for n in (300, 370, 690, 898, 925, 1345, 1725)}
    res["exact_test_n"] = {f"p0={p0},p1={p1}": exact_test_n(p0, p1)
                           for p0, p1 in ((0.01, 0.02), (0.01, 0.03), (0.01, 0.04), (0.01, 0.05), (0.02, 0.04))}
    res["incidence_gate_power"] = {}
    for n in (370, 690, 925, 1345, 1725):
        res["incidence_gate_power"][n] = {
            "GO(lower>1%)": {p: round(go_power(n, p), 3) for p in (0.02, 0.025, 0.03, 0.04, 0.05)},
            "STOP(upper<1%)": {p: round(stop_power(n, p), 3) for p in (0.0, 0.001, 0.0025, 0.005)}}
    # ---- 2 design effect
    res["design_effect"] = {f"m={m},icc={icc}": round(1 + (m - 1) * icc, 3)
                            for m in (1.5, 1.86) for icc in (0.1, 0.3, 0.5)}
    # ---- 3 gaps
    v = load_v23()
    res["v23_gap"] = {}
    for part, H in (("B", 2), ("C", 3), ("A", "5-seq-known(UB)")):
        for arm in ("IMMEDIATE", "OPD_UNI", "OPT_MENU"):
            x, by = cluster_means(v[part], lambda r, a=arm: max(0.0, r["U"] - r[a]))
            units = np.array([max(0.0, r["U"] - r[arm]) for r in v[part]])
            res["v23_gap"][f"{part}_H{H}_{arm}"] = {
                "n_units": len(units), "n_seeds": len(x), "mean": round(float(units.mean()), 4),
                "sd_unit": round(float(units.std(ddof=1)), 4), "sd_seed": round(float(x.std(ddof=1)), 4),
                "frac_unit_pos": round(float((units > 1e-6).mean()), 3), "icc_tau_pairs": icc_pairs(by)}
    xB, _ = cluster_means(v["B"], lambda r: max(0.0, r["U"] - r["IMMEDIATE"]))
    xC, _ = cluster_means(v["C"], lambda r: max(0.0, r["U"] - r["IMMEDIATE"]))
    res["gap_n_normal"] = {}
    for name, sd in (("B_IMM_sd_seed", xB.std(ddof=1)), ("C_IMM_sd_seed", xC.std(ddof=1))):
        res["gap_n_normal"][name] = {
            "sd": round(float(sd), 4),
            **{f"detect mu={mu} vs 0.01 (one-sided)": n_one_sample(sd, mu - 0.01) for mu in (0.015, 0.02, 0.036, 0.05)},
            **{f"CI95 half-width {h}": math.ceil((1.96 * sd / h) ** 2) for h in (0.0025, 0.005, 0.01)}}
    res["gap_boot_power"] = {}
    for n in (150, 300, 600, 925):
        res["gap_boot_power"][n] = {
            "GO lower>0.01 | mu=0.015": boot_power_mean(xB, n, 0.015, 0.01, "go"),
            "GO lower>0.01 | mu=0.02": boot_power_mean(xB, n, 0.02, 0.01, "go"),
            "STOP upper<0.01 | mu=0.005": boot_power_mean(xB, n, 0.005, 0.01, "stop")}
    # ---- 4 lock loss (severity = positive IMMEDIATE gaps of v23 H=2 / H=3 units, used as a SHAPE proxy only)
    sevB = np.array([r["U"] - r["IMMEDIATE"] for r in v["B"] if r["U"] - r["IMMEDIATE"] > 1e-6])
    sevC = np.array([r["U"] - r["IMMEDIATE"] for r in v["C"] if r["U"] - r["IMMEDIATE"] > 1e-6])
    res["severity_proxy"] = {"B_H2": {"n": len(sevB), "mean": round(float(sevB.mean()), 4),
                                      "median": round(float(np.median(sevB)), 4), "p90": round(float(np.percentile(sevB, 90)), 4)},
                             "C_H3": {"n": len(sevC), "mean": round(float(sevC.mean()), 4),
                                      "median": round(float(np.median(sevC)), 4), "p90": round(float(np.percentile(sevC, 90)), 4)}}
    # rescaled severities: 'mild' halves the proxy; 'proxy' as is; 'strong' uses H=3 shape
    sev_sets = {"mild(0.5xB)": sevB * 0.5, "proxyB": sevB, "proxyC": sevC}
    res["lock_rule_sim"] = {}
    for n in (370, 925):
        for sname, sev in sev_sets.items():
            for p in (0.0, 0.005, 0.01, 0.02, 0.03, 0.05, 0.10):
                g, s, i, E = sim_lock_rule(n, p, sev)
                res["lock_rule_sim"][f"n={n},{sname},p={p}"] = {"E_true": round(E, 5), "P_GO": g, "P_STOP": s, "P_INC": round(i, 3)}
    res["rule_v24_sim"] = {}
    sev_sets2 = {"mild(0.5xB,mean~0.026)": sevB * 0.5, "proxyB(mean~0.052)": sevB, "proxyC(mean~0.078)": sevC,
                 "tiny(0.2xB,mean~0.010)": sevB * 0.2}
    for n in (370, 925, 1345):
        for sname, sev in sev_sets2.items():
            for p in (0.0, 0.005, 0.01, 0.02, 0.03, 0.05):
                res["rule_v24_sim"][f"n={n},{sname},p={p}"] = dict(zip(("P_GO", "P_STOP", "P_INC"), sim_rule_v24(n, p, sev)))
    # ---- 5 paired controller differences (per seed)
    res["paired"] = {}
    for part in ("B", "C"):
        for a, b in (("OPT_MENU", "IMMEDIATE"), ("OPD_UNI", "IMMEDIATE"), ("OPT_MENU", "OPD_UNI")):
            d, _ = cluster_means(v[part], lambda r, a=a, b=b: r[a] - r[b])
            sd = float(d.std(ddof=1))
            res["paired"][f"{part}:{a}-{b}"] = {"mean": round(float(d.mean()), 4), "sd_seed": round(sd, 4),
                                                "MDE(80%,two-sided) at n=300": round((Z(0.975) + Z(0.8)) * sd / math.sqrt(300), 4),
                                                "MDE at n=925": round((Z(0.975) + Z(0.8)) * sd / math.sqrt(925), 4)}
        # recovery ratio of means (delta method) with its SE at the v23 n and at n=925
        num, _ = cluster_means(v[part], lambda r: r["OPT_MENU"] - r["IMMEDIATE"])
        den, _ = cluster_means(v[part], lambda r: r["U"] - r["IMMEDIATE"])
        R = num.mean() / den.mean()
        cov = np.cov(num, den)
        var1 = (cov[0, 0] - 2 * R * cov[0, 1] + R * R * cov[1, 1]) / den.mean() ** 2
        res["paired"][f"{part}:recovery_OPT_MENU"] = {"R": round(float(R), 3),
                                                     "SE at v23 n": round(math.sqrt(var1 / len(num)), 3),
                                                     "SE at n=925": round(math.sqrt(var1 / 925), 3)}
    (HERE / "power_calc.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
