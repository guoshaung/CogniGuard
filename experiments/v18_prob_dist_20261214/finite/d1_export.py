"""D1 (cogniguard_ma_dual_20261130, ma_d1.py) per-branch export with exact rational posteriors.

Frozen code imported unchanged (ma_d1.py, ma.py, md.py). Per seed worker, for every (instance, tau), every arm and
the 12 frozen task sequences:
 1. `ma_d1.build` builds the exact executed joint channel (all worlds with positive prior, all histories with exact
    weight > 0); `ma_d1.audit_exact`, `ma.audit` and `ma_d1.true_utility_exact` are re-run and compared with the
    frozen per-episode record in results/ma_d1_main_raw.json.gz (audit dicts, comb dicts, float audit, utility,
    hidden-state counts, tree sizes, certification stats).
 2. Row export mirrors `audit_exact` exactly (same grouping by view key, same pre-step threshold
    max(tau, V1(pre))), one row per (view, step, observation branch). Views: the 6 protected views of size <= k=2
    plus the size-3 grand coalition (descriptive only; not protected by design, view_protected = False).
    branch_weight = exact prior mass of the branch over ALL worlds of the structure (sums to 1 per view/step);
    w_true = P(branch | true world x) (sums to 1 per view/step); on_policy_path = w_true > 0.
Extra arm UNPROTECTED (derived, NOT frozen): every information set releases the first option deterministically
(built with ma_d1.apply on the same exact tree machinery).
"""
from __future__ import annotations

import _common as C

import csv
import gzip
import json
import random
import sys
import time
from fractions import Fraction
from multiprocessing import Pool

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1

FROZEN_RAW = C.ROOT + "/experiments/cogniguard_ma_dual_20261130/results/ma_d1_main_raw.json.gz"
ARMS_ALL = ma_d1.ARMS + ma_d1.CONTROLS + ("UNPROTECTED",)
ROLE = {a: "frozen_main" for a in ma_d1.ARMS}
ROLE.update({"MD_IMM": "frozen_control_stitched", "I_ONLY_IMM": "frozen_control_per_recipient",
             "NO_COMB_IMM": "frozen_control_no_comb", "UNPROTECTED": "derived_unprotected"})
FLAGS = {"I_ONLY_IMM": ("i_only",), "NO_COMB_IMM": ("no_comb",)}
GRAND = (0, 1, 2)
STAT_KEYS = ("lp_truncated", "cert_checked", "cert_fail_lp", "lp_repaired", "dropped_lp", "dropped_R", "dropped_D",
             "x_fail", "decisions", "comb_binds", "prob_binds", "coal_comb_binds", "coal_prob_binds",
             "decisions_true", "comb_binds_true", "prob_binds_true", "coal_comb_binds_true", "coal_prob_binds_true",
             "n_decisions_all")


def build_unprot(ctx, x):
    T = ctx.T
    tree = [((y, ()), float(T.prior[y])) for y in ctx.Y]
    ex = {(y, ()): Fraction(float(T.prior[y])) for y in ctx.Y}
    trees, exs, decisions = [tree], [ex], []
    for t, ti in enumerate(ctx.seq):
        i = ctx.reqs[t]
        dec, new, nex = {}, [], {}
        u = ctx.types[ti][0]
        for ki, G in ctx.group(tree, (i,)).items():
            base = ma.agg(G)
            it = ("R", 0, u, 1.0, {y: {("R", AB.val(T, u, y)): 1.0} for y in base}, i)
            dec[ki] = it
            ma_d1.apply(ctx, G, ex, it, new, nex)
        tree, ex = new, nex
        trees.append(tree)
        exs.append(ex)
        decisions.append(dec)
    return trees, exs, decisions, []


def bid(kk):
    return f"c{kk[0]}|" + ";".join(f"{s}:{u}={o[0]}{'' if len(o) == 1 else o[1]}" for s, (u, o) in kk[1])


