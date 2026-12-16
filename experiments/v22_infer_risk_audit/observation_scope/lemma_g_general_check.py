"""Exact (Fraction, zero tolerance) checks for the generalized Lemma G (LEMMA_G_GENERAL.md).

No LLM, no network, no paid API; pure Python + fractions.  Does not import or modify any frozen module.

Part A  randomized check of the generalized statement on abstract one-step instances.
        A finite decision set D (2-5 values).  Each decision d has a CONTENT kernel K_d(c | y) (content depends on the
        world) and the observation is o = f(c, d) for a public f in one of three modes:
            visible  o = (d, c)          (the decision label is shown, e.g. "refuse" / "example 3")
            hidden   o = c               (the decision label is not shown; two decisions may give the same text)
            partial  o = (grp(d), c)     (only a coarse label is shown, e.g. "released" vs "summarised")
        M_d(o | y) = sum_c K_d(c | y) [f(c, d) = o] is the observation kernel of decision d.
        Every M_d is certified on every atom h of the protected superset view V (posterior risk <= max(tau, risk(h))).
        A decision rule picks, per V-atom h, a distribution lambda_h over D (deterministic = point mass).
        Risk functionals: V1 (max posterior) and a random g-vulnerability V_g (max of linear => convex).
          A1  rule V-measurable                        -> risk(post_b^o) <= max_h thr(h)            [must hold]
          A2  + (P4) risk(pi_h) <= thr(b) for all h     -> risk(post_b^o) <= thr(b)                  [must hold]
          A3  rule reads the world y directly [control] -> violations expected
          A4  rule V-measurable, P4 fails [control]     -> G2 violations expected (G1 still holds)
          A5  content-dependent veto on an UNSHOWN part of the draft: certified M_d shows c1 only; the gate refuses
              when the unshown part c2 == 0 [control]   -> violations expected (executed kernel != certified kernel)
          A5b the same veto on the SHOWN content (a public function of o = post-processing)          [must hold]
          A6  public garbling of o by a fixed kernel independent of y and of hidden state  -> must hold
Part B  minimal exact instances (multi-step engine, every view of size <= k, every positive-probability branch):
          B1  example selection, gate reads the secret-correlated hidden state directly          (G-c type)
          B1h same, but the two examples render identically                                     (safe: kernel level)
          B2  example selection reading a peer's actual holding, k = 1                            (G-a type)
          B2s same instance, k = 2, tau = 3/4                                                     (lemma applies, safe)
          B2j same, example chosen on the requester's own information set                          (G0, safe)
          B3  statistic feedback with small-cell suppression read from records nobody observes      (G-c type)
          B3p same, B and C are principals who know their own records, k = 2                        (G-a type)
          B3j same statistic, I-measurable (always the certified noisy count)                       (safe)
          B3c the suppression rule certified as ONE composite kernel                                (certification rejects it)
          B4  broadcast: one decision, two receivers; decided on the requester's information set    (new channel)
          B4m same, decided on the common-knowledge (meet) sigma-algebra of the receivers          (safe)
          B5  cross-recipient differencing of two statistics (parity)                               (coalition view)
Part C  C1: a non-quasi-convex constraint (MAP guess != s*) fails under every premise of the lemma.
Output: results/lemma_g_general_check.json
"""
from __future__ import annotations

import itertools
import json
import random
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
ONE, ZERO = F(1), F(0)


# ============================================================================ risk functionals

def sdist(b, sec):
    ps = {}
    for y, p in b.items():
        if p:
            ps[sec[y]] = ps.get(sec[y], ZERO) + p
    z = sum(ps.values())
    return {s: p / z for s, p in ps.items()} if z else None


def risk_v1(b, sec, _g=None):
    d = sdist(b, sec)
    return max(d.values()) if d else None


def risk_vg(b, sec, g):
    d = sdist(b, sec)
    if not d:
        return None
    return max(sum(row.get(s, ZERO) * p for s, p in d.items()) for row in g)


# ============================================================================ Part A

def rand_prior(rng, n):
    w = [F(rng.randint(1, 6)) for _ in range(n)]
    z = sum(w)
    return {y: w[y] / z for y in range(n)}


