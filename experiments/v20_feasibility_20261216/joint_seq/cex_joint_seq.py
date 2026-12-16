"""Joint screening (JS) vs sequential control (SEQ): exact enumeration (fractions.Fraction, tolerance 0).

E0  equivalence: the paper's two-target example (sec 3.4.2) and 3,000 random fixed-menu instances;
    garbling lemma (I-measurable veto / merge / randomized selection keeps Prob) and its failure when the
    post-processing reads hidden state.
E1  5th scenario, smallest form (2 principals; partner B already knows S): actual-holdings composition gate.
E1b 5th scenario inside the D1/B4 regime (3 principals, k = 2, common prior, every initial view <= tau):
    actual-holdings gate on A's request reveals (not hB and not hC) -> {A} and {A,B}, {A,C} exceed tau.
    Also: a hidden-state-dependent JOINT design that is safe and beats I-measurable JS in utility.
E2  posterior tracking on the pre-gate channel (ReleaseGate.release_with_policy pattern: veto R -> X,
    BeliefLedger not updated on fail-closed, native X posterior from the item's own X column) -> next-step violation.
E3  candidate synthesis order: P->C (prob-only LP, then comb filter / veto) loses utility vs C->P = JS
    (comb restricts LP columns, then prob-constrained synthesis); safety equal.
E4  degrade rewrite that injects new content, checked before the rewrite -> violation (paper example numbers).
E5  OPD-style randomized redistribution: I-measurable randomization is safe; hidden-state-dependent stitching
    (THEORY_FIX toy, MD_IMM) is not (0.34 -> 1/2).
Output: results/cex_joint_seq.json (+ stdout summary). No model calls, no network.
"""
from __future__ import annotations

import itertools
import json
import random
import sys
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import Model  # noqa: E402
from exact_lp import lp_max  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
RES = {}


def s(x):
    return str(x)


def V1(b):
    z = sum(b.values())
    return max(b.values()) / z


def post(prior, ch, o):
    """prior: {s: p}; ch: {s: {o: p}} -> posterior over s given o (None if o impossible)."""
    g = {k: prior[k] * ch[k].get(o, F(0)) for k in prior}
    z = sum(g.values())
    return None if z == 0 else {k: v / z for k, v in g.items()}


def ch_ok(prior, ch, thr):
    outs = {o for d in ch.values() for o in d}
    return all(post(prior, ch, o) is None or V1(post(prior, ch, o)) <= thr for o in outs)


