"""Driver for profile_ek1_seed.py (DEVIATIONS_SCALE D10): the first 8 valid instances per N in seed order, one process
per instance, at most <procs> at a time; (N, seed, mode) triples already in the output are skipped, so a stopped
command can be continued.  The valid seeds are read from the raw result file of the formal run of the same N
(every row there is a valid instance of the same deterministic generator).

    python3 profile_pool.py <worktree at d9b47bb> <mode> <out.jsonl> <procs> <N> [<N> ...]
"""
import gzip
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(wt, mode, out, procs, ns):
    done = set()
    if Path(out).exists():
        for line in open(out):
            if line.endswith("\n"):
                d = json.loads(line)
                done.add((d["N"], d["seed"], d["mode"]))
    jobs = []
    for N in sorted(ns, reverse=True):  # larger N first, so the long jobs start early
        with gzip.open(f"{wt}/experiments/v6/ek1/results/ek1_main_N{N}_raw.json.gz", "rt") as h:
            rows = json.load(h)
        seeds = sorted(r["seed"] for r in rows if "error" not in r)[:8]
        jobs += [(N, s) for s in seeds if (N, s, mode) not in done]

    def run(job):
        N, s = job
        return subprocess.call([sys.executable, str(HERE / "profile_ek1_seed.py"), wt, str(N), str(s), mode, out], cwd=wt)

    with ThreadPoolExecutor(procs) as ex:
        codes = list(ex.map(run, jobs))
    print(json.dumps({"mode": mode, "jobs": len(jobs), "nonzero_exit": sum(c != 0 for c in codes)}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), [int(x) for x in sys.argv[5:]])