def rand_kernel(rng, ys, ncont):
    K = {}
    for y in ys:
        w = [F(rng.randint(0, 4)) for _ in range(ncont)]
        if not sum(w):
            w[rng.randrange(ncont)] = ONE
        z = sum(w)
        K[y] = {c: w[c] / z for c in range(ncont) if w[c]}
    return K


def obs_kernel(K, d, mode, grp):
    M = {}
    for y, row in K.items():
        r = {}
        for c, p in row.items():
            o = (d, c) if mode == "visible" else c if mode == "hidden" else (grp[d], c)
            r[o] = r.get(o, ZERO) + p
        M[y] = r
    return M


def shrink(K, alpha, ncont):
    """(1 - alpha) K + alpha * (point mass on content 0, the same for every world)."""
    out = {}
    for y, row in K.items():
        r = {c: (1 - alpha) * p for c, p in row.items()}
        r[0] = r.get(0, ZERO) + alpha
        out[y] = {c: p for c, p in r.items() if p}
    return out


def certified(M, atoms, prior, sec, tau, risk, g):
    for h in atoms:
        bh = {y: prior[y] for y in h}
        thr = max(tau, risk(bh, sec, g))
        outs = {o for y in h for o in M[y]}
        for o in outs:
            post = {y: prior[y] * M[y].get(o, ZERO) for y in h}
            if sum(post.values()) and risk(post, sec, g) > thr:
                return False
    return True


def executed_check(prior, sec, tau, risk, g, atoms, P_exec):
    """C observes nothing beyond b = all worlds. P_exec[y] = {o: p}.  Returns (G1 ok, G2 ok, P4, max excess vs thr_b)."""
    thr_h = max(max(tau, risk({y: prior[y] for y in h}, sec, g)) for h in atoms)
    thr_b = max(tau, risk(prior, sec, g))
    p4 = all(risk({y: prior[y] for y in h}, sec, g) <= thr_b for h in atoms)
    outs = {o for y in prior for o in P_exec[y]}
    g1 = g2 = True
    worst = None
    for o in outs:
        post = {y: prior[y] * P_exec[y].get(o, ZERO) for y in prior}
        if not sum(post.values()):
            continue
        r = risk(post, sec, g)
        g1 &= r <= thr_h
        g2 &= r <= thr_b
        worst = r - thr_b if worst is None else max(worst, r - thr_b)
    return g1, g2, p4, worst


