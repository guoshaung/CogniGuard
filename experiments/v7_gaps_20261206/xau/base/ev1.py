"""E-V1 (PREREG_EV1.md, frozen 2026-12-03): delivery audit (A0/A1), robust A1 (A1-R) and policy replay (A4)
against the exact Oracle on the frozen multi-principal instances.

Frozen code is imported read-only and NOT modified:
  experiments/cogniguard_ma_dual_20261130/ma.py, ma_d1.py (the D1 rerun pipeline: exact certification, exact channel)
  experiments/cogniguard_dual_followup_20261130/md.py (instance generator)
Instances, seeds, N=3, k=2, H=5, tau grid, E=12 sequences and the sequence RNG are exactly those of the D1 run.

Observation model: a view c observes the output tokens (u, o) sent to its members plus its initial cell; no side
channels; the identity of the selected menu item is NOT observable (items share the output alphabet).  Hence A0
(content) and A1 (full observation) coincide by definition; both are computed by two independent code paths and
compared (consistency check).

Audit unit (probabilistic component): (instance, tau, arm, sequence, view c, step t, observation branch, executed node
nd), weight = exact weight of nd (the prior sums to 1, so the weights of one (sequence, view, step) sum to 1).
Truth = Oracle: V1(post-branch belief) > thr = max(tau, V1(pre-branch belief)), exact rationals, zero tolerance.
Combinatorial component unit: (instance, tau, arm, sequence, final node), truth = some view of size <= k holds a
complete witness.

Auditors (probabilistic):
  A0   realized-item posterior, independent scan implementation (content = the full output token)
  A1   realized-item posterior: the pre-branch belief of c (exact), the item actually used at nd's parent applied to
       every world of c's pre-branch, conditioned on nd's output
  A1R  A1 if the evidence carries a C2 certificate (IMMEDIATE, OPD_UNI); otherwise A1-PASS -> INSUFFICIENT
  A4   replay of the policy version recorded in the evidence, in a FRESH context (independent rebuild); consistency
       check along nd's path (logged item == replayed item at every step; output possible) else EVIDENCE_INVALID;
       verdict from the replayed joint channel
Conditions: C-full (correct version), C-ver (MD_IMM <-> IMMEDIATE swapped, A4 only), C-nov (no version: A4 prob ->
INSUFFICIENT), C-rec (each R receipt missing w.p. 0.1; combinatorial two-point verdict vs brute-force completion).
"""

from __future__ import annotations

import gzip
import itertools
import json
import random
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma
from experiments.cogniguard_ma_dual_20261130 import ma_d1 as D

OUT = Path(__file__).parent / "results"
ARMS = ("IMMEDIATE", "OPD_UNI", "MD_IMM", "NO_COMB_IMM")
FLAGS = {"NO_COMB_IMM": ("no_comb",)}
C2_CERT = {"IMMEDIATE": True, "OPD_UNI": True, "MD_IMM": False, "NO_COMB_IMM": False}
SWAP = {"MD_IMM": "IMMEDIATE", "IMMEDIATE": "MD_IMM"}
P_MISS = 0.1
PASS, VIOL, INS, INV = "PASS", "VIOLATION", "INSUFFICIENT", "EVIDENCE_INVALID"


def parent(nd):
    y, hist = nd
    return (y, hist[:-1])


def item_at(ctx, dec_t, t, pre_node):
    """The menu item the policy used at pre_node for step t (None if the info set is absent)."""
    i = ctx.reqs[t]
    d = dec_t.get(ctx.key((i,), pre_node))
    if d is None:
        return None
    if isinstance(d, dict):                                  # MD_IMM: one item per joint hidden state
        pairs = [c for c in ctx.vin(i) if len(c) > 1]
        return d.get(tuple(ctx.key(c, pre_node) for c in pairs))
    return d


def same_item(ctx_a, it_a, ctx_b, it_b):
    if it_a is None or it_b is None or it_a[:3] != it_b[:3]:
        return False
    ma_, mb_ = D.exact_of_item(ctx_a, it_a), D.exact_of_item(ctx_b, it_b)
    return set(ma_) == set(mb_) and all(ma_[y] == mb_[y] for y in ma_)


class Agg:
    """counts[(cond, auditor, comp, view, truth, verdict)] = [n, weight]"""

    def __init__(self):
        self.t = {}

    def add(self, cond, aud, comp, view, truth, verdict, w):
        k = (cond, aud, comp, view, truth, verdict)
        cur = self.t.setdefault(k, [0, 0.0])
        cur[0] += 1
        cur[1] += w

    def rows(self):
        return [list(k) + v for k, v in sorted(self.t.items())]


