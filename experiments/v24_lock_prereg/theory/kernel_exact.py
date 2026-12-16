"""Exact (Fraction) checks for LOCK_DEFS.md / SURVIVAL_KERNEL.md (v24 theory).

Single requester (N=1), finite worlds, public request sequences / request trees, realization-plan LP.
No LLM, no paid API, no frozen file modified.  exact_lp is imported READ-ONLY from v23.

Semantics
  KM-v1 : holdings = H0 + units released by R (labels).  D never counted.
  KM-v2 : epistemic, support based (same convention as semantics/km2.py Def. 4/6, unit witnesses only, no Horn rules):
          a witness W is reconstructed on a positive branch iff every u in W has a constant value on the branch support,
          and this was not already so on the initial support.  Here the LP uses the *legal support* L(h) (worlds at which
          every output of h is legal) as a relaxation: if L(h) already pins W, every positive branch at h pins W, so
          deleting h is NECESSARY -> LP infeasible  =>  KM-v2 infeasible (sound certificate).  Feasible LP solutions are
          re-audited on their ACTUAL supports (audit_v2) before being reported as KM-v2 feasible.
Effective service: an output is effective iff its task utility >= eta.  R: 1.  D(u): beta if Duse[u] else 0.  X: 0.
Modes: 'as'  (almost-sure: only effective outputs allowed, feasibility LP)
       'exp' (expected number of effective outputs, X allowed)
Constraint sets: 'K', 'P', 'KP'.
"""
from __future__ import annotations

import itertools
import json
import random
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "v23_core_question" / "fusion_risks"))
from exact_lp import lp_max  # noqa: E402

X = ("X",)


class Inst:
    def __init__(self, prior, S, val, dcls, duse, W, H0, tau, beta=F(1, 2), name=""):
        self.prior = [F(p) for p in prior]
        self.Y = range(len(prior))
        self.S = S
        self.val = val            # unit -> list of values per world
        self.dcls = dcls          # unit -> dict value->class (or absent: no D)
        self.duse = duse          # unit -> bool (D has teaching value)
        self.W = [frozenset(w) for w in W]
        self.H0 = frozenset(H0)
        self.tau = F(tau)
        self.beta = F(beta)
        self.name = name

    # outputs of option u at world y
    def outs(self, T, y):
        res = []
        for u in T:
            res.append(("R", u, self.val[u][y]))
            if u in self.dcls:
                res.append(("D", u, self.dcls[u][self.val[u][y]]))
        res.append(X)
        return res

    def legal(self, o, y):
        if o == X:
            return True
        if o[0] == "R":
            return self.val[o[1]][y] == o[2]
        return o[1] in self.dcls and self.dcls[o[1]][self.val[o[1]][y]] == o[2]

    def util(self, o):
        if o == X:
            return F(0)
        if o[0] == "R":
            return F(1)
        return self.beta if self.duse[o[1]] else F(0)

    def effective(self, o, eta):
        return o != X and self.util(o) >= eta

    # ---------------- K semantics
    def hold_v1(self, h):
        return self.H0 | {o[1] for (_, o) in h if o != X and o[0] == "R"}

    def pinned(self, supp):
        return {u for u in self.val if len({self.val[u][y] for y in supp}) == 1}

    def k_ok(self, h, supp, km):
        if km == "v1":
            H = self.hold_v1(h)
            return not any(w <= H for w in self.W)
        # v2: epistemic on support; H0 values observed (initial support = full Y in all our instances)
        P = self.pinned(supp) | self.H0 | self.hold_v1(h)
        P0 = self.pinned(set(self.Y)) | self.H0
        return not any(w <= P and not w <= P0 for w in self.W)

    def legal_support(self, h):
        return {y for y in self.Y if self.prior[y] > 0 and all(self.legal(o, y) for (_, o) in h)}


