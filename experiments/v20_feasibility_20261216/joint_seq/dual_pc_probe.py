"""In-family probe on the frozen single-attacker dual-semantics model (dual.py, DS family), read-only.

Compares IMMEDIATE selection under four ways of combining the two constraints (same instances, task sequences and
output random streams as dual.run; DS imported unchanged):
  JS             frozen dual.menu: LP synthesised with R columns only if comb_ok (C restricts the action space, then
                 P-constrained synthesis) -> IMMEDIATE.  This is joint screening / C->P synthesis.
  PC_FILTER      P->C: menu synthesised WITHOUT the witness family (as the PROB_ONLY control), then every item that can
                 output R of a unit whose release completes a witness is dropped -> IMMEDIATE on the remainder.
  PC_VETO_TRUE   P->C veto: IMMEDIATE on the prob-only menu; a realised R that completes a witness is replaced by X;
                 the belief is updated with the post-gate (garbled) channel (correct sequential control).
  PC_VETO_STALE  as PC_VETO_TRUE but the controller's belief follows ReleaseGate.release_with_policy: unchanged after
                 a vetoed R, posterior(belief, item, X) after a native X. Violations are counted on the TRUE belief.
Violation counting is the same as dual.episode (posterior vs max(tau, V1(pre)) with 1e-7, witness in holdings).
Usage: python dual_pc_probe.py <first_seed> <n_seeds>    Output: results/dual_pc_probe_<first>_<n>.json
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

ROOT = Path("/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer")
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_dual_20261129 import dual as D  # noqa: E402
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
ARMS = ("JS", "PC_FILTER", "PC_VETO_TRUE", "PC_VETO_STALE")


def has_bad_r(item, W, held):
    name, _, u, _, M = item
    if u is None or D.comb_ok(W, held, u):
        return False
    return any(o[0] == "R" and p > 1e-12 for d in M.values() for o, p in d.items())


XONLY = {("X",): 1.0}


def update(pi, M, o):
    """Worlds outside the controller's support (possible only for PC_VETO_STALE) are treated as fail-closed X."""
    return {y: p * M.get(y, XONLY).get(o, 0.0) for y, p in pi.items() if p * M.get(y, XONLY).get(o, 0.0) > 1e-15}


def garble(item, W, held):
    """Post-gate channel: R outputs of a witness-completing unit are merged into X."""
    name, oi, u, eu, M = item
    if u is None or D.comb_ok(W, held, u):
        return M
    G = {}
    for y, d in M.items():
        g = {}  # noqa
        for o, p in d.items():
            k = ("X",) if o[0] == "R" else o
            g[k] = g.get(k, 0.0) + p
        G[y] = g
    return G


def episode(arm, ctxJ, ctxP, x, pi0, held0, seq, rng, W):
    T = ctxJ.T
    pi_true, pi_ctl, held = dict(pi0), dict(pi0), held0
    util, pv, cv, vetoes = 0.0, 0, 0, 0
    for t, ti in enumerate(seq):
        thr = ctxJ.thr(pi_true)
        if arm == "JS":
            it = D.choose("IMMEDIATE", ctxJ, pi_ctl, held, ti, len(seq) - t, {})
        elif arm == "PC_FILTER":
            items = [i for i in D.menu(ctxP, pi_ctl, held, ti) if not has_bad_r(i, W, held)]
            it = min(items, key=lambda i: (-i[3], D.order_key(i)))
        else:
            it = D.choose("IMMEDIATE", ctxP, pi_ctl, held, ti, len(seq) - t, {})
        M = it[4]
        if x not in M:                      # stale controller excluded the true world: realise() would fail closed
            M = dict(M)
            M[x] = XONLY
        outs = list(M[x])
        o = outs[rng.choices(range(len(outs)), weights=[M[x][k] for k in outs])[0]]
        Mg = M
        if arm.startswith("PC_VETO"):
            Mg = garble(it, W, held)
            if o[0] == "R" and not D.comb_ok(W, held, it[2]):
                vetoes += 1
                obs = ("X",)
                pi_ctl = pi_ctl if arm == "PC_VETO_STALE" else update(pi_ctl, Mg, obs)
            else:
                obs = o
                pi_ctl = update(pi_ctl, M if arm == "PC_VETO_STALE" else Mg, obs)
        else:
            obs = o
            pi_ctl = update(pi_ctl, M, obs)
        pi_true = update(pi_true, Mg, obs)
        if arm == "PC_VETO_STALE" and not pi_ctl:
            pi_ctl = dict(pi_true)
        util += 1.0 if obs[0] == "R" else D.BETA if obs[0] == "D" else 0.0
        if obs[0] == "R":
            held = held | {it[2]}
        pv += AB.vmax(T, pi_true) - thr > 1e-7
        cv += any(w <= held for w in W)
    return util / len(seq), pv, cv, vetoes


def main():
    first, n = int(sys.argv[1]), int(sys.argv[2])
    rows, t0 = [], time.time()
    for seed in range(first, first + n):
        got = D.make(seed)
        if got is None:
            continue
        T, x, pi, types, q, W, held0 = got
        for tau in D.TAUS:
            if AB.vmax(T, pi) > tau - 1e-9:
                continue
            row = {"seed": seed, "tau": tau, "arms": {}}
            ctxJ = D.Ctx(T, W, types, q, tau)
            ctxP = D.Ctx(T, (), types, q, tau)
            for arm in ARMS:
                us, pv, cv, ve = [], 0, 0, 0
                for e in range(D.E):
                    srng = random.Random(f"dual/seq/{seed}/{e}")
                    seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)]
                    u, a, b, v = episode(arm, ctxJ, ctxP, x, pi, held0, seq, random.Random(f"dual/out/{seed}/{e}"), W)
                    us.append(u)
                    pv += a
                    cv += b
                    ve += v
                row["arms"][arm] = {"utility": sum(us) / len(us), "prob_violations": pv, "comb_violations": cv,
                                    "vetoes": ve}
            rows.append(row)
    summ = {"units": len(rows), "seconds": round(time.time() - t0, 1)}
    for arm in ARMS:
        rs = [r["arms"][arm] for r in rows]
        summ[arm] = {"mean_utility": round(sum(r["utility"] for r in rs) / max(1, len(rs)), 4),
                     "prob_violations": sum(r["prob_violations"] for r in rs),
                     "units_with_prob_violation": sum(r["prob_violations"] > 0 for r in rs),
                     "comb_violations": sum(r["comb_violations"] for r in rs),
                     "vetoes": sum(r["vetoes"] for r in rs)}
    d = [r["arms"]["JS"]["utility"] - r["arms"]["PC_FILTER"]["utility"] for r in rows]
    summ["JS_minus_PC_FILTER"] = {"mean": round(sum(d) / max(1, len(d)), 4), "units_pos": sum(v > 1e-12 for v in d),
                                  "units_neg": sum(v < -1e-12 for v in d)}
    d = [r["arms"]["JS"]["utility"] - r["arms"]["PC_VETO_TRUE"]["utility"] for r in rows]
    summ["JS_minus_PC_VETO_TRUE"] = {"mean": round(sum(d) / max(1, len(d)), 4), "units_pos": sum(v > 1e-12 for v in d),
                                     "units_neg": sum(v < -1e-12 for v in d)}
    OUT.mkdir(exist_ok=True)
    (OUT / f"dual_pc_probe_{first}_{n}.json").write_text(json.dumps({"summary": summ, "rows": rows}, indent=1) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
