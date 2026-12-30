"""Freeze V56 (run once, only after the author confirms): hashes of the protocol, own files, reused V49B files, V49B's
frozen dependencies and the local bank.  --check prints problems without writing."""
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OWN = ["PREREG_V56.md", "bank_v56.py", "gen_v56.py", "run_v56.py", "analyze_v56.py", "audit_v56.py",
       "stage0/stage0_v56.py", "stage0/STAGE0_SUMMARY_V56.json", "stage0/draw_structure_v56.py", "stage0/DRAW_STRUCTURE_V56.json",
       "test_v56.py"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


old = json.loads((HERE.parent / "v49_real_programs" / "FREEZE_MANIFEST_V49B.json").read_text())["files"]
bad = [f for f, h in old.items() if sha(ROOT / f) != h]
extra = ["experiments/v49_real_programs/" + f for f in ("analyze_v49b.py", "audit_v49b.py", "ROBUST_FROZEN_V49B.json")]
text = (HERE / "PREREG_V56.md").read_text()
if "草案" in text.split("\n## ")[0]:
    bad.append("protocol still marked as draft")
print("problems:", bad)
if "--check" in sys.argv or bad:
    sys.exit(1 if bad else 0)
files = {**old, **{f: sha(ROOT / f) for f in extra}, **{f"experiments/v56_introclass/{f}": sha(HERE / f) for f in OWN}}
(HERE / "PREREG_V56.sha256").write_text(f"{sha(HERE / 'PREREG_V56.md')}  PREREG_V56.md\n")
json.dump({"files": files, "bank_sha256": sha(os.environ["V56_BANK"])}, open(HERE / "FREEZE_MANIFEST_V56.json", "w"), indent=1)
print(len(files), "files frozen")
