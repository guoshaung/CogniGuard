"""v26 S4 前提成立率小探针（dev，非正式）。

只用 dev 种子 680800–680999（v26 约定的小探针段；另一子代理用 680000–680199，不冲突）。
用 v25 生成器原型的分布层 `gen.layer1(seed)` 生成实例，只跑廉价的方法组：
  K_ONLY（KM-v1 知识闸门，IMMEDIATE）、P_ONLY、JOINT_V1（= KM-v1+IMMEDIATE）、MOD、OPD（= KM-v1+OPD）；
不跑任何 KM-v2 执法方法（K_ONLY_V2、JOINT_V2 的 κ-LP 很慢，且其 S4 前提按构造成立）。
记录：结构类、世界数、资产、事先可判定的结构属性、S4 前提（KM-v2 下 K_ONLY 安全 ∧ P_ONLY 不越界）、
以及前提成立实例上 KM-v1 组合方法的 KM-v2 保持情况（只用于功效计算的量级参照，不是结果）。

  PYTHONPATH=. <venv>/bin/python -B experiments/v26_algo/prereg/probe_premise_v26.py
  -> experiments/v26_algo/prereg/probe_premise_v26.json
"""
from __future__ import annotations

import json
import sys
import time
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROTO = HERE.parent.parent / "v25_edujoint" / "proto"
sys.path.insert(0, str(PROTO))

SEEDS = range(680800, 681000)
ARMS = ("K_ONLY", "P_ONLY", "JOINT_V1", "MOD", "OPD")


def structural(inst):
    """事先可判定的结构属性（只看实例的世界表、单元与请求序列，不运行任何方法）。"""
    I, meta = inst.I, inst.meta
    kinds = sorted({meta["units"][u]["kind"] for ti in inst.seq for u in I.types[ti][1]}) if "units" in meta else []
    return {"class": meta.get("class"), "asset": meta.get("asset"), "n_worlds": len(I.Y), "H": len(inst.seq),
            "n_W": len(I.W), "witness_sizes": sorted({len(w) for w in I.W}),
            "templates": [r.get("template") for r in meta.get("requests", [])],
            "unit_kinds": kinds,
            "has_full_result": any("完整结果" in k for k in kinds),
            "tau": str(meta.get("tau"))}


def worker(seed):
    import gen
    import methods as MT
    from pilot import min_coalition
    # v25 生成器的种子守卫只允许 650000–650999；本探针只在内存中把守卫改为 v26 小探针段 680800–680999
    # （不修改 gen.py；任何其他种子仍被拒绝）。
    assert 680800 <= seed <= 680999
    gen.SEED_LO, gen.SEED_HI = 680800, 680999
    t0 = time.time()
    inst = gen.layer1(seed)
    rec = {"seed": seed, "name": inst.name}
    if inst.meta.get("excluded"):
        rec["excluded"] = inst.meta["excluded"]
        return rec
    rec.update(structural(inst))
    rec["min_coalition"] = min_coalition(inst)
    runs, ts = {}, {}
    for a in ARMS:
        t1 = time.process_time()
        runs[a] = MT.run_arm(inst, a, probe=False)
        ts[a] = round(time.process_time() - t1, 3)
    K, P = runs["K_ONLY"], runs["P_ONLY"]
    rec["premK_v2"] = K["km2_mass"] == 0
    rec["premK_v1"] = K["km1_mass"] == 0
    rec["premP"] = P["p_viol"] == 0
    rec["prem_v2"] = rec["premK_v2"] and rec["premP"]
    for m in ("JOINT_V1", "MOD", "OPD"):
        R = runs[m]
        rec[m] = {"km2_leak": R["km2_mass"] > 0, "km1_leak": R["km1_mass"] > 0, "p_viol": R["p_viol"] > 0,
                  "km2_mass": str(R["km2_mass"]),
                  "new_K_events": sum(1 for e in R["km2_events"] if e not in K["km2_events"]
                                      and e not in P["km2_events"])}
    rec["cpu_s"] = ts
    rec["wall_s"] = round(time.time() - t0, 2)
    return rec


def main(procs=6):
    import multiprocessing as mp
    t0 = time.time()
    out = {"note": "DEV PROBE ONLY (seeds 680800-680999); not formal results; used only for power/n_eff planning",
           "generator": "experiments/v25_edujoint/proto/gen.py layer1 (read-only import)", "instances": []}
    with mp.get_context("spawn").Pool(procs, initializer=_init) as pool:
        for rec in pool.imap(worker, SEEDS):
            out["instances"].append(rec)
            print(rec["seed"], rec.get("class"), rec.get("n_worlds"), "prem_v2", rec.get("prem_v2"),
                  rec.get("wall_s"), flush=True)
    out["seconds"] = round(time.time() - t0, 1)
    (HERE / "probe_premise_v26.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str))


def _init():
    sys.path.insert(0, str(PROTO))
    sys.dont_write_bytecode = True


if __name__ == "__main__":
    main()
