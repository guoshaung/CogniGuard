"""v30 冻结清单：生成或核对 FREEZE_MANIFEST_V30.json（sha256）。
    <python> -B experiments/v30_real_privacy/freeze_v30.py --write   # 冻结时一次
    <python> -B experiments/v30_real_privacy/freeze_v30.py --check   # 正式运行前核对，不一致则退出码 2
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["PREREG_V30.md", "SELECTED_POINTS.json", "EVAL_METRICS_V30.md", "BASELINES_AND_ATTACKERS.md", "DATA_TIME_AUDIT.md",
         "rp/data.py", "rp/mech.py", "rp/evalx.py", "run_v30.py", "curves.py", "boot_v30.py", "main_table.py",
         "tests/test_leakage.py", "launch_formal.sh", "freeze_v30.py",
         "results/dev/summary/oulad_S1_main_matched.csv", "results/dev/summary/oulad_S2_main_matched.csv",
         "results/dev/summary/uci_S1_main_matched.csv", "results/dev/summary/uci_S2_main_matched.csv",
         "results/dev/summary/oulad_S1_no_withdrawn_matched.csv", "results/dev/summary/oulad_S1_lag28_matched.csv",
         "results/dev/summary/oulad_S1_svc_submitted_matched.csv", "results/dev/summary/selection.json"]
MAN = HERE / "FREEZE_MANIFEST_V30.json"


def digest():
    return {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in FILES}


if __name__ == "__main__":
    if "--write" in sys.argv:
        MAN.write_text(json.dumps({"files": digest(), "budget_cpu_s": 18000, "bootstrap_B": 1000,
                                   "salt": "CogniGuard-v30-real-privacy-split-2026-12-18"}, indent=1))
        print("written", len(FILES))
    else:
        want = json.loads(MAN.read_text())["files"]
        got = digest()
        bad = [f for f in FILES if want.get(f) != got.get(f)]
        if bad:
            print("MANIFEST MISMATCH:", bad)
            sys.exit(2)
        print("manifest ok", len(FILES))
