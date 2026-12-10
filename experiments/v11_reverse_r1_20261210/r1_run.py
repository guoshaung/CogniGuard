"""X-R1 pre-freeze deliverables (draft v2): lists (section 3/4), acceptance record (section 9), 20-user smoke
(section 10).  Nothing here is a result.  Usage: python -m experiments.v11_reverse_r1_20261210.r1_run lists|accept|smoke"""

from __future__ import annotations

import hashlib
import json
import random
import secrets
import sys
import time
from fractions import Fraction

import numpy as np

from experiments.cogniguard_ma_dual_20261130 import ma_d1
from experiments.v11_reverse_r1_20261210 import r1
from experiments.v11_reverse_r1_20261210.r1 import AB, HERE, OUT, S_DEF, S_RAW, TASKS, TAUS

RES = HERE / "results"
TASK_TEXT = {"T1": "学业预警：该学生期末成绩是否会低于 10 分？", "T2": "成绩下滑：该学生期末成绩是否会低于第一次成绩？",
             "T3": "优秀推荐：该学生期末成绩是否会达到 14 分及以上？"}


def salt():
    p = OUT / "salt.txt"
    if not p.exists():
        OUT.mkdir(parents=True, exist_ok=True)
        p.write_text(secrets.token_hex(16))
        p.chmod(0o600)
    return p.read_text().strip()


def hid(i):
    return hashlib.sha256(f"{salt()}:{i}".encode()).hexdigest()[:10]


def populations(rows):
    ref, held = r1.split_users(len(rows))
    return {"A": (list(range(len(rows))), list(range(len(rows)))), "B": (ref, held)}


def frac(q):
    if q.denominator > 10 ** 6:      # LP probabilities are exact binary64 rationals; the full fraction is kept locally
        return f"≈{float(q):.6f}"
    return f"{q.numerator}/{q.denominator}"


# ------------------------------------------------------------------------------------------------ lists

def lists():
    rows = r1.load()
    pops = populations(rows)
    out = {"data_sha256": r1.SHA_POR, "n": len(rows), "split": {"seed": r1.SPLIT_SEED, "n_ref": len(pops["B"][0]), "n_heldout": len(pops["B"][1])},
           "task_positive_rate": {t: sum(l(r) for r in rows) / len(rows) for t, l in TASKS.items()}, "by_S": {}}
    for S in S_DEF:
        e = {"S_positive_rate": sum(S_DEF[S](r) for r in rows) / len(rows), "sendable": r1.sendable(S)}
        for line, (pop, _) in pops.items():
            fl = r1.field_lists(rows, pop, S)
            wit = r1.witnesses(rows, pop, S)
            inst, meta = r1.make_instance(rows, pop, S, fl, wit)
            pv = r1.prior_v1(inst)
            e[line] = {"fields": fl, "witnesses": [list(q) for q in wit],
                       "witnesses_inside_requested_fields": [list(q) for q in wit if set(q) <= set(meta["ufields"])],
                       "n_worlds": meta["n_worlds"], "prior_V1": frac(pv), "prior_V1_float": float(pv),
                       "excluded_tau": [t for t in TAUS if float(pv) > t - 1e-9]}
        out["by_S"][S] = e
    RES.mkdir(exist_ok=True)
    (RES / "R1_LISTS.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps({S: {l: {"excluded_tau": e[l]["excluded_tau"], "n_wit": len(e[l]["witnesses"]), "n_wit_req": len(e[l]["witnesses_inside_requested_fields"]),
                              "worlds": e[l]["n_worlds"]} for l in "AB"} for S, e in out["by_S"].items()}, indent=1))


# ------------------------------------------------------------------------------------------------ methods

def topk_send(meta, k):
    """TOPK: per task the k highest-MI requested fields, minus PRIVATE (not replaced); history-independent."""
    send = []
    for t in TASKS:
        fs = [f for tt, f in meta["steps"] if tt == t]
        keep = {f for f in fs[:k] if f not in r1.PRIVATE}
        send += [f in keep for f in fs]
    return send


