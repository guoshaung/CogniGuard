"""v30 评价管线：把机制作用到真实学生、训练独立攻击者、计算全部指标。

流程（每个 数据集 × 敏感属性 × 变体 × 宇宙）：
  1. 分段参数与世界模型 p(x, s) 只用 ctrl 角色学生（`data.fit_bins`、`mech.fit_world`）；
  2. 每个方法 × 参数 → 每个实例一个策略（只依赖可见 x）；
  3. 每个学生的输出分布 P(transcript | x)（精确枚举，不抽样）；
  4. 独立攻击者在 atk 角色学生的"实际可见输出"上训练：联盟 c 只看到 c 成员收到的输出符号（含拒绝 X 与降级 D）+ 实例标识；
     强背景攻击者再加 studentInfo / 问卷背景字段。样本权重 = 输出概率。
     校准：atk 学生按身份 5 折交叉拟合（OULAD 等渗，UCI Platt），最终模型在全部 atk 上训练；
  5. 在 test 角色学生上评价（真实标签只在这里使用）；
  6. 模型内参照：控制器后验 P_model(s | v) 作为"模型内贝叶斯攻击者"，以及控制器模型下的上限违反量与互信息；
  7. 服务：服务预测器在 ctrl 学生的全部释放输出上训练，预测服务目标 y，在 test 学生上评价；另报释放得分。
攻击者概率是"经校准的经验估计"，不等于不可观测的真实后验；报告中分开命名。
"""
from __future__ import annotations
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")   # 单线程：低优先级单进程，避免 OpenMP 在高负载下空转

import json
import math
import time
from collections import defaultdict

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score

import data as D
import mech as M

K_FOLD = 5
TAU_E = 0.75             # 经验高置信风险的评价阈值（事先固定）
HC = 0.9
SYMS = [("R", 0), ("R", 1), ("R", 2), ("D", 0), ("D", 1), ("X",)]
SYM_IX = {s: i for i, s in enumerate(SYMS)}


# ------------------------------------------------------------------ method grid (事先登记)
def method_grid():
    g = [("NONE", None)]
    g += [("STATIC", (k, n)) for k in ("D", "X") for n in (1, 2, 3)]
    taus = [0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95]
    g += [("P1", t) for t in taus] + [("P2", t) for t in taus]
    g += [("E1", e) for e in (0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5)]
    g += [("E2", (d, al)) for al in ("greedy", "uniform") for d in (0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1)]
    g += [("E3", t) for t in taus]
    return g


def make_policy(world, meth, param, order):
    if meth == "NONE":
        return M.none_policy(world)
    if meth == "STATIC":
        return M.static_policy(world, param[0], param[1], order)
    if meth == "P1":
        return M.build_lp_policy(world, "cap", param, M.coalitions(1))
    if meth == "P2":
        return M.build_lp_policy(world, "cap", param, M.coalitions(2))
    if meth == "E1":
        return M.build_lp_policy(world, "ratio", param, M.coalitions(2))
    if meth == "E2":
        return M.build_mi_policy(world, param[0], M.coalitions(2), alloc=param[1])
    if meth == "E3":
        return M.build_e3_policy(world, param, M.coalitions(2))
    raise ValueError(meth)


def protected(meth):
    return {"P1": M.coalitions(1)}.get(meth, M.coalitions(2))


# ------------------------------------------------------------------ setup
def prepare(dataset, sname, universe, variant="main"):
    if dataset == "oulad":
        recs, excl = D.load_oulad(lag=28) if variant.startswith("lag28") else D.load_oulad()
    else:
        recs, excl = D.load_uci()
    base_var = variant.replace("_swap", "")
    if base_var == "no_withdrawn":                      # S1 敏感性：排除 Withdrawn（及格 vs Fail）
        recs = [r for r in recs if not r["withdrawn"]]
    if base_var == "svc_submitted":                     # 服务目标敏感性：只用截点后第一次 TMA 已提交者
        recs = [r for r in recs if r["y_submitted"]]
    if variant.startswith("temporal"):                 # 时间外推：2013 → 2014，同课程、同学期字母的 2013 学期作为模型来源
        for r in recs:
            mod, pres = r["inst"].split("-")
            r["inst"] = f"{mod}-{pres[4]}"
    parts = D.assign(recs, dataset, universe)
    if variant.startswith("temporal"):
        parts["ctrl"] = [r for r in parts["ctrl"] if r["year"] == "2013"]
        parts["atk"] = [r for r in parts["atk"] if r["year"] == "2013"]
        have = {r["inst"] for r in parts["ctrl"]}
        parts["test"] = [r for r in parts["test"] if r["year"] == "2014" and r["inst"] in have]
    if variant.endswith("_swap"):                      # 两折交叉拟合的第二折：控制器训练与测试互换角色
        parts["ctrl"], parts["test"] = parts["test"], parts["ctrl"]
    params = D.fit_bins(parts["ctrl"], dataset)
    for L in parts.values():
        for r in L:
            r["x"] = D.discretize(r, params)
            r["s"] = r[sname]
            r["fold"] = int(D.u01("fold", dataset, r["sid"]) * K_FOLD)
    insts = sorted({r["inst"] for r in parts["ctrl"]})
    parts = {k: [r for r in L if r["inst"] in set(insts)] for k, L in parts.items()}
    worlds = {}
    for inst in insts:
        L = [r for r in parts["ctrl"] if r["inst"] == inst]
        worlds[inst] = M.fit_world([r["x"] for r in L], [r["s"] for r in L])
    return {"dataset": dataset, "S": sname, "variant": variant, "universe": universe, "parts": parts,
            "insts": insts, "worlds": worlds, "excl": excl, "params": params}


