"""V43 formal runner (PROTOCOL_V43.md).  V41 engine imported read-only; robust layer in robust.py.

Jobs:
  calib  : independent dev seeds 708400-708439 -> utility of R-CG-C(r=0.1,K=5) and of CG-C with state-independent
           random refusal rho on a grid; ANALYSIS picks rho*(eps) (rule in protocol) -> results/calib_rho.json
  formal : seeds 708200-708399; main / sens / trade settings; needs results/calib_rho.json
Usage: run_v43.py <job> <worker_id>     (workers claim seeds; CPU per worker in results/runs/<job>/cpu_w*.json)
"""
from __future__ import annotations

import os
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import json  # noqa: E402
import math  # noqa: E402
import random  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from dataclasses import replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import dev_v43 as D  # noqa: E402  (snapshot builder on the V40 misspec generator)
from experiments.v43_robust_prior import robust as RB  # noqa: E402

OUT = HERE / "results" / "runs"
BUDGET_H = 10.0                        # shared by calib + formal (+ smoke)
FORMAL = (708200, 708399)
CALIB = (708400, 708439)
TAUS = ("1/2", "3/4")
EPS = (F(0), F(1, 40), F(1, 20), F(3, 40), F(1, 10), F(3, 20), F(1, 5))
R_MAIN = F(1, 10)
K = 5
N_TEST = 4
SENS_EPS = (F(1, 20), F(1, 10), F(1, 5))
TRADE_EPS = F(1, 10)
TRADE_R = (F(1, 40), F(1, 20), F(3, 20), F(1, 5))
TRADE_RHO = (F(1, 20), F(1, 10), F(3, 20), F(1, 5), F(3, 10))
CAL_RHO = tuple(F(i, 40) for i in range(0, 17))          # 0 .. 0.4 step 0.025
NEED = F(1, 5)                                            # every direction must reach TV >= 0.2 from its centre
KEEP = ("priv_mass_gt_0.0", "priv_mass_gt_0.01", "priv_mass_gt_0.05", "cap_mass_gt_0.0", "cap_mass_gt_0.01",
        "cap_mass_gt_0.05", "joint_mass_gt_0.0", "joint_mass_gt_0.01", "joint_mass_gt_0.05",
        "priv_max_excess", "cap_max_excess", "U_mean")


