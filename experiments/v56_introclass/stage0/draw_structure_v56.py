"""Structure of the planned dev / formal draws (prior and train/test frequencies only; no method is run): draws needed
to fill each quota, repeated (pool, support) instances, instances without any test-part submission in the support."""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run_v56 as V  # noqa: E402

out = {}
for layer in ("dev", "formal"):
    for q in V.GV.QUESTIONS:
        sel, n, nat = V.R.strata(q, layer)
        a = V.GV.RealAsset(q)
        tc = a.freq("test")[0]
        key, full, r = Counter(), Counter(), {}
        rows = []
        for i, L, _ in sel:
            dr, _ = V.GV.draw(V.G6.STREAMS.Random(f"v49/{layer}/{q}/{i}"), a)
            k = (dr["pool"], tuple(sorted(dr["support"])))
            f = (k, dr["progA"], dr["progB"], tuple(dr["others"]))
            nt = sum(tc[v] for v in dr["support"])
            rows.append((L, k, f, nt, len({tuple(a.table[(v, t)] for v in a.progs) for t in dr["pool"]})))
        for L in ("margin", "middle", "none"):
            x = [z for z in rows if z[0] == L]
            r[L] = {"n": len(x), "distinct_pool_support": len({z[1] for z in x}), "distinct_with_askers": len({z[2] for z in x}),
                    "no_test_submission": sum(z[3] == 0 for z in x), "test_submissions_lt5": sum(z[3] < 5 for z in x),
                    "distinct_pool_columns": dict(sorted(Counter(z[4] for z in x).items()))}
        out[f"{layer}/{q}"] = {"draws": n, "natural": nat, **r}
json.dump(out, open(HERE / "DRAW_STRUCTURE_V56.json", "w"), indent=1)
for k, v in out.items():
    if k.startswith("formal"):
        print(k, v["draws"], json.dumps({L: v[L] for L in ("margin", "middle", "none")}))
