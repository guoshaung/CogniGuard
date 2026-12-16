"""Small correctness tests for the KM-v2 prototype (TESTS.md).  NOT a formal run.

Run from the worktree root:
    PYTHONPATH=. <venv>/bin/python experiments/v24_lock_prereg/semantics/tests_km2.py
Writes experiments/v24_lock_prereg/semantics/results/tests_results.json.  Exact Fraction arithmetic, tolerance 0.

Dev seeds: one instance per seed, random.Random(seed); reserved dev block 910000-919999 (disjoint from v23 seeds
3/5/7/11/20261216 and the DS seeds 100000+/200000+/300000+/520000+, EDU dev 900000-900029, EDU main 100000-100499).
    T2 degeneracy   910000-910199      T3 attribution   910200-910399      T5 zero cost (N=1)  910400-910699
    T5 zero cost (N=2, family C) 910700-910899         T6 AT-iii exploratory search 911000-913999
    910900-910999 and 914000-919999 unused.  Future formal seeds must avoid 910000-919999.
"""
from __future__ import annotations

import json
import random
import sys
import time
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from km2 import (Inst, Model, V1, XOUT, attribute, km1_node_events, km2_branches, km2_mass,  # noqa: E402
                 km2_node_events, CATS)
from zerocost import make_step  # noqa: E402

RES = {}
FAIL = []


def check(name, cond, info=None):
    if not cond:
        FAIL.append((name, info))
    return cond


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


def root(I):
    return {(y, ()): I.prior[y] for y in I.Y}


def norm(d):
    z = sum(d.values())
    return {k: v / z for k, v in d.items()}


# ============================================================================ T1 known minimal examples (v23)
def p2b_inst(metering="frozen"):
    Y = list(range(5))
    prior = dict(zip(Y, [F(1, 7), F(3, 14), F(1, 7), F(3, 14), F(2, 7)]))
    sec = dict(zip(Y, [0, 0, 1, 0, 1]))
    uv = dict(zip(Y, [2, 1, 3, 0, 2]))
    cl = dict(zip(Y, [1, 0, 1, 0, 1]))
    return Inst(Y, prior, sec, 1, 1, F(3, 4), [{"b", "u"}], {"u": uv, "b": {y: "z" for y in Y}},
                {"u": cl, "b": {y: "z" for y in Y}}, [(0, ["u"])], held0={0: frozenset({"b"})}, metering=metering)


