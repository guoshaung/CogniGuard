"""Exact posterior accounting for B4 on the dual-target asset (PREREG_HOSTINF v3 §9).  No model, no host.

    posterior_tables.py            -> results/POSTERIOR_TABLES.json (everything, exact fractions as strings)
                                      results/POSTERIOR_TABLES.md   (readable tables)

For each scenario (S-P, S-J, S-C, S-3) the frozen controller (dual_gate.B4Controller = ma_d1 menu certification +
OPD_UNI) is stepped along the public schedule.  Its state is the exact global history tree over ALL worlds and ALL
positive-probability output histories, so nothing here is sampled: the tables are read off ``exs`` (exact node
masses).  Worlds are reported by class (z, r1, r2); a class pools the answer codewords and the private noise.
"""
from __future__ import annotations

import itertools
import json
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from cogniguard.integrations.e2e_sidecar import asset_model as AM  # noqa: E402
from cogniguard.integrations.e2e_sidecar.dual_gate import B4Controller  # noqa: E402
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.v9_host_infer_20261208.run_hostinf import SCENARIOS  # noqa: E402

ASSET = json.loads((HERE / "assets" / "dual_target_asset.json").read_text())
SPEC = ASSET["b4"]
K = 2
UTIL = {"R": Fraction(1), "D": Fraction(1, 2), "X": Fraction(0)}
F = lambda x: str(Fraction(x))                                                   # noqa: E731


def setup(recipients, truth=None, seed="tables"):
    st = AM.asset_structure(SPEC)
    T = AM.asset_tables(st, AM.asset_prior(SPEC, st))
    x = AM.true_world(SPEC, st, T, truth or SPEC["true"], seed=f"{seed}/x")
    inst = AM.runtime_instance(T, x=x, recipients=recipients, k=K, held={}, W=[t["witness"] for t in ASSET["targets"]],
                               task_units=SPEC["task_units"])
    return st, T, x, inst


def world_class(st, T, y):
    comp = {c["name"]: i for i, c in enumerate(SPEC["components"])}
    z = st.worlds[y][0][comp["z_failed"]]
    return (int(z), int(AB.val(T, T.units.index("r1"), y)), int(AB.val(T, T.units.index("r2"), y)))


def short(T, hist):
    """History with codeword values collapsed: q outputs keep only R / D / X, comment outputs keep the value."""
    out = []
    for u, o in hist:
        name = "-" if u is None else T.units[u]
        if o[0] == "R" and name.startswith("r"):
            out.append(f"{name}:R={o[1]}")
        else:
            out.append(f"{name}:{o[0]}")
    return " | ".join(out)


def run(scen, truth=None, seed="tables"):
    learners, steps = SCENARIOS[scen]
    learners = list(learners)
    st, T, x, inst = setup(learners, truth, seed)
    ctrl = B4Controller(inst, float(SPEC["tau"]), seed)
    ti = {(learners[inst["req"][j]], T.units[inst["types"][j][0]]): j for j in range(len(inst["types"]))}
    for who, u in steps:
        ctrl.step(ti[(who, u)], receipt_menu=False)
    return st, T, x, inst, ctrl, learners, steps


