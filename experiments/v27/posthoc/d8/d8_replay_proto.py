"""D8 原型（不是正式恢复）：用冻结抽样随机数流 dual/out/{seed}/{e} 重放控制器，得到"冻结抽样轨迹效用"同口径数值。

冻结抽样定义（experiments/cogniguard_dual_20261129/dual.py:episode，L283-299）：
  每个 episode e：rng = random.Random(f"dual/out/{seed}/{e}")；第 t 步在当前抽样节点上由控制器给出机制 M，
  outs = list(M[x])（插入序），o_t = outs[bisect_right(cumsum(M[x][outs]), U_t * total)]，其中 U_t = rng.random()
  （random.choices(k=1, weights=...) 每次恰好消耗一次 random()，与输出个数、控制器无关）；
  效用 1 / BETA / 0（R / D / X），每步平均；单位值 = 12 个 episode 的平均。
本脚本把它写成与控制器无关的"共同随机数逆 CDF"：
  规范输出序 okey：R（按 repr(取值)）< D（按类序号：类 0 = 含支撑上 repr 最小取值的类）< X；
  冻结 LP 项的插入序恰为 [R 按 repr(取值)] + [D0, D1] + [X]，与 okey 相同；零概率输出不可能被抽到。
  旧控制器：冻结 dual.choose + 浮点累加（逐字复现冻结算术）。
  新控制器：与 s1_runner.run_unit 相同的调用（FA.run，fast），在真实执行树 trees 上沿 (x, hist) 走；
            P(o | x, hist) = trees[t+1][(x, hist+((r,o),))] / trees[t][(x, hist)]（精确 Fraction），
            o_t = okey 序下第一个累计概率 > F(U_t) 的输出。
用法：PYTHONPATH=. python -B experiments/v27/posthoc/d8/d8_replay_proto.py
只读 import 冻结代码与 s1_runner（不写任何已有文件）；输出 experiments/v27/posthoc/d8/d8_replay_proto.json。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import bisect  # noqa: E402
import gzip  # noqa: E402
import itertools  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "experiments" / "v27" / "regress"))
import s1_runner as R  # noqa: E402  (main guarded; applies the same process-local DynCls patch as the regression)
from experiments.cogniguard_dual_20261129 import dual as D  # noqa: E402

A, FA = R.A, R.FA
FROZEN_RAW = ROOT / "experiments/cogniguard_dual_20261129/results/dual_raw.json.gz"
G5_ROWS = ROOT / "results/system_validation/g5_finite_event/rows.json"
S1_G5 = ROOT / "experiments/v27/regress/results/s1_g5.jsonl"
UNITS = [(200064, 0.5), (200007, 0.5), (200007, 0.34), (200063, 0.34), (200032, 0.5), (200038, 0.5),
         (200024, 0.5), (200040, 0.5)]
OLD = {"IMMEDIATE": "J2|IMM", "OPD_UNI": "J2|OPD"}     # frozen arm -> paired new method (protocol M3)
NEW = ("J2|IMM", "J2|OPD", "J1|IMM")


def okey_frozen(o):
    return (0, repr(o[1])) if o[0] == "R" else (1, o[1]) if o[0] == "D" else (2,)


def okey_new(o):
    # R: ("R", u, v)；D: ("D", u, 类内取值元组，按 repr 排序，类 0 的首元素是支撑上 repr 最小的取值)；X: ("X",)
    return (0, repr(o[2])) if o[0] == "R" else (1, repr(o[2][0])) if o[0] == "D" else (2,)


def streams(seed):
    out = []
    for e in range(D.E):
        rng = random.Random(f"dual/out/{seed}/{e}")
        out.append([rng.random() for _ in range(D.H)])
    return out


def old_replay(seed, tau, arm, U):
    T, x, pi0, types, q, W, held0 = D.make(seed)
    ctx, memo = D.Ctx(T, W, types, q, tau), {}
    per, order_same = [], 0
    for e, seq in enumerate(R.seqs_of(seed, q)):
        pi, held, util = dict(pi0), held0, 0.0
        for t, ti in enumerate(seq):
            it = D.choose(arm, ctx, pi, held, ti, len(seq) - t, memo)
            M = it[4]
            outs = sorted(M[x], key=okey_frozen)
            order_same += outs == list(M[x])
            cum = list(itertools.accumulate(M[x][k] for k in outs))
            o = outs[bisect.bisect(cum, U[e][t] * cum[-1], 0, len(outs) - 1)]
            util += 1.0 if o[0] == "R" else D.BETA if o[0] == "D" else 0.0
            pi = {y: p * M[y].get(o, 0.0) for y, p in pi.items() if p * M[y].get(o, 0.0) > 1e-15}
            if o[0] == "R":
                held = held | {it[2]}
        per.append(util / len(seq))
    return per, order_same


def new_replay(seed, tau, method, U, rec):
    I, x, q = R.ds_unit(seed, tau)
    km, sel, mode, kappa = R.METHODS[method]
    cfg = A.Cfg(km=km, sel=sel, mode=mode, kappa=kappa)
    per, ux_same = [], 0
    for e, seq in enumerate(R.seqs_of(seed, q)):
        inst = A.wrap(f"g5/{seed}/{tau}/{e}", I, seq, seed=seed)
        I.cls.stack.clear()
        res = FA.run(inst, cfg, version="fast")
        trees = res["trees"]
        ux_same += str(R.u_at_x(I, trees, x, cfg.eta)) == rec["per_episode"][e]["U_x"]
        hist, util = (), F(0)
        for t, ti in enumerate(seq):
            r = I.types[ti][0]
            w0 = trees[t][(x, hist)]
            kids = {h[-1][1]: w / w0 for (y, h), w in trees[t + 1].items()
                    if y == x and len(h) == t + 1 and h[:t] == hist}
            assert sum(kids.values()) == 1
            outs = sorted(kids, key=okey_new)
            acc, uu, o = F(0), F(U[e][t]), outs[-1]
            for oo in outs:
                acc += kids[oo]
                if uu < acc:
                    o = oo
                    break
            util += A.U_eta(I, o, cfg.eta)
            hist = hist + ((r, o),)
        per.append(util / len(seq))
    return per, ux_same


def main():
    raw = {r["seed"]: r for r in json.load(gzip.open(FROZEN_RAW, "rt"))}
    g5 = {(r["seed"], r["tau"]): r for r in json.load(open(G5_ROWS))}
    s1 = {}
    for line in open(S1_G5):
        r = json.loads(line)
        if r.get("ok"):
            s1[(r["seed"], r["tau"], r["method"])] = r
    out = []
    for seed, tau in UNITS:
        U = streams(seed)
        row = {"seed": seed, "tau": tau, "old": {}, "new": {}}
        for arm in OLD:
            c0 = time.process_time()
            per, osame = old_replay(seed, tau, arm, U)
            fr = raw[seed]["res"][str(tau)]["arms"][arm]
            row["old"][arm] = {"u_sampled": per, "mean": sum(per) / len(per),
                               "exact_equal_dual_raw_per_episode": per == fr["per_episode"],
                               "max_abs_diff": max(abs(a - b) for a, b in zip(per, fr["per_episode"])),
                               "equal_g5_rows_frozen_utility": abs(sum(per) / len(per) - g5[(seed, tau)]["frozen"][arm]["utility"]) < 1e-12,
                               "frozen_insertion_order_equals_okey_steps": osame,
                               "cpu_s": round(time.process_time() - c0, 3)}
        for m in NEW:
            rec = s1[(seed, tau, m)]
            c0 = time.process_time()
            per, uxs = new_replay(seed, tau, m, U, rec)
            row["new"][m] = {"u_sampled": [str(p) for p in per], "mean": float(sum(per) / len(per)),
                             "U_x_mean_recorded": rec["U_x_mean_f"], "U_x_reproduced_episodes": uxs,
                             "cpu_s_replay": round(time.process_time() - c0, 3), "cpu_s_s1_recorded": rec["cpu_s"]}
        out.append(row)
        print(seed, tau, {a: (v["exact_equal_dual_raw_per_episode"], round(v["mean"], 4)) for a, v in row["old"].items()},
              {m: (v["U_x_reproduced_episodes"], round(v["mean"], 4), round(v["U_x_mean_recorded"], 4), v["cpu_s_replay"])
               for m, v in row["new"].items()}, flush=True)
    json.dump({"units": out, "python": sys.version}, open(HERE / "d8_replay_proto.json", "w"), indent=1)


if __name__ == "__main__":
    main()
