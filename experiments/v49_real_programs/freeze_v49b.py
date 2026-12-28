"""Freeze V49B: PREREG_V49B.sha256 and FREEZE_MANIFEST_V49B.json (own files, reused unchanged files, robust choice,
read-only frozen dependencies)."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OWN = ["PREREG_V49B.md", "run_v49b.py", "analyze_v49b.py", "audit_v49b.py", "ROBUST_FROZEN_V49B.json",
       "SUPERSEDED_OLD_PROTOCOL.md", "stage0/stage0_v0.py", "stage0/STAGE0_V0_SUMMARY.json",
       "gen_v49.py", "run_v49.py", "bank_v49.py", "audit_v49.py", "sep_baselines.py", "common.py", "r2_methods.py",
       "stage0/sandbox_run.py", "stage0/run_stage0.sh", "stage0/stage0_analyze.py"]
DEPS = json.loads((HERE / "FREEZE_MANIFEST_V49.json").read_text())["files"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


files = {f"experiments/v49_real_programs/{f}": sha(HERE / f) for f in OWN}
files.update({f: sha(REPO / f) for f in DEPS if not f.startswith("experiments/v49_real_programs/")})
(HERE / "PREREG_V49B.sha256").write_text(f"{sha(HERE / 'PREREG_V49B.md')}  PREREG_V49B.md\n")
json.dump({"files": files}, open(HERE / "FREEZE_MANIFEST_V49B.json", "w"), indent=1)
print(open(HERE / "PREREG_V49B.sha256").read().strip(), len(files), "files")
