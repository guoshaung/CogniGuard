"""Post-run supplement (not part of the frozen summ.py): arms VF_SW0V / VF_HR that summ.py's arm list omitted,
E2 ratios, the E1 mismatches, and exact regret magnitudes."""
import gzip, json, sys
import numpy as np
rows = json.load(gzip.open(sys.argv[1], "rt"))
arms = ["VF_EXACT","VF_SW0","VF_SW0V","VF_SW01","VF_H","VF_HR","OPD_UNI","MPC2","OPT_MENU","IMMEDIATE"]
U = {a: [] for a in arms}; lp = {a: 0 for a in arms}; cpu = {a: 0.0 for a in arms}; viol = {a: [0,0,0] for a in arms}
LR = []; mism = []
for r in rows:
    for tau, d in r["res"].items():
        A = d["arms"]
        for a in arms:
            U[a].append(A[a]["utility"]); lp[a] += A[a]["vf_lp"]; cpu[a] += A[a]["cpu_s"]
            viol[a][0] += A[a]["prob_violations"]; viol[a][1] += A[a]["comb_violations"]; viol[a][2] += A[a]["thr_drift"]
        LR += A["VF_EXACT"]["lower_regret"]
        if A["VF_SW0"]["trace"] != A["VF_EXACT"]["trace"]:
            tx, ty = A["VF_SW0"]["trace"].split(","), A["VF_EXACT"]["trace"].split(",")
            k = next(i for i in range(len(tx)) if tx[i] != ty[i])
            mism.append((r["seed"], tau, k, tx[k], ty[k], A["VF_SW0"]["utility"] - A["VF_EXACT"]["utility"]))
n = len(U["VF_EXACT"]); rng = np.random.default_rng(20261203)
def ci(a, b):
    d = np.array(U[a]) - np.array(U[b]); bs = [d[rng.integers(0, n, n)].mean() for _ in range(5000)]
    return f"{d.mean():+.4f} [{np.percentile(bs,2.5):+.4f}, {np.percentile(bs,97.5):+.4f}]"
for a in arms:
    print(f"{a}: utility {np.mean(U[a]):.4f}  VF LPs {lp[a]}  ratio EXACT/arm {lp['VF_EXACT']/max(lp[a],1):.2f}  cpu {cpu[a]:.0f}s  viol {viol[a]}")
for a, b in [("VF_SW0V","VF_EXACT"),("VF_HR","VF_EXACT"),("VF_HR","OPD_UNI"),("VF_HR","MPC2"),("OPT_MENU","VF_HR")]:
    print(a, "-", b, ci(a, b))
LR = np.array(LR); print("lower regret: max", LR.max(), "count >1e-9", int((LR > 1e-9).sum()), "of", len(LR))
print("E1 mismatches (seed, tau, step, SW0, EXACT, dU):", mism)
