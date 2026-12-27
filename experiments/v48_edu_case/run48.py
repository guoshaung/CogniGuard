"""V48 离线小规模 pilot（零模型调用；只复用已有方法实现，不新增规划算法）。

用法：python -B run48.py <seed> [<seed> ...]
方法（全部使用同一实例、同一候选菜单、同一真实性要求、同一 U_η，只改变保护机制）：
  NONE、ALLX、Static、K2|IMM（只保护知识）、P|IMM（只保护隐私）、SEQ、MOD、J2|IMM、GP-C、CG-C、CG-C@k1，
  以及 V32 Q-J 分离基线 SEP-Cert、SEP-Select、B4mix-same（只读复用 v32 sep_baselines）。
负对照（纯后处理/口径扰动）：请求顺序、同请求内候选顺序（并列最优解）、阈值（τ=1/2、CG-A、CG-B）、先验误设。
指标：v29 evaluate_v2（R_exact、C(0.75,3) 违例、PVR）；联盟视图猜中率；代理效用；客观任务指标（见 objective.py）。
执行树不落盘；结果写 results/case_<seed>.json。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
import hashlib  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
for p in (HERE, EXP / "v31_host_joint" / "dev", EXP / "v31_host_joint", EXP / "v29_cgc"):
    sys.path.insert(0, str(p))
import edu48 as C  # noqa: E402
import objective as OBJ  # noqa: E402
import d1x_exact as DX  # noqa: E402  read-only
import methods as V25  # noqa: E402  read-only

EV, A, RP, CG = DX.EV, DX.A, DX.RP, DX.CG
V32 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v32-algorithm-enhancement/experiments/v32_algorithm_enhancement")
OUT = HERE / "results"
COAL = [(0,), (1,), (0, 1)]


def run(inst, arm):
    if arm == "NONE":
        def f(G, ti, t):
            r, opts = inst.I.types[ti]
            u = opts[0]
            return [(G, {y: {("R", u, inst.I.val[u][y]): F(1)} for y in inst.I.agg(G)})]
        trees, _ = V25.build_tree(inst.I, inst.seq, f)
        return trees
    if arm in ("SEP-Cert", "SEP-Select", "B4mix-same"):
        if str(V32) not in sys.path:
            sys.path.insert(0, str(V32))
        import sep_baselines as SB  # noqa: E402  read-only
        trees, _ = SB.run_method(inst, arm)
        return trees
    if arm.startswith("CG-") or arm in CG.ARMS_GP:
        pol = {**CG.ARMS_CG, **CG.ARMS_GP}[arm]
        _, raw, _ = CG.run(inst, pol)
        return raw["trees"]
    _, raw, _ = DX.run_arm(inst, arm)
    return raw["trees"]


def tree_sha(trees):
    return hashlib.sha256(repr(sorted((repr(k), str(v)) for k, v in trees[-1].items())).encode()).hexdigest()[:16]


def view_risk(inst, trees, prior=None):
    W = inst.worlds
    fin = trees[-1]
    fns = {"T_map": lambda w: (w["m1"], w["m2"]), "T_m1": lambda w: w["m1"], "S": C.secret}
    res = {}
    for c in COAL:
        groups = defaultdict(lambda: defaultdict(F))
        for (y, h), w in fin.items():
            if prior is not None:
                w = w * prior[y] / inst.I.prior[y]
            groups[tuple(o for r, o in h if r in c)][y] += w
        for tid, tf in fns.items():
            acc, exact, over = F(0), F(0), F(0)
            for g in groups.values():
                d = defaultdict(F)
                for y, w in g.items():
                    d[tf(W[y])] += w
                z = sum(d.values())
                acc += max(d.values())
                if len(d) == 1:
                    exact += z
                if max(d.values()) / z > F(3, 4):
                    over += z
            res[(c, tid)] = (acc, exact, over)
    out = {}
    for tid in fns:
        out[f"guess_{tid}_k1"] = max(res[((r,), tid)][0] for r in (0, 1))
        out[f"guess_{tid}_k2"] = res[((0, 1), tid)][0]
        out[f"exact_{tid}_k1"] = max(res[((r,), tid)][1] for r in (0, 1))
        out[f"exact_{tid}_k2"] = res[((0, 1), tid)][1]
        out[f"over34_{tid}_k1"] = max(res[((r,), tid)][2] for r in (0, 1))
        out[f"over34_{tid}_k2"] = res[((0, 1), tid)][2]
    return out


def registered_eval(inst, trees):
    ev = EV.evaluate_v2(inst, trees, A, RP, None)
    return {k: ev.get(k) for k in ("R_exact", "R_C0.75x3:viol", "PVR")}


def metrics(inst, trees, eval_inst=None, prior=None):
    ei = eval_inst or inst
    m = {"tree_sha": tree_sha(trees)}
    if prior is None:
        m.update(registered_eval(ei, trees))
        m.update(OBJ.service(ei, trees))
    m.update(view_risk(ei, trees, prior))
    return m


R = C.REQ
ORDERS = {"reversed": list(reversed(R)),
          "plans_first": [R[3], R[4], R[0], R[1], R[2]],
          "practice_first": [R[2], R[0], R[1], R[3], R[4]]}
OPT_REV = [(r, t, list(reversed(us))) for r, t, us in R]


def reweight(trees, src, dst):
    return [{k: w * dst.I.prior[k[0]] / src.I.prior[k[0]] for k, w in t.items()} for t in trees]


def tilt_prior(inst):
    i1, i2 = inst.case["items"]
    p = {}
    for y, w in enumerate(inst.worlds):
        q = (F(1, 2) if w["m1"] == i1["true_m"] else F(1, 4)) * (F(1, 2) if w["m2"] == i2["true_m"] else F(1, 4))
        p[y] = q * F(1, 2)
    z = sum(p.values())
    return {y: v / z for y, v in p.items()}


def ser(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {str(k): ser(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [ser(v) for v in x]
    return x


MAIN = ["NONE", "ALLX", "Static", "K2|IMM", "P|IMM", "SEQ", "MOD", "J2|IMM", "GP-C", "CG-C",
        "SEP-Cert", "SEP-Select", "B4mix-same"]


def one(seed):
    t0 = time.process_time()
    inst = C.instance(seed)
    out = {"seed": seed, "case": inst.case,
           "meta": {k: inst.meta[k] for k in ("n_worlds", "class", "excluded", "V1_prior", "witness_by_target")},
           "true_worlds": inst.true_worlds, "runs": {}}

    def rec(name, fn):
        c0 = time.process_time()
        try:
            m = fn()
        except Exception as e:  # recorded, never hidden
            m = {"error": repr(e)[:300]}
        m["cpu_s"] = round(time.process_time() - c0, 2)
        out["runs"][name] = m
        print(seed, name, m.get("cpu_s"), {k: (round(float(v), 4) if isinstance(v, F) else v) for k, v in m.items()
                                            if k in ("R_exact", "R_C0.75x3:viol", "PVR", "U_proxy", "obj_diag_map25",
                                                     "obj_interv_match", "guess_T_map_k2", "guess_S_k2", "error")},
              flush=True)

    for arm in MAIN:
        rec(f"main/{arm}", lambda arm=arm: metrics(inst, run(inst, arm)))
    inst1 = C.instance(seed, k=1)
    rec("main/CG-C@k1", lambda: metrics(inst1, run(inst1, "CG-C"), eval_inst=inst))
    for oname, req in ORDERS.items():
        io = C.instance(seed, req=req)
        for arm in ("CG-C", "MOD", "K2|IMM"):
            rec(f"order/{oname}/{arm}", lambda io=io, arm=arm: metrics(io, run(io, arm)))
    io = C.instance(seed, req=OPT_REV)
    for arm in ("CG-C", "K2|IMM", "P|IMM"):
        rec(f"tie/option_order_reversed/{arm}", lambda arm=arm: metrics(io, run(io, arm)))
    it = C.instance(seed, tau=F(1, 2))
    rec("thresh/tau1_2/CG-C", lambda: metrics(it, run(it, "CG-C")))
    rec("thresh/tau1_2/K2|IMM", lambda: metrics(it, run(it, "K2|IMM")))
    for arm in ("CG-A", "CG-B"):
        rec(f"thresh/{arm}", lambda arm=arm: metrics(inst, run(inst, arm)))
    ip = C.instance(seed, p_w1=F(1, 3))
    rec("prior/P1_ctrl_w1_1_3/CG-C", lambda: metrics(inst, reweight(run(ip, "CG-C"), ip, inst)))
    tp = tilt_prior(inst)
    for arm in ("CG-C", "NONE", "K2|IMM"):
        rec(f"prior/P2_attacker_tilted/{arm}", lambda arm=arm: metrics(inst, run(inst, arm), prior=tp))
    out["cpu_total_s"] = round(time.process_time() - t0, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"case_{seed}.json").write_text(json.dumps(ser(out), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    for s in sys.argv[1:]:
        one(int(s))
