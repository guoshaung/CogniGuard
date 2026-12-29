"""V53 thin adapter around the v32 A1-J rule ("CogniGuard-RA", commit 39237331) -- no rule is rewritten.

  run_a1j(inst, lam)  -> trees   v32 r2_methods.run_stage2 path (kind "A1J", mode "fast") on the frozen v29 stack,
                                 asset cap C(theta_K = 3/4, lambda_K = lam); v25/v29 tree format.
  run_cgc(inst, lam)  -> trees   the same path with kind None (= original CogniGuard / CG-C), same cap.
  run_a1j_robust(snap, ref_prior, cand_priors, lam) -> (trees, recs, stats)
                                 the A1-J second stage plugged into the V43 RobustEngine (V41 engine).  First stage:
                                 RobustEngine's own menu/selection (certified under EVERY candidate prior).  Second
                                 stage: the v32 problem (same objective ½·Ē_K + ½·Ē_P under the reference prior, same
                                 per-step guards, U >= U*) solved by the verbatim v32 helpers on the robust option LP
                                 (reference rows + every candidate prior's rows), and the replacement is accepted only
                                 if RobustEngine.certify passes (reference AND every candidate prior).
                                 Only the stage-2 driver and the two risk-unit builders are ported to V41 objects
                                 (they read the same quantities: km2 groups, value sets, p0, privacy threshold).
inst: a v29 EduJoint instance (run_v29.make_instance) or a V49 real-program instance (gen_v49.instance(...)[0]).
"""
from __future__ import annotations

import contextlib
import sys
from collections import defaultdict
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (HERE / "v32src", ROOT / "experiments" / "v29_cgc" / "cgc", ROOT / "experiments" / "v29_cgc", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import run_v29 as R29  # noqa: E402  (frozen v29 stack; puts cgc_algo / near_certainty on the path)
import r2_methods as M  # noqa: E402  (v32 verbatim copy, or the byte-identical V49 copy if that was imported first)

_src = Path(M.__file__).resolve()
if _src.parent != (HERE / "v32src").resolve():   # another copy is cached under the same name: must be identical code
    assert _src.read_text().split("\n", 1)[1] == (HERE / "v32src" / "r2_methods.py").read_text().split("\n", 1)[1], _src

CG, A, FA, EV, RP, NC = R29.CG, R29.A, R29.CG.FA, R29.EV, R29.RP, R29.NC
THETA = F(3, 4)
LAMS = (F(2), F(5, 2), F(3), F(4), F(5))


def policy(lam):
    return CG.Policy("C", THETA, F(lam))


def _run(inst, kind, lam):
    """v32 formal_run.run_tree without the dual-certificate wrapper: CG.using(policy) + FA.build_rec + M.make_chooser."""
    cfg = M.cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)
    with CG.using(policy(lam), CG.Stats()):
        trees, recs = FA.build_rec(ctx, inst.seq, cfg, M.make_chooser(ctx, cfg, kind, st, "fast"), FA.FStats())
    return trees, recs, dict(st)


def run_a1j(inst, lam, full=False):
    out = _run(inst, "A1J", lam)
    return out if full else out[0]


def run_cgc(inst, lam, full=False):
    out = _run(inst, None, lam)
    return out if full else out[0]


def metrics(inst, trees):
    """frozen evaluators (v29 EV + v28 NC), keys as in v32 formal_run.metrics / V49 run_v49.metrics."""
    Ut, cov = EV.task_judge(inst, trees)
    ev = EV.evaluate(inst, trees, A, RP, Ut)
    ev2 = EV.evaluate_v2(inst, trees, A, RP, Ut)
    nm = NC.unit_metrics(inst, trees, A)
    f = lambda v: None if v is None else float(v)  # noqa: E731
    return {"SU_task": f(ev.get("SU_task")), "refuse": f(ev.get("refuse")),
            **{k: f(ev2.get(k)) for k in ("R_exact", "R_C0.75x3:viol", "PVR")},
            **{k: f(nm.get(k)) for k in ("bgT_post", "bgT_prior", "bgS_post", "bgS_prior")}}


