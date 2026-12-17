"""v25 EDU-JOINT pilot: small-scale CORRECTNESS validation of the generator and the method arms.

NOT a formal experiment: dev seeds 650000-650999 only (subset used: L1 650000-650019, L2 650100-650102,
CTRL 650200-650203); layer 3 = deterministic constructions (no seed).  Numbers are not results.
Run from the worktree root:
    PYTHONPATH=. <venv>/python -B experiments/v25_edujoint/proto/pilot.py
Writes experiments/v25_edujoint/proto/results/pilot_results.json.  6 worker processes (spawn); per-instance wall
times therefore include contention.
"""
from __future__ import annotations

import itertools
import json
import sys
import time
import tracemalloc
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen  # noqa: E402
import methods as MT  # noqa: E402
from assets_exec import make_assets, self_check  # noqa: E402
from km2 import Inst, km2_mass  # noqa: E402

L1_SEEDS = range(650000, 650020)
L2_SEEDS = range(650100, 650103)
CTRL_SEEDS = range(650200, 650204)
MEM_SAMPLE = {"L1/A1/L1/650000", "L2/A1/w_horn/650100", "L2/A3/f3_complement/650100", "L3/T3b"}
CHECKS = []


def check(name, cond, info=None):
    CHECKS.append({"name": name, "ok": bool(cond), "info": None if cond else str(info)[:500]})
    return cond


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


# ------------------------------------------------------------------------------------------------ generator checks
def generator_checks():
    out = {}
    t0 = time.perf_counter()
    A = make_assets()
    sc = self_check(A)
    out["evaluate_exec"] = sc
    check("G1.evaluate_in_process_eq_subprocess", sc["ok"], sc)
    # atom layer: Horn compile vs brute force (A1 scoring rule: cyclic rules; A2 order: acyclic, also closure_run)
    a1w = gen.atom_layer_check("weights", [(w1, tot) for w1 in (1, 2) for tot in (3, 4)])
    a2o = gen.atom_layer_check("order3", list(itertools.permutations(("c_fmt", "c_round", "c_range"), 3)))
    out["atom_layer"] = {"A1_weights": a1w, "A2_order": a2o}
    check("G2.compile_eq_brute.A1_weights(+closure_run on acyclic sub-rules)", a1w["ok"], a1w)
    check("G2.compile_eq_brute.A2_order(+closure_run on acyclic sub-rules)", a2o["ok"], a2o)
    # public-determinability exclusion: a secret that equals a public unit must be flagged; degenerate too
    ws, pr = gen.product_worlds([("xT", gen.unif(["correct", "obo_hi"]), "D")])
    sec = lambda d: d["xT"]                                                  # noqa: E731
    check("G3.public_secret_excluded", gen.secret_publicly_determined(ws, pr, sec, [sec]))
    check("G3.degenerate_secret_excluded", gen.secret_publicly_determined(ws, pr, lambda d: 0, []))
    check("G3.nonpublic_secret_kept", not gen.secret_publicly_determined(ws, pr, sec, []))
    # KM-v2 import sanity: v23 P2b closure leak 3/7 under the frozen joint controller (v24 TESTS T1)
    sys.path.insert(0, str(gen.EXP / "v24_lock_prereg" / "semantics"))
    from tests_km2 import p2b_inst  # noqa: E402
    from km2 import Model
    I = p2b_inst()
    trees, _ = I.build([0], "IMMEDIATE", "joint")
    check("G4.km2_P2b=3/7", km2_mass(Model(I), trees[-1]) == F(3, 7))
    out["t_s"] = time.perf_counter() - t0
    return out


def witness_soundness(inst):
    """every KM-v1 unit witness pins its target on every cell (value-independent determination) -- checked on the
    engine tables (independent of the generator's search)."""
    I = inst.I
    if inst.meta.get("witness_by_target") is None:      # layer 3: targets ARE the unit witnesses (trivially sound)
        return True
    tw = MT.targets_of_W(inst)
    tg = {}
    for (_, tid, rv), ys in ((a, ys) for a, ys in inst.M.atoms.items() if a[0] == "tgt"):
        for y in ys:
            tg[(tid, y)] = rv
    for wi, W in enumerate(I.W):
        cells = defaultdict(set)
        for y in I.Y:
            cells[tuple(I.val[u][y] for u in sorted(W))].add(y)
        for tid in tw[wi]:
            for ys in cells.values():
                if len({tg[(tid, y)] for y in ys}) != 1:
                    return False
    return True


def min_coalition(inst):
    """smallest coalition whose full disclosure of its requested option units pins some target (KM-v2 sense)."""
    I, M = inst.I, inst.M
    for size in range(1, I.N + 1):
        for c in itertools.combinations(range(I.N), size):
            us = sorted({u for ti in inst.seq for u in I.types[ti][1] if I.types[ti][0] in c})
            cells = defaultdict(set)
            for y in I.Y:
                cells[tuple(I.val[u][y] for u in us)].add(y)
            if any(M.reconstructed(frozenset(ys)) - M.reconstructed(frozenset(I.Y)) for ys in cells.values()):
                return size
    return None