def export_rows(ctx, arm, seed, tau, e, trees, exs, decisions, x, inst):
    T = ctx.T
    tau_q = ctx.tau_q
    s_true = int(T.sidx[x])
    views = list(ctx.views) + [GRAND]
    ctx.cell.setdefault(GRAND, {y: int(T.gid[inst["K0"][0] | inst["K0"][1] | inst["K0"][2], y]) for y in ctx.Y})
    init = {}
    for c in views:
        init[c] = {kk[0]: C.vmax_ex(T, ma_d1.agg_ex(g, exs[0])) for kk, g in ctx.group(trees[0], c).items()}
    total = sum(exs[0].values())
    rows = []
    for t in range(len(ctx.seq)):
        i = ctx.reqs[t]
        pre, post = trees[t], trees[t + 1]
        ztrue = sum(p for (y, _), p in exs[t + 1].items() if y == x)
        dec = decisions[t]
        pairs = [c for c in ctx.vin(i) if len(c) > 1]
        for c in [v for v in views if i in v]:
            gp = {kk: ma_d1.agg_ex(g, exs[t]) for kk, g in ctx.group(pre, c).items()}
            gpf = {kk: ma.agg(g) for kk, g in ctx.group(pre, c).items()}
            for kk, g in ctx.group(post, c).items():
                b = ma_d1.agg_ex(g, exs[t + 1])
                prek = (kk[0], kk[1][:-1])
                v_pre = C.vmax_ex(T, gp[prek])
                thr = max(tau_q, v_pre)
                v = C.vmax_ex(T, b)
                v0 = init[c][kk[0]]
                vf = AB.vmax(T, ma.agg(g))
                thr_f = ctx.thr(gpf[prek])
                w_all = sum(b.values()) / total
                w_true = sum((exs[t + 1][nd] for nd, _ in g if nd[0] == x), Fraction(0)) / ztrue
                kinds = set()
                for nd, _ in g:
                    pn = (nd[0], nd[1][:-1])
                    it = dec[ctx.key((i,), pn)]
                    if arm == "MD_IMM":
                        it = it[tuple(ctx.key(cc, pn) for cc in pairs)]
                    kinds.add(it[0])
                _, (u, o) = kk[1][-1]
                hold = ctx.holdings(g[0][0], c)
                cv = any(w <= hold for w in ctx.W)
                rows.append(["D1", arm, ROLE[arm], seed, T.st.name, tau, f"{seed}|{tau}", e, bid(kk), t + 1, i,
                             ctx.seq[t], len(c), "/".join(map(str, c)), len(c) <= ctx.k, "|".join(sorted(kinds)),
                             u, o[0], C.f(v0), C.f(v_pre), C.f(C.p_secret_ex(T, b, s_true)), C.f(v), str(tau_q),
                             C.f(thr), C.f(v - thr), v > thr, vf - thr_f > 1e-7, v0 <= tau_q and v > tau_q,
                             C.decision_of(o[0]), C.f(w_all), C.f(w_true), w_true > 0, "", cv, C.short(v),
                             C.short(thr)])
    return rows


def norm(o):
    return json.loads(json.dumps(o, default=lambda z: z.item() if hasattr(z, "item") else str(z)))


