"""Freeze V60 (run once, only after the author confirms the protocol).  freeze_v60.py --check | --write ; need() is called by
run_v60.py before any formal instance is touched."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRE, SHA, MAN = HERE / "PREREG_V60.md", HERE / "PREREG_V60.sha256", HERE / "FREEZE_MANIFEST_V60.json"
OWN = ("PREREG_V60.md", "equal_risk.py", "shared_rows.py", "fastfrac.py", "prior_v54.py", "bind_v60.py", "run_v60.py", "analyze_v60.py", "audit_v60.py", "plot_v60.py", "plan_v60.py", "plan_v60.json", "freeze_v60.py")
TREES = ("v23_core_question", "v24_core_algo", "v25_edujoint", "v26_algo", "v27", "v29_cgc", "v41_core_engine", "v43_robust_prior",
         "v49_real_programs", "v56_introclass", "v59_robust_mixing")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def tracked(root, dirs):
    out = subprocess.run(["git", "ls-files", "--", *(f"experiments/{d}" for d in dirs)], cwd=root, capture_output=True, text=True, check=True)
    return [f for f in out.stdout.splitlines() if f.endswith((".py", ".json")) and "/results/" not in f]


def current():
    v57 = Path(os.environ["V57_EXP"]).parent
    return {"files": {**{f: sha(ROOT / f) for f in tracked(ROOT, TREES)}, **{f"experiments/v60_robust_mixing/{f}": sha(HERE / f) for f in OWN}},
            "v57_branch_files": {f: sha(v57 / f) for f in tracked(v57, ("v57_openmaic_joint", "v54_data_prior"))},
            "banks": {"refactory": sha(os.environ["V49_BANK"]), "introclass": sha(os.environ["V56_BANK"])}}


def need():
    if not (PRE.exists() and SHA.exists() and MAN.exists()) or sha(PRE) != SHA.read_text().split()[0] or json.loads(MAN.read_text()) != current():
        sys.exit("refused: V60 protocol is not frozen or a frozen file changed")


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        need()
        print("frozen ok")
    elif sys.argv[1] == "--write":
        assert "草案" not in PRE.read_text().split("\n## ")[0], "protocol still marked as draft"
        assert not MAN.exists(), "already frozen"
        SHA.write_text(f"{sha(PRE)}  PREREG_V60.md\n")
        MAN.write_text(json.dumps(current(), indent=1))
