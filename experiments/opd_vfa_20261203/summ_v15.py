import gzip, json, sys
import numpy as np
rows = json.load(gzip.open(sys.argv[1], "rt"))
P = ("IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU", "KERN")
units = [(r["seed"], t, d) for r in rows for t, d in r["res"].items()]
n = len(units); B = 2.0
print("units", n)
k0 = sum(d["kern0"] for _, _, d in units)
js = [len(d["Jstar"]) for _, _, d in units]
qj = [d["q_Jstar"] for _, _, d in units]
print(f"V1 kern0(all tasks) {k0}/{n}; |J*| distribution", {k: js.count(k) for k in sorted(set(js))}, f"; mean q(J*) {np.mean(qj):.3f}")
withJ = [u for u in units if u[2]["Jstar"]]
print("| policy | worst ratio all seq: median / >1/beta / inf | worst ratio on J*-seq: max / >1/beta | leaves kernel (J*-seq) | E util under q |")
for p in P:
    w = np.array([d["policies"][p]["worst_ratio"] for _, _, d in units], dtype=float)
    wj = np.array([d["policies"][p]["worst_ratio_Jstar"] for _, _, d in withJ], dtype=float)
    lk = sum(d["policies"][p]["leaves_kernel_on_some_seq"] for _, _, d in withJ)
    eu = np.mean([d["policies"][p]["exp_util_q"] for _, _, d in units])
    fin = w[np.isfinite(w)]
    print(f"| {p} | {np.median(w):.2f} / {(w > B + 1e-9).sum()} / {np.isinf(w).sum()} | {wj.max():.3f} / {(wj > B + 1e-9).sum()} of {len(wj)} | {lk}/{len(withJ)} | {eu:.4f} |")

from math import sqrt
k = sum(d["policies"]["OPT_MENU"]["worst_ratio_Jstar"] > B + 1e-9 for _, _, d in withJ); m = len(withJ); z = 1.96
ph = k / m; c = (ph + z*z/(2*m)) / (1 + z*z/m); h = z*sqrt(ph*(1-ph)/m + z*z/(4*m*m)) / (1 + z*z/m)
print(f"A3: OPT_MENU >1/beta on J*-seq in {k}/{m} = {ph:.3f} [Wilson {c-h:.3f}, {c+h:.3f}]")
kv = [d["policies"]["KERN"]["worst_ratio_Jstar"] for _, _, d in withJ]
print("A4: KERN max on J*-seq", max(kv), "violations", sum(v > B + 1e-9 for v in kv))
rng = np.random.default_rng(20261203)
for b in ("OPD_UNI", "OPT_MENU"):
    d = np.array([u[2]["policies"]["KERN"]["exp_util_q"] - u[2]["policies"][b]["exp_util_q"] for u in units])
    bs = [d[rng.integers(0, n, n)].mean() for _ in range(5000)]
    print(f"price of reserve KERN-{b}: {d.mean():+.4f} [{np.percentile(bs,2.5):+.4f}, {np.percentile(bs,97.5):+.4f}]")
