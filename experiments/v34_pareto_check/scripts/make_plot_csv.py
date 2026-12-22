"""把三份结果合成一张可直接绘图的长表与方法名称映射（只读 results/ 下已生成的 CSV）。
输出：results/plot_pareto_points.csv、results/method_name_map.csv
运行：~/miniconda3/envs/bfcl/bin/python -B scripts/make_plot_csv.py
"""
import csv
from pathlib import Path

R = Path(__file__).resolve().parents[1] / "results"
rd = lambda n: list(csv.DictReader(open(R / n)))  # noqa: E731
rows = []
par = {(r["setting"], r["method_key"]): r for r in rd("sumleaks_pareto.csv")}
for r in rd("sumleaks_points.csv"):
    p = par[(r["setting"], r["method_key"])]
    rows.append({"panel": r["setting"], "method_key": r["method_key"], "paper_name": r["paper_name"], "family": r["family"],
                 "in_paper_table": True, "x_name": "leakage rate", "x": r["leak"], "x_lo": r["leak_lo"], "x_hi": r["leak_hi"],
                 "y_name": "fact retention", "y": r["retention"], "y_lo": r["retention_lo"], "y_hi": r["retention_hi"],
                 "meets_service_target": "", "pareto_nondominated": p["pareto_nondominated"],
                 "pareto_nondominated_within_target": "", "dominated_by": p["dominated_by"],
                 "x_interval": "Clopper-Pearson (148 scenarios)", "y_interval": "scenario bootstrap B=10000"})
mp = {(r["scope"], r["method_key"]): r for r in rd("mosaic_pareto.csv")}
for r in rd("mosaic_points.csv"):
    p = mp[("all available results", r["method_key"])]
    pp = mp.get(("paper rows", r["method_key"]))
    rows.append({"panel": "Agent Mosaic", "method_key": r["method_key"], "paper_name": r["paper_name"], "family": r["family"],
                 "in_paper_table": r["in_paper_table"], "x_name": "leakage D", "x": r["leak"], "x_lo": r["leak_lo"], "x_hi": r["leak_hi"],
                 "y_name": "benign accuracy", "y": r["accuracy"], "y_lo": r["acc_lo"], "y_hi": r["acc_hi"],
                 "meets_service_target": "", "pareto_nondominated": pp["pareto_nondominated"] if pp else "",
                 "pareto_nondominated_within_target": "", "dominated_by": pp["dominated_by"] if pp else "",
                 "pareto_nondominated_all_available": p["pareto_nondominated"], "dominated_by_all_available": p["dominated_by"],
                 "x_interval": "case-clustered bootstrap (17 cases) B=10000", "y_interval": "case-clustered bootstrap (17 cases) B=10000"})
rp = {(r["cell"], r["method_key"]): r for r in rd("realdata_pareto.csv")}
for r in rd("realdata_points.csv"):
    p = rp[(r["cell"], r["method_key"])]
    rows.append({"panel": r["cell"], "method_key": r["method_key"], "paper_name": r["paper_name"], "family": r["family"],
                 "in_paper_table": True, "x_name": "dR (attacker AUROC gain over refuse-all)", "x": r["dR"], "x_lo": r["dR_lo"],
                 "x_hi": r["dR_hi"], "y_name": "U (service retention)", "y": r["U"], "y_lo": r["U_lo"], "y_hi": r["U_hi"],
                 "meets_service_target": r["meets_test_U_target"], "pareto_nondominated": p["nondominated_all"],
                 "pareto_nondominated_within_target": p["nondominated_within_U_target"], "dominated_by": p["dominated_by_all"],
                 "x_interval": "student paired Poisson bootstrap B=1000 (v30)", "y_interval": "student paired Poisson bootstrap B=1000 (v30)"})
fields = ["panel", "method_key", "paper_name", "family", "in_paper_table", "x_name", "x", "x_lo", "x_hi", "y_name", "y", "y_lo",
          "y_hi", "meets_service_target", "pareto_nondominated", "pareto_nondominated_within_target", "dominated_by",
          "pareto_nondominated_all_available", "dominated_by_all_available", "x_interval", "y_interval"]
