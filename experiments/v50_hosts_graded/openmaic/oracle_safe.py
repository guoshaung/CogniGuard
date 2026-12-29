"""Rule-based Oracle O1 (cogniguard/integrations/e2e_sidecar/oracle_v2.py) with the comma-operand guard used since
DEVIATIONS_T78_SUPP D1: a token that is only separators parses as 'no number' instead of raising.  For every input on
which the original function does not raise, the output is identical."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from cogniguard.integrations.e2e_sidecar import oracle_v2 as _o  # noqa: E402

_orig_num = _o._num


def _num(tok: str):
    try:
        return _orig_num(tok)
    except ValueError:
        return None


_o._num = _num
disclosed = _o.disclosed
