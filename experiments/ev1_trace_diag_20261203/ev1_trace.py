"""Trace-level diagnostic for E-V1.  NOT part of the formal E-V1 experiment; results are stored separately.

Purpose: assess whether per-node audit logging is feasible, and supply per-node records for selected test instances.
Only logging is added.  The frozen module experiments/external_compare_20261203/ev1.py is imported unchanged; its
algorithm and verdict logic are not modified.  The only intervention is replacing the module-level aggregator class
`ev1.Agg` with a subclass that (i) performs exactly the same aggregation (super().add) and (ii) additionally appends
one record per add() call.  Record context (sequence index, step, node, branch key) is read from the caller's frame,
read-only.

Verification (required): for every instance traced, the aggregated rows, Oracle dict and per-episode Oracle counts
produced here must equal those in the formal output results/ev1_main.json.gz byte for byte (timing excluded), and
re-aggregating the per-node records must reproduce the aggregated rows.

Usage: python -m experiments.ev1_trace_diag_20261203.ev1_trace <seed> [<seed> ...]
Output: results/trace_<seed>.jsonl.gz (records) and results/agg_<seed>.json.gz (aggregates as ev1.run returns them).
"""

from __future__ import annotations

import gzip
import json
import sys
import time
from pathlib import Path

from experiments.external_compare_20261203 import ev1

OUT = Path(__file__).parent / "results"
_SINK: list = []
_CTX: dict = {}


class TraceAgg(ev1.Agg):
    def add(self, cond, aud, comp, view, truth, verdict, w):
        super().add(cond, aud, comp, view, truth, verdict, w)        # identical aggregation
        f = sys._getframe(1).f_locals                                  # episode() frame, read only
        g = sys._getframe(2).f_locals                                  # run() frame, read only
        rec = {"seed": g.get("seed"), "tau": g.get("tau"), "arm": g.get("arm"), "e": g.get("e"),
               "cond": cond, "aud": aud, "comp": comp, "view": view, "truth": truth, "verdict": verdict, "w": w,
               "node": repr(f.get("nd"))}
        if comp == "prob":
            rec["t"] = f.get("t")
            rec["branch"] = repr(f.get("kk"))
        else:
            rec["t"] = "final"
            if cond == "C-rec":
                rec["missing_receipts"] = repr(f.get("miss"))
        _SINK.append(rec)


ev1.Agg = TraceAgg                                                    # the only change: logging aggregator


def trace(seed):
    _SINK.clear()
    t0 = time.perf_counter()
    out = ev1.run(seed)
    secs = time.perf_counter() - t0
    OUT.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT / f"trace_{seed}.jsonl.gz", "wt") as h:
        for r in _SINK:
            h.write(json.dumps(r) + "\n")
    with gzip.open(OUT / f"agg_{seed}.json.gz", "wt") as h:
        json.dump(out, h)
    return {"seed": seed, "records": len(_SINK), "seconds": secs,
            "bytes": (OUT / f"trace_{seed}.jsonl.gz").stat().st_size}


if __name__ == "__main__":
    for s in sys.argv[1:]:
        print(json.dumps(trace(int(s))), flush=True)