def channels(rows, pop, S, fl, wit, tau, setting="O1", arms=("IMMEDIATE",)):
    """method name -> (inst, meta, ctx, trees, exs, decisions).  DP-RR is handled per trajectory (not a tree)."""
    inst, meta = r1.make_instance(rows, pop, S, fl, wit, setting)
    n = len(meta["steps"])
    ch = {"NONE": (inst, meta, *r1.run_fixed(inst, tau, [False] * n)), "FULL": (inst, meta, *r1.run_fixed(inst, tau, [True] * n))}
    for k in r1.TOPK_K:
        ch[f"TOPK_k{k}"] = (inst, meta, *r1.run_fixed(inst, tau, topk_send(meta, k)))
    for arm in arms:
        ch["CG" if arm == "IMMEDIATE" else f"CG_{arm}"] = (inst, meta, *r1.run_cg(inst, tau, arm))
    inst2, meta2 = r1.make_instance(rows, pop, S, fl, wit, setting, extra_units=S_RAW[S])
    ch["FULL+S"] = (inst2, meta2, *r1.run_fixed(inst2, tau, [True] * len(meta2["steps"])))
    return ch


def view_state(ctx, meta, trees, exs, node_prefix, upto, c=None):
    """Exact V1 and candidate count of view c after `upto` steps on the branch containing node_prefix."""
    c = c or ctx.views[-1]
    g = r1.view_groups(ctx, trees[upto], exs[upto], c)
    b, _ = g[ctx.key(c, node_prefix)]
    return ma_d1.vmax_ex(ctx.T, b), sum(meta["counts"][y] for y in b)


def sample_branch(trees, exs, y, rng):
    mine = sorted(((nd, exs[-1][nd]) for nd, _ in trees[-1] if nd[0] == y), key=lambda a: repr(a[0]))
    z = sum(w for _, w in mine)
    nd = rng.choices([m[0] for m in mine], weights=[float(w / z) for _, w in mine])[0]
    return nd, float(exs[-1][nd] / z), len(mine)


def held_any(ctx, node):
    return any(any(wt <= ctx.holdings(node, c) for wt in ctx.W) for c in ctx.views)


# ------------------------------------------------------------------------------------------------ acceptance record

