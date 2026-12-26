"""P0-1 read-only audit of the 'pub' request ownership (TASK_V40.md).

gen.py binds the unit 'pub' ("公开测试我过了吗？") to progA for every requester; pubhintB is B's own public result.
This script rebuilds the instances (generator only, no solver) and counts, per segment:
  * requests of template 'pub' by A and by B;
  * B-'pub' requests whose value (A's public result) differs from B's own public result (val['pubhintB']);
  * whether the step enters the multi-round J-info (eval_v29.own_units) -- B-'pub' is never judged;
  * judged steps whose own units are all world-constant (always MAP-correct, also under refuse-all).
For v32 (833000-833299) it reads the frozen per-decision immediate utilities and recomputes the CG-C minus Sep-Mix
difference with B-'pub' steps (a) scored 0 for every method, (b) dropped from the horizon.
Optional --rerun N: re-run CG-C, GP-C, J2 on the first N v29 seeds that contain a B-'pub' step and report the output
emitted at that step (read-only frozen code; verifies that every method releases the public constant).
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
import argparse  # noqa: E402
import csv  # noqa: E402
import glob  # noqa: E402
import json  # noqa: E402
import statistics as stt  # noqa: E402
from collections import Counter  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
ROOT = Path("/Users/MBP/Exp/CogniGuard")
sys.path.insert(0, str(EXP / "v36_edujoint_tradeoff"))
import run_v36 as R  # noqa: E402  (sets sys.path for gen / cgc / eval_v29; frozen code, import only)
import eval_v29 as EV  # noqa: E402
import gen  # noqa: E402

OUT = HERE / "results"
SEGS = {"v29_main": (703000, 703999), "v32_main": (833000, 833299)}


def build(seed, lo, hi):
    olo, ohi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = lo, hi
    try:
        return gen.layer1(seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = olo, ohi


def const(I, u):
    return len({repr(I.val[u][y]) for y in I.Y}) == 1


def scan(inst):
    I = inst.I
    reqs = inst.meta["requests"]
    y0 = I.Y[0]
    rows = []
    for t, ti in enumerate(inst.seq):
        r, opts = I.types[ti]
        tmpl = reqs[ti]["template"]
        own = [u for u in opts if u in EV.own_units(inst, r) and u in I.val]
        rows.append({"t": t, "r": r, "template": tmpl, "judged": bool(own),
                     "judged_const_only": bool(own) and all(const(I, u) for u in own),
                     "B_pub": r == 1 and tmpl == "pub",
                     "A_pub": r == 0 and tmpl == "pub",
                     "pub_differs": (repr(I.val["pub"][y0]) != repr(I.val["pubhintB"][y0]))
                     if ("pub" in I.val and "pubhintB" in I.val) else None,
                     "pub_const": const(I, "pub") if "pub" in I.val else None})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rerun", type=int, default=0)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    per_seed = {}
    for seg, (lo, hi) in SEGS.items():
        c = Counter()
        for seed in range(lo, hi + 1):
            inst = build(seed, lo, hi)
            rows = scan(inst)
            per_seed[(seg, seed)] = (inst, rows)
            c["seeds"] += 1
            c["steps"] += len(rows)
            c["judged_steps"] += sum(x["judged"] for x in rows)
            c["judged_const_only_steps"] += sum(x["judged_const_only"] for x in rows)
            nb = sum(x["B_pub"] for x in rows)
            c["A_pub_requests"] += sum(x["A_pub"] for x in rows)
            c["B_pub_requests"] += nb
            c["seeds_with_B_pub"] += nb > 0
            c["B_pub_requests_value_differs"] += sum(x["B_pub"] and bool(x["pub_differs"]) for x in rows)
            c["B_pub_requests_judged"] += sum(x["B_pub"] and x["judged"] for x in rows)
            c["pub_unit_world_constant_seeds"] += bool(rows and rows[0]["pub_const"])
        summary[seg] = dict(c)
        print(seg, dict(c), flush=True)

    # ---- v32: frozen per-decision immediate utilities
    recs = [json.load(open(f)) for f in sorted(glob.glob(str(ROOT / "raw_v32_formal/tier1/*QJ_main*.json")))]
    frozen = {int(z["seed"]): float(z["dJ_vs_B4mix-same"]) for z in csv.DictReader(open(
        ROOT / "worktrees/v32-algorithm-enhancement/experiments/v32_algorithm_enhancement/results/formal/plot_QJ_per_seed.csv"))}
    arms = ["B5", "B4mix-same", "SEP-Select", "SEP-Cert", "B4mix-cross", "B2", "B3", "B4"]
    vals_at_bpub = Counter()
    by_seed = {}
    for z in recs:
        seed, tau = int(z["seed"]), z["tau"]
        _, rows = per_seed[("v32_main", seed)]
        bp = {x["t"] for x in rows if x["B_pub"]}
        pd = z["result"]["per_decision"]
        H = z["result"]["H"]
        assert H == len(rows), (seed, H, len(rows))
        for d in pd:
            if d["t"] in bp:
                vals_at_bpub[tuple((m, round(d[m], 12)) for m in arms if m in d)] += 1
        num = sum(d["mass"] * (d["B5"] - d["B4mix-same"]) for d in pd)
        num_x = sum(d["mass"] * (d["B5"] - d["B4mix-same"]) for d in pd if d["t"] not in bp)
        lvl = {m: sum(d["mass"] * d[m] for d in pd) / H for m in ("B5", "B4mix-same")}
        lvl0 = {m: sum(d["mass"] * d[m] for d in pd if d["t"] not in bp) / H for m in ("B5", "B4mix-same")}
        e = by_seed.setdefault(seed, {"seed": seed, "n_B_pub": len(bp), "differs": any(x["B_pub"] and x["pub_differs"] for x in rows)})
        e[f"dJ_frozen_{tau}"] = num / H
        e[f"dJ_Bpub_zero_{tau}"] = num_x / H
        e[f"dJ_Bpub_dropped_{tau}"] = (num_x / (H - len(bp))) if H > len(bp) else None
        for m in ("B5", "B4mix-same"):
            e[f"J_{m}_frozen_{tau}"] = lvl[m]
            e[f"J_{m}_Bpub_zero_{tau}"] = lvl0[m]
    rows_out = []
    for seed, e in sorted(by_seed.items()):
        for k in ("frozen", "Bpub_zero", "Bpub_dropped"):
            v = [e[f"dJ_{k}_{t}"] for t in ("1/2", "3/4") if e.get(f"dJ_{k}_{t}") is not None]
            e[f"dJ_{k}_mean"] = stt.mean(v) if v else None
        assert abs(e["dJ_frozen_mean"] - frozen[seed]) < 1e-10, seed
        rows_out.append(e)
    with open(OUT / "v32_per_seed_pub_recompute.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        w.writerows(rows_out)
    agg = {}
    for k in ("frozen", "Bpub_zero", "Bpub_dropped"):
        v = [e[f"dJ_{k}_mean"] for e in rows_out if e[f"dJ_{k}_mean"] is not None]
        agg[k] = {"mean": stt.mean(v), "n": len(v), "pos": sum(x > 1e-10 for x in v), "zero": sum(abs(x) <= 1e-10 for x in v),
                  "neg": sum(x < -1e-10 for x in v)}
    for m in ("B5", "B4mix-same"):
        for k in ("frozen", "Bpub_zero"):
            agg[f"J_{m}_{k}"] = stt.mean(stt.mean(e[f"J_{m}_{k}_{t}"] for t in ("1/2", "3/4")) for e in rows_out)
    summary["v32_immediate_utility"] = agg
    summary["v32_values_at_B_pub_steps"] = [{"values": dict(k), "count": n} for k, n in vals_at_bpub.most_common()]
    affected = [e for e in rows_out if e["n_B_pub"]]
    summary["v32_seeds_with_B_pub"] = len(affected)
    summary["v32_seeds_with_B_pub_and_values_differ"] = sum(e["differs"] for e in affected)

    # ---- optional: re-run frozen controllers on v29 seeds with a B-pub step
    if a.rerun:
        out = []
        picks = [s for (seg, s), (_, rows) in per_seed.items() if seg == "v29_main" and any(x["B_pub"] for x in rows)][: a.rerun]
        for seed in picks:
            for tau in ("1/2", "3/4"):
                inst = R.make_instance("main", seed, tau)
                bp = [x["t"] for x in scan(inst) if x["B_pub"]]
                for name in ("CG-C[th=3/4,lam=3]", "GP-C[th=3/4,lam=3]", "J2[kappa=999/1000]", "MOD", "P[tau_scale=1]",
                             "K2[kappa=999/1000]", "J1"):
                    trees, _ = R.run_cfg(inst, name)
                    H = len(trees) - 1
                    for t in bp:
                        kinds = Counter()
                        for (y, h), wgt in trees[H].items():
                            if wgt:
                                kinds[h[t][1][0]] += wgt
                        out.append({"seed": seed, "tau": tau, "config": name, "t": t,
                                    **{f"mass_{k}": float(v) for k, v in kinds.items()}})
        with open(OUT / "v29_rerun_outputs_at_B_pub.csv", "w", newline="") as fh:
            keys = sorted({k for r in out for k in r}, key=lambda k: (k.startswith("mass"), k))
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(out)
        summary["v29_rerun"] = {"seeds": picks, "rows": len(out),
                                "all_release": all(abs(r.get("mass_R", 0) - 1) < 1e-12 for r in out)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({k: v for k, v in summary.items() if k != "v32_values_at_B_pub_steps"}, indent=1, default=str))
    print(summary["v32_values_at_B_pub_steps"][:5])


if __name__ == "__main__":
    main()