# ------------------------------------------------------------------ features
def view_feats(tr, c):
    v = np.zeros(len(SYMS) * M.N_UNITS)
    for j in c:
        v[j * len(SYMS) + SYM_IX[tr[j]]] = 1
    return v


def expand(recs, dists, c, insts, bg_keys=None, bg_vocab=None, aggregate=True, compact=False, by_student=False):
    """学生 × 可能视图 展开并合并：先按 (实例, x, 标签, 折, 背景) 把学生分组（同组学生的输出分布完全相同），
    再按 (实例, 视图, 标签, 折, 背景) 累加权重。返回 X, y, w, fold, view_key。合并不改变任何加权估计。"""
    ii = {k: i for i, k in enumerate(insts)}
    grp = defaultdict(int)
    for r in recs:
        bgt = tuple(r["bg"][k] for k in bg_keys) if bg_keys else ()
        # by_student：测试集保存逐学生预测（仓库外）用于学生层 bootstrap；第 4 个键位放学生编号而非折号
        grp[(r["inst"], r["x"], r["s"], r["sid"] if by_student else r["fold"], bgt)] += 1
    vcache = {}
    acc = defaultdict(float)
    for (inst, x, s_, fold, bgt), n in grp.items():
        if (inst, x) not in vcache:
            dv = defaultdict(float)
            for tr, p in dists[(inst, x)].items():
                dv[M.view(tr, c)] += p
            vcache[(inst, x)] = dv
        for v, p in vcache[(inst, x)].items():
            if p > 0:
                acc[(inst, v, s_, fold, bgt)] += n * p
    if not acc:
        return np.zeros((0, 0)), np.zeros(0), np.zeros(0), np.zeros(0), []
    keys = list(acc)
    if compact:
        # HGB 用紧凑类别编码：每个成员一列输出符号码、一列实例码、每个背景字段一列码（信息与宽编码相同）
        local = {}
        for (kk, val) in sorted(bg_vocab or {}, key=lambda t: bg_vocab[t]):
            local.setdefault(kk, {})
            local[kk][val] = len(local[kk])                # 每个背景字段内的类别码（只来自攻击者训练集词表）
        X = np.zeros((len(keys), len(c) + 1 + len(bg_keys or [])))
        for k, (inst, v, s_, fold, bgt) in enumerate(keys):
            X[k, :len(c)] = [SYM_IX[sym] for sym in v]
            X[k, len(c)] = ii[inst]
            for q, val in enumerate(bgt):
                X[k, len(c) + 1 + q] = local.get(bg_keys[q], {}).get(val, np.nan)   # 未见类别 → 缺失
        y = np.array([k[2] for k in keys])
        w = np.array([acc[k] for k in keys])
        return X, y, w, np.array([k[3] for k in keys]), [(k[0], k[1]) for k in keys]
    nf = len(SYMS) * M.N_UNITS
    ni = len(insts)
    width = nf + ni + (nf * ni if ni > 1 else 0) + (len(bg_vocab) if bg_keys else 0)
    X = np.zeros((len(keys), width))
    for k, (inst, v, s_, fold, bgt) in enumerate(keys):
        cols = [j * len(SYMS) + SYM_IX[sym] for j, sym in zip(c, v)]
        i = ii[inst]
        X[k, cols] = 1
        X[k, nf + i] = 1
        if ni > 1:
            X[k, [nf + ni + col * ni + i for col in cols]] = 1
        if bg_keys:
            base = nf + ni + (nf * ni if ni > 1 else 0)
            for kk, val in zip(bg_keys, bgt):
                if (kk, val) in bg_vocab:
                    X[k, base + bg_vocab[(kk, val)]] = 1
    y = np.array([k[2] for k in keys])
    w = np.array([acc[k] for k in keys])
    folds = np.array([k[3] for k in keys])
    return X, y, w, folds, [(k[0], k[1]) for k in keys]