# =========================================================================================== E0
def e0():
    out = {}
    # (i) paper example: S = Z failed, prior 1/2, tau 3/4, comment likelihood 3/4 | 1/4; A already holds q1 and r1.
    tau, beta = F(3, 4), F(1, 2)
    prior = {1: F(1, 2), 0: F(1, 2)}
    lik = {1: F(3, 4), 0: F(1, 4)}
    pre = {k: prior[k] * lik[k] for k in prior}                     # joint view {A,B} after r1 (unnormalised)
    z = sum(pre.values())
    pre = {k: v / z for k, v in pre.items()}
    thr = max(tau, V1(pre))
    held = {"q1"}
    W = [{"q1", "q2"}]
    comment = {k: {"r+": lik[k], "r-": 1 - lik[k]} for k in prior}
    silent = {k: {"none": F(1)} for k in prior}
    cands = {"full(q2+r2)": ({"q2"}, comment, F(1) + F(1, 2)), "q2_only": ({"q2"}, silent, F(1)),
             "r2_only": (set(), comment, F(1, 2)), "degraded": (set(), silent, beta), "X": (set(), silent, F(0))}
    Pok = {n: ch_ok(pre, c[1], thr) for n, c in cands.items()}
    Cok = {n: not any(w <= held | c[0] for w in W) for n, c in cands.items()}
    js = {n for n in cands if Pok[n] and Cok[n]}
    cp = {n for n in {n for n in cands if Cok[n]} if Pok[n]}
    pc = {n for n in {n for n in cands if Pok[n]} if Cok[n]}
    pick = lambda S: max(sorted(S), key=lambda n: cands[n][2])  # noqa: E731
    out["paper_example"] = {"pre_posterior_fail": s(pre[1]), "thr": s(thr),
                            "posterior_fail_after_r2_present": s(post(pre, comment, "r+")[1]),
                            "P_ok": Pok, "C_ok": Cok, "JS": sorted(js), "C_then_P": sorted(cp), "P_then_C": sorted(pc),
                            "choice_JS": pick(js), "choice_CP": pick(cp), "choice_PC": pick(pc),
                            "identical": js == cp == pc}
    # (ii) random fixed-menu instances: JS = C∘P = P∘C (sets and IMMEDIATE choice); garbling lemma.
    rng = random.Random(20261216)
    n_inst, eq_sets, eq_choice = 3000, 0, 0
    garb_tests = garb_viol = mix_tests = mix_viol = hid_tests = hid_viol = 0
    for _ in range(n_inst):
        ns = rng.choice([2, 3])
        pw = [rng.randint(1, 4) for _ in range(ns)]
        pr = {k: F(pw[k], sum(pw)) for k in range(ns)}
        tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
        thr = max(tau, V1(pr))
        units = ["u1", "u2", "u3"]
        held = set(rng.sample(units, rng.randint(0, 2)))
        W = [set(rng.sample(units, 2))]
        cands = []
        for j in range(rng.randint(3, 6)):
            no = rng.randint(1, 3)
            ch = {}
            for k in range(ns):
                ws = [rng.randint(0, 3) for _ in range(no)]
                if sum(ws) == 0:
                    ws[0] = 1
                ch[k] = {f"o{i}": F(ws[i], sum(ws)) for i in range(no) if ws[i]}
            rel = set(rng.sample(units, rng.randint(0, 1)))
            cands.append((f"a{j}", rel, ch, F(rng.randint(0, 4), 4)))
        P = {c[0]: ch_ok(pr, c[2], thr) for c in cands}
        C = {c[0]: not any(w <= held | c[1] for w in W) for c in cands}
        names = [c[0] for c in cands]
        js = [n for n in names if P[n] and C[n]]
        cp = [n for n in [n for n in names if C[n]] if P[n]]
        pc = [n for n in [n for n in names if P[n]] if C[n]]
        eq_sets += js == cp == pc
        util = {c[0]: c[3] for c in cands}
        ch_ = lambda S: min(S, key=lambda n: (-util[n], n)) if S else "X"  # noqa: E731
        eq_choice += ch_(js) == ch_(cp) == ch_(pc)
        for c in cands:
            if not P[c[0]]:
                continue
            outs = sorted({o for d in c[2].values() for o in d})
            # I-measurable merge (veto / coarsening): a random partition of the outputs
            lab = {o: rng.randint(0, 1) for o in outs}
            g = {k: {} for k in pr}
            for k in pr:
                for o, p in c[2][k].items():
                    g[k][lab[o]] = g[k].get(lab[o], F(0)) + p
            garb_tests += 1
            garb_viol += not ch_ok(pr, g, thr)
            # hidden-state-dependent merge: the relabelling depends on the secret itself
            labs = {k: {o: rng.randint(0, 1) for o in outs} for k in pr}
            h = {k: {} for k in pr}
            for k in pr:
                for o, p in c[2][k].items():
                    h[k][labs[k][o]] = h[k].get(labs[k][o], F(0)) + p
            hid_tests += 1
            hid_viol += not ch_ok(pr, h, thr)
        okc = [c for c in cands if P[c[0]]]
        if len(okc) >= 2:
            a, b = rng.sample(okc, 2)
            lam = F(rng.randint(1, 3), 4)
            m = {k: {} for k in pr}
            for k in pr:
                for o, p in a[2][k].items():
                    m[k][("a", o)] = m[k].get(("a", o), F(0)) + lam * p
                for o, p in b[2][k].items():
                    m[k][("b", o)] = m[k].get(("b", o), F(0)) + (1 - lam) * p
            # invisible choice: the observer sees only the raw output label
            inv = {k: {} for k in pr}
            for k in pr:
                for (_, o), p in m[k].items():
                    inv[k][o] = inv[k].get(o, F(0)) + p
            mix_tests += 1
            mix_viol += not ch_ok(pr, inv, thr)
    out["random_fixed_menu"] = {"instances": n_inst, "JS==CP==PC_sets": eq_sets, "same_IMMEDIATE_choice": eq_choice,
                                "I_measurable_merge_tests": garb_tests, "I_measurable_merge_violations": garb_viol,
                                "I_measurable_random_mixture_tests": mix_tests,
                                "I_measurable_random_mixture_violations": mix_viol,
                                "secret_dependent_merge_tests": hid_tests,
                                "secret_dependent_merge_violations": hid_viol}
    RES["E0"] = out