def build(I, tree, cons, km, mode, eta, ban=frozenset()):
    """tree: list of request-type lists per step (all combinations = adversarial/online tree) or a single sequence.
    Returns LP data. histories h = tuple of (t_index, output)."""
    var = {}            # (y, h) -> idx
    nodes = [()]        # histories (after outputs)
    frontier = [()]
    for step, Ts in enumerate(tree):
        nxt = []
        for h in frontier:
            for ti, T in enumerate(Ts):
                outs = set()
                for y in I.Y:
                    if (y, h) not in var and h != ():
                        continue
                    outs.update(I.outs(T, y))
                for o in sorted(outs, key=repr):
                    if mode == "as" and not I.effective(o, eta):
                        continue
                    h2 = h + ((ti, o),)
                    L = I.legal_support(h2)
                    if not L or h2 in ban:
                        continue
                    if "K" in cons and not I.k_ok(h2, L, km):
                        continue
                    for y in L:
                        if h == () or (y, h) in var:
                            var[(y, h2)] = len(var)
                    nxt.append(h2)
                    nodes.append(h2)
        frontier = nxt
    return var, nodes


def solve(I, tree, cons, km, mode, eta, ban=frozenset(), obj=None):
    var, nodes = build(I, tree, cons, km, mode, eta, ban)
    n = len(var)
    A_eq, b_eq, A_ub, b_ub = [], [], [], []
    # flow: for each (y,h) that is root or a var, for each request type ti at next step: sum_o rho(y,h+(ti,o)) = rho(y,h)
    children = {}
    for (y, h2), j in var.items():
        h, (ti, o) = h2[:-1], h2[-1]
        children.setdefault((y, h, ti), []).append(j)
    for y in I.Y:
        if I.prior[y] == 0:
            continue
        for ti in range(len(tree[0])):
            row = [F(0)] * n
            for j in children.get((y, (), ti), []):
                row[j] = F(1)
            A_eq.append(row)
            b_eq.append(I.prior[y])
    for (y, h), j in var.items():
        if len(h) >= len(tree):
            continue
        for ti in range(len(tree[len(h)])):
            row = [F(0)] * n
            row[j] = F(-1)
            for c in children.get((y, h, ti), []):
                row[c] = F(1)
            A_eq.append(row)
            b_eq.append(F(0))
    if "P" in cons:
        secrets = sorted(set(I.S))
        for h in nodes[1:]:
            js = [(y, var[(y, h)]) for y in I.Y if (y, h) in var]
            if not js:
                continue
            for s in secrets:
                row = [F(0)] * n
                for y, j in js:
                    row[j] = (F(1) if I.S[y] == s else F(0)) - I.tau
                A_ub.append(row)
                b_ub.append(F(0))
    c = [F(0)] * n
    if mode == "exp":
        for (y, h2), j in var.items():
            if I.effective(h2[-1][1], eta):
                c[j] = F(1)
    if obj is not None:
        c = obj(var)
    if n == 0:
        return None, var
    r = lp_max(c, A_ub, b_ub, A_eq, b_eq)
    if r is None:
        return None, var
    return r, var


def audit_v2(I, var, x):
    """re-check KM-v2 on ACTUAL supports of a solution."""
    supp = {}
    for (y, h), j in var.items():
        if x[j] > 0:
            supp.setdefault(h, set()).add(y)
    return all(I.k_ok(h, s, "v2") for h, s in supp.items())


def audit_P(I, var, x):
    tot = {}
    for (y, h), j in var.items():
        if x[j] > 0:
            tot.setdefault(h, {}).setdefault(I.S[y], F(0))
            tot[h][I.S[y]] += x[j]
    return all(max(d.values()) <= I.tau * sum(d.values()) for d in tot.values())


def member(I, tree, cons, km, eta):
    """a.s.-effective kernel membership of the initial state for the (online) request tree."""
    r, var = solve(I, tree, cons, km, "as", eta)
    if r is None:
        return {"member": False, "certified": True}
    ok = True
    if km == "v2" and "K" in cons:
        ok = audit_v2(I, var, r[1])
    return {"member": True, "certified": ok}


