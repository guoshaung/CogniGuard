"""Development checks for EDU-P1 (dev seeds only; formal seeds are never touched here).

Run from the worktree root:
  PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 <venv>/python -m pytest -q experiments/v21_edu_p1/test_edu.py
"""
import random
from fractions import Fraction

import pytest

from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1
from experiments.v21_edu_p1 import edu_assets as EA
from experiments.v21_edu_p1 import edu_core as EC

D1_DRY = (300003, 300007, 300011)        # frozen D1 dry seeds (not EDU seeds)
DEV = range(900000, 900006)              # EDU dev seeds; formal seeds are disjoint (see PREREG)


def _d1_ctxs(seed, tau, e, flags=()):
    inst = md.make(seed, 3, 2)
    srng = random.Random(f"dual/seq/{seed}/{e}")
    seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
    return inst, seq, ma_d1.Ctx(inst, tau, seq, flags), EC.EduCtx(inst, tau, seq, flags, audit_x1=False)


def _taus(inst):
    return [t for t in ma.TAUS if not any(ma.AB.vmax(inst["T"], b) > t - 1e-9 for b in inst["beta0"].values())]


@pytest.mark.parametrize("seed", D1_DRY)
def test_regression_reproduces_frozen_ma_d1(seed):
    """All extensions off: EDU build == frozen ma_d1.build (exact channel), audit == frozen audit_exact."""
    inst = md.make(seed, 3, 2)
    for tau in _taus(inst):
        for frozen_arm, arm, flags in (("IMMEDIATE", "IMM", ()), ("OPD_UNI", "OPD", ()),
                                       ("NO_COMB_IMM", "PROB_ONLY", ("no_comb",)),
                                       ("I_ONLY_IMM", "IMM", ("i_only",))):
            for e in (0, 5):
                _, seq, c0, c1 = _d1_ctxs(seed, tau, e, flags)
                t0, x0, _, _ = ma_d1.build(c0, frozen_arm, inst["x"])
                t1, x1 = EC.build_x(c1, arm)
                assert x0 == x1, (seed, tau, frozen_arm, e)
                a0, comb0 = ma_d1.audit_exact(c0, t0, x0, inst["x"])
                a1, comb1 = ma_d1.audit_exact(c1, t1, x1, inst["x"])
                assert a0 == a1 and comb0 == comb1
                mine = EC.audit_x(c1, t1, x1, ["protected"] * len(inst["types"]), 0)
                assert mine["viol_branches"] == sum(v["viol"] for v in a0.values())
                assert (mine["p_comb_leak"] > 0) == (comb0["viol"] > 0)
                assert ma_d1.true_utility_exact(c0, x0, inst["x"]) == ma_d1.true_utility_exact(c1, x1, inst["x"])


@pytest.mark.parametrize("seed,branches,util", [(200357, 3, 0.8), (200397, 2, 0.7583333333333333)])
def test_act_gate_reproduces_v20_probe(seed, branches, util):
    """Known result: v20 ACT_COMB_IMM_D1 on frozen D1 (tau = 0.5): 3 and 2 violating branches, same utility."""
    inst = md.make(seed, 3, 2)
    tot, us = 0, []
    for e in range(ma.E):
        _, seq, _, c1 = _d1_ctxs(seed, 0.5, e)
        t1, x1 = EC.build_x(c1, "ACT_IMM")
        a, _ = ma_d1.audit_exact(c1, t1, x1, inst["x"])
        tot += sum(v["viol"] for v in a.values())
        us.append(ma_d1.true_utility_exact(c1, x1, inst["x"]))
    assert tot == branches
    assert abs(sum(us) / ma.E - util) < 1e-12


def _run(inst, arm, tau):
    ctx = EC.EduCtx(inst, tau, list(range(len(inst["types"]))), EC.ARM_FLAGS[arm])
    trees, exs = EC.build_x(ctx, arm)
    return ctx, trees, exs, EC.audit_x(ctx, trees, exs, inst["labels"], inst["sens"])