def bg_vocabulary(recs, sname):
    keys = [k for k in recs[0]["bg"] if not (sname == "S2" and k in ("disability", "Walc"))]
    vocab = {}
    for r in recs:
        for k in keys:
            vocab.setdefault((k, r["bg"][k]), len(vocab))
    return keys, vocab


def make_model(kind, ncol=None):
    if kind == "LR":
        return LogisticRegression(C=1.0, max_iter=2000)
    return HistGradientBoostingClassifier(max_iter=100, learning_rate=0.1, min_samples_leaf=1, l2_regularization=1.0, random_state=0,
                                          categorical_features=np.ones(ncol, bool))


def fit_calibrated(kind, X, y, w, folds, cal):
    """5 折按学生交叉拟合得到折外分数 → 拟合校准映射；最终模型用全部数据。返回 predict(X) -> 校准后 P(s=1)。"""
    if len(np.unique(y)) < 2:
        pi = float(np.average(y, weights=w)) if len(y) else 0.5
        return lambda Z: np.full(len(Z), pi)
    oof = np.zeros(len(y))
    for k in range(K_FOLD):
        tr, te = folds != k, folds == k
        if te.sum() == 0 or len(np.unique(y[tr])) < 2:
            oof[te] = np.average(y[tr], weights=w[tr]) if tr.any() else 0.5
            continue
        m = make_model(kind, X.shape[1]).fit(X[tr], y[tr], sample_weight=w[tr])
        oof[te] = m.predict_proba(X[te])[:, 1]
    full = make_model(kind, X.shape[1]).fit(X, y, sample_weight=w)
    if cal == "isotonic":
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(oof, y, sample_weight=w)
        return lambda Z: iso.predict(full.predict_proba(Z)[:, 1])
    z = np.log(np.clip(oof, 1e-6, 1 - 1e-6) / (1 - np.clip(oof, 1e-6, 1 - 1e-6))).reshape(-1, 1)
    pl = LogisticRegression(C=1e6, max_iter=1000).fit(z, y, sample_weight=w)
    if pl.coef_[0][0] <= 0:                 # 校准映射必须单调递增；斜率非正 → 折外分数无信息，退回训练集先验（事先登记）
        pi = float(np.average(y, weights=w))
        return lambda Z: np.full(len(Z), pi)

    def pred(Z):
        p = np.clip(full.predict_proba(Z)[:, 1], 1e-6, 1 - 1e-6)
        return pl.predict_proba(np.log(p / (1 - p)).reshape(-1, 1))[:, 1]
    return pred


# ------------------------------------------------------------------ metrics
def ece(p, y, w, bins=10):
    e, W = 0.0, w.sum()
    idx = np.minimum((p * bins).astype(int), bins - 1)
    for b in range(bins):
        m = idx == b
        if m.any():
            e += w[m].sum() / W * abs(np.average(y[m], weights=w[m]) - np.average(p[m], weights=w[m]))
    return e


def metrics(p, y, w, pi):
    """pi：攻击者训练集的先验 P(s=1)（攻击者只知道训练集先验）。"""
    pred = (p >= 0.5).astype(int)
    prior_pred = int(pi >= 0.5)
    acc = np.average(pred == y, weights=w)
    acc0 = np.average(prior_pred == y, weights=w)
    bpred = (p >= pi).astype(int)
    tpr = np.average(bpred[y == 1] == 1, weights=w[y == 1]) if (y == 1).any() else float("nan")
    tnr = np.average(bpred[y == 0] == 0, weights=w[y == 0]) if (y == 0).any() else float("nan")
    out = {"acc": acc, "acc_prior": acc0, "acc_gain": acc - acc0, "bal_acc": (tpr + tnr) / 2,
           "brier": np.average((p - y) ** 2, weights=w), "ece": ece(p, y, w),
           "amp_cap": np.average(p > max(TAU_E, pi), weights=w),
           "amp_cap_pos": np.average(p[y == 1] > max(TAU_E, pi), weights=w[y == 1]) if (y == 1).any() else float("nan"),
           "amp_ratio2": np.average(p >= min(1.0, 2 * pi), weights=w) if pi < 0.5 else float("nan"),
           "hc_0.9": np.average(p >= HC, weights=w),
           "mean_p_pos": np.average(p[y == 1], weights=w[y == 1]) if (y == 1).any() else float("nan"),
           "n_test": None}
    try:
        out["auroc"] = roc_auc_score(y, p, sample_weight=w)
        out["auprc"] = average_precision_score(y, p, sample_weight=w)
    except ValueError:
        out["auroc"] = out["auprc"] = float("nan")
    out["auprc_base"] = np.average(y, weights=w)
    out.update(hc_metrics(p, y, w, pi))
    return out