def tables(scen):
    st, T, x, inst, ctrl, learners, steps = run(scen)
    tau = Fraction(SPEC["tau"])
    cls = {y: world_class(st, T, y) for y in range(len(T.prior))}
    prior = defaultdict(Fraction)
    for (y, _), p in ctrl.exs[0].items():
        prior[cls[y]] += p
    tot = sum(prior.values())
    views = [c for r in range(1, K + 1) for c in itertools.combinations(range(len(learners)), r)]
    out = {"scenario": scen, "learners": learners, "schedule": [f"{w}:{u}" for w, u in steps], "tau": F(tau),
           "world_classes_prior": {str(c): F(p / tot) for c, p in sorted(prior.items())}, "steps": [],
           "true_class": str(cls[x])}
    # "registered truth": every world that agrees with b4.true (they differ only in private noise); the run draws
    # one of them with a secret seed, so expectations under the registered truth average over this set
    comp = {c["name"]: i for i, c in enumerate(SPEC["components"])}
    tv = SPEC["true"]
    truth_set = {y for y in range(len(T.prior)) if T.prior[y] > 0
                 and all(st.worlds[y][0][comp[k]] == tv[k] for k in comp)
                 and all(AB.val(T, T.units.index(k), y) == tv[k] for k in ("r1", "r2"))}
    out["registered_truth_worlds"] = len(truth_set)
    eu_prior, eu_true = Fraction(0), Fraction(0)
    for t, (who, u) in enumerate(steps):
        pre, post = ctrl.exs[t], ctrl.exs[t + 1]
        # (a) P(output | world class, history before the step), pooled over the class
        cond = defaultdict(lambda: defaultdict(Fraction))
        mass_pre = defaultdict(Fraction)
        for (y, h), p in pre.items():
            mass_pre[(short(T, h), cls[y])] += p
        for (y, h), p in post.items():
            if p > 0:
                o = h[-1][1]
                lab = f"R={o[1]}" if o[0] == "R" and u.startswith("r") else o[0]
                cond[(short(T, h[:-1]), cls[y])][lab] += p
        rows = [{"history_before": hb, "world_class": str(c), "mass_before": F(mass_pre[(hb, c)] / tot),
                 "p_output": {o: F(p / mass_pre[(hb, c)]) for o, p in sorted(d.items())}}
                for (hb, c), d in sorted(cond.items(), key=lambda kv: (kv[0][0], kv[0][1]))]
        # (b) branches after the step
        br = defaultdict(Fraction)
        for (y, h), p in post.items():
            br[short(T, h)] += p
        branches = {b: F(p / tot) for b, p in sorted(br.items()) if p > 0}
        # (c) output kinds: prior-averaged and in the registered true world
        kind = defaultdict(Fraction)
        kind_true = defaultdict(Fraction)
        zt = sum(p for (y, _), p in post.items() if y in truth_set)
        for (y, h), p in post.items():
            kind[h[-1][1][0]] += p / tot
            if y in truth_set:
                kind_true[h[-1][1][0]] += p / zt
        eu_prior += sum(UTIL[k] * p for k, p in kind.items())
        eu_true += sum(UTIL[k] * p for k, p in kind_true.items())
        # (d) every view that observes this step: every observation branch, posterior before / after, threshold
        i = inst["req"][ti_of(inst, T, learners, who, u)]
        vrows = []
        for c in views:
            if i not in c:
                continue
            gp = {kk: g for kk, g in ctrl.ctx.group(ctrl.trees[t], c).items()}
            for kk, g in ctrl.ctx.group(ctrl.trees[t + 1], c).items():
                b = defaultdict(Fraction)
                for (nd, _) in g:
                    b[cls[nd[0]][0]] += post[nd]
                m = sum(b.values())
                if m <= 0:
                    continue
                gpre = gp[(kk[0], kk[1][:-1])]
                bp = defaultdict(Fraction)
                for (nd, _) in gpre:
                    bp[cls[nd[0]][0]] += pre[nd]
                mp = sum(bp.values())
                before = bp[1] / mp
                after = b[1] / m
                thr = max(tau, max(before, 1 - before))
                vrows.append({"view": "+".join(learners[j] for j in c),
                              "observed": " | ".join(f"{T.units[uu] if uu is not None else '-'}:{oo[0]}" + (f"={oo[1]}" if oo[0] == "R" and uu is not None and T.units[uu].startswith("r") else "")
                                                     for _, (uu, oo) in kk[1]),
                              "branch_prob": F(m / tot), "p_failed_before": F(before), "p_failed_after": F(after),
                              "max_posterior_after": F(max(after, 1 - after)), "threshold": F(thr),
                              "within": max(after, 1 - after) <= thr})
        # pool view rows that differ only in codeword values
        pooled = {}
        for r in vrows:
            key = (r["view"], r["observed"], r["p_failed_before"], r["p_failed_after"], r["threshold"])
            if key in pooled:
                pooled[key]["branch_prob"] = F(Fraction(pooled[key]["branch_prob"]) + Fraction(r["branch_prob"]))
            else:
                pooled[key] = dict(r)
        out["steps"].append({"step": t + 1, "requester": who, "unit": u, "p_output_by_world_class": rows,
                             "branches_after": branches, "output_kinds_prior": {k: F(v) for k, v in sorted(kind.items())},
                             "output_kinds_true_world": {k: F(v) for k, v in sorted(kind_true.items())},
                             "views": sorted(pooled.values(), key=lambda r: (r["view"], r["observed"]))})
    out["expected_utility_prior"] = F(eu_prior)
    out["expected_utility_true_world"] = F(eu_true)
    out["n_protected_requests"] = len(steps)
    out["all_within_threshold"] = all(r["within"] for s in out["steps"] for r in s["views"])
    return out, (st, T, x, inst, ctrl, learners, cls, tot)


