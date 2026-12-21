"""Locate the round-3 multi-round risk transfer on v33 C1-decoupled (A1-J: asset guess -0.112, privacy guess
+0.019 vs CG-C).  Read-only use of the v33 instance (see v33_compat.load_moot).  Output: results/v33_transfer_diag.json
  - every A1-J decision: step, requester, information-set history, a* vs replacement, per-step side risks
    (Ē_K, Ē_P of a* and of the replacement: the local Pareto guard), and whether CG-C reaches the same infoset;
  - privacy and asset guess per step t (worst view, as near_certainty.unit_metrics) for both runs;
  - final information sets of the privacy view with the largest contribution differences."""
import json
from collections import defaultdict
from fractions import Fraction as F

from common import CG, A, FA, HERE
import r2_methods as M
import v33_compat as VC
import near_certainty as NC


def run(inst, kind):
    cfg = M.cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)
    log = []
    orig = M.stage2

    def spy(ctx_, G, ti, cfg_, best, kind_, st_, mode="fast"):
        alt = orig(ctx_, G, ti, cfg_, best, kind_, st_, mode)
        row = {"t": len(next(iter(G))[1]), "requester": ctx_.I.types[ti][0], "mass": str(sum(G.values())),
               "astar": best[0], "replaced": alt is not None,
               "hist": sorted({repr(tuple((r, o) for r, o in h if r == ctx_.I.types[ti][0])) for (_, h) in G})[:3]}
        if best[0] != "X" and best[3] != 0:
            L = M.option_lp(ctx_, G, ti, cfg_, best[1])
            L["_base"] = ctx_.I.agg(G)
            ku, pu = M.k_units(ctx_, L), M.p_units(ctx_, L)
            MG = sum(L["_base"].values())
            for u in ku + pu:
                u["MG"] = MG
            sides = {}
            for nm, us in (("K", ku), ("P", pu)):
                if us:
                    cs, const = M.side_coefs(us)
                    sides[nm] = (us, cs, const)
            for lab, mech in (("astar", best[4]), ("chosen", (alt or best)[4])):
                x = M.x_of(L, mech)
                for nm, (us, cs, const) in sides.items():
                    row[f"E{nm}_{lab}"] = str(M.exact_side(L, us, cs, const, x))
        log.append(row)
        return alt
    if kind:
        M.stage2 = spy
    try:
        with CG.using(CG.MAIN, CG.Stats()):
            trees, recs = FA.build_rec(ctx, inst.seq, cfg, M.make_chooser(ctx, cfg, kind, st, "fast"), FA.FStats())
    finally:
        M.stage2 = orig
    return trees, log


def guesses_by_step(inst, trees):
    I = inst.I
    out = []
    tp = NC.target_partition(inst)
    for t in range(1, len(trees)):
        tree = trees[t]
        s_by_view = {}
        for c in I.views_prob:
            gr = defaultdict(dict)
            for nd, w in tree.items():
                if w:
                    gr[I.key(c, nd)][nd] = w
            s_by_view[str(c)] = float(sum(sum(I.agg(g).values()) * NC.map_of(I.agg(g), I.sec) for g in gr.values()))
        t_by_view = {}
        for c in I.views_comb:
            gr = defaultdict(dict)
            for nd, w in tree.items():
                if w:
                    gr[NC.km2_key(I, c, nd)][nd] = w
            t_by_view[str(c)] = {tid: float(sum(sum(I.agg(g).values()) * NC.map_of(I.agg(g), part)
                                                 for g in gr.values())) for tid, part in tp.items()}
        out.append({"t": t, "privacy_guess_by_view": s_by_view, "asset_guess_by_view": t_by_view})
    return out


def final_privacy_contrib(inst, trees, view):
    I = inst.I
    gr = defaultdict(dict)
    for nd, w in trees[-1].items():
        if w:
            gr[I.key(view, nd)][nd] = w
    return {repr(k[1]): (float(sum(I.agg(g).values())), float(NC.map_of(I.agg(g), I.sec))) for k, g in gr.items()}


def main():
    MC, commit, sha = VC.load_moot()
    inst = MC.instance("C1", decouple=True)
    tc, _ = run(inst, None)
    tj, logj = run(inst, "A1J")
    gc, gj = guesses_by_step(inst, tc), guesses_by_step(inst, tj)
    I = inst.I
    worst = max(I.views_prob, key=lambda c: gj[-1]["privacy_guess_by_view"][str(c)] - gc[-1]["privacy_guess_by_view"][str(c)])
    fc, fj = final_privacy_contrib(inst, tc, worst), final_privacy_contrib(inst, tj, worst)
    keys = set(fc) | set(fj)
    diffs = sorted(({"history_of_view": k, "cgc_mass": fc.get(k, (0, 0))[0], "cgc_map": fc.get(k, (0, 0))[1],
                     "a1j_mass": fj.get(k, (0, 0))[0], "a1j_map": fj.get(k, (0, 0))[1],
                     "contrib_diff": fj.get(k, (0, 0))[0] * fj.get(k, (0, 0))[1] - fc.get(k, (0, 0))[0] * fc.get(k, (0, 0))[1]}
                    for k in keys), key=lambda d: -abs(d["contrib_diff"]))
    out = {"v33_commit": commit, "case": "C1-decoupled", "requests": [list(map(str, I.types[ti])) for ti in inst.seq],
           "a1j_decisions": logj, "guess_by_step_cgc": gc, "guess_by_step_a1j": gj, "worst_privacy_view": str(worst),
           "final_infosets_largest_diff": diffs[:12]}
    (HERE / "results" / "v33_transfer_diag.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: out[k] for k in ("worst_privacy_view",)}), flush=True)
    for d in logj:
        print(d)
    for a, b in zip(gc, gj):
        print(a["t"], "P", a["privacy_guess_by_view"], b["privacy_guess_by_view"])
    for d in diffs[:8]:
        print(d)


if __name__ == "__main__":
    main()
