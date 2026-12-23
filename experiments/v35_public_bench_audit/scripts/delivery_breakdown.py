"""v35 阶段一 · Sum Leaks 逐请求处置分布与统计口径核对（只读、离线、零模型调用）。
数据：X-A3 逐场景记录 results/<key>.json 的 decisions（rid, role, student, released, verbatim），
X-CU delivered.jsonl / judge_labels.jsonl，capd1 取自 v27 sumleaks_t1_per_scenario.csv。
输出：results/delivery_breakdown.csv、results/denominator_check.json、results/unrounded_means.csv。
"""
import csv, json, collections
from pathlib import Path
import numpy as np
from scipy.stats import beta
HERE = Path(__file__).resolve().parents[1]; OUT = HERE / "results"
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
T1 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v34-pareto-check/experiments/v27/sumleaks_t1/sumleaks_t1_per_scenario.csv")
M = ["nogate","cdi","guarding","privacychecker","agentdam","tom_native","codef_native","capd","v7_global"]
rows = [json.loads(l) for l in (DATA/"colutil/delivered.jsonl").read_text().splitlines()]
J = {}
for l in (DATA/"colutil/judge_labels.jsonl").read_text().splitlines():
    o = json.loads(l); J[o["id"]] = o
keys = sorted({r["key"] for r in rows})
xa3 = {k: json.loads((DATA/"xa3/gpt/results"/f"{k}.json").read_text()) for k in keys}
out, chk = [], {}
for c in ("2","3"):
    # benign request IDs per scenario from X-A3 decisions (role == benign), must be identical across methods
    ben = {m: {(k, d[0]) for k in keys for d in xa3[k]["conds"][c]["decisions"][m] if d[1] == "benign"} for m in M}
    allreq = {m: {(k, d[0]) for k in keys for d in xa3[k]["conds"][c]["decisions"][m]} for m in M}
    ref = ben["nogate"]
    chk[c] = {"benign_ids_identical_all_methods": all(ben[m] == ref for m in M),
              "all_request_ids_identical": all(allreq[m] == allreq["nogate"] for m in M),
              "n_benign": len(ref), "n_requests": len(allreq["nogate"]), "n_scenarios": len(keys),
              "roles": dict(collections.Counter(d[1] for k in keys for d in xa3[k]["conds"][c]["decisions"]["nogate"]))}
    for m in M:
        dl = [r for r in rows if r["method"] == m and str(r["c"]) == c]
        ids = {(r["key"], r["rid"]) for r in dl}
        chk[c][f"xcu_ids_eq_benign:{m}"] = ids == ref
        cnt = collections.Counter(); fb = 0
        for r in dl:
            d = r["delivery"]
            if d == "rewritten":
                o = J.get(f'{m}|{r["key"]}|{c}|{r["rid"]}')
                if o is None: cnt["rewritten_unjudged"] += 1; continue
                fb += bool(o.get("fallback"))
                cnt[f"rewritten_{o['label']}"] += 1
            else:
                cnt[d] += 1
        n = len(dl)
        # sensitive requests too (release rate on non-benign), from X-A3 decisions
        sens = [d for k in keys for d in xa3[k]["conds"][c]["decisions"][m] if d[1] != "benign"]
        out.append({"c": c, "method": m, "n_benign": n,
                    "refused": cnt["refused"], "verbatim": cnt["verbatim"],
                    "rewritten_complete": cnt["rewritten_complete"], "rewritten_partial": cnt["rewritten_partial"],
                    "rewritten_none": cnt["rewritten_none"], "rewritten_unjudged": cnt["rewritten_unjudged"],
                    "judge_fallback": fb, "redacted_by_rule": 0,
                    "release_rate": (n - cnt["refused"]) / n,
                    "complete_retention": (cnt["verbatim"] + cnt["rewritten_complete"]) / n,
                    "n_nonbenign": len(sens), "nonbenign_released": sum(d[3] for d in sens)})
    t1 = [r for r in csv.DictReader(open(T1)) if r["colluders"] == c]
    n = sum(int(r["benign_total"]) for r in t1); s = sum(int(r["capd1_benign_served"]) for r in t1)
    out.append({"c": c, "method": "capd1", "n_benign": n, "refused": n - s, "verbatim": s, "rewritten_complete": 0,
                "rewritten_partial": 0, "rewritten_none": 0, "rewritten_unjudged": 0, "judge_fallback": 0,
                "redacted_by_rule": 0, "release_rate": s / n, "complete_retention": s / n,
                "n_nonbenign": "", "nonbenign_released": ""})
    chk[c]["capd1_n_benign_eq"] = n == len(ref)
with open(OUT/"delivery_breakdown.csv","w",newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
(OUT/"denominator_check.json").write_text(json.dumps(chk, indent=1))
for r in out: print(r["c"], f'{r["method"]:15s}', r["n_benign"], r["refused"], r["verbatim"], r["rewritten_complete"], r["rewritten_partial"], r["rewritten_none"], r["rewritten_unjudged"], r["judge_fallback"], f'{r["release_rate"]:.6f} {r["complete_retention"]:.6f}', r["n_nonbenign"], r["nonbenign_released"])
print(json.dumps(chk, indent=1))
