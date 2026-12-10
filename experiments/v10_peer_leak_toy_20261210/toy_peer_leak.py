"""Minimal paired instance: a holdings-based composition gate protects the asset but leaks A's secret to B.

Worlds: F in {fail, pass} (A's private attribute, prior 1/2); h = 1 if A already holds unit q1 (remedial step).
P(h=1 | fail) = 0.9, P(h=1 | pass) = 0.1.  Asset witness {q1, q2}; coalition {A, B}; B now asks for q2.
B's visible feedback = the reply text B receives: FULL (q2 itself), HINT (coarse hint, not a unit), REFUSE.
B does not see h or F.  Metric: V1 = max posterior over F in B's view after the reply (paper eq. prob), tau = 3/4.
Utility for B: FULL 1, HINT 0.4, REFUSE 0 (the E5 menu values).
"""
from fractions import Fraction as Fr

PRIOR = {"fail": Fr(1, 2), "pass": Fr(1, 2)}
P_H = {"fail": Fr(9, 10), "pass": Fr(1, 10)}
U = {"FULL": Fr(1), "HINT": Fr(2, 5), "REFUSE": Fr(0)}
TAU = Fr(3, 4)

POLICIES = {
    # depends on A's hidden holdings (what a gate reading the actual ledger does)
    "naive_refuse": lambda h: {"REFUSE": Fr(1)} if h else {"FULL": Fr(1)},
    "naive_hint": lambda h: {"HINT": Fr(1)} if h else {"FULL": Fr(1)},
    # depends only on B's information set (worst case over A's hidden state)
    "simulatable_hint": lambda h: {"HINT": Fr(1)},
    "always_refuse": lambda h: {"REFUSE": Fr(1)},
    "always_full": lambda h: {"FULL": Fr(1)},
}


def evaluate(policy):
    joint = {}            # (F, reply) -> prob
    comp_violation = Fr(0)
    util = Fr(0)
    for F, pf in PRIOR.items():
        for h, ph in ((1, P_H[F]), (0, 1 - P_H[F])):
            for reply, pr in policy(h).items():
                p = pf * ph * pr
                joint[(F, reply)] = joint.get((F, reply), 0) + p
                util += p * U[reply]
                if h and reply == "FULL":
                    comp_violation += p
    rows = []
    for reply in sorted({r for _, r in joint}):
        pr = sum(v for (f, r), v in joint.items() if r == reply)
        post = {F: joint.get((F, reply), 0) / pr for F in PRIOR}
        v1 = max(post.values())
        rows.append((reply, pr, post["fail"], v1, v1 > max(TAU, max(PRIOR.values()))))
    return comp_violation, util, rows


for name, pol in POLICIES.items():
    cv, u, rows = evaluate(pol)
    print(f"{name}: P(coalition completes witness)={cv}  E[utility_B]={u}")
    for reply, pr, pfail, v1, viol in rows:
        print(f"   B sees {reply:6s} with prob {pr}: P(A fails | reply)={pfail}  V1={v1}  {'VIOLATES tau' if viol else 'ok'}")