# =========================================================================================== E1 / E1b
def sig_mech(u, a1, a0, worlds_secret):
    return {y: {("R", u, 0): (a1 if worlds_secret[y] == 1 else a0),
                ("X",): 1 - (a1 if worlds_secret[y] == 1 else a0)} for y in worlds_secret}


def run_fixed(M, steps):
    """steps: list of (r, mech) with mech y -> dist (fixed, public, I-measurable by construction)."""
    tree = M.root()
    trees = [tree]
    for r, mech in steps:
        tree = M.extend(tree, r, mech)
        trees.append(tree)
    return trees


def final_step(M, tree, r, u, mode, rule=None):
    """mode: JS (comb worst case over G), SEQ (actual holdings sub-groups; prob on G), RULE (custom: rule(G, S)
    returns an item name per sub-group; used for the hidden-state-dependent joint design)."""
    new, log = {}, []
    for kk, G in M.group(tree, (r,)).items():
        if mode == "JS":
            it = M.immediate(M.menu(G, r, u))
            new.update(M.extend(G, r, it[3]))
            log.append({"infoset": repr(kk), "item": it[0]})
            continue
        sub = {}
        for nd, w in G.items():
            sub.setdefault(tuple(frozenset(M.holdings(nd, c)) for c in M.vin(r)), {})[nd] = w
        for hk, S in sub.items():
            if mode == "SEQ":
                it = M.immediate(M.menu(G, r, u, comb_nodes=S))
            else:
                name = rule(kk, S)
                it = next(i for i in M.menu(G, r, u, comb_nodes=S) if i[0] == name)
            new.update(M.extend(S, r, it[3]))
            log.append({"infoset": repr(kk), "holdings": repr(hk), "item": it[0]})
    return new, log


def e1():
    """Two principals A=0, B=1, k=2; B's initial knowledge reveals S (outside the D1/B4 'initial <= tau' regime)."""
    rows = []
    for p in [F(i, 20) for i in range(1, 20)]:
        for tau in (F(1, 2), F(2, 3), F(3, 4)):
            worlds = [0, 1]
            sec = {0: 0, 1: 1}
            M = Model(worlds, {0: 1 - p, 1: p}, sec, 2, 2, tau,
                      K0cell={0: {0: 0, 1: 0}, 1: {0: 0, 1: 1}}, W=[{"uB", "u2"}],
                      values={"u2": {0: 0, 1: 0}}, coarse={"u2": {0: 0}})
            if V1({0: 1 - p, 1: p}) > tau:          # view {A} must start within tau (the protected view)
                continue
            # step 1: B (who knows S) receives uB iff S = 1 (B-measurable; safe for {B} and {A,B}, thr = 1)
            t = run_fixed(M, [(1, {0: {("X",): F(1)}, 1: {("R", "uB", 0): F(1)}})])
            js, _ = final_step(M, t[-1], 0, "u2", "JS")
            sq, _ = final_step(M, t[-1], 0, "u2", "SEQ")
            aj = M.audit(t + [js], [1, 0])
            asq = M.audit(t + [sq], [1, 0])
            rows.append({"p": s(p), "tau": s(tau), "JS_prob_viol": len(aj["prob_viol"]),
                         "JS_comb_viol": len(aj["comb_viol"]), "SEQ_prob_viol": len(asq["prob_viol"]),
                         "SEQ_comb_viol": len(asq["comb_viol"]),
                         "SEQ_worst": max((v["V1"] for v in asq["prob_viol"]), key=F, default=None)})
    RES["E1"] = {"rows": rows,
                 "summary": {"cases": len(rows), "SEQ_violates": sum(r["SEQ_prob_viol"] > 0 for r in rows),
                             "JS_violates": sum(r["JS_prob_viol"] + r["JS_comb_viol"] > 0 for r in rows)}}