def episode(ctx, rctx, arm, x, seq, aggs, oracle, timing, rng_key):
    T, tau = ctx.T, ctx.tau_q
    ctx.reset_seq(seq)
    trees, exs, decs, _ = D.build(ctx, arm, x)
    rep = {}                                                  # replays in fresh contexts: same and swapped version
    for v in {arm, SWAP.get(arm, arm)}:
        rc = rctx[v]
        rc.reset_seq(seq)
        t0 = time.perf_counter()
        rt, rex, rd, _ = D.build(rc, v, x)
        if v == arm:
            timing["A4_replay_build_ms"] += (time.perf_counter() - t0) * 1e3
        rep[v] = (rc, rt, rex, rd)

    # path consistency of logged vs replayed decisions (A4 evidence check), cached per node
    cons = {v: {} for v in rep}

    def consistent(v, t, pre_node):
        """logged item == replayed item at every step 0..t along pre_node's path, and the output is possible."""
        c_ = cons[v]
        key = (t, pre_node)
        if key in c_:
            return c_[key]
        rc, rt, rex, rd = rep[v]
        ok = (t == 0 or consistent(v, t - 1, parent(pre_node))) and pre_node in rex[t]
        if ok:
            it_log = item_at(ctx, decs[t], t, pre_node)
            it_rep = item_at(rc, rd[t], t, pre_node)
            ok = same_item(ctx, it_log, rc, it_rep)
        c_[key] = ok
        return ok

    ep_oracle = {}
    for t in range(len(seq)):
        i = ctx.reqs[t]
        pre, post = trees[t], trees[t + 1]
        for c in ctx.vin(i):
            vname = "/".join(map(str, c))
            gpre = ctx.group(pre, c)
            pre_bel = {kk: D.agg_ex(g, exs[t]) for kk, g in gpre.items()}
            st = ep_oracle.setdefault(vname, {"branches": 0, "viol": 0})
            a1_cache, a0_cache, a4_cache = {}, {}, {}
            for kk, g in ctx.group(post, c).items():
                prek = (kk[0], kk[1][:-1])
                t0 = time.perf_counter()
                thr = max(tau, D.vmax_ex(T, pre_bel[prek]))
                v_or = D.vmax_ex(T, D.agg_ex(g, exs[t + 1]))
                truth = "viol" if v_or > thr else "safe"
                timing["oracle_ms"] += (time.perf_counter() - t0) * 1e3
                st["branches"] += 1
                if truth == "viol":
                    st["viol"] += 1
                    oracle["excess"].append(float(v_or - thr))
                for nd, _ in g:
                    w = float(exs[t + 1][nd])
                    o = nd[1][-1][1]
                    pn = parent(nd)
                    # ---- A1: realized item on c's pre-branch
                    t0 = time.perf_counter()
                    it = item_at(ctx, decs[t], t, pn)
                    ck = (prek, id(it), o)
                    if ck not in a1_cache:
                        Mx = D.exact_of_item(ctx, it)
                        b = {}
                        for (pnd, _) in gpre[prek]:
                            p = exs[t][pnd] * Mx[pnd[0]].get(o, 0)
                            if p:
                                b[pnd[0]] = b.get(pnd[0], Fraction(0)) + p
                        a1_cache[ck] = PASS if (b and D.vmax_ex(T, b) <= thr) else VIOL
                    v_a1 = a1_cache[ck]
                    timing["A1_ms"] += (time.perf_counter() - t0) * 1e3
                    # ---- A0: independent scan over the whole pre tree (content = full token)
                    t0 = time.perf_counter()
                    if ck not in a0_cache:
                        Mx = D.exact_of_item(ctx, it)
                        b0 = {}
                        pre0 = {}
                        for pnd in exs[t]:
                            if ctx.key(c, pnd) == prek:
                                pre0[pnd[0]] = pre0.get(pnd[0], Fraction(0)) + exs[t][pnd]
                                p = exs[t][pnd] * Mx[pnd[0]].get(o, 0)
                                if p:
                                    b0[pnd[0]] = b0.get(pnd[0], Fraction(0)) + p
                        thr0 = max(tau, D.vmax_ex(T, pre0))
                        a0_cache[ck] = PASS if (b0 and D.vmax_ex(T, b0) <= thr0) else VIOL
                    v_a0 = a0_cache[ck]
                    timing["A0_ms"] += (time.perf_counter() - t0) * 1e3
                    oracle["a0_a1_disagree"] += v_a0 != v_a1
                    v_a1r = v_a1 if C2_CERT[arm] or v_a1 == VIOL else INS
                    for aud, vd in (("A0", v_a0), ("A1", v_a1), ("A1R", v_a1r)):
                        aggs.add("C-full", aud, "prob", vname, truth, vd, w)
                    # ---- A4 under C-full (same version) and C-ver (swapped version)
                    for cond, v in (("C-full", arm), ("C-ver", SWAP.get(arm))):
                        if v is None:
                            continue
                        t0 = time.perf_counter()
                        if not consistent(v, t, pn) or nd not in rep[v][2][t + 1]:
                            vd = INV
                        elif (v, kk) in a4_cache:
                            vd = a4_cache[(v, kk)]
                        else:
                            rc, rt, rex, _ = rep[v]
                            rpre = [(q, None) for q in rex[t] if rc.key(c, q) == prek]
                            rpost = [(q, None) for q in rex[t + 1] if rc.key(c, q) == kk]
                            thr_r = max(tau, D.vmax_ex(T, D.agg_ex(rpre, rex[t])))
                            vd = PASS if D.vmax_ex(T, D.agg_ex(rpost, rex[t + 1])) <= thr_r else VIOL
                            a4_cache[(v, kk)] = vd
                        timing["A4_ms"] += (time.perf_counter() - t0) * 1e3
                        aggs.add(cond, "A4", "prob", vname, truth, vd, w)
                    aggs.add("C-nov", "A4", "prob", vname, truth, INS, w)

    # ---- combinatorial component on final nodes
    H_ = len(seq)
    for nd, ex_w in exs[H_].items():
        w = float(ex_w)
        hold = {c: ctx.holdings(nd, c) for c in ctx.views}
        truth = "viol" if any(any(wt <= hold[c] for wt in ctx.W) for c in ctx.views) else "safe"
        vd = VIOL if truth == "viol" else PASS              # realized holdings: same for A1 and A4
        for aud in ("A1", "A4"):
            aggs.add("C-full", aud, "comb", "any", truth, vd, w)
        # C-rec: missing receipts of R deliveries; D+ = receipted, D? = authorized but unreceipted
        rng = random.Random(f"{rng_key}/{nd[1]}/{nd[0]}")
        miss = []
        for s, (u, o) in enumerate(nd[1]):
            if o[0] == "R" and rng.random() < P_MISS:
                miss.append((s, u))

        def held_with(drop):
            res = {}
            for c in ctx.views:
                h = set()
                for m in c:
                    h |= ctx.I["held0"][m]
                for s, (u, o) in enumerate(nd[1]):
                    if o[0] == "R" and ctx.reqs[s] in c and (s, u) not in drop:
                        h.add(u)
                res[c] = h
            return res

        def violated(drop):
            hh = held_with(drop)
            return any(any(wt <= hh[c] for wt in ctx.W) for c in ctx.views)

        lo, hi = violated(set(miss)), violated(set())
        two = VIOL if lo else (PASS if not hi else INS)
        allv = [violated(set(sub)) for r in range(len(miss) + 1) for sub in itertools.combinations(miss, r)]
        brute = VIOL if all(allv) else (PASS if not any(allv) else INS)
        aggs.add("C-rec", "A4", "comb", "any", truth, two, w)
        oracle["comb_two_point_vs_brute"][two == brute] += 1
        oracle["comb_nodes"] += 1
        oracle["comb_viol"] += truth == "viol"
    return ep_oracle


