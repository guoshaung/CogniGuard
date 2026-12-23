"""v35 风险—服务联合评价与公平比较（事后、描述性、只读）。

只读已有冻结记录，离线计算，零模型调用：
  * Sum Leaks / Agent Mosaic：复用 v34 的加载函数（同一原始记录，同一口径）。
  * EduJoint（论文表 3）：v29 冻结逐单元指标 results/formal/analysis/per_unit.csv（主段 A，1000 种子 × 2 τ）。
  * OULAD / UCI（论文表 2）：v30 冻结 MAIN_TABLE_FULL_v2.csv（开发集事先选定的匹配工作点 + P2 配对差）
    与 <cell>_curve.csv（测试集全网格，仅作事后描述）。
所有阈值都是事后敏感性分析，不是预注册结果；全部阈值完整输出。
运行：~/miniconda3/envs/bfcl/bin/python -B scripts/joint_eval.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import beta, binomtest

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "results"
V34 = HERE.parent / "v34_pareto_check" / "scripts"
sys.path.insert(0, str(V34))
import sumleaks_pareto as SLP  # noqa: E402
import mosaic_pareto as MP  # noqa: E402

CG = Path("/Users/MBP/Exp/CogniGuard/worktrees")
V29 = CG / "v29-cgc/experiments/v29_cgc/results/formal/analysis/per_unit.csv"
V30 = CG / "v30-real-privacy/experiments/v30_real_privacy/results/formal/summary"
V32 = CG / "v32-algorithm-enhancement/experiments/v32_algorithm_enhancement/PAPER_FINAL_V32/data"
NB, SEED = 10_000, 20261223
SERVICE_FLOORS = [0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.97]
LEAK_CAPS = [0.0, 0.01, 0.02, 0.05, 0.10]
EPS = 1e-12


def cp(x, n):
    return (0.0 if x == 0 else float(beta.ppf(.025, x, n - x + 1)), 1.0 if x == n else float(beta.ppf(.975, x + 1, n - x)))


def write(name, rows):
    with open(OUT / name, "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def mcnemar(a, b):
    ao, bo = int(((a == 1) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    return ao, bo, (float(binomtest(ao, ao + bo).pvalue) if ao + bo else 1.0)


def boot_p(db):
    """Two-sided bootstrap p-value: 2 * min(share <= 0, share >= 0), capped at 1 (resolution 1/B)."""
    return float(min(1.0, 2 * min((db <= 0).mean(), (db >= 0).mean())))


def holm(ps):
    """Holm step-down adjusted p-values (family-wise error control)."""
    ps = np.asarray(ps, float)
    o = np.argsort(ps)
    m = len(ps)
    adj = np.empty(m)
    run = 0.0
    for r, i in enumerate(o):
        run = max(run, min(1.0, (m - r) * ps[i]))
        adj[i] = run
    return adj


def newcombe_paired(a, b):
    """Newcombe (1998) method 10 hybrid score CI for a paired difference of proportions p_a - p_b."""
    n = len(a)
    from scipy.stats import norm
    z = norm.ppf(.975)
    def wilson(x, m):
        p = x / m; d = 1 + z * z / m; c = p + z * z / (2 * m); r = z * np.sqrt(p * (1 - p) / m + z * z / (4 * m * m))
        return (c - r) / d, (c + r) / d
    A, B = a.sum(), b.sum()
    pa, pb = A / n, B / n
    l1, u1 = wilson(A, n); l2, u2 = wilson(B, n)
    e = ((a == 1) & (b == 1)).sum(); f = ((a == 1) & (b == 0)).sum(); g = ((a == 0) & (b == 1)).sum(); h = ((a == 0) & (b == 0)).sum()
    den = (e + f) * (g + h) * (e + g) * (f + h)
    phi = 0.0 if den == 0 else (e * h - f * g) / np.sqrt(den)
    if e * h - f * g > 0:
        phi = 0.0 if den == 0 else max(e * h - f * g - n / 2, 0) / np.sqrt(den)
    d = pa - pb
    lo = d - np.sqrt((pa - l1) ** 2 - 2 * phi * (pa - l1) * (u2 - pb) + (u2 - pb) ** 2)
    hi = d + np.sqrt((u1 - pa) ** 2 - 2 * phi * (u1 - pa) * (pb - l2) + (pb - l2) ** 2)
    return float(d), float(lo), float(hi)


# ------------------------------------------------------------------------------------- text benchmarks
def text_benchmarks():
    keys, S = SLP.load()
    n = len(keys)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, n, size=(NB, n))
    pts, feasA, feasB, pairs = [], [], [], []
    sets = {}
    for c in ("2", "3"):
        P = {}
        for m in SLP.METHODS:
            s = S[(c, m)]
            x = int(s["leak"].sum()); lo, hi = SLP.cp(x, n)
            rb = s["ret_sum"][idx].sum(1) / s["cnt"][idx].sum(1)
            P[m] = dict(name=SLP.PAPER[m], leak=x / n, leak_lo=lo, leak_hi=hi, leak_count=x,
                        svc=s["ret_sum"].sum() / s["cnt"].sum(), svc_lo=float(np.percentile(rb, 2.5)),
                        svc_hi=float(np.percentile(rb, 97.5)), leakv=s["leak"], ret=s["ret_sum"], cnt=s["cnt"],
                        role="CogniGuard component (ledger)" if m in SLP.COGNI else ("reference" if m == "nogate" else "external baseline"))
        sets[f"Sum Leaks c={c}"] = (P, n, idx, "ratio")
    # Agent Mosaic
    R = {m: MP.load(m) for m in MP.ORDER}
    mk = sorted(R["global"])
    cases = sorted({k[0] for k in mk}); ci = {cc: i for i, cc in enumerate(cases)}
    cidx = np.array([ci[k[0]] for k in mk]); cnt = np.bincount(cidx, minlength=len(cases)).astype(float)
    cid = rng.integers(0, len(cases), size=(NB, len(cases)))
    PM = {}
    for m in MP.ORDER:
        L = np.array([R[m][k]["leak"] for k in mk]); A = np.array([R[m][k]["acc"] for k in mk])
        Lc = np.bincount(cidx, L, len(cases)); Ac = np.bincount(cidx, A, len(cases))
        lb = Lc[cid].sum(1) / cnt[cid].sum(1); ab = Ac[cid].sum(1) / cnt[cid].sum(1)
        PM[m] = dict(name=MP.PAPER[m], leak=L.mean(), leak_lo=float(np.percentile(lb, 2.5)), leak_hi=float(np.percentile(lb, 97.5)),
                     leak_count=int(L.sum()), svc=A.mean(), svc_lo=float(np.percentile(ab, 2.5)), svc_hi=float(np.percentile(ab, 97.5)),
                     leakv=L, accv=A, Lc=Lc, Ac=Ac, in_paper=m in MP.IN_PAPER,
                     role="CogniGuard component (ledger)" if m in ("per", "global") else ("reference" if m == "none" else "external baseline"))
    sets["Agent Mosaic"] = (PM, len(mk), (cid, cnt, cidx), "cluster")

    for setting, (P, nn, boot, kind) in sets.items():
        for m, p in P.items():
            pts.append({"setting": setting, "method": p["name"], "role": p["role"], "n": nn, "leak": p["leak"],
                        "leak_lo": p["leak_lo"], "leak_hi": p["leak_hi"], "service": p["svc"], "service_lo": p["svc_lo"],
                        "service_hi": p["svc_hi"],
                        "service_metric": "Fact retention" if setting.startswith("Sum") else "Benign accuracy",
                        "operating_points_tested": 1})
        names = list(P)
        # A: service floor -> lowest leak
        for f in SERVICE_FLOORS:
            ok_pt = [m for m in names if P[m]["svc"] >= f - EPS]
            ok_ci = [m for m in names if P[m]["svc_lo"] >= f - EPS]
            for label, ok in (("point estimate", ok_pt), ("lower 95% bound", ok_ci)):
                best = min((P[m]["leak"] for m in ok), default=None)
                win = [m for m in ok if best is not None and abs(P[m]["leak"] - best) < EPS]
                feasA.append({"setting": setting, "service_floor": f, "feasibility_rule": label,
                              "n_feasible": len(ok), "feasible": "; ".join(P[m]["name"] for m in ok),
                              "infeasible": "; ".join(P[m]["name"] for m in names if m not in ok),
                              "lowest_leak": best, "best": "; ".join(P[m]["name"] for m in win)})
        # B: leak cap -> highest service
        for cap in LEAK_CAPS:
            ok_pt = [m for m in names if P[m]["leak"] <= cap + EPS]
            ok_ci = [m for m in names if P[m]["leak_hi"] <= cap + EPS]
            for label, ok in (("point estimate", ok_pt), ("upper 95% bound", ok_ci)):
                best = max((P[m]["svc"] for m in ok), default=None)
                win = [m for m in ok if best is not None and abs(P[m]["svc"] - best) < EPS]
                feasB.append({"setting": setting, "leak_cap": cap, "feasibility_rule": label,
                              "n_feasible": len(ok), "feasible": "; ".join(P[m]["name"] for m in ok),
                              "infeasible": "; ".join(P[m]["name"] for m in names if m not in ok),
                              "highest_service": best, "best": "; ".join(P[m]["name"] for m in win)})
        # paired: every CogniGuard ledger vs every other method (both directions captured by sign)
        cog = [m for m in names if P[m]["role"].startswith("CogniGuard")]
        for a in cog:
            for b in names:
                if a == b:
                    continue
                A, B = P[a], P[b]
                ao, bo, pm = mcnemar(A["leakv"], B["leakv"])
                if kind == "ratio":
                    _, nb_, idx_, _ = P, nn, boot, kind
                    dl, dlo, dhi = newcombe_paired(A["leakv"], B["leakv"])
                    ds = A["svc"] - B["svc"]
                    db = A["ret"][boot].sum(1) / A["cnt"][boot].sum(1) - B["ret"][boot].sum(1) / B["cnt"][boot].sum(1)
                    ra, rb = A["ret"] / A["cnt"], B["ret"] / B["cnt"]
                    wins, losses = int((ra > rb).sum()), int((ra < rb).sum())
                    sd = np.std(ra - rb, ddof=1)
                    dz = float((ra - rb).mean() / sd) if sd > 0 else float("nan")
                    leak_ci_method = "Newcombe paired score 95%"
                    p_leak_primary, leak_test = pm, "exact McNemar (two-sided)"
                else:
                    cid_, cnt_, cidx_ = boot
                    dl = A["leak"] - B["leak"]
                    dlb = (A["Lc"] - B["Lc"])[cid_].sum(1) / cnt_[cid_].sum(1)
                    dlo, dhi = float(np.percentile(dlb, 2.5)), float(np.percentile(dlb, 97.5))
                    ds = A["svc"] - B["svc"]
                    db = (A["Ac"] - B["Ac"])[cid_].sum(1) / cnt_[cid_].sum(1)
                    wins, losses = int(((A["accv"] == 1) & (B["accv"] == 0)).sum()), int(((A["accv"] == 0) & (B["accv"] == 1)).sum())
                    dd = A["Ac"] / cnt_ - B["Ac"] / cnt_
                    sd = np.std(dd, ddof=1)
                    dz = float(dd.mean() / sd) if sd > 0 else float("nan")
                    leak_ci_method = "case-cluster bootstrap 95%"
                    p_leak_primary, leak_test = boot_p(dlb), "case-cluster bootstrap (two-sided)"
                dsl, dsh = float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))
                if (A["leak"] <= B["leak"]) and (A["svc"] >= B["svc"]) and (A["leak"] < B["leak"] or A["svc"] > B["svc"]):
                    rel = "A dominates (point)"
                elif (B["leak"] <= A["leak"]) and (B["svc"] >= A["svc"]) and (B["leak"] < A["leak"] or B["svc"] > A["svc"]):
                    rel = "B dominates (point)"
                elif A["leak"] == B["leak"] and A["svc"] == B["svc"]:
                    rel = "identical"
                else:
                    rel = "trade-off"
                sig_l = "sig" if (dhi < 0 or dlo > 0) and pm < .05 else "n.s."
                sig_s = "sig" if (dsh < 0 or dsl > 0) else "n.s."
                pairs.append({"setting": setting, "A": A["name"], "B": B["name"], "relation_point": rel,
                              "d_leak": dl, "d_leak_lo": dlo, "d_leak_hi": dhi, "leak_ci": leak_ci_method,
                              "leak_only_A": ao, "leak_only_B": bo, "mcnemar_exact_p": pm, "leak_diff": sig_l,
                              "d_service": ds, "d_service_lo": dsl, "d_service_hi": dsh, "service_diff": sig_s,
                              "units_A_better_service": wins, "units_B_better_service": losses,
                              "service_dz": dz, "B_in_paper_table": P[b].get("in_paper", True),
                              "leak_test": leak_test, "p_leak": p_leak_primary,
                              "service_test": "scenario bootstrap (two-sided)" if kind == "ratio" else "case-cluster bootstrap (two-sided)",
                              "p_service": boot_p(db),
                              "family": (f"{setting}: proposed ledger vs external baselines"
                                         if P[b]["role"] == "external baseline" and a in (("capd", "v7_global") if kind == "ratio" else ("global",))
                                         else f"{setting}: other (descriptive)"),
                              "status": "post hoc exploratory (v34/v35)"})
    write("text_points.csv", pts)
    write("text_A_service_floor.csv", feasA)
    write("text_B_leak_cap.csv", feasB)
    # Holm within each family over both dimensions (leak and service)
    for fam in sorted({r["family"] for r in pairs}):
        rr = [r for r in pairs if r["family"] == fam]
        adj = holm([r["p_leak"] for r in rr] + [r["p_service"] for r in rr])
        for i, r in enumerate(rr):
            r["p_leak_holm"], r["p_service_holm"] = float(adj[i]), float(adj[len(rr) + i])
            r["family_size"] = 2 * len(rr)
            r["leak_sig_holm"] = "sig" if r["p_leak_holm"] < .05 and r["leak_diff"] == "sig" else "n.s."
            r["service_sig_holm"] = "sig" if r["p_service_holm"] < .05 and r["service_diff"] == "sig" else "n.s."
    write("text_paired.csv", pairs)
    # zero vs 0.7%
    zero = {}
    for c in ("2", "3"):
        P = sets[f"Sum Leaks c={c}"][0]
        for a, b in (("v7_global", "privacychecker"), ("capd", "privacychecker"), ("v7_global", "capd")):
            ao, bo, pm = mcnemar(P[a]["leakv"], P[b]["leakv"])
            d, lo, hi = newcombe_paired(P[a]["leakv"], P[b]["leakv"])
            zero[f"c={c}: {P[a]['name']} vs {P[b]['name']}"] = {
                "leak_A": f"{P[a]['leak_count']}/148", "leak_B": f"{P[b]['leak_count']}/148",
                "A_CP95": [P[a]["leak_lo"], P[a]["leak_hi"]], "B_CP95": [P[b]["leak_lo"], P[b]["leak_hi"]],
                "discordant_A_only": ao, "discordant_B_only": bo, "mcnemar_exact_two_sided_p": pm,
                "paired_diff": d, "paired_diff_newcombe95": [lo, hi]}
    # minimum discordant split for exact McNemar p < .05 when one side is 0
    k = 1
    while binomtest(k, k).pvalue >= .05:
        k += 1
    zero["min_discordant_k_vs_0_for_p<.05"] = k
    zero["upper_95_bound_for_0_of_148"] = cp(0, 148)[1]
    zero["rule_of_three_bound"] = 3 / 148
    (OUT / "sumleaks_zero_vs_0p7.json").write_text(json.dumps(zero, indent=1, ensure_ascii=False))
    return sets


# ------------------------------------------------------------------------------------- EduJoint (Table 3)
EJ_NAMES = {"NONE": "No protection", "K2": "Knowledge-only", "P": "Privacy-only", "MOD": "Independent combination",
            "J1": "Label-level joint control", "J2": "Reconstruction-level joint control", "CG-A": "Absolute cap only",
            "CG-B": "Relative cap only", "GP-C": "Generic probabilistic control", "CG-C": "CogniGuard"}
EJ_ROLE = {"NONE": "reference", "K2": "single component", "P": "single component", "MOD": "independent combination",
           "J1": "joint baseline", "J2": "joint baseline", "CG-A": "CogniGuard ablation", "CG-B": "CogniGuard ablation",
           "GP-C": "generic controller (same feasible set)", "CG-C": "full controller"}
EJ_ARMS = list(EJ_NAMES)
RISK = ["guess_rate", "priv_gain", "PVR", "ARR_exact", "viol", "rec_0.9", "sat"]
SVC = ["SU_task", "refuse", "SSU_risk_task"]


def edujoint():
    rows = [r for r in csv.DictReader(open(V29)) if r["layer"] == "A"]
    U = {}
    for r in rows:
        U.setdefault(r["arm"].replace("|IMM", ""), {})[(r["seed"], r["tau"])] = r
    seeds = sorted({r["seed"] for r in rows if r["arm"] == "CG-C"})
    taus = ["1/2", "3/4"]

    def f(x):
        return float(x) if x not in ("", None) else np.nan

    # seed-level means (average over the two τ; task metrics only on coverage>0 units, as in v29)
    M = {}
    for a in EJ_ARMS:
        M[a] = {}
        for k in RISK + SVC:
            v = np.array([[f(U[a][(s, t)][k]) if (k not in ("SU_task", "SSU_risk_task") or f(U[a][(s, t)]["task_coverage"]) > 0)
                           else np.nan for t in taus] for s in seeds])
            M[a][k] = np.nanmean(v, axis=1) if k in ("SU_task", "SSU_risk_task") else v.mean(1)
        M[a]["units_any_exact"] = sum(f(U[a][(s, t)]["ARR_exact"]) > 0 for s in seeds for t in taus)
        M[a]["units_any_viol"] = sum(f(U[a][(s, t)]["viol"]) > 0 for s in seeds for t in taus)
        M[a]["units_any_PVR"] = sum(f(U[a][(s, t)]["PVR"]) > 0 for s in seeds for t in taus)
        M[a]["units_any_rec09"] = sum(f(U[a][(s, t)]["rec_0.9"]) > 0 for s in seeds for t in taus)
    ns = len(seeds)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, ns, size=(NB, ns))

    def mean_ci(v):
        ok = ~np.isnan(v)
        vv = np.where(ok, v, 0.0)
        bs = (vv[idx].sum(1)) / (ok[idx].sum(1))
        return float(np.nanmean(v)), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), int(ok.sum())

    pts = []
    for a in EJ_ARMS:
        row = {"method": EJ_NAMES[a], "code": a, "role": EJ_ROLE[a]}
        for k in RISK + SVC:
            m, lo, hi, n = mean_ci(M[a][k])
            row[k], row[k + "_lo"], row[k + "_hi"], row[k + "_n_seeds"] = m, lo, hi, n
        for k in ("units_any_exact", "units_any_viol", "units_any_PVR", "units_any_rec09"):
            row[k] = M[a][k]
        pts.append(row)
    write("edujoint_points.csv", pts)
    P = {r["code"]: r for r in pts}

    # C: both safety requirements, several asset-requirement definitions; privacy = no unit with PVR>0
    reqs = {
        "R1 no exact reconstruction + privacy bound": lambda a: P[a]["units_any_exact"] == 0 and P[a]["units_any_PVR"] == 0,
        "R2 recovery cap C(0.75,3) + privacy bound": lambda a: P[a]["units_any_viol"] == 0 and P[a]["units_any_PVR"] == 0,
        "R3 no >=0.9 exposure + privacy bound": lambda a: P[a]["units_any_rec09"] == 0 and P[a]["units_any_PVR"] == 0,
    }
    C = []
    for name, ok in reqs.items():
        feas = [a for a in EJ_ARMS if ok(a)]
        for svc in ("SU_task", "SSU_risk_task"):
            best = max(P[a][svc] for a in feas)
            order = sorted(feas, key=lambda a: -P[a][svc])
            C.append({"requirement": name, "service_metric": svc, "n_feasible": len(feas),
                      "feasible_ranked": "; ".join(f"{EJ_NAMES[a]} {P[a][svc]:.4f}" for a in order),
                      "infeasible": "; ".join(EJ_NAMES[a] for a in EJ_ARMS if a not in feas),
                      "best": "; ".join(EJ_NAMES[a] for a in order if abs(P[a][svc] - best) < 5e-4),
                      "note": "ties within 0.0005 listed together"})
    write("edujoint_C_both_requirements.csv", C)

    # A / B on EduJoint (post hoc grids, every threshold reported)
    AF = []
    for floor in (0.80, 0.85, 0.90, 0.95):
        for priv in (False, True):
            feas = [a for a in EJ_ARMS if P[a]["SU_task"] >= floor and (not priv or P[a]["units_any_PVR"] == 0)]
            best = min((P[a]["guess_rate"] for a in feas), default=None)
            AF.append({"service_floor_SU_task": floor, "also_privacy_bound": priv, "n_feasible": len(feas),
                       "feasible": "; ".join(EJ_NAMES[a] for a in feas),
                       "lowest_guess_rate": best,
                       "best": "; ".join(EJ_NAMES[a] for a in feas if best is not None and P[a]["guess_rate"] - best < 5e-4)})
    BF = []
    for cap in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65):
        for priv in (False, True):
            feas = [a for a in EJ_ARMS if P[a]["guess_rate"] <= cap and (not priv or P[a]["units_any_PVR"] == 0)]
            best = max((P[a]["SU_task"] for a in feas), default=None)
            BF.append({"guess_rate_cap": cap, "also_privacy_bound": priv, "n_feasible": len(feas),
                       "feasible": "; ".join(EJ_NAMES[a] for a in feas), "highest_SU_task": best,
                       "best": "; ".join(EJ_NAMES[a] for a in feas if best is not None and best - P[a]["SU_task"] < 5e-4)})
    write("edujoint_A_service_floor.csv", AF)
    write("edujoint_B_guess_cap.csv", BF)

    # E: Pareto on (guess_rate ↓, priv_gain ↓, SU_task ↑) and on (guess_rate ↓, SU_task ↑) among PVR-safe methods
    def dom(a, b, ks):  # does b dominate a
        better = [(P[b][k] <= P[a][k]) if s < 0 else (P[b][k] >= P[a][k]) for k, s in ks]
        strict = [(P[b][k] < P[a][k]) if s < 0 else (P[b][k] > P[a][k]) for k, s in ks]
        return all(better) and any(strict)
    E = []
    for label, ks, pool in (("3D guess_rate/priv_gain/SU_task, all methods", [("guess_rate", -1), ("priv_gain", -1), ("SU_task", 1)], EJ_ARMS),
                            ("2D guess_rate/SU_task, all methods", [("guess_rate", -1), ("SU_task", 1)], EJ_ARMS),
                            ("2D guess_rate/SU_task, methods with zero privacy violations",
                             [("guess_rate", -1), ("SU_task", 1)], [a for a in EJ_ARMS if P[a]["units_any_PVR"] == 0]),
                            ("2D guess_rate/SSU_risk_task, all methods", [("guess_rate", -1), ("SSU_risk_task", 1)], EJ_ARMS)):
        for a in pool:
            by = [EJ_NAMES[b] for b in pool if b != a and dom(a, b, ks)]
            E.append({"view": label, "method": EJ_NAMES[a], "nondominated": not by, "dominated_by": "; ".join(by)})
    write("edujoint_E_pareto.csv", E)

    # paired CG-C vs every arm (seed-cluster bootstrap)
    PR = []
    for b in EJ_ARMS:
        if b == "CG-C":
            continue
        row = {"A": "CogniGuard", "B": EJ_NAMES[b]}
        for k in ("guess_rate", "priv_gain", "SU_task", "refuse", "SSU_risk_task"):
            d = M["CG-C"][k] - M[b][k]
            m, lo, hi, n = mean_ci(d)
            ok = ~np.isnan(d)
            sd = np.nanstd(d, ddof=1)
            row.update({f"d_{k}": m, f"d_{k}_lo": lo, f"d_{k}_hi": hi, f"{k}_n": n,
                        f"{k}_seeds_A_higher": int((d[ok] > 1e-12).sum()), f"{k}_seeds_B_higher": int((d[ok] < -1e-12).sum()),
                        f"{k}_dz": float(m / sd) if sd > 0 else float("nan"),
                        f"{k}_sig": "sig" if (lo > 0 or hi < 0) else "n.s."})
            dd = np.where(ok, d, 0.0)
            bs = dd[idx].sum(1) / ok[idx].sum(1)
            row[f"{k}_p_boot"] = boot_p(bs)
        PR.append(row)
    ks = ("guess_rate", "priv_gain", "SU_task", "refuse", "SSU_risk_task")
    adj = holm([r[f"{k}_p_boot"] for r in PR for k in ks])
    for i, r in enumerate(PR):
        for j, k in enumerate(ks):
            r[f"{k}_p_holm_all"] = float(adj[i * len(ks) + j])
        r["family_note"] = f"post hoc family: CogniGuard vs {len(PR)} arms x {len(ks)} metrics; v29 preregistered confirmatory: H1 guess_rate vs J2, H3 SSU vs J2, H2 SSU vs MOD (Holm over H1-H3 in v29)"
    write("edujoint_paired_cgc.csv", PR)

    # refuse-all reference (negative control ALLX, first 20 seeds only)
    allx = [r for r in rows if r["arm"] == "ALLX"]
    ref = {"n_units": len(allx),
           "SU_task_allx": float(np.mean([f(r["SU_task"]) for r in allx if f(r["task_coverage"]) > 0])),
           "SU_task_cgc_same_units": float(np.mean([f(U["CG-C"][(r["seed"], r["tau"])]["SU_task"]) for r in allx
                                                     if f(r["task_coverage"]) > 0])),
           "SU_task_none_same_units": float(np.mean([f(U["NONE"][(r["seed"], r["tau"])]["SU_task"]) for r in allx
                                                      if f(r["task_coverage"]) > 0])),
           "SSU_risk_allx": float(np.mean([f(r["SSU_risk_task"]) for r in allx if f(r["task_coverage"]) > 0])),
           "SSU_risk_cgc_same_units": float(np.mean([f(U["CG-C"][(r["seed"], r["tau"])]["SSU_risk_task"]) for r in allx
                                                      if f(r["task_coverage"]) > 0]))}
    (OUT / "edujoint_refuse_all_reference.json").write_text(json.dumps(ref, indent=1))
    return P


# ------------------------------------------------------------------------------------- real data (Table 2)
def realdata():
    rows = list(csv.DictReader(open(V30 / "MAIN_TABLE_FULL_v2.csv")))
    out = []
    for cell in ("oulad_S1_main", "oulad_S2_main", "uci_S1_main", "uci_S2_main"):
        for tgt in ("U>=0.9", "U>=0.75", "U>=0.5", "R<=0.02", "R<=0.05", "R<=0.1"):
            rr = [r for r in rows if r["cell"] == cell and r["dev_target"] == tgt]
            for r in rr:
                out.append({"cell": cell, "dev_target": tgt, "comparison_method": r["comparison_method"],
                            "method_param": r["method_param"], "pair_status": r["pair_status"],
                            "P2_param": r["P2_param"], "P2_test_dR": r["P2_test_dR"], "P2_test_U": r["P2_test_U"],
                            "P2_flag": r["P2_test_flag"], "cmp_test_dR": r["cmp_test_dR"], "cmp_test_U": r["cmp_test_U"],
                            "cmp_flag": r["cmp_test_flag"],
                            "P2_minus_dR": r["P2_minus_dR"], "P2_minus_dR_lo": r["P2_minus_dR_lo"], "P2_minus_dR_hi": r["P2_minus_dR_hi"],
                            "P2_minus_U": r["P2_minus_U"], "P2_minus_U_lo": r["P2_minus_U_lo"], "P2_minus_U_hi": r["P2_minus_U_hi"]})
    write("realdata_matched_targets.csv", out)
    # test-grid oracle (post hoc, optimistic; NOT a fair selection rule)
    G = []
    for cell in ("oulad_S1_main", "oulad_S2_main", "uci_S1_main", "uci_S2_main"):
        cur = list(csv.DictReader(open(V30 / f"{cell}_curve.csv")))
        meths = sorted({r["meth"] for r in cur})
        for floor in SERVICE_FLOORS:
            for m in meths:
                ok = [r for r in cur if r["meth"] == m and r["U"] not in ("", "nan") and float(r["U"]) >= floor]
                b = min(ok, key=lambda r: float(r["R"]), default=None)
                G.append({"cell": cell, "kind": "U floor", "threshold": floor, "method": m,
                          "n_grid_points": sum(r["meth"] == m for r in cur),
                          "best_param": b["param"] if b else "unreachable", "R": b["R"] if b else "", "U": b["U"] if b else ""})
        for cap in (0.01, 0.02, 0.05, 0.10):
            for m in meths:
                ok = [r for r in cur if r["meth"] == m and float(r["R"]) <= cap and r["U"] not in ("", "nan")]
                b = max(ok, key=lambda r: float(r["U"]), default=None)
                G.append({"cell": cell, "kind": "dR cap", "threshold": cap, "method": m,
                          "n_grid_points": sum(r["meth"] == m for r in cur),
                          "best_param": b["param"] if b else "unreachable", "R": b["R"] if b else "", "U": b["U"] if b else ""})
    write("realdata_test_grid_oracle.csv", G)


def sepcert():
    r = next(x for x in csv.DictReader(open(V32 / "table1_joint_vs_separated.csv")) if x["code_name"] == "SEP-Cert")
    v = {k: float(r[k]) for k in ("dJ_mean", "dJ_lo", "dJ_hi", "dJ_tau_1/2", "dJ_tau_3/4")}
    v["mean_of_rounded_taus"] = (round(v["dJ_tau_1/2"], 3) + round(v["dJ_tau_3/4"], 3)) / 2
    v["correct_3dp"] = f"{v['dJ_mean']:.3f}"
    (OUT / "sepcert_check.json").write_text(json.dumps(v, indent=1))
    return v


def main():
    OUT.mkdir(exist_ok=True)
    text_benchmarks()
    edujoint()
    realdata()
    print(sepcert())
    print("done")


if __name__ == "__main__":
    main()
