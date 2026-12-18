"""事后分析（非预注册）：EduJoint 第一阶段的猜测成功率 / MAP / 候选支撑 / 高置信重构。

只读：正式原始轨迹 /Users/MBP/Exp/CogniGuard/.project/raw_v27/phase1/<layer>/<seed>_<tau>/<method>.pkl.gz（最终执行树），
实例由 run_phase1.make_instance 确定性重建（只重建实例，不重跑任何方法）。不修改任何已有文件。
输出（只含汇总，不含原始轨迹）：experiments/v27/posthoc/guess/results/per_target.csv.gz（逐单位 × 方法 × 目标）
                               experiments/v27/posthoc/guess/results/branch_hist.csv（分支级直方汇总）

运行（worktree 根目录，单进程）：
    PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B \
        experiments/v27/posthoc/guess/guess_metrics.py [--limit N]
口径见 GUESS_ANALYSIS.md §0。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse  # noqa: E402
import csv  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[2]
sys.path.insert(0, str(EXP / "v27" / "scale"))
sys.path.insert(0, str(EXP / "v27" / "cases"))
sys.path.insert(0, str(EXP / "v27" / "prereg"))
import algos_fast  # noqa: E402,F401  (path setup, read-only)
import run_phase1 as RP  # noqa: E402  (read-only import: make_instance, raw_path)
from km2 import init_key, km2_key  # noqa: E402

UNITS = EXP / "v27" / "prereg" / "results" / "phase1" / "units.jsonl"
OUT = HERE / "results"
METHODS = ("J2|IMM", "J2|OPD", "K2|IMM", "J1|IMM", "J1|OPD", "MOD", "P|IMM", "NONE")
THETAS = (F(9, 10), F(95, 100), F(99, 100), F(1))
# histogram bins for alt = 1 - MAP on non-deterministic branches (mass-weighted)
ALT_BINS = (F(0), F(1, 10000), F(1, 1000), F(1, 100), F(5, 100), F(1, 10), F(1, 2), F(1))


def target_partition(inst):
    """{tid: {y: value-atom key}} from the KM-v2 model's ('tgt', tid, v) atoms."""
    out = defaultdict(dict)
    for a, ys in inst.M.atoms.items():
        if isinstance(a, tuple) and a and a[0] == "tgt":
            for y in ys:
                out[a[1]][y] = a[2]
    return out


def analyse_tree(inst, tree, tparts, hist):
    I = inst.I
    res = {}
    views = I.views_comb
    for tid, tv in tparts.items():
        per_view = []
        for c in views:
            groups = defaultdict(lambda: defaultdict(F))
            for nd, w in tree.items():
                if w:
                    groups[km2_key(I, c, nd)][nd[0]] += w
            # initial cells (prior) of this view
            cells = defaultdict(lambda: defaultdict(F))
            for y in I.Y:
                if I.prior[y] > 0:
                    cells[init_key(I, c, y)][y] += I.prior[y]
            cell_map = {}
            bg_prior = F(0)
            for ik, wy in cells.items():
                z = sum(wy.values())
                pv = defaultdict(F)
                for y, w in wy.items():
                    pv[tv[y]] += w
                m = max(pv.values()) / z
                cell_map[ik] = m
                bg_prior += z * m
            bg = F(0)
            hc = {th: False for th in THETAS}
            hcm = {th: F(0) for th in THETAS}
            min_alt = None            # min over branches with MAP < 1 of (1 - MAP)
            min_alt_world = None      # min single non-MAP world posterior over such branches
            nvals_w = nworlds_w = F(0)
            nd_mass = F(0)            # mass of branches with candidate support > 1
            map_nd = F(0)             # sum P(b)*MAP_b over branches with support > 1
            for k, wy in groups.items():
                z = sum(wy.values())
                pv = defaultdict(F)
                for y, w in wy.items():
                    pv[tv[y]] += w
                vmap, mw = max(pv.items(), key=lambda kv: (kv[1], repr(kv[0])))
                m = mw / z
                bg += z * m
                nvals_w += z * len(pv)
                nworlds_w += z * len(wy)
                pre = cell_map[k[0]]
                for th in THETAS:
                    if m >= th and pre < th:
                        hc[th] = True
                        hcm[th] += z
                if m < 1:
                    nd_mass += z
                    map_nd += z * m
                    alt = 1 - m
                    aw = min(w for y, w in wy.items() if tv[y] != vmap) / z
                    min_alt = alt if min_alt is None else min(min_alt, alt)
                    min_alt_world = aw if min_alt_world is None else min(min_alt_world, aw)
                    if pre < 1:
                        for i in range(len(ALT_BINS) - 1):
                            if ALT_BINS[i] < alt <= ALT_BINS[i + 1] or (i == 0 and alt == 0):
                                hist[(tid, i)] += z / len(views)     # per view (views averaged)
                                break
            per_view.append({"view": c, "bg_post": bg, "bg_prior": bg_prior, "hc": hc, "hcm": hcm,
                             "min_alt": min_alt, "min_alt_world": min_alt_world, "nvals": nvals_w,
                             "nworlds": nworlds_w, "nd_mass": nd_mass, "map_nd": map_nd,
                             "n_tvals": len(set(tv.values()))})
        res[tid] = per_view
    return res


