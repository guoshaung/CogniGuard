"""V43-S supplementary dense runner (PROTOCOL_V43S.md).  Exploratory supplement to the frozen V43 formal run.

Re-uses, read-only, the frozen V43 code (run_v43.py helpers, robust.py) and the V41 engine.  Same instances
(formal seeds 708200-708399, calibration seeds 708400-708439), same direction streams as V43, so every grid point
that also exists in V43 must reproduce the stored V43 numbers exactly (checked in analysis).

Jobs (run in this order by launch_dense.sh; each job: 4 workers claim seeds):
  radius : eps = 0.1.  CG-C, GP-C, R-GP-C(r=0.1), Oracle, R-CG-C on the dense radius grid, UM-CG-C(rho*=V43 value),
           CG-C+rho on the dense rho grid.  True-prior evaluation; per-trajectory excess export (survival curves);
           in-set check for robust plans.
  diag   : eps = 0.1, r in DIAG_R: lock-step R-CG-C vs CG-C, classify the first differing decision.
  calib  : calibration seeds, new eps points only: U of R-CG-C(r=0.1) and of CG-C+rho on RHO_CAL (true prior).
  eps    : dense eps grid except 0.1 (taken from job radius): Oracle, CG-C, R-CG-C(r=0.1), UM-CG-C(rho*(eps)).
Usage: run_dense.py <job> <worker_id>
"""
from __future__ import annotations

import os
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from collections import defaultdict  # noqa: E402
from dataclasses import replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
V43 = HERE.parent
ROOT = V43.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(V43))
import run_v43 as RV3  # noqa: E402  (frozen V43 runner: snapshot, directions, mix, ev)
RB, D = RV3.RB, RV3.D

OUT = HERE / "results" / "runs"
BUDGET_H = 10.0                      # hard cap for this supplement (all jobs + smoke)
EPS_STOP_H = 9.6                     # job eps does not start a new seed beyond this
FORMAL, CALIB = RV3.FORMAL, RV3.CALIB
TAUS = RV3.TAUS
K = RV3.K
R_MAIN = F(1, 10)
E_FIX = F(1, 10)
EPS_D = tuple(F(i, 200) for i in range(0, 11)) + tuple(F(i, 100) for i in range(6, 21))       # 26 points
EPS_ORIG = {F(0), F(1, 40), F(1, 20), F(3, 40), F(1, 10), F(3, 20), F(1, 5)}
R_D = (F(1, 10000), F(1, 2000), F(1, 1000), F(1, 400), F(1, 200), F(3, 400), F(1, 100), F(1, 80), F(3, 200),
       F(7, 400), F(1, 50), F(9, 400), F(1, 40),
       F(3, 80), F(1, 20), F(1, 16), F(3, 40), F(7, 80), F(1, 10), F(9, 80), F(1, 8), F(11, 80), F(3, 20),
       F(13, 80), F(7, 40), F(3, 16), F(1, 5))                                                   # 27 radii
RHO_D = tuple(F(i, 40) for i in range(1, 17))                                                    # 0.025 .. 0.4
RHO_CAL = tuple(F(i, 40) for i in range(5, 12))                                                  # 0.125 .. 0.275
DIAG_R = (F(1, 10000), F(1, 2000), F(1, 1000))


def priors_dense(true, seed, eps_list):
    """V43 priors_for restricted to ref + candidate directions (same streams), for arbitrary eps.
    Returns {"ref": {e: ...}, "cdir": {e: [...]}, "attempts": {...}, "missing": [e,...]} or None (no ref direction)."""
    dref, jr = RV3.find_dir(true, f"v43f/ref/{seed}")
    if dref is None:
        return None
    out = {"attempts": {"ref": jr}, "ref": {}, "cdir": {}, "missing": []}
    for e in eps_list:
        ref = RV3.mix(true, dref, e)
        cd = []
        for k in range(1, K):
            d, j = RV3.find_dir(ref, f"v43f/cand/{seed}/{k}")
            if d is None:
                break
            cd.append(d)
            out["attempts"][f"cand/{e}/{k}"] = j
        if len(cd) < K - 1:
            out["missing"].append(str(e))
            continue
        out["ref"][e] = ref
        out["cdir"][e] = cd
    return out


