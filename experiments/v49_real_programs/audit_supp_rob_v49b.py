"""V49B supplementary checks on SAVED results only (report correction round; no rerun, no model calls).

(1) Robust mode, every candidate prior: for each formal unit, the saved R-CG-C[K=5,r=1/10] trees are reweighted from
    the reference prior to each of the K = 5 candidate priors (the reference and the 4 shrunk bootstrap priors,
    regenerated with the frozen deterministic `run_v49.candidates`), and audited with the frozen V43 audit
    (asset cap C(3/4,3) over coalition views, privacy step bound).  Reports units with any excess and the maximum.
(3) Asset-cap excess magnitudes: average probability (leaf mass) of trajectories whose worst asset excess is > delta,
    delta in {0, 0.01, 0.05, 0.10, 0.25}, test view, tau_P = 3/4, for CG-C, V41-CG-C, R-CG-C and J2|IMM; margin
    stratum and all strata.  Same frozen V43 audit rule (the rule behind prior_shift.csv's cap_mass_gt_*), with its
    delta list extended in memory only.
Also: share of units with joint_mass_gt_0 > 0 (test audit) for V41-CG-C and R-CG-C, recomputed from the saved rows.
Usage: audit_supp_rob_v49b.py <out.json> [workers]
"""
from __future__ import annotations

import gzip
import json
import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]
RUN = Path(os.environ["V49_RUN_DIR"]).expanduser()
ROB = "R-CG-C[K=5,r=1/10]"
D3 = (F(0), F(1, 100), F(5, 100), F(1, 10), F(1, 4))


def load_rows():
    rows = {}
    for f in sorted((RUN / "formal").glob("rows_w*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if not r.get("error"):
                rows[(r["q"], r["seed"], r["tau"])] = r
    return rows


def pk_path(q, i, tag, tv):
    return RUN / f"trees_tau_{tag.replace('/', '-')}" / "v49b-formal" / "trees" / \
        f"q{q}_{i}_{str(F(tv)).replace('/', '-')}.pkl.gz"


def fl(x):
    return None if x is None else float(x)


def work(key):
    q, i, tag, tv, stratum = key
    import run_v49 as R1
    import gen_v49 as GV
    from experiments.v41_core_engine.engine.adapters import snapshot_from_old
    from experiments.v43_robust_prior import robust as RB
    tau = F(tv)
    inst, a, dr, worlds = GV.instance(q, i, layer="v49b-formal", tau=tau)
    snap = snapshot_from_old(inst, name=f"v49/v49b-formal/{q}/{i}/{tau}")
    n = len(snap.prior)
    ref_cls, _ = R1.class_dist(a, dr, "train")
    refv = R1.vec(n, worlds, ref_cls)
    _, cl = R1.candidates(a, dr, worlds, 5, F(1, 10), q, i)
    cands = [refv] + [R1.vec(n, worlds, c) for c in cl]
    with gzip.open(pk_path(q, i, tag, tv), "rb") as g:
        d = pickle.load(g)
    out = {"unit": [q, i, tag], "stratum": stratum, "cand": []}
    rt = d["trees"][ROB]
    for j, c in enumerate(cands):
        res = RB.audit(replace(snap, prior=c), RB.reweight(rt, refv, c), RB.CG)
        out["cand"].append({"j": j, "cap_max_excess": fl(res.get("cap_max_excess")),
                            "priv_max_excess": fl(res.get("priv_max_excess")),
                            "joint_mass_gt_0": fl(res.get("joint_mass_gt_0.0", res.get("joint_mass_gt_0")))})
    if tag == "3/4" and d.get("test_prior") is not None:
        RB.DELTAS = D3                                   # in-memory only: extra thresholds for item (3)
        qt = d["test_prior"]
        qv = tuple(qt[y] for y in range(n))
        out["asset"] = {}
        for arm in ("CG-C", "V41-CG-C", ROB, "J2|IMM"):
            tr = d["trees"][arm]
            base = refv if arm in ("V41-CG-C", ROB) else tuple(d["prior"][y] for y in range(n))
            res = RB.audit(replace(snap, prior=qv), RB.reweight(tr, base, qv), RB.CG)
            out["asset"][arm] = {str(x): fl(res.get(f"cap_mass_gt_{float(x)}")) for x in D3}
    return out


def main():
    outp = Path(sys.argv[1])
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    rows = load_rows()
    keys = [(q, i, tag, r["tau_value"], r["stratum"]) for (q, i, tag), r in sorted(rows.items(), key=str)]
    share = {}
    for arm in ("V41-CG-C", ROB):
        for s in ("margin", "all"):
            sel = [r for r in rows.values() if r["tau"] == "3/4" and (s == "all" or r["stratum"] == s)
                   and r["arms"][arm].get("audit_test")]
            share[f"{arm}|{s}"] = {"n": len(sel), "units_joint_mass_gt_0": sum(
                r["arms"][arm]["audit_test"]["joint_mass_gt_0.0"] > 0 for r in sel)}
    res = []
    with ProcessPoolExecutor(workers) as ex:
        for k, o in enumerate(ex.map(work, keys, chunksize=4)):
            res.append(o)
            if k % 60 == 0:
                print(k, flush=True)
    viol = [o for o in res if any((c["cap_max_excess"] or 0) > 0 or (c["priv_max_excess"] or 0) > 0
                                  or (c["joint_mass_gt_0"] or 0) > 0 for c in o["cand"])]
    mx_cap = max((c["cap_max_excess"] or 0) for o in res for c in o["cand"])
    mx_priv = max((c["priv_max_excess"] or 0) for o in res for c in o["cand"])
    asset = {}
    for s in ("margin", "all"):
        for arm in ("CG-C", "V41-CG-C", ROB, "J2|IMM"):
            vals = [o["asset"][arm] for o in res if "asset" in o and (s == "all" or o["stratum"] == s)]
            asset[f"{arm}|{s}"] = {"n": len(vals), **{f"cap_mass_gt_{float(x):g}": sum(v[str(x)] for v in vals) /
                                                      len(vals) for x in D3}}
    rep = {"robust_all_candidates": {"n_units": len(res), "n_priors_per_unit": 5,
                                     "units_with_any_excess": len(viol),
                                     "violating_units": [o["unit"] for o in viol],
                                     "max_cap_excess": mx_cap, "max_priv_excess": mx_priv},
           "asset_excess_test_tau_3_4": asset, "unit_share_joint_mass_gt_0_test_tau_3_4": share,
           "per_unit": res}
    outp.write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "per_unit"}, indent=1))


if __name__ == "__main__":
    main()
