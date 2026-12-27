# V42 joint-disclosure enhancement — reproduction commands

Working tree: `/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine` (branch `exp/v42-joint-enhancement`; V41 parent commit `e7dfaa8d`).
All commands are CPU-only, single-threaded, no paid model calls. Old experiments/data/paper are not modified.

```bash
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
cd /Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine
export PYTHONPATH=.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
```

## 1. Representative snapshots (gitignored; read-only adapters)

```bash
for spec in "v29 703000" "v29 703001" "v32 833000" "v32 833001" "v38 738000"; do
  set -- $spec
  python_bin=$PY
  "$python_bin" -B experiments/v41_core_engine/dump_snapshot.py \
    --dataset "$1" --seed "$2" --tau 3/4 \
    --out "experiments/v42_joint_enhancement/snapshots/$1_$2_3-4.pkl"
done
```
(`v29_703000_3-4.pkl`, `v32_833000_3-4.pkl`, `v38_738000_3-4.pkl` are copies of the V41 snapshots; the two extra seeds are added for V42.)

## 2. Theory counterexample and synthetic mechanism test

```bash
$PY -B experiments/v42_joint_enhancement/counterexample.py
$PY -B experiments/v42_joint_enhancement/synthetic_tests.py
```
Writes `results/counterexample.json` and `results/synthetic_L2_positive.json`.

Exact-solver check for the counterexample:
```bash
$PY -B - <<'PY'
from experiments.v42_joint_enhancement.counterexample import build_counterexample
from experiments.v42_joint_enhancement.engine_v42 import run_method
inst = build_counterexample()
for m in ("CG-C", "CG-X", "Sep-Mix"):
    r = run_method(inst, m, solver_mode="exact")
    print(m, r["U_mean"], r["stats"]["levels"], r["stats"]["n_exact_fallback"])
PY
```

## 3. Five representative paired runs (2 repeats per method)

```bash
$PY -B experiments/v42_joint_enhancement/run_experiments.py
```
Writes:
- `results/v42_results.json` (full metrics, menu-dominance audit, timings)
- `results/v42_summary.csv` (long table, one row per instance × method)

Runtime on this machine (single thread): about 1–2 minutes total (largest is V38 CG-XL1 ≈ 20 s).

## Files

- `engine_v42.py`: V42 wrapper on the V41 engine; CG-X union LP (`build_problem_allowed`), L1/L2 lookahead (`V42Engine`), Sep-Mix/B4mix-same (`SepMixEngine`), method factory.
- `metrics.py`: independent exact metrics/audit (utility, R/D/X rates, asset recovery, cap excess/violation mass, KM2 mass, privacy/PVR, attribute posterior risk).
- `counterexample.py`: 4-world 2-option strict cross-option dominance counterexample.
- `synthetic_tests.py`: constructed 2-step synthetic mechanism test for CG-L2.
- `run_experiments.py`: first-stage paired experiment runner.
- `REPORT_V42.md`: Chinese report.
- `results/`: JSON/CSV artifacts.
