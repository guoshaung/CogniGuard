"""Verify trace-diagnostic outputs against the formal E-V1 output.  Read-only on the formal results.

Usage: python verify_trace.py <formal ev1_main.json.gz> <seed> [<seed> ...]
Checks per seed:
  V1 agg rows, Oracle dict and per-episode Oracle counts equal the formal run (timing excluded);
  V2 re-aggregating the per-node records reproduces the agg rows (counts exactly; weights to 1e-9 relative);
  V3 every record of comp=prob has a node, step and branch; comb records have a node.
"""

import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

R = Path(__file__).parent / "results"
formal = {x["seed"]: x for x in json.load(gzip.open(sys.argv[1], "rt"))}
ok_all = True
for s in map(int, sys.argv[2:]):
    diag = json.load(gzip.open(R / f"agg_{s}.json.gz", "rt"))
    f = formal[s]
    v1 = True
    for tau, arms in f["res"].items():
        for arm, d in arms.items():
            dd = diag["res"][tau][arm]
            v1 &= d["agg"] == dd["agg"] and d["oracle"] == dd["oracle"] and \
                d["per_episode_oracle"] == dd["per_episode_oracle"]
    v1 &= set(f["res"]) == set(diag["res"])
    re = defaultdict(lambda: [0, 0.0])
    v3 = True
    n = 0
    for line in gzip.open(R / f"trace_{s}.jsonl.gz", "rt"):
        r = json.loads(line)
        n += 1
        k = (str(r["tau"]), r["arm"], r["cond"], r["aud"], r["comp"], r["view"], r["truth"], r["verdict"])
        re[k][0] += 1
        re[k][1] += r["w"]
        v3 &= r["node"] != "None" and (r["comp"] != "prob" or (r["t"] is not None and r["branch"] != "None"))
    v2 = True
    nagg = 0
    for tau, arms in diag["res"].items():
        for arm, d in arms.items():
            for cond, aud, comp, view, truth, vd, cnt, w in d["agg"]:
                nagg += cnt
                got = re.get((tau, arm, cond, aud, comp, view, truth, vd), [0, 0.0])
                v2 &= got[0] == cnt and abs(got[1] - w) <= 1e-9 * max(1.0, abs(w))
    v2 &= nagg == n
    ok_all &= v1 and v2 and v3
    print(json.dumps({"seed": s, "records": n, "V1_equal_formal": v1, "V2_reaggregate": v2, "V3_fields": v3}))
print("ALL OK" if ok_all else "MISMATCH")
