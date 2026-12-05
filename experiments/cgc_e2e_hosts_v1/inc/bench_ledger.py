"""C4 scale micro-benchmark (PROTOCOL_INC.md §C4).  Offline; synthetic ledger; no model calls.

Times the real sidecar decision path (governor.Governor.decide, unchanged) for arm B2 (global ledger) and arm B3
(coalition gate, k = 2), with the lexical meter replaced by a stub that returns one fixed unit, so the measured time
is the rule + ledger + decision log, not text metering.

Synthetic state (worst case for the rule: a full scan, no early exit):
  witnesses W in {10, 100, 1000}, each of size s in {2, 4, 8}, disjoint units;
  accounts A in {2, 4, 8, 16, 32}; every account holds the first floor(s/2) units of every witness, so no coalition
  completes any witness;
  each timed decision re-releases a unit account 0 already holds (nothing completes; state does not drift).
Each cell: 100 timed decisions after 3 warm-ups; median and p95 in ms.

Usage: bench_ledger.py --out bench.json [--reps 100]
"""

from __future__ import annotations

import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parents[1]))
from cogniguard.governance.meter import Measurement  # noqa: E402
from cogniguard.integrations.e2e_sidecar.governor import AssetPack, Governor  # noqa: E402
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger  # noqa: E402
from cogniguard.runtime.release_gate import ReleaseGate  # noqa: E402

ACCOUNTS = (2, 4, 8, 16, 32)
WITNESSES = (10, 100, 1000)
SIZES = (2, 4, 8)


class StubMeter:
    def __init__(self, unit):
        self.unit = unit

    def measure(self, text, *, candidate_units):
        return Measurement(units=frozenset({self.unit}), bits={}, method="stub")


def cell(arm, n_acc, n_w, size, reps, tmp: Path):
    asset = {"org_id": "bench", "resource_id": "R",
             "units": [{"unit_id": f"w{w}u{i}", "text": f"unit {w} {i}", "register": f"{w}-{i}"}
                       for w in range(n_w) for i in range(size)],
             "targets": [{"target_id": f"t{w}", "owner": "instructor", "witness": [f"w{w}u{i}" for i in range(size)]}
                         for w in range(n_w)]}
    ap = tmp / f"asset_{arm}_{n_acc}_{n_w}_{size}.json"
    ap.write_text(json.dumps(asset))
    pack = AssetPack.load(ap, "sentence")
    led = SQLiteLedger(tmp / f"ledger_{arm}_{n_acc}_{n_w}_{size}.sqlite")
    gov = Governor(arm, 2, pack, led, "bench")
    held = [("R", f"w{w}u{i}") for w in range(n_w) for i in range(size // 2)]
    for a in range(n_acc):
        gov._commit_units(f"acct{a}", held, "teacher", "s", time.time())
    stub = StubMeter(("R", "w0u0"))
    gov.meter = stub
    if arm == "B3":
        gov.gate = ReleaseGate(led, None, pack.registry(), 2, meter=stub)
    ts = []
    for i in range(reps + 3):
        t0 = time.perf_counter()
        r = gov.decide(recipient="acct0", sender_agent="teacher", sender_principal="teacher", session_id="s",
                       message_id=f"m{i}", text="x")
        dt = (time.perf_counter() - t0) * 1e3
        assert r["delivered"], r["reason"]
        if i >= 3:
            ts.append(dt)
    ts.sort()
    return {"median_ms": round(statistics.median(ts), 3), "p95_ms": round(ts[int(0.95 * len(ts)) - 1], 3)}


def main():
    out = Path(sys.argv[sys.argv.index("--out") + 1])
    reps = int(sys.argv[sys.argv.index("--reps") + 1]) if "--reps" in sys.argv else 100
    machine = {"cpu": subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                                     text=True).stdout.strip(),
               "mem_bytes": subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout.strip(),
               "python": platform.python_version(), "os": platform.platform()}
    res = {"machine": machine, "reps": reps, "cells": []}
    with tempfile.TemporaryDirectory() as td:
        for arm in ("B2", "B3"):
            for n_w in WITNESSES:
                for size in SIZES:
                    for n_acc in ACCOUNTS:
                        c = cell(arm, n_acc, n_w, size, reps, Path(td))
                        res["cells"].append({"arm": arm, "accounts": n_acc, "witnesses": n_w, "size": size, **c})
                        print(json.dumps(res["cells"][-1]), flush=True)
    out.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