def e1b_instance(p, tau, a1=F(3, 5), a0=F(2, 5)):
    worlds = [0, 1]
    sec = {0: 0, 1: 1}
    M = Model(worlds, {0: 1 - p, 1: p}, sec, 3, 2, tau, W=[{"uB", "u2"}, {"uC", "u2"}],
              values={"u2": {0: 0, 1: 0}}, coarse={"u2": {0: 0}})
    steps = [(0, sig_mech("uA", a1, a0, sec)), (1, sig_mech("uB", a1, a0, sec)), (2, sig_mech("uC", a1, a0, sec))]
    return M, steps


def e1b():
    detail = {}
    p, tau = F(1, 2), F(3, 4)
    M, steps = e1b_instance(p, tau)
    t = run_fixed(M, steps)
    hist_audit = M.audit(t, [0, 1, 2])
    js, jl = final_step(M, t[-1], 0, "u2", "JS")
    sq, sl = final_step(M, t[-1], 0, "u2", "SEQ")

    def rule(kk, S):          # hidden-state-dependent joint design: release only if A saw R(uA) and nobody holds
        a_saw_r = any(o[0] == "R" for _, o in kk[1])
        nobody = all(not ({"uB", "uC"} & M.holdings(nd, (1, 2))) for nd in S)
        return "R" if (a_saw_r and nobody) else "D"
    hd, hl = final_step(M, t[-1], 0, "u2", "RULE", rule)
    aj, asq, ahd = (M.audit(t + [x], [0, 1, 2, 0]) for x in (js, sq, hd))
    # utility of the last step only (exact, prior-weighted)
    lastU = lambda tr: sum(w * (F(1) if nd[1][-1][1][0] == "R" else F(1, 2) if nd[1][-1][1][0] == "D" else 0)  # noqa
                           for nd, w in tr.items())
    detail["p=1/2,tau=3/4"] = {
        "signal": "each of A, B, C receives its unit (R, uninformative content) w.p. 3/5 if S=1, 2/5 if S=0, else X",
        "history_steps_1to3_violations": len(hist_audit["prob_viol"]), "history_branches": hist_audit["branches"],
        "JS": {"prob_viol": aj["prob_viol"], "comb_viol": len(aj["comb_viol"]), "last_step_utility": s(lastU(js)),
               "decisions": jl},
        "SEQ_actual_holdings_gate": {"prob_viol": asq["prob_viol"], "comb_viol": len(asq["comb_viol"]),
                                     "last_step_utility": s(lastU(sq)), "decisions": sl},
        "hidden_state_joint_design": {"prob_viol": ahd["prob_viol"], "comb_viol": len(ahd["comb_viol"]),
                                      "last_step_utility": s(lastU(hd))}}
    # prior / tau dependence: for every (tau, p) search the signal strengths (a1, a0) on a 1/10 grid for a legal
    # history (steps 1-3 pass the exact audit) on which SEQ violates at step 4; JS is audited on the same histories.
    scan = []
    grid = [F(k, 10) for k in range(1, 10)]
    for tau_ in (F(2, 3), F(3, 4), F(4, 5)):
        for p_ in [F(i, 40) for i in range(1, 40)]:
            if V1({0: 1 - p_, 1: p_}) > tau_:
                continue
            row = {"tau": s(tau_), "p": s(p_), "legal_histories": 0, "seq_violating": 0, "js_violating_last_step": 0,
                   "example": None}
            for a1 in grid:
                for a0 in grid:
                    if a1 == a0:
                        continue
                    M2, st2 = e1b_instance(p_, tau_, a1, a0)
                    t2 = run_fixed(M2, st2)
                    if M2.audit(t2, [0, 1, 2])["prob_viol"]:
                        continue
                    row["legal_histories"] += 1
                    sq2, _ = final_step(M2, t2[-1], 0, "u2", "SEQ")
                    js2, _ = final_step(M2, t2[-1], 0, "u2", "JS")
                    a_s = M2.audit(t2 + [sq2], [0, 1, 2, 0])
                    a_j = M2.audit(t2 + [js2], [0, 1, 2, 0])
                    row["js_violating_last_step"] += bool(a_j["prob_viol"] or a_j["comb_viol"])
                    bad = [v for v in a_s["prob_viol"] if v["step"] == 4]
                    if bad:
                        row["seq_violating"] += 1
                        if row["example"] is None:
                            w = max(bad, key=lambda v: F(v["V1"]))
                            row["example"] = {"a1": s(a1), "a0": s(a0), "view": w["view"], "V1": w["V1"],
                                              "thr": w["thr"], "branch_prob": w["branch_prob"]}
            scan.append(row)
    intervals = {}
    for tau_ in ("2/3", "3/4", "4/5"):
        rows = [r for r in scan if r["tau"] == tau_]
        intervals[tau_] = {"p_grid": [r["p"] for r in rows],
                           "p_with_some_legal_history": [r["p"] for r in rows if r["legal_histories"]],
                           "p_with_some_SEQ_violation": [r["p"] for r in rows if r["seq_violating"]],
                           "JS_violations_total": sum(r["js_violating_last_step"] for r in rows)}
    RES["E1b"] = {"detail": detail, "scan_intervals": intervals, "scan": scan}


