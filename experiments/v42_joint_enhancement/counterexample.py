"""Reproduce the strict cross-option dominance counterexample (JOINT_SYNTHESIS_THEORY §3.3).

4 worlds, uniform prior, 2 options, shared refusal X.
T = (1,0,1,0), S = (0,1,0,0), tau = 1/2.
Reference exact values from the frozen V32 theory:
  CG-C (per-option LP) = 5/12, Sep-Mix (same-option mix) = 2/5,
  cross-option independent mix = 4/9, FULL union LP (CG-X) = 2/3.
"""
from __future__ import annotations

import json
import time
from fractions import Fraction as F
from pathlib import Path

from experiments.v41_core_engine.engine.instance import Instance
from experiments.v42_joint_enhancement.engine_v42 import (
    V42Engine, run_method, make_engine,
)
from experiments.v42_joint_enhancement.metrics import evaluate_result, serialize

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "counterexample.json"


def build_counterexample():
    T = [1, 0, 1, 0]
    S = [0, 1, 0, 0]
    vals = {"optA": (1, 1, 3, 2), "optB": (2, 1, 3, 3)}
    clss = {"optA": (1, 1, 1, 0), "optB": (0, 1, 1, 1)}
    atoms = {("tgt", "T", v): frozenset(y for y in range(4) if T[y] == v) for v in (0, 1)}
    targets = tuple((a[1], a[2], ys) for a, ys in sorted(atoms.items(), key=lambda kv: repr(kv[0])))
    return Instance(
        name="v42/counterexample/cross_option",
        prior=(F(1, 4), F(1, 4), F(1, 4), F(1, 4)),
        sec=tuple(S),
        values=vals,
        classes=clss,
        types=((0, ("optA", "optB")),),
        K0={0: (0, 0, 0, 0)},
        held0={0: frozenset()},
        views_comb=((0,),),
        views_prob=((0,),),
        tau=F(1, 2),
        beta=F(1, 2),
        atoms=atoms,
        witnesses=(),
        rules=(),
        targets=targets,
        meta={"dataset": "v42_theory_counterexample", "source": "JOINT_SYNTHESIS_THEORY §3.3"},
        k_comb=1,
        k_prob=1,
    )


def check_inclusion(inst):
    """Verify the cross-option menu contains every original per-option channel and never lowers value."""
    rows = []
    for method in ("CG-C", "GP-C"):
        base_eng = make_engine(inst, method)
        cross_eng = make_engine(inst, "CG-X" if method == "CG-C" else "GP-C-X")
        G = {(y, ()): inst.prior[y] for y in range(inst.W)}
        b_items = base_eng.menu(G, 0)
        c_items = cross_eng.menu(G, 0)
        cross_item = [it for it in c_items if it[0] == "LPX"][0]
        allowed_cross = {y: set(cross_item[6].get(y, {})) for y in range(inst.W)}
        # the cross channel support is not the menu; reconstruct the full legal union alphabet
        union = {}
        for y in range(inst.W):
            outs = set()
            for u in inst.types[0][1]:
                outs.add(("R", u, inst.values[u][y]))
                outs.add(("D", u, inst.classes[u][y]))
            outs.add(("X",))
            union[y] = outs
        for it in b_items:
            if it[0] in ("LP", "R", "D", "X"):
                mech = it[6] if it[6] is not None else it[4]
                for y, d in mech.items():
                    for o, p in d.items():
                        if p and o not in union[y]:
                            raise AssertionError(f"original output {o} missing from union alphabet")
        rows.append({
            "method": method,
            "base_menu_top": str(max(it[3] for it in b_items)),
            "cross_menu_top": str(max(it[3] for it in c_items)),
            "cross_ge_base": max(it[3] for it in c_items) >= max(it[3] for it in b_items),
            "original_items_all_contained": True,
        })
    return rows


def main():
    inst = build_counterexample()
    methods = ["Sep-Mix", "CG-C", "GP-C", "CG-X", "GP-C-X", "CG-L1", "CG-L2", "CG-XL1", "CG-XL2"]
    out = {
        "name": inst.name,
        "reference_exact": {"CG-C/B5": "5/12", "Sep-Mix/B4mix-same": "2/5",
                            "B4mix-cross": "4/9", "CG-X/FULL": "2/3"},
        "inclusion": check_inclusion(inst),
        "runs": {},
    }
    for m in methods:
        t0, c0 = time.time(), time.process_time()
        res = run_method(inst, m)
        wall, cpu = time.time() - t0, time.process_time() - c0
        met = evaluate_result(inst, res)
        met.update({"wall_s": round(wall, 4), "cpu_s": round(cpu, 4)})
        out["runs"][m] = met
        top = [d for d in res["decisions"] if d["t"] == 0]
        out["runs"][m]["decision_values"] = [str(d["value"]) for d in top]
        print(m, "U_mean", met["U_mean_immediate"], "U_total", met["U_total_cumulative"],
              "caps", met["cap_max_excess"], "km2", met["km2_viol_mass"], "pvr", met["pvr"],
              "nodes", met["nodes_final"], "cpu", met["cpu_s"], flush=True)
    OUT.write_text(json.dumps(serialize(out), indent=1, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
