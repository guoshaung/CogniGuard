"""Tests of the analysis on development data that show no difference between methods."""
import gzip
import pickle
from collections import defaultdict

import analyze_v57 as Z
import common_v57 as C

D = Z.Data("dev", "v57p1")
e1 = e2 = e3 = e4 = 0.0
for I in D.Is:
    old = pickle.load(gzip.open(C.RUN / "stage0" / f"dev_{I.id}.pkl.gz", "rb"))
    assert old["trees"] == I.trees and old["metrics"] == {k: I.d["metrics"][k] for k in old["metrics"]}
    assert all(x[k] == y[k] for x, y in zip(old["rows"], I.d["rows"]) for k in ("t", "r", "own", "mass", "u", "b4", "cg_dist", "b4_dist"))
    # perfect reading: the mechanisms must give back the certified optimal utilities of both sides
    a, b = Z.h1(D, I, "model", ok=lambda *_: True)
    n = len(I.req)
    e1 = max(e1, abs(a - float(sum(x["mass"] * x["u"]["joint"] for x in I.d["rows"]) / n)), abs(b - float(sum(x["mass"] * x["b4"] for x in I.d["rows"]) / n)))
    # a MAP guesser must reach the ideal observer's asset guessing (bgT_post), in both views
    for v, met in (("model", "metrics"), ("test", "metrics_test")):
        for m in C.ONLINE:
            post = defaultdict(lambda: defaultdict(float))
            for y, h, w in Z.leaves(I, m, v):
                for t in C.ASSET + ("S",):
                    post[h, t][I.lab[y][t]] += float(w)
            g = lambda h: {t: max(post[h, t], key=post[h, t].get) for t in C.ASSET + ("S",)}  # noqa: E731,B023
            e2 = max(e2, abs(Z.hits(D, I, m, v, C.ASSET, g) - I.d[met][m]["bgT_post"]))
            e4 = max(e4, abs(Z.hits(D, I, m, v, ("S",), g) - I.d[met][m]["bgS_post"]))
    # CG-C's delivered utility at its states equals the one along its own tree
    for v in ("model", "test"):
        e3 = max(e3, abs(Z.h1(D, I, v)[0] - Z.arm(D, I, "CG-C", v)["delivered_utility"]))
print("max abs error: utilities", e1, "asset MAP", e2, "attribute MAP", e4, "state vs tree", e3)
assert max(e1, e2, e3, e4) < 1e-9
r = Z.strat_boot({1: [0.1, 0.2, 0.3], 2: [0.2, 0.1, 0.4]})
assert r["lo"] > 0 and r["p"] < 0.001 and Z.holm([0.03, 0.01]) == [0.03, 0.02] and Z.holm([0.5, 0.9]) == [1.0, 1.0]
assert Z.strat_boot({1: [-1, 1] * 10, 2: [1, -1] * 10})["p"] > 0.5
print("analysis tests ok")
