import gzip, json, sys
from math import sqrt
import numpy as np

rows = json.load(gzip.open(sys.argv[1], "rt"))
B, EPS = 2.0, 1e-9
KA = ("KERN", "KH", "KHG")
P = ("OPD_UNI", "OPT_MENU") + KA
units = [(r["seed"], t, d) for r in rows for t, d in r["res"].items()]
n = len(units)
print("units", n)

print("\n## V1 coverage per kernel")
for a in KA:
    k0 = sum(d["kern0"][a] for _, _, d in units)
    js = [len(d["Jstar"][a]) for _, _, d in units]
    qj = [d["q_Jstar"][a] for _, _, d in units]
    print(f"{a}: kern0(all) {k0}/{n}; J* nonempty {sum(j > 0 for j in js)}/{n}; |J*| {dict((k, js.count(k)) for k in sorted(set(js)))}; mean q(J*) {np.mean(qj):.3f}")
# nesting sanity: |J*_KERN| <= |J*_KH| <= |J*_KHG|
bad = sum(not (len(d["Jstar"]["KERN"]) <= len(d["Jstar"]["KH"]) <= len(d["Jstar"]["KHG"])) for _, _, d in units)
print("nesting violations |J*_KERN|<=|J*_KH|<=|J*_KHG|:", bad)

print("\n## G1 guarantee: worst ratio of each K arm on its own J* sequences")
for a in KA:
    v = [d["policies"][a]["worst_ratio_Jstar"][a] for _, _, d in units if d["Jstar"][a]]
    lk = sum(d["policies"][a].get("leaves_own_kernel", False) for _, _, d in units if d["Jstar"][a])
    print(f"{a}: units {len(v)} max {max(v):.6f} violations(>{B}) {sum(x > B + EPS for x in v)} leaves_own_kernel {lk}")

print("\n## Policy table")
print("| policy | all-seq worst: median / >2 / inf | on J*_KHG seqs: max / >2 (of units with J*_KHG) | E util under q |")
withG = [u for u in units if u[2]["Jstar"]["KHG"]]
for p in P:
    w = np.array([d["policies"][p]["worst_ratio"] for _, _, d in units], dtype=float)
    wj = np.array([d["policies"][p]["worst_ratio_Jstar"]["KHG"] for _, _, d in withG], dtype=float)
    eu = np.mean([d["policies"][p]["exp_util_q"] for _, _, d in units])
    print(f"| {p} | {np.median(w):.2f} / {(w > B + EPS).sum()} / {np.isinf(w).sum()} | {wj.max():.3f} / {(wj > B + EPS).sum()} of {len(wj)} | {eu:.4f} |")

print("\n## Paired differences in E util under q (unit bootstrap 5000, seed 20261203)")
rng = np.random.default_rng(20261203)
for a, b in (("KHG", "KERN"), ("KH", "KERN"), ("KHG", "KH"), ("KHG", "OPD_UNI"), ("KHG", "OPT_MENU"),
             ("KH", "OPD_UNI"), ("KERN", "OPD_UNI")):
    dd = np.array([u[2]["policies"][a]["exp_util_q"] - u[2]["policies"][b]["exp_util_q"] for u in units])
    bs = [dd[rng.integers(0, n, n)].mean() for _ in range(5000)]
    print(f"{a} - {b}: {dd.mean():+.4f} [{np.percentile(bs, 2.5):+.4f}, {np.percentile(bs, 97.5):+.4f}]")

print("\n## Out of scope: inf worst ratio over all sequences")
for p in P:
    print(p, sum(np.isinf(float(d["policies"][p]["worst_ratio"])) for _, _, d in units))

print("\n## Frontier (KH[J]; rho = 0 row is K-OPD*, P2)")
fr = [(u, f) for u in units for f in u[2].get("frontier_KH", [])]
print("frontier points", len(fr), "guarantee violations (worst ratio on J-seq > 2):",
      sum(f["worst_ratio_J"] > B + EPS for _, f in fr), "max", max(f["worst_ratio_J"] for _, f in fr))
print("| rho (min q(J)) | units with feasible J | mean q(J) | E util (chosen J) | minus OPD_UNI, same units [95% CI] |")
for rho in (0.0, 0.25, 0.5, 0.75, 0.9):
    diffs, qs, eus = [], [], []
    for _, _, d in units:
        c = [f for f in d.get("frontier_KH", []) if f["q_J"] >= rho - EPS]
        if not c:
            continue
        f = max(c, key=lambda f: (f["exp_util_q"], f["q_J"]))
        qs.append(f["q_J"]); eus.append(f["exp_util_q"])
        diffs.append(f["exp_util_q"] - d["policies"]["OPD_UNI"]["exp_util_q"])
    dd = np.array(diffs); m = len(dd)
    bs = [dd[rng.integers(0, m, m)].mean() for _ in range(5000)]
    print(f"| {rho} | {m} | {np.mean(qs):.3f} | {np.mean(eus):.4f} | {dd.mean():+.4f} [{np.percentile(bs, 2.5):+.4f}, {np.percentile(bs, 97.5):+.4f}] |")
