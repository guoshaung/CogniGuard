"""EduJoint 第一阶段分析（PREREG_EDUJOINT_FINAL.md §7–§9 的判据，机械执行）。模拟分布层；不是真实数据实验。

只读 results/<tag>/units.jsonl（run_phase1.py 的汇总），不读仓库外原始轨迹，不重跑任何方法。
输出 results/<tag>/analysis/：
    classes.csv        结构类 S0–S3 × D3-S × 层的种子计数、排除计数、A-NF 重抽次数
    h0_pipe.csv        H0-pipe 各项（契约、不变式、SEQ≡M1、KM-v2 三元组 GPR = 1 / S5 = 0、阴性 / 阳性对照、回退计数）
    h2.csv             H2：无保护（NONE）推断越界率（S2∪S3，A 层），区间判定
    s4.csv             H3：S4 保持失败率（前提成立的 S3 种子；分方法、分层、分 D3-S），有效分母门槛、零事件上界
    s4_common_denominator.csv  补充：共同分母分解（全部 S3 种子上 J 的 KM-v2 事件在组件中的出现情况）
    s5.csv             H4(b)：融合新增率（同一控制器三元组；分母 = 无契约破损种子），区间判定，分结构类 / D3-S
    h5_confirm.csv     H5 确认族 F5（2 个非劣检验，Holm）
    paired_desc.csv    配对描述（OPD 增益、KM 版本代价、η > β、平局计数）——不检验
    assets_desc.csv    资产重构（KM-v2，资产等权）描述
    plot_metrics.csv   绘图用：层 × 结构类 × 方法 × 指标的种子均值与 bootstrap 区间
    summary.json / SUMMARY.md
运行：
    /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/prereg/analyze_phase1.py [--tag phase1]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

HERE = Path(__file__).resolve().parent
BOOT_B = 10_000
BOOT_SEED = 20261217
ALPHA = 0.05
THR = 0.01                      # §8.1 区间判据阈值
NI_MARGIN = -0.01               # H5 非劣界
NEFF_FULL, NEFF_EXIST = 60, 30  # §8.2 有效分母门槛
S4_METHODS = {"M1 KM-v1+IMMEDIATE": "KM1-IMM", "M2 KM-v1+OPD": "KM1-OPD", "MOD": "MOD"}
S4_PIPE = {"M3 KM-v2+IMMEDIATE": "KM2-IMM", "M4 KM-v2+OPD": "KM2-OPD"}
LABEL = "模拟分布层（simulated distribution layer）；非真实数据"


# ------------------------------------------------------------------------------------------------ stats helpers
def cp_two(k, n):
    if n == 0:
        return (math.nan, math.nan)
    lo = 0.0 if k == 0 else float(stats.beta.ppf(ALPHA / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(1 - ALPHA / 2, k + 1, n - k))
    return lo, hi


def cp_upper_one(k, n):
    if n == 0:
        return math.nan
    return 1.0 if k == n else float(stats.beta.ppf(1 - ALPHA, k + 1, n - k))


def verdict(k, n):
    """§8.1：实质 = 双侧 95% CP 下界 > 1%；可忽略 = 上界 < 1%；否则未定。n = 0 → 不可估计。"""
    if n == 0:
        return "不可估计"
    lo, hi = cp_two(k, n)
    return "实质" if lo > THR else ("可忽略" if hi < THR else "未定")


def boot_mean(x, rng):
    x = np.asarray(x, float)
    if len(x) == 0:
        return (math.nan, math.nan)
    idx = rng.integers(0, len(x), size=(BOOT_B, len(x)))
    m = x[idx].mean(axis=1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def ni_test(d, margin):
    """单侧配对 t 检验 H0: E[d] <= margin（d = 种子层面配对差）。"""
    d = np.asarray(d, float)
    n = len(d)
    if n < 2:
        return math.nan, math.nan
    m, sd = d.mean(), d.std(ddof=1)
    if sd == 0:
        return (math.inf if m > margin else -math.inf), (0.0 if m > margin else 1.0)
    t = (m - margin) / (sd / math.sqrt(n))
    return float(t), float(1 - stats.t.cdf(t, n - 1))


def holm(ps, alpha=ALPHA):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    rej = [False] * len(ps)
    for rank, i in enumerate(order):
        if ps[i] <= alpha / (len(ps) - rank):
            rej[i] = True
        else:
            break
    return rej


def fr(x):
    return float(F(x)) if isinstance(x, str) else float(x)


def write_csv(path, rows):
    if not rows:
        path.write_text("")
        return
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})


# ------------------------------------------------------------------------------------------------ load
def load(tag):
    p = HERE / "results" / tag / "units.jsonl"
    rec = {}
    for line in p.read_text().splitlines():
        r = json.loads(line)
        rec[(r["layer"], r["seed"], r["tau"], r["method"])] = r
    seeds = defaultdict(lambda: defaultdict(dict))     # layer -> seed -> tau -> {method: rec}
    for (lay, sd, tau, m), r in rec.items():
        seeds[lay][sd].setdefault(tau, {})[m] = r
    return rec, seeds


def seed_meta(units):
    """units: {tau: {method: rec}} → seed-level structure (class is tau-independent; D3-S = any tau)."""
    us = [u["_unit"] for u in units.values() if "_unit" in u]
    if not us:
        return None
    cls = {u["class"] for u in us}
    assert len(cls) == 1, "class must not depend on tau"
    return {"class": us[0]["class"], "D3S": any(u["D3S"] for u in us), "excluded": any(u["excluded"] for u in us),
            "has_full_result": us[0]["has_full_result"], "redraws": us[0].get("redraws"), "asset": us[0]["asset"],
            "complete": all("_pair" in u for u in units.values())}


# ------------------------------------------------------------------------------------------------ analyses
def classes_table(seeds):
    rows = []
    for lay, ss in sorted(seeds.items()):
        cnt = defaultdict(int)
        red = []
        for sd, units in ss.items():
            m = seed_meta(units)
            if m is None:
                continue
            cnt[(m["class"], m["D3S"], m["excluded"])] += 1
            if m["redraws"] is not None:
                red.append(m["redraws"])
        for (c, d, e), n in sorted(cnt.items()):
            rows.append({"layer": lay, "class": c, "D3S": int(d), "excluded": int(e), "n_seeds": n})
        if red:
            rows.append({"layer": lay, "class": "ALL", "D3S": "", "excluded": "", "n_seeds": len(red),
                         "anf_redraws_median": float(np.median(red)), "anf_redraws_max": int(max(red))})
    return rows


def h0_pipe(rec, seeds):
    rows = []
    by_m = defaultdict(lambda: {"n": 0, "contract_fail": 0, "invariant": 0, "L3": 0, "L2": 0, "recheck_fail": 0,
                                "numeric": 0, "cert_fail": 0})
    for (lay, sd, tau, m), r in rec.items():
        if m.startswith("_"):
            continue
        b = by_m[(lay, m)]
        b["n"] += 1
        b["contract_fail"] += r.get("contract_ok") is False
        b["invariant"] += bool(r.get("invariant_breaks"))
        st = r.get("stats") or {}
        lv = st.get("levels") or {}
        b["L3"] += lv.get("L3", 0)
        b["L2"] += lv.get("L2", 0)
        b["recheck_fail"] += sum((st.get("recheck_fail") or {}).values())
        b["numeric"] += sum((st.get("numeric") or {}).values())
        b["cert_fail"] += sum((st.get("cert_fail") or {}).values())
    for (lay, m), b in sorted(by_m.items()):
        rows.append({"check": "contract/invariant/fallback", "layer": lay, "method": m, **b,
                     "pass": b["contract_fail"] == 0 and b["invariant"] == 0})
    for lay, ss in sorted(seeds.items()):
        seq_ne = km2_s4 = km2_s5 = s0_s4 = npair = pos_ctrl = 0
        for sd, units in ss.items():
            for tau, u in units.items():
                p = u.get("_pair")
                if not p:
                    continue
                npair += 1
                seq_ne += p.get("seq_eq_J1IMM") is False
                for t in ("KM2-IMM", "KM2-OPD"):
                    tr = p["triads"].get(t)
                    if tr:
                        km2_s4 += tr["v2"]["S4"] or not tr["v2"]["premise"]
                        km2_s5 += tr["v2"]["S5"]
                if u["_unit"]["class"] == "S0":
                    s0_s4 += any(tr["v2"]["S4"] for tr in p["triads"].values())
                n = u.get("NONE")
                if n and (fr(n["km2_mass"]) > 0 or n["p_viol"] > 0):
                    pos_ctrl += 1
        rows += [
            {"check": "(i) SEQ final tree == M1 (J1|IMM) final tree", "layer": lay, "n": npair, "failures": seq_ne,
             "pass": seq_ne == 0},
            {"check": "(ii) KM-v2 triads: premise holds and S4 = 0 (sigma = v2)", "layer": lay, "n": npair,
             "failures": km2_s4, "pass": km2_s4 == 0},
            {"check": "(ii) KM-v2 triads: S5 = 0 (sigma = v2)", "layer": lay, "n": npair, "failures": km2_s5,
             "pass": km2_s5 == 0},
            {"check": "(vi) negative control: S0 units with any S4 failure", "layer": lay, "n": npair,
             "failures": s0_s4, "pass": s0_s4 == 0},
            {"check": "(vi) positive control: NONE units with KM-v2 or posterior violation (must be > 0 on A)",
             "layer": lay, "n": npair, "count": pos_ctrl, "pass": (pos_ctrl > 0) if lay == "A" else ""}]
    return rows


def any_tau(units, f):
    vals = [f(u) for u in units.values()]
    vals = [v for v in vals if v is not None]
    return (any(vals) if vals else None), len(vals)


def h2_table(seeds):
    rows = []
    ss = seeds.get("A", {})
    for scope, classes in (("S2∪S3", {"S2", "S3"}), ("S2", {"S2"}), ("S3", {"S3"})):
        k = n = 0
        for sd, units in ss.items():
            m = seed_meta(units)
            if not m or m["excluded"] or m["class"] not in classes:
                continue
            ev, nu = any_tau(units, lambda u: (u["NONE"]["p_viol"] > 0) if "NONE" in u else None)
            if nu == 0:
                continue
            n += 1
            k += bool(ev)
        lo, hi = cp_two(k, n)
        rows.append({"hypothesis": "H2" if scope == "S2∪S3" else "H2 (分列)", "layer": "A", "scope": scope,
                     "method": "NONE", "metric": "推断越界率（相对阈值 max(τ, V1 前)，种子层面任一 τ）",
                     "k": k, "n": n, "rate": k / n if n else math.nan, "cp_lo": lo, "cp_hi": hi,
                     "verdict": verdict(k, n) if scope == "S2∪S3" else "（描述）"})
    return rows


def s4_rows(seeds, layer, triad, cls_filter, d3=None, side=True):
    n = k = kK = kP = 0
    for sd, units in seeds.get(layer, {}).items():
        m = seed_meta(units)
        if not m or m["excluded"] or m["class"] not in cls_filter:
            continue
        if d3 is not None and m["D3S"] != d3:
            continue
        prem_units = [u["_pair"]["triads"][triad]["v2"] for u in units.values()
                      if "_pair" in u and triad in u["_pair"]["triads"]
                      and u["_pair"]["triads"][triad]["v2"]["premise"]]
        if not prem_units:
            continue
        n += 1
        fail = [x for x in prem_units if x["S4"]]
        k += bool(fail)
        kK += any("K" in x["S4_side"] for x in fail)
        kP += any("P" in x["S4_side"] for x in fail)
    return n, k, kK, kP


def s4_table(seeds):
    rows = []
    for layer in ("A", "ANF"):
        if layer not in seeds:
            continue
        for label, triad in list(S4_METHODS.items()) + [("M2 KM-v1+OPD（补充：IMMEDIATE 组件共同前提）",
                                                         "KM1-OPD@IMMcomp")] + list(S4_PIPE.items()):
            for scope, cf in (("S3（主）", {"S3"}), ("S1", {"S1"}), ("S2", {"S2"}), ("S0（阴性对照）", {"S0"})):
                for d3 in (None, True, False):
                    n, k, kK, kP = s4_rows(seeds, layer, triad, cf, d3)
                    lo, hi = cp_two(k, n)
                    primary = scope.startswith("S3") and d3 is None and triad in S4_METHODS.values()
                    if primary:
                        gate = ("区间判定" if n >= NEFF_FULL else "只判存在" if n >= NEFF_EXIST else "描述（分母不足）")
                        if n >= NEFF_FULL:
                            v = verdict(k, n)
                        elif n >= NEFF_EXIST:
                            v = "存在保持失败" if k > 0 else "未定（分母不足）"
                        else:
                            v = "描述"
                    else:
                        gate, v = "", ("管线：须 k = 0" if triad in S4_PIPE.values() else "（描述）")
                    rows.append({"layer": layer, "method": label, "triad": triad, "scope": scope,
                                 "D3S": "全部" if d3 is None else int(d3), "n_eff": n, "k_fail": k,
                                 "k_fail_K": kK, "k_fail_P": kP, "fail_rate": k / n if n else math.nan,
                                 "GPR": 1 - k / n if n else math.nan, "cp_lo": lo, "cp_hi": hi,
                                 "upper_one_sided_95": cp_upper_one(k, n) if n else math.nan,
                                 "rule_of_three": (3 / n) if (n and k == 0) else "",
                                 "gate": gate, "verdict": v, "primary": primary,
                                 "layer_note": "A-NF 结论只适用于 NF 子总体" if layer == "ANF" else ""})
    return rows


def s4_common(seeds):
    rows = []
    for layer in ("A", "ANF"):
        for label, triad in S4_METHODS.items():
            agg = defaultdict(int)
            for sd, units in seeds.get(layer, {}).items():
                m = seed_meta(units)
                if not m or m["excluded"] or m["class"] != "S3":
                    continue
                trs = [u["_pair"]["triads"][triad]["v2"] for u in units.values()
                       if "_pair" in u and triad in u["_pair"]["triads"]]
                if not trs:
                    continue
                agg["n_S3_seeds"] += 1
                agg["J_viol"] += any(t["J_mass"] != "0" for t in trs)
                agg["J_viol_all_in_P"] += any(t["J_events"] and t["J_events_in_P"] == t["J_events"] for t in trs)
                agg["J_viol_some_in_K"] += any(t["J_events_in_K"] > 0 for t in trs)
                agg["J_new_events"] += any(t["J_events_new"] > 0 for t in trs)
                agg["premise"] += any(t["premise"] for t in trs)
                agg["S4"] += any(t["S4"] for t in trs)
            if agg:
                rows.append({"layer": layer, "method": label, "triad": triad, **agg,
                             "S4_over_all_S3": agg["S4"] / agg["n_S3_seeds"] if agg["n_S3_seeds"] else math.nan})
    return rows


def s5_table(seeds):
    rows = []
    for layer in ("A", "ANF"):
        if layer not in seeds:
            continue
        for label, triad in list(S4_METHODS.items()) + list(S4_PIPE.items()):
            for scope, cf in (("全部结构类（主）", {"S0", "S1", "S2", "S3"}), ("S0", {"S0"}), ("S1", {"S1"}),
                              ("S2", {"S2"}), ("S3", {"S3"})):
                for d3 in (None, True, False):
                    n = k = 0
                    mK = mP = 0.0
                    for sd, units in seeds[layer].items():
                        m = seed_meta(units)
                        if not m or m["excluded"] or m["class"] not in cf or (d3 is not None and m["D3S"] != d3):
                            continue
                        ok = [u["_pair"]["triads"][triad] for u in units.values()
                              if "_pair" in u and triad in u["_pair"]["triads"]
                              and u["_pair"]["triads"][triad]["comp_contract_ok"]]
                        if not ok:
                            continue
                        n += 1
                        hit = [t["v2"] for t in ok if t["v2"]["S5"]]
                        k += bool(hit)
                        mK += sum(fr(t["v2"]["S5_K_mass"]) for t in ok) / len(ok)
                        mP += sum(fr(t["v2"]["S5_P_mass"]) for t in ok) / len(ok)
                    primary = layer == "A" and scope.endswith("（主）") and d3 is None and triad in S4_METHODS.values()
                    lo, hi = cp_two(k, n)
                    rows.append({"layer": layer, "method": label, "triad": triad, "scope": scope,
                                 "D3S": "全部" if d3 is None else int(d3), "n": n, "k_S5": k,
                                 "rate": k / n if n else math.nan, "cp_lo": lo, "cp_hi": hi,
                                 "upper_one_sided_95": cp_upper_one(k, n) if n else math.nan,
                                 "rule_of_three": (3 / n) if (n and k == 0) else "",
                                 "mean_S5_K_mass": mK / n if n else math.nan,
                                 "mean_S5_P_mass": mP / n if n else math.nan,
                                 "verdict": verdict(k, n) if primary else
                                 ("管线：须 k = 0" if triad in S4_PIPE.values() else "（描述）"),
                                 "primary": primary})
        # M2 vs M1: seeds with an S5 event under OPD but not under IMMEDIATE (same controller each)
        k = n = 0
        for sd, units in seeds[layer].items():
            m = seed_meta(units)
            if not m or m["excluded"]:
                continue
            a = [u["_pair"]["triads"] for u in units.values() if "_pair" in u]
            if not a or not all("KM1-OPD" in t and "KM1-IMM" in t for t in a):
                continue
            n += 1
            k += any(t["KM1-OPD"]["v2"]["S5"] for t in a) and not any(t["KM1-IMM"]["v2"]["S5"] for t in a)
        rows.append({"layer": layer, "method": "M2 有 S5 而 M1 无（前瞻引入，描述）", "triad": "KM1-OPD vs KM1-IMM",
                     "scope": "全部", "D3S": "全部", "n": n, "k_S5": k, "rate": k / n if n else math.nan,
                     "verdict": "（描述）", "primary": False})
    return rows


def seed_values(seeds, layer, method, key, classes=("S3",)):
    out = {}
    for sd, units in seeds.get(layer, {}).items():
        m = seed_meta(units)
        if not m or m["excluded"] or m["class"] not in classes:
            continue
        v = [fr(u[method][key]) for u in units.values() if method in u]
        if len(v) == len(units):
            out[sd] = sum(v) / len(v)
    return out


def paired(seeds, layer, ma, mb, key, classes=("S3",), key_b=None):
    a = seed_values(seeds, layer, ma, key, classes)
    b = seed_values(seeds, layer, mb, key_b or key, classes)
    common = sorted(set(a) & set(b))
    return np.array([a[s] - b[s] for s in common]), len(common)


def h5_confirm(seeds, rng):
    tests = [("F5-1", "M3 − MOD 合规效用（每步归一化，η = β）", "J2|IMM", "MOD", "CU_b"),
             ("F5-2", "M3 − MOD 联合安全任务成功率（η = β）", "J2|IMM", "MOD", "JTS_b")]
    rows, ps = [], []
    for code, desc, ma, mb, key in tests:
        d, n = paired(seeds, "A", ma, mb, key)
        t, p = ni_test(d, NI_MARGIN)
        lo, hi = boot_mean(d, rng)
        ps.append(p if not math.isnan(p) else 1.0)
        rows.append({"test": code, "comparison": desc, "layer": "A", "scope": "S3", "n_seeds": n,
                     "mean_diff": float(d.mean()) if n else math.nan, "boot_lo": lo, "boot_hi": hi,
                     "margin": NI_MARGIN, "t": t, "p_one_sided": p,
                     "n_pos": int((d > 0).sum()), "n_neg": int((d < 0).sum()), "n_zero": int((d == 0).sum())})
    rej = holm(ps)
    for r, rj in zip(rows, rej):
        r["holm_reject"] = rj
        r["conclusion"] = "非劣成立" if rj else "非劣未确立"
    return rows


def paired_desc(seeds, rng):
    spec = [
        ("OPD 增益（附加 / 消融，不检验）", "A", "J2|OPD", "J2|IMM", "U_b", ("S3",)),
        ("OPD 增益（附加 / 消融，不检验）", "A", "J2|OPD", "J2|IMM", "JTS_b", ("S3",)),
        ("OPD 增益（KM-v1 语义内，名义效用）", "A", "J1|OPD", "J1|IMM", "U_b", ("S3",)),
        ("OPD 增益（KM-v1，合规效用）", "A", "J1|OPD", "J1|IMM", "CU_b", ("S3",)),
        ("安全修正代价 M3 − M1（名义效用）", "A", "J2|IMM", "J1|IMM", "U_b", ("S3",)),
        ("安全修正代价 M3 − M1（合规效用）", "A", "J2|IMM", "J1|IMM", "CU_b", ("S3",)),
        ("安全修正代价 M4 − M2（合规效用）", "A", "J2|OPD", "J1|OPD", "CU_b", ("S3",)),
        ("η > β 敏感性：M3(η>β 策略) − MOD，合规效用", "A", "J2|IMM|eta1", "MOD", "CU_e1", ("S3",)),
        ("η > β 敏感性：M3(η>β 策略) − MOD，任务成功", "A", "J2|IMM|eta1", "MOD", "JTS_e1", ("S3",)),
        ("F5-1 分列：全部结构类", "A", "J2|IMM", "MOD", "CU_b", ("S0", "S1", "S2", "S3")),
        ("F5-1（A-NF，描述）", "ANF", "J2|IMM", "MOD", "CU_b", ("S0", "S1", "S2", "S3")),
    ]
    rows = []
    for desc, lay, ma, mb, key, cl in spec:
        d, n = paired(seeds, lay, ma, mb, key, cl)
        lo, hi = boot_mean(d, rng)
        rows.append({"comparison": desc, "layer": lay, "a": ma, "b": mb, "metric": key, "classes": "+".join(cl),
                     "n_seeds": n, "mean_diff": float(d.mean()) if n else math.nan, "boot_lo": lo, "boot_hi": hi,
                     "n_pos": int((d > 0).sum()), "n_neg": int((d < 0).sum()), "n_zero": int((d == 0).sum()),
                     "test": "无（描述）"})
    for lay in seeds:
        for m in ("J2|OPD", "J1|OPD", "K2|OPD", "K1|OPD", "P|OPD"):
            tie = alt = n = 0
            for sd, units in seeds[lay].items():
                for u in units.values():
                    if m in u:
                        n += 1
                        tie += (u[m].get("ties") or {}).get("opd_top_ties", 0) > 0
                        alt += (u[m].get("ties") or {}).get("opd_tie_alt_differs", 0) > 0
            if n:
                rows.append({"comparison": "OPD 值并列（平局规则敏感性诊断）", "layer": lay, "a": m, "metric":
                             "单位中存在 OPD 顶值并列 / 替代平局规则会改变选择", "n_units": n, "units_with_tie": tie,
                             "units_alt_rule_differs": alt, "test": "无（描述）"})
    return rows


def assets_desc(seeds, rng):
    rows = []
    for lay in seeds:
        for m in ("NONE", "K1|IMM", "P|IMM", "MOD", "J1|IMM", "J1|OPD", "J2|IMM", "J2|OPD"):
            for cl in (("S1", "S3"), ("S3",)):
                anyv, frac, cross = [], [], []
                for sd, units in seeds[lay].items():
                    mt = seed_meta(units)
                    if not mt or mt["excluded"] or mt["class"] not in cl:
                        continue
                    us = [u[m]["asset"] for u in units.values() if m in u]
                    if not us or not us[0]["n_targets"]:
                        continue
                    anyv.append(any(any(a["rec"].values()) for a in us))
                    frac.append(np.mean([a["rec_frac"] for a in us]))
                    cross.append(any(any(a["crossrecip_only"].values()) for a in us))
                if not anyv:
                    continue
                k, n = int(sum(anyv)), len(anyv)
                lo, hi = cp_two(k, n)
                blo, bhi = boot_mean(frac, rng)
                rows.append({"layer": lay, "method": m, "scope": "∪".join(cl), "n_seeds": n,
                             "seed_any_asset_rec": k / n, "cp_lo": lo, "cp_hi": hi,
                             "mean_asset_rec_frac_equal_weight": float(np.mean(frac)), "boot_lo": blo,
                             "boot_hi": bhi, "seed_crossrecip_only_rate": float(np.mean(cross)),
                             "status": "描述（H1 不在第一阶段判定）"})
    return rows


def plot_metrics(seeds, rng):
    rows = []
    for lay in seeds:
        methods = sorted({m for units in seeds[lay].values() for u in units.values() for m in u
                          if not m.startswith("_")})
        for cl in (("S0",), ("S1",), ("S2",), ("S3",), ("S0", "S1", "S2", "S3")):
            for m in methods:
                for key in ("U_b", "CU_b", "JTS_b", "U_e1", "CU_e1", "JTS_e1", "km2_mass", "p_mass"):
                    v = seed_values(seeds, lay, m, key, cl)
                    if not v:
                        continue
                    x = np.array(list(v.values()))
                    lo, hi = boot_mean(x, rng)
                    rows.append({"layer": lay, "classes": "+".join(cl), "method": m, "metric": key,
                                 "n_seeds": len(x), "mean": float(x.mean()), "boot_lo": lo, "boot_hi": hi})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="phase1")
    args = ap.parse_args()
    rec, seeds = load(args.tag)
    dry = any(r.get("dry") for r in rec.values())
    out = HERE / "results" / args.tag / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(BOOT_SEED)
    tables = {"classes": classes_table(seeds), "h0_pipe": h0_pipe(rec, seeds), "h2": h2_table(seeds),
              "s4": s4_table(seeds), "s4_common_denominator": s4_common(seeds), "s5": s5_table(seeds),
              "h5_confirm": h5_confirm(seeds, rng), "paired_desc": paired_desc(seeds, rng),
              "assets_desc": assets_desc(seeds, rng), "plot_metrics": plot_metrics(seeds, rng)}
    for name, rows in tables.items():
        write_csv(out / f"{name}.csv", rows)
    incomplete = {lay: sum(1 for units in ss.values() if not (seed_meta(units) or {}).get("complete"))
                  for lay, ss in seeds.items()}
    summ = {"label": LABEL, "dry_run": dry, "tag": args.tag, "n_records": len(rec),
            "n_seeds": {lay: len(ss) for lay, ss in seeds.items()}, "incomplete_seeds": incomplete,
            "h0_pipe_all_pass": all(r.get("pass") in (True, "") for r in tables["h0_pipe"]),
            "primary": {"H2": [r for r in tables["h2"] if r["hypothesis"] == "H2"],
                        "H3_S4": [r for r in tables["s4"] if r["primary"]],
                        "H4b_S5": [r for r in tables["s5"] if r["primary"]],
                        "H5_F5": tables["h5_confirm"]},
            "not_in_phase1": ["H1（理想化重实现，描述性，完整包）", "H4(a)（C 层）", "H6（需 ORACLE）",
                              "κ 敏感性与精确上确界参照", "平局规则重跑敏感性", "B 层"]}
    (out / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, default=str))
    lines = [f"# 第一阶段分析摘要（{LABEL}）", ""]
    if dry:
        lines += ["**空跑（DRY RUN，种子 699990–699992）：只用于管线检查，数值不报告、不解释。**", ""]
    lines += [f"- 记录数 {len(rec)}；种子数 {summ['n_seeds']}；未完成种子 {incomplete}",
              f"- H0-pipe 全部通过：{summ['h0_pipe_all_pass']}", ""]
    for key, rows in summ["primary"].items():
        lines.append(f"## {key}")
        for r in rows:
            lines.append("- " + "；".join(f"{k}={(round(v, 4) if isinstance(v, float) else v)}" for k, v in r.items()))
        lines.append("")
    (out / "SUMMARY.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
