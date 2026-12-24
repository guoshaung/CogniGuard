"""Resume the main segment after the 20 CPU-h STOP (DEVIATIONS_V36.md D1).

The frozen run_v36.py is not edited: it is loaded unchanged (its own sha256 checks still run against
the frozen manifest) and only its module-level budget constant is raised to 22.5 CPU h, as approved by
the user on 2026-12-23 ("追加约2.1小时跑完"). Seeds already marked done are skipped by the claim files.
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("run_v36", HERE / "run_v36.py")
rv = importlib.util.module_from_spec(spec)
sys.modules["run_v36"] = rv
spec.loader.exec_module(rv)
rv.BUDGET_CPU_S = 22.5 * 3600
rv.main()