def cands(P, e, r):
    ref = P["ref"][e]
    return [ref] + [RV3.mix(ref, d, r) for d in P["cdir"][e]]


def leaves(inst, trees):
    """Per-trajectory worst prefix excess (privacy, asset cap, joint) with its probability mass under inst.prior
    (trees already re-weighted).  Same marking rules as robust.audit; identical triples are merged.
    None = trajectory never touches a checked view (cannot exceed any delta >= 0)."""
    eng = RB.Engine(inst, RB.CG, RB.cfg())
    H = len(trees) - 1
    capfn = lambda p0: min(max(F(3, 4), p0), 3 * p0)
    am, pm = defaultdict(dict), defaultdict(dict)
    for t in range(1, H + 1):
        for c in inst.views_comb:
            gr = defaultdict(lambda: defaultdict(F))
            nodes = defaultdict(list)
            for nd, w in trees[t].items():
                if w:
                    k = inst.km2_key(c, nd[0], nd[1])
                    gr[k][nd[0]] += w
                    nodes[k].append(nd)
            for k, wy in gr.items():
                zg = sum(wy.values(), F(0))
                best = None
                for tid, v, Yv in inst.vsets():
                    p0 = inst.p0_of(c, k[0], Yv)
                    if not (0 < p0 < 1):
                        continue
                    cap = capfn(p0)
                    if cap >= 1:
                        continue
                    d = sum((w for y, w in wy.items() if y in Yv), F(0)) / zg - cap
                    best = d if best is None else max(best, d)
                if best is not None:
                    for nd in nodes[k]:
                        am[t][nd] = max(best, am[t].get(nd, best))
    for t, ti in enumerate(inst.types):
        r = ti[0]
        for c in inst.views_prob:
            if r not in c:
                continue
            pre = {k: inst.agg(g) for k, g in inst.group_by_view(trees[t], c).items()}
            for k, g in inst.group_by_view(trees[t + 1], c).items():
                cell, obs = k
                kpre = (cell, tuple(e for e in obs if e[0] < t))
                d = eng.V1(inst.agg(g), inst.sec) - max(inst.tau, eng.V1(pre.get(kpre, {}), inst.sec))
                for nd in g:
                    pm[t + 1][nd] = max(d, pm[t + 1].get(nd, d))

    def worst(marked, y, hist):
        mx = None
        for tt in range(1, H + 1):
            e = marked.get(tt, {}).get((y, hist[:tt]))
            if e is not None:
                mx = e if mx is None else max(mx, e)
        return mx

    agg = defaultdict(F)
    for (y, hist), w in trees[H].items():
        if not w:
            continue
        a, p = worst(am, y, hist), worst(pm, y, hist)
        j = max((x for x in (a, p) if x is not None), default=None)
        agg[(None if p is None else float(p), None if a is None else float(a), None if j is None else float(j))] += w
    return [[p, a, j, float(w)] for (p, a, j), w in sorted(agg.items(), key=repr)]


def ev_full(snap, trees, ref, tgt, pol, with_leaves):
    inst = replace(snap, prior=tgt)
    tw = RB.reweight(trees, ref, tgt)
    m = {k: v for k, v in RB.audit(inst, tw, pol).items() if k in RV3.KEEP}
    return m, (leaves(inst, tw) if with_leaves else None)


def util_only(snap, trees, ref, tgt):
    return RV3.util_only(snap, trees, ref, tgt)


# ------------------------------------------------------------------------------------------------ jobs
def unit_runner(seed, tau, snap, rows, with_leaves):
    true = snap.prior
    cache = {}

    def run(setting, e, r, method, ref, cs, pol, rho=F(0)):
        key = (ref, tuple(cs) if cs else None, pol.name, rho)
        c0 = time.process_time()
        row = {"seed": seed, "tau": tau, "setting": setting, "eps": str(e), "r": None if r is None else str(r),
               "method": method, "rho": str(rho), "K": K if cs else None, "n_worlds": len(true)}
        try:
            if key not in cache:
                cache[key] = RB.plan(snap, ref, cs, pol, rho)
                row["cpu_plan_s"] = time.process_time() - c0
                row["cached"] = False
            else:
                row["cached"] = True
            trees, recs, st = cache[key]
            row["stats"] = st
            row["true"], lv = ev_full(snap, trees, ref, true, pol, with_leaves)
            if lv is not None:
                row["leaves_true"] = lv
            if cs:
                ins = [ev_full(snap, trees, ref, c, pol, False)[0] for c in cs[1:] if c != ref]
                row["inset_max"] = {k: max(t[k] for t in ins) for k in RV3.KEEP} if ins else None
            row["error"] = None
        except Exception as ex:  # noqa: BLE001
            row["error"] = repr(ex)[:300]
            row["tb"] = traceback.format_exc()[-1200:]
        row["cpu_s"] = time.process_time() - c0
        rows.append(row)
    return run


