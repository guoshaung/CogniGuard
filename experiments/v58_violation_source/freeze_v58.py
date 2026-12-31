"""freeze_v58.py write|check : hashes of the protocol, the V58 scripts, the frozen code they call, the banks and the policy files."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import run_v58 as R

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __name__ == "__main__":
    if sys.argv[1] == "write":
        assert not (HERE / "FREEZE_MANIFEST_V58.json").exists(), "already frozen"
        (HERE / "PREREG_V58.sha256").write_text(f"{R.sha(HERE / 'PREREG_V58.md')}  PREREG_V58.md\n")
        fs = [str((HERE / f).relative_to(ROOT)) for f in ("core_v58.py", "run_v58.py", "analyze_v58.py", "freeze_v58.py")]
        for d in ("v25_edujoint/proto", "v29_cgc", "v41_core_engine", "v43_robust_prior", "v49_real_programs", "v56_introclass"):
            fs += subprocess.run(["git", "ls-files", f"experiments/{d}/*.py", f"experiments/{d}/*.json"], cwd=ROOT, capture_output=True, text=True).stdout.split()
        (HERE / "FREEZE_MANIFEST_V58.json").write_text(json.dumps(
            {"files": {f: R.sha(ROOT / f) for f in sorted(set(fs))}, "trees": {n: R.trees_hash(n) for n in R.K.COURSES},
             "banks": {"refactory": R.sha(os.environ["V49_BANK"]), "introclass": R.sha(os.environ["V56_BANK"])}}, indent=1))
    R.need("formal")
    print("frozen ok", len(json.loads((HERE / "FREEZE_MANIFEST_V58.json").read_text())["files"]))
