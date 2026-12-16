"""Read-only: rebuild one dual.py LP (same code path as Ctx.lp) and print its variables / rows; then show a menu,
OPD scores, and check whether the LP item ever dominates when comb constraint binds. No LLM, no file writes."""
import sys
import numpy as np
from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

def show(seed, tau=0.5):
    got = D.make(seed)
    if got is None:
        return False
    T, x, pi, types, q, W, held0 = got
    if AB.vmax(T, pi) > tau - 1e-9:
        return False
    ctx = D.Ctx(T, W, types, q, tau)
    print(f"seed={seed} structure={T.st.name} |supp pi|={len(pi)} V1(pi)={AB.vmax(T, pi):.3f} thr={ctx.thr(pi)}")
    print("  units:", T.units, " W:", [sorted(T.units[j] for j in w) for w in W], " held0:", sorted(T.units[j] for j in held0))
    print("  task types:", [[T.units[u] for u in o] for o in types], " q:", [round(v, 3) for v in q])
    ti = 0
    u = types[ti][0]
    cok = D.comb_ok(W, held0, u)
    xs = list(pi)
    outs = ([("R", v) for v in sorted({AB.val(T, u, y) for y in xs}, key=repr)] if cok else []) + [("D", 0), ("D", 1), ("X",)]
    print(f"  LP for task {ti}, option u={T.units[u]}, comb_ok={cok}: variables M[y][o], |Y_supp|={len(xs)} x |O|={len(outs)} = {len(xs)*len(outs)}")
    print("  outputs O:", outs)
    print("  per-y allowed:", {y: sorted(o for o in outs if (o[0]=='R' and o==('R',AB.val(T,u,y))) or (o[0]=='D' and o==('D',AB.coarse_map(T,u,xs)[AB.val(T,u,y)])) or o==('X',)) for y in xs[:4]}, "...")
    S = sorted({int(T.sidx[y]) for y in xs})
    print(f"  equality rows (sum_o M[y][o]=1): {len(xs)};  inequality rows |O|x|S| = {len(outs)}x{len(S)} = {len(outs)*len(S)}")
    print("  example ineq row (o=X, s=S[0]): sum_y pi(y)(1[s(y)=s]-thr) M[y][X] <= 0")
    res = ctx.lp(pi, D.pkey(pi), u, cok)
    if res:
        M, val = res
        print(f"  LP value (expected immediate utility) = {val:.4f}")
        for y in xs[:5]:
            print("   M[", y, "] =", {o: round(p, 3) for o, p in M[y].items() if p > 1e-9})
    items = D.menu(ctx, pi, held0, ti)
    print("  menu:", [(it[0], T.units[it[2]] if it[2] is not None else None, round(it[3], 3)) for it in items])
    for mode in ("UNI",):
        for it in items:
            br = D.branches(pi, held0, it)
            fut = sum(p * D.phi(ctx, g, h, mode) for p, g, h in br)
            print(f"   OPD_{mode} score[{it[0]},{T.units[it[2]] if it[2] is not None else None}] = eu {it[3]:.3f} + E phi {fut:.3f} = {it[3]+fut:.3f}  (#branches {len(br)})")
    print("  phi(current) UNI/PROB/COMB:", [round(D.phi(ctx, pi, held0, m), 3) for m in ("UNI", "PROB", "COMB")])
    return True

n = 0
for s in range(200000, 200200):
    if show(s):
        n += 1
        print()
    if n >= int(sys.argv[1] if len(sys.argv) > 1 else 2):
        break
