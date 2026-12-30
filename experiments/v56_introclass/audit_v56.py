"""V56 audit (V49B section 8): (1) zero-tolerance safety on every unit; (2) independent recomputation (audit_v49.recompute,
no v29 evaluation code) of >= 20 sampled units from the saved execution trees, tolerance 1e-9; (3) the robust trees are
re-audited under EVERY candidate prior on the sampled units.
Usage: audit_v56.py <dev|formal> <n_sample>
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
import gen_v56 as G6  # noqa: E402

GV = G6.bind()
from audit_v49 import cap, okey, recompute  # noqa: E402,F401
import run_v49 as R1  # noqa: E402

RUN = Path(os.environ["V49_RUN_DIR"]).expanduser()
ROB = "R-CG-C[K=5,r=1/10]"
SAFE = ("R_exact", "R_C0.75x3:viol", "PVR")


def view(trees, p, q):
    return [{(y, h): w * q[y] / p[y] for (y, h), w in t.items() if p[y]} for t in trees]


def main():
    layer, n = sys.argv[1], int(sys.argv[2])
    rows = {}
    for f in sorted((RUN / layer).glob("rows_w*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if not r.get("error"):
                rows[(r["q"], r["seed"], r["tau"])] = r
    sample = random.Random("v56/audit").sample(sorted(rows), min(n, len(rows)))
    rep = {"layer": layer, "n_units": len(rows),
           "cgc_model_violating_units": [k for k, r in rows.items() if any(r["arms"]["CG-C"]["model"][m] for m in SAFE)],
           "robust_reference_violating_units": [k for k, r in rows.items()
                                                if r["arms"][ROB]["audit_model"]["joint_mass_gt_0.0"] > 0],
           "n_sample": len(sample), "checked": 0, "mismatch": [], "robust_candidate_audits": 0, "robust_candidate_bad": []}
    for q, i, tag in sample:
        rec = rows[(q, i, tag)]
        tv = F(rec["tau_value"])
        with gzip.open(RUN / f"trees_tau_{tag.replace('/', '-')}" / layer / "trees" /
                       f"q{q}_{i}_{str(tv).replace('/', '-')}.pkl.gz", "rb") as g:
            d = pickle.load(g)
        for arm, trees in d["trees"].items():
            for vw, prior in (("model", d["prior"]), ("test", d["test_prior"])):
                got = rec["arms"][arm].get(vw)
                if prior is None or got is None:
                    continue
                mine = recompute(view(trees, d["prior"], prior), d["labels"], prior, d["tau"], d["seq_recipients"])
                for k, v in mine.items():
                    rep["checked"] += 1
                    if got.get(k) is None or abs(float(v) - got[k]) > 1e-9:
                        rep["mismatch"].append([q, i, tag, arm, vw, k, float(v), got.get(k)])
        inst, a, dr, worlds = GV.instance(q, i, layer=layer, tau=tv)
        ref, cands = R1.candidates(a, dr, worlds, 5, F(1, 10), q, i)
        for c in [ref, *cands]:
            pr = R1.world_prior(worlds, c)
            m = recompute(view(d["trees"][ROB], d["prior"], pr), d["labels"], pr, d["tau"], d["seq_recipients"])
            rep["robust_candidate_audits"] += 1
            if any(m[k] for k in SAFE):
                rep["robust_candidate_bad"].append([q, i, tag])
    json.dump(rep, open(HERE / "results" / f"audit_{layer}_v56.json", "w"), indent=1)
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in rep.items()}, indent=1))


if __name__ == "__main__":
    main()
