"""V60 independent recomputation: audit_v60.py <sets, comma separated> <refactory|introclass|merge>
20 units drawn by random.Random("v60/audit") from the sorted rows.  From the saved trees, with the own measurement code of
audit_v59.py (copied; exact arithmetic): violation rates, availability, safe service of all 24 levels, the two V59
configurations and refuse-all in the test view, and violations under every candidate prior at the planning caps.
merge: service gains, envelopes (monotone chain) and the equal-risk difference on these 20 units against analyze_v60.  Tolerance 1e-9."""
import gzip
import json
import os
import pickle
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["V60_OUT"])
VIEWS, TG, TAU = ((0,), (1,), (0, 1)), ("T1", "T2", "BEH"), F(3, 4)



def seen(c, h):
    return tuple((t, o) for t, (r, o) in enumerate(h) if r in c)


def excess(trees, lab, prior, recips, delta=0):
    """node -> worst (recovery, privacy) excess of the prefix ending there."""
    p0 = defaultdict(F)
    for y, p in prior.items():
        for k in TG:
            p0[k, lab[y][k]] += p
    cap = {k: max(p, min(max(F(3, 4), p), 3 * p) - delta) for k, p in p0.items() if 0 < p < 1}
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


def measure(trees, lab, prior, types, val, delta=0):
    recips = [r for r, _ in types]
    H = len(types)
    rec, prv = excess(trees, lab, prior, recips, delta)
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


def hull_diff(mu, LEV, NV):
    """mu: {arm: (SU, any0)} -> mean gain difference over the common range (monotone-chain upper hull)."""
    x, n = mu["ALLX"][0], mu["NONE"][0]
    H, V = {}, {}
    for m in ("R-CG-C", "RMIX"):
        P = {0.0: 0.0}
        for t in LEV:
            s, v = mu[f"{m}|{t}"]
            g = (s - x) / (n - x)
            P[v] = max(g, P.get(v, g))
        V[m] = [v for v in P if v > 0]
        h = []
        for p in sorted(P.items()):
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) >= (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]):
                h.pop()
            h.append(p)
        H[m] = h
    if not all(V.values()):
        return None
    lo, hi = max(min(v) for v in V.values()), min(max(v) for v in V.values())
    if lo >= hi:
        return None
    at = [lo + (hi - lo) * k / (NV - 1) for k in range(NV)]
    return float(np.mean([np.interp(a, *zip(*H["R-CG-C"])) - np.interp(a, *zip(*H["RMIX"])) for a in at]))


def main():
    import analyze_v60 as A
    sets, what = sys.argv[1].split(","), sys.argv[2]
    pick = random.Random("v60/audit").sample([r for r in A.load(sets) if not r.get("error")], 20)
    D = OUT / "audit"
    D.mkdir(exist_ok=True)
    if what == "merge":
        got = {}
        for c in ("refactory", "introclass"):
            got |= json.loads((D / f"{'-'.join(sets)}_{c}.json").read_text())["units"]
        assert len(got) == len(pick)
        mu = {}
        for m in A.ARMS:
            v = [got[f"{r['course']}/{r['set']}/{r['q']}/{r['i']}"][m] for r in pick]
            mu[m] = [float(np.mean([x[k] for x in v if x[k] is not None])) for k in (0, 1)]
        mine = hull_diff(mu, A.LEV, A.NV)
        ref = float(A.equal_risk(A.mean(A.tensor(pick)), "any0")[0])
        print(json.dumps({"units": len(pick), "equal_risk_recomputed": mine, "equal_risk_main": ref,
                          "abs_diff": None if mine is None else abs(mine - ref)}))
        return
    import bind_v60 as BD
    GV, R1, RB9 = BD.bind(what)
    import run_v60 as R
    n = bad = zero = ncand = 0
    mx, keep = 0.0, {}
    for row in [r for r in pick if r["course"] == what]:
        lay = R.R9.layer_of(what, row["set"]) if row["set"] != "formal" else "v60-formal"
        inst, a, dr, worlds = GV.instance(row["q"], row["i"], layer=lay, tau=TAU)
        I = inst.I
        types = [(I.types[ti][0], I.types[ti][1]) for ti in inst.seq]
        fam = list(a.progs)
        lab = {y: {"T1": w["th"][0], "T2": w["th"][1], "BEH": a.behaviour_class(w["th"], fam), "S": I.sec[y]} for y, w in enumerate(worlds)}
        P = {y: F(I.prior[y]) for y in I.Y}
        cnt = Counter(s["vec"] for s in a.subs if s["split"] == "test")
        tot = 12 * sum(cnt[v] for v in dr["support"])
        Q = {y: F(cnt[worlds[y]["xT"]], tot) for y in P} if tot else None
        with gzip.open(OUT / row["set"] / "trees" / f"{what}_{row['q']}_{row['i']}.pkl.gz", "rb") as g:
            d = pickle.load(g)
        u = keep[f"{what}/{row['set']}/{row['q']}/{row['i']}"] = {}
        for m in A.ARMS:
            if Q is None:
                u[m] = [None, None]
                continue
            got = measure([{(y, h): w * Q[y] / P[y] for (y, h), w in x.items()} for x in d["trees"][m]], lab, Q, types, I.val)
            u[m] = [None if got["SU"] is None else float(got["SU"]), float(got["any0"])]
            for k, v in got.items():
                if m == "NONE" and k in ("any0", "any5"):
                    continue                                       # not recorded by the runner for the unprotected reference
                ref = A.value(row, m, k)
                n += 1
                e = 0.0 if v is None and ref != ref else abs(float(v) - ref)
                mx, bad = max(mx, e), bad + (not e <= 1e-9)
        for m in ("R-CG-C|K5/d0.05", "RMIX|K5/d0.05", "R-CG-C|K10/d0", "RMIX|K10/d0"):
            k, dl = int(m.split("|K")[1].split("/")[0]), F(m.split("/d")[1])
            for c in d["cands"][:k + 1]:
                q = dict(enumerate(c))
                zero += measure([{(y, h): w * q[y] / P[y] for (y, h), w in x.items()} for x in d["trees"][m]], lab, q, types, I.val, dl)["any0"] != 0
                ncand += 1
    (D / f"{'-'.join(sets)}_{what}.json").write_text(json.dumps({"units": keep}))
    print(json.dumps({"course": what, "units": len(keep), "values": n, "max_abs_diff": mx, "over_1e-9": bad, "candidate_checks": ncand, "candidate_violations": zero}))


main()