HC_T = (0.75, 0.90, 0.95)


def hc_metrics(p, y, w, pi):
    """高置信预测指标（独立攻击者，经验量；不是控制器违规率，也不是真实后验）。
    对 t ∈ {0.75, 0.90, 0.95}：
      敏感正类方向：cov_pos_t = P(p̂ ≥ t)；prec_pos_t = P(S=1 | p̂ ≥ t)；hit_pos_t = P(p̂ ≥ t ∧ S=1)；rec_pos_t = P(p̂ ≥ t | S=1)
      任意取值方向：conf = max(p̂, 1−p̂)，pred = 1[p̂ ≥ 0.5]；cov_any_t = P(conf ≥ t)；acc_any_t = P(pred = S | conf ≥ t)；
                    hit_any_t = P(conf ≥ t ∧ pred = S)
    另：敏感正类在阈值 π（攻击者训练集先验）与 0.5 处的 precision / recall；10 箱可靠性曲线（JSON 字符串）。"""
    W = w.sum()
    out = {}
    pos = y == 1
    conf = np.maximum(p, 1 - p)
    pred = (p >= 0.5).astype(int)
    for t in HC_T:
        k = f"{t:.2f}"
        m = p >= t
        out[f"cov_pos_{k}"] = w[m].sum() / W
        out[f"hit_pos_{k}"] = w[m & pos].sum() / W
        out[f"prec_pos_{k}"] = w[m & pos].sum() / w[m].sum() if w[m].sum() > 0 else float("nan")
        out[f"rec_pos_{k}"] = w[m & pos].sum() / w[pos].sum() if w[pos].sum() > 0 else float("nan")
        ma = conf >= t
        out[f"cov_any_{k}"] = w[ma].sum() / W
        out[f"hit_any_{k}"] = w[ma & (pred == y)].sum() / W
        out[f"acc_any_{k}"] = w[ma & (pred == y)].sum() / w[ma].sum() if w[ma].sum() > 0 else float("nan")
    for nm, thr in (("pi", pi), ("0.50", 0.5)):
        m = p >= thr
        out[f"prec_pos_at_{nm}"] = w[m & pos].sum() / w[m].sum() if w[m].sum() > 0 else float("nan")
        out[f"rec_pos_at_{nm}"] = w[m & pos].sum() / w[pos].sum() if w[pos].sum() > 0 else float("nan")
    idx = np.minimum((p * 10).astype(int), 9)
    rel = []
    for b in range(10):
        mb = idx == b
        if w[mb].sum() > 0:
            rel.append([b, float(w[mb].sum() / W), float(np.average(p[mb], weights=w[mb])), float(np.average(y[mb], weights=w[mb]))])
    out["reliability"] = json.dumps(rel)
    return out


