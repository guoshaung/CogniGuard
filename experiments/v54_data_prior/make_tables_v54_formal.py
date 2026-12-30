"""Markdown tables of the V54 formal report, read from results/ (summary.csv, curve.csv, primary.json,
secondary.json, written by `analyze_v54.py formal`).  Usage: make_tables_v54_formal.py [results_dir] > tables.md
Written after the freeze and before the formal rows were looked at (make_tables_v54.py is frozen and reads the dev
files only).  Every number in REPORT_V54.md comes from this script, except the run's start and end times (logs)."""
from __future__ import annotations

import csv
from fractions import Fraction
import json
import sys
from pathlib import Path

RES = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "results"
summ = list(csv.DictReader(open(RES / "summary.csv")))
rep = json.load(open(RES / "primary.json"))
sec = json.load(open(RES / "secondary.json"))
cur = list(csv.DictReader(open(RES / "curve.csv")))
sel = rep["selection"]
K, D, RHO = sel["K"], sel["delta"], sel["rho"]
PCT = {"rv", "pv", "vsum", "vuni", "rv01", "pv01", "refuse"}
SLICES_ALL = ("all", "margin34", "margin", "middle", "none", "tau=1/2", "tau=3/4", "tau=rel", "ntest<10", "ntest>=10")
SEC_SLICES = ("all", "margin34", "tau=1/2", "tau=3/4", "tau=rel", "ntest<10", "ntest>=10")   # PREREG section 9
ROB = f"ROB-DIR[K={K}]"
KEY_ARMS = (ROB, "ROB-OLD", f"TIGHT[d={D}]", f"RAND[rho={RHO}]", "BT", "DEF", "ALLX", "NONE")


def pct(x):
    return "—" if x in ("", None) else f"{100 * float(x):.1f}%"


def num(x, nd=3):
    return "—" if x in ("", None) else f"{float(x):.{nd}f}"


def sgn(x, nd=3):
    return "—" if x in ("", None) else f"{float(x):+.{nd}f}"


def main_arm_list():
    ks = [f"ROB-DIR[K={k}]" for k in (4, 5, 10, 20, 40)]
    ts = [f"TIGHT[d={d}]" for d in ("1/1000", "1/50", "1/20", "3/40", "1/10")]
    rands = sorted({r["arm"] for r in summ if r["arm"].startswith("RAND[")},
                   key=lambda a: Fraction(a[len("RAND[rho="):-1]))
    return ["NONE", "ALLX", "CG-C[v29]", "BT", "DEF", "ROB-OLD"] + ks + ts + rands


