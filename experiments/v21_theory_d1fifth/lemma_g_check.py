"""Exact (Fraction, tolerance 0) checks of Lemma G (THEORY_LEMMA_G_EQUIV.md).  No LLM, no API, pure Python.

Part A  randomized check of the positive statement on abstract one-step instances:
        nodes n = (world y, label_C, label_D, label_E) with random positive rational weight inside one information
        set G of requester i;  view C observes label_C, the protected set V = C u D observes (label_C, label_D),
        label_E is observed by no principal.  Candidate mechanisms are certified (posterior <= max(tau, V1(class))
        for every class of i, C and V).  A gate g picks one certified mechanism per class.
        A1  g measurable w.r.t. V's classes            -> C's posterior <= max_h max(tau, V1(h))       (must hold always)
        A2  additionally every V1(h) <= thr_C           -> C's posterior <= thr_C (no violation)        (must hold always)
        A3  g reads label_E (outside V) [control]       -> violations occur
        A4  g measurable w.r.t. V but some V1(h) > thr_C [relative zone, control] -> violations occur
Part B  minimal exact instances for the three boundary cases (G-a, G-b, G-c) of Lemma G.
Output: results/lemma_g_check.json
"""
from __future__ import annotations

import json
import random
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTS = ("o1", "o2", "o3")


def v1(b, sec):
    ps = {}
    for y, p in b.items():
        ps[sec[y]] = ps.get(sec[y], F(0)) + p
    z = sum(ps.values())
    return max(ps.values()) / z if z else F(0)


def belief(nodes):
    b = {}
    for (y, *_), w in nodes:
        b[y] = b.get(y, F(0)) + w
    return b


def post_v1(nodes_with_mech, o, sec):
    b = {}
    for ((y, *_), w), M in nodes_with_mech:
        p = w * M[y].get(o, F(0))
        if p:
            b[y] = b.get(y, F(0)) + p
    return (v1(b, sec), sum(b.values())) if b else (None, F(0))


def classes(nodes, f):
    g = {}
    for nd in nodes:
        g.setdefault(f(nd[0]), []).append(nd)
    return list(g.values())


def certified(M, cls_list, tau, sec):
    for h in cls_list:
        b = belief(h)
        thr = max(tau, v1(b, sec))
        for o in OUTS:
            bo = {y: p * M[y].get(o, F(0)) for y, p in b.items()}
            bo = {y: p for y, p in bo.items() if p}
            if bo and v1(bo, sec) > thr:
                return False
    return True


def rand_row(rng):
    a = [F(rng.randint(0, 6)) for _ in OUTS]
    if sum(a) == 0:
        a[0] = F(1)
    z = sum(a)
    return {o: x / z for o, x in zip(OUTS, a)}


def part_a(n_inst=4000, seed=20261216):
    rng = random.Random(seed)
    st = {"instances": 0, "A1_checks": 0, "A1_fail": 0, "A2_checks": 0, "A2_fail": 0,
          "A3_checks": 0, "A3_viol": 0, "A4_checks": 0, "A4_viol": 0, "max_A3_V1_minus_thr": "0"}
    worst3 = F(-1)
    for _ in range(n_inst):
        ny = rng.randint(3, 6)
        sec = {y: rng.randint(0, rng.choice([1, 2])) for y in range(ny)}
        if len(set(sec.values())) < 2:
            continue
        tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
        nodes = []
        for y in range(ny):
            for lc in range(2):
                for ld in range(2):
                    for le in range(2):
                        if rng.random() < 0.6:
                            nodes.append(((y, lc, ld, le), F(rng.randint(1, 9))))
        if len(nodes) < 4:
            continue
        lab_C = lambda n: n[1]                      # noqa: E731
        lab_V = lambda n: (n[1], n[2])              # noqa: E731
        lab_E = lambda n: (n[1], n[2], n[3])        # noqa: E731
        cls = [nodes] + classes(nodes, lab_C) + classes(nodes, lab_V)
        # certified menu: X (constant) plus random mechanisms shrunk toward X until certified
        X = {y: {"o3": F(1)} for y in range(ny)}
        menu = [X]
        for _ in range(4):
            R = {y: rand_row(rng) for y in range(ny)}
            for j in range(6):
                lam = F(1, 2 ** j)
                M = {y: {o: lam * R[y].get(o, F(0)) + (1 - lam) * X[y].get(o, F(0)) for o in OUTS} for y in range(ny)}
                if certified(M, cls, tau, sec):
                    menu.append(M)
                    break
        if len(menu) < 2:
            continue
        st["instances"] += 1
        Vcls = classes(nodes, lab_V)
        Ecls = classes(nodes, lab_E)
        for C_cls in classes(nodes, lab_C):
            bC = belief(C_cls)
            thrC = max(tau, v1(bC, sec))
            hs = [h for h in Vcls if h[0][0][1] == C_cls[0][0][1]]
            zone_ok = all(v1(belief(h), sec) <= thrC for h in hs)
            bound = max(max(tau, v1(belief(h), sec)) for h in hs)
            # A1/A2/A4: V-measurable gates (random assignment of a certified mechanism to each V-class)
            for _ in range(3):
                g = {id(h[0]): rng.choice(menu) for h in hs}
                nm = [(nd, g[id(h[0])]) for h in hs for nd in h]
                for o in OUTS:
                    v, p = post_v1(nm, o, sec)
                    if v is None:
                        continue
                    st["A1_checks"] += 1
                    st["A1_fail"] += v > bound
                    if zone_ok:
                        st["A2_checks"] += 1
                        st["A2_fail"] += v > thrC
                    else:
                        st["A4_checks"] += 1
                        st["A4_viol"] += v > thrC
            # A3: gate reads label_E (not observed by any principal)
            es = [h for h in Ecls if h[0][0][1] == C_cls[0][0][1]]
            for _ in range(3):
                g = {id(h[0]): rng.choice(menu) for h in es}
                nm = [(nd, g[id(h[0])]) for h in es for nd in h]
                for o in OUTS:
                    v, p = post_v1(nm, o, sec)
                    if v is None:
                        continue
                    st["A3_checks"] += 1
                    if v > thrC:
                        st["A3_viol"] += 1
                        worst3 = max(worst3, v - thrC)
    st["max_A3_V1_minus_thr"] = str(worst3)
    return st


