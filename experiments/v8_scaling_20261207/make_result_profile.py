"""Tabulate the profiling runs (PREREG_PROFILE §3, DEVIATIONS_SCALE D10).  Prints Markdown and writes a JSON summary.

    python3 make_result_profile.py <out_summary.json> <raw_dir> <prof.jsonl> [<prof.jsonl> ...] [<dump_dir>/runs.jsonl]
A file named runs.jsonl (written by profile_ek1_dump.py, post hoc pass of DEVIATIONS_SCALE D11) supplies the peak
resident memory; the ru_maxrss recorded by the cProfile-only pass is not used (inherited from the driver, D11).
raw_dir holds ek1_main_N{N}_raw.json.gz (structural counts of the same instances, from the formal runs).
Shares are pooled over the profiled instances of one N: sum of self time per category / sum of all self time
(the aggregation printed by the frozen profile_ek1.py); the range over instances is given next to it.
"""
import gzip
import json
import statistics as st
import sys
from collections import defaultdict

ORDER = ["联合状态（历史树）展开", "联盟枚举与按视图分组", "LP 求解", "精确有理数认证", "精确审计", "实例生成", "其余"]
MODES = (("cprofile", "只用 cProfile（N = 3–6，跨 N 比较用）"), ("both", "cProfile 加 tracemalloc（按预注册，N = 3–5）"))


def main(out, raw_dir, paths):
    rows = defaultdict(dict)
    for p in paths:
        if p.endswith("runs.jsonl"):
            for line in open(p):
                d = json.loads(line)
                assert d["valid"]
                rows[("dump", d["N"])][d["seed"]] = d
            continue
        for line in open(p):
            if line.endswith("\n"):
                d = json.loads(line)
                rows[(d["mode"], d["N"])][d["seed"]] = d
    summ = {"shares": {}, "memory": {}, "structure": {}, "instances": {}}
    for mode, title in MODES:
        ns = sorted(n for (m, n) in rows if m == mode)
        if not ns:
            continue
        print(f"\n### 耗时构成：{title}\n")
        print("| 类别 | " + " | ".join(f"N = {n}" for n in ns) + " |")
        print("|---|" + "---|" * len(ns))
        pooled, rng = {}, {}
        for n in ns:
            rs = list(rows[(mode, n)].values())
            assert all(r["valid"] for r in rs), (mode, n)
            tot = sum(sum(r["self_s"].values()) for r in rs)
            pooled[n] = {c: sum(r["self_s"].get(c, 0.0) for r in rs) / tot for c in ORDER}
            rng[n] = {c: (min(r["share"].get(c, 0.0) for r in rs), max(r["share"].get(c, 0.0) for r in rs)) for c in ORDER}
            extra = set().union(*(r["self_s"] for r in rs)) - set(ORDER)
            assert not extra, extra
        for c in ORDER:
            print(f"| {c} | " + " | ".join(f"{100 * pooled[n][c]:.1f}%（{100 * rng[n][c][0]:.0f}–{100 * rng[n][c][1]:.0f}）"
                                           for n in ns) + " |")
        print("| 实例数 | " + " | ".join(str(len(rows[(mode, n)])) for n in ns) + " |")
        summ["shares"][mode] = {n: {"pooled": pooled[n], "range": rng[n]} for n in ns}
        summ["instances"][mode] = {n: sorted(rows[(mode, n)]) for n in ns}
    print("\n### 内存峰值（MB；中位数，括号内为最大值）\n")
    ns = sorted({n for (m, n) in rows if m != "dump"})
    print("| 指标 | " + " | ".join(f"N = {n}" for n in ns) + " |")
    print("|---|" + "---|" * len(ns))
    for mode, key, lab in (("both", "peak_mb", "tracemalloc 峰值（Python 对象分配）"),
                           ("dump", "maxrss_mb", "进程常驻内存峰值（含解释器与依赖库；事后一组，cProfile 开启）")):
        cells = []
        for n in ns:
            v = [r[key] for r in rows.get((mode, n), {}).values() if r.get(key) is not None]
            cells.append(f"{st.median(v):.1f}（{max(v):.1f}）" if v else "未测")
            if v:
                summ["memory"].setdefault(key, {})[n] = {"median": st.median(v), "max": max(v), "n": len(v)}
        print(f"| {lab} | " + " | ".join(cells) + " |")
    print("\n### 同一批实例的结构量（正式运行的记录，确定性；IMMEDIATE，对评测对取中位数）\n")
    print("| N | 评测对 | m | 受保护视图数 | 历史树节点数（各回合合计） | LP 求解次数 | LP 约束行数 | 决策次数 |")
    print("|---|---|---|---|---|---|---|---|")
    for n in ns:
        seeds = set().union(*(set(rows[(m, nn)]) for (m, nn) in rows if nn == n and m != "dump"))
        with gzip.open(f"{raw_dir}/ek1_main_N{n}_raw.json.gz", "rt") as h:
            raw = [r for r in json.load(h) if r["seed"] in seeds]
        assert len(raw) == len(seeds)
        for m in sorted({1, 2, n}):
            units = [r["res"][t][f"k{m}/IMMEDIATE"] for r in raw for t in r["res"]]
            med = lambda f: st.median(f(u) for u in units)  # noqa: E731
            row = {"units": len(units), "n_views": med(lambda u: u["stats"]["n_views"]),
                   "tree_nodes": med(lambda u: sum(sum(e["tree_nodes"]) for e in u["per_episode"])),
                   "lp_solves": med(lambda u: u["stats"]["lp_solves"]), "lp_rows": med(lambda u: u["stats"]["lp_rows"]),
                   "decisions": med(lambda u: u["stats"]["decisions"])}
            summ["structure"].setdefault(n, {})[m] = row
            print(f"| {n} | {row['units']} | {m} | {row['n_views']:.0f} | {row['tree_nodes']:.0f} | {row['lp_solves']:.1f} | "
                  f"{row['lp_rows']:.0f} | {row['decisions']:.0f} |")
    with open(out, "w") as h:
        json.dump(summ, h, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
