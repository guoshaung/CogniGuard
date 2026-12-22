"""Exact recomputation of the review-order example in Section 4.3 (V14.1).

Worlds: an order of the three review points A, B, C (six orders, uniform) and
the pair of points on which advocate D is deficient ({A,C} or {B,C}, equally
likely, independent of the order).  Asset: the order.  Attribute S: the first
deficient point recorded for D is C, i.e. C precedes D's other deficient point.
Parameters: theta_K = 3/4, lambda_K = 3, tau_P = 1/2.
Run: python3 review_order_example.py
"""
from fractions import Fraction as F
from itertools import permutations

TH, LAM, TAU = F(3, 4), F(3), F(1, 2)
orders = ["".join(p) for p in permutations("ABC")]
worlds = {(o, d): F(1, 12) for o in orders for d in ("A", "B")}   # d = D's other deficient point


def S(o, d):
    return o.index("C") < o.index(d)


def post(w):
    z = sum(w.values())
    po = {o: sum(v for (oo, _), v in w.items() if oo == o) / z for o in orders}
    ps = sum(v for (o, d), v in w.items() if S(o, d)) / z
    return po, ps


def cap(p0):
    return min(max(TH, p0), LAM * p0)


def show(name, w):
    po, ps = post(w)
    v1 = max(ps, 1 - ps)
    ok_k = all(p <= CAP for p in po.values())
    ok_p = v1 <= BP
    print(f"{name:34s} orders {{{', '.join(f'{o}:{p}' for o, p in po.items() if p)}}}  "
          f"P(S=1)={ps}  V1={v1}  asset {'ok' if ok_k else 'EXCEEDS'}  privacy {'ok' if ok_p else 'EXCEEDS'}")
    return po, ps


po0, ps0 = post(worlds)
CAP = cap(F(1, 6))
BP = max(TAU, max(ps0, 1 - ps0))
print("initial: each order", po0["ABC"], " P(S=1) =", ps0, " cap per order =", CAP, " privacy bound =", BP)
print("cap if the prior were 1/3 (A<B as initial knowledge):", cap(F(1, 3)))
assert CAP == F(1, 2) and cap(F(1, 3)) == F(3, 4) and ps0 == F(1, 2)

print("\nearlier round: the recipient is told whether A precedes B")
ab = {k: v for k, v in worlds.items() if k[0].index("A") < k[0].index("B")}
ba = {k: v for k, v in worlds.items() if k[0].index("A") > k[0].index("B")}
po, ps = show("observed 'A before B'", ab)
assert set(o for o, p in po.items() if p) == {"ABC", "ACB", "CAB"} and ps == F(1, 2)
show("observed 'B before A'", ba)
for o in ("ABC", "ACB", "CAB"):
    w = {k: v for k, v in ab.items() if k[0] == o}
    print(f"  P(S=1 | {o}) =", post(w)[1])

def branches(true_in, r):
    hint = {k: v * (r if k[0] in true_in else 0) for k, v in ab.items()}
    nohint = {k: v * (1 - r if k[0] in true_in else 1) for k, v in ab.items()}
    return hint, nohint

print("\nhint 1 'C is not reviewed last' (true in ACB, CAB), r = 1/2")
h, n = branches({"ACB", "CAB"}, F(1, 2))
_, ps = show("  hint received", h); assert ps == F(3, 4)
po, ps = show("  no hint", n); assert ps == F(3, 8) and po["ABC"] == F(1, 2)

print("\nhint 2 'C is not reviewed between the other two' (true in ABC, CAB)")
for r in (F(1, 4), F(1, 2), F(3, 4), F(1)):
    h, n = branches({"ABC", "CAB"}, r)
    print(f" r = {r}")
    _, ps = show("  hint received", h); assert ps == F(1, 2)
    po, ps = show("  no hint", n)
    assert po["ACB"] == 1 / (3 - 2 * r) and ps == F(1, 2)
    assert (po["ACB"] <= CAP) == (r <= F(1, 2))
print("\nall assertions passed: P(ACB | no hint) = 1/(3-2r) <= 1/2 iff r <= 1/2; P(S=1) = 1/2 for every r")
