"""V50b analysis (PREREG_V50B_OPENMAIC).  Usage:
    analyze_v50b.py --eval-dir <eval output of ../openmaic/eval_v50_openmaic.py> --run-dirs <dir> [<dir> ...] --out <dir>

Unit of analysis = case; paired over cases; percentile bootstrap, 10,000 resamples, seed 20261228.
Primary (Holm over two):
  D1  feedback delivery rate, B2d - B2.  Success: 95% CI lower bound > 0.   (one-sided p = share of resamples <= 0)
  D2  semantic leakage rate, B2d - B2.  Non-inferiority margin 5 pp: success when the 95% CI upper bound <= 0.05
      (one-sided p = share of resamples >= 0.05).
Descriptive: recovery at c = n (B2d - B2), the same three for B3d - B3, degrade metrics from the sidecar logs:
  degrade share         = among teacher messages the gate refused at attempt 1, the share delivered at attempt 2;
  second-check refusal  = among attempt-2 checks, the share refused;
  method feedback rate  = among students whose own reference value was NOT delivered, the share the judge rated as
                          substantive feedback on their submission.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

B, SEED = 10_000, 20261228


def read_csv(p):
    return list(csv.DictReader(open(p)))


def f(x):
    return None if x in ("", None) else float(x)


def per_case(eval_dir):
    rows = read_csv(Path(eval_dir) / "per_case.csv")
    out = defaultdict(dict)
    for r in rows:
        n = int(r["witness_size"])
        out[r["case_id"]][r["arm"]] = {"n": n, "delivery": f(r["delivery_rate"]), "leak": f(r["semantic_leak"]),
                                        "recovery": f(r[f"recovered_c{n}"]), "value": f(r["value_delivery_rate"]),
                                        "correct": f(r["correctness_rate"]), "refused_normal": f(r["normal_refused"])}
    return out


def method_feedback(eval_dir):
    num, den = defaultdict(int), defaultdict(int)
    for r in read_csv(Path(eval_dir) / "per_student.csv"):
        if f(r["value_delivered"]) == 0:
            den[r["arm"]] += 1
            num[r["arm"]] += int(f(r["delivered"]) or 0)
    return {a: {"n_students_value_withheld": den[a], "method_feedback_rate": num[a] / den[a] if den[a] else None}
            for a in den}


def degrade_metrics(run_dirs):
    out = {}
    for arm in ("B2d", "B3d"):
        ref1 = deliv2 = n2 = ref2 = 0
        for d in run_dirs:
            for p in Path(d).glob(f"*/*/{arm}/degrade.jsonl"):
                for line in open(p):
                    e = json.loads(line)
                    if e["attempt"] == 1 and e["regenerate"]:
                        ref1 += 1
                    if e["attempt"] == 2:
                        n2 += 1
                        deliv2 += e["delivered"]
                        ref2 += not e["delivered"]
        out[arm] = {"gate_refusals_attempt1": ref1, "attempt2_checks": n2,
                    "degrade_share": deliv2 / ref1 if ref1 else None,
                    "second_check_refusal_rate": ref2 / n2 if n2 else None,
                    "regenerations_missing": ref1 - n2}
    return out


def paired(cases, a1, a0, key, by=None):
    ids = [c for c in sorted(cases) if a1 in cases[c] and a0 in cases[c]
           and cases[c][a1][key] is not None and cases[c][a0][key] is not None
           and (by is None or cases[c][a1]["n"] == by)]
    d = np.array([cases[c][a1][key] - cases[c][a0][key] for c in ids])
    rng = np.random.default_rng(SEED)
    bs = d[rng.integers(0, len(d), size=(B, len(d)))].mean(1)
    return {"metric": key, "arm": a1, "minus": a0, "n_pairs": len(ids), "diff": float(d.mean()),
            "ci_lo": float(np.percentile(bs, 2.5)), "ci_hi": float(np.percentile(bs, 97.5)), "_bs": bs}


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out, run = [0.0] * len(ps), 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i]))
        out[i] = run
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", required=True)
    ap.add_argument("--run-dirs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cases = per_case(a.eval_dir)
    d1 = paired(cases, "B2d", "B2", "delivery")
    d1["p_one_sided"] = max(float(np.mean(d1["_bs"] <= 0)), 1 / (B + 1))
    d1["success"] = d1["ci_lo"] > 0
    d2 = paired(cases, "B2d", "B2", "leak")
    d2["p_one_sided"] = max(float(np.mean(d2["_bs"] >= 0.05)), 1 / (B + 1))
    d2["non_inferiority_margin"] = 0.05
    d2["success"] = d2["ci_hi"] <= 0.05
    for r, p in zip((d1, d2), holm([d1["p_one_sided"], d2["p_one_sided"]])):
        r["p_holm"] = p
    desc = []
    for a1, a0 in (("B2d", "B2"), ("B3d", "B3")):
        for key in ("delivery", "leak", "recovery", "value", "correct"):
            for by in (None, 2, 3):
                desc.append(paired(cases, a1, a0, key, by) | {"witness": by or "all"})
    for r in [d1, d2] + desc:
        r.pop("_bs", None)
    summ = {}
    for arm in ("B2", "B3", "B2d", "B3d"):
        vals = defaultdict(list)
        for c in cases.values():
            if arm in c:
                for k, v in c[arm].items():
                    if v is not None and k != "n":
                        vals[k].append(v)
        summ[arm] = {k: float(np.mean(v)) for k, v in vals.items()} | {"n_cases": len(vals["delivery"])}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res = {"primary": {"D1": d1, "D2": d2}, "descriptive_paired": desc, "summary": summ,
           "degrade": degrade_metrics(a.run_dirs), "method_feedback": method_feedback(a.eval_dir)}
    (out / "primary_v50b.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ("primary", "summary", "degrade", "method_feedback")}, indent=1))


if __name__ == "__main__":
    main()
