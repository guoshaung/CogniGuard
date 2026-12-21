"""Regression tests of the exact dual certificate (dual_cert.py).  Run: python test_dual_cert.py"""
from fractions import Fraction as F

from common import CG, A  # noqa: F401  (path setup for algos_fast)
import dual_cert as D

Z = F(0)


def toy():
    """min t  s.t.  x1 - t <= 0, x2 - t <= 0, x1 + x2 = 1, x >= 0  -> optimum t = 1/2 at x = (1/2, 1/2)."""
    return D.LP(3, {2: F(1)}, [({0: F(1), 2: F(-1)}, Z), ({1: F(1), 2: F(-1)}, Z)], [({0: F(1), 1: F(1)}, F(1))])


def degenerate():
    """min t s.t. x1 - t <= 0, x1 + x2 + x3 = 1  -> optimal face x1 = 0 (x2, x3 arbitrary), t = 0."""
    return D.LP(4, {3: F(1)}, [({0: F(1), 3: F(-1)}, Z)], [({0: F(1), 1: F(1), 2: F(1)}, F(1))])


def test_correct_certificate():
    lp = toy()
    v = [F(1, 2), F(1, 2), F(1, 2)]
    ok, why, P, Dv = D.check_certificate(lp, v, [F(1, 2), F(1, 2)], [F(1, 2)])
    assert ok and P == Dv == F(1, 2), (why, P, Dv)
    ok2, det = D.certify(lp, v)
    assert ok2, det


def test_wrong_certificate_rejected():
    lp = toy()
    v = [F(1, 2), F(1, 2), F(1, 2)]
    assert not D.check_certificate(lp, v, [F(1), F(0)], [F(1, 2)])[0]          # reduced cost of x2 < 0
    assert not D.check_certificate(lp, v, [F(1, 2), F(1, 2)], [F(1, 3)])[0]    # duality gap


def test_objective_perturbation_rejected():
    lp = toy()
    v = [F(2, 3), F(1, 3), F(2, 3)]                                            # feasible, suboptimal (t = 2/3)
    ok, why, P, Dv = D.check_certificate(lp, v, [F(1, 2), F(1, 2)], [F(1, 2)])
    assert not ok and why == "duality_gap", why
    assert not D.certify(lp, v)[0]


def test_omitted_constraint_rejected():
    """a certificate built on an LP missing a row does not validate the point on the full LP."""
    full = toy()
    partial = D.LP(3, {2: F(1)}, [full.ub[0]], full.eq)                       # row x2 - t <= 0 omitted
    v = [Z, F(1), Z]                                                            # optimal for partial (t = 0)
    ok_p, _ = D.certify(partial, v)
    assert ok_p
    ok, why, _, _ = D.check_certificate(full, v, [F(1)] + [Z], [Z])
    assert not ok and why.startswith("primal"), why
    assert not D.certify(full, v)[0]


def test_wrong_dual_sign_rejected():
    lp = toy()
    v = [F(1, 2), F(1, 2), F(1, 2)]
    ok, why, _, _ = D.check_certificate(lp, v, [F(-1, 2), F(3, 2)], [F(1, 2)])
    assert not ok and why == "lam_negative", why


def test_degenerate_face():
    lp = degenerate()
    for v in ([Z, F(1), Z, Z], [Z, F(1, 3), F(2, 3), Z], [Z, Z, F(1), Z]):    # every optimal point certified
        assert D.certify(lp, v)[0], v
    assert not D.certify(lp, [F(1, 4), F(3, 4), Z, F(1, 4)])[0]              # suboptimal point rejected


def test_real_stage2_lp():
    """a real A1-J stage-2 LP from a registered dev instance: the fast choice is certified, a* (if different and
    worse) is rejected, and a corrupted dual is rejected."""
    import gen32
    import r2_methods as M
    found = []
    orig = M.stage2

    def spy(ctx, G, ti, cfg, best, kind, st, mode="fast"):
        alt = orig(ctx, G, ti, cfg, best, kind, st, mode)
        if alt is not None and not found:
            L = M.option_lp(ctx, G, ti, cfg, best[1])
            L["_base"] = ctx.I.agg(G)
            ax = M.x_of(L, best[4])
            Ustar = sum((L["c"][j] * ax[j] for j in range(L["n"])), Z)
            blocks, guards, lb, info = M.build_problem(ctx, L, kind, ax)
            lp = D.stage2_lp(L, blocks, guards, Ustar, info.get("zmax"))
            v1 = D.complete_point(L, blocks, info.get("zmax"), M.x_of(L, alt[4]))
            v0 = D.complete_point(L, blocks, info.get("zmax"), ax)
            found.append((lp, v0, v1))
        return alt
    M.stage2 = spy
    try:
        M.run_stage2(gen32.make(0, 0), "A1J", "fast")
    finally:
        M.stage2 = orig
    lp, v0, v1 = found[0]
    ok, det = D.certify(lp, v1)
    assert ok, det
    assert lp.obj(v0) > lp.obj(v1)
    assert not D.certify(lp, v0)[0]                                             # a* is strictly worse
    lam_f, mu_f, _ = D.float_duals(lp)
    lam, mu = D.build_certificate(lp, v1, lam_f, mu_f)
    if D.check_certificate(lp, v1, lam, mu)[0]:
        bad = list(mu)
        bad[0] += F(1, 1000)
        assert not D.check_certificate(lp, v1, lam, bad)[0]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)}/{len(tests)} passed")