def task_radius(R, seed, rho_star):
    rows = []
    snap0 = D.snapshot(R, seed, TAUS[0])
    P = priors_dense(snap0.prior, seed, (E_FIX,))
    if P is None or E_FIX not in P["ref"]:
        return [{"seed": seed, "excluded": True}]
    e = E_FIX
    for tau in TAUS:
        snap = D.snapshot(R, seed, tau)
        run = unit_runner(seed, tau, snap, rows, True)
        ref = P["ref"][e]
        run("radius", "any", None, "Oracle", snap.prior, None, RB.CG)
        run("radius", e, None, "CG-C", ref, None, RB.CG)
        run("radius", e, None, "GP-C", ref, None, RB.GP)
        run("radius", e, R_MAIN, "R-GP-C", ref, cands(P, e, R_MAIN), RB.GP)
        for r in R_D:
            run("radius", e, r, "R-CG-C", ref, cands(P, e, r), RB.CG)
        run("radius", e, None, "UM-CG-C", ref, None, RB.CG, F(rho_star[str(e)]))
        for rho in RHO_D:
            run("radius", e, None, "CG-C+rho", ref, None, RB.CG, rho)
    rows.append({"seed": seed, "priors_attempts": P["attempts"], "missing_eps": P["missing"], "excluded": False})
    return rows


def item_sig(it):
    return (it[0], it[1], tuple(sorted((y, tuple(sorted(d.items(), key=repr))) for y, d in it[6].items())))


ORD = {"LP": 0, "R": 1, "D": 2, "X": 3}


def cand_ctx(er, G, ti):
    """Per-candidate (engine, constraints) exactly as RobustEngine.menu builds them."""
    r = er.inst.types[ti][0]
    out = []
    for e, rat in zip(er.cands, er.ratios):
        Gk = {nd: w * rat[nd[0]] for nd, w in G.items() if w}
        consk = e.inst.priv_constraints(Gk, r)
        groupsk = e.inst.km2_groups(Gk, r)
        capk = e.cap_constraints(groupsk) if er.policy.caps else []
        out.append((e, consk, groupsk, capk))
    return out


def excess_of(e, consk, capk, mech):
    """Max privacy step excess and max asset-cap excess of a fixed channel under candidate e (exact)."""
    inst = e.inst
    pmx = cmx = None
    for _, b in consk:
        thr = max(inst.tau, e.V1(b, inst.sec))
        joint = defaultdict(lambda: defaultdict(F))
        for y, w in b.items():
            for o, p in mech.get(y, {}).items():
                if p:
                    joint[o][y] += w * p
        for o, d in joint.items():
            x = e.V1(d, inst.sec) - thr
            pmx = x if pmx is None else max(pmx, x)
    for wy, Yv, cap in capk:
        num, den = defaultdict(F), defaultdict(F)
        for y, w in wy.items():
            for o, p in mech.get(y, {}).items():
                if p:
                    den[o] += w * p
                    if y in Yv:
                        num[o] += w * p
        for o, dd in den.items():
            x = num[o] / dd - cap
            cmx = x if cmx is None else max(cmx, x)
    return pmx, cmx


