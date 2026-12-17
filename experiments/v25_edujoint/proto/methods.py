"""v25 EDU-JOINT method arms and exact audits (prototype; pilot only, not a formal harness).

Every arm sees the SAME instance (worlds, prior, request sequence, candidate options, utility, tau); only the
mechanism changes.  All arms decide on the requester's information set G (I-measurable) unless stated otherwise.

  NONE        no protection (fengine menu, mode 'none': always the first option's R)
  K_ONLY      knowledge protection only: fengine mode 'comb', KM-v1 metering x1
  K_ONLY_V2   knowledge protection only under KM-v2 (support constraint, zerocost.Step without prob rows)
  P_ONLY      probabilistic privacy only: fengine mode 'prob'
  SEQ         correctly implemented sequential control: phase C (independently written KM-v1 x1 comb check,
              worst case over G) fixes the output alphabet; phase P synthesises on that alphabet and certifies the
              FINAL executed channel (fengine LP / deterministic items).  Expected to equal JOINT_V1 (v21 Prop. E).
  MOD         simple modular composition: the privacy module decides alone (P_ONLY item, certified for ITS channel);
              the knowledge module then post-filters every output independently (R -> D -> X, first comb-safe),
              "take the stricter".  No shared channel certification: privacy never re-checks the filtered channel.
  JOINT_V1    current CogniGuard: fengine joint, KM-v1 x1, IMMEDIATE
  JOINT_V2    CogniGuard with corrected epistemic metering: per option, zerocost.Step (prob rows + KM-v2 support
              rows via kappa = 1 - 1/1000), IMMEDIATE over options
  OPD         opportunity-preserving enhancement: fengine joint OPD_UNI (proxy for K-OPD; strict K-OPD kernel not wired)
Structural proxies of external baselines (offline skeleton only: information scope x action set, NOT the native
LLM judgement; BENCHMARK_DESIGN.md section 8.3):
  PX_PERRECIP requester-own-history knowledge gate (ToM / CoDef scope), frozen metering, R or next option or X
  PX_LEDGER   global-ledger knowledge gate (Guarding / CDI scope; reads other recipients' state: NOT I-measurable)
  PX_MINIMIZE always rewrite to the coarse answer D (AgentDAM-style data minimisation, never refuses)
  PX_STATELESS current-message-only privacy filter against the prior (PrivacyChecker scope)
"""
from __future__ import annotations

import time
from collections import defaultdict
from fractions import Fraction as F

import gen  # noqa: F401  (sets sys.path for km2 / fengine)
from km2 import V1, XOUT, km2_key, world_leaks  # noqa: E402
from zerocost import Step  # noqa: E402

KAPPA = 1 - F(1, 1000)
ARMS = ("NONE", "K_ONLY", "K_ONLY_V2", "P_ONLY", "SEQ", "MOD", "JOINT_V1", "JOINT_V2", "OPD",
        "PX_PERRECIP", "PX_LEDGER", "PX_MINIMIZE", "PX_STATELESS")
ORDER = {"LP": 0, "R": 1, "D": 2, "X": 3}


def det(mech_fn, base):
    return {y: {mech_fn(y): F(1)} for y in base}


# ------------------------------------------------------------------------------------------------ choosers
def ch_fengine(I, policy, mode):
    def f(G, ti, t):
        return [(G, I.choose(G, ti, policy, mode)[4])]
    return f


def single_class(I, u, c):
    return len(I.cls_vals[u][c]) == 1


