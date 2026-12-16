"""D1 fifth-class scenario: formal offline run (frozen with PREREG_D1_FIFTH.md).  CPU only, no LLM / API.

Arms (each on the frozen ma_d1 model, md.make(seed, 3, 2), H = 5, E = 12 sequences, tau in {0.34, 0.5}):
  IMMEDIATE    ma_d1.build(ctx, "IMMEDIATE", x)                    joint screening, information-set measurable
  OPD_UNI      ma_d1.build(ctx, "OPD_UNI", x)                      joint screening + OPD selection
  ACTUAL_GATE  actual_gate_arm.build_act_traced(ctx, x)            compositional gate reads ACTUAL holdings
  I_ONLY_IMM   ma_d1.build(ctx, "I_ONLY_IMM", x)  flags {"i_only"}   positive control (coalition prob. constraints removed)
  NO_COMB_IMM  ma_d1.build(ctx, "NO_COMB_IMM", x) flags {"no_comb"}  positive control (compositional constraint removed)
Every arm is audited with the frozen exact audit ma_d1.audit_exact (Fraction, tolerance 0); `audit_detail` re-enumerates
the same violating branches (count asserted equal) to compute violation mass, the true-world violation probability
and, for ACTUAL_GATE, the Lemma-G classification of every violating branch.

Usage:  python run_d1_fifth.py {dev|new|old}       (resumable: one file per seed in results/raw_<stage>/)
"""
from __future__ import annotations

import json
import os
import random
import sys
import time
import traceback
from fractions import Fraction
from itertools import combinations
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1  # noqa: E402
from experiments.v21_theory_d1fifth import actual_gate_arm as AG  # noqa: E402

HERE = Path(__file__).resolve().parent
STAGES = {
    "dev": list(range(300000, 300020)),        # ma_d1 dry-run seeds, already used; pipeline checks only
    "new": list(range(520000, 521000)),        # NEW, never used by any experiment in this repository (primary)
    "old": list(range(200000, 200400)),        # frozen D1 formal seeds (confirmatory recomputation, NOT independent)
}
ARMS = ("IMMEDIATE", "OPD_UNI", "ACTUAL_GATE", "I_ONLY_IMM", "NO_COMB_IMM")
FLAGS = {"I_ONLY_IMM": ("i_only",), "NO_COMB_IMM": ("no_comb",)}
N_PROC = 8
MAX_EXAMPLES = 5


def vname(c):
    return "/".join(map(str, c))


def key_any(ctx, V, nd):
    """Observation key of an arbitrary principal set V (equals ctx.key for protected views)."""
    y, hist = nd
    km = 0
    for m in V:
        km |= ctx.I["K0"][m]
    return (int(ctx.T.gid[km, y]), tuple((s, e) for s, e in enumerate(hist) if ctx.reqs[s] in V))


def audit_detail(ctx, trees, exs):
    """Same enumeration as ma_d1.audit_exact (probabilistic side); returns the violating branches."""
    T, tau = ctx.T, ctx.tau_q
    total = sum(exs[0].values())
    out = []
    for t in range(len(ctx.seq)):
        i = ctx.reqs[t]
        pre, post = trees[t], trees[t + 1]
        for c in ctx.vin(i):
            gpre = ctx.group(pre, c)
            gp = {kk: ma_d1.agg_ex(g, exs[t]) for kk, g in gpre.items()}
            for kk, g in ctx.group(post, c).items():
                b = ma_d1.agg_ex(g, exs[t + 1])
                prek = (kk[0], kk[1][:-1])
                thr = max(tau, ma_d1.vmax_ex(T, gp[prek]))
                v = ma_d1.vmax_ex(T, b)
                if v > thr:
                    out.append({"t": t, "c": c, "i": i, "V1": v, "thr": thr, "mass": sum(b.values()) / total,
                                "post_nodes": [nd for nd, _ in g], "pre_nodes": [nd for nd, _ in gpre[prek]],
                                "obs": repr(kk)})
    return out


