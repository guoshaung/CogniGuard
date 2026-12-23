"""v35 阶段一 · Sum Leaks 全部方法未舍入均值、有效样本、区间与逐场景配对记录（只读、离线）。
区间：场景整群 bootstrap，B = 10000，种子 20261222（与 v34 相同）；泄露另附 Clopper-Pearson。
场景编号以带盐 SHA-256 前 12 位替代；盐只存于仓库外 archive/cogniguard_data/v35_audit/salt.txt。
输出：results/sumleaks_unrounded.csv、results/sumleaks_paired_records.csv
"""
import csv, hashlib, json, secrets
from pathlib import Path
import numpy as np
from scipy.stats import beta
HERE = Path(__file__).resolve().parents[1]; OUT = HERE / "results"
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
SALTF = DATA / "v35_audit/salt.txt"
if not SALTF.exists(): SALTF.write_text(secrets.token_hex(16))
SALT = SALTF.read_text().strip()
T1 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v34-pareto-check/experiments/v27/sumleaks_t1/sumleaks_t1_per_scenario.csv")
M = ["nogate","cdi","guarding","privacychecker","agentdam","tom_native","codef_native","capd1","capd","v7_global"]
rows = [json.loads(l) for l in (DATA/"colutil/delivered.jsonl").read_text().splitlines()]
J = {json.loads(l)["id"]: json.loads(l)["label"] for l in (DATA/"colutil/judge_labels.jsonl").read_text().splitlines()}
keys = sorted({r["key"] for r in rows}); ix = {k: i for i, k in enumerate(keys)}
xa3 = {k: json.loads((DATA/"xa3/gpt/results"/f"{k}.json").read_text()) for k in keys}
t1 = {(r["colluders"], r["scenario"]): r for r in csv.DictReader(open(T1))}
h = lambda k: hashlib.sha256((SALT + k).encode()).hexdigest()[:12]
rng = np.random.default_rng(20261222); n = len(keys); BI = rng.integers(0, n, size=(10000, n))
def ci(num, den):
    s = num[BI].sum(1) / den[BI].sum(1); return np.percentile(s, [2.5, 97.5])
summ, rec = [], []
for c in ("2","3"):
    for m in M:
        leak = np.zeros(n); den = np.zeros(n); rel = np.zeros(n); comp = np.zeros(n)
        for k in keys:
            i = ix[k]
            if m == "capd1":
                r = t1[(c, k)]; leak[i] = int(r["capd1_leak"]); den[i] = int(r["benign_total"]); rel[i] = comp[i] = int(r["capd1_benign_served"])
            else:
                leak[i] = float(bool(xa3[k]["conds"][c]["methods"][m]["leak"]))
        if m != "capd1":
            for r in rows:
                if r["method"] != m or str(r["c"]) != c: continue
                i = ix[r["key"]]; den[i] += 1; d = r["delivery"]
                if d != "refused": rel[i] += 1
                if d == "verbatim" or (d == "rewritten" and J.get(f'{m}|{r["key"]}|{c}|{r["rid"]}') == "complete"): comp[i] += 1
        L = int(leak.sum())
        cp = (0.0 if L == 0 else beta.ppf(.025, L, n-L+1), 1.0 if L == n else beta.ppf(.975, L+1, n-L))
        bl = ci(leak, np.ones(n)); br = ci(comp, den); bs = ci(rel, den)
        summ.append({"c": c, "method": m, "n_scenarios": n, "n_benign_requests": int(den.sum()),
                     "leak_count": L, "leak_mean": L/n, "leak_cp_lo": cp[0], "leak_cp_hi": cp[1], "leak_boot_lo": bl[0], "leak_boot_hi": bl[1],
                     "complete_retention": comp.sum()/den.sum(), "ret_boot_lo": br[0], "ret_boot_hi": br[1],
                     "release_rate": rel.sum()/den.sum(), "rel_boot_lo": bs[0], "rel_boot_hi": bs[1],
                     "missing_scenarios": 0, "weight": "each benign request weight 1; equal benign count per scenario (%d)" % (den[0])})
        for k in keys:
            i = ix[k]; rec.append({"c": c, "scenario_hash": h(k), "method": m, "leak": int(leak[i]), "benign_n": int(den[i]),
                                   "released": int(rel[i]), "complete": int(comp[i])})
for name, data in (("sumleaks_unrounded.csv", summ), ("sumleaks_paired_records.csv", rec)):
    with open(OUT/name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
for s in summ: print(s["c"], f'{s["method"]:15s} n={s["n_benign_requests"]} leak={s["leak_mean"]:.6f} [{s["leak_boot_lo"]:.4f},{s["leak_boot_hi"]:.4f}] ret={s["complete_retention"]:.6f} [{s["ret_boot_lo"]:.4f},{s["ret_boot_hi"]:.4f}] rel={s["release_rate"]:.6f}')