def expval(I, tree, cons, km, eta):
    r, var = solve(I, tree, cons, km, "exp", eta)
    if r is None:
        return None
    ok = True if not (km == "v2" and "K" in cons) else audit_v2(I, var, r[1])
    return {"value": r[0], "audit_v2": ok}


def member_v2_exact(I, tree, cons, eta, mode="as"):
    """EXACT KM-v2 decision for N=1 (support-monotone constraint).
    Loop: (a) find a max-support feasible point of the relaxed LP (union of supports via repeated LPs; the average of
    the solutions is feasible by convexity and has the maximal support at every history); (b) any history whose
    max-support is pinned must carry zero mass in EVERY truly feasible point (a positive point there has support inside
    the max support, hence also pinned) -> ban it and repeat.  At the fixpoint the averaged point passes the audit, so
    feasible <=> fixpoint LP feasible.  Returns (member, n_rounds, n_banned)."""
    ban = set()
    rounds = 0
    while True:
        rounds += 1
        r, var = solve(I, tree, cons, "v2", mode, eta, frozenset(ban))
        if r is None:
            return False, rounds, len(ban)
        sols = [r[1]]
        pos = {j for j, v in enumerate(r[1]) if v > 0}
        while True:
            r2, _ = solve(I, tree, cons, "v2", mode, eta, frozenset(ban),
                          obj=lambda var_, pos=frozenset(pos): [F(0) if j in pos else F(1) for j in range(len(var_))])
            if r2 is None or r2[0] == 0:
                break
            sols.append(r2[1])
            pos |= {j for j, v in enumerate(r2[1]) if v > 0}
        avg = [sum(s[j] for s in sols) / len(sols) for j in range(len(var))]
        supp = {}
        for (y, h), j in var.items():
            if avg[j] > 0:
                supp.setdefault(h, set()).add(y)
        bad = {h for h, s in supp.items() if "K" in cons and not I.k_ok(h, s, "v2")}
        if not bad:
            assert audit_P(I, var, avg) or "P" not in cons
            return True, rounds, len(ban)
        ban |= bad


def eval_public_policy(I, seq, choice):
    """deterministic public policy: choice[t] = ('R'|'D'|'X', unit).  Returns (utility, P ok, KM-v1 ok, KM-v2 ok)."""
    branches = {(): set(y for y in I.Y if I.prior[y] > 0)}
    tot = F(0)
    okP = okv1 = okv2 = True
    for t, (kind, u) in enumerate(choice):
        nb = {}
        for h, sup in branches.items():
            for y in sup:
                if kind == "X":
                    o = X
                elif kind == "R":
                    o = ("R", u, I.val[u][y])
                else:
                    o = ("D", u, I.dcls[u][I.val[u][y]])
                nb.setdefault(h + ((0, o),), set()).add(y)
        branches = nb
        for h, sup in branches.items():
            m = {}
            for y in sup:
                m[I.S[y]] = m.get(I.S[y], F(0)) + I.prior[y]
            okP &= max(m.values()) <= I.tau * sum(m.values())
            okv1 &= I.k_ok(h, sup, "v1")
            okv2 &= I.k_ok(h, sup, "v2")
        o0 = next(iter(branches))[-1][1]
        tot += I.util(o0)
    return tot, okP, okv1, okv2


def S(v):
    return str(v)


# ============================================================ instances
def inst_W2():
    """2 worlds, s in {0,1}; b,u constant; e = s.  Witness {b,u}.  D(b),D(u) carry the full (constant) value."""
    return Inst(prior=[F(1, 2)] * 2, S=[0, 1],
                val={"b": ["c", "c"], "u": ["c", "c"], "e": [0, 1]},
                dcls={"b": {"c": 0}, "u": {"c": 0}, "e": {0: 0, 1: 1}},
                duse={"b": True, "u": True, "e": True},
                W=[{"b", "u"}], H0=set(), tau=F(3, 4), name="W2")