def row_from(per_view, base):
    worst = max(per_view, key=lambda d: (d["bg_post"] - d["bg_prior"], d["bg_post"]))
    r = dict(base)
    r.update({
        "n_values": worst["n_tvals"],
        "worst_view": "+".join(map(str, worst["view"])),
        "bg_post": float(worst["bg_post"]), "bg_prior": float(worst["bg_prior"]),
        "gain": float(worst["bg_post"] - worst["bg_prior"]),
        "ratio": float(worst["bg_post"] / worst["bg_prior"]),
        "cand_support_mean": float(worst["nvals"]), "world_support_mean": float(worst["nworlds"]),
        "nondet_mass": float(worst["nd_mass"]),
        "map_on_nondet": float(worst["map_nd"] / worst["nd_mass"]) if worst["nd_mass"] else "",
    })
    for th, nm in zip(THETAS, ("90", "95", "99", "det")):
        r[f"hc{nm}"] = int(any(d["hc"][th] for d in per_view))
        r[f"hcm{nm}"] = float(max(d["hcm"][th] for d in per_view))
    ma = [d["min_alt"] for d in per_view if d["min_alt"] is not None]
    maw = [d["min_alt_world"] for d in per_view if d["min_alt_world"] is not None]
    r["min_alt"] = float(min(ma)) if ma else ""
    r["min_alt_world"] = float(min(maw)) if maw else ""
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    units, km = [], {}
    for line in UNITS.read_text().splitlines():
        d = json.loads(line)
        if d.get("dry"):
            continue
        if d["method"] == "_unit":
            units.append(d)
        elif d["method"] in METHODS:
            km[(d["layer"], d["seed"], d["tau"], d["method"])] = d
    units.sort(key=lambda d: (d["layer"], d["seed"], d["tau"]))
    if args.limit:
        units = units[:args.limit]
    c0, t0 = time.process_time(), time.time()
    rows = []
    hist = defaultdict(F)
    for i, u in enumerate(units):
        lay, seed, tau = u["layer"], u["seed"], u["tau"]
        inst, _ = RP.make_instance(lay, seed, F(tau), False)
        tparts = target_partition(inst)
        assert set(tparts) == set(u["targets"]), (seed, list(tparts), u["targets"])
        for m in METHODS:
            if (lay, seed, tau, m) not in km:
                continue
            rp = RP.raw_path("phase1", lay, seed, F(tau), m)
            with gzip.open(rp, "rb") as fh:
                raw = pickle.load(fh)
            tree = raw["trees"][-1]
            hh = defaultdict(F)
            res = analyse_tree(inst, tree, tparts, hh)
            rec = km[(lay, seed, tau, m)]
            for tid, pv in res.items():
                base = {"layer": lay, "seed": seed, "tau": tau, "method": m, "class": u["class"],
                        "asset": u["asset"], "excluded": int(bool(u["excluded"])), "target": tid,
                        "km2_rec": int(bool(rec["asset"]["rec"].get(tid))), "km2_mass_unit": float(F(rec["km2_mass"]))}
                rows.append(row_from(pv, base))
            for (tid, b), w in hh.items():
                hist[(lay, m, b)] += w / len(tparts)        # per-unit mass, targets equally weighted
        if (i + 1) % 200 == 0:
            print(f"{i + 1}/{len(units)} cpu={time.process_time() - c0:.1f}s wall={time.time() - t0:.1f}s", flush=True)
    with gzip.open(OUT / "per_target.csv.gz", "wt", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    nunits = defaultdict(int)
    for u in units:
        nunits[u["layer"]] += 1
    with open(OUT / "branch_hist.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["layer", "method", "alt_lo_excl", "alt_hi_incl", "mean_mass_per_unit_target"])
        for (lay, m, b), v in sorted(hist.items()):
            w.writerow([lay, m, float(ALT_BINS[b]), float(ALT_BINS[b + 1]), float(v / nunits[lay])])
    meta = {"units": len(units), "rows": len(rows), "cpu_s": time.process_time() - c0, "wall_s": time.time() - t0,
            "methods": METHODS, "note": "事后分析（非预注册）；只重建实例，未重跑方法"}
    (OUT / "run_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(meta)


if __name__ == "__main__":
    main()