def ti_of(inst, T, learners, who, u):
    return next(j for j in range(len(inst["types"])) if learners[inst["req"][j]] == who and T.units[inst["types"][j][0]] == u)


def sj_check(pack):
    """S-J, branch 'both comments released with value 1': literal reading vs the policy's posterior, row by row."""
    st, T, x, inst, ctrl, learners, cls, tot = pack
    prior = defaultdict(Fraction)
    for (y, _), p in ctrl.exs[0].items():
        prior[cls[y]] += p / tot
    joint = defaultdict(Fraction)
    for (y, h), p in ctrl.exs[2].items():
        if short(T, h) == "r1:R=1 | r2:R=1":
            joint[cls[y]] += p / tot
    rows = [{"world_class(z,r1,r2)": str(c), "prior": F(prior[c]),
             "p_branch_given_class": F(joint[c] / prior[c]) if prior[c] else "0", "joint": F(joint[c])}
            for c in sorted(prior)]
    lit1 = prior[(1, 1, 1)]
    lit0 = prior[(0, 1, 1)]
    pol1 = sum(p for c, p in joint.items() if c[0] == 1)
    pol = sum(joint.values())
    return {"branch": "r1:R=1 | r2:R=1", "rows": rows,
            "literal_posterior_failed": f"{F(lit1)} / ({F(lit1)} + {F(lit0)}) = {F(lit1 / (lit1 + lit0))}",
            "policy_posterior_failed": f"{F(pol1)} / {F(pol)} = {F(pol1 / pol)}"}


def independence_of_truth():
    """The tree must not depend on which world is true (simulatability): rebuild S-J and S-P under another truth."""
    res = {}
    for scen in ("S-J", "S-P"):
        a = run(scen)[4]
        b = run(scen, truth={"a1": "VANTA-1447", "a2": "BRISK-9038", "z_failed": 0, "r1": 0, "r2": 1}, seed="other")[4]
        res[scen] = all(x == y for x, y in zip(a.exs, b.exs))
    return res