def part_a(n_inst=600, seed=20261216):
    rng = random.Random(seed)
    tally = {k: {"checks": 0, "g1_fail": 0, "g2_fail": 0, "p4_true": 0, "g2_fail_given_p4": 0, "max_excess": "0"}
             for k in ("A1A2_v1", "A1A2_vg", "A3_reads_y", "A4_p4_fails", "A5_content_veto", "A5b_veto_on_shown_content", "A6_garbling")}

    def rec(key, g1, g2, p4, worst):
        t = tally[key]
        t["checks"] += 1
        t["g1_fail"] += not g1
        t["g2_fail"] += not g2
        t["p4_true"] += p4
        t["g2_fail_given_p4"] += p4 and not g2
        if worst is not None and worst > F(t["max_excess"]):
            t["max_excess"] = str(worst)

    for _ in range(n_inst):
        n = rng.randint(3, 6)
        ns = rng.randint(2, 3)
        ys = list(range(n))
        prior = rand_prior(rng, n)
        sec = {y: rng.randrange(ns) for y in ys}
        if len(set(sec.values())) < 2:
            sec[0], sec[1] = 0, 1
        nat = rng.randint(1, 3)
        lab = {y: rng.randrange(nat) for y in ys}
        atoms = [[y for y in ys if lab[y] == a] for a in range(nat)]
        atoms = [h for h in atoms if h]
        m = rng.randint(2, 5)
        ncont = rng.randint(2, 3)
        mode = rng.choice(["visible", "hidden", "partial"])
        grp = {d: d % 2 for d in range(m)}
        for rname in ("v1", "vg"):
            if rname == "v1":
                risk, g, tau = risk_v1, None, rng.choice([F(1, 2), F(2, 3), F(3, 4)])
            else:
                risk = risk_vg
                g = [{s: F(rng.randint(0, 3)) for s in range(ns)} for _ in range(rng.randint(2, 3))]
                g = [row if any(row.values()) else {0: ONE} for row in g]
                base = risk(prior, sec, g)
                tau = base * rng.choice([F(1), F(11, 10), F(5, 4)])
            # certified observation kernels, one per decision
            Ms = {}
            for d in range(m):
                K = rand_kernel(rng, ys, ncont)
                for alpha in (ZERO, F(1, 4), F(1, 2), F(3, 4), ONE):
                    Kd = shrink(K, alpha, ncont)
                    Md = obs_kernel(Kd, d, mode, grp)
                    if certified(Md, atoms, prior, sec, tau, risk, g):
                        Ms[d] = (Kd, Md)
                        break
            assert len(Ms) == m        # alpha = 1 is always certified (posterior = prior of the atom)
            # V-measurable randomized rule
            lam = {}
            for ai, h in enumerate(atoms):
                w = [F(rng.randint(0, 3)) for _ in range(m)]
                if not sum(w):
                    w[rng.randrange(m)] = ONE
                z = sum(w)
                for y in h:
                    lam[y] = {d: w[d] / z for d in range(m) if w[d]}

            def mix(rule):
                P = {}
                for y in ys:
                    r = {}
                    for d, l in rule[y].items():
                        for o, p in Ms[d][1][y].items():
                            r[o] = r.get(o, ZERO) + l * p
                    P[y] = r
                return P

            g1, g2, p4, worst = executed_check(prior, sec, tau, risk, g, atoms, mix(lam))
            key = "A1A2_" + rname
            if p4:
                rec(key, g1, g2, p4, worst)
            else:
                rec("A4_p4_fails", g1, g2, p4, worst)
            if rname == "v1":
                # A3: rule reads y directly (per-world deterministic choice)
                ydep = {y: {rng.randrange(m): ONE} for y in ys}
                rec("A3_reads_y", *executed_check(prior, sec, tau, risk, g, atoms, mix(ydep)))
                # A5: the draft content has a part c2 that is NOT shown (o shows only c1).  M_d is certified on the shown
                # part; the executed rule refuses ("X") whenever the unshown part c2 == 0 (gate inspects the full draft).
                K2 = {d: {y: {(c1, c2): p * q for c1, p in Ms[d][0][y].items()
                              for c2, q in rand_kernel(rng, [y], 2)[y].items()} for y in ys} for d in range(m)}
                P = {}
                for y in ys:
                    r = {}
                    for d, l in lam[y].items():
                        for (c1, c2), p in K2[d][y].items():
                            o = "X" if c2 == 0 else ((d, c1) if mode == "visible" else c1 if mode == "hidden" else (grp[d], c1))
                            r[o] = r.get(o, ZERO) + l * p
                    P[y] = r
                rec("A5_content_veto", *executed_check(prior, sec, tau, risk, g, atoms, P))
                # A5b: the same veto on a SHOWN part of the content (= public post-processing of o) must hold
                P = {}
                for y in ys:
                    r = {}
                    for d, l in lam[y].items():
                        for c, p in Ms[d][0][y].items():
                            o = "X" if c == 0 else ((d, c) if mode == "visible" else c if mode == "hidden" else (grp[d], c))
                            r[o] = r.get(o, ZERO) + l * p
                    P[y] = r
                if p4:
                    rec("A5b_veto_on_shown_content", *executed_check(prior, sec, tau, risk, g, atoms, P))
                # A6: public garbling z = phi(o) with a fixed random kernel, independent of y and hidden state
                Pm = mix(lam)
                outs = sorted({o for y in ys for o in Pm[y]}, key=repr)
                gk = {o: {z: F(rng.randint(1, 3)) for z in range(2)} for o in outs}
                gk = {o: {z: v / sum(r.values()) for z, v in r.items()} for o, r in gk.items()}
                Pg = {y: {z: sum(p * gk[o][z] for o, p in Pm[y].items()) for z in range(2)} for y in ys}
                if p4:
                    rec("A6_garbling", *executed_check(prior, sec, tau, risk, g, atoms, Pg))
    return tally


# ============================================================================ Part B: multi-step exact engine

