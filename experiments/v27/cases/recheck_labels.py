"""v27 cases 任务 1 + 任务 3：复核 DEV_REPORT §2.3 的 S4/S5 计数（NEW 680000–680199），并计算 D3 决策信道风险标签。

不是新实验：只在已有开发实例上做确定性重算（NEW 种子 680000–680199 由 v26 algos.new_dev_instance 按原生成器
确定性重建；V25 的 50 个开发实例由 v26 dev_run.make 重建），不构造新数据，不碰正式种子段，不调用 LLM / 付费 API。
只读 import（不修改）：v26 impl/{algos,dev_run}.py，v25 proto/{gen,methods}.py，v24 km2.py，v23 fengine.py。

运行（worktree 根目录）：
    PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/cases/recheck_labels.py
输出：experiments/v27/cases/results/recheck_labels.jsonl（每实例一行）

主要分析（同控制器配对，opd_attr 的方法）：对每个选择规则 pol ∈ {IMMEDIATE, OPD_UNI}，用 v23 fengine
Inst.build(seq, pol, mode)，mode ∈ {joint, comb, prob}（KM-v1 = 实例自身的 x1 计量），得到 J1 / K1-only / P-only，
三者共用同一控制器、同一候选集、同一平局规则。S4 / S5 用本文件自己写的判定（不调用 algos.s4_s5）：
    premise^σ = K-only 在 σ 下无违规 ∧ P-only 无后验违规；S4^σ = premise ∧ (J 在 σ 下违规 ∨ J 有后验违规)
    S5^σ      = J 的知识侧事件 (视图, 目标, 世界) 或后验侧事件 (视图, 世界) 既不在 K-only 也不在 P-only 中
另外独立地用 v26 algos.run 重跑 K1 / P / J1（两个 sel）并核对最终树与 fengine 逐项相同（交叉核对实现）。
补充：不配对比较（J1-OPD 对 K1-IMM / P-IMM，即 v25 PILOT 的口径）。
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
sys.path.insert(0, str(EXP / "v26_algo" / "impl"))
import algos as A  # noqa: E402  (inserts v25 proto, v24 semantics, v23 fusion_risks)
import methods as V25  # noqa: E402
from km2 import init_key, km2_branches  # noqa: E402

POLS = {"IMM": "IMMEDIATE", "OPD": "OPD_UNI"}
MODES = ("joint", "comb", "prob")


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


def specs():
    out = [("V25", ("L1", s)) for s in range(650000, 650020)]
    import gen
    out += [("V25", ("L2", (tpl, s))) for tpl in gen.L2 for s in range(650100, 650103)]
    out += [("V25", ("CTRL", s)) for s in range(650200, 650204)]
    out += [("V25", ("L3", k)) for k in ("T3b", "P4a")]
    out += [("NEW", sd) for sd in range(680000, 680200)]
    return out


def make(spec):
    kind, arg = spec
    if kind == "NEW":
        return A.new_dev_instance(arg)
    return A.v25_instance(arg)


# ------------------------------------------------------------------------------------------------ audits
def audit(inst, trees):
    I = inst.I
    final = trees[-1]
    k1, n1 = V25.km1_events(inst, final, I.views_comb)
    k2, n2, causes = V25.km2_events(inst, final, I.views_comb)
    pv, pe, pn = V25.p_events(I, trees, inst.seq, I.views_prob)
    mass = lambda ns: sum((final[n] for n in ns), F(0))                                    # noqa: E731
    br = km2_branches(inst.M, final, I.views_comb)
    return {"km1_mass": mass(n1), "km2_mass": mass(n2), "p_viol": pv, "km1_events": k1, "km2_events": k2,
            "p_events": pe, "km2_causes": causes, "n_dec_branches": sum(b["cause"] == "decision" for b in br),
            "n_con_branches": sum(b["cause"] == "content" for b in br), "U": I.utility(trees)}


def s4s5(J, K, P):
    out = {}
    for sig, mk, ek in (("v1", "km1_mass", "km1_events"), ("v2", "km2_mass", "km2_events")):
        prem = K[mk] == 0 and P["p_viol"] == 0
        fail = J[mk] > 0 or J["p_viol"] > 0
        newK = {e: w for e, w in J[ek].items() if e not in K[ek] and e not in P[ek]}
        newP = {e: w for e, w in J["p_events"].items() if e not in K["p_events"] and e not in P["p_events"]}
        inP = {e: w for e, w in J[ek].items() if e in P[ek]}
        inK = {e: w for e, w in J[ek].items() if e in K[ek]}
        out[sig] = {"premise": prem, "premK": K[mk] == 0, "premP": P["p_viol"] == 0, "J_fail": fail,
                    "S4": bool(prem and fail), "S5": bool(newK or newP),
                    "S5_K_mass": sum(newK.values(), F(0)), "S5_P_mass": sum(newP.values(), F(0)),
                    "J_events": len(J[ek]), "J_events_in_P": len(inP), "J_events_in_K": len(inK),
                    "J_events_new": len(newK)}
    return out


# ------------------------------------------------------------------------------------------------ D3 labels
def d3_structural(inst):
    """D3-S（只依赖实例结构与候选/信道结构，不运行任何方法）。

    对每一步 t（请求者 r，类型的候选选项 opts）：
      (a) 隐私约束绑定：在先验（根节点）上，存在某个选项 u，其确定性 R 信道不满足后验约束（fengine det_ok 为假），
          即任何满足后验约束且非平凡的机制都必须让输出类型（R / D / X / 混合）随世界变化；
      (b) 决策信道可钉死知识单元：存在受保护视图 c ∋ r（|c| ≤ k_comb）和 c 的"最大内容划分"Π_{c,t}（初始单元 ×
          c 的成员在第 0..t 步所请求的全部选项单元的真值）中的某个格 C，以及秘密取值 s，使得
          C ∩ {S = s} 上新重构出某个 KM-v2 见证（目标），而 C 本身与 c 的初始格都没有重构它。
          也就是：输出类型若只携带秘密 S 的信息（这是后验约束迫使的最小世界依赖），叠加内容就足以钉死受保护单元。
    D3-S = ∃t: (a) ∧ (b)，(a) 与 (b) 在同一步 t。另报告 a_any、b_any（不要求同一步）。"""
    I, M, seq = inst.I, inst.M, inst.seq
    root = {(y, ()): I.prior[y] for y in I.Y}
    Ypos = [y for y in I.Y if I.prior[y] > 0]
    rec = M.reconstructed
    init_cache = {}

    def init_rec(c, ik):
        if (c, ik) not in init_cache:
            cell = frozenset(y for y in Ypos if init_key(I, c, y) == ik)
            init_cache[(c, ik)] = rec(cell)
        return init_cache[(c, ik)]

    per_step = []
    for t, ti in enumerate(seq):
        r, opts = I.types[ti]
        cons = I.cons(root, r)
        bind = []
        for u in opts:
            base = I.agg(root)
            Rm = {y: ("R", u, I.val[u][y]) for y in base}
            if not I.det_ok(cons, Rm):
                bind.append(u)
        hits = []
        for c in I.views_comb:
            if r not in c:
                continue
            units = sorted({u for s in range(t + 1) if I.types[seq[s]][0] in c for u in I.types[seq[s]][1]})
            cells = defaultdict(set)
            for y in Ypos:
                cells[(init_key(I, c, y), tuple(I.val[u][y] for u in units))].add(y)
            for k, C in cells.items():
                pre = init_rec(c, k[0]) | rec(frozenset(C))
                for s in sorted({I.sec[y] for y in C}, key=repr):
                    sub = frozenset(y for y in C if I.sec[y] == s)
                    if sub == C:
                        continue
                    new = rec(sub) - pre
                    if new:
                        hits.append({"view": c, "cell_size": len(C), "s": s, "sub_size": len(sub),
                                     "targets": sorted({repr(M.wits[i][0]) for i in new})})
        per_step.append({"t": t, "r": r, "binding_options": bind, "a": bool(bind), "b": bool(hits),
                         "b_hits": hits[:6], "n_b_hits": len(hits)})
    return {"D3S": any(s["a"] and s["b"] for s in per_step), "a_any": any(s["a"] for s in per_step),
            "b_any": any(s["b"] for s in per_step), "steps": per_step}


def d3_component(P):
    """D3-P（诊断用，依赖基线组件 P-only 的运行结果，不依赖被评测的 Joint 方法）：
    同一控制器下 P-only 的最终树上存在原因为"决策"的 KM-v2 违规分支。"""
    return {"D3P": P["n_dec_branches"] > 0, "P_km2_any": P["km2_mass"] > 0, "P_km2_mass": P["km2_mass"],
            "P_dec_branches": P["n_dec_branches"], "P_con_branches": P["n_con_branches"]}


# ------------------------------------------------------------------------------------------------ worker
def worker(spec):
    t0 = time.time()
    inst = make(spec)
    I = inst.I
    meta = inst.meta
    rec = {"spec": fs(spec), "set": spec[0], "name": inst.name, "class": meta.get("class"),
           "layer": meta.get("layer"), "template": meta.get("template"), "asset": meta.get("asset"),
           "n_worlds": len(I.Y), "H": len(inst.seq)}
    res, trees_f = {}, {}
    for tag, pol in POLS.items():
        for mode in MODES:
            trees, _ = I.build(inst.seq, pol, mode)
            trees_f[(tag, mode)] = trees
            res[(tag, mode)] = audit(inst, trees)
    # cross-check: v26 algos runs (K1 / P / J1) give the same final trees as fengine
    ident = {}
    for tag, pol in POLS.items():
        sel = "IMMEDIATE" if tag == "IMM" else "OPD"
        ctx = A.Ctx(inst)
        for mode, cfg in (("comb", A.Cfg("v1", sel, "comb")), ("prob", A.Cfg("v1", sel, "prob")),
                          ("joint", A.Cfg("v1", sel, "joint"))):
            trees, _, _ = A.build(ctx, inst.seq, cfg)
            ident[f"{tag}.{mode}"] = trees[-1] == trees_f[(tag, mode)][-1]
    rec["algos_eq_fengine"] = ident
    rec["paired"] = {tag: s4s5(res[(tag, "joint")], res[(tag, "comb")], res[(tag, "prob")]) for tag in POLS}
    # supplement: unpaired (v25 pilot style) -- J1-OPD against the IMMEDIATE components
    rec["unpaired_OPD_vs_IMMcomp"] = s4s5(res[("OPD", "joint")], res[("IMM", "comb")], res[("IMM", "prob")])
    rec["runs"] = {f"{tag}.{mode}": {k: res[(tag, mode)][k] for k in ("km1_mass", "km2_mass", "p_viol", "U",
                                                                       "n_dec_branches", "n_con_branches")}
                   for tag in POLS for mode in MODES}
    rec["J1_km2_causes"] = {tag: res[(tag, "joint")]["km2_causes"] for tag in POLS}
    rec["D3S"] = d3_structural(inst)
    rec["D3P"] = {tag: d3_component(res[(tag, "prob")]) for tag in POLS}
    rec["wall_s"] = time.time() - t0
    return fs(rec)


def main(procs=9):
    import multiprocessing as mp
    out = HERE / "results" / "recheck_labels.jsonl"
    out.parent.mkdir(exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            done.add(json.dumps(json.loads(line)["spec"]))
    sp = [s for s in specs() if json.dumps(fs(s)) not in done]
    print(f"{len(sp)} to run", flush=True)
    t0 = time.time()
    with mp.get_context("spawn").Pool(procs, maxtasksperchild=4) as pool, out.open("a") as fh:
        for rec in pool.imap_unordered(worker, sp):
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            print(f"{rec['name']:42s} {rec['wall_s']:6.1f}s eq={all(rec['algos_eq_fengine'].values())}", flush=True)
    print("total", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
