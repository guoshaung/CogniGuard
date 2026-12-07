"""Per-N variant of profile_ek1.py (DEVIATIONS_SCALE D3): same instance rule, same categories (imported from the
frozen profile_ek1.py), one N per process so that a 2-hour limit cannot lose completed sizes.

    python3 profile_ek1_n.py <worktree at d9b47bb> <N> <out.json>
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profile_ek1 import category  # noqa: E402  (frozen categorisation)


def main(wt, N, out):
    sys.path.insert(0, wt)
    ek1 = importlib.import_module("experiments.v6.ek1.ek1")
    md = importlib.import_module("experiments.cogniguard_dual_followup_20261130.md")
    rows, skipped, seed = [], [], 410000
    while len(rows) < 8 and seed < 410400:
        if not md.make(seed, N, N):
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
        cat = defaultdict(float)
        for (f, _, n), (_, _, tt, _, _) in pstats.Stats(pr).stats.items():
            cat[category(f, n)] += tt
        tot = sum(cat.values())
        row = {"seed": seed, "wall_s": wall, "peak_mb": peak / 2**20, "valid": bool(r) and "error" not in r,
               "share": {k: v / tot for k, v in cat.items()}, "self_s": dict(cat)}
        # DEVIATIONS_SCALE D7: PREREG_PROFILE asks for the first 8 valid instances; a seed whose instance has no
        # eligible threshold (ek1._run returns nothing) is recorded under "skipped" and does not count toward the 8.
        (rows if row["valid"] else skipped).append(row)
        Path(out).write_text(json.dumps({"N": N, "rows": rows, "skipped": skipped}, indent=1, ensure_ascii=False))
        seed += 1
    agg = defaultdict(float)
    for r in rows:
        for k, v in r["self_s"].items():
            agg[k] += v
    tot = sum(agg.values())
    print(N, "n", len(rows), {k: round(v / tot, 3) for k, v in sorted(agg.items(), key=lambda x: -x[1])})


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3])