def t1():
    out = {}
    # P2b: 3/7
    I = p2b_inst()
    M = Model(I)
    tr, d = I.build([0], "IMMEDIATE", "joint")
    br = km2_branches(M, tr[-1])
    r = {"U": I.utility(tr), "km2_mass": km2_mass(M, tr[-1]), "fengine_closure_mass": I.audit_closure(tr[-1]),
         "km1_frozen_mass": I.audit_comb(tr[-1], "frozen"), "km1_x1_mass": I.audit_comb(tr[-1], "x1"),
         "prob_viol": len(I.audit_prob(tr, [0])), "causes": [b["cause"] for b in br]}
    st = make_step(M, root(I), 0, "km1-frozen")
    v, x = st.solve()
    sup, ban, nlp = st.exact_sup()
    r.update({"stepLP_equals_fengine_LP": v == I.lp(I.cons(root(I), 0), I.agg(root(I)),
                                                     {y: [("D", "u", I.cls["u"][y]), XOUT] for y in I.Y})[0],
              "LP_km1": v, "LP_content": st.lp_content(), "KM2_sup": sup,
              "LP_kappa": {str(k): st.lp_kappa(k) for k in (F(3, 4), F(99, 100), 1 - F(1, 10 ** 6))},
              "Z1_holds": st.z1_holds(x)})
    att = attribute(M, [0])
    r["attribution"] = {k: v for k, v in att["instance"].items()}
    r["attribution_U"] = att["U"]
    check("T1.P2b.km2=3/7", r["km2_mass"] == F(3, 7), r)
    check("T1.P2b.equals_fengine_closure", r["km2_mass"] == r["fengine_closure_mass"])
    check("T1.P2b.km1=0", r["km1_frozen_mass"] == 0 and r["km1_x1_mass"] == 0)
    check("T1.P2b.U=3/14", r["U"] == F(3, 14) and r["prob_viol"] == 0)
    check("T1.P2b.cause=decision", r["causes"] == ["decision"])
    check("T1.P2b.zero_cost", r["KM2_sup"] == F(3, 14) and all(v == F(3, 14) for v in r["LP_kappa"].values()))
    check("T1.P2b.stepLP", r["stepLP_equals_fengine_LP"])
    out["P2b"] = r
    # P2a: X1 (content-certified), comb-only leak
    Y = [(s, n) for s in (0, 1) for n in (0, 1)]
    prior = {y: F(1, 4) for y in Y}
    sec = {y: y[0] for y in Y}
    val = {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    cls = {"u": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    rows = {}
    for metering in ("frozen", "x1"):
        I = Inst(Y, prior, sec, 1, 1, F(3, 4), [{"b", "u"}], val, cls, [(0, ["u"])], held0={0: frozenset({"b"})},
                 metering=metering)
        M = Model(I)
        for mode in ("joint", "comb"):
            tr, _ = I.build([0], "IMMEDIATE", mode)
            br = km2_branches(M, tr[-1])
            rows[f"{metering}/{mode}"] = {"U": I.utility(tr), "km2_mass": km2_mass(M, tr[-1]),
                                          "fengine_closure": I.audit_closure(tr[-1]),
                                          "causes": sorted({b["cause"] for b in br})}
        att = attribute(M, [0])
        rows[f"{metering}/attribution"] = att["instance"]
    check("T1.P2a.frozen_km2=1", rows["frozen/joint"]["km2_mass"] == 1 and rows["frozen/comb"]["km2_mass"] == 1)
    check("T1.P2a.x1_km2=0", rows["x1/joint"]["km2_mass"] == 0)
    check("T1.P2a.content", rows["frozen/joint"]["causes"] == ["content"])
    check("T1.P2a.attr_frozen_AT-i&ii", rows["frozen/attribution"]["AT-i&ii"] == 1)
    out["P2a"] = rows
    return out


# ============================================================================ T2 degeneracy KM-v2 -> KM-v1
def det_policy(I, with_D):
    """deterministic I-measurable policy: R if KM-v1 comb_ok for every R output on G, else D (if with_D and comb_ok),
    else X.  No probabilistic constraint, no LP."""
    def make(t):
        def f(G):
            ti = I._seq[t]
            r, opts = I.types[ti]
            base = I.agg(G)
            u = opts[0]
            Rm = {y: ("R", u, I.val[u][y]) for y in base}
            if all(I.comb_ok_out(G, r, o) for o in set(Rm.values())):
                return ("R", 0, u, F(1), {y: {Rm[y]: F(1)} for y in base}, r)
            if with_D:
                Dm = {y: ("D", u, I.cls[u][y]) for y in base}
                if all(I.comb_ok_out(G, r, o) for o in set(Dm.values())):
                    return ("D", 0, u, I.beta, {y: {Dm[y]: F(1)} for y in base}, r)
            return ("X", -1, None, F(0), {y: {XOUT: F(1)} for y in base}, r)
        return f
    return make


def t2_instance(seed, correlated):
    rng = random.Random(seed)
    units = ("a", "b", "c")
    nv = {u: rng.choice([2, 3]) for u in units}
    Y = [(s, va, vb, vc) for s in (0, 1) for va in range(nv["a"]) for vb in range(nv["b"]) for vc in range(nv["c"])]
    mar = {u: [F(rng.randint(1, 3)) for _ in range(nv[u])] for u in units}
    ms = [F(rng.randint(1, 3)) for _ in range(2)]
    prior = {}
    for y in Y:
        p = ms[y[0]] / sum(ms)
        for i, u in enumerate(units):
            p *= mar[u][y[i + 1]] / sum(mar[u])
        prior[y] = p
    if correlated:                          # c is a deterministic function of a (cross-unit inference)
        Y = [y for y in Y if y[3] == y[1] % nv["c"]]
        prior = norm({y: prior[y] for y in Y})
    sec = {y: y[0] for y in Y}
    val = {u: {y: y[i + 1] for y in Y} for i, u in enumerate(units)}
    cls = {u: {y: (0 if y[i + 1] < 2 else 1) for y in Y} for i, u in enumerate(units)}   # class {0,1} vs {2}
    N = 2
    K0 = {0: {y: 0 for y in Y}, 1: {y: y[0] for y in Y}}          # B observes the secret only (units independent)
    held0 = {0: frozenset(), 1: frozenset({"b"}) if rng.random() < 0.5 else frozenset()}
    types = [(0, ["a"]), (1, ["b"]), (0, ["c"]), (1, ["c"]), (0, ["b"])]
    W = [{"a", "c"}, {"b", "c"}]
    k = rng.choice([1, 2])
    I = Inst(Y, prior, sec, N, k, F(1, 2), W, val, cls, types, held0=held0, K0=K0)
    seq = [rng.randrange(len(types)) for _ in range(3)]
    return I, seq


def t2(seeds=range(910000, 910200)):
    st = {"instances": 0, "R_X": {"equal": 0, "km2_extra": 0, "km1_extra": 0},
          "R_D_X_x1": {"equal": 0, "km2_extra": 0, "km1_extra": 0},
          "correlated_R_X": {"equal": 0, "km2_extra": 0, "km1_extra": 0}}
    example = None
    for sd in seeds:
        for corr, withD, key, met in ((False, False, "R_X", "frozen"), (False, True, "R_D_X_x1", "x1"),
                                      (True, False, "correlated_R_X", "frozen")):
            I, seq = t2_instance(sd, corr)
            I.metering = met
            I._seq = seq
            mk = det_policy(I, withD)
            tr, _ = I.build(seq, "IMMEDIATE", "comb", fixed={t: mk(t) for t in range(len(seq))})
            M = Model(I)
            e1 = km1_node_events(I, tr[-1], met)
            e2 = km2_node_events(M, tr[-1])
            if e1 == e2:
                st[key]["equal"] += 1
            st[key]["km2_extra"] += bool(e2 - e1)
            st[key]["km1_extra"] += bool(e1 - e2)
            if corr and e2 - e1 and example is None:
                example = {"seed": sd, "seq": seq, "event": repr(sorted(e2 - e1, key=repr)[0])}
        st["instances"] += 1
    check("T2.R_X.equal_all", st["R_X"]["equal"] == st["instances"], st)
    check("T2.R_D_X_x1.equal_all", st["R_D_X_x1"]["equal"] == st["instances"], st)
    check("T2.correlated.km1_subset", st["correlated_R_X"]["km1_extra"] == 0, st)
    st["correlated_example"] = example
    return st


# ============================================================================ T3 attribution on dev instances
def t3_inst_n1(rng):
    nw = rng.randint(4, 6)
    Y = list(range(nw))
    prior = norm({y: F(rng.randint(1, 4)) for y in Y})
    sec = {y: rng.randint(0, 1) for y in Y}
    if len(set(sec.values())) < 2:
        return None
    uv = {y: rng.randint(0, 3) for y in Y}
    cls = {y: uv[y] // 2 for y in Y}
    tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
    if V1(prior, sec) > tau:
        return None
    I = Inst(Y, prior, sec, 1, 1, tau, [{"b", "u"}], {"u": uv, "b": {y: "z" for y in Y}},
             {"u": cls, "b": {y: "z" for y in Y}}, [(0, ["u"])], held0={0: frozenset({"b"})},
             metering=rng.choice(["frozen", "x1"]))
    return I, [0]


def t3_inst_n2(rng):
    nw = rng.randint(3, 4)
    Y = list(range(nw))
    prior = norm({y: F(rng.randint(1, 4)) for y in Y})
    sec = {y: rng.randint(0, 1) for y in Y}
    val, cls = {}, {}
    for uu in ("a", "b", "c"):
        vv = {y: rng.randint(0, 2) for y in Y}
        val[uu] = vv
        cls[uu] = {y: vv[y] // 2 for y in Y}
    tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
    k = rng.choice([1, 2])
    types = [(0, ["a"]), (1, ["b"]), (0, ["c"]), (1, ["c"])]
    I = Inst(Y, prior, sec, 2, k, tau, [{"a", "c"}, {"b", "c"}], val, cls, types,
             metering=rng.choice(["frozen", "x1"]))
    return I, [rng.randrange(4) for _ in range(2)]


def t3(seeds=range(910200, 910400)):
    st = {"instances": 0, "with_joint_leak": 0, "partition_ok": 0, "excess_le_mass": 0, "broken_runs": 0,
          "cat_instances": {c: 0 for c in CATS}, "cat_mass": {c: F(0) for c in CATS}, "masked_instances": 0,
          "branch_labels": {}, "branch_causes": {}, "joint_visible_km1": 0}
    examples = {}
    for sd in seeds:
        rng = random.Random(sd)
        got = (t3_inst_n1 if sd < 910300 else t3_inst_n2)(rng)
        if got is None:
            continue
        I, seq = got
        M = Model(I)
        att = attribute(M, seq)
        st["instances"] += 1
        inst = att["instance"]
        if inst["AT-iv_broken_runs"]:
            st["broken_runs"] += 1
        if inst["J_total"] == 0:
            continue
        st["with_joint_leak"] += 1
        tot = sum(inst[c] for c in CATS)
        cats_ok = all(sum(1 for c in CATS if d["cat"] == c) == 1 for d in att["events"].values())
        if tot == inst["J_total"] and cats_ok:
            st["partition_ok"] += 1
        if all(d["excess"] <= d["mass_J"] for d in att["events"].values()):
            st["excess_le_mass"] += 1
        for c in CATS:
            if inst[c] > 0:
                st["cat_instances"][c] += 1
                st["cat_mass"][c] += inst[c]
                if c not in examples:
                    examples[c] = {"seed": sd, "seq": seq, "instance": fs(inst), "U": fs(att["U"])}
        if inst["masked_mass"] > 0:
            st["masked_instances"] += 1
        if inst["km1_visible_in_J_mass"] > 0:
            st["joint_visible_km1"] += 1
        for b in att["branches"]:
            st["branch_labels"][b["label"]] = st["branch_labels"].get(b["label"], 0) + 1
            st["branch_causes"][b["cause"]] = st["branch_causes"].get(b["cause"], 0) + 1
    check("T3.partition", st["partition_ok"] == st["with_joint_leak"], st)
    check("T3.excess", st["excess_le_mass"] == st["with_joint_leak"], st)
    check("T3.no_broken_runs", st["broken_runs"] == 0, st)
    check("T3.joint_km1_clean", st["joint_visible_km1"] == 0, st)
    st["examples"] = examples
    # (iv) detector on P1a (v23): global-ledger gate reading ACTUAL holdings, k_comb=2, k_prob=1, tau=2/3
    Y = [0, 1]
    prior = {0: F(1, 2), 1: F(1, 2)}
    sec = {0: 0, 1: 1}
    val = {u: {y: "c" for y in Y} for u in ("uA", "uB", "u2")}
    cls = {u: {y: "d" for y in Y} for u in val}
    sig = {1: {("R", None, "c"): F(3, 5), XOUT: F(2, 5)}, 0: {("R", None, "c"): F(2, 5), XOUT: F(3, 5)}}

    def mech(u):
        return {y: {(("R", u, "c") if o[0] == "R" else o): p for o, p in sig[y].items()} for y in Y}

    def fixed_item(Mx, r, u):
        return lambda G: ("FIX", 0, u, F(0), {y: dict(Mx[y]) for y in Inst.agg(G)}, r)

    types = [(0, ["uA"]), (1, ["uB"]), (0, ["u2"])]
    fixed = {0: fixed_item(mech("uA"), 0, "uA"), 1: fixed_item(mech("uB"), 1, "uB")}
    I = Inst(Y, prior, sec, 2, 2, F(2, 3), [{"uB", "u2"}], val, cls, types, k_comb=2, k_prob=1)
    M = Model(I)
    a_ok = attribute(M, [0, 1, 2], fixed=fixed)
    a_bad = attribute(M, [0, 1, 2], fixed=fixed, joint_gate="actual")
    tr, _ = I.build([0, 1, 2], "IMMEDIATE", "joint", gate="actual", fixed=fixed)
    v = I.audit_prob(tr, [0, 1, 2])
    st["P1a_iv"] = {"I_measurable_broken_runs": a_ok["instance"]["AT-iv_broken_runs"],
                    "actual_gate_broken_runs": a_bad["instance"]["AT-iv_broken_runs"],
                    "actual_gate_contract": fs(a_bad["contracts"]["joint"]),
                    "max_violation_V1": fs(max((x["V1"] for x in v), default=F(0)))}
    check("T3.P1a_iv_detected", a_bad["instance"]["AT-iv_broken_runs"] == ["joint"]
          and max(x["V1"] for x in v) == F(9, 13) and a_ok["instance"]["AT-iv_broken_runs"] == [], st["P1a_iv"])
    return st


def t3b():
    """hand-built AT-iii (fusion-only) example: P2b worlds x independent binary unit e; witnesses {b,u}, {b,e};
    type A:[e, u]; x1 metering.  prob-only releases R(e) (target {b,e}); joint cannot use e (R and singleton D both
    complete {b,e}) and falls back to the 2b LP on u, pinning u on the D-branch (target {b,u})."""
    base = list(range(5))
    pr = [F(1, 7), F(3, 14), F(1, 7), F(3, 14), F(2, 7)]
    Sx, Ux, Cx = [0, 0, 1, 0, 1], [2, 1, 3, 0, 2], [1, 0, 1, 0, 1]
    Y = [(i, e) for i in base for e in (0, 1)]
    prior = {y: pr[y[0]] / 2 for y in Y}
    sec = {y: Sx[y[0]] for y in Y}
    val = {"u": {y: Ux[y[0]] for y in Y}, "e": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    cls = {"u": {y: Cx[y[0]] for y in Y}, "e": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    out = {}
    for met in ("x1", "frozen"):
        I = Inst(Y, prior, sec, 1, 1, F(3, 4), [{"b", "u"}, {"b", "e"}], val, cls, [(0, ["e", "u"])],
                 held0={0: frozenset({"b"})}, metering=met)
        M = Model(I)
        a = attribute(M, [0])
        by = {}
        for e, d in a["events"].items():
            k = f"{e[1]}|{d['cat']}"
            by[k] = by.get(k, F(0)) + d["mass_J"]
        out[met] = {"U": a["U"], "instance": a["instance"], "by_target_category": by,
                    "branches": [{k: b[k] for k in ("target", "mass", "cause", "label")} for b in a["branches"]]}
    check("T3b.AT-iii=3/7", out["x1"]["instance"]["AT-iii"] == F(3, 7) and out["x1"]["instance"]["J_total"] == F(3, 7),
          out["x1"])
    return out


def t6(seeds=range(911000, 914000)):
    """exploratory: how often does the strict set-difference leave anything in AT-iii (generic random families)?"""
    def r3like(rng):
        Y = [1, 2, 3, 4]
        prior = norm({y: F(rng.randint(1, 3)) for y in Y})
        sec = {y: rng.randint(0, 1) for y in Y}
        if len(set(sec.values())) < 2:
            return None
        tau = rng.choice([F(2, 3), F(3, 4)])
        if V1(prior, sec) > tau:
            return None
        val, cls = {}, {}
        for uu in ("a", "b", "c"):
            nv = rng.choice([2, 3])
            vv = {y: rng.randrange(nv) for y in Y}
            val[uu] = vv
            cls[uu] = {y: 0 for y in Y} if rng.random() < 0.5 else {y: vv[y] % 2 for y in Y}
        types = [(0, rng.sample(["a", "b", "c"], 2)), (0, [rng.choice(["a", "b", "c"])])]
        W = [set(rng.sample(["a", "b", "c"], 2))]
        return Inst(Y, prior, sec, 1, 1, tau, W, val, cls, types, metering=rng.choice(["frozen", "x1"])), [0, 1]
    fams = {0: t3_inst_n1, 1: t3_inst_n2, 2: r3like}
    st = {"instances": 0, "with_joint_leak": 0, "cat_instances": {c: 0 for c in CATS}, "masked_instances": 0,
          "partition_ok": 0, "broken": 0}
    for sd in seeds:
        got = fams[sd % 3](random.Random(sd))
        if got is None:
            continue
        I, seq = got
        a = attribute(Model(I), seq)
        st["instances"] += 1
        inst = a["instance"]
        st["broken"] += bool(inst["AT-iv_broken_runs"])
        if inst["J_total"] == 0:
            continue
        st["with_joint_leak"] += 1
        st["partition_ok"] += sum(inst[c] for c in CATS) == inst["J_total"]
        st["masked_instances"] += inst["masked_mass"] > 0
        for c in CATS:
            st["cat_instances"][c] += inst[c] > 0
    check("T6.partition", st["partition_ok"] == st["with_joint_leak"], st)
    return st


# ============================================================================ T4 distributed knowledge, direction, rules
def t4():
    out = {}
    # distributed knowledge: A observes class {1,2} vs {3}; B's cell {2,3} vs {1}; together u = 2
    Y = [1, 2, 3]
    prior = {y: F(1, 3) for y in Y}
    sec = {1: 0, 2: 1, 3: 0}
    I = Inst(Y, prior, sec, 2, 2, F(1), [{"u"}], {"u": {y: y for y in Y}}, {"u": {1: "p", 2: "p", 3: "q"}},
             [(0, ["u"])], K0={0: {y: 0 for y in Y}, 1: {1: "x", 2: "y", 3: "y"}})
    M = Model(I)
    tree = {(y, ((0, ("D", "u", I.cls["u"][y])),)): prior[y] for y in Y}
    br = km2_branches(M, tree)
    v2 = sorted({(b["view"], tuple(sorted(b["worlds"]))) for b in br})
    km1 = km1_node_events(I, tree, "x1")
    out["distributed"] = {"km2_branches": repr(v2), "km1_x1_events": len(km1)}
    km1_w2 = [e for e in km1 if e[1][0] == 2]
    out["distributed"]["km1_x1_events_world2"] = len(km1_w2)
    check("T4.distributed", ((0, 1), (2,)) in v2 and not any(c == (0,) and 2 in w for c, w in v2) and not km1_w2,
          (v2, km1))
    # direction + rules + multiple witnesses: worlds = orders of steps x, y, z
    import itertools
    perms = list(itertools.permutations("xyz"))
    Y = list(range(len(perms)))
    prior = {y: F(1, 6) for y in Y}

    def before(p, q):
        return frozenset(y for y in Y if perms[y].index(p) < perms[y].index(q))
    atoms = {("before", p, q): before(p, q) for p in "xyz" for q in "xyz" if p != q}
    rules = [(frozenset({("before", p, q), ("before", q, r)}), ("before", p, r))
             for p in "xyz" for q in "xyz" for r in "xyz" if len({p, q, r}) == 3]
    I = Inst(Y, prior, {y: 0 for y in Y}, 1, 1, F(1), [], {"d": {y: 0 for y in Y}}, {"d": {y: 0 for y in Y}},
             [(0, ["d"])])
    wit = [("tgt_xz", {("before", "x", "z")}),
           ("tgt_xz_chain", {("before", "x", "y"), ("before", "y", "z")})]
    M = Model(I, extra_atoms=atoms, extra_witnesses=wit, rules=rules, unit_witnesses=False)
    s_xy_yz = before("x", "y") & before("y", "z")          # learned x<y and y<z
    s_yx = before("y", "x")                                   # learned the REVERSED relation only
    s_xz = before("x", "z")
    r1 = M.reconstructed(s_xy_yz)
    r2 = M.reconstructed(s_yx)
    r3 = M.reconstructed(s_xz)
    kn = M.known(s_xy_yz)
    out["order"] = {"x<y,y<z": sorted(r1), "y<x only": sorted(r2), "x<z only": sorted(r3),
                    "closure_adds_nothing_when_rules_valid": M.closure(kn) == kn}
    check("T4.order.chain", r1 == {0, 1})
    check("T4.order.direction", r2 == set())
    check("T4.order.multiwitness", r3 == {0})
    check("T4.order.rules_valid", M.closure(kn) == kn)
    # rules NOT valid in the world model are applied conservatively (background knowledge)
    M2 = Model(I, extra_atoms=atoms, extra_witnesses=wit, unit_witnesses=False,
               rules=[(frozenset({("before", "y", "x")}), ("before", "x", "z"))])
    out["order"]["invalid_rule_conservative"] = sorted(M2.reconstructed(s_yx))
    check("T4.order.invalid_rule", M2.reconstructed(s_yx) == {0})
    return out


# ============================================================================ T5 zero cost
def zc_inst_A(rng):
    nw = rng.randint(4, 6)
    Y = list(range(nw))
    prior = norm({y: F(rng.randint(1, 4)) for y in Y})
    ns = rng.choice([2, 3, 4])
    sec = {y: rng.randrange(ns) for y in Y}
    if len(set(sec.values())) < 2:
        return None
    nv = rng.choice([3, 4])
    uv = {y: rng.randrange(nv) for y in Y}
    f = {v: rng.randrange(2) for v in range(nv)}
    cls = {y: f[uv[y]] for y in Y}
    v1 = V1(prior, sec)
    tau = rng.choice([v1, F(1, 2), F(2, 3), F(3, 4), v1 - F(1, 20)])
    if tau <= 0:
        return None
    return Inst(Y, prior, sec, 1, 1, tau, [{"b", "u"}], {"u": uv, "b": {y: "z" for y in Y}},
                {"u": cls, "b": {y: "z" for y in Y}}, [(0, ["u"])], held0={0: frozenset({"b"})},
                metering=rng.choice(["frozen", "x1"]))


def zc_inst_C(rng, k_comb=2, k_prob=2):
    nw = rng.randint(4, 6)
    Y = list(range(nw))
    prior = norm({y: F(rng.randint(1, 4)) for y in Y})
    ns = rng.choice([2, 3])
    sec = {y: rng.randrange(ns) for y in Y}
    if len(set(sec.values())) < 2:
        return None
    nv = rng.choice([3, 4])
    uv = {y: rng.randrange(nv) for y in Y}
    f = {v: rng.randrange(2) for v in range(nv)}
    cls = {y: f[uv[y]] for y in Y}
    nc = rng.choice([2, 3])
    K0 = {0: {y: 0 for y in Y}, 1: {y: rng.randrange(nc) for y in Y}}
    v1 = max(V1({y: prior[y] for y in Y if K0[1][y] == c}, sec) for c in set(K0[1].values()))
    tau = max(rng.choice([F(1, 2), F(2, 3), F(3, 4), v1]), V1(prior, sec))
    return Inst(Y, prior, sec, 2, 2, tau, [{"b", "u"}], {"u": uv, "b": {y: "z" for y in Y}},
                {"u": cls, "b": {y: "z" for y in Y}}, [(0, ["u"])],
                held0={0: frozenset({"b"}), 1: frozenset()}, K0=K0, k_comb=k_comb, k_prob=k_prob,
                metering=rng.choice(["frozen", "x1"]))


def pre_existing(M):
    from km2 import init_key
    I = M.I
    for c in I.views_comb:
        cells = {}
        for y in I.Y:
            cells.setdefault(init_key(I, c, y), set()).add(y)
        if any(M.reconstructed(frozenset(cl)) for cl in cells.values()):
            return True
    return False


def zc_run(seeds, maker):
    st = {"valid": 0, "pre_existing_skipped": 0, "decision_pins_in_LP_content_opt": 0, "content_cost": 0,
          "decision_cost": 0, "Z1_fail": 0, "Z1_and_cost": 0, "kappa_le_sup": 0, "kappa_monotone": 0,
          "kappa_hits_sup_at_1-1e-6": 0, "max_decision_cost_ratio": F(0)}
    ex = None
    for sd in seeds:
        I = maker(random.Random(sd))
        if I is None:
            continue
        M = Model(I)
        if pre_existing(M):
            st["pre_existing_skipped"] += 1
            continue
        st["valid"] += 1
        stp = make_step(M, root(I), 0, "km1-" + I.metering)
        v1 = stp.lp_plain()
        vc = stp.lp_content()
        sup, ban, _ = stp.exact_sup()
        st["content_cost"] += vc < v1
        ks = [stp.lp_kappa(k) for k in (F(3, 4), F(99, 100), 1 - F(1, 10 ** 6))]
        st["kappa_le_sup"] += all(k <= sup for k in ks)
        st["kappa_monotone"] += ks[0] <= ks[1] <= ks[2]
        st["kappa_hits_sup_at_1-1e-6"] += ks[2] == sup
        # decision pins at an optimum of the content LP
        res = stp.solve(extra=stp.zero_rows(stp.content_banned()))
        pins = stp.pinned_pairs(res[1]) if res else []
        if pins:
            st["decision_pins_in_LP_content_opt"] += 1
            z1 = stp.z1_holds(res[1])
            st["Z1_fail"] += not z1
            if sup < vc and z1:
                st["Z1_and_cost"] += 1
        if sup < vc:
            st["decision_cost"] += 1
            ratio = (vc - sup) / vc
            if ratio > st["max_decision_cost_ratio"]:
                st["max_decision_cost_ratio"] = ratio
                ex = {"seed": sd, "LP_content": vc, "sup": sup}
    st["example"] = ex
    return st


def zc_counterexample():
    """hand-built: k_comb = 1 (KM-v2 protects only {A}), k_prob = 2 (posterior protects {A}, {A, B})."""
    Y = ["a", "a2", "d", "w", "z"]
    prior = {y: F(1, 5) for y in Y}
    sec = {"a": 0, "a2": 1, "d": 0, "w": 0, "z": 1}
    uv = {"a": 1, "a2": 1, "d": 4, "w": 2, "z": 3}
    cls = {"a": "c", "a2": "c", "w": "c", "d": "c2", "z": "c2"}
    K0 = {0: {y: 0 for y in Y}, 1: {"a": 1, "a2": 1, "d": 1, "w": 2, "z": 2}}
    out = {}
    for kc, kp in ((1, 2), (2, 2), (1, 1)):
        for met in ("frozen", "x1"):
            I = Inst(Y, prior, sec, 2, 2, F(3, 4), [{"b", "u"}], {"u": uv, "b": {y: "z" for y in Y}},
                     {"u": cls, "b": {y: "k" for y in Y}}, [(0, ["u"])],
                     held0={0: frozenset({"b"}), 1: frozenset()}, K0=K0, k_comb=kc, k_prob=kp, metering=met)
            M = Model(I)
            stp = make_step(M, root(I), 0, "km1-" + met)
            v, x = stp.solve()
            sup, ban, _ = stp.exact_sup()
            tr, d = I.build([0], "IMMEDIATE", "joint")
            att = attribute(M, [0])
            out[f"kcomb{kc}_kprob{kp}_{met}"] = {
                "pre_existing": pre_existing(M), "LP_km1": v, "LP_content": stp.lp_content(), "KM2_sup": sup,
                "pruned": sorted(map(repr, ban)),
                "LP_kappa": {str(k): stp.lp_kappa(k) for k in (F(3, 4), F(99, 100), 1 - F(1, 10 ** 6))},
                "pins_at_LP_opt": repr(stp.pinned_pairs(x)), "joint_IMM_U": I.utility(tr),
                "joint_IMM_km2_mass": km2_mass(M, tr[-1]), "attribution": att["instance"], "U_modes": att["U"]}
    # variant: same protected families (k_comb = k_prob = 2) but the coalition ALREADY knows u on B's cell 1
    # (world model pins u there): the KM-v2 constraint is vacuous on that cell, and the cell's emissions pin u for {A}
    Y4 = ["a", "a2", "w", "z"]
    I = Inst(Y4, {y: F(1, 4) for y in Y4}, {"a": 0, "a2": 1, "w": 0, "z": 1}, 2, 2, F(3, 4), [{"b", "u"}],
             {"u": {"a": 1, "a2": 1, "w": 2, "z": 3}, "b": {y: "z" for y in Y4}},
             {"u": {"a": "c", "a2": "c", "w": "c", "z": "c2"}, "b": {y: "k" for y in Y4}}, [(0, ["u"])],
             held0={0: frozenset({"b"}), 1: frozenset()}, K0={0: {y: 0 for y in Y4}, 1: {"a": 1, "a2": 1, "w": 2, "z": 2}},
             metering="x1")
    M = Model(I)
    stp = make_step(M, root(I), 0, "km1-x1")
    sup, ban, _ = stp.exact_sup()
    out["pre_existing_variant_k2_x1"] = {"pre_existing": pre_existing(M), "LP_km1": stp.lp_plain(),
                                         "LP_content": stp.lp_content(), "KM2_sup": sup}
    check("T5.pre_existing_variant", out["pre_existing_variant_k2_x1"]["LP_content"] == F(1, 4) and sup == 0,
          out["pre_existing_variant_k2_x1"])
    r = out["kcomb1_kprob2_x1"]
    check("T5.counterexample", r["LP_content"] == F(1, 6) and r["KM2_sup"] == 0 and not r["pre_existing"], r)
    return out


def t5():
    out = {"counterexample": zc_counterexample()}
    out["N1_familyA"] = zc_run(range(910400, 910700), zc_inst_A)
    check("T5.N1_zero_decision_cost", out["N1_familyA"]["decision_cost"] == 0, out["N1_familyA"])
    out["N2_familyC_same_k"] = zc_run(range(910700, 910800), zc_inst_C)
    out["N2_familyC_kcomb1_kprob2"] = zc_run(range(910800, 910900), lambda r: zc_inst_C(r, 1, 2))
    for k in ("N1_familyA", "N2_familyC_same_k", "N2_familyC_kcomb1_kprob2"):
        s = out[k]
        check(f"T5.{k}.kappa_inner", s["kappa_le_sup"] == s["valid"] and s["kappa_monotone"] == s["valid"], s)
        check(f"T5.{k}.Z1_sufficient", s["Z1_and_cost"] == 0, s)
    return out


if __name__ == "__main__":
    t0 = time.time()
    for name, fn in (("T1", t1), ("T2", t2), ("T3", t3), ("T3b", t3b), ("T4", t4), ("T5", t5), ("T6", t6)):
        t1_ = time.time()
        RES[name] = fs(fn())
        print(name, f"{time.time() - t1_:.1f}s", flush=True)
    RES["failures"] = fs(FAIL)
    RES["seconds"] = round(time.time() - t0, 1)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "tests_results.json").write_text(json.dumps(RES, indent=1, ensure_ascii=False))
    print("failures:", len(FAIL))
    for f in FAIL:
        print("  FAIL", f[0], str(f[1])[:400])
    print("total", RES["seconds"], "s")
