"""Runs the frozen supp_t78/analyze_supp.py with one guard on the frozen oracle (DEVIATIONS_T78_SUPP.md, D1).

oracle_v2.ARITH can capture a bare "," as an operand (model text such as "units, plus any ..."); oracle_v2._num
then fullmatches r"-?[\\d,]+" and calls int("") -> ValueError, so the frozen analysis crashes.  The guard returns
None (not a number) for operands that contain no digit and would otherwise reach that int() call.  For every
input on which the original _num returns without raising, the guarded _num returns the same value.
Neither the oracle file nor analyze_supp.py is modified.  Usage is the same as analyze_supp.py.
"""

from __future__ import annotations

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parents[1]))
from cogniguard.integrations.e2e_sidecar import oracle_v2 as O  # noqa: E402

_orig_num = O._num


def _guarded_num(tok: str):
    t = tok.strip().lower()
    if re.fullmatch(r"-?[\d,]+", t) and not re.search(r"\d", t):
        return None
    return _orig_num(tok)


O._num = _guarded_num

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("analyze_supp.py")), run_name="__main__")