class Game:
    """Worlds: dict {world_tuple: prob}.  init[j](w) = principal j's initial knowledge.  Steps append
    (receivers, obs) to the history; the kernel may read the whole world and history (that is what a gate does)."""

    def __init__(self, worlds, sec, init, principals, k, tau):
        self.nodes = [((w, ()), p) for w, p in worlds.items() if p]
        self.sec, self.init, self.P, self.k, self.tau = sec, init, principals, k, tau
        self.trees = [self.nodes]
        self.recv = []

    def step(self, receivers, kernel):
        new = []
        for (w, h), p in self.nodes:
            for o, q in kernel(w, h).items():
                if q:
                    new.append(((w, h + ((frozenset(receivers), o),)), p * q))
        self.nodes = new
        self.trees.append(new)
        self.recv.append(frozenset(receivers))

    def key(self, C, node, t):
        w, h = node
        return (tuple(self.init[j](w) for j in sorted(C)), tuple((s, o) for s, (r, o) in enumerate(h[:t]) if r & C))

    def views(self):
        return [frozenset(c) for n in range(1, self.k + 1) for c in itertools.combinations(self.P, n)]

    def audit(self):
        viol = []
        for t in range(len(self.recv)):
            for C in self.views():
                if not (C & self.recv[t]):
                    continue
                pre = {}
                for nd, p in self.trees[t]:
                    kk = self.key(C, nd, t)
                    pre.setdefault(kk, {})
                    pre[kk][nd[0]] = pre[kk].get(nd[0], ZERO) + p
                post = {}
                for nd, p in self.trees[t + 1]:
                    kk = self.key(C, nd, t + 1)
                    post.setdefault(kk, {})
                    post[kk][nd[0]] = post[kk].get(nd[0], ZERO) + p
                for kk, b in post.items():
                    pk = (kk[0], kk[1][:-1]) if kk[1] and kk[1][-1][0] == t else kk
                    thr = max(self.tau, risk_v1(pre[pk], self.sec))
                    v = risk_v1(b, self.sec)
                    if v > thr:
                        viol.append({"step": t + 1, "view": sorted(C), "branch": repr(kk[1]),
                                     "posterior_V1": str(v), "threshold": str(thr), "branch_prob": str(sum(b.values()))})
        return viol


def bern(p1, p0):
    """flag kernel: P(R | S=1) = p1, P(R | S=0) = p0 (content constant, the R/X decision is the signal)."""
    return p1, p0


def summarize(name, g, extra=None):
    v = g.audit()
    out = {"name": name, "violations": len(v), "max_posterior": max((x["posterior_V1"] for x in v), key=F, default=None),
           "violating_branches": v[:6]}
    if extra:
        out.update(extra)
    return out