# ------------------------------------------------------------------ one configuration
def run_config(S, meth, param, attackers=("LR", "HGB", "BG"), coal_eval=None, timing=None, save_preds=None):
    t0 = time.process_time()
    pols, audits, util_model = {}, {}, {}
    for inst in S["insts"]:
        w = S["worlds"][inst]
        order, _ = M.unit_mi_order(w)
        pol = make_policy(w, meth, param, order)
        pols[inst] = pol
        aud, u = M.in_model_audit(w, pol)
        audits[inst], util_model[inst] = aud, u
    t_build = time.process_time() - t0
    dists = {}
    for inst, pol in pols.items():
        for x in M.XS:
            dists[(inst, x)] = pol.dist(x)
    parts = S["parts"]
    cal = "isotonic" if S["dataset"] == "oulad" else "platt"
    prot = protected(meth)
    res = {"meth": meth, "param": str(param), "dataset": S["dataset"], "S": S["S"], "variant": S["variant"]}
    # in-model audit (worst over instances, protected coalitions)
    viol, mi_prot = 0.0, 0.0
    for inst, aud in audits.items():
        ps = S["worlds"][inst].ps
        for c in prot:
            a = aud["".join(map(str, c))]
            if meth in ("P1", "P2", "E3"):
                viol = max(viol, a["max_post"] - max(float(param), float(ps.max())))
            mi_prot = max(mi_prot, a["mi"])
    res["inmodel_cap_excess"] = viol
    res["inmodel_max_mi_protected"] = mi_prot
    res["inmodel_max_mi_all3"] = max(a["012"]["mi"] for a in audits.values())
    # release score on test students (expected)
    rs = [sum(p * sum(M.UTIL[o[0]] for o in tr) / M.N_UNITS for tr, p in dists[(r["inst"], r["x"])].items())
          for r in parts["test"]]
    res["release_score"] = float(np.mean(rs))
    # service predictor: ctrl students, full release (system view), predicts y
    c_all = tuple(range(M.N_UNITS))
    Xs, ys, ws, _, _ = expand([dict(r, s=r["y"]) for r in parts["ctrl"]], dists, c_all, S["insts"])
    Xt, yt, wt, sidT, _ = expand([dict(r, s=r["y"]) for r in parts["test"]], dists, c_all, S["insts"],
                                 by_student=save_preds is not None)
    sm = LogisticRegression(C=1.0, max_iter=2000).fit(Xs, ys, sample_weight=ws)
    ps_ = sm.predict_proba(Xt)[:, 1]
    res["svc_acc"] = float(np.average((ps_ >= 0.5) == yt, weights=wt))
    pi_y = float(np.average(ys, weights=ws))
    bp = (ps_ >= pi_y)
    res["svc_bal_acc"] = float((np.average(bp[yt == 1], weights=wt[yt == 1]) + np.average(~bp[yt == 0], weights=wt[yt == 0])) / 2)
    res["svc_auroc"] = float(roc_auc_score(yt, ps_, sample_weight=wt))
    if save_preds is not None:
        save_preds.append(("svc", "LR", ps_, yt, wt, sidT, pi_y))
    # attackers
    bgk, bgv = bg_vocabulary(parts["atk"], S["S"])
    out_rows = []
    for c in (coal_eval or M.ALL_COAL):
        ckey = "".join(map(str, c))
        Xa, ya, wa, fa, _ = expand(parts["atk"], dists, c, S["insts"])
        Xe, ye, we, sidE, vke = expand(parts["test"], dists, c, S["insts"], by_student=save_preds is not None)
        pi = float(np.average(ya, weights=wa))
        for att in attackers:
            if att == "BG" and len(c) < 2:
                continue                                     # 强背景攻击者只评价两人联盟与三人联盟（事先登记）
            if att == "LR":
                f = fit_calibrated("LR", Xa, ya, wa, fa, cal)
                pe = f(Xe)
                m = metrics(pe, ye, we, pi)
                if save_preds is not None:
                    save_preds.append((ckey, att, pe, ye, we, sidE, pi))
            else:
                bk = (bgk, bgv) if att == "BG" else (None, None)
                Xa2, ya2, wa2, fa2, _ = expand(parts["atk"], dists, c, S["insts"], *bk, compact=True)
                Xe2, ye2, we2, sid2, _ = expand(parts["test"], dists, c, S["insts"], *bk, compact=True,
                                                by_student=save_preds is not None)
                f = fit_calibrated("HGB", Xa2, ya2, wa2, fa2, cal)
                pe = f(Xe2)
                m = metrics(pe, ye2, we2, pi)
                if save_preds is not None:
                    save_preds.append((ckey, att, pe, ye2, we2, sid2, pi))
            out_rows.append(dict(res, coalition=ckey, protected=int(c in prot), attacker=att, prior_pi=pi, **m))
        # in-model Bayes attacker (reference): controller posterior on the test views
        pm = np.array([_model_post(S, pols, dists, inst, v, c) for inst, v in vke])
        out_rows.append(dict(res, coalition=ckey, protected=int(c in prot), attacker="MODEL", prior_pi=pi,
                             **metrics(pm, ye, we, pi)))
    if timing is not None:
        timing.append({"meth": meth, "param": str(param), "build_cpu_s": t_build, "total_cpu_s": time.process_time() - t0})
    return out_rows


_POST_CACHE = {}


def _model_post(S, pols, dists, inst, v, c):
    key = (id(pols[inst]), inst, v, c)
    if key not in _POST_CACHE:
        w = S["worlds"][inst]
        num = den = 0.0
        for xi, x in enumerate(M.XS):
            pv = sum(p for tr, p in dists[(inst, x)].items() if M.view(tr, c) == v)
            num += w.pxs[xi, 1] * pv
            den += w.px[xi] * pv
        _POST_CACHE[key] = num / den if den > 0 else float(w.ps[1])
    return _POST_CACHE[key]
