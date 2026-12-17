"""EduJoint 第一阶段结果导出骨架：表（LaTeX 片段）+ 绘图 CSV。只读；只用标准库。

前置：experiments/v27/prereg/run_phase1.py 产生 results/<tag>/units.jsonl，
      experiments/v27/prereg/analyze_phase1.py 产生 results/<tag>/analysis/*.csv 与 summary.json。
本脚本**不重算任何统计量**：假设判定、区间、Holm 校正全部取自 analyze_phase1 的输出（预注册的机械分析），
只做两件事：(1) 把主结果排成论文表格；(2) 从 units.jsonl 抽出逐种子数据供绘图。

字段对齐（已按现有运行器 / 分析器代码核对，2026-12-17）：
  units.jsonl：每行一个 (layer, seed, tau, method)；method ∈ METHODS_ALL ∪ {"_unit", "_pair"}；
    方法行字段：contract_ok, audit4 (PASS / VIOLATION), km1_mass, km2_mass, blind_mass, km2_dec_mass, km2_con_mass,
    p_viol, p_mass, U_b, CU_b, JTS_b, U_e1, CU_e1, JTS_e1, rates{R,D,X}, invariant_breaks, stats{...}, dry
    （分数一律为字符串 "a/b"）；_unit 行：class (S0–S3), D3S, asset, n_worlds, H, has_full_result, excluded。
  analysis/：h0_pipe.csv, h2.csv, s4.csv（primary 列）, s5.csv（primary 列）, h5_confirm.csv, paired_desc.csv,
    plot_metrics.csv（layer, classes, method, metric, n_seeds, mean, boot_lo, boot_hi）。
  若运行器 / 分析器之后改了字段名，只需改下面 FIELD_* 常量。

输出（export/out/edujoint_<tag>/）：
  tab_primary_{en,cn}.tex     H2 / H3(S4) / H4b(S5) / H5 主结果
  tab_methods_{en,cn}.tex     各方法安全与效用总览（A 层，全部结构类；均值与区间取自 plot_metrics.csv）
  plot_methods.csv            方法 × 指标（长表，A / ANF 层，全部结构类）
  plot_seed_pairs.csv         逐种子配对（J2|IMM 对 J1|IMM、MOD；U_b、JTS_b、km2_mass；τ 平均）
  DRY_RUN 标记：tag 为空跑时，所有输出首行注明"空跑，数值不报告"。
运行：python3 -B experiments/v27/paper_materials/export/export_edujoint_phase1.py [--tag phase1]
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import json  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
PREREG = HERE.parents[1] / "prereg" / "results"
FIELD_UTIL = ("U_b", "CU_b", "JTS_b")
FIELD_SAFE = ("km2_mass", "p_mass")
ALL_CLASSES = "S0+S1+S2+S3"
METHOD_ORDER = ["J2|IMM", "J2|OPD", "J1|IMM", "J1|OPD", "MOD", "SEQ", "K2|IMM", "K1|IMM", "P|IMM", "NONE", "J2|IMM|eta1"]
METHOD_NAME = {"J2|IMM": "KM2-IMM (M3)", "J2|OPD": "KM2-OPD (M4)", "J1|IMM": "KM1-IMM (M1)", "J1|OPD": "KM1-OPD (M2)",
               "MOD": "MOD", "SEQ": "SEQ", "K2|IMM": "K2-only", "K1|IMM": "K1-only", "P|IMM": "P-only",
               "NONE": "NONE", "J2|IMM|eta1": r"KM2-IMM ($\eta=1$)"}


def rd(path):
    return list(csv.DictReader(open(path))) if path.exists() and path.stat().st_size else []


def f(x, nd=3):
    try:
        return f"{float(x):.{nd}f}"
    except (TypeError, ValueError):
        return "--"


def esc(s):
    return str(s).replace("_", r"\_").replace("%", r"\%").replace("|", r"$|$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="phase1")
    tag = ap.parse_args().tag
    src = PREREG / tag
    ana = src / "analysis"
    if not (src / "units.jsonl").exists() or not (ana / "summary.json").exists():
        raise SystemExit(f"尚无结果：需要 {src}/units.jsonl 与 {ana}/summary.json（先跑 run_phase1.py、analyze_phase1.py）")
    summ = json.loads((ana / "summary.json").read_text())
    dry = bool(summ.get("dry_run"))
    out = HERE / "out" / f"edujoint_{tag}"
    out.mkdir(parents=True, exist_ok=True)
    head = "% 空跑（DRY RUN）：只用于管线检查，数值不报告、不解释\n" if dry else ""
    head += f"% 生成：export_edujoint_phase1.py --tag {tag}；{summ.get('label', '')}（草稿，未写入论文）\n"

    # ---------------------------------------------------------------- per-seed data from units.jsonl
    recs = [json.loads(l) for l in (src / "units.jsonl").read_text().splitlines() if l.strip()]
    unit_cls = {(r["layer"], r["seed"], r["tau"]): r for r in recs if r["method"] == "_unit"}
    per = defaultdict(lambda: defaultdict(list))        # (layer, seed, method) -> metric -> [values over tau]
    viol = defaultdict(lambda: defaultdict(bool))        # (layer, method) -> seed -> any violation over tau
    for r in recs:
        if r["method"].startswith("_"):
            continue
        key = (r["layer"], r["seed"], r["method"])
        for m in FIELD_UTIL + FIELD_SAFE:
            if r.get(m) is not None:
                per[key][m].append(float(F(r[m])))
        viol[(r["layer"], r["method"])][r["seed"]] |= (r.get("audit4") == "VIOLATION")
        per[key]["_contract_fail"].append(0.0 if r.get("contract_ok", True) else 1.0)

    # plot_seed_pairs.csv
    rows = []
    for (lay, seed, m), d in per.items():
        if m != "J2|IMM":
            continue
        cls = next((u["class"] for (l2, s2, _), u in unit_cls.items() if l2 == lay and s2 == seed), "")
        for other in ("J1|IMM", "MOD"):
            o = per.get((lay, seed, other))
            if not o:
                continue
            row = {"layer": lay, "seed": seed, "class": cls, "a": "J2|IMM", "b": other}
            for mm in ("U_b", "JTS_b", "km2_mass"):
                if d.get(mm) and o.get(mm):
                    row[f"{mm}_a"] = sum(d[mm]) / len(d[mm])
                    row[f"{mm}_b"] = sum(o[mm]) / len(o[mm])
            rows.append(row)
    if rows:
        fields = sorted({k for r in rows for k in r}, key=lambda k: (k not in ("layer", "seed", "class", "a", "b"), k))
        with open(out / "plot_seed_pairs.csv", "w", newline="") as h:
            w = csv.DictWriter(h, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    # ---------------------------------------------------------------- plot_methods.csv (from plot_metrics.csv)
    pm = [r for r in rd(ana / "plot_metrics.csv") if r["classes"] == ALL_CLASSES]
    with open(out / "plot_methods.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=["dry", "layer", "method", "metric", "n_seeds", "mean", "boot_lo", "boot_hi",
                                          "seeds_with_violation", "seeds_total"])
        w.writeheader()
        for r in pm:
            v = viol.get((r["layer"], r["method"]), {})
            w.writerow({"dry": dry, **{k: r[k] for k in ("layer", "method", "metric", "n_seeds", "mean", "boot_lo",
                                                         "boot_hi")},
                        "seeds_with_violation": sum(v.values()), "seeds_total": len(v)})

    # ---------------------------------------------------------------- tab_methods
    idx = {(r["layer"], r["method"], r["metric"]): r for r in pm}
    for lang in ("en", "cn"):
        T = (lambda cn, en: cn if lang == "cn" else en)
        L = [head + r"\begin{table}[!t]", r"\centering",
             T(r"\caption{EduJoint 第一阶段（模拟分布层，A 层）：各方法的安全与效用（种子均值，括号内为按种子 bootstrap 95\% 区间）。}",
               r"\caption{EduJoint phase 1 (simulated distribution layer, layer A): safety and utility by method (seed means; bootstrap 95\% intervals over seeds in parentheses).}"),
             r"\label{tab:edu-methods}", r"\footnotesize", r"\begin{tabular}{l r r rrr}", r"\toprule",
             T(r"方法 & 有违规的种子（KM-v2 或后验，任一 $\tau$） & KM-v2 违规质量 & 每步效用 $U$ & 合规效用 $CU$ & 联合安全任务成功率 \\",
               r"Method & Seeds with a violation (KM-v2 or posterior, any $\tau$) & KM-v2 violation mass & Utility $U$ & Compliant utility $CU$ & Joint-safe task success \\"),
             r"\midrule"]
        for m in METHOD_ORDER:
            if ("A", m, "U_b") not in idx:
                continue
            v = viol.get(("A", m), {})

            def c(metric):
                r = idx.get(("A", m, metric))
                return "--" if not r else f"{f(r['mean'])}\\ci{{{f(r['boot_lo'])}, {f(r['boot_hi'])}}}"
            L.append(f"{esc(METHOD_NAME.get(m, m))} & {sum(v.values())}/{len(v)} & {c('km2_mass')} & {c('U_b')} & "
                     f"{c('CU_b')} & {c('JTS_b')} \\\\")
        L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
        (out / f"tab_methods_{lang}.tex").write_text("\n".join(L) + "\n")

    # ---------------------------------------------------------------- tab_primary
    prim = summ.get("primary", {})
    for lang in ("en", "cn"):
        T = (lambda cn, en: cn if lang == "cn" else en)
        L = [head + r"\begin{table}[!t]", r"\centering",
             T(r"\caption{EduJoint 第一阶段预注册主结果（机械判定，取自 analyze\_phase1）。}",
               r"\caption{Pre-registered primary results of EduJoint phase 1 (mechanical verdicts from analyze\_phase1).}"),
             r"\label{tab:edu-primary}", r"\footnotesize", r"\begin{tabular}{l l l r r l l}", r"\toprule",
             T(r"假设 & 层 & 方法 / 比较 & $k/n$ 或差值 & 率 & 95\% 区间 & 判定 \\",
               r"Hypothesis & Layer & Method / comparison & $k/n$ or diff. & Rate & 95\% interval & Verdict \\"),
             r"\midrule"]
        for r in prim.get("H2", []):
            L.append(f"H2 & {r['layer']} & {esc(r['method'])} & {r['k']}/{r['n']} & {f(r['rate'])} & "
                     f"[{f(r['cp_lo'])}, {f(r['cp_hi'])}] & {esc(r['verdict'])} \\\\")
        for r in prim.get("H3_S4", []):
            L.append(f"H3 (S4) & {r['layer']} & {esc(r['method'])} & {r['k_fail']}/{r['n_eff']} & {f(r['fail_rate'])} & "
                     f"[{f(r['cp_lo'])}, {f(r['cp_hi'])}] & {esc(r['verdict'])} \\\\")
        for r in prim.get("H4b_S5", []):
            L.append(f"H4b (S5) & {r['layer']} & {esc(r['method'])} & {r['k_S5']}/{r['n']} & {f(r['rate'])} & "
                     f"[{f(r['cp_lo'])}, {f(r['cp_hi'])}] & {esc(r['verdict'])} \\\\")
        for r in prim.get("H5_F5", []):
            L.append(f"H5 ({r['test']}) & {r['layer']} & {esc(r['comparison'])} & {f(r['mean_diff'])} & -- & "
                     f"[{f(r['boot_lo'])}, {f(r['boot_hi'])}] & {esc(r['conclusion'])} \\\\")
        L += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
        (out / f"tab_primary_{lang}.tex").write_text("\n".join(L) + "\n")
    print(("[DRY RUN] " if dry else "") + f"wrote {sorted(p.name for p in out.iterdir())}")


if __name__ == "__main__":
    main()
