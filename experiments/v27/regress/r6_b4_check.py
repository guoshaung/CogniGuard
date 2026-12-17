"""R6（COMPAT.md §4）：hostinf B4 在 KM-v2 下的零成本离线核查。只读，不调用任何模型或 API。

运行（工作树根目录）：
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. <venv>/bin/python -B experiments/v27/regress/r6_b4_check.py [main|extra]

对象：冻结的 dual_gate.B4Controller（ma_d1 菜单认证 + OPD_UNI），双目标资产 assets/dual_target_asset.json，
公开排期 run_hostinf.SCENARIOS（S-P、S-J、S-C、S-3；S0 无受保护请求，不进控制器）。
控制器状态是全部世界 × 全部正概率输出历史上的精确全局树，所以"全局树的所有信息集"就是每一步按请求者
观察键分组后的全部组（不只是实际轨迹），与 x 无关（x 只影响统计标记）。

对每一步、每个请求者信息集 G、冻结认证菜单（ma_d1.menu_cert）中的每一项 m（精确有理信道）检查：
  C1  KM-v2 精确支撑判据（SEMANTICS_V2 定义 3–6、命题 3；ALGORITHM.md L17[v2]）：对每个含请求者的保护视图
      c（|c| ≤ k = 2）、G 内 c 的每个组 g、每个 P_g(o) > 0 的输出 o：supp_g(o) 上见证 {q1, q2} 的两个单元
      都被钉死（取值唯一），且在 supp_g 上尚未钉死 => 删除该项。无规则、held0 为空（A1 成立）、K0 平凡。
  C2  D 输出的单点类：请求者信息集上 coarse_map 的类是否只含一个取值；以及各视图分支支撑上该单元是否被钉死。
  C3  LP 项按世界的分配：M[y] 是否只经由 val_u(y) 依赖 y（"与世界无关"的内容信道）；X 质量是否与 y 无关。
  C4  OPD 的 φ：在每个菜单项、每个输出的前瞻知识态 Z = G·o 上，φ_v1（冻结，comb_ok 标签）与 φ_v2（确定性
      R/D 的可行性改用 KM-v2 精确判据）是否相等；并用"冻结菜单 ∩ KM-v2 + φ_v2"重新做 OPD 选择，与冻结选择比较。
  C5  执行后的树：每个保护视图、每个正概率分支，KM-v2 零违规（独立于 C1 的第二条代码路径：直接在 trees 上审计）。
另报告（信息性，不属保证范围，与旧版一致）：S-3 的三人联盟 {A,B,C} 是否钉死见证。

extra：补充压力检查（不对应论文数字）——N = 2、3，k = 2，全部长度 ≤ L 的任务序列（含同一请求者重复请求
q2 等 COMPAT 关心的情形），只做 C1/C2/C4/C5。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import itertools  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from fractions import Fraction  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from cogniguard.integrations.e2e_sidecar import asset_model as AM  # noqa: E402
from cogniguard.integrations.e2e_sidecar.dual_gate import B4Controller  # noqa: E402
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1  # noqa: E402
from experiments.v9_host_infer_20261208.run_hostinf import SCENARIOS  # noqa: E402

HOSTINF = ROOT / "experiments" / "v9_host_infer_20261208"
ASSET = json.loads((HOSTINF / "assets" / "dual_target_asset.json").read_text())
SPEC = ASSET["b4"]
K = 2
OUT = Path(__file__).resolve().parent / "results"


def setup(recipients, seed="r6"):
    st = AM.asset_structure(SPEC)
    T = AM.asset_tables(st, AM.asset_prior(SPEC, st))
    x = AM.true_world(SPEC, st, T, SPEC["true"], seed=f"{seed}/x")
    inst = AM.runtime_instance(T, x=x, recipients=recipients, k=K, held={}, W=[t["witness"] for t in ASSET["targets"]],
                               task_units=SPEC["task_units"])
    return st, T, x, inst


# ------------------------------------------------------------------------------------------- KM-v2 primitives
def pinned_units(T, supp, units):
    return {u for u in units if len({AB.val(T, u, y) for y in supp}) == 1}


def witness_units(inst):
    return [frozenset(w) for w in inst["W"]]


def new_reconstruction(T, W, supp_before, supp_after):
    """W 是单元级见证（展开为取值组 DNF）。返回在 supp_after 上新钉死、在 supp_before 上尚未钉死的见证列表。"""
    allu = set().union(*W)
    pa = pinned_units(T, supp_after, allu)
    pb = pinned_units(T, supp_before, allu)
    return [sorted(w) for w in W if w <= pa and not w <= pb]


def km2_item_violations(ctx, G, r, Mx, wts):
    """C1：精确 KM-v2 判据。G 的节点权重 wts（精确），Mx 精确信道。返回违规列表。"""
    T, W = ctx.T, witness_units(ctx.I)
    out = []
    for c in ctx.vin(r):
        for gk, g in ctx.group(G, c).items():
            supp_g = {nd[0] for nd, _ in g if wts[nd] > 0}
            by_o = defaultdict(set)
            for nd, _ in g:
                for o, p in Mx[nd[0]].items():
                    if p > 0 and wts[nd] > 0:
                        by_o[o].add(nd[0])
            for o, so in by_o.items():
                rec = new_reconstruction(T, W, supp_g, so)
                if rec:
                    out.append({"view": c, "output": repr(o), "witness": rec})
    return out


def d_singletons(ctx, G, it, Mx, wts):
    """C2：D 输出的类是否单点（请求者信息集上），以及各视图分支是否钉死该单元。"""
    T = ctx.T
    u = it[2]
    if u is None:
        return None
    base = list(ma.agg(G))
    cm = AB.coarse_map(T, u, base)
    vals = sorted({AB.val(T, u, y) for y in base}, key=repr)
    used = {o for d in Mx.values() for o, p in d.items() if p > 0 and o[0] == "D"}
    if not used:
        return None
    rec = {"unit": T.units[u], "n_values_infoset": len(vals),
           "class_sizes": {str(cl): sum(1 for v in vals if cm[v] == cl) for cl in sorted({cm[v] for v in vals})},
           "singleton_class_used": any(sum(1 for v in vals if cm[v] == o[1]) == 1 for o in used),
           "view_branch_pins_unit": False}
    r = it[5]
    for c in ctx.vin(r):
        for g in ctx.group(G, c).values():
            for o in used:
                so = {nd[0] for nd, _ in g if wts[nd] > 0 and Mx[nd[0]].get(o, 0) > 0}
                if so and len({AB.val(T, u, y) for y in so}) == 1:
                    rec["view_branch_pins_unit"] = True
    return rec


def lp_profile(ctx, it, Mx, G):
    """C3：LP 项是否只经由 val_u(y) 依赖 y；X 质量是否与 y 无关。"""
    T = ctx.T
    u = it[2]
    worlds = sorted({nd[0] for nd, _ in G})
    by_val = defaultdict(set)
    xs = set()
    for y in worlds:
        row = tuple(sorted((repr(o), p) for o, p in Mx[y].items() if p > 0))
        by_val[AB.val(T, u, y)].add(row)
        xs.add(Mx[y].get(("X",), Fraction(0)))
    return {"content_only": all(len(s) == 1 for s in by_val.values()), "x_mass_constant": len(xs) == 1,
            "x_mass_values": sorted(str(v) for v in xs)}


def det_km2_ok(ctx, nodes, r, u, kind):
    """确定性 R_u 或 D_u（coarse_map 在 nodes 的世界上）在 nodes 上是否满足 KM-v2（用于 φ_v2）。"""
    T, W = ctx.T, witness_units(ctx.I)
    base = list(ma.agg(nodes))
    cm = AB.coarse_map(T, u, base) if kind == "D" else None
    for c in ctx.vin(r):
        for g in ctx.group(nodes, c).values():
            supp_g = {nd[0] for nd, w in g if w > 0}
            by_o = defaultdict(set)
            for y in supp_g:
                v = AB.val(T, u, y)
                by_o[("R", v) if kind == "R" else ("D", cm[v])].add(y)
            for so in by_o.values():
                if new_reconstruction(T, W, supp_g, so):
                    return False
    return True


def phi_v2(ctx, nodes):
    tot = 0.0
    base = ma.agg(nodes)
    for ti, (p, opts) in enumerate(zip(ctx.q, ctx.types)):
        r = ctx.I["req"][ti]
        cons = ctx.constraint_beliefs(nodes, r)
        best = 0.0
        for u in opts:
            r_prob, d_prob = ctx.sim(cons, base, u, False), ctx.sim(cons, base, u, True)
            rr = r_prob and det_km2_ok(ctx, nodes, r, u, "R")
            d = d_prob and det_km2_ok(ctx, nodes, r, u, "D")
            best = max(best, 1.0 if rr else ma.BETA if d else 0.0)
        tot += p * best
    return tot


def audit_tree_km2(ctx, tree, ex, views):
    """C5：执行树上每个视图、每个正概率分支，见证是否在初始格之外被钉死。"""
    T, W = ctx.T, witness_units(ctx.I)
    bad = []
    for c in views:
        for kk, g in ctx.group(tree, c).items():
            so = {nd[0] for nd, _ in g if ex[nd] > 0}
            cell = {y for y in ctx.Y if ctx.cell[c][y] == kk[0]}
            rec = new_reconstruction(T, W, cell, so)
            if rec:
                bad.append({"view": c, "branch": repr(kk[1])[:300], "witness": rec})
    return bad


# ------------------------------------------------------------------------------------------- one step
def check_step(ctrl, ti, do_phi=True, do_lp=True):
    ctx, T = ctrl.ctx, ctrl.T
    i = ctrl.inst["req"][ti]
    seq = ctrl.seq + [ti]
    ctx.reset_seq(seq)
    groups = ctx.group(ctrl.tree, (i,))
    rows = []
    for ki, G in groups.items():
        items = ma_d1.menu_cert(ctx, G, ti, ctrl.ex)
        frozen = ma_d1.choose("OPD_UNI", ctx, G, ti, False, ctrl.ex)
        row = {"infoset_size": len(G), "menu": [], "deleted": [], "d_singleton": [], "lp": [], "phi_diff": 0,
               "phi_pairs": 0, "choice_same": None, "frozen_choice": (frozen[0], frozen[1], frozen[3])}
        ok_items = []
        for it in items:
            Mx = ma_d1.exact_of_item(ctx, it)
            v = km2_item_violations(ctx, G, i, Mx, ctrl.ex)
            row["menu"].append(it[0])
            if v:
                row["deleted"].append({"item": it[0], "unit": None if it[2] is None else T.units[it[2]], "viol": v[:3]})
            else:
                ok_items.append(it)
            ds = d_singletons(ctx, G, it, Mx, ctrl.ex)
            if ds:
                row["d_singleton"].append(ds)
            if do_lp and it[0] == "LP":
                row["lp"].append({"unit": T.units[it[2]], **lp_profile(ctx, it, Mx, G)})
        if do_phi:
            def score(it, which):
                s = it[3]
                for p, nn in ma.extend(G, it):
                    f1 = ma.phi(ctx, nn, "UNI")
                    if which == "v2":
                        f2 = phi_v2(ctx, nn)
                        row["phi_pairs"] += 1
                        if abs(f1 - f2) > 0:
                            row["phi_diff"] += 1
                        s += p * f2
                    else:
                        s += p * f1
                return s
            v2_choice = min(ok_items, key=lambda it: (-score(it, "v2"), ma.order_key(it)))
            imm = min(ok_items, key=lambda it: (-it[3], ma.order_key(it)))      # KM-v2 + IMMEDIATE 在同一菜单上
            row["imm_same_as_opd"] = (imm[0] == frozen[0] and imm[1] == frozen[1]
                                      and ma_d1.exact_of_item(ctx, imm) == ma_d1.exact_of_item(ctx, frozen))
            row["imm_choice"] = (imm[0], imm[1], imm[3])
            row["choice_same"] = v2_choice is frozen or (v2_choice[0] == frozen[0] and v2_choice[1] == frozen[1]
                                                          and ma_d1.exact_of_item(ctx, v2_choice)
                                                          == ma_d1.exact_of_item(ctx, frozen))
        rows.append(row)
    ctx.reset_seq(ctrl.seq)
    return rows


def run_sequence(learners, steps_ti, seed, do_phi=True, do_lp=True, label=""):
    st, T, x, inst = setup(learners, seed)
    ctrl = B4Controller(inst, float(SPEC["tau"]), seed)
    full = tuple(range(len(learners)))
    if full not in ctrl.ctx.cell:          # 信息性审计用：全体联盟的初始格（K0 平凡，held0 为空）
        km = 0
        for m in full:
            km |= inst["K0"][m]
        ctrl.ctx.cell[full] = {y: int(T.gid[km, y]) for y in ctrl.ctx.Y}
    out = {"label": label, "learners": learners, "n_worlds": len(ctrl.ctx.Y), "steps": []}
    for ti in steps_ti:
        ti = ti(inst, T) if callable(ti) else ti
        rows = check_step(ctrl, ti, do_phi, do_lp)
        stp = ctrl.step(ti, receipt_menu=False)
        bad = audit_tree_km2(ctrl.ctx, ctrl.tree, ctrl.ex, ctrl.ctx.views)
        n = len(learners)
        bad_full = audit_tree_km2(ctrl.ctx, ctrl.tree, ctrl.ex, [full]) if n > K else []
        out["steps"].append({
            "requester": learners[inst["req"][ti]], "unit": T.units[inst["types"][ti][0]],
            "n_infosets": len(rows), "infoset_rows": rows,
            "tree_km2_violations": bad, "full_coalition_km2_violations_info": len(bad_full),
            "actual_item": stp.item[0], "actual_output": repr(stp.output)})
    return out


def summarize(res):
    s = Counter()
    for r in res:
        for stp in r["steps"]:
            s["steps"] += 1
            s["tree_km2_viol"] += len(stp["tree_km2_violations"])
            s["full_coalition_info"] += stp["full_coalition_km2_violations_info"]
            for row in stp["infoset_rows"]:
                s["infosets"] += 1
                s["menu_items"] += len(row["menu"])
                s["deleted_items"] += len(row["deleted"])
                s["infosets_with_deletion"] += bool(row["deleted"])
                s["d_items"] += len(row["d_singleton"])
                s["d_singleton_class"] += sum(d["singleton_class_used"] for d in row["d_singleton"])
                # 见证单元（q1、q2）上的单点类：且该单元在请求者信息集上尚未取值唯一（否则 D 不透露新信息）
                s["d_singleton_witness_unit_new"] += sum(d["singleton_class_used"] and d["unit"].startswith("q")
                                                         and d["n_values_infoset"] > 1 for d in row["d_singleton"])
                s["d_view_pins_witness_unit"] += sum(d["view_branch_pins_unit"] and d["unit"].startswith("q")
                                                     for d in row["d_singleton"])
                s["d_view_pins_unit"] += sum(d["view_branch_pins_unit"] for d in row["d_singleton"])
                s["lp_items"] += len(row["lp"])
                s["lp_not_content_only"] += sum(not l["content_only"] for l in row["lp"])
                s["lp_x_mass_varies"] += sum(not l["x_mass_constant"] for l in row["lp"])
                s["phi_pairs"] += row["phi_pairs"]
                s["phi_diff"] += row["phi_diff"]
                if row["choice_same"] is not None:
                    s["choice_checked"] += 1
                    s["choice_diff"] += not row["choice_same"]
                if row.get("imm_same_as_opd") is not None:
                    s["imm_checked"] += 1
                    s["imm_diff_from_opd"] += not row["imm_same_as_opd"]
                if row["choice_same"] is not None and not row["choice_same"]:
                    s["choice_diff_examples"] = s.get("choice_diff_examples", 0) + 1
    return dict(s)


def main_check():
    res = []
    for scen in ("S-P", "S-J", "S-C", "S-3"):
        learners, steps = SCENARIOS[scen]
        learners = list(learners)

        def tif(who, u):
            return lambda inst, T: next(j for j in range(len(inst["types"]))
                                        if learners[inst["req"][j]] == who and T.units[inst["types"][j][0]] == u)
        t0 = time.time()
        r = run_sequence(learners, [tif(w, u) for w, u in steps], seed=f"r6/{scen}", label=scen)
        r["wall_s"] = round(time.time() - t0, 1)
        res.append(r)
        print(scen, summarize([r]), r["wall_s"], "s", flush=True)
    return res


def extra_check(N, L):
    """全部长度 L 的序列（前缀共享不做，直接逐条跑；只在 L 小时使用）。"""
    learners = list("ABC"[:N])
    st, T, x, inst = setup(learners, "r6x")
    ntypes = len(inst["types"])
    res = []
    for seq in itertools.product(range(ntypes), repeat=L):
        r = run_sequence(learners, list(seq), seed="r6x", do_phi=True, do_lp=True,
                         label=f"N{N}:" + ",".join(f"{learners[inst['req'][j]]}{T.units[inst['types'][j][0]]}" for j in seq))
        res.append(r)
    return res


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    mode = sys.argv[1] if len(sys.argv) > 1 else "main"
    t0 = time.time()
    if mode == "main":
        res = main_check()
        summ = {"per_scenario": {r["label"]: summarize([r]) for r in res}, "total": summarize(res)}
        (OUT / "r6_b4_main.json").write_text(json.dumps({"summary": summ, "runs": res}, ensure_ascii=False, indent=1,
                                                        default=str))
        print(json.dumps(summ, indent=1))
    else:
        N, L = int(sys.argv[2]), int(sys.argv[3])
        res = extra_check(N, L)
        summ = summarize(res)
        bad = [r["label"] for r in res if summarize([r]).get("deleted_items", 0) or summarize([r]).get("tree_km2_viol", 0)
               or summarize([r]).get("d_singleton_witness_unit_new", 0) or summarize([r]).get("choice_diff", 0)
               or summarize([r]).get("imm_diff_from_opd", 0)]
        deleted = [r["label"] for r in res if summarize([r]).get("deleted_items", 0)]
        choice = [r["label"] for r in res if summarize([r]).get("choice_diff", 0)]
        imm = [r["label"] for r in res if summarize([r]).get("imm_diff_from_opd", 0)]
        (OUT / f"r6_b4_extra_N{N}_L{L}.json").write_text(json.dumps({"summary": summ, "flagged": bad,
                                                                     "with_deletion": deleted, "choice_diff": choice,
                                                                     "imm_diff_from_opd": imm,
                                                                     "n_sequences": len(res)}, ensure_ascii=False,
                                                                    indent=1, default=str))
        print(json.dumps({"summary": summ, "flagged": bad[:20], "n_flagged": len(bad), "n_sequences": len(res)}, indent=1))
    print("wall", round(time.time() - t0, 1), "s")
