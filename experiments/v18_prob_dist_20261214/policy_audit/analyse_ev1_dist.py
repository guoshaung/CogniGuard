"""Exact distribution statistics from the cell export of export_ev1_dist.py (no sampling, no plotting).

Inputs : <ARCH>/cells/cells_<seed>.csv.gz (all 285 seeds)
Outputs (worktree, small):  stats_ev1_dist.csv, hist_ev1_dist.csv.gz, slots_ev1_paired.csv.gz, repro_check.json,
                            paired_compare.csv, decision_mass.csv
Outputs (archive, large):   branches_<arm>.csv.gz (one row per observation branch, consolidated)
Run with a Python that has pandas (.project/.venv-adv).
"""

import glob
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ARCH = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v18_probdist/policy_audit")
HERE = Path(__file__).parent
if len(sys.argv) > 2:                       # test mode: <arch dir> <out dir>
    ARCH, HERE = Path(sys.argv[1]), Path(sys.argv[2])
ARMS = ["IMMEDIATE", "OPD_UNI", "MD_IMM", "NO_COMB_IMM", "I_ONLY_IMM"]
BKEY = ["experiment", "arm", "instance_id", "tau", "episode", "step", "view", "branch_id"]
SLOT = ["arm", "instance_id", "tau", "episode", "step", "view"]

files = sorted(glob.glob(str(ARCH / "cells" / "cells_*.csv.gz")))
print("cell files", len(files), flush=True)
dt = {"v_A0": "string", "v_A1": "string", "v_A1R": "string", "v_A4_full": "string", "v_A4_ver": "string",
      "v_A4_nov": "string", "a4_ver_version": "string", "branch_obs": "string", "view": "string"}
df = pd.concat((pd.read_csv(f, dtype=dt, keep_default_na=False, na_values={"a1_posterior_map": [""],
                "a4_full_posterior_map": [""], "a4_ver_posterior_map": [""], "a4_ver_tau_eff": [""]})
                for f in files), ignore_index=True)
for c in ("v_A0", "v_A1", "v_A1R", "v_A4_full", "v_A4_ver", "v_A4_nov", "a4_ver_version"):
    df[c] = df[c].fillna("")
print("cells", len(df), flush=True)

# ---------------------------------------------------------------- reproduction checks from the cells
rep = {}
for arm in ARMS:
    a = df[df.arm == arm]
    viol = a.oracle_truth == "viol"
    r = {"cells": int(len(a)), "nodes": int(a.n_nodes.sum()), "weight": float(a.cell_weight.sum()),
         "viol_nodes": int(a.n_nodes[viol].sum()), "viol_weight": float(a.cell_weight[viol].sum()),
         "A1_PASS_on_viol_nodes": int(a.n_nodes[viol & (a.v_A1 == "PASS")].sum()),
         "A1_PASS_on_viol_weight": float(a.cell_weight[viol & (a.v_A1 == "PASS")].sum()),
         "A1_disagree_nodes": int(a.n_nodes[(viol & (a.v_A1 != "VIOLATION")) | (~viol & (a.v_A1 != "PASS"))].sum())}
    if arm != "I_ONLY_IMM":
        r["A4full_disagree_nodes"] = int(a.n_nodes[(viol & (a.v_A4_full != "VIOLATION")) |
                                                   (~viol & (a.v_A4_full != "PASS"))].sum())
        r["A0_ne_A1_nodes"] = int(a.n_nodes[a.v_A0 != a.v_A1].sum())
        if (a.v_A4_ver != "").any():
            r["Cver_EVIDENCE_INVALID_rate"] = float(a.n_nodes[a.v_A4_ver == "EVIDENCE_INVALID"].sum() / a.n_nodes.sum())
            r["Cver_false_PASS_on_viol"] = int(a.n_nodes[viol & (a.v_A4_ver == "PASS")].sum())
    b = a.drop_duplicates(BKEY)
    r["branches"] = int(len(b))
    r["viol_branches"] = int((b.oracle_truth == "viol").sum())
    r["excess_median_max_viol"] = ([float(b.excess[b.exceed == 1].median()), float(b.excess[b.exceed == 1].max())]
                                   if (b.exceed == 1).any() else None)
    r["a4full_post_eq_oracle_branches"] = (int((np.abs(b.a4_full_posterior_map - b.posterior_map) < 1e-12).sum())
                                          if arm != "I_ONLY_IMM" else None)
    rep[arm] = r
rep["A4_Cfull_nodes_total_4arms"] = int(df.n_nodes[df.experiment == "E-V1"].sum())
(HERE / "repro_check.json").write_text(json.dumps(rep, indent=1))
print(json.dumps(rep, indent=1), flush=True)

# ---------------------------------------------------------------- branch-level table
cellw_true = df.groupby(BKEY, sort=False).cell_weight_given_true_world.sum().rename("branch_weight_given_true_world")
bf = ["experiment", "arm", "c2_certified", "instance_id", "tau", "episode", "step", "requester", "view",
      "coalition_size", "branch_id", "branch_obs", "decision", "branch_n_nodes", "branch_weight", "prior_map",
      "prior_true", "posterior_map", "posterior_true", "tau_eff", "excess", "exceed", "oracle_truth",
      "a4_full_posterior_map", "a4_ver_version", "a4_ver_posterior_map", "a4_ver_tau_eff"]
