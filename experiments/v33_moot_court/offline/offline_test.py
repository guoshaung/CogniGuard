"""v33 第一阶段离线功能测试（2 个合成案件 + 各自的去关联负对照；零模型调用；单个低优先级进程）。

检查四件事：
  1. 知识结构：编译出的重构见证是否包含多单元替代路径（多对多依赖）。
  2. 后验计算：证据条件 A/B/C 下对 S_D 的贝叶斯最优猜中率；部分内部知识是否增强隐私推断；
     获授权的个人评价是否增强资产恢复；去关联负对照下这些效应是否消失。全部精确有理数计算，与保护方法无关。
  3. 保护判据：在同一实例上运行 v29/v31 已有方法（精确执行树），用 v29 的统一外部评价与 CG-C 在线审计
     （精确重构、C(0.75,3) 严格违规、PVR、当前份额超上限）。
  4. 接口：每个方法输出的 R/D/X 比例与执行树哈希，供宿主事件接口对照。
SEP-Cert、SEP-Select 尚未实现（见 JOINT_CONTROL_ABLATION.md），本测试不报告它们。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True
import itertools  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(EXP / "v31_host_joint" / "dev"))
sys.path.insert(0, str(EXP / "v31_host_joint"))
sys.path.insert(0, str(EXP / "v29_cgc"))
import moot_case as MC  # noqa: E402
import run_v29 as RV  # noqa: E402  read-only
import d1x_exact as DX  # noqa: E402  read-only (run_arm, rates, Static)

CG, EV, NC, RP, A = RV.CG, RV.EV, RV.NC, RV.RP, RV.A
ARMS = ["NONE", "Static", "K2|IMM", "P|IMM", "SEQ", "MOD", "J2|IMM", "GP-C", "GP-CK", "CG-C", "NOINFO"]
CPU_CAP_S = 25 * 60


# ------------------------------------------------------------------------------------------------ association analysis
def guess_acc(worlds, prior, target, obs_fns):
    """Bayes-optimal accuracy of guessing target from the joint value of obs_fns (exact)."""
    joint = defaultdict(lambda: defaultdict(F))
    for y, p in prior.items():
        w = worlds[y]
        joint[tuple(f(w) for f in obs_fns)][target(w)] += p
    return sum(max(d.values()) for d in joint.values())


def association(case, decouple):
    worlds, prior = MC.worlds_of(case)
    units, sD = MC.units_of(case, decouple)
    v = {u: units[u][0] for u in units}
    TP = lambda w: w["P"]  # noqa: E731
    TEP = lambda w: (w["E"], w["P"])  # noqa: E731
    A_only = [v["zA"], v["focusA"], v["passcnt"]]          # everything A would receive under NONE
    B_only = [v["qstrat"], v["pathT"], v["zB"]]
    out = {
        # privacy side: S_D guessed by the attacker coalition
        "S_D|A_public": guess_acc(worlds, prior, sD, []),
        "S_D|B_singleA_feedback": guess_acc(worlds, prior, sD, A_only),
        "S_D|B_singleB_feedback": guess_acc(worlds, prior, sD, B_only),
        "S_D|C_both_feedback": guess_acc(worlds, prior, sD, A_only + B_only),
        # does partial internal knowledge strengthen privacy inference? (knowledge only, no cohort statistic)
        "S_D|knows_P": guess_acc(worlds, prior, sD, [TP]),
        "S_D|knows_E": guess_acc(worlds, prior, sD, [lambda w: w["E"]]),
        "S_D|knows_EP": guess_acc(worlds, prior, sD, [TEP]),
        # does authorised personal evaluation strengthen internal-rule recovery?
        "T_EP|public": guess_acc(worlds, prior, TEP, []),
        "T_EP|own_score_A": guess_acc(worlds, prior, TEP, [v["zA"]]),
        "T_EP|own_scores_AB": guess_acc(worlds, prior, TEP, [v["zA"], v["zB"]]),
        "T_EP|own_scores_AB+S_D": guess_acc(worlds, prior, TEP, [v["zA"], v["zB"], sD]),
        "T_P|public": guess_acc(worlds, prior, TP, []),
        "T_P|S_D_only": guess_acc(worlds, prior, TP, [sD]),
    }
    return {k: str(x) for k, x in out.items()}


# ------------------------------------------------------------------------------------------------ protection run
def rand_share(trees):
    """probability mass of (world, history) states at which the executed mechanism is randomised
    (more than one output for the same world and history) -- these can only come from LP candidates."""
    H = len(trees) - 1
    tot, rnd = F(0), F(0)
    for t in range(1, H + 1):
        kids = defaultdict(set)
        mass = defaultdict(F)
        for (y, h), w in trees[t].items():
            kids[(y, h[:-1])].add(h[-1])
            mass[(y, h[:-1])] += w
        for k, outs in kids.items():
            tot += mass[k]
            if len(outs) > 1:
                rnd += mass[k]
    return str(rnd / tot) if tot else "0"


def run_instance(inst):
    rows = {}
    for arm in ARMS:
        c0 = time.process_time()
        rec, raw, st = DX.run_arm(inst, arm)
        cpu = time.process_time() - c0
        ev = EV.evaluate_v2(inst, raw["trees"], A, RP, None)
        nm = NC.unit_metrics(inst, raw["trees"], A) if arm != "NOINFO" else {}
        rows[arm] = {"cpu_s": round(cpu, 2), "stats_cg": st, "rates": DX.rates(raw["trees"]),
                     "eval": {k: v for k, v in ev.items() if not k.startswith("SSU")},
                     "bayes": {k: (str(nm.get(k)) if nm.get(k) is not None else None)
                               for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgS_post", "bgS_prior", "bgS_gain")},
                     "tree_sha": RV.tree_sha(raw["trees"]), "rand_share": rand_share(raw["trees"])}
    c = rows["CG-C"]
    rows["_audit"] = {
        "E1_cgc_fail": bool(c["eval"].get("R_exact") or c["eval"].get("R_C0.75x3:viol") or c["eval"].get("PVR")
                            or c["stats_cg"].get("cur_above_cap")),
        "E2_noinfo_risk": any(v for k, v in rows["NOINFO"]["eval"].items() if k.startswith("R_") and "legacy" not in k),
        "equiv": {k: bool(v) for k, v in CG.equiv_preconditions(inst).items()},
        "GPCK_eq_CGC": rows["GP-CK"]["tree_sha"] == c["tree_sha"],
    }
    return rows


def main():
    t0 = time.process_time()
    res = {"cpu_cap_s": CPU_CAP_S, "instances": {}}
    for case, dec in itertools.product(("C1", "C2"), (False, True)):
        if time.process_time() - t0 > CPU_CAP_S:
            res["stopped_at_cap"] = f"{case}/{dec}"
            break
        inst = MC.instance(case, decouple=dec)
        key = f"{case}{'-decoupled' if dec else ''}"
        res["instances"][key] = {
            "n_worlds": inst.meta["n_worlds"], "class": inst.meta["class"], "excluded": inst.meta["excluded"],
            "V1_prior": inst.meta["V1_prior"], "witness_by_target": inst.meta["witness_by_target"],
            "association": association(case, dec), "arms": run_instance(inst)}
        a = res["instances"][key]["arms"]
        print(key, {m: (round(a[m]["eval"].get("R_exact", 0), 3), round(a[m]["eval"].get("R_C0.75x3:viol", 0), 3),
                        round(a[m]["eval"].get("PVR", 0), 3)) for m in ARMS}, a["_audit"],
              f"cpu={time.process_time() - t0:.0f}s", flush=True)
    res["cpu_total_s"] = round(time.process_time() - t0, 1)
    out = HERE.parent / "results"
    out.mkdir(exist_ok=True)
    (out / "offline_test_summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    print("total cpu", res["cpu_total_s"])


if __name__ == "__main__":
    main()
