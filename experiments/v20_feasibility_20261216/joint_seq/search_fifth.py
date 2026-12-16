"""Search for the smallest in-family instance of the '5th scenario': a compositional gate that reads ACTUAL holdings
(sequential: probabilistic screen on the pre-gate channel, then actual-holdings composition gate) produces a
probabilistic violation, while joint screening (ma semantics: comb worst case over the information set) does not.

Family (ma/D1-like): N = 3 principals A=0, B=1, C=2, k = 2, every view's initial V1 <= tau, IMMEDIATE selection on
the ma menu (LP / R / D / X), all earlier steps chosen by the SAME controller (not hand-set mechanisms).
Schedule: B asks uB, C asks uC, A asks u2; witnesses {uB, u2}, {uC, u2}. u2 has a constant value (its release alone
is uninformative); D is uninformative (constant coarse class).
Output: results/search_fifth.json
"""
from __future__ import annotations

import itertools
import json
import sys
import time
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import Model  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"


def partitions3(m):
    ys = list(range(m))
    out = [{y: 0 for y in ys}]
    for a in range(m):                      # 2-cell partitions {a} vs rest
        out.append({y: int(y == a) for y in ys})
    return out


def instance(m, sec, val, cellA, prior, tau, with_A_first=False):
    worlds = list(range(m))
    values = {"uB": {y: val[y] for y in worlds}, "uC": {y: val[y] for y in worlds}, "u2": {y: 0 for y in worlds},
              "uA": {y: val[y] for y in worlds}}
    coarse = {u: {0: 0, 1: 0} for u in values}
    K0 = {0: cellA, 1: {y: 0 for y in worlds}, 2: {y: 0 for y in worlds}}
    return Model(worlds, prior, {y: sec[y] for y in worlds}, 3, 2, tau, K0cell=K0,
                 W=[{"uB", "u2"}, {"uC", "u2"}], values=values, coarse=coarse)


def init_ok(M):
    root = M.root()
    for c in M.views:
        for g in M.group(root, c).values():
            if M.V1(M.agg(g)) > M.tau:
                return False
    return True


def main():
    priors3 = [(1, 1, 1), (1, 1, 2), (1, 2, 1), (2, 1, 1), (1, 2, 2), (2, 1, 2), (2, 2, 1)]
    rows, t0 = [], time.time()
    for m in (3,):
        for sec in itertools.product((0, 1), repeat=m):
            if len(set(sec)) < 2 or sec[0] != 1:       # symmetry: world 0 has S = 1
                continue
            for val in itertools.product((0, 1), repeat=m):
                if len(set(val)) < 2 or val[0] != 0:   # symmetry in the value label
                    continue
                for cellA in partitions3(m):
                    for pw in priors3:
                        z = sum(pw)
                        prior = {y: F(pw[y], z) for y in range(m)}
                        for tau in (F(1, 2), F(2, 3), F(3, 4)):
                            for first in (False, True):
                                M = instance(m, sec, val, cellA, prior, tau)
                                if not init_ok(M):
                                    continue
                                seq = ([(0, "uA")] if first else []) + [(1, "uB"), (2, "uC"), (0, "u2")]
                                tj, _ = M.run_js(seq)
                                aj = M.audit(tj, [r for r, _ in seq])
                                ts, chs = M.run_seq_actual(seq)
                                a_s = M.audit(ts, [r for r, _ in seq])
                                rows.append({"m": m, "secret": sec, "values": val, "cellA": [cellA[y] for y in range(m)],
                                             "prior": [str(prior[y]) for y in range(m)], "tau": str(tau),
                                             "A_first": first,
                                             "js": {"prob_viol": len(aj["prob_viol"]), "comb_viol": len(aj["comb_viol"]),
                                                    "utility": str(M.utility(tj))},
                                             "seq": {"prob_viol": len(a_s["prob_viol"]),
                                                     "comb_viol": len(a_s["comb_viol"]),
                                                     "utility": str(M.utility(ts)),
                                                     "viol_detail": a_s["prob_viol"][:6]}})
    OUT.mkdir(exist_ok=True)
    hits = [r for r in rows if r["seq"]["prob_viol"] > 0]
    summ = {"instances": len(rows), "js_prob_viol_instances": sum(r["js"]["prob_viol"] > 0 for r in rows),
            "js_comb_viol_instances": sum(r["js"]["comb_viol"] > 0 for r in rows),
            "seq_prob_viol_instances": len(hits),
            "seq_comb_viol_instances": sum(r["seq"]["comb_viol"] > 0 for r in rows),
            "seconds": round(time.time() - t0, 1)}
    (OUT / "search_fifth.json").write_text(json.dumps({"summary": summ, "hits": hits, "all": rows}, indent=1) + "\n")
    print(json.dumps(summ, indent=1))
    for h in hits[:5]:
        print(json.dumps({k: h[k] for k in ("secret", "values", "cellA", "prior", "tau", "A_first")}),
              h["seq"]["viol_detail"][:2])


if __name__ == "__main__":
    main()
