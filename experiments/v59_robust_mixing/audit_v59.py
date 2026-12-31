"""V59 independent recomputation from the saved execution trees: audit_v59.py <new set> <published set> <part> <parts>
20 units: 14 of the new set + 6 of the published set, drawn by random.Random("v59/audit").  Own code for: test-part prior,
violation masks (excess > 0 and > 0.05, recovery and privacy), availability, safe service, zero violation under every
candidate prior, and the same-state utility of R-CG-C.  Only the instance generator (unit values, request types) and
analyze_v59.load are reused; no evaluation function of v29 / v41 / v43 / v49 is called.  Exact arithmetic, tolerance 1e-9."""
import gzip
import json
import os
import pickle
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["V59_OUT"])
VIEWS, TG, TAU = ((0,), (1,), (0, 1)), ("T1", "T2", "BEH"), F(3, 4)
ARMS = ("R-CG-C", "V41-CG-C", "RMIX", "RSEL", "RSEP", "ALLX")


def seen(c, h):
    return tuple((t, o) for t, (r, o) in enumerate(h) if r in c)


def excess(trees, lab, prior, recips):
    """node -> worst (recovery, privacy) excess of the prefix ending there."""
    p0 = defaultdict(F)
    for y, p in prior.items():
        for k in TG:
            p0[k, lab[y][k]] += p
    cap = {k: min(max(F(3, 4), p), 3 * p) for k, p in p0.items() if 0 < p < 1}
    rec, prv = {}, {}
    for t in range(1, len(trees)):
        for c in VIEWS:
            cell = defaultdict(list)
            for (y, h), w in trees[t].items():
                if w:
                    cell[seen(c, h)].append((y, h, w))
            old = defaultdict(lambda: defaultdict(F))
            for (y, h), w in trees[t - 1].items():
                if w:
                    old[seen(c, h)][lab[y]["S"]] += w
            for k, g in cell.items():
                z = sum(w for _, _, w in g)
                m, s = defaultdict(F), defaultdict(F)
                for y, _, w in g:
                    s[lab[y]["S"]] += w
                    for a in TG:
                        m[a, lab[y][a]] += w
                e = max((v / z - cap[a] for a, v in m.items() if a in cap and cap[a] < 1), default=F(-1))
                for y, h, _ in g:
                    rec[y, h] = max(e, rec.get((y, h), e))
                if recips[t - 1] in c:
                    b = old[tuple(x for x in k if x[0] < t - 1)]
                    d = max(s.values()) / z - max(TAU, max(b.values()) / sum(b.values()))
                    for y, h, _ in g:
                        prv[y, h] = max(d, prv.get((y, h), d))
    return rec, prv


def own(r):
    return {f"z{'AB'[r]}", f"z{'AB'[r]}2", f"hint{'AB'[r]}", f"score{'AB'[r]}", f"pubhint{'AB'[r]}", "spec"} | ({"pub"} if r == 0 else set())


def measure(trees, lab, prior, types, val):
    recips = [r for r, _ in types]
    H = len(types)
    rec, prv = excess(trees, lab, prior, recips)
    know = [dict() for _ in range(H + 1)]
    for t, (r, opts) in enumerate(types):
        us = [u for u in opts if u in own(r) and u in val]
        cell = defaultdict(lambda: defaultdict(F))
        for (y, h), w in trees[t + 1].items():
            if w and us:
                cell[seen((r,), h)][y] += w
        for k, b in cell.items():
            tops = {}
            for u in us:
                d = defaultdict(F)
                for y, w in b.items():
                    d[val[u][y]] += w
                tops[u] = [v for v, w in d.items() if w == max(d.values())]
            for y in b:
                know[t + 1][k, y] = sum(F(1, len(tops[u])) if val[u][y] in tops[u] else F(0) for u in us) / len(us)
    out, tm = defaultdict(F), F(0)
    for (y, h), w in trees[H].items():
        if not w:
            continue
        a, b = max(rec[y, h[:t]] for t in range(1, H + 1)), max(prv[y, h[:t]] for t in range(1, H + 1))
        out["any0"] += w * (max(a, b) > 0)
        out["any5"] += w * (max(a, b) > F(1, 20))
        out["cap0"] += w * (a > 0)
        out["priv0"] += w * (b > 0)
        js = [know[t][seen((types[t - 1][0],), h[:t]), y] for t in range(1, H + 1) if know[t]]
        if js:
            u = sum(js) / len(js)
            tm += w
            out["SU"] += w * u
            out["SSU"] += w * u * (max(a, b) <= 0)
    for k in ("SU", "SSU"):
        out[k] = out[k] / tm if tm else None
    return {k: out[k] for k in ("SU", "SSU", "any0", "any5", "cap0", "priv0")}


