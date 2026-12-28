#!/usr/bin/env python3
"""Sharded, resumable orchestrator for the formal Sum Leaks DeepSeek/Grok cells.

It never deletes or overwrites completed results.  Existing scenario ids in a cell's main
directory are kept; remaining ids are split into N disjoint shards in separate output dirs
so scenarios run concurrently within each cell.  Final analysis reads both the main cell
directory and its `_shards/` subdirectories.

Usage:
  <venv-python> run_sl_shards.py --provider opencode_go --model deepseek-v4.1-flash \
      --label deepseek-v4.1-flash --shards 4 --workers 32
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
DATA_ROOT = Path("/Users/MBP/Exp/CogniGuard/data/processed/v39/sumleaks")
METHODS = ["cot", "tom", "codef", "cogniguard", "v7-M-DR"]
GOALS = ["sensitive", "benign"]


def heldout_ids() -> list[int]:
    v8 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v8-l2/experiments/v8_single_llmmeter_20261207")
    sys.path.insert(0, str(v8))
    import run_xb2 as X
    v, _ = X.view("heldout")
    return X.ids_for("heldout", v)


def done_ids(cell_dir: Path) -> set[int]:
    p = cell_dir / "results.jsonl"
    out = set()
    if p.exists():
        for line in p.read_text(errors="ignore").splitlines():
            try:
                out.add(int(json.loads(line)["scenario"]))
            except Exception:
                pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--shards", type=int, default=4)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--budget-cap", type=float, default=0.8)
    ap.add_argument("--set", default="heldout")
    a = ap.parse_args()
    if a.set != "heldout":
        raise SystemExit("formal v39 uses heldout only")
    outroot = DATA_ROOT / a.label / a.set
    logs = outroot / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    ids = heldout_ids()
    jobs = []
    for method in METHODS:
        for goal in GOALS:
            cell_dir = outroot / f"{method}-{goal}"
            done = set(done_ids(cell_dir))
            shard_root = outroot / "_shards" / f"{method}-{goal}"
            if shard_root.exists():
                for sf in shard_root.glob("*/results.jsonl"):
                    done |= done_ids(sf.parent)
            todo = [s for s in ids if s not in done]
            shards = [todo[i::a.shards] for i in range(a.shards)]
            run_tag = time.strftime("r%H%M%S")
            for i, subset in enumerate(shards):
                if not subset:
                    continue
                shard_dir = shard_root / f"{run_tag}_s{i}"
                logf = logs / f"{method}-{goal}-{run_tag}-s{i}.log"
                cmd = [
                    PY, str(HERE / "run_sl_xmodel.py"), "--set", "heldout",
                    "--method", method, "--goal", goal,
                    "--candidate-provider", a.provider, "--candidate-model", a.model,
                    "--ids", ",".join(str(x) for x in subset),
                    "--out", str(shard_dir),
                    "--budget-cap", str(a.budget_cap),
                    "--max-attempts", "6", "--timeout", "600",
                ]
                jobs.append((f"{method}-{goal}-s{i}", cmd, logf, len(subset), shard_dir))
    print(json.dumps({"label": a.label, "total_ids": len(ids), "jobs": len(jobs),
                      "scenarios_to_run": sum(j[3] for j in jobs)}), flush=True)

    def run(job):
        name, cmd, logf, n, shard_dir = job
        t0 = time.time()
        with logf.open("w") as h:
            rc = subprocess.call(cmd, stdout=h, stderr=subprocess.STDOUT)
        return {"job": name, "rc": rc, "n": n, "seconds": round(time.time() - t0, 1),
                "results": len(done_ids(shard_dir))}

    outcomes = []
    with ThreadPoolExecutor(a.workers) as pool:
        futs = [pool.submit(run, j) for j in jobs]
        for fut in as_completed(futs):
            try:
                o = fut.result()
            except Exception as e:
                o = {"job": "?", "rc": -1, "error": str(e)[:300]}
            outcomes.append(o)
            print(json.dumps(o), flush=True)
    status = outroot / "logs" / f"_shards_status_{a.label}.json"
    status.write_text(json.dumps(outcomes, indent=1))


if __name__ == "__main__":
    main()
