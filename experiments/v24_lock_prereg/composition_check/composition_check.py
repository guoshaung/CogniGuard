"""Composition check: does Safe_K(G_K) & Safe_P(G_P) imply Safe_K(G_K o G_P) & Safe_P(G_K o G_P)?  (COMPOSITION_CHECK.md)

NOT a new experiment: deterministic re-computation of TESTS.md T6 (dev seeds 911000-913999, same instance makers,
same controller IMMEDIATE, same km2.attribute) with finer per-run / per-event fields.  Exact Fraction, tolerance 0.
Read-only imports: semantics/km2.py, semantics/tests_km2.py (t3_inst_n1, t3_inst_n2, p2b_inst), v23 fengine.py.
`r3like` is copied verbatim from tests_km2.t6 (it is a nested function there and cannot be imported).

Run from the worktree root:
    PYTHONPATH=. <venv>/bin/python experiments/v24_lock_prereg/composition_check/composition_check.py
Writes results/composition_results.json and results/instances.jsonl.

Mechanisms on one instance (same worlds, prior, request sequence, controller, KM-v1 metering m):
    G_K = mode 'comb'  (KM-v1 gate only)   G_P = mode 'prob' (posterior constraint only)   J = G_K o G_P = mode 'joint'
Properties of a run (whole history tree, every step, every protected view, every positive branch):
    SafeK1 : fengine.audit_comb(final tree, m) == 0            (KM-v1, labelled holdings, views_comb)
    SafeK2 : km2.km2_branches(final tree) == []                (KM-v2 epistemic, views_comb; pre-existing excluded)
    SafeP  : fengine.audit_prob(trees, seq) == []              (per step, thr = max(tau, V1(pre)), views_prob)
             + independent check: every final branch of every views_prob view has V1 <= max(tau, V1(initial cell))
Premises:  PREM_v1 = SafeK1(G_K) & SafeP(G_P)      PREM_v2 = SafeK2(G_K) & SafeP(G_P)
Failure :  J violates SafeK2 or SafeP   (also reported: J violates SafeK1)
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
import time
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEM = HERE.parent / "semantics"
sys.path.insert(0, str(SEM))
from km2 import (Inst, Model, V1, attribute, km2_branches, world_leaks, content_ok, init_key,  # noqa: E402
                 contract_audit, CATS)
from tests_km2 import t3_inst_n1, t3_inst_n2, p2b_inst, norm  # noqa: E402

SEEDS = range(911000, 914000)
FAM_NAME = {0: "n1(t3_inst_n1)", 1: "n2(t3_inst_n2)", 2: "r3like"}


def r3like(rng):  # verbatim copy of tests_km2.t6.r3like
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


FAMS = {0: t3_inst_n1, 1: t3_inst_n2, 2: r3like}


def t3b_inst(met):  # instance of tests_km2.t3b (copied; there it is built inline)
    base = list(range(5))
    pr = [F(1, 7), F(3, 14), F(1, 7), F(3, 14), F(2, 7)]
    Sx, Ux, Cx = [0, 0, 1, 0, 1], [2, 1, 3, 0, 2], [1, 0, 1, 0, 1]
    Y = [(i, e) for i in base for e in (0, 1)]
    prior = {y: pr[y[0]] / 2 for y in Y}
    sec = {y: Sx[y[0]] for y in Y}
    val = {"u": {y: Ux[y[0]] for y in Y}, "e": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    cls = {"u": {y: Cx[y[0]] for y in Y}, "e": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    return Inst(Y, prior, sec, 1, 1, F(3, 4), [{"b", "u"}, {"b", "e"}], val, cls, [(0, ["e", "u"])],
                held0={0: frozenset({"b"})}, metering=met)


# ------------------------------------------------------------------------------------------------ helpers
def final_prob_check(I, tree):
    """independent Safe_P check on the final tree: every views_prob branch V1 <= max(tau, V1(initial cell))."""
    bad = 0
    for c in I.views_prob:
        cells = defaultdict(dict)
        for y in I.Y:
            cells[tuple(I.K0[m][y] for m in c)][y] = I.prior[y]
        thr0 = {k: max(I.tau, V1(b, I.sec)) for k, b in cells.items()}
        for k, g in I.group(tree, c).items():
            if V1(I.agg(g), I.sec) > thr0[k[0]]:
                bad += 1
    return bad


def content_full_support(I, trees, seq):
    """FS: at every reachable requester information set G and every used output o, every node of G whose world is
    content-consistent with o emits o with positive probability.  Returns number of (step, G, o) where FS fails,
    split by the failing output kind."""
    fails = Counter()
    for t, ti in enumerate(seq):
        r = I.types[ti][0]
        par, ch = trees[t], trees[t + 1]
        kids = defaultdict(dict)
        for (y, h), w in ch.items():
            kids[(y, h[:-1])][h[-1][1]] = w
        for _, G in I.group(par, (r,)).items():
            used = set()
            for nd in G:
                used |= {o for o, w in kids.get(nd, {}).items() if w}
            for o in used:
                for nd, w in G.items():
                    if w and content_ok(I, nd[0], o) and not kids.get(nd, {}).get(o):
                        fails[o[0]] += 1
                        break
    return dict(fails)


def run_mode(I, M, seq, mode):
    trees, decs = I.build(seq, "IMMEDIATE", mode)
    br = km2_branches(M, trees[-1])
    L, _ = world_leaks(M, trees[-1])
    pv = I.audit_prob(trees, seq)
    return {"trees": trees, "decs": decs, "branches": br, "L": L,
            "SafeK1": I.audit_comb(trees[-1], I.metering) == 0,
            "SafeK2": len(br) == 0,
            "SafeP": len(pv) == 0,
            "SafeP_final_bad": final_prob_check(I, trees[-1]),
            "maxV1_viol": max((x["V1"] for x in pv), default=None),
            "km2_mass": sum((b["mass"] for b in br), F(0)),
            "causes": dict(Counter(b["cause"] for b in br)),
            "FS_fail": content_full_support(I, trees, seq),
            "contract": contract_audit(I, trees, decs, seq, mode, I.metering),
            "decs": [{repr(k): v for k, v in d.items()} for d in decs]}


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


# ------------------------------------------------------------------------------------------------ one instance
def analyse(I, seq, seed=None, fam=None):
    M = Model(I)
    att = attribute(M, seq)                               # the T6 attribution, unchanged
    R = {m: run_mode(I, M, seq, m) for m in ("joint", "comb", "prob")}
    J, C, P = R["joint"], R["comb"], R["prob"]
    # consistency: our re-built runs give exactly the leak maps used by attribute()
    ev = att["events"]
    assert set(ev) == set(J["L"]), "joint leak map mismatch"
    for e, d in ev.items():
        assert d["mass_C"] == C["L"].get(e, F(0)) and d["mass_P"] == P["L"].get(e, F(0))
    broken = att["instance"]["AT-iv_broken_runs"]
    # event / view / target / instance level comb-side premise for each joint event
    C_views = {(c, T) for (c, T, y) in C["L"]}
    C_targets = {T for (c, T, y) in C["L"]}
    P_viol_views = set()
    for x in I.audit_prob(P["trees"], seq):
        P_viol_views.add(x["view"])
    events = []
    for e, d in ev.items():
        c, T, y = e
        events.append({
            "event": e, "cat": d["cat"], "masked": d["masked"], "mass_J": d["mass_J"],
            "K_world": e not in C["L"],                    # G_K does not leak this (view, target, world)
            "K_view": (c, T) not in C_views,               # G_K does not leak this target to this view in any world
            "K_target": T not in C_targets,                # G_K does not leak this target to any view
            "K_instance": C["SafeK2"],                     # G_K KM-v2-safe on the whole instance
            "P_view": c not in P_viol_views,               # G_P prob-safe on this view (all branches)
            "P_instance": P["SafeP"]})
    prem1 = C["SafeK1"] and P["SafeP"]
    prem2 = C["SafeK2"] and P["SafeP"]
    jK2, jP, jK1 = (not J["SafeK2"]), (not J["SafeP"]) or J["SafeP_final_bad"] > 0, not J["SafeK1"]
    cats = {c for d in ev.values() for c in [d["cat"]]}
    masked = any(d["masked"] for d in ev.values())
    lab = {"e": bool(broken),
           "a": (not broken) and (jK2 or jP) and not prem2,
           "b": (not broken) and (jK2 or jP) and prem2,
           "c": (not broken) and "AT-iii" in cats,
           "d": (not broken) and masked}
    # primary label, priority e > c > b > d > a ; 'clean' if J satisfies SafeK2 and SafeP
    if lab["e"]:
        prim = "e"
    elif not (jK2 or jP):
        prim = "clean_J"
    else:
        prim = next(k for k in ("c", "b", "d", "a") if lab[k])
    rec = {"seed": seed, "family": fam, "metering": I.metering, "N": I.N, "k": I.k, "tau": I.tau,
           "n_worlds": len(I.Y), "seq": seq, "broken": broken,
           "runs": {m: {k: R[m][k] for k in ("SafeK1", "SafeK2", "SafeP", "SafeP_final_bad", "km2_mass", "causes",
                                            "FS_fail", "decs")} for m in R},
           "U": att["U"], "cats_present": sorted(cats), "masked": masked,
           "PREM_v1": prem1, "PREM_v2": prem2, "J_viol_K2": jK2, "J_viol_P": jP, "J_viol_K1": jK1,
           "labels": lab, "primary": prim, "events": events,
           "J_branches": [{"view": b["view"], "target": M.wits[b["wit"]][0], "mass": b["mass"], "cause": b["cause"],
                           "worlds": b["worlds"]} for b in J["branches"]],
           "C_branches": [{"view": b["view"], "target": M.wits[b["wit"]][0], "mass": b["mass"], "cause": b["cause"]}
                          for b in C["branches"]]}
    return rec, att, R


# ------------------------------------------------------------------------------------------------ main
def main():
    t0 = time.time()
    recs = []
    for sd in SEEDS:
        got = FAMS[sd % 3](random.Random(sd))
        if got is None:
            continue
        I, seq = got
        rec, _, _ = analyse(I, seq, sd, FAM_NAME[sd % 3])
        recs.append(rec)
    out = {}
    n = len(recs)
    leak = [r for r in recs if r["J_viol_K2"]]
    catinst = {c: {r["seed"] for r in recs if c in r["cats_present"]} for c in CATS}
    masked = {r["seed"] for r in recs if r["masked"]}
    out["T6_reproduction"] = {"instances": n, "with_joint_leak": len(leak),
                              "cat_instances": {c: len(s) for c, s in catinst.items()},
                              "masked_instances": len(masked),
                              "broken": sum(bool(r["broken"]) for r in recs)}
    # global: premises and failures
    def cnt(pred, rs=recs):
        return sum(1 for r in rs if pred(r))
    out["global"] = {
        "valid_instances": n,
        "SafeK1(G_K)": cnt(lambda r: r["runs"]["comb"]["SafeK1"]),
        "SafeK2(G_K)": cnt(lambda r: r["runs"]["comb"]["SafeK2"]),
        "SafeP(G_P)": cnt(lambda r: r["runs"]["prob"]["SafeP"]),
        "SafeP(G_K) [not promised]": cnt(lambda r: r["runs"]["comb"]["SafeP"]),
        "SafeK1(G_P) [not promised]": cnt(lambda r: r["runs"]["prob"]["SafeK1"]),
        "SafeK2(G_P) [not promised]": cnt(lambda r: r["runs"]["prob"]["SafeK2"]),
        "SafeK1(J)": cnt(lambda r: not r["J_viol_K1"]),
        "SafeK2(J)": cnt(lambda r: not r["J_viol_K2"]),
        "SafeP(J) step audit": cnt(lambda r: r["runs"]["joint"]["SafeP"]),
        "SafeP(J) final-branch check": cnt(lambda r: r["runs"]["joint"]["SafeP_final_bad"] == 0),
        "PREM_v1": cnt(lambda r: r["PREM_v1"]),
        "PREM_v1 & J viol K2": cnt(lambda r: r["PREM_v1"] and r["J_viol_K2"]),
        "PREM_v1 & J viol P": cnt(lambda r: r["PREM_v1"] and r["J_viol_P"]),
        "PREM_v1 & J viol K1 (own-contract preservation)": cnt(lambda r: r["PREM_v1"] and r["J_viol_K1"]),
        "PREM_v2": cnt(lambda r: r["PREM_v2"]),
        "PREM_v2 & J viol K2": cnt(lambda r: r["PREM_v2"] and r["J_viol_K2"]),
        "PREM_v2 & J viol P": cnt(lambda r: r["PREM_v2"] and r["J_viol_P"]),
        "PREM_v2 & J viol (K2 or P)": cnt(lambda r: r["PREM_v2"] and (r["J_viol_K2"] or r["J_viol_P"])),
        "not PREM_v2 & J safe": cnt(lambda r: (not r["PREM_v2"]) and not r["J_viol_K2"] and not r["J_viol_P"]),
        "contract_broken_runs": cnt(lambda r: bool(r["broken"])),
    }
    # per family / metering
    fam = defaultdict(Counter)
    for r in recs:
        f = fam[f'{r["family"]}|{r["metering"]}']
        f["valid"] += 1
        f["J_leak"] += r["J_viol_K2"]
        f["PREM_v2"] += r["PREM_v2"]
        f["b"] += r["labels"]["b"]
        f["a"] += r["labels"]["a"]
        f["AT-ii"] += "AT-ii" in r["cats_present"]
    out["by_family_metering"] = {k: dict(v) for k, v in sorted(fam.items())}
    # AT-ii instances and masked instances: strict condition + four levels
    b_set = {r["seed"] for r in recs if r["labels"]["b"]}
    def levels(rs, cat_filter):
        lv = {}
        for L in ("K_world", "K_view", "K_target", "K_instance"):
            lv[L + "_exists_instances"] = sum(1 for r in rs if any(e[L] for e in r["events"] if cat_filter(e)))
            lv[L + "_all_instances"] = sum(1 for r in rs if all(e[L] for e in r["events"] if cat_filter(e)))
            lv[L + "_events"] = sum(1 for r in rs for e in r["events"] if cat_filter(e) and e[L])
        lv["events_total"] = sum(1 for r in rs for e in r["events"] if cat_filter(e))
        lv["P_view_events"] = sum(1 for r in rs for e in r["events"] if cat_filter(e) and e["P_view"])
        lv["P_instance_instances"] = sum(1 for r in rs if r["runs"]["prob"]["SafeP"])
        return lv
    atii = [r for r in recs if "AT-ii" in r["cats_present"]]
    msk = [r for r in recs if r["masked"]]
    out["AT-ii_instances"] = {
        "denominator": len(atii),
        "strict_mechanism_level (PREM_v2 & J viol K2)": sum(r["PREM_v2"] and r["J_viol_K2"] for r in atii),
        "levels_on_AT-ii_events": levels(atii, lambda e: e["cat"] == "AT-ii"),
        "overlap_with_AT-i&ii": sum("AT-i&ii" in r["cats_present"] for r in atii),
        "overlap_with_AT-i": sum("AT-i" in r["cats_present"] for r in atii),
        "AT-ii_only (all J events AT-ii)": sum(r["cats_present"] == ["AT-ii"] for r in atii),
        "overlap_with_masked": sum(r["masked"] for r in atii),
        "strict & masked": sum(r["masked"] and r["PREM_v2"] for r in atii),
        "strict & AT-i&ii": sum(r["PREM_v2"] and "AT-i&ii" in r["cats_present"] for r in atii),
    }
    out["masked_instances"] = {
        "denominator": len(msk),
        "strict_mechanism_level (PREM_v2 & J viol K2)": sum(r["PREM_v2"] and r["J_viol_K2"] for r in msk),
        "levels_on_masked_events": levels(msk, lambda e: e["masked"]),
        "masked_events_by_cat": dict(Counter(e["cat"] for r in msk for e in r["events"] if e["masked"])),
        "overlap_with_AT-ii": sum("AT-ii" in r["cats_present"] for r in msk),
        "overlap_with_AT-i&ii": sum("AT-i&ii" in r["cats_present"] for r in msk),
    }
    atii_both = [r for r in recs if "AT-i&ii" in r["cats_present"]]
    out["AT-i&ii_instances"] = {"denominator": len(atii_both),
                                "PREM_v2": sum(r["PREM_v2"] for r in atii_both),
                                "masked": sum(r["masked"] for r in atii_both),
                                "also_AT-ii": sum("AT-ii" in r["cats_present"] for r in atii_both)}
    out["joint_leak_instances_levels"] = levels(leak, lambda e: True)
    # five classes
    lab_counts = {k: sum(r["labels"][k] for r in recs) for k in "abcde"}
    overlap = Counter("".join(k for k in "bcd" if r["labels"][k]) or "-" for r in leak)
    overlap_abd = Counter("".join(k for k in "abd" if r["labels"][k]) or "-" for r in leak)
    out["five_classes"] = {"label_counts (non-exclusive)": lab_counts,
                           "primary (priority e>c>b>d>a)": dict(Counter(r["primary"] for r in recs)),
                           "primary_alt (priority e>c>b>a>d)": dict(Counter(
                               ("e" if r["labels"]["e"] else "clean_J" if not (r["J_viol_K2"] or r["J_viol_P"]) else
                                next(k for k in "cbad" if r["labels"][k])) for r in recs)),
                           "overlap_bcd_on_joint_leak_instances": dict(overlap),
                           "overlap_abd_on_joint_leak_instances": dict(overlap_abd)}
    # mechanisms behind (b): cause of joint branches, FS of joint, FS of G_K
    bs = [r for r in recs if r["labels"]["b"]]
    out["b_mechanism"] = {
        "n": len(bs),
        "J_branch_causes": dict(sum((Counter(r["runs"]["joint"]["causes"]) for r in bs), Counter())),
        "instances_with_content_caused_J_leak": sum("content" in r["runs"]["joint"]["causes"] for r in bs),
        "instances_with_decision_caused_J_leak": sum("decision" in r["runs"]["joint"]["causes"] for r in bs),
        "J_FS_holds": sum(not r["runs"]["joint"]["FS_fail"] for r in bs),
        "G_K_FS_holds": sum(not r["runs"]["comb"]["FS_fail"] for r in bs),
        "J_decisions_kinds": dict(Counter(k for r in bs for d in r["runs"]["joint"]["decs"] for v in d.values()
                                          for (k, _) in v)),
        "by_family_metering": dict(Counter(f'{r["family"]}|{r["metering"]}' for r in bs)),
    }
    a_s = [r for r in recs if r["labels"]["a"]]
    out["a_mechanism"] = {
        "n": len(a_s),
        "G_K_branch_causes": dict(sum((Counter(r["runs"]["comb"]["causes"]) for r in a_s), Counter())),
        "G_K_FS_holds": sum(not r["runs"]["comb"]["FS_fail"] for r in a_s),
        "G_K_leak_but_J_safe (not in a)": cnt(lambda r: not r["runs"]["comb"]["SafeK2"] and not r["J_viol_K2"]),
    }
    # proposition check (FS => every KM-v2 leak is content-caused), all runs of all instances
    fsr = {"runs_with_FS": 0, "FS_runs_with_decision_leak": 0, "runs_without_FS": 0,
           "nonFS_runs_with_decision_leak": 0, "decision_leak_runs_total": 0}
    for r in recs:
        for m, x in r["runs"].items():
            dec = "decision" in x["causes"]
            fsr["decision_leak_runs_total"] += dec
            if x["FS_fail"]:
                fsr["runs_without_FS"] += 1
                fsr["nonFS_runs_with_decision_leak"] += dec
            else:
                fsr["runs_with_FS"] += 1
                fsr["FS_runs_with_decision_leak"] += dec
    out["prop_FS_check"] = fsr
    # premise holds but J leaks only through content (path divergence) -- list
    out["b_content_examples"] = [r["seed"] for r in bs if "content" in r["runs"]["joint"]["causes"]][:20]
    # minimal (b) example
    bs_sorted = sorted(bs, key=lambda r: (r["n_worlds"], len(r["seq"]), r["N"], r["seed"]))
    out["b_minimal_examples"] = [{k: r[k] for k in ("seed", "family", "metering", "N", "k", "tau", "n_worlds", "seq",
                                                     "U", "J_branches", "runs")} for r in bs_sorted[:3]]
    # hand-built P2b (TESTS.md T1), frozen and x1
    p2b = {}
    for met in ("frozen", "x1"):
        rec, _, R = analyse(p2b_inst(met), [0])
        p2b[met] = {k: rec[k] for k in ("PREM_v1", "PREM_v2", "J_viol_K2", "J_viol_P", "J_viol_K1", "labels",
                                        "primary", "U", "J_branches")}
        p2b[met]["runs"] = rec["runs"]
    out["P2b"] = p2b
    # hand-built T3b (TESTS.md T3b, construction copied from tests_km2.t3b): AT-iii example
    t3b = {}
    for met in ("x1", "frozen"):
        rec, _, _ = analyse(t3b_inst(met), [0])
        t3b[met] = {k: rec[k] for k in ("PREM_v1", "PREM_v2", "J_viol_K2", "J_viol_P", "J_viol_K1", "labels",
                                        "primary", "U", "cats_present", "J_branches")}
        t3b[met]["runs"] = {m: {k: v for k, v in x.items() if k != "decs"} for m, x in rec["runs"].items()}
    out["T3b"] = t3b
    out["seconds"] = round(time.time() - t0, 1)
    shas = {}
    for p in (SEM / "km2.py", SEM / "tests_km2.py", SEM.parents[1] / "v23_core_question/fusion_risks/fengine.py",
              SEM.parents[1] / "v23_core_question/fusion_risks/exact_lp.py", Path(__file__)):
        shas[str(p.relative_to(SEM.parents[2]))] = hashlib.sha256(p.read_bytes()).hexdigest()
    out["sha256_inputs"] = shas
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "composition_results.json").write_text(json.dumps(fs(out), indent=1, ensure_ascii=False))
    with open(HERE / "results" / "instances.jsonl", "w") as fh:
        for r in recs:
            r2 = dict(r)
            r2["runs"] = {m: {k: v for k, v in x.items() if k != "decs"} for m, x in r["runs"].items()}
            fh.write(json.dumps(fs(r2), ensure_ascii=False) + "\n")
    print(json.dumps(fs({k: out[k] for k in out if k not in ("b_minimal_examples", "P2b", "T3b")}), indent=1,
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
