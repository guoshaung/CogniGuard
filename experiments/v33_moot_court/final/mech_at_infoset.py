"""在被拒绝请求的实际信息集上读取冻结 CG-C 的完整机制（所有世界的输出分布），并与独立 LP 最优值比较。"""
import ast, json, sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent; V33 = HERE.parent
for p in (V33/"dev2", V33/"offline", V33/"host"): sys.path.insert(0, str(p))
import memo_net as M, offline_test as OT, service_check as S
out = []
for seed in (733002, 733003):
    inst = M.instance(seed, "E2", k=2); I = inst.I
    trees = OT.DX.run_arm(inst, "CG-C")[1]["trees"]
    gp = OT.DX.run_arm(inst, "GP-C")[1]["trees"]
    traj = json.loads((V33/"results"/f"s6_trajectory_{seed}_nl.json").read_text())["steps"]
    real = [ast.literal_eval(s["cgc_or_none_output"]) for s in traj]
    w0 = S.true_world(seed)
    yt = next(y for y, w in enumerate(inst.worlds) if all(w[k] == w0[k] for k in ("E","C","R","Q","JD")) and w["Z"] == 0)
    for t, (r, tmpl, units) in enumerate(M.REQ[:6]):
        res = {"seed": seed, "step": t+1, "requester": "ABC"[r]}
        for name, tr in (("CG-C", trees), ("GP-C", gp)):
            key = I.key((r,), (yt, tuple(real[:t])))
            G = {nd: w for nd, w in tr[t].items() if I.key((r,), nd) == key}
            if not G:
                res[name] = "infoset not reached under this method"; continue
            z = sum(G.values()); kinds = defaultdict(F); util = F(0); worlds_nonX = set()
            for (y, h), w in tr[t+1].items():
                if (y, h[:-1]) in G:
                    o = h[-1][1]; kinds[o[0]] += w
                    util += w * (1 if o[0] == "R" else (F(1, 2) if o[0] == "D" else 0))
                    if o[0] != "X": worlds_nonX.add(y)
            res[name] = {"output_mass": {k: round(float(v/z), 4) for k, v in kinds.items()}, "expected_utility": round(float(util/z), 4),
                         "worlds_with_nonrefusal": len(worlds_nonX), "worlds_in_infoset": len({y for y, _ in G})}
        out.append(res); print(res, flush=True)
(V33/"results"/"final_cgc_mechanism_at_refused_infosets.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
