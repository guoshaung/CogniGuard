"""V59 instance lists: plan_v59.py <course> <n_dev> <n_formal> -> prints statistics, writes plan_<course>.json to V59_OUT.
Draw i of (course, stage, question): random.Random(f"v59/{course}/{stage}/{q}/{i}") with the unchanged draw rule and split.
Selected: margin layer (V0 <= 13/20) and key (test pool, set of support classes) never used before.  Used keys:
  refactory  : V49 (all planned seeds), V49B, V53 dev/formal, V54 formal, V57 dev/formal (V57's own list + its plan)
  introclass : V56 dev and formal, all layers
and V59's own draws (dev first, then formal).  No method is run; only indices and V0 are written.
As in V49B an instance is kept if its support classes have no submission in the test part (reported, not replaced)."""
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

import bind_v59 as BD

course, n_dev, n_formal = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
MAX = int(os.environ.get("V59_MAX_DRAWS", 200_000))


def main():
    if course == "refactory":                                   # keys come from the V57 branch code (same bank and split)
        GV, R1, RB9 = BD.bind("openmaic")
        BD.COURSE = None
        import gen_v57 as G7
        p57 = json.loads(G7.PLAN.read_text())["questions"]

        def used(q, a):
            u = set().union(*G7.used_keys(q).values())
            for st in ("dev", "formal"):
                for i, _ in p57[str(q)][st]:
                    u.add(BD.key_of(GV.draw(G7.SHIM.Random(f"v49/v57-{st}/{q}/{i}"), a)[0]))
            return u
    else:
        GV, R1, RB9 = BD.bind(course)

        def used(q, a):
            return {BD.key_of(GV.draw(RB9.random.Random(f"v49/{st}/{q}/{i}"), a)[0])
                    for st in ("dev", "formal") for i, _, _ in RB9.strata(q, st)[0]}
    out, tests = {}, {}
    for q in GV.QUESTIONS:
        a = GV.RealAsset(q)
        tc = a.freq("test")[0]
        old = used(q, a)
        keys, sel, st = set(old), {"dev": [], "formal": []}, Counter()
        tests[q] = {"dev": [], "formal": []}
        for stage, n in (("dev", n_dev), ("formal", n_formal)):
            i = 0
            while len(sel[stage]) < n and i < MAX:
                dr = GV.draw(random.Random(f"v59/{course}/{stage}/{q}/{i}"), a)[0]
                v0 = RB9.v0_of_draw(a, dr)
                if RB9.layer_of(v0) != "margin":
                    st[stage + "_not_margin"] += 1
                elif BD.key_of(dr) in keys:
                    st[stage + "_used_key"] += 1
                else:
                    keys.add(BD.key_of(dr))
                    sel[stage].append([i, str(v0)])
                    tests[q][stage].append(sum(tc.get(v, 0) for v in dr["support"]))
                i += 1
            st[stage + "_draws"] = i
        out[str(q)] = sel
        print(course, q, "used keys", len(old), "dev", len(sel["dev"]), "formal", len(sel["formal"]), dict(st),
              "no test submission", {k: sum(x == 0 for x in v) for k, v in tests[q].items()}, "pools", len({k[0] for k in keys}), flush=True)
    (Path(os.environ["V59_OUT"]) / f"plan_{course}_{n_dev}_{n_formal}.json").write_text(json.dumps(out))


main()
