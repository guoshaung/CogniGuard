"""V53 tests (CPU only).  Run from the worktree root:
    PYTHONPATH=. V49_BANK=<bank_v49.json> python -B -m pytest -q experiments/v53_joint_improve/test_a1j.py
(V49 tests are skipped when V49_BANK is not set.)"""
from __future__ import annotations

import os
import sys
from collections import defaultdict
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v53_joint_improve import a1j as J  # noqa: E402

EDU = [(s, t) for s in range(680220, 680225) for t in (F(1, 2), F(3, 4))]      # 10 EduJoint dev instances
need_bank = pytest.mark.skipif(not os.environ.get("V49_BANK"), reason="V49_BANK not set")


def _s(trees):
    return [{k: str(v) for k, v in t.items()} for t in trees]


@pytest.mark.parametrize("seed,tau", EDU)
def test_cgc_lam3_equals_v29(seed, tau):
    inst = J.R29.make_instance("A", seed, tau, True)
    ref = J.R29.run_arm(inst, "CG-C")[1]["trees"]
    assert _s(J.run_cgc(inst, 3)) == _s(ref)


@pytest.mark.parametrize("seed,tau", EDU[:2])
def test_a1j_safety(seed, tau):
    inst = J.R29.make_instance("A", seed, tau, True)
    for lam in (F(2), F(3)):
        m = J.metrics(inst, J.run_a1j(inst, lam))
        assert m["R_exact"] == 0 and m["PVR"] == 0 and m["R_C0.75x3:viol"] == 0, m


def _v49_unit(q=1, k=1, tau=F(1, 2)):
    sys.path.insert(0, str(ROOT / "experiments" / "v49_real_programs"))
    import run_v49 as R1
    import run_v49b as RB2
    import gen_v49 as GV
    from experiments.v41_core_engine.engine.adapters import snapshot_from_old
    i = RB2.strata(q, "dev")[0][k][0]
    inst, a, dr, worlds = GV.instance(q, i, layer="v49b-dev", tau=tau)
    snap = snapshot_from_old(inst, name="t")
    n = len(snap.prior)
    refv = R1.vec(n, worlds, R1.class_dist(a, dr, "train")[0])
    _, cl = R1.candidates(a, dr, worlds, 5, F(1, 10), q, i)
    return inst, snap, refv, [refv] + [R1.vec(n, worlds, c) for c in cl]


@need_bank
@pytest.mark.parametrize("q,k", [(1, 0), (1, 1), (2, 0)])
def test_robust_a1j_zero_excess_all_candidates(q, k):
    inst, snap, refv, cp = _v49_unit(q, k)
    trees, _, st = J.run_a1j_robust(snap, refv, cp, 3)
    for p in cp:
        aud = J.RB.audit(replace(snap, prior=p), J.RB.reweight(trees, refv, p), J.RB.CG)
        assert aud["cap_max_excess"] <= 0 and aud["priv_max_excess"] <= 0 and aud["joint_mass_gt_0.0"] == 0, aud
    # robust CG-C path of the adapter equals the frozen RB.plan
    ref, _, _ = J.RB.plan(snap, refv, cp, J.RB.CG)
    assert _s(J.run_a1j_robust(snap, refv, cp, 3, a1j=False)[0]) == _s(ref)


@need_bank
def test_v41_port_objective_matches_v32_builder():
    """at every decision of the V41-port A1-J run, the v32 stage-2 objective built on v29 objects and the ported
    builder on V41 objects give the same value for the executed channel (same rows, same units)."""
    inst, snap, refv, _ = _v49_unit(1, 1)
    trees, recs, _ = J.run_a1j_robust(snap, refv, None, 3)
    M, CG, A, FA = J.M, J.CG, J.A, J.FA
    cfg = M.cfg_main()
    checked = 0
    for d in recs:
        if d["kind"] not in ("LP", "LP2"):
            continue
        t, ti = d["t"], inst.seq[d["t"]]
        r = inst.I.types[ti][0]
        G = {nd: w for nd, w in trees[t].items() if w and snap.view_key((r,), nd[0], nd[1]) == d["key"]}
        with CG.using(J.policy(3), CG.Stats()):
            ctx = A.Ctx(inst)
            L = M.option_lp(ctx, G, ti, cfg, d["oi"])
            L["_base"] = inst.I.agg(G)
            x = M.x_of(L, d["chan"])
            b1, _, lb1, _ = M.build_problem(ctx, L, "A1J", x)
            o1 = M.objective(b1, x)
        eng = J.A1JExec(snap, J.policy41(3), J.RB.cfg())
        eng.s2 = defaultdict(float)
        u = inst.I.types[ti][1][d["oi"]]
        base, cons, groups = snap.agg(G), snap.priv_constraints(G, r), snap.km2_groups(G, r)
        pr, idx, allowed, xs, _ = eng.build_problem(G, ti, option_u=u, base=base, cons=cons, groups=groups)
        L2 = {"r": r, "cons": cons, "groups": groups, "allowed": allowed, "xs": xs, "idx": idx, "c": pr.c,
              "A_eq": pr.eq_rows, "A_ub": pr.ub_rows, "n": pr.n,
              "outs": sorted({o for y in xs for o in allowed[y]}, key=repr), "_base": base}
        x2 = M.x_of(L2, d["chan"])
        with J._v41_units():
            b2, _, lb2, _ = M.build_problem(eng, L2, "A1J", x2)
        assert M.objective(b2, x2) == o1 and lb1 == lb2 and len(b1) == len(b2)
        checked += 1
    assert checked >= 2
