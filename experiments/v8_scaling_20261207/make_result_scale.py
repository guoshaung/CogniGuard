"""Tabulate the scale-boundary summaries (PREREG_SCALE §3).  Reads only committed summary files; prints Markdown.

    python3 make_result_scale.py <ek1_main_N3_summary.json> <..N4..> <..N5..> [<..N6..>]
"""
import json
import sys

ARMS = (("IMMEDIATE", "IMMEDIATE"), ("OPD_UNI", "OPD"))


def pct(a, b):
    return f"{a} ({100 * a / b:.0f}%)"


def main(paths):
    D = [json.load(open(p)) for p in paths]
    print("### 汇总（各 N 一行；N = 3、4 为冻结的 E-K1 结果，N ≥ 5 为本目录的规模边界运行）\n")
    print("| N | 实例 | 评测对 | 出错 | 组 | K0（受保护视图上的违规） | 只保护单人时二人视图：推断违规 / 组合违规 | "
          "联合保护的效用代价 U(m=1) − U(m=N) [95% CI] | K2 |")
    print("|---|---|---|---|---|---|---|---|---|")
    for d in D:
        for arm, lab in ARMS:
            a = d["arms"][arm]
            g = a["K1_gap"]["1"]["2"]
            k2 = a["K2"]
            print(f"| {d['N']} | {d['instances']} | {d['units']} | {d['errors']} | {lab} | "
                  f"{a['K0_violations_on_protected_views']}（{a['K0']}） | {pct(g['prob_units'], d['units'])} / "
                  f"{pct(g['comb_units'], d['units'])} | {k2['diff']:.3f} [{k2['ci'][0]:.3f}, {k2['ci'][1]:.3f}] | "
                  f"{k2['verdict']} |")
    for d in D:
        N = d["N"]
        if N < 5:
            continue
        print(f"\n### N = {N}：按保护规模 m\n")
        print("| 组 | m | 每步平均效用 | 相邻效用差 U(m) − U(m+1) [95% CI] | 规模 > m 的视图上有违规的评测对"
              "（推断 / 组合，取各规模中的最大值） | LP 次数（中位） |")
        print("|---|---|---|---|---|---|")
        for arm, lab in ARMS:
            a = d["arms"][arm]
            for m in range(1, N + 1):
                k3 = a["K3"].get(f"{m}-{m + 1}")
                s3 = f"{k3['diff']:.3f} [{k3['lo']:.3f}, {k3['hi']:.3f}]" if k3 else "—"
                gap = a["K1_gap"].get(str(m), {})
                if gap:
                    s1 = f"{max(v['prob_units'] for v in gap.values())} / {max(v['comb_units'] for v in gap.values())}"
                else:
                    s1 = "—（全部视图受保护）"
                print(f"| {lab} | {m} | {a['utility_mean'][str(m)]:.3f} | {s3} | {s1} | "
                      f"{a['K4'][str(m)]['lp_solves']:.1f} |")
        print(f"\n规模 > m 的视图上的违规（IMMEDIATE，评测对数：推断 / 组合）：")
        a = d["arms"]["IMMEDIATE"]
        print("\n| m \\ 视图规模 | " + " | ".join(str(s) for s in range(2, N + 1)) + " |")
        print("|---|" + "---|" * (N - 1))
        for m in range(1, N):
            cells = []
            for s in range(2, N + 1):
                v = a["K1_gap"][str(m)].get(str(s))
                cells.append(f"{v['prob_units']} / {v['comb_units']}" if v else "受保护")
            print(f"| {m} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main(sys.argv[1:])