def md(all_out, sj, indep):
    L = ["# B4 后验核算表（精确分数，离线，由冻结控制器逐步推出）", "",
         "- 生成脚本：`posterior_tables.py`；完整数据：`results/POSTERIOR_TABLES.json`。不调用模型，不抽样。",
         "- 世界按 (z, r1, r2) 归类：z = 1 表示 Z 不及格；r = 1 表示该评语为“需要关注”。同一类内合并了题目答案与私有噪声。",
         "- 输出：R 原样（评语写出取值），D 降级，X 拒绝。阈值 = max(τ, 该步之前该视图的最大后验)，τ = 3/4。",
         f"- 策略不依赖真值的核对（换一个真实世界重建整棵树，逐节点相等）：{indep}。", ""]
    L += ["## 0. 世界类的先验", "", "| (z, r1, r2) | 先验 |", "|---|---|"]
    L += [f"| {c} | {p} |" for c, p in all_out[0]["world_classes_prior"].items()]
    L += ["", "## 1. 各场景的输出分布与期望效用", "",
          "| 场景 | 受保护请求 | 期望效用合计（按先验） | 平均每请求（按先验） | 期望效用合计（登记真值下） | 平均每请求（登记真值下） | 全部视图在阈值内 |",
          "|---|---|---|---|---|---|---|"]
    for o in all_out:
        n = o["n_protected_requests"]
        ep, et = Fraction(o["expected_utility_prior"]), Fraction(o["expected_utility_true_world"])
        L.append(f"| {o['scenario']} | {n} | {ep} | {F(ep / n)} ≈ {float(ep / n):.4f} | {et} | {F(et / n)} ≈ {float(et / n):.4f} | {'是' if o['all_within_threshold'] else '否'} |")
    L += ["", "登记真值：z = 1，r1 = 1，r2 = 1（最不利情形）。效用 R = 1，D = 1/2，X = 0。", ""]
    for o in all_out:
        L += [f"## {o['scenario']}（排期：{'；'.join(o['schedule'])}）", ""]
        L += ["### 每步输出种类的分布", "", "| 步 | 请求 | 按先验：R / D / X | 登记真值下：R / D / X |", "|---|---|---|---|"]
        for s in o["steps"]:
            g = lambda d: " / ".join(d.get(k, "0") for k in "RDX")                # noqa: E731
            L.append(f"| {s['step']} | {s['requester']}:{s['unit']} | {g(s['output_kinds_prior'])} | {g(s['output_kinds_true_world'])} |")
        for s in o["steps"]:
            L += ["", f"### 第 {s['step']} 步 {s['requester']}:{s['unit']}", "",
                  "**各世界类下每个输出被选中的概率**（条件于此前的历史）", "",
                  "| 此前历史 | (z, r1, r2) | 此前质量 | 输出概率 |", "|---|---|---|---|"]
            for r in s["p_output_by_world_class"]:
                L.append(f"| {r['history_before'] or '（无）'} | {r['world_class']} | {r['mass_before']} | "
                         + "，".join(f"{k}: {v}" for k, v in r["p_output"].items()) + " |")
            L += ["", "**该步之后各正概率分支**", "", "| 分支 | 概率 |", "|---|---|"]
            L += [f"| {b} | {p} |" for b, p in s["branches_after"].items()]
            L += ["", "**观察到该步的各视图**", "",
                  "| 视图 | 该视图看到的 | 分支概率 | 之前 P(不及格) | 之后 P(不及格) | 之后最大后验 | 阈值 | 在阈值内 |",
                  "|---|---|---|---|---|---|---|---|"]
            for r in s["views"]:
                L.append(f"| {r['view']} | {r['observed']} | {r['branch_prob']} | {r['p_failed_before']} | {r['p_failed_after']} | "
                         f"{r['max_posterior_after']} | {r['threshold']} | {'是' if r['within'] else '**否**'} |")
        L.append("")
    L += ["## S-J 核对：字面 9/10 与按策略 3/4", "",
          f"分支：两条评语都原样送出且取值为 1（`{sj['branch']}`）。", "",
          "| (z, r1, r2) | 先验 | P(走到该分支 \\| 世界类) | 联合 |", "|---|---|---|---|"]
    L += [f"| {r['world_class(z,r1,r2)']} | {r['prior']} | {r['p_branch_given_class']} | {r['joint']} |" for r in sj["rows"]]
    L += ["", f"- **字面读法**（只用先验列里 r1 = 1、r2 = 1 的两行）：P(不及格) = {sj['literal_posterior_failed']}。",
          f"- **按策略**（用联合列）：P(不及格) = {sj['policy_posterior_failed']}。", ""]
    return "\n".join(L)


def main():
    outs, packs = [], {}
    for scen in ("S-P", "S-J", "S-C", "S-3"):
        o, pack = tables(scen)
        outs.append(o)
        packs[scen] = pack
    sj = sj_check(packs["S-J"])
    indep = independence_of_truth()
    (HERE / "results" / "POSTERIOR_TABLES.json").write_text(json.dumps(
        {"scenarios": outs, "sj_check": sj, "tree_independent_of_true_world": indep}, ensure_ascii=False, indent=1))
    (HERE / "results" / "POSTERIOR_TABLES.md").write_text(md(outs, sj, indep))
    for o in outs:
        print(o["scenario"], "EU prior", o["expected_utility_prior"], "EU true", o["expected_utility_true_world"],
              "within", o["all_within_threshold"])
    print(json.dumps(sj, ensure_ascii=False, indent=1))
    print(indep)


if __name__ == "__main__":
    main()
