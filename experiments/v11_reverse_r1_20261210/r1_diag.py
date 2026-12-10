"""X-R1 early-term version (draft v2): two diagnostics requested by the author on 2026-12-10.  Offline, no model.

    python -m experiments.v11_reverse_r1_20261210.r1_diag

D1  Task gain FULL - NONE, per task, balanced accuracy, user-level paired bootstrap (10,000 resamples, seed 0,
    95% percentile interval).  Classifier, split, field lists and the restricted-view input rule are those of r1.py
    (unchanged).  A line: all 649 users, 5-fold cross prediction.  B line: the 40% held-out users.  FULL / NONE do
    not depend on tau; they depend on S only through the sendable fields and the field lists, so one row per S.
    Extra reference row ALL = the classifier's own training input (every sendable field), not a method of the draft.
D2  B line: share of steps at which a held-out user's posterior is DEFINED, i.e. the reference tree still contains
    the history the downstream has seen (some reference record is compatible with it), per method and (S, tau),
    with a per-user summary.  CG uses r1.replay_heldout (one sampled trajectory per user, seed r1/diag/...).
Nothing here changes a definition of the draft; open points are listed in the output under "notes".
"""
from __future__ import annotations

import json
import random
import time

import numpy as np

from experiments.v11_reverse_r1_20261210 import r1, r1_run
from experiments.v11_reverse_r1_20261210.r1 import HERE, S_DEF, TASKS, TAUS

RES = HERE / "results"
N_BOOT, BOOT_SEED = 10_000, 0


def bal_acc(y, p):
    y, p = np.asarray(y), np.asarray(p)
    pos, neg = y == 1, y == 0
    if pos.sum() == 0 or neg.sum() == 0:
        return float("nan")
    return float(((p[pos] == 1).mean() + (p[neg] == 0).mean()) / 2)


def boot(y, pa, pb):
    """paired user-level bootstrap of bal_acc(pa), bal_acc(pb) and their difference."""
    y, pa, pb = map(np.asarray, (y, pa, pb))
    rng = np.random.default_rng(BOOT_SEED)
    n = len(y)
    idx = rng.integers(0, n, size=(N_BOOT, n))
    Y, A, B = y[idx], pa[idx], pb[idx]
    pos, neg = Y == 1, Y == 0
    ok = (pos.sum(1) > 0) & (neg.sum(1) > 0)

    def ba(P):
        with np.errstate(invalid="ignore", divide="ignore"):
            return (((P == 1) & pos).sum(1) / pos.sum(1) + ((P == 0) & neg).sum(1) / neg.sum(1)) / 2
    a, b = ba(A)[ok], ba(B)[ok]
    q = lambda v: [round(float(x), 4) for x in np.percentile(v, [2.5, 97.5])]      # noqa: E731
    return {"a_ci95": q(a), "b_ci95": q(b), "diff_ci95": q(a - b), "resamples_used": int(ok.sum())}


def d1(rows, pops):
    out = []
    for S in S_DEF:
        for line, (pop, eval_pop) in pops.items():
            fl, wit = r1.field_lists(rows, pop, S), r1.witnesses(rows, pop, S)
            enc, models = r1.fit_models(rows, pop, S, line)
            inst, meta = r1.make_instance(rows, pop, S, fl, wit)
            ends = r1.task_ends(meta)
            for t, lab in TASKS.items():
                fs = [f for _, f in meta["steps"][:ends[t]]]                 # accumulated under the pseudonym (r1.known_after)
                y, pf, pn, pall = [], [], [], []
                for uid in eval_pop:
                    rec = rows[uid]
                    y.append(lab(rec))
                    pf.append(r1.predict(models, t, uid, enc.view({f: ("R", r1.disc(f, rec[f])) for f in fs})))
                    pn.append(r1.predict(models, t, uid, enc.view({})))
                    pall.append(r1.predict(models, t, uid, enc.full(rec)))
                b = boot(y, pf, pn)
                acc = lambda p: round(float((np.array(p) == np.array(y)).mean()), 4)   # noqa: E731
                pr = float(np.mean(y))
                out.append({"line": line, "S": S, "task": t, "n_users": len(eval_pop), "positive_rate": round(pr, 4),
                            "majority_acc": round(max(pr, 1 - pr), 4), "fields_seen_by_FULL": len(set(fs)),
                            "FULL_bal_acc": round(bal_acc(y, pf), 4), "FULL_ci95": b["a_ci95"], "FULL_acc": acc(pf),
                            "NONE_bal_acc": round(bal_acc(y, pn), 4), "NONE_ci95": b["b_ci95"], "NONE_acc": acc(pn),
                            "gain_FULL_minus_NONE": round(bal_acc(y, pf) - bal_acc(y, pn), 4), "gain_ci95": b["diff_ci95"],
                            "FULL_predicted_positive": int(sum(pf)), "NONE_predicted_positive": int(sum(pn)),
                            "ALL_sendable_bal_acc_reference": round(bal_acc(y, pall), 4), "ALL_sendable_acc_reference": acc(pall),
                            "resamples_used": b["resamples_used"]})
    return out