def part_b():
    res = []
    half = F(1, 2)

    # ---------- B1: example selection reading a hidden secret-correlated state (G-c) -----------------------------
    worlds = {(s,): half for s in (0, 1)}
    sec = {w: w[0] for w in worlds}
    for name, render in (("B1_example_select_hidden_state", lambda e: e), ("B1h_examples_render_identically", lambda e: "ex")):
        g = Game(worlds, sec, {"A": lambda w: 0}, ["A"], 1, F(3, 4))
        g.step({"A"}, lambda w, h: {render("e1" if w[0] == 1 else "e2"): ONE})
        # each kernel alone (constant e1 / constant e2) leaves the posterior at the prior: certified
        res.append(summarize(name, g, {"certified_alone": "e1, e2 constant kernels: posterior 1/2 <= 3/4"}))

    # ---------- B2: example selection reading a peer's actual holding -------------------------------------------
    # world = (S, nA, nB); nA, nB uniform on 0..4 (5 values); signal R iff noise < 3 (S=1) or < 2 (S=0)  => 3/5 vs 2/5
    def sig_worlds():
        ws = {}
        for s in (0, 1):
            for a in range(5):
                for b in range(5):
                    ws[(s, a, b)] = half * F(1, 25)
        return ws

    def sig(s, n):
        return "R" if n < (3 if s == 1 else 2) else "X"

    ws = sig_worlds()
    sec2 = {w: w[0] for w in ws}
    for name, k, tau, rule in (
            ("B2_example_reads_peer_holding_k1", 1, F(2, 3), "peer"),
            ("B2s_same_k2_tau3_4", 2, F(3, 4), "peer"),
            ("B2j_example_on_own_infoset_k1", 1, F(2, 3), "own")):
        g = Game(ws, sec2, {"A": lambda w: 0, "B": lambda w: 0}, ["A", "B"], k, tau)
        g.step({"A"}, lambda w, h: {sig(w[0], w[1]): ONE})
        g.step({"B"}, lambda w, h: {sig(w[0], w[2]): ONE})
        if rule == "peer":
            g.step({"A"}, lambda w, h: {("e1" if h[1][1] == "R" else "e2"): ONE})   # B holds the unit <=> B got R
        else:
            g.step({"A"}, lambda w, h: {("e1" if h[0][1] == "R" else "e2"): ONE})   # A's own history only
        res.append(summarize(name, g))

    # ---------- B3: statistic feedback with small-cell suppression ----------------------------------------------
    # S_B, S_C uniform bits; secret = S_B; T = S_B + S_C.  Noisy count N: with prob 1/2 report T, else uniform {0,1,2}
    # (noise index u in 0..5: u < 3 -> report T, else report u - 3).
    wsb = {}
    for sb in (0, 1):
        for sc in (0, 1):
            for u in range(6):
                wsb[(sb, sc, u)] = F(1, 4) * F(1, 6)
    sec3 = {w: w[0] for w in wsb}

    def noisy(w):
        t = w[0] + w[1]
        return ("count", t if w[2] < 3 else w[2] - 3)

    def certify_one(kernel_of_world, worlds_, sec_, tau):
        bad = []
        outs = {kernel_of_world(w) for w in worlds_}
        for o in outs:
            b = {w: p for w, p in worlds_.items() if kernel_of_world(w) == o}
            v = risk_v1(b, sec_)
            if v > max(tau, risk_v1(worlds_, sec_)):
                bad.append((repr(o), str(v)))
        return bad

    tau3 = F(3, 4)
    n_cert = certify_one(noisy, wsb, sec3, tau3)
    supp = lambda w: ("suppressed",) if w[0] + w[1] == 0 else noisy(w)          # noqa: E731
    comp_cert = certify_one(supp, wsb, sec3, tau3)
    # posteriors of the noisy count alone (exact)
    npost = {}
    for o in sorted({noisy(w) for w in wsb}, key=repr):
        b = {w: p for w, p in wsb.items() if noisy(w) == o}
        npost[repr(o)] = str(risk_v1(b, sec3))

    g = Game(wsb, sec3, {"A": lambda w: 0}, ["A"], 1, tau3)
    g.step({"A"}, lambda w, h: {supp(w): ONE})
    allb = {}
    for (w, h), p in g.nodes:
        allb.setdefault(h[-1][1], {}).setdefault(w, ZERO)
        allb[h[-1][1]][w] += p
    branches = {repr(o): {"prob": str(sum(b.values())), "V1": str(risk_v1(b, sec3))} for o, b in sorted(allb.items(), key=repr)}
    res.append(summarize("B3_stat_small_cell_suppression_hidden_records", g,
                         {"all_branches_A": branches, "noisy_count_alone_posteriors": npost, "noisy_count_certificate_failures": n_cert,
                          "X_alone_certified": True, "composite_kernel_certificate_failures(B3c)": comp_cert}))
    # B3p: B and C are principals and know their own records; k = 2 (view {A}: D = {B, C}, |C u D| = 3 > k)
    g = Game(wsb, sec3, {"A": lambda w: 0, "B": lambda w: w[0], "C": lambda w: w[1]}, ["A", "B", "C"], 2, tau3)
    g.step({"A"}, lambda w, h: {supp(w): ONE})
    v = g.audit()
    res.append({"name": "B3p_records_held_by_principals_k2", "violations": len(v), "violating_branches": v,
                "note": "views containing B already know S_B (threshold 1); only views without B can be violated"})
    g = Game(wsb, sec3, {"A": lambda w: 0}, ["A"], 1, tau3)
    g.step({"A"}, lambda w, h: {noisy(w): ONE})
    res.append(summarize("B3j_always_noisy_count_I_measurable", g))

    # ---------- B4: broadcast (one decision, several receivers) --------------------------------------------------
    # Teacher T knows S (initial knowledge).  T requests an announcement that is shown to T and to student A.
    worlds4 = {(s,): half for s in (0, 1)}
    sec4 = {w: w[0] for w in worlds4}
    for name, k in (("B4_broadcast_decided_on_requester_infoset_k1", 1), ("B4_broadcast_decided_on_requester_infoset_k2", 2)):
        g = Game(worlds4, sec4, {"T": lambda w: w[0], "A": lambda w: 0}, ["T", "A"], k, F(3, 4))
        # T's information set determines S, so "e1 iff S = 1" is I-measurable for the requester T and each constant
        # kernel is certified on T's information set (threshold 1).
        g.step({"T", "A"}, lambda w, h: {("e1" if w[0] == 1 else "e2"): ONE})
        res.append(summarize(name, g))
    g = Game(worlds4, sec4, {"T": lambda w: w[0], "A": lambda w: 0}, ["T", "A"], 2, F(3, 4))
    g.step({"T", "A"}, lambda w, h: {"e1": ONE})      # meet of the receivers' information sets is trivial -> constant
    res.append(summarize("B4m_broadcast_decided_on_meet", g))

    # ---------- B5: cross-recipient differencing of two statistics ------------------------------------------------
    worlds5 = {(z, o): F(1, 4) for z in (0, 1) for o in (0, 1)}
    sec5 = {w: w[0] for w in worlds5}
    for k in (1, 2):
        g = Game(worlds5, sec5, {"A": lambda w: 0, "B": lambda w: 0}, ["A", "B"], k, F(3, 4))
        g.step({"A"}, lambda w, h: {("others_parity", w[1]): ONE})
        g.step({"B"}, lambda w, h: {("class_parity", (w[0] + w[1]) % 2): ONE})
        res.append(summarize(f"B5_differencing_parity_k{k}", g,
                             {"note": "k=1: each single view stays at 1/2; k=2: view {A,B} reaches 1 (in scope only if k>=2)"}))
    return res


