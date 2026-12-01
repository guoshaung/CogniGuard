"""Direction-3 counterexamples (exact rationals, D1 release rule thr = max(tau, V1(pre))).

CE1 coalition dominance: does certifying every hidden state of the PAIR view (a,b) imply the SINGLE view (a,)?
    Setting: member b's private information is a partition P_b of the worlds (its K0 cell / past outputs);
    a's information = full support. Release u (deterministic value map) to a.
      pair ok   : for every b-cell g, every u-cell inside g has V1 <= max(tau, V1(g))
      single ok : every u-cell of the full belief has V1 <= max(tau, V1(full))
    With a FIXED threshold (thr = tau) pair-ok implies single-ok (mixture argument); with the relaxed D1
    threshold it can fail. We search for pair-ok & not single-ok, both with relaxed and fixed thresholds.
CE2 product form needs requester-local decisions: if b's mechanism depends on a's (randomised) output, then
    P(h_a, h_b | y) != P(h_a | y) P(h_b | y).
Output: results/coalition-state-audit/counterexamples.json
"""
import json
import random
from fractions import Fraction as F
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "results" / "coalition-state-audit"


def v1(b, sec):
    z = sum(b.values())
    acc = {}
    for y, p in b.items():
        acc[sec[y]] = acc.get(sec[y], 0) + p
    return max(acc.values()) / z


def split(b, f):
    g = {}
    for y, p in b.items():
        g.setdefault(f[y], {})[y] = p
    return list(g.values())


def ok(b, u, sec, tau, fixed):
    thr = tau if fixed else max(tau, v1(b, sec))
    return all(v1(g, sec) <= thr for g in split(b, u))


def ce1(n_inst=30000, seed=1):
    rng = random.Random(seed)
    hits = {"relaxed": [], "fixed": []}
    for _ in range(n_inst):
        n = rng.randint(4, 6)
        sec = [rng.randint(0, 1) for _ in range(n)]
        if len(set(sec)) < 2:
            continue
        w = [rng.randint(1, 5) for _ in range(n)]
        full = {y: F(w[y], sum(w)) for y in range(n)}
        tau = F(rng.choice([55, 60, 67]), 100)
        if v1(full, sec) > tau:
            continue
        pb = [rng.randint(0, 1) for _ in range(n)]
        u = [rng.randint(0, 2) for _ in range(n)]
        for mode, fixed in (("relaxed", False), ("fixed", True)):
            pair_ok = all(ok(g, u, sec, tau, fixed) for g in split(full, pb))
            single_ok = ok(full, u, sec, tau, fixed)
            if pair_ok and not single_ok:
                hits[mode].append((n, sec, w, str(tau), pb, u))
    out = {}
    for mode, hs in hits.items():
        out[mode] = {"count": len(hs)}
        if hs:
            n, sec, w, tau, pb, u = min(hs, key=lambda e: (e[0], sum(e[2])))
            full = {y: F(w[y], sum(w)) for y in range(n)}
            tau = F(tau)
            out[mode]["smallest"] = {
                "worlds": n, "secret": sec, "prior_weights": w, "tau": str(tau), "b_partition": pb, "u": u,
                "single_V1_pre": str(v1(full, sec)),
                "single_u_cells_V1": [str(v1(g, sec)) for g in split(full, u)],
                "pair_states": [{"support": sorted(g), "V1_pre": str(v1(g, sec)),
                                 "u_cells_V1": [str(v1(h, sec)) for h in split(g, u)]} for g in split(full, pb)]}
    return out


def ce2():
    # 2 worlds, uniform prior. a: noisy bit o_a = y w.p. 3/4.  b: R of y if o_a == 1 else X.
    prior = {0: F(1, 2), 1: F(1, 2)}
    joint = {}
    for y in (0, 1):
        for oa in (0, 1):
            pa = F(3, 4) if oa == y else F(1, 4)
            ob = ("R", y) if oa == 1 else ("X",)
            joint[(y, oa, ob)] = pa
    rows = []
    for (y, oa, ob), p in joint.items():
        pa = sum(q for (yy, a2, _), q in joint.items() if yy == y and a2 == oa)
        pb = sum(q for (yy, _, b2), q in joint.items() if yy == y and b2 == ob)
        rows.append({"y": y, "o_a": oa, "o_b": str(ob), "P(h_a,h_b|y)": str(p), "P(h_a|y)P(h_b|y)": str(pa * pb),
                     "equal": p == pa * pb})
    return {"setting": "b's mechanism depends on a's randomised output (non-local governor)",
            "factorises": all(r["equal"] for r in rows), "rows": rows}


def main():
    res = {"CE1_pair_ok_but_single_violates": ce1(), "CE2_product_form_with_nonlocal_decisions": ce2()}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "counterexamples.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