def arm_table(view, sl, arms, title):
    rows = {r["arm"]: r for r in summ if r["view"] == view and r["slice"] == sl}
    if not rows:
        return f"**{title}**（{view} 口径，切面 {sl}）：没有单元"
    first = next(iter(rows.values()))
    out = [f"**{title}**（{view} 口径，切面 {sl}，{first['n_instances']} 个实例 / {first['n_units']} 个单元）", "",
           "| 臂 | 资产越界 | 隐私越界 | 两项之和 | 资产>0.01 | 隐私>0.01 | 服务增益 | 拒绝率 | 安全服务 | 减全部拒绝 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for a in arms:
        r = rows.get(a)
        if r is None:
            continue
        name = f"**{a}**" if a == ROB else a
        out.append(f"| {name} | {pct(r['rv'])} | {pct(r['pv'])} | {pct(r['vsum'])} | {pct(r['rv01'])} | "
                   f"{pct(r['pv01'])} | {num(r['gain'])} | {pct(r['refuse'])} | {num(r['ssu'])} | {sgn(r['dssu'])} |")
    return "\n".join(out)


def slice_grid(view, stat, title):
    """rows = slices, columns = the arms of the primary and the main controls, one statistic per table."""
    f = pct if stat in PCT else num
    out = [f"**{title}**（{view} 口径）", "",
           "| 切面 | 实例 / 单元 | " + " | ".join(KEY_ARMS) + " |", "|---|---:|" + "---:|" * len(KEY_ARMS)]
    for sl in SLICES_ALL:
        rows = {r["arm"]: r for r in summ if r["view"] == view and r["slice"] == sl}
        if not rows:
            out.append(f"| {sl} | 0 | " + " | ".join("—" for _ in KEY_ARMS) + " |")
            continue
        first = next(iter(rows.values()))
        out.append(f"| {sl} | {first['n_instances']} / {first['n_units']} | "
                   + " | ".join(f(rows[a][stat]) if a in rows else "—" for a in KEY_ARMS) + " |")
    return "\n".join(out)


def fmt_diff(r):
    if r["stat"] in PCT:
        return f"{100 * r['diff']:+.1f} [{100 * r['ci_lo']:+.1f}, {100 * r['ci_hi']:+.1f}] pp"
    return f"{r['diff']:+.3f} [{r['ci_lo']:+.3f}, {r['ci_hi']:+.3f}]"


CNAME = {"C1": "丙1", "C2": "丙2", "C3": "丙3"}


def cname(r):
    return CNAME.get(r["comparison"][:2], r["comparison"][:2])


def prim_rows(p, label):
    out = []
    for r in p["comparisons"]:
        tag = "达成" if r["success"] else ("未达成（多重校正后）" if r["success_interval"] else "未达成")
        extra = ""
        if "n_instances_dropped" in r:
            extra = f"；本切面去掉 {r['n_instances_dropped']} 个实例，全部切面受影响 {r['n_instances_affected_any_slice']} 个"
        out.append(f"| {label} | {cname(r)} | {r['n_instances']} / {r['n_units']}{extra} | {fmt_diff(r)} | "
                   f"{r['p_one_sided']:.4f} | {r['p_holm']:.4f} | {r['n_resamples_undefined']} | {tag} |")
    return out


def primary_table():
    out = ["| 版本 | 比较 | 实例 / 单元 | 差值 [95% 区间] | 单侧 p | Holm p | 无定义重抽 | 判定 |",
           "|---|---|---|---|---:|---:|---:|---|"]
    ps, os_ = rep["primary_slice"], rep["other_slice"]
    out += prim_rows(rep["primary"], f"**主要：检验口径，{ps}，分层重抽**")
    out += prim_rows(rep["primary_unstratified"], f"次要 2：{ps}，不分层")
    out += prim_rows(rep["primary_lp_sensitivity"], f"次要 3：{ps}，去掉丢 LP 的实例")
    out += prim_rows(rep["primary_other_slice"], f"次要 1：{os_}，分层重抽")
    ctx = []
    for p in (rep["primary"], rep["primary_other_slice"]):
        c = p["c3_vsum_context"]
        ctx.append(f"- 丙3 同两臂（{c['a']} − {c['b']}）的两项之和差值，切面 {p['slice']}：{fmt_diff(c)}")
    zh = {"95% lower bound > 0": "95% 区间下界 > 0", "95% upper bound < 0": "95% 区间上界 < 0"}
    crit = "；".join(f"{cname(r)} {zh.get(r['criterion'], r['criterion'])}" for r in rep["primary"]["comparisons"])
    return ("\n".join(out) + "\n\n" + "\n".join(ctx) + f"\n- 区间判据：{crit}；“达成”还要求 Holm 校正后单侧 p < 0.025"
            "（PREREG_V54.md 第 8 节）")


def sec_table(prefix, stats, slices=SEC_SLICES):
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
                out.append(f"| {a} − {b} | {sl} | 0 | " + " | ".join("—" for _ in stats) + " |")
                continue
            n = next(iter(m.values()))
            out.append(f"| {a} − {b} | {sl} | {n['n_instances']} / {n['n_units']} | "
                       + " | ".join(fmt_diff(m[s]) if s in m else "—" for s in stats) + " |")
    return "\n".join(out)


def curve_md(view, sl, arms):
    rows = [r for r in cur if r["view"] == view and r["slice"] == sl and r["arm"] in arms]
    if not rows:
        return f"（{view} 口径，切面 {sl}：没有单元）"
    out = [f"**{view} 口径，切面 {sl}**", "",
           "| 臂 | N | 单元 | 资产越界 | 隐私越界 | 两项之和 | 服务增益 | 拒绝率 | 安全服务 | 减全部拒绝 | 支撑类份数中位 | 含零计数类的单元 | LP 重试单元 | LP 去掉单元 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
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
    sp = rep["cpu_spent"]
    out = ["| 部分 | CPU 小时 | 每单元均值 / 最长（秒） | 每实例中位 / 最长（秒） |", "|---|---:|---:|---:|"]
    for part in ("main", "curve"):
        q = sp[part]
        out.append(f"| {part} | {q['unit_cpu_hours']:.2f} | {q['mean_unit_cpu_s']:.0f} / {q['max_unit_cpu_s']:.0f} | "
                   f"{q['median_instance_cpu_s']:.0f} / {q['max_instance_cpu_s']:.0f} |")
    out.append(f"| 合计 | {sp['main']['unit_cpu_hours'] + sp['curve']['unit_cpu_hours']:.2f} | | |")
    out.append("")
    out.append("每实例 = 三个 τ_P 档之和；单元 CPU 含规划、评估与候选集核查。")
    return "\n".join(out)


def integrity_md():
    m, c, fr = rep["main"], rep["curve"], rep["freeze"] or {}
    out = ["| 部分 | 单元 / 应有 | 缺失 | 出错单元 | 重复行 | 不完整实例 | 剔除实例 |", "|---|---:|---:|---:|---:|---:|---:|"]
    for name, d in (("main", m), ("curve", c)):
        out.append(f"| {name} | {d['units']} / {d['expected']} | {len(d['missing']) if isinstance(d['missing'], list) else d['missing']} | "
                   f"{len(d['failed_keys'])} | {d['duplicate_rows']} | {len(d['incomplete_instances'])} | "
                   f"{len(d['excluded_instances'])} |")
    out.append("")
    out.append(f"- 没有检验口径的单元：{rep['units_without_view']['test']}；没有开发口径的单元：{rep['units_without_view']['dev']}；"
               f"有检验口径的实例：{rep['instances_with_view']['test']}")
    out.append(f"- 剔除名单：{'无' if not rep['exclusions'] else json.dumps(rep['exclusions'], ensure_ascii=False)}")
    out.append(f"- 冻结核对：frozen_ok = {fr.get('frozen_ok')}；PREREG sha256 = {fr.get('prereg_sha256')}；"
               f"清单 sha256 = {fr.get('manifest_sha256')}；冻结时环境 = {json.dumps(fr.get('env'), ensure_ascii=False)}")
    out.append(f"- 分析脚本 sha256 = {rep['analysis_sha256']}；分析环境 = {json.dumps(rep['analysis_env'], ensure_ascii=False)}")
    out.append(f"- 主体行 sha256 = {m['rows_sha256']}；曲线行 sha256 = {c['rows_sha256']}")
    return "\n".join(out)


if __name__ == "__main__":
    print(f"选定值（开发口径、全部单元，冻结前确定）：K* = {K}，δ* = {D}，ρ* = {RHO}\n")
    print("### 表 0 完整性与冻结核对\n")
    print(integrity_md())
    print("\n### 表 1 各臂（正式实例）\n")
    arms = main_arm_list()
    print(arm_table("test", rep["primary_slice"], arms, "表 1a 主要切面：有余量层、τ_P = 3/4"))
    print()
    print(arm_table("test", "all", arms, "表 1b 全部单元"))
    print()
    for stat, name in (("vsum", "两项之和（资产越界 + 隐私越界）"), ("ssu", "安全服务"), ("gain", "服务增益"), ("refuse", "拒绝率")):
        print(slice_grid("test", stat, f"表 1c 分切面：{name}"))
        print()
    print(arm_table("dev", "all", arms, "表 1d 参照：开发口径（同一批正式实例）"))
    print()
    print(arm_table("model", "all", arms, "表 1e 参照：规划先验自身的口径"))
    print("\n### 表 2 主要比较与登记的次要报告\n")
    print(primary_table())
    print("\n### 表 3 次要比较（描述性，不做多重校正）\n")
    print(sec_table("S1", ("rv", "pv", "vuni", "rv01", "pv01", "gain", "ssu", "refuse")))
    print()
    print(sec_table("S2", ("vsum", "ssu", "gain")))
    print()
    print(sec_table("S3", ("gain", "rv", "pv", "vsum", "ssu")))
    print()
    for p in ("S4", "S5", "S6"):
        print(sec_table(p, ("vsum", "ssu", "gain", "refuse")))
        print()
    print(sec_table("S7", ("rv", "pv", "gain", "refuse")))
    print()
    print(sec_table("S8", ("vsum", "gain", "ssu")))
    print("\n### 表 4 训练量曲线\n")
    carms = ("DEFPM", f"ROB-DIR-PM[K={K}]")
    for view, sl in (("test", "all"), ("pool", "all"), ("test", "margin34"), ("test", "ntest<10"), ("test", "ntest>=10")):
        print(curve_md(view, sl, carms))
        print()
    print("### 表 5 引擎核查\n")
    print(engine_md())
    print("\n### 表 6 CPU（实耗）\n")
    print(cpu_md())
