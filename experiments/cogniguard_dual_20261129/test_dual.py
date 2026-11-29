from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D


def instances(n=12):
    out = []
    for s in range(300100, 300100 + 40):
        g = D.make(s)
        if g:
            out.append(g)
        if len(out) == n:
            break
    return out


def test_k0_reconstruction_and_witnesses():
    for T, x, pi, types, q, W, held0 in instances():
        assert W and all(2 <= len(w) <= 3 for w in W)
        assert not any(w <= held0 for w in W)


def test_every_menu_item_satisfies_both_constraints():
    for T, x, pi, types, q, W, held0 in instances():
        for tau in D.TAUS:
            if AB.vmax(T, pi) > tau - 1e-9:
                continue
            ctx = D.Ctx(T, W, types, q, tau)
            thr = ctx.thr(pi)
            for ti in range(len(types)):
                for it in D.menu(ctx, pi, held0, ti):
                    br = D.branches(pi, held0, it)
                    assert abs(sum(p for p, _, _ in br) - 1) < 1e-6
                    for p, g, h in br:
                        assert AB.vmax(T, g) <= thr + 1e-7                     # probabilistic, every output
                        assert not any(w <= h for w in W)                    # combinatorial, every output
                    rmax, rsum = D.risk(ctx, pi, held0, it)
                    assert -1e-9 <= rmax <= 1 + 1e-9


def test_operator_choice_is_public():
    # choose() never sees the true world: the same (pi, held, task) gives the same item for any x in the support
    T, x, pi, types, q, W, held0 = instances(1)[0]
    ctx = D.Ctx(T, W, types, q, 0.5)
    a = D.choose("OPD_UNI", ctx, pi, held0, 0, 5, {})
    b = D.choose("OPD_UNI", ctx, pi, held0, 0, 5, {})
    assert a[:4] == b[:4]
