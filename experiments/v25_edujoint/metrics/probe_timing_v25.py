"""v25 EduJoint 计时探针（只用于 RESOURCES.md 的运行时间外推；不是正式运行，结果不作任何证据）。

种子：只用 dev 段 650900-650999（本子代理独占）：
  A  EDU（v21_edu_p1 冻结资产与组别，只读 import）：650900-650909，E0-E4 x tau{0.5,0.75} x 11 组
  B  KM-v2 三运行归因（v24 semantics/km2.attribute，只读 import）：650950-650999，T3 型随机小实例
不修改任何已有文件；输出只写本目录 probe_timing_v25.json。

  cd <worktree> && PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 <venv>/bin/python \
      experiments/v25_edujoint/metrics/probe_timing_v25.py [n_edu_seeds]
"""
from __future__ import annotations

import json
import os
import random
import resource
import sys
import time
import tracemalloc
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
SEM = ROOT / "experiments" / "v24_lock_prereg" / "semantics"
sys.path.insert(0, str(SEM))

EDU_SEEDS = range(650900, 650910)
KM2_SEEDS = range(650950, 651000)


def cpu():
    return time.process_time()


def probe_edu(n):
    from experiments.v21_edu_p1 import edu_assets as EA
    from experiments.v21_edu_p1 import edu_core as EC
    from experiments.v21_edu_p1 import run_edu as RE
    rows = []
    for i, seed in enumerate(list(EDU_SEEDS)[:n]):
        for scn in EA.SCENARIOS:
            t = cpu()
            inst = EA.make_instance(scn, seed)
            mk = cpu() - t
            for tau in [x for x in RE.TAUS if RE.initial_ok(inst, x)]:
                r = {"scenario": scn, "seed": seed, "tau": tau, "make_s": round(mk, 4),
                     "n_worlds": len(inst["T"].sidx) if hasattr(inst["T"], "sidx") else None, "arms": {}}
                for arm in EC.ARMS:
                    t = cpu()
                    a, _ = RE.one(inst, tau, arm, mem=(i == 0))
                    r["arms"][arm] = {"cpu_s": round(cpu() - t, 4), "nodes": sum(a.get("tree_nodes") or []),
                                      "mem_peak_kib": a.get("mem_peak_kib")}
                r["unit_cpu_s"] = round(sum(v["cpu_s"] for v in r["arms"].values()), 4)
                rows.append(r)
        print("edu", seed, flush=True)
    return rows


def probe_km2():
    import tests_km2 as TK
    from km2 import Model, attribute
    rows = []
    for sd in KM2_SEEDS:
        rng = random.Random(sd)
        got = (TK.t3_inst_n1 if sd < 650975 else TK.t3_inst_n2)(rng)
        if got is None:
            continue
        I, seq = got
        t = cpu()
        att = attribute(Model(I), seq)
        inst = att["instance"]
        rows.append({"seed": sd, "N": 1 if sd < 650975 else 2, "n_worlds": len(I.Y), "cpu_s": round(cpu() - t, 5),
                     "J_total": float(inst["J_total"]), "AT_iii": float(inst["AT-iii"]),
                     "broken": inst["AT-iv_broken_runs"]})
    return rows


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    t0, w0 = cpu(), time.perf_counter()
    out = {"note": "dev-only timing probe, seeds 650900-650909 (EDU) and 650950-650999 (KM-v2); not evidence",
           "loadavg_start": os.getloadavg()}
    out["edu"] = probe_edu(n)
    out["km2"] = probe_km2()
    out["total_cpu_s"] = round(cpu() - t0, 2)
    out["total_wall_s"] = round(time.perf_counter() - w0, 2)
    out["loadavg_end"] = os.getloadavg()
    out["maxrss_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20, 1)   # macOS: bytes
    # summaries
    by = {}
    for r in out["edu"]:
        by.setdefault(r["scenario"], []).append(r)
    summ = {}
    for s, rs in by.items():
        arms = {a: round(sum(r["arms"][a]["cpu_s"] for r in rs) / len(rs), 4) for a in rs[0]["arms"]}
        summ[s] = {"units": len(rs), "mean_unit_cpu_s_all11": round(sum(r["unit_cpu_s"] for r in rs) / len(rs), 4),
                   "mean_cpu_s_by_arm": arms,
                   "mem_peak_kib_IMM": [r["arms"]["IMM"]["mem_peak_kib"] for r in rs if r["arms"]["IMM"]["mem_peak_kib"]]}
    out["edu_summary"] = summ
    k = out["km2"]
    out["km2_summary"] = {"instances": len(k), "mean_cpu_s": round(sum(r["cpu_s"] for r in k) / max(1, len(k)), 5),
                          "max_cpu_s": max((r["cpu_s"] for r in k), default=None),
                          "with_joint_leak": sum(r["J_total"] > 0 for r in k),
                          "with_AT_iii": sum(r["AT_iii"] > 0 for r in k)}
    (HERE / "probe_timing_v25.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({"edu_summary": summ, "km2_summary": out["km2_summary"], "total_cpu_s": out["total_cpu_s"],
                      "total_wall_s": out["total_wall_s"], "load": out["loadavg_end"], "maxrss_mib": out["maxrss_mib"]},
                     indent=1))
