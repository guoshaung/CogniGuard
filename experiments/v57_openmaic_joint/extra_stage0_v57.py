"""Stage 0 additions (descriptive): where the B4mix-same outputs of part (b) already occur; offline size and spread of the
H2 difference; ideal-observer guessing without protection against the prior; uncertainty of G1 and of the call counts."""
import glob
import gzip
import json
import os
import pickle
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

from scipy.stats import beta

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import summarize_stage0_v57 as S  # noqa: E402

ds = [pickle.load(gzip.open(f, "rb")) for f in sorted(glob.glob(os.environ["V57_RUN_DIR"] + "/stage0/dev_q*.pkl.gz"))]
src = Counter()
h2, d4, met = defaultdict(list), defaultdict(list), defaultdict(lambda: defaultdict(list))
nk = []
for d in ds:
    t = {m: S.keys_of_tree(d["trees"][m], d["seq"]) for m in S.ONLINE}
    nk.append(len(set().union(*t.values())))
    for x in d["rows"]:
        for o in x["b4_dist"]:
            k = (x["t"], x["r"], x["own"], o)
            src["outputs"] += 1
            src["also positive under CG-C at this state"] += o in x["cg_dist"]
            for m in S.ONLINE:
                src["in tree of " + m] += k in t[m]
    m = d["metrics"]
    h2[d["q"]].append(m["CG-C"]["bgT_post"] - m["J2|IMM"]["bgT_post"])
    d4[d["q"]].append(m["NONE"]["bgT_post"] - m["NONE"]["bgT_prior"])
    for a in m:
        for k in ("bgT_post", "bgS_post", "SU_proxy", "SU_task", "refuse", "R_C0.75x3:viol", "PVR"):
            met[a][k].append(m[a][k])
k = sum(any(r["u"]["no_know"] - r["u"]["joint"] > S.EPS and r["u"]["no_priv"] - r["u"]["joint"] > S.EPS for r in d["rows"]) for d in ds)
n = len(ds)
out = {"b_outputs": dict(src), "H2_ideal_observer": S.half_width(h2, 20), "no_protection_minus_prior_ideal": S.half_width(d4, 5),
       "G1_exact95": [float(beta.ppf(.025, k, n - k + 1)), float(beta.ppf(.975, k + 1, n - k))],
       "answers_formal_range95": [round(80 * (st.mean(nk) + s * 1.96 * st.stdev(nk) * (1 / 20 + 1 / 80) ** .5)) for s in (-1, 1)],
       "model_view_means": {a: {k: round(st.mean([x for x in v if x is not None]), 4) for k, v in dd.items()} for a, dd in met.items()}}
json.dump(out, open(HERE / "results" / "stage0_extra_v57.json", "w"), indent=1)
print(json.dumps(out, indent=1))
