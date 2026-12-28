"""Freeze V49: sha256 of PREREG_V49.md -> PREREG_V49.sha256; FREEZE_MANIFEST_V49.json lists every file the formal
run executes (own scripts, copied v32 files, robust choice, and the read-only frozen dependencies)."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OWN = ["PREREG_V49.md", "gen_v49.py", "run_v49.py", "bank_v49.py", "analyze_v49.py", "audit_v49.py",
       "sep_baselines.py", "common.py", "r2_methods.py", "ROBUST_FROZEN.json", "stage0/sandbox_run.py",
       "stage0/run_stage0.sh", "stage0/stage0_analyze.py"]
DEPS = ["experiments/v25_edujoint/proto/gen.py", "experiments/v25_edujoint/proto/methods.py",
        "experiments/v29_cgc/run_v29.py", "experiments/v29_cgc/cgc/cgc_algo.py", "experiments/v29_cgc/cgc/eval_v29.py",
        "experiments/v28_review/near_certainty/near_certainty.py", "experiments/v27/prereg/run_phase1.py",
        "experiments/v27/scale/algos_fast.py", "experiments/v26_algo/impl/algos.py",
        "experiments/v43_robust_prior/robust.py", "experiments/v41_core_engine/engine/engine.py",
        "experiments/v41_core_engine/engine/instance.py", "experiments/v41_core_engine/engine/lp.py",
        "experiments/v41_core_engine/engine/adapters.py"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


files = {f"experiments/v49_real_programs/{f}": sha(HERE / f) for f in OWN}
files.update({f: sha(REPO / f) for f in DEPS})
(HERE / "PREREG_V49.sha256").write_text(f"{sha(HERE / 'PREREG_V49.md')}  PREREG_V49.md\n")
json.dump({"files": files}, open(HERE / "FREEZE_MANIFEST_V49.json", "w"), indent=1)
print(open(HERE / "PREREG_V49.sha256").read().strip(), len(files), "files")
