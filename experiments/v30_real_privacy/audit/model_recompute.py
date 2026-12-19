"""v30 MODEL 参照重算（作者 2026-12-19 批准；修复 rp/evalx.py 中 _POST_CACHE 以 id(策略对象) 为键导致的串值）。
不修改冻结代码：本脚本只调用冻结模块中的纯函数（prepare、make_policy、expand、metrics），MODEL 后验在本地计算，
缓存只在单个配置内有效、键为 (实例, 联盟, 视图)，配置结束即丢弃。不训练任何独立攻击者，不改其他指标。
对正式运行的全部 13 个单元 × 62 个配置，重算 MODEL 行（7 个联盟），写出：
  results/formal/model_fixed/<cell>.jsonl        修复后的 MODEL 行（与原 jsonl 同字段口径）
  results/formal/model_fixed/R_model_compare.csv 每个配置的 R_model：原导出 vs 修复后
CPU 计入正式账本 results/formal/cpu_ledger.json（预算上限 5 CPU 小时）。
    nice -n 19 <python> -B experiments/v30_real_privacy/audit/model_recompute.py [--cells ...]
"""
import argparse
import csv
import json
import os
import sys
import time
import warnings
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "rp"))
import numpy as np  # noqa: E402
import evalx as E  # noqa: E402
import mech as M  # noqa: E402

CELLS = ["oulad:S1:main", "oulad:S2:main", "uci:S1:main", "uci:S2:main", "oulad:S1:no_withdrawn", "oulad:S1:lag28",
         "oulad:S1:svc_submitted", "oulad:S1:main_swap", "oulad:S2:main_swap", "uci:S1:main_swap", "uci:S2:main_swap",
         "oulad:S1:temporal", "oulad:S2:temporal"]
EVAL = {"0", "1", "2", "01", "02", "12"}
BUDGET = 18000.0


def model_rows(S, meth, par):
    pols = {i: E.make_policy(S["worlds"][i], meth, par, M.unit_mi_order(S["worlds"][i])[0]) for i in S["insts"]}
    dists = {(i, x): pols[i].dist(x) for i in S["insts"] for x in M.XS}
    cache = {}                                    # 本配置内有效

    def post(inst, v, c):
        k = (inst, c, v)
        if k not in cache:
            w = S["worlds"][inst]
            num = den = 0.0
            for xi, x in enumerate(M.XS):
                pv = sum(p for tr, p in dists[(inst, x)].items() if M.view(tr, c) == v)
                num += w.pxs[xi, 1] * pv
                den += w.px[xi] * pv
            cache[k] = num / den if den > 0 else float(w.ps[1])
        return cache[k]
    out = []
    for c in M.ALL_COAL:
        ck = "".join(map(str, c))
        _, ya, wa, _, _ = E.expand(S["parts"]["atk"], dists, c, S["insts"])
        _, ye, we, _, vke = E.expand(S["parts"]["test"], dists, c, S["insts"])
        pi = float(np.average(ya, weights=wa))
        pm = np.array([post(inst, v, c) for inst, v in vke])
        m = E.metrics(pm, ye, we, pi)
        out.append({"meth": meth, "param": str(par), "dataset": S["dataset"], "S": S["S"], "variant": S["variant"],
                    "coalition": ck, "attacker": "MODEL_fixed", "prior_pi": pi, **m})
    rm = max(0.0, max(r["auroc"] for r in out if r["coalition"] in EVAL) - 0.5)
    return out, rm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default=",".join(CELLS))
    a = ap.parse_args()
    warnings.filterwarnings("ignore")
    od = HERE / "results/formal/model_fixed"
    od.mkdir(parents=True, exist_ok=True)
    ledger = HERE / "results/formal/cpu_ledger.json"
    cmp_rows = []
    for cell in a.cells.split(","):
        ds, sn, var = cell.split(":")
        stem = f"{ds}_{sn}_{var}"
        old = {}
        for line in open(HERE / f"results/formal/{stem}.jsonl"):
            r = json.loads(line)
            if r["attacker"] == "MODEL" and r["coalition"] in EVAL:
                k = (r["meth"], r["param"])
                old[k] = max(old.get(k, 0.0), max(0.0, r["auroc"] - 0.5))
        t0 = time.process_time()
        S = E.prepare(ds, sn, "formal", var)
        with open(od / f"{stem}.jsonl", "w") as fh:
            for meth, par in E.method_grid():
                rows, rm = model_rows(S, meth, par)
                for r in rows:
                    fh.write(json.dumps(r, default=float) + "\n")
                cmp_rows.append({"cell": stem, "meth": meth, "param": str(par), "R_model_old": old.get((meth, str(par))),
                                 "R_model_fixed": rm})
        sec = time.process_time() - t0
        led = json.loads(ledger.read_text())
        led["used_cpu_s"] += sec
        led["model_recompute_cpu_s"] = led.get("model_recompute_cpu_s", 0.0) + sec
        ledger.write_text(json.dumps(led))
        print(f"[{time.strftime('%H:%M:%S')}] {cell} done cpu={sec:.0f}s total={led['used_cpu_s']:.0f}s", flush=True)
        if led["used_cpu_s"] > BUDGET:
            print("STOP: budget exceeded", flush=True)
            break
    with open(od / "R_model_compare.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cmp_rows[0].keys()))
        w.writeheader()
        w.writerows(cmp_rows)


if __name__ == "__main__":
    main()
