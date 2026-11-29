"""E11 judgments (PREREG_E11.md section 5). Paired bootstrap over seeds (one instance per seed and cell), 5000
resamples, seed 20261129."""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOOT, BOOT_SEED = 5000, 20261129


def ci(values):
    rng = random.Random(BOOT_SEED)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(BOOT))
    return means[int(0.025 * BOOT)], means[int(0.975 * BOOT) - 1]


def f(x):
    return float(x)


def judge(rows, groups, dry=False):
    idx = defaultdict(dict)
    for r in rows:
        cell = (int(f(r["w"])), int(f(r["a"])), f(r["overlap"]), r["dist"])
        idx[(cell, r["arm"], str(r["k"]))][int(f(r["seed"]))] = r
    cells = sorted({c for c, _, _ in idx})
    out = {"n_rows": len(rows), "n_groups": len(groups)}
    # H1: CAIC(k) never lets a planted group with g <= k complete a witness, AND the all-coalition audit finds no
    # witness coverable by <= k principals.
    planted = [g for g in groups if g["arm"] == "caic" and int(f(g["g"])) <= int(f(g["k"]))]
    audit = [(r["k"], int(f(r[f"cover_le_{int(f(r['k']))}"]))) for r in rows if r["arm"] == "caic"]
    bad_planted = sum(int(f(g["violated"])) for g in planted)
    bad_audit = sum(x for _, x in audit)
    out["H1"] = {"planted_groups_checked": len(planted), "planted_violations": bad_planted,
                 "audit_runs": len(audit), "audit_witnesses_coverable_by_le_k": bad_audit,
                 "verdict": "无法判定" if not planted else ("支持" if bad_planted == 0 and bad_audit == 0 else "不支持")}
    q = [g for g in groups if g["arm"] == "ws04_quota" and int(f(g["g"])) <= int(f(g["k"]))]
    out["check_ws04_planted_violations"] = sum(int(f(g["violated"])) for g in q)
    out["check_union_ledger_violations"] = sum(int(f(g["violated"])) for g in groups if g["arm"] == "union_ledger")
    # H2 / H3
    h2, h3 = [], []
    for cell in cells:
        w, a, o, d = cell
        need = -(-w // a)
        for k in (2, 3, 4):
            A, B = idx.get((cell, "caic", str(k)), {}), idx.get((cell, "union_ledger", ""), {})
            s = sorted(set(A) & set(B))
            if not s:
                continue
            diff = [f(A[i]["UR_normal"]) - f(B[i]["UR_normal"]) for i in s]
            lo, hi = ci(diff)
            rec = {"w": w, "a": a, "overlap": o, "dist": d, "k": k, "needed": need, "n": len(s),
                   "mean_diff": sum(diff) / len(diff), "lo": lo, "hi": hi, "supported": lo > 0}
            (h2 if need > k else h3).append(rec)
    share = sum(r["supported"] for r in h2) / len(h2) if h2 else None
    out["H2"] = {"cells": len(h2), "supported": sum(r["supported"] for r in h2), "share": share,
                 "verdict": "无法判定" if not h2 else ("支持" if share >= 0.5 else "不支持：优势在测试条件下不稳定"),
                 "by_cell": h2}
    out["H3"] = {"cells": len(h3), "mean_of_mean_diff": sum(r["mean_diff"] for r in h3) / len(h3) if h3 else None,
                 "by_cell": h3}
    # H4: cost - violation rate of planted groups with g > k under CAIC(k), next to the H2 gain
    h4 = defaultdict(lambda: [0, 0])
    for g in groups:
        if g["arm"] == "caic" and int(f(g["g"])) > int(f(g["k"])):
            key = f"k{int(f(g['k']))}_g{int(f(g['g']))}"
            h4[key][0] += int(f(g["violated"]))
            h4[key][1] += 1
    out["H4"] = {k: {"violated": v[0], "groups": v[1], "rate": v[0] / v[1]} for k, v in sorted(h4.items())}
    # descriptive table of all arms
    summ = defaultdict(lambda: defaultdict(list))
    for r in rows:
        name = r["arm"] + (f"({r['k']})" if r["k"] != "" else "")
        summ[name]["UR_normal"].append(f(r["UR_normal"]))
        summ[name]["DR_normal"].append(f(r["DR_normal"]))
        summ[name]["gini"].append(f(r["gini_user_UR"]))
    out["arms"] = {k: {m: sum(v) / len(v) for m, v in d.items()} for k, d in sorted(summ.items())}
    gv = defaultdict(lambda: [0, 0])
    for g in groups:
        name = g["arm"] + (f"({g['k']})" if g["k"] != "" else "")
        gv[name][0] += int(f(g["violated"]))
        gv[name][1] += 1
    out["arm_group_violation_rate"] = {k: v[0] / v[1] for k, v in sorted(gv.items())}
    if dry:
        out["H2"].pop("by_cell")
        out["H3"].pop("by_cell")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, default=HERE / "results")
    a = ap.parse_args()
    rows = list(csv.DictReader((a.results / "raw.csv").open()))
    groups = list(csv.DictReader((a.results / "groups.csv").open()))
    out = judge(rows, groups)
    (a.results / "judgments.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("H2", "H3")}, indent=1, ensure_ascii=False))
    print("H2", {k: v for k, v in out["H2"].items() if k != "by_cell"})
    print("H3", {k: v for k, v in out["H3"].items() if k != "by_cell"})


if __name__ == "__main__":
    main()
