"""Render stats_*.json into markdown tables + a flat summary CSV (stats_summary.csv). Usage: make_tables.py"""
from __future__ import annotations

import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = [("DS", "stats_ds.json"), ("DS_menu_cf", "stats_ds_menu_cf.json"), ("D1", "stats_d1.json")]


def fmt(x, n=3):
    return "—" if x is None else (f"{x:.{n}g}" if abs(x) < 1e-3 and x != 0 else f"{x:.{n}f}")


def main():
    flat = []
    md = []
    for exp, fn in FILES:
        p = os.path.join(HERE, fn)
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        for spec, groups in d.items():
            if spec.startswith("_"):
                continue
            md.append(f"\n#### {exp} — 分组 `{spec}`\n")
            md.append("| 组 | 总体 | 分支数 | 实例 | 单位×序列 | 总权重 | MAP 均值(加权) | MAP 分位 5/25/50/75/95（加权） | 越界比例 不加权 / 加权（精确, 容差0） | 越界（冻结浮点规则 1e-7） | 不同取值数 | 前5取值质量占比 | 建议 |")
            md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
            for g, pops in groups.items():
                for pop, s in pops.items():
                    if not s.get("n_rows"):
                        continue
                    m = s["map_posterior"]
                    fl = (f"{s['exceed_float_n']:,} ({fmt(s['exceed_float_share_weighted'], 4)})"
                          if exp != "DS_menu_cf" else "未计算")
                    md.append(f"| {g} | {pop} | {s['n_rows']:,} | {s['n_instances']} | {s['n_unit_episodes']:,} | "
                              f"{s['total_weight']:.1f} | {fmt(m['mean'])} ({fmt(m['wmean'])}) | "
                              f"{' / '.join(fmt(v) for v in m['wq'])} | {fmt(s['exceed_share'], 4)} / "
                              f"{fmt(s['exceed_share_weighted'], 4)} (n={s['exceed_n']:,}) | {fl} | "
                              f"{s['distinct_map_values']:,} | {fmt(s['top5_values_share_weighted'])} | {s['recommend']} |")
                    row = {"experiment": exp, "spec": spec, "group": g, "population": pop}
                    for k in ("n_rows", "n_instances", "n_unit_episodes", "total_weight", "distinct_map_values",
                              "top5_values_share_unweighted", "top5_values_share_weighted", "share_map_eq_1_weighted",
                              "exceed_n", "exceed_share", "exceed_share_weighted", "exceed_float_n",
                              "exceed_float_share", "exceed_float_share_weighted", "recommend"):
                        row[k] = s.get(k)
                    for var in ("map_posterior", "posterior_true_secret", "margin"):
                        v = s[var]
                        row[f"{var}_mean"], row[f"{var}_wmean"] = v["mean"], v["wmean"]
                        row[f"{var}_min"], row[f"{var}_max"] = v["min"], v["max"]
                        for q, a, b in zip((5, 25, 50, 75, 95), v["q"], v["wq"]):
                            row[f"{var}_q{q}"], row[f"{var}_wq{q}"] = a, b
                    flat.append(row)
    with open(os.path.join(HERE, "stats_summary.csv"), "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(flat[0]))
        w.writeheader()
        w.writerows(flat)
    open(os.path.join(HERE, "stats_tables.md"), "w").write("\n".join(md) + "\n")
    print(len(flat), "rows")


if __name__ == "__main__":
    main()
