"""汇总 dev_kappa.csv：按实例组与臂取均值（每实例等权；开发实例，探索性）。"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader(open(HERE / "results" / "dev_kappa.csv")))
COLS = ["km2_mass", "p_mass", "SU", "SSU_formal", "SSU99", "SSU90", "SSU75", "bgT_post", "bgT_prior", "K999",
        "K99", "K90", "K75", "ex_K99", "bgS_post", "P90", "rate_X", "rate_D", "cpu_s"]
ARMS = [("J2|IMM", "999/1000"), ("J2|IMM", "99/100"), ("J2|IMM", "19/20"), ("J2|IMM", "9/10"), ("J2|IMM", "3/4"),
        ("J1|IMM", ""), ("P|IMM", ""), ("MOD", ""), ("NONE", "")]
CASES = ("NEW/680069", "NEW/680076", "NEW/680082")
groups = {"S4 案例 680069/76/82": lambda r: r["inst"] in CASES,
          "压力模板 L2/T3b": lambda r: r["inst"].startswith("V25/L2") or r["inst"].startswith("V25/L3"),
          "普通 NEW 680000-680011": lambda r: r["inst"].startswith("NEW/6800") and r["inst"] not in CASES,
          "阴性对照 CTRL": lambda r: r["inst"].startswith("V25/CTRL"),
          "全部": lambda r: True}
out = []
for gname, pred in list(groups.items()) + [(i, (lambda i: (lambda r: r["inst"] == i))(i)) for i in sorted({r["inst"] for r in rows})]:
    sel = [r for r in rows if pred(r)]
    for m, k in ARMS:
        rs = [r for r in sel if r["method"] == m and r["kappa"] == k]
        if not rs:
            continue
        d = {"group": gname, "arm": f"{m}" + (f" κ={k}" if k else ""), "n_inst": len(rs)}
        for c in COLS:
            d[c] = round(sum(float(r.get(c) or 0) for r in rs) / len(rs), 4)
        out.append(d)
with open(HERE / "results" / "dev_kappa_summary.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
if "-q" not in sys.argv:
    for d in out:
        if d["group"] in groups or d["group"] in CASES or "w_horn" in d["group"] or "T3b" in d["group"]:
            print(d["group"][:22].ljust(22), d["arm"].ljust(18), " ".join(f"{c[:6]}={d[c]}" for c in COLS))
