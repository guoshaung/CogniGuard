"""事后分析（非预注册）：汇总 per_target.csv.gz -> summary_by_method.csv、paired_v1_to_v2.csv、min_alt_dist.csv。

按种子聚类 bootstrap（10,000 次，随机种子 20261217，百分位 95%），A 与 A-NF 分开；排除生成器结构排除的单位。
运行：/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/posthoc/guess/summarize_guess.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
from collections import defaultdict  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
B, SEED = 10_000, 20261217
METHODS = ("J2|IMM", "J2|OPD", "K2|IMM", "J1|IMM", "J1|OPD", "MOD", "P|IMM", "NONE")
SCOPES = {"ALL": None, "S3": {"S3"}}


def load():
    rows = []
    with gzip.open(RES / "per_target.csv.gz", "rt") as fh:
        for r in csv.DictReader(fh):
            if r["excluded"] == "1":
                continue
            for k in ("bg_post", "bg_prior", "gain", "ratio", "cand_support_mean", "world_support_mean",
                      "nondet_mass", "hcm90", "hcm95", "hcm99", "hcmdet"):
                r[k] = float(r[k])
            for k in ("hc90", "hc95", "hc99", "hcdet", "km2_rec", "n_values"):
                r[k] = int(r[k])
            r["map_on_nondet"] = float(r["map_on_nondet"]) if r["map_on_nondet"] else None
            r["min_alt"] = float(r["min_alt"]) if r["min_alt"] else None
            r["min_alt_world"] = float(r["min_alt_world"]) if r["min_alt_world"] else None
            r["seed"] = int(r["seed"])
            rows.append(r)
    return rows


def unit_table(rows):
    """(layer, method) -> {(seed, tau): unit-level dict}; targets equally weighted (PREREG §6 asset weights)."""
    by = defaultdict(list)
    for r in rows:
        by[(r["layer"], r["method"], r["seed"], r["tau"])].append(r)
    out = defaultdict(dict)
    for (lay, m, s, t), rs in by.items():
        n = len(rs)
        u = {"class": rs[0]["class"], "asset": rs[0]["asset"]}
        for k in ("bg_post", "bg_prior", "gain", "ratio", "cand_support_mean", "hcm90", "hcm95", "hcm99", "hcmdet"):
            u[k] = sum(r[k] for r in rs) / n
        for k in ("hc90", "hc95", "hc99", "hcdet"):
            u[k + "_any"] = float(any(r[k] for r in rs))
            u[k + "_frac"] = sum(r[k] for r in rs) / n
        u["neardet_only_any"] = float(any(r["hc99"] and not r["hcdet"] for r in rs))
        u["nondet_mass"] = sum(r["nondet_mass"] for r in rs) / n
        u["map_nondet_num"] = sum(r["nondet_mass"] * r["map_on_nondet"] for r in rs if r["map_on_nondet"] is not None) / n
        u["max_bg_post"] = max(r["bg_post"] for r in rs)
        ma = [r["min_alt"] for r in rs if r["min_alt"] is not None]
        u["min_alt"] = min(ma) if ma else None
        out[(lay, m)][(s, t)] = u
    return out


def boot(seed_vals, rng_idx):
    """seed_vals: list of (num, den) per seed; ratio-of-sums mean with seed-cluster bootstrap."""
    num = np.array([v[0] for v in seed_vals], float)
    den = np.array([v[1] for v in seed_vals], float)
    est = num.sum() / den.sum() if den.sum() else float("nan")
    if not len(num):
        return est, float("nan"), float("nan")
    idx = make_idx(len(num))                     # rng_idx unused (kept for call compatibility)
    bn, bd = num[idx].sum(1), den[idx].sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        bs = bn / bd
    bs = bs[np.isfinite(bs)]
    return est, float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def make_idx(nseeds):
    rng = np.random.default_rng(SEED)
    return rng.integers(0, nseeds, size=(B, nseeds))


def per_seed(units, key, cond=None, weight=None):
    s = defaultdict(lambda: [0.0, 0.0])
    for (seed, tau), u in units.items():
        if cond and not cond(u):
            continue
        v = u[key] if not callable(key) else key(u)
        if v is None:
            continue
        w = 1.0 if weight is None else weight(u)
        s[seed][0] += v * w
        s[seed][1] += w
    return s


def main():
    rows = load()
    ut = unit_table(rows)
    out = []
    metrics = [("bg_post", "最优猜测成功率（最坏视图，资产等权）"), ("bg_prior", "先验最优猜测成功率"),
               ("gain", "猜测增益 = 后验 − 先验"), ("ratio", "乘性泄露 = 后验 / 先验"),
               ("max_bg_post", "单位内各资产最优猜测成功率的最大值"),
               ("cand_support_mean", "候选支撑大小（分支质量加权）"),
               ("hc90_any", "单位指示：任一资产 MAP ≥ 0.9（新增）"), ("hc95_any", "单位指示：任一资产 MAP ≥ 0.95"),
               ("hc99_any", "单位指示：任一资产 MAP ≥ 0.99"), ("hcdet_any", "单位指示：任一资产确定性重构（MAP = 1）"),
               ("neardet_only_any", "单位指示：某资产 0.99 ≤ MAP < 1 且该资产无确定性重构"),
               ("hc99_frac", "资产比例：MAP ≥ 0.99"), ("hcdet_frac", "资产比例：确定性重构"),
               ("hcm90", "高置信分支质量 θ=0.9"), ("hcm95", "高置信分支质量 θ=0.95"),
               ("hcm99", "高置信分支质量 θ=0.99"), ("hcmdet", "确定性重构分支质量")]
    for (lay, m), units in sorted(ut.items()):
        for scope, cls in SCOPES.items():
            cond = (lambda u: u["class"] in cls) if cls else None
            seeds = sorted({s for (s, _), u in units.items() if not cond or cond(u)})
            idx = make_idx(len(seeds))
            for key, desc in metrics:
                ps = per_seed(units, key, cond)
                est, lo, hi = boot([tuple(ps[s]) for s in seeds if s in ps], idx)
                out.append({"layer": lay, "method": m, "scope": scope, "metric": key, "desc": desc,
                            "n_seeds": len(seeds), "n_units": int(sum(ps[s][1] for s in ps)),
                            "est": round(est, 6), "ci_lo": round(lo, 6), "ci_hi": round(hi, 6)})
            # MAP on non-deterministic branches (mass-weighted ratio)
            s = defaultdict(lambda: [0.0, 0.0])
            for (seed, tau), u in units.items():
                if cond and not cond(u):
                    continue
                s[seed][0] += u["map_nondet_num"]
                s[seed][1] += u["nondet_mass"]
            est, lo, hi = boot([tuple(s[x]) for x in seeds if s[x][1] > 0], make_idx(sum(1 for x in seeds if s[x][1] > 0)))
            out.append({"layer": lay, "method": m, "scope": scope, "metric": "map_on_nondet",
                        "desc": "候选支撑 > 1 的分支上的 MAP（分支质量加权）", "n_seeds": len(seeds), "n_units": "",
                        "est": round(est, 6), "ci_lo": round(lo, 6), "ci_hi": round(hi, 6)})
    with open(RES / "summary_by_method.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)

    # ---- min alternative mass distribution (units: min over views/targets/branches with MAP < 1 of 1 - MAP)
    dist = []
    for (lay, m), units in sorted(ut.items()):
        vals = [u["min_alt"] for u in units.values() if u["min_alt"] is not None]
        if not vals:
            continue
        a = np.array(vals)
        dist.append({"layer": lay, "method": m, "n_units_with_nondet_branch": len(a),
                     "q01": a.min(), "q05": np.percentile(a, 5), "q25": np.percentile(a, 25),
                     "median": np.median(a), "q75": np.percentile(a, 75),
                     "share_le_0.001": float((a <= 0.001 + 1e-12).mean()), "share_le_0.01": float((a <= 0.01 + 1e-12).mean()),
                     "share_le_0.05": float((a <= 0.05 + 1e-12).mean()), "share_le_0.1": float((a <= 0.1 + 1e-12).mean())})
    with open(RES / "min_alt_dist.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dist[0]))
        w.writeheader()
        for d in dist:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in d.items()})

    # ---- paired: targets deterministically reconstructed under the KM-v1 / MOD arm -> what the KM-v2 arm leaves
    tgt = {(r["layer"], r["method"], r["seed"], r["tau"], r["target"]): r for r in rows}
    pairs = []
    for lay in ("A", "ANF"):
        for src, dst in (("J1|IMM", "J2|IMM"), ("J1|OPD", "J2|OPD"), ("MOD", "J2|IMM"), ("NONE", "J2|IMM")):
            keys = [k for k in tgt if k[0] == lay and k[1] == src and tgt[k]["hcdet"] == 1]
            keys = [k for k in keys if (lay, dst, k[2], k[3], k[4]) in tgt]
            if not keys:
                continue
            seeds = sorted({k[2] for k in keys})
            idx = make_idx(len(seeds))
            rec = {"layer": lay, "src": src, "dst": dst, "n_targets": len(keys), "n_seeds": len(seeds)}
            for nm, f in (("dst_det", lambda r: r["hcdet"]), ("dst_hc99", lambda r: r["hc99"]),
                          ("dst_hc95", lambda r: r["hc95"]), ("dst_hc90", lambda r: r["hc90"]),
                          ("dst_bg_post", lambda r: r["bg_post"]), ("src_bg_post", None),
                          ("dst_hcm99", lambda r: r["hcm99"]), ("src_hcmdet", None)):
                s = defaultdict(lambda: [0.0, 0.0])
                for k in keys:
                    r = tgt[(lay, dst, k[2], k[3], k[4])] if f else tgt[k]
                    v = f(r) if f else (r["bg_post"] if nm == "src_bg_post" else r["hcmdet"])
                    s[k[2]][0] += v
                    s[k[2]][1] += 1
                est, lo, hi = boot([tuple(s[x]) for x in seeds], idx)
                rec[nm] = round(est, 6)
                rec[nm + "_lo"] = round(lo, 6)
                rec[nm + "_hi"] = round(hi, 6)
            pairs.append(rec)
    with open(RES / "paired_v1_to_v2.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(pairs[0]))
        w.writeheader()
        w.writerows(pairs)
    # sanity: hcdet (theta = 1) must coincide with the formal KM-v2 event indicator
    mism = sum(1 for r in rows if r["hcdet"] != r["km2_rec"])
    (RES / "sanity.json").write_text(json.dumps({"rows": len(rows), "hcdet_vs_km2_rec_mismatch": mism,
                                                 "J2_any_det": sum(r["hcdet"] for r in rows if r["method"].startswith("J2"))},
                                                ensure_ascii=False, indent=1))
    print("mismatch", mism)


if __name__ == "__main__":
    main()
