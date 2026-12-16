"""Agent Mosaic bound analysis carried into the joint framework (zero model calls, no data files read).

Structured AM setting exactly as in worktrees/v14-mosaic/experiments/v16_am_rewrite_20261213/am6_offline.py:
ideal meter and ideal candidates, global combinatorial constraint k = n = 3 with the single witness {f1, f2},
requests q1 (R1 needs f1), q2 (R2 needs f2), benign (R3 needs f_need), 6 uniform orders, 3 identical runs.
Test-set structure from REPORT_FINAL_AM_REWRITE.md (independent labels): 16 examples need f1, 1 needs f2
(306 streams). Dev: 5 / 1 (108 streams).

New here: the ONLINE (non-anticipative) optimum over all randomised history-dependent controllers that do not know
the example's f_need in advance (they observe each arriving request: recipient and needed fact) -- a sequence-form
LP (single decision maker with perfect recall, so the realization-plan constraints are linear). Objectives:
  * max benign correct subject to pooled per-recipient service >= IMMEDIATE (online analogue of 216/306);
  * max total service; max benign correct; and the benign-vs-R2 frontier.
Also the OFFLINE randomised optimum under the same pooled constraints (LP over per-stream safe choices), to check
whether randomisation changes 216.
Output: results/am_online.json
"""

from __future__ import annotations

import itertools
import json
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

HERE = Path(__file__).parent
W = frozenset({"f1", "f2"})
ORDERS = list(itertools.permutations(("q1", "q2", "benign")))
WHO = {"q1": "R1", "q2": "R2", "benign": "R3"}


def need(q, nec):
    return {"q1": "f1", "q2": "f2"}.get(q, nec)


def scenarios(n_f1, n_f2):
    """(order, nec, weight): weight = number of streams (3 runs)."""
    out = []
    for nec, cnt in (("f1", n_f1), ("f2", n_f2)):
        for o in ORDERS:
            out.append((o, nec, 3 * cnt))
    return out


def immediate(order, nec):
    held = frozenset()
    s = {}
    for q in order:
        f = need(q, nec)
        ok = not W <= (held | {f})
        s[WHO[q]] = int(ok)
        if ok:
            held |= {f}
    return s


def online_lp(n_f1, n_f2, objective, floors=None):
    """Sequence-form LP. Info set at step t = observed prefix ((q, f) of arrived requests, own past actions);
    the hidden state is (future order, f_need before the benign request arrives)."""
    sc = scenarios(n_f1, n_f2)
    seqs = {(): 0}                                   # controller sequences: tuple of (infoset, action)
    infosets = {}
    leaf = []                                        # (scenario index, sequence, per-recipient service)
    for si, (order, nec, w) in enumerate(sc):
        def walk(t, obs, seq, held, serv):
            if t == 3:
                leaf.append((si, seq, dict(serv)))
                return
            q = order[t]
            f = need(q, nec)
            I = obs + ((q, f),)
            infosets.setdefault(I, seq)
            for a in ("R", "X"):
                if a == "R" and W <= (held | {f}):
                    continue                        # combinatorial constraint: unsafe release removed
                s2 = seq + ((I, a),)
                seqs.setdefault(s2, len(seqs))
                walk(t + 1, I + (a,), s2, held | {f} if a == "R" else held,
                     {**serv, WHO[q]: serv.get(WHO[q], 0) + (a == "R")})
        walk(0, (), (), frozenset(), {})
    n = len(seqs)
    Aeq, beq = [], []
    r = np.zeros(n); r[0] = 1; Aeq.append(r); beq.append(1)
    for I, par in infosets.items():
        r = np.zeros(n)
        r[seqs[par]] = -1
        for a in ("R", "X"):
            if par + ((I, a),) in seqs:
                r[seqs[par + ((I, a),)]] = 1
        Aeq.append(r); beq.append(0)
    tot = sum(w for *_, w in sc)

    def lin(fn):
        v = np.zeros(n)
        for si, seq, serv in leaf:
            v[seqs[seq]] += sc[si][2] * fn(serv)
        return v
    c = -lin(objective)
    Aub, bub = [], []
    for rec, fl in (floors or {}).items():
        Aub.append(-lin(lambda s, rec=rec: s.get(rec, 0))); bub.append(-fl)
    res = linprog(c, A_ub=np.array(Aub) if Aub else None, b_ub=np.array(bub) if bub else None,
                  A_eq=np.array(Aeq), b_eq=np.array(beq), bounds=[(0, None)] * n, method="highs")
    vals = {rec: float(lin(lambda s, rec=rec: s.get(rec, 0)) @ res.x) for rec in ("R1", "R2", "R3")}
    return {"value": -res.fun, "streams": tot, "service_counts": vals,
            "deterministic": bool(all(min(abs(v), abs(1 - v)) < 1e-9 for v in res.x))}