# =========================================================================================== E2
def e2_case(p, tau, veto=True, track="stale", m1=None):
    """Single recipient A holding q1, witness {q1, q2}. Step 1: probability-only menu item for q2 (prob-feasible),
    composition veto R -> X (same refusal text). Step 2: comment unit r (value r=1 w.p. 3/4 | S=1, 1/4 | S=0), menu
    {R(r), D(r) uninformative, X}; the controller picks IMMEDIATE using its LEDGER belief.
    track: 'stale'  = release_with_policy: ledger = posterior(belief, item, X) on native X, unchanged on vetoed R;
           'true'   = ledger = exact posterior under the post-gate channel (correct sequential control)."""
    prior = {1: p, 0: 1 - p}
    m1 = m1 or {1: {"R": F(1, 2), "D": F(1, 4), "X": F(1, 4)}, 0: {"R": F(1, 4), "D": F(1, 2), "X": F(1, 4)}}
    thr0 = max(tau, V1(prior))
    item_ok = ch_ok(prior, m1, thr0)
    gated = {k: {"D": m1[k].get("D", F(0)), "X": m1[k].get("X", F(0)) + m1[k].get("R", F(0))} for k in m1} if veto else m1
    rc = {1: {1: F(3, 4), 0: F(1, 4)}, 0: {1: F(1, 4), 0: F(3, 4)}}     # comment value | S
    res = {"item_prob_feasible": item_ok, "branches": []}
    viol = False
    for raw in ("R", "D", "X"):
        o_obs = "X" if (veto and raw == "R") else raw
        if sum(prior[k] * m1[k].get(raw, F(0)) for k in prior) == 0:
            continue
        true_b = post(prior, gated, o_obs)
        if track == "stale":
            ledger = dict(prior) if (veto and raw == "R") else post(prior, {k: {o: m1[k].get(o, F(0)) for o in "RDX"} for k in m1}, raw)
        else:
            ledger = true_b
        # controller's choice at step 2 from its ledger belief
        thr_l = max(tau, V1(ledger))
        r_ok = all(V1(post(ledger, rc, v)) <= thr_l for v in (0, 1))
        choice = "R(r)" if r_ok else "D(r)"
        # exact audit of step 2 under the true belief
        thr_t = max(tau, V1(true_b))
        worst = max(V1(post(true_b, rc, v)) for v in (0, 1)) if choice == "R(r)" else V1(true_b)
        bad = worst > thr_t
        viol |= bad
        res["branches"].append({"raw_output": raw, "observed": o_obs,
                                "p_branch_raw": s(sum(prior[k] * m1[k].get(raw, F(0)) for k in prior)),
                                "true_posterior_S1": s(true_b[1]), "ledger_posterior_S1": s(ledger[1]),
                                "step2_choice": choice, "step2_worst_V1_true": s(worst), "thr_true": s(thr_t),
                                "violation": bad})
    step1_ok = ch_ok(prior, gated, thr0)
    res["step1_post_gate_channel_ok"] = step1_ok
    res["any_violation"] = viol
    return res