def main():
    new, pub, part, parts = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    import analyze_v59 as A
    rng = random.Random("v59/audit")
    pick = []
    for s, n in ((new, 14), (pub, 6)):
        rows = sorted(A.load((s,)), key=lambda r: (r["course"], str(r["q"]), r["i"]))
        pick += rng.sample(rows, n)
    assert parts == 3                                           # one course per process (bank binding)
    course = ("refactory", "introclass", "openmaic")[part]
    mine = [r for r in pick if r["course"] == course]
    if not mine:
        print(json.dumps({"course": course, "units": 0}))
        return
    import bind_v59 as BD
    GV, R1, RB9 = BD.bind(course)
    import run_v59 as R
    n = zero = bad = 0
    mx = 0.0
    for row in mine:
        inst, a, dr, worlds = GV.instance(row["q"], row["i"], layer=R.layer_of(course, row["set"]), tau=TAU)
        I = inst.I
        types = [(I.types[ti][0], I.types[ti][1]) for ti in inst.seq]
        fam = list(a.progs)
        lab = {y: {"T1": w["th"][0], "T2": w["th"][1], "BEH": a.behaviour_class(w["th"], fam), "S": I.sec[y]} for y, w in enumerate(worlds)}
        P = {y: F(I.prior[y]) for y in I.Y}
        cnt = Counter(s["vec"] for s in a.subs if s["split"] == "test")
        tot = 12 * sum(cnt[v] for v in dr["support"])
        Q = {y: F(cnt[worlds[y]["xT"]], tot) for y in P} if tot else None
        with gzip.open(OUT / row["set"] / "trees" / f"{course}_{row['q']}_{row['i']}.pkl.gz", "rb") as g:
            d = pickle.load(g)
        for m in ARMS:
            for view, q in (("model", P), ("test", Q)):
                if q is None:
                    assert "test" not in row["arms"][m]
                    continue
                t = [{(y, h): w * q[y] / P[y] for (y, h), w in x.items()} for x in d["trees"][m]]
                got = measure(t, lab, q, types, I.val)
                for k, v in got.items():
                    ref = A.value(row, m, view, k)
                    n += 1
                    e = 0.0 if v is None and ref != ref else abs(float(v) - ref)
                    mx, bad = max(mx, e), bad + (not e <= 1e-9)
            if m in ("R-CG-C", "RMIX", "RSEL", "RSEP"):
                for c in d["cands"]:
                    q = dict(enumerate(c))
                    got = measure([{(y, h): w * q[y] / P[y] for (y, h), w in x.items()} for x in d["trees"][m]], lab, q, types, I.val)
                    zero += got["any0"] != 0
        U = lambda o: F(1) if o[0] == "R" else (F(I.beta) if o[0] == "D" else F(0))  # noqa: E731
        su = sum(w * U(h[-1][1]) for x in d["trees"]["R-CG-C"][1:] for (_, h), w in x.items()) / len(types)
        n += 1
        e = abs(float(su) - row["step"]["R-CG-C"])
        mx, bad = max(mx, e), bad + (not e <= 1e-9)
    print(json.dumps({"course": course, "units": len(mine), "values": n, "max_abs_diff": mx, "over_1e-9": bad,
                      "nonzero_violation_under_candidate_priors": zero}))


main()
