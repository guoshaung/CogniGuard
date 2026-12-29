"""Shared-queue scheduler for the last EduJoint formal units (DEVIATIONS_V53 #2).  Calls run_v53.run_edu unchanged; only
the assignment of units to workers differs.  Usage: V53_RAW=... run_v53_queue.py <worker>"""
import glob
import json
import os
import sys
import time
import traceback
from fractions import Fraction as F

import run_v53 as R

k = int(sys.argv[1])
out, claims = R.RAW / "edu" / "formal", R.RAW / "edu" / "claims_formal"
claims.mkdir(exist_ok=True)
done = {json.loads(x)["key"] for f in glob.glob(str(out / "rows_w*.jsonl")) for x in open(f)}
with open(out / f"rows_w{100 + k}.jsonl", "a") as h:
    for u in [("edu", s, t) for s in range(853000, 854000) for t in ("1/2", "3/4")]:
        key = repr(u)
        if key in done:
            continue
        try:
            os.close(os.open(claims / f"{u[1]}_{u[2].replace('/', '-')}", os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            continue
        t0 = time.process_time()
        try:
            row = R.run_edu(u[1], F(u[2]), "formal")
            row["error"] = None
        except Exception as e:
            row = {"error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-2000:]}
        row["key"] = key
        row["unit_cpu_s"] = time.process_time() - t0
        h.write(json.dumps(row) + "\n")
        h.flush()