def lockstep(snap, ref, cs, pol, r_val):
    """R-CG-C (robust, cs) vs CG-C (ref only) in lock-step; classify the first differing decision:
    TIE           : same top value, different chosen item (alternative optimum);
    NUMERIC       : 0 < |value gap| <= 1e-9;
    ROBUST_ABOVE  : robust top > CG-C top (impossible in exact arithmetic: robust feasible set is a subset);
    CG_INFEASIBLE : CG-C's chosen channel fails certification under >= 1 candidate prior (families and exact
                    excess recorded).  Sub-flag jump = value gap > 10 * r (drop not of the order of the radius);
    SOLVER        : CG-C's choice passes every candidate check yet the robust menu top is lower
                    (LP solve / reconstruction did not find it: numerical-solver cause);
    NONE          : no differing decision in lock-step.
    t > 0 at the first difference means the trajectories agreed up to t (later-round divergence)."""
    base = replace(snap, prior=tuple(F(x) for x in ref))
    er = RB.RobustEngine(base, cs, pol, RB.cfg())
    ec = RB.ExecEngine(base, pol, RB.cfg())
    inst = er.inst
    tree = {(y, ()): inst.prior[y] for y in range(inst.W) if inst.prior[y] > 0}
    n_same = 0
    for t in range(len(inst.types)):
        r = inst.types[t][0]
        groups = defaultdict(dict)
        for nd, w in tree.items():
            if w:
                groups[inst.view_key((r,), nd[0], nd[1])][nd] = w
        new = defaultdict(F)
        for kG in sorted(groups, key=repr):
            G = groups[kG]
            mr, mc = er.menu(G, t), ec.menu(G, t)
            cr = min(mr, key=lambda it: (-it[3], ORD[it[0]], it[1]))
            cc = min(mc, key=lambda it: (-it[3], ORD[it[0]], it[1]))
            if item_sig(cr) != item_sig(cc):
                gap = cc[3] - cr[3]
                fam, pex, cex = [], None, None
                for e, consk, groupsk, capk in cand_ctx(er, G, t):
                    ok, why, _, _ = e.certify(None, consk, groupsk, capk, cc[6], True, True, True)
                    if not ok:
                        fam.append(why)
                    p_, c_ = excess_of(e, consk, capk, cc[6])
                    if p_ is not None:
                        pex = p_ if pex is None else max(pex, p_)
                    if c_ is not None:
                        cex = c_ if cex is None else max(cex, c_)
                if gap == 0:
                    kind = "TIE"
                elif gap < 0:
                    kind = "ROBUST_ABOVE"
                elif abs(float(gap)) <= 1e-9:
                    kind = "NUMERIC"
                elif fam:
                    kind = "CG_INFEASIBLE"
                else:
                    kind = "SOLVER"
                return {"t": t, "mass_G": float(sum(G.values(), F(0))), "kind": kind, "gap": float(gap),
                        "jump": bool(gap > 10 * r_val), "fail_families": sorted(set(fam)),
                        "n_cands_fail": len(fam),
                        "cg_choice_priv_excess": None if pex is None else float(pex),
                        "cg_choice_cap_excess": None if cex is None else float(cex),
                        "CG_choice": [cc[0], cc[1], float(cc[3])], "R_choice": [cr[0], cr[1], float(cr[3])],
                        "n_infosets_same": n_same}
            n_same += 1
            for (y, hist), w in G.items():
                for o, p in cc[6].get(y, {}).items():
                    if p:
                        new[(y, hist + ((r, o),))] += w * p
        tree = dict(new)
    return {"kind": "NONE", "n_infosets_same": n_same}


def task_diag(R, seed, _):
    rows = []
    snap0 = D.snapshot(R, seed, TAUS[0])
    P = priors_dense(snap0.prior, seed, (E_FIX,))
    if P is None or E_FIX not in P["ref"]:
        return [{"seed": seed, "excluded": True}]
    for tau in TAUS:
        snap = D.snapshot(R, seed, tau)
        ref = P["ref"][E_FIX]
        for r in DIAG_R:
            c0 = time.process_time()
            row = {"seed": seed, "tau": tau, "eps": str(E_FIX), "r": str(r), "job": "diag"}
            try:
                row["first"] = lockstep(snap, ref, cands(P, E_FIX, r), RB.CG, r)
                row["error"] = None
            except Exception as ex:  # noqa: BLE001
                row["error"] = repr(ex)[:300]
            row["cpu_s"] = time.process_time() - c0
            rows.append(row)
    return rows


def new_eps():
    return tuple(e for e in EPS_D if e not in EPS_ORIG)


