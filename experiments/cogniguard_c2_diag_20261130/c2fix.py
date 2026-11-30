"""C2 diagnosis follow-up: minimal counterexample, decomposition of the violation, and the joint-channel fix.

Notation. i = requester, h = hidden state (partners' private cells, later also partners' received outputs),
M_h = the mechanism md.py builds when the true hidden state is h. Stitched channel M'(o|y) = M_{h(y)}(o|y).

Joint fix (F1 / requester-measurable): ONE channel M(o|y) on supp(beta_i), chosen from information i has
(beta_i, the public rule, the public knowledge masks), with constraints
  (a) view {i}:            max_s P(s | o) <= thr_i                         under beta_i
  (b) every coalition c∋i: for EVERY hidden state h of c compatible with i's view, max_s P(s | o, h) <= thr_c(h)
Same variables as md.py's LP; only extra rows. Since M depends only on i's information, C2 holds for i and for
every coalition containing i (they know i's information), so known-mechanism posteriors are the true posteriors.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_dual_followup_20261130.diag_c2 import mechanism_for_world

HERE = Path(__file__).parent
BETA = md.BETA


def vmax_s(sidx, b):
    ps = {}
    for y, p in b.items():
        ps[sidx[y]] = ps.get(sidx[y], 0.0) + p
    z = sum(ps.values())
    return max(ps.values()) / z if z > 0 else 0.0


def solve(base, sidx, allowed, utility, cons):
    """Generic channel LP. base: {y: weight} (requester view); allowed[y]: set of outputs; utility(o);
    cons: list of (belief {y: w} with supp ⊆ base, thr). Returns (M, value, rows)."""
    xs = list(base)
    outs = sorted({o for y in xs for o in allowed[y]}, key=repr)
    idx = {(y, o): n for n, (y, o) in enumerate((y, o) for y in xs for o in outs)}
    n = len(idx)
    z = sum(base.values())
    c = np.zeros(n)
    bounds = [(0, 0)] * n
    for (y, o), j in idx.items():
        if o in allowed[y]:
            bounds[j] = (0, 1)
        c[j] = -(base[y] / z) * utility(o)
    A_eq = []
    for y in xs:
        r = np.zeros(n)
        for o in outs:
            r[idx[(y, o)]] = 1
        A_eq.append(r)
    A_ub = []
    for b, thr in cons:
        for o in outs:
            for s in sorted({sidx[y] for y in b}):
                r = np.zeros(n)
                for y, w in b.items():
                    r[idx[(y, o)]] = w * ((1 if sidx[y] == s else 0) - thr)
                A_ub.append(r)
    res = linprog(c, A_ub=np.array(A_ub) if A_ub else None, b_ub=np.zeros(len(A_ub)) if A_ub else None,
                  A_eq=np.array(A_eq), b_eq=np.ones(len(xs)), bounds=bounds, method="highs")
    if res.status != 0:
        return None, None, len(A_ub)
    M = {y: {o: max(0.0, res.x[idx[(y, o)]]) for o in outs if res.x[idx[(y, o)]] > 1e-12} for y in xs}
    return M, -res.fun, len(A_ub)


def worst_excess(sidx, b, M, thr):
    outs = {o for d in M.values() for o in d}
    w = -1.0
    for o in outs:
        g = {y: p * M[y].get(o, 0.0) for y, p in b.items() if p * M[y].get(o, 0.0) > 1e-15}
        if g:
            w = max(w, vmax_s(sidx, g) - thr)
    return w


def util_under(base, M, utility):
    z = sum(base.values())
    return sum(base[y] / z * sum(p * utility(o) for o, p in M[y].items()) for y in base)


# ------------------------------------------------------------------ 1. minimal counterexample (hand-checkable)

def toy():
    """5 equally likely secrets, worlds = secrets. Requester i knows nothing (V1 = 0.2); partner j knows whether
    s ∈ A = {1,2,3} or B = {4,5}. tau = 0.34. Unit u: a coarse answer D (utility 1) is allowed for s ∈ {1,2,4,5};
    s = 3 can only get X (utility 0). Coalition view {i,j} = j's cell; thr_ij(A) = 0.34, thr_ij(B) = max(.34,.5) = .5."""
    tau = 0.34
    S = [1, 2, 3, 4, 5]
    sidx = {s: s for s in S}
    base = {s: 0.2 for s in S}
    allowed = {s: ({"D", "X"} if s != 3 else {"X"}) for s in S}
    U = lambda o: 1.0 if o == "D" else 0.0
    cells = {"A": [1, 2, 3], "B": [4, 5]}
    thr_i = max(tau, vmax_s(sidx, base))
    thr_c = {h: max(tau, vmax_s(sidx, {s: 0.2 for s in ys})) for h, ys in cells.items()}
    # md.py: one LP per TRUE hidden state h, constraints = {i} view + the TRUE cell only
    Mh = {}
    for h, ys in cells.items():
        Mh[h], val, _ = solve(base, sidx, allowed, U, [(base, thr_i), ({s: 0.2 for s in ys}, thr_c[h])])
    stitched = {s: Mh["A" if s in cells["A"] else "B"][s] for s in S}
    # requester's true posterior under the stitched (= marginalised) channel
    post = {}
    for o in ("D", "X"):
        g = {s: base[s] * stitched[s].get(o, 0.0) for s in S if base[s] * stitched[s].get(o, 0.0) > 0}
        z = sum(g.values())
        post[o] = {s: round(v / z, 4) for s, v in g.items()} if z else None
    # joint fix: constraints for {i} and for EVERY cell of {i,j}
    MJ, vJ, _ = solve(base, sidx, allowed, U, [(base, thr_i)] + [({s: 0.2 for s in ys}, thr_c[h]) for h, ys in cells.items()])
    out = {
        "thr_i": thr_i, "thr_ij": thr_c,
        "M_A": {s: Mh["A"][s] for s in S}, "M_B": {s: Mh["B"][s] for s in S},
        "stitched": stitched, "requester_posterior_stitched": post,
        "requester_excess_stitched": worst_excess(sidx, base, stitched, thr_i),
        "joint_fix_M": MJ, "joint_fix_value": vJ,
        "joint_fix_excess": {"i": worst_excess(sidx, base, MJ, thr_i),
                             **{f"ij|{h}": worst_excess(sidx, {s: .2 for s in ys}, MJ, thr_c[h]) for h, ys in cells.items()}},
        "stitched_value_under_beta_i": util_under(base, stitched, U),
    }
    return out