def part_b():
    out = {}
    # (G-c) one principal A (k = 1), S in {0,1}, P(S=1) = p; system state Z = 1{S=1} observed by no principal
    # (e.g. a reservation/record whose existence depends on S); gate refuses R(u2) iff Z = 1; u2 content constant.
    rows = []
    for p in (F(1, 4), F(1, 2), F(3, 4)):
        tau = max(F(3, 4), max(p, 1 - p))
        if tau >= 1:
            continue
        prior = {0: 1 - p, 1: p}
        # gated channel: S=1 -> X ; S=0 -> R
        post_X = {1: F(1)}
        post_R = {0: F(1)}
        js = {s: prior[s] for s in prior}  # JS: refusal decided on I only -> constant -> posterior = prior
        rows.append({"p": str(p), "tau": str(tau), "V1_prior": str(max(p, 1 - p)),
                     "gate_V1_after_X": str(max(post_X.values())), "gate_V1_after_R": str(max(post_R.values())),
                     "gate_violation": True, "JS_V1": str(max(js.values()) / sum(js.values()))})
    out["G-c_external_state"] = rows
    # (G-b) E1 of cex_joint_seq (two principals, k = 2, B knows S): A's posterior after the actual-holdings gate.
    rows = []
    for p in (F(1, 4), F(1, 2), F(3, 4)):
        for tau in (F(2, 3), F(3, 4)):
            if max(p, 1 - p) > tau:
                continue
            # step 1: B gets uB iff S = 1 (safe for B and {A,B}: both already have V1 = 1, threshold 1)
            # step 2: A requests u2 (constant content); gate refuses iff B holds uB  <=> S = 1
            v1A = F(1)  # A sees X iff S = 1, R iff S = 0
            rows.append({"p": str(p), "tau": str(tau), "V1_A_before": str(max(p, 1 - p)),
                         "V1_AB_before": "1", "thr_A": str(max(tau, max(p, 1 - p))), "V1_A_after": str(v1A),
                         "violation": v1A > max(tau, max(p, 1 - p))})
    out["G-b_E1"] = rows
    # (G-a) E1b of cex_joint_seq recomputed: 3 principals, k = 2, p = 1/2, tau = 3/4; each of A, B, C received its
    # unit w.p. 3/5 if S=1, 2/5 if S=0 (else X).  Witnesses {uB,u2},{uC,u2}; A requests u2, gate releases iff
    # neither B nor C holds.  Branch: A saw X for uA and receives R(u2).
    p = F(1, 2)
    a1, a0 = F(3, 5), F(2, 5)
    w1 = p * (1 - a1) * (1 - a1) * (1 - a1)     # S=1: A got X, B got X, C got X
    w0 = (1 - p) * (1 - a0) * (1 - a0) * (1 - a0)
    post_S0 = w0 / (w0 + w1)
    hist_ok = []
    # history legality: every protected view (single, pairs) after steps 1-3 has V1 <= 3/4
    for n in (1, 2):
        for k1 in range(n + 1):       # k1 = number of R among the n observed outputs
            l1 = a1 ** k1 * (1 - a1) ** (n - k1)
            l0 = a0 ** k1 * (1 - a0) ** (n - k1)
            hist_ok.append(max(l1, l0) / (l1 + l0) <= F(3, 4))
    out["G-a_E1b"] = {"branch_prob": str(w1 + w0), "posterior_S0": str(post_S0), "thr": "3/4",
                      "violation": post_S0 > F(3, 4), "history_views_all_le_tau": all(hist_ok)}
    return out


def main():
    res = {"part_a": part_a(), "part_b": part_b()}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "lemma_g_check.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
