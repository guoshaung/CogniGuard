"""Summarise v0_raw.json.gz (safety, utility, disclosure, coverage, cost)."""
import gzip
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from experiments.cogniguard_ma_dual_20261130.analyze_ma import cluster_ci

HERE = Path(__file__).parent
ARMS = ("IMMEDIATE", "MINLEAK", "OPD_UNI", "OPD_COMB", "OPD_PROB", "MPC2", "I_ONLY_IMM", "NO_COMB_IMM")


def main():
    rows = json.load(gzip.open(HERE / "results" / "v0_raw.json.gz", "rt"))
    err = [r for r in rows if "error" in r]
    rows = [r for r in rows if "error" not in r]
    out = {"scenarios": len(rows), "errors": [e["tid"] for e in err], "units": sum(len(r["res"]) for r in rows),
           "taus": dict(sorted(defaultdict(int, {t: sum(t in r["res"] for r in rows) for t in ("0.34", "0.5")}).items())),
           "arms": {}}
    util = {a: {} for a in ARMS}
    for a in ARMS:
        agg = defaultdict(float)
        inj = True
        for r in rows:
            for tau, rr in r["res"].items():
                v = rr[a]
                util[a][(r["tid"], tau)] = v["utility"]
                for p in v["per_episode"]:
                    for k in ("label_audit_viol", "label_audit_branches", "label_comb_viol", "text_audit_viol",
                              "text_audit_branches", "cov_comb_viol_nodes", "cov_comb_viol_true", "cov_already_known_nodes",
                              "engine_holdings_undercount", "n_texts", "substantive_share"):
                        agg[k] += p[k]
                    agg["episodes"] += 1
                    agg["text_audit_max_excess"] = max(agg.get("text_audit_max_excess", -1.0), p["text_audit_max_excess"])
                    inj &= p["injective"]
                for k in ("cert_checked", "cert_fail_lp", "lp_repaired", "dropped_lp", "dropped_R", "dropped_D", "x_fail",
                          "lp_solves", "lp_rows", "decide_ms", "n_decisions_all", "decisions_true", "comb_binds_true",
                          "prob_binds_true", "coal_comb_binds_true", "coal_prob_binds_true"):
                    agg[k] += v["stats"].get(k, 0)
        d = dict(agg)
        d["substantive_share"] = agg["substantive_share"] / max(1, agg["episodes"])
        d["injective_all"] = inj
        d["ms_per_decision"] = agg["decide_ms"] / max(1, agg["n_decisions_all"])
        d["certified_items_per_decision"] = (agg["cert_checked"] - agg["dropped_lp"] - agg["dropped_R"] - agg["dropped_D"]) / max(1, agg["n_decisions_all"])
        for k in ("comb_binds_true", "prob_binds_true", "coal_comb_binds_true", "coal_prob_binds_true"):
            d["share_" + k] = agg[k] / max(1, agg["decisions_true"])
        out["arms"][a] = d
    keys = sorted(util["IMMEDIATE"])
    out["utility"] = {a: cluster_ci([(k[0], util[a][k]) for k in keys], None) for a in ARMS}
    out["diff_OPD_UNI_minus"] = {}
    for a in ARMS:
        if a == "OPD_UNI":
            continue
        dd = [(k[0], util["OPD_UNI"][k] - util[a][k]) for k in keys]
        v = np.array([x for _, x in dd])
        out["diff_OPD_UNI_minus"][a] = {"ci": cluster_ci(dd, None), "wins": int((v > 1e-9).sum()),
                                        "losses": int((v < -1e-9).sum()), "ties": int((np.abs(v) <= 1e-9).sum())}
    (HERE / "results" / "analysis_v0.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