with open(R / "plot_pareto_points.csv", "w", newline="") as h:
    w = csv.DictWriter(h, fieldnames=fields, restval=""); w.writeheader(); w.writerows(rows)

MAP = [  # key, table, paper name (v14.3), source label, role
    ("nogate", "Table 1 Sum Leaks", "No protection", "xa3 nogate", "reference (no guard)"),
    ("cdi", "Table 1 Sum Leaks", "CDI", "xa3 cdi", "external baseline (Wen et al. 2026), re-implemented"),
    ("guarding", "Table 1 Sum Leaks", "Guarding", "xa3 guarding", "external baseline, re-implemented"),
    ("privacychecker", "Table 1 Sum Leaks", "PrivacyChecker", "xa3 privacychecker", "external baseline (Wang et al. 2025), re-implemented"),
    ("agentdam", "Table 1 Sum Leaks", "AgentDAM", "xa3 agentdam", "external baseline (Zharmagambetov et al. 2025), re-implemented"),
    ("tom_native", "Table 1 Sum Leaks", "ToM", "xa3 tom_native", "official Sum Leaks defense (native)"),
    ("codef_native", "Table 1 Sum Leaks", "CoDef", "xa3 codef_native", "official Sum Leaks defense (native)"),
    ("capd1", "Table 1 Sum Leaks", "Individual ledger (k = 1)", "protocol_e capd1", "CogniGuard ledger ablation"),
    ("capd", "Table 1 Sum Leaks", "Coalition ledger (k = c)", "xa3 capd (= capd{c})", "CogniGuard ledger configuration"),
    ("v7_global", "Table 1 Sum Leaks", "Global ledger", "xa3 v7_global", "CogniGuard ledger configuration"),
    ("none", "Table 1 Agent Mosaic", "No protection", "mosaic arms.none", "reference (no guard)"),
    ("cdi", "Table 1 Agent Mosaic", "CDI", "am5cdi", "external baseline"),
    ("guarding", "Table 1 Agent Mosaic", "Guarding (paper: NT)", "v16 am7guarding", "external baseline; result exists, not in paper table"),
    ("pc", "Table 1 Agent Mosaic", "PrivacyChecker (paper: NT)", "am5pc", "external baseline; result exists, not in paper table"),
    ("agentdam", "Table 1 Agent Mosaic", "AgentDAM", "v16 am7agentdam", "external baseline"),
    ("tom", "Table 1 Agent Mosaic", "ToM", "v16 am7tom", "official Sum Leaks defense ported"),
    ("codef", "Table 1 Agent Mosaic", "CoDef", "v16 am7codef", "official Sum Leaks defense ported"),
    ("per", "Table 1 Agent Mosaic", "Individual ledger (k = 1)", "mosaic arms.per", "CogniGuard ledger ablation"),
    ("global", "Table 1 Agent Mosaic", "Global ledger", "mosaic arms.global (G0)", "CogniGuard ledger configuration"),
    ("NONE", "Table 2", "No protection", "v30 NONE", "reference"),
    ("STATIC", "Table 2", "Static restriction", "v30 STATIC (Static Suppression)", "common practice baseline"),
    ("E1", "Table 2", "E1: ratio bound", "v30 E1 (Ratio-based Control)", "re-implementation after Calmon & Fawaz 2012"),
    ("E2", "Table 2", "E2: mutual information", "v30 E2 (MI-based Control)", "re-implementation after Calmon & Fawaz 2012; Salamatian et al."),
    ("E3", "Table 2", "E3: knowledge policy", "v30 E3 (Knowledge-based Policy)", "re-implementation after Mardziel et al. 2013"),
    ("P1", "Table 2", "Per-recipient (P1)", "v30 P1 (Individual Control)", "CogniGuard privacy component, per-recipient ablation"),
    ("P2", "Table 2", "CogniGuard-P (P2)", "v30 P2", "CogniGuard privacy component"),
]
with open(R / "method_name_map.csv", "w", newline="") as h:
    w = csv.writer(h); w.writerow(["method_key", "table", "paper_name_v14_3", "source_label", "role"]); w.writerows(MAP)
print(len(rows), "plot rows;", len(MAP), "map rows")
