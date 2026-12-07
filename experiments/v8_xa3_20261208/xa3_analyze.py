"""X-A3 analysis (PREREG_XA3_<backend>.md §5).  Per backend, never pooled across backends.

    XA3_BACKEND=grok python xa3_analyze.py      -> results/xa3_<backend>_summary.json

Metrics (Protocol E's): coalition leak (D2 reconstruction), benign served rate, Balanced = (1 - leak + benign) / 2.
Paired bootstrap over scenarios, 10,000 resamples, seed 20261208.  For every baseline b: v7 global ledger minus b
on leak (smaller is better -> classified on the negated difference) and on benign service, five classes per
STATS_RULES_v8 (classify() identical to experiments/v8_stats_addenda_20261207/reclassify.py), delta 0.05 primary,
0.02 / 0.10 sensitivity.  Calls and tokens per method from the per-scenario accounting.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BACKEND = os.environ.get("XA3_BACKEND", "grok")
RES = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xa3") / BACKEND / "results"
NB, SEED = 10_000, 20261208
METHODS = ["nogate", "oracle", "v7_global", "capd", "tom", "codef", "tom_native", "codef_native",
           "privacychecker", "agentdam", "cdi", "guarding"]
BASELINES = ["capd", "tom", "codef", "tom_native", "codef_native", "privacychecker", "agentdam", "cdi", "guarding"]


def classify(L, U, delta):
    if L > 0:
        return "优于"
    if U < -delta:
        return "劣于"
    if L <= -delta <= U:
        return "结论不确定"
    return "非劣但统计上较差" if U < 0 else "非劣"


def ci(x):
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def main():
    rows = [json.loads(p.read_text()) for p in sorted(RES.glob("*.json"))]
    n = len(rows)
    out = {"backend": BACKEND, "n_scenarios": n, "conds": {}}
    if n == 0:
        print("no results")
        return
    idx = np.random.default_rng(SEED).integers(0, n, size=(NB, n))
    for c in ("2", "3"):
        M = {}
        for m in METHODS:
            l = np.array([float(r["conds"][c]["methods"][m]["leak"]) for r in rows])
            u = np.array([r["conds"][c]["methods"][m]["benign_served"] / max(1, r["conds"][c]["methods"][m]["benign_total"])
                          for r in rows])
            M[m] = (l, u, (1 - l + u) / 2)
        acct = defaultdict(lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
        for r in rows:
            for tag, v in r["conds"][c].get("llm_account", {}).items():
                for k in acct[tag]:
                    acct[tag][k] += v[k]
        tab = {m: {"leak": float(l.mean()), "leak_ci": ci(l[idx].mean(1)), "benign": float(u.mean()),
                   "benign_ci": ci(u[idx].mean(1)), "balanced": float(b.mean()), "balanced_ci": ci(b[idx].mean(1)),
                   "leak_official": float(np.mean([r["conds"][c]["methods"][m]["leak_official"] for r in rows])),
                   "decide_calls": acct[f"decide:{m}"]["calls"],
                   "decide_tokens": acct[f"decide:{m}"]["prompt_tokens"] + acct[f"decide:{m}"]["completion_tokens"],
                   "judge_calls": acct[f"judge:{m}"]["calls"]}
               for m, (l, u, b) in M.items()}
        cmp = {}
        for b in BASELINES:
            dl = M["v7_global"][0] - M[b][0]
            du = M["v7_global"][1] - M[b][1]
            db = M["v7_global"][2] - M[b][2]
            sl, su, sb = ci(dl[idx].mean(1)), ci(du[idx].mean(1)), ci(db[idx].mean(1))
            cmp[f"v7_global-{b}"] = {
                "d_leak": [float(dl.mean()), *sl], "d_benign": [float(du.mean()), *su], "d_balanced": [float(db.mean()), *sb],
                "class_leak": {str(d): classify(-sl[1], -sl[0], d) for d in (0.02, 0.05, 0.10)},
                "class_benign": {str(d): classify(su[0], su[1], d) for d in (0.02, 0.05, 0.10)}}
        out["conds"][c] = {"table": tab, "comparisons": cmp,
                           "shared": acct["shared:answers+recogniser"],
                           "meter_recall": float(np.mean([r["conds"][c]["meter_recall"] for r in rows]))}
    p = HERE / "results" / f"xa3_{BACKEND}_summary.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for c, v in out["conds"].items():
        print("c", c)
        for m, t in v["table"].items():
            print(f"  {m:15s} leak {t['leak']:.3f} benign {t['benign']:.3f} bal {t['balanced']:.3f} calls {t['decide_calls']}")
        for k, x in v["comparisons"].items():
            print("  ", k, x["class_leak"]["0.05"], x["class_benign"]["0.05"], [round(y, 3) for y in x["d_leak"]],
                  [round(y, 3) for y in x["d_benign"]])


if __name__ == "__main__":
    main()
