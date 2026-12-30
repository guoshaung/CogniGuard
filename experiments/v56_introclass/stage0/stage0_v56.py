"""V56 stage 0: recount of the IntroClass gate table (aggregates only; no student program and no method is run).
Definitions are V49's own: discriminating (strict) = among TRAIN unique submissions pass and fail each >= 5 %;
frequent class = TRAIN frequency >= 5 % (V56 adds: and >= 2 submissions); margin instance = distinct (pool, support set),
pool = 4 discriminating tests with >= 2 distinct failing TRAIN classes, support = 2-4 TRAIN classes, V0 <= 0.65.
Gate: >= 4 discriminating tests, >= 3 frequent classes, >= 30 margin instances (V49 / V49B), >= 20 test submissions (new).
The task sheet's own counting (frequent classes only, >= 5 test-part submissions in the support) is reported alongside.
"""
import itertools
import json
import os
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import gen_v56 as G6  # noqa: E402
from bank_v56 import PROBLEMS  # noqa: E402

LAY = ("margin", "middle", "none")


def count(a, cnt, classes, pools, wrong, tcnt=None, tmin=0):
    """exact integer arithmetic: p = sum n_c k_c / (4 sum n_c); margin max(p,1-p) <= 13/20; none >= 3/4."""
    n = np.array([cnt[c] for c in classes], dtype=np.int64)
    t = np.array([(tcnt or {}).get(c, 0) for c in classes], dtype=np.int64)
    idx = [np.array(list(itertools.combinations(range(len(classes)), m)), dtype=np.int64).reshape(-1, m)
           for m in (2, 3, 4)]
    idx = [ix[t[ix].sum(1) >= tmin] for ix in idx]
    out, npool = Counter({k: 0 for k in LAY}), 0
    for pool in pools:
        if len({v for v in wrong if any(a.table[(v, x)] != "P" for x in pool)}) < 2:
            continue
        npool += 1
        k = np.array([sum(a.table[(c, x)] == "P" for x in pool) for c in classes], dtype=np.int64)
        for ix in idx:
            if not len(ix):
                continue
            num, den = (n[ix] * k[ix]).sum(1), 4 * n[ix].sum(1)
            hi = np.maximum(num, den - num)
            mar, non = 20 * hi <= 13 * den, 4 * hi >= 3 * den
            out["margin"] += int(mar.sum())
            out["none"] += int(non.sum())
            out["middle"] += int((~mar & ~non).sum())
    return {**out, "valid_pools": npool}


def one(q):
    GV = G6.bind(PROBLEMS)
    b = GV.bank()[q]
    a = G6.Asset(q)
    (cnt, ntr), (tcnt, nte) = a.freq("train"), a.freq("test")
    ids = [t["id"] for t in b["tests"]]
    vecs = [s["vec"] for s in b["subs"]]
    loose = [t for i, t in enumerate(ids) if len({v[i] for v in vecs}) > 1]
    freq = [c for c in cnt if 20 * cnt[c] >= ntr]
    freq2 = [c for c in freq if cnt[c] >= 2]
    col = lambda t, cl: "".join(c[ids.index(t)] for c in cl)  # noqa: E731
    wrong = {s["vec"] for s in b["subs"] if s["split"] == "train" and s["label"] == "wrong"}
    r = {"counts": {**b["counts"], "bad": len(b["counts"]["bad"])}, "unique": len(b["subs"]),
         "students": len({s["student"] for s in b["subs"]}), "train": ntr, "test": nte,
         "students_train": len({s["student"] for s in b["subs"] if s["split"] == "train"}),
         "students_test": len({s["student"] for s in b["subs"] if s["split"] == "test"}),
         "all_pass_submissions": sum(s["label"] == "correct" for s in b["subs"]),
         "tests": len(ids), "discriminating_strict_train": len(a.tests), "discriminating_loose_all": len(loose),
         "classes_train": len(cnt), "frequent_ge5pct": len(freq), "frequent_ge5pct_ge2": len(freq2),
         "frequent_freqs": sorted((round(cnt[c] / ntr, 3) for c in freq2), reverse=True),
         "distinct_columns_frequent": len({col(t, sorted(freq2)) for t in a.tests}),
         "distinct_columns_train_classes": len({col(t, sorted(cnt)) for t in a.tests}),
         "test_unseen_class_share": sum(k for v, k in tcnt.items() if v not in cnt) / nte if nte else None,
         "degrade_categories": dict(Counter(a.cat[t] for t in a.tests))}
    cl, wr = sorted(cnt), wrong
    r["V49B_rule"] = count(a, cnt, cl, itertools.combinations(a.tests, 4), wr)
    r["task_sheet_rule"] = count(a, cnt, sorted(freq2), itertools.combinations(loose, 4), wr, tcnt, 5)
    r["task_sheet_rule_strict_tests"] = count(a, cnt, sorted(freq2), itertools.combinations(a.tests, 4), wr, tcnt, 5)
    r["gate"] = {"tests>=4": len(a.tests) >= 4, "classes>=3": len(freq2) >= 3,
                 "margin>=30": r["V49B_rule"]["margin"] >= 30, "test>=20": nte >= 20}
    r["gate_pass"] = all(r["gate"].values())
    if len(a.tests) >= 4 and len(wr) >= 2 and len(cnt) >= 4:
        nat, v0s = Counter(), []
        import run_v49b as R
        for i in range(10_000):
            dr, _ = GV.draw(random.Random(f"v56/stage0v0/{q}/{i}"), a)
            v = R.v0_of_draw(a, dr)
            v0s.append(float(v))
            nat[R.layer_of(v)] += 1
        r["natural_share"] = {k: nat[k] / 10_000 for k in LAY}
        r["v0_quantiles_10_50_90"] = [float(np.quantile(v0s, x)) for x in (.1, .5, .9)]
    return q, r


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        res = dict(ex.map(one, PROBLEMS))
    gate = [q for q in PROBLEMS if res[q]["gate_pass"]]
    json.dump({"commit": "897fd9ca72a4cd2fa0884b6d2d9d09a95603cb65", "problems": res, "gate_problems": gate,
               "gate_continue": len(gate) >= 3}, open(HERE / "STAGE0_SUMMARY_V56.json", "w"), indent=1)
    for q in PROBLEMS:
        print(q, json.dumps(res[q]))
    print("gate", gate)