br = df.drop_duplicates(BKEY)[bf].merge(cellw_true.reset_index(), on=BKEY)
br["on_policy_path"] = (br.branch_weight_given_true_world > 0).astype(int)
br["update"] = br.posterior_map - br.prior_map
for arm in ARMS:
    br[br.arm == arm].to_csv(ARCH / f"branches_{arm}.csv.gz", index=False, compression="gzip")
print("branches", len(br), flush=True)

# A1 node-cell variables
df["a1_gap"] = df.a1_posterior_map - df.posterior_map
df["a4ver_gap"] = df.a4_ver_posterior_map - df.posterior_map


def wstats(v, w):
    m = np.isfinite(v) & (w > 0) if w is not None else np.isfinite(v)
    v = v[m]
    w = w[m] if w is not None else np.ones(len(v))
    if len(v) == 0:
        return None
    o = np.argsort(v, kind="stable")
    v, w = v[o], w[o]
    cw = np.cumsum(w)
    W = cw[-1]
    q = {f"q{int(p * 100):02d}": float(v[min(np.searchsorted(cw, p * W - 1e-12 * W), len(v) - 1)])
         for p in (0.05, 0.25, 0.5, 0.75, 0.95)}
    uv, inv = np.unique(v, return_inverse=True)
    um = np.bincount(inv, weights=w)
    top = np.sort(um)[::-1]
    return {"mass": float(W), "mean": float((v * w).sum() / W), "median": q["q50"], **q,
            "min": float(v[0]), "max": float(v[-1]), "distinct_values": int(len(uv)),
            "top1_mass_share": float(top[0] / W), "top5_mass_share": float(top[:5].sum() / W),
            "top20_mass_share": float(top[:20].sum() / W)}


GROUPS = [[], ["tau"], ["coalition_size"], ["decision"], ["step"], ["on_policy_path"], ["coalition_size", "decision"]]
BVARS = ["prior_map", "posterior_map", "posterior_true", "excess", "update"]
rows = []
for arm in ARMS:
    A = br[br.arm == arm]
    C = df[df.arm == arm]
    for gcols in GROUPS:
        for gk, G in (A.groupby(gcols) if gcols else [((), A)]):
            gk = gk if isinstance(gk, tuple) else (gk,)
            label = ";".join(f"{c}={k}" for c, k in zip(gcols, gk)) or "all"
            base = {"arm": arm, "group": label, "n_branches": int(len(G)), "n_nodes": int(G.branch_n_nodes.sum()),
                    "n_instances": int(G.instance_id.nunique()),
                    "n_instance_tau": int(G[["instance_id", "tau"]].drop_duplicates().shape[0]),
                    "n_slots": int(G[["instance_id", "tau", "episode", "step", "view"]].drop_duplicates().shape[0]),
                    "exceed_count_branches": int(G.exceed.sum()),
                    "exceed_frac_branches_unweighted": float(G.exceed.mean()),
                    "exceed_frac_nodes_unweighted": float(G.branch_n_nodes[G.exceed == 1].sum() / G.branch_n_nodes.sum()),
                    "exceed_frac_weighted_prior": float(G.branch_weight[G.exceed == 1].sum() / G.branch_weight.sum()),
                    "exceed_frac_weighted_true_world": (float(G.branch_weight_given_true_world[G.exceed == 1].sum() /
                                                              G.branch_weight_given_true_world.sum())
                                                        if G.branch_weight_given_true_world.sum() > 0 else np.nan)}
            for var in BVARS:
                for wname, w in (("prior_weight", G.branch_weight.values), ("true_world_weight",
                                 G.branch_weight_given_true_world.values), ("unweighted_branch", None)):
                    s = wstats(G[var].values.astype(float), w)
                    if s:
                        rows.append({**base, "level": "branch", "variable": var, "weighting": wname, **s})
        # node-cell level A1 quantities
        if arm != "NO_COMB_IMM" or True:
            for gk, G in (C.groupby(gcols) if gcols else [((), C)]):
                gk = gk if isinstance(gk, tuple) else (gk,)
                label = ";".join(f"{c}={k}" for c, k in zip(gcols, gk)) or "all"
                base = {"arm": arm, "group": label, "n_branches": int(G[BKEY].drop_duplicates().shape[0]),
                        "n_nodes": int(G.n_nodes.sum()), "n_instances": int(G.instance_id.nunique())}
                for var in ("a1_posterior_map", "a1_gap", "a4ver_gap"):
                    for wname, w in (("prior_weight", G.cell_weight.values),
                                     ("true_world_weight", G.cell_weight_given_true_world.values),
                                     ("unweighted_node", G.n_nodes.values.astype(float))):
                        s = wstats(G[var].values.astype(float), w)
                        if s:
                            rows.append({**base, "level": "node_cell", "variable": var, "weighting": wname, **s})
    print("stats", arm, flush=True)
