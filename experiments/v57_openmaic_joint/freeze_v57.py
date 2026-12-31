"""Freeze manifest of the formal run.  `python freeze_v57.py write` (once, after the author confirmed) / `check`."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAN, PRE = HERE / "FREEZE_MANIFEST_V57.json", HERE / "PREREG_V57.md"
OWN = ["PREREG_V57.md", "analyze_v57.py", "audit_v57.py", "common_v57.py", "eval_v57.py", "freeze_v57.py", "gen_v57.py", "host_v57.py",
       "isolation_v57.py", "native_v57.py", "render_v55.py", "stage0_v57.py", "start_host_v57.sh", "test_v57.py", "test_analysis_v57.py",
       "host_prompts/teacher_prompt_v57p1.txt", "host_prompts/teacher_prompt_v57native.txt", "DEV_REPORT_V57.md", "plan/plan_v57.json"]
sha = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()  # noqa: E731


def used():
    """every project file the runs import (method code of earlier experiments included), from the loaded modules."""
    sys.path.insert(0, str(HERE))
    import analyze_v57, native_v57, stage0_v57  # noqa: F401,E401
    fs = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
    out = {str(f.relative_to(ROOT)) for f in fs if f.suffix == ".py" and ROOT in f.parents}
    out |= {str((HERE / f).relative_to(ROOT)) for f in OWN}
    out |= {"experiments/v49_real_programs/ROBUST_FROZEN_V49B.json", "experiments/cgc_e2e_hosts_v1/scripts/openmaic_thirdparty.yml",
            "experiments/v54_data_prior/plan/real_plan_formal.json", "experiments/v54_data_prior/plan/real_plan_dev.json"}
    return sorted(out)


def check():
    if not MAN.exists():
        return False
    return all((ROOT / f).exists() and sha(ROOT / f) == h for f, h in json.loads(MAN.read_text())["files"].items())


def need(stage):
    if stage == "formal" and not check():
        sys.exit("formal run refused: FREEZE_MANIFEST_V57 missing or a frozen file changed")


if __name__ == "__main__":
    if sys.argv[1] == "write":
        assert not MAN.exists(), "already frozen"
        MAN.write_text(json.dumps({"date": "2026-12-30", "files": {f: sha(ROOT / f) for f in used()}}, indent=1))
        (HERE / "PREREG_V57.sha256").write_text(f"{sha(PRE)}  PREREG_V57.md\n")
    print("frozen ok" if check() else "NOT frozen / changed", len(json.loads(MAN.read_text())["files"]) if MAN.exists() else 0)
