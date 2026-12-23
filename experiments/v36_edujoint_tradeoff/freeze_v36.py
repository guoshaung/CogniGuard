"""写 PROTOCOL_V36.sha256 与 FREEZE_MANIFEST_V36.json（冻结运行器、分析脚本、协议与种子登记）。"""
import hashlib
import json
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FILES = ["run_v36.py", "analyze_v36.py", "PROTOCOL_V36.md", "SEED_REGISTRATION_V36.md", "freeze_v36.py"]


def h(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


(HERE / "PROTOCOL_V36.sha256").write_text(f"{h(HERE / 'PROTOCOL_V36.md')}  PROTOCOL_V36.md\n")
man = {"frozen_at": time.strftime("%F %T"),
       "files": {str((HERE / f).relative_to(REPO)): h(HERE / f) for f in FILES}}
(HERE / "FREEZE_MANIFEST_V36.json").write_text(json.dumps(man, indent=1))
print(json.dumps(man, indent=1))
