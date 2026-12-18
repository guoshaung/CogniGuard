"""OpenMAIC hostinf (B0T / B3 / B4 / B4P; §5.6.4) high-confidence posterior mass from the frozen exact enumeration.
Source: v28-review/experiments/v18_prob_dist_20261214/openmaic/enumerated_branch_posteriors.csv (204 rows, 'policy' reading).
Per (arm, scenario, case, coalition): take the last step; HC_theta = sum of branch_weight with map_posterior >= theta.
Reported: mean over (scenario, case, coalition) slots, by arm. Output ../values/openmaic_hostinf.json
"""
import csv, json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

SRC = Path("/Users/MBP/Exp/CogniGuard/worktrees/v28-review/experiments/v18_prob_dist_20261214/openmaic/enumerated_branch_posteriors.csv")
OUT = Path(__file__).resolve().parent.parent / "values" / "openmaic_hostinf.json"
rows = [r for r in csv.DictReader(open(SRC)) if r["semantics"] == "policy"]
last = defaultdict(int)
for r in rows:
    k = (r["arm"], r["scenario"], r["case_hash"], r["coalition"])
    last[k] = max(last[k], int(r["step"]))
slots = defaultdict(lambda: {"w": Fraction(0), "hc09": Fraction(0), "hc099": Fraction(0), "exp_max": Fraction(0)})
for r in rows:
    k = (r["arm"], r["scenario"], r["case_hash"], r["coalition"])
    if int(r["step"]) != last[k]:
        continue
    w = Fraction(r["branch_weight_exact"]); m = Fraction(r["map_posterior_exact"])
    s = slots[k]; s["w"] += w; s["exp_max"] += w * m
    s["hc09"] += w * (m >= Fraction(9, 10)); s["hc099"] += w * (m >= Fraction(99, 100))
out = defaultdict(lambda: {"slots": 0, "hc09": 0.0, "hc099": 0.0, "exp_map": 0.0, "weight_check_max_dev": 0.0})
for (arm, *_), s in slots.items():
    o = out[arm]; o["slots"] += 1
    o["hc09"] += float(s["hc09"] / s["w"]); o["hc099"] += float(s["hc099"] / s["w"]); o["exp_map"] += float(s["exp_max"] / s["w"])
    o["weight_check_max_dev"] = max(o["weight_check_max_dev"], abs(float(s["w"]) - 1))
for arm, o in out.items():
    n = o["slots"]
    for m in ("hc09", "hc099", "exp_map"):
        o[m] = round(o[m] / n, 4)
OUT.write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
