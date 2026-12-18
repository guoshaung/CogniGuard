"""Inventory values for finite-event models DS / D1 / G5 / E-V1 (+ OpenMAIC hostinf B3/B4 rows of v22). Read-only, zero API.

Sources (completed files only; the running regress jsonl s1_ds.jsonl / s1_d1.jsonl are NOT read):
  KM-v1 frozen controllers audited under KM-v2 (S0): v27-scale/experiments/v27/regress/results/s0_km2_audit_{ds,g5,d1_main}_summary.json
  KM-v2 regress S1 for G5 (complete, 896 rows):     v27-scale/experiments/v27/regress/results/s1_g5.jsonl.gz
  v22 exact inference metrics (KM-v1 controllers):  v28-review/experiments/v22_infer_risk_audit/metrics/tables_all.csv
Output: ../values/finite.json
"""
import csv, gzip, json
from fractions import Fraction
from pathlib import Path

WT = Path("/Users/MBP/Exp/CogniGuard/worktrees")
R = WT / "v27-scale/experiments/v27/regress/results"
OUT = Path(__file__).resolve().parent.parent / "values" / "finite.json"
res = {}

# S0: KM-v1 frozen arms, KM-v2 audit. ARR-unit = unit (instance, tau) with any KM-v2 violating positive-probability terminal branch.
s0 = {}
for fam, fn in (("DS", "s0_km2_audit_ds_summary.json"), ("G5", "s0_km2_audit_g5_summary.json"), ("D1", "s0_km2_audit_d1_main_summary.json")):
    d = json.load(open(R / fn))
    for a, v in d["arms"].items():
        c = v.get("counts", v)
        row = {k: c.get(k) for k in ("units", "units_with_km2_violation", "km2_final", "final_branches", "final_nodes", "km2_mass_true_x1e12")}
        if fam == "D1":   # D1 summary uses different key names (units_with_km2, km2_viol_nodes, nodes, km1_viol_nodes)
            row.update({"units_with_km2_violation": c.get("units_with_km2"), "km2_final": c.get("km2_viol_nodes"),
                        "final_nodes": c.get("nodes"), "km1_viol_nodes": c.get("km1_viol_nodes")})
        if row["units"] and row.get("units_with_km2_violation") is not None:
            row["unit_rate"] = round(row["units_with_km2_violation"] / row["units"], 4)
        if row.get("km2_mass_true_x1e12"):
            # mean over units x 12 episodes of the true-world violation probability (S0_RESULTS column "真实世界下违规概率")
            row["true_world_viol_prob_mean"] = round(row["km2_mass_true_x1e12"] / 1e12 / (row["units"] * 12), 4)
        s0[f"{fam}/{a}"] = row
    s0[f"{fam}/_raw_keys"] = sorted(next(iter(d["arms"].values())).keys())
res["S0_km1_controllers_under_km2"] = s0

# S1 G5 (KM-v2 regress, complete). Per arm: units with KM-v2 mass > 0, units with inference violation, mean exact true-world utility.
s1 = {}
for l in gzip.open(R / "s1_g5.jsonl.gz", "rt"):
    r = json.loads(l)
    d = s1.setdefault(r["method"], {"units": 0, "km2_units": 0, "km1_units": 0, "pviol_units": 0, "U_sum": Fraction(0), "km2_mass_sum": Fraction(0),
                                    "ok": 0, "seeds": set(), "episodes": 0, "ep_joint_clean": 0})
    d["units"] += 1; d["ok"] += bool(r["ok"]); d["seeds"].add(r["seed"])
    d["km2_units"] += Fraction(r["km2_mass"]) > 0; d["km1_units"] += Fraction(r["km1_mass"]) > 0; d["pviol_units"] += int(r["p_viol"]) > 0
    d["U_sum"] += Fraction(r["U_x_mean"]); d["km2_mass_sum"] += Fraction(r["km2_mass"])
    for e in r["per_episode"]:
        d["episodes"] += 1
        d["ep_joint_clean"] += Fraction(e["km2_mass"]) == 0 and int(e["p_viol"]) == 0
for m, d in s1.items():
    n = d["units"]
    d["seeds"] = len(d["seeds"])
    d["U_x_mean"] = round(float(d.pop("U_sum") / n), 4)
    d["km2_mass_mean"] = round(float(d.pop("km2_mass_sum") / n), 6)
    d["km2_unit_rate"] = round(d["km2_units"] / n, 4)
    d["pviol_unit_rate"] = round(d["pviol_units"] / n, 4)
res["S1_G5_regress"] = s1

# v22 tables: V1_post = E[max_s P(s,O)] (Bayes-optimal guess success of the private secret), cum_viol_rel = P(exists t: V1 rises over max(tau, previous)),
# hist_max_p_true = E[max_t P(s*|H_t)].
t = list(csv.DictReader(open(WT / "v28-review/experiments/v22_infer_risk_audit/metrics/tables_all.csv")))
v22 = {}
for r in t:
    if r["source"] in ("DS", "G5(DS subset)", "D1", "OPENMAIC"):
        v22[f"{r['source']}/{r['group']}"] = {k: (round(float(r[k]), 4) if r[k] not in ("", None) else None)
                                              for k in ("n_slots", "V1_prior", "V1_post", "V1_gain_add", "cum_viol_rel", "cum_viol_fixed_tau", "hist_max_V1", "hist_max_p_true", "lit_guess_actual")}
res["v22_inference"] = v22

OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
print("wrote", OUT)
