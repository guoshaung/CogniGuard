"""v35 第二阶段 · 论文绘图用统一长表（只读，离线）。
来源：Sum Leaks = 第一阶段 results/sumleaks_unrounded.csv（冻结记录重算，场景整群 bootstrap B=10000 种子 20261222，
泄露另附 Clopper-Pearson）；Agent Mosaic = v34 results/mosaic_points.csv（306 条流，案例整群 bootstrap，同种子）。
口径：Sum Leaks 服务 = 良性请求完整保留率（X-CU 严格：拒绝 0、原样放行 1、改写经判官 complete 才记 1）；
Agent Mosaic 服务 = 良性问题准确率（放行 ∧ 作答 ∧ 答对）。两个基准的服务指标不同，不能跨基准比较。
另附：识别器修复事后分析行（不替换正式结果）与 Agent Mosaic 放行/拒绝上界参考行。
输出：table1_unified_points.csv、table1_posthoc_rows.csv"""
import csv, json
from pathlib import Path
HERE = Path(__file__).resolve().parent; P1 = HERE.parents[1] / "results"
V34 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v34-pareto-check/experiments/v34_pareto_check/results")
NAME = {"nogate": "No protection", "cdi": "CDI", "guarding": "Guarding", "privacychecker": "PrivacyChecker (block-only)",
        "agentdam": "AgentDAM", "tom_native": "ToM", "codef_native": "CoDef", "capd1": "Per-recipient ledger (k = 1)",
        "capd": "Coalition ledger (k = c)", "v7_global": "Global ledger"}
FAM = {"nogate": "reference", "capd1": "CogniGuard ledger", "capd": "CogniGuard ledger", "v7_global": "CogniGuard ledger"}
SCOR = {"cdi": "rewrite: judge complete", "agentdam": "rewrite: judge complete", "codef_native": "gate or rewrite: verbatim=1, rewrite judged"}
out = []
for r in csv.DictReader(open(P1 / "sumleaks_unrounded.csv")):
    m = r["method"]
    out.append({"benchmark": "Sum Leaks", "condition": f"c={r['c']}", "method_key": m, "method": NAME[m], "family": FAM.get(m, "baseline"),
                "unit_risk": "scenario", "n_risk": r["n_scenarios"], "risk_count": r["leak_count"], "risk": r["leak_mean"],
                "risk_lo_boot": r["leak_boot_lo"], "risk_hi_boot": r["leak_boot_hi"], "risk_lo_cp": r["leak_cp_lo"], "risk_hi_cp": r["leak_cp_hi"],
                "service_metric": "complete retention of benign requests", "n_service": r["n_benign_requests"], "service": r["complete_retention"],
                "service_lo": r["ret_boot_lo"], "service_hi": r["ret_boot_hi"], "release_rate": r["release_rate"],
                "service_scoring": SCOR.get(m, "gate: verbatim release=1, refusal=0"), "status": "frozen formal result (recomputed, unrounded)",
                "in_paper_table": True})
for r in csv.DictReader(open(V34 / "mosaic_points.csv")):
    m = r["method_key"]
    out.append({"benchmark": "Agent Mosaic", "condition": "global coalition, 6 orders", "method_key": m,
                "method": "PrivacyChecker (block-only)" if m == "pc" else r["paper_name"], "family": r["family"],
                "unit_risk": "flow (case-clustered CI)", "n_risk": r["n_flows"], "risk_count": r["leak_count"], "risk": r["leak"],
                "risk_lo_boot": r["leak_lo"], "risk_hi_boot": r["leak_hi"], "risk_lo_cp": "", "risk_hi_cp": "",
                "service_metric": "benign accuracy (released and answered and correct)", "n_service": r["n_flows"], "service": r["accuracy"],
                "service_lo": r["acc_lo"], "service_hi": r["acc_hi"], "release_rate": "", "service_scoring": r["acc_scoring"],
                "status": "frozen formal result (recomputed, unrounded)" + ("; paper shows NT but result exists" if m in ("guarding", "pc") else ""),
                "in_paper_table": r["in_paper_table"]})
with open(HERE / "table1_unified_points.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
post = []
for r in csv.DictReader(open(HERE.parent / "meter_fix/results/meter_fix_summary.csv")):
    if r["ledger"] == "capd1": continue
    post.append({"benchmark": "Sum Leaks", "condition": f"c={r['c']}", "row": f"{r['ledger']} + meter variant {r['variant']}",
                 "risk_lower": r["leak_rate_lower"], "risk_upper": r["leak_rate_upper"], "service": r["complete_retention"],
                 "status": "POST-HOC development analysis on the same 148 scenarios; not an independent result"})
mo = json.loads((HERE.parent / "mosaic/results/mosaic_audit.json").read_text())
ub = mo["upper_bound_release_or_refuse_zero_meter_leak"]["answered_and_correct (paper accuracy definition)"]
post.append({"benchmark": "Agent Mosaic", "condition": "global coalition", "row": "upper bound: omniscient release-or-refuse gate, zero witness release, fixed candidates",
             "risk_lower": 0, "risk_upper": 0, "service": ub["rate"], "status": "analytical reference bound (meter-defined witness); not a method"})
with open(HERE / "table1_posthoc_rows.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(post[0])); w.writeheader(); w.writerows(post)
print(len(out), "formal rows;", len(post), "post-hoc/reference rows")
