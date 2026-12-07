"""Profiling wrapper for the frozen E-K1 run (PREREG_PROFILE).  Does not modify the frozen code.

Run inside a worktree checked out at d9b47bb:
    python3 <this file> <worktree> <out.json>
For N in 3..6 it profiles the first 8 valid instances among seeds 410000.. (in seed order) with cProfile and
tracemalloc, attributing self time (tottime) to categories by (file, function name).
"""
import cProfile
import importlib
import json
import pstats
import sys
import time
import tracemalloc
from collections import defaultdict
from pathlib import Path

CATS = [
    ("实例生成", lambda f, n: f.endswith("md.py") and n == "make"),
    ("LP 求解", lambda f, n: (n == "lp" and ("ma.py" in f or "ma_d1.py" in f or "md.py" in f)) or "scipy" in f),
    ("精确有理数认证", lambda f, n: n in ("certify", "det_exact", "vmax_ex", "exact_row", "agg_ex") or f.endswith("fractions.py")),
    ("联盟枚举与按视图分组", lambda f, n: n in ("group", "vin", "key", "holdings", "comb_ok", "constraint_beliefs",
                                                 "groups_for", "restrict")),
    ("联合状态（历史树）展开", lambda f, n: n in ("build", "apply", "extend", "menu", "menu_cert", "agg")),
    ("精确审计", lambda f, n: n in ("audit_exact", "audit", "comb_by_size", "true_utility_exact")),
]


def category(f, n):
    for name, pred in CATS:
        if pred(f, n):
            return name
    return "其余"


def main(wt, out):
    sys.path.insert(0, wt)
    ek1 = importlib.import_module("experiments.v6.ek1.ek1")
    md = importlib.import_module("experiments.cogniguard_dual_followup_20261130.md")
    res = {}
    for N in (3, 4, 5, 6):
        rows = []
        seed = 410000
        while len(rows) < 8 and seed < 410400:
            inst = md.make(seed, N, N)
            if not inst:
                seed += 1
                continue
            pr = cProfile.Profile()
            tracemalloc.start()
            t0 = time.perf_counter()
            pr.enable()
            r = ek1._run((seed, N))
            pr.disable()
            wall = time.perf_counter() - t0
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            st = pstats.Stats(pr)
            cat = defaultdict(float)
            for (f, _, n), (_, _, tt, _, _) in st.stats.items():
                cat[category(f, n)] += tt
            tot = sum(cat.values())
            rows.append({"seed": seed, "wall_s": wall, "peak_mb": peak / 2**20, "valid": bool(r) and "error" not in r,
                         "share": {k: v / tot for k, v in cat.items()}, "self_s": dict(cat)})
            seed += 1
        res[N] = rows
        agg = defaultdict(float)
        for r in rows:
            for k, v in r["self_s"].items():
                agg[k] += v
        tot = sum(agg.values())
        print(N, "wall median %.1fs" % sorted(r["wall_s"] for r in rows)[len(rows) // 2],
              {k: round(v / tot, 3) for k, v in sorted(agg.items(), key=lambda x: -x[1])})
    Path(out).write_text(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
