"""V60 supply count and instance list: plan_v60.py <course> <question> [target]  (one question per process)
Draw i of the formal list: random.Random(f"v60/<course>/formal/<q>/<i>"), unchanged draw rule and split.
Kept: margin layer (V0 <= 13/20) and key (test pool, set of support classes) in no earlier list.  Used keys:
  refactory  : V49, V49B, V53 dev/formal, V54 formal, V57 dev/formal, V59 dev/formal
  introclass : V56 dev/formal (all layers), V59 dev/formal and the withdrawn first V59 development draws
Stops at V60_DRAWS draws.  The first `target` new keys form the list; all further new keys are only counted.
Also enumerated exactly: the number of margin keys that exist at all (every pool x every support set of 2-4 classes).
No method is run.  Output: index and V0 only."""
import itertools
import json
import os
import random
import sys
from fractions import Fraction as F
from math import comb
from pathlib import Path

import bind_v60 as BD

course, qs, target = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 50
MAX = int(os.environ.get("V60_DRAWS", 200_000))
EXP = BD.HERE.parent
P59 = json.loads((EXP / "v59_robust_mixing/plan_v59.json").read_text())[course]


def main():
    if course == "refactory":
        GV, R1, RB9 = BD.B9.bind("openmaic")
        import gen_v57 as G7
        q = type(GV.QUESTIONS[0])(qs)
        a = GV.RealAsset(q)
        used = set().union(*G7.used_keys(q).values())
        for st in ("dev", "formal"):
            for i, _ in json.loads(G7.PLAN.read_text())["questions"][qs][st]:
                used.add(BD.key_of(GV.draw(G7.SHIM.Random(f"v49/v57-{st}/{q}/{i}"), a)[0]))
    else:
        GV, R1, RB9 = BD.bind(course)
        q = type(GV.QUESTIONS[0])(qs)
        a = GV.RealAsset(q)
        used = {BD.key_of(GV.draw(RB9.random.Random(f"v49/{st}/{q}/{i}"), a)[0]) for st in ("dev", "formal") for i, _, _ in RB9.strata(q, st)[0]}
        old = json.loads((Path(os.environ["V59_OUT"]) / "superseded_introclass/plan_v59.json").read_text())["introclass"][qs]
        used |= {BD.key_of(GV.draw(random.Random(f"v59/{course}/dev/{q}/{i}"), a)[0]) for i, _ in old["dev"]}
    for st in ("dev", "formal"):
        used |= {BD.key_of(GV.draw(random.Random(f"v59/{course}/{st}/{q}/{i}"), a)[0]) for i, _ in P59[qs][st]}
    memo, keys, sel, n, last = {}, set(), [], 0, 0
    tc = a.freq("test")[0]
    for i in range(MAX):
        dr = GV.draw(random.Random(f"v60/{course}/formal/{q}/{i}"), a)[0]
        k = BD.key_of(dr)
        if k not in memo:
            memo[k] = RB9.v0_of_draw(a, dr)
        if RB9.layer_of(memo[k]) == "margin" and k not in used and k not in keys:
            keys.add(k)
            last = i
            if len(sel) < target:
                sel.append([i, str(memo[k]), sum(tc.get(v, 0) for v in dr["support"])])
    # exact enumeration of margin keys (pools that the draw rule can return)
    c = a.freq("train")[0]
    cls = sorted(c)
    npos = None
    if sum(comb(len(cls), m) for m in (2, 3, 4)) * comb(len(a.tests), 4) <= 30_000_000 and len(a.tests) <= 8:
        npos = 0
        wrong = {s["vec"] for s in a.subs if s["split"] == "train" and s["label"] == "wrong"}
        for pool in itertools.combinations(a.tests, 4):
            if len([v for v in wrong if any(a.table[(v, t)] != "P" for t in pool)]) < 2:
                continue
            s = {v: sum(a.table[(v, t)] == "P" for t in pool) for v in cls}
            for m in (2, 3, 4):
                for sup in itertools.combinations(cls, m):
                    tot = sum(c[v] for v in sup)
                    p = F(sum(c[v] * s[v] for v in sup), 4 * tot)
                    npos += max(p, 1 - p) <= F(13, 20) and (tuple(pool), tuple(sorted(sup))) not in used
    out = {"course": course, "q": qs, "draws": MAX, "used_keys": len(used), "new_keys_seen": len(keys), "last_new_at": last,
           "margin_keys_unused_exact": npos, "listed": len(sel), "no_test_submission": sum(x[2] == 0 for x in sel), "formal": [x[:2] for x in sel]}
    (Path(os.environ["V60_OUT"]) / f"plan_{course}_{qs}.json").write_text(json.dumps(out))
    print({k: v for k, v in out.items() if k != "formal"}, flush=True)


main()
