"""Small-scale check with a STOCHASTIC hidden state: step 1 serves partner j, step 2 serves requester i (≠ j).
i does not see o1, so the hidden state of coalition {i,j} is (its cell, o1) — no longer a function of the world.

Step 1 always uses the joint fix (F1) computed from j's information, so only step 2 differs:
  MD   : one LP per TRUE hidden state (i-view + true {i,j} belief + true {i,l} cell), stitched (md.py logic)
  JOINT: one channel from i's information, constraints for {i} and for EVERY hidden state of every coalition ∋ i
Exact audit over the joint law of (world, o1, o2): every view of size <= 2 after everything it observes."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_c2_diag_20261130.c2fix import solve, vmax_s, BETA

HERE = Path(__file__).parent
U = lambda o: 1.0 if o[0] == "R" else BETA if o[0] == "D" else 0.0


def mask(inst, c):
    km = 0
    for j in c:
        km |= inst["K0"][j]
    return km


def base_for(inst, p, w):
    """p's own view if the true world were w."""
    T = inst["T"]
    return {y: float(T.prior[y]) for y in md.cell(T, inst["K0"][p], w)}


def allowed_for(T, u, xs, allow_r):
    cm = AB.coarse_map(T, u, xs)
    return {y: ({("R", AB.val(T, u, y))} if allow_r else set()) | {("D", cm[AB.val(T, u, y)]), ("X",)} for y in xs}


def joint_mech(inst, tau, p, u, allow_r, base, extra=None):
    """F1 for requester p with own view `base`; coalition hidden states = cells of each c∋p (optionally replaced by
    a list of (belief) given in extra[c])."""
    T = inst["T"]
    sidx = {y: int(T.sidx[y]) for y in base}
    cons = [(base, max(tau, vmax_s(sidx, base)))]
    for c in inst["views"]:
        if p in c and len(c) > 1:
            if extra and c in extra:
                bels = extra[c]
            else:
                part = {}
                for y in base:
                    part.setdefault(int(T.gid[mask(inst, c), y]), {})[y] = base[y]
                bels = list(part.values())
            cons += [(b, max(tau, vmax_s(sidx, b))) for b in bels if sum(b.values()) > 1e-15]
    M, v, rows = solve(base, sidx, allowed_for(T, u, list(base), allow_r), U, cons)
    return M, v, rows


def audit(inst, tau, pre_views, joint, observers):
    """joint: {(y, o1, o2): prob}. observers: {view: function (y,o1,o2)->observation key}. Returns max excess."""
    T = inst["T"]
    worst = -1.0
    for c, obs in observers.items():
        groups = {}
        for (y, o1, o2), p in joint.items():
            groups.setdefault(obs(y, o1, o2), {}).setdefault(y, 0.0)
            groups[obs(y, o1, o2)][y] += p
        for key, g in groups.items():
            pb = pre_views[c](key)
            thr = max(tau, vmax_s({y: int(T.sidx[y]) for y in pb}, pb))
            worst = max(worst, vmax_s({y: int(T.sidx[y]) for y in g}, g) - thr)
    return worst


