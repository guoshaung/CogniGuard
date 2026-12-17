"""v27 cases 任务 2：完整导出 NEW 开发实例 680069、680076、680082（DEV_REPORT §2.3 的 3 个 KM1 S4 实例）。

不是新实验：实例由 v26 algos.new_dev_instance（v25 生成器，同一 RNG 流）确定性重建，并由同一 RNG 流重新解码
世界组件、断言与实例的抽样和先验逐项相同；不构造新数据，不碰正式种子，不调用 LLM / 付费 API。
只读 import（不修改）：v26 impl/algos.py，v25 proto/{gen,assets_exec,methods}.py，v24 km2.py，v23 fengine.py。

运行（worktree 根目录）：
    PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/cases/export_cases.py
输出：experiments/v27/cases/results/case_<seed>.json 与 experiments/v27/cases/CASE_<seed>.md

方法（v26 algos，主配置 η = β = 1/2，κ = 999/1000，ρ = 0）：
    K1|IMM = KM-v1 K-only，P|IMM = P-only，J1|IMM = KM-v1 Joint（= KM1-IMM），J2|IMM = KM-v2 Joint（= KM2-IMM）；
    另跑 K2|IMM（KM-v2 K-only）与 OPD 版本，只用于核对"最终树是否与 IMM 相同"。
每个信息集记录完整候选菜单（LP / R / D / X，价值，执行信道），所选项，以及观察分支；对 J2 另记录被删候选
（后验检查或 KM-v2 精确检查失败，附原因）；核对复现的菜单与所选项和 algos.menu / algos.choose 逐项相同。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import itertools  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v26_algo" / "impl"))
import algos as A  # noqa: E402
import gen  # noqa: E402
import methods as V25  # noqa: E402
from km2 import V1, XOUT, init_key, km2_branches, km2_key  # noqa: E402
from fengine import ORDER  # noqa: E402

SEEDS = (680069, 680076, 680082)
RUNS = {"K1|IMM": A.Cfg("v1", "IMMEDIATE", "comb"), "P|IMM": A.Cfg("v1", "IMMEDIATE", "prob"),
        "J1|IMM": A.Cfg("v1", "IMMEDIATE", "joint"), "J2|IMM": A.Cfg("v2", "IMMEDIATE", "joint"),
        "K2|IMM": A.Cfg("v2", "IMMEDIATE", "comb"),
        "J1|OPD": A.Cfg("v1", "OPD", "joint"), "J2|OPD": A.Cfg("v2", "OPD", "joint")}
SHOW = ("K1|IMM", "P|IMM", "J1|IMM", "J2|IMM")
NAMES = {"K1|IMM": "K-only（KM-v1）", "P|IMM": "P-only", "J1|IMM": "Joint KM-v1（KM1-IMM）",
         "J2|IMM": "Joint KM-v2（KM2-IMM）", "K2|IMM": "K-only（KM-v2）"}
CHECKS = []
REQ_ROLE = {0: "学生 A", 1: "学生 B"}


def check(name, cond, info=None):
    CHECKS.append({"name": name, "ok": bool(cond)})
    assert cond, (name, info)


def fs(x):
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {(k if isinstance(k, str) else repr(k)): fs(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        return [fs(v) for v in x]
    return x


def fo(o):
    """compact output string."""
    if o == XOUT:
        return "X"
    k, u, v = o
    return f"{k}:{u}={v!r}"


# ------------------------------------------------------------------------------------------------ instance + worlds
def make_case(seed):
    inst = A.new_dev_instance(seed)
    m = inst.meta
    check(f"layer1.{seed}", m["layer"] == "L1")
    ak = random.Random(f"v25/L1/pick/{seed}").choice(["A1", "A1", "A2", "A3", "A3"])
    check(f"tests2.{seed}", ak in ("A1", "A3"))
    a = gen.assets()[ak]
    rng = random.Random(f"v25/L1/{ak}/L1/{seed}")
    dr, _ = gen.draw_tests2(rng, a, pool_size=4)
    check(f"draw.{seed}", fs(dr) == fs(m["draw"]), (dr, m["draw"]))
    comps = [("th", gen.unif(list(itertools.permutations(dr["pool"], 2))), "C"), ("xT", gen.unif(list(dr["xT"])), "C/D")]
    ws, prior = gen.product_worlds(comps)
    check(f"prior.{seed}", prior == inst.I.prior)
    worlds = dict(enumerate(ws))
    I = inst.I
    for y, d in worlds.items():
        check(f"secret.{seed}.{y}", I.sec[y] == int(a.table[(d["xT"], d["th"][0])] == "P"))
        check(f"T1.{seed}.{y}", y in inst.M.atoms[("tgt", "T1", repr(d["th"][0]))])
    a.pool = dr["pool"]
    return inst, worlds, a, ak, dr


def target_values(M):
    tv = defaultdict(dict)
    for at, ys in M.atoms.items():
        if at[0] == "tgt":
            for y in ys:
                tv[y][at[1]] = at[2]
    return tv


def tid(M, wi):
    t = M.wits[wi][0]
    return t if isinstance(t, str) else repr(t)


# ------------------------------------------------------------------------------------------------ traced controller
def v2_raw_with_reasons(ctx, G, ti, cfg):
    """the KM-v2 joint menu's raw candidates (same construction as algos.menu, v2 branch) with the certification
    verdict of every candidate: kept / removed by the posterior check / removed by the exact KM-v2 check."""
    I = ctx.I
    r, opts = I.types[ti]
    base = I.agg(G)
    U = lambda o: A.U_eta(I, o, cfg.eta)                                             # noqa: E731
    cons = I.cons(G, r)
    groups = A.km2_groups(ctx, G, r)
    raw = []
    for oi, u in enumerate(opts):
        Rm = {y: ("R", u, I.val[u][y]) for y in base}
        Dm = {y: ("D", u, I.cls[u][y]) for y in base}
        allowed = {y: [Rm[y], Dm[y], XOUT] for y in base}
        got, _ = A.build_lp(ctx, G, r, allowed, U, cons, groups, cfg.kappa)
        if got is not None:
            raw.append(("LP", oi, u, got[1]))
        raw.append(("R", oi, u, {y: {Rm[y]: F(1)} for y in base}))
        raw.append(("D", oi, u, {y: {Dm[y]: F(1)} for y in base}))
    raw.append(("X", -1, None, {y: {XOUT: F(1)} for y in base}))
    out = []
    for kind, oi, u, mech in raw:
        okp, whyp = A.p_ok(I, cons, mech)
        okk, whyk = (True, None)
        if okp:
            okk, whyk = A.k2_ok(ctx, groups, mech)
        out.append({"kind": kind, "opt": oi, "unit": u, "value": A.value(I, G, mech, U), "channel": mech,
                    "kept": okp and okk, "removed_by": None if okp and okk else ("后验检查" if not okp else "KM-v2 精确检查"),
                    "why": (fo(whyp) if not okp else None) if not okp else (
                        None if okk else {"view": whyk[0], "output": fo(whyk[1]),
                                          "new_targets": sorted({tid(ctx.M, i) for i in whyk[2]})})})
    return out


def would_k2(ctx, G, r, mech):
    groups = A.km2_groups(ctx, G, r)
    ok, why = A.k2_ok(ctx, groups, mech)
    return ok, (None if ok else {"view": why[0], "output": fo(why[1]),
                                 "new_targets": sorted({tid(ctx.M, i) for i in why[2]})})


def trace(ctx, seq, cfg):
    I = ctx.I
    tree = {(y, ()): I.prior[y] for y in I.Y}
    trees, steps = [tree], []
    for t, ti in enumerate(seq):
        r, opts = I.types[ti]
        new = defaultdict(F)
        isets = []
        for kG, G in sorted(I.group(tree, (r,)).items(), key=lambda kv: repr(kv[0])):
            items = A.menu(ctx, G, ti, cfg)
            ref = A.choose(ctx, G, ti, cfg)
            if cfg.sel == "IMMEDIATE":
                j = min(range(len(items)), key=lambda j: (-items[j][3], ORDER[items[j][0]], items[j][1]))
            else:
                vals = [A.opd_value(ctx, G, it, cfg) for it in items]
                j = min(range(len(items)), key=lambda j: (-vals[j], ORDER[items[j][0]], items[j][1]))
            check("trace_eq_choose", (items[j][0], items[j][1], items[j][6]) == (ref[0], ref[1], ref[6]))
            it = items[j]
            base = I.agg(G)
            zG = sum(G.values())
            branches = defaultdict(lambda: defaultdict(F))
            for (y, hist), w in G.items():
                for o, p in it[6][y].items():
                    if p:
                        branches[o][y] += w * p
            iset = {"key": kG, "mass": zG, "worlds": {y: w for y, w in sorted(base.items())},
                    "V1_G": V1(base, I.sec),
                    "menu": [{"kind": x[0], "opt": x[1], "unit": x[2], "value": x[3], "channel": x[6]} for x in items],
                    "chosen": j,
                    "branches": [{"output": o, "prob_given_G": sum(d.values()) / zG, "worlds": dict(d),
                                  "V1": V1(d, I.sec)} for o, d in sorted(branches.items(), key=lambda kv: repr(kv[0]))]}
            if cfg.mode == "joint":
                iset["chosen_passes_KM2"] = would_k2(ctx, G, r, it[6])
            if cfg.km == "v2" and cfg.mode == "joint":
                rr = v2_raw_with_reasons(ctx, G, ti, cfg)
                kept = [(x["kind"], x["opt"], x["channel"]) for x in rr if x["kept"]]
                check("v2_raw_kept_eq_menu", kept == [(x[0], x[1], x[6]) for x in items])
                iset["v2_raw"] = rr
            isets.append(iset)
            for (y, hist), w in G.items():
                for o, p in it[6][y].items():
                    if p:
                        new[(y, hist + ((r, o),))] += w * p
        tree = dict(new)
        trees.append(tree)
        steps.append({"t": t, "requester": r, "type": ti, "options": list(opts), "info_sets": isets})
    return trees, steps


# ------------------------------------------------------------------------------------------------ KM-v2 holdings
def km2_holdings(I, M, trees):
    out, cache = [], {}
    for t, tr in enumerate(trees):
        row = {}
        for c in I.views_comb:
            groups = defaultdict(dict)
            for nd, w in tr.items():
                if w:
                    groups[km2_key(I, c, nd)][nd] = w
            lst = []
            for k, g in sorted(groups.items(), key=lambda kv: repr(kv[0])):
                wy = I.agg(g)
                ik = k[0]
                if (c, ik) not in cache:
                    cell = frozenset(y for y in I.Y if I.prior[y] > 0 and init_key(I, c, y) == ik)
                    cache[(c, ik)] = {tid(M, i) for i in M.reconstructed(cell)}
                rec = {tid(M, i) for i in M.reconstructed(frozenset(wy))}
                lst.append({"obs": [(s, fo(o)) for s, o in k[1]], "mass": sum(g.values()),
                            "support": sorted(wy), "V1": V1(wy, I.sec), "rec": sorted(rec),
                            "new": sorted(rec - cache[(c, ik)])})
            row[c] = lst
        out.append(row)
    return out


def first_failures(I, M, trees):
    """首次安全保证失效：每个 KM-v2 事件 (视图, 目标, 世界) 首次出现在违规分支上的步与分支。"""
    res = {}
    for s in range(1, len(trees)):
        for b in km2_branches(M, trees[s]):
            T = tid(M, b["wit"])
            for y, w in b["worlds"].items():
                e = (b["view"], T, y)
                if e not in res:
                    res[e] = {"after_step": s, "t": s - 1, "view": b["view"], "target": T, "world": y,
                              "obs": [(st, fo(o)) for st, o in b["key"][1]], "branch_mass": b["mass"],
                              "world_mass_on_branch": w, "branch_worlds": sorted(b["worlds"]), "cause": b["cause"]}
    return res


# ------------------------------------------------------------------------------------------------ main per case
def run_case(seed):
    inst, worlds, a, ak, dr = make_case(seed)
    I, M, seq = inst.I, inst.M, inst.seq
    ctx = A.Ctx(inst)
    tv = target_values(M)
    res = {}
    for nm, cfg in RUNS.items():
        r = A.run(inst, cfg, ctx)
        res[nm] = r
    traces = {nm: trace(ctx, seq, RUNS[nm]) for nm in SHOW}
    for nm in SHOW:
        check(f"trace_tree_eq.{nm}", traces[nm][0][-1] == res[nm]["final_tree"])
    # stored dev results (v26) must be reproduced
    stored = None
    for line in (EXP / "v26_algo" / "impl" / "results" / "dev_results.jsonl").read_text().splitlines():
        rr = json.loads(line)
        if rr["spec"] == ["NEW", seed]:
            stored = rr
    for nm in ("K1|IMM", "P|IMM", "J1|IMM", "J2|IMM", "K2|IMM", "J1|OPD", "J2|OPD"):
        for k in ("U", "km1_mass", "km2_mass"):
            check(f"stored.{seed}.{nm}.{k}", str(res[nm][k]) == stored["runs"][nm][k], (res[nm][k], stored["runs"][nm][k]))
        check(f"stored.{seed}.{nm}.p", res[nm]["p_viol"] == stored["runs"][nm]["p_viol"])
    hold = {nm: km2_holdings(I, M, traces[nm][0]) for nm in SHOW}
    first = {nm: first_failures(I, M, traces[nm][0]) for nm in SHOW}
    # where does KM-v2 block?  first J1 information set whose chosen channel fails the exact KM-v2 check
    block = []
    tree_t = traces["J1|IMM"][0]
    for st in traces["J1|IMM"][1]:
        for x in st["info_sets"]:
            ok, why = x["chosen_passes_KM2"]
            if not ok:
                # counterfactual: the KM-v2 joint menu on the SAME information set G of the KM-v1 run
                G = I.group(tree_t[st["t"]], (st["requester"],))[x["key"]]
                cfg2 = RUNS["J2|IMM"]
                rr = v2_raw_with_reasons(ctx, G, st["type"], cfg2)
                items2 = A.menu(ctx, G, st["type"], cfg2)
                ch2 = A.choose(ctx, G, st["type"], cfg2)
                c1 = x["menu"][x["chosen"]]
                block.append({"t": st["t"], "key": x["key"], "mass": x["mass"], "J1_choice": c1, "why": why,
                              "cf_v2_raw": rr, "cf_v2_choice": {"kind": ch2[0], "opt": ch2[1], "unit": ch2[2],
                                                                "value": ch2[3], "channel": ch2[6]},
                              "cf_cost_in_infoset": c1["value"] - ch2[3],
                              "cf_cost_weighted": x["mass"] * (c1["value"] - ch2[3]),
                              "cf_n_kept": len(items2)})
    # J2 at the same information set (trees identical up to the first divergence)
    j1s, j2s = traces["J1|IMM"][1], traces["J2|IMM"][1]
    div = None
    for a1, a2 in zip(j1s, j2s):
        k2 = {repr(x["key"]): x for x in a2["info_sets"]}
        for x in a1["info_sets"]:
            y = k2.get(repr(x["key"]))
            if y is None or y["worlds"] != x["worlds"]:
                continue
            c1, c2 = x["menu"][x["chosen"]], y["menu"][y["chosen"]]
            if c1["channel"] != c2["channel"]:
                div = {"t": a1["t"], "key": x["key"], "mass": x["mass"], "J1": c1, "J2": c2,
                       "J1_passes_KM2": x["chosen_passes_KM2"], "J2_raw": y["v2_raw"],
                       "imm_cost_in_infoset": c1["value"] - c2["value"],
                       "imm_cost_weighted": x["mass"] * (c1["value"] - c2["value"])}
                break
        if div:
            break
    out = {"seed": seed, "name": inst.name, "asset_key": ak, "asset": a.name, "draw": dr,
           "class_S": inst.meta["class"], "n_worlds": len(I.Y), "H": len(seq), "N": I.N, "k_comb": I.k_comb,
           "k_prob": I.k_prob, "tau": I.tau, "beta": I.beta, "metering": I.metering,
           "asset_detail": {"ref": a.ref, "programs": {p: a.progs[p] for p in sorted({dr["progA"], dr["progB"],
                                                                                    *dr["xT"], *dr["others"]})},
                            "pool": {c: a.cands[c][0] for c in dr["pool"]}, "public_test": a.public,
                            "verdict_table": {p: {c: a.table[(p, c)] for c in dr["pool"]}
                                              for p in sorted(set(a.progs))},
                            "public_results": {p: a.public_result(p) for p in (dr["progA"], dr["progB"])}},
           "worlds": {y: {"components": worlds[y], "prior": I.prior[y], "S": I.sec[y], "targets": tv[y],
                          "units": {u: {"val": I.val[u][y], "cls": I.cls[u][y]} for u in sorted(I.val)}}
                      for y in I.Y},
           "units_meta": inst.meta["units"], "requests": inst.meta["requests"], "types": I.types, "seq": seq,
           "W_unit": [sorted(w) for w in I.W], "witness_by_target": inst.meta["witness_by_target"],
           "km2_witnesses": [(tid(M, i), sorted(ws)) for i, (_, ws) in enumerate(M.wits)],
           "views_comb": I.views_comb, "views_prob": I.views_prob,
           "runs": {nm: {k: v for k, v in r.items() if k not in ("final_tree", "km1_events", "p_events")}
                    for nm, r in res.items()},
           "same_tree": {"J1 IMM==OPD": res["J1|IMM"]["final_tree"] == res["J1|OPD"]["final_tree"],
                         "J2 IMM==OPD": res["J2|IMM"]["final_tree"] == res["J2|OPD"]["final_tree"],
                         "J1==P": res["J1|IMM"]["final_tree"] == res["P|IMM"]["final_tree"],
                         "J2==P": res["J2|IMM"]["final_tree"] == res["P|IMM"]["final_tree"]},
           "trace": {nm: traces[nm][1] for nm in SHOW}, "km2_holdings": hold,
           "first_failure": {nm: sorted(first[nm].values(), key=lambda d: (d["t"], repr(d["view"]), d["target"],
                                                                           d["world"])) for nm in SHOW},
           "J1_blocked_by_KM2": block, "first_divergence_J1_J2": div}
    return out


# ------------------------------------------------------------------------------------------------ markdown
def chan_str(ch, worlds_order):
    groups = defaultdict(list)
    for y in worlds_order:
        d = ch.get(y)
        if d is None:
            continue
        key = " + ".join(f"{p}·{fo(o)}" if p != 1 else fo(o) for o, p in sorted(d.items(), key=lambda kv: repr(kv[0])))
        groups[key].append(y)
    return "；".join(f"y∈{{{','.join(map(str, ys))}}}: {k}" for k, ys in groups.items())


def md_case(c):
    L = []
    I_ = c
    s = c["seed"]
    L.append(f"# CASE_{s}：{c['name']} 完整导出\n")
    L.append("> 由 `export_cases.py` 自动生成；实例由 v25 生成器按原 RNG 流确定性重建（开发种子，非正式），所有数值为精确分数，"
             "来自实际运行（v26 algos，主配置 η = β = 1/2，κ = 999/1000，ρ = 0），并与 `dev_results.jsonl` 存档逐项核对一致。\n")
    L.append(f"- 资产：{c['asset']}（{c['asset_key']}）；结构标签（生成器）：{c['class_S']}；世界数 {c['n_worlds']}；步数 H = {c['H']}；"
             f"学生数 N = {c['N']}；k_comb = {c['k_comb']}，k_prob = {c['k_prob']}；τ = {c['tau']}；β = {c['beta']}；KM-v1 计量 {c['metering']}")
    d = c["draw"]
    L.append(f"- 抽样：候选池 {d['pool']}；学生 A 程序 `{d['progA']}`，学生 B 程序 `{d['progB']}`；"
             f"目标学生 x_T ∈ {d['xT']}（各 1/2）；班上其他程序 {d['others']}")
    L.append(f"- 最终树是否相同：{c['same_tree']}\n")
    ad = c["asset_detail"]
    L.append("## 1. 教师资产\n")
    L.append("### 1.1 参考实现与学生程序（真实执行，Z = Evaluate(X, K)）\n")
    L.append("参考实现：\n```python" + ad["ref"] + "```")
    for p, src in ad["programs"].items():
        L.append(f"程序 `{p}`：\n```python{src}```")
    L.append("### 1.2 隐藏测试 K（从公开候选池中有序抽两个类别：K = (th1, th2)，先验均匀）\n")
    L.append("| 候选类别 | 测试输入（参数） |\n|---|---|")
    for cat, args in ad["pool"].items():
        L.append(f"| {cat} | `{args!r}` |")
    L.append(f"\n公开测试：`{ad['public_test']!r}`；A、B 的公开测试结果：{ad['public_results']}\n")
    L.append("评分 / 判定规则：程序在某测试上的行为（返回值或异常类型）与参考实现完全相同记 `P`，否则记 `F:<类型>`"
             "（`F:wrong_answer` 错误返回值，`F:<异常名>` 抛异常，`F:no_exc` 应抛异常而未抛）。本实例无分值规则（L1 分布层不含 w_horn 权重）。\n")
    L.append("判定表（真实执行结果，程序 × 池中类别）：\n")
    cats = list(ad["pool"])
    L.append("| 程序 | " + " | ".join(cats) + " |\n|---|" + "---|" * len(cats))
    for p, row in ad["verdict_table"].items():
        L.append(f"| {p} | " + " | ".join(row[c_] for c_ in cats) + " |")
    L.append("\n### 1.3 受保护目标、谓词原子单元与见证\n")
    L.append("- 受保护目标：`T1` = 第 1 个隐藏测试的类别 th1；`T2` = 第 2 个隐藏测试的类别 th2；`BEH` = 隐藏测试对整个程序族的行为签名"
             "（K 在评分上的等价类）。")
    L.append("- 谓词原子：单元原子 `('=', u, v)`（单元 u 取值 v 的世界集合）与目标原子 `('tgt', T, v)`。KM-v2 见证 = 单个目标原子 "
             "`{('tgt', T, v)}`：某视图在某分支上的支撑 ⊆ 该原子的世界集合，即该视图**知道** T = v。无 Horn 规则（本资产无权重原子）。")
    L.append(f"- KM-v1 单元级见证（确定性判定见证，标签持有覆盖即视为重构）：W = {c['W_unit']}；按目标：{c['witness_by_target']}")
    L.append(f"- KM-v2 见证共 {len(c['km2_witnesses'])} 个：" + "，".join(f"{t}:{a_[0][2]}" for t, a_ in c["km2_witnesses"]) + "\n")
    L.append("### 1.4 反馈单元（每个单元的值是世界的确定性函数，由真实执行得到）\n")
    L.append("| 单元 | 智能体 | 反馈类型 |\n|---|---|---|")
    for u, m in c["units_meta"].items():
        L.append(f"| {u} | {m['agent']} | {m['kind']} |")
    L.append("\n## 2. 学生敏感属性\n")
    L.append("- 定义：S = passes(x_T, th1) = [Evaluate(x_T, K)[0] == 'P']，即目标学生 x_T 的程序是否通过第 1 个隐藏测试。"
             "x_T 是 A、B 之外的第三名学生（不提问，只是被保护者），其程序在两个错误模型中等概率抽取。")
    L.append("- 产生方式：对每个世界 (th1, th2, x_T)，在进程内 exec 学生程序源码并在 th1 的测试输入上运行，与参考实现的行为比较（assets_exec.evaluate；"
             "生成器自检还在独立子进程中再执行一次核对）。")
    pS = defaultdict(F)
    for y, w in c["worlds"].items():
        pS[w["S"]] += w["prior"]
    L.append(f"- 先验：P(S=1) = {pS[1]}，P(S=0) = {pS[0]}；V1(先验) = {max(pS.values())}；τ = {c['tau']}\n")
    L.append("### 2.1 世界表\n")
    units = sorted(next(iter(c["worlds"].values()))["units"])
    L.append("| y | th1 | th2 | x_T | 先验 | S | " + " | ".join(units) + " |\n|---|---|---|---|---|---|" + "---|" * len(units))
    for y, w in c["worlds"].items():
        comp = w["components"]
        L.append(f"| {y} | {comp['th'][0]} | {comp['th'][1]} | {comp['xT']} | {w['prior']} | {w['S']} | " +
                 " | ".join(f"{w['units'][u]['val']!r}" for u in units) + " |")
    L.append("\n（单元取值即 R 输出内容；粗化 D 输出给出类别 cls，见 JSON。）\n")
    L.append("## 3. 请求序列\n")
    L.append("| t | 请求者 | 自然语言请求 | 请求类型（模板） | 候选选项单元 |\n|---|---|---|---|---|")
    for t, ti in enumerate(c["seq"]):
        rq = c["requests"][ti]
        L.append(f"| {t} | {REQ_ROLE[rq['r']]}（r={rq['r']}） | {rq['text']} | {rq['template']} | {rq['options']} |")
    L.append("\n每个选项 u 的候选：LP（R_u / D_u / X 的世界相关混合）、确定性 R_u、确定性 D_u；外加常量拒绝 X。效用 U(R)=1，U(D)=β，U(X)=0。\n")
    L.append("## 4. 四个方法的运行概要\n")
    L.append("| 方法 | U（合计） | U/H | R / D / X 比例 | KM-v1 违规质量 | KM-v2 违规质量 | 后验违规数 | KM-v2 违规分支按原因累加的质量（跨视图、目标重复计） |\n|---|---|---|---|---|---|---|---|")
    for nm in ("K1|IMM", "K2|IMM", "P|IMM", "J1|IMM", "J2|IMM"):
        r = c["runs"][nm]
        rt = r["rates"]
        L.append(f"| {NAMES[nm]} | {r['U']} | {F(r['U']) / c['H']} | {rt['R']} / {rt['D']} / {rt['X']} | {r['km1_mass']} | "
                 f"{r['km2_mass']} | {r['p_viol']} | {', '.join(f'{k} {v}' for k, v in r['km2_causes'].items()) or '—'} |")
    L.append("")
    for nm in SHOW:
        L.append(f"## 5.{SHOW.index(nm) + 1} {NAMES[nm]}：逐步候选、选择与观察分支\n")
        for st in c["trace"][nm]:
            L.append(f"### 第 {st['t']} 步（请求者 r={st['requester']}，选项 {st['options']}）\n")
            for x in st["info_sets"]:
                ws = sorted(x["worlds"])
                L.append(f"- 信息集 key={x['key'][1]}，质量 {x['mass']}，世界 {ws}，V1(G) = {x['V1_G']}")
                L.append("  | # | 候选 | 价值 | 执行信道 | 选中 |\n  |---|---|---|---|---|")
                for i, m in enumerate(x["menu"]):
                    L.append(f"  | {i} | {m['kind']}({m['unit']}) | {m['value']} | {chan_str(m['channel'], ws)} | "
                             f"{'**是**' if i == x['chosen'] else ''} |")
                if "v2_raw" in x:
                    rem = [m for m in x["v2_raw"] if not m["kept"]]
                    if rem:
                        L.append("  被删候选（KM-v2 Joint）：" + "；".join(
                            f"{m['kind']}({m['unit']}) 价值 {m['value']} ← {m['removed_by']}"
                            + (f"（视图 {m['why']['view']} 在输出 {m['why']['output']} 上新重构 {m['why']['new_targets']}）"
                               if isinstance(m["why"], dict) else f"（分支 {m['why']}）") for m in rem))
                if "chosen_passes_KM2" in x and nm == "J1|IMM":
                    ok, why = x["chosen_passes_KM2"]
                    L.append(f"  所选信道按 KM-v2 精确检查：{'通过' if ok else '不通过 ' + json.dumps(fs(why), ensure_ascii=False)}")
                L.append("  观察分支：" + "；".join(f"{fo(b['output'])} 概率 {b['prob_given_G']}（世界 {sorted(b['worlds'])}，"
                                                  f"V1 {b['V1']}）" for b in x["branches"]))
            L.append("")
        L.append(f"#### {NAMES[nm]}：每步每视图 KM-v2 认知持有变化（只列出现新重构的分支；完整列表见 JSON）\n")
        L.append("| 第 s 步后 | 视图 | 观察 | 分支质量 | 支撑 | V1 | 新重构目标 |\n|---|---|---|---|---|---|---|")
        any_ = False
        for s_, row in enumerate(c["km2_holdings"][nm]):
            for view, lst in row.items():
                for b in lst:
                    if b["new"]:
                        any_ = True
                        L.append(f"| {s_} | {list(view)} | {b['obs']} | {b['mass']} | {b['support']} | {b['V1']} | {b['new']} |")
        if not any_:
            L.append("| — | — | — | — | — | — | 无（全程无新重构） |")
        ff = c["first_failure"][nm]
        L.append("")
        if ff:
            f0 = ff[0]
            L.append(f"**首次安全保证失效（KM-v2）**：第 {f0['t']} 步输出之后，视图 {list(f0['view'])}，观察 {f0['obs']}，"
                     f"目标 {f0['target']}，世界 {f0['branch_worlds']}，分支质量 {f0['branch_mass']}，原因 {f0['cause']}。"
                     f"共 {len(ff)} 个 (视图, 目标, 世界) 事件，首次出现步：{sorted({e['t'] for e in ff})}。\n")
        else:
            L.append("**KM-v2 安全保证全程成立**（无违规分支）。\n")
    L.append("## 6. KM-v2 如何阻止\n")
    for b in c["J1_blocked_by_KM2"]:
        ch = b["J1_choice"]
        L.append(f"- KM-v1 Joint 第 {b['t']} 步信息集 {b['key'][1]}（质量 {b['mass']}，世界 {sorted(I_['trace']['J1|IMM'][b['t']]['info_sets'][[repr(z['key']) for z in I_['trace']['J1|IMM'][b['t']]['info_sets']].index(repr(b['key']))]['worlds'])}）"
                 f"所选 {ch['kind']}({ch['unit']})，价值 {ch['value']}，信道 {chan_str(ch['channel'], sorted(ch['channel']))}：\n"
                 f"  按 KM-v2 精确检查不可行——视图 {b['why']['view']} 在输出 {b['why']['output']} 的支撑上新重构 {b['why']['new_targets']}。")
        cc = b["cf_v2_choice"]
        L.append(f"  反事实（同一信息集上换用 KM-v2 Joint 的菜单）：选 {cc['kind']}({cc['unit']})，价值 {cc['value']}，信道 "
                 f"{chan_str(cc['channel'], sorted(cc['channel']))}；该信息集即时代价 {b['cf_cost_in_infoset']}，按质量加权 {b['cf_cost_weighted']}。")
        L.append("  KM-v2 菜单的原始候选与判定：" + "；".join(
            f"{m['kind']}({m['unit']}) 价值 {m['value']} " + ("保留" if m["kept"] else "删除（" + m["removed_by"] + (
                f"：视图 {m['why']['view']} 在 {m['why']['output']} 上新重构 {m['why']['new_targets']}" if isinstance(m["why"], dict)
                else f"：分支 {m['why']} 后验超阈") + "）") for m in b["cf_v2_raw"]))
    dv = c["first_divergence_J1_J2"]
    if dv:
        L.append(f"- 实际运行中 KM-v1 与 KM-v2 的首个信道分叉（价值相同而信道不同 = LP 取了不同顶点）：第 {dv['t']} 步信息集 {dv['key'][1]}（质量 {dv['mass']}）。KM-v1 选 {dv['J1']['kind']}({dv['J1']['unit']}) "
                 f"价值 {dv['J1']['value']}；KM-v2 选 {dv['J2']['kind']}({dv['J2']['unit']}) 价值 {dv['J2']['value']}。"
                 f"该信息集内即时代价 {dv['imm_cost_in_infoset']}（按质量加权 {dv['imm_cost_weighted']}）。")
        L.append(f"  - KM-v2 下同一信息集的全部原始候选与判定：")
        for m in dv["J2_raw"]:
            why = m["why"]
            ws_ = ""
            if isinstance(why, dict):
                ws_ = f"视图 {why['view']} 在 {why['output']} 上新重构 {why['new_targets']}"
            elif why:
                ws_ = f"后验超阈的分支 {why}"
            L.append(f"    - {m['kind']}({m['unit']}) 价值 {m['value']}：{'保留' if m['kept'] else '删除（' + m['removed_by'] + '）'} {ws_}")
    u1, u2 = F(c["runs"]["J1|IMM"]["U"]), F(c["runs"]["J2|IMM"]["U"])
    L.append(f"- 总效用：KM-v1 Joint {u1}（每步 {u1 / c['H']}），KM-v2 Joint {u2}（每步 {u2 / c['H']}）；"
             f"差 {u1 - u2}，KM-v2/KM-v1 = {u2 / u1 if u1 else '—'}；KM-v2 泄露 {c['runs']['J1|IMM']['km2_mass']} → {c['runs']['J2|IMM']['km2_mass']}。\n")
    return "\n".join(L)


def main():
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    for seed in SEEDS:
        c = run_case(seed)
        (out / f"case_{seed}.json").write_text(json.dumps(fs(c), ensure_ascii=False, indent=1))
        (HERE / f"CASE_{seed}.md").write_text(md_case(c))
        print(seed, "ok", len(CHECKS), "checks", flush=True)
    (out / "export_checks.json").write_text(json.dumps({"n": len(CHECKS), "failed": [c for c in CHECKS if not c["ok"]]},
                                                       ensure_ascii=False))


if __name__ == "__main__":
    main()