def trajectory_masses(exs, viols, x):
    """P(trajectory passes through >= 1 violating branch): under the prior, and conditional on the true world x."""
    flagged = set()
    for v in viols:
        flagged.update(v["post_nodes"])
    final = exs[-1]
    total = sum(exs[0].values())
    ztrue = sum(p for (y, _), p in final.items() if y == x)
    m_all, m_true = Fraction(0), Fraction(0)
    if flagged:
        for (y, h), p in final.items():
            if any((y, h[:s]) in flagged for s in range(1, len(h) + 1)):
                m_all += p
                if y == x:
                    m_true += p
    return m_all / total, m_true / ztrue


def classify(ctx, v, dec, ex_pre):
    """Lemma G classification of one violating branch of the ACTUAL_GATE arm.
    For every principal set V containing the violated view c: is the mechanism choice constant on every key_V class
    of the branch's pre-step nodes (= decision measurable w.r.t. V's observations)?  For protected V (|V| <= k) that are
    measurable, Lemma G predicts safety unless some class h has V1(h) > thr_c (relative-threshold zone)."""
    T, tau, k, N = ctx.T, ctx.tau_q, ctx.k, ctx.N
    c, pre, thr_c = v["c"], v["pre_nodes"], v["thr"]
    others = [j for j in range(N) if j not in c]
    meas, zone_fail, zone_src = {}, {}, {}
    for r in range(len(others) + 1):
        for D in combinations(others, r):
            V = tuple(sorted(c + D))
            grp = {}
            for nd in pre:
                grp.setdefault(key_any(ctx, V, nd), []).append(nd)
            ok = all(len({dec[nd] for nd in g}) == 1 for g in grp.values())
            meas[vname(V)] = ok
            if ok and len(V) <= k:
                bad = []
                for g in grp.values():
                    b = {}
                    for nd in g:
                        b[nd[0]] = b.get(nd[0], Fraction(0)) + ex_pre[nd]
                    vh = ma_d1.vmax_ex(T, b)
                    if vh > thr_c:            # relative-threshold zone; record where V1(h) > tau came from
                        y0 = g[0][0]
                        km = 0
                        for m in V:
                            km |= ctx.I["K0"][m]
                        cell = [y for y in ctx.Y if T.gid[km, y] == T.gid[km, y0]]
                        b0 = {y: Fraction(float(T.prior[y])) for y in cell}
                        bad.append("initial" if ma_d1.vmax_ex(T, b0) > tau else "earlier_violation")
                zone_fail[vname(V)] = bool(bad)
                if bad:
                    zone_src[vname(V)] = sorted(set(bad))
    grand = vname(tuple(range(N)))
    prot_meas = [V for V, ok in meas.items() if ok and V.count("/") + 1 <= k]
    if not meas.get(grand, False):
        cls = "G-c"
    elif any(not zone_fail[V] for V in prot_meas):
        cls = "LEMMA_CONTRADICTION"
    elif prot_meas:
        cls = "G-b"
    else:
        cls = "G-a"
    min_meas = min((V.count("/") + 1 for V, ok in meas.items() if ok), default=None)
    return {"class": cls, "measurable": meas, "protected_measurable": prot_meas, "zone_fail": zone_fail,
            "zone_source": zone_src, "min_measurable_size": min_meas}


def ep_record(ctx, arm, trees, exs, x, decs=None, gate_stats=None):
    aud, comb = ma_d1.audit_exact(ctx, trees, exs, x)
    viols = audit_detail(ctx, trees, exs)
    n_exact = sum(a["viol"] for a in aud.values())
    assert len(viols) == n_exact, (len(viols), n_exact)
    m_all, m_true = trajectory_masses(exs, viols, x)
    rec = {"utility": ma_d1.true_utility_exact(ctx, exs, x),
           "prob_viol_branches": n_exact,
           "viol_by_view": {v: a["viol"] for v, a in aud.items()},
           "branches_audited": sum(a["branches"] for a in aud.values()),
           "max_excess": max(a["max_excess"] for a in aud.values()),
           "viol_branch_mass_sum": float(sum((v["mass"] for v in viols), Fraction(0))),
           "viol_traj_mass_prior": float(m_all), "p_viol_true": float(m_true),
           "p_viol_true_by_view_sum": {v: a["p_viol_true"] for v, a in aud.items()},
           "fixed_tau_breaches": sum(a["fixed_tau_breaches"] for a in aud.values()),
           "comb_viol_nodes": comb["viol"], "comb_p_viol_true": comb["p_viol_true"], "comb_nodes": comb["nodes"]}
    if gate_stats is not None:
        rec["gate"] = gate_stats
    if arm == "ACTUAL_GATE":
        det = []
        for v in viols:
            cl = classify(ctx, v, decs[v["t"]], exs[v["t"]])
            det.append({"t": v["t"], "view": vname(v["c"]), "requester": v["i"], "V1": str(v["V1"]),
                        "thr": str(v["thr"]), "V1_float": float(v["V1"]), "thr_float": float(v["thr"]),
                        "branch_mass": float(v["mass"]), "obs": v["obs"], **cl})
        rec["violations"] = det
    elif viols:
        rec["violation_examples"] = [{"t": v["t"], "view": vname(v["c"]), "V1": float(v["V1"]),
                                      "thr": float(v["thr"])} for v in viols[:MAX_EXAMPLES]]
    return rec


