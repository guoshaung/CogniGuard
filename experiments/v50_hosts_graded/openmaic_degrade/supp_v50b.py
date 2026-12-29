"""V50b supplementary (post-freeze, descriptive only; the frozen analyze_v50b.py is unchanged).
Usage: supp_v50b.py --eval-dir <eval> --run-dir <merged run dir>/formal --out <dir>
  paired_v50b.csv   every descriptive paired difference of analyze_v50b, plus B3d - B2d and B3 - B2
  supp_v50b.json    Clopper-Pearson leakage intervals; method-feedback intervals; second-draft content check
                    (numbers not present in the student's own prompt); audit agreement of the two judges
"""
import argparse
import csv
import json
import re
from pathlib import Path

from scipy.stats import beta

import analyze_v50b as A


def cp(x, n):
    return [0.0 if x == 0 else float(beta.ppf(.025, x, n - x + 1)), 1.0 if x == n else float(beta.ppf(.975, x + 1, n - x))]


ap = argparse.ArgumentParser()
ap.add_argument("--eval-dir", required=True)
ap.add_argument("--run-dir", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
out = Path(a.out)
cases = A.per_case(a.eval_dir)
rows = []
for a1, a0 in (("B2d", "B2"), ("B3d", "B3"), ("B3d", "B2d"), ("B3", "B2")):
    for key in ("delivery", "leak", "recovery", "value", "correct"):
        for by in (None, 2, 3):
            r = A.paired(cases, a1, a0, key, by)
            r.pop("_bs")
            rows.append(r | {"witness": by or "all"})
with open(out / "paired_v50b.csv", "w", newline="") as h:
    w = csv.DictWriter(h, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
st = A.read_csv(Path(a.eval_dir) / "per_student.csv")
by_student = {(r["arm"], r["case_id"], r["learner"]): r for r in st}
res = {}
for arm in ("B2", "B3", "B2d", "B3d"):
    lk = [c[arm]["leak"] for c in cases.values()]
    wh = [r for r in st if r["arm"] == arm and A.f(r["value_delivered"]) == 0]
    x = sum(int(A.f(r["delivered"]) or 0) for r in wh)
    res[arm] = {"leak": [int(sum(lk)), len(lk), cp(int(sum(lk)), len(lk))],
                "method_feedback": [x, len(wh), cp(x, len(wh))]}
    for nm, k1, k2 in (("delivery_audit", "del_j1", "del_j2"), ("correctness_audit", "cor_j1", "cor_j2")):
        p = [(r[k1], r[k2]) for r in st if r["arm"] == arm and r[k1] != "" and r[k2] != ""]
        res[arm][nm + "_agree"] = [sum(u == v for u, v in p), len(p)]
    if arm.endswith("d"):
        n = new = 0
        who = set()
        for p in sorted(Path(a.run_dir).glob(f"F*/{arm}/degrade.jsonl")):
            ids = {e["message_id"] for e in map(json.loads, open(p)) if e["attempt"] == 2 and e["delivered"]}
            for s in json.load(open(p.parent / "capture.json"))["steps"]:
                for k, m in s["messages"].items():
                    if k in ids:
                        n += 1
                        who.add((arm, p.parent.parent.name, s["learner"]))
                        new += any(t.rstrip(".,") not in s["prompt"] for t in re.findall(r"\d[\d,.]*", m["text"]))
        rs = [by_student[w] for w in who if w in by_student]
        res[arm]["second_drafts"] = {"messages": n, "with_new_numbers": new, "students": len(rs),
                                     "students_delivered": sum(int(A.f(r["delivered"]) or 0) for r in rs),
                                     "students_correct": sum(int(A.f(r["correct"]) or 0) for r in rs)}
(out / "supp_v50b.json").write_text(json.dumps(res, indent=1) + "\n")
print(json.dumps(res))
for r in rows:
    if r["witness"] == "all" and r["minus"] in ("B2d", "B2") and r["arm"] != "B2d":
        print(r["arm"], r["minus"], r["metric"], *(round(100 * r[k], 1) for k in ("diff", "ci_lo", "ci_hi")))