def task_calib(R, seed, _):
    rows = []
    snap0 = D.snapshot(R, seed, TAUS[0])
    P = priors_dense(snap0.prior, seed, new_eps())
    if P is None:
        return [{"seed": seed, "excluded": True}]
    for tau in TAUS:
        snap = D.snapshot(R, seed, tau)
        true = snap.prior
        for e in new_eps():
            if e not in P["ref"]:
                continue
            ref = P["ref"][e]
            c0 = time.process_time()
            tr, _, _ = RB.plan(snap, ref, cands(P, e, R_MAIN), RB.CG)
            row = {"seed": seed, "tau": tau, "eps": str(e), "U_R": util_only(snap, tr, ref, true), "U_UM": {}}
            for rho in RHO_CAL:
                t2, _, _ = RB.plan(snap, ref, None, RB.CG, rho)
                row["U_UM"][str(rho)] = util_only(snap, t2, ref, true)
            row["cpu_s"] = time.process_time() - c0
            rows.append(row)
    rows.append({"seed": seed, "missing_eps": P["missing"], "excluded": False})
    return rows


def task_eps(R, seed, rho_star):
    rows = []
    snap0 = D.snapshot(R, seed, TAUS[0])
    grid = tuple(e for e in EPS_D if e != E_FIX)
    P = priors_dense(snap0.prior, seed, grid)
    if P is None:
        return [{"seed": seed, "excluded": True}]
    for tau in TAUS:
        snap = D.snapshot(R, seed, tau)
        run = unit_runner(seed, tau, snap, rows, False)
        for e in grid:
            if e not in P["ref"]:
                continue
            ref = P["ref"][e]
            run("eps", e, None, "CG-C", ref, None, RB.CG)
            run("eps", e, R_MAIN, "R-CG-C", ref, cands(P, e, R_MAIN), RB.CG)
            run("eps", e, None, "UM-CG-C", ref, None, RB.CG, F(rho_star[str(e)]))
    rows.append({"seed": seed, "priors_attempts": P["attempts"], "missing_eps": P["missing"], "excluded": False})
    return rows


# ------------------------------------------------------------------------------------------------ driver
def spent():
    tot = 0.0
    for job in ("radius", "diag", "calib", "eps", "smoke"):
        d = OUT / job
        if d.exists():
            for p in sorted(d.iterdir()):
                if p.name.startswith("cpu_w") and p.suffix == ".json":
                    tot += json.loads(p.read_text())["cpu_s"]
    return tot / 3600


def rho_table():
    """rho*(eps): frozen V43 values for the original eps points, V43-S calibration (results/calib_rho_dense.json)
    for the new ones."""
    t = dict(json.loads((V43 / "results" / "calib_rho.json").read_text())["rho_star"])
    p = HERE / "results" / "calib_rho_dense.json"
    if p.exists():
        for e, v in json.loads(p.read_text())["rho_star"].items():
            assert e not in t
            t[e] = v
    return t


def main():
    job, wid = sys.argv[1], int(sys.argv[2])
    lo, hi = {"radius": FORMAL, "diag": FORMAL, "calib": CALIB, "eps": FORMAL, "smoke": (708905, 708905)}[job]
    fn = {"radius": task_radius, "diag": task_diag, "calib": task_calib, "eps": task_eps}
    d = OUT / job
    (d / "claims").mkdir(parents=True, exist_ok=True)
    cpu_file = d / f"cpu_w{wid}.json"
    cpu0 = json.loads(cpu_file.read_text())["cpu_s"] if cpu_file.exists() else 0.0
    rho_star = rho_table()
    R = D.RV.v29_stack()
    for seed in range(lo, hi + 1):
        lim = EPS_STOP_H if job == "eps" else BUDGET_H
        if spent() >= lim:
            (d / "STOP").write_text(f"budget {lim} h reached at {time.ctime()}\n")
            break
        try:
            fd = os.open(d / "claims" / f"{seed}", os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
        except FileExistsError:
            continue
        c0 = time.process_time()
        if job == "smoke":
            rows = task_radius(R, seed, rho_star) + task_diag(R, seed, None)
        else:
            rows = fn[job](R, seed, rho_star)
        with open(d / f"units_w{wid}.jsonl", "a") as fh:
            for row in rows:
                fh.write(json.dumps(row) + "\n")
        cpu0 += time.process_time() - c0
        cpu_file.write_text(json.dumps({"cpu_s": cpu0}))
        (d / "claims" / f"{seed}.done").write_text("")
        print(job, seed, round(time.process_time() - c0, 1), flush=True)


if __name__ == "__main__":
    main()
