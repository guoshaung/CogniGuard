"""Dump everything about the violating first-step case (seed 200016, tau 0.34, task 2, requester 1, unit 1)."""
from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_dual_followup_20261130.diag_c2 import mechanism_for_world

seed, tau, ti, i, u = 200016, 0.34, 2, 1, 1
inst = md.make(seed, 3, 2)
T, x = inst["T"], inst["x"]
print("structure", T.st.name, "units", T.units, "svals", T.svals)
print("K0 masks", [bin(k) for k in inst["K0"]], "req", inst["req"], "true x", x)
print("worlds:")
for y in range(len(T.prior)):
    print(" ", y, T.st.worlds[y], "s=", int(T.sidx[y]), "prior=%.4f" % T.prior[y],
          "u-val=", AB.val(T, u, y), "units=", [AB.val(T, j, y) for j in range(len(T.units))])
for c, b in inst["beta0"].items():
    print("view", c, {y: round(p, 4) for y, p in b.items()}, "V1=%.3f" % AB.vmax(T, b))
bi = inst["beta0"][(i,)]
ctx = md.Ctx(inst, tau)
allow_r = ctx.comb_ok(inst["held0"], i, u)
print("allow_r", allow_r, "thr_i", max(tau, AB.vmax(T, bi)))
pairs = [c for c in inst["views"] if i in c and len(c) > 1]
for y in bi:
    sig = tuple(int(T.gid[inst["K0"][c[0]] | inst["K0"][c[1]], y]) for c in pairs)
    My, beta = mechanism_for_world(inst, tau, i, u, allow_r, y)
    cells = {c: sorted(beta[c]) for c in pairs}
    print("world", y, "sig", sig, "cells", cells)
    print("   M_theta(y)(.|y) =", {o: round(p, 4) for o, p in (My[y] if My else {("X",): 1}).items() if p > 1e-9})
    if My:
        print("   full M_theta(y):", {yy: {o: round(p, 3) for o, p in d.items() if p > 1e-9} for yy, d in My.items()})
