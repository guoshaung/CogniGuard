"""V43 check of the 5 dev units where R-CG-C and R-GP-C differ (all seed 708901).

Lock-step build: both engines see the same information set G while their trees agree.  At the first
information set where the chosen channels differ we classify:
  TIE        : identical menu top value, different chosen item (tie-breaking / alternative optimal vertex);
  CONSTRAINT : CG top value < GP top value, i.e. a CG-only constraint (KM-v2 possibilistic check / kappa rows) binds;
  (GP top < CG top would be a bug: GP's feasible set contains CG's.)
After the first divergence the trajectories differ, so all later differences are recorded as DIVERGED.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dev_v43 as D  # noqa: E402
from experiments.v43_robust_prior import robust as RB  # noqa: E402

UNITS = [(708901, "1/2", F(1, 4), 3), (708901, "1/2", F(1, 2), 3), (708901, "3/4", F(1, 4), 3),
         (708901, "3/4", F(1, 2), 3), (708901, "3/4", F(1, 2), 5)]


def mk(snap, ref, cands, pol):
    base = replace(snap, prior=ref)
    return RB.RobustEngine(base, cands, pol, RB.cfg())


def item_sig(it):
    return (it[0], it[1], tuple(sorted((y, tuple(sorted(d.items(), key=repr))) for y, d in it[6].items())))


def check(R, seed, tau, sigma, K):
    snap = D.snapshot(R, seed, tau)
    true = snap.prior
    ref = D.perturb(true, sigma, f"v43/ref/{seed}")
    cands = [ref] + [D.perturb(ref, sigma, f"v43/cand/{seed}/{k}") for k in range(1, K)]
    ec, eg = mk(snap, ref, cands, RB.CG), mk(snap, ref, cands, RB.GP)
    inst = ec.inst
    tree = {(y, ()): inst.prior[y] for y in range(inst.W) if inst.prior[y] > 0}
    out = {"seed": seed, "tau": tau, "sigma": str(sigma), "K": K, "first": None, "n_infosets_same": 0}
    for t in range(len(inst.types)):
        r = inst.types[t][0]
        groups = defaultdict(dict)
        for nd, w in tree.items():
            if w:
                groups[inst.view_key((r,), nd[0], nd[1])][nd] = w
        new = defaultdict(F)
        for kG in sorted(groups, key=repr):
            G = groups[kG]
            mc, mg = ec.menu(G, t), eg.menu(G, t)
            cc = min(mc, key=lambda it: (-it[3], RB.Engine.__dict__ and {"LP": 0, "R": 1, "D": 2, "X": 3}[it[0]], it[1]))
            cg = min(mg, key=lambda it: (-it[3], {"LP": 0, "R": 1, "D": 2, "X": 3}[it[0]], it[1]))
            if item_sig(cc) != item_sig(cg):
                topc, topg = cc[3], cg[3]
                kind = "TIE" if topc == topg else ("CONSTRAINT" if topc < topg else "BUG_GP_BELOW_CG")
                # which GP-feasible items are missing / lower on the CG menu
                gp_items = {(it[0], it[1]): it[3] for it in mg}
                cg_items = {(it[0], it[1]): it[3] for it in mc}
                out["first"] = {"t": t, "mass": str(sum(G.values(), F(0))), "kind": kind,
                                "CG_choice": [cc[0], cc[1], str(topc)], "GP_choice": [cg[0], cg[1], str(topg)],
                                "items_only_GP": [list(k) for k in gp_items if k not in cg_items],
                                "items_lower_on_CG": [[*k, str(cg_items[k]), str(v)] for k, v in gp_items.items()
                                                      if k in cg_items and cg_items[k] < v],
                                "CG_cert_fail": dict(ec.st.n_cert_fail), "GP_cert_fail": dict(eg.st.n_cert_fail)}
                return out
            out["n_infosets_same"] += 1
            for (y, hist), w in G.items():
                for o, p in cc[6].get(y, {}).items():
                    if p:
                        new[(y, hist + ((r, o),))] += w * p
        tree = dict(new)
    out["first"] = "NO_DIVERGENCE_IN_LOCKSTEP"
    return out


def main():
    R = D.RV.v29_stack()
    res = [check(R, *u) for u in UNITS]
    for r in res:
        print(json.dumps(r))
    p = Path(__file__).resolve().parent / "results" / "eqv_check_dev.json"
    p.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
