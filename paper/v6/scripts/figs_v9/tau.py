"""Threshold sensitivity on the inferential side (X-P-TAU), read-only.

Run from paper/v6:  python3 scripts/figs_v9/tau.py
Source (read with git show; set SRC to the commit that archives the summary):
  experiments/v8_xp_tau_20261208/results/xp_tau_summary.json   written by summ_tau.py
  keys: by_tau[tau].{pairs, groups[g].{utility, prob_pairs_any}}; tau = 0.34 and 0.5 come from the frozen X-P run
        (5415afb), the other thresholds from the X-P-TAU run.
The set of eligible evaluation pairs differs across thresholds (an instance enters a threshold only if every view's
initial maximum posterior is below it).  Panel (a) uses each threshold's own pairs (count under each tick).  Panel (b)
uses common[...]: the instances eligible at every threshold of the grid, so its curves compare the same instances
(PREREG_XPTAU T3: "all_thresholds", or "thresholds_ge_0.34" when the former is empty).
Layout check before the run is archived:  python3 scripts/figs_v9/tau.py <local summary.json>  (writes v9_tau_test).
Output: figures/zh/v9_tau.pdf and results/tau_sensitivity.json.
"""
import json
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

SRC = ("5f2a5a7", "experiments/v8_xp_tau_20261208/results/xp_tau_summary.json")
SPEC = [("CG_IMM", "CogniGuard（IMMEDIATE）", MF.BLUE, "D", "-"), ("CG_OPD", "CogniGuard（OPD）", MF.AQUA, "o", "-"),
        ("SA", "可模拟审计", MF.ORANGE, "s", "-"), ("STATELESS", "无状态护栏", MF.GRAY, "^", "-"),
        ("OCELOT_ME_S@1.0", "OCELOT 计费代理（共用，1 bit）", MF.VIOLET, "v", "--")]


def main():
    import matplotlib.pyplot as plt
    test = len(sys.argv) > 1
    if test:
        D = json.load(open(sys.argv[1]))
    else:
        assert SRC[0], "set SRC to the commit that archives the X-P-TAU summary"
        D = MF.git_json(*SRC)
    taus = sorted(D["by_tau"], key=float)
    xs = list(range(len(taus)))   # thresholds as equally spaced categories: 0.34 and 0.4 would otherwise collide
    pos = dict(zip(taus, xs))
    out = {"source": "local test file" if test else f"{SRC[0]}:{SRC[1]}", "taus": taus,
           "pairs": {t: D["by_tau"][t]["pairs"] for t in taus}, "groups": {}}
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.9, 2.15))
    for g, lab, col, mk, ls in SPEC:
        pts = [(x, D["by_tau"][t]) for x, t in zip(xs, taus) if g in D["by_tau"][t]["groups"]]
        if not pts:
            continue
        v = [100 * s["groups"][g]["prob_pairs_any"] / s["pairs"] for _, s in pts]
        u = [s["groups"][g]["utility"] for _, s in pts]
        kw = dict(color=col, marker=mk, ls=ls, ms=3.0, mfc="white", mew=0.8, lw=1.0)
        a.plot([x for x, _ in pts], v, label=lab, **kw)
        out["groups"][g] = {"taus": [t for t in taus if g in D["by_tau"][t]["groups"]],
                            "prob_pairs_any": [s["groups"][g]["prob_pairs_any"] for _, s in pts],
                            "comb_pairs_any": [s["groups"][g]["comb_pairs_any"] for _, s in pts], "utility": u}
    com = D["common"]["all_thresholds"]
    if not com["instances"]:
        com = D["common"]["thresholds_ge_0.34"]
    for g, lab, col, mk, ls in SPEC:
        ts = [t for t in com["thresholds"] if g in com["utility"][t]]
        if ts:
            b.plot([pos[t] for t in ts], [com["utility"][t][g] for t in ts], color=col, marker=mk, ls=ls, ms=3.0,
                   mfc="white", mew=0.8, lw=1.0)
    out["common"] = com
    a.set_ylabel("存在越阈分支的评测对（%）")
    a.set_ylim(-4, 104)
    a.set_title("(a) 全部视图上的概率违规", fontsize=6.6, loc="left")
    b.set_ylabel("每步平均效用")
    b.set_title(f"(b) 效用（在这些阈值下都合格的 {com['instances']} 个实例）", fontsize=6.6, loc="left")
    a.set_xticks(xs, [f"{float(t):g}\n$n$={D['by_tau'][t]['pairs']}" for t in taus])
    a.set_xlabel("阈值 $\\tau$（下方为评测对数）")
    b.set_xticks([pos[t] for t in com["thresholds"]], [f"{float(t):g}" for t in com["thresholds"]])
    b.set_xlabel("阈值 $\\tau$")
    for ax in (a, b):
        MF.style(ax)
    fig.legend(*a.get_legend_handles_labels(), loc="upper center", ncol=5, fontsize=6.0, frameon=False,
               bbox_to_anchor=(0.5, 1.07))
    fig.tight_layout(w_pad=1.2)
    MF.save(fig, "v9_tau_test" if test else "v9_tau")
    if not test:
        (V6 / "results" / "tau_sensitivity.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
