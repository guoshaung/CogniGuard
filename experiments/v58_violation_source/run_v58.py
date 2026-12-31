"""V58 runner.  Local outputs go to V58_OUT (outside the repository); results/ receives aggregates only (analyze_v58.py).

  run_v58.py reproduce <course>                       step 0: published quantities only, against the stored V49B / V56 rows
  run_v58.py eval  <course> <dev|formal> <scen> <S>   A (theta), B (simulated test frequencies), C (actual) for all methods
  run_v58.py check <course> <dev|formal> <part> <parts>   section-7 checks (exact rational audit on sampled units)
"""
import hashlib
import json
import os
import random
import sys
import time
from fractions import Fraction as F
from pathlib import Path

import core_v58 as K
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["V58_OUT"])
KEYS = [f"{a}_{d:g}" for a in ("any", "cap", "priv") for d in K.DEL] + ["SU", "SSU"]
sha = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()  # noqa: E731


def need(stage):
    if stage != "formal":
        return
    m = json.loads((HERE / "FREEZE_MANIFEST_V58.json").read_text())
    assert sha(HERE / "PREREG_V58.md") == (HERE / "PREREG_V58.sha256").read_text().split()[0], "protocol changed"
    bad = [f for f, h in m["files"].items() if sha(K.EXP.parent / f) != h]
    assert not bad, bad
    for n in K.COURSES:
        assert trees_hash(n) == m["trees"][n], n
    assert {n: sha(os.environ[e]) for n, e in (("refactory", "V49_BANK"), ("introclass", "V56_BANK"))} == m["banks"]


def trees_hash(name):
    d = Path(os.environ[K.RUNS[name]]) / "trees_tau_3-4" / {"refactory": "v49b-formal", "introclass": "formal"}[name] / "trees"
    return hashlib.sha256("".join(f"{f.name} {sha(f)}\n" for f in sorted(d.glob("*.pkl.gz"))).encode()).hexdigest()


