"""v30 交稿前审计 · 第 4 项附带：DEV_RESULTS_V30 §6.C（控制器先验失配）用到了同一个 _model_post 缓存，
这里在每个（方法, 联盟）前清空缓存后重算这些量（开发宇宙，只读），与原 diag_amp_summary.json 比较。"""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "rp"))
import numpy as np  # noqa: E402
import evalx as E  # noqa: E402
import mech as M  # noqa: E402

T = 0.75


def main():
    S = E.prepare("oulad", "S1", "dev")
    old = json.loads((HERE / "results/dev/diag/diag_amp_summary.json").read_text())
    out = {}
    for meth, par in (("NONE", None), ("P2", 0.75), ("E1", 0.5), ("P2", 0.7)):
        pols = {i: E.make_policy(S["worlds"][i], meth, par, M.unit_mi_order(S["worlds"][i])[0]) for i in S["insts"]}
        dists = {(i, x): pols[i].dist(x) for i in S["insts"] for x in M.XS}
        key = f"{meth}:{par}"
        for c in ((0,), (0, 1), (0, 2), (0, 1, 2)):
            E._POST_CACHE.clear()
            ck = "".join(map(str, c))
            cnt = defaultdict(lambda: np.zeros(2))
            for r in S["parts"]["atk"]:
                dv = defaultdict(float)
                for tr, pp in dists[(r["inst"], r["x"])].items():
                    dv[M.view(tr, c)] += pp
                for v, pp in dv.items():
                    cnt[(r["inst"], v)][r["s"]] += pp
            tot = sum(a.sum() for a in cnt.values())
            gap = over = 0.0
            mp = []
            for (inst, v), a in cnt.items():
                pm = E._model_post(S, pols, dists, inst, v, c)
                mp.append(pm)
                fr = a[1] / a.sum()
                gap += a.sum() * abs(fr - pm)
                over += a.sum() * (fr > T and pm <= T + 1e-9)
            o = old.get(key, {}).get(ck, {})
            out[f"{key}|{ck}"] = {"gap_clean": gap / tot, "gap_old": o.get("model_vs_emp_abs_gap"),
                                  "over_clean": over / tot, "over_old": o.get("mass_emp_gt_0.75_model_le_0.75"),
                                  "model_max_post_clean": float(max(max(q, 1 - q) for q in mp)),
                                  "model_max_post_old": o.get("model_max_post")}
    (HERE / "audit/diag_prior_recheck.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()})


if __name__ == "__main__":
    main()
