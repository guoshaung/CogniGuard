"""Paired V38 seed 738000 audit: single-step optimality of old and new decisions at every state.

- old decisions (frozen V38 run) are checked with the new exact engine menu on the old state G;
- new decisions (V41 certified CG-C) are checked with the frozen old engine menu on the new state G;
- exact identical G states are compared action/value; equal value + different action means tie, not solver error.
"""
from __future__ import annotations

import json
import pickle
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

V38 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v38-edu-mas/experiments/v38_edu_mas")
V41 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine")
HERE = Path(__file__).resolve().parent
OLD = HERE / "results/old_v38_738000.pkl"
SNAP = HERE / "snapshots/v38_738000_3-4.pkl"
OUT = HERE / "results/v38_pairwise_audit.json"
SUMMARY = HERE / "results/v38_pairwise_summary.json"

sys.path.insert(0, str(V38))
import edu_case as C  # noqa: E402
import run_offline as R  # noqa: E402
import algos_fast as FA  # noqa: E402
from fengine import ORDER as OLD_ORDER, XOUT  # noqa: E402

sys.path.insert(0, str(V41))
from experiments.v41_core_engine.engine.adapters import load_snapshot  # noqa: E402
from experiments.v41_core_engine.engine.engine import Engine, Policy, Config, ORDER as NEW_ORDER  # noqa: E402


def build_old_decisions(snap, old):
    trees = old["trees"]; dec_rows = old["dec"]
    out = []
    for t in range(len(snap.types)):
        r = snap.types[t][0]
        gr = defaultdict(dict)
        for (y, h), w in trees[t].items():
            if w:
                gr[snap.view_key((r,), y, h)][(y, h)] = w
        recs = [d for d in dec_rows if int(d["t"]) == t]
        keys = sorted(gr, key=repr)
        if len(recs) == len(keys):
            for k, d in zip(keys, recs):
                out.append({"t": t, "key": k, "G": gr[k], "kind": d["kind"], "oi": int(d["oi"]),
                            "value": F(d["value"])})
    return out


def build_new_decisions(snap, new):
    trees = new["trees"]
    out = []
    for d in new["decisions"]:
        t, k = d["t"], d["key"]
        r = snap.types[t][0]
        G = {}
        for (y, h), w in trees[t].items():
            if w and snap.view_key((r,), y, h) == k:
                G[(y, h)] = w
        out.append({"t": t, "key": k, "G": G, "kind": d["kind"], "oi": int(d["oi"]),
                    "value": F(d["value"])})
    return out


def g_sig(G):
    return tuple(sorted((y, h, str(w)) for (y, h), w in G.items()))


def main():
    snap = load_snapshot(SNAP)
    old = pickle.load(OLD.open("rb"))
    inst = C.instance(738000)
    old_dec = build_old_decisions(snap, old)
    eng = Engine(snap, Policy("C", F(3, 4), F(3), True, None, True),
                 Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified"))
    new = eng.run()
    new_dec = build_new_decisions(snap, new)

    # 1) check old decisions against new exact menu
    old_checks = []
    for i, d in enumerate(old_dec):
        items = eng.menu(d["G"], d["t"])
        top = max(it[3] for it in items)
        chosen = [it for it in items if it[0] == d["kind"] and it[1] == d["oi"]]
        old_checks.append({"i": i, "t": d["t"], "old_kind": d["kind"], "old_oi": d["oi"],
                           "old_value": str(d["value"]), "new_menu_top": str(top),
                           "value_match": d["value"] == top,
                           "chosen_item_present": bool(chosen),
                           "chosen_item_value": str(chosen[0][3]) if chosen else None})
        print("old-check", i, old_checks[-1], flush=True)

    # 2) check new decisions against frozen old menu
    old_cfg = R.A.Cfg("v2", "IMMEDIATE", "joint", kappa=R.RP.KAPPA_MAIN, eta=None)
    new_checks = []
    for i, d in enumerate(new_dec):
        # map new world ids back to old world labels; histories/output tuples are identical
        oldG = {(snap.world_labels[y], h): w for (y, h), w in d["G"].items()}
        ctx = R.A.Ctx(inst)
        with R.CG.using(R.CG.MAIN, R.CG.Stats()):
            items = FA.menu(ctx, oldG, inst.seq[d["t"]] if isinstance(inst.seq[d["t"]], int) else d["t"],
                            old_cfg, FA.FStats(), FA.FAST)
        old_top = max(it[3] for it in items)
        chosen = [it for it in items if it[0] == d["kind"] and it[1] == d["oi"]]
        new_checks.append({"i": i, "t": d["t"], "new_kind": d["kind"], "new_oi": d["oi"],
                           "new_value": str(d["value"]), "old_menu_top": str(old_top),
                           "value_match": d["value"] == old_top,
                           "chosen_item_present": bool(chosen),
                           "chosen_item_value": str(chosen[0][3]) if chosen else None})
        print("new-check", i, new_checks[-1], flush=True)

    # 3) exact identical G state alignment old vs new
    old_by_sig = {}
    for d in old_dec:
        old_by_sig.setdefault(g_sig(d["G"]), []).append(d)
    common = []
    for d in new_dec:
        sig = g_sig(d["G"])
        if sig in old_by_sig:
            for od in old_by_sig[sig]:
                common.append({
                    "t": d["t"], "old_kind": od["kind"], "old_oi": od["oi"], "old_value": str(od["value"]),
                    "new_kind": d["kind"], "new_oi": d["oi"], "new_value": str(d["value"]),
                    "same_action": (od["kind"] == d["kind"] and od["oi"] == d["oi"]),
                    "same_value": od["value"] == d["value"],
                })

    summary = {
        "seed": 738000,
        "old_decisions": len(old_dec), "new_decisions": len(new_dec),
        "old_checked_against_new_menu": len(old_checks),
        "old_value_matches": sum(x["value_match"] for x in old_checks),
        "old_value_mismatches": [x for x in old_checks if not x["value_match"]],
        "new_checked_against_old_frozen_menu": len(new_checks),
        "new_value_matches": sum(x["value_match"] for x in new_checks),
        "new_value_mismatches": [x for x in new_checks if not x["value_match"]],
        "identical_G_states_common": len(common),
        "identical_G_same_action": sum(x["same_action"] for x in common),
        "identical_G_different_action_equal_value": sum((not x["same_action"]) and x["same_value"] for x in common),
        "identical_G_value_mismatch": sum(not x["same_value"] for x in common),
        "old_U_mean": str(old["rec"].get("U_b")), "new_U_mean": str(new["U_mean"]),
        "old_nodes": len(old["trees"][-1]), "new_nodes": new["nodes"],
        "old_tree_sizes": [len(t) for t in old["trees"]],
        "new_tree_sizes": [len(t) for t in new["trees"]],
    }
    OUT.write_text(json.dumps({"summary": summary, "old_checks": old_checks,
                               "new_checks": new_checks, "common": common}, indent=1, ensure_ascii=False))
    SUMMARY.write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