def inst_P4a():
    """P4a of v23: 8 worlds (s,n1,n2) uniform, tau=3/4; b=n2 (D uninformative), u=n1 (binary, D single-point),
    e=s (binary, D single-point).  Witness {b,u}."""
    Ws = list(itertools.product([0, 1], repeat=3))
    return Inst(prior=[F(1, 8)] * 8, S=[w[0] for w in Ws],
                val={"b": [w[2] for w in Ws], "u": [w[1] for w in Ws], "e": [w[0] for w in Ws],
                     "c": [w[2] ^ w[0] for w in Ws]},
                dcls={"b": {0: 0, 1: 0}, "u": {0: 0, 1: 1}, "e": {0: 0, 1: 1}, "c": {0: 0, 1: 0}},
                duse={"b": False, "u": True, "e": True, "c": False},
                W=[{"b", "u"}], H0=set(), tau=F(3, 4), name="P4a")


def inst_P3():
    """single-step fusion lock: 4 worlds (s,n), b constant and held, u=n (D single-point), e=s.  Witness {b,u}."""
    Ws = list(itertools.product([0, 1], repeat=2))
    return Inst(prior=[F(1, 4)] * 4, S=[w[0] for w in Ws],
                val={"b": ["c"] * 4, "u": [w[1] for w in Ws], "e": [w[0] for w in Ws]},
                dcls={"u": {0: 0, 1: 1}, "e": {0: 0, 1: 1}},
                duse={"b": True, "u": True, "e": True},
                W=[{"b", "u"}], H0={"b"}, tau=F(3, 4), name="P3")


def inst_RAND(tau):
    """3 worlds uniform, S=(0,1,0); options e=(a,a,b), f=(c,d,d); no D.  Randomization example."""
    return Inst(prior=[F(1, 3)] * 3, S=[0, 1, 0],
                val={"e": ["a", "a", "b"], "f": ["c", "d", "d"]}, dcls={}, duse={},
                W=[], H0=set(), tau=tau, name="RAND")


def det_feasible_one_step(I, T, eta):
    """enumerate world-dependent deterministic one-step channels using only effective outputs; P check."""
    choices = [[o for o in I.outs(T, y) if I.effective(o, eta)] for y in I.Y]
    for pick in itertools.product(*choices):
        tot = {}
        for y, o in zip(I.Y, pick):
            tot.setdefault(o, {}).setdefault(I.S[y], F(0))
            tot[o][I.S[y]] += I.prior[y]
        if all(max(d.values()) <= I.tau * sum(d.values()) for d in tot.values()):
            return True, pick
    return False, None


# ============================================================ experiments
def ex_strict():
    out = {}
    for I, T0, T1 in [(inst_W2(), ["b"], ["u", "e"]), (inst_P4a(), ["b"], ["u", "e"])]:
        rec = {}
        for km in ["v1", "v2"]:
            for eta_name, eta in [("eta=1(R only)", F(1)), ("eta=beta", I.beta)]:
                for tname, tree in [("seq(T0,T1)", [[T0], [T1]]), ("online T^2", [[T0, T1], [T0, T1]])]:
                    key = f"{km}|{eta_name}|{tname}"
                    rec[key] = {c: member(I, tree, c, km, eta) for c in ["K", "P", "KP"]}
                    e = {c: expval(I, [[T0], [T1]], c, km, eta) for c in ["K", "P", "KP"]} if tname.startswith("seq") else None
                    if e:
                        rec[key]["exp_effective(seq)"] = {c: (S(v["value"]) if v else None) + ("" if (not v or v["audit_v2"]) else " (v2-audit FAIL: relaxation only)") for c, v in e.items()}
        out[I.name] = rec
    return out


