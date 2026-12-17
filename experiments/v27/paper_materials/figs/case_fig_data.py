"""贯穿案例 680069 的绘图数据导出（只读 experiments/v27/cases/results/case_680069.json；只用标准库）。

输出到 figs/data/：
  fig1_timeline.csv   视图 {A} 沿"提示 = lower_edge → 降级回答"分支的认知支撑随步变化（J1|IMM 与 J2|IMM 两行）
  fig2_channel.csv    第 2 步信息集 G（J1 中 A 收到 lower_edge 提示后的 8 个世界）上 nfail1 的降级概率：
                      KM-v1 所选信道 vs 同一信息集上 KM-v2 菜单的反事实所选信道
  fig3_sets.json      内容相容集 Γ 与实际分支支撑（决策型泄露的嵌套集合）
  case_numbers.json   叙述中引用的全部数字（精确分数字符串），便于核对
运行：python3 -B experiments/v27/paper_materials/figs/case_fig_data.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
import json  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "cases" / "results" / "case_680069.json"
OUT = HERE / "data"
DEG = "('D', 'nfail1', 0)"


def main():
    d = json.loads(SRC.read_text())
    W = d["worlds"]
    OUT.mkdir(parents=True, exist_ok=True)

    # ---------------- fig 1: support of view {A} along the hint=lower_edge -> degrade branch
    rows = []
    for meth in ("J1|IMM", "J2|IMM"):
        for step, st in enumerate(d["km2_holdings"][meth]):
            # step k = state after k executed requests (0 = prior)
            want = [[], ["R:hintA='lower_edge'"], ["R:hintA='lower_edge'"],
                    ["R:hintA='lower_edge'", "D:nfail1=0"], ["R:hintA='lower_edge'", "D:nfail1=0"]][step]
            br = next(b for b in st["(0,)"] if [o for _, o in b["obs"]] == want)
            rows.append({"method": meth, "after_step": step, "branch_obs": " | ".join(o for _, o in br["obs"]) or "(none)",
                         "branch_mass": br["mass"], "support_size": len(br["support"]),
                         "support": " ".join(map(str, br["support"])), "V1": br["V1"],
                         "reconstructed": " ".join(br["rec"]), "new": " ".join(br["new"])})
    with open(OUT / "fig1_timeline.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # ---------------- fig 2: channel on the t=2 information set G
    blk = d["J1_blocked_by_KM2"][0]
    ch1, ch2 = blk["J1_choice"]["channel"], blk["cf_v2_choice"]["channel"]
    G = sorted(int(k) for k in ch1)
    rows2 = []
    for y in G:
        c = W[str(y)]["components"]
        rows2.append({"world": y, "th1": c["th"][0], "th2": c["th"][1], "xT": c["xT"], "S": W[str(y)]["S"],
                      "nfail1": W[str(y)]["units"]["nfail1"]["val"],
                      "p_degrade_KM1": ch1[str(y)].get(DEG, "0"), "p_degrade_KM2cf": ch2[str(y)].get(DEG, "0")})
    with open(OUT / "fig2_channel.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows2[0]))
        w.writeheader()
        w.writerows(rows2)

    # posterior on the degrade branch (uniform prior inside G)
    def post(key):
        m = {r["world"]: F(r[key]) for r in rows2}
        s1 = sum(v for y, v in m.items() if W[str(y)]["S"] == 1)
        return str(s1 / sum(m.values())), [y for y, v in m.items() if v > 0]

    p1, supp1 = post("p_degrade_KM1")
    p2, supp2 = post("p_degrade_KM2cf")

    # ---------------- fig 3: content-compatible set vs actual branch support
    gamma = [y for y in G if W[str(y)]["units"]["nfail1"]["cls"] == 0]
    sets = {"G": G, "Gamma_content_compatible": gamma, "support_KM1_degrade": supp1, "support_KM2cf_degrade": supp2,
            "th_on_support_KM1": sorted({tuple(W[str(y)]["components"]["th"]) for y in supp1}),
            "th_on_support_KM2cf": sorted({tuple(W[str(y)]["components"]["th"]) for y in supp2}),
            "pinned_targets_KM1": blk["why"]["new_targets"], "view": blk["why"]["view"]}
    (OUT / "fig3_sets.json").write_text(json.dumps(sets, ensure_ascii=False, indent=1))

    # ---------------- numbers used in the narrative
    R = d["runs"]
    nums = {"n_worlds": d["n_worlds"], "H": d["H"], "tau": d["tau"], "beta": d["beta"],
            "P_S1": str(sum(F(W[k]["prior"]) for k in W if W[k]["S"] == 1)),
            "infoset_G_mass": blk["mass"], "J1_value_G": blk["J1_choice"]["value"],
            "KM2cf_value_G": blk["cf_v2_choice"]["value"], "cf_cost_in_G": blk["cf_cost_in_infoset"],
            "cf_cost_weighted_G": blk["cf_cost_weighted"],
            "second_infoset_mass": d["J1_blocked_by_KM2"][1]["mass"],
            "cf_cost_weighted_G2": d["J1_blocked_by_KM2"][1]["cf_cost_weighted"],
            "posterior_degrade_KM1": p1, "posterior_degrade_KM2cf": p2,
            "runs": {k: {x: R[k][x] for x in ("U", "rates", "km1_mass", "km2_mass", "blind_mass", "p_viol")}
                     for k in R},
            "U_diff_J1_minus_J2": str(F(R["J1|IMM"]["U"]) - F(R["J2|IMM"]["U"])),
            "same_tree": d["same_tree"]}
    (OUT / "case_numbers.json").write_text(json.dumps(nums, ensure_ascii=False, indent=1))
    print("wrote", *(p.name for p in sorted(OUT.iterdir())))
    print("posterior on degrade branch: KM1", p1, "KM2cf", p2, "| U diff", nums["U_diff_J1_minus_J2"])


if __name__ == "__main__":
    main()
