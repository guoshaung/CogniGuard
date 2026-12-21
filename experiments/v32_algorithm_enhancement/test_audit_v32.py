"""Permanent regression tests of the revised audit (audit_v32.py).  Run: python test_audit_v32.py"""
from fractions import Fraction as F

import audit_v32 as AU

R = "r"


def six_world(prior=True, assets=True):
    Y = [f"y{i}" for i in range(1, 7)]
    T = {y: "a" for y in Y[:4]}
    T.update({"y5": "b", "y6": "c"})
    return AU.Registration(
        worlds=Y, prior={y: F(1, 6) for y in Y} if prior else None, recipients=[R], k_K=1, k_P=1,
        init_obs={R: {y: 0 for y in Y}}, assets={"T": T} if assets else None,
        witnesses=[frozenset({"u_full"})],         # u alone is not a determination witness of T
        secret=None)


def u_release(t, y, h):
    return {("u", 1 if y == "y6" else 0): F(1)}


def u_safe(t, y, h):
    return {("u", 0 if y in ("y1", "y2", "y5") else 1): F(1)}


def step(out, status="D+", pid="cg-c@v29"):
    return AU.Step(R, "u", out, status, pid)


def test_T1_six_world_counterexample():
    """the paper's Algorithm S1 returns PASS; the revised CG audit returns VIOLATION (q(a) = 4/5 > b = 3/4)."""
    reg = six_world()
    steps = [step(("u", 0))]
    pol = AU.Policy(u_release)
    old = AU.legacy_audit(reg, steps, pol)
    new = AU.audit(reg, steps, pol)
    assert old.verdict == AU.PASS, old
    assert new.verdict == AU.VIOL and new.per_condition["CAP"] == AU.VIOL, new
    assert new.per_condition["EPI"] == AU.PASS and new.per_condition["PRV"] == AU.PASS, new


def test_T2_missing_prior_is_not_pass():
    """without the registered prior the cap cannot be computed: never a CG PASS."""
    reg = six_world(prior=False)
    new = AU.audit(reg, [step(("u", 0))], AU.Policy(u_release))
    assert new.verdict == AU.INSUF and new.per_condition["CAP"] == AU.INSUF, new
    reg2 = six_world(assets=False)
    new2 = AU.audit(reg2, [step(("u", 0))], AU.Policy(u_release))
    assert new2.verdict == AU.INSUF, new2


def test_T3_no_replay_is_not_pass():
    new = AU.audit(six_world(), [step(("u", 0))], None)
    assert new.verdict == AU.INSUF, new


def test_T4_compliant_policy_passes():
    reg = six_world()
    for out in (("u", 0), ("u", 1)):
        new = AU.audit(reg, [step(out)], AU.Policy(u_safe))
        assert new.verdict == AU.PASS, (out, new)


def test_T5_unknown_status_gives_insufficient():
    reg = six_world()
    new = AU.audit(reg, [step(("u", 0), "D?")], AU.Policy(u_release))
    assert new.verdict == AU.INSUF and new.per_condition["CAP"] == AU.INSUF, new
    new = AU.audit(reg, [step(("u", 0), "D-")], AU.Policy(u_release))
    assert new.verdict == AU.PASS, new


def test_T6_policy_mismatch_is_invalid():
    reg = six_world()
    new = AU.audit(reg, [step(("u", 0), pid="cg-c@v28")], AU.Policy(u_release))
    assert new.verdict == AU.INVALID, new
    new = AU.audit(reg, [step(("u", 0))], AU.Policy(u_release, policy_id="other"))
    assert new.verdict == AU.INVALID, new
    new = AU.audit(reg, [step(("u", 7))], AU.Policy(u_release))       # output impossible under the policy
    assert new.verdict == AU.INVALID, new


def test_T7_cap_not_monotone_two_point_would_pass():
    """asset version of Prop. S-nonmono: completions {}, {o1}, {o1,o2} comply, {o2} violates (q = 0.8 > 3/4)."""
    Y = ["v1", "v2", "v3"]
    reg = AU.Registration(worlds=Y, prior={y: F(1, 3) for y in Y}, recipients=[R], k_K=1, k_P=1,
                          init_obs={R: {y: 0 for y in Y}}, assets={"T": {y: y for y in Y}}, witnesses=[],
                          secret=None)
    p1 = {"v1": F(2, 9), "v2": F(1), "v3": F(1)}
    p2 = {"v1": F(1), "v2": F(1, 8), "v3": F(1, 8)}

    def ch(t, y, h):
        p = (p1 if t == 0 else p2)[y]
        return {("o", t, 1): p, ("o", t, 0): 1 - p}
    steps = [AU.Step(R, "u1", ("o", 0, 1), "D?"), AU.Step(R, "u2", ("o", 1, 1), "D?")]
    new = AU.audit(reg, steps, AU.Policy(ch))
    assert new.per_condition["CAP"] == AU.INSUF and new.verdict == AU.INSUF, new
    # the minimal and maximal completions both comply: a two-point rule would have returned PASS
    trees = AU.build_tree(reg, steps, AU.Policy(ch))
    assert AU.check_cap(reg, steps, trees, [False, False]) is True
    assert AU.check_cap(reg, steps, trees, [True, True]) is True
    assert AU.check_cap(reg, steps, trees, [False, True]) is False


def test_T8_epistemic_reconstruction_early_violation():
    """a confirmed release that pins T on the support (y6 -> c) is a VIOLATION from D+ alone."""
    reg = six_world()
    new = AU.audit(reg, [step(("u", 1))], AU.Policy(u_release))
    assert new.per_condition["EPI"] == AU.VIOL and new.verdict == AU.VIOL, new


def test_T9_privacy_condition():
    Y = ["s0", "s1"]
    reg = AU.Registration(worlds=Y, prior={y: F(1, 2) for y in Y}, recipients=[R], k_K=1, k_P=1,
                          init_obs={R: {y: 0 for y in Y}}, assets={}, witnesses=[], secret={"s0": 0, "s1": 1},
                          tau=F(3, 4))
    leak = AU.Policy(lambda t, y, h: {("o", y): F(1)})
    assert AU.audit(reg, [AU.Step(R, "u", ("o", "s0"), "D+")], leak).verdict == AU.VIOL
    noisy = AU.Policy(lambda t, y, h: {("o", 1): F(3, 4) if y == "s1" else F(1, 4),
                                       ("o", 0): F(1, 4) if y == "s1" else F(3, 4)})
    assert AU.audit(reg, [AU.Step(R, "u", ("o", 1), "D+")], noisy).verdict == AU.PASS


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)}/{len(tests)} passed")