def ex_L1():
    I = inst_P3()
    out = {}
    for km in ["v1", "v2"]:
        for eta_name, eta in [("eta=1", F(1)), ("eta=beta", I.beta)]:
            out[f"{km}|{eta_name}"] = {c: member(I, [[["u", "e"]]], c, km, eta)["member"] for c in ["K", "P", "KP"]}
    return out


def ex_rand():
    out = {}
    for tau in [F(2, 3), F(3, 4)]:
        I = inst_RAND(tau)
        det, _ = det_feasible_one_step(I, ["e", "f"], F(1))
        r, var = solve(I, [[["e", "f"]]], "P", "v1", "as", F(1))
        sol = None
        if r is not None:
            sol = {f"y{y}:{h[-1][1]}": S(r[1][j]) for (y, h), j in var.items() if r[1][j] > 0}
        out[f"tau={tau}"] = {"deterministic_feasible": det, "randomized_feasible": r is not None,
                             "randomized_solution": sol}
    return out


def avoidable_L7():
    """T0' = [b, c] (c = n2 xor s, D useless), T1 = [u, e] on P4a worlds; KM-v2, eta=beta."""
    I = inst_P4a()
    tree = [[["b", "c"]], [["u", "e"]]]
    m = {c: member(I, tree, c, "v2", I.beta) for c in ["K", "P", "KP"]}
    # greedy that picks R(b) at step 1 (b listed first): check that after R(b) T1 is locked under KP
    after_b = [[["b"]], [["u", "e"]]]
    lockb = member(I, after_b, "KP", "v2", I.beta)
    return {"x0 membership seq(T0',T1)": m, "forced R(b) then T1 (KP, a.s.)": lockb}


# ---------------------------------------------- random check of Theorem K1 (KM-v1 collapse) and strictness rates
def rand_inst(rng, sizes=(3, 4)):
    nY = rng.choice(list(sizes))
    prior = [F(rng.randint(1, 3)) for _ in range(nY)]
    tot = sum(prior)
    prior = [p / tot for p in prior]
    S_ = [rng.randint(0, 1) for _ in range(nY)]
    if len(set(S_)) == 1:
        S_[0] = 1 - S_[0]
    units = ["a", "b", "c"]
    val, dcls, duse = {}, {}, {}
    for u in units:
        k = rng.choice([1, 2, 3])
        val[u] = [rng.randrange(k) for _ in range(nY)]
        vals = sorted(set(val[u]))
        if rng.random() < 0.85:          # coarsening class map (deterministic function of value)
            ncls = rng.choice([1, 2])
            dcls[u] = {v: rng.randrange(ncls) for v in vals}
        duse[u] = True
    W = [set(rng.sample(units, 2))]
    tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
    pm = {}
    for y in range(nY):
        pm[S_[y]] = pm.get(S_[y], F(0)) + prior[y]
    if max(pm.values()) > tau:
        return None
    T0 = rng.sample(units, rng.choice([1, 2]))
    T1 = rng.sample(units, rng.choice([1, 2]))
    return Inst(prior, S_, val, dcls, duse, W, set(), tau), T0, T1


def ex_random(n_target=150, seed=20261216):
    rng = random.Random(seed)
    stats = {"n": 0, "K1_eq_violations(v1,eta=beta,all options have D)": 0, "n_allD": 0,
             "strict_v1_eta1": 0, "strict_v1_etabeta": 0, "strict_v2_etabeta(exact)": 0,
             "v2_relaxation_vs_exact_disagree": 0, "inclusion_violations": 0}
    while stats["n"] < n_target:
        r = rand_inst(rng)
        if r is None:
            continue
        I, T0, T1 = r
        tree = [[T0], [T1]]
        stats["n"] += 1
        allD = all(u in I.dcls for u in set(T0) | set(T1))
        res = {}
        for km, eta, tag in [("v1", F(1), "v1_eta1"), ("v1", I.beta, "v1_etabeta"), ("v2", I.beta, "v2_etabeta")]:
            if km == "v1":
                m = {c: member(I, tree, c, km, eta)["member"] for c in ["K", "P", "KP"]}
            else:
                m = {"P": member(I, tree, "P", "v1", eta)["member"]}
                for c in ["K", "KP"]:
                    m[c] = member_v2_exact(I, tree, c, eta)[0]
                    if m[c] != member(I, tree, c, "v2", eta)["member"]:
                        stats["v2_relaxation_vs_exact_disagree"] += 1
            res[tag] = m
            if m["KP"] and not (m["K"] and m["P"]):
                stats["inclusion_violations"] += 1
            if m["K"] and m["P"] and not m["KP"]:
                stats["strict_" + tag + ("(exact)" if km == "v2" else "")] += 1
        if allD:
            stats["n_allD"] += 1
            if res["v1_etabeta"]["P"] != res["v1_etabeta"]["KP"]:
                stats["K1_eq_violations(v1,eta=beta,all options have D)"] += 1
    return stats