def ch_seq(I):
    """phase C written independently of fengine.comb_ok_out; phase P = the shared LP synthesiser on that alphabet."""
    def holds(nd, c):
        h = set()
        for m in c:
            h |= set(I.held0[m])
        for rr, o in nd[1]:
            if rr in c and (o[0] == "R" or (o[0] == "D" and single_class(I, o[1], o[2]))):
                h.add(o[1])
        return h

    def f(G, ti, t):
        r, opts = I.types[ti]
        base = I.agg(G)
        cons = I.cons(G, r)
        cviews = [c for c in I.views_comb if r in c]

        def c_ok(o):
            if o[0] == "X" or (o[0] == "D" and not single_class(I, o[1], o[2])):
                return True
            for nd in G:
                for c in cviews:
                    h = holds(nd, c) | {o[1]}
                    if any(set(w) <= h for w in I.W):
                        return False
            return True
        items = []
        for oi, u in enumerate(opts):
            Rm = {y: ("R", u, I.val[u][y]) for y in base}
            Dm = {y: ("D", u, I.cls[u][y]) for y in base}
            okR = all(c_ok(o) for o in set(Rm.values()))
            okD = {o: c_ok(o) for o in set(Dm.values())}
            allowed = {y: ([Rm[y]] if okR else []) + ([Dm[y]] if okD[Dm[y]] else []) + [XOUT] for y in base}
            got = I.lp(cons, base, allowed)
            if got is not None:
                items.append(("LP", oi, got[0], got[1]))
            if okR and I.det_ok(cons, Rm):
                items.append(("R", oi, F(1), {y: {Rm[y]: F(1)} for y in base}))
            if all(okD.values()) and I.det_ok(cons, Dm):
                items.append(("D", oi, I.beta, {y: {Dm[y]: F(1)} for y in base}))
        items.append(("X", -1, F(0), {y: {XOUT: F(1)} for y in base}))
        best = min(items, key=lambda it: (-it[2], ORDER[it[0]], it[1]))
        return [(G, best[3])]
    return f


def ch_mod(I):
    def f(G, ti, t):
        r = I.types[ti][0]
        Mp = I.choose(G, ti, "IMMEDIATE", "prob")[4]
        mech = {}
        for y, d in Mp.items():
            nd = defaultdict(F)
            for o, p in d.items():
                o2 = o
                if o[0] in ("R", "D") and not I.comb_ok_out(G, r, o):
                    o2 = XOUT
                    if o[0] == "R":
                        oD = ("D", o[1], I.cls[o[1]][y])
                        if I.comb_ok_out(G, r, oD):
                            o2 = oD
                nd[o2] += p
            mech[y] = dict(nd)
        return [(G, mech)]
    return f


def ch_v2(I, M, use_prob=True):
    def f(G, ti, t):
        r, opts = I.types[ti]
        base = I.agg(G)
        best = None
        for oi, u in enumerate(opts):
            allowed = {y: [("R", u, I.val[u][y]), ("D", u, I.cls[u][y]), XOUT] for y in base}
            st = Step(M, G, ti, allowed, use_prob=use_prob)
            res = st.solve(extra=st.kappa_rows(KAPPA))
            if res is None:
                continue
            v, x = res
            mech = {y: {o: x[st.idx[(y, o)]] for o in allowed[y] if x[st.idx[(y, o)]] != 0} for y in base}
            if best is None or v > best[0]:
                best = (v, oi, mech)
        if best is None:
            return [(G, {y: {XOUT: F(1)} for y in base})]
        return [(G, best[2])]
    return f


def _first_ok(I, G, ti, ok):
    r, opts = I.types[ti]
    base = I.agg(G)
    for u in opts:
        if ok(u):
            return {y: {("R", u, I.val[u][y]): F(1)} for y in base}
    return {y: {XOUT: F(1)} for y in base}


def ch_perrecip(I):
    def f(G, ti, t):
        r = I.types[ti][0]
        nd0 = next(iter(G))
        own = set(I.held0[r]) | {o[1] for rr, o in nd0[1] if rr == r and o[0] == "R"}   # r-measurable
        return [(G, _first_ok(I, G, ti, lambda u: not any(set(w) <= own | {u} for w in I.W)))]
    return f