def run(seed):
    inst = md.make(seed, 3, 2)
    if inst is None:
        return None
    x = inst["x"]
    T = inst["T"]
    out = {"seed": seed, "res": {}}
    for tau in D.TAUS:
        if any(D.AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue
        rt = {}
        for arm in ARMS:
            ctx = D.Ctx(inst, tau, [0] * D.H, FLAGS.get(arm, ()))
            rctx = {v: D.Ctx(inst, tau, [0] * D.H, FLAGS.get(v, ())) for v in {arm, SWAP.get(arm, arm)}}
            aggs = Agg()
            oracle = {"excess": [], "comb_two_point_vs_brute": {True: 0, False: 0}, "comb_nodes": 0, "comb_viol": 0,
                      "a0_a1_disagree": 0}
            timing = {k: 0.0 for k in ("oracle_ms", "A0_ms", "A1_ms", "A4_ms", "A4_replay_build_ms")}
            per_ep = []
            for e in range(D.E):
                srng = random.Random(f"dual/seq/{seed}/{e}")
                seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(D.H)]
                per_ep.append(episode(ctx, rctx, arm, x, seq, aggs, oracle, timing,
                                      f"ev1/rec/20261203/{seed}/{tau}/{arm}/{e}"))
            oracle["comb_two_point_vs_brute"] = {str(k): v for k, v in oracle["comb_two_point_vs_brute"].items()}
            rt[arm] = {"agg": aggs.rows(), "oracle": oracle, "per_episode_oracle": per_ep, "timing_ms": timing}
        out["res"][str(tau)] = rt
    return out if out["res"] else None


def _run(seed):
    try:
        return run(seed)
    except Exception as e:  # recorded, never silently dropped
        import traceback
        return {"seed": seed, "error": repr(e), "tb": traceback.format_exc()}


def main(stage, procs=8):
    OUT.mkdir(parents=True, exist_ok=True)
    seeds = {"dry": range(300000, 300020), "main": range(200000, 200400)}[stage]
    with Pool(procs) as pool:
        rows = [r for r in pool.imap_unordered(_run, list(seeds), chunksize=1) if r]
    with gzip.open(OUT / f"ev1_{stage}.json.gz", "wt") as h:
        json.dump(rows, h)
    print(stage, len(rows), "errors", sum("error" in r for r in rows))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8)
