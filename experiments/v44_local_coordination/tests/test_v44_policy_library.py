"""Unit test for _policy_library(): >=3 local value/class categories and column deduplication."""
from __future__ import annotations

import unittest
from fractions import Fraction as F

from experiments.v41_core_engine.engine.instance import Instance
from experiments.v41_core_engine.engine.engine import Policy, Config
from experiments.v44_local_coordination.v44_methods import BaseLocalMenu


def three_class_setup():
    W = 3
    atoms = {("tgt", "T", v): frozenset([v]) for v in range(3)}
    inst = Instance(
        name="v44/test_three_classes",
        prior=tuple(F(1, W) for _ in range(W)),
        sec=(0, 1, 0),
        values={"u": (1, 2, 3)},
        classes={"u": (0, 1, 2)},
        types=((0, ("u",)),),
        K0={0: (0, 0, 0)},
        held0={0: frozenset()},
        views_comb=((0,),),
        views_prob=((0,),),
        tau=F(3, 4),
        beta=F(1, 2),
        atoms=atoms,
        witnesses=(),
        rules=(),
        targets=tuple((a[1], a[2], ys) for a, ys in atoms.items()),
        k_comb=1,
        k_prob=1,
    )
    roles = {"unit_to_role": {"u": "role"}, "roles": {"role": ["u"]}}
    return inst, roles


def legacy_library(inst, ti, base, cfg, policy):
    """Old buggy loop shape (first loop collects labels, second loop uses last c0)."""
    r, opts = inst.types[ti]
    dD = cfg.eta is None or cfg.eta <= inst.beta
    out = [(None, -1, {y: {("X",): F(1)} for y in base})]
    for oi, u in enumerate(opts):
        ocells = sorted({(inst.values[u][y], inst.classes[u][y]) for y in base}, key=repr)
        def mk(choice, c0=None):
            mech = {}
            for y in base:
                v, c = inst.values[u][y], inst.classes[u][y]
                if choice == "all_X": action = "X"
                elif choice == "all_R": action = "R"
                elif choice == "all_D": action = "D"
                elif choice == "R_one": action = "R" if (v, c) == c0 else "X"
                elif choice == "D_one": action = "D" if (v, c) == c0 else "X"
                elif choice == "R_except": action = "X" if (v, c) == c0 else "R"
                else: action = "X" if (v, c) == c0 else "D"
                if action == "R": mech[y] = {("R", u, inst.values[u][y]): F(1)}
                elif action == "D" and dD: mech[y] = {("D", u, inst.classes[u][y]): F(1)}
                else: mech[y] = {("X",): F(1)}
            return mech
        choices = ["all_X", "all_R"] + (["all_D"] if dD else [])
        for c0 in ocells:
            choices += ["R_one", "D_one", "R_except", "D_except"]
        for choice in choices:
            out.append((oi, u, mk(choice, c0)))  # c0 leaks from previous loop
    return out


def unique_count(policies, base):
    seen = set()
    for _, _, mech in policies:
        sig = tuple(sorted((y, tuple(sorted(((repr(o), str(p)) for o, p in d.items() if p))))
                           for y, d in mech.items() if d))
        seen.add(sig)
    return len(seen)


class TestPolicyLibrary(unittest.TestCase):
    def test_three_classes_bug_fixed_and_deduped(self):
        inst, roles = three_class_setup()
        policy = Policy("C", F(3, 4), F(3), True, None, True)
        cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified")
        eng = BaseLocalMenu(inst, policy, cfg, roles, coordinated=True)
        base = {y: inst.prior[y] for y in range(inst.W)}
        fixed = eng._policy_library(0, base)
        legacy = legacy_library(inst, 0, base, cfg, policy)
        self.assertEqual(unique_count(legacy, base), 7)   # 3 all-* + 4 one-c0 policies (last c0 only)
        self.assertEqual(unique_count(fixed, base), 15)   # 3 all-* + 4*3 per-cell policies
        self.assertEqual(len(fixed), unique_count(fixed, base))
        # every fixed policy is distinct and covers each local class
        self.assertEqual(len({p[2][0].get(("R", "u", 1)) is not None for p in fixed}), 2)

    def test_duplicate_policies_deduplicated(self):
        inst, roles = three_class_setup()
        # merge two classes: only 2 distinct (value,class) cells; library should dedupe
        inst2 = Instance(
            name="v44/test_two_classes", prior=inst.prior, sec=inst.sec,
            values={"u": (1, 1, 3)}, classes={"u": (0, 0, 2)},
            types=inst.types, K0=inst.K0, held0=inst.held0,
            views_comb=inst.views_comb, views_prob=inst.views_prob,
            tau=inst.tau, beta=inst.beta, atoms=inst.atoms,
            witnesses=(), rules=(), targets=inst.targets, k_comb=1, k_prob=1)
        policy = Policy("C", F(3, 4), F(3), True, None, True)
        cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified")
        eng = BaseLocalMenu(inst2, policy, cfg, roles, coordinated=True)
        base = {y: inst2.prior[y] for y in range(inst2.W)}
        pols = eng._policy_library(0, base)
        self.assertEqual(len(pols), unique_count(pols, base))
        # 3 all-* + 4*2 per-cell = 11 max; dedupe ensures no duplicates
        self.assertLessEqual(len(pols), 11)


if __name__ == "__main__":
    unittest.main()
