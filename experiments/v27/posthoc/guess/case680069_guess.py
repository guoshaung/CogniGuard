"""事后分析（非预注册）：开发实例 680069 的 "1/874" 替代世界与最优猜测成功率。

重跑 J1|IMM、J2|IMM（v26 algos，κ = 999/1000，与 export_cases.py 相同配置；24 个世界，秒级），
并用 KM-v2 观察键计算各视图各分支的 MAP、候选支撑、最小替代世界质量；另还原 export_cases 中
"KM-v2 反事实信道"（J1 信息集上的 cf_v2_choice）分支的后验。只读 import，不改任何已有文件。
输出：experiments/v27/posthoc/guess/results/case680069_branches.csv、case680069_summary.json
运行：PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/posthoc/guess/case680069_guess.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
import json  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[2]
sys.path.insert(0, str(EXP / "v26_algo" / "impl"))
import algos as A  # noqa: E402
from km2 import km2_key  # noqa: E402

SEED = 680069
CASE_JSON = EXP / "v27" / "cases" / "results" / "case_680069.json"
OUT = HERE / "results"


def tparts(inst):
    out = defaultdict(dict)
    for a, ys in inst.M.atoms.items():
        if a[0] == "tgt":
            for y in ys:
                out[a[1]][y] = a[2]
    return out


def branches(inst, tree, tp, method):
    I = inst.I
    rows = []
    for c in I.views_comb:
        g = defaultdict(lambda: defaultdict(F))
        for nd, w in tree.items():
            if w:
                g[km2_key(I, c, nd)][nd[0]] += w
        for k, wy in g.items():
            z = sum(wy.values())
            for tid, tv in tp.items():
                pv = defaultdict(F)
                for y, w in wy.items():
                    pv[tv[y]] += w
                v, mw = max(pv.items(), key=lambda kv: (kv[1], kv[0]))
                alts = {y: w / z for y, w in wy.items() if tv[y] != v}
                rows.append({"method": method, "view": "+".join(map(str, c)),
                             "obs": ";".join(f"{t}:{o[0]}:{o[1] if len(o) > 1 else ''}={o[2] if len(o) > 2 else ''}"
                                             for t, o in k[1]),
                             "branch_mass": str(z), "target": tid, "map_value": v, "map": str(mw / z),
                             "map_float": float(mw / z), "cand_support": len(pv), "world_support": len(wy),
                             "alt_worlds": " ".join(f"{y}:{p}" for y, p in sorted(alts.items())),
                             "min_alt_world": str(min(alts.values())) if alts else ""})
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    inst = A.new_dev_instance(SEED)
    tp = tparts(inst)
    ctx = A.Ctx(inst)
    res = {}
    for nm, cfg in (("J1|IMM", A.Cfg("v1", "IMMEDIATE", "joint")), ("J2|IMM", A.Cfg("v2", "IMMEDIATE", "joint")),
                    ("NONE-like P|IMM", A.Cfg("v1", "IMMEDIATE", "prob"))):
        trees, _, _ = A.build(ctx, inst.seq, cfg)
        res[nm] = trees
    assert A.KAPPA_DEV == F(999, 1000)
    rows = []
    for nm in ("J1|IMM", "J2|IMM"):
        rows += branches(inst, res[nm][-1], tp, nm)
    # best-guess success per (method, view, target) and prior
    summ = {}
    for nm in ("J1|IMM", "J2|IMM"):
        for c in ("0", "1", "0+1"):
            for tid in tp:
                rs = [r for r in rows if r["method"] == nm and r["view"] == c and r["target"] == tid]
                bg = sum(F(r["branch_mass"]) * F(r["map"]) for r in rs)
                hc = sum(F(r["branch_mass"]) for r in rs if F(r["map"]) >= F(99, 100))
                det = sum(F(r["branch_mass"]) for r in rs if F(r["map"]) == 1)
                summ[f"{nm}|view{c}|{tid}"] = {"best_guess": str(bg), "best_guess_f": float(bg),
                                               "mass_MAP>=0.99": str(hc), "mass_MAP=1": str(det),
                                               "max_MAP": str(max(F(r["map"]) for r in rs))}
    prior = {}
    for tid, tv in tp.items():
        pv = defaultdict(F)
        for y in inst.I.Y:
            pv[tv[y]] += inst.I.prior[y]
        prior[tid] = str(max(pv.values()))
    # counterfactual channel (export_cases cf_v2_choice) on J1's step-2 information set of student A
    d = json.loads(CASE_JSON.read_text())
    blk = d["J1_blocked_by_KM2"][0]
    ch = blk["cf_v2_choice"]["channel"]
    J1 = res["J1|IMM"]
    I = inst.I
    key = (tuple(blk["key"][0]), tuple((t, tuple(o)) for t, o in blk["key"][1]))
    G = {nd: w for nd, w in J1[2].items() if I.key((0,), nd) == key}
    assert sum(G.values()) == F(blk["mass"]), (sum(G.values()), blk["mass"])
    wy = defaultdict(F)
    for (y, _), w in G.items():
        wy[y] += w
    deg = "('D', 'nfail1', 0)"
    post = {y: wy[y] * F(ch[str(y)].get(deg, "0")) for y in wy}
    post = {y: p for y, p in post.items() if p}
    z = sum(post.values())
    post = {y: p / z for y, p in post.items()}
    cf = {"infoset_mass": blk["mass"], "infoset_world_weights": {y: str(w) for y, w in sorted(wy.items())},
          "degrade_prob": {y: ch[str(y)].get(deg, "0") for y in sorted(wy)},
          "branch_mass": str(z), "posterior": {y: str(p) for y, p in sorted(post.items())},
          "targets_by_world": {y: {t: tp[t][y] for t in tp} for y in sorted(post)}}
    for t in tp:
        pv = defaultdict(F)
        for y, p in post.items():
            pv[tp[t][y]] += p
        cf[f"MAP_{t}"] = str(max(pv.values()))
    out = {"note": "事后分析（非预注册）；开发实例，非正式种子", "seed": SEED, "kappa": "999/1000", "prior_MAP": prior,
           "counterfactual_branch": cf, "actual_runs": summ}
    (OUT / "case680069_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    with open(OUT / "case680069_branches.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(out, ensure_ascii=False, indent=1)[:6000])


if __name__ == "__main__":
    main()
