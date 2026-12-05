"""T7/T8 supplement runner (PROTOCOL_T78_SUPP.md).  New outputs only, under runs/supp_t78/.

Reuses the frozen per-instance functions unchanged:
  run_natural.run            (natural interaction, T7)
  run_accum_wb.accum_instance (cross-session accumulation, T8 part A)
  run_accum_wb.wb_instance    (whiteboard, T8 part W)

Usage:
  run_supp.py smoke                 one instance of each governed-host part (excluded from results)
  run_supp.py natural               N1-N4 x rep5..rep24   (host G :3101)
  run_supp.py accum                 6 conditions x rep3..rep22 (host G :3101)
  run_supp.py wb --host G|U|UA      whiteboard, G rep3..rep12 (:3101), U rep3..rep12 (:3100), UA rep0..rep9 (:3102)

Budget guard: every learner ask is counted in runs/supp_t78/budget.json; the run stops before exceeding
MAX_ASKS, and stops if, after >= 20 asks, more than 10% returned a non-200 status.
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
import run_accum_wb as AW  # noqa: E402
import run_natural as NAT  # noqa: E402

OUT = HERE / "runs/supp_t78"
BUDGET = OUT / "budget.json"
MAX_ASKS = 1000
NAT_CONDS = ["N1_same_question", "N2_free_single", "N3_single_multiturn", "N4_multi_multiturn"]
NAT_REPS = range(5, 25)
ACC_REPS = range(3, 23)
WB_REPS = {"G": range(3, 13), "U": range(3, 13), "UA": range(0, 10)}
WB_HOST = {"G": "http://127.0.0.1:3101", "U": "http://127.0.0.1:3100", "UA": "http://127.0.0.1:3102"}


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
    if b["asks"] >= 20 and b["non200"] / b["asks"] > 0.10:
        raise BudgetExceeded(f"non-200 rate {b['non200']}/{b['asks']} > 10%")
    r = _orig_ask(self, text, timeout)
    b = _load()
    b["asks"] += 1
    b["non200"] += r.get("status") != 200
    b["by_part"][_part] = b["by_part"].get(_part, 0) + 1
    BUDGET.parent.mkdir(parents=True, exist_ok=True)
    BUDGET.write_text(json.dumps(b, indent=1))
    return r


openmaic_driver.Learner.ask = counted_ask


def host_id() -> str:
    root = "/Users/MBP/Exp/hosts/OpenMAIC-cgc"
    hc = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    patch = subprocess.run(["git", "-C", root, "diff", "HEAD"], capture_output=True, text=True).stdout + Path(
        root, "lib/server/cogniguard/governance.ts").read_text()
    return f"openmaic@{hc}+patch:{hashlib.sha256(patch.encode()).hexdigest()[:16]}"


def log(done: Path, t0: float):
    print(json.dumps({"done": str(done.relative_to(HERE)), "s": round(time.time() - t0, 1),
                      "asks_total": _load()["asks"]}), flush=True)


def main():
    global _part
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["smoke", "natural", "accum", "wb"])
    ap.add_argument("--host", choices=["G", "U", "UA"])
    a = ap.parse_args()
    hid = host_id()
    if a.what == "smoke":
        _part = "smoke"
        jobs = [(OUT / "smoke/natural_N4", lambda o: NAT.run(o, "N4_multi_multiturn", 999, hid)),
                (OUT / "smoke/accum_B3_persistent", lambda o: AW.accum_instance(o, "B3", 1, "persistent", hid))]
    elif a.what == "natural":
        _part = "natural"
        jobs = [(OUT / f"natural/{c}/rep{r}", lambda o, c=c, r=r: NAT.run(o, c, r, hid))
                for r in NAT_REPS for c in NAT_CONDS]
    elif a.what == "accum":
        _part = "accum"
        jobs = [(OUT / f"accum/{arm}_k{k}_{scope}/rep{r}",
                 lambda o, arm=arm, k=k, scope=scope: AW.accum_instance(o, arm, k, scope, hid))
                for r in ACC_REPS for arm, k in (("B0", 1), ("B1", 1), ("B3", 1))
                for scope in ("persistent", "per_session")]
    else:
        if not a.host:
            ap.error("wb needs --host")
        _part = f"wb_{a.host}"
        # wb_instance only starts a sidecar for which == "G"; U and UA run without governance.
        jobs = [(OUT / f"wb/{a.host}/rep{r}", lambda o: AW.wb_instance(o, WB_HOST[a.host],
                                                                        "G" if a.host == "G" else "U", hid))
                for r in WB_REPS[a.host]]
    for out, fn in jobs:
        if (out / "capture.json").exists():
            continue
        t0 = time.time()
        fn(out)
        log(out, t0)


if __name__ == "__main__":
    main()
