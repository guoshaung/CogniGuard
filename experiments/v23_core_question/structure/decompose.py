"""Read-only: where does FULL - MENU_DP come from? Same patched coarse map as full_vs_menu.py.
  ONE_STEP : FULL with horizon 1 vs best frozen menu item at step 1 -> gain from mixing options per world (only).
  LAST2    : FULL vs MENU_DP on the last 2 steps of sigma from the initial state (short-horizon check).
"""
import random
import numpy as np
from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D
from experiments.v23_core_question.structure.full_vs_menu import full_lp, menu_dp, _orig_cm

rows = []
for seed in range(200000, 200400):
    got = D.make(seed)
    if got is None:
        continue
    T, x, pi0, types, q, W, held0 = got
    if len(pi0) > 64:
        continue
    cm = {u: _orig_cm(T, u, list(pi0)) for o in types for u in o}
    AB.coarse_map = lambda T_, u, xs, _cm=cm: _cm[u]
    srng = random.Random(f"dual/seq/{seed}/0")
    seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)]
    for tau in D.TAUS:
        if AB.vmax(T, pi0) > tau - 1e-9:
            continue
        ctx = D.Ctx(T, W, types, q, tau)
        f1 = full_lp(T, pi0, W, held0, types, seq[:1], tau, cm)[0]
        m1 = max(it[3] for it in D.menu(ctx, pi0, held0, seq[0]))
        f5 = full_lp(T, pi0, W, held0, types, seq, tau, cm)[0]
        m5 = menu_dp(ctx, pi0, held0, seq, 0, {}) / len(seq)
        rows.append((f1 - m1, f5 - m5))
    AB.coarse_map = _orig_cm
    if len(rows) >= 151:
        break
a = np.array(rows)
print("cases", len(a))
print("one-step gap (option mixing only): mean %.4f max %.4f #>1e-6 %d" % (a[:, 0].mean(), a[:, 0].max(), (a[:, 0] > 1e-6).sum()))
print("H-step gap FULL-MENU_DP:           mean %.4f max %.4f #>1e-6 %d" % (a[:, 1].mean(), a[:, 1].max(), (a[:, 1] > 1e-6).sum()))
both = (a[:, 1] > 1e-6) & (a[:, 0] <= 1e-6)
print("#cases with H-step gap but zero one-step gap (gap from non-myopic mechanisms / sequencing):", both.sum())