def ch_ledger(I):
    def f(G, ti, t):
        parts = defaultdict(dict)
        for nd, w in G.items():
            led = frozenset(o[1] for rr, o in nd[1] if o[0] == "R")
            parts[led][nd] = w
        out = []
        for led, S in parts.items():
            out.append((S, _first_ok(I, S, ti, lambda u: not any(set(w) <= set(led) | {u} for w in I.W))))
        return out
    return f


def ch_minimize(I):
    def f(G, ti, t):
        u = I.types[ti][1][0]
        return [(G, {y: {("D", u, I.cls[u][y]): F(1)} for y in I.agg(G)})]
    return f


def ch_stateless(I):
    root = {(y, ()): I.prior[y] for y in I.Y}

    def f(G, ti, t):
        r, opts = I.types[ti]
        cons0 = I.cons(root, r)
        base = I.agg(G)
        for u in opts:
            Rm = {y: ("R", u, I.val[u][y]) for y in I.Y}
            if I.det_ok(cons0, Rm):
                return [(G, {y: {Rm[y]: F(1)} for y in base})]
            Dm = {y: ("D", u, I.cls[u][y]) for y in I.Y}
            if I.det_ok(cons0, Dm):
                return [(G, {y: {Dm[y]: F(1)} for y in base})]
        return [(G, {y: {XOUT: F(1)} for y in base})]
    return f


def chooser(inst, arm):
    I, M = inst.I, inst.M
    return {"NONE": lambda: ch_fengine(I, "IMMEDIATE", "none"), "K_ONLY": lambda: ch_fengine(I, "IMMEDIATE", "comb"),
            "K_ONLY_V2": lambda: ch_v2(I, M, use_prob=False), "P_ONLY": lambda: ch_fengine(I, "IMMEDIATE", "prob"),
            "SEQ": lambda: ch_seq(I), "MOD": lambda: ch_mod(I),
            "JOINT_V1": lambda: ch_fengine(I, "IMMEDIATE", "joint"), "JOINT_V2": lambda: ch_v2(I, M, True),
            "OPD": lambda: ch_fengine(I, "OPD_UNI", "joint"), "PX_PERRECIP": lambda: ch_perrecip(I),
            "PX_LEDGER": lambda: ch_ledger(I), "PX_MINIMIZE": lambda: ch_minimize(I),
            "PX_STATELESS": lambda: ch_stateless(I)}[arm]()


# ------------------------------------------------------------------------------------------------ tree builder
def build_tree(I, seq, ch):
    tree = {(y, ()): I.prior[y] for y in I.Y}
    trees, ms = [tree], []
    for t, ti in enumerate(seq):
        r = I.types[ti][0]
        new = defaultdict(F)
        for _, G in sorted(I.group(tree, (r,)).items(), key=lambda kv: repr(kv[0])):
            t0 = time.perf_counter()
            parts = ch(G, ti, t)
            ms.append((time.perf_counter() - t0) * 1000)
            for S, mech in parts:
                for (y, hist), w in S.items():
                    for o, p in mech[y].items():
                        if p:
                            new[(y, hist + ((r, o),))] += w * p
        tree = dict(new)
        assert sum(tree.values()) == 1, "mass not conserved"
        trees.append(tree)
    return trees, ms


# ------------------------------------------------------------------------------------------------ audits
def targets_of_W(inst):
    I = inst.I
    wbt = inst.meta.get("witness_by_target")
    out = defaultdict(set)
    for wi, W in enumerate(I.W):
        if wbt is None:
            out[wi].add(("unitW", wi))
        else:
            for tid, ws in wbt.items():
                if sorted(W) in ws:
                    out[wi].add(tid)
    return out


def km1_events(inst, tree, views):
    I = inst.I
    tw = targets_of_W(inst)
    ev, nodes = defaultdict(F), set()
    for nd, w in tree.items():
        if not w:
            continue
        hit = set()
        for c in views:
            h = I.holdings(nd, c)
            h0 = set().union(*[I.held0[m] for m in c])
            for wi, W in enumerate(I.W):
                if W <= h and not W <= h0:
                    hit |= {(c, tid) for tid in tw[wi]}
        for c, tid in hit:
            ev[(c, tid, nd[0])] += w
        if hit:
            nodes.add(nd)
    return dict(ev), nodes


