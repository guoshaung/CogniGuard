"""End-to-end V44 engine check on the 4-state nondegenerate instance.

The mathematical instance has two senders A,B acting simultaneously (joint pair output).
V44/V41 requests deliver exactly one option message per request, so this tests whether the
current prototype can reproduce the mathematical coordinated value 16/5; expected: no.
"""
from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

from experiments.v41_core_engine.engine.instance import Instance
from experiments.v41_core_engine.engine.engine import Policy, Config
from experiments.v42_joint_enhancement.engine_v42 import run_method
from experiments.v42_joint_enhancement.metrics import evaluate_result, serialize
from experiments.v44_local_coordination.v44_methods import make_local_engine

HERE = Path(__file__).resolve().parent


def make_instance():
    W = 4
    valA = (0, 0, 1, 0)
    valB = (0, 0, 1, 1)
    S = (1, 0, 1, 0)
    T = (2, 1, 0, 0)
    atoms = {("tgt", "T", v): frozenset(y for y in range(W) if T[y] == v) for v in sorted(set(T))}
    witnesses = tuple((f"T:{v}", frozenset({("tgt", "T", v)})) for v in sorted(set(T)))
    targets = tuple((a[1], a[2], ys) for a, ys in sorted(atoms.items(), key=lambda kv: repr(kv[0])))
    return Instance(
        name="v44/strict_4state", prior=tuple(F(1, W) for _ in range(W)), sec=S,
        values={"uA": valA, "uB": valB}, classes={"uA": valA, "uB": valB},
        types=((0, ("uA", "uB")),), K0={0: (0, 0, 0, 0)}, held0={0: frozenset()},
        views_comb=((0,),), views_prob=((0,),), tau=F(3, 4), beta=F(1, 2),
        atoms=atoms, witnesses=witnesses, rules=(), targets=targets, k_comb=1, k_prob=1)


def main():
    inst = make_instance()
    roles = {"unit_to_role": {"uA": "A", "uB": "B"}, "roles": {"A": ["uA"], "B": ["uB"]}}
    cg = Policy("C", F(3, 4), F(3), True, None, True)
    cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified")
    out = {"note": "single-answer request protocol; mathematical instance needs simultaneous pair output (oA,oB)",
           "runs": {}}
    for name in ("Centralized GP-C", "Centralized CG-C"):
        r = run_method(inst, "GP-C" if "GP" in name else "CG-C")
        met = evaluate_result(inst, r)
        out["runs"][name] = {"U_mean": str(r["U_mean"]), "U_total": str(r["U_total"]),
                             "nodes": r["nodes"], "decisions": [
                                 {"kind": d["kind"], "oi": d["oi"], "value": str(d["value"])} for d in r["decisions"]],
                             "cap": str(met["cap_max_excess"]), "pvr": str(met["pvr"])}
    for name, coord in (("Independent Local", False), ("Coordinated CG", True)):
        eng = make_local_engine(inst, cg, cfg, roles, coordinated=coord)
        r = eng.run()
        met = evaluate_result(inst, r)
        out["runs"][name] = {"U_mean": str(r["U_mean"]), "U_total": str(r["U_total"]),
                             "nodes": r["nodes"], "decisions": [
                                 {"kind": d["kind"], "oi": d["oi"], "value": str(d["value"])} for d in r["decisions"]],
                             "cap": str(met["cap_max_excess"]), "pvr": str(met["pvr"])}
    out["math_reference"] = {"independent_parallel": "2/3 per world (8/3 total)",
                             "sequential_public_or_hidden_coord": "4/5 per world (16/5 total)",
                             "centralized_parallel_or_sequential": "1 per world (4 total)"}
    (HERE / "results" / "strict_instance_endtoend.json").write_text(json.dumps(serialize(out), indent=1, ensure_ascii=False))
    print(json.dumps(serialize(out), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
