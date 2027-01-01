"""V60 runner.  run_v60.py <course> <set> <worker> [stride offset n]
set = olddev | newdev (V59 development instances) | formal (plan_v60.json; refuses without a frozen protocol).
One unit = one margin instance at tau_P = 3/4: 12 levels (K, delta) x {R-CG-C, RMIX}, references ALLX, NONE and the two V59
configurations (K = 5, r = 1/10; unchanged V59 engines).  Rows and trees stay in V60_OUT (outside the repository).
V60_SOLVER=highs-ipm: same levels with another float vertex (development sensitivity only), written to <set>-ipm."""
import os
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import gc  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import random  # noqa: E402
import resource  # noqa: E402
import signal  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from dataclasses import replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bind_v60 as BD  # noqa: E402
import fastfrac  # noqa: E402
import prior_v54 as PR  # noqa: E402
import run_v59 as R9  # noqa: E402

OUT = Path(os.environ["V60_OUT"])
TAU = F(3, 4)
SOLVER = os.environ.get("V60_SOLVER", "highs-ds")
SHARE = os.environ.get("V60_SHARE", "1") == "1"                   # 0: every level builds its own rows (used for CPU figures)
LIMIT = int(os.environ.get("V60_LIMIT", 3600))                   # CPU seconds per unit


class Timeout(BaseException):
    pass


def _stop(*_):
    raise Timeout(f"unit exceeded {LIMIT} CPU s")


def units(course, st, RB9):
    if st != "formal":
        return R9.units(course, st, RB9)
    typ = type(RB9.GV.QUESTIONS[0])
    return [(typ(q), i, F(v)) for q, xs in json.loads((HERE / "plan_v60.json").read_text())[course].items() for i, v in xs]


def unit(course, st, q, i, v0, GV, R1, RB9):
    import equal_risk as E
    from shared_rows import Store
    RB, RM = R1.RB, E.RM
    dev = st != "formal"
    layer = R9.layer_of(course, st) if dev else "v60-formal"
    inst, a, dr, worlds = GV.instance(q, i, layer=layer, tau=TAU)
    p = dict(inst.I.prior)
    tcls, tcnt = R1.class_dist(a, dr, "test")
    qt = R1.world_prior(worlds, tcls) if tcls else None
    inst_t = R1.shifted(inst, qt) if qt else None
    snap = R1.snapshot_from_old(inst, name=f"v60/{course}/{st}/{q}/{i}")
    n = len(snap.prior)
    ref, cnt = R1.class_dist(a, dr, "train")
    refv = R1.vec(n, worlds, ref)
    assert tuple(snap.prior) == refv
    sup = list(dr["support"])
    cands = [refv] + [R1.vec(n, worlds, c) for c in PR.dirichlet_candidates(cnt, sup, f"v60/dir/{course}/{st}/{q}/{i}")]
    base = replace(snap, prior=refv)
    row = {"course": course, "set": st, "q": q, "i": i, "V0": float(v0), "n_worlds": n, "support": len(sup), "solver": SOLVER,
           "test_n_support": sum(tcnt.values()), "arms": {}}
    trees = {}

    def rec(name, t, **x):
        trees[name] = t
        c0 = time.process_time()
        d = dict(x, model=RB9.metrics(inst, t))
        if qt is not None:
            d["test"] = RB9.metrics(inst_t, R1.reweight(t, p, qt))
            if name not in ("NONE", "ALLX"):
                qv = tuple(qt[y] for y in range(n))
                d["audit_test"] = R1.rb_audit(snap, RB.reweight(t, refv, qv), qv)
        d["eval_cpu"] = time.process_time() - c0
        row["arms"][name] = d

    rec("ALLX", R1.EV.const_trees(inst, R1.CG.XOUT))
    rec("NONE", R1.R29.run_arm(inst, "NONE")[1]["trees"])
    if SOLVER == "highs-ds":                                      # V59 configuration, V59 engines
        old = [refv] + [R1.vec(n, worlds, c) for c in R1.candidates(a, dr, worlds, *BD.B9.ROB, q, i)[1]]
        c0 = time.process_time()
        t = RB.plan(snap, refv, old, RB.CG)[0]
        rec("V59:R-CG-C", t, cpu=time.process_time() - c0)
        e = RM.RobustSep(base, old)
        rec("V59:RMIX", e.tree("RMIX"), cpu=e.cpu["RMIX"])
        au = E.CandAudit(base, old)
        for m in ("V59:R-CG-C", "V59:RMIX"):
            row["arms"][m]["cand_bad"] = au.count(trees[m], refv, F(0))
    row["lazy_check"], row["shared_rows"] = [], SHARE
    store = Store() if SHARE else None
    first = sum(t == 0 for t, _, _ in RM.infosets(snap, trees["NONE"]))
    for k in E.K_GRID:
        if store:                                                 # only first-step states are shared across K: free the rest
            store.blocks = {b: v for b, v in store.blocks.items() if b[1] < first}
        cs = cands[:k + 1]
        au = E.CandAudit(base, cs)
        for d in E.D_GRID:
            tg = E.tag(k, d)
            J, X = E.Joint(base, cs, d, SOLVER), E.Mix(base, cs, d, SOLVER)
            J.store = X.store = store
            if dev and k <= 10:
                X.compare = []
            c0 = time.process_time()
            tj = J.build()[0]
            cj = time.process_time() - c0
            tm = X.tree("RMIX")
            for m, e, t, c in (("R-CG-C", J, tj, cj), ("RMIX", X, tm, X.cpu["RMIX"])):
                c0 = time.process_time()
                bad = au.count(t, refv, d)
                rec(f"{m}|{tg}", t, cpu=c, cand_bad=bad, n_cand=len(cs), audit_cpu=time.process_time() - c0, n_lp=e.st.n_lp,
                    n_retry=e.n_retry, n_none=e.n_none, n_dec_fail=e.n_dec_fail, n_refuse_fail=e.n_refuse_fail, rows=e.st.lp_max_rows)
            s = E.same_state(J, X, tm)                             # every state RMIX visits, joint program solved there
            row["arms"][f"RMIX|{tg}"]["same_state"] = {
                "n": len(s), "joint_lower": sum(j < m for _, j, m, _ in s), "joint_lower_solver_ok": sum(j < m and not f for _, j, m, f in s),
                "joint": float(sum(w * j for w, j, _, _ in s) / len(inst.seq)), "mix": float(sum(w * m for w, _, m, _ in s) / len(inst.seq))}
            row["arms"][f"RMIX|{tg}"]["mix_rows"] = [X.count["mix_rows_all"], X.count["mix_rows_active"]]
            if X.compare is not None:
                row["lazy_check"].append([tg, len(X.compare), sum(a != b for _, a, b in X.compare)])
    f = OUT / (st if SOLVER == "highs-ds" else st + "-ipm") / "trees"
    f.mkdir(parents=True, exist_ok=True)
    with gzip.open(f / f"{course}_{q}_{i}.pkl.gz", "wb") as g:
        pickle.dump({"trees": trees, "cands": cands, "test_prior": qt}, g)
    if dev and SOLVER == "highs-ds":                               # check 1: V59 configuration reproduces the saved V59 trees
        with gzip.open(Path(os.environ["V59_OUT"]) / st / "trees" / f"{course}_{q}_{i}.pkl.gz", "rb") as g:
            s = pickle.load(g)["trees"]
        z = lambda ts: [{k: v for k, v in x.items() if v} for x in ts]  # noqa: E731
        row["v59_identical"] = {m: z(s[m]) == z(trees["V59:" + m]) for m in ("R-CG-C", "RMIX")}
    return row


