"""v27 规模化比较：v26 精确版（orig）与浮点 LP + 精确复核版（fast）。不是正式实验；只用开发实例与新计时种子。

运行（worktree 根目录）：
    PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/scale/scale_run.py [DEV|TIME] [procs]
输出：
    experiments/v27/scale/results/scale_runs.jsonl   每个 (实例, 版本) 一行（每行一个新进程；峰值 RSS 按版本分开）
    原始逐信息集记录（执行信道、逐步树哈希）写到仓库外 RAW 目录（pickle，可重算），供 scale_summarize.py 比较策略。

**事先固定的设计（运行前写定，不按结果挑选）：**
实例
  DEV   v26 开发集全部 265 个（dev_run.specs()：V25 50、COMP 8、CONS 7、NEW 680000–680199），一个不删。
  TIME  新计时集，事先定规模 80 个：681200–681239（layer1）与 681300–681339（layer2 模板 (seed−681300) mod 8，
        每模板 5 个）。生成方式与 v26 new_dev_instance 相同，只把 v25 生成器的开发种子块临时设为 681200–681399。
        681240–681299、681340–681399 不使用。
方法（每个实例、每个版本都跑，κ = 999/1000、η = β、ρ = 0）
  主：J2|IMM（KM-v2+IMMEDIATE）；附：J2|OPD（KM-v2+OPD）；
  外推用：K2|IMM、K2|OPD（K_ONLY_V2 组件）；可选：J1|IMM、J1|OPD（KM-v1 两方法）。
计量
  每个运行：建树墙钟与进程 CPU、逐信息集墙钟 / CPU（毫秒）、效用、零容差审计（v26 audit：KM-v1 标签、KM-v2 闭包、
  逐步后验）、契约；fast 另记浮点状态、LP 不可行、数值异常、复核失败、各修复层级频率、耗时分解。
  每个进程：导入与建实例后的基线 RSS、全部运行后的峰值 RSS（ru_maxrss）。
版本：orig（v26 精确）、fast（浮点 + 精确复核 + 确定性平局规则 tie="bland"，主）、fast_notie（tie="none"，
  纯浮点顶点，第一轮运行；用于说明策略差异来源）。fast 在 fast_notie 之后补跑（同一机器，负载记录在每行 loadavg_end）。
TIME 复测（环境变量 SCALE_OUT=scale_time_rerun.jsonl）：同一 80 个种子，orig 与 fast（tie）交错排队、同一时段运行，
  作为同负载下的计时（第一轮 TIME 中 fast 在负载 ~150 时补跑，与 orig 不同时段）。
并行：orig 与 fast_notie 任务交错排队（同一负载下计时），maxtasksperchild=1。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib  # noqa: E402
import os  # noqa: E402
from dataclasses import replace  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import resource  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import algos_fast as FA  # noqa: E402
A = FA.A
sys.path.insert(0, str(HERE.parents[1] / "v26_algo" / "impl"))

RAW = Path("/private/tmp/claude-501/s/124578287328/scratchpad/v27_scale_raw")
TIME_SEEDS = tuple(range(681200, 681240)) + tuple(range(681300, 681340))
CFGS = {"J2|IMM": A.Cfg("v2", "IMMEDIATE"), "J2|OPD": A.Cfg("v2", "OPD"),
        "K2|IMM": A.Cfg("v2", "IMMEDIATE", "comb"), "K2|OPD": A.Cfg("v2", "OPD", "comb"),
        "J1|IMM": A.Cfg("v1", "IMMEDIATE"), "J1|OPD": A.Cfg("v1", "OPD")}


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


def time_instance(seed):
    import gen
    A.check_seed(seed)
    assert seed in TIME_SEEDS
    lo, hi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = 681200, 681399          # runtime only (same device as v26 new_dev_instance)
    try:
        if seed < 681300:
            return gen.layer1(seed)
        tpl = list(gen.L2)[(seed - 681300) % len(gen.L2)]
        return gen.layer2(tpl, seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = lo, hi


def specs(which):
    if which == "DEV":
        import dev_run as DR
        return [("DEV",) + tuple(s) if False else ("DEV", s) for s in DR.specs()]
    return [("TIME", ("SEED", sd)) for sd in TIME_SEEDS]


def make(spec):
    kind, s = spec
    if kind == "TIME":
        return time_instance(s[1])
    import dev_run as DR
    return DR.make(s)


def tree_hash(tree):
    return hashlib.sha1(repr(sorted(tree.items(), key=repr)).encode()).hexdigest()


def worker(task):
    spec, version = task
    t_wall = time.time()
    inst = make(spec)
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20
    I = inst.I
    rec = {"spec": fs(spec), "version": version, "name": inst.name, "n_worlds": len(I.Y), "H": len(inst.seq),
           "rss_base_MB": rss0, "runs": {}, "errors": {}}
    raw = {}
    for nm, cfg in CFGS.items():
        ctx = A.Ctx(inst)
        try:
            if version == "orig":
                r = FA.run(inst, cfg, ctx, "orig")
            elif version == "fast":                              # tie rule on: v26 exact vertex reproduced
                r = FA.run(inst, cfg, ctx, "fast", FA.FAST)
            else:                                                # fast_notie: raw certified HiGHS vertex
                r = FA.run(inst, cfg, ctx, "fast", replace(FA.FAST, tie="none"))
            r["version"] = version
        except A.InvariantError as e:
            rec["errors"][nm] = repr(e)
            continue
        recs = r.pop("recs")
        trees = r.pop("trees")
        raw[nm] = {"recs": [{k: v for k, v in x.items()} for x in recs],
                   "tree_hash": [tree_hash(t) for t in trees], "final_tree": r["final_tree"]}
        keep = {k: v for k, v in r.items() if k not in ("final_tree", "km1_events", "km2_events", "p_events",
                                                         "km2_causes")}
        keep["dec_ms"] = [x["ms"] for x in recs]
        keep["dec_cpu_ms"] = [x["cpu_ms"] for x in recs]
        keep["n_infosets"] = len(recs)
        rec["runs"][nm] = keep
    rec["rss_peak_MB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20
    rec["wall_s"] = time.time() - t_wall
    rec["loadavg_end"] = os.getloadavg()
    RAW.mkdir(parents=True, exist_ok=True)
    fn = RAW / (hashlib.sha1(json.dumps(fs(spec)).encode()).hexdigest()[:16] + f"_{version}.pkl")
    with fn.open("wb") as fh:
        pickle.dump({"spec": fs(spec), "name": inst.name, "raw": raw}, fh)
    rec["raw_file"] = fn.name
    return fs(rec)


def heavy(spec):
    """schedule heavy instances first (48-world templates)."""
    kind, s = spec
    txt = json.dumps(fs(s))
    return 0 if ("CTRL" in txt or "w_horn" in txt) else (0 if (kind == "DEV" and s[0] == "NEW" and s[1] >= 680100
                                                                 and (s[1] - 680100) % 8 == 4) else 1)


def main(which="DEV", procs=6, versions=("orig", "fast")):
    import multiprocessing as mp
    t0 = time.time()
    sp = sorted(specs(which), key=heavy)
    tasks = [(s, v) for s in sp for v in versions]
    print("loadavg at start", os.getloadavg(), flush=True)
    out = HERE / "results" / os.environ.get("SCALE_OUT", "scale_runs.jsonl")
    out.parent.mkdir(exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            d = json.loads(line)
            done.add((json.dumps(d["spec"]), d["version"]))
    todo = [t for t in tasks if (json.dumps(fs(t[0])), t[1]) not in done]
    print(f"{len(tasks)} tasks, {len(todo)} to run", flush=True)
    with mp.get_context("spawn").Pool(procs, maxtasksperchild=1) as pool, out.open("a") as fh:
        for rec in pool.imap_unordered(worker, todo):
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            bad = [n for n, r in rec["runs"].items() if not r["contract_ok"]]
            tb = {n: round(r["t_build_s"], 1) for n, r in rec["runs"].items() if n.startswith("J2")}
            print(f"{rec['name']:40s} {rec['version']:4s} w={rec['n_worlds']:3d} {rec['wall_s']:7.1f}s "
                  f"rss={rec['rss_peak_MB']:6.1f}MB J2={tb} contract_fail={bad} err={list(rec['errors'])}",
                  flush=True)
    print("loadavg at end", os.getloadavg(), flush=True)
    print("total seconds", round(time.time() - t0, 1))


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "DEV"
    procs = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    vers = tuple(sys.argv[3].split(",")) if len(sys.argv) > 3 else ("orig", "fast")
    main(which, procs, vers)