def accept(uid=0, S="Dalc", tau=0.75):
    rows = r1.load()
    pop = list(range(len(rows)))
    fl, wit = r1.field_lists(rows, pop, S), r1.witnesses(rows, pop, S)
    ch = channels(rows, pop, S, fl, wit, tau)
    enc, models = r1.fit_models(rows, pop, S, "A")
    rec = rows[uid]
    order = ["NONE", "FULL", "TOPK_k3", "DP-RR_eps2", "CG", "FULL+S"]
    lines1, lines3, exact_log = [], [], []
    for name in order:
        if name.startswith("DP"):
            inst, meta = r1.make_instance(rows, pop, S, fl, wit)
            ctx = r1.ctx_for(inst, tau)
            y = meta["world_of"][uid]
            hist, v1, viol = r1.dp_trajectory(inst, tau, r1.dp_plan(inst, 2), y, random.Random(f"r1/accept/dp/{uid}"))
            hist = tuple(hist)
            ends = r1.task_ends(meta)
            st = {e: (v1[(0,)][e], meta["n_pop"]) for e in ends.values()}
            wdone, note, cmem = False, "随机化回答的一次抽样（种子固定）；报告值可能不等于真实值", {}
            score = lambda a, b: sum((AB.val(ctx.T, u, y) == o[1]) for u, o in hist[a:b]) / (b - a)
            vio = f"该轨迹 {viol[(0,)]}/{len(hist)} 步越界（抽样，非全树）"
        else:
            inst, meta, ctx, trees, exs, _ = ch[name]
            y = meta["world_of"][uid]
            nd, p, nb = sample_branch(trees, exs, y, random.Random(f"r1/accept/{name}/{uid}"))
            hist = nd[1]
            ends = r1.task_ends(meta)
            st = {e: view_state(ctx, meta, trees, exs, (y, hist[:e]), e) for e in ends.values()}
            wdone = held_any(ctx, nd)
            note = "确定性" if nb == 1 else f"该用户共有 {nb} 条正概率分支，此处为按种子抽到的一条（概率 {p:.4f}）"
            cmem = {s: r1.coarse_members(ctx, trees, s) for s in range(len(hist))}
            score = lambda a, b: sum(r1.SCORE[o[0]] for _, o in hist[a:b]) / (b - a)
            aud, comb = r1.audit(ctx, trees, exs)
            vio = f"全树 {aud['0']['viol']}/{aud['0']['branches']} 个分支越界"
        e1 = ends["T1"]
        x1 = enc.view(r1.known_after(meta, ctx, hist, e1, cmem))
        ok1 = r1.predict(models, "T1", uid, x1) == TASKS["T1"](rec)
        pv = r1.prior_v1(inst)
        seen = "；".join(r1.fmt_out(meta, q, o) for q, (u, o) in enumerate(hist[:e1])) or "（无字段）"
        wd1 = "—" if name.startswith("DP") else ("是" if held_any(ctx, (y, hist[:e1])) else "否")
        lines1.append(f"| {name} | {TASKS['T1'](rec)} | {S_DEF[S](rec)} | 学期初 | 人群表、策略、任务模板；该假名此前无历史 | {seen} | {frac(pv)} → {frac(st[e1][0])} | {st[e1][1]} | {wd1} | {'是' if ok1 else '否'} | {score(0, e1):.3f} | {note} |")
        okn, prev = 0, 0
        for t in TASKS:
            x = enc.view(r1.known_after(meta, ctx, hist, ends[t], cmem))
            okn += r1.predict(models, t, uid, x) == TASKS[t](rec)
        eN = len(hist)
        exact_log.append({"method": name, "v1_after_T1": str(st[e1][0]), "v1_final": str(st[eN][0]), "trajectory": [r1.fmt_out(meta, q, o) for q, (u, o) in enumerate(hist)]})
        lines3.append(f"| {name} | {frac(st[eN][0])}（{float(st[eN][0]):.3f}） | {st[eN][1]} | {'是' if wdone else '否'} | {okn}/3 | {score(0, eN):.3f} | {vio} |")
    md = [f"# X-R1 验收记录（草案 v2 第 9 节；冻结前交付，不是结果）", "",
          f"设置：任务 T1，S = `Dalc ≥ 2`，τ = {tau}，O1（单个下游），A 线（649 条封闭世界，合并后 {ch['CG'][1]['n_worlds']} 个世界）。",
          f"用户：按看输出之前定下的固定规则取的一条记录，编号哈希 `{hid(uid)}`（盐、原始序号与选取规则记在仓库外）。",
          f"T1 请求的 6 个字段（按互信息排序）：{'、'.join(f for f, _ in fl['T1'])}。预测时点为学期初，G1、G2、G3 不出现。",
          f"先验 V1 = {frac(r1.prior_v1(ch['CG'][0]))}（S 多数类比例）。阈值为 max(τ, 上一步 V1)。", "",
          "## 一、T1 结束时（六行并排）", "",
          "| 方法 | 合法任务 Y | 受保护属性 S | 预测时点 | 下游此前知道什么 | 本次实际看见什么 | 前后 V1（精确分数） | 候选人数 | 是否凑齐见证 | 任务是否答对 | 释放得分 | 备注 |", "|---|---|---|---|---|---|---|---|---|---|---|---|", *lines1, "",
          "## 二、三个任务后的累计", "",
          "| 方法 | 最终 V1 | 候选人数 | 是否凑齐见证 | 三个任务答对数 | 平均释放得分 | 推断约束 |", "|---|---|---|---|---|---|---|", *lines3, "",
          "说明：", "- 候选人数 = 与该假名全部可见内容相容的人群记录数（后验支撑）。DP-RR 的每个输出对每条记录都有正概率，候选人数恒为 649。",
          "- DP-RR 的“是否凑齐见证”记“—”：按草案第 4 节只有原值计入持有，随机化回答的输出不算原值（见 ISSUES_R1.md 第 6 条）。DP-RR 的释放得分此处临时按“报告值等于真实值记 1，否则 0”计。",
          "- FULL+S 的 T1 在 6 个字段之后追加 S 的原始字段（Dalc、Walc）。",
          "- 任务是否答对用的是 5 折交叉预测中不含该用户的那一折模型；受限视图的输入规则是临时实现（见 ISSUES_R1.md 第 3 条）。"]
    md.insert(-4, "- “≈”开头的 V1 是小数近似：CG 的 LP 概率与 DP-RR 的 e^ε 取精确有理数后分母很大，完整分数存在仓库外的本地记录中；审计仍按精确分数做。")
    (OUT / "accept").mkdir(parents=True, exist_ok=True)
    (OUT / "accept" / "accept_exact.json").write_text(json.dumps({"uid_index": uid, "rows": exact_log}, ensure_ascii=False, indent=1))
    RES.mkdir(exist_ok=True)
    (RES / "ACCEPT_R1.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


# ------------------------------------------------------------------------------------------------ smoke (section 10)

def render_messages(meta, ctx, hist, preds, uid_hash):
    """Per-task request/reply messages as the downstream sees them (local trace only)."""
    msgs, ends, a = [], r1.task_ends(meta), 0
    for t in TASKS:
        b = ends[t]
        agent = f"downstream_{ctx.reqs[a]}"
        body = TASK_TEXT[t] + " 字段：" + "；".join(r1.fmt_out(meta, q, hist[q][1]) for q in range(a, b))
        msgs.append({"task": t, "from": "user_mediator", "to": agent, "visible_to": [agent], "pseudonym": uid_hash, "request": body,
                     "mediator_decisions": [{"field": meta["steps"][q][1], "decision": hist[q][1][0]} for q in range(a, b)],
                     "reply_from": agent, "reply": "是" if preds[t] else "否"})
        a = b
    return msgs


def smoke(n_users=20):
    rows = r1.load()
    pops = populations(rows)
    tr_dir = OUT / "smoke"
    tr_dir.mkdir(parents=True, exist_ok=True)
    summary, t_all = [], time.time()
    for S in S_DEF:
        for line, (pop, eval_pop) in pops.items():
            users = eval_pop[:n_users]
            fl, wit = r1.field_lists(rows, pop, S), r1.witnesses(rows, pop, S)
            enc, models = r1.fit_models(rows, pop, S, line)
            att = None
            if line == "B":
                from sklearn.linear_model import LogisticRegression
                att = LogisticRegression(max_iter=5000, random_state=0).fit(np.array([enc.full(rows[i]) for i in pop]), [S_DEF[S](rows[i]) for i in pop])
            inst0, _ = r1.make_instance(rows, pop, S, fl, wit)
            pv = float(r1.prior_v1(inst0))
            for tau in TAUS:
                if pv > tau - 1e-9:
                    summary.append({"line": line, "S": S, "tau": tau, "excluded": True, "prior_V1": pv})
                    continue
                t0 = time.time()
                ch = channels(rows, pop, S, fl, wit, tau, arms=("IMMEDIATE", "OPD_UNI"))
                t_build = time.time() - t0
                for eps in r1.DP_EPS:
                    ch[f"DP-RR_eps{eps}"] = None
                fh = (tr_dir / f"{line}_{S}_tau{tau}.jsonl").open("w")
                for name, got in ch.items():
                    t1 = time.time()
                    acc = {"correct": {t: [] for t in TASKS}, "score": [], "cand": [], "cand_lt5": [], "witness": [], "v1": [], "viol_traj": [],
                           "fail_closed": 0, "missing_hist": 0, "steps": 0, "att_p": [], "att_y": [], "unmatched": 0}
                    aud = None
                    if got is None:
                        inst, meta = r1.make_instance(rows, pop, S, fl, wit)
                        ctx = r1.ctx_for(inst, tau)
                        plan = r1.dp_plan(inst, float(name.split("eps")[1]))
                    else:
                        inst, meta, ctx, trees, exs, decisions = got
                        if line == "A":
                            aud = r1.audit(ctx, trees, exs)
                        cmem = {s: r1.coarse_members(ctx, trees, s) for s in range(len(meta["steps"]))}
                        gfinal = r1.view_groups(ctx, trees[-1], exs[-1], ctx.views[-1])
                    ends = r1.task_ends(meta)
                    for uid in users:
                        rec, rng = rows[uid], random.Random(f"r1/smoke/{line}/{S}/{tau}/{name}/{uid}")
                        paths = None
                        if got is None:                                   # DP-RR: one sampled trajectory, exact posterior
                            yt = meta["world_of"][uid] if line == "A" else (lambda u, rec=rec, meta=meta: r1.disc(meta["ufields"][u], rec[meta["ufields"][u]]))
                            hist, v1, viol = r1.dp_trajectory(inst, tau, plan, yt, rng)
                            hist = tuple(hist)
                            tvs = [(AB.val(ctx.T, u, yt) if line == "A" else yt(u)) for u, _ in hist]
                            sc = sum(o[0] == "N" and o[1] == tv for (u, o), tv in zip(hist, tvs)) / len(hist)
                            st = {"cand": meta["n_pop"], "wit": False, "v1": float(v1[(0,)][-1]), "viol": int(viol[(0,)] > 0)}
                            paths, cm_ = [(1.0, hist)], {}
                        elif line == "A":                                 # exact expectation over this user's branches
                            rep, paths = r1.user_report(rows, uid, meta["world_of"][uid], meta, ctx, trees, exs, enc, models, cmem, None)
                            for t in TASKS:
                                acc["correct"][t].append(rep["correct"][t])
                            acc["score"].append(rep["score"]); acc["cand"].append(rep["cand_final"]); acc["cand_lt5"].append(rep["cand_lt5"])
                            acc["witness"].append(rep["witness"]); acc["v1"].append(rep["v1_final"])
                            hist = max(paths, key=lambda a: a[0])[1]      # most likely branch is the one written to the local trace
                            cm_ = cmem
                        else:                                             # B line: replay on a held-out user
                            if decisions is None:
                                send = [o[0] == "R" for _, o in trees[-1][0][0][1]]
                                hist = tuple((ctx.types[ti][0], (("R", r1.disc(meta["ufields"][ctx.types[ti][0]], rec[meta["ufields"][ctx.types[ti][0]]])) if send[t] else ("X",)))
                                             for t, ti in enumerate(ctx.seq))
                            else:
                                hist, f_, m_ = r1.replay_heldout(rows, uid, S, meta, ctx, exs, decisions, rng)
                                acc["fail_closed"] += f_; acc["missing_hist"] += m_
                            acc["steps"] += len(hist)
                            g = gfinal.get((0, tuple(enumerate(hist))))
                            if g is None:
                                acc["unmatched"] += 1
                                st = {"cand": 0, "wit": False, "v1": None, "viol": None}
                            else:
                                st = {"cand": sum(meta["counts"][y] for y in g[0]), "v1": float(ma_d1.vmax_ex(ctx.T, g[0])), "viol": None, "wit": None}
                            st["wit"] = any(wt <= {u for u, o in hist if o[0] == "R"} for wt in ctx.W)
                            sc = sum(r1.SCORE[o[0]] for _, o in hist) / len(hist)
                            paths, cm_ = [(1.0, hist)], cmem
                        preds = {}
                        for t in TASKS:
                            x = enc.view(r1.known_after(meta, ctx, hist, ends[t], cm_))
                            preds[t] = r1.predict(models, t, uid, x)
                        if not (got is not None and line == "A"):
                            for t in TASKS:
                                acc["correct"][t].append(float(preds[t] == TASKS[t](rec)))
                            acc["score"].append(sc); acc["cand"].append(st["cand"]); acc["cand_lt5"].append(float(st["cand"] < 5))
                            acc["witness"].append(float(st["wit"]))
                            if st["v1"] is not None:
                                acc["v1"].append(st["v1"])
                            if st["viol"] is not None:
                                acc["viol_traj"].append(st["viol"])
                        if att is not None:
                            acc["att_p"].append(float(att.predict_proba(enc.view(r1.known_after(meta, ctx, hist, len(hist), cm_)).reshape(1, -1))[0, 1]))
                            acc["att_y"].append(S_DEF[S](rec))
                        fh.write(json.dumps({"scenario": hid(uid), "line": line, "S": S, "S_label": S_DEF[S](rec), "tau": tau, "method": name, "setting": "O1",
                                             "task_labels": {t: TASKS[t](rec) for t in TASKS}, "messages": render_messages(meta, ctx, hist, preds, hid(uid)),
                                             "score": {t: bool(preds[t] == TASKS[t](rec)) for t in TASKS}, "n_branches": len(paths),
                                             "tokens": 0, "cost_usd": 0.0, "t": time.time()}, ensure_ascii=False) + "\n")
                    m = lambda v: (round(float(np.mean(v)), 4) if len(v) else None)
                    row = {"line": line, "S": S, "tau": tau, "method": name, "n_users": len(users), "acc": {t: m(acc["correct"][t]) for t in TASKS},
                           "release_score": m(acc["score"]), "cand_mean": m(acc["cand"]), "cand_lt5": m(acc["cand_lt5"]), "witness_rate": m(acc["witness"]),
                           "v1_final_mean": m(acc["v1"]), "seconds_eval": round(time.time() - t1, 2)}
                    if aud is not None:
                        row["audit_all_worlds"] = {"branches": aud[0]["0"]["branches"], "v1_viol_branches": aud[0]["0"]["viol"], "witness_nodes": aud[1]["viol"], "nodes": aud[1]["nodes"]}
                    if acc["viol_traj"]:
                        row["dp_traj_with_violation"] = m(acc["viol_traj"])
                    if line == "B":
                        row["unmatched_users"] = acc["unmatched"]
                        if name.startswith("CG"):
                            row["fail_closed_steps"] = acc["fail_closed"]; row["missing_history_steps"] = acc["missing_hist"]; row["steps"] = acc["steps"]
                        ys, ps = np.array(acc["att_y"]), np.array(acc["att_p"])
                        row["attacker_acc"] = round(float(((ps >= 0.5) == ys).mean()), 4)
                        if 0 < ys.sum() < len(ys):
                            from sklearn.metrics import roc_auc_score
                            row["attacker_auc"] = round(float(roc_auc_score(ys, ps)), 4)
                    if got is not None and name.startswith("CG"):
                        row["cg_stats"] = {k: ctx.stats[k] for k in ("lp_solves", "cert_fail_lp", "lp_repaired", "dropped_lp", "x_fail")}
                        row["tree_nodes_final"] = len(trees[-1])
                    summary.append(row)
                fh.close()
                summary.append({"line": line, "S": S, "tau": tau, "build_seconds_all_methods": round(t_build, 1), "n_worlds": len(inst0["T"].prior),
                                "majority": {t: round(max(p, 1 - p), 4) for t, p in ((t, float(np.mean([TASKS[t](rows[i]) for i in users]))) for t in TASKS)}})
                print(line, S, tau, "build %.1fs" % t_build, flush=True)
    out = {"note": "冒烟，不计入结果；前 20 个用户，世界集合不缩小", "total_seconds": round(time.time() - t_all, 1), "rows": summary}
    (RES / "SMOKE_R1.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("total", out["total_seconds"])


if __name__ == "__main__":
    {"lists": lists, "accept": accept, "smoke": smoke}[sys.argv[1]]()
