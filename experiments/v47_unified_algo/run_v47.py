"""V47 five-snapshot unified feasibility / ablation runner."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE / "results"
CASES = [("v29", 703000, "3/4"), ("v29", 703001, "3/4"),
         ("v32", 833000, "3/4"), ("v32", 833001, "3/4"),
         ("v38", 738000, "3/4")]
METHODS = ["Centralized GP-C", "Centralized CG-C", "Independent Local",
           "Sequential Local Greedy", "Sequential Joint Planning",
           "CogniGuard-Unified Nominal", "CogniGuard-Unified Robust",
           "GP-Full (same info/plan/robust)"]


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    cases = {}
    for ds, seed, tau in CASES:
        name = f"{ds}/{seed}/{tau}"
        outp = RESULTS / f"case_{ds}_{seed}.json"
        if not outp.exists():
            print("RUN", name, flush=True)
            proc = subprocess.run([sys.executable, "-B", str(HERE / "worker_v47.py"),
                                   ds, str(seed), str(outp)], cwd=str(ROOT), check=False)
            if proc.returncode != 0:
                print("FAILED", name, proc.returncode, flush=True)
                continue
        cases[name] = json.loads(outp.read_text())
    rows = []
    for name, case in cases.items():
        for m in METHODS:
            r = case["runs"].get(m, {})
            if not r:
                continue
            ra = r.get("robust_audit", {})
            rows.append({
                "instance": name, "method": m,
                "U_mean": r.get("U_mean_immediate"),
                "R_rate": r.get("rate_full_R"), "D_rate": r.get("rate_degrade_D"),
                "X_rate": r.get("rate_refuse_X"),
                "cap_excess_ref": r.get("cap_max_excess"), "pvr_ref": r.get("pvr"),
                "km2_ref": r.get("km2_viol_mass"),
                "robust_candidate_cap_max_excess": ra.get("candidate_cap_max_excess"),
                "robust_candidate_cap_viol_mass": ra.get("candidate_cap_viol_mass"),
                "robust_candidate_km2_mass": ra.get("candidate_km2_mass"),
                "robust_candidate_p_viol_mass": ra.get("candidate_p_viol_mass"),
                "robust_outofset_cap_max_excess": ra.get("out_of_set_cap_max_excess"),
                "robust_outofset_p_viol_mass": ra.get("out_of_set_p_viol_mass"),
                "nodes": r.get("nodes_final"), "n_lp": r.get("n_lp"),
                "lp_max_cols": r.get("lp_max_cols"), "lp_max_rows": r.get("lp_max_rows"),
                "cpu_s": r.get("cpu_s"), "wall_s": r.get("wall_s"),
                "n_exact_fallback": r.get("n_exact_fallback"), "error": r.get("error"),
            })
    fields = list(rows[0].keys()) if rows else []
    if rows:
        with (RESULTS / "v47_summary.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            for row in rows:
                w.writerow(row)
    (RESULTS / "v47_results.json").write_text(json.dumps(cases, indent=1, ensure_ascii=False))
    print("wrote", RESULTS / "v47_summary.csv", RESULTS / "v47_results.json")


if __name__ == "__main__":
    main()