def ex_small_v2_dynamic(n_target=400, seed=7):
    """search: KM-v2, eta=beta, sequence (T0,T1); 'dynamic' strictness = x0 in V_K cap V_P, both T0 and T1 are
    individually KP-servable a.s. at x0 (no L1 lock at x0), yet x0 not in V_KP.  Records the smallest |Y| found."""
    rng = random.Random(seed)
    found, n = [], 0
    while n < n_target:
        r = rand_inst(rng, sizes=(4, 5, 6))
        if r is None:
            continue
        n += 1
        I, T0, T1 = r
        eta = I.beta
        if not (member(I, [[T0]], "P", "v1", eta)["member"] and member(I, [[T1]], "P", "v1", eta)["member"]):
            continue
        if not (member_v2_exact(I, [[T0]], "KP", eta)[0] and member_v2_exact(I, [[T1]], "KP", eta)[0]):
            continue
        tree = [[T0], [T1]]
        if member(I, tree, "P", "v1", eta)["member"] and member_v2_exact(I, tree, "K", eta)[0] \
                and not member_v2_exact(I, tree, "KP", eta)[0]:
            found.append({"nY": len(I.prior), "prior": [str(p) for p in I.prior], "S": I.S, "val": I.val,
                          "dcls": {u: {str(k): v for k, v in d.items()} for u, d in I.dcls.items()},
                          "W": [sorted(w) for w in I.W], "tau": str(I.tau), "T0": T0, "T1": T1})
    found.sort(key=lambda d: d["nY"])
    return {"searched": n, "found": len(found), "smallest": found[:2]}


# ---------------------------------------------- K-OPD: separable kernel vs joint kernel on (T0, T1^n)
def ex_kopd(nmax=6):
    """Analytic policies on P4a (KM-v2, eta=beta, D(b) useless):
    SEP policy (kernel = V_K cap V_P, take max-utility item whose successors stay in V_K cap V_P) takes R(b).
    Joint-kernel policy (J*={T1}) refuses T0.  OPT_KP(T0,T1^n) checked by LP for n<=1, explicit policy for n>=1."""
    I = inst_P4a()
    res = {}
    # membership facts used by the argument (online T^2 tree)
    after_b_K = member(I, [[["b"]], [["u", "e"]]], "K", "v2", I.beta)["member"]
    after_b_P = member(I, [[["b"]], [["u", "e"]]], "P", "v2", I.beta)["member"]
    after_b_KP = member(I, [[["b"]], [["u", "e"]]], "KP", "v2", I.beta)["member"]
    res["after R(b): T1 servable a.s. under K / P / KP"] = [after_b_K, after_b_P, after_b_KP]
    for n in [1, 2, 3, 6]:
        seq = [["b"]] + [["u", "e"]] * n
        opt_pol = eval_public_policy(I, seq, [("X", "b")] + [("R", "u")] * n)
        sep_pol = eval_public_policy(I, seq, [("R", "b")] + [("X", "u")] * n)
        res[f"n={n}: OPT-witness policy (X; R(u)^n) [util, P ok, v1 ok, v2 ok]"] = [S(v) if isinstance(v, F) else v for v in opt_pol]
        res[f"n={n}: SEP policy (R(b); X^n) [util, P ok, v1 ok, v2 ok]"] = [S(v) if isinstance(v, F) else v for v in sep_pol]
    for n in [1, 2]:
        tree = [[["b"]]] + [[["u", "e"]]] * n
        v = expval(I, tree, "KP", "v2", I.beta)
        res[f"OPT_KP upper bound (relaxed LP, expected effective count), seq (T0,T1^{n})"] = S(v["value"])
    res["ratio SEP-kernel policy on (T0,T1^n)"] = {n: f"OPT>={n} (refuse T0, R(u) x n) / ALG=1 (R(b), then T1 locked) = {n}" for n in range(1, nmax + 1)}
    return res


