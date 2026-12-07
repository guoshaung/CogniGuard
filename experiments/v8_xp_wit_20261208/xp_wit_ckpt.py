"""Witness-incompleteness runner for the frozen X-P code (commit 5415afb), PREREG_XPWIT.md.

Same as experiments/v8_xp_menu_20261208/xp_menu_ckpt.py, with a different single change: while the frozen controller
builds its history tree (ma_d1.build), its context sees only the witnesses that are "registered" in the given mode;
the full witness family is restored before the frozen audit runs, so violations are counted against all witnesses.
Modes: FULL (all witnesses registered), DROP1 (one witness, chosen with random.Random(f"wit/{seed}"), is not
registered), NONE (no witness registered).  No frozen file is modified.  Only CG_IMM is run.

    python3 xp_wit_ckpt.py <worktree at 5415afb> <N> <seed_start> <seed_end_exclusive> <ckpt.jsonl> <procs> <mode>
merge:  python3 xp_wit_ckpt.py merge <out_raw.json.gz> <seed_start> <seed_end_exclusive> <ckpt1.jsonl> ...
"""
import gzip
import importlib
import json
import random
import sys
import time
import traceback
from multiprocessing import Pool

DEFAULT = lambda o: o.item() if hasattr(o, "item") else str(o)  # same conversion as the frozen xp.main
XP, MODE, SEED = None, None, None


def registered(full, seed, mode):
    """The witnesses the controller knows about.  Order of the kept witnesses is the original order."""
    if mode == "FULL":
        return tuple(full), None
    if mode == "NONE":
        return (), None
    drop = random.Random(f"wit/{seed}").randrange(len(full))
    return tuple(w for i, w in enumerate(full) if i != drop), drop


def work(args):
    global SEED
    seed, N = args
    SEED = seed
    try:
        row = XP.run(seed, N, ["CG_IMM"])
        if row is not None:
            full = XP.md.make(seed, N, N)["W"]
            kept, drop = registered(full, seed, MODE)
            row["wit"] = {"mode": MODE, "n_full": len(full), "n_registered": len(kept), "dropped_index": drop,
                          "sizes": [len(w) for w in full]}
        return seed, row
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
    global XP, MODE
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
    MODE = sys.argv[7]
    assert MODE in ("FULL", "DROP1", "NONE"), MODE
    sys.path.insert(0, wt)
    XP = importlib.import_module("experiments.v7_gaps_20261206.xp.xp")
    frozen_build = XP.ma_d1.build

    def build(ctx, arm, x):
        full = ctx.W
        ctx.W = registered(full, SEED, MODE)[0]                      # what the controller is told
        try:
            return frozen_build(ctx, arm, x)
        finally:
            ctx.W = full                                             # the audit counts against the full family

    XP.ma_d1.build = build                                           # inherited by the forked workers
    done = load([ckpt])
    todo = [(s, N) for s in range(a, b) if s not in done]
    t0 = time.time()
    with open(ckpt, "a") as h, Pool(procs) as pool:
        for seed, row in pool.imap_unordered(work, todo, chunksize=1):
            h.write(json.dumps({"seed": seed, "row": row, "t": round(time.time() - t0, 1)}, default=DEFAULT) + "\n")
            h.flush()
    print(json.dumps({"N": N, "mode": MODE, "seeds": [a, b], "ran": len(todo), "wall_s": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
