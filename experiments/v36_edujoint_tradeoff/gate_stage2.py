"""PROTOCOL §10 step 3: project main-segment CPU from measured selection-segment costs; print go / no-go."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
RUNS = HERE / "results" / "runs"
V29_EQUIV = {"CG-C[th=3/4,lam=3]", "GP-C[th=3/4,lam=3]", "CG-A[th=3/4]", "CG-B[lam=3]", "J2[kappa=999/1000]",
             "K2[kappa=999/1000]", "P[tau_scale=1]", "NONE", "MOD", "J1"}
rows = [json.loads(x) for f in sorted((RUNS / "sel").glob("units_w*.jsonl")) for x in f.read_text().splitlines() if x.strip()]
per = {}
for r in rows:
    per.setdefault(r["config"], []).append(r["cpu_run_s"] + r["cpu_eval_s"])
units = len({(r["seed"], r["tau"]) for r in rows})
new = {c: sum(v) / len(v) for c, v in per.items() if c not in V29_EQUIV}
proj_main = sum(new.values()) * 2000 / 3600
spent = sum(json.loads(f.read_text())["cpu_s"] for f in RUNS.glob("*/cpu_w*.json") if f.parent.name != "pilot") / 3600
pilot = sum(r["cpu_run_s"] + r["cpu_eval_s"] for f in (RUNS / "pilot").glob("units_w*.jsonl")
            for r in map(json.loads, f.read_text().splitlines()) if True) / 3600
out = {"sel_units": units, "spent_cpu_h_repro_sel": spent, "pilot_cpu_h": pilot,
       "projected_main_cpu_h": proj_main, "projected_total_cpu_h": spent + pilot + proj_main,
       "go": spent + pilot + proj_main <= 20.0,
       "per_config_s_per_unit_new": dict(sorted(new.items(), key=lambda kv: -kv[1]))}
print(json.dumps(out, indent=1))
(RUNS / "gate_stage2.json").write_text(json.dumps(out, indent=1))
