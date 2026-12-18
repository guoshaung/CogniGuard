"""D8 备选路线 B 原型：冻结 KM-v1 控制器（dual.choose，只读）在真实世界 x 下的精确期望效用 U_x（与 s1_runner 的
M2 主口径同定义：每步 U 的 x-条件期望，每步平均，再 12 个 episode 平均），浮点枚举 x 下全部正概率分支。
冻结后验更新（含 1e-15 下限）逐字沿用 dual.episode。与 s1 记录的框架内 J1|IMM、新版 J2 的 U_x 并列输出。
输出 experiments/v27/posthoc/d8/d8_frozen_ux_proto.json。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from experiments.cogniguard_dual_20261129 import dual as D  # noqa: E402
import d8_replay_proto as P  # noqa: E402

S1 = P.S1_G5


def ux_frozen(seed, tau, arm):
    T, x, pi0, types, q, W, held0 = D.make(seed)
    ctx, memo = D.Ctx(T, W, types, q, tau), {}
    per = []
    for seq in P.R.seqs_of(seed, q):
        level = [(1.0, dict(pi0), held0)]           # (P_x(branch), posterior, held)
        tot = 0.0
        for t, ti in enumerate(seq):
            nxt = []
            for w, pi, held in level:
                it = D.choose(arm, ctx, pi, held, ti, len(seq) - t, memo)
                M = it[4]
                for o, p in M[x].items():
                    if p <= 0:
                        continue
                    tot += w * p * (1.0 if o[0] == "R" else D.BETA if o[0] == "D" else 0.0)
                    pi2 = {y: pp * M[y].get(o, 0.0) for y, pp in pi.items() if pp * M[y].get(o, 0.0) > 1e-15}
                    nxt.append((w * p, pi2, held | {it[2]} if o[0] == "R" else held))
            level = nxt
        per.append(tot / len(seq))
    return per


def main():
    s1 = {}
    for line in open(S1):
        r = json.loads(line)
        if r.get("ok"):
            s1[(r["seed"], r["tau"], r["method"])] = r["U_x_mean_f"]
    out = []
    for seed, tau in P.UNITS:
        row = {"seed": seed, "tau": tau}
        for arm, m_new in (("IMMEDIATE", "J1|IMM"), ("OPD_UNI", "J1|OPD")):
            c0 = time.process_time()
            per = ux_frozen(seed, tau, arm)
            row[arm] = {"U_x_frozen": sum(per) / len(per), "cpu_s": round(time.process_time() - c0, 3),
                        "U_x_s1_" + m_new: s1[(seed, tau, m_new)],
                        "U_x_s1_J2" + m_new[2:]: s1[(seed, tau, "J2" + m_new[2:])]}
        out.append(row)
        print(row, flush=True)
    json.dump(out, open(HERE / "d8_frozen_ux_proto.json", "w"), indent=1)


if __name__ == "__main__":
    main()
