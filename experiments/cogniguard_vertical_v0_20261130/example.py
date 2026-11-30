"""One certified complete-text channel with exact posteriors (for the report). The true secret is NOT marked."""
import json
import random
from fractions import Fraction
from pathlib import Path

from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1
from experiments.cogniguard_vertical_v0_20261130 import scen, v0

HERE = Path(__file__).parent


def main(si=0, tau=0.34, e=0, arm="OPD_UNI"):
    inst = scen.scenarios()[si]
    T = inst["T"]
    srng = random.Random(f"v0/seq/{inst['tid']}/{e}")
    seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
    ctx = ma_d1.Ctx(inst, tau, seq)
    trees, exs, dec, _ = ma_d1.build(ctx, arm, inst["x"])
    # first step whose chosen item has >= 2 outputs, at the information set containing the most worlds
    for t in range(ma.H):
        i = ctx.reqs[t]
        for ki, G in ctx.group(trees[t], (i,)).items():
            it = dec[t][ki]
            outs = sorted({o for d in it[4].values() for o in d}, key=repr)
            if len(outs) >= 2:
                xs = list(ma.agg(G))
                Mx = ma_d1.exact_of_item(ctx, it)
                rows = []
                for y in xs:
                    rows.append({"world": T.st.worlds[y][0], **{T.units[j]: str(ma.AB.val(T, j, y)) for j in range(len(T.units))},
                                 "P(text|world)": {v0.render(T, it[2], o, xs): str(Mx[y].get(o, Fraction(0))) for o in outs}})
                post = {}
                for c in ctx.vin(i):
                    for kc, Gc in ctx.group(G, c).items():
                        b = ma_d1.agg_ex(Gc, {nd: Fraction(w) for nd, w in Gc})
                        thr = max(ctx.tau_q, ma_d1.vmax_ex(T, b))
                        for o in outs:
                            g = {y: w * Mx[y].get(o, 0) for y, w in b.items() if Mx[y].get(o, 0) > 0}
                            if g:
                                z = sum(g.values())
                                post.setdefault("/".join(map(str, c)) + f" | cell {kc[0]}", {})[
                                    v0.render(T, it[2], o, xs)] = {"V1": str(ma_d1.vmax_ex(T, g)), "thr": str(thr),
                                                                   "P(text)": str(z / sum(b.values()))}
                res = {"scenario": inst["tid"], "tau": tau, "step": t, "requester": i, "question": scen.TASKS[seq[t]][1],
                       "item": it[0], "unit": T.units[it[2]] if it[2] is not None else None, "channel": rows,
                       "posteriors": post}
                (HERE / "results" / "channel_example.json").write_text(json.dumps(res, indent=1) + "\n")
                print(json.dumps(res, indent=1)[:6000])
                return


if __name__ == "__main__":
    main()
