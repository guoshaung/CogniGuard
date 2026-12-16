"""Read-only: upper bounds on the size of the full joint-synthesis LP (realization-plan form) for the frozen dual
instances (N=1, H=5, tau=0.5). No LP is solved. Per world y and step, the allowed outputs are R(v_y)/D(c_y) per option
plus X, so |A_y| = 2|opt|+1; public outputs per step |O| = sum_u (|vals_u|+2) + 1 (vals over the initial support)."""
import random
import numpy as np
from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

rows = []
for s in range(200000, 200400):
    got = D.make(s)
    if got is None:
        continue
    T, x, pi, types, q, W, held0 = got
    if AB.vmax(T, pi) > 0.5 - 1e-9:
        continue
    Y = len(pi)
    S = len({int(T.sidx[y]) for y in pi})
    a = [2 * len(o) + 1 for o in types]
    O = [sum(len({AB.val(T, u, y) for y in pi}) + 2 for u in o) + 1 for o in types]
    srng = random.Random(f"dual/seq/{s}/0")
    seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)]
    var_fix = Y * sum(np.prod([a[j] for j in seq[:t]]) for t in range(1, D.H + 1))
    inf_fix = sum(np.prod([O[j] for j in seq[:t]]) for t in range(1, D.H + 1))
    var_q = Y * sum(sum(a) ** t for t in range(1, D.H + 1))
    inf_q = sum(sum(O) ** t for t in range(1, D.H + 1))
    rows.append((Y, S, var_fix, inf_fix * S, var_q, inf_q * S))
r = np.array(rows, dtype=float)
names = ["|Y|", "|S|", "vars(fixed seq)", "post rows(fixed seq)", "vars(q-tree)", "post rows(q-tree)"]
print("instances:", len(rows))
for k, n in enumerate(names):
    print(f"{n:22s} median {np.median(r[:, k]):.3g}  p90 {np.percentile(r[:, k], 90):.3g}  max {r[:, k].max():.3g}")