def e2():
    out = {"p=1/2,tau=3/4": {"stale(release_with_policy)": e2_case(F(1, 2), F(3, 4), track="stale"),
                             "true(post-gate posterior)": e2_case(F(1, 2), F(3, 4), track="true")}}
    # prior dependence: for every (tau, p) search step-1 items on a 1/4 grid (rows: R, D, X probabilities per S)
    dists = [(F(a, 4), F(b, 4), F(4 - a - b, 4)) for a in range(5) for b in range(5 - a)]
    scan = []
    for tau in (F(2, 3), F(3, 4), F(4, 5)):
        for p in [F(i, 40) for i in range(1, 40)]:
            if V1({1: p, 0: 1 - p}) > tau:
                continue
            row = {"tau": s(tau), "p": s(p), "feasible_items": 0, "stale_violating_items": 0,
                   "true_tracking_violating_items": 0, "example": None}
            for d1 in dists:
                for d0 in dists:
                    m1 = {1: dict(zip("RDX", d1)), 0: dict(zip("RDX", d0))}
                    a = e2_case(p, tau, track="stale", m1=m1)
                    if not a["item_prob_feasible"]:
                        continue
                    row["feasible_items"] += 1
                    b = e2_case(p, tau, track="true", m1=m1)
                    row["true_tracking_violating_items"] += b["any_violation"]
                    if a["any_violation"]:
                        row["stale_violating_items"] += 1
                        if row["example"] is None:
                            row["example"] = {"m1": {str(k): {o: s(v) for o, v in m1[k].items()} for k in m1},
                                              "branches": [x for x in a["branches"] if x["violation"]]}
            scan.append(row)
    out["scan"] = scan
    out["intervals"] = {t: {"p_with_stale_violation": [r["p"] for r in scan if r["tau"] == t
                                                       and r["stale_violating_items"]],
                            "p_grid": [r["p"] for r in scan if r["tau"] == t],
                            "true_tracking_violations": sum(r["true_tracking_violating_items"] for r in scan
                                                            if r["tau"] == t)}
                        for t in ("2/3", "3/4", "4/5")}
    RES["E2"] = out


# =========================================================================================== E3
def e3_menu(prior, tau, allow_r_lp, beta=F(1, 2)):
    """Menu for one request on unit u (exact LP). D outputs: class A for worlds 1,2,3, class B for world 4.
    R(u) outputs 'a' for worlds 1,3 and 'g' for 2,4."""
    sec = {1: 1, 2: 1, 3: 0, 4: 0}
    rv = {1: "a", 2: "g", 3: "a", 4: "g"}
    dc = {1: "A", 2: "A", 3: "A", 4: "B"}
    xs = [1, 2, 3, 4]
    outs = ([("R", "a"), ("R", "g")] if allow_r_lp else []) + [("D", "A"), ("D", "B"), ("X",)]
    allowed = {y: ({("R", rv[y])} if allow_r_lp else set()) | {("D", dc[y]), ("X",)} for y in xs}
    idx = [(y, o) for y in xs for o in outs if o in allowed[y]]
    pos = {q: i for i, q in enumerate(idx)}
    Uo = lambda o: F(1) if o[0] == "R" else beta if o[0] == "D" else F(0)  # noqa: E731
    c = [prior[y] * Uo(o) for y, o in idx]
    A_eq = []
    for y in xs:
        row = [F(0)] * len(idx)
        for o in outs:
            if (y, o) in pos:
                row[pos[(y, o)]] = F(1)
        A_eq.append(row)
    thr = max(tau, max(sum(prior[y] for y in xs if sec[y] == v) for v in (0, 1)))
    A_ub = []
    for o in outs:
        for sv in (0, 1):
            row = [F(0)] * len(idx)
            for y in xs:
                if (y, o) in pos:
                    row[pos[(y, o)]] = prior[y] * ((1 if sec[y] == sv else 0) - thr)
            if any(row):
                A_ub.append(row)
    val, x = lp_max(c, A_ub, [F(0)] * len(A_ub), A_eq, [F(1)] * 4)
    mech = {y: {o: v for (yy, o), v in zip(idx, x) if yy == y and v > 0} for y in xs}
    # deterministic items
    def ok(m):
        for o in {o for d in m.values() for o in d}:
            g = {v: sum(prior[y] * m[y].get(o, F(0)) for y in xs if sec[y] == v) for v in (0, 1)}
            z = sum(g.values())
            if z and max(g.values()) / z > thr:
                return False
        return True
    Rm = {y: {("R", rv[y]): F(1)} for y in xs}
    Dm = {y: {("D", dc[y]): F(1)} for y in xs}
    items = [("LP", val, mech)]
    if ok(Rm):
        items.append(("R", F(1), Rm))
    if ok(Dm):
        items.append(("D", beta, Dm))
    items.append(("X", F(0), {y: {("X",): F(1)} for y in xs}))
    return items, thr


