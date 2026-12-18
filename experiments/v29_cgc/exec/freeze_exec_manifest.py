"""生成 EXEC_MANIFEST.json：导入补充实验运行器与分析脚本后收集实际加载的仓库内模块文件并计算 sha256，另加环境与参数。"""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import platform
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import run_exec  # noqa: E402,F401
import analyze_exec  # noqa: E402,F401
import numpy, scipy  # noqa: E401,E402
files = {Path(m.__file__).resolve() for m in list(sys.modules.values())
         if getattr(m, "__file__", None) and Path(m.__file__).resolve().is_relative_to(REPO.resolve())}
for extra in ("run_exec.py", "analyze_exec.py", "exec_judge.py", "gen_exec.py", "freeze_exec_manifest.py", "test_exec.py"):
    files.add((HERE / extra).resolve())
man = {"files": {str(p.relative_to(REPO.resolve())): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)},
       "environment": {"python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__},
       "parameters": {"seeds": [705000, 705199], "tau": ["1/2", "3/4"], "theta_K": "3/4", "lambda_K": "3",
                      "arms": ["NONE", "J2|IMM", "CG-A", "CG-B", "CG-C", "NOINFO"], "bootstrap": {"reps": 10000, "seed": 20261218},
                      "cost_cap_cpu_h": 10.5}}
(HERE / "EXEC_MANIFEST.json").write_text(json.dumps(man, indent=1))
print(len(man["files"]), "files")