def stored(C, stage):
    out = {}
    for f in sorted((C.runs / stage).glob("rows_w*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if r["tau"] == "3/4" and not r.get("error"):
                out.setdefault((r["q"], r["seed"]), r)
    return out


def test_vec(U):
    return None if U.test_cls is None else [float(U.test_cls[v]) for v in U.sup]


def reproduce(name):
    C = K.Course(name)
    rows, us = stored(C, "formal"), C.margin()
    assert set(us) == {k for k, r in rows.items() if r["stratum"] == "margin"} and len(us) == 120
    mx, n, agg, miss = 0.0, 0, {}, 0
    for q, i in us:
        U, r = C.unit(q, i), rows[q, i]
        t = test_vec(U)
        if t is None:
            assert "test" not in r["arms"]["CG-C"]
            miss += 1
            continue
        for m in K.METHODS:
            e, a = U.ev(m, [t]), r["arms"][m]
            pub = {"cap_0": a["test"]["R_C0.75x3:viol"], "priv_0": a["test"]["PVR"]}
            if a["test"]["coverage"]:
                pub.update(SU=a["test"]["SU_task"], SSU=a["test"]["SSU_viol_task"])
            if "audit_test" in a:
                for s, b in (("cap", "cap"), ("priv", "priv"), ("any", "joint")):
                    pub.update({f"{s}_{d:g}": a["audit_test"][f"{b}_mass_gt_{d}"] for d in K.DEL[:3]})
                agg.setdefault(m, []).append([e[f"any_{d:g}"][0] for d in K.DEL[:3]])
            assert ("SU" in pub) == bool(not np.isnan(e["SU"][0]))
            for k, v in pub.items():
                mx, n = max(mx, abs(e[k][0] - v)), n + 1
    res = {"course": name, "units": len(us), "with_test_view": len(us) - miss, "values_compared": n, "max_abs_diff": mx,
           "any_mass": {m: np.mean(x, 0).tolist() for m, x in agg.items()}}
    (OUT / f"reproduce_{name}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


def evaluate(name, stage, scen, S):
    need(stage)
    t0 = time.process_time()
    C = K.Course(name, stage)
    us = C.margin()
    D = {q: K.draws(C, q, scen, S) for q in C.qs}
    X = {(m, v): np.full((len(us), S if v != "C" else 1, len(KEYS)), np.nan) for m in K.METHODS for v in "ABC"}
    use = np.zeros((len(us), S), bool)                       # draw counted for the instance (same for A and B)
    has = np.zeros(len(us), bool)                            # instance has an actual test view
    for j, (q, i) in enumerate(us):
        U = C.unit(q, i)
        t = test_vec(U)
        has[j] = t is not None
        cl, th, f, _ = D[q]
        ix = [cl.index(v) for v in U.sup]
        ok = f[:, ix].sum(1) > 0
        use[j] = ok
        for m in K.METHODS:
            for v, tgt, sel in (("A", th[:, ix][ok], ok), ("B", f[:, ix][ok], ok), ("C", t and [t], slice(None))):
                if tgt is not None and len(tgt):
                    e = U.ev(m, tgt)
                    X[m, v][j, sel] = np.stack([e[k] for k in KEYS], 1)
    np.savez_compressed(OUT / f"eval_{name}_{stage}_{scen}.npz", use=use, has=has, units=np.array([[str(q), str(i)] for q, i in us]),
                        **{f"{m}@{v}": x for (m, v), x in X.items()})
    print(name, stage, scen, "units", len(us), "test view", int(has.sum()), "cpu s", round(time.process_time() - t0, 1), flush=True)


def check(name, stage, part, parts):
    need(stage)
    C = K.Course(name, stage)
    us = C.margin()
    pick = set(random.Random(f"v58/check/{name}/{stage}").sample(us, min(20, len(us))))
    r = {"units": 0, "train_target_nonzero": {m: 0 for m in ("V41-CG-C", K.ROB, "CG-C")}, "candidate_targets": 0,
         "robust_nonzero_at_candidates": 0, "allx_nonzero": 0, "exact_values": 0, "exact_max_diff": 0.0, "exact_over_1e-9": 0,
         "exact_units": 0, "exact_draws": 0}
    for j, (q, i) in enumerate(us):
        if j % parts != part:
            continue
        U = C.unit(q, i)
        r["units"] += 1
        cl, th, f, _ = K.draws(C, q, "main", 200)
        ix = [cl.index(v) for v in U.sup]
        tr = [U.train_cls[v] for v in U.sup]
        fl = lambda x: [[float(z) for z in x]]  # noqa: E731
        for m in r["train_target_nonzero"]:
            r["train_target_nonzero"][m] += bool(U.ev(m, fl(tr))["any_0"][0] > 0)
        _, cand = C.R1.candidates(U.a, U.dr, U.worlds, 5, F(1, 10), q, i)
        for c in [dict(zip(U.sup, tr))] + cand:
            r["candidate_targets"] += 1
            r["robust_nonzero_at_candidates"] += bool(U.ev(K.ROB, fl([c[v] for v in U.sup]))["any_0"][0] > 0)
        sel = f[:, ix].sum(1) > 0
        for x in (th[:, ix][sel], f[:, ix][sel]):
            r["allx_nonzero"] += bool(U.ev("ALLX", x)["any_0"].max() > 0)
        if (q, i) not in pick:
            continue
        r["exact_units"] += 1
        g = K.rng("check", name, stage, q, i)
        tg = [y for s in g.choice(np.flatnonzero(sel), 5, replace=False)
              for y in ([F(float(z)) for z in th[s][ix]], [F(int(z)) for z in f[s][ix]])]
        r["exact_draws"] += len(tg)
        if U.test_cls:
            tg.append([U.test_cls[v] for v in U.sup])
        for x in tg:
            for m in K.METHODS:
                a, b = U.ev(m, fl(x)), U.exact(m, x)
                for k, v in b.items():
                    k = {"cap_v29": "cap_0", "priv_v29": "priv_0"}.get(k, k)
                    if v is None:
                        assert np.isnan(a[k][0])
                        continue
                    e = abs(float(a[k][0]) - v)
                    r["exact_values"] += 1
                    r["exact_over_1e-9"] += e > 1e-9
                    r["exact_max_diff"] = max(r["exact_max_diff"], e)
    (OUT / f"check_{name}_{stage}_{part}of{parts}.json").write_text(json.dumps(r))
    print(json.dumps(r), flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "reproduce":
        reproduce(a[1])
    elif a[0] == "eval":
        evaluate(a[1], a[2], a[3], int(a[4]))
    else:
        check(a[1], a[2], int(a[3]), int(a[4]))
