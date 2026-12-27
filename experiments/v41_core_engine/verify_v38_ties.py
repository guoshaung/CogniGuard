"""Audit V38 seed 738000 CG-C old-vs-new at every corresponding information set.

Uses the newly saved old V38 decisions/tree (frozen reference) and the V41 certified run.
Classifies differences as tie-optimal action changes vs any value/state disagreement.
"""
from __future__ import annotations

import json
import pickle
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from experiments.v41_core_engine.engine.adapters import load_snapshot
from experiments.v41_core_engine.engine.engine import Engine, Policy, Config, ORDER

HERE = Path(__file__).resolve().parent
SNAP = HERE / "snapshots/v38_738000_3-4.pkl"
OLD = HERE / "results/old_v38_738000.pkl"
OUT = HERE / "results/v38_tie_audit.json"


def dict_world(trees_t):
    d = defaultdict(F)
    for (y, h), w in trees_t.items():
        d[y] += w
    return dict(d)


def group_old(inst, tree, r):
    g = defaultdict(dict)
    for (y, h), w in tree.items():
        if w:
            g[inst.view_key((r,), y, h)][(y, h)] = w
    return g


def group_decisions(dec_rows, old_groups):
    """Alignment of old stripped decision rows (t,kind,oi,value,mass) by sorted group order."""
    out = {}
    for t, gr in old_groups.items():
        recs = [d for d in dec_rows if int(d["t"]) == t]
        keys = sorted(gr, key=repr)
        if len(recs) != len(keys):
            out[t] = {}
            continue
        out[t] = {k: d for k, d in zip(keys, recs)}
    return out


def main():
    snap = load_snapshot(SNAP)
    old = pickle.load(OLD.open("rb"))
    old_trees = old["trees"]
    old_dec_rows = old["dec"]
    # new reference run
    eng = Engine(snap, Policy("C", F(3, 4), F(3), True, None, True),
                 Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified"))
    new = eng.run()
    new_trees = new["trees"]
    new_dec = new["decisions"]
    new_by_tk = {(d["t"], d["key"]): d for d in new_dec}
    H = len(snap.types)
    results = []
    summary = defaultdict(int)
    for t in range(H):
        r = snap.types[t][0]
        og = group_old(snap, old_trees[t], r)
        ng = group_old(snap, new_trees[t], r)
        od = group_decisions(old_dec_rows, {t: og}).get(t, {})
        keys = sorted(set(og) | set(ng), key=repr)
        for k in keys:
            in_old, in_new = k in og, k in ng
            ow = dict_world(og[k]) if in_old else None
            nw = dict_world(ng[k]) if in_new else None
            same_state = (in_old and in_new and ow == nw)
            rec = {"t": t, "in_old": in_old, "in_new": in_new, "same_world_weights": same_state,
                   "old_worlds": len(ow) if ow is not None else None,
                   "new_worlds": len(nw) if nw is not None else None}
            if same_state:
                summary["common_same_state"] += 1
                odr = od.get(k)
                ndr = new_by_tk.get((t, k))
                if odr is not None and ndr is not None:
                    rec.update(old_kind=odr.get("kind"), old_oi=odr.get("oi"),
                               old_value=str(odr.get("value")), new_kind=ndr["kind"],
                               new_oi=ndr["oi"], new_value=str(ndr["value"]))
                    same_action = (odr.get("kind") == ndr["kind"] and odr.get("oi") == ndr["oi"])
                    same_value = (F(odr.get("value")) == F(ndr["value"]))
                    rec["same_action"] = same_action
                    rec["same_value"] = same_value
                    summary["same_action" if same_action else "different_action"] += 1
                    summary["same_value" if same_value else "value_mismatch"] += 1
                    # Independent V41 menu at the old state (old G mapped to same worlds/hist)
                    if not same_action:
                        # recompute menu top value at this exact info set with V41
                        it = min(eng.menu(og[k], t), key=lambda it: (-it[3], ORDER[it[0]], it[1]))
                        rec["recomputed_new_top"] = str(it[3])
                        rec["old_optimal_under_new"] = (F(odr.get("value")) == it[3])
                        rec["new_optimal_under_new"] = (F(ndr["value"]) == it[3])
                        summary["different_action_old_optimal"] += int(rec["old_optimal_under_new"])
                        summary["different_action_new_optimal"] += int(rec["new_optimal_under_new"])
            else:
                if in_old and in_new:
                    summary["common_key_diff_weights"] += 1
                elif in_old:
                    summary["old_only"] += 1
                else:
                    summary["new_only"] += 1
            results.append(rec)
    out = {
        "seed": 738000, "tau": "3/4",
        "old": {"U_mean": str(old["rec"].get("U_b")), "nodes": len(old_trees[-1]),
                "decisions": len(old_dec_rows), "tree_sizes": [len(t) for t in old_trees]},
        "new": {"U_mean": str(new["U_mean"]), "nodes": new["nodes"],
                "decisions": len(new_dec), "tree_sizes": [len(t) for t in new_trees]},
        "summary": dict(summary), "rows": results,
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1, ensure_ascii=False))
    # concise mismatch table
    mism = [r for r in results if r.get("same_action") is False]
    print("action mismatches on same state:", len(mism))
    for r in mism[:20]:
        print(r)


if __name__ == "__main__":
    main()
