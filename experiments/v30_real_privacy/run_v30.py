"""v30 运行器：开发宇宙（dev）或正式测试（formal，需要作者批准文件，否则 data.assign 拒绝）。
每个 数据集 × 敏感属性 × 变体 跑完整参数网格，逐配置追加写入 results/<universe>/<cell>.jsonl（只含汇总指标，不含学生级记录）。
断点续跑：已写入的 (meth, param) 跳过。
    nice -n 19 <python> -B experiments/v30_real_privacy/run_v30.py --universe dev [--cells oulad:S1:main,uci:S1:main]
"""
import argparse
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")   # 单线程：低优先级单进程，避免 OpenMP 在高负载下空转
import json
import sys
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "rp"))
import evalx as E  # noqa: E402

CELLS = ["oulad:S1:main", "oulad:S2:main", "uci:S1:main", "uci:S2:main",
         "oulad:S1:no_withdrawn", "oulad:S1:lag28", "oulad:S1:svc_submitted"]
# 正式阶段另加：两折交叉拟合第二折（4 个主单元）与 2013 → 2014 时间外推（OULAD S1、S2）
FORMAL_EXTRA = ["oulad:S1:main_swap", "oulad:S2:main_swap", "uci:S1:main_swap", "uci:S2:main_swap",
                "oulad:S1:temporal", "oulad:S2:temporal"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="dev", choices=["dev", "formal"])
    ap.add_argument("--cells", default="")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 个配置（计时用）")
    ap.add_argument("--budget-cpu-s", type=float, default=18000.0, help="累计 CPU 预算（秒），超出即写 STOP 并退出（批准上限 5 CPU 小时）")
    ap.add_argument("--points", default="", help="只跑并保存这些工作点的逐学生预测（json：{cell: [[meth, param_repr], ...]}，"
                                                   "来自开发宇宙的事先选择）；输出到仓库外 .project/raw_v30/<universe>/")
    a = ap.parse_args()
    warnings.filterwarnings("ignore")
    out = HERE / "results" / a.universe
    out.mkdir(parents=True, exist_ok=True)
    ledger = out / "cpu_ledger.json"

    def charge(sec, what):
        led = json.loads(ledger.read_text()) if ledger.exists() else {"used_cpu_s": 0.0, "entries": 0}
        led["used_cpu_s"] += sec
        led["entries"] += 1
        led["last"] = what
        ledger.write_text(json.dumps(led))
        if led["used_cpu_s"] > a.budget_cpu_s:
            (out / "STOP").write_text(f"CPU budget exceeded: {led['used_cpu_s']:.0f}s > {a.budget_cpu_s:.0f}s at {what}\n")
            print(f"STOP: budget exceeded at {what}", flush=True)
            sys.exit(3)
        if (out / "STOP").exists():
            sys.exit(3)
    cells = a.cells.split(",") if a.cells else (CELLS + FORMAL_EXTRA if a.universe == "formal" else CELLS)
    for cell in cells:
        ds, sn, var = cell.split(":")
        f = out / f"{ds}_{sn}_{var}.jsonl"
        done = set()
        if f.exists():
            for line in f.read_text().splitlines():
                r = json.loads(line)
                done.add((r["meth"], r["param"]))
        if (out / "STOP").exists():
            sys.exit(3)
        t0 = time.process_time()
        S = E.prepare(ds, sn, a.universe, var)
        meta = {"cell": cell, "n": {k: len(v) for k, v in S["parts"].items()}, "insts": len(S["insts"]),
                "excl": S["excl"], "prep_cpu_s": time.process_time() - t0}
        (out / f"{ds}_{sn}_{var}.meta.json").write_text(json.dumps(meta, indent=1))
        charge(meta["prep_cpu_s"], f"{cell} prepare")
        grid = E.method_grid()[: a.limit or None]
        if a.points:
            want = {tuple(x) for x in json.loads(Path(a.points).read_text()).get(cell, [])}
            grid = [(m, p) for m, p in E.method_grid() if (m, str(p)) in want]
            preds = {}
            for meth, par in grid:
                sp = []
                t1 = time.process_time()
                E.run_config(S, meth, par, save_preds=sp)
                preds[(meth, str(par))] = sp
                charge(time.process_time() - t1, f"{cell} points {meth} {par}")
            raw = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v30") / a.universe
            raw.mkdir(parents=True, exist_ok=True)
            import pickle
            (raw / f"preds_{ds}_{sn}_{var}.pkl").write_bytes(pickle.dumps(preds))
            print(f"[{time.strftime('%H:%M:%S')}] {cell} saved preds for {len(preds)} points", flush=True)
            continue
        for meth, par in grid:
            if (meth, str(par)) in done:
                continue
            tm = []
            rows = E.run_config(S, meth, par, timing=tm)
            with open(f, "a") as fh:
                for r in rows:
                    r["cpu_s"] = tm[0]["total_cpu_s"]
                    fh.write(json.dumps(r, default=float) + "\n")
                fh.flush()
            print(f"[{time.strftime('%H:%M:%S')}] {cell} {meth} {par} cpu={tm[0]['total_cpu_s']:.1f}s", flush=True)
            charge(tm[0]["total_cpu_s"], f"{cell} {meth} {par}")


if __name__ == "__main__":
    main()
