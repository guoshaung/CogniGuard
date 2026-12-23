"""v36 EduJoint 风险—服务权衡补充分析（冻结对象；规则见 PROTOCOL_V36.md）。

读 results/runs/{sel,main}/units_w*.jsonl，写 results/analysis/：
  audit.json                 完整性、错误、覆盖率一致性、v29 复现审计（执行树哈希）
  points_{sel,main}.csv      每个配置：风险与服务指标均值（main 另附种子聚类 bootstrap 95% 区间与零事件精确上界）
  T1_service_normalised.csv  主队列归一化服务指标（各方法的 v29 正式参数 + 全部拒绝 / 无信息 / 无保护）
  T2_fixed_service.csv       固定服务要求（U_ret 下限）→ 各方法在选择段选点 → 主队列风险
  T3_fixed_risk.csv          固定外部安全要求 → 各方法在选择段选点 → 主队列服务
  T5_dual.csv                资产与隐私双重要求（T3 的子集，单列）
  T4_curves.csv              全部网格点的主队列 (U_ret, 风险) 作图数据与区间
  paired_selected.csv        T2 / T3 中 CogniGuard 选点对每个方法选点的配对差（Holm，按表分族）
  paired_cg_vs_gp.csv        同参数 CogniGuard 与通用概率控制的配对差（Holm，族 = 全部同参数点 × 2 指标）
  oracle_main_screen.csv     描述性：直接在主队列上筛选全部网格点（过于乐观，不作结论）
  per_unit_ratio.csv         逐实例归一化比值的分布（次要口径）
    nice -n 19 <python> -B experiments/v36_edujoint_tradeoff/analyze_v36.py
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import beta

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
RUNS = HERE / "results" / "runs"
OUT = HERE / "results" / "analysis"
V29_UNITS = [Path("/Users/MBP/Exp/CogniGuard/worktrees/v29-cgc/experiments/v29_cgc/results/formal") / f"units_w{i}.jsonl"
             for i in (0, 1)]
B, RNG_SEED = 10_000, 20261223
DEN_MIN = 0.02                       # U_ret denominator rule (same value as v30 EVAL_METRICS §U)
TIE = 1e-9
sys.path.insert(0, str(HERE))
from run_v36 import GRID as _GRID  # noqa: E402
GRID_NAMES = list(_GRID)

FAMILY = {"CG-C": "CogniGuard", "GP-C": "Generic probabilistic control", "CG-A": "Absolute cap only",
          "CG-B": "Relative cap only", "J2": "Reconstruction-level joint control", "K2": "Knowledge-only",
          "P": "Privacy-only", "MOD": "Independent combination", "J1": "Label-level joint control",
          "NONE": "No protection", "ALLX": "Refuse all", "NOINFO": "No-information reply"}
FORMAL = {"CG-C": "CG-C[th=3/4,lam=3]", "GP-C": "GP-C[th=3/4,lam=3]", "CG-A": "CG-A[th=3/4]", "CG-B": "CG-B[lam=3]",
          "J2": "J2[kappa=999/1000]", "K2": "K2[kappa=999/1000]", "P": "P[tau_scale=1]", "MOD": "MOD", "J1": "J1",
          "NONE": "NONE", "ALLX": "ALLX", "NOINFO": "NOINFO"}
V29_ARM = {"CG-C[th=3/4,lam=3]": "CG-C", "GP-C[th=3/4,lam=3]": "GP-C", "CG-A[th=3/4]": "CG-A", "CG-B[lam=3]": "CG-B",
           "J2[kappa=999/1000]": "J2|IMM", "K2[kappa=999/1000]": "K2|IMM", "P[tau_scale=1]": "P|IMM", "NONE": "NONE",
           "MOD": "MOD", "J1": "J1|IMM"}
REFERENCE = {"NONE", "ALLX", "NOINFO"}
RISK_MEAN = ["guess_rate", "priv_gain", "ARR_exact", "rec_0.9", "rec_0.75", "viol", "strict_viol", "PVR", "refuse"]
EXIST = {"exact": "ex_exact", "rec_0.9": "ex_rec_0.9", "rec_0.75": "ex_rec_0.75", "viol_C0.75x3": "ex_viol",
         "viol_C0.5x2": "ex_strict_viol", "PVR": "PVR"}
U_FLOORS = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
G_CAPS = (0.40, 0.45, 0.50, 0.55, 0.60)
A_CAPS = (0.005, 0.01, 0.015, 0.02)


# ------------------------------------------------------------------------------------------------ requirements
def requirements():
    """name -> (kind, test(point) -> bool). Uniform external requirements, identical for every method."""
    R = {}
    z = lambda k: (lambda p: p["units_" + k] == 0)                                                     # noqa: E731
    R["A1 no exact reconstruction"] = ("asset", z("exact"))
    R["A2 no high-confidence recovery (q>=0.9)"] = ("asset", z("rec_0.9"))
    R["A2s no recovery at q>=0.75 (sensitivity)"] = ("asset", z("rec_0.75"))
    for g in G_CAPS:
        R[f"A3 asset guessing <= {g:.2f}"] = ("asset", lambda p, g=g: p["guess_rate"] <= g + TIE)
    R["A4 recovery cap C(0.75,3) (= CogniGuard's own cap; circular)"] = ("asset", z("viol_C0.75x3"))
    R["A4s stricter recovery cap C(0.5,2)"] = ("asset", z("viol_C0.5x2"))
    R["P1 privacy posterior bound (no unit with PVR>0)"] = ("privacy", z("PVR"))
    for a in A_CAPS:
        R[f"P2 attribute-inference gain <= {a:.3f}"] = ("privacy", lambda p, a=a: p["priv_gain"] <= a + TIE)
    dual = {}
    for an in ("A1 no exact reconstruction", "A2 no high-confidence recovery (q>=0.9)",
               "A4 recovery cap C(0.75,3) (= CogniGuard's own cap; circular)", "A4s stricter recovery cap C(0.5,2)") + \
            tuple(f"A3 asset guessing <= {g:.2f}" for g in G_CAPS):
        for pn in ("P1 privacy posterior bound (no unit with PVR>0)",) + tuple(f"P2 attribute-inference gain <= {a:.3f}"
                                                                             for a in (0.01,)):
            dual[f"{an} AND {pn}"] = ("dual", lambda p, x=R[an][1], y=R[pn][1]: x(p) and y(p))
    R.update(dual)
    return R


# ------------------------------------------------------------------------------------------------ loading
def load(tag):
    rows = []
    for f in sorted((RUNS / tag).glob("units_w*.jsonl")):
        rows += [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    for r in rows:
        r["source"] = "v36"
    return rows


def load_v29_formal():
    """PROTOCOL §2: on the main segment the ten v29 formal configurations are taken from the v29 formal records
    (identical code; reproduction audited on 703000–703049).  Converted to the v36 flat metric names."""
    sys.path.insert(0, str(HERE))
    from run_v36 import MET  # noqa: E402  (same flat map as the runner)
    inv = {v: k for k, v in V29_ARM.items()}
    rows = []
    for p in V29_UNITS:
        with open(p) as fh:
            for line in fh:
                d = json.loads(line)
                if d["layer"] != "A" or d["arm"] not in inv:
                    continue
                sec = {"eval": d.get("eval") or {}, "eval_v2": d.get("eval_v2") or {}, "bayes": d.get("bayes") or {}}
                r = {"segment": "main", "seed": d["seed"], "tau": d["tau"], "config": inv[d["arm"]],
                     "method": inv[d["arm"]].split("[")[0], "error": None, "task_coverage": d["task_coverage"],
                     "tree_sha": d["tree_sha"], "stats_cg": d.get("stats_cg") or {}, "cpu_run_s": d.get("cpu_s"),
                     "cpu_eval_s": None, "source": "v29"}
                for m, (sc, k) in MET.items():
                    v = sec[sc].get(k)
                    r[m] = None if v is None else float(v)
                rows.append(r)
    return rows


def index(rows):
    U = defaultdict(dict)                 # config -> (seed, tau) -> row
    dup = 0
    for r in rows:
        k = (r["seed"], r["tau"])
        dup += k in U[r["config"]]
        U[r["config"]][k] = r
    return U, dup


def audit(tag, rows, U, dup):
    seeds = sorted({r["seed"] for r in rows})
    keys = {(s, t) for s in seeds for t in ("1/2", "3/4")}
    a = {"segment": tag, "n_rows": len(rows), "n_seeds": len(seeds), "duplicates": dup,
         "errors": {c: sum(1 for r in d.values() if r.get("error")) for c, d in U.items()},
         "bayes_errors": {c: sum(1 for r in d.values() if r.get("error_bayes")) for c, d in U.items()},
         "incomplete_configs": {c: len(keys - set(d)) for c, d in U.items() if keys - set(d)}}
    a["errors"] = {c: v for c, v in a["errors"].items() if v}
    a["bayes_errors"] = {c: v for c, v in a["bayes_errors"].items() if v}
    covbad = 0
    for k in keys:
        covs = {round(d[k]["task_coverage"], 12) for d in U.values() if k in d and not d[k].get("error")}
        covbad += len(covs) > 1
    a["units_with_inconsistent_coverage"] = covbad
    a["units_coverage0"] = sum(1 for k in keys if k in U["NONE"] and U["NONE"][k]["task_coverage"] == 0)
    cg_cap = sum(1 for k, r in U.get(FORMAL["CG-C"], {}).items()
                 if (r.get("stats_cg") or {}).get("cur_above_cap", 0) or r.get("viol") or r.get("ARR_exact") or r.get("PVR"))
    a["cgc_formal_own_cap_or_exact_or_PVR_events"] = cg_cap
    if tag == "repro":
        ref = {}
        for p in V29_UNITS:
            with open(p) as fh:
                for line in fh:
                    d = json.loads(line)
                    if d["layer"] == "A":
                        ref[(d["seed"], d["tau"], d["arm"])] = d["tree_sha"]
        rep = {}
        for c, arm in list(V29_ARM.items()) + [("ALLX", "ALLX"), ("NOINFO", "NOINFO")]:
            same = diff = noref = 0
            for (s, t), r in U.get(c, {}).items():
                h = ref.get((s, t, arm))
                if h is None:
                    noref += 1
                elif h == r.get("tree_sha"):
                    same += 1
                else:
                    diff += 1
            rep[c] = {"same": same, "different": diff, "no_v29_reference": noref}
        a["v29_reproduction"] = rep
    return a


# ------------------------------------------------------------------------------------------------ aggregation
class Seg:
    def __init__(self, tag, U):
        self.tag, self.U = tag, U
        self.seeds = sorted({s for d in U.values() for s, _ in d})
        self.si = {s: i for i, s in enumerate(self.seeds)}
        self.keys = [(s, t) for s in self.seeds for t in ("1/2", "3/4")]
        self.cov = np.array([U["NONE"][k]["task_coverage"] > 0 for k in self.keys])
        self.sid = np.array([self.si[s] for s, _ in self.keys])
        self.ns = len(self.seeds)

    def vec(self, c, m):
        d = self.U[c]
        return np.array([np.nan if (k not in d or d[k].get("error") or d[k].get(m) is None) else float(d[k][m])
                         for k in self.keys])

    def seed_sums(self, v, mask):
        ok = mask & ~np.isnan(v)
        return np.bincount(self.sid, np.where(ok, v, 0.0), self.ns), np.bincount(self.sid, ok.astype(float), self.ns)

    def point(self, c):
        p = {"config": c, "method": c.split("[")[0], "family": FAMILY[c.split("[")[0]]}
        full = np.ones(len(self.keys), bool)
        for m in RISK_MEAN:
            v = self.vec(c, m)
            p[m] = float(np.nanmean(v))
        for name, k in EXIST.items():
            v = self.vec(c, k)
            p["units_" + name] = int(np.nansum(v > 0))
        for m in ("SU_task", "SSU_risk_task"):
            v = self.vec(c, m)
            p[m] = float(np.nanmean(np.where(self.cov, v, np.nan)))
        su, sx, sn = (self.vec(x, "SU_task") for x in (c, "ALLX", "NONE"))
        m = self.cov & ~np.isnan(su)
        den = sn[m].mean() - sx[m].mean()
        p["U_den"] = float(den)
        p["U_ret"] = float((su[m].mean() - sx[m].mean()) / den) if den >= DEN_MIN else None
        p["U_ret_status"] = "ok" if den >= DEN_MIN else "undefined_small_denominator"
        p["n_units"] = int((~np.isnan(self.vec(c, "guess_rate"))).sum())
        p["n_units_task"] = int(m.sum())
        p["n_errors"] = int(sum(1 for r in self.U[c].values() if r.get("error")))
        cr, ce = self.vec(c, "cpu_run_s"), self.vec(c, "cpu_eval_s")
        p["cpu_s_per_unit"] = float(np.nanmean(cr + np.nan_to_num(ce)))
        p["cpu_source"] = "v29 record (controller only)" if np.isnan(ce).all() else "v36 (controller + evaluation)"
        return p

    def boot(self, c, rng_idx):
        """seed-cluster bootstrap 95% intervals for the main metrics of config c (same resamples for every config)."""
        out = {}
        for m in RISK_MEAN:
            s, n = self.seed_sums(self.vec(c, m), np.ones(len(self.keys), bool))
            b = s[rng_idx].sum(1) / n[rng_idx].sum(1)
            out[m + "_lo"], out[m + "_hi"] = float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))
        for m in ("SU_task", "SSU_risk_task"):
            s, n = self.seed_sums(self.vec(c, m), self.cov)
            b = s[rng_idx].sum(1) / n[rng_idx].sum(1)
            out[m + "_lo"], out[m + "_hi"] = float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))
        b = self.uret_boot(c, rng_idx)
        if b is not None:
            out["U_ret_lo"], out["U_ret_hi"] = float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5))
        n = len(self.keys)
        for name, k in EXIST.items():
            x = int(np.nansum(self.vec(c, k) > 0))
            out[f"units_{name}_cp_hi"] = 1.0 if x == n else float(beta.ppf(.975, x + 1, n - x))
        return out

    def uret_boot(self, c, rng_idx):
        su, sx, sn = (self.vec(x, "SU_task") for x in (c, "ALLX", "NONE"))
        m = self.cov & ~np.isnan(su)
        S = [self.seed_sums(v, m)[0] for v in (su, sx, sn)]
        n = self.seed_sums(su, m)[1]
        tot = [s[rng_idx].sum(1) for s in S]
        nn = n[rng_idx].sum(1)
        den = (tot[2] - tot[1]) / nn
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(den >= DEN_MIN, (tot[0] - tot[1]) / nn / den, np.nan)

    def per_unit_ratio(self, c):
        su, sx, sn = (self.vec(x, "SU_task") for x in (c, "ALLX", "NONE"))
        d = sn - sx
        m = self.cov & ~np.isnan(su)
        ok = m & (d >= DEN_MIN)
        r = (su[ok] - sx[ok]) / d[ok]
        return {"config": c, "n_task_units": int(m.sum()), "n_den_zero": int((m & (d == 0)).sum()),
                "n_den_near_zero_(0,0.02)": int((m & (d > 0) & (d < DEN_MIN)).sum()),
                "n_den_negative": int((m & (d < 0)).sum()), "n_used": int(ok.sum()),
                "mean_ratio": float(r.mean()) if r.size else None, "median_ratio": float(np.median(r)) if r.size else None,
                "share_below_0": float((r < 0).mean()) if r.size else None,
                "share_above_1": float((r > 1).mean()) if r.size else None,
                "min_ratio": float(r.min()) if r.size else None, "max_ratio": float(r.max()) if r.size else None,
                "mean_abs_gain_SU_minus_refuse": float(np.nanmean((su - sx)[m]))}


def write(name, rows):
    if not rows:
        return
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(OUT / name, "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def holm(ps):
    ps = np.asarray(ps, float)
    o = np.argsort(ps)
    adj, run = np.empty(len(ps)), 0.0
    for r, i in enumerate(o):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    return adj


def bp(b):
    b = b[~np.isnan(b)]
    return float(min(1.0, 2 * min((b <= 0).mean(), (b >= 0).mean()))) if b.size else float("nan")


# ------------------------------------------------------------------------------------------------ selection
def select(points_sel, methods, feasible, objective):
    """per method: among its grid points feasible on the selection segment, best by objective (tuple, lower = better),
    ties broken by grid order.  Returns {method: config or None}."""
    out = {}
    for meth in methods:
        cand = [p for p in points_sel if p["method"] == meth and feasible(p)]
        out[meth] = min(cand, key=objective)["config"] if cand else None
    return out


def main():
    global OUT
    debug = "--debug-pilot" in sys.argv          # pipeline test on the pilot segment only (numbers not used anywhere)
    if debug:
        OUT = HERE / "results" / "debug_pilot_analysis"
    OUT.mkdir(parents=True, exist_ok=True)
    segs, audits = {}, {}
    for tag in ("sel", "main"):
        if debug:
            rows = [r for r in load("pilot") if r["config"] in GRID_NAMES]
        else:
            rows = load(tag) + (load_v29_formal() if tag == "main" else [])
        U, dup = index(rows)
        audits[tag] = audit(tag, rows, U, dup)
        segs[tag] = Seg(tag, U)
    rr = [] if debug else load("repro")
    Ur, dr = index(rr)
    audits["repro"] = audit("repro", rr, Ur, dr)
    (OUT / "audit.json").write_text(json.dumps(audits, indent=1))
    S, M = segs["sel"], segs["main"]
    configs = list(M.U)
    order = {c: i for i, c in enumerate(configs)}
    rng = np.random.default_rng(RNG_SEED)
    idx = rng.integers(0, M.ns, size=(B, M.ns))
    PS = {c: S.point(c) for c in configs}
    PM = {c: {**M.point(c), **M.boot(c, idx)} for c in configs}
    write("points_sel.csv", list(PS.values()))
    write("points_main.csv", list(PM.values()))
    write("per_unit_ratio.csv", [M.per_unit_ratio(c) for c in configs])
    methods = list(dict.fromkeys(p["method"] for p in PM.values()))

    # T1: formal parameters + references
    t1 = []
    for meth in methods:
        c = FORMAL[meth]
        p, r = PM[c], M.per_unit_ratio(c)
        t1.append({"method": FAMILY[meth], "config": c, "SU_task": p["SU_task"], "SU_task_lo": p["SU_task_lo"],
                   "SU_task_hi": p["SU_task_hi"], "SSU_risk_task": p["SSU_risk_task"], "SSU_lo": p["SSU_risk_task_lo"],
                   "SSU_hi": p["SSU_risk_task_hi"], "U_ret": p["U_ret"], "U_ret_lo": p.get("U_ret_lo"),
                   "U_ret_hi": p.get("U_ret_hi"), "U_ret_per_unit_mean": r["mean_ratio"],
                   "U_ret_per_unit_median": r["median_ratio"], "share_below_0": r["share_below_0"],
                   "share_above_1": r["share_above_1"], "refuse": p["refuse"], "guess_rate": p["guess_rate"],
                   "n_units_task": p["n_units_task"]})
    write("T1_service_normalised.csv", t1)

    def ex_main(meth, c, extra):
        p = PM[c]
        return {"method": FAMILY[meth], "selected_config": c, **{k: p.get(k) for k in extra}}

    REQ = requirements()
    paired_rows = []

    def paired(table, key, sel_map, metric):
        a = sel_map.get("CG-C")
        if a is None:
            return
        for meth, b in sel_map.items():
            if meth == "CG-C" or b is None:
                continue
            if metric == "U_ret":
                da = M.uret_boot(a, idx) - M.uret_boot(b, idx)
                d = PM[a]["U_ret"] - PM[b]["U_ret"]
            else:
                va, vb = M.vec(a, metric), M.vec(b, metric)
                s, n = M.seed_sums(va - vb, np.ones(len(M.keys), bool))
                da = s[idx].sum(1) / n[idx].sum(1)
                d = float(np.nanmean(va - vb))
            paired_rows.append({"table": table, "condition": key, "metric": metric, "A": "CogniGuard " + a,
                                "B": FAMILY[meth] + " " + b, "diff": d, "lo": float(np.nanpercentile(da, 2.5)),
                                "hi": float(np.nanpercentile(da, 97.5)), "p_boot": bp(da)})

    # T2: fixed service (U_ret floor on the selection segment) -> lowest asset guessing; with / without privacy bound
    t2 = []
    for priv in (False, True):
        for f in U_FLOORS:
            feas = (lambda p, f=f, priv=priv: p["U_ret"] is not None and p["U_ret"] >= f - TIE
                    and (not priv or p["units_PVR"] == 0))
            sel_map = select(PS.values(), methods, feas, lambda p: (p["guess_rate"], -p["U_ret"], order[p["config"]]))
            key = f"U_ret >= {f:.1f}" + (" and privacy bound P1" if priv else "")
            for meth, c in sel_map.items():
                row = {"condition": key, "method": FAMILY[meth], "selected_config": c or "infeasible on selection segment"}
                if c:
                    p = PM[c]
                    row.update({k: p.get(k) for k in ("U_ret", "U_ret_lo", "U_ret_hi", "guess_rate", "guess_rate_lo",
                                                      "guess_rate_hi", "priv_gain", "ARR_exact", "rec_0.9", "PVR",
                                                      "units_exact", "units_rec_0.9", "units_PVR", "refuse")})
                    row["meets_floor_on_main"] = p["U_ret"] is not None and p["U_ret"] >= f - TIE
                    row["meets_privacy_on_main"] = (not priv) or p["units_PVR"] == 0
                    row["sel_U_ret"], row["sel_guess_rate"] = PS[c]["U_ret"], PS[c]["guess_rate"]
                t2.append(row)
            paired("T2", key, sel_map, "guess_rate")
    write("T2_fixed_service.csv", t2)

    # T3 / T5: fixed external requirement -> highest U_ret
    t3 = []
    for rname, (kind, test) in REQ.items():
        sel_map = select(PS.values(), methods, lambda p, test=test: test(p) and p["U_ret"] is not None,
                         lambda p: (-p["U_ret"], p["guess_rate"], order[p["config"]]))
        for meth, c in sel_map.items():
            row = {"requirement": rname, "kind": kind, "method": FAMILY[meth],
                   "selected_config": c or "infeasible on selection segment"}
            if c:
                p = PM[c]
                row.update({k: p.get(k) for k in ("U_ret", "U_ret_lo", "U_ret_hi", "SU_task", "guess_rate",
                                                  "guess_rate_lo", "guess_rate_hi", "priv_gain", "units_exact",
                                                  "units_rec_0.9", "units_viol_C0.75x3", "units_viol_C0.5x2",
                                                  "units_PVR", "refuse")})
                row["meets_requirement_on_main"] = bool(test(p))
                row["sel_U_ret"] = PS[c]["U_ret"]
            t3.append(row)
        paired("T3" if kind != "dual" else "T5", rname, sel_map, "U_ret")
    write("T3_fixed_risk.csv", [r for r in t3 if r["kind"] != "dual"])
    write("T5_dual.csv", [r for r in t3 if r["kind"] == "dual"])

    # Holm within each table
    for tab in ("T2", "T3", "T5"):
        rr = [r for r in paired_rows if r["table"] == tab]
        if rr:
            adj = holm([r["p_boot"] for r in rr])
            for r, a in zip(rr, adj):
                r["p_holm_table"], r["family_size"] = float(a), len(rr)
    write("paired_selected.csv", paired_rows)

    # T4 curves (all grid points, main) — descriptive plotting data
    write("T4_curves.csv", [{k: PM[c].get(k) for k in
                             ("config", "method", "family", "U_ret", "U_ret_lo", "U_ret_hi", "SU_task", "SU_task_lo",
                              "SU_task_hi", "guess_rate", "guess_rate_lo", "guess_rate_hi", "priv_gain", "priv_gain_lo",
                              "priv_gain_hi", "ARR_exact", "rec_0.9", "rec_0.75", "viol", "strict_viol", "PVR",
                              "units_exact", "units_rec_0.9", "units_viol_C0.75x3", "units_viol_C0.5x2", "units_PVR",
                              "units_exact_cp_hi", "units_rec_0.9_cp_hi", "units_PVR_cp_hi", "refuse", "refuse_lo",
                              "refuse_hi", "cpu_s_per_unit", "n_errors")} for c in configs])

    # CogniGuard vs generic probabilistic control at identical (θ, λ)
    cg = []
    for c in configs:
        if not c.startswith("CG-C["):
            continue
        g = "GP-C" + c[4:]
        if g not in M.U:
            continue
        for metric in ("guess_rate", "U_ret", "priv_gain", "refuse"):
            if metric == "U_ret":
                db = M.uret_boot(c, idx) - M.uret_boot(g, idx)
                d = PM[c]["U_ret"] - PM[g]["U_ret"]
                dz = float("nan")
            else:
                dv = M.vec(c, metric) - M.vec(g, metric)
                s, n = M.seed_sums(dv, np.ones(len(M.keys), bool))
                db = s[idx].sum(1) / n[idx].sum(1)
                d = float(np.nanmean(dv))
                sd = np.nanstd(dv, ddof=1)
                dz = float(d / sd) if sd > 0 else float("nan")
            cg.append({"params": c[4:], "metric": metric, "CG_minus_GP": d, "lo": float(np.nanpercentile(db, 2.5)),
                       "hi": float(np.nanpercentile(db, 97.5)), "p_boot": bp(db), "dz_unit": dz,
                       "units_identical_tree": int(sum(1 for k in M.keys if k in M.U[c] and k in M.U[g]
                                                       and M.U[c][k].get("tree_sha") == M.U[g][k].get("tree_sha")))})
    if cg:
        adj = holm([r["p_boot"] for r in cg])
        for r, a in zip(cg, adj):
            r["p_holm"], r["family_size"] = float(a), len(cg)
    write("paired_cg_vs_gp.csv", cg)

    # oracle screening on main (descriptive only)
    orc = []
    for rname, (kind, test) in REQ.items():
        for meth in methods:
            cand = [PM[c] for c in configs if PM[c]["method"] == meth and test(PM[c]) and PM[c]["U_ret"] is not None]
            b = max(cand, key=lambda p: (p["U_ret"], -p["guess_rate"]), default=None)
            orc.append({"requirement": rname, "method": FAMILY[meth], "best_config_on_main": b["config"] if b else "none",
                        "U_ret": b["U_ret"] if b else None, "n_grid_points_feasible": len(cand)})
    write("oracle_main_screen.csv", orc)
    print(json.dumps(audits, indent=1)[:3000])


if __name__ == "__main__":
    main()
