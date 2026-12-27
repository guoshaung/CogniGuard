# V41 core engine — reproducible benchmark commands

Working tree: `/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine` (branch `exp/v41-core-engine`).
All commands below use the existing Python environment; no paid model calls are made.

```bash
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
cd /Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine
export PYTHONPATH=.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
```

## 1. Dump representative old-instance snapshots (read-only adapters)

```bash
$PY -B experiments/v41_core_engine/dump_snapshot.py --dataset v29 --seed 703000 --tau 3/4 \
  --out experiments/v41_core_engine/snapshots/v29_703000_3-4.pkl
$PY -B experiments/v41_core_engine/dump_snapshot.py --dataset v32 --seed 833000 --tau 3/4 \
  --out experiments/v41_core_engine/snapshots/v32_833000_3-4.pkl
$PY -B experiments/v41_core_engine/dump_snapshot.py --dataset v38 --seed 738000 --tau 3/4 \
  --out experiments/v41_core_engine/snapshots/v38_738000_3-4.pkl
```

## 2. New V41 engine benchmark (certified CG-C / GP-C / J2)

```bash
$PY -B experiments/v41_core_engine/bench_first.py
# writes experiments/v41_core_engine/results/first_benchmark.json
```

## 3. Exact-mode dual certificate check

```bash
$PY -B - <<'PY'
from experiments.v41_core_engine.engine.adapters import load_snapshot
from experiments.v41_core_engine.engine.engine import run_cg_c
for p in ["experiments/v41_core_engine/snapshots/v29_703000_3-4.pkl",
          "experiments/v41_core_engine/snapshots/v32_833000_3-4.pkl"]:
    print(p, run_cg_c(load_snapshot(p), mode="exact")["stats"]["levels"])
PY
```

## 4. Frozen old V38 reference decisions (takes ~3–4 min on this machine)

Run from the old V38 worktree (read-only import; writes only to the V41 results directory):

```bash
cd /Users/MBP/Exp/CogniGuard/worktrees/v38-edu-mas
PYTHONPATH=. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 $PY -B \
  /Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine/experiments/v41_core_engine/collect_old_v38.py
PYTHONPATH=. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 $PY -B \
  /Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine/experiments/v41_core_engine/audit_v38_pairwise.py
# writes results/v38_pairwise_summary.json (and a local gitignored detailed audit)
```

## Files

- `engine/instance.py`: standalone finite-world/instance model, KM-v2 closure/reconstruction cache, groups.
- `engine/lp.py`: sparse CSR HiGHS solve, active-set/rational reconstruction, exact simplex fallback.
- `engine/engine.py`: V29-style CG/GP/J2 menu, exact safety certification, execution tree, exact dual certificate for exact mode, independent audit.
- `engine/adapters.py`: benchmark-only snapshot adapter from old instances.
- `bench_first.py`: repeated V29/V32/V38 new-engine benchmark.
- `audit_v38_pairwise.py`: per-state single-step optimality audit old vs new for V38 seed 738000.
- `results/`: first benchmark, exact-mode check, frozen old baseline values and tie audit.
