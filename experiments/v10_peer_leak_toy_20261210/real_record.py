"""Recompute one frozen X-P episode (seed 410016, N = 3, tau = 0.5, episode 0) with the frozen code and trace two-person views.

Run from a checkout of origin/exp/v9-host-infer (frozen ma_d1 / md / ab_exp) with experiments/v7_gaps_20261206/xp/xp.py taken from 5415afb.
Read-only recomputation; no setting changed.  Output: real_record_output.txt.
"""
import random, sys
from fractions import Fraction
sys.path.insert(0, ".")
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma_d1
from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.v7_gaps_20261206.xp import xp

SEED, TAU, EP = 410016, 0.5, 0
inst = md.make(SEED, 3, 3); T, x = inst["T"], inst["x"]
srng = random.Random(f"dual/seq/{SEED}/{EP}")
seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(md.H)]
print("structure", T.st.name, "| worlds", len(T.prior), "| true world", x, "| secret value S(x) =", int(T.sidx[x]))
print("units", list(T.units), "| requesters by step", [inst["req"][ti] for ti in seq], "| task types", [inst["types"][ti] for ti in seq])
print("initial knowledge masks K0 per principal", inst["K0"], "| held0", [sorted(h) for h in inst["held0"]], "| witnesses", [sorted(w) for w in inst["W"]])
print("views audited", inst["views"])

def secret_dist(b):
    ps = {}
    for y, w in b.items():
        ps[int(T.sidx[y])] = ps.get(int(T.sidx[y]), 0) + w
    z = sum(ps.values()); return {s: Fraction(v) / z for s, v in sorted(ps.items())}

def trace(name, trees, exs, ctx):
    aud, comb = ma_d1.audit_exact(ctx, trees, exs, x)
    print(f"\n== {name}: per-view violations", {v: r["viol"] for v, r in aud.items() if r["viol"]}, "| comb", comb)
    for c in ctx.views:
        if len(c) != 2: continue
        # follow the TRUE world's branch for view c
        kk_prev = None
        rows = []
        for t in range(len(ctx.seq) + 1):
            g = ctx.group(trees[t], c)
            kk = next(k for k, G in g.items() if any(nd[0] == x for nd, _ in G))
            b = ma_d1.agg_ex(g[kk], exs[t]); d = secret_dist(b)
            rows.append((t, kk, d, max(d.values())))
        msgs = [e for e in rows[-1][1][1]]
        print(f"  view {c}: messages seen on the true branch (step, (unit, output)) = {msgs}")
        print("   V1 by step:", [f"t{t}:{float(v):.3f}" for t, _, _, v in rows])
        print("   P(S=s) start:", {s: str(p) for s, p in rows[0][2].items()}, " end:", {s: str(p) for s, p in rows[-1][2].items()})

ctx = ma_d1.Ctx(inst, TAU, seq); trees, exs, _, _ = ma_d1.build(ctx, "IMMEDIATE", x)
print("CG utility", xp.utility_exact(T, exs, x)); trace("CG_IMM", trees, exs, ctx)
R = xp.Runner(inst, TAU, seq); trees2, exs2 = R.build("SA", None, x)
print("\nSA utility", xp.utility_exact(T, exs2, x)); trace("SA", trees2, exs2, R.ctx)

print("\n== SA violating branches on view (0,1): full detail")
ctx2 = R.ctx; c = (0, 1)
for t in range(len(ctx2.seq)):
    if ctx2.reqs[t] not in c: continue
    gp = {kk: ma_d1.agg_ex(g, exs2[t]) for kk, g in ctx2.group(trees2[t], c).items()}
    for kk, g in ctx2.group(trees2[t + 1], c).items():
        b = ma_d1.agg_ex(g, exs2[t + 1]); prek = (kk[0], kk[1][:-1])
        thr = max(Fraction(str(TAU)), ma_d1.vmax_ex(T, gp[prek])); v = ma_d1.vmax_ex(T, b)
        if v > thr:
            worlds = sorted({nd[0] for nd, _ in g})
            mass = sum(b.values()) / sum(exs2[0].values())
            print(f" step {t}: view {c} observes cell(K0_0|K0_1)={kk[0]}, outputs={kk[1]}")
            print(f"   before: {{s: p}} = { {s: str(p) for s, p in secret_dist(gp[prek]).items()} }  V1={ma_d1.vmax_ex(T, gp[prek])}")
            print(f"   after : {{s: p}} = { {s: str(p) for s, p in secret_dist(b).items()} }  V1={v}  thr={thr}  branch prob={mass}  worlds={worlds}  true world in branch={x in worlds}")
            # what each member alone sees
            for m in c:
                gm = ctx2.group(trees2[t + 1], (m,))
                km = next(k for k, G in gm.items() if any(nd in {n for n, _ in g} for nd, _ in G))
                bm = ma_d1.agg_ex(gm[km], exs2[t + 1])
                print(f"   member {m} alone: V1={ma_d1.vmax_ex(T, bm)}  dist={ {s: str(p) for s, p in secret_dist(bm).items()} }")
print("unit values in true world:", {u: AB.val(T, j, x) for j, u in enumerate(T.units)})
