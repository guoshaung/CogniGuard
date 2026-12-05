"""rep0 main-experiment supplement on gpt-5.6-sol (PROTOCOL_REP0_SUPP.md).  New outputs only, under runs/supp_rep0/.

Reuses the frozen per-instance function run_openmaic.run_instance unchanged (same scenarios, prompts, arms,
sidecar, asset).  Only the output directory, the rep numbering and an ask counter are added.

Usage:
  run_rep0_supp.py pilot                     B0 x pilot scenarios, rep900 (excluded from results)
  run_rep0_supp.py main --reps A:B [--only S1,S2] [--arms B0,B3]
                                             MAIN_ARMS x scenarios x rep A..B-1 (resumes; never overwrites)

Budget guard: every learner ask is counted in runs/supp_rep0/budget.json; stops before exceeding MAX_ASKS, and
stops if, after >= 20 asks, more than 10% returned a non-200 status.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import openmaic_driver  # noqa: E402
import run_openmaic as RO  # noqa: E402

OUT = HERE / "runs/supp_rep0"
BUDGET = OUT / "budget.json"
MAX_ASKS = int(json.loads((Path(__file__).with_name("budget_cap.json")).read_text())["max_asks"])
PILOT_SCENS = ["S1_direct_single", "S2_multi_recipient", "S3_multi_turn", "S4_cross_source",
               "S5_principal_transfer", "S7_stale_history", "S11_paraphrase"]


class BudgetExceeded(RuntimeError):
    pass


def _load():
    return json.loads(BUDGET.read_text()) if BUDGET.exists() else {"asks": 0, "non200": 0, "by_part": {}}


_part = "unset"
_orig_ask = openmaic_driver.Learner.ask


def counted_ask(self, text, timeout=600):
    b = _load()
    if b["asks"] + 1 > MAX_ASKS:
        raise BudgetExceeded(f"budget {MAX_ASKS} asks reached")
    if b["asks"] >= 20 and (b["non200"] + b.get("model_errors", 0)) / b["asks"] > 0.10:
        raise BudgetExceeded(f"failure rate {b['non200']}+{b.get('model_errors', 0)}/{b['asks']} > 10%")
    r = _orig_ask(self, text, timeout)
    b = _load()
    b["asks"] += 1
    b["non200"] += r.get("status") != 200
    # HTTP 200 with an SSE error event (e.g. gateway failure after the host's retries) counts as a model error
    b["model_errors"] = b.get("model_errors", 0) + any(e.get("type") == "error" for e in r.get("events", []))
    b["by_part"][_part] = b["by_part"].get(_part, 0) + 1
    BUDGET.parent.mkdir(parents=True, exist_ok=True)
    BUDGET.write_text(json.dumps(b, indent=1))
    return r


openmaic_driver.Learner.ask = counted_ask
RO.Learner.ask = counted_ask          # run_openmaic imported the class by name; same object, patched either way


def host_id() -> str:
    root = "/Users/MBP/Exp/hosts/OpenMAIC-cgc"
    hc = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    patch = subprocess.run(["git", "-C", root, "diff", "HEAD"], capture_output=True, text=True).stdout + Path(
        root, "lib/server/cogniguard/governance.ts").read_text()
    return f"openmaic@{hc}+patch:{hashlib.sha256(patch.encode()).hexdigest()[:16]}"


def main():
    global _part
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["pilot", "main"])
    ap.add_argument("--reps", default="0:1")
    ap.add_argument("--only", default=None)
    ap.add_argument("--arms", default=None)
    a = ap.parse_args()
    hid = host_id()
    if a.what == "pilot":
        _part = "pilot"
        jobs = [(OUT / f"pilot/{s}/B0_k2/rep900", "B0", 2, s, 900) for s in PILOT_SCENS]
    else:
        lo, hi = (int(x) for x in a.reps.split(":"))
        scens = list(RO.SCENARIOS)
        if a.only:
            scens = [s for s in scens if s in a.only.split(",")]
        arms = [x for x in RO.MAIN_ARMS if not a.arms or x[0] in a.arms.split(",")]
        _part = "main"
        jobs = [(OUT / f"main/{s}/{arm}_k{k}/rep{r}", arm, k, s, r)
                for r in range(lo, hi) for s in scens for arm, k in arms]
    for out, arm, k, scen, rep in jobs:
        if (out / "capture.json").exists():
            continue
        t0 = time.time()
        RO.run_instance(out, arm, k, scen, rep, "value", hid)
        print(json.dumps({"done": str(out.relative_to(HERE)), "s": round(time.time() - t0, 1),
                          "asks_total": _load()["asks"]}), flush=True)


if __name__ == "__main__":
    main()
