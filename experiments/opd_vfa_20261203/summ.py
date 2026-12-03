import gzip, json, sys
import numpy as np
rows = json.load(gzip.open(sys.argv[1], "rt"))
arms = ["IMMEDIATE","OPD_UNI","VF_LOWER","MPC2","VF_EXACT","VF_SW0","VF_SW01","VF_H","OPT_MENU"]
U = {a: [] for a in arms}; agg = {a: {"vf_lp":0,"menu_lp":0,"cpu":0.0,"dec":0,"cert":0,"pv":0,"cv":0,"drift":0,"cc":[0,0]} for a in arms}
agree = {"SW0=EXACT":[0,0], "SW01=EXACT":[0,0], "H=SW0":[0,0]}
LR=[]; LA=[0,0]; neg = items = 0; Cs=[]; Ccomb=[]; pairs=sub=sup=0
for r in rows:
    for tau, d in r["res"].items():
        A = d["arms"]
        if any("skipped" in A.get(a, {}) for a in arms): continue
        for a in arms:
            v = A[a]; U[a].append(v["utility"]); g = agg[a]
            g["vf_lp"]+=v["vf_lp"]; g["menu_lp"]+=v["menu_lp"]; g["cpu"]+=v["cpu_s"]; g["dec"]+=v["decisions"]
            g["cert"]+=v["certified_without_lp"]; g["pv"]+=v["prob_violations"]; g["cv"]+=v["comb_violations"]; g["drift"]+=v["thr_drift"]
            g["cc"][0]+=v["cut_checks"][0]; g["cc"][1]+=v["cut_checks"][1]
        for k,(x,y) in {"SW0=EXACT":("VF_SW0","VF_EXACT"),"SW01=EXACT":("VF_SW01","VF_EXACT"),"H=SW0":("VF_H","VF_SW0")}.items():
            tx, ty = A[x]["trace"].split(","), A[y]["trace"].split(",")
            # traces diverge after the first different choice (different states); count identical full traces per unit
            agree[k][0] += tx == ty; agree[k][1] += 1
        LR.extend(A["VF_EXACT"]["lower_regret"]); LA[0]+=A["VF_EXACT"]["lower_agrees"]; LA[1]+=A["VF_EXACT"]["decisions"]
        dg = d["diag"]; neg += dg["neg_C"]; items += dg["items"]; Cs += dg["C"]; Ccomb += dg["C_comb"]
        pairs += dg["pairs"]; sub += dg["loss_subadditive"]; sup += dg["loss_superadditive"]
n = len(U["VF_EXACT"])
print("units", n)
rng = np.random.default_rng(20261203)
def ci(a, b):
    d = np.array(U[a]) - np.array(U[b]); bs = [d[rng.integers(0, n, n)].mean() for _ in range(5000)]
    return f"{d.mean():+.4f} [{np.percentile(bs,2.5):+.4f}, {np.percentile(bs,97.5):+.4f}]"
print("| arm | utility | VF LPs | menu LPs | CPU s | decisions certified w/o LP | prob viol | comb viol | thr drift |")
for a in arms:
    g = agg[a]; print(f"| {a} | {np.mean(U[a]):.4f} | {g['vf_lp']} | {g['menu_lp']} | {g['cpu']:.1f} | {g['cert']}/{g['dec']} | {g['pv']} | {g['cv']} | {g['drift']} |")
for a, b in [("VF_SW0","VF_EXACT"),("VF_SW01","VF_EXACT"),("VF_H","VF_SW0"),("VF_EXACT","MPC2"),("VF_EXACT","OPD_UNI"),("VF_LOWER","OPD_UNI"),("VF_EXACT","IMMEDIATE"),("VF_H","MPC2"),("OPT_MENU","VF_H")]:
    print(a, "-", b, ci(a, b))
print("identical traces", agree)
print("cut checks (checked, violated)", [agg[a]["cc"] for a in ("VF_EXACT","VF_SW0")])
Cs=np.array(Cs); Ccomb=np.array(Ccomb)
print(f"initial-state items {items}; C<0: {neg}; mean C {Cs.mean():.4f}; share C_comb {Ccomb.sum()/Cs.sum():.3f}; items with C_comb>0 {(Ccomb>1e-9).sum()}")
print(f"pairs {pairs}; loss subadditive {sub}; superadditive {sup}")
LR=np.array(LR); print(f"lower-bound rule vs exact on VF_EXACT states: agree {LA[0]}/{LA[1]}; regret mean {LR.mean():.5f}, p99 {np.percentile(LR,99):.4f}, max {LR.max():.4f}, >0.01: {(LR>0.01).sum()}")