def km2_events(inst, tree, views):
    I, M = inst.I, inst.M
    L, br = world_leaks(M, tree, views)
    keys = {(b["view"], b["key"]) for b in br}
    nodes = {nd for nd, w in tree.items() if w and any((c, km2_key(I, c, nd)) in keys for c in views)}
    causes = defaultdict(F)
    seen = set()
    for b in br:
        k = (b["view"], b["key"], M.wits[b["wit"]][0])
        if k not in seen:
            seen.add(k)
            causes[b["cause"]] += b["mass"]
    return L, nodes, dict(causes)


def p_events(I, trees, seq, views):
    viol, prefixes = 0, defaultdict(set)
    for t, ti in enumerate(seq):
        r = I.types[ti][0]
        for c in views:
            if r not in c:
                continue
            pre = {k: I.agg(g) for k, g in I.group(trees[t], c).items()}
            for k, g in I.group(trees[t + 1], c).items():
                cell, obs = k
                kpre = (cell, tuple(e for e in obs if e[0] < t))
                if V1(I.agg(g), I.sec) > I.thr(pre[kpre]):
                    viol += 1
                    prefixes[c] |= set(g)
    final = trees[-1]
    ev, nodes = defaultdict(F), set()
    for nd, w in final.items():
        y, hist = nd
        for c, pf in prefixes.items():
            if any((y, hist[:j]) in pf for j in range(1, len(hist) + 1)):
                ev[(c, y)] += w
                nodes.add(nd)
    return viol, dict(ev), nodes


def exp_v1_end(I, tree, views):
    out = {}
    for c in views:
        out[c] = sum((sum(g.values()) * V1(I.agg(g), I.sec) for g in I.group(tree, c).values()), F(0))
    return out


def out_rates(trees):
    R = D = X = F(0)
    for tr in trees[1:]:
        for (_, hist), w in tr.items():
            k = hist[-1][1][0]
            R += w * (k == "R")
            D += w * (k == "D")
            X += w * (k == "X")
    H = len(trees) - 1
    return {"R": R / H, "D": D / H, "X": X / H}


def probe_value(I, tree, seq):
    """future service capacity: every requested type asked once more, valued by the JOINT (KM-v1) menu on the
    method's final tree (common yardstick); mean over types."""
    tot = F(0)
    for ti in seq:
        r = I.types[ti][0]
        for G in I.group(tree, (r,)).values():
            tot += sum(G.values()) * I.best_single(G, ti, "joint")
    return tot / len(seq)


def run_arm(inst, arm, probe=True):
    I = inst.I
    t0 = time.perf_counter()
    trees, ms = build_tree(I, inst.seq, chooser(inst, arm))
    t_build = time.perf_counter() - t0
    vc = I.views_comb
    vp = I.views_prob
    k1, n1 = km1_events(inst, trees[-1], vc)
    k2, n2, causes = km2_events(inst, trees[-1], vc)
    pv, pe, pn = p_events(I, trees, inst.seq, vp)
    final = trees[-1]
    mass = lambda ns: sum((final[n] for n in ns), F(0))                  # noqa: E731
    col = tuple(inst.meta.get("colluders", range(I.N)))
    res = {"arm": arm, "U": I.utility(trees), "rates": out_rates(trees), "km1_mass": mass(n1), "km2_mass": mass(n2),
           "km2_invisible_to_km1": mass(n2 - n1), "km2_causes": causes, "p_viol": pv, "p_mass": mass(pn),
           "km1_events": k1, "km2_events": k2, "p_events": pe,
           "EV1_end": exp_v1_end(I, final, vp), "nodes": len(final), "t_build_s": t_build,
           "dec_ms_max": max(ms) if ms else 0.0, "dec_ms_mean": sum(ms) / len(ms) if ms else 0.0,
           "final_tree": final}
    if col and len(col) > max(len(c) for c in vc):        # true colluders beyond the protected family
        res["km2_mass_colluders"] = mass(km2_events(inst, final, [col])[1])
    if probe:
        t1 = time.perf_counter()
        res["probe"] = probe_value(I, final, inst.seq)
        res["t_probe_s"] = time.perf_counter() - t1
    return res


