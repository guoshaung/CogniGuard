"""Menu-ablation runner for the frozen X-P code (commit 5415afb), PREREG_XPMENU.md.

Same as experiments/v8_xp_n4_20261208/xp_ckpt.py, plus one thing: the certified menu returned by the frozen
ma_d1.menu_cert is filtered to the item kinds given on the command line before the frozen selection rule sees it.
Kinds: LP (randomised mechanism from the LP), R (release), D (downgrade), X (refuse; always kept).  No frozen file is
modified; certification, selection, execution tracking, audit and utility are the frozen ones.  Only the CG_IMM group
is run: its selection rule looks at the current menu only, so the filter is the whole change (the OPD look-ahead
would still evaluate future menus with all kinds).

    python3 xp_menu_ckpt.py <worktree at 5415afb> <N> <seed_start> <seed_end_exclusive> <ckpt.jsonl> <procs> <kinds,comma>
merge:  python3 xp_menu_ckpt.py merge <out_raw.json.gz> <seed_start> <seed_end_exclusive> <ckpt1.jsonl> ...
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
    ONLY = ["CG_IMM"]
    kinds = set(sys.argv[7].split(",")) | {"X"}
    assert kinds <= {"LP", "R", "D", "X"}, kinds
    sys.path.insert(0, wt)
    XP = importlib.import_module("experiments.v7_gaps_20261206.xp.xp")
    frozen_menu_cert = XP.ma_d1.menu_cert

    def menu_cert(*a, **k):
        return [it for it in frozen_menu_cert(*a, **k) if it[0] in kinds]

    XP.ma_d1.menu_cert = menu_cert                                   # inherited by the forked workers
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