def work(args):
    seed, frozen = args
    t0 = time.time()
    inst = md.make(seed, 3, 2)
    if inst is None:
        return None
    T, x = inst["T"], inst["x"]
    rows, cmp = [], {}
    for tau in ma.TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue
        fz = frozen["res"][str(tau)] if frozen else None
        for arm in ARMS_ALL:
            ctx = ma_d1.Ctx(inst, tau, [0] * ma.H, FLAGS.get(arm, ()))
            per = []
            for e in range(ma.E):
                srng = random.Random(f"dual/seq/{seed}/{e}")
                seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
                ctx.reset_seq(seq)
                if arm == "UNPROTECTED":
                    trees, exs, decisions, hidden = build_unprot(ctx, x)
                else:
                    trees, exs, decisions, hidden = ma_d1.build(ctx, arm, x)
                aud, comb = ma_d1.audit_exact(ctx, trees, exs, x)
                faud, _ = ma.audit(ctx, trees, x)
                per.append({"u_exact": ma_d1.true_utility_exact(ctx, exs, x), "audit": aud, "comb": comb,
                            "float_audit_viol": sum(v["viol"] for v in faud.values()), "hidden": hidden,
                            "tree_nodes": [len(tr) for tr in trees]})
                rows.extend(export_rows(ctx, arm, seed, tau, e, trees, exs, decisions, x, inst))
            st = {k: ctx.stats.get(k) for k in STAT_KEYS}
            rec = {"utility": sum(p["u_exact"] for p in per) / len(per),
                   "prob_viol_branches": sum(v["viol"] for p in per for v in p["audit"].values()),
                   "branches": sum(v["branches"] for p in per for v in p["audit"].values()),
                   "comb_viol_nodes": sum(p["comb"]["viol"] for p in per),
                   "comb_nodes": sum(p["comb"]["nodes"] for p in per),
                   "fixed_tau_breaches": sum(v["fixed_tau_breaches"] for p in per for v in p["audit"].values()),
                   "float_audit_viol": sum(p["float_audit_viol"] for p in per)}
            if fz is not None and arm in fz:
                fa = fz[arm]
                fst = {k: fa["stats"].get(k) for k in STAT_KEYS}
                rec["identical_per_episode"] = norm(per) == fa["per_episode"]
                rec["identical_utility"] = rec["utility"] == fa["utility"] or abs(rec["utility"] - fa["utility"]) < 1e-15
                rec["identical_stats"] = norm(st) == fst
            cmp[f"{tau}/{arm}"] = rec
    return {"seed": seed, "cmp": cmp, "sec": time.time() - t0}, rows


def main(lo=200000, hi=200400, procs=8):
    frozen = {r["seed"]: r for r in json.load(gzip.open(FROZEN_RAW, "rt")) if "error" not in r}
    out = gzip.open(C.ARCHIVE + "/d1_branches.csv.gz", "wt", newline="")
    w = csv.writer(out)
    w.writerow(C.COLUMNS)
    summ = {"seeds": 0, "units": 0, "per_arm": {}, "not_identical": [], "n_rows": 0}
    t0 = time.time()
    seeds = [s for s in range(lo, hi)]
    with Pool(procs) as pool:
        for got in pool.imap_unordered(work, [(s, frozen.get(s)) for s in seeds], chunksize=1):
            if got is None:
                continue
            res, rows = got
            if res["seed"] not in frozen:
                summ.setdefault("extra_seeds", []).append(res["seed"])
            summ["seeds"] += 1
            for key, rec in res["cmp"].items():
                tau, arm = key.split("/")
                a = summ["per_arm"].setdefault(arm, {"units": 0, "utility_sum": 0.0, "prob_viol_branches": 0,
                                                     "branches": 0, "comb_viol_nodes": 0, "comb_nodes": 0,
                                                     "fixed_tau_breaches": 0, "float_audit_viol": 0,
                                                     "identical_per_episode": 0, "identical_utility": 0,
                                                     "identical_stats": 0})
                a["units"] += 1
                a["utility_sum"] += rec["utility"]
                for k in ("prob_viol_branches", "branches", "comb_viol_nodes", "comb_nodes", "fixed_tau_breaches",
                          "float_audit_viol"):
                    a[k] += rec[k]
                for k in ("identical_per_episode", "identical_utility", "identical_stats"):
                    a[k] += bool(rec.get(k))
                if arm != "UNPROTECTED" and not (rec.get("identical_per_episode") and rec.get("identical_stats")):
                    summ["not_identical"].append([res["seed"], tau, arm])
            w.writerows(rows)
            summ["n_rows"] += len(rows)
            print(res["seed"], round(res["sec"], 1), len(rows), round(time.time() - t0), flush=True)
    out.close()
    for a in summ["per_arm"].values():
        a["utility_mean"] = a.pop("utility_sum") / a["units"]
    json.dump(summ, open(C.HERE + "/d1_repro.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
