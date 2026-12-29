"""Markdown tables of the V54 dev report, read from results/ (dev_summary.csv, dev_report.json,
dev_secondary.json, dev_curve.csv).  Usage: make_tables_v54.py [results_dir] > tables.md
Every number in REPORT_V54_DEV.md section 5 comes from this script."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

RES = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "results"
summ = list(csv.DictReader(open(RES / "dev_summary.csv")))
rep = json.load(open(RES / "dev_report.json"))
sec = json.load(open(RES / "dev_secondary.json"))
cur = list(csv.DictReader(open(RES / "dev_curve.csv")))
sel = rep["selection"]
K, D, RHO = sel["K"], sel["delta"], sel["rho"]
PCT = {"rv", "pv", "vsum", "vuni", "rv01", "pv01", "refuse"}


def pct(x):
    return "—" if x in ("", None) else f"{100 * float(x):.1f}%"


def num(x, nd=3):
    return "—" if x in ("", None) else f"{float(x):.{nd}f}"


def sgn(x, nd=3):
    return "—" if x in ("", None) else f"{float(x):+.{nd}f}"


def arm_table(view, sl, arms, title):
    rows = {r["arm"]: r for r in summ if r["view"] == view and r["slice"] == sl}
    n = next(iter(rows.values()))["n_units"] if rows else "0"
    out = [f"**{title}**（{view} 口径，切面 {sl}，{n} 个单元）", "",
           "| 臂 | 资产越界 | 隐私越界 | 两项之和 | 资产>0.01 | 隐私>0.01 | 服务增益 | 拒绝率 | 安全服务 | 减全部拒绝 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for a in arms:
        r = rows.get(a)
        if r is None:
            continue
        out.append(f"| {a} | {pct(r['rv'])} | {pct(r['pv'])} | {pct(r['vsum'])} | {pct(r['rv01'])} | "
                   f"{pct(r['pv01'])} | {num(r['gain'])} | {pct(r['refuse'])} | {num(r['ssu'])} | {sgn(r['dssu'])} |")
    return "\n".join(out)


def fmt_diff(r):
    if r["stat"] in PCT:
        return f"{100 * r['diff']:+.1f} [{100 * r['ci_lo']:+.1f}, {100 * r['ci_hi']:+.1f}] pp"
    return f"{r['diff']:+.3f} [{r['ci_lo']:+.3f}, {r['ci_hi']:+.3f}]"


def prim_rows(p, label):
    out = []
    for r in p["comparisons"]:
        tag = "达成" if r["success"] else ("区间成立、校正后未达成" if r["success_interval"] else "未达成")
        extra = f"，去掉 {r['n_instances_dropped']} 个实例" if "n_instances_dropped" in r else ""
        out.append(f"| {label} | {r['comparison'][:2]} | {r['n_instances']} / {r['n_units']}{extra} | {fmt_diff(r)} | "
                   f"{r['p_one_sided']:.4f} | {r['p_holm']:.4f} | {tag} |")
    return out


def primary_table():
    out = ["| 版本 | 比较 | 实例 / 单元 | 差值 [95% 区间] | 单侧 p | Holm p | 判定 |", "|---|---|---|---|---:|---:|---|"]
    ps, os_ = rep["primary_slice"], rep["other_slice"]
    out += prim_rows(rep["primary"], f"检验口径，{ps}，分层重抽")
    out += prim_rows(rep["primary_unstratified"], f"检验口径，{ps}，不分层")
    out += prim_rows(rep["primary_lp_sensitivity"], f"检验口径，{ps}，去掉丢 LP 的实例")
    out += prim_rows(rep["primary_other_slice"], f"检验口径，{os_}，分层重抽")
    out += prim_rows(rep["primary_other_slice_unstratified"], f"检验口径，{os_}，不分层")
    for s, p in rep["primary_dev_view"].items():
        out += prim_rows(p, f"开发口径，{s}，分层重抽")
    ctx = []
    for name, p in (("primary", rep["primary"]), ("primary_other_slice", rep["primary_other_slice"])):
        c = p["c3_vsum_context"]
        ctx.append(f"- 丙3 同两臂的两项之和差值（{p['slice']}）：{fmt_diff(c)}")
    return "\n".join(out) + "\n\n" + "\n".join(ctx)


def sec_table(prefix, stats, slices=("all",)):
    comps = []
    for r in sec:
        if r["comparison"].startswith(prefix) and (r["comparison"], r.get("a"), r.get("b")) not in comps:
            comps.append((r["comparison"], r.get("a"), r.get("b")))
    out = ["| 比较 | 切面 | 实例 / 单元 | " + " | ".join(stats) + " |", "|---|---|---:|" + "---|" * len(stats)]
    for comp, a, b in comps:
        for sl in slices:
            m = {r["stat"]: r for r in sec if r["comparison"] == comp and r.get("a") == a and r.get("b") == b
                 and r["slice"] == sl}
            if not m:
                continue
            n = next(iter(m.values()))
            out.append(f"| {a} − {b} | {sl} | {n['n_instances']} / {n['n_units']} | "
                       + " | ".join(fmt_diff(m[s]) if s in m else "—" for s in stats) + " |")
    return "\n".join(out)


def curve_md(view, sl, arms):
    out = ["| 臂 | N | 单元 | 资产越界 | 隐私越界 | 两项之和 | 服务增益 | 拒绝率 | 安全服务 | 减全部拒绝 | 支撑类份数中位 | 含零计数类的单元 | LP 重试单元 | LP 去掉单元 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in cur:
        if r["view"] != view or r["slice"] != sl or r["arm"] not in arms:
            continue
        out.append(f"| {r['arm']} | {r['N']} | {r['n_units']} | {pct(r['rv'])} | {pct(r['pv'])} | {pct(r['vsum'])} | "
                   f"{num(r['gain'])} | {pct(r['refuse'])} | {num(r['ssu'])} | {sgn(r['dssu'])} | "
                   f"{float(r['n_support_median']):g} | {pct(r['share_units_with_zero_class'])} | "
                   f"{r['units_lp_retried']} | {r['units_lp_dropped']} |")
    return "\n".join(out)


def engine_md():
    out = ["| 部分 | 臂族 | 选项 LP | 内点法重试 | 去掉 | 有重试的单元 | 有去掉的单元 | 精确回退 |",
           "|---|---|---:|---:|---:|---:|---:|---:|"]
    for part in ("main", "curve"):
        for fam, a in rep["engine"][part]["lp"].items():
            if not a["n_lp"]:
                continue
            out.append(f"| {part} | {fam} | {a['n_lp']} | {a['n_lp_retry']} | {a['n_lp_dropped']} | "
                       f"{a['units_with_retry']} | {a['units_with_drop']} | {a['n_exact_fallback']} |")
    out += ["", "| 部分 | 鲁棒臂族 | 树 | 未核查 | 资产最大超限 | 隐私最大超限 | 有超限的树 |", "|---|---|---:|---:|---:|---:|---:|"]
    for part in ("main", "curve"):
        for fam, e in rep["engine"][part]["inset"].items():
            out.append(f"| {part} | {fam} | {e['trees']} | {e['trees_without_audit']} | {e['max_cap_excess']:g} | "
                       f"{e['max_priv_excess']:g} | {e['trees_with_excess']} |")
    return "\n".join(out)


def cpu_md():
    c, sp = rep["cpu"], rep["cpu_spent"]
    out = ["| 部分 | 正式臂集合在开发上的每单元 CPU 秒（无余量 / 有余量 / 中间） | 开发实耗：每单元均值 / 最长（秒） | 开发实耗：每实例中位 / 最长（秒） | 开发实耗 CPU 小时 | 正式预计 CPU 小时 |",
           "|---|---|---:|---:|---:|---:|"]
    for part in ("main", "curve"):
        p, q = c[part], sp[part]
        b = p["dev_mean_cpu_s_per_unit_by_stratum"]
        out.append(f"| {part} | {b.get('none', 0):.1f} / {b.get('margin', 0):.1f} / {b.get('middle', 0):.1f} | "
                   f"{q['mean_unit_cpu_s']:.0f} / {q['max_unit_cpu_s']:.0f} | "
                   f"{q['median_instance_cpu_s']:.0f} / {q['max_instance_cpu_s']:.0f} | "
                   f"{p['dev_cpu_hours_spent']:.2f} | {p['formal_cpu_hours']:.1f} |")
    out.append(f"| 合计 | | | | | {c['formal_cpu_hours_total']:.1f} |")
    out.append("")
    out.append("“正式臂集合”只计正式运行会跑的臂（开发多跑了整个 ρ 网格和曲线的全部 K），所以低于开发实耗；"
               "每实例 = 三个 τ_P 档之和。")
    return "\n".join(out)


if __name__ == "__main__":
    ks = [f"ROB-DIR[K={k}]" for k in (4, 5, 10, 20, 40)]
    ts = [f"TIGHT[d={d}]" for d in ("1/1000", "1/50", "1/20", "3/40", "1/10")]
    main_arms = ["NONE", "ALLX", "CG-C[v29]", "BT", "DEF", "ROB-OLD"] + ks + ts + ["RAND[rho=1/1000]", f"RAND[rho={RHO}]"]
    print(f"选定值：K* = {K}，δ* = {D}，ρ* = {RHO}；K 达到 5% 门槛：{sel['K_meets_limit']}\n")
    print("### 表 1\n")
    print(arm_table("test", "all", main_arms, "表 1a 全部单元"))
    print()
    print(arm_table("test", "margin34", main_arms, "表 1b 有余量层、τ_P = 3/4"))
    print()
    print(arm_table("dev", "all", main_arms, "表 1c 选参所用的开发口径"))
    print("\n### 表 2 主要比较预览\n")
    print(primary_table())
    print("\n### 表 3 次要比较\n")
    print(sec_table("S1", ("rv", "pv", "vuni", "rv01", "pv01", "gain", "ssu", "refuse"), ("all", "margin34", "tau=1/2", "tau=3/4", "tau=rel", "ntest<10", "ntest>=10")))
    print()
    print(sec_table("S2", ("vsum", "ssu", "gain"), ("all", "margin34")))
    print()
    print(sec_table("S3", ("gain", "rv", "pv", "vsum", "ssu"), ("all", "margin34")))
    print()
    for p in ("S4", "S5", "S6"):
        print(sec_table(p, ("vsum", "ssu", "gain", "refuse"), ("all", "margin34")))
        print()
    print(sec_table("S7", ("rv", "pv", "gain", "refuse"), ("all",)))
    print()
    print(sec_table("S8", ("vsum", "gain", "ssu"), ("all",)))
    print("\n### 表 4 训练量曲线\n")
    print(curve_md("test", "all", ("DEFPM", f"ROB-DIR-PM[K={K}]")))
    print()
    print(curve_md("pool", "all", ("DEFPM", f"ROB-DIR-PM[K={K}]")))
    print()
    print(curve_md("test", "all", tuple(f"ROB-DIR-PM[K={k}]" for k in (5, 10, 20, 40) if k != K)))
    print("\n### 表 5 引擎核查\n")
    print(engine_md())
    print("\n### 表 6 CPU\n")
    print(cpu_md())
    print("\n未采用的选参版本：", json.dumps(rep["alternatives_not_used"], ensure_ascii=False))