# ================================================================================================ robust (V41/V43)
from experiments.v41_core_engine.engine.engine import Engine, Policy as P41, ORDER  # noqa: E402
from experiments.v41_core_engine.engine.lp import to_mech  # noqa: E402
from experiments.v43_robust_prior import robust as RB  # noqa: E402


def policy41(lam):
    return P41("C", THETA, F(lam), True, None, True)


def k_units_v41(eng, L):
    """M.k_units on V41 objects (policy cap, value sets, p0 of the initial authorised cell)."""
    pol, inst = eng.policy, eng.inst
    units = []
    for c, ik, wy, pre, _ in L["groups"]:
        Mg = sum(wy.values())
        bytid = defaultdict(list)
        for tid, v, Yv in inst.vsets():
            m = sum((w for y, w in wy.items() if y in Yv), F(0))
            if m == 0:
                continue
            p0 = inst.p0_of(c, ik, Yv)
            cap = pol.cap(p0) if 0 < p0 < 1 else F(1)
            bytid[tid].append((Yv, m, min(cap, F(1))))
        for tid, lst in bytid.items():
            V0 = max(m for _, m, _ in lst) / Mg
            B = max(b for _, _, b in lst)
            if B <= V0:
                continue
            units.append({"side": "K", "pair": (c, tid), "Mg": Mg, "V0": V0, "B": B,
                          "sets": [(Yv, wy) for Yv, _, _ in lst]})
    return units


def p_units_v41(eng, L):
    """M.p_units on V41 objects (threshold max(tau, V1(b)))."""
    inst = eng.inst
    units = []
    for c, b in L["cons"]:
        Mg = sum(b.values())
        thr = max(inst.tau, Engine.V1(b, inst.sec))
        ms = defaultdict(F)
        for y, w in b.items():
            ms[inst.sec[y]] += w
        V0 = max(ms.values()) / Mg
        if thr <= V0:
            continue
        units.append({"side": "P", "pair": (c,), "Mg": Mg, "V0": V0, "B": thr,
                      "sets": [(frozenset(y for y in b if inst.sec[y] == s), b) for s in ms]})
    return units


@contextlib.contextmanager
def _v41_units():
    old = M.k_units, M.p_units
    M.k_units, M.p_units = k_units_v41, p_units_v41
    try:
        yield
    finally:
        M.k_units, M.p_units = old