def e3():
    out = {}
    rows = []
    for pw in itertools.product((1, 2, 3), repeat=4):
        z = sum(pw)
        prior = {y: F(pw[y - 1], z) for y in (1, 2, 3, 4)}
        for tau in (F(2, 3), F(3, 4)):
            if max(prior[1] + prior[2], prior[3] + prior[4]) > tau:
                continue
            # JS = C->P: comb removes R columns before synthesis (dual.menu: lp(..., allow_r = comb_ok))
            js_items, thr = e3_menu(prior, tau, allow_r_lp=False)
            js_items = [i for i in js_items if i[0] != "R"]
            js = min(js_items, key=lambda i: (-i[1], {"LP": 0, "R": 1, "D": 2, "X": 3}[i[0]]))
            # P->C filter: prob-only synthesis, then drop every item with an R output (completes the witness)
            p_items, _ = e3_menu(prior, tau, allow_r_lp=True)
            kept = [i for i in p_items if not any(o[0] == "R" for d in i[2].values() for o in d)]
            pc = min(kept, key=lambda i: (-i[1], {"LP": 0, "R": 1, "D": 2, "X": 3}[i[0]]))
            # P->C veto: IMMEDIATE on the prob-only menu, then R outputs replaced by X
            best = min(p_items, key=lambda i: (-i[1], {"LP": 0, "R": 1, "D": 2, "X": 3}[i[0]]))
            vet_u = sum(prior[y] * sum((F(1, 2) if o[0] == "D" else F(0)) * p for o, p in best[2][y].items())
                        for y in (1, 2, 3, 4))
            rows.append({"prior": [s(prior[y]) for y in (1, 2, 3, 4)], "tau": s(tau), "JS_eu": s(js[1]),
                         "JS_item": js[0], "PC_filter_eu": s(pc[1]), "PC_filter_item": pc[0],
                         "PC_veto_eu": s(vet_u), "gap_filter": s(js[1] - pc[1]), "gap_veto": s(js[1] - vet_u)})
    uni = next(r for r in rows if r["prior"] == ["1/4"] * 4 and r["tau"] == "3/4")
    items, thr = e3_menu({y: F(1, 4) for y in (1, 2, 3, 4)}, F(3, 4), allow_r_lp=False)
    out["uniform_tau_3/4"] = dict(uni, JS_LP_mechanism={str(y): {repr(o): s(p) for o, p in m.items()}
                                                         for y, m in items[0][2].items()})
    pos = [r for r in rows if F(r["gap_filter"]) > 0]
    out["scan"] = {"cases": len(rows), "gap_filter_positive": len(pos),
                   "gap_filter_min_positive": s(min((F(r["gap_filter"]) for r in pos), default=F(0))),
                   "gap_filter_max": s(max((F(r["gap_filter"]) for r in rows), default=F(0))),
                   "gap_veto_positive": sum(F(r["gap_veto"]) > 0 for r in rows),
                   "gap_negative_any": sum(F(r["gap_filter"]) < 0 or F(r["gap_veto"]) < 0 for r in rows)}
    out["rows"] = rows
    RES["E3"] = out


# =========================================================================================== E4
def e4():
    prior = {1: F(1, 2), 0: F(1, 2)}
    lik = {1: F(3, 4), 0: F(1, 4)}
    pre = post(prior, {k: {"r1+": lik[k], "r1-": 1 - lik[k]} for k in prior}, "r1+")   # A saw comment 1
    tau = F(3, 4)
    thr = max(tau, V1(pre))
    cand = {k: {"q2": F(1)} for k in prior}                                              # R(q2), uninformative
    rewrite = {k: {"expl+r2": lik[k], "expl": 1 - lik[k]} for k in prior}                # template + comment 2
    plain = {k: {"expl": F(1)} for k in prior}
    RES["E4"] = {"pre_posterior_fail": s(pre[1]), "thr": s(thr),
                 "P_check_on_original_candidate": ch_ok(pre, cand, thr),
                 "C_gate": "A holds q1 -> R(q2) completes {q1,q2} -> rewrite to degraded template",
                 "rewrite_with_comment": {"posterior_fail_if_comment": s(post(pre, rewrite, "expl+r2")[1]),
                                          "ok": ch_ok(pre, rewrite, thr)},
                 "rewrite_rechecked_plain_degrade": {"ok": ch_ok(pre, plain, thr)}}