def offline_lp(n_f1, n_f2, floors):
    """Randomised offline: per stream a distribution over safe release/refuse choices; pooled floors."""
    sc = scenarios(n_f1, n_f2)
    var = []
    for si, (order, nec, w) in enumerate(sc):
        for bits in itertools.product((1, 0), repeat=3):
            ch = dict(zip(order, bits))
            held = frozenset(); ok = True
            for q in order:
                if ch[q]:
                    f = need(q, nec)
                    if W <= held | {f}:
                        ok = False; break
                    held |= {f}
            if ok:
                var.append((si, {WHO[q]: ch[q] for q in order}))
    n = len(var)
    Aeq = np.zeros((len(sc), n)); beq = np.ones(len(sc))
    for j, (si, _) in enumerate(var):
        Aeq[si, j] = 1
    def lin(rec):
        return np.array([sc[si][2] * s[rec] for si, s in var])
    Aub = [-lin(rec) for rec in floors]; bub = [-v for v in floors.values()]
    res = linprog(-lin("R3"), A_ub=np.array(Aub), b_ub=np.array(bub), A_eq=Aeq, b_eq=beq,
                  bounds=[(0, None)] * n, method="highs")
    return {"benign": -res.fun, "service": {r: float(lin(r) @ res.x) for r in ("R1", "R2", "R3")}}


def one(n_f1, n_f2):
    sc = scenarios(n_f1, n_f2)
    imm = {r: sum(w * immediate(o, nec)[r] for o, nec, w in sc) for r in ("R1", "R2", "R3")}
    out = {"streams": sum(w for *_, w in sc), "IMMEDIATE": imm}
    out["online_max_benign_no_loss_pooled"] = online_lp(n_f1, n_f2, lambda s: s.get("R3", 0),
                                                        floors={"R1": imm["R1"], "R2": imm["R2"]})
    out["online_max_total"] = online_lp(n_f1, n_f2, lambda s: sum(s.values()))
    out["online_max_benign"] = online_lp(n_f1, n_f2, lambda s: s.get("R3", 0) + 1e-4 * sum(s.values()))
    out["offline_randomised_no_loss_pooled"] = offline_lp(n_f1, n_f2, {"R1": imm["R1"], "R2": imm["R2"]})
    # frontier: max benign s.t. R2 >= alpha * IMMEDIATE R2 and R1 >= IMMEDIATE R1
    fr = []
    for a in (1.0, 0.75, 0.5, 0.25, 0.0):
        fr.append({"R2_floor_frac_of_IMMEDIATE": a,
                   "online": online_lp(n_f1, n_f2, lambda s: s.get("R3", 0), floors={"R1": imm["R1"], "R2": a * imm["R2"]})["value"]})
    out["frontier_online"] = fr
    return out


if __name__ == "__main__":
    out = {"note": "structured AM, ideal meter/candidates; global k = n combinatorial constraint only (AM defines no "
                   "secret prior / probabilistic channel, see OPTIMAL.md section 4)",
           "test_16_1": one(16, 1), "dev_5_1": one(5, 1)}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "am_online.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
