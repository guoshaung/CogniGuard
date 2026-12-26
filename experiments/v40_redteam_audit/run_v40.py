"""v40 P1 runner (PROTOCOL_V40.md).  Frozen implementations are imported read-only; runtime swaps are restored.

    OMP_NUM_THREADS=1 nice -n 19 env PYTHONPATH=. <python> -B experiments/v40_redteam_audit/run_v40.py \
        --job beta|beta_repro|misspec|nu --worker K [--limit N]

Jobs beta / beta_repro / nu use the v32 stack (v32 worktree, formal_run.run_qj); job misspec uses the v29 stack via
v36 run_v36.run_cfg.  Each job runs in its own process (the two stacks share module names).
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402
import random  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
V32 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v32-algorithm-enhancement/experiments/v32_algorithm_enhancement")
OUTROOT = HERE / "results" / "runs"
BUDGET_H = {"beta": 10.0, "beta_repro": 10.0, "misspec": 4.0, "nu": 4.0}     # beta + beta_repro share one budget
BUDGET_GROUP = {"beta": ("beta", "beta_repro"), "beta_repro": ("beta", "beta_repro"), "misspec": ("misspec",), "nu": ("nu",)}

V32_MAIN = (833000, 833299)
MIS_SEEDS = (708000, 708199)
MIS_WINDOW = (708000, 708999)
NU_SEEDS = (708500, 708699)
BETAS = (F(1, 4), F(3, 4))
SIGMAS = (F(0), F(1, 4), F(1, 2), F(1))
MIS_CONFIGS = ("CG-C[th=3/4,lam=3]", "GP-C[th=3/4,lam=3]", "J2[kappa=999/1000]")


def spent(job):
    tot = 0.0
    for j in BUDGET_GROUP[job]:
        for f in (OUTROOT / j).glob("cpu_w*.json"):
            tot += json.loads(f.read_text())["cpu_s"]
    return tot


def claim(cdir, key):
    p, done = cdir / f"{key}.claim", cdir / f"{key}.done"
    if done.exists():
        return False
    try:
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, json.dumps({"pid": os.getpid(), "t": time.time()}).encode())
        os.close(fd)
        return True
    except FileExistsError:
        return False


# ================================================================================================ v32 stack
def v32_stack():
    sys.path.insert(0, str(V32 / "formal"))
    sys.path.insert(0, str(V32))
    import formal_run as FR            # noqa: E402  (import only; its main() / manifest check are not executed)
    import common as C                 # noqa: E402
    sys.path.insert(0, str(C.EXP / "v28_review" / "near_certainty"))
    return FR


def task_beta(FR, seed, tau, beta):
    inst = FR.make_instance("main", seed, tau)
    old = inst.I.beta
    inst.I.beta = F(beta)
    try:
        res = FR.run_qj(inst, False)
    finally:
        inst.I.beta = old
    return {"V1_prior": inst.meta.get("V1_prior"), "n_worlds": len(inst.I.Y), "result": res}


def make_nu(seed, tau):
    import gen
    import gen32
    olo, ohi, ou = gen.SEED_LO, gen.SEED_HI, gen.unif
    gen.SEED_LO, gen.SEED_HI = NU_SEEDS
    gen.unif = gen32._nonuniform
    try:
        inst = gen.tests2_instance("A1", "NU", seed, layer="V40NU",
                                   seqspec=lambda r: gen.sample_seq(r, gen.L1_WEIGHTS_T2))
    finally:
        gen.SEED_LO, gen.SEED_HI, gen.unif = olo, ohi, ou
    if tau == "mid":
        tau = (1 + F(inst.meta["V1_prior"])) / 2
    inst.I.tau = F(tau)
    inst.meta["tau"] = str(F(tau))
    return inst


def task_nu(FR, seed, tau):
    inst = make_nu(seed, tau)
    res = FR.run_qj(inst, False)
    return {"V1_prior": inst.meta.get("V1_prior"), "tau_value": inst.meta["tau"], "n_worlds": len(inst.I.Y),
            "excluded": inst.meta.get("excluded"), "class": inst.meta.get("class"), "result": res}


# ================================================================================================ v29 stack (misspec)
def v29_stack():
    sys.path.insert(0, str(EXP / "v36_edujoint_tradeoff"))
    import run_v36 as R                # noqa: E402
    return R


def make_mis(R, seed, tau):
    import gen
    olo, ohi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = MIS_WINDOW
    try:
        inst = gen.layer1(seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = olo, ohi
    inst.I.tau = F(tau)
    inst.meta["tau"] = str(F(tau))
    return inst


def pihat(I, seed, sigma):
    w = {}
    for i, y in enumerate(I.Y):
        z = random.Random(f"v40/misspec/{seed}/{i}").gauss(0.0, 1.0)
        w[y] = F(max(1, round(16 * math.exp(float(sigma) * z))), 16)
    z = sum(I.prior[y] * w[y] for y in I.Y)
    return {y: I.prior[y] * w[y] / z for y in I.Y}


def reweight(trees, prior, ph):
    out = []
    for t in trees:
        nt = {}
        for (y, h), w in t.items():
            nt[(y, h)] = w if prior[y] == ph[y] else (w * prior[y] / ph[y] if ph[y] else F(0))
        out.append(nt)
    return out


DELTAS = (F(0), F(1, 100), F(5, 100))


def _leaf_mass(trees, marked):
    """marked: {t: {node: excess}}; returns {delta: mass of leaves with a prefix whose excess > delta} and max."""
    H = len(trees) - 1
    out = {d: F(0) for d in DELTAS}
    for (y, hist), w in trees[H].items():
        if not w:
            continue
        mx = None
        for t in range(1, H + 1):
            e = marked.get(t, {}).get((y, hist[:t]))
            if e is not None:
                mx = e if mx is None else max(mx, e)
        if mx is not None:
            for d in DELTAS:
                if mx > d:
                    out[d] += w
    return out


def excess_profile(R, inst, trees):
    """asset cap C(0.75,3) (same rule as eval_v29.audit_caps / evaluate_v2 viol) and privacy step bound (same rule as
    p_prefixes): max excess and leaf mass with excess > 0, 0.01, 0.05."""
    from km2 import V1
    EV = R.EV
    I = inst.I
    capfn = EV.EVAL_CAPS["C0.75x3"]
    vs = EV._vsets(inst)
    p0 = EV._p0(inst, vs)
    am, amx = {}, None
    for t, c, ik, g, wy in EV._groups(inst, trees):
        z = sum(wy.values())
        best = None
        for tid, v, Yv in vs:
            pp = p0[(c, ik, tid, v)]
            if pp >= 1 or pp == 0:
                continue
            cap = capfn(pp)
            if cap >= 1:
                continue
            d = sum(w for y, w in wy.items() if y in Yv) / z - cap
            best = d if best is None else max(best, d)
        if best is not None:
            amx = best if amx is None else max(amx, best)
            for nd in g:
                am.setdefault(t, {})[nd] = max(best, am.get(t, {}).get(nd, best))
    pm, pmx = {}, None
    for t, ti in enumerate(inst.seq):
        r = I.types[ti][0]
        for c in I.views_prob:
            if r not in c:
                continue
            pre = {k: I.agg(g) for k, g in I.group(trees[t], c).items()}
            for k, g in I.group(trees[t + 1], c).items():
                if not sum(g.values()):
                    continue
                cell, obs = k
                kpre = (cell, tuple(e for e in obs if e[0] < t))
                d = V1(I.agg(g), I.sec) - I.thr(pre[kpre])
                pmx = d if pmx is None else max(pmx, d)
                for nd in g:
                    pm.setdefault(t + 1, {})[nd] = max(d, pm.get(t + 1, {}).get(nd, d))
    a, p = _leaf_mass(trees, am), _leaf_mass(trees, pm)
    out = {"cap_max_excess": None if amx is None else float(amx), "priv_max_excess": None if pmx is None else float(pmx)}
    for d in DELTAS:
        out[f"cap_mass_gt_{float(d)}"] = float(a[d])
        out[f"priv_mass_gt_{float(d)}"] = float(p[d])
    return out


def task_mis(R, seed, tau):
    EV, A, RP, NC = R.EV, R.A, R.RP, R.NC
    rows = []
    for sigma in SIGMAS:
        for name in MIS_CONFIGS:
            inst = make_mis(R, seed, tau)
            I = inst.I
            prior = dict(I.prior)
            ph = pihat(I, seed, sigma)
            c0 = time.process_time()
            err = None
            I.prior = ph
            try:
                trees, _ = R.run_cfg(inst, name)
            except Exception as e:  # noqa: BLE001
                err, trees = repr(e)[:300], None
            finally:
                I.prior = prior
            c1 = time.process_time()
            row = {"seed": seed, "tau": tau, "sigma": str(sigma), "config": name, "n_worlds": len(I.Y),
                   "prior_changed": any(prior[y] != ph[y] for y in I.Y),
                   "tv_pihat": float(sum(abs(prior[y] - ph[y]) for y in I.Y) / 2), "cpu_run_s": c1 - c0, "error": err}
            if err is None:
                row["tree_sha_raw"] = R.tree_sha(trees)
                tw = reweight(trees, prior, ph)
                # audit: per step, mass per world equals the true prior
                ok = True
                for t in tw:
                    mw = {}
                    for (y, h), w in t.items():
                        mw[y] = mw.get(y, F(0)) + w
                    ok &= all(mw.get(y, F(0)) == prior[y] for y in I.Y if prior[y] > 0)
                row["reweight_ok"] = ok
                Ut, cov = EV.task_judge(inst, tw)
                ev = EV.evaluate(inst, tw, A, RP, Ut)
                ev2 = EV.evaluate_v2(inst, tw, A, RP, Ut)
                try:
                    nm = NC.unit_metrics(inst, tw, A)
                except Exception as e:  # noqa: BLE001
                    nm, row["error_bayes"] = {}, repr(e)[:300]
                row.update({"task_coverage": float(cov), "tree_sha": R.tree_sha(tw), **R.flat(ev, ev2, nm),
                            **excess_profile(R, inst, tw)})
            row["cpu_eval_s"] = time.process_time() - c1
            rows.append(row)
    return rows


# ================================================================================================ main
def tasks(job, limit):
    if job == "beta":
        out = [(s, t, b) for b in BETAS for s in range(V32_MAIN[0], V32_MAIN[1] + 1) for t in ("1/2", "3/4")]
    elif job == "beta_repro":
        out = [(s, t, F(1, 2)) for s in range(V32_MAIN[0], V32_MAIN[0] + 20) for t in ("1/2", "3/4")]
    elif job == "misspec":
        out = [(s, t) for s in range(MIS_SEEDS[0], MIS_SEEDS[1] + 1) for t in ("1/2", "3/4")]
    elif job == "nu":
        out = [(s, t) for s in range(NU_SEEDS[0], NU_SEEDS[1] + 1) for t in ("mid", "3/4")]
    return out[:limit] if limit else out


def key_of(job, task):
    return "_".join(str(x).replace("/", "-") for x in task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True, choices=list(BUDGET_H))
    ap.add_argument("--worker", type=int, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--tag", default=None)
    a = ap.parse_args()
    tag = a.tag or a.job
    out = OUTROOT / tag
    cdir = out / "claims"
    cdir.mkdir(parents=True, exist_ok=True)
    stack = v29_stack() if a.job == "misspec" else v32_stack()
    budget = BUDGET_H[a.job] * 3600
    cpu_file = out / f"cpu_w{a.worker}.json"
    cpu_prev = json.loads(cpu_file.read_text())["cpu_s"] if cpu_file.exists() else 0.0
    c0 = time.process_time()
    log = out / f"worker{a.worker}.log"

    def say(m):
        with open(log, "a") as fh:
            fh.write(f"[{time.strftime('%F %T')}] w{a.worker} {m}\n")

    say(f"start job={a.job} tag={tag} pid={os.getpid()}")
    n = 0
    with open(out / f"units_w{a.worker}.jsonl", "a") as fh:
        for task in tasks(a.job, a.limit):
            if (out / "STOP").exists():
                say("STOP present")
                sys.exit(3)
            if tag == a.job and spent(a.job) >= budget:
                (out / "STOP").write_text(json.dumps({"reason": "CPU budget reached", "time": time.strftime('%F %T')}))
                say("budget reached -> STOP")
                sys.exit(3)
            key = key_of(a.job, task)
            if not claim(cdir, key):
                continue
            t0 = time.process_time()
            try:
                if a.job in ("beta", "beta_repro"):
                    s, tau, b = task
                    recs = [{"job": a.job, "seed": s, "tau": tau, "beta": str(b), **task_beta(stack, s, tau, b), "error": None}]
                elif a.job == "nu":
                    s, tau = task
                    recs = [{"job": a.job, "seed": s, "tau": tau, **task_nu(stack, s, tau), "error": None}]
                else:
                    s, tau = task
                    recs = [{"job": a.job, **r} for r in task_mis(stack, s, tau)]
            except Exception as e:  # noqa: BLE001
                recs = [{"job": a.job, "task": [str(x) for x in task], "error": repr(e)[:300],
                         "traceback": traceback.format_exc()[-1500:]}]
            for r in recs:
                r["cpu_task_s"] = time.process_time() - t0
                fh.write(json.dumps(r, default=str) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            (cdir / f"{key}.done").write_text(str(a.worker))
            cpu_file.write_text(json.dumps({"cpu_s": cpu_prev + time.process_time() - c0}))
            n += 1
            if n % 10 == 0:
                say(f"{n} tasks; cpu={time.process_time() - c0:.0f}s")
    say(f"finished {n} tasks; cpu={time.process_time() - c0:.0f}s")


if __name__ == "__main__":
    main()