def main():
    course, st, w = sys.argv[1:4]
    assert st in ("olddev", "newdev", "formal") and (st != "formal" or SOLVER == "highs-ds")
    if st == "formal":
        import freeze_v60
        freeze_v60.need()
    GV, R1, RB9 = BD.bind(course)
    if SHARE:
        fastfrac.install()
        gc.disable()
    us = units(course, st, RB9)
    random.Random("v60/order").shuffle(us)                         # partial runs cover all questions; results do not depend on it
    if len(sys.argv) > 4:                                          # development trials: every stride-th unit
        s, o, m = map(int, sys.argv[4:7])
        us = us[o::s][:m]
    D = OUT / (st if SOLVER == "highs-ds" else st + "-ipm")
    (D / "claims").mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGPROF, _stop)
    with open(D / f"rows_{course}_{w}.jsonl", "a") as fh:
        for q, i, v0 in us:
            try:
                os.close(os.open(D / "claims" / f"{course}_{q}_{i}", os.O_CREAT | os.O_EXCL))
            except FileExistsError:
                continue
            c0 = time.process_time()
            signal.setitimer(signal.ITIMER_PROF, LIMIT)
            try:
                row = unit(course, st, q, i, v0, GV, R1, RB9)
                row["error"] = None
            except (Exception, Timeout) as e:  # noqa: BLE001
                row = {"course": course, "set": st, "q": q, "i": i, "error": repr(e)[:300], "tb": traceback.format_exc()[-1800:]}
            signal.setitimer(signal.ITIMER_PROF, 0)
            gc.collect()
            row["rss_gb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**30
            row["unit_cpu_s"] = time.process_time() - c0
            fh.write(json.dumps(row, default=str) + "\n")
            fh.flush()
            print(course, q, i, row["error"], round(row["unit_cpu_s"], 1), flush=True)


if __name__ == "__main__":
    main()
