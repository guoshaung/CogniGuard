"""Fusion-induced risks of combining combinatorial (witness) and probabilistic (posterior) protection.
Exact Fraction computations only. Output: results/fusion_risks.json.  Run: python3 -B fusion_risks.py
Sections P1..P5 follow FUSION_RISKS.md; R1..R4 are randomized exact checks (fixed seeds)."""
from __future__ import annotations

import json
import random
import sys
import time
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from fengine import Inst, V1, XOUT  # noqa: E402

OUT = {}


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {repr(k) if not isinstance(k, str) else k: fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [fs(v) for v in x]
    return x


def fixed_item(M, r, u="fix"):
    return lambda G: ("FIX", 0, u, F(0), {y: dict(M[y]) for y in Inst.agg(G)}, r)


def exp_v1(I, trees, view):
    """E[V1] of a view after the last step (exact)."""
    tot = F(0)
    for g in I.group(trees[-1], view).values():
        tot += sum(g.values()) * V1(I.agg(g), I.sec)
    return tot


def run_all(I, seq, modes=("joint", "comb", "prob"), pols=("IMMEDIATE", "OPD_UNI"), hlp=True, optm=True):
    res = {}
    for mode in modes:
        r = {}
        for pol in pols:
            tr, d = I.build(seq, pol, mode)
            r[pol] = {"U": I.utility(tr), "prob_viol": len(I.audit_prob(tr, seq)),
                      "comb_mass_frozen": I.audit_comb(tr[-1], "frozen"), "decisions": [repr(x) for x in d]}
        if optm:
            r["OPT_MENU"] = I.opt_menu(seq, mode)
        if hlp:
            v, sol = I.horizon_lp(seq, mode, return_solution=True)
            r["HORIZON_LP"] = v
            r["HORIZON_LP_recheck"] = I.horizon_check(seq, sol)
        res[mode] = r
    return res


# =============================================================================== P1 observation-channel change
def p1():
    out = {}
    # ---- P1a: protected-family mismatch: comb uses the global ledger (all coalitions, eq. (5)) read on ACTUAL
    #      holdings, prob protects k_prob = 1.  N = 2 (A = 0, B = 1).  S = y in {0, 1}, prior 1/2.
    Y = [0, 1]
    prior = {0: F(1, 2), 1: F(1, 2)}
    sec = {0: 0, 1: 1}
    val = {u: {y: "c" for y in Y} for u in ("uA", "uB", "u2")}
    cls = {u: {y: "d" for y in Y} for u in val}
    sig = {1: {("R", None, "c"): F(3, 5), XOUT: F(2, 5)}, 0: {("R", None, "c"): F(2, 5), XOUT: F(3, 5)}}

    def mech(u):
        return {y: {(("R", u, "c") if o[0] == "R" else o): p for o, p in sig[y].items()} for y in Y}

    types = [(0, ["uA"]), (1, ["uB"]), (0, ["u2"])]
    seq = [0, 1, 2]
    fixed = {0: fixed_item(mech("uA"), 0, "uA"), 1: fixed_item(mech("uB"), 1, "uB")}
    for tau, kp in ((F(2, 3), 1), (F(2, 3), 2), (F(3, 4), 2), (F(3, 4), 1)):
        I = Inst(Y, prior, sec, 2, 2, tau, [{"uB", "u2"}], val, cls, types, k_comb=2, k_prob=kp)
        row = {}
        for gate in (None, "actual"):
            tr, d = I.build(seq, "IMMEDIATE", "joint", gate=gate, fixed=fixed)
            v = I.audit_prob(tr, seq)
            row["I_measurable" if gate is None else "actual_global_gate"] = {
                "violations": fs(v), "U_last": fs(sum(w * I.U(h[-1][1]) for (y, h), w in tr[3].items())),
                "comb_mass": fs(I.audit_comb(tr[-1]))}
        out[f"P1a_tau{tau}_kprob{kp}"] = row
    # ---- P1b: substitution: comb blocks the S-neutral unit, service moves to an S-informative unit (no violation).
    Y4 = [1, 2, 3, 4]
    pr4 = {y: F(1, 4) for y in Y4}
    sec4 = {1: 1, 2: 1, 3: 0, 4: 0}
    val4 = {"u": {y: "z" for y in Y4}, "e": {1: "a", 2: "a", 3: "a", 4: "b"}, "b": {y: "z" for y in Y4}}
    cls4 = {u: {y: "c" for y in Y4} for u in val4}
    I = Inst(Y4, pr4, sec4, 1, 1, F(3, 4), [{"b", "u"}], val4, cls4, [(0, ["u", "e"])], held0={0: frozenset({"b"})})
    sub = {}
    for mode in ("joint", "prob"):
        tr, d = I.build([0], "IMMEDIATE", mode)
        sub[mode] = {"U": fs(I.utility(tr)), "E_V1_after": fs(exp_v1(I, tr, (0,))), "decision": repr(d),
                     "prob_viol": len(I.audit_prob(tr, [0])), "comb_mass": fs(I.audit_comb(tr[-1]))}
    sub["prior_V1"] = fs(V1(pr4, sec4))
    out["P1b_substitution"] = sub
    return out


# =============================================================================== P2 degrade / randomization
def p2():
    out = {}
    # ---- P2a: X1 binary degrade = full disclosure (metering artefact, also under comb-only)
    Y = [(s, n) for s in (0, 1) for n in (0, 1)]
    prior = {y: F(1, 4) for y in Y}
    sec = {y: y[0] for y in Y}
    val = {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    cls = {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    rows = {}
    for metering in ("frozen", "x1"):
        I = Inst(Y, prior, sec, 1, 1, F(3, 4), [{"b", "u"}], val, cls, [(0, ["u"])], held0={0: frozenset({"b"})},
                 metering=metering)
        for mode in ("joint", "comb"):
            tr, d = I.build([0], "IMMEDIATE", mode)
            rows[f"{metering}/{mode}"] = {"decision": repr(d), "U": fs(I.utility(tr)),
                                          "unit_comb_mass_frozen": fs(I.audit_comb(tr[-1], "frozen")),
                                          "unit_comb_mass_x1": fs(I.audit_comb(tr[-1], "x1")),
                                          "closure_mass": fs(I.audit_closure(tr[-1]))}
    out["P2a_X1"] = rows
    # ---- P2b: the probabilistic LP's world-dependent choice among UNMETERED outputs (D/X) pins a unit value
    out["P2b_LP_selection"] = p2b()
    # ---- P2c: randomized release -> random holding -> worst-case comb refuses a different requester (lock)
    Y4 = [1, 2, 3, 4]
    pr4 = {y: F(1, 4) for y in Y4}
    sec4 = {1: 1, 2: 1, 3: 0, 4: 0}
    val4 = {"u1": {1: "a", 2: "a", 3: "a", 4: "b"}, "u2": {y: "z" for y in Y4}}
    cls4 = {u: {y: "c" for y in Y4} for u in val4}
    I = Inst(Y4, pr4, sec4, 2, 2, F(3, 4), [{"u1", "u2"}], val4, cls4, [(1, ["u1"]), (0, ["u2"])])
    seq = [0, 1]
    res = run_all(I, seq, pols=("IMMEDIATE", "OPD_UNI", "OPD_UNI_SEQ", "OPD_OBS", "OPD_OBS_SEQ"))
    # the LP item chosen at step 1
    G0 = {(y, ()): pr4[y] for y in Y4}
    lp_item = [it for it in I.menu(G0, 0, "joint") if it[0] == "LP"][0]
    res["step1_LP"] = {"value": lp_item[3], "M": {repr(y): {repr(o): p for o, p in m.items()} for y, m in lp_item[4].items()},
                       "P_R": sum(pr4[y] * p for y, m in lp_item[4].items() for o, p in m.items() if o[0] == "R")}
    tr, d = I.build(seq, "IMMEDIATE", "joint", gate="actual")
    res["actual_holdings_gate_LemmaG"] = {"U": I.utility(tr), "prob_viol": len(I.audit_prob(tr, seq)),
                                          "comb_mass": I.audit_comb(tr[-1]), "decisions": repr(d)}
    # I-measurable upper bound by case split (see md): max(v_LP + beta, beta + 1)
    res["I_measurable_bound_case_split"] = max(lp_item[3] + I.beta, I.beta + 1)
    out["P2c_random_holding_lock"] = fs(res)
    return out


def p2b(tries_per_nw=5000):
    """search small random instances: N=1, requester already holds b, W={b,u}; comb blocks R(u); the single-step LP
    over D/X for u pins val(u) on some branch although every D class has >= 2 values (not the X1 artefact) and the
    comb-only deterministic choice does not pin it.  For each hit: LP optimum with the closure constraint
    P(val(u)=v | o) <= kappa (kappa = 99/100) -> zero-cost fix (vertex artefact) or costly (necessary trade-off)."""
    rng = random.Random(20261216)
    stats = {"tried": 0, "valid": 0, "LP_chosen": 0, "leak": 0, "leak_fix_free": 0, "leak_fix_costly": 0}
    first = {}
    for nw in (3, 4, 5):
        for _ in range(tries_per_nw):
            stats["tried"] += 1
            Y = list(range(nw))
            prior = {y: F(rng.randint(1, 4)) for y in Y}
            z = sum(prior.values())
            prior = {y: p / z for y, p in prior.items()}
            sec = {y: rng.randint(0, 1) for y in Y}
            if len(set(sec.values())) < 2:
                continue
            uv = {y: rng.randint(0, 3) for y in Y}
            val = {"u": uv, "b": {y: "z" for y in Y}}
            cls = {"u": {y: uv[y] // 2 for y in Y}, "b": {y: "z" for y in Y}}
            tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
            if V1(prior, sec) > tau:
                continue
            I = Inst(Y, prior, sec, 1, 1, tau, [{"b", "u"}], val, cls, [(0, ["u"])], held0={0: frozenset({"b"})})
            if not all(len(I.cls_vals["u"][c]) >= 2 for c in set(cls["u"].values())):
                continue
            if I.audit_closure({(y, ()): prior[y] for y in Y}) > 0:
                continue
            stats["valid"] += 1
            tr, d = I.build([0], "IMMEDIATE", "joint")
            if d[0][((0,), ())][0][0] != "LP":
                continue
            stats["LP_chosen"] += 1
            cm = I.audit_closure(tr[-1])
            if cm == 0:
                continue
            trc, _ = I.build([0], "IMMEDIATE", "comb")
            if I.audit_closure(trc[-1]) > 0:
                continue
            stats["leak"] += 1
            G0 = {(y, ()): I.prior[y] for y in I.Y}
            base, cons = I.agg(G0), I.cons(G0, 0)
            allowed = {y: [("D", "u", I.cls["u"][y]), XOUT] for y in base}
            lpv = I.lp(cons, base, allowed)[0]
            fixv = {}
            for kappa in (F(99, 100), F(3, 4)):
                got = I.lp(cons, base, allowed, extra_rows=kappa_rows(I, base, kappa))
                fixv[str(kappa)] = None if got is None else got[0]
            kind = "free" if fixv["99/100"] == lpv else "costly"
            stats["leak_fix_" + kind] += 1
            if kind not in first:
                first[kind] = describe_p2b(I, tr, cm, lpv, fixv)
    return {"stats": stats, "examples": first}


def kappa_rows(I, base, kappa):
    def rows(idx):
        out, n = [], len(idx)
        for o in {o for (_, o) in idx}:
            for v in set(I.val["u"].values()):
                row = [F(0)] * n
                for (y, oo), j in idx.items():
                    if oo == o:
                        row[j] = base[y] * ((1 if I.val["u"][y] == v else 0) - kappa)
                out.append(row)
        return out
    return rows


def describe_p2b(I, tr, cm, lpv, fixv):
    G0 = {(y, ()): I.prior[y] for y in I.Y}
    lp_item = [it for it in I.menu(G0, 0, "joint") if it[0] == "LP"][0]
    base, cons = I.agg(G0), I.cons(G0, 0)
    return {"n_worlds": len(I.Y), "tau": str(I.tau), "prior": {str(y): str(p) for y, p in I.prior.items()},
            "sec": {str(y): s for y, s in I.sec.items()}, "val_u": {str(y): v for y, v in I.val["u"].items()},
            "cls_u": {str(y): c for y, c in I.cls["u"].items()}, "LP_value": str(lpv),
            "LP_M": {str(y): {repr(o): str(p) for o, p in m.items()} for y, m in lp_item[4].items()},
            "closure_mass": str(cm), "unit_comb_mass": str(I.audit_comb(tr[-1])),
            "prob_viol": len(I.audit_prob(tr, [0])),
            "D_det_prob_ok": I.det_ok(cons, {y: ("D", "u", I.cls["u"][y]) for y in base}),
            "LP_value_with_closure_kappa": {k: (None if v is None else str(v)) for k, v in fixv.items()}}


# =============================================================================== P3 extra refusal
def p3():
    out = {}
    Y = [(s, n) for s in (0, 1) for n in (0, 1)]
    prior = {y: F(1, 4) for y in Y}
    sec = {y: y[0] for y in Y}
    # u: binary, S-neutral, in witness with held b;  e_pure: = S (pure);  e_mix: mixed binary (not S-pure)
    val = {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}, "e_pure": {y: y[0] for y in Y},
           "e_mix": {(1, 0): "a", (1, 1): "a", (0, 0): "a", (0, 1): "b"}}
    cls = {k: dict(v) for k, v in val.items()}           # binary units: coarse class = value (X1)
    for name, other in (("necessary_Spure", "e_pure"), ("avoidable_by_LP", "e_mix")):
        rows = {}
        for metering in ("x1", "frozen"):
            I = Inst(Y, prior, sec, 1, 1, F(3, 4), [{"b", "u"}], val, cls, [(0, ["u", other])],
                     held0={0: frozenset({"b"})}, metering=metering)
            G0 = {(y, ()): prior[y] for y in Y}
            r = {}
            for mode in ("joint", "comb", "prob"):
                items = I.menu(G0, 0, mode)
                det = [it for it in items if it[0] in ("R", "D")]
                lpv = max((it[3] for it in items if it[0] == "LP"), default=F(0))
                r[mode] = {"deterministic_nonX": [(it[0], it[2]) for it in det], "best_LP": str(lpv),
                           "best": str(max(it[3] for it in items))}
            tr, _ = I.build([0], "IMMEDIATE", "joint")
            r["joint_closure_mass"] = str(I.audit_closure(tr[-1]))
            rows[metering] = r
        out[name] = rows
    return out


# =============================================================================== P4 lock-in (N = 1)
def p4():
    out = {}
    # ---- P4a: total lock (x1 metering).  worlds (s, n1, n2), uniform; W = {b, u}; T0 = A:[b], T1 = A:[u, e]
    Y = [(s_, n1, n2) for s_ in (0, 1) for n1 in (0, 1) for n2 in (0, 1)]
    prior = {y: F(1, 8) for y in Y}
    sec = {y: y[0] for y in Y}
    val = {"b": {y: y[2] for y in Y}, "u": {y: y[1] for y in Y}, "e": {y: y[0] for y in Y}}
    cls = {"b": {y: "k" for y in Y}, "u": {y: y[1] for y in Y}, "e": {y: y[0] for y in Y}}
    pols = ("IMMEDIATE", "OPD_UNI", "OPD_UNI_SEQ", "OPD_OBS_SEQ")
    for metering in ("x1", "frozen"):
        I = Inst(Y, prior, sec, 1, 1, F(3, 4), [{"b", "u"}], val, cls, [(0, ["b"]), (0, ["u", "e"])], metering=metering)
        r = run_all(I, [0, 1], pols=pols)
        # value of T1 at the state reached by R(b), under each mode (same history)
        h = {(y, ((0, ("R", "b", val["b"][y])),)): prior[y] for y in Y}
        st = {}
        for mode in ("joint", "comb", "prob"):
            vals = []
            for G in I.group(h, (0,)).values():
                vals.append((sum(G.values()), max(it[3] for it in I.menu(G, 1, mode))))
            st[mode] = sum(p * v for p, v in vals)
        r["T1_value_after_R(b)"] = st
        tr, _ = I.build([0, 1], "IMMEDIATE", "joint")
        r["joint_IMM_closure_mass"] = I.audit_closure(tr[-1])
        out[f"P4a_total_lock_{metering}"] = fs(r)
    # ---- P4b: strictly attractive trap (frozen): T0 = A:[e, b] (e S-informative), T1 = A:[c], W = {b, c}
    Y4 = [1, 2, 3, 4]
    pr4 = {y: F(1, 4) for y in Y4}
    sec4 = {1: 1, 2: 1, 3: 0, 4: 0}
    val4 = {"e": {1: "a", 2: "a", 3: "a", 4: "b"}, "b": {y: "z" for y in Y4}, "c": {y: "z" for y in Y4}}
    cls4 = {u: {y: "k" for y in Y4} for u in val4}
    for order in (["e", "b"], ["b", "e"]):
        I = Inst(Y4, pr4, sec4, 1, 1, F(3, 4), [{"b", "c"}], val4, cls4, [(0, order), (0, ["c"])])
        out[f"P4b_trap_T0={''.join(order)}"] = fs(run_all(I, [0, 1], pols=pols))
    return out


# =============================================================================== P5 dead states
def p5():
    out = {}
    Y = [(s, n) for s in (1, 2, 3) for n in (0, 1)]
    ps = {1: F(2, 5), 2: F(3, 10), 3: F(3, 10)}
    prior = {y: ps[y[0]] / 2 for y in Y}
    sec = {y: y[0] for y in Y}
    val = {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}, "e": {y: ("a" if y[0] in (1, 2) else "b") for y in Y}}
    cls = {k: dict(v) for k, v in val.items()}
    for tau in (F(7, 20), F(1, 2)):
        for metering in ("x1", "frozen"):
            I = Inst(Y, prior, sec, 1, 1, tau, [{"b", "u"}], val, cls, [(0, ["u", "e"])],
                     held0={0: frozenset({"b"})}, metering=metering)
            G0 = {(y, ()): prior[y] for y in Y}
            r = {"prior_V1": str(V1(prior, sec)), "thr": str(I.thr(prior))}
            for mode in ("joint", "comb", "prob"):
                items = I.menu(G0, 0, mode)
                r[mode] = {"best": str(max(it[3] for it in items)),
                           "items": [(it[0], it[2], str(it[3])) for it in items]}
            # absorbing: three repeated requests
            tr, d = I.build([0, 0, 0], "IMMEDIATE", "joint")
            r["joint_3steps_U"] = str(I.utility(tr))
            r["joint_closure_mass"] = str(I.audit_closure(tr[-1]))
            out[f"P5a_tau{tau}_{metering}"] = r
    # ---- P5b: pinning (V1(b) = thr) kills an output that lacks the argmax secret; slack does not.
    Y = [(s_, n) for s_ in (1, 2, 3, 4) for n in (0, 1)]
    ps = {1: F(2, 5), 2: F(1, 5), 3: F(1, 5), 4: F(1, 5)}
    prior = {y: ps[y[0]] / 2 for y in Y}
    sec = {y: y[0] for y in Y}
    val = {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}, "e": {y: ("a" if y[0] != 1 else "b") for y in Y}}
    cls = {k: dict(v) for k, v in val.items()}
    for tau in (F(3, 10), F(2, 5), F(9, 20)):
        I = Inst(Y, prior, sec, 1, 1, tau, [{"b", "u"}], val, cls, [(0, ["u", "e"])],
                 held0={0: frozenset({"b"})}, metering="x1")
        G0 = {(y, ()): prior[y] for y in Y}
        r = {"prior_V1": str(V1(prior, sec)), "thr": str(I.thr(prior)), "relative_zone": V1(prior, sec) > tau}
        for mode in ("joint", "comb", "prob"):
            items = I.menu(G0, 0, mode)
            r[mode] = {"best": str(max(it[3] for it in items)), "items": [(it[0], it[2], str(it[3])) for it in items]}
        out[f"P5b_pinning_tau{tau}"] = r
    return out


# =============================================================================== R1 garbling theorem (frozen)
def r1(n_inst=300):
    rng = random.Random(7)
    stats = {"frozen": {"cases": 0, "bound_fail": 0, "extra_refusal": 0, "extra_degrade": 0, "min_ratio": None},
             "x1": {"cases": 0, "bound_fail": 0, "extra_refusal": 0, "extra_degrade": 0, "min_ratio": None}}
    ex = {}
    for it in range(n_inst):
        nw = rng.randint(3, 5)
        Y = list(range(nw))
        prior = {y: F(rng.randint(1, 4)) for y in Y}
        z = sum(prior.values())
        prior = {y: p / z for y, p in prior.items()}
        sec = {y: rng.randint(0, 1) for y in Y}
        units = ["ub", "u", "v"]
        val, cls = {}, {}
        for uu in units:
            vv = {y: rng.randint(0, 3) for y in Y}
            f = {x: rng.randint(0, 1) for x in range(4)}
            val[uu] = vv
            cls[uu] = {y: f[vv[y]] for y in Y}
        W = [{"ub", "u"}] if rng.random() < 0.5 else [{"ub", "u"}, {"ub", "v"}]
        tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
        # B (=1) gets ub through a random channel (R/D/X, random rationals); then A (=0) requests [u, v]
        M = {}
        for y in Y:
            a, b2, c = (rng.randint(0, 3) for _ in range(3))
            if a + b2 + c == 0:
                c = 1
            t = a + b2 + c
            M[y] = {("R", "ub", val["ub"][y]): F(a, t), ("D", "ub", cls["ub"][y]): F(b2, t), XOUT: F(c, t)}
            M[y] = {o: p for o, p in M[y].items() if p}
        for metering in ("frozen", "x1"):
            I = Inst(Y, prior, sec, 2, 2, tau, W, val, cls, [(1, ["ub"]), (0, ["u", "v"])], metering=metering)
            tr, _ = I.build([0], "IMMEDIATE", "joint", fixed={0: fixed_item(M, 1, "ub")})
            for G in I.group(tr[1], (0,)).values():
                UJ = max(x[3] for x in I.menu(G, 1, "joint"))
                UP = max(x[3] for x in I.menu(G, 1, "prob"))
                UC = max(x[3] for x in I.menu(G, 1, "comb"))
                s = stats[metering]
                s["cases"] += 1
                if UJ < I.beta * UP:
                    s["bound_fail"] += 1
                    ex.setdefault(metering + "_bound_fail", (it, str(UJ), str(UP), str(UC)))
                if UJ == 0 and UP > 0 and UC > 0:
                    s["extra_refusal"] += 1
                    ex.setdefault(metering + "_extra_refusal", (it, str(UJ), str(UP), str(UC)))
                if 0 < UJ < min(UP, UC):
                    s["extra_degrade"] += 1
                if UP > 0:
                    rt = UJ / UP
                    if s["min_ratio"] is None or rt < s["min_ratio"]:
                        s["min_ratio"] = rt
    for s in stats.values():
        s["min_ratio"] = str(s["min_ratio"])
    return {"stats": stats, "examples": ex, "n_inst": n_inst}


# =============================================================================== R2 JS sanity (N=2, I-measurable)
def r2(n_inst=150):
    rng = random.Random(11)
    tot = {"runs": 0, "prob_viol": 0, "comb_mass_nonzero": 0, "gate_runs": 0, "gate_prob_viol_runs": 0}
    for it in range(n_inst):
        nw = rng.randint(3, 4)
        Y = list(range(nw))
        prior = {y: F(rng.randint(1, 4)) for y in Y}
        z = sum(prior.values())
        prior = {y: p / z for y, p in prior.items()}
        sec = {y: rng.randint(0, 1) for y in Y}
        val, cls = {}, {}
        for uu in ("a", "b", "c"):
            vv = {y: rng.randint(0, 2) for y in Y}
            val[uu] = vv
            cls[uu] = {y: vv[y] // 2 for y in Y}
        tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
        k = rng.choice([1, 2])
        types = [(0, ["a"]), (1, ["b"]), (0, ["c"]), (1, ["c"])]
        I = Inst(Y, prior, sec, 2, k, tau, [{"a", "c"}, {"b", "c"}], val, cls, types)
        seq = [rng.randrange(4) for _ in range(3)]
        for pol in ("IMMEDIATE", "OPD_UNI"):
            tr, _ = I.build(seq, pol, "joint")
            tot["runs"] += 1
            tot["prob_viol"] += len(I.audit_prob(tr, seq))
            tot["comb_mass_nonzero"] += I.audit_comb(tr[-1]) > 0
        tr, _ = I.build(seq, "IMMEDIATE", "joint", gate="actual")
        tot["gate_runs"] += 1
        tot["gate_prob_viol_runs"] += len(I.audit_prob(tr, seq)) > 0
    return tot


# =============================================================================== R3 N=1 search: fusion-only greedy loss
def r3(n_inst=400):
    """N = 1, H = 2, 4 worlds, random units/witness/types.  Per mode (joint / comb / prob):
    OPT = horizon LP (exact optimum over all I-measurable policies for N = 1), OPT_MENU (best selection from the
    ma-style menu), IMMEDIATE, OPD_UNI.  Gaps: OPT - IMM, OPT - OPD, OPT - OPT_MENU.  'fusion-only' = joint gap > 0 while
    the same gap is 0 under both single-constraint modes."""
    rng = random.Random(3)
    keys = ("IMM", "OPD", "MENU")
    cnt = {"inst": 0}
    for k in keys:
        cnt.update({f"joint_{k}_gap": 0, f"comb_{k}_gap": 0, f"prob_{k}_gap": 0, f"fusion_only_{k}": 0,
                    f"max_joint_{k}_gap": F(0), f"max_fusion_only_{k}_gap": F(0)})
    ex = {}
    for it in range(n_inst):
        Y = [1, 2, 3, 4]
        prior = {y: F(rng.randint(1, 3)) for y in Y}
        z = sum(prior.values())
        prior = {y: p / z for y, p in prior.items()}
        sec = {y: rng.randint(0, 1) for y in Y}
        if len(set(sec.values())) < 2:
            continue
        tau = rng.choice([F(2, 3), F(3, 4)])
        if V1(prior, sec) > tau:
            continue
        val, cls = {}, {}
        for uu in ("a", "b", "c"):
            nv = rng.choice([1, 2, 3])
            vv = {y: rng.randrange(nv) for y in Y}
            val[uu] = vv
            cls[uu] = {y: 0 for y in Y} if rng.random() < 0.5 else {y: vv[y] % 2 for y in Y}
        types = [(0, rng.sample(["a", "b", "c"], 2)), (0, [rng.choice(["a", "b", "c"])])]
        W = [set(rng.sample(["a", "b", "c"], 2))]
        I = Inst(Y, prior, sec, 1, 1, tau, W, val, cls, types)
        seq = [0, 1]
        cnt["inst"] += 1
        g, raw = {}, {}
        for mode in ("joint", "comb", "prob"):
            opt, sol = I.horizon_lp(seq, mode, return_solution=True)
            chk = I.horizon_check(seq, sol)
            cnt["hlp_checked"] = cnt.get("hlp_checked", 0) + 1
            if chk["U"] != opt or (mode != "comb" and chk["prob_viol"]) or (mode != "prob" and chk["comb_mass"]):
                cnt["hlp_check_fail"] = cnt.get("hlp_check_fail", 0) + 1
            om = I.opt_menu(seq, mode)
            ui = I.utility(I.build(seq, "IMMEDIATE", mode)[0])
            uo = I.utility(I.build(seq, "OPD_UNI", mode)[0])
            g[mode] = {"IMM": opt - ui, "OPD": opt - uo, "MENU": opt - om}
            raw[mode] = {"OPT": opt, "OPT_MENU": om, "IMM": ui, "OPD": uo}
        for k in keys:
            for mode in ("joint", "comb", "prob"):
                cnt[f"{mode}_{k}_gap"] += g[mode][k] > 0
            if g["joint"][k] > 0:
                cnt[f"max_joint_{k}_gap"] = max(cnt[f"max_joint_{k}_gap"], g["joint"][k])
                if g["comb"][k] == 0 and g["prob"][k] == 0:
                    cnt[f"fusion_only_{k}"] += 1
                    if g["joint"][k] > cnt[f"max_fusion_only_{k}_gap"]:
                        cnt[f"max_fusion_only_{k}_gap"] = g["joint"][k]
                        ex[k] = {"it": it, "values": raw, "types": types, "W": [sorted(w) for w in W], "val": val,
                                 "cls": cls, "sec": sec, "prior": prior, "tau": tau}
    return {"counts": cnt, "max_fusion_only_examples": ex}


def r4(n_inst=6000):
    """supplementary P2b search: binary/ternary S, val with 4 or 6 values, 4-6 worlds; does the closure constraint
    (kappa = 99/100) ever cost utility?"""
    rng = random.Random(5)
    st = {"valid": 0, "leak": 0, "costly": 0}
    for _ in range(n_inst):
        nw = rng.randint(4, 6)
        Y = list(range(nw))
        prior = {y: F(rng.randint(1, 5)) for y in Y}
        z = sum(prior.values())
        prior = {y: p / z for y, p in prior.items()}
        ns = rng.choice([2, 3])
        sec = {y: rng.randrange(ns) for y in Y}
        if len(set(sec.values())) < 2:
            continue
        nv = rng.choice([4, 6])
        uv = {y: rng.randrange(nv) for y in Y}
        val = {"u": uv, "b": {y: "z" for y in Y}}
        cls = {"u": {y: (uv[y] % 2 if nv == 4 else uv[y] // 3) for y in Y}, "b": {y: "z" for y in Y}}
        tau = rng.choice([F(1, 2), F(3, 5), F(2, 3), F(3, 4)])
        if V1(prior, sec) > tau:
            continue
        I = Inst(Y, prior, sec, 1, 1, tau, [{"b", "u"}], val, cls, [(0, ["u"])], held0={0: frozenset({"b"})})
        if not all(len(I.cls_vals["u"][c]) >= 2 for c in set(cls["u"].values())):
            continue
        if I.audit_closure({(y, ()): prior[y] for y in Y}) > 0:
            continue
        st["valid"] += 1
        G0 = {(y, ()): prior[y] for y in Y}
        base, cons = I.agg(G0), I.cons(G0, 0)
        allowed = {y: [("D", "u", I.cls["u"][y]), XOUT] for y in base}
        lpv = I.lp(cons, base, allowed)[0]
        got = I.lp(cons, base, allowed, extra_rows=kappa_rows(I, base, F(99, 100)))
        tr, _ = I.build([0], "IMMEDIATE", "joint")
        st["leak"] += I.audit_closure(tr[-1]) > 0
        st["costly"] += got[0] < lpv
    return st


if __name__ == "__main__":
    t0 = time.time()
    which = sys.argv[1:] or ["p1", "p2", "p3", "p4", "p5", "r1", "r2", "r3", "r4"]
    fn = {"p1": p1, "p2": p2, "p3": p3, "p4": p4, "p5": p5, "r1": r1, "r2": r2, "r3": r3, "r4": r4}
    for w in which:
        t1 = time.time()
        OUT[w] = fs(fn[w]())
        print(w, f"{time.time() - t1:.1f}s", flush=True)
    path = HERE / "results" / ("fusion_risks.json" if len(which) == 9 else f"fusion_risks_{'_'.join(which)}.json")
    path.write_text(json.dumps(OUT, indent=1, ensure_ascii=False))
    print("wrote", path, f"{time.time() - t0:.1f}s")
