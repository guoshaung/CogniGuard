"""Summarise V43 phase-1 dev rows (5 seeds x 2 tau) into results/dev/summary_dev.json and a printed table."""
import json, statistics as st
from collections import defaultdict
from pathlib import Path
D = Path(__file__).resolve().parent / "results" / "dev"
rows = [json.loads(l) for s in range(708900, 708905) for l in open(D / f"seed_{s}.jsonl")]
assert all(r["error"] is None for r in rows), "errors present"
M = ("priv_mass_gt_0.0", "priv_mass_gt_0.01", "priv_mass_gt_0.05", "cap_mass_gt_0.0", "cap_mass_gt_0.01",
     "cap_mass_gt_0.05", "priv_max_excess", "cap_max_excess", "U_mean")
idx = {(r["seed"], r["tau"], r["sigma"], r["K"], r["method"]): r for r in rows}
out = {"n_rows": len(rows), "table": [], "paired": [], "inset": []}
def get(seed, tau, sg, K, m):
    return idx.get((seed, tau, sg, K if m.startswith("R-") else None, m))
units = sorted({(r["seed"], r["tau"]) for r in rows})
print(f"{'sigma':5} {'K':2} {'method':7} " + " ".join(f"{k[:16]:>16}" for k in M) + "   cpu_s  tvref")
for sg in ("1/4", "1/2"):
    for K in (3, 5):
        for m in ("GP-C", "CG-C", "R-GP-C", "R-CG-C", "Oracle"):
            rs = [get(s, t, sg, K, m) for s, t in units]
            e = {"sigma": sg, "K": K, "method": m, "n": len(rs)}
            for k in M:
                e[k] = st.mean(r["eval_true"][k] for r in rs)
            e["U_ref"] = st.mean(r["eval_ref"]["U_mean"] for r in rs)
            e["cpu_s_mean"] = st.mean(r["cpu_s"] for r in rs)
            e["cpu_s_max"] = max(r["cpu_s"] for r in rs)
            e["lp_max_rows"] = max(r["stats"]["lp_max_rows"] for r in rs)
            e["units_priv_gt_0.01"] = sum(r["eval_true"]["priv_mass_gt_0.01"] > 0 for r in rs)
            e["units_cap_gt_0.01"] = sum(r["eval_true"]["cap_mass_gt_0.01"] > 0 for r in rs)
            e["tv_ref_true"] = st.mean(r["tv_ref_true"] for r in rs)
            e["tv_cands_ref_max"] = st.mean(max(r["tv_cands_ref"]) for r in rs)
            out["table"].append(e)
            if m.startswith("R-"):
                ins = [r["eval_inset_max"] for r in rs]
                out["inset"].append({"sigma": sg, "K": K, "method": m,
                                     **{k: max(i[k] for i in ins) for k in M if k != "U_mean"}})
            print(f"{sg:5} {K:2} {m:7} " + " ".join(f"{e[k]:16.4f}" for k in M) + f"  {e['cpu_s_mean']:6.2f}  {e['tv_ref_true']:.3f}")
        # paired differences
        for a, b in (("R-CG-C", "CG-C"), ("R-GP-C", "GP-C"), ("R-CG-C", "R-GP-C"), ("R-CG-C", "Oracle"), ("CG-C", "Oracle")):
            for k in ("priv_mass_gt_0.01", "cap_mass_gt_0.01", "U_mean"):
                d = [get(s, t, sg, K, a)["eval_true"][k] - get(s, t, sg, K, b)["eval_true"][k] for s, t in units]
                out["paired"].append({"sigma": sg, "K": K, "a": a, "b": b, "metric": k, "mean": st.mean(d),
                                      "pos": sum(x > 1e-12 for x in d), "zero": sum(abs(x) <= 1e-12 for x in d),
                                      "neg": sum(x < -1e-12 for x in d)})
        same = sum(get(s, t, sg, K, "R-CG-C")["eval_true"] == get(s, t, sg, K, "R-GP-C")["eval_true"] for s, t in units)
        out["paired"].append({"sigma": sg, "K": K, "a": "R-CG-C", "b": "R-GP-C", "metric": "identical_eval_true",
                              "count": same, "n": len(units)})
print("\nin-set max over candidates (robust must be 0):")
for e in out["inset"]:
    print(e["sigma"], e["K"], e["method"], {k: round(v, 6) for k, v in e.items() if k not in ("sigma", "K", "method")})
print("\npaired (a-b):")
for p in out["paired"]:
    print(p)
(D / "summary_dev.json").write_text(json.dumps(out, indent=1))
