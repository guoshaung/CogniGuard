"""四方法（KM1-IMM、KM1-OPD、KM2-IMM、KM2-OPD）开发集表。只读；只用标准库。

数据：experiments/v26_algo/impl/results/dev_summary.json（安全计数、效用均值、S4/S5）；
      experiments/v26_algo/impl/results/dev_results.jsonl（逐实例，用于 KM-v2 违规质量均值 / 最大与配对效用比）。
**开发集，不是正式实验**（DEV_REPORT.md 文首）：数值只说明实现正确性与代价量级，不能用于假设判定。
方法名映射：KM1-IMM = J1|IMM，KM1-OPD = J1|OPD，KM2-IMM = J2|IMM，KM2-OPD = J2|OPD（dev_results 的 runs 键）。
U_mean 为每步平均效用（U/H），与 DEV_REPORT §3.1 同口径。
输出（export/out/）：dev_four_methods.csv、dev_four_methods_{en,cn}.tex
运行：python3 -B experiments/v27/paper_materials/export/export_dev.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
import json  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
IMPL = HERE.parents[2] / "v26_algo" / "impl" / "results"
OUT = HERE / "out"
METHODS = {"KM1-IMM": "J1|IMM", "KM1-OPD": "J1|OPD", "KM2-IMM": "J2|IMM", "KM2-OPD": "J2|OPD"}
SETS = ["V25", "NEW", "COMP", "CONS", "ALL"]


def main():
    OUT.mkdir(exist_ok=True)
    S = json.loads((IMPL / "dev_summary.json").read_text())
    recs = [json.loads(l) for l in (IMPL / "dev_results.jsonl").read_text().splitlines() if l.strip()]

    def in_set(r, s):
        return s == "ALL" or r["set"] == s or (s in ("V25", "NEW") and r["set"].startswith(s))

    rows = []
    for s in SETS:
        sub = [r for r in recs if in_set(r, s)]
        for m, key in METHODS.items():
            sf, ut, s45 = S["safety"][s][m], S["utility"][s][m], S["s4s5"][s][f"{m}|v2"]
            km2 = [F(r["runs"][key]["km2_mass"]) for r in sub]
            # paired utility ratio KM2 / KM1 under the same selection rule (per instance)
            sel = m.split("-")[1]
            rat = []
            if m.startswith("KM2"):
                for r in sub:
                    u1 = F(r["runs"][f"J1|{sel}"]["U"])
                    u2 = F(r["runs"][f"J2|{sel}"]["U"])
                    if u1 > 0:
                        rat.append(u2 / u1)
            rows.append({"set": s, "method": m, "n": sf["n"], "n_jsonl": len(sub), "contract_fail": sf["contract_fail"],
                         "km2_inst": sf["km2_inst"], "km2_seeds": sf["km2_seeds"], "km2_tpls": sf["km2_tpls"],
                         "p_inst": sf["p_inst"], "km1_inst": sf["km1_inst"], "blind_inst": sf["blind_inst"],
                         "cert_fail": sf["cert_fail"],
                         "km2_mass_mean": float(sum(km2) / len(km2)) if km2 else None,
                         "km2_mass_max": float(max(km2)) if km2 else None,
                         "U_mean": float(F(ut["U_mean"])), "X_mean": float(F(ut["X_mean"])),
                         "util_ratio_vs_KM1_mean": float(sum(rat) / len(rat)) if rat else None,
                         "util_ratio_vs_KM1_min": float(min(rat)) if rat else None,
                         "S4_premise_v2": s45["premise"], "S4_v2": s45["S4"], "S5_v2": s45["S5"]})
            assert sf["n"] == len(sub), (s, m, sf["n"], len(sub))
    fields = list(rows[0])
    with open(OUT / "dev_four_methods.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    def f3(x):
        return "--" if x is None else f"{x:.3f}"

    for lang in ("en", "cn"):
        T = (lambda cn, en: cn if lang == "cn" else en)
        L = [r"\begin{table}[!t]", r"\centering",
             T(r"\caption{四个严格配对方法在开发集上的安全与效用（开发实例，非正式实验；精确审计，零容差）。}",
               r"\caption{Safety and utility of the four strictly paired methods on the development set (development instances, not a formal experiment; exact audit, zero tolerance).}"),
             r"\label{tab:dev4}", r"\footnotesize", r"\begin{tabular}{ll r rrr rr r}", r"\toprule",
             T(r"集合 & 方法 & 实例 & KM-v2 违规实例 & KM-v2 违规质量（均值） & 后验违规实例 & 每步效用 & 拒绝比例 & 效用比（KM2/KM1） \\",
               r"Set & Method & Inst. & KM-v2 viol. inst. & KM-v2 viol. mass (mean) & Posterior viol. inst. & Utility / step & Refusal share & Utility ratio (KM2/KM1) \\"),
             r"\midrule"]
        prev = None
        for r in rows:
            if r["set"] not in ("V25", "NEW", "ALL"):
                continue
            if prev and r["set"] != prev:
                L.append(r"\midrule")
            prev = r["set"]
            L.append(f"{r['set']} & {r['method']} & {r['n']} & {r['km2_inst']} & {f3(r['km2_mass_mean'])} & {r['p_inst']} & "
                     f"{f3(r['U_mean'])} & {f3(r['X_mean'])} & {f3(r['util_ratio_vs_KM1_mean'])} \\\\")
        L += [r"\bottomrule", r"\end{tabular}",
              r"\vspace{2pt}\parbox{\linewidth}{\scriptsize " + T(
                  "注：V25 为 v25 开发实例 50 个，NEW 为独立开发种子 680000–680199；构造例（COMP、CONS）见 CSV。KM-v1 方法的 KM-v1 审计全部为 0，其 KM-v2 违规全部落在 KM-v1 审计盲区内。",
                  "Note: V25 are the 50 v25 development instances; NEW are the independent development seeds 680000--680199; constructed cases (COMP, CONS) are in the CSV. The KM-v1 audit of the KM-v1 methods is 0 throughout, so all their KM-v2 violations fall in the blind spot of the KM-v1 audit.") + "}",
              r"\end{table}"]
        (OUT / f"dev_four_methods_{lang}.tex").write_text("% 生成：export_dev.py（草稿，未写入论文）\n" + "\n".join(L) + "\n")
    for r in rows:
        print(f"{r['set']:4s} {r['method']} n={r['n']:3d} km2_inst={r['km2_inst']:3d} km2_mass={f3(r['km2_mass_mean'])}"
              f"/{f3(r['km2_mass_max'])} p_inst={r['p_inst']} U={f3(r['U_mean'])} X={f3(r['X_mean'])} "
              f"ratio={f3(r['util_ratio_vs_KM1_mean'])}/{f3(r['util_ratio_vs_KM1_min'])} S4={r['S4_v2']} S5={r['S5_v2']}")


if __name__ == "__main__":
    main()