# ------------------------------------------------------------------ 2. real instances, first step

def inst_lp_inputs(inst, tau, i, u, allow_r):
    T = inst["T"]
    bi = inst["beta0"][(i,)]
    xs = list(bi)
    cm = AB.coarse_map(T, u, xs)
    allowed = {y: ({("R", AB.val(T, u, y))} if allow_r else set()) | {("D", cm[AB.val(T, u, y)]), ("X",)} for y in xs}
    U = lambda o: 1.0 if o[0] == "R" else BETA if o[0] == "D" else 0.0
    sidx = {y: int(T.sidx[y]) for y in xs}
    return bi, sidx, allowed, U


def hidden_cells(inst, i):
    """For each coalition c∋i with |c|>1: partition of supp(beta_i) by c's knowledge mask."""
    T = inst["T"]
    bi = inst["beta0"][(i,)]
    out = {}
    for c in inst["views"]:
        if i in c and len(c) > 1:
            km = 0
            for j in c:
                km |= inst["K0"][j]
            part = {}
            for y in bi:
                part.setdefault(int(T.gid[km, y]), {})[y] = bi[y]
            out[c] = part
    return out


def first_step(n=200, seed0=200000):
    st = {"cases": 0, "stitched_viol_i": 0, "stitched_viol_any_coalition_cell": 0, "classified": [],
          "joint_infeasible": 0, "joint_viol": 0, "rows_md": 0, "rows_joint": 0,
          "u_stitched": 0.0, "u_joint": 0.0, "u_i_only": 0.0, "u_true_world_md": 0.0, "u_true_world_joint": 0.0}
    for seed in range(seed0, seed0 + n):
        inst = md.make(seed, 3, 2)
        if inst is None:
            continue
        T, x = inst["T"], inst["x"]
        for tau in md.TAUS:
            if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            for ti, opts in enumerate(inst["types"]):
                i = inst["req"][ti]
                ctx = md.Ctx(inst, tau)
                for u in opts:
                    allow_r = ctx.comb_ok(inst["held0"], i, u)
                    Mx, _ = mechanism_for_world(inst, tau, i, u, allow_r, x)
                    if Mx is None:
                        continue
                    st["cases"] += 1
                    bi, sidx, allowed, U = inst_lp_inputs(inst, tau, i, u, allow_r)
                    thr_i = max(tau, vmax_s(sidx, bi))
                    hc = hidden_cells(inst, i)
                    # stitched channel (what md.py actually runs), by hidden signature
                    pairs = sorted(hc)
                    by_sig, stitched, sig_of = {}, {}, {}
                    for y in bi:
                        sig = tuple(next(h for h, part in [(h, p) for h, p in hc[c].items()] if y in part) for c in pairs)
                        sig_of[y] = sig
                        if sig not in by_sig:
                            by_sig[sig] = mechanism_for_world(inst, tau, i, u, allow_r, y)[0]
                        stitched[y] = by_sig[sig][y] if by_sig[sig] is not None else {("X",): 1.0}
                    ex_i = worst_excess(sidx, bi, stitched, thr_i)
                    cell_ex = max(worst_excess(sidx, part, stitched, max(tau, vmax_s(sidx, part)))
                                  for c in pairs for part in hc[c].values())
                    st["stitched_viol_i"] += ex_i > 1e-7
                    st["stitched_viol_any_coalition_cell"] += cell_ex > 1e-7
                    if ex_i > 1e-7:
                        varying = [c for k, c in enumerate(pairs) if len({sig_of[y][k] for y in bi}) > 1]
                        st["classified"].append({
                            "seed": seed, "tau": tau, "task": ti, "requester": i, "unit": u, "excess_i": ex_i,
                            "coalitions_whose_cells_vary": [list(c) for c in varying],
                            "max_hidden_cell_thr": max(max(tau, vmax_s(sidx, part)) for c in pairs for part in hc[c].values()),
                            "thr_i": thr_i,
                            "worst_hidden_cell_excess_vs_own_thr": cell_ex})
                    # joint fix
                    cons = [(bi, thr_i)] + [(part, max(tau, vmax_s(sidx, part))) for c in pairs for part in hc[c].values()]
                    MJ, vJ, rows = solve(bi, sidx, allowed, U, cons)
                    _, _, rows_md = solve(bi, sidx, allowed, U, [(bi, thr_i)] + [(hc[c][sig_of[x][k]], max(tau, vmax_s(sidx, hc[c][sig_of[x][k]]))) for k, c in enumerate(pairs)])
                    st["rows_md"] += rows_md
                    st["rows_joint"] += rows
                    if MJ is None:
                        st["joint_infeasible"] += 1
                        continue
                    ex = max([worst_excess(sidx, bi, MJ, thr_i)] +
                             [worst_excess(sidx, part, MJ, max(tau, vmax_s(sidx, part))) for c in pairs for part in hc[c].values()])
                    st["joint_viol"] += ex > 1e-7
                    _, v_i_only, _ = solve(bi, sidx, allowed, U, [(bi, thr_i)])
                    st["u_stitched"] += util_under(bi, stitched, U)
                    st["u_joint"] += vJ
                    st["u_i_only"] += v_i_only
                    st["u_true_world_md"] += sum(p * U(o) for o, p in stitched[x].items())
                    st["u_true_world_joint"] += sum(p * U(o) for o, p in MJ[x].items())
    n_ok = st["cases"] - st["joint_infeasible"]
    for k in ("u_stitched", "u_joint", "u_i_only", "u_true_world_md", "u_true_world_joint"):
        st[k] = st[k] / max(1, n_ok)
    st["rows_md"] /= max(1, st["cases"])
    st["rows_joint"] /= max(1, st["cases"])
    return st


if __name__ == "__main__":
    which = sys.argv[1]
    if which == "toy":
        r = toy()
    else:
        r = first_step(int(sys.argv[2]) if len(sys.argv) > 2 else 200)
    (HERE / "results" / f"{which}.json").write_text(json.dumps(r, indent=1, default=str) + "\n")
    print(json.dumps(r, indent=1, default=str))