# =========================================================================================== E5
def e5():
    pr = {k: F(1, 5) for k in range(1, 6)}
    MA = {k: {"X": F(1)} for k in pr}
    MB = {1: {"D": F(7, 10), "X": F(3, 10)}, 2: {"D": F(7, 10), "X": F(3, 10)}, 3: {"X": F(1)},
          4: {"D": F(28, 85), "X": F(57, 85)}, 5: {"D": F(28, 85), "X": F(57, 85)}}
    tau = F(17, 50)
    stitched = {k: (MA[k] if k <= 3 else MB[k]) for k in pr}            # partner's true cell selects the mechanism
    out = {"tau": s(tau), "MB_alone_on_i": {o: s(V1(post(pr, MB, o))) for o in ("D", "X")},
           "stitched_on_i": {o: s(V1(post(pr, stitched, o))) for o in ("D", "X")},
           "stitched_ok": ch_ok(pr, stitched, tau)}
    mix = []
    for lam in (F(1, 4), F(1, 2), F(3, 4)):
        m = {k: {o: lam * MA[k].get(o, F(0)) + (1 - lam) * MB[k].get(o, F(0)) for o in ("D", "X")} for k in pr}
        mix.append({"lambda_MA": s(lam), "V1_D": s(V1(post(pr, m, "D"))), "V1_X": s(V1(post(pr, m, "X"))),
                    "ok": ch_ok(pr, m, tau)})
    out["I_measurable_random_mixtures"] = mix
    RES["E5"] = out


def main():
    e0()
    e1()
    e1b()
    e2()
    e3()
    e4()
    e5()
    OUT.mkdir(exist_ok=True)
    (OUT / "cex_joint_seq.json").write_text(json.dumps(RES, indent=1, default=str) + "\n")
    E0 = RES["E0"]
    print("E0 paper example identical:", E0["paper_example"]["identical"], E0["paper_example"]["JS"],
          "post-fail after r2:", E0["paper_example"]["posterior_fail_after_r2_present"])
    print("E0 random:", E0["random_fixed_menu"])
    print("E1:", RES["E1"]["summary"])
    d = RES["E1b"]["detail"]["p=1/2,tau=3/4"]
    print("E1b history viol:", d["history_steps_1to3_violations"], "| JS viol:", len(d["JS"]["prob_viol"]),
          d["JS"]["comb_viol"], "U:", d["JS"]["last_step_utility"],
          "| SEQ viol:", [(v["view"], v["V1"], v["thr"], v["branch_prob"]) for v in d["SEQ_actual_holdings_gate"]["prob_viol"]],
          "comb", d["SEQ_actual_holdings_gate"]["comb_viol"], "U:", d["SEQ_actual_holdings_gate"]["last_step_utility"],
          "| hidden joint viol:", len(d["hidden_state_joint_design"]["prob_viol"]),
          d["hidden_state_joint_design"]["comb_viol"], "U:", d["hidden_state_joint_design"]["last_step_utility"])
    for t, v in RES["E1b"]["scan_intervals"].items():
        print("E1b tau", t, "grid", len(v["p_grid"]), "| p with legal history:", len(v["p_with_some_legal_history"]),
              "| p with SEQ violation:", v["p_with_some_SEQ_violation"], "| JS viol:", v["JS_violations_total"])
    print("E2 stale:", json.dumps(RES["E2"]["p=1/2,tau=3/4"]["stale(release_with_policy)"]["branches"]))
    print("E2 true any viol:", RES["E2"]["p=1/2,tau=3/4"]["true(post-gate posterior)"]["any_violation"])
    print("E2 intervals:", json.dumps(RES["E2"]["intervals"]))
    print("E3 uniform:", {k: v for k, v in RES["E3"]["uniform_tau_3/4"].items()})
    print("E3 scan:", RES["E3"]["scan"])
    print("E4:", RES["E4"])
    print("E5:", RES["E5"])


if __name__ == "__main__":
    main()