def stage2_v41(eng, G, ti, best, st, kind="A1J"):
    """M.stage2 (mode "fast", FAULT None) with the option LP / certification / value taken from the V41 engine `eng`
    (for RobustEngine: robust LP rows and certification under every candidate prior).  Returns item or None."""
    if best[0] == "X" or best[3] == 0:
        st["s2_skip_X_or_zero"] += 1
        return None
    inst = eng.inst
    r, opts = inst.types[ti]
    u = opts[best[1]]
    base = inst.agg(G)
    cons = inst.priv_constraints(G, r)
    groups = inst.km2_groups(G, r)
    problem, idx, allowed, xs, cap_cons = eng.build_problem(G, ti, option_u=u, base=base, cons=cons, groups=groups,
                                                            useP=True, useK=True, v2=True)
    L = {"r": r, "cons": cons, "groups": groups, "allowed": allowed, "xs": xs, "idx": idx, "c": problem.c,
         "A_eq": problem.eq_rows, "A_ub": problem.ub_rows, "n": problem.n,
         "outs": sorted({o for y in xs for o in allowed[y]}, key=repr), "_base": base}
    if not M.in_option(L, best[4]):
        st["s2_skip_not_option"] += 1
        return None
    ax = M.x_of(L, best[4])
    Ustar = sum((L["c"][j] * ax[j] for j in range(L["n"])), F(0))
    with _v41_units():
        blocks, guards, lb, info = M.build_problem(eng, L, kind, ax)
    if not blocks:
        st["s2_skip_noblocks"] += 1
        return None
    obj0 = M.objective(blocks, ax)
    if lb is not None and obj0 <= lb:
        st["s2_skip_lb"] += 1
        return None
    x, how = None, None
    try:
        res = M.float_stage2(L, blocks, guards, Ustar, None)
    except Exception:  # noqa: BLE001
        res = None
    if res is not None and res.status == 0:
        try:
            x = M.recover(L, blocks, res, Ustar)
        except Exception:  # noqa: BLE001
            x = None
        how = "recover"
        if x is not None and M.check_exact(L, x, Ustar, guards, blocks) is not None:
            st["s2_recover_fail_" + M.check_exact(L, x, Ustar, guards, blocks)] += 1
            x = None
        if x is None:
            supp = {j for j in range(L["n"]) if res.x[j] > M.TOL} | {j for j in range(L["n"]) if ax[j]}
            x = M.exact_restricted(L, blocks, guards, Ustar, supp, None)
            how = "exact_restricted"
    else:
        st["s2_float_fail"] += 1
    if x is not None and M.check_exact(L, x, Ustar, guards, blocks) is not None:
        st["s2_exactcheck_fail"] += 1
        x = None
    got = None
    if x is not None:
        mech = to_mech(x, idx, allowed)
        ok, why, ex, cert = eng.certify(None, cons, groups, cap_cons, mech, True, True, True)
        got = (mech, ex, cert) if ok else None
        if not ok:
            st["s2_cert_reject_" + str(why)] += 1
    if got is None:
        st["s2_keep_astar"] += 1
        return None
    obj1 = M.objective(blocks, x)
    if obj1 >= obj0:
        st["s2_noimprove"] += 1
        return None
    mech, ex, cert = got
    val = eng.value(base, cert, eng.U_eta)
    assert val >= best[3], (val, best[3])
    st["s2_used_" + how] += 1
    st["s2_gain"] += float(obj0 - obj1)
    return ("LP2", best[1], best[2], val, cert, best[5], ex)


class _A1JMixin:
    """menu(): after the base menu (and, for RobustEngine, while its candidate context is still set) select a* with
    the V41 IMMEDIATE key and run the second stage; choose() returns the stored replacement if any."""
    s2 = None

    def menu(self, G, ti):
        items = super().menu(G, ti)
        best = min(items, key=lambda it: (-it[3], ORDER[it[0]], it[1]))
        self.s2["decisions"] += 1
        self._pick = (best, stage2_v41(self, G, ti, best, self.s2))
        return items

    def choose(self, G, ti):
        it = super().choose(G, ti)
        best, alt = self._pick
        assert it is best
        return alt if alt is not None else it


class A1JExec(_A1JMixin, RB.ExecEngine):
    pass


class A1JRobust(RB.RobustEngine, _A1JMixin, RB.ExecEngine):
    pass


assert A1JRobust.__mro__[1:4] == (RB.RobustEngine, _A1JMixin, RB.ExecEngine)


def run_a1j_robust(snap, ref_prior, cand_priors, lam, a1j=True):
    """robust A1-J (a1j=False: plain robust CG-C with the same cap, = RB.plan for lam = 3).  cand_priors None/[]:
    reference prior only (V41 engine)."""
    base = replace(snap, prior=tuple(F(x) for x in ref_prior))
    pol = policy41(lam)
    if not a1j:
        eng = (RB.RobustEngine(base, cand_priors, pol, RB.cfg()) if cand_priors else RB.ExecEngine(base, pol, RB.cfg()))
    else:
        eng = A1JRobust(base, cand_priors, pol, RB.cfg()) if cand_priors else A1JExec(base, pol, RB.cfg())
        eng.s2 = defaultdict(float)
    trees, recs = eng.build()
    st = {"n_decisions": eng.st.n_decisions, "n_cert_fail": dict(eng.st.n_cert_fail),
          "rob_rows": getattr(eng, "rob_rows", 0), "n_cands_extra": len(getattr(eng, "cands", [])),
          "stage2": dict(getattr(eng, "s2", None) or {})}
    return trees, recs, st
