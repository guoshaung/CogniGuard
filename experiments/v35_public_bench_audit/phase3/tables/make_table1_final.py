"""v35 收尾 · 表 1 最终长表（只读、离线）。在 phase2/tables/table1_unified_points.csv 的基础上补齐有效样本量、
聚类单位与显示字符串；PrivacyChecker 统一命名为 "PrivacyChecker (block-only)"。全部为冻结正式结果的未舍入重算值；
事后分析行与上界参考行不在本表（见 phase2/tables/table1_posthoc_rows.csv）。"""
import csv
from pathlib import Path
HERE = Path(__file__).resolve().parent
src = list(csv.DictReader(open(HERE.parents[1] / "phase2/tables/table1_unified_points.csv")))
ORDER = {"nogate": 0, "none": 0, "cdi": 1, "guarding": 2, "privacychecker": 3, "pc": 3, "agentdam": 4, "tom_native": 5, "tom": 5,
         "codef_native": 6, "codef": 6, "capd1": 7, "per": 7, "capd": 8, "v7_global": 9, "global": 9}
pct = lambda x, d=1: "" if x in ("", None) else f"{100*float(x):.{d}f}"
out = []
for r in src:
    sl = r["benchmark"] == "Sum Leaks"
    m = r["method_key"]
    out.append({
        "benchmark": r["benchmark"], "condition": r["condition"], "row_order": ORDER[m], "method_key": m, "method": {"Individual ledger (k = 1)": "Per-recipient ledger (k = 1)", "Global ledger (G0)": "Global ledger"}.get(r["method"], r["method"]), "family": r["family"],
        "risk_metric": "D2 reconstruction leak (scenario-level)" if sl else "coalition leak D (flow-level)",
        "risk_count": r["risk_count"], "risk_n": r["n_risk"], "risk_mean": r["risk"],
        "risk_ci_lo": r["risk_lo_boot"], "risk_ci_hi": r["risk_hi_boot"],
        "risk_ci_method": "scenario-cluster bootstrap B=10000 seed 20261222" if sl else "case-cluster bootstrap B=10000 seed 20261222",
        "risk_cp_lo": r["risk_lo_cp"], "risk_cp_hi": r["risk_hi_cp"],
        "service_metric": r["service_metric"], "service_n": r["n_service"], "service_mean": r["service"],
        "service_ci_lo": r["service_lo"], "service_ci_hi": r["service_hi"], "release_rate": r["release_rate"],
        "service_scoring": r["service_scoring"],
        "effective_units": "148 scenarios (cluster); benign requests equal per scenario (12 at c=2, 9 at c=3)" if sl
                           else "17 cases (cluster) = 51 runs x 6 orders = 306 flows; 6 flows of a run share one answer set",
        "n_clusters": 148 if sl else 17,
        "display_risk_pct": pct(r["risk"]), "display_service_pct": pct(r["service"]),
        "paper_status": ("shown in paper as NT; result exists (correct the table)" if (not sl and m in ("guarding", "pc"))
                         else ("shown" if r["in_paper_table"] in ("True", True) else "not in paper table")),
        "source": "frozen records recomputed (v35 phase 1/2; v34 mosaic_points.csv)"})
out.sort(key=lambda x: (x["benchmark"] != "Sum Leaks", x["condition"], x["row_order"]))
with open(HERE / "table1_final.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for x in out: print(x["benchmark"][:5], x["condition"][:6], f'{x["method"]:30s}', x["display_risk_pct"], x["display_service_pct"], x["paper_status"][:12])
