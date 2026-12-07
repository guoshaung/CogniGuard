"""One-seed profiler for the frozen E-K1 run (DEVIATIONS_SCALE D10).  Same measurement and the same categories as the
frozen profile_ek1.py (imported, not copied), but one seed per process and one JSON line per seed appended to the
output, so that instances can run on separate cores and a stopped command loses only the seeds in flight.

    python3 profile_ek1_seed.py <worktree at d9b47bb> <N> <seed> <mode> <out.jsonl>
mode: both     cProfile + tracemalloc, as in PREREG_PROFILE
      cprofile cProfile only (time shares; no tracemalloc overhead)
      none     no instrumentation (wall time and the process's peak resident memory only)
Every mode also records ru_maxrss of the process (peak resident set size, includes the interpreter and imports).
"""
import cProfile
import importlib
import json
import pstats
import resource
import sys
import time
import tracemalloc
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profile_ek1 import category  # noqa: E402  (frozen categorisation)


def main(wt, N, seed, mode, out):
    sys.path.insert(0, wt)
    ek1 = importlib.import_module("experiments.v6.ek1.ek1")
    pr = cProfile.Profile() if mode in ("both", "cprofile") else None
    if mode == "both":
        tracemalloc.start()
    t0 = time.perf_counter()
    if pr:
        pr.enable()
    r = ek1._run((seed, N))
    if pr:
        pr.disable()
    wall = time.perf_counter() - t0
    peak = None
    if mode == "both":
        peak = tracemalloc.get_traced_memory()[1] / 2**20
        tracemalloc.stop()
    row = {"N": N, "seed": seed, "mode": mode, "wall_s": wall, "peak_mb": peak,
           "maxrss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
           "valid": bool(r) and "error" not in r}
    if pr:
        cat = defaultdict(float)
        for (f, _, n), (_, _, tt, _, _) in pstats.Stats(pr).stats.items():
            cat[category(f, n)] += tt
        tot = sum(cat.values())
        row["share"] = {k: v / tot for k, v in cat.items()}
        row["self_s"] = dict(cat)
    with open(out, "a") as h:
        h.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5])