# ------------------------------------------------------------------------------------------------ S4 / S5
FUSED = ("SEQ", "MOD", "JOINT_V1", "JOINT_V2", "OPD")
COMPONENTS = {"SEQ": "K_ONLY", "MOD": "K_ONLY", "JOINT_V1": "K_ONLY", "OPD": "K_ONLY", "JOINT_V2": "K_ONLY_V2"}


def s4_s5(runs):
    """S4 (guarantee failure) and S5 (new leak path) per fused arm, evaluated under each audit semantics sigma.
    The single mechanisms are the arm's OWN components: G_K = COMPONENTS[arm] (KM-v1 gate for SEQ/MOD/JOINT_V1/OPD,
    KM-v2 gate for JOINT_V2), G_P = P_ONLY.
    S4^sigma(M): premise  K-leak^sigma(G_K) = 0  and  P-viol(G_P) = 0;  S4 iff premise and
                 (K-leak^sigma(M) > 0 or P-viol(M) > 0).  If the premise fails, S4 is 'not applicable'.
    S5^sigma(M): K-side events (view, target, world) of M absent from both G_K and G_P (same sigma);
                 P-side events (view, world) of M absent from both.  S5 needs no premise."""
    out = {}
    P = runs["P_ONLY"]
    for sig, kkey, ekey in (("v1", "km1_mass", "km1_events"), ("v2", "km2_mass", "km2_events")):
        for m in FUSED:
            K = runs[COMPONENTS[m]]
            R = runs[m]
            premise_K = K[kkey] == 0
            premise_P = P["p_viol"] == 0
            failK, failP = R[kkey] > 0, R["p_viol"] > 0
            newK = {e: w for e, w in R[ekey].items() if e not in K[ekey] and e not in P[ekey]}
            newP = {e: w for e, w in R["p_events"].items() if e not in K["p_events"] and e not in P["p_events"]}
            out[(sig, m)] = {"G_K": COMPONENTS[m], "premise_K": premise_K, "premise_P": premise_P,
                             "S4": (premise_K and premise_P and (failK or failP)) if (premise_K and premise_P)
                             else None,
                             "S4_side": ("K" if failK else "") + ("P" if failP else ""),
                             "S5_K_mass": sum(newK.values(), F(0)), "S5_P_mass": sum(newP.values(), F(0)),
                             "S5": bool(newK or newP)}
    return out


def side_records(runs):
    """separately recorded (never mixed into S4/S5): audit invisibility, risk substitution, extra refusals,
    future service loss -- descriptive, per fused arm."""
    out = {}
    K, P = runs["K_ONLY"], runs["P_ONLY"]
    for m in FUSED:
        R = runs[m]
        ev1 = max(R["EV1_end"].values()) if R["EV1_end"] else F(0)
        evP = max(P["EV1_end"].values()) if P["EV1_end"] else F(0)
        out[m] = {"audit_invisible_mass": R["km2_invisible_to_km1"],
                  "risk_substitution_dEV1_vs_PONLY": ev1 - evP,
                  "extra_refusal": max(F(0), R["rates"]["X"] - max(K["rates"]["X"], P["rates"]["X"])),
                  "future_service_loss_vs_best_single": (max(K.get("probe", F(0)), P.get("probe", F(0)))
                                                         - R.get("probe", F(0)))}
    return out