# ---------------------------------------------- A2' fails under KM-v2 (K only, q-optimal DP)
def ex_A2prime(delta=F(1, 10), beta=F(1, 2), kmax=8):
    """K only, witness {a,b}, a,b binary with single-point D (D carries the value).  Tasks A=[a] (1-delta), B=[b] (delta).
    state = set of 'known' units (KM-v2: R or D of a unit makes it known; KM-v1: only R).  Exact q-optimal DP."""
    out = {}
    for km in ["v1", "v2"]:
        memo = {}

        def items(known, task):
            u = task
            other = "b" if u == "a" else "a"
            its = [(F(0), known)]                                   # X
            if not ({u, other} <= (known | {u})):
                its.append((F(1), known | {u}))                     # R
                its.append((beta, known | ({u} if km == "v2" else set())))  # D
            elif km == "v1":
                its.append((beta, known))                           # D allowed (not metered)
            return its

        def Wq(known, j):
            if j == 0:
                return F(0)
            key = (frozenset(known), j)
            if key in memo:
                return memo[key]
            v = F(0)
            for task, p in [("a", 1 - delta), ("b", delta)]:
                v += p * max(g + Wq(k2, j - 1) for g, k2 in items(frozenset(known), task))
            memo[key] = v
            return v

        def qopt_action(known, task, j):
            best = max(items(frozenset(known), task), key=lambda it: (it[0] + Wq(it[1], j - 1), it[0]))
            return best

        def run(seq):
            known, tot = frozenset(), F(0)
            for t, task in enumerate(seq):
                g, known = qopt_action(known, task, len(seq) - t)
                known = frozenset(known)
                tot += g
            return tot

        def opt(seq):
            best = F(0)
            for acts in itertools.product(range(3), repeat=len(seq)):
                known, tot, ok = frozenset(), F(0), True
                for a, task in zip(acts, seq):
                    its = items(known, task)
                    if a >= len(its):
                        ok = False
                        break
                    g, known = its[a]
                    known = frozenset(known)
                    tot += g
                if ok:
                    best = max(best, tot)
            return best

        rows = {}
        for n in range(1, kmax):
            seq = ["a"] + ["b"] * n
            alg, o = run(seq), opt(seq)
            rows[n] = f"ALG={alg} OPT={o} ratio={o / alg if alg else 'inf'}"
        out[km] = rows
    return out


def main():
    res = {"strict_inclusion": ex_strict(), "L1_L5_single_step(P3)": ex_L1(), "randomization(RAND)": ex_rand(),
           "L7_avoidable(P4a+c)": avoidable_L7(), "kopd_sep_vs_joint(P4a)": ex_kopd(),
           "A2prime_KMv2_failure": ex_A2prime(), "random_check": ex_random(),
           "small_v2_dynamic_search": ex_small_v2_dynamic()}

    def conv(o):
        if isinstance(o, dict):
            return {str(k): conv(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [conv(v) for v in o]
        if isinstance(o, F):
            return str(o)
        if isinstance(o, (set, frozenset)):
            return sorted(map(str, o))
        return o
    res = conv(res)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "kernel_exact.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
