"""回归 S1–S4（REGRESS_PROTOCOL §4 的 M1、M2、M3、M5）结果导出骨架。只读；只用标准库。

前置：experiments/v27/regress/s1_runner.py 产生 results/s1_<fam>.jsonl（fam ∈ g5, ds, d1；dev 为 ds_dev / d1_dev）。
字段（已按 s1_runner.py 当前代码核对，2026-12-17）：每行一个 (family, seed, tau, method)，
  ok, solver, n_worlds, U_x_mean（"a/b"）, U_x_mean_f, km1_mass, km2_mass（"a/b"，12 条序列之和）, p_viol, contract_fail,
  invariant_breaks, cert_fail, n_lp, fast_stats{level, recheck_fail, numeric, float_status}, per_episode[...],
  cpu_s, wall_s, rss_mb, loadavg。method ∈ J2|IMM, J2|OPD, K2|IMM, P|IMM, J1|IMM, J1|OPD（G5 另有 J2|IMM@k0.99、
  J2|IMM@k1-1e-6）。ok = False 的行是失败记录（重启时重跑），导出时只取每个键最后一条 ok 行。
口径（协议 §4）：
  M1 安全：单位层面 KM-v2 违规（km2_mass > 0）与推断越界（p_viol > 0）计数；K2|IMM 只计 KM-v2，P|IMM 只计越界。
  M2 效用：U_x_mean（真实世界 x 下的精确期望效用，每步平均，12 条序列平均）；按种子聚类 bootstrap，10,000 次，
     随机种子 20261217，百分位 95%（同一种子的两个 τ 先平均）。
  M3 配对差：J2|IMM − J1|IMM（框架内，同一适配器）；J2|IMM − 冻结 IMMEDIATE、J2|OPD − 冻结 OPD_UNI：
     **只对 D1 实现**（冻结 D1 有同口径的 u_exact，取自 S0 审计记录 s0_km2_audit_d1_main.json.gz）；
     DS / G5 冻结记录只有抽样轨迹效用（u_sampled），与 M2 口径不同——待取得冻结精确期望效用后补（TODO，见下）。
  M5 OPD 增益：J2|OPD − J2|IMM。
  版本隔离：KM-v1 与 KM-v2 不同表比较大小；M3 表头注明"可行集不同"。
输出（export/out/s1/）：s1_safety.csv、s1_utility.csv、s1_paired.csv、s1_plot_units.csv、s1_tables_{en,cn}.tex
运行：python3 -B experiments/v27/paper_materials/export/export_s1.py [--families g5,ds,d1] [--boot 10000]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1] / "regress" / "results"
OUT = HERE / "out" / "s1"
BOOT_SEED = 20261217
METHODS = ["J2|IMM", "J2|OPD", "K2|IMM", "P|IMM", "J1|IMM", "J1|OPD", "J2|IMM@k0.99", "J2|IMM@k1-1e-6"]
FROZEN_D1 = {"J2|IMM": "IMMEDIATE", "J2|OPD": "OPD_UNI"}
# TODO（待对齐）：DS / G5 冻结组的"真实世界 x 下精确期望效用"来源（v18 finite 导出或重算），取得后填入 FROZEN_DS_SRC。
FROZEN_DS_SRC = None


def load(fam, res=None):
    p = (res or RES) / f"s1_{fam}.jsonl"
    if not p.exists():
        return {}
    last = {}
    for line in p.read_text().splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("ok"):
            last[(r["seed"], str(r["tau"]), r["method"])] = r
    return last


def frozen_d1():
    p = RES / "s0_km2_audit_d1_main.json.gz"
    if not p.exists():
        return {}
    out = {}
    for r in json.load(gzip.open(p))["records"]:
        for tau, u in r["units"].items():
            for arm in FROZEN_D1.values():
                if arm in u:
                    eps = u[arm]["per_episode"]
                    out[(r["seed"], tau, arm)] = sum(e["u_exact"] for e in eps) / len(eps)
    return out


def tau_key(t):
    return f"{float(t):g}"


def boot(by_seed, B, rng):
    """by_seed: seed -> value (τ already averaged). Percentile CI of the mean, resampling seeds."""
    xs = list(by_seed.values())
    if not xs:
        return None, None, None
    n = len(xs)
    means = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return sum(xs) / n, means[int(0.025 * B)], means[min(B - 1, int(0.975 * B))]


def seed_avg(pairs):
    acc = defaultdict(list)
    for (seed, _tau), v in pairs.items():
        acc[seed].append(v)
    return {s: sum(v) / len(v) for s, v in acc.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--families", default="g5,ds,d1")
    ap.add_argument("--boot", type=int, default=10_000)
    ap.add_argument("--res", default=None, help="s1_<fam>.jsonl 所在目录（默认 regress/results；测试用）")
    ap.add_argument("--out", default=None, help="输出目录（默认 export/out/s1；测试用）")
    args = ap.parse_args()
    global OUT
    res = Path(args.res) if args.res else None
    if args.out:
        OUT = Path(args.out)
    OUT.mkdir(parents=True, exist_ok=True)
    safety, util, paired, plot = [], [], [], []
    fz = frozen_d1()
    any_data = False
    for fam in args.families.split(","):
        R = load(fam, res)
        if not R:
            print(f"{fam}: 尚无结果（{(res or RES) / f's1_{fam}.jsonl'}）")
            continue
        any_data = True
        rng = random.Random(BOOT_SEED)
        units = sorted({(s, t) for s, t, _ in R})
        for m in METHODS:
            rs = {(s, t): R[(s, t, m)] for s, t in units if (s, t, m) in R}
            if not rs:
                continue
            km2 = sum(F(r["km2_mass"]) > 0 for r in rs.values())
            pv = sum(r["p_viol"] > 0 for r in rs.values())
            safety.append({"family": fam, "method": m, "units_done": len(rs), "units_expected": len(units),
                           "units_km2_viol": km2 if not m.startswith("P|") else "",
                           "units_p_viol": pv if not m.startswith("K2|") else "",
                           "contract_fail": sum(r["contract_fail"] for r in rs.values()),
                           "invariant_breaks": sum(r["invariant_breaks"] for r in rs.values()),
                           "cert_fail": sum(r["cert_fail"] for r in rs.values()),
                           # J1/J1' 只约束新版 J2/K2/P 组；J1|* 是 KM-v1 控制器在 KM-v2 下的审计（M4/J4 口径），不适用
                           "J1_pass": "n/a (KM-v1 controller)" if m.startswith("J1|") else
                           ((km2 == 0 if not m.startswith("P|") else True)
                            and (pv == 0 if not m.startswith("K2|") else True)),
                           "cpu_h": round(sum(r["cpu_s"] for r in rs.values()) / 3600, 3)})
            mean, lo, hi = boot(seed_avg({k: float(F(r["U_x_mean"])) for k, r in rs.items()}), args.boot, rng)
            util.append({"family": fam, "method": m, "n_units": len(rs), "n_seeds": len({s for s, _ in rs}),
                         "U_x_mean": mean, "boot_lo": lo, "boot_hi": hi})
            for (s, t), r in rs.items():
                plot.append({"family": fam, "seed": s, "tau": t, "method": m, "n_worlds": r.get("n_worlds"),
                             "U_x": float(F(r["U_x_mean"])), "km2_mass": float(F(r["km2_mass"])),
                             "p_viol": r["p_viol"], "cpu_s": r["cpu_s"]})
        comps = [("J2|IMM", "J1|IMM", "框架内 KM-v1（可行集不同）"), ("J2|OPD", "J2|IMM", "M5 OPD 增益")]
        for a, b, lab in comps:
            d = {(s, t): float(F(R[(s, t, a)]["U_x_mean"]) - F(R[(s, t, b)]["U_x_mean"]))
                 for s, t in units if (s, t, a) in R and (s, t, b) in R}
            mean, lo, hi = boot(seed_avg(d), args.boot, rng)
            paired.append({"family": fam, "a": a, "b": b, "label": lab, "n_units": len(d), "mean_diff": mean,
                           "boot_lo": lo, "boot_hi": hi, "n_pos": sum(v > 0 for v in d.values()),
                           "n_neg": sum(v < 0 for v in d.values()), "n_zero": sum(v == 0 for v in d.values())})
        if fam == "d1" and fz:
            for a, arm in FROZEN_D1.items():
                d = {(s, t): float(F(R[(s, t, a)]["U_x_mean"])) - fz[(s, tau_key(t), arm)]
                     for s, t in units if (s, t, a) in R and (s, tau_key(t), arm) in fz}
                mean, lo, hi = boot(seed_avg(d), args.boot, rng)
                paired.append({"family": fam, "a": a, "b": f"frozen {arm}", "label": "新版 KM-v2 − 冻结 KM-v1（可行集不同）",
                               "n_units": len(d), "mean_diff": mean, "boot_lo": lo, "boot_hi": hi,
                               "n_pos": sum(v > 0 for v in d.values()), "n_neg": sum(v < 0 for v in d.values()),
                               "n_zero": sum(v == 0 for v in d.values())})
        elif fam in ("ds", "g5") and FROZEN_DS_SRC is None:
            paired.append({"family": fam, "a": "J2|IMM", "b": "frozen IMMEDIATE", "label": "TODO：冻结精确期望效用待取",
                           "n_units": 0})
    if not any_data:
        print("没有任何 S1 结果；已退出（骨架就绪）。")
        return
    for name, rows in (("s1_safety", safety), ("s1_utility", util), ("s1_paired", paired), ("s1_plot_units", plot)):
        if rows:
            fields = list(dict.fromkeys(k for r in rows for k in r))
            with open(OUT / f"{name}.csv", "w", newline="") as h:
                w = csv.DictWriter(h, fieldnames=fields)
                w.writeheader()
                w.writerows(rows)

    def f3(x):
        return "--" if x is None or x == "" else f"{x:.3f}"

    for lang in ("en", "cn"):
        T = (lambda cn, en: cn if lang == "cn" else en)
        L = ["% 生成：export_s1.py（草稿，未写入论文）；复核（非独立）：种子与冻结族配对",
             r"\begin{table}[!t]", r"\centering",
             T(r"\caption{回归：新版（KM-v2）各组在冻结 DS / D1 / G5 族上的安全与效用（复核，非独立）。}",
               r"\caption{Regression: safety and utility of the new (KM-v2) arms on the frozen DS / D1 / G5 families (a re-check, not independent evidence).}"),
             r"\label{tab:s1}", r"\footnotesize", r"\begin{tabular}{ll r rr r}", r"\toprule",
             T(r"族 & 组 & 单位 & KM-v2 违规单位 & 推断越界单位 & 期望效用（95\% 区间） \\",
               r"Family & Arm & Units & KM-v2 viol. units & Inference viol. units & Expected utility (95\% CI) \\"),
             r"\midrule"]
        uidx = {(u["family"], u["method"]): u for u in util}
        for s in safety:
            u = uidx[(s["family"], s["method"])]
            L.append(f"{s['family'].upper()} & {s['method'].replace('|', '$|$')} & {s['units_done']} & "
                     f"{s['units_km2_viol'] if s['units_km2_viol'] != '' else '--'} & "
                     f"{s['units_p_viol'] if s['units_p_viol'] != '' else '--'} & "
                     f"{f3(u['U_x_mean'])}\\ci{{{f3(u['boot_lo'])}, {f3(u['boot_hi'])}}} \\\\")
        L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
        (OUT / f"s1_tables_{lang}.tex").write_text("\n".join(L) + "\n")
    for s in safety:
        print(s)
    for p in paired:
        print(p)


if __name__ == "__main__":
    main()