def d2(rows, pops):
    pop, held = pops["B"]
    out = []
    for S in S_DEF:
        fl, wit = r1.field_lists(rows, pop, S), r1.witnesses(rows, pop, S)
        inst0, _ = r1.make_instance(rows, pop, S, fl, wit)
        pv = float(r1.prior_v1(inst0))
        for tau in TAUS:
            if pv > tau - 1e-9:
                out.append({"S": S, "tau": tau, "excluded": True, "prior_V1": round(pv, 4)})
                continue
            ch = r1_run.channels(rows, pop, S, fl, wit, tau, arms=("IMMEDIATE", "OPD_UNI"))
            for name, (inst, meta, ctx, trees, exs, decisions) in ch.items():
                keys = [{ctx.key((0,), nd) for nd, _ in tr} for tr in trees]
                n = len(meta["steps"])
                per_user, fail, missing, kinds = [], 0, 0, {"R": 0, "D": 0, "X": 0}
                first_undef = []
                for uid in held:
                    rec = rows[uid]
                    if decisions is None:
                        send = [o[0] == "R" for _, o in trees[-1][0][0][1]]
                        hist = tuple((ctx.types[ti][0], (("R", r1.disc(meta["ufields"][ctx.types[ti][0]], rec[meta["ufields"][ctx.types[ti][0]]])) if send[q] else ("X",)))
                                     for q, ti in enumerate(ctx.seq))
                    else:
                        hist, f_, m_ = r1.replay_heldout(rows, uid, S, meta, ctx, exs, decisions, random.Random(f"r1/diag/{S}/{tau}/{name}/{uid}"))
                        fail += f_
                        missing += m_
                    for _, o in hist:
                        kinds[o[0]] += 1
                    dfn = [(0, tuple(enumerate(hist[:q + 1]))) in keys[q + 1] for q in range(n)]
                    per_user.append(sum(dfn) / n)
                    first_undef.append(dfn.index(False) + 1 if False in dfn else None)
                pu = np.array(per_user)
                fu = [x for x in first_undef if x is not None]
                out.append({"S": S, "tau": tau, "method": name, "n_users": len(held), "steps_per_user": n,
                            "defined_step_share": round(float(pu.mean()), 4),
                            "users_all_steps_defined": round(float((pu == 1).mean()), 4),
                            "users_final_step_defined": round(float(np.mean([x is None for x in first_undef])), 4),
                            "per_user_share_quantiles": {k: round(float(np.percentile(pu, q)), 4) for k, q in (("min", 0), ("p25", 25), ("p50", 50), ("p75", 75), ("max", 100))},
                            "first_undefined_step_median": (float(np.median(fu)) if fu else None),
                            "output_kinds": kinds,
                            **({"fail_closed_steps": fail, "missing_history_steps": missing} if decisions is not None else {})})
            # DP-RR: every output has positive probability under every reference record, so the posterior is always
            # defined; the only degenerate steps are values never seen in the reference set (sent as "not provided").
            inst, meta = r1.make_instance(rows, pop, S, fl, wit)
            plan = r1.dp_plan(inst, 2)
            unseen = sum(r1.disc(meta["ufields"][p["u"]], rows[uid][meta["ufields"][p["u"]]]) not in p["dom"] for uid in held for p in plan)
            out.append({"S": S, "tau": tau, "method": "DP-RR (all eps)", "n_users": len(held), "steps_per_user": len(plan),
                        "defined_step_share": 1.0, "users_all_steps_defined": 1.0, "users_final_step_defined": 1.0,
                        "steps_value_unseen_in_reference": int(unseen)})
            print("D2", S, tau, flush=True)
    return out


NOTES = [
    "D1 的 FULL 指草案的 FULL 方法：到该任务为止累计请求过的字段全部给原值（T1 为 6 个字段，T2、T3 为累计并集），不是全部可发送字段。ALL 一行是分类器训练时的输入（全部可发送字段），仅作参照，不是草案里的方法。",
    "NONE 的输入是全零向量（r1.py 的临时输入规则，ISSUES_R1 第 7、24 条）。此时分类器输出只由截距与“全零”这一训练中从未出现的输入决定，不保证等于多数类；A 线各折的常数预测可能不同。因此 NONE 的平衡准确率理论上应为 0.5，偏离 0.5 的部分来自各折常数不同。",
    "FULL 的输入只点亮被请求字段的独热位，其余字段为全零，同样是训练分布之外的输入。FULL 减 NONE 的增益因此同时受“字段信息量”和“输入规则”两者影响，本诊断无法把两者分开；ALL 一行给出不受输入规则影响的上限参照。",
    "区间为用户级配对 bootstrap，10,000 次，种子 0，百分位法。某次重采样若只含一类标签则丢弃，实际使用次数见 resamples_used。",
    "D2 的“有定义后验”按“参考集的历史树中存在下游所见的同一段历史”判定。固定方法（NONE、FULL、TOPK、FULL+S）是确定性的；CG 每个用户按 r1.replay_heldout 抽一条轨迹（该函数的机制行规则是临时实现，ISSUES_R1 第 11、22 条）。",
    "D2 中 CG 的“未提供”有两种来源：控制器在该信息集上本来就选择不提供；或留出用户与参考集不相容而失败关闭（表中“不相容而未提供”）。后一种“未提供”在参考集的历史树里往往不是该处的合法输出，于是此后的历史在树中不存在（表中“历史不存在”的步数），后验从这一步起无定义。CG 的有定义比例因此与 FULL 接近，而不是更高。",
    "D1 按 S 分行是因为可发送字段与字段名单随 S 变化；同一任务在四个 S 下的数值不是独立重复。",
]