def tvF(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / 2


def direction(p, stream):
    w = []
    for i in range(len(p)):
        z = random.Random(f"{stream}/{i}").gauss(0.0, 1.0)
        w.append(F(max(1, round(16 * math.exp(z))), 16))
    z = sum(a * b for a, b in zip(p, w))
    return tuple(a * b / z for a, b in zip(p, w))


def find_dir(p, stream):
    for j in range(20):
        d = direction(p, f"{stream}/{j}")
        if tvF(p, d) >= NEED:
            return d, j
    return None, None


def mix(p, d, eps):
    """exact TV(p, result) == eps (needs TV(p, d) >= eps)."""
    if eps == 0:
        return p
    a = eps / tvF(p, d)
    assert 0 < a <= 1
    q = tuple((1 - a) * x + a * y for x, y in zip(p, d))
    assert tvF(p, q) == eps
    return q


def priors_for(true, seed):
    """refs[eps], cand_dirs[eps] (K-1), test priors[eps] (N_TEST), attempt indices; None if excluded."""
    dref, jr = find_dir(true, f"v43f/ref/{seed}")
    if dref is None:
        return None
    out = {"attempts": {"ref": jr}, "ref": {}, "cdir": {}, "test": {}}
    for e in EPS:
        ref = mix(true, dref, e)
        out["ref"][e] = ref
        cd = []
        for k in range(1, K):
            d, j = find_dir(ref, f"v43f/cand/{seed}/{k}")
            if d is None:
                return None
            cd.append(d)
            out["attempts"][f"cand/{e}/{k}"] = j
        out["cdir"][e] = cd
        ts = []
        for k in range(N_TEST):
            d, j = find_dir(ref, f"v43f/test/{seed}/{k}")
            if d is None:
                return None
            ts.append(mix(ref, d, e))
            out["attempts"][f"test/{e}/{k}"] = j
        out["test"][e] = ts
    return out


def cands(P, e, r):
    ref = P["ref"][e]
    return [ref] + [mix(ref, d, r) for d in P["cdir"][e]]


def ev(snap, trees, ref, tgt, pol):
    return {k: v for k, v in RB.audit(replace(snap, prior=tgt), RB.reweight(trees, ref, tgt), pol).items() if k in KEEP}


def util_only(snap, trees, ref, tgt):
    tw = RB.reweight(trees, ref, tgt)
    H = len(tw) - 1
    eng = RB.Engine(snap, RB.CG, RB.cfg())
    return float(sum(w * eng.U_eta(h[-1][1]) for tr in tw[1:] for (_, h), w in tr.items()) / H)


# ------------------------------------------------------------------------------------------------ tasks
def task_calib(R, seed):
    rows = []
    snap0 = D.snapshot(R, seed, TAUS[0])
    P = priors_for(snap0.prior, seed)
    if P is None:
        return [{"seed": seed, "excluded": True}]
    for tau in TAUS:
        snap = D.snapshot(R, seed, tau)
        true = snap.prior
        for e in EPS:
            ref = P["ref"][e]
            c0 = time.process_time()
            tr, _, st = RB.plan(snap, ref, cands(P, e, R_MAIN), RB.CG)
            row = {"seed": seed, "tau": tau, "eps": str(e), "U_R": util_only(snap, tr, ref, true), "U_UM": {}}
            for rho in CAL_RHO:
                t2, _, _ = RB.plan(snap, ref, None, RB.CG, rho)
                row["U_UM"][str(rho)] = util_only(snap, t2, ref, true)
            row["cpu_s"] = time.process_time() - c0
            rows.append(row)
    return rows


def task_formal(R, seed, rho_star):
    rows = []
    snap0 = D.snapshot(R, seed, TAUS[0])
    P = priors_for(snap0.prior, seed)
    if P is None:
        return [{"seed": seed, "excluded": True}]
    for tau in TAUS:
        snap = D.snapshot(R, seed, tau)
        true = snap.prior
        cache = {}

        def run(setting, e, r, method, ref, cs, pol, rho=F(0)):
            key = (ref, tuple(cs) if cs else None, pol.name, rho)
            c0 = time.process_time()
            row = {"seed": seed, "tau": tau, "setting": setting, "eps": str(e), "r": None if r is None else str(r),
                   "method": method, "rho": str(rho), "K": K if cs else None, "n_worlds": len(true),
                   "tv_ref_true": float(tvF(ref, true))}
            try:
                if key not in cache:
                    cache[key] = RB.plan(snap, ref, cs, pol, rho)
                    row["cpu_plan_s"] = time.process_time() - c0
                    row["cached"] = False
                else:
                    row["cached"] = True
                trees, recs, st = cache[key]
                row["stats"] = st
                row["true"] = ev(snap, trees, ref, true, pol)
                if method != "Oracle":
                    tests = [ev(snap, trees, ref, tp, pol) for tp in P["test"][e]]
                    row["test_mean"] = {k: sum(t[k] for t in tests) / len(tests) for k in KEEP}
                    row["test_max"] = {k: max(t[k] for t in tests) for k in KEEP}
                    row["tv_test_ref"] = [float(tvF(tp, ref)) for tp in P["test"][e]]
                if cs:
                    ins = [ev(snap, trees, ref, c, pol) for c in cs[1:] if c != ref]
                    row["inset_max"] = {k: max(t[k] for t in ins) for k in KEEP} if ins else None
                row["error"] = None
            except Exception as ex:  # noqa: BLE001
                row["error"] = repr(ex)[:300]
                row["tb"] = traceback.format_exc()[-1200:]
            row["cpu_s"] = time.process_time() - c0
            rows.append(row)

        run("main", "any", None, "Oracle", true, None, RB.CG)
        for e in EPS:
            ref = P["ref"][e]
            cm = cands(P, e, R_MAIN)
            run("main", e, None, "GP-C", ref, None, RB.GP)
            run("main", e, None, "CG-C", ref, None, RB.CG)
            run("main", e, R_MAIN, "R-GP-C", ref, cm, RB.GP)
            run("main", e, R_MAIN, "R-CG-C", ref, cm, RB.CG)
            run("main", e, None, "UM-CG-C", ref, None, RB.CG, rho_star[str(e)])
        for e in SENS_EPS:
            ref = P["ref"][e]
            for lab, r in (("r=eps", e), ("r=eps/2", e / 2)):
                cs = cands(P, e, r)
                run("sens:" + lab, e, r, "R-GP-C", ref, cs, RB.GP)
                run("sens:" + lab, e, r, "R-CG-C", ref, cs, RB.CG)
        e = TRADE_EPS
        ref = P["ref"][e]
        for r in TRADE_R:
            run("trade", e, r, "R-CG-C", ref, cands(P, e, r), RB.CG)
        for rho in TRADE_RHO:
            run("trade", e, None, "CG-C+rho", ref, None, RB.CG, rho)
    rows.append({"seed": seed, "priors_attempts": P["attempts"], "excluded": False})
    return rows


# ------------------------------------------------------------------------------------------------ driver
def spent():
    tot = 0.0
    for job in ("calib", "formal", "smoke"):
        d = OUT / job
        if d.exists():
            for p in sorted(d.iterdir()):
                if p.name.startswith("cpu_w") and p.suffix == ".json":
                    tot += json.loads(p.read_text())["cpu_s"]
    return tot / 3600


def main():
    job, wid = sys.argv[1], int(sys.argv[2])
    lo, hi = {"calib": CALIB, "formal": FORMAL, "smoke": (708905, 708905)}[job]
    d = OUT / job
    (d / "claims").mkdir(parents=True, exist_ok=True)
    cpu_file = d / f"cpu_w{wid}.json"
    cpu0 = json.loads(cpu_file.read_text())["cpu_s"] if cpu_file.exists() else 0.0
    rho_star = None
    if job in ("formal", "smoke"):
        rho_star = json.loads((HERE / "results" / "calib_rho.json").read_text())["rho_star"]
    R = D.RV.v29_stack()
    for seed in range(lo, hi + 1):
        if spent() >= BUDGET_H:
            (d / "STOP").write_text(f"budget reached at {time.ctime()}\n")
            break
        try:
            fd = os.open(d / "claims" / f"{seed}", os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
        except FileExistsError:
            continue
        c0 = time.process_time()
        rows = task_calib(R, seed) if job == "calib" else task_formal(R, seed, rho_star)
        with open(d / f"units_w{wid}.jsonl", "a") as fh:
            for row in rows:
                fh.write(json.dumps(row) + "\n")
        cpu0 += time.process_time() - c0
        cpu_file.write_text(json.dumps({"cpu_s": cpu0}))
        (d / "claims" / f"{seed}.done").write_text("")
        print(job, seed, round(time.process_time() - c0, 1), flush=True)


if __name__ == "__main__":
    main()
