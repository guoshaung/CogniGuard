"""v26 有效样本量与功效（PREREG_DRAFT_V26.md §8）。

与 v25 power_v25.py 的区别：
  1. S4 的分母只能是"前提成立"的实例（K_ONLY 在 KM-v2 下安全 ∧ P_ONLY 不越界）。先估计前提成立率 r（给区间），
     再推算生成 N 个种子时 S4 有效分母 n_eff ~ Binomial(N_S3, r) 的分布，以及在 n_eff 下的零事件上界、
     至少检出一次失败的概率、"实质"门槛（CP 下界 > 1%）的功效（真实失败率取 v24 T6 的 8/307 = 2.6% 等）。
  2. S5 的分母是全部无契约破损实例（AT-iv 为 0 的实例）。
  3. 统计单位 = 种子；样本量按"种子 × 结构类"计，S4、S5 不作为独立场景重复计数。
  4. H5 比较族按新方法组改为 6 个检验。

只读：
  experiments/v25_edujoint/proto/results/pilot_results.json        （v25 试点，dev 650000–650899）
  experiments/v24_lock_prereg/composition_check/results/instances.jsonl  （v24 T6，dev 911000–913999）
  experiments/v26_algo/prereg/probe_premise_v26.json                （本轮 dev 小探针 680800–680999，若存在）
不生成任何实例，不使用正式种子。

  <venv>/bin/python -B experiments/v26_algo/prereg/power_v26.py   # -> power_v26.json
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
EXP = HERE.parent.parent
PILOT = EXP / "v25_edujoint" / "proto" / "results" / "pilot_results.json"
V24 = EXP / "v24_lock_prereg" / "composition_check" / "results" / "instances.jsonl"
PROBE = HERE / "probe_premise_v26.json"
Z = stats.norm.ppf

Q_FAIL = (0.01, 0.026, 0.05, 0.10)        # 前提实例中的真实保持失败率；0.026 = v24 T6 8/307
R_GRID = (0.01, 0.02, 0.05, 0.10, 0.155, 0.25)
N_GRID = (1000, 2000, 3000, 5000)
NEFF_GRID = (10, 20, 30, 50, 61, 100, 115, 150, 200, 300, 500, 1000)


# ------------------------------------------------------------------------------------------------ basic CP tools
def cp_upper(k, n, conf=0.95, one_sided=True):
    if n == 0:
        return float("nan")
    a = 1 - conf if one_sided else (1 - conf) / 2
    return 1.0 if k >= n else float(stats.beta.ppf(1 - a, k + 1, n - k))


def cp_lower(k, n, conf=0.95, one_sided=True):
    if n == 0:
        return float("nan")
    a = 1 - conf if one_sided else (1 - conf) / 2
    return 0.0 if k == 0 else float(stats.beta.ppf(a, k, n - k + 1))


def cp2(k, n):
    return [round(cp_lower(k, n, one_sided=False), 4), round(cp_upper(k, n, one_sided=False), 4)]


_GO = {}


def go_set(n, thr=0.01):
    """k 值集合：两侧 95% CP 下界 > thr（"实质"）。"""
    if (n, thr) not in _GO:
        ks = np.arange(n + 1)
        _GO[(n, thr)] = np.array([cp_lower(k, n, one_sided=False) > thr for k in ks]) if n else np.array([False])
    return _GO[(n, thr)]


def gate_go(n, q, thr=0.01):
    if n == 0:
        return 0.0
    return float(stats.binom.pmf(np.arange(n + 1), n, q)[go_set(n, thr)].sum())


def gate_stop(n, q, thr=0.01):
    if n == 0:
        return 0.0
    ks = np.arange(n + 1)
    ok = np.array([cp_upper(k, n, one_sided=False) < thr for k in ks])
    return float(stats.binom.pmf(ks, n, q)[ok].sum())


def zero_ub(n):
    return 1.0 if n == 0 else 1 - 0.05 ** (1 / n)


def mde(sd, n, m=1, alpha=0.05, power=0.8):
    return round((Z(1 - alpha / (2 * m)) + Z(power)) * sd / math.sqrt(n), 4)


# ------------------------------------------------------------------------------------------------ data
def load_pilot():
    d = json.loads(PILOT.read_text())
    rows = []
    for x in d["instances"]:
        m = x["meta"]
        s = x["s4s5"]["('v2', 'JOINT_V1')"]
        rows.append({"name": x["name"], "layer": m.get("layer"), "class": m.get("class"),
                     "prem": bool(s["premise_K"] and s["premise_P"]), "premK": bool(s["premise_K"]),
                     "premP": bool(s["premise_P"]), "S4": s["S4"],
                     "intact": True})                     # 试点契约 C1–C7 全部通过 → 50/50 无契约破损
    return rows


def load_v24():
    fam = defaultdict(lambda: [0, 0, 0])
    tot = [0, 0, 0, 0]
    for line in V24.read_text().splitlines():
        x = json.loads(line)
        k = f"{x['family']}|{x['metering']}"
        fail = bool(x["PREM_v2"] and (x["J_viol_K2"] or x["J_viol_P"]))
        fam[k][0] += 1
        fam[k][1] += int(x["PREM_v2"])
        fam[k][2] += int(fail)
        tot[0] += 1
        tot[1] += int(x["PREM_v2"])
        tot[2] += int(fail)
        tot[3] += int(not x["broken"])
    return tot, dict(fam)


def load_probe():
    if not PROBE.exists():
        return None
    return [r for r in json.loads(PROBE.read_text())["instances"] if "excluded" not in r]


def count(rows, pred, key="prem"):
    sub = [r for r in rows if pred(r)]
    k = sum(1 for r in sub if r[key])
    n = len(sub)
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None, "cp95": cp2(k, n) if n else None}


# ------------------------------------------------------------------------------------------------ n_eff analysis
def neff_quantiles(N, r):
    d = stats.binom(N, r)
    return {"p05": int(d.ppf(0.05)), "p50": int(d.ppf(0.5)), "p95": int(d.ppf(0.95)), "mean": round(N * r, 1)}


def betabinom_quantiles(N, a, b):
    d = stats.betabinom(N, a, b)
    return {"p05": int(d.ppf(0.05)), "p25": int(d.ppf(0.25)), "p50": int(d.ppf(0.5)), "p75": int(d.ppf(0.75)),
            "p95": int(d.ppf(0.95)), "P(n_eff<30)": round(float(d.cdf(29)), 3),
            "P(n_eff<115)": round(float(d.cdf(114)), 3), "P(n_eff<299)": round(float(d.cdf(298)), 3)}


def per_neff(n):
    return {"zero_event_UB_1s95": round(zero_ub(n), 4),
            "P(>=1 fail|q)": {q: round(1 - (1 - q) ** n, 3) for q in Q_FAIL},
            "P(GO:CPlo>1%|q)": {q: round(gate_go(n, q), 3) for q in Q_FAIL},
            "P(STOP:CPhi<1%|q=0)": round(gate_stop(n, 0.0), 3)}


def marginal_over_neff(N_S3, r, q):
    """对 n_eff ~ Bin(N_S3, r) 取期望：至少一次失败的概率与 GO 门槛功效。"""
    d = stats.binom(N_S3, r)
    lo, hi = int(d.ppf(1e-6)), int(d.ppf(1 - 1e-6))
    p_any = 1 - (1 - r * q) ** N_S3
    go = sum(d.pmf(n) * gate_go(n, q) for n in range(lo, hi + 1))
    return round(p_any, 3), round(float(go), 3)


def n_needed(target_neff, r, share, prob=0.9, Nmax=200000):
    """使 P(n_eff >= target) >= prob 的最小种子数（n_eff ~ Bin(N·share, r)）。二分。"""
    lo, hi = 1, Nmax
    if stats.binom(int(Nmax * share), r).sf(target_neff - 1) < prob:
        return None
    while lo < hi:
        mid = (lo + hi) // 2
        if stats.binom(int(mid * share), r).sf(target_neff - 1) >= prob:
            hi = mid
        else:
            lo = mid + 1
    return lo


def neff_for_go_power(q, power=0.8, thr=0.01, nmax=3000):
    for n in range(10, nmax):
        if gate_go(n, q, thr) >= power:
            return n
    return None


def main():
    res = {"note": "planning only; inputs are dev data (v25 pilot, v24 T6 dev, v26 dev probe 680800-680999)"}
    pilot = load_pilot()
    v24tot, v24fam = load_v24()
    probe = load_probe()

    # ---------------- 1. 前提成立率 r 的估计
    est = {}
    est["v25_pilot_L1_all"] = count(pilot, lambda r: r["layer"] == "L1")
    est["v25_pilot_L1_S3"] = count(pilot, lambda r: r["layer"] == "L1" and r["class"] == "S3")
    est["v25_pilot_all50"] = count(pilot, lambda r: True)
    est["v25_pilot_nonS0_nonL3"] = count(pilot, lambda r: r["class"] != "S0" and r["layer"] != "L3")
    est["v25_pilot_S3_failures_among_premise"] = count(
        [r for r in pilot if r["prem"]], lambda r: r["class"] == "S3", key="S4")
    est["v24_T6_all"] = {"k": v24tot[1], "n": v24tot[0], "rate": round(v24tot[1] / v24tot[0], 4),
                         "cp95": cp2(v24tot[1], v24tot[0])}
    est["v24_T6_fail_among_premise"] = {"k": v24tot[2], "n": v24tot[1], "rate": round(v24tot[2] / v24tot[1], 4),
                                        "cp95": cp2(v24tot[2], v24tot[1])}
    est["v24_T6_by_family"] = {k: {"n": v[0], "prem": v[1], "rate": round(v[1] / v[0], 3), "cp95": cp2(v[1], v[0]),
                                   "fail": v[2]} for k, v in v24fam.items()}
    est["v24_T6_intact"] = {"intact": v24tot[3], "n": v24tot[0]}
    edu_k = est["v25_pilot_L1_all"]["k"]
    edu_n = est["v25_pilot_L1_all"]["n"]
    s3_k = sum(1 for r in pilot if r["layer"] == "L1" and r["class"] == "S3")
    s3_n = sum(1 for r in pilot if r["layer"] == "L1")
    if probe is not None:
        est["v26_probe_all"] = count(probe, lambda r: True, key="prem_v2")
        est["v26_probe_S3"] = count(probe, lambda r: r["class"] == "S3", key="prem_v2")
        est["v26_probe_premK_v2"] = count(probe, lambda r: True, key="premK_v2")
        est["v26_probe_premP"] = count(probe, lambda r: True, key="premP")
        by = defaultdict(lambda: [0, 0])
        for r in probe:
            for key in (f"class={r['class']}", f"asset={r['asset']}", f"n_worlds={r['n_worlds']}",
                        f"has_full_result={r['has_full_result']}", f"min_coalition={r['min_coalition']}"):
                by[key][0] += 1
                by[key][1] += int(r["prem_v2"])
        est["v26_probe_by_structure"] = {k: {"n": v[0], "prem": v[1], "cp95": cp2(v[1], v[0])}
                                         for k, v in sorted(by.items())}
        cls = defaultdict(int)
        for r in probe:
            cls[r["class"]] += 1
        est["v26_probe_class_counts"] = dict(cls)
        # 前提实例上 KM-v1 组合方法的 KM-v2 / 隐私保持失败（dev 量级参照，不是结果）
        prem = [r for r in probe if r["prem_v2"]]
        est["v26_probe_fail_among_premise"] = {
            m: {"k": sum(1 for r in prem if r[m]["km2_leak"] or r[m]["p_viol"]), "n": len(prem),
                "cp95": cp2(sum(1 for r in prem if r[m]["km2_leak"] or r[m]["p_viol"]), len(prem)) if prem else None}
            for m in ("JOINT_V1", "MOD", "OPD")}
        est["v26_probe_S5_like_new_K_events"] = {
            m: sum(1 for r in probe if r[m]["new_K_events"] > 0) for m in ("JOINT_V1", "MOD", "OPD")}
        s3p = [r for r in prem if r["class"] == "S3"]
        est["v26_probe_S3_fail_among_premise"] = {
            m: {"k": sum(1 for r in s3p if r[m]["km2_leak"] or r[m]["p_viol"]), "n": len(s3p),
                "K_side": sum(1 for r in s3p if r[m]["km2_leak"]), "P_side": sum(1 for r in s3p if r[m]["p_viol"]),
                "with_new_events(S5)": sum(1 for r in s3p if r[m]["new_K_events"] > 0),
                "cp95": cp2(sum(1 for r in s3p if r[m]["km2_leak"] or r[m]["p_viol"]), len(s3p)) if s3p else None}
            for m in ("JOINT_V1", "MOD", "OPD")}
        est["v26_probe_S5_rate_all"] = {m: {"k": est["v26_probe_S5_like_new_K_events"][m], "n": len(probe),
                                            "cp95": cp2(est["v26_probe_S5_like_new_K_events"][m], len(probe))}
                                        for m in ("JOINT_V1", "MOD", "OPD")}
        # 事先可判定的结构分层：请求序列中是否含"完整结果"类反馈单元（NF = 不含）
        for tag, val in (("S3_NF", False), ("S3_F", True)):
            sub = [r for r in probe if r["class"] == "S3" and r["has_full_result"] == val]
            est[f"v26_probe_{tag}"] = {"n": len(sub), "share_of_all": round(len(sub) / len(probe), 4),
                                       "prem": sum(r["prem_v2"] for r in sub),
                                       "rate": round(sum(r["prem_v2"] for r in sub) / len(sub), 4) if sub else None,
                                       "cp95": cp2(sum(r["prem_v2"] for r in sub), len(sub)) if sub else None}
        edu_k += est["v26_probe_all"]["k"]
        edu_n += est["v26_probe_all"]["n"]
        s3_k += cls.get("S3", 0)
        s3_n += len(probe)
    est["education_dev_pooled_all_classes"] = {"k": edu_k, "n": edu_n, "rate": round(edu_k / edu_n, 4),
                                               "cp95": cp2(edu_k, edu_n)}
    # S4 主分母只在 S3 上：S0 中失败在结构上不可能（阴性对照），S1/S2 单独报告
    p3k = est["v25_pilot_L1_S3"]["k"] + (est["v26_probe_S3"]["k"] if probe else 0)
    p3n = est["v25_pilot_L1_S3"]["n"] + (est["v26_probe_S3"]["n"] if probe else 0)
    est["education_dev_pooled_S3"] = {"k": p3k, "n": p3n, "rate": round(p3k / p3n, 4), "cp95": cp2(p3k, p3n)}
    est["S3_share_pooled"] = {"k": s3_k, "n": s3_n, "rate": round(s3_k / s3_n, 4), "cp95": cp2(s3_k, s3_n)}
    res["premise_rate_estimates"] = est
    a, b = p3k + 0.5, p3n - p3k + 0.5               # Jeffreys 后验（教育分布层 dev 合并，S3 内）
    res["jeffreys_posterior"] = {"a": a, "b": b, "mean": round(a / (a + b), 4),
                                 "ci95": [round(float(stats.beta.ppf(q, a, b)), 4) for q in (0.025, 0.975)]}
    s3_share = s3_k / s3_n

    # ---------------- 2. 生成 N 个种子时 S4 有效分母的分布
    neff = {}
    for N in N_GRID:
        NS3 = int(round(N * s3_share))
        row = {"N_S3_expected": NS3,
               "by_r": {r: neff_quantiles(NS3, r) for r in R_GRID},
               "predictive_jeffreys": betabinom_quantiles(NS3, a, b)}
        neff[N] = row
    res["neff_distribution"] = neff

    # ---------------- 3. n_eff 下的检测能力
    res["power_given_neff"] = {n: per_neff(n) for n in NEFF_GRID}
    res["neff_needed"] = {
        "zero_event_UB<2.6%": math.ceil(math.log(0.05) / math.log(1 - 0.026)),
        "zero_event_UB<1%": math.ceil(math.log(0.05) / math.log(1 - 0.01)),
        "P(>=1 fail|q=2.6%)>=0.8": math.ceil(math.log(0.2) / math.log(1 - 0.026)),
        "P(>=1 fail|q=2.6%)>=0.95": math.ceil(math.log(0.05) / math.log(1 - 0.026)),
        "GO power>=0.8 at q=2.6%": neff_for_go_power(0.026),
        "GO power>=0.8 at q=5%": neff_for_go_power(0.05),
    }
    # ---------------- 4. 边际功效（对 n_eff 的分布取期望），种子数 × r × q
    marg = {}
    for N in N_GRID:
        NS3 = int(round(N * s3_share))
        marg[N] = {r: {q: dict(zip(("P_any_fail", "P_GO"), marginal_over_neff(NS3, r, q))) for q in (0.026, 0.05)}
                   for r in R_GRID}
    res["marginal_power_S3"] = marg
    # ---------------- 5. 所需种子数：P(n_eff >= 目标) >= 0.9
    targets = {"n_eff>=61 (P(检出|2.6%)≥0.8)": 61, "n_eff>=115 (零事件上界<2.6%)": 115,
               "n_eff>=299 (零事件上界<1%)": 299}
    res["seeds_needed_P90"] = {t: {r: n_needed(v, r, s3_share) for r in R_GRID} for t, v in targets.items()}
    # 分层富集（B7：按事先可判定的结构条件构造）：该层全部种子都参与，前提率 r_s 未知，取情景
    res["B7_enriched_stratum_seeds_needed_P90"] = {t: {rs: n_needed(v, rs, 1.0) for rs in (0.2, 0.3, 0.5, 0.8)}
                                                   for t, v in targets.items()}

    # NF 补充层（A 层的条件子总体：请求序列不含"完整结果"反馈；按结构条件生成，不按前提或结果筛选）
    if probe is not None and est["v26_probe_S3_NF"]["n"]:
        nf = est["v26_probe_S3_NF"]
        lo, hi = nf["cp95"]
        res["NF_stratum_seeds_needed_P90"] = {t: {f"r_NF={rr:.3f}": n_needed(v, rr, 1.0) for rr in (lo, nf["rate"], hi)}
                                              for t, v in targets.items()}
        res["NF_stratum_neff"] = {M: {f"r_NF={rr:.3f}": neff_quantiles(M, rr) for rr in (lo, nf["rate"], hi)}
                                  for M in (250, 500, 1000)}

    # ---------------- 6. S5 分母：全部无契约破损实例
    valid = (0.925, 1.0)
    res["S5_denominator"] = {
        N: {"all_classes": [int(N * v) for v in valid], "S3": [int(N * v * s3_share) for v in valid],
            "zero_event_UB_all": round(zero_ub(int(N * valid[0])), 5),
            "zero_event_UB_S3": round(zero_ub(int(N * valid[0] * s3_share)), 5),
            "P(>=1|p=0.3%)_S3": round(1 - (1 - 0.003) ** int(N * valid[0] * s3_share), 3),
            "GO_power_S3": {p: round(gate_go(int(N * valid[0] * s3_share), p), 3) for p in (0.02, 0.025, 0.03)}}
        for N in N_GRID}

    # ---------------- 7. 通用门槛功效与配对差 MDE（种子层面；H5 族 m = 6）
    res["rate_gate_power"] = {n: {"GO(CPlo>1%)": {p: round(gate_go(n, p), 3) for p in (0.02, 0.025, 0.03, 0.05)},
                                  "STOP(CPhi<1%)": {p: round(gate_stop(n, p), 3) for p in (0.0, 0.001, 0.0025, 0.005)}}
                              for n in (300, 900, 1000, 1800, 2000)}
    res["paired_mde"] = {f"sd={sd}": {f"n={n},m={m}": mde(sd, n, m) for n in (300, 900, 1000, 1800, 2000)
                                      for m in (1, 6)} for sd in (0.02, 0.05, 0.10, 0.30)}
    res["paired_binary_mde"] = {f"pd={pd}": {n: mde(math.sqrt(pd), n, 6) for n in (900, 1800)}
                                for pd in (0.02, 0.05, 0.10, 0.20)}
    (HERE / "power_v26.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
    print(json.dumps(res, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
