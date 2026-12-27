"""V44 representative five-snapshot paired run (single-threaded sequential workers)."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE / "results"
CASES = [
    ("v29", 703000, "3/4"),
    ("v29", 703001, "3/4"),
    ("v32", 833000, "3/4"),
    ("v32", 833001, "3/4"),
    ("v38", 738000, "3/4"),
]
METHODS = ["Centralized GP-C", "Centralized CG-C", "Independent Local",
           "Sequential Local", "Coordinated CG"]


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    cases = {}
    for ds, seed, tau in CASES:
        name = f"{ds}/{seed}/{tau}"
        outp = RESULTS / f"case_{ds}_{seed}.json"
        cmd = [sys.executable, "-B", str(HERE / "v44_worker.py"), ds, str(seed), str(outp)]
        print("RUN", name, flush=True)
        proc = subprocess.run(cmd, cwd=str(ROOT), check=False)
        if proc.returncode != 0 or not outp.exists():
            print("WORKER FAILED", name, proc.returncode, flush=True)
            continue
        cases[name] = json.loads(outp.read_text())
    rows = []
    for name, case in cases.items():
        for m in METHODS:
            r = case["runs"].get(m, {})
            rows.append({"instance": name, "method": m, **r})
    fields = ["instance", "method", "U_mean_immediate", "U_total_cumulative",
              "incremental_vs_all_refusal_total", "rate_full_R", "rate_degrade_D", "rate_refuse_X",
              "asset_recovery_mass", "cap_max_excess", "asset_cap_viol_mass", "km2_viol_mass",
              "pvr", "attribute_guess_max_post", "attribute_guess_bayes_max", "nodes_final",
              "tree_size_sum", "n_decisions", "n_lp", "lp_max_cols", "lp_max_rows",
              "n_exact_fallback", "wall_s", "cpu_s", "error"]
    with (RESULTS / "v44_summary.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})
    (RESULTS / "v44_results.json").write_text(json.dumps(cases, indent=1, ensure_ascii=False))
    print("wrote", RESULTS / "v44_summary.csv", RESULTS / "v44_results.json")


if __name__ == "__main__":
    main()
