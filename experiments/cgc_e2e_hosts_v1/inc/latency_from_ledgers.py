"""C4 gate latency from existing ledgers (PROTOCOL_INC.md §C4).  Read-only.

The sidecar records latency_ms for every decision: time inside Governor.decide (metering + rule + ledger write +
decision log), i.e. from receiving the candidate to returning deliver/refuse.  It does NOT include the host <-> sidecar
HTTP round trip or the model's generation time.  Reported per run directory x arm: n, p50, p95, max.

Usage: latency_from_ledgers.py <runs dir> [...] --out latency.json
"""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path


def pct(xs, q):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(q * len(xs)))], 3) if xs else None


def main():
    out = Path(sys.argv[sys.argv.index("--out") + 1])
    dirs = [a for a in sys.argv[1:] if not a.startswith("--") and a != str(out)]
    res = {}
    for d in dirs:
        by = defaultdict(list)
        for led in Path(d).glob("*/*/rep*/ledger.sqlite"):
            if not (led.parent / "capture.json").exists():
                continue
            db = sqlite3.connect(f"file:{led}?mode=ro", uri=True)
            for arm, ms in db.execute("SELECT arm, latency_ms FROM decisions"):
                by[arm].append(ms)
        res[d] = {a: {"n": len(v), "p50_ms": pct(v, .5), "p95_ms": pct(v, .95), "max_ms": round(max(v), 3)}
                  for a, v in sorted(by.items())}
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


if __name__ == "__main__":
    main()