@pytest.mark.parametrize("seed", DEV)
def test_generator_structure_and_determinism(seed):
    for scn in EA.SCENARIOS:
        a, b = EA.make_instance(scn, seed), EA.make_instance(scn, seed)
        assert EA.check_instance(a)
        assert a["meta"]["requests"] == b["meta"]["requests"] and a["W"] == b["W"]


def test_x1_informative_degrade_counts_as_holding():
    """Binary pass/fail: without X1 the frozen menu degrades g1b after g1a and the coalition reconstructs theta1."""
    inst = EA.make_instance("E1", 900001)
    _, _, _, a_x1 = _run(inst, "IMM", 0.75)
    _, _, _, a_no = _run(inst, "IMM_NOX1", 0.75)
    assert a_x1["p_comb_leak"] == 0 and a_no["p_comb_leak"] > 0


def test_x4_value_dependent_holding():
    inst = EA.make_instance("E4", 900002)
    ctx, trees, exs, _ = _run(inst, "B0", 0.75)
    g1 = inst["meta"]["units"].index("g1fC")
    for nd in exs[1]:
        o = nd[1][0][1]
        assert (g1 in ctx.holdings(nd, (2,))) == (o[1] != "P")


def test_e4_exempts_data_subject_and_audit_detects_gate_leak():
    inst = EA.make_instance("E4", 900003)
    assert all(2 not in c for c in inst["pviews"]) and len(inst["views"]) == 6
    _, _, _, b3 = _run(inst, "B3", 0.75)
    _, _, _, imm = _run(inst, "IMM", 0.75)
    _, _, _, b0 = _run(inst, "B0", 0.75)
    assert b3["p_inf_viol"] > 0 and b3["dil"] > 0          # refusal reveals C's failure
    assert imm["p_inf_viol"] == 0 and imm["p_comb_leak"] == 0
    assert b0["p_comb_leak"] > 0 and b0["dil"] == 0


@pytest.mark.parametrize("seed", DEV)
def test_joint_arms_are_safe_on_dev(seed):
    for scn in EA.SCENARIOS:
        inst = EA.make_instance(scn, seed)
        for tau in (0.5, 0.75):
            for arm in ("IMM", "OPD", "SEQ_CP"):
                _, _, _, a = _run(inst, arm, tau)
                assert a["p_comb_leak"] == 0 and a["p_inf_viol"] == 0 and a["viol_branches"] == 0


def test_literal_reading_on_b0_equals_policy():
    """With deterministic always-release, literal and policy readings coincide."""
    for scn in ("E2", "E3"):
        _, _, _, a = _run(EA.make_instance(scn, 900004), "B0", 0.75)
        assert abs(a["dil"]) < 1e-12


def test_sens_instances_from_oulad():
    j = EA.oulad_joint()
    assert len(j) >= 20
    cfg = sorted(j)[0]
    for v in ("SKEW", "UNIF"):
        inst = EA.sens_instance(cfg, j[cfg], v)
        T = inst["T"]
        p1 = sum(float(T.prior[y]) for y in range(len(T.prior)) if T.sidx[y] == inst["sens"])
        if v == "UNIF":
            assert abs(p1 - 0.5) < 1e-12
        else:
            n = sum(j[cfg].values())
            assert abs(p1 - sum(c for k, c in j[cfg].items() if k[0] == 1) / n) < 1e-12


def test_seq_cp_independent_gate_matches_menu_gate():
    """Stage-C gate of SEQ_CP (separate code) agrees with the value-aware comb_ok on every info set (dev)."""
    for scn in ("E1", "E3", "E4"):
        inst = EA.make_instance(scn, 900005)
        ctx, trees, exs, _ = _run(inst, "IMM", 0.75)
        for t, tree in enumerate(trees[:-1]):
            i = ctx.reqs[t]
            for G in ctx.group(tree, (i,)).values():
                u = ctx.types[ctx.seq[t]][0]
                assert EC.seq_comb_gate(ctx, G, i, u) == ctx.comb_ok(G, i, u)
