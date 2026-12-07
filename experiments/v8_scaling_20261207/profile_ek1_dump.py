"""Post hoc companion to profile_ek1_seed.py (DEVIATIONS_SCALE D11): cProfile only, and the full pstats table is
saved, so that the uncategorised self time and the cumulative time of the top-level phases can be examined.
Not part of PREREG_PROFILE; anything derived from these files is reported as post hoc description.

    python3 profile_ek1_dump.py <worktree at d9b47bb> <N> <seed> <out_dir>
Writes <out_dir>/N<N>_<seed>.pstats and appends one line to <out_dir>/runs.jsonl (wall time, ru_maxrss, validity).
Start it from a small parent process (a shell): ru_maxrss is inherited from the parent across exec.
"""
import cProfile
import importlib
import json
import resource
import sys
import time


def main(wt, N, seed, out_dir):
    sys.path.insert(0, wt)
    ek1 = importlib.import_module("experiments.v6.ek1.ek1")
    rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    pr = cProfile.Profile()
    t0 = time.perf_counter()
    pr.enable()
    r = ek1._run((seed, N))
    pr.disable()
    wall = time.perf_counter() - t0
    pr.dump_stats(f"{out_dir}/N{N}_{seed}.pstats")
    with open(f"{out_dir}/runs.jsonl", "a") as h:
        h.write(json.dumps({"N": N, "seed": seed, "wall_s": wall, "maxrss_before_mb": rss0,
                            "maxrss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                            "valid": bool(r) and "error" not in r}) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