def main():
    t0 = time.time()
    rows = r1.load()
    pops = r1_run.populations(rows)
    a = d1(rows, pops)
    print("D1 done %.1fs" % (time.time() - t0), flush=True)
    b = d2(rows, pops)
    out = {"version": "期初版（v2 草案，学期初字段）诊断；不是结果，不改定义", "bootstrap": {"n": N_BOOT, "seed": BOOT_SEED, "unit": "user", "ci": "percentile 95%"},
           "split": {"seed": r1.SPLIT_SEED, "n_ref": len(pops["B"][0]), "n_heldout": len(pops["B"][1])},
           "D1_task_gain": a, "D2_defined_posterior": b, "notes": NOTES, "seconds": round(time.time() - t0, 1)}
    (RES / "DIAG_R1.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    md = ["# X-R1 期初版诊断（草案 v2；不是结果，不改定义）", "",
          "作者 2026-12-10 要求的两项诊断。离线，不调用模型。脚本 `r1_diag.py`，完整数字 `results/DIAG_R1.json`。", "",
          "## 诊断一：FULL 减 NONE 的任务增益（平衡准确率）", "",
          f"用户级配对 bootstrap {N_BOOT:,} 次，种子 {BOOT_SEED}，95% 百分位区间。A 线 649 人（5 折交叉预测），B 线留出 {len(pops['B'][1])} 人。", "",
          "| 线 | S | 任务 | 人数 | 正例比例 | FULL | 95% 区间 | NONE | 95% 区间 | 增益 FULL − NONE | 95% 区间 | 参照：全部可发送字段 |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in a:
        md.append(f"| {r['line']} | {r['S']} | {r['task']} | {r['n_users']} | {r['positive_rate']:.3f} | {r['FULL_bal_acc']:.3f} | [{r['FULL_ci95'][0]:.3f}, {r['FULL_ci95'][1]:.3f}] | {r['NONE_bal_acc']:.3f} | [{r['NONE_ci95'][0]:.3f}, {r['NONE_ci95'][1]:.3f}] | {r['gain_FULL_minus_NONE']:+.3f} | [{r['gain_ci95'][0]:+.3f}, {r['gain_ci95'][1]:+.3f}] | {r['ALL_sendable_bal_acc_reference']:.3f} |")
    md += ["", "## 诊断二：B 线留出用户“有定义后验”的步骤比例", "",
           f"留出 {len(pops['B'][1])} 人，每人 18 步（FULL+S 多出 S 的原始字段）。“有定义”= 参考集的历史树里存在下游所见的同一段历史。", "",
           "| S | τ | 方法 | 有定义步骤占比 | 全部步骤都有定义的用户 | 最后一步有定义的用户 | 每用户占比 最小 / 中位 / 最大 | 首次无定义的步（中位） | CG：不相容而未提供的步 | CG：历史不存在的步 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in b:
        if r.get("excluded"):
            md.append(f"| {r['S']} | {r['tau']} | （先验 V1 = {r['prior_V1']} 已超过 τ，按冻结规则排除） | | | | | | | |")
            continue
        q = r.get("per_user_share_quantiles")
        md.append(f"| {r['S']} | {r['tau']} | {r['method']} | {r['defined_step_share']:.3f} | {r['users_all_steps_defined']:.3f} | {r['users_final_step_defined']:.3f} | "
                  + (f"{q['min']:.2f} / {q['p50']:.2f} / {q['max']:.2f}" if q else "—") + f" | {r.get('first_undefined_step_median') if r.get('first_undefined_step_median') is not None else '—'} | "
                  + (f"{r['fail_closed_steps']} / {r['n_users'] * r['steps_per_user']}" if "fail_closed_steps" in r else "—") + " | " + (f"{r['missing_history_steps']} / {r['n_users'] * r['steps_per_user']}" if "missing_history_steps" in r else "—") + " |")
    md += ["", "## 说明与算不清之处", ""] + [f"{i + 1}. {n}" for i, n in enumerate(NOTES)]
    (RES / "DIAG_R1.md").write_text("\n".join(md) + "\n")
    print("total %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
