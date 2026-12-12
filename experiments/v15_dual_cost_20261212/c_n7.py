"""N = 7 add-on run (PLAN_C_N7.md): same child runner as c_cost.py, fixed seed list, 2 h limit per instance."""
import json, os, subprocess, sys
from pathlib import Path
import c_cost as C

SEEDS = [410003, 410004, 410005, 410011, 410012, 410013, 410014, 410019, 410020, 410021, 410027, 410028, 410029,
         410032, 410035, 410036]
LIMIT = 2 * 3600

if __name__ == "__main__":
    h0 = C.check_hashes()
    assert all(C.eligible(s, 7) for s in SEEDS)
    f = C.OUT / "c_n7_runs.jsonl"
    done = {(r["seed"], r["setting"]) for r in map(json.loads, f.read_text().splitlines())} if f.exists() else set()
    for s in SEEDS:
        for st in ("per", "all"):
            if (s, st) in done:
                continue
            r = C.run_child(s, 7, st, LIMIT); r.update(C.theory(7, st)); r["limit_s"] = LIMIT
            with f.open("a") as h:
                h.write(json.dumps(r) + "\n")
            print(7, s, st, r["wall_s"], r["peak_rss_mb"], r.get("lp_solves"), r["completed"], flush=True)
    (C.OUT / "c_n7_meta.json").write_text(json.dumps({"seeds": SEEDS, "limit_s": LIMIT, "hashes_before": h0, "hashes_after": C.check_hashes()}, indent=1))
