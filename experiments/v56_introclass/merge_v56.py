"""Descriptive only (written after the freeze, no new test): (a) IntroClass + Refactory (V49B) together, margin stratum,
tau_P = 3/4; (b) paired differences of CG-C to the more conservative methods and of the robust to the default mode, per
data set.  Same metrics and the same problem-stratified instance bootstrap (10,000).  usage: merge_v56.py <V49B rows> <V56 rows>"""
import csv
import glob
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v49_real_programs"))
import analyze_v49b as A  # noqa: E402

ROB = "R-CG-C[K=5,r=1/10]"


def load(d, tag):
    r = [json.loads(l) for f in sorted(glob.glob(f"{d}/rows_w*.jsonl")) for l in open(f)]
    assert len(r) == 720
    return [{**x, "ds": tag} for x in r if not x.get("error") and x["stratum"] == "margin" and x["tau"] == "3/4"]


def boot(x, g, seed):
    rng, x = np.random.default_rng(seed), np.asarray(x, float)
    s = np.zeros(10000)
    for k in sorted(set(g)):
        v = x[[j for j, h in enumerate(g) if h == k]]
        s += v[rng.integers(0, len(v), (10000, len(v)))].sum(1)
    return np.percentile(s / len(x), [2.5, 97.5])


ref, ic = load(sys.argv[1], "Refactory"), load(sys.argv[2], "IntroClass")
val = lambda r, a, m, v="test": A.val(r, a, v, m)  # noqa: E731


def dd(a, b, m, v="test"):
    return lambda r: None if val(r, a, m, v) is None or val(r, b, m, v) is None else val(r, a, m, v) - val(r, b, m, v)


S = "SSU_viol_task"
items = [("P1 asset guessing CG-C - J2|IMM (test)", dd("CG-C", "J2|IMM", "bgT_post")), ("P2 safe service CG-C - J2|IMM (test)", dd("CG-C", "J2|IMM", S)),
         ("P3 safe service CG-C - MOD (test)", dd("CG-C", "MOD", S)), ("P4 single-step utility joint - B4mix-same (model)", lambda r: A.sep_delta(r, "B4mix-same"))]
items += [(f"safe service CG-C - {b} (test)", dd("CG-C", b, S)) for b in ("B4mix-same", "SEP-Cert", "SEP-Select", "OCB-match", "ALLX")]
items += [(f"safe service CG-C - {b} (model)", dd("CG-C", b, S, "model")) for b in ("B4mix-same", "ALLX")]
items += [(f"{n} R-CG-C - V41-CG-C (test)", dd(ROB, "V41-CG-C", m)) for n, m in (("asset violation", "R_C0.75x3:viol"), ("privacy violation", "PVR"), ("safe service", S))]
out = []
for tag, rows in (("IntroClass", ic), ("Refactory", ref), ("both", ic + ref)):
    for k, (n, f) in enumerate(items):
        v = [(f(r), (r["ds"], r["q"])) for r in rows]
        v = [(x, g) for x, g in v if x is not None]
        lo, hi = boot([x for x, _ in v], [g for _, g in v], 58000 + k)
        out.append(["paired difference", n, tag, len(v), f"{np.mean([x for x, _ in v]):.6f}", f"{lo:.6f}", f"{hi:.6f}"])
    for a in ("NONE", "J2|IMM", "MOD", "B4mix-same", "SEP-Cert", "OCB-match", "CG-C", "V41-CG-C", ROB, "ALLX"):
        for m in ("R_C0.75x3:viol", "PVR", "bgT_post", S, "refuse"):
            v = [(val(r, a, m), (r["ds"], r["q"])) for r in rows if val(r, a, m) is not None]
            lo, hi = boot([x for x, _ in v], [g for _, g in v], 59000)
            out.append(["mean, test view: " + m, a, tag, len(v), f"{np.mean([x for x, _ in v]):.6f}", f"{lo:.6f}", f"{hi:.6f}"])
with open(HERE / "results" / "merged_descriptive.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["quantity", "item", "data", "n_units", "mean", "ci_lo", "ci_hi"])
    w.writerows(out)
for r in out:
    if r[0] == "paired difference" or r[1] in ("CG-C", "B4mix-same", ROB, "J2|IMM"):
        print(*r, sep=" | ")