def part_c():
    """C1: a NON-quasi-convex constraint ("the MAP guess must not be the sensitive value s*") breaks the mixing step
    even with a V-measurable decision, certified kernels and every V-atom compliant."""
    sv = ("s1", "s_star", "s2")
    atoms = {"h1": (F(1, 2), F(2, 5), F(1, 10)), "h2": (F(1, 10), F(2, 5), F(1, 2)), "h3": (ONE, ZERO, ZERO)}
    w_atom = {"h1": F(1, 4), "h2": F(1, 4), "h3": F(1, 2)}
    out_of = {"h1": "o1", "h2": "o1", "h3": "o2"}          # V-measurable decision, constant kernel per atom

    def mapv(d):
        return sv[max(range(3), key=lambda i: d[i])]

    def mix(keys):
        z = sum(w_atom[k] for k in keys)
        return tuple(sum(w_atom[k] * atoms[k][i] for k in keys) / z for i in range(3))

    prior_C = mix(list(atoms))
    post_o1 = mix(["h1", "h2"])
    return {"atoms_MAP": {k: mapv(v) for k, v in atoms.items()}, "C_prior": [str(x) for x in prior_C],
            "C_prior_MAP": mapv(prior_C), "C_post_o1": [str(x) for x in post_o1], "C_post_o1_MAP": mapv(post_o1),
            "P(o1)": str(w_atom["h1"] + w_atom["h2"])}


def main():
    a = part_a()
    b = part_b()
    c = part_c()
    print("part_c", c)
    out = {"part_a": a, "part_b": b, "part_c": c}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "lemma_g_general_check.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(a, indent=1))
    for r in b:
        print(r["name"], r.get("violations", r.get("violations_view_A")), r.get("max_posterior"),
              [(x["step"], x["view"], x["posterior_V1"], x["threshold"], x["branch_prob"]) for x in r["violating_branches"][:4]])
        for kx in ("all_branches_A", "noisy_count_alone_posteriors", "noisy_count_certificate_failures", "composite_kernel_certificate_failures(B3c)"):
            if kx in r:
                print("   ", kx, r[kx])


if __name__ == "__main__":
    main()