# ------------------------------------------------------------------------------------------------ per instance
def run_instance(inst, mem=False):
    rec = {"name": inst.name, "meta": dict(inst.meta),
           "n_worlds": len(inst.I.Y), "H": len(inst.seq), "n_W": len(inst.I.W),
           "witness_sizes": sorted({len(w) for w in inst.I.W}), "min_coalition": min_coalition(inst)}
    if inst.meta.get("excluded"):
        rec["skipped"] = "excluded by generator check"
        return rec
    rec["witness_sound"] = check(f"G5.witness_sound.{inst.name}", witness_soundness(inst))
    if mem:
        tracemalloc.start()
    t0 = time.perf_counter()
    runs = {}
    for arm in MT.ARMS:
        runs[arm] = MT.run_arm(inst, arm)
    rec["t_total_s"] = time.perf_counter() - t0
    if mem:
        rec["mem_peak_MB"] = tracemalloc.get_traced_memory()[1] / 2 ** 20
        tracemalloc.stop()
    # contract checks (each arm must satisfy the semantics it claims to enforce; zero tolerance)
    n = inst.name
    check(f"C1.JOINT_V1.km1=0,pviol=0.{n}", runs["JOINT_V1"]["km1_mass"] == 0 and runs["JOINT_V1"]["p_viol"] == 0)
    check(f"C2.JOINT_V2.km2=0,pviol=0.{n}", runs["JOINT_V2"]["km2_mass"] == 0 and runs["JOINT_V2"]["p_viol"] == 0)
    check(f"C3.K_ONLY.km1=0.{n}", runs["K_ONLY"]["km1_mass"] == 0)
    check(f"C4.K_ONLY_V2.km2=0.{n}", runs["K_ONLY_V2"]["km2_mass"] == 0)
    check(f"C5.P_ONLY.pviol=0.{n}", runs["P_ONLY"]["p_viol"] == 0)
    check(f"C6.OPD.km1=0,pviol=0.{n}", runs["OPD"]["km1_mass"] == 0 and runs["OPD"]["p_viol"] == 0)
    check(f"C7.MOD.km1=0.{n}", runs["MOD"]["km1_mass"] == 0)
    rec["SEQ_eq_JOINT_V1"] = runs["SEQ"]["final_tree"] == runs["JOINT_V1"]["final_tree"]
    rec["arms"] = {a: {k: v for k, v in r.items() if k not in ("final_tree", "km1_events", "km2_events", "p_events")}
                   for a, r in runs.items()}
    rec["s4s5"] = MT.s4_s5(runs)
    rec["side"] = MT.side_records(runs)
    return rec


def specs():
    out = [("L1", s) for s in L1_SEEDS]
    out += [("L2", (tpl, s)) for tpl in gen.L2 for s in L2_SEEDS]
    out += [("CTRL", s) for s in CTRL_SEEDS]
    out += [("L3", k) for k in ("T3b", "P4a")]
    return out


def make(spec):
    kind, arg = spec
    if kind == "L1":
        return gen.layer1(arg)
    if kind == "L2":
        return gen.layer2(*arg)
    if kind == "CTRL":
        return gen.control(arg)
    return gen.layer3()[arg]


def worker(spec):
    """build + run one instance in a fresh process; returns (record, its checks)."""
    del CHECKS[:]
    t1 = time.time()
    inst = make(spec)
    rec = run_instance(inst, mem=inst.name in MEM_SAMPLE)
    rec["wall_s"] = time.time() - t1
    return rec, list(CHECKS)


def main(procs=6):
    import multiprocessing as mp
    t0 = time.time()
    res = {"note": "PILOT ONLY - correctness validation on dev seeds 650000-650999; not formal results",
           "generator": generator_checks(), "instances": [], "procs": procs}
    allchecks = list(CHECKS)
    with mp.get_context("spawn").Pool(procs) as pool:
        for rec, ch in pool.imap(worker, specs()):
            res["instances"].append(rec)
            allchecks += ch
            print(f"{rec['name']:40s} worlds={rec['n_worlds']:3d} cls={rec['meta'].get('class')} "
                  f"{rec['wall_s']:6.1f}s", flush=True)
    res["checks"] = allchecks
    res["n_checks"] = len(allchecks)
    res["n_failed"] = sum(1 for c in allchecks if not c["ok"])
    res["seconds"] = round(time.time() - t0, 1)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "pilot_results.json").write_text(json.dumps(fs(res), indent=1, ensure_ascii=False))
    print("checks", res["n_checks"], "failed", res["n_failed"], "seconds", res["seconds"])
    for c in allchecks:
        if not c["ok"]:
            print("  FAIL", c["name"], c["info"])


if __name__ == "__main__":
    main()
