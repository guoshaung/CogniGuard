"""Joint vs per-recipient protection across N (scale-boundary runs), read-only.

Run from paper/v6:  python3 scripts/figs_v9/scale.py
Sources (frozen, read with git show):
  d9b47bb : experiments/v6/ek1/results/ek1_main_N{3,4}_summary.json
  26f8fec : experiments/v8_scaling_20261207/results/ek1_main_N5_summary.json   (cloud run, frozen E-K1 code)
  aed0f0f : experiments/v8_scaling_20261207/results/ek1_main_N6_summary.json   (cloud run, frozen E-K1 code)
  keys    : units, arms.{IMMEDIATE,OPD_UNI}.K2.{diff,ci}, .K1_gap["1"]["2"].{prob_units,comb_units},
            .K4_ratio_vs_k1[m].wall_ms
N = 3, 4 and N = 5 were measured in different runs on different machines, so panel (c) shows ratios within each N
only (each curve is normalised by its own m = 1).  The N = 6 run shared the machine with other jobs
(DEVIATIONS_SCALE D6, D9, D10), so its wall-clock times are not plotted and not written to scale_by_n.json.
Output: figures/zh/v9_scale.pdf and results/scale_by_n.json.
"""
import json
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

SRC = {3: ("d9b47bb", "experiments/v6/ek1/results/ek1_main_N3_summary.json"),
       4: ("d9b47bb", "experiments/v6/ek1/results/ek1_main_N4_summary.json"),
       5: ("26f8fec", "experiments/v8_scaling_20261207/results/ek1_main_N5_summary.json"),
       6: ("aed0f0f", "experiments/v8_scaling_20261207/results/ek1_main_N6_summary.json")}
NO_TIMING = {6}  # measured under concurrent load


def main():
    import matplotlib.pyplot as plt
    D = {n: MF.git_json(c, p) for n, (c, p) in SRC.items()}
    ns = sorted(D)
    out = {"sources": {n: f"{c}:{p}" for n, (c, p) in SRC.items()}, "by_n": {}}
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(6.9, 2.0))
    for arm, lab, col, mk, dx in (("IMMEDIATE", "IMMEDIATE", MF.BLUE, "o", -0.08), ("OPD_UNI", "OPD", MF.NAVY, "o", 0.08)):
        ys = [D[n]["arms"][arm]["K2"]["diff"] for n in ns]
        lo = [D[n]["arms"][arm]["K2"]["ci"][0] for n in ns]
        hi = [D[n]["arms"][arm]["K2"]["ci"][1] for n in ns]
        a.errorbar([n + dx for n in ns], ys, yerr=[[y - l for y, l in zip(ys, lo)], [h - y for y, h in zip(ys, hi)]],
                   fmt=mk, color=col, ms=MF.MS, mfc="white", mew=MF.MEW, lw=0.9, capsize=2, label=lab)
    a.axhline(0, color=MF.INK, lw=0.5)
    a.set_ylim(0, 0.15)
    a.set_ylabel("联合保护的效用代价 $\\Delta U$")
    a.set_title("(a) 逐接收者减联合的效用差（95% 区间）", fontsize=6.6, loc="left")
    a.legend(loc="upper left")
    w = 0.34
    for n in ns:
        g = D[n]["arms"]["IMMEDIATE"]["K1_gap"]["1"]["2"]
        u = D[n]["units"]
        b.bar(n - w / 2, 100 * g["prob_units"] / u, w, color=MF.ORANGE, zorder=2, label="概率违规" if n == ns[0] else None)
        b.bar(n + w / 2, 100 * g["comb_units"] / u, w, color=MF.AQUA, zorder=2, label="组合违规" if n == ns[0] else None)
        out["by_n"][n] = {"instances": D[n]["instances"], "units": u,
                          "K2": {arm: D[n]["arms"][arm]["K2"] for arm in ("IMMEDIATE", "OPD_UNI")},
                          "two_person_gap_units": {arm: D[n]["arms"][arm]["K1_gap"]["1"]["2"] for arm in ("IMMEDIATE", "OPD_UNI")},
                          "wall_ratio": None if n in NO_TIMING else
                          {arm: {m: v["wall_ms"] for m, v in D[n]["arms"][arm]["K4_ratio_vs_k1"].items()}
                           for arm in ("IMMEDIATE", "OPD_UNI")},
                          "lp_solves_median": {arm: {m: v["lp_solves"] for m, v in D[n]["arms"][arm]["K4"].items()}
                                               for arm in ("IMMEDIATE", "OPD_UNI")},
                          "n_views": {m: v["n_views"] for m, v in D[n]["arms"]["IMMEDIATE"]["K4"].items()},
                          "utility": {arm: D[n]["arms"][arm]["utility_mean"] for arm in ("IMMEDIATE", "OPD_UNI")}}
    b.set_ylim(0, 118)
    b.set_yticks(range(0, 101, 20))
    b.set_ylabel("评测对比例（%）")
    b.set_title("(b) 只保护单人时二人视图上的违规", fontsize=6.6, loc="left")
    b.legend(loc="upper center", ncol=2)
    cols = {3: MF.AQUA, 4: MF.ORANGE, 5: MF.BLUE, 6: MF.VIOLET}
    timed = [n for n in ns if n not in NO_TIMING]
    for n in timed:
        for arm, ls, mk in (("IMMEDIATE", "-", "o"), ("OPD_UNI", "--", "o")):
            r = D[n]["arms"][arm]["K4_ratio_vs_k1"]
            ms = list(range(1, n + 1))
            c.plot(ms, [r[str(m)]["wall_ms"] for m in ms], ls, color=cols[n], marker=mk, ms=MF.MS, mfc="white", mew=MF.MEW,
                   lw=1.0, label=f"$N$={n}" if arm == "IMMEDIATE" else None)
    c.plot([], [], "--", color=MF.MUTED, lw=1.0, label="虚线：OPD")
    c.set_xlabel("受保护视图的最大规模 $m$")
    c.set_ylabel("墙钟时间（相对 $m$=1）")
    c.set_xticks(range(1, max(timed) + 1))
    c.set_title("(c) 计算开销（$N$=3–5）", fontsize=6.6, loc="left")
    c.legend(loc="upper left", fontsize=MF.LEGEND - 0.2)
    for ax in (a, b):
        ax.set_xticks(ns, [f"$N$={n}" for n in ns])
    for ax in (a, b, c):
        MF.style(ax)
    fig.tight_layout(w_pad=1.0)
    MF.save(fig, "v9_scale")
    (V6 / "results" / "scale_by_n.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
