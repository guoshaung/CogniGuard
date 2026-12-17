"""计时探针（只用于 REGRESS_PROTOCOL 的资源外推，不报告任何效用或安全数值）：v26 精确版（及 v27 加速版，若可导入）
在 DS 冻结空跑种子 300000–300019（dev，从不用于判定）上的单序列建树耗时。

适配说明（仅探针用，**不是**正式适配器）：DS 实例 (T, x, π, types, q, W, held0) → fengine.Inst：
  Y = π 的支撑，prior = π 的二进制浮点值（Fraction），sec = T.sidx，N = 1，k = 1，W = 见证，
  val[u][y] = AB.val，cls[u][y] = 在 π0 支撑上的冻结 coarse_map（冻结 DS 在每个节点按当前支撑重算；
  正式适配器必须按 REGRESS_PROTOCOL §3.3 处理这一差异——探针只测量级），types = [(0, opts)]，held0 = K0 单元。
每个实例只跑第 1 条冻结序列（dual/seq/{seed}/0，H = 5），KM2-IMM；单实例超时 TIMEOUT 秒（signal.alarm）。

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. <venv>/bin/python -B experiments/v27/regress/probe_timing_ds.py [exact|fast] [timeout_s]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402
import random  # noqa: E402
import signal  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments" / "v26_algo" / "impl"))
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_dual_20261129 import dual as D  # noqa: E402
import algos as A  # noqa: E402
from fengine import Inst  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"


class Timeout(Exception):
    pass


def _alarm(*_):
    raise Timeout()


def to_inst(seed, tau):
    T, x, pi, types, q, W, held0 = D.make(seed)
    Y = sorted(pi)
    units = sorted({u for ty in types for u in ty} | set().union(*W) | set(held0))
    cm = {u: AB.coarse_map(T, u, Y) for u in units}
    val = {u: {y: AB.val(T, u, y) for y in Y} for u in units}
    cls = {u: {y: cm[u][val[u][y]] for y in Y} for u in units}
    Z = sum(F(pi[y]) for y in Y)                     # π 是 K0 格上的二进制浮点先验；精确归一化使总质量为 1
    I = Inst(Y, {y: F(pi[y]) / Z for y in Y}, {y: int(T.sidx[y]) for y in Y}, 1, 1, F(str(tau)), [frozenset(w) for w in W],
             val, cls, [(0, list(ty)) for ty in types], beta=F(1, 2), held0={0: frozenset(held0)},
             q=[F(p).limit_denominator(10 ** 6) for p in q])
    srng = random.Random(f"dual/seq/{seed}/0")
    seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)]
    return A.wrap(f"DSdev/{seed}/{tau}", I, seq, seed=seed), len(Y)


def main(version, timeout):
    rows = []
    fast = None
    if version == "fast":
        sys.path.insert(0, str(ROOT / "experiments" / "v27" / "scale"))
        import algos_fast as fast  # noqa: E402
    signal.signal(signal.SIGALRM, _alarm)
    for seed in range(300000, 300020):
        if D.make(seed) is None:
            continue
        T, x, pi, *_ = D.make(seed)
        for tau in D.TAUS:
            if AB.vmax(T, pi) > tau - 1e-9:
                continue
            inst, nw = to_inst(seed, tau)
            cfg = A.Cfg(km="v2", sel="IMMEDIATE")
            signal.alarm(timeout)
            t0, c0 = time.perf_counter(), time.process_time()
            try:
                res = fast.run(inst, cfg) if fast else A.run(inst, cfg, probe=False)
                ok = True
                extra = {"n_lp": res.get("n_lp"), "n_infosets": res.get("n_infosets"),
                         "contract": A.contract(res, cfg)}
            except Timeout:
                ok, extra = False, {}
            except Exception as e:                       # recorded, not swallowed silently
                ok, extra = False, {"error": repr(e)[:200]}
            finally:
                signal.alarm(0)
            rows.append({"seed": seed, "tau": tau, "n_worlds": nw, "completed": ok,
                         "wall_s": round(time.perf_counter() - t0, 2), "cpu_s": round(time.process_time() - c0, 2),
                         **extra})
            print(json.dumps(rows[-1]), flush=True)
    OUT.mkdir(exist_ok=True)
    (OUT / f"probe_timing_ds_{version}.json").write_text(json.dumps(
        {"version": version, "timeout_s": timeout, "loadavg_end": os.getloadavg(), "rows": rows}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "exact", int(sys.argv[2]) if len(sys.argv) > 2 else 300)
