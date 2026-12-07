"""Chunked runner for the frozen E-K1 code (DEVIATIONS_SCALE D1).  Calls ek1._run unchanged on a seed range.

    python3 run_chunk.py <worktree at d9b47bb> <N> <seed_start> <seed_end_exclusive> <out.json.gz> [procs]
merge:  python3 run_chunk.py merge <out_raw.json.gz> <chunk1> <chunk2> ...
"""
import gzip
import importlib
import json
import sys
import time
from multiprocessing import Pool


def main():
    if sys.argv[1] == "merge":
        rows = []
        for p in sys.argv[3:]:
            rows += json.load(gzip.open(p, "rt"))
        rows.sort(key=lambda r: r["seed"])
        with gzip.open(sys.argv[2], "wt") as h:
            json.dump(rows, h)
        print(json.dumps({"merged": len(rows), "errors": sum("error" in r for r in rows)}))
        return
    wt, N, a, b, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    procs = int(sys.argv[6]) if len(sys.argv) > 6 else 4
    sys.path.insert(0, wt)
    ek1 = importlib.import_module("experiments.v6.ek1.ek1")
    t0 = time.time()
    with Pool(procs) as pool:
        rows = [r for r in pool.imap_unordered(ek1._run, [(s, N) for s in range(a, b)], chunksize=1) if r]
    with gzip.open(out, "wt") as h:
        json.dump(rows, h, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({"N": N, "seeds": [a, b], "instances": len(rows), "errors": sum("error" in r for r in rows),
                      "wall_s": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
