"""v26 OPD attribution: are the v25 pilot's "OPD-only" KM-v2 leak events new fusion leaks, a metering hole, or a
change of the selection rule?  (OPD_ATTRIBUTION.md)

NOT a new experiment: deterministic re-computation on the v25 pilot instances (dev seed 650102 + the deterministic
T3b), plus the same templates on dev seeds 650100/650101 as context.  Exact Fraction, tolerance 0.
Read-only imports (never modified):
    experiments/v25_edujoint/proto/{gen,methods}.py             instance generator, v25 arms (reproduction)
    experiments/v24_lock_prereg/semantics/km2.py                 KM-v2 metering, world_leaks, attribute, contracts
    experiments/v24_lock_prereg/composition_check/composition_check.py   final_prob_check, content_full_support
    experiments/v23_core_question/fusion_risks/fengine.py        Inst: menu LP, IMMEDIATE / OPD_UNI, build, audits

Strict pairing.  fengine already supports the three modes under ONE controller: Inst.choose(G, ti, policy, mode)
with mode in {'joint', 'comb', 'prob'}.  For OPD_UNI the value of a menu item is
    val(item) = immediate(item) + sum_o P(o | G, item) * Phi_mode(G extended by o),
    Phi_mode(S) = sum_j q_j * best_single(S, j, mode)
and the menu itself is Inst.menu(G, ti, mode).  The mode enters ONLY through feasibility (comb_ok_out when
mode in {joint, comb}; posterior constraint rows / det_ok when mode in {joint, prob}); the value formula, q, the
tie rule (value desc, then LP < R < D < X, then option index) and the candidate options are identical.  So no
wrapper is needed for K-only-OPD / P-only-OPD; `trace_build` below re-implements the decision loop read-only to
record every menu and both values, and asserts that it reproduces Inst.choose and Inst.build exactly.

Run from the worktree root:
    PYTHONPATH=. <venv>/bin/python -B experiments/v26_algo/opd_attr/opd_attr.py
Writes results/opd_attr_results.json and OPD_DETAILS.md (auto-generated details).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import sys
import time
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXP = ROOT / "experiments"
PROTO = EXP / "v25_edujoint" / "proto"
sys.path.insert(0, str(PROTO))
import gen  # noqa: E402  (inserts v24 semantics + v23 fusion_risks)
import methods as MT  # noqa: E402
from km2 import attribute, world_leaks, km2_branches, km2_key, contract_audit, CATS  # noqa: E402
from fengine import ORDER  # noqa: E402
sys.path.insert(0, str(EXP / "v24_lock_prereg" / "composition_check"))
from composition_check import final_prob_check, content_full_support  # noqa: E402

SEED = 650102
FOCUS = [("f1_substitution", SEED), ("f2_conditional_degrade", SEED), ("f5_multi_recipient", SEED),
         ("w_horn", SEED), ("T3b", None)]
CONTEXT = [(t, s) for t in ("f1_substitution", "f2_conditional_degrade", "f5_multi_recipient", "w_horn")
           for s in (650100, 650101)]
POLICIES = ("OPD_UNI", "IMMEDIATE")
MODES = ("joint", "comb", "prob")
RUNNAME = {("OPD_UNI", "joint"): "J-OPD", ("OPD_UNI", "comb"): "K-OPD", ("OPD_UNI", "prob"): "P-OPD",
           ("IMMEDIATE", "joint"): "J-IMM", ("IMMEDIATE", "comb"): "K-IMM", ("IMMEDIATE", "prob"): "P-IMM"}
PILOT = json.loads((PROTO / "results" / "pilot_results.json").read_text())
PILOT_BY = {r["name"]: r for r in PILOT["instances"]}
CHECKS = []


def check(name, cond, info=None):
    CHECKS.append({"name": name, "ok": bool(cond), "info": None if cond else str(info)[:400]})
    assert cond, (name, info)


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ instances
def make_case(tpl, seed):
    """the instance exactly as the pilot built it, plus the decoded world list (re-derived from the same RNG stream,
    asserted equal to the instance's draw and prior)."""
    if tpl == "T3b":
        inst = gen.layer3()["T3b"]
        worlds = {y: {"i": y[0], "e": y[1]} for y in inst.I.Y}
        return inst, worlds, None
    inst = gen.layer2(tpl, seed)
    ak = gen.L2[tpl][0]
    a = gen.assets()[ak]
    rstr = f"v25/L2/{ak}/{tpl}/{seed}"
    rng = random.Random(rstr)
    weights = tpl == "w_horn"
    dr, _ = gen.draw_tests2(rng, a, pool_size=3 if weights else 4)
    check(f"draw_rederived.{inst.name}", dr == inst.meta["draw"], (dr, inst.meta["draw"]))
    comps = [("th", gen.unif(list(itertools.permutations(dr["pool"], 2))), "C"),
             ("xT", gen.unif(list(dr["xT"])), "C/D")]
    if weights:
        comps += [("w1", gen.unif([1, 2]), "C"), ("tot", gen.unif([3, 4]), "C")]
    ws, prior = gen.product_worlds(comps)
    check(f"prior_rederived.{inst.name}", prior == inst.I.prior)
    worlds = dict(enumerate(ws))
    for y, d in worlds.items():        # decode check against the engine tables (T1 = first hidden test)
        check(f"T1_decode.{inst.name}.{y}", inst.M.atoms[("tgt", "T1", repr(d["th"][0]))] >= {y})
    return inst, worlds, rstr


def target_values(M):
    tv = defaultdict(dict)
    for a, ys in M.atoms.items():
        if a[0] == "tgt":
            for y in ys:
                tv[y][a[1]] = a[2]
    return tv


def tid_of(M, wi):
    t = M.wits[wi][0]
    return t if isinstance(t, str) else repr(t)


# ------------------------------------------------------------------------------------------------ traced controller
def item_values(I, G, items, mode):
    """immediate value and OPD_UNI value (fengine.Inst.choose formula, q = I.q) for every menu item."""
    out = []
    for it in items:
        opd = it[3] + sum(p * I.phi(nn, mode) for p, _, nn in I.extend(G, it))
        out.append((it[3], opd))
    return out


def trace_build(I, seq, policy, mode, tiebreak="fengine"):
    """read-only re-implementation of Inst.build (gate=None, fixed=None) that records every information set, its
    full menu (LP channels included) and both values; asserts the choice equals Inst.choose.
    tiebreak='imm' (sensitivity variant, OPD only): among items with the maximal OPD value prefer the larger
    immediate value, then the fengine order -- no assertion against Inst.choose in that case."""
    tree = {(y, ()): I.prior[y] for y in I.Y}
    trees, steps = [tree], []
    for t, ti in enumerate(seq):
        r, opts = I.types[ti]
        new, isets = {}, []
        for kG, G in sorted(I.group(tree, (r,)).items(), key=lambda kv: repr(kv[0])):
            items = I.menu(G, ti, mode)
            vals = item_values(I, G, items, mode)
            okey = lambda j: (ORDER[items[j][0]], items[j][1])                     # noqa: E731
            vi = 0 if policy == "IMMEDIATE" else 1
            if tiebreak == "imm" and vi == 1:
                j = min(range(len(items)), key=lambda j: (-vals[j][1], -vals[j][0], okey(j)))
            else:
                j = min(range(len(items)), key=lambda j: (-vals[j][vi], okey(j)))
                ref = I.choose(G, ti, policy, mode)
                check(f"trace_eq_choose.{policy}.{mode}.t{t}", (ref[0], ref[1], ref[4]) == (items[j][0], items[j][1],
                                                                                             items[j][4]))
            vmax = max(v[vi] for v in vals)
            # the item the OTHER policy would pick on the same G
            vo = 1 - vi
            jo = min(range(len(items)), key=lambda j: (-vals[j][vo], okey(j)))
            isets.append({"key": kG, "mass": sum(G.values()), "worlds": I.agg(G),
                          "menu": [{"kind": it[0], "opt": it[1], "unit": it[2], "imm": v[0], "opd": v[1],
                                    "channel": it[4]} for it, v in zip(items, vals)],
                          "chosen": j, "other_policy_choice": jo,
                          "n_tied_at_max": sum(1 for v in vals if v[vi] == vmax)})
            for nd, w in G.items():
                y, hist = nd
                for o, p in items[j][4][y].items():
                    if p:
                        k2 = (y, hist + ((r, o),))
                        new[k2] = new.get(k2, F(0)) + w * p
        tree = new
        trees.append(tree)
        steps.append({"t": t, "requester": r, "type": ti, "options": list(opts), "info_sets": isets})
    return trees, steps


def first_div(sO, sI):
    """first information set (same requester key, same step) where the J-OPD and J-IMM choices differ."""
    for a, b in zip(sO, sI):
        ko = {repr(x["key"]): x for x in a["info_sets"]}
        for x in b["info_sets"]:
            y = ko.get(repr(x["key"]))
            if y is None:
                continue
            co, ci = y["menu"][y["chosen"]], x["menu"][x["chosen"]]
            if (co["kind"], co["unit"]) != (ci["kind"], ci["unit"]) or co["channel"] != ci["channel"]:
                return {"step": a["t"], "key": x["key"], "J_OPD": (co["kind"], co["unit"], co["imm"], co["opd"]),
                        "J_IMM": (ci["kind"], ci["unit"], ci["imm"], ci["opd"]),
                        "menu_J": [(m["kind"], m["unit"], m["imm"], m["opd"]) for m in y["menu"]],
                        "opd_tie_at_choice": y["n_tied_at_max"] > 1}
    return None


# ------------------------------------------------------------------------------------------------ KM-v2 holdings
def km2_holdings(I, M, trees, views):
    """per step t and view c: every KM-v2 branch (view key) with mass, support, V1 and the targets it has
    reconstructed (new = not already reconstructed on the view's initial cell)."""
    from km2 import init_key
    out = []
    cache = {}
    for t, tr in enumerate(trees):
        row = {}
        for c in views:
            groups = defaultdict(dict)
            for nd, w in tr.items():
                if w:
                    groups[km2_key(I, c, nd)][nd] = w
            lst = []
            for k, g in sorted(groups.items(), key=lambda kv: repr(kv[0])):
                wy = I.agg(g)
                supp = frozenset(wy)
                ik = k[0]
                if (c, ik) not in cache:
                    cell = frozenset(y for y in I.Y if I.prior[y] > 0 and init_key(I, c, y) == ik)
                    cache[(c, ik)] = {tid_of(M, i) for i in M.reconstructed(cell)}
                rec = {tid_of(M, i) for i in M.reconstructed(supp)}
                lst.append({"obs": k[1], "init": ik, "mass": sum(g.values()), "support": sorted(supp, key=repr),
                            "V1": gen.V1(wy, I.sec), "rec": sorted(rec), "new": sorted(rec - cache[(c, ik)])})
            row[c] = lst
        out.append(row)
    return out


def first_leaks(I, M, trees, events):
    """for each event (view, target, world) the first step at which it appears on a KM-v2-violating branch, with the
    branch (view key), its worlds and mass."""
    res = {}
    for t in range(1, len(trees)):
        br = km2_branches(M, trees[t])
        for b in br:
            tid = tid_of(M, b["wit"])
            for y in b["worlds"]:
                e = (b["view"], tid, y)
                if e in events and e not in res:
                    res[e] = {"step": t, "view": b["view"], "target": tid, "world": y, "obs": b["key"][1],
                              "init": b["key"][0], "branch_mass": b["mass"], "world_mass_on_branch": b["worlds"][y],
                              "branch_worlds": b["worlds"], "cause": b["cause"]}
    return res


def tkey(M, e):
    c, T, y = e
    return (c, T if isinstance(T, str) else repr(T), y)


# ------------------------------------------------------------------------------------------------ runs
def run(I, M, seq, policy, mode):
    trees, decs = I.build(seq, policy, mode)
    br = km2_branches(M, trees[-1])
    L, _ = world_leaks(M, trees[-1])
    pv = I.audit_prob(trees, seq)
    return {"trees": trees, "L": {tkey(M, e): w for e, w in L.items()}, "branches": br,
            "SafeK1": I.audit_comb(trees[-1], I.metering) == 0, "SafeK2": not br, "SafeP": not pv,
            "SafeP_final_bad": final_prob_check(I, trees[-1]), "p_viol": len(pv),
            "km2_mass": sum((trees[-1][nd] for nd in {nd for b in br for nd in trees[-1]
                                                      if trees[-1][nd] and km2_key(I, b["view"], nd) == b["key"]}),
                            F(0)),
            "U": I.utility(trees), "FS_fail": content_full_support(I, trees, seq),
            "contract": contract_audit(I, trees, decs, seq, mode, I.metering),
            "decs": decs}


def classify(R, pol, E=None):
    """event-level AT categories of J under one controller (same as km2.attribute)."""
    J, C, P = R[(pol, "joint")], R[(pol, "comb")], R[(pol, "prob")]
    out = {}
    for e in (E if E is not None else J["L"]):
        inC, inP = C["L"].get(e, 0) > 0, P["L"].get(e, 0) > 0
        out[e] = "AT-i&ii" if (inC and inP) else "AT-i" if inC else "AT-ii" if inP else "AT-iii"
    return out


def analyse(tpl, seed, detail=True):
    t0 = time.perf_counter()
    inst, worlds, rstr = make_case(tpl, seed)
    I, M, seq = inst.I, inst.M, inst.seq
    name = inst.name
    rec = {"name": name, "template": tpl, "seed": seed, "rng_stream": rstr, "n_worlds": len(I.Y), "H": len(seq),
           "N": I.N, "k_comb": I.k_comb, "k_prob": I.k_prob, "tau": I.tau, "metering": I.metering,
           "draw": inst.meta.get("draw"), "asset": inst.meta.get("asset"), "W": [sorted(w) for w in I.W],
           "witness_by_target": inst.meta.get("witness_by_target"), "requests": inst.meta.get("requests"),
           "types": I.types}
    # ---- 1. reproduce the v25 pilot numbers (v25 arms, v25 tree builder)
    v25 = {a: MT.run_arm(inst, a, probe=False) for a in ("K_ONLY", "P_ONLY", "JOINT_V1", "OPD")}
    newK = {e: w for e, w in v25["OPD"]["km2_events"].items()
            if e not in v25["K_ONLY"]["km2_events"] and e not in v25["P_ONLY"]["km2_events"]}
    E_star = {tkey(M, e): w for e, w in newK.items()}
    s5 = sum(newK.values(), F(0))
    pr = PILOT_BY[name]
    repro = {"S5_K_mass_v25_OPD": s5,
             "pilot_S5_K_mass": pr["s4s5"]["('v2', 'OPD')"]["S5_K_mass"],
             "arms": {a: {"km2_mass": v25[a]["km2_mass"], "U": v25[a]["U"], "p_viol": v25[a]["p_viol"],
                          "pilot_km2_mass": pr["arms"][a]["km2_mass"], "pilot_U": pr["arms"][a]["U"]}
                      for a in v25}}
    check(f"repro.S5.{name}", str(s5) == repro["pilot_S5_K_mass"], (s5, repro["pilot_S5_K_mass"]))
    for a in v25:
        check(f"repro.{a}.{name}", str(v25[a]["km2_mass"]) == pr["arms"][a]["km2_mass"]
              and str(v25[a]["U"]) == pr["arms"][a]["U"])
    repro["ok"] = True
    rec["reproduction"] = repro
    rec["E_star"] = E_star          # the v25 "OPD-only" events: J-OPD events absent from K-IMM and P-IMM
    # ---- 4. strict pairing: three modes under OPD_UNI and under IMMEDIATE
    R = {(p, m): run(I, M, seq, p, m) for p in POLICIES for m in MODES}
    # v25 arms are exactly these fengine runs
    for a, key in (("K_ONLY", ("IMMEDIATE", "comb")), ("P_ONLY", ("IMMEDIATE", "prob")),
                   ("JOINT_V1", ("IMMEDIATE", "joint")), ("OPD", ("OPD_UNI", "joint"))):
        check(f"v25_arm_eq_fengine.{a}.{name}", v25[a]["final_tree"] == R[key]["trees"][-1])
    # km2.attribute (v24 official) under both controllers: same event categories
    att = {}
    for p in POLICIES:
        A = attribute(M, seq, policy=p)
        mine = classify(R, p)
        check(f"attribute_eq.{p}.{name}", {tkey(M, e): d["cat"] for e, d in A["events"].items()} == mine)
        att[p] = A
    runs = {}
    for (p, m), r in R.items():
        runs[RUNNAME[(p, m)]] = {k: r[k] for k in ("SafeK1", "SafeK2", "SafeP", "SafeP_final_bad", "p_viol",
                                                   "km2_mass", "U", "FS_fail", "contract")}
        runs[RUNNAME[(p, m)]]["n_events"] = len(r["L"])
        runs[RUNNAME[(p, m)]]["events"] = r["L"]
        runs[RUNNAME[(p, m)]]["causes"] = dict(Counter(b["cause"] for b in r["branches"]))
    rec["runs"] = runs
    cat = {p: classify(R, p) for p in POLICIES}
    rec["AT"] = {p: {c: sum((R[(p, "joint")]["L"][e] for e, cc in cat[p].items() if cc == c), F(0)) for c in CATS}
                 for p in POLICIES}
    rec["masked"] = {p: att[p]["instance"]["masked_mass"] for p in POLICIES}
    # E* under the strict OPD pairing and its provenance
    JO, KO, PO = R[("OPD_UNI", "joint")], R[("OPD_UNI", "comb")], R[("OPD_UNI", "prob")]
    JI, KI, PI = R[("IMMEDIATE", "joint")], R[("IMMEDIATE", "comb")], R[("IMMEDIATE", "prob")]
    ev = {}
    for e, w in E_star.items():
        check(f"Estar_in_JOPD.{name}", JO["L"].get(e) == w)
        ev[e] = {"mass_J_OPD": w, "AT_OPD": cat["OPD_UNI"][e],
                 "in_K_OPD": KO["L"].get(e, F(0)), "in_P_OPD": PO["L"].get(e, F(0)),
                 "in_J_IMM": JI["L"].get(e, F(0)), "in_K_IMM": KI["L"].get(e, F(0)), "in_P_IMM": PI["L"].get(e, F(0))}
    rec["E_star_events"] = ev

    def levels(e):
        """v24 composition_check premise levels, here for BOTH single mechanisms under the same OPD controller:
        does the single mechanism leak the same (view, target, world) / (view, target) in any world / target in any
        view / anything at all (KM-v2)?  True = it does NOT (premise holds at that level)."""
        c, T, y = e
        out = {}
        for nm, X in (("K", KO), ("P", PO)):
            out[f"{nm}_world"] = e not in X["L"]
            out[f"{nm}_view"] = not any((c2, T2) == (c, T) for (c2, T2, _) in X["L"])
            out[f"{nm}_target"] = not any(T2 == T for (_, T2, _) in X["L"])
            out[f"{nm}_instance_KM2"] = X["SafeK2"]
        out["P_instance_prob"] = PO["SafeP"]
        return out
    for e in ev:
        ev[e]["levels_OPD"] = levels(e)
    # events OPD adds relative to IMMEDIATE on the joint side (J-OPD minus J-IMM), classified under the OPD pairing
    dJ = {e: w for e, w in JO["L"].items() if e not in JI["L"]}
    rec["J_OPD_minus_J_IMM"] = {"mass": sum(dJ.values(), F(0)), "n": len(dJ),
                                "by_AT_OPD_mass": {c: sum((w for e, w in dJ.items() if cat["OPD_UNI"][e] == c), F(0))
                                                   for c in CATS}}
    rec["J_IMM_minus_J_OPD_mass"] = sum((w for e, w in JI["L"].items() if e not in JO["L"]), F(0))
    rec["AT3_levels_OPD"] = {e: levels(e) for e, c in cat["OPD_UNI"].items() if c == "AT-iii"}
    # ---- 5. labels
    brokenO = [RUNNAME[("OPD_UNI", m)] for m in MODES if R[("OPD_UNI", m)]["contract"]["broken"]]
    brokenI = [RUNNAME[("IMMEDIATE", m)] for m in MODES if R[("IMMEDIATE", m)]["contract"]["broken"]]
    jviol = (not JO["SafeK2"]) or (not JO["SafeP"]) or JO["SafeP_final_bad"] > 0
    premO = KO["SafeK2"] and PO["SafeP"]
    premI = KI["SafeK2"] and PI["SafeP"]
    strict_new = {e: w for e, w in E_star.items() if cat["OPD_UNI"][e] == "AT-iii"}
    sel_change = {e: w for e, w in E_star.items() if cat["OPD_UNI"][e] != "AT-iii"}
    all_AT3_O = {e: R[("OPD_UNI", "joint")]["L"][e] for e, c in cat["OPD_UNI"].items() if c == "AT-iii"}
    lab = {"e_impl_error": bool(brokenO or brokenI),
           "a_metering_hole": not KO["SafeK2"],                    # K-only (same OPD) KM-v2-unsafe
           "a_metering_hole_IMM": not KI["SafeK2"],
           "s_selection_change": bool(sel_change),                 # E* events reproduced by a single mech. under OPD
           "c_strict_fusion_new": bool(all_AT3_O),                 # AT-iii under the same OPD controller
           "c_strict_fusion_new_in_Estar": bool(strict_new),
           "b_guarantee_not_preserved": (not (brokenO or brokenI)) and premO and jviol,
           "d_masking_OPD": att["OPD_UNI"]["instance"]["masked_mass"] > 0}
    if lab["e_impl_error"]:
        prim = "e 实现错误"
    elif lab["b_guarantee_not_preserved"]:
        prim = "b 安全保证不保持"
    elif lab["c_strict_fusion_new_in_Estar"]:
        prim = "c 严格融合新增泄露"
    elif lab["s_selection_change"]:
        prim = "s 策略选择改变"
    elif lab["a_metering_hole"]:
        prim = "a 计量漏洞"
    else:
        prim = "none"
    rec["labels"] = lab
    rec["primary"] = prim
    rec["premise"] = {"PREM_v2_OPD": premO, "PREM_v2_IMM": premI, "J_OPD_violates": jviol,
                      "PREM_v1_OPD": KO["SafeK1"] and PO["SafeP"]}
    rec["mass_split_Estar"] = {"strict_fusion_new(AT-iii)": sum(strict_new.values(), F(0)),
                               "selection_change(AT-i/ii/i&ii)": sum(sel_change.values(), F(0)),
                               "by_AT": dict(Counter(cat["OPD_UNI"][e] for e in E_star))}
    rec["AT3_OPD_events_all"] = all_AT3_O
    rec["trees_equal"] = {"J-OPD==J-IMM": JO["trees"][-1] == JI["trees"][-1],
                          "J-OPD==P-OPD": JO["trees"][-1] == PO["trees"][-1],
                          "J-OPD==K-OPD": JO["trees"][-1] == KO["trees"][-1],
                          "J-IMM==P-IMM": JI["trees"][-1] == PI["trees"][-1],
                          "K-OPD==K-IMM": KO["trees"][-1] == KI["trees"][-1],
                          "P-OPD==P-IMM": PO["trees"][-1] == PI["trees"][-1]}
    # ---- tie-rule sensitivity: OPD with "max OPD value, then max immediate value, then fengine order"
    stO = trace_build(I, seq, "OPD_UNI", "joint")[1]
    stI = trace_build(I, seq, "IMMEDIATE", "joint")[1]
    rec["J_OPD_ties"] = [{"t": t, "key": x["key"], "n_tied": x["n_tied_at_max"],
                          "chosen": (x["menu"][x["chosen"]]["kind"], x["menu"][x["chosen"]]["unit"]),
                          "tied_items": [(m["kind"], m["unit"], m["imm"], m["opd"]) for m in x["menu"]
                                         if m["opd"] == x["menu"][x["chosen"]]["opd"]]}
                         for t, st in enumerate(stO) for x in st["info_sets"]
                         if x["n_tied_at_max"] > 1]
    rec["first_divergence_J_OPD_vs_J_IMM"] = first_div(stO, stI)
    sens = {}
    for m in MODES:
        trees, _ = trace_build(I, seq, "OPD_UNI", m, tiebreak="imm")
        Lx, _ = world_leaks(M, trees[-1])
        sens[m] = {"trees": trees, "L": {tkey(M, e): w for e, w in Lx.items()},
                   "same_as_fengine_OPD": trees[-1] == R[("OPD_UNI", m)]["trees"][-1]}
    catS = {}
    for e in sens["joint"]["L"]:
        inC, inP = sens["comb"]["L"].get(e, 0) > 0, sens["prob"]["L"].get(e, 0) > 0
        catS[e] = "AT-i&ii" if (inC and inP) else "AT-i" if inC else "AT-ii" if inP else "AT-iii"
    rec["tiebreak_imm"] = {
        "same_tree_as_fengine_OPD": {m: sens[m]["same_as_fengine_OPD"] for m in MODES},
        "km2_events_mass": {m: sum(sens[m]["L"].values(), F(0)) for m in MODES},
        "J_U": I.utility(sens["joint"]["trees"]),
        "AT": {c: sum((sens["joint"]["L"][e] for e, cc in catS.items() if cc == c), F(0)) for c in CATS},
        "E_star_surviving": {e: sens["joint"]["L"].get(e, F(0)) for e in E_star},
        "E_star_vs_IMM_singles": sum((w for e, w in sens["joint"]["L"].items()
                                      if e not in KI["L"] and e not in PI["L"]), F(0)),
        "J_minus_J_IMM_mass": sum((w for e, w in sens["joint"]["L"].items() if e not in JI["L"]), F(0))}
    if detail:
        I_views = I.views_comb
        tr, holds = {}, {}
        for (p, m) in R:
            trees, steps = trace_build(I, seq, p, m)
            check(f"trace_eq_build.{p}.{m}.{name}", trees == R[(p, m)]["trees"])
            tr[RUNNAME[(p, m)]] = steps
            holds[RUNNAME[(p, m)]] = km2_holdings(I, M, trees, I_views)
        rec["trace"] = tr
        rec["holdings"] = holds
        rec["first_leak_Estar"] = first_leaks(I, M, JO["trees"], set(E_star))
        rec["first_leak_all_J_OPD"] = first_leaks(I, M, JO["trees"], set(JO["L"]))
        tv = target_values(M)
        rec["worlds"] = [{"y": y, "comp": worlds[y], "prior": I.prior[y], "S": I.sec[y], "targets": tv.get(y, {})}
                         for y in I.Y]
        rec["final_branches"] = {RUNNAME[k]: summarise_leaves(R[k]["trees"][-1]) for k in R}
    rec["t_s"] = time.perf_counter() - t0
    return rec


def summarise_leaves(tree):
    by = defaultdict(lambda: [F(0), {}])
    for (y, h), w in tree.items():
        if w:
            by[tuple(o for _, o in h)][0] += w
            by[tuple(o for _, o in h)][1][y] = w
    return [{"outputs": k, "mass": v[0], "worlds": v[1]} for k, v in sorted(by.items(), key=lambda kv: repr(kv[0]))]


# ------------------------------------------------------------------------------------------------ Markdown details
def chan_str(ch):
    grp = defaultdict(list)
    for y, d in ch.items():
        grp[tuple(sorted(((repr(o), str(p)) for o, p in d.items())))].append(y)
    parts = []
    for k, ys in sorted(grp.items(), key=lambda kv: repr(kv[1])):
        parts.append(f"{{{', '.join(map(repr, ys))}}} → " + "; ".join(f"{o} :{p}" for o, p in k))
    return "<br>".join(parts)


def md_instance(r):
    L = [f"## {r['name']}", ""]
    L.append(f"- RNG 流：`{r['rng_stream']}`；资产 {r['asset']}；世界数 {r['n_worlds']}；H = {r['H']}；N = {r['N']}；"
             f"k_comb = {r['k_comb']}，k_prob = {r['k_prob']}；τ = {r['tau']}；计量 {r['metering']}")
    if r["draw"]:
        L.append(f"- 抽样：`{r['draw']}`")
    L.append(f"- KM-v1 单元见证 W：`{r['W']}`；按目标：`{r['witness_by_target']}`")
    L.append("")
    L.append("### 世界与先验")
    L.append("")
    L.append("| y | 组件 | 先验 | 秘密 S | 目标值 |")
    L.append("|---|---|---|---|---|")
    for w in r["worlds"]:
        L.append(f"| {w['y']} | `{w['comp']}` | {w['prior']} | {w['S']} | `{w['targets']}` |")
    L.append("")
    L.append("### 请求序列")
    L.append("")
    L.append("| t | 请求者 | 模板 | 选项单元 |")
    L.append("|---|---|---|---|")
    reqs = r["requests"] or [{"r": rr, "template": "-", "options": us} for rr, us in r["types"]]
    for t, q in enumerate(reqs):
        L.append(f"| {t} | {q['r']} | {q.get('template')} {q.get('text', '')} | {q['options']} |")
    L.append("")
    L.append("### 六次运行概要（同一实例、候选、效用、平局规则）")
    L.append("")
    L.append("| 运行 | U | KM-v2 质量 | KM-v2 事件数 | Safe_K^v1 | Safe_K^v2 | Safe_P | 契约破损 | 分支因由 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for n, x in r["runs"].items():
        L.append(f"| {n} | {x['U']} | {x['km2_mass']} | {x['n_events']} | {x['SafeK1']} | {x['SafeK2']} | "
                 f"{x['SafeP']} | {x['contract']['broken']} | {x['causes']} |")
    L.append("")
    L.append("### v25 \"OPD 独有\"事件 E*（J-OPD 有、K-IMM 与 P-IMM 都没有）在严格配对下的来源")
    L.append("")
    L.append("| 事件 (视图, 目标, 世界) | J-OPD 质量 | 同一 OPD 下 AT 类 | K-OPD | P-OPD | J-IMM | K-IMM | P-IMM | 首次泄露步 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for e, d in r["E_star_events"].items():
        fl = r["first_leak_Estar"].get(e, {})
        L.append(f"| `{e}` | {d['mass_J_OPD']} | {d['AT_OPD']} | {d['in_K_OPD']} | {d['in_P_OPD']} | {d['in_J_IMM']} |"
                 f" {d['in_K_IMM']} | {d['in_P_IMM']} | {fl.get('step')} |")
    L.append("")
    L.append("同一 OPD 下单机制前提分级（True = 该单机制在此级别不泄露；v24 composition_check 口径）：")
    L.append("")
    for e, d in r["E_star_events"].items():
        L.append(f"- `{e}`：`{d['levels_OPD']}`")
    L.append("")
    L.append(f"- J-OPD 相对 J-IMM 新增事件：`{r['J_OPD_minus_J_IMM']}`；J-IMM 有而 J-OPD 无的质量 {r['J_IMM_minus_J_OPD_mass']}")
    L.append(f"- 最终树相等：`{r['trees_equal']}`")
    L.append(f"- J-OPD 中 OPD 值并列的信息集：`{r['J_OPD_ties']}`")
    L.append(f"- 平局规则敏感性（OPD 值并列时取即时值大者）：`{r['tiebreak_imm']}`")
    L.append("")
    L.append("### 首次泄露位置（E*）")
    L.append("")
    for e, fl in r["first_leak_Estar"].items():
        L.append(f"- `{e}`：第 {fl['step']} 步后（即 t = {fl['step'] - 1} 的输出之后），视图 {fl['view']}，"
                 f"分支 obs = `{fl['obs']}`（初始格 `{fl['init']}`），目标 {fl['target']}，世界 {fl['world']}，"
                 f"该世界在分支上的质量 {fl['world_mass_on_branch']}，分支总质量 {fl['branch_mass']}，"
                 f"分支世界 `{ {k: str(v) for k, v in fl['branch_worlds'].items()} }`，因由 {fl['cause']}")
    L.append("")
    L.append(f"- J-OPD 与 J-IMM 首次选择不同：`{r['first_divergence_J_OPD_vs_J_IMM']}`")
    L.append("")
    for n in ("J-OPD", "K-OPD", "P-OPD", "J-IMM", "K-IMM", "P-IMM"):
        L.append(f"### 披露策略：{n}")
        L.append("")
        for s in r["trace"][n]:
            for iset in s["info_sets"]:
                ch = iset["menu"][iset["chosen"]]
                L.append(f"**t = {s['t']}，请求者 {s['requester']}，信息集 `{iset['key']}`（质量 {iset['mass']}，"
                         f"世界 {sorted(iset['worlds'], key=repr)}）** → 选 {ch['kind']}/{ch['unit']}"
                         f"（即时 {ch['imm']}，OPD 值 {ch['opd']}）；另一控制器在此会选菜单第 "
                         f"{iset['other_policy_choice']} 项")
                L.append("")
                L.append("| # | 类 | 单元 | 即时值 | OPD 值 | 信道 P(o\\|y) |")
                L.append("|---|---|---|---|---|---|")
                for j, it in enumerate(iset["menu"]):
                    mark = " **✔**" if j == iset["chosen"] else ""
                    L.append(f"| {j}{mark} | {it['kind']} | {it['unit']} | {it['imm']} | {it['opd']} | "
                             f"{chan_str(it['channel'])} |")
                L.append("")
        L.append(f"最终观察分支（输出序列 → 质量，世界）：")
        L.append("")
        for b in r["final_branches"][n]:
            L.append(f"- `{b['outputs']}` → {b['mass']}，`{ {k: str(v) for k, v in b['worlds'].items()} }`")
        L.append("")
        L.append(f"KM-v2 认知持有（每步、每个视图；只列有新重构目标的分支，以及分支总数）：")
        L.append("")
        for t, row in enumerate(r["holdings"][n]):
            for c, lst in row.items():
                bad = [g for g in lst if g["new"]]
                L.append(f"- t = {t}，视图 {c}：{len(lst)} 个分支，新重构分支 {len(bad)}")
                for g in bad:
                    L.append(f"  - obs `{g['obs']}`，质量 {g['mass']}，支撑 {g['support']}，V1 {g['V1']}，"
                             f"新重构 {g['new']}")
        L.append("")
    return "\n".join(L)


def main():
    t0 = time.time()
    out = {"note": "v26 opd_attr: deterministic re-computation on v25 pilot dev instances; not formal results",
           "inputs_sha256": {p: sha(ROOT / p) for p in (
               "experiments/v23_core_question/fusion_risks/fengine.py",
               "experiments/v24_lock_prereg/semantics/km2.py",
               "experiments/v24_lock_prereg/composition_check/composition_check.py",
               "experiments/v25_edujoint/proto/gen.py", "experiments/v25_edujoint/proto/methods.py",
               "experiments/v25_edujoint/proto/results/pilot_results.json")},
           "focus": [], "context": []}
    for tpl, s in FOCUS:
        r = analyse(tpl, s, detail=True)
        print(f"{r['name']:40s} {r['primary']:14s} {r['t_s']:.1f}s", flush=True)
        out["focus"].append(r)
    for tpl, s in CONTEXT:
        r = analyse_ctx(tpl, s)
        print(f"{r['name']:40s} {r['primary']:14s} {r['t_s']:.1f}s", flush=True)
        out["context"].append(r)
    out["checks"] = {"n": len(CHECKS), "failed": sum(1 for c in CHECKS if not c["ok"])}
    out["seconds"] = round(time.time() - t0, 1)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "opd_attr_results.json").write_text(json.dumps(fs(out), indent=1, ensure_ascii=False))
    md = ["# OPD_DETAILS：四个 OPD 实例与 T3b 的完整明细（由 opd_attr.py 自动生成）", "",
          "运行记号：J = 两约束，K = 只组合约束（KM-v1 x1 闸门），P = 只概率约束；-OPD = OPD_UNI 控制器，"
          "-IMM = IMMEDIATE 控制器。事件 = (视图, 目标, 世界)。信道一栏把输出分布相同的世界合并显示。"
          "“第 s 步后”指树 trees[s]，即 t = s−1 的输出之后。", ""]
    for r in out["focus"]:
        md.append(md_instance(fs(r)))
    (HERE / "OPD_DETAILS.md").write_text("\n".join(md))
    print("checks", out["checks"], "seconds", out["seconds"])


def analyse_ctx(tpl, s):
    """context runs (same templates, the other two pilot dev seeds): labels only."""
    r = analyse(tpl, s, detail=False)
    keep = ("name", "template", "seed", "rng_stream", "n_worlds", "draw", "reproduction", "E_star", "E_star_events",
            "AT", "labels", "primary", "premise", "mass_split_Estar", "AT3_OPD_events_all", "trees_equal", "t_s",
            "J_OPD_minus_J_IMM", "J_IMM_minus_J_OPD_mass", "AT3_levels_OPD", "J_OPD_ties",
            "first_divergence_J_OPD_vs_J_IMM", "tiebreak_imm")
    r2 = {k: r[k] for k in keep}
    r2["runs"] = {n: {k: x[k] for k in ("U", "km2_mass", "n_events", "SafeK2", "SafeP")} for n, x in r["runs"].items()}
    return r2


if __name__ == "__main__":
    main()