def run_seed(seed):
    inst = ma.md.make(seed, 3, 2)
    if inst is None:
        return {"seed": seed, "valid": False, "units": []}
    T, x = inst["T"], inst["x"]
    out = {"seed": seed, "valid": True, "name": T.st.name, "n_worlds": int((T.prior > 0).sum()), "units": []}
    for tau in ma.TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue
        unit = {"tau": tau, "arms": {}}
        for arm in ARMS:
            ctx = ma_d1.Ctx(inst, tau, [0] * ma.H, FLAGS.get(arm, ()))
            t0 = time.perf_counter()
            eps = []
            for e in range(ma.E):
                srng = random.Random(f"dual/seq/{seed}/{e}")
                seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
                ctx.reset_seq(seq)
                if arm == "ACTUAL_GATE":
                    trees, exs, varying, decs, gst = AG.build_act_traced(ctx, x)
                    gst["varying_names"] = varying
                    eps.append(ep_record(ctx, arm, trees, exs, x, decs, gst))
                else:
                    trees, exs, _, _ = ma_d1.build(ctx, arm, x)
                    eps.append(ep_record(ctx, arm, trees, exs, x))
            unit["arms"][arm] = {"episodes": eps, "seconds": time.perf_counter() - t0,
                                 "cert": {k: ctx.stats.get(k, 0) for k in
                                          ("cert_checked", "cert_fail_lp", "lp_repaired", "dropped_lp", "dropped_R",
                                           "dropped_D", "x_fail")}}
        out["units"].append(unit)
    return out


def _run(args):
    seed, outdir = args
    path = outdir / f"{seed}.json"
    if path.exists():
        return seed, "skip"
    t0 = time.time()
    try:
        res = run_seed(seed)
        res["seconds"] = time.time() - t0
    except Exception as e:  # recorded, never silently dropped
        res = {"seed": seed, "error": repr(e), "tb": traceback.format_exc(), "seconds": time.time() - t0}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(res, default=str))
    os.replace(tmp, path)
    return seed, "error" if "error" in res else "ok"


def main(stage):
    seeds = STAGES[stage]
    outdir = HERE / "results" / f"raw_{stage}"
    outdir.mkdir(parents=True, exist_ok=True)
    log = HERE / "results" / f"run_{stage}.log"
    t0 = time.time()
    with log.open("a") as fh:
        fh.write(f"START {time.strftime('%Y-%m-%d %H:%M:%S')} stage={stage} seeds={seeds[0]}..{seeds[-1]} "
                 f"n={len(seeds)} procs={N_PROC}\n")
    done = 0
    with Pool(N_PROC) as pool:
        for seed, status in pool.imap_unordered(_run, [(s, outdir) for s in seeds], chunksize=1):
            done += 1
            if status == "error" or done % 50 == 0:
                with log.open("a") as fh:
                    fh.write(f"{time.strftime('%H:%M:%S')} {done}/{len(seeds)} last={seed} {status}\n")
    with log.open("a") as fh:
        fh.write(f"END {time.strftime('%Y-%m-%d %H:%M:%S')} stage={stage} wall_seconds={time.time() - t0:.1f}\n")


if __name__ == "__main__":
    main(sys.argv[1])
