"""Resumable runner for the frozen X-P code (commit 5415afb), any N.  Calls xp.run unchanged, one seed at a time,
with the same error handling as the frozen xp._run, and appends every finished seed to a JSONL checkpoint.

    python3 xp_ckpt.py <worktree at 5415afb> <N> <seed_start> <seed_end_exclusive> <ckpt.jsonl> <procs> [groups,comma]
merge:  python3 xp_ckpt.py merge <out_raw.json.gz> <seed_start> <seed_end_exclusive> <ckpt1.jsonl> ...
"""
import gzip
import importlib
import json
import sys
import time
import traceback
from multiprocessing import Pool

DEFAULT = lambda o: o.item() if hasattr(o, "item") else str(o)  # same conversion as the frozen xp.main
XP, ONLY = None, None


def work(args):
    seed, N = args
    try:
        return seed, XP.run(seed, N, ONLY)
    except Exception as e:  # recorded, never silently dropped (same as xp._run)
        return seed, {"seed": seed, "N": N, "error": repr(e), "tb": traceback.format_exc()}


def load(paths):
    done = {}
    for p in paths:
        try:
            with open(p) as h:
                for line in h:
                    if line.endswith("\n"):
                        d = json.loads(line)
                        done.setdefault(d["seed"], d["row"])
        except FileNotFoundError:
            pass
    return done


def main():
    global XP, ONLY
    if sys.argv[1] == "merge":
        out, a, b = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
        done = load(sys.argv[5:])
        missing = [s for s in range(a, b) if s not in done]
        if missing:
            sys.exit(f"missing {len(missing)} seeds, e.g. {missing[:5]}; nothing written")
        rows = [done[s] for s in range(a, b) if done[s]]
        with gzip.open(out, "wt") as h:
            json.dump(rows, h)
        print(json.dumps({"seeds": [a, b], "instances": len(rows), "errors": sum("error" in r for r in rows)}))
        return
    wt, N, a, b, ckpt, procs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], int(sys.argv[6])
    ONLY = sys.argv[7].split(",") if len(sys.argv) > 7 else None
    sys.path.insert(0, wt)
    XP = importlib.import_module("experiments.v7_gaps_20261206.xp.xp")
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
