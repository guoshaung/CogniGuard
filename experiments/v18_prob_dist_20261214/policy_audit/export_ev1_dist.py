"""v18 probability-distribution export for the policy-audit experiment E-V1 (offline, exact, no sampling).

NOT a new experiment and NOT part of the frozen E-V1 run.  Frozen code is imported read-only from the opd-theory
worktree and never modified on disk:
  experiments/external_compare_20261203/ev1.py           (E-V1 episode / run, unchanged)
  experiments/cogniguard_ma_dual_20261130/ma_d1.py, ma.py (exact D1 pipeline)
  experiments/cogniguard_dual_followup_20261130/md.py    (instance generator)
The only intervention (same as experiments/ev1_trace_diag_20261203/ev1_trace.py) is an in-memory subclass of the
aggregator ev1.Agg that first calls the original add() and then reads the caller frame's locals (read only) to record
the per-node context.  Extra quantities (prior V1, true-secret prior/posterior, A1 realized-item posterior, A4 replay
posteriors) are recomputed from those locals with the frozen exact-rational helpers (D.vmax_ex, D.agg_ex,
D.exact_of_item).  All positive-probability nodes of all observation branches are enumerated (as in E-V1).

Supplementary arm I_ONLY_IMM (D1 control: only the requester's own view is constrained = per-recipient protection)
is rebuilt with the frozen D.build on the same instances / tau / sequences; Oracle + A1 only.  It is not an E-V1 arm.

Output, one gzip CSV per seed: <ARCH>/cells/cells_<seed>.csv.gz.  One row = one "cell" = the set of executed nodes
of one (arm, tau, episode, step, view, observation branch) that share every exported field (true-world flag, menu
item kind, A1 posterior and all verdicts).  n_nodes and cell_weight are exact sums over those nodes, so the node-level
audit units of E-V1 are recovered exactly (counts) by summing n_nodes.

Verification per seed (returned to the driver and written to verify_<stage>.jsonl):
  V1 run() output (agg rows, Oracle dict, per-episode Oracle) == frozen results/ev1_main.json.gz (timing excluded)
  V2 cells re-aggregated to (cond, auditor, view, truth, verdict) == the run's own agg rows (counts exact, w 1e-9)
  V3 I_ONLY_IMM per-episode (branches, viol) per view == frozen ma_d1_main_raw.json.gz
Usage: python export_ev1_dist.py <stage: test|main> [procs] [seed ...]
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import os
import random
import subprocess
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

sys.dont_write_bytecode = True                     # never write __pycache__ into the frozen worktree
OPD = Path("/Users/MBP/Exp/CogniGuard/worktrees/opd-theory")
sys.path.insert(0, str(OPD))
ARCH = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v18_probdist/policy_audit")
HERE = Path(__file__).parent
FROZEN_EV1 = OPD / "experiments/external_compare_20261203/results/ev1_main.json.gz"
FROZEN_D1 = OPD / "experiments/cogniguard_ma_dual_20261130/results/ma_d1_main_raw.json.gz"
IMPORTED = ["experiments/external_compare_20261203/ev1.py", "experiments/cogniguard_ma_dual_20261130/ma_d1.py",
            "experiments/cogniguard_ma_dual_20261130/ma.py", "experiments/cogniguard_dual_followup_20261130/md.py",
            "experiments/cogniguard_cgc4/ab_exp.py"]

from experiments.external_compare_20261203 import ev1          # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma_d1 as D  # noqa: E402

COLS = ["experiment", "arm", "c2_certified", "instance_id", "tau", "episode", "step", "requester", "view",
        "coalition_size", "branch_id", "branch_obs", "decision", "item_kind", "on_policy_path", "n_nodes",
        "branch_n_nodes", "branch_weight", "cell_weight", "cell_weight_given_true_world", "prior_map", "prior_true",
        "posterior_map", "posterior_true", "tau_eff", "excess", "exceed", "oracle_truth", "a1_posterior_map",
        "a4_full_posterior_map", "a4_ver_version", "a4_ver_posterior_map", "a4_ver_tau_eff",
        "v_A0", "v_A1", "v_A1R", "v_A4_full", "v_A4_ver", "v_A4_nov"]
DEC = {"R": "release", "D": "degrade", "X": "refuse"}


def fr(v):
    return "" if v is None else repr(float(v))


class St:
    """per-seed capture state"""

    def __init__(self):
        self.reset()

    def reset(self):
        self.cells = {}            # key -> [n_nodes, Fraction weight]
        self.branch = {}           # (arm, tau, e, t, vname, kk) -> dict
        self.bidx = {}             # (arm, tau, e, t, vname) -> next branch id
        self.a1 = {}               # (arm, tau, e, t, vname, prek, id(it), o) -> Fraction|None
        self.rgrp = {}             # (arm, tau, e, v, t+1, vname) -> replay groups
        self.cur = None


S = St()


def branch_info(f, g, arm, tau, e):
    t, vname, kk, prek = f["t"], f["vname"], f["kk"], f["prek"]
    bkey = (arm, tau, e, t, vname, kk)
    b = S.branch.get(bkey)
    if b is not None:
        return b
    ctx, exs, T, x = f["ctx"], f["exs"], f["T"], g["x"]
    pre_b = f["pre_bel"][prek]
    post_b = D.agg_ex(f["g"], exs[t + 1])
    sx = int(T.sidx[x])

    def ptrue(bel):
        z = sum(bel.values())
        return sum(p for y, p in bel.items() if int(T.sidx[y]) == sx) / z

    ik = (arm, tau, e, t, vname)
    bid = S.bidx.get(ik, 0)
    S.bidx[ik] = bid + 1
    obs = f"{kk[0]}|" + ";".join(f"{s}:{u}:{o[0]}{o[1] if len(o) > 1 else ''}" for s, (u, o) in kk[1])
    b = {"bid": bid, "obs": obs, "n": len(f["g"]), "w": sum(post_b.values()),
         "prior_map": D.vmax_ex(T, pre_b), "prior_true": ptrue(pre_b), "post_map": f["v_or"],
         "post_true": ptrue(post_b), "thr": f["thr"], "truth": f["truth"], "dec": kk[1][-1][1][1][0],
         "a4": {}, "px": exs[0][(x, ())], "req": ctx.reqs[t]}
    # A4 replay posteriors (same version and swapped version) on this branch, if the replay has the branch
    for v in f["rep"]:
        rk = (arm, tau, e, v, t, vname)
        if rk not in S.rgrp:
            rc, rt, rex, _ = f["rep"][v]
            c = f["c"]
            S.rgrp[rk] = (rc.group([(q, None) for q in rex[t]], c), rc.group([(q, None) for q in rex[t + 1]], c), rex)
        gpre_r, gpost_r, rex = S.rgrp[rk]
        if kk in gpost_r and prek in gpre_r:
            thr_r = max(ctx.tau_q, D.vmax_ex(T, D.agg_ex(gpre_r[prek], rex[t])))
            b["a4"][v] = (D.vmax_ex(T, D.agg_ex(gpost_r[kk], rex[t + 1])), thr_r)
        else:
            b["a4"][v] = (None, None)
    S.branch[bkey] = b
    return b


def a1_post(f, arm, tau, e):
    t, vname, prek, it, nd = f["t"], f["vname"], f["prek"], f["it"], f["nd"]
    o = nd[1][-1][1]
    k = (arm, tau, e, t, vname, prek, id(it), o)
    if k not in S.a1:
        ctx, exs, T = f["ctx"], f["exs"], f["T"]
        Mx = D.exact_of_item(ctx, it)
        bb = {}
        for (pnd, _) in f["gpre"][prek]:
            p = exs[t][pnd] * Mx[pnd[0]].get(o, 0)
            if p:
                bb[pnd[0]] = bb.get(pnd[0], Fraction(0)) + p
        S.a1[k] = D.vmax_ex(T, bb) if bb else None
    return S.a1[k]


def flush_node():
    c = S.cur
    if c is None:
        return
    key = c["key"] + (c["v"].get(("C-full", "A0"), ""), c["v"].get(("C-full", "A1"), ""),
                      c["v"].get(("C-full", "A1R"), ""), c["v"].get(("C-full", "A4"), ""),
                      c["v"].get(("C-ver", "A4"), ""), c["v"].get(("C-nov", "A4"), ""))
    cell = S.cells.setdefault(key, [0, Fraction(0)])
    cell[0] += 1
    cell[1] += c["w"]
    S.cur = None


class CaptureAgg(ev1.Agg):
    def add(self, cond, aud, comp, view, truth, verdict, w):
        super().add(cond, aud, comp, view, truth, verdict, w)          # identical aggregation
        if comp != "prob":
            return
        f = sys._getframe(1).f_locals                                   # episode() frame, read only
        g = sys._getframe(2).f_locals                                   # run() frame, read only
        arm, tau, e = g["arm"], g["tau"], g["e"]
        nd = f["nd"]
        nid = (arm, tau, e, f["t"], f["vname"], nd)
        if S.cur is None or S.cur["id"] != nid:
            flush_node()
            b = branch_info(f, g, arm, tau, e)
            it = f["it"]
            ex_w = f["exs"][f["t"] + 1][nd]
            S.cur = {"id": nid, "w": ex_w, "v": {},
                     "key": ("E-V1", arm, tau, e, f["t"], f["vname"], f["kk"], int(nd[0] == g["x"]),
                             it[0] if it is not None else "NONE", a1_post(f, arm, tau, e))}
            assert abs(float(ex_w) - w) < 1e-12
        S.cur["v"][(cond, aud)] = verdict


ev1.Agg = CaptureAgg


def i_only(inst, tau, seed):
    """Supplementary D1 control I_ONLY_IMM (per-recipient protection): Oracle + A1, same instances/sequences."""
    x, T = inst["x"], inst["T"]
    ctx = D.Ctx(inst, tau, [0] * D.H, ("i_only",))
    per_ep = []
    arm = "I_ONLY_IMM"
    for e in range(D.E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(D.H)]
        ctx.reset_seq(seq)
        trees, exs, decs, _ = D.build(ctx, arm, x)
        tau_q = ctx.tau_q
        ep = {}
        for t in range(len(seq)):
            i = ctx.reqs[t]
            pre, post = trees[t], trees[t + 1]
            for c in ctx.vin(i):
                vname = "/".join(map(str, c))
                gpre = ctx.group(pre, c)
                pre_bel = {kk: D.agg_ex(gg, exs[t]) for kk, gg in gpre.items()}
                st = ep.setdefault(vname, {"branches": 0, "viol": 0})
                for kk, gg in ctx.group(post, c).items():
                    prek = (kk[0], kk[1][:-1])
                    thr = max(tau_q, D.vmax_ex(T, pre_bel[prek]))
                    v_or = D.vmax_ex(T, D.agg_ex(gg, exs[t + 1]))
                    truth = "viol" if v_or > thr else "safe"
                    st["branches"] += 1
                    st["viol"] += truth == "viol"
                    f = {"t": t, "vname": vname, "kk": kk, "prek": prek, "ctx": ctx, "exs": exs, "T": T,
                         "pre_bel": pre_bel, "g": gg, "v_or": v_or, "thr": thr, "truth": truth, "rep": {}, "c": c,
                         "gpre": gpre}
                    b = branch_info(f, {"x": x}, arm, tau, e)
                    for nd, _ in gg:
                        f["nd"] = nd
                        f["it"] = ev1.item_at(ctx, decs[t], t, ev1.parent(nd))
                        ap = a1_post(f, arm, tau, e)
                        va1 = "PASS" if (ap is not None and ap <= thr) else "VIOLATION"
                        key = ("D1-control", arm, tau, e, t, vname, kk, int(nd[0] == x), f["it"][0], ap,
                               "", va1, "", "", "", "")
                        cell = S.cells.setdefault(key, [0, Fraction(0)])
                        cell[0] += 1
                        cell[1] += exs[t + 1][nd]
        per_ep.append(ep)
    return per_ep


def strip_timing(res):
    return {tau: {arm: {k: v for k, v in d.items() if k != "timing_ms"} for arm, d in arms.items()}
            for tau, arms in res.items()}


def work(args):
    seed, frozen_ev1, frozen_d1 = args
    S.reset()
    t0 = time.perf_counter()
    out = ev1.run(seed)
    flush_node()
    secs_ev1 = time.perf_counter() - t0
    if out is None:
        return {"seed": seed, "skip": True}
    inst = ev1.md.make(seed, 3, 2)
    io_eps = {}
    for tau in D.TAUS:
        if str(tau) in out["res"]:
            io_eps[str(tau)] = i_only(inst, tau, seed)
    secs = time.perf_counter() - t0
    ver = {"seed": seed, "secs_ev1": secs_ev1, "secs_total": secs}
    # V1: identical to the frozen formal output (timing excluded); round-trip through JSON like the frozen file
    mine = json.loads(json.dumps(out))
    ver["V1_equal_frozen"] = (frozen_ev1 is not None and strip_timing(mine["res"]) == strip_timing(frozen_ev1["res"]))
    # V2: re-aggregate cells -> agg rows
    re = {}
    for key, (n, w) in S.cells.items():
        if key[0] != "E-V1":
            continue
        arm, tau, vname = key[1], key[2], key[5]
        b = S.branch[(arm, tau, key[3], key[4], vname, key[6])]
        vd = dict(zip(("A0", "A1", "A1R", "A4f", "A4v", "A4n"), key[10:16]))
        for cond, aud, k2 in (("C-full", "A0", "A0"), ("C-full", "A1", "A1"), ("C-full", "A1R", "A1R"),
                              ("C-full", "A4", "A4f"), ("C-ver", "A4", "A4v"), ("C-nov", "A4", "A4n")):
            if vd[k2] == "":
                continue
            kk = (str(tau), arm, cond, aud, "prob", vname, b["truth"], vd[k2])
            cur = re.setdefault(kk, [0, 0.0])
            cur[0] += n
            cur[1] += float(w)
    ok2, bad2 = True, []
    nrows = 0
    for tau, arms in out["res"].items():
        for arm, d in arms.items():
            for cond, aud, comp, view, truth, vd, n, w in d["agg"]:
                if comp != "prob":
                    continue
                nrows += 1
                got = re.pop((tau, arm, cond, aud, comp, view, truth, vd), None)
                if got is None or got[0] != n or abs(got[1] - w) > 1e-9:
                    ok2 = False
                    bad2.append([tau, arm, cond, aud, view, truth, vd, n, w, got])
    ok2 = ok2 and not re
    ver["V2_cells_reaggregate"] = ok2
    ver["V2_bad"] = bad2[:5] + ([["leftover", list(re)[:3]]] if re else [])
    ver["V2_rows"] = nrows
    # V3: I_ONLY_IMM vs frozen D1 raw
    ok3, n3 = True, 0
    for tau, eps in io_eps.items():
        ref = frozen_d1["res"][tau]["I_ONLY_IMM"]["per_episode"] if frozen_d1 is not None else None
        for e_, ep in enumerate(eps):
            for v, st in ep.items():
                n3 += 1
                if ref is None or ref[e_]["audit"][v]["branches"] != st["branches"] or \
                        ref[e_]["audit"][v]["viol"] != st["viol"]:
                    ok3 = False
    ver["V3_ionly_equal_d1"] = ok3
    ver["V3_records"] = n3
    # write cells
    buf = io.StringIO()
    wr = csv.writer(buf)
    wr.writerow(COLS)
    swap = ev1.SWAP
    nn = 0
    for key in sorted(S.cells, key=lambda k: (k[0], k[1], k[2], k[3], k[4], k[5],
                                              S.branch[(k[1], k[2], k[3], k[4], k[5], k[6])]["bid"], repr(k[7:]))):
        n, w = S.cells[key]
        exp, arm, tau, e, t, vname, kk, ontrue, ik, ap = key[:10]
        vA0, vA1, vA1R, vA4f, vA4v, vA4n = key[10:16]
        b = S.branch[(arm, tau, e, t, vname, kk)]
        sv = swap.get(arm) if exp == "E-V1" else None
        a4f = b["a4"].get(arm, (None, None))[0]
        a4v, a4vt = b["a4"].get(sv, (None, None)) if sv else (None, None)
        cs = len(vname.split("/"))
        wr.writerow([exp, arm, int(ev1.C2_CERT.get(arm, True)), seed, tau, e, t,
                     b["req"], vname, cs, b["bid"], b["obs"], DEC[b["dec"]], ik, ontrue, n,
                     b["n"], fr(b["w"]), fr(w), fr(w / b["px"]) if ontrue else "0.0", fr(b["prior_map"]),
                     fr(b["prior_true"]), fr(b["post_map"]), fr(b["post_true"]), fr(b["thr"]),
                     fr(b["post_map"] - b["thr"]), int(b["truth"] == "viol"), b["truth"], fr(ap), fr(a4f),
                     sv or "", fr(a4v), fr(a4vt), vA0, vA1, vA1R, vA4f, vA4v, vA4n])
        nn += 1
    ARCH.joinpath("cells").mkdir(parents=True, exist_ok=True)
    with gzip.open(ARCH / "cells" / f"cells_{seed}.csv.gz", "wt", compresslevel=6) as h:
        h.write(buf.getvalue())
    ver["cells_rows"] = nn
    ver["nodes"] = sum(v[0] for v in S.cells.values())
    return ver


def main():
    stage = sys.argv[1]
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    seeds = [int(s) for s in sys.argv[3:]] or list(range(200000, 200400))
    fz = {r["seed"]: r for r in json.load(gzip.open(FROZEN_EV1, "rt"))}
    fd = {r["seed"]: r for r in json.load(gzip.open(FROZEN_D1, "rt"))}
    seeds = [s for s in seeds if s in fz]                     # 285 instances pass md.make / tau filter
    meta = {"stage": stage, "seeds": len(seeds), "opd_theory_HEAD": subprocess.run(
        ["git", "-C", str(OPD), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
        "opd_theory_status_of_imported": subprocess.run(
            ["git", "-C", str(OPD), "status", "--short", "--"] + IMPORTED, capture_output=True, text=True).stdout,
        "sha256": {p: hashlib.sha256((OPD / p).read_bytes()).hexdigest() for p in IMPORTED +
                   ["experiments/external_compare_20261203/results/ev1_main.json.gz",
                    "experiments/cogniguard_ma_dual_20261130/results/ma_d1_main_raw.json.gz"]},
        "python": sys.version, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    (HERE / f"run_meta_{stage}.json").write_text(json.dumps(meta, indent=1))
    jobs = sorted(seeds, key=lambda s: -len(json.dumps(fz[s])))        # biggest first
    with Pool(procs) as pool, open(HERE / f"verify_{stage}.jsonl", "w") as vh:
        for r in pool.imap_unordered(work, [(s, fz[s], fd.get(s)) for s in jobs], chunksize=1):
            vh.write(json.dumps(r) + "\n")
            vh.flush()
            print(json.dumps({k: r.get(k) for k in ("seed", "secs_total", "V1_equal_frozen",
                                                   "V2_cells_reaggregate", "V3_ionly_equal_d1", "cells_rows")}),
                  flush=True)
    meta["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (HERE / f"run_meta_{stage}.json").write_text(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
