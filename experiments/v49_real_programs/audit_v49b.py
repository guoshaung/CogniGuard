"""V49B independent audit (PREREG_V49B section 8): same independent recomputation as audit_v49.recompute (no v29
evaluation code), on >= n sampled formal units of the new protocol.  Also the zero-tolerance safety check on every
unit's records (CG-C model view; R-CG-C in-set).
Usage: audit_v49b.py <n_sample>
"""
import gzip
import json
import os
import pickle
import random
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit_v49 import recompute  # noqa: E402

RUN = Path(os.environ["V49_RUN_DIR"]).expanduser()


def main():
    n = int(sys.argv[1])
    rows = {}
    for f in sorted((RUN / "formal").glob("rows_w*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if not r.get("error"):
                rows[(r["q"], r["seed"], r["tau"])] = r
    bad = [list(map(str, k)) for k, r in rows.items()
           if any(r["arms"]["CG-C"]["model"][m] for m in ("R_exact", "R_C0.75x3:viol", "PVR"))]
    rob_bad = [list(map(str, k)) for k, r in rows.items() for a, d in r["arms"].items()
               if a.startswith("R-CG-C") and d["audit_model"]["joint_mass_gt_0.0"] > 0]
    keys = sorted(rows, key=str)
    sample = random.Random("v49b/audit").sample(keys, min(n, len(keys)))
    rep = {"n_units": len(rows), "cgc_model_violating_units": bad, "robust_reference_violating_units": rob_bad,
           "n_sample": len(sample), "checked": 0, "mismatch": []}
    for q, i, tag in sample:
        tv = rows[(q, i, tag)]["tau_value"]
        pk = (RUN / f"trees_tau_{tag.replace('/', '-')}" / "v49b-formal" / "trees" /
              f"q{q}_{i}_{str(F(tv)).replace('/', '-')}.pkl.gz")
        with gzip.open(pk, "rb") as g:
            d = pickle.load(g)
        for arm, trees in d["trees"].items():
            for view, prior in (("model", d["prior"]), ("test", d["test_prior"])):
                rec = rows[(q, i, tag)]["arms"][arm].get(view)
                if prior is None or rec is None:
                    continue
                tr = trees if view == "model" else [{(y, h): w * prior[y] / d["prior"][y] for (y, h), w in t.items()
                                                     if d["prior"][y]} for t in trees]
                mine = recompute(tr, d["labels"], prior, d["tau"], d["seq_recipients"])
                for k, v in mine.items():
                    rep["checked"] += 1
                    if rec.get(k) is None or abs(float(v) - rec[k]) > 1e-9:
                        rep["mismatch"].append({"unit": [q, i, tag], "arm": arm, "view": view, "metric": k,
                                                "independent": float(v), "record": rec.get(k)})
    (HERE / "results").mkdir(exist_ok=True)
    json.dump(rep, open(HERE / "results" / "audit_independent_v49b.json", "w"), indent=1)
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in rep.items()}, indent=1))


if __name__ == "__main__":
    main()
