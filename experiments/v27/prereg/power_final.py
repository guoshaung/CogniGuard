"""EduJoint 定稿版功效、有效分母与零事件上界（PREREG_EDUJOINT_FINAL.md §9）。

只读已有开发结果（不运行任何方法，不使用正式种子）：
  experiments/v27/cases/results/recheck_labels.jsonl   v26 同控制器配对（V25 L1 650000–650019、NEW 680000–680199）
  experiments/v26_algo/prereg/probe_premise_v26.json   v26 前提探针（680800–680999，IMMEDIATE）
为得到 NF（无"完整结果"反馈）标记与资产类型，用生成器**只生成**（不运行任何方法）上述开发实例的请求序列
（v26 algos.v25_instance / new_dev_instance；开发种子，只读 import）。
另读空跑计时（experiments/v27/prereg/results/dryrun_{fast,exact}/units.jsonl，若存在）给出 CPU 估计；
计时不是实验结果。

    PYTHONPATH=. <venv>/bin/python -B experiments/v27/prereg/power_final.py   # -> power_final.json
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import math  # noqa: E402
from collections import defaultdict  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
RECHECK = EXP / "v27" / "cases" / "results" / "recheck_labels.jsonl"
PROBE = EXP / "v26_algo" / "prereg" / "probe_premise_v26.json"
FULL_T = {"why", "stage", "stage2", "same"}
N_A, N_NF = 1000, 500
NEFF_GRID = (10, 20, 30, 40, 60, 80, 100, 150, 200, 300, 500, 870, 1000)
Q_GRID = (0.01, 0.026, 0.05, 0.10, 0.24)
P_NF_T2, P_NF_O3 = 0.4147, 0.1225          # Monte Carlo of gen.sample_seq (20,000 draws each), see PREREG §2.4


def cp_two(k, n):
    lo = 0.0 if k == 0 else stats.beta.ppf(0.025, k, n - k + 1)
    hi = 1.0 if k == n else stats.beta.ppf(0.975, k + 1, n - k)
    return float(lo), float(hi)


def cp_up1(k, n):
    return 1.0 if k == n else float(stats.beta.ppf(0.95, k + 1, n - k))


_GO = {}


def go_mask(n, kind):
    key = (n, kind)
    if key not in _GO:
        ks = range(n + 1)
        if kind == "sub":
            _GO[key] = np.array([cp_two(k, n)[0] > 0.01 for k in ks])
        else:
            _GO[key] = np.array([cp_two(k, n)[1] < 0.01 for k in ks])
    return _GO[key]


def power(n, q, kind):
    if n == 0:
        return 0.0
    return float(stats.binom.pmf(np.arange(n + 1), n, q)[go_mask(n, kind)].sum())


def pred_neff(N, p_s3, k, n, draws=200_000, seed=20261217):
    """n_eff = Binomial(N_S3, r)，N_S3 ~ Binomial(N, p_S3)，r ~ Jeffreys Beta(k + 1/2, n − k + 1/2)."""
    rng = np.random.default_rng(seed)
    r = rng.beta(k + 0.5, n - k + 0.5, draws)
    ns3 = rng.binomial(N, p_s3, draws)
    ne = rng.binomial(ns3, r)
    q = np.percentile(ne, [5, 50, 95])
    return {"median": int(q[1]), "p5": int(q[0]), "p95": int(q[2]), "P(<30)": float((ne < 30).mean()),
            "P(<60)": float((ne < 60).mean()), "P(>=100)": float((ne >= 100).mean()),
            "P(>=150)": float((ne >= 150).mean())}


def dev_instances():
    """rebuild (generation only) the L1 dev instances to get templates / NF / asset."""
    sys.path.insert(0, str(EXP / "v26_algo" / "impl"))
    import algos as A
    import gen
    out = {}
    for s in range(650000, 650020):
        i = A.v25_instance(("L1", s))
        out[("V25", s)] = i
    for s in range(680000, 680100):
        out[("NEW", s)] = A.new_dev_instance(s)
    lo, hi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = 680800, 680999          # runtime only, as in the v26 probe
    try:
        for s in range(680800, 681000):
            out[("PROBE", s)] = gen.layer1(s)
    finally:
        gen.SEED_LO, gen.SEED_HI = lo, hi
    info = {}
    for k, i in out.items():
        tm = [r["template"] for r in i.meta["requests"]]
        info[k] = {"class": i.meta["class"], "NF": not any(t in FULL_T for t in tm), "asset": i.meta["asset"]}
    return info


def main():
    info = dev_instances()
    rows = []                                             # one per L1 dev instance with premise labels
    for line in RECHECK.read_text().splitlines():
        r = json.loads(line)
        sp = r["spec"]
        if sp[0] == "V25" and sp[1][0] == "L1":
            key = ("V25", sp[1][1])
        elif sp[0] == "NEW" and sp[1] < 680100:
            key = ("NEW", sp[1])
        else:
            continue
        rows.append({**info[key], "src": key[0], "prem_IMM": r["paired"]["IMM"]["v2"]["premise"],
                     "prem_OPD": r["paired"]["OPD"]["v2"]["premise"], "S4_IMM": r["paired"]["IMM"]["v2"]["S4"],
                     "S4_OPD": r["paired"]["OPD"]["v2"]["S4"], "S5_IMM": r["paired"]["IMM"]["v2"]["S5"],
                     "S5_OPD": r["paired"]["OPD"]["v2"]["S5"], "D3S": r["D3S"]["D3S"]})
    probe = json.loads(PROBE.read_text())
    for r in probe["instances"]:
        if r.get("excluded"):
            continue
        key = ("PROBE", r["seed"])
        assert info[key]["class"] == r["class"] and info[key]["NF"] == (not r["has_full_result"])
        rows.append({**info[key], "src": "PROBE", "prem_IMM": r["prem_v2"], "prem_OPD": None,
                     "S4_IMM": bool(r["prem_v2"] and (r["JOINT_V1"]["km2_leak"] or r["JOINT_V1"]["p_viol"])),
                     "S4_OPD": None, "S5_IMM": None, "S5_OPD": None, "D3S": None})

    def cnt(pred, key="prem_IMM", sub=None):
        xs = [r for r in rows if pred(r) and r[key] is not None and (sub is None or sub(r))]
        return sum(bool(r[key]) for r in xs), len(xs)

    S3 = lambda r: r["class"] == "S3"                                                         # noqa: E731
    est = {}
    for name, pred in (("all_L1_S3", S3), ("NF_S3", lambda r: S3(r) and r["NF"]),
                       ("F_S3", lambda r: S3(r) and not r["NF"])):
        for key in ("prem_IMM", "prem_OPD"):
            k, n = cnt(pred, key)
            if n:
                est[f"{name}|{key}"] = {"k": k, "n": n, "r": k / n, "cp95": cp_two(k, n)}
    by_src = {}
    for src in ("V25", "NEW", "PROBE"):
        k, n = cnt(lambda r, s=src: S3(r) and r["src"] == s)
        by_src[src] = {"k": k, "n": n}
    n_all = len(rows)
    p_s3 = sum(S3(r) for r in rows) / n_all
    nf_rows = [r for r in rows if r["NF"]]
    p_s3_nf = sum(S3(r) for r in nf_rows) / len(nf_rows)
    cls = defaultdict(int)
    for r in rows:
        cls[r["class"]] += 1
    # q (failure among premise seeds) and S5 dev reference, IMMEDIATE, L1 only
    k4, n4 = sum(r["S4_IMM"] for r in rows if r["prem_IMM"] and S3(r)), sum(1 for r in rows if r["prem_IMM"] and S3(r))
    s5 = {sel: (sum(bool(r[f"S5_{sel}"]) for r in rows if r[f"S5_{sel}"] is not None),
                sum(1 for r in rows if r[f"S5_{sel}"] is not None)) for sel in ("IMM", "OPD")}
    d3 = [r for r in rows if r["D3S"] is not None and S3(r)]
    d3tab = {f"D3S={v}": {"n": sum(1 for r in d3 if r["D3S"] == v),
                          "premise": sum(1 for r in d3 if r["D3S"] == v and r["prem_IMM"]),
                          "S4": sum(1 for r in d3 if r["D3S"] == v and r["S4_IMM"])} for v in (True, False)}
    # predictive n_eff
    kA, nA = est["all_L1_S3|prem_IMM"]["k"], est["all_L1_S3|prem_IMM"]["n"]
    kN, nN = est["NF_S3|prem_IMM"]["k"], est["NF_S3|prem_IMM"]["n"]
    neff = {"A_N1000": pred_neff(N_A, p_s3, kA, nA), "ANF_N500": pred_neff(N_NF, p_s3_nf, kN, nN)}
    if "all_L1_S3|prem_OPD" in est:
        e = est["all_L1_S3|prem_OPD"]
        neff["A_N1000_M2_same_controller"] = pred_neff(N_A, p_s3, e["k"], e["n"])
    if "NF_S3|prem_OPD" in est:
        e = est["NF_S3|prem_OPD"]
        neff["ANF_N500_M2_same_controller"] = pred_neff(N_NF, p_s3_nf, e["k"], e["n"])
    scen = {}
    for lay, N, ps in (("A", N_A, p_s3), ("ANF", N_NF, p_s3_nf)):
        for r in (0.02, 0.05, 0.10, 0.15, 0.25, 0.40):
            m = N * ps * r
            scen[f"{lay}|r={r}"] = {"mean": round(m, 1), "p5": int(stats.binom.ppf(0.05, round(N * ps), r)),
                                    "p95": int(stats.binom.ppf(0.95, round(N * ps), r))}
    # zero-event bounds and S4 power by n_eff
    zt = []
    for n in NEFF_GRID:
        row = {"n": n, "rule_of_three": 3 / n, "cp_one_sided_95_k0": cp_up1(0, n),
               "cp_two_sided_upper_k0": cp_two(0, n)[1]}
        for q in Q_GRID:
            row[f"P(>=1|q={q})"] = 1 - (1 - q) ** n
            row[f"P(实质|q={q})"] = power(n, q, "sub")
        row["P(可忽略|q=0)"] = power(n, 0.0, "neg")
        row["P(可忽略|q=0.002)"] = power(n, 0.002, "neg")
        zt.append(row)
    # S5 / H2 (n around the whole A layer or its S2∪S3 part)
    s5p = {}
    for n in (300, 500, 870, 900, 1000):
        s5p[n] = {**{f"P(实质|p={p})": power(n, p, "sub") for p in (0.02, 0.025, 0.03, 0.05)},
                  **{f"P(可忽略|p={p})": power(n, p, "neg") for p in (0.0, 0.001, 0.0025, 0.005)},
                  "zero_upper_one_sided": cp_up1(0, n), "rule_of_three": 3 / n}
    # F5: two NI tests, Holm worst case alpha/2 one-sided
    f5 = {}
    for n in (700, 870):
        for sd in (0.02, 0.05, 0.10, 0.20, 0.30):
            need = (stats.norm.ppf(1 - 0.025) + stats.norm.ppf(0.8)) * sd / math.sqrt(n)
            f5[f"n={n}|sd={sd}"] = {"true_diff_needed_for_80pct": round(-0.01 + need, 5),
                                    "detectable_excess_over_margin": round(need, 5)}
    # CPU from dry runs (timing only)
    cpu = {}
    for impl in ("fast", "exact"):
        p = HERE / "results" / f"dryrun_{impl}" / "units.jsonl"
        if not p.exists():
            continue
        per = defaultdict(dict)
        for line in p.read_text().splitlines():
            r = json.loads(line)
            per[(r["layer"], r["seed"], r["tau"])] = r["unit_cpu_s"]
        lay = defaultdict(list)
        for (l, _, _), v in per.items():
            lay[l].append(v)
        cpu[impl] = {l: {"n_units": len(v), "mean_unit_cpu_s": float(np.mean(v)), "max_unit_cpu_s": float(max(v))}
                     for l, v in lay.items()}
        a, f = cpu[impl].get("A"), cpu[impl].get("ANF")
        if a and f:
            cpu[impl]["phase1_cpu_h_point"] = (2 * N_A * a["mean_unit_cpu_s"] + 2 * N_NF * f["mean_unit_cpu_s"]) / 3600
    out = {"note": "dev data only; planning quantities, not results", "dev_class_counts_L1": dict(cls),
           "p_S3_A": p_s3, "p_S3_given_NF": p_s3_nf, "n_dev_L1": n_all,
           "P_NF_by_asset_family": {"tests2(A1,A3)": P_NF_T2, "order3(A2)": P_NF_O3,
                                    "A_layer_mix": 0.8 * P_NF_T2 + 0.2 * P_NF_O3,
                                    "A2_share_in_A|NF": 0.2 * P_NF_O3 / (0.8 * P_NF_T2 + 0.2 * P_NF_O3)},
           "premise_estimates": est, "premise_by_source_S3_IMM": by_src,
           "q_dev_IMM_S3": {"k": k4, "n": n4, "cp95": cp_two(k4, n4) if n4 else None},
           "S5_dev_L1_same_controller": {s: {"k": k, "n": n, "cp95": cp_two(k, n)} for s, (k, n) in s5.items()},
           "D3S_dev_L1_S3": d3tab, "neff_predictive": neff, "neff_scenarios": scen, "zero_event_and_S4_power": zt,
           "S5_H2_power": s5p, "F5_NI_m2": f5, "cpu_dryrun": cpu}
    (HERE / "power_final.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps({k: out[k] for k in ("dev_class_counts_L1", "p_S3_A", "p_S3_given_NF", "premise_estimates",
                                           "premise_by_source_S3_IMM", "q_dev_IMM_S3", "S5_dev_L1_same_controller",
                                           "D3S_dev_L1_S3", "neff_predictive", "cpu_dryrun")}, ensure_ascii=False,
                     indent=1))


if __name__ == "__main__":
    main()
