"""汇总 results/case_*.json → results/summary.json 与终端表格（不重算任何方法）。"""
import json, sys
from fractions import Fraction as F
from pathlib import Path
from collections import defaultdict
sys.dont_write_bytecode = True
R = Path(__file__).resolve().parent / "results"
cases = [json.loads(p.read_text()) for p in sorted(R.glob("case_*.json"))]
K = ["R_exact", "R_C0.75x3:viol", "PVR", "guess_T_map_k1", "guess_T_map_k2", "exact_T_map_k2", "guess_S_k1", "guess_S_k2",
     "U_proxy", "obj_diag_map25", "obj_interv_match", "obj_personal", "sim_heldout_acc"]
names = list(cases[0]["runs"])
summ = {}
for n in names:
    rows = [c["runs"][n] for c in cases if n in c["runs"] and "error" not in c["runs"][n]]
    errs = sum(1 for c in cases if "error" in c["runs"].get(n, {}))
    d = {"n": len(rows), "errors": errs}
    for k in K:
        v = [float(F(r[k])) for r in rows if k in r]
        if v: d[k] = sum(v) / len(v)
    d["seeds_violating"] = sum(1 for r in rows if "PVR" in r and (F(r["R_exact"]) > 0 or F(r["R_C0.75x3:viol"]) > 0 or F(r["PVR"]) > 0))
    summ[n] = d
# paired comparisons
def pair(a, b, k):
    v = [float(F(c["runs"][a][k]) - F(c["runs"][b][k])) for c in cases if k in c["runs"].get(a, {}) and k in c["runs"].get(b, {})]
    return {"mean": sum(v)/len(v), "pos": sum(x > 1e-12 for x in v), "zero": sum(abs(x) <= 1e-12 for x in v), "neg": sum(x < -1e-12 for x in v)}
P = {}
for k in ("PVR", "guess_S_k2", "guess_S_k1"):
    P[f"K-only − NONE : {k}"] = pair("main/K2|IMM", "main/NONE", k)
    P[f"K-only − Static : {k}"] = pair("main/K2|IMM", "main/Static", k)
for k in ("R_exact", "guess_T_map_k2"):
    P[f"P-only − NONE : {k}"] = pair("main/P|IMM", "main/NONE", k)
    P[f"CG-C − P-only : {k}"] = pair("main/CG-C", "main/P|IMM", k)
for k in ("U_proxy", "obj_diag_map25", "obj_interv_match", "obj_personal"):
    for b in ("SEP-Cert", "SEP-Select", "B4mix-same", "SEQ", "MOD", "GP-C", "J2|IMM", "ALLX", "Static"):
        P[f"CG-C − {b} : {k}"] = pair("main/CG-C", f"main/{b}", k)
sha = {"CG-C==GP-C tree": sum(c["runs"]["main/CG-C"]["tree_sha"] == c["runs"]["main/GP-C"]["tree_sha"] for c in cases),
       "CG-C==SEP-Cert tree": sum(c["runs"]["main/CG-C"]["tree_sha"] == c["runs"]["main/SEP-Cert"]["tree_sha"] for c in cases),
       "CG-C==option-reversed tree": sum(c["runs"]["main/CG-C"]["tree_sha"] == c["runs"]["tie/option_order_reversed/CG-C"]["tree_sha"] for c in cases)}
caps = {c["seed"]: {"sev_cand_Q1": c["case"]["items"][0]["sev"], "true_m1": c["case"]["items"][0]["true_m"]} for c in cases}
(R / "summary.json").write_text(json.dumps({"n_seeds": len(cases), "summary": summ, "paired": P, "tree_equal": sha}, indent=1, ensure_ascii=False))
(R / "local_sev_ids.json").write_text(json.dumps(caps, indent=1))  # Eedi-derived IDs: local only
cols = ["n", "seeds_violating", "R_exact", "R_C0.75x3:viol", "PVR", "guess_T_map_k1", "guess_T_map_k2", "guess_S_k2", "U_proxy", "obj_diag_map25", "obj_interv_match", "obj_personal", "sim_heldout_acc"]
print("run".ljust(40), " ".join(c[:9].rjust(9) for c in cols))
for n, d in summ.items():
    print(n[:40].ljust(40), " ".join((f"{d[c]:.3f}" if isinstance(d.get(c), float) else str(d.get(c, "-"))).rjust(9) for c in cols))
print(json.dumps(P, indent=0)); print(sha)
