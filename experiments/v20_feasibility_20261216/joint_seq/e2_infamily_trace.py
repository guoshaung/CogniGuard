"""Trace the in-family PC_VETO_STALE violation found by dual_pc_probe.py (seed 200249, tau 0.34), step by step.
Read-only; same functions as dual_pc_probe.episode. Output: results/e2_infamily_trace.json"""
from __future__ import annotations
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dual_pc_probe as P  # noqa: E402
D, AB = P.D, P.AB

def trace(seed=200249, tau=0.34):
    T, x, pi, types, q, W, held0 = D.make(seed)
    ctxP = D.Ctx(T, (), types, q, tau)
    out = []
    for e in range(D.E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)]
        rng = random.Random(f"dual/out/{seed}/{e}")
        pi_true, pi_ctl, held = dict(pi), dict(pi), held0
        steps = []
        for t, ti in enumerate(seq):
            thr = ctxP.thr(pi_true)
            it = D.choose("IMMEDIATE", ctxP, pi_ctl, held, ti, len(seq) - t, {})
            M = it[4]
            if x not in M:
                M = dict(M); M[x] = P.XONLY
            outs = list(M[x])
            o = outs[rng.choices(range(len(outs)), weights=[M[x][k] for k in outs])[0]]
            Mg = P.garble(it, W, held)
            veto = o[0] == "R" and not D.comb_ok(W, held, it[2])
            obs = ("X",) if veto else o
            pi_ctl = pi_ctl if veto else P.update(pi_ctl, M, obs)
            pi_true = P.update(pi_true, Mg, obs)
            if not pi_ctl:
                pi_ctl = dict(pi_true)
            if obs[0] == "R":
                held = held | {it[2]}
            v = AB.vmax(T, pi_true)
            steps.append({"t": t + 1, "item": it[0], "unit": it[2], "raw": o[0], "observed": obs[0], "veto": veto,
                          "V1_true": round(v, 6), "thr_true": round(thr, 6), "V1_ledger": round(AB.vmax(T, pi_ctl), 6),
                          "violation": v - thr > 1e-7})
        if any(s["violation"] for s in steps):
            out.append({"episode": e, "steps": steps})
    return {"seed": seed, "tau": tau, "n_worlds": len(pi), "witnesses": [sorted(w) for w in W],
            "violating_episodes": out}

if __name__ == "__main__":
    r = trace()
    (Path(__file__).resolve().parent / "results" / "e2_infamily_trace.json").write_text(json.dumps(r, indent=1) + "\n")
    for ep in r["violating_episodes"]:
        print("episode", ep["episode"])
        for s in ep["steps"]:
            print("  ", s)
