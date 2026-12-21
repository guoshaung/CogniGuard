"""Round-3 correctness audit of the fast second stage (A1-J, A1-K, A1-Jmax) on one registered instance per stratum.
At every decision of the method's own run: (1) the replacement (if any) is jointly certified and keeps utility
>= U* exactly (asserted inside stage2); (2) the stage-2 objective of the channel finally chosen is compared with the
EXACT stage-2 optimum (full rational simplex on the same LP); (3) with FAULT injection the float solution is
corrupted and the fallback path is exercised.  Usage: python a1j_audit.py KIND [fault]"""
import json, sys, time
from collections import Counter, defaultdict
from fractions import Fraction as F
from common import CG, A, FA, HERE
import gen32, r2_methods as M
import numpy as np

KIND = sys.argv[1]
FAULTMODE = len(sys.argv) > 2
orig = M.stage2
rec = Counter()
gaps = []


AUDIT_CAP_S = 300.0      # exact-audit CPU per instance; decisions beyond it are counted as "not audited"
inst_t = {"t": 0.0}


def audited(ctx, G, ti, cfg, best, kind, st, mode="fast"):
    alt = orig(ctx, G, ti, cfg, best, kind, st, mode)
    if inst_t["t"] > AUDIT_CAP_S:
        rec["not_audited_time_cap"] += 1
        return alt
    t0 = time.process_time()
    try:
        return _audit(ctx, G, ti, cfg, best, kind, st, alt)
    finally:
        inst_t["t"] += time.process_time() - t0


def _audit(ctx, G, ti, cfg, best, kind, st, alt):
    if best[0] == "X" or best[3] == 0:
        return alt
    L = M.option_lp(ctx, G, ti, cfg, best[1])
    L["_base"] = ctx.I.agg(G)
    if not M.in_option(L, best[4]):
        return alt
    ax = M.x_of(L, best[4])
    Ustar = sum((L["c"][j] * ax[j] for j in range(L["n"])), F(0))
    blocks, guards, lb, info = M.build_problem(ctx, L, kind, ax)
    if not blocks:
        return alt
    zmax = info.get("zmax")

    def obj_of(x):
        if not zmax:
            return M.objective(blocks, x)
        kidx, kconst, pidx, pconst = zmax
        v = [c + sum((a * max(M.dot(r, x) for r in blocks[k][1]) for k, a in idx), F(0))
             for idx, c in ((kidx, kconst), (pidx, pconst)) if idx]
        return max(v) if v else F(0)
    xe = M.exact_restricted(L, blocks, guards, Ustar, range(L["n"]), zmax)
    rec["decisions_audited"] += 1
    if xe is None:
        rec["exact_infeasible"] += 1
        return alt
    oe = obj_of(xe)
    chosen = alt[4] if alt is not None else best[4]
    oc = obj_of(M.x_of(L, chosen))
    if alt is not None:
        rec["replaced"] += 1
        assert alt[3] >= best[3]
    if oc == oe:
        rec["chosen_exactly_optimal"] += 1
    elif oc > oe:
        rec["chosen_suboptimal"] += 1
        gaps.append(float(oc - oe) / max(float(oe), 1e-12))
    else:
        rec["chosen_below_exact?"] += 1
    return alt


M.stage2 = audited
if FAULTMODE:
    rng = np.random.default_rng(20261222)
    M.FAULT = lambda x: np.clip(x + rng.normal(0, 1e-3, size=x.shape), 0, None)
out = {}
c0 = time.process_time()
ORDER = ["O3", "P3", "K1", "L1", "L1s", "NU", "REV", "W", "LATE", "CTRL", "P5", "P5L"]   # small first
names = [s_[0] for s_ in gen32.STRATA]
for name in ORDER:
    j = names.index(name)
    inst_t["t"] = 0.0
    if FAULTMODE:
        inst_t["t"] = AUDIT_CAP_S + 1          # fault run: exercise the fallback path only, no exact audit
    inst = gen32.make(j, 0)
    trees, st = M.run_stage2(inst, KIND, "fast")
    out[gen32.STRATA[j][0]] = {k: (float(v) if isinstance(v, (int, float)) else v) for k, v in st.items()}
    print(gen32.STRATA[j][0], dict(rec), round(time.process_time() - c0), flush=True)
res = {"kind": KIND, "fault": FAULTMODE, "audit": dict(rec), "rel_gaps": gaps, "stage2_stats": out,
       "cpu_s": time.process_time() - c0}
(HERE / "results" / f"a1_audit_{KIND}{'_fault' if FAULTMODE else ''}.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res["audit"]), "gaps", gaps[:10])
