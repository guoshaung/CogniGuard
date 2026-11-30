"""Pre-run checks for deviation D1."""
import random
from fractions import Fraction

from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1

SEED = 300003


def _ctx(seed=SEED, e=0):
    inst = md.make(seed, 3, 2)
    tau = [t for t in ma.TAUS if not any(ma.AB.vmax(inst["T"], b) > t - 1e-9 for b in inst["beta0"].values())][0]
    srng = random.Random(f"dual/seq/{seed}/{e}")
    seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
    return inst, ma_d1.Ctx(inst, tau, seq)


def test_exact_row_is_a_distribution():
    r = ma_d1.exact_row({("X",): 0.7, ("D", 0): 0.3 - 1e-17, ("D", 1): 3e-13})
    assert ("D", 1) not in r and sum(r.values()) == 1 and all(p >= 0 for p in r.values())


def test_certificate_rejects_each_failure_type():
    inst, ctx = _ctx()
    T = inst["T"]
    G = list(ctx.group([((y, ()), float(T.prior[y])) for y in ctx.Y], (ctx.reqs[0],)).values())[0]
    ex = {nd: Fraction(w) for nd, w in G}
    i, ti = ctx.reqs[0], ctx.seq[0]
    grp = ma_d1.groups_for(ctx, G, i)
    cons_ex = [(c, ma_d1.agg_ex(g, ex)) for c, g in grp]
    base = list(ma.agg(G))
    u = ctx.types[ti][0]
    cm = ma.AB.coarse_map(T, u, base)
    X = {y: {("X",): 1.0} for y in base}
    assert ma_d1.certify(ctx, ("X", -1, None, 0, X, i), cons_ex, False, base, None) is None
    y0 = base[0]
    # 1e-13 leak of a legal degrade output on ONE world: posterior 1 for that branch
    leak = {y: dict(X[y]) for y in base}
    leak[y0] = {("X",): 1 - 1e-13, ("D", cm[ma.AB.val(T, u, y0)]): 1e-13}
    assert ma_d1.certify(ctx, ("R", 0, u, 0, leak, i), cons_ex, True, base, u) in ("posterior", "row sum")
    bad_sum = {y: dict(X[y]) for y in base}
    bad_sum[y0] = {("X",): 0.9}
    assert ma_d1.certify(ctx, ("R", 0, u, 0, bad_sum, i), cons_ex, True, base, u) == "row sum"
    rel = {y: {("R", ma.AB.val(T, u, y)): 1.0} for y in base}
    assert ma_d1.certify(ctx, ("R", 0, u, 0, rel, i), cons_ex, False, base, u) == "illegal R / CAIC"


def test_policy_measurable_and_exact_audit_clean_on_dry():
    inst, ctx = _ctx()
    ref = None
    others = [y for y in ctx.Y if y != inst["x"]][:2]
    for xx in [inst["x"]] + others:
        c2 = ma_d1.Ctx(inst, ctx.tau, ctx.seq)
        trees, exs, dec, _ = ma_d1.build(c2, "OPD_UNI", xx)
        sig = [sorted((k, v[0], v[2]) for k, v in d.items()) for d in dec]
        ref = ref or sig
        assert sig == ref
        aud, comb = ma_d1.audit_exact(c2, trees, exs, xx)
        assert all(v["viol"] == 0 for v in aud.values()) and comb["viol"] == 0
        # exact and float trees have the same support
        for tr, e in zip(trees, exs):
            assert {nd for nd, _ in tr} == set(e) and all(p > 0 for p in e.values())


def test_exact_audit_detects_coalition_leak():
    inst, ctx = _ctx()
    c2 = ma_d1.Ctx(inst, ctx.tau, ctx.seq, ("i_only",))
    found = 0
    for e in range(ma.E):
        srng = random.Random(f"dual/seq/{SEED}/{e}")
        c2.reset_seq([srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)])
        trees, exs, _, _ = ma_d1.build(c2, "I_ONLY_IMM", inst["x"])
        aud, _ = ma_d1.audit_exact(c2, trees, exs, inst["x"])
        found += sum(v["viol"] for v in aud.values())
    assert found > 0