def run(n=60, seed0=200000):
    st = {"cases": 0, "md_viol": 0, "joint_viol": 0, "joint_infeasible": 0, "md_max_excess": 0.0, "examples": [],
          "hidden_states_ij_mean": 0.0, "rows_md": 0.0, "rows_joint": 0.0, "u_md": 0.0, "u_joint": 0.0,
          "ms_md": 0.0, "ms_joint": 0.0}
    for seed in range(seed0, seed0 + n):
        inst = md.make(seed, 3, 2)
        if inst is None:
            continue
        T, x = inst["T"], inst["x"]
        req = inst["req"]
        for tau in md.TAUS:
            if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            pairs = [(a, b) for a in range(len(req)) for b in range(len(req)) if req[a] != req[b]]
            if not pairs:
                continue
            t1, t2 = pairs[0]
            j, i = req[t1], req[t2]
            l = 3 - i - j
            ctx = md.Ctx(inst, tau)
            # step 1: j's best option under F1 at j's TRUE view; its mechanism for any world = F1 at that world's j-view
            best = None
            for u1 in inst["types"][t1]:
                ar1 = ctx.comb_ok(inst["held0"], j, u1)
                M, v, _ = joint_mech(inst, tau, j, u1, ar1, inst["beta0"][(j,)])
                if M is not None and (best is None or v > best[0]):
                    best = (v, u1, ar1)
            if best is None:
                continue
            _, u1, ar1 = best
            mj_cache = {}

            def Mj(y):
                key = int(T.gid[inst["K0"][j], y])
                if key not in mj_cache:
                    mj_cache[key] = joint_mech(inst, tau, j, u1, ar1, base_for(inst, j, y))[0]
                return mj_cache[key][y]
            bi = inst["beta0"][(i,)]
            m_ij, m_il = mask(inst, tuple(sorted((i, j)))), mask(inst, tuple(sorted((i, l))))
            # hidden states of {i,j}: (cell, o1) with beliefs
            hid = {}
            for y in bi:
                for o1, p1 in Mj(y).items():
                    if p1 > 1e-15:
                        hid.setdefault((int(T.gid[m_ij, y]), o1), {})[y] = bi[y] * p1
            cells_il = {}
            for y in bi:
                cells_il.setdefault(int(T.gid[m_il, y]), {})[y] = bi[y]
            for u2 in inst["types"][t2]:
                held1 = inst["held0"]                      # comb check at step 2 uses public held (R to j may change
                ar2 = ctx.comb_ok(held1, i, u2) and ctx.comb_ok(tuple(h | {u1} if q == j else h for q, h in enumerate(held1)), i, u2)
                st["cases"] += 1
                # --- MD: per true hidden state
                t0 = time.perf_counter()
                md_cache, rows_md = {}, 0
                def Mmd(y, o1):
                    key = (int(T.gid[m_ij, y]), o1, int(T.gid[m_il, y]))
                    nonlocal rows_md
                    if key not in md_cache:
                        sidx = {yy: int(T.sidx[yy]) for yy in bi}
                        bij, bil = hid[key[:2]], cells_il[key[2]]
                        cons = [(bi, max(tau, vmax_s(sidx, bi))), (bij, max(tau, vmax_s(sidx, bij))), (bil, max(tau, vmax_s(sidx, bil)))]
                        M, _, r = solve(bi, sidx, allowed_for(T, u2, list(bi), ar2), U, cons)
                        rows_md = r
                        md_cache[key] = M
                    M = md_cache[key]
                    return M[y] if M is not None else {("X",): 1.0}
                jmd = {}
                for y in bi:
                    for o1, p1 in Mj(y).items():
                        for o2, p2 in Mmd(y, o1).items():
                            if p1 * p2 > 1e-15:
                                jmd[(y, o1, o2)] = jmd.get((y, o1, o2), 0.0) + bi[y] * p1 * p2
                st["ms_md"] += (time.perf_counter() - t0) * 1e3
                # --- JOINT
                t0 = time.perf_counter()
                c_ij, c_il = tuple(sorted((i, j))), tuple(sorted((i, l)))
                MJ, vJ, rowsJ = joint_mech(inst, tau, i, u2, ar2, bi, extra={c_ij: list(hid.values()), c_il: list(cells_il.values())})
                st["ms_joint"] += (time.perf_counter() - t0) * 1e3
                if MJ is None:
                    st["joint_infeasible"] += 1
                    continue
                jj = {}
                for y in bi:
                    for o1, p1 in Mj(y).items():
                        for o2, p2 in MJ[y].items():
                            if p1 * p2 > 1e-15:
                                jj[(y, o1, o2)] = jj.get((y, o1, o2), 0.0) + bi[y] * p1 * p2
                # observers (views of size <= 2 restricted to i's support; thresholds from their pre-step-2 beliefs)
                g = lambda m: (lambda y: int(T.gid[m, y]))
                obs = {("i",): lambda y, o1, o2: o2,
                       ("ij",): lambda y, o1, o2: (g(m_ij)(y), o1, o2),
                       ("il",): lambda y, o1, o2: (g(m_il)(y), o2)}
                stat = {("i",): lambda y: 0, ("ij",): g(m_ij), ("il",): g(m_il)}
                pv = {v: (lambda key, v=v: {y: bi[y] for y in bi if stat[v](y) == (key[0] if v != ("i",) else 0)}) for v in stat}
                ex_md = audit(inst, tau, pv, jmd, obs)
                ex_j = audit(inst, tau, pv, jj, obs)
                sidx_i = {yy: int(T.sidx[yy]) for yy in bi}
                MI, _, _ = solve(bi, sidx_i, allowed_for(T, u2, list(bi), ar2), U, [(bi, max(tau, vmax_s(sidx_i, bi)))])
                ji = {}
                for y in bi:
                    for o1, p1 in Mj(y).items():
                        for o2, p2 in MI[y].items():
                            if p1 * p2 > 1e-15:
                                ji[(y, o1, o2)] = ji.get((y, o1, o2), 0.0) + bi[y] * p1 * p2
                st["control_i_only_viol"] = st.get("control_i_only_viol", 0) + int(audit(inst, tau, pv, ji, obs) > 1e-7)
                st["md_viol"] += int(ex_md > 1e-7)
                st["md_max_excess"] = max(st["md_max_excess"], ex_md)
                st["joint_viol"] += int(ex_j > 1e-7)
                if ex_md > 1e-7 and len(st["examples"]) < 5:
                    st["examples"].append({"seed": seed, "tau": tau, "j": j, "i": i, "u1": u1, "u2": u2, "excess": ex_md})
                st["hidden_states_ij_mean"] += len(hid)
                st["rows_md"] += rows_md
                st["rows_joint"] += rowsJ
                st["u_md"] += sum(p * U(o2) for (y, o1, o2), p in jmd.items()) / sum(bi.values())
                st["u_joint"] += vJ
    c = max(1, st["cases"])
    for k in ("hidden_states_ij_mean", "rows_md", "rows_joint", "ms_md", "ms_joint"):
        st[k] /= c
    ok = max(1, st["cases"] - st["joint_infeasible"])
    st["u_md"] /= ok
    st["u_joint"] /= ok
    return st


if __name__ == "__main__":
    r = run(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
    (HERE / "results" / "twostep.json").write_text(json.dumps(r, indent=1, default=str) + "\n")
    print(json.dumps(r, indent=1, default=str))
