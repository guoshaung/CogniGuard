"""Single-step check of CG-C-Lite on all registered round-2 instances: along CG-C's own tree, for every information
set and option, solve the option LP exactly (frozen Bland replica) with the CG-C rows and with the Lite rows; record
equal optimal value, equal vertex, and that the Lite vertex satisfies every dropped kappa row (implication check)."""
import json, sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from common import CG, A, FA, HERE
import gen32, r2_methods as M
import exact_bland as EB

def solve(L):
    n = L["n"]
    Aub = [[r.get(j, F(0)) for j in range(n)] for r in L["A_ub"]]
    Aeq = [[r.get(j, F(0)) for j in range(n)] for r in L["A_eq"]]
    return EB.lp_max(L["c"], Aub, [F(0)] * len(Aub), Aeq, [F(1)] * len(Aeq))

out = Counter()
cfg = M.cfg_main()
from fengine import ORDER
for j, i in gen32.run_order(3):
    inst = gen32.make(j, i)
    ctx = A.Ctx(inst)
    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, None, FA.FAST)
        for oi in range(len(ctx.I.types[ti][1])):
            Lc = M.option_lp(ctx, G, ti, cfg, oi)
            with M.lite_rows():
                Ll = M.option_lp(ctx, G, ti, cfg, oi)
            rc, rl = solve(Lc), solve(Ll)
            out["lps"] += 1
            if (rc is None) != (rl is None):
                out["feasibility_differs"] += 1; continue
            if rc is None:
                out["both_infeasible"] += 1; continue
            out["value_equal" if rc[0] == rl[0] else "value_differs"] += 1
            out["vertex_equal" if rc[1] == rl[1] else "vertex_differs"] += 1
            xl = rl[1]
            if all(M.dot(r, xl) <= 0 for r in Lc["A_ub"]):
                out["lite_vertex_satisfies_all_cgc_rows"] += 1
            else:
                out["lite_vertex_violates_a_cgc_row"] += 1
            out["rows_cgc"] += len(Lc["A_ub"]); out["rows_lite"] += len(Ll["A_ub"])
        return min(items, key=lambda it: (-it[3], (ORDER[it[0]], it[1])))
    with CG.using(CG.MAIN, CG.Stats()):
        FA.build_rec(ctx, inst.seq, cfg, chooser, FA.FStats())
    print(gen32.STRATA[j][0], i, dict(out), flush=True)
(HERE / "results" / "verify_lite.json").write_text(json.dumps(dict(out), indent=1))
