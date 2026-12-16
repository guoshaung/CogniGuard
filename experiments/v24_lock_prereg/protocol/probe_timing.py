"""Timing probes for PROTOCOL_DRAFT.md (KM-v1 semantics, DEV seeds only; no formal seeds, no result is used for any
decision other than run-time extrapolation).  Read-only imports of frozen code.

  python -m experiments.v24_lock_prereg.protocol.probe_timing ds   [n_seeds]   # DS single-agent, dry seeds 300000..
  python -m experiments.v24_lock_prereg.protocol.probe_timing kopd [n_seeds]   # K-OPD (opd-theory worktree), dry seeds
  python -m experiments.v24_lock_prereg.protocol.probe_timing edu  [n_seeds]   # EDU, dev seeds 900000..

Single process, CPU seconds via time.process_time (wall also recorded); per-call budget guards keep it at minutes.
Output: probe_<kind>.json next to this file.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEV_DS = range(300000, 300020)          # frozen dry-run seeds of dual / ma (already used, never formal)
DEV_EDU = range(900000, 900030)         # EDU dev seeds (already used, never formal)


def clock():
    return time.process_time(), time.perf_counter()


def since(t):
    c, w = clock()
    return round(c - t[0], 4), round(w - t[1], 4)


def probe_ds(n):
    from experiments.cogniguard_cgc4 import ab_exp as AB
    from experiments.cogniguard_dual_20261129 import dual as D
    from experiments.v23_core_question.optimal import opt_core as O
    from experiments.v23_core_question.optimal import run_ds as R
    rows = []
    for seed in list(DEV_DS)[:n]:
        g = D.make(seed)
        if g is None:
            continue
        T, x, pi, types, q, W, held0 = g
        for tau in D.TAUS:
            if AB.vmax(T, pi) > tau - 1e-9:
                continue
            r = {"seed": seed, "tau": tau, "n_worlds": len(pi)}
            t = clock()
            M = O.Model(seed, tau)
            r["model_s"] = since(t)
            r["n_classes"] = M.n
            r["size"] = {"H2": R.count(M, H=2), "H3": R.count(M, H=3),
                         "H5seq_max": max(R.count(M, seq=s) for s in set(R.seqs_of(seed, M.q)))}
            for H, cap in ((2, 20_000), (3, 30_000)):
                key = f"H{H}"
                if r["size"][key] > cap:
                    r[key] = "skipped (size)"
                    continue
                t = clock()
                tr = O.Tree(M, H=H)
                cert = tr.certify()
                r[key] = {"nvar": tr.nvar, "lp_certify_s": since(t), "U_ub": float(cert["ub_exact"])}
                for arm in ("IMMEDIATE", "OPD_UNI", "OPT_MENU"):
                    t = clock()
                    vb, _ = O.controller_values(seed, tau, arm, seq=None, H=H)
                    r[key][arm] = {"s": since(t), "bayes": float(vb)}
            # one fixed H = 5 sequence (the first frozen episode), only if small
            s0 = R.seqs_of(seed, M.q)[0]
            if R.count(M, seq=s0) <= 20_000:
                t = clock()
                tr = O.Tree(M, seq=list(s0))
                tr.certify()
                r["H5seq0"] = {"nvar": tr.nvar, "lp_certify_s": since(t)}
            rows.append(r)
            print(json.dumps({k: r[k] for k in ("seed", "tau", "size")}), flush=True)
    return rows


def probe_kopd(n):
    p = Path("/Users/MBP/Exp/CogniGuard/worktrees/opd-theory/experiments/opd_vfa_20261203/kopd.py")
    spec = importlib.util.spec_from_file_location("kopd_ro", p)
    K = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(K)
    rows = []
    for seed in list(DEV_DS)[:n]:
        t = clock()
        out = K.run(seed)
        c, w = since(t)
        nunits = len(out["res"]) if out else 0
        rows.append({"seed": seed, "units": nunits, "cpu_s": c, "wall_s": w})
        print(rows[-1], flush=True)
    return rows


def probe_edu(n):
    from experiments.v21_edu_p1 import edu_assets as EA
    from experiments.v21_edu_p1 import run_edu as RE
    rows = []
    for seed in list(DEV_EDU)[:n]:
        for scn in EA.SCENARIOS:
            inst = EA.make_instance(scn, seed)
            taus = [t for t in RE.TAUS if RE.initial_ok(inst, t)]
            for tau in taus:
                r = {"scenario": scn, "seed": seed, "tau": tau, "meta": {k: inst["meta"].get(k) for k in
                                                                          ("N", "k", "n_worlds") if k in inst["meta"]}}
                for arm in ("IMM", "OPD", "SEQ_CP"):
                    t = clock()
                    a, _ = RE.one(inst, tau, arm, False)
                    r[arm] = {"s": since(t), "nodes": a.get("tree_nodes")}
                rows.append(r)
        print(seed, flush=True)
    return rows


if __name__ == "__main__":
    kind = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    t = clock()
    rows = {"ds": probe_ds, "kopd": probe_kopd, "edu": probe_edu}[kind](n)
    meta = {"kind": kind, "n": n, "total": since(t), "loadavg_end": os.getloadavg(), "rows": rows}
    (HERE / f"probe_{kind}.json").write_text(json.dumps(meta, indent=1, default=str))
    print("TOTAL", meta["total"], "load", meta["loadavg_end"])
