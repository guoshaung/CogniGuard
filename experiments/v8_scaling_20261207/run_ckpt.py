"""Resumable runner for the frozen E-K1 code (DEVIATIONS_SCALE D6).  Calls ek1._run unchanged, one seed at a time,
and appends every finished seed to a JSONL checkpoint, so a run that the environment stops loses only the seeds
that were in flight.  Seeds already in the checkpoint are skipped on restart.

    python3 run_ckpt.py <worktree at d9b47bb> <N> <seed_start> <seed_end_exclusive> <ckpt.jsonl> [procs]
merge:  python3 run_ckpt.py merge <out_raw.json.gz> <N> <seed_start> <seed_end_exclusive> <ckpt1.jsonl> ...
        (refuses to write unless every seed in the range is present exactly once)
"""
import gzip
import importlib
import json
import sys
import time
from multiprocessing import Pool

DEFAULT = lambda o: o.item() if hasattr(o, "item") else str(o)  # same conversion as the frozen ek1.main
EK1 = None


def work(args):
    return args[0], EK1._run(args)


def load(paths):
    done = {}
    for p in paths:
        try:
            with open(p) as h:
                for line in h:
                    if line.endswith("\n"):  # a line cut off by a kill is ignored and its seed rerun
                        d = json.loads(line)
                        done.setdefault(d["seed"], d["row"])
        except FileNotFoundError:
            pass
    return done


def main():
    global EK1
    if sys.argv[1] == "merge":
        out, N, a, b = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
        done = load(sys.argv[6:])
        missing = [s for s in range(a, b) if s not in done]
        if missing:
            sys.exit(f"missing {len(missing)} seeds, e.g. {missing[:5]}; nothing written")
        rows = [done[s] for s in range(a, b) if done[s]]
        with gzip.open(out, "wt") as h:
            json.dump(rows, h)
        print(json.dumps({"N": N, "seeds": [a, b], "instances": len(rows),
                          "errors": sum("error" in r for r in rows)}))
        return
    wt, N, a, b, ckpt = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    procs = int(sys.argv[6]) if len(sys.argv) > 6 else 4
    sys.path.insert(0, wt)
    EK1 = importlib.import_module("experiments.v6.ek1.ek1")
    done = load([ckpt])
    todo = [(s, N) for s in range(a, b) if s not in done]
    t0 = time.time()
    with open(ckpt, "a") as h, Pool(procs) as pool:
        for seed, row in pool.imap_unordered(work, todo, chunksize=1):
            h.write(json.dumps({"seed": seed, "row": row, "t": round(time.time() - t0, 1)}, default=DEFAULT) + "\n")
            h.flush()
    print(json.dumps({"N": N, "seeds": [a, b], "ran": len(todo), "wall_s": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