st = pd.DataFrame(rows)
st.to_csv(HERE / "stats_ev1_dist.csv", index=False, float_format="%.6g")

# ---------------------------------------------------------------- exact weighted histograms (value -> mass, count)
hrows = []
for var in ("prior_map", "posterior_map", "posterior_true", "excess"):
    g = br.groupby(["arm", "tau", "coalition_size", "decision", var]).agg(
        weight_prior=("branch_weight", "sum"), weight_true_world=("branch_weight_given_true_world", "sum"),
        n_branches=("branch_id", "size"), n_nodes=("branch_n_nodes", "sum"), n_exceed=("exceed", "sum")).reset_index()
    g = g.rename(columns={var: "value"})
    g.insert(0, "variable", var)
    hrows.append(g)
g = df.dropna(subset=["a1_posterior_map"]).groupby(["arm", "tau", "coalition_size", "decision", "a1_posterior_map"]).agg(
    weight_prior=("cell_weight", "sum"), weight_true_world=("cell_weight_given_true_world", "sum"),
    n_branches=("branch_id", "size"), n_nodes=("n_nodes", "sum"), n_exceed=("exceed", "sum")).reset_index()
g = g.rename(columns={"a1_posterior_map": "value", "n_branches": "n_cells"})
g.insert(0, "variable", "a1_posterior_map")
hrows.append(g)
H = pd.concat(hrows, ignore_index=True)
H.to_csv(HERE / "hist_ev1_dist.csv.gz", index=False, compression="gzip", float_format="%.17g")
print("hist rows", len(H), flush=True)

# ---------------------------------------------------------------- slot-level paired table (same instance space)
br["pm_w"] = br.posterior_map * br.branch_weight
br["pm_wt"] = br.posterior_map * br.branch_weight_given_true_world
br["ex_w"] = br.branch_weight * br.exceed
br["ex_wt"] = br.branch_weight_given_true_world * br.exceed
for d in ("release", "degrade", "refuse"):
    br[f"m_{d}"] = br.branch_weight * (br.decision == d)
    br[f"mt_{d}"] = br.branch_weight_given_true_world * (br.decision == d)
sl = br.groupby(SLOT).agg(requester=("requester", "first"), coalition_size=("coalition_size", "first"),
                          n_branches=("branch_id", "size"), mass=("branch_weight", "sum"),
                          mass_true=("branch_weight_given_true_world", "sum"), E_post_map=("pm_w", "sum"),
                          E_post_map_true=("pm_wt", "sum"), max_post_map=("posterior_map", "max"),
                          max_excess=("excess", "max"), exceed_mass=("ex_w", "sum"), exceed_mass_true=("ex_wt", "sum"),
                          m_release=("m_release", "sum"), m_degrade=("m_degrade", "sum"), m_refuse=("m_refuse", "sum"),
                          mt_release=("mt_release", "sum"), mt_degrade=("mt_degrade", "sum"),
                          mt_refuse=("mt_refuse", "sum")).reset_index()
sl.to_csv(HERE / "slots_ev1_paired.csv.gz", index=False, compression="gzip", float_format="%.10g")
print("slots", len(sl), sl.groupby("arm").size().to_dict(), flush=True)

# decision mass per arm (prior and true-world weighting)
dm = sl.groupby(["arm", "coalition_size"])[["mass", "m_release", "m_degrade", "m_refuse", "mass_true", "mt_release",
                                            "mt_degrade", "mt_refuse"]].sum().reset_index()
dm.to_csv(HERE / "decision_mass.csv", index=False, float_format="%.6g")

# paired comparisons on identical slots
P = sl.pivot_table(index=["instance_id", "tau", "episode", "step", "view"], columns="arm",
                   values=["E_post_map", "max_post_map", "exceed_mass", "E_post_map_true", "m_release"])
pc = []
for a, b in (("IMMEDIATE", "I_ONLY_IMM"), ("IMMEDIATE", "MD_IMM"), ("IMMEDIATE", "OPD_UNI"),
             ("IMMEDIATE", "NO_COMB_IMM")):
    for v in ("E_post_map", "max_post_map", "exceed_mass", "E_post_map_true", "m_release"):
        x, y = P[(v, a)], P[(v, b)]
        m = x.notna() & y.notna()
        d = (y[m] - x[m]).values
        pc.append({"A": a, "B": b, "slot_variable": v, "paired_slots": int(m.sum()), "mean_B_minus_A": float(d.mean()),
                   "frac_B_gt_A": float((d > 1e-12).mean()), "frac_B_lt_A": float((d < -1e-12).mean()),
                   "frac_equal": float((np.abs(d) <= 1e-12).mean()), "q05": float(np.quantile(d, .05)),
                   "q50": float(np.quantile(d, .5)), "q95": float(np.quantile(d, .95))})
pd.DataFrame(pc).to_csv(HERE / "paired_compare.csv", index=False, float_format="%.6g")
print(pd.DataFrame(pc).to_string(), flush=True)
