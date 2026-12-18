"""汇总 r2_dev.csv：每臂对实例等权平均，分组：全部 / 既有开发实例 / 新种子（排除生成器结构排除）/ S4 案例。"""
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader(open(HERE / "results" / "r2_dev.csv")))
COLS = ["U_b", "SU", "refuse", "only_X_infosets", "PVR", "R_exact", "R_abs0.75", "R_abs0.9", "R_abs0.99",
        "R_rel2", "R_rel3", "R_C0.75x3", "R_gt0.75", "R_gt0.9", "R_gt0.999", "SSU_exact", "SSU_risk_abs0.75",
        "SSU_risk_C0.75x3", "bgT_post", "bgT_prior", "cpu_s", "cert_cap_reject", "cur_above_cap"]
ARMS = []
for r in rows:
    if r["arm"] not in ARMS:
        ARMS.append(r["arm"])
CASES = ("680069", "680076", "680082")
groups = {
    "全部": lambda r: True,
    "既有开发实例(22)": lambda r: r["src"] == "OLD",
    "新种子680200-239(未排除)": lambda r: r["src"] == "NEWSEED" and r["excluded"] == "0",
    "S4案例": lambda r: any(c in r["inst"] for c in CASES),
    "CTRL阴性对照": lambda r: "CTRL" in r["inst"],
}
out = []
for g, pred in groups.items():
    for a in ARMS:
        rs = [r for r in rows if pred(r) and r["arm"] == a]
        if not rs:
            continue
        d = {"group": g, "arm": a, "n_inst": len(rs)}
        for c in COLS:
            vals = [float(r[c]) for r in rs if r.get(c) not in ("", None)]
            d[c] = round(sum(vals) / len(vals), 4) if vals else ""
        out.append(d)
with open(HERE / "results" / "r2_summary.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
eq = [r for r in rows if r["arm"] == "E t=0.75"]
info = {"E_eq_A075_tree": f"{sum(r['E_eq_A075_tree'] == '1' for r in eq)}/{len(eq)}",
        "new_seed_classes": sorted({(r['inst'], r['class'], r['excluded']) for r in rows if r['src'] == 'NEWSEED'})[:3],
        "n_new_seed_excluded": len({r['inst'] for r in rows if r['src'] == 'NEWSEED' and r['excluded'] == '1'}),
        "n_new_seed": len({r['inst'] for r in rows if r['src'] == 'NEWSEED'}),
        "compiled_family_sizes_old": sorted({r['compiled_family_sizes'] for r in rows if r['src'] == 'OLD'})}
(HERE / "results" / "r2_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
print(json.dumps(info, ensure_ascii=False))
for d in out:
    print(d["group"][:14].ljust(14), d["arm"].ljust(14), " ".join(f"{c.replace('R_','')[:9]}={d[c]}" for c in COLS))
