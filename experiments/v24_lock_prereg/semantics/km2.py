"""KM-v2 prototype: epistemic (support-based) knowledge metering, closure, attribution of KM-v2 leaks.

Prototype for SEMANTICS_V2.md / ATTRIBUTION.md.  Exact (Fraction) only.  NOT a formal-run harness.
Reuses the frozen v23 engine READ-ONLY (import only, never modified):
    experiments/v23_core_question/fusion_risks/fengine.py  (Inst: history tree, menus, LP, KM-v1 holdings, audits)

Definitions implemented here (numbers refer to SEMANTICS_V2.md):
  atom                 a named event Y_alpha subset of worlds ("val(u) = v", "before(x, y)", ...)        (Def. 2)
  observation key      KM-v2 view key = fengine key (initial cells + outputs to members) + true values of the
                       units initially held by members (held0 is OBSERVED, not just a label)             (Def. 3)
  epistemic knowledge  E_C(o) = {alpha : supp(o) subset Y_alpha} on a positive-probability branch o      (Def. 4)
  closure              Cl_R(E) by positive ground Horn rules over atom names                             (Def. 5)
  violation            some compiled witness (atom set) W subset Cl_R(E_C(o)) while NOT already so on the
                       view's initial cell (pre-existing excluded, same convention as fengine/v21)       (Def. 6)
  cause                'content'  : W subset Cl_R(E(Gamma)) where Gamma = initial cell intersected with the
                                    worlds content-consistent with every observed output (labels alone)
                       'decision' : otherwise (the policy's world-dependent choice cut the support)       (Def. 7)
KM-v1 (labels) = fengine.Inst.holdings with metering 'frozen' or 'x1'.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
FR = HERE.parents[1] / "v23_core_question" / "fusion_risks"
sys.path.insert(0, str(FR))
from fengine import Inst, V1, XOUT  # noqa: E402,F401
from exact_lp import lp_max  # noqa: E402,F401


# ------------------------------------------------------------------------------------------------ atoms / witnesses
class Model:
    """Atoms, Horn rules and compiled witnesses on top of an fengine.Inst.

    unit-level witnesses of the Inst (sets of units) become value-tuple DNFs: for W = {u1, u2} every realised value
    tuple (v1, v2) gives the atom set {('=', u1, v1), ('=', u2, v2)} -- several minimal witnesses (Def. 6(e)).
    extra_atoms: {name: iterable of worlds where it is true}; extra_witnesses: [(target_id, frozenset(atom names))];
    rules: [(frozenset(body), head)] positive ground Horn rules over atom names."""

    def __init__(self, I: Inst, extra_atoms=None, extra_witnesses=None, rules=None, unit_witnesses=True):
        self.I = I
        self.atoms = {}
        for u in I.val:
            for y in I.Y:
                self.atoms.setdefault(("=", u, I.val[u][y]), set()).add(y)
        for a, ys in (extra_atoms or {}).items():
            self.atoms[a] = set(ys)
        self.atoms = {a: frozenset(ys) for a, ys in self.atoms.items()}
        self.rules = list(rules or [])
        self.wits = []                                  # (target_id, frozenset atoms)
        if unit_witnesses:
            for wi, W in enumerate(I.W):
                us = sorted(W)
                tuples = {tuple(I.val[u][y] for u in us) for y in I.Y}
                for t in sorted(tuples, key=repr):
                    self.wits.append((("unitW", wi), frozenset(("=", u, v) for u, v in zip(us, t))))
        for tid, ws in (extra_witnesses or []):
            self.wits.append((tid, frozenset(ws)))

    def known(self, support):
        """E(support): atoms true on every world of the support (support non-empty)."""
        return {a for a, ys in self.atoms.items() if support <= ys}

    def closure(self, facts):
        k = set(facts)
        ch = True
        while ch:
            ch = False
            for body, head in self.rules:
                if head not in k and body <= k:
                    k.add(head)
                    ch = True
        return k

    def reconstructed(self, support):
        """set of witness indices W with W subset Cl_R(E(support))."""
        cl = self.closure(self.known(frozenset(support)))
        return {i for i, (_, ws) in enumerate(self.wits) if ws <= cl}


# ------------------------------------------------------------------------------------------------ observation keys
def held0_of(I, c):
    h = set()
    for m in c:
        h |= I.held0[m]
    return sorted(h)


def init_key(I, c, y):
    return (tuple(I.K0[m][y] for m in c), tuple(I.val[u][y] for u in held0_of(I, c)))


def km2_key(I, c, node):
    y, _ = node
    return (init_key(I, c, y), I.key(c, node)[1])


def content_ok(I, y, o):
    if o[0] == "R":
        return I.val[o[1]][y] == o[2]
    if o[0] == "D":
        return I.cls[o[1]][y] == o[2]
    return True


# ------------------------------------------------------------------------------------------------ KM-v2 audit
def km2_branches(M: Model, tree, views=None):
    """All KM-v2 violations on the (final) tree.  Returns a list of branch events:
    {view, key, wit, worlds: {y: mass}, mass, cause}.  Knowledge only grows along a branch (supports shrink),
    so the final tree contains every reconstruction that happened at any step."""
    I = M.I
    views = views or I.views_comb
    out = []
    init_cache = {}
    for c in views:
        groups = defaultdict(dict)
        for nd, w in tree.items():
            if w:
                groups[km2_key(I, c, nd)][nd] = w
        for k, g in groups.items():
            wy = defaultdict(F)
            for (y, _), w in g.items():
                wy[y] += w
            supp = frozenset(wy)
            rec = M.reconstructed(supp)
            if not rec:
                continue
            ik = k[0]
            if (c, ik) not in init_cache:
                cell = frozenset(y for y in I.Y if I.prior[y] > 0 and init_key(I, c, y) == ik)
                init_cache[(c, ik)] = (cell, M.reconstructed(cell))
            cell, pre = init_cache[(c, ik)]
            new = rec - pre
            if not new:
                continue
            # content set Gamma: initial cell AND content-consistent with every output the view observed
            outs = [o for (_, o) in k[1]]
            gamma = frozenset(y for y in cell if all(content_ok(I, y, o) for o in outs))
            rec_gamma = M.reconstructed(gamma) if gamma else set()
            for wi in sorted(new):
                out.append({"view": c, "key": k, "wit": wi, "worlds": dict(wy),
                            "mass": sum(wy.values()), "cause": "content" if wi in rec_gamma else "decision"})
    return out


def km2_mass(M, tree, views=None):
    """prior mass of final nodes lying on at least one KM-v2-violating view branch (comparable to fengine.audit_closure)."""
    I = M.I
    views = views or I.views_comb
    bad = set()
    for ev in km2_branches(M, tree, views):
        c = ev["view"]
        for nd in tree:
            if tree[nd] and km2_key(I, c, nd) == ev["key"]:
                bad.add(nd)
    return sum((tree[nd] for nd in bad), F(0))


# ------------------------------------------------------------------------------------------------ KM-v1 per branch
def km1_node_events(I, tree, metering, views=None):
    """{(view, node, unit-witness index)} with labelled holdings (fengine.Inst.holdings) covering W, not pre-existing."""
    views = views or I.views_comb
    old = I.metering
    I.metering = metering
    ev = set()
    try:
        for nd, w in tree.items():
            if not w:
                continue
            for c in views:
                h = I.holdings(nd, c)
                h0 = set(held0_of(I, c))
                for wi, W in enumerate(I.W):
                    if W <= h and not W <= h0:
                        ev.add((c, nd, wi))
    finally:
        I.metering = old
    return ev


def km2_node_events(M, tree, views=None):
    """{(view, node, unit-witness index)} -- KM-v2 restricted to unit-level witnesses, per final node."""
    I = M.I
    views = views or I.views_comb
    ev = set()
    for b in km2_branches(M, tree, views):
        tid = M.wits[b["wit"]][0]
        if tid[0] != "unitW":
            continue
        for nd, w in tree.items():
            if w and km2_key(I, b["view"], nd) == b["key"]:
                ev.add((b["view"], nd, tid[1]))
    return ev


# ------------------------------------------------------------------------------------------------ attribution
CATS = ("AT-i", "AT-ii", "AT-i&ii", "AT-iii")


def world_leaks(M, tree, views=None):
    """L[(view, target, y)] = prior-weighted mass of world y on KM-v2-violating branches of that view for that target
    (target = witness target id; value tuples of one unit witness share a target: in world y only y's own tuple can be
    known, knowledge being factive)."""
    L = defaultdict(F)
    br = km2_branches(M, tree, views)
    seen = set()
    for b in br:
        tid = M.wits[b["wit"]][0]
        key = (b["view"], b["key"], tid)
        if key in seen:                     # several tuples of the same target on one branch: count once
            continue
        seen.add(key)
        for y, w in b["worlds"].items():
            L[(b["view"], tid, y)] += w
    return dict(L), br


def contract_audit(I, trees, decs, seq, mode, metering):
    """(iv) program-error detectors: the run must satisfy the semantics it CLAIMS to enforce.
    prob audit (joint/prob), KM-v1 labelled comb audit (joint/comb), I-measurability (one decision per info set)."""
    rep = {"prob_viol": 0, "km1_comb_mass": F(0), "non_I_measurable_steps": 0}
    if mode in ("joint", "prob"):
        rep["prob_viol"] = len(I.audit_prob(trees, seq))
    if mode in ("joint", "comb"):
        rep["km1_comb_mass"] = I.audit_comb(trees[-1], metering)
    for dec in decs:
        rep["non_I_measurable_steps"] += sum(1 for v in dec.values() if len(v) > 1)
    rep["broken"] = bool(rep["prob_viol"] or rep["km1_comb_mass"] or rep["non_I_measurable_steps"])
    return rep


def km1_visible_worlds(I, tree, metering, views=None):
    """{(view, ('unitW', wi), y)} flagged by the KM-v1 labelled audit on some node of world y."""
    return {(c, ("unitW", wi), nd[0]) for (c, nd, wi) in km1_node_events(I, tree, metering, views)}


def attribute(M, seq, policy="IMMEDIATE", gate=None, joint_gate=None, fixed=None):
    """Paired attribution on ONE instance (same worlds, prior, request sequence, candidate set, controller rule).
    Runs joint / comb-only / prob-only with the same controller and the instance's KM-v1 metering.
    gate / joint_gate: fengine build gate ('actual' = reads hidden holdings; used only to exercise the (iv) detector).
    Returns event-level classification of every Joint KM-v2 event, view- and instance-level summaries."""
    I = M.I
    runs = {}
    for mode in ("joint", "comb", "prob"):
        g = joint_gate if (mode == "joint" and joint_gate) else gate
        trees, decs = I.build(seq, policy, mode, gate=g, fixed=fixed)
        L, br = world_leaks(M, trees[-1])
        runs[mode] = {"trees": trees, "L": L, "branches": br,
                      "km1_visible": km1_visible_worlds(I, trees[-1], I.metering),
                      "contract": contract_audit(I, trees, decs, seq, mode, I.metering), "U": I.utility(trees)}
    LJ, LC, LP = runs["joint"]["L"], runs["comb"]["L"], runs["prob"]["L"]
    ev = {}
    for e, mJ in LJ.items():
        inC, inP = LC.get(e, F(0)) > 0, LP.get(e, F(0)) > 0
        cat = "AT-i&ii" if (inC and inP) else "AT-i" if inC else "AT-ii" if inP else "AT-iii"
        excess = max(F(0), mJ - max(LC.get(e, F(0)), LP.get(e, F(0))))
        # visibility sub-tag: KM-v1-visible in a single-mechanism run but invisible in Joint = "masking by fusion"
        visJ = e in runs["joint"]["km1_visible"]
        visS = (inC and e in runs["comb"]["km1_visible"]) or (inP and e in runs["prob"]["km1_visible"])
        ev[e] = {"cat": cat, "mass_J": mJ, "mass_C": LC.get(e, F(0)), "mass_P": LP.get(e, F(0)), "excess": excess,
                 "km1_visible_J": visJ, "masked": (not visJ) and visS}
    # branch level: a Joint branch is labelled by the categories of its worlds' events
    branch = []
    for b in runs["joint"]["branches"]:
        tid = M.wits[b["wit"]][0]
        cats = {ev[(b["view"], tid, y)]["cat"] for y in b["worlds"]}
        branch.append({"view": b["view"], "target": tid, "mass": b["mass"], "cause": b["cause"],
                       "label": cats.pop() if len(cats) == 1 else "mixed"})
    # view level (view, target): masses by category
    view = defaultdict(lambda: {c: F(0) for c in CATS})
    for (c, tid, y), d in ev.items():
        view[(c, tid)][d["cat"]] += d["mass_J"]
    inst = {c: sum((d["mass_J"] for d in ev.values() if d["cat"] == c), F(0)) for c in CATS}
    inst["AT-iv_broken_runs"] = [m for m in runs if runs[m]["contract"]["broken"]]
    inst["excess_total"] = sum((d["excess"] for d in ev.values()), F(0))
    inst["masked_mass"] = sum((d["mass_J"] for d in ev.values() if d["masked"]), F(0))
    inst["km1_visible_in_J_mass"] = sum((d["mass_J"] for d in ev.values() if d["km1_visible_J"]), F(0))
    inst["J_total"] = sum((d["mass_J"] for d in ev.values()), F(0))
    inst["prevented_by_joint"] = {
        "C_only_events_not_in_J": sum((m for e, m in LC.items() if e not in LJ), F(0)),
        "P_only_events_not_in_J": sum((m for e, m in LP.items() if e not in LJ), F(0))}
    return {"events": ev, "branches": branch, "views": dict(view), "instance": inst,
            "contracts": {m: runs[m]["contract"] for m in runs}, "U": {m: runs[m]["U"] for m in runs}}
