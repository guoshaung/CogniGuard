"""生成 FREEZE_MANIFEST.json：导入正式运行器、分析与结构化脚本后，收集实际加载的仓库内模块文件并计算 sha256；
另加非导入的冻结对象（协议、测试、脚本本身）与环境版本、主参数。"""
import sys
sys.dont_write_bytecode = True
import hashlib
import importlib.util
import json
import platform
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "struct"))
import run_v29  # noqa: E402,F401
import struct_val  # noqa: E402,F401
spec = importlib.util.spec_from_file_location("analyze_v29", HERE / "analyze_v29.py")
importlib.util.module_from_spec(spec)
import gen  # noqa: E402,F401   (loaded lazily by the runner)
import numpy, scipy  # noqa: E401,E402

files = set()
for m in list(sys.modules.values()):
    f = getattr(m, "__file__", None)
    if f and Path(f).resolve().is_relative_to(REPO.resolve()):
        files.add(Path(f).resolve())
for extra in ("run_v29.py", "analyze_v29.py", "freeze_manifest.py", "struct/struct_val.py", "struct/struct_analyze.py",
              "tests/test_cgc.py", "tests/test_metrics.py", "tests/check_equiv.py", "cgc/cgc_algo.py", "cgc/eval_v29.py"):
    files.add((HERE / extra).resolve())
man = {"files": {str(p.relative_to(REPO.resolve())): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)},
       "environment": {"python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__,
                       "platform": platform.platform(), "solver": "scipy.optimize.linprog (HiGHS) + exact Fraction recheck"},
       "parameters": {"theta_K": "3/4", "lambda_K": "3", "tau_P": ["1/2", "3/4"], "kappa_frozen_rows": "999/1000",
                      "segments": {"A": [703000, 703999], "ANF": [704000, 704499]}, "bootstrap": {"reps": 10000, "seed": 20261218},
                      "gp_ck_audit_seeds": 100, "neg_ctrl_seeds": 20,
                      "external_caps": {"main": "C(0.75,3)", "strict": "C(0.5,2)", "loose": "C(0.9,5)"}}}
(HERE / "FREEZE_MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False, indent=1))
print(len(man["files"]), "files"); print("\n".join(man["files"]))
