"""Independent check of stage 0: own constraint rows and own float LP (HiGHS) at every CG-C state, without the menu,
row construction or certification code of the project.  Uses only the instance data (worlds, prior, outputs) and the
stored CG-C trees.  Compares the four optima (tolerance 1e-7) and the state classes; checks that the B4mix-same output
distribution satisfies all bounds is part of the method's own certification and is not repeated here.
Also recounts answer keys and terminal histories by plain enumeration.
Bounds: asset value v in any view containing the requester: P(v | view, o) <= min(max(3/4, p0), 3 p0) (p0 < 1);
attribute: max_s P(s | view, o) <= max(tau, max_s P(s | view)); views {r} and {A, B}."""
import csv
import glob
import gzip
import json
import os
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_v57 as G7  # noqa: E402


def solve(nodes, r, opts, I, labels, prior, tau, know, priv):
    """nodes {(y, h): w} of one state.  Decision x[y, o] per option; returns the best expected utility."""
    ys = sorted({y for (y, _) in nodes})
    W = {y: sum(w for (yy, _), w in nodes.items() if yy == y) for y in ys}
    z = sum(W.values())
    views = [defaultdict(dict), defaultdict(dict)]                # requester alone; both students
    for (y, h), w in nodes.items():
        a = tuple(o if rr == r else None for rr, o in h)
        views[0][a][y] = views[0][a].get(y, 0) + w
        views[1][h][y] = views[1][h].get(y, 0) + w
    groups = [g for v in views for g in v.values()]
    best = 0.0
    for u in opts:
        cols = [(y, o, c) for y in ys for o, c in ((("R", I.val[u][y]), 1.0), (("D", I.cls[u][y]), 0.5), (("X",), 0.0))]
        ix = {(y, o): j for j, (y, o, _) in enumerate(cols)}
        outs = {o for _, o, _ in cols}
        A, b = [], []
        for g in groups:
            zg = sum(g.values())
            lim = []
            if know:
                for lab, vals in labels.items():
                    for v in set(vals.values()):
                        p0 = sum(prior[y] for y in prior if vals[y] == v)
                        if p0 < 1 - 1e-12:
                            lim.append((lambda y, vv=v, vs=vals: vs[y] == vv, min(max(.75, p0), 3 * p0)))
            if priv:
                ms = defaultdict(float)
                for y, w in g.items():
                    ms[I.sec[y]] += w / zg
                lim += [((lambda y, s=s: I.sec[y] == s), max(tau, max(ms.values()))) for s in (0, 1)]
            for f, cap in lim:
                if cap >= 1:
                    continue
                for o in outs:
                    row = np.zeros(len(cols))
                    for y, w in g.items():
                        if (y, o) in ix:
                            row[ix[y, o]] += w / zg * (f(y) - cap)
                    if (row > 0).any():
                        A.append(row)
                        b.append(0.0)
        E = np.zeros((len(ys), len(cols)))
        for k, y in enumerate(ys):
            for j, (yy, _, _) in enumerate(cols):
                E[k, j] = yy == y
        res = linprog([-W[y] / z * c for y, _, c in cols], A_ub=np.array(A) if A else None, b_ub=b or None, A_eq=E,
                      b_eq=np.ones(len(ys)), bounds=(0, None), method="highs")
        assert res.status == 0
        best = max(best, -res.fun)
    return best


def main():
    csvr = {(int(r["question"]), int(r["instance"])): r for r in csv.DictReader(open(HERE / "results" / "cobinding.csv"))}
    n = bad = 0
    mx = 0.0
    cls_bad = key_bad = 0
    for f in sorted(glob.glob(os.environ["V57_RUN_DIR"] + "/stage0/dev_q*.pkl.gz")):
        d = pickle.load(gzip.open(f, "rb"))
        q, i = d["q"], d["i"]
        inst, a, dr, worlds = G7.instance(q, i, "dev")
        I = inst.I
        prior = {y: float(p) for y, p in I.prior.items()}
        fam = list(a.progs)
        labels = {"T1": {y: w["th"][0] for y, w in enumerate(worlds)}, "T2": {y: w["th"][1] for y, w in enumerate(worlds)},
                  "BEH": {y: tuple(a.table[(p, t)] for p in fam for t in w["th"]) for y, w in enumerate(worlds)}}
        stored = {(x["t"], x["own"]): x for x in d["rows"]}
        seen = 0
        cnt = defaultdict(int)
        for t, (r, _) in enumerate(d["seq"]):
            st = defaultdict(dict)
            for (y, h), w in d["trees"]["CG-C"][t].items():
                if w:
                    st[tuple((s, o) for s, (rr, o) in enumerate(h) if rr == r)][(y, h)] = float(w)
            for own, nodes in st.items():
                x = stored[t, own]
                seen += 1
                got = {k: solve(nodes, r, d["options"][t], I, labels, prior, .75, kn, pr)
                       for k, kn, pr in (("joint", 1, 1), ("no_know", 0, 1), ("no_priv", 1, 0), ("none", 0, 0))}
                for k, v in got.items():
                    n += 1
                    e = abs(v - float(x["u"][k]))
                    mx = max(mx, e)
                    if e > 1e-7:
                        bad += 1
                        print("diff", q, i, t, k, v, float(x["u"][k]))
                kk, pp = got["no_know"] - got["joint"] > 1e-6, got["no_priv"] - got["joint"] > 1e-6
                cnt["co" if kk and pp else "know_only" if kk else "priv_only" if pp else
                    "masked" if got["none"] - got["joint"] > 1e-6 else "free"] += 1
        assert seen == len(d["rows"])
        c = csvr[q, i]
        cls_bad += any(cnt[k] != int(c["n_" + k]) for k in ("co", "know_only", "priv_only", "masked", "free"))
        ks, term = set(), set()
        for m in ("NONE", "J2|IMM", "B4mix-same", "CG-C", "R-CG-C"):
            for (_, h), w in d["trees"][m][-1].items():
                if w:
                    term.add(h)
                    for t in range(len(h)):
                        ks.add(tuple(h[s] for s in range(t + 1) if h[s][0] == h[t][0]) + (t,))
        key_bad += len(ks) != int(c["keys_a"]) or len(term) != int(c["terminal_histories"])
    out = {"instances": len(csvr), "optima_checked": n, "mismatch": bad, "max_abs_diff": mx, "instances_with_class_mismatch": cls_bad,
           "instances_with_count_mismatch": int(key_bad)}
    json.dump(out, open(HERE / "results" / "audit_stage0_v57.json", "w"), indent=1)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
