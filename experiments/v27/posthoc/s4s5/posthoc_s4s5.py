"""事后机制分析（非预注册）：EduJoint 第一阶段 S4 / S5。模拟分布层；不是真实数据实验。

不改变任何正式判据或正式结果。只读：
  experiments/v27/prereg/results/phase1/units.jsonl                     （正式汇总，44,000 行）
  /Users/MBP/Exp/CogniGuard/.project/raw_v27/phase1/<layer>/<seed>_<tau>/*.pkl.gz   （仓库外原始轨迹，只读）
  experiments/v27/cases/results/recheck_labels.jsonl                    （dev NEW 200 + V25 50，同控制器复核）
  experiments/v26_algo/prereg/probe_premise_v26.json                    （dev 探针 680800–680999）
不重跑任何方法、不重建执行树（全部机制判断都来自已存原始轨迹的逐项比较）。
仓库内只写聚合结果（计数、率、区间、种子号）；不写任何原始树、消息或事件明细。

运行（worktree 根目录，单进程）：
  PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B \
      experiments/v27/posthoc/s4s5/posthoc_s4s5.py
输出（本目录）：
  dev_vs_formal_settings.csv   设置对照（dev / 正式 A / A-NF）
  dev_vs_formal_reconcile.csv  口径逐步对齐后的 S4 条件率
  s4_decomp.csv                S4 失败按结构因子分解（前提成立种子为分母）
  s4_mechanism.csv             S4 失败的机制分类（约束是否绑定、见证族是否为空、是否 P-only 继承、是否融合新事件）
  s4_concentration.csv         集中度（资产、目标、请求模板、种子质量 top-k）
  s4_fail_seeds.csv            S4 失败种子的种子层面标记（只有 id 与聚合标记，无原始轨迹）
  s4_s5_full_stats.csv         S4 / S5 完整统计（A、A-NF 分列；种子层面 + 单位层面；条件 / 无条件；质量；严重度）
  paired_diffs.csv             控制器之间的严格配对差（同一种子）
  posthoc_summary.json         上述关键数值
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ast  # noqa: E402
import csv  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import pickle  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from itertools import combinations  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[2]
UNITS = EXP / "v27" / "prereg" / "results" / "phase1" / "units.jsonl"
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v27/phase1")
RECHECK = EXP / "v27" / "cases" / "results" / "recheck_labels.jsonl"
PROBE = EXP / "v26_algo" / "prereg" / "probe_premise_v26.json"
BOOT_B = 10_000
BOOT_SEED = 20261217
LABEL = "事后机制分析（非预注册）；模拟分布层"

TRIADS = {"KM1-IMM": ("J1|IMM", "K1|IMM", "P|IMM"), "KM1-OPD": ("J1|OPD", "K1|OPD", "P|OPD"),
          "MOD": ("MOD", "K1|IMM", "P|IMM"), "KM2-IMM": ("J2|IMM", "K2|IMM", "P|IMM"),
          "KM2-OPD": ("J2|OPD", "K2|OPD", "P|OPD")}
KM1_TRIADS = ("KM1-IMM", "KM1-OPD", "MOD")
SUMM_KEYS = ("km2_mass", "km2_dec_mass", "km2_con_mass", "p_viol", "km1_mass")


# ------------------------------------------------------------------------------------------------ stats helpers
def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def cp(k, n):
    if n == 0:
        return (math.nan, math.nan)
    lo = 0.0 if k == 0 else float(stats.beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(0.975, k + 1, n - k))
    return lo, hi


_RNG = np.random.default_rng(BOOT_SEED)
_IDX_CACHE = {}


def boot_idx(n):
    """seed-level (cluster) resampling indices; one fixed matrix per n so all statistics on the same seed set share
    the same resamples (rng = default_rng(20261217), drawn in first-use order)."""
    if n not in _IDX_CACHE:
        _IDX_CACHE[n] = _RNG.integers(0, n, size=(BOOT_B, n))
    return _IDX_CACHE[n]


def boot_ratio(num, den):
    """cluster bootstrap of sum(num)/sum(den), clusters = seeds."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    if len(num) == 0 or den.sum() == 0:
        return (math.nan, math.nan)
    idx = boot_idx(len(num))
    a, b = num[idx].sum(1), den[idx].sum(1)
    r = np.where(b > 0, a / np.where(b > 0, b, 1), np.nan)
    r = r[~np.isnan(r)]
    return float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))


def boot_mean(x):
    x = np.asarray(x, float)
    if len(x) == 0:
        return (math.nan, math.nan)
    m = x[boot_idx(len(x))].mean(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return math.nan
    return float(min(1.0, 2 * stats.binom.cdf(min(b, c), n, 0.5)))


def fr(x):
    return float(F(x)) if isinstance(x, str) else float(x)


def write_csv(path, rows):
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})


# ------------------------------------------------------------------------------------------------ load formal
def load_formal():
    """-> units[layer][seed][tau] = {'u': _unit, 'pair': _pair, 'm': {method: small summary}}"""
    units = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    keep = {m for t in TRIADS.values() for m in t}
    with UNITS.open() as fh:
        for line in fh:
            r = json.loads(line)
            slot = units[r["layer"]][r["seed"]][r["tau"]]
            m = r["method"]
            if m == "_unit":
                slot["u"] = r
            elif m == "_pair":
                slot["pair"] = r
            elif m in keep:
                slot.setdefault("m", {})[m] = {k: r.get(k) for k in SUMM_KEYS} | {
                    "rec": r["asset"]["rec"], "contract_ok": r.get("contract_ok")}
    return units


def seed_info(taus):
    us = [x["u"] for x in taus.values()]
    u0 = us[0]
    return {"class": u0["class"], "asset": u0["asset"].split("_")[0], "asset_full": u0["asset"],
            "n_worlds": u0["n_worlds"], "templates": u0["templates"], "unit_kinds": u0["unit_kinds"],
            "has_full_result": u0["has_full_result"], "V1_prior": u0["V1_prior"],
            "D3S": any(x["D3S"] for x in us), "excluded": any(x["excluded"] for x in us),
            "D3P_IMM": any(x["pair"]["D3P"].get("IMM", False) for x in taus.values()),
            "D3P_OPD": any(x["pair"]["D3P"].get("OPD", False) for x in taus.values()),
            "targets": u0["targets"]}


def tv(taus, triad):
    """per-tau v2 triad labels (only taus where the triad exists)."""
    return {t: x["pair"]["triads"][triad]["v2"] for t, x in taus.items() if triad in x["pair"]["triads"]}


def tcontract(taus, triad):
    return {t: x["pair"]["triads"][triad]["comp_contract_ok"] for t, x in taus.items()
            if triad in x["pair"]["triads"]}


# ------------------------------------------------------------------------------------------------ raw (read only)
def raw_load(layer, seed, tau, method):
    p = RAW / layer / f"{seed}_{tau.replace('/', '-')}" / (method.replace("|", "_") + ".pkl.gz")
    with gzip.open(p, "rb") as fh:
        return pickle.load(fh)


def mech_unit(layer, seed, tau, triad, cache):
    """mechanism flags for one (seed, tau) unit of a KM-v1 triad, from stored raw trajectories (no recomputation)."""
    j, k, p = TRIADS[triad]

    def g(m):
        key = (layer, seed, tau, m)
        if key not in cache:
            cache[key] = raw_load(layer, seed, tau, m)
        return cache[key]
    J, K, P, U = g(j), g(k), g(p), g("_unit")
    meta = U["meta"]
    W = ast.literal_eval(meta["W"]) if isinstance(meta["W"], str) else meta["W"]
    wbt = ast.literal_eval(meta["witness_by_target"]) if isinstance(meta["witness_by_target"], str) \
        else meta["witness_by_target"]
    Jev = {e for e, w in J["km2_events"].items() if w}
    Pev = {e for e, w in P["km2_events"].items() if w}
    Kev = {e for e, w in K["km2_events"].items() if w}
    new = Jev - Pev - Kev
    same_tree = all(a == b for a, b in zip(J["trees"], P["trees"])) and len(J["trees"]) == len(P["trees"])
    first_div = next((t for t, (a, b) in enumerate(zip(J["trees"], P["trees"])) if a != b), None)
    same_KP = all(a == b for a, b in zip(K["trees"], P["trees"]))
    tg_J = sorted({e[1] for e in Jev})
    tg_blind = [t for t in tg_J if not wbt.get(t)]           # targets with no KM-v1 witness at all
    views = sorted({len(e[0]) for e in Jev})
    causes = J["km2_causes"]
    return {"W_empty": len(W) == 0, "n_W": len(W), "same_tree_JP": same_tree, "first_div_step": first_div,
            "same_tree_KP": same_KP, "J_ev": len(Jev), "J_ev_in_P": len(Jev & Pev), "J_ev_new": len(new),
            "P_has_km2": len(Pev) > 0, "targets_pinned": tg_J, "n_targets_pinned": len(tg_J),
            "targets_kmv1_blind": tg_blind, "pinned_view_sizes": views,
            "J_dec_mass": causes.get("decision", F(0)), "J_con_mass": causes.get("content", F(0)),
            "witness_by_target": {t: len(v) for t, v in wbt.items()}}


# ------------------------------------------------------------------------------------------------ main analyses
def seed_s4(taus, triad):
    v = tv(taus, triad)
    prem = [t for t, x in v.items() if x["premise"]]
    fail = [t for t in prem if v[t]["S4"]]
    return prem, fail, v


def build_seed_table(units):
    """one row per (layer, seed, triad) for KM1 triads + KM2 triads (premise, fail, masses ...)."""
    rows = {}
    for layer, ss in units.items():
        for seed, taus in ss.items():
            info = seed_info(taus)
            for triad in TRIADS:
                v = tv(taus, triad)
                if not v:
                    continue
                prem, fail, _ = seed_s4(taus, triad)
                j = TRIADS[triad][0]
                jm = [fr(taus[t]["m"][j]["km2_mass"]) for t in v]
                cok = tcontract(taus, triad)
                s5u = [t for t in v if cok[t] and v[t]["S5"]]
                rows[(layer, seed, triad)] = {
                    **info, "layer": layer, "seed": seed, "triad": triad, "n_tau": len(v),
                    "prem_taus": prem, "fail_taus": fail, "premise": bool(prem), "S4": bool(fail),
                    "J_viol": any(x > 0 for x in jm), "J_mass_mean": sum(jm) / len(jm), "J_mass_max": max(jm),
                    "J_mass_fail_max": max((fr(taus[t]["m"][j]["km2_mass"]) for t in fail), default=0.0),
                    "S5_ok_taus": [t for t in v if cok[t]], "S5_taus": s5u, "S5": bool(s5u),
                    "S5_mass_mean": (sum(fr(v[t]["S5_K_mass"]) for t in v if cok[t]) / max(1, sum(cok.values()))),
                    "S5_mass_max": max((fr(v[t]["S5_K_mass"]) for t in s5u), default=0.0),
                    "S5_P_mass": sum(fr(v[t]["S5_P_mass"]) for t in v),
                    "fail_side": "".join(sorted({c for t in fail for c in v[t]["S4_side"]})),
                    "prem_K_only_fail": sum(1 for t in v if not v[t]["premK"]),
                    "prem_P_only_fail": sum(1 for t in v if not v[t]["premP"])}
    return rows


def mechanism(units, seedtab):
    """mechanism flags per failing (seed, tau) unit and per premise non-failing unit (comparison)."""
    cache = {}
    out = {}
    for (layer, seed, triad), r in seedtab.items():
        if triad not in KM1_TRIADS or r["class"] not in ("S3", "S2") or not r["premise"]:
            continue
        for t in r["prem_taus"]:
            out[(layer, seed, triad, t)] = mech_unit(layer, seed, t, triad, cache)
        if len(cache) > 4000:
            cache.clear()
    return out


def seed_mech(r, mech):
    """aggregate unit flags of failing tau units to the seed (any / all)."""
    ms = [mech[(r["layer"], r["seed"], r["triad"], t)] for t in r["fail_taus"]]
    if not ms:
        return None
    return {"W_empty": all(m["W_empty"] for m in ms),
            "same_tree_JP_all": all(m["same_tree_JP"] for m in ms),
            "all_events_in_P": all(m["J_ev_in_P"] == m["J_ev"] for m in ms),
            "any_new_event": any(m["J_ev_new"] > 0 for m in ms),
            "P_has_km2": all(m["P_has_km2"] for m in ms),
            "kmv1_binding_in_joint": any(not m["same_tree_JP"] for m in ms),
            "n_targets_pinned_max": max(m["n_targets_pinned"] for m in ms),
            "targets_pinned": sorted({x for m in ms for x in m["targets_pinned"]}),
            "targets_kmv1_blind_only": all(set(m["targets_pinned"]) <= set(m["targets_kmv1_blind"]) for m in ms),
            "dec_share": (sum(float(m["J_dec_mass"]) for m in ms) /
                          max(1e-300, sum(float(m["J_dec_mass"] + m["J_con_mass"]) for m in ms))),
            "pinned_crossrecip_only": all(min(m["pinned_view_sizes"]) == 2 for m in ms if m["pinned_view_sizes"])}


def mech_class(sm):
    if sm["any_new_event"]:
        return "M4 含融合新事件（J 有不在 K、P 中的事件）"
    if sm["same_tree_JP_all"]:
        return "M1 J 树 = P 树（KM-v1 约束未绑定；泄露全部继承自 P-only）" + ("，W 空" if sm["W_empty"] else "，W 非空")
    if sm["all_events_in_P"]:
        return "M2 KM-v1 约束改变了树，但 J 事件全部已在 P-only 中"
    return "M3 其他"


# ------------------------------------------------------------------------------------------------ tables
def s4_decomp(seedtab, mech):
    rows = []
    for layer in ("A", "ANF"):
        for triad in KM1_TRIADS:
            pool = [r for (lay, sd, tr), r in seedtab.items() if lay == layer and tr == triad
                    and r["class"] == "S3" and not r["excluded"] and r["premise"]]
            nF = sum(r["S4"] for r in pool)

            def add(factor, level, sub):
                n, k = len(sub), sum(r["S4"] for r in sub)
                lo, hi = wilson(k, n)
                rows.append({"layer": layer, "triad": triad, "scope": "S3 前提成立种子", "factor": factor,
                             "level": level, "n_premise_seeds": n, "k_fail_seeds": k,
                             "fail_rate": k / n if n else math.nan, "wilson_lo": lo, "wilson_hi": hi,
                             "share_of_failures": k / nF if nF else math.nan, "label": LABEL})
            add("全部", "全部", pool)
            for fac, fn in (("资产", lambda r: r["asset"]), ("D3-S", lambda r: int(r["D3S"])),
                            ("D3-P（诊断，依赖 P-only，不作证据）",
                             lambda r: int(r["D3P_IMM"] if triad != "KM1-OPD" else r["D3P_OPD"])),
                            ("n_worlds", lambda r: r["n_worlds"]), ("V1_prior", lambda r: r["V1_prior"]),
                            ("含完整结果反馈", lambda r: int(r["has_full_result"])),
                            ("前提成立的 τ", lambda r: "+".join(sorted(r["prem_taus"])))):
                for lv in sorted({fn(r) for r in pool}, key=str):
                    add(fac, lv, [r for r in pool if fn(r) == lv])
            # tau pattern of failure among failing seeds
            for lv in sorted({"+".join(sorted(r["fail_taus"])) for r in pool if r["S4"]}):
                sub = [r for r in pool if r["S4"] and "+".join(sorted(r["fail_taus"])) == lv]
                rows.append({"layer": layer, "triad": triad, "scope": "S4 失败种子", "factor": "失败的 τ 单位",
                             "level": lv, "n_premise_seeds": "", "k_fail_seeds": len(sub), "fail_rate": "",
                             "wilson_lo": "", "wilson_hi": "", "share_of_failures": len(sub) / nF if nF else math.nan,
                             "label": LABEL})
            alltpl = sorted({t for r in pool for t in r["templates"]})
            for tp in alltpl:
                add("请求模板（含）", tp, [r for r in pool if tp in r["templates"]])
                add("请求模板（不含）", tp, [r for r in pool if tp not in r["templates"]])
            allk = sorted({k for r in pool for k in r["unit_kinds"]})
            for kd in allk:
                add("反馈单元类型（含）", kd, [r for r in pool if kd in r["unit_kinds"]])
            # KM-v1 witness family (from raw meta of a premise unit)
            def wflag(r):
                ms = [mech[(r["layer"], r["seed"], r["triad"], t)] for t in r["prem_taus"]]
                return "W 空" if all(m["W_empty"] for m in ms) else "W 非空"
            for lv in ("W 空", "W 非空"):
                add("KM-v1 见证族", lv, [r for r in pool if wflag(r) == lv])
    return rows


def s4_mech_table(seedtab, mech):
    rows, fails = [], []
    for layer in ("A", "ANF"):
        for triad in KM1_TRIADS:
            for scope, classes in (("S3（主）", ("S3",)), ("S2（描述）", ("S2",))):
                pool = [r for (lay, sd, tr), r in seedtab.items() if lay == layer and tr == triad
                        and r["class"] in classes and not r["excluded"] and r["S4"]]
                n = len(pool)
                sms = [(r, seed_mech(r, mech)) for r in pool]
                cnt = Counter(mech_class(s) for _, s in sms)
                flags = {
                    "(a) KM-v1 约束在 Joint 中绑定（任一失败 τ 单位 J 树 ≠ P 树）": sum(s["kmv1_binding_in_joint"] for _, s in sms),
                    "(b) KM-v1 见证族 W 为空": sum(s["W_empty"] for _, s in sms),
                    "(c) P-only 自身有 KM-v2 事件": sum(s["P_has_km2"] for _, s in sms),
                    "(c) J 的 KM-v2 事件全部已在 P-only 中": sum(s["all_events_in_P"] for _, s in sms),
                    "(c) J 树与 P 树逐步相同": sum(s["same_tree_JP_all"] for _, s in sms),
                    "(d) 含融合新事件（S4 ∧ S5）": sum(s["any_new_event"] for _, s in sms),
                    "被钉死的目标全部是 KM-v1 无见证的目标": sum(s["targets_kmv1_blind_only"] for _, s in sms),
                    "被钉死的事件只在跨接收者视图 |c| = 2": sum(s["pinned_crossrecip_only"] for _, s in sms)}
                for k, v in flags.items():
                    rows.append({"layer": layer, "triad": triad, "scope": scope, "item": k, "k": v, "n_fail_seeds": n,
                                 "share": v / n if n else math.nan, "label": LABEL})
                for k, v in sorted(cnt.items()):
                    rows.append({"layer": layer, "triad": triad, "scope": scope, "item": "机制类：" + k, "k": v,
                                 "n_fail_seeds": n, "share": v / n if n else math.nan, "label": LABEL})
                dec = [s["dec_share"] for _, s in sms]
                if dec:
                    rows.append({"layer": layer, "triad": triad, "scope": scope,
                                 "item": "J 违规质量中决策型占比（种子均值）", "k": "", "n_fail_seeds": n,
                                 "share": float(np.mean(dec)), "label": LABEL})
                for r, s in sms:
                    fails.append({"layer": layer, "triad": triad, "class": r["class"], "seed": r["seed"],
                                  "asset": r["asset"], "n_worlds": r["n_worlds"], "D3S": int(r["D3S"]),
                                  "fail_taus": "+".join(sorted(r["fail_taus"])),
                                  "prem_taus": "+".join(sorted(r["prem_taus"])),
                                  "templates": "|".join(r["templates"]), "has_full_result": int(r["has_full_result"]),
                                  "V1_prior": r["V1_prior"], "W_empty": int(s["W_empty"]),
                                  "J_tree_eq_P_tree": int(s["same_tree_JP_all"]),
                                  "J_events_all_in_P": int(s["all_events_in_P"]),
                                  "fusion_new_event": int(s["any_new_event"]),
                                  "targets_pinned": "|".join(s["targets_pinned"]),
                                  "n_targets_pinned_max": s["n_targets_pinned_max"],
                                  "J_km2_mass_max_failing_tau": r["J_mass_fail_max"],
                                  "decision_share": s["dec_share"], "mech_class": mech_class(s)})
    # comparison: premise-holding NON-failing S3 units — is KM-v1 binding there?
    for layer in ("A", "ANF"):
        for triad in KM1_TRIADS:
            ks = [k for k in mech if k[0] == layer and k[2] == triad]
            nf = [(k, mech[k]) for k in ks
                  if seedtab[(k[0], k[1], k[2])]["class"] == "S3"
                  and k[3] not in seedtab[(k[0], k[1], k[2])]["fail_taus"]]
            n = len(nf)
            for item, v in (("前提成立但未失败的 S3 单位：J 树 = P 树", sum(m["same_tree_JP"] for _, m in nf)),
                            ("前提成立但未失败的 S3 单位：W 为空", sum(m["W_empty"] for _, m in nf)),
                            ("前提成立但未失败的 S3 单位：P-only 有 KM-v2 事件", sum(m["P_has_km2"] for _, m in nf))):
                rows.append({"layer": layer, "triad": triad, "scope": "S3 前提成立未失败（τ 单位）", "item": item,
                             "k": v, "n_fail_seeds": n, "share": v / n if n else math.nan, "label": LABEL})
    return rows, fails


def p_inherit_table(units, seedtab):
    """unconditional view: among S3 seeds where P-only has a KM-v2 event and K1-only is KM-v2 safe (premK) and P-only
    has no posterior violation, how often does the KM-v1 joint fail? (premise ∧ P leaks) — fraction of premise seeds
    with P-only KM-v2 leak, and failure rate split by whether P-only leaks."""
    rows = []
    for layer in ("A", "ANF"):
        for triad in KM1_TRIADS:
            p = TRIADS[triad][2]
            pool = [r for (lay, sd, tr), r in seedtab.items() if lay == layer and tr == triad
                    and r["class"] == "S3" and not r["excluded"] and r["premise"]]
            for lv in (True, False):
                sub = [r for r in pool if any(fr(units[layer][r["seed"]][t]["m"][p]["km2_mass"]) > 0
                                              for t in r["prem_taus"]) == lv]
                n, k = len(sub), sum(r["S4"] for r in sub)
                lo, hi = wilson(k, n)
                rows.append({"layer": layer, "triad": triad, "scope": "S3 前提成立种子", "factor":
                             "P-only 在前提 τ 单位上有 KM-v2 事件", "level": int(lv), "n_premise_seeds": n,
                             "k_fail_seeds": k, "fail_rate": k / n if n else math.nan, "wilson_lo": lo,
                             "wilson_hi": hi, "share_of_failures": "", "label": LABEL})
    return rows


def concentration(seedtab):
    rows = []
    for layer in ("A", "ANF"):
        for triad in KM1_TRIADS:
            fail = [r for (lay, sd, tr), r in seedtab.items() if lay == layer and tr == triad
                    and r["class"] == "S3" and not r["excluded"] and r["S4"]]
            n = len(fail)
            if not n:
                continue
            for fac, fn in (("资产", lambda r: r["asset"]),
                            ("请求模板序列（有序）", lambda r: "|".join(r["templates"])),
                            ("请求模板集合（无序）", lambda r: "|".join(sorted(set(r["templates"]))))):
                c = Counter(fn(r) for r in fail)
                top = c.most_common()
                cum = 0
                for i, (lv, v) in enumerate(top[:5]):
                    cum += v
                    rows.append({"layer": layer, "triad": triad, "factor": fac, "rank": i + 1, "level": lv,
                                 "k_fail_seeds": v, "share": v / n, "cum_share": cum / n, "n_levels": len(c),
                                 "n_fail_seeds": n, "label": LABEL})
            masses = sorted((r["J_mass_fail_max"] for r in fail), reverse=True)
            tot = sum(masses)
            for k in (1, 3, 5, 10):
                rows.append({"layer": layer, "triad": triad, "factor": "种子 KM-v2 违规质量 top-k 份额",
                             "rank": k, "level": f"top-{k}", "k_fail_seeds": min(k, n),
                             "share": sum(masses[:k]) / tot if tot else math.nan, "cum_share": "",
                             "n_levels": n, "n_fail_seeds": n, "label": LABEL})
            hhi = sum((v / n) ** 2 for v in Counter(r["asset"] for r in fail).values())
            rows.append({"layer": layer, "triad": triad, "factor": "资产 HHI（1/3 = 均匀）", "rank": "", "level": "",
                         "k_fail_seeds": n, "share": hhi, "cum_share": "", "n_levels": 3, "n_fail_seeds": n,
                         "label": LABEL})
    return rows


def target_concentration(seedtab, mech):
    rows = []
    for layer in ("A", "ANF"):
        for triad in KM1_TRIADS:
            fail = [r for (lay, sd, tr), r in seedtab.items() if lay == layer and tr == triad
                    and r["class"] == "S3" and not r["excluded"] and r["S4"]]
            n = len(fail)
            c = Counter()
            for r in fail:
                for tgt in seed_mech(r, mech)["targets_pinned"]:
                    c[(r["asset"], tgt)] += 1
            for (a, tgt), v in c.most_common():
                rows.append({"layer": layer, "triad": triad, "factor": "被钉死目标（资产/目标，种子可多目标）",
                             "rank": "", "level": f"{a}/{tgt}", "k_fail_seeds": v, "share": v / n,
                             "cum_share": "", "n_levels": len(c), "n_fail_seeds": n, "label": LABEL})
    return rows


def full_stats(units, seedtab):
    rows = []
    for layer in ("A", "ANF"):
        for triad in TRIADS:
            for scope, classes in (("S3（主）", ("S3",)), ("全部结构类", ("S0", "S1", "S2", "S3"))):
                pool = [r for (lay, sd, tr), r in seedtab.items() if lay == layer and tr == triad
                        and r["class"] in classes and not r["excluded"]]
                if not pool:
                    continue
                # ---------------- S4, seed level
                N = len(pool)
                prem = [r for r in pool if r["premise"]]
                n, k = len(prem), sum(r["S4"] for r in prem)
                ev = [r for r in prem if r["S4"]]
                ind_c = [int(r["S4"]) for r in prem]
                ind_u = [int(r["S4"]) for r in pool]
                mass_u = [r["J_mass_fail_max"] if r["S4"] else 0.0 for r in pool]
                row = {"layer": layer, "triad": triad, "event": "S4", "scope": scope, "level": "种子（独立单位）",
                       "k_events": k, "n_independent_seeds_with_event": k, "n_cond_denominator": n,
                       "n_uncond_denominator": N,
                       "cond_rate": k / n if n else math.nan, "cond_cp_lo": cp(k, n)[0], "cond_cp_hi": cp(k, n)[1],
                       "cond_wilson_lo": wilson(k, n)[0], "cond_wilson_hi": wilson(k, n)[1],
                       "cond_boot_lo": boot_mean(ind_c)[0] if n else math.nan,
                       "cond_boot_hi": boot_mean(ind_c)[1] if n else math.nan,
                       "uncond_rate": k / N, "uncond_wilson_lo": wilson(k, N)[0], "uncond_wilson_hi": wilson(k, N)[1],
                       "uncond_boot_lo": boot_mean(ind_u)[0], "uncond_boot_hi": boot_mean(ind_u)[1],
                       "premise_rate": n / N, "premise_wilson_lo": wilson(n, N)[0], "premise_wilson_hi": wilson(n, N)[1],
                       "mean_mass_given_event": float(np.mean([r["J_mass_fail_max"] for r in ev])) if ev else math.nan,
                       "median_mass_given_event": float(np.median([r["J_mass_fail_max"] for r in ev])) if ev else math.nan,
                       "max_mass": max((r["J_mass_fail_max"] for r in ev), default=math.nan),
                       "mean_mass_uncond": float(np.mean(mass_u)), "mass_uncond_boot_lo": boot_mean(mass_u)[0],
                       "mass_uncond_boot_hi": boot_mean(mass_u)[1],
                       "mean_targets_pinned_given_event": "", "label": LABEL}
                rows.append(row)
                # ---------------- S4, unit level (seed × tau), cluster bootstrap by seed
                kk = [sum(1 for t in r["fail_taus"]) for r in pool]
                nn = [len(r["prem_taus"]) for r in pool]
                tt = [r["n_tau"] for r in pool]
                ku, nu, Nu = sum(kk), sum(nn), sum(tt)
                rows.append({"layer": layer, "triad": triad, "event": "S4", "scope": scope,
                             "level": "(种子, τ) 计算单位（非独立；按种子聚类 bootstrap）",
                             "k_events": ku, "n_independent_seeds_with_event": k, "n_cond_denominator": nu,
                             "n_uncond_denominator": Nu, "cond_rate": ku / nu if nu else math.nan,
                             "cond_cp_lo": "", "cond_cp_hi": "",
                             "cond_wilson_lo": wilson(ku, nu)[0], "cond_wilson_hi": wilson(ku, nu)[1],
                             "cond_boot_lo": boot_ratio(kk, nn)[0], "cond_boot_hi": boot_ratio(kk, nn)[1],
                             "uncond_rate": ku / Nu, "uncond_wilson_lo": wilson(ku, Nu)[0],
                             "uncond_wilson_hi": wilson(ku, Nu)[1],
                             "uncond_boot_lo": boot_ratio(kk, tt)[0], "uncond_boot_hi": boot_ratio(kk, tt)[1],
                             "premise_rate": nu / Nu, "label": LABEL})
                # ---------------- S5, seed level (denominator = seeds with >= 1 contract-ok unit)
                ok = [r for r in pool if r["S5_ok_taus"]]
                N5 = len(ok)
                k5 = sum(r["S5"] for r in ok)
                ev5 = [r for r in ok if r["S5"]]
                ind5 = [int(r["S5"]) for r in ok]
                m5 = [r["S5_mass_max"] for r in ok]
                rows.append({"layer": layer, "triad": triad, "event": "S5", "scope": scope, "level": "种子（独立单位）",
                             "k_events": k5, "n_independent_seeds_with_event": k5, "n_cond_denominator": "",
                             "n_uncond_denominator": N5, "cond_rate": "",
                             "uncond_rate": k5 / N5 if N5 else math.nan,
                             "uncond_cp_lo": cp(k5, N5)[0], "uncond_cp_hi": cp(k5, N5)[1],
                             "uncond_wilson_lo": wilson(k5, N5)[0], "uncond_wilson_hi": wilson(k5, N5)[1],
                             "uncond_boot_lo": boot_mean(ind5)[0], "uncond_boot_hi": boot_mean(ind5)[1],
                             "mean_mass_given_event": float(np.mean([r["S5_mass_max"] for r in ev5])) if ev5 else math.nan,
                             "median_mass_given_event": float(np.median([r["S5_mass_max"] for r in ev5])) if ev5 else math.nan,
                             "max_mass": max((r["S5_mass_max"] for r in ev5), default=math.nan),
                             "mean_mass_uncond": float(np.mean(m5)) if m5 else math.nan,
                             "mass_uncond_boot_lo": boot_mean(m5)[0], "mass_uncond_boot_hi": boot_mean(m5)[1],
                             "S5_with_S4_same_seed": sum(1 for r in ev5 if r["S4"]),
                             "S5_P_side_mass_total": sum(r["S5_P_mass"] for r in ok), "label": LABEL})
                k5u = [len(r["S5_taus"]) for r in ok]
                n5u = [len(r["S5_ok_taus"]) for r in ok]
                rows.append({"layer": layer, "triad": triad, "event": "S5", "scope": scope,
                             "level": "(种子, τ) 计算单位（非独立；按种子聚类 bootstrap）", "k_events": sum(k5u),
                             "n_independent_seeds_with_event": k5, "n_uncond_denominator": sum(n5u),
                             "uncond_rate": sum(k5u) / sum(n5u) if sum(n5u) else math.nan,
                             "uncond_wilson_lo": wilson(sum(k5u), sum(n5u))[0],
                             "uncond_wilson_hi": wilson(sum(k5u), sum(n5u))[1],
                             "uncond_boot_lo": boot_ratio(k5u, n5u)[0], "uncond_boot_hi": boot_ratio(k5u, n5u)[1],
                             "label": LABEL})
    return rows


def add_severity(rows, seedtab, mech):
    """targets pinned per failing seed (S4, KM1 triads, S3) -> fill mean_targets_pinned_given_event."""
    for row in rows:
        if row["event"] != "S4" or row["triad"] not in KM1_TRIADS or not row["level"].startswith("种子"):
            continue
        classes = ("S3",) if row["scope"].startswith("S3") else ("S0", "S1", "S2", "S3")
        fail = [r for (lay, sd, tr), r in seedtab.items() if lay == row["layer"] and tr == row["triad"]
                and r["class"] in classes and not r["excluded"] and r["S4"]]
        tp = [seed_mech(r, mech)["n_targets_pinned_max"] for r in fail if r["class"] in ("S2", "S3")]
        row["mean_targets_pinned_given_event"] = float(np.mean(tp)) if tp else math.nan
        row["dist_targets_pinned"] = json.dumps(dict(sorted(Counter(tp).items())))


def paired(seedtab):
    rows = []
    for layer in ("A", "ANF"):
        tri = [t for t in TRIADS if any(k[0] == layer and k[2] == t for k in seedtab)]
        for a, b in combinations(tri, 2):
            ra = {k[1]: r for k, r in seedtab.items() if k[0] == layer and k[2] == a}
            rb = {k[1]: r for k, r in seedtab.items() if k[0] == layer and k[2] == b}
            common = sorted(set(ra) & set(rb))
            s3 = [s for s in common if ra[s]["class"] == "S3" and not ra[s]["excluded"]]
            allc = [s for s in common if not ra[s]["excluded"]]
            both_prem = [s for s in s3 if ra[s]["premise"] and rb[s]["premise"]]
            metrics = (
                ("S4 无条件指示（S3 种子：前提 ∧ 失败）", s3, lambda r: float(r["S4"]), True),
                ("S4 条件指示（两臂前提同时成立的 S3 种子）", both_prem, lambda r: float(r["S4"]), True),
                ("S4 前提成立指示（S3 种子）", s3, lambda r: float(r["premise"]), True),
                ("Joint 有 KM-v2 违规（任一 τ；S3 种子）", s3, lambda r: float(r["J_viol"]), True),
                ("Joint KM-v2 违规质量（两 τ 均值；S3 种子）", s3, lambda r: r["J_mass_mean"], False),
                ("S5 指示（全部结构类，无契约破损种子）", [s for s in allc if ra[s]["S5_ok_taus"] and rb[s]["S5_ok_taus"]],
                 lambda r: float(r["S5"]), True),
                ("S5 新事件质量（两 τ 均值；全部结构类）", allc, lambda r: r["S5_mass_mean"], False))
            for name, ss, fn, binary in metrics:
                xa = np.array([fn(ra[s]) for s in ss])
                xb = np.array([fn(rb[s]) for s in ss])
                d = xa - xb
                lo, hi = boot_mean(d) if len(ss) else (math.nan, math.nan)
                row = {"layer": layer, "arm_a": a, "arm_b": b, "metric": name, "n_seeds": len(ss),
                       "mean_a": float(xa.mean()) if len(ss) else math.nan,
                       "mean_b": float(xb.mean()) if len(ss) else math.nan,
                       "diff_a_minus_b": float(d.mean()) if len(ss) else math.nan,
                       "boot_lo": lo, "boot_hi": hi, "n_pos": int((d > 0).sum()), "n_neg": int((d < 0).sum()),
                       "n_zero": int((d == 0).sum())}
                if binary:
                    row["mcnemar_exact_p"] = mcnemar_exact(int((d > 0).sum()), int((d < 0).sum()))
                row["label"] = LABEL
                rows.append(row)
    return rows


# ------------------------------------------------------------------------------------------------ dev vs formal
def dev_tables(seedtab, units):
    rec = [json.loads(l) for l in RECHECK.open()]
    probe = json.loads(PROBE.read_text())["instances"]

    def dev_count(sel, filt):
        sub = [r for r in rec if filt(r)]
        prem = [r for r in sub if r["paired"][sel]["v2"]["premise"]]
        return len(sub), len(prem), sum(r["paired"][sel]["v2"]["S4"] for r in prem)

    recon = []

    def addrow(step, source, layer, definition, n_all, n_prem, k, note=""):
        lo, hi = cp(k, n_prem)
        wlo, whi = wilson(k, n_prem)
        recon.append({"step": step, "source": source, "layer": layer, "definition": definition,
                      "n_instances_or_seeds": n_all, "n_premise": n_prem, "k_S4": k,
                      "cond_rate": k / n_prem if n_prem else math.nan, "cp_lo": lo, "cp_hi": hi,
                      "wilson_lo": wlo, "wilson_hi": whi, "note": note, "label": LABEL})

    new = lambda r: r["set"] == "NEW"                                        # noqa: E731
    for sel, tri in (("IMM", "KM1-IMM"), ("OPD", "KM1-OPD")):
        a = dev_count(sel, new)
        addrow(f"D0-{sel}", "DEV_REPORT §2.3 / RECHECK §1.2（原报 3/30）", "dev NEW 680000–680199",
               "L1 100 + L2 100（8 模板）；全部结构类 S0–S3；τ = 3/4 单个；实例层面；同控制器；KM-v2", *a)
        a = dev_count(sel, lambda r: new(r) and r["layer"] == "L1")
        addrow(f"D1-{sel}", "recheck_labels.jsonl", "dev NEW-L1 680000–680099",
               "只取 L1（与正式 A 同一生成器 gen.layer1）；全部结构类", *a)
        a = dev_count(sel, lambda r: new(r) and r["layer"] == "L1" and r["class"] == "S3")
        addrow(f"D2-{sel}", "recheck_labels.jsonl", "dev NEW-L1",
               "L1 且 S3（与正式主分析同一结构类）", *a)
        a = dev_count(sel, lambda r: r["set"] == "V25" and r["layer"] == "L1" and r["class"] == "S3")
        addrow(f"D3-{sel}", "recheck_labels.jsonl", "dev V25-L1 650000–650019", "L1 且 S3", *a)
        a = dev_count(sel, lambda r: new(r) and r["layer"] == "L2")
        addrow(f"D4-{sel}", "recheck_labels.jsonl", "dev NEW-L2 680100–680199",
               "L2 压力模板（正式 A 中不存在）；前提只在 s0_normal（S0 阴性对照）上成立", *a)
    # probe (v25 methods arms; IMMEDIATE only; JOINT_V1 = KM-v1+IMMEDIATE, K_ONLY, P_ONLY)
    ps = [r for r in probe if not r.get("excluded") and r["class"] == "S3"]
    pp = [r for r in ps if r["prem_v2"]]
    for arm, step in (("JOINT_V1", "D5-IMM"), ("MOD", "D5-MOD"), ("OPD", "D5-OPD")):
        k = sum(bool(r[arm]["km2_leak"] or r[arm]["p_viol"]) for r in pp)
        addrow(step, "probe_premise_v26.json", "dev 探针 680800–680999",
               f"L1 且 S3；v25 methods 臂 {arm}（K_ONLY / P_ONLY 为 v25 IMMEDIATE 组件；OPD 臂不是同控制器）",
               len(ps), len(pp), k, "只用于功效规划；口径接近 KM1-IMM 三元组，但不是 recheck 的同控制器复核")
    # pooled dev L1 S3 (V25-L1 + NEW-L1 + probe), IMMEDIATE
    n_v = dev_count("IMM", lambda r: r["set"] == "V25" and r["layer"] == "L1" and r["class"] == "S3")
    n_n = dev_count("IMM", lambda r: new(r) and r["layer"] == "L1" and r["class"] == "S3")
    kp = sum(bool(r["JOINT_V1"]["km2_leak"] or r["JOINT_V1"]["p_viol"]) for r in pp)
    addrow("D6-IMM", "合并（PREREG §9.1 已列）", "dev 全部 L1（V25-L1 + NEW-L1 + 探针）",
           "L1 且 S3；τ = 3/4；实例层面", n_v[0] + n_n[0] + len(ps), n_v[1] + n_n[1] + len(pp), n_v[2] + n_n[2] + kp,
           "PREREG §9.1：前提 34 / 276，失败 8 / 34（量级参照）")
    dev_pool = (n_v[1] + n_n[1] + len(pp), n_v[2] + n_n[2] + kp)
    # formal, harmonised step by step (KM1-IMM, A and ANF)
    for layer in ("A", "ANF"):
        for tri in ("KM1-IMM", "KM1-OPD", "MOD"):
            S = [r for (lay, sd, t), r in seedtab.items() if lay == layer and t == tri and not r["excluded"]]
            for tau in ("3/4", "1/2"):
                for scope, cl in (("S3", ("S3",)), ("全部结构类", ("S0", "S1", "S2", "S3"))):
                    sub = [r for r in S if r["class"] in cl]
                    np_ = sum(tau in r["prem_taus"] for r in sub)
                    k = sum(tau in r["fail_taus"] for r in sub)
                    addrow(f"F-{layer}-{tri}-tau{tau}-{scope}", "units.jsonl（正式）", f"正式 {layer}",
                           f"{scope}；只取 τ = {tau} 单位（与 dev 单 τ 口径对齐）；同控制器；KM-v2", len(sub), np_, k)
            for scope, cl in (("S3", ("S3",)), ("全部结构类", ("S0", "S1", "S2", "S3"))):
                sub = [r for r in S if r["class"] in cl]
                addrow(f"F-{layer}-{tri}-seed-{scope}", "units.jsonl（正式）", f"正式 {layer}",
                       f"{scope}；种子层面（前提 = 任一 τ；失败 = 任一前提 τ 失败）——正式口径" if scope == "S3"
                       else f"{scope}；种子层面", len(sub), sum(r["premise"] for r in sub), sum(r["S4"] for r in sub))
    # Fisher exact tests (descriptive)
    tests = []

    def fisher(name, k1, n1, k2, n2):
        _, p = stats.fisher_exact([[k1, n1 - k1], [k2, n2 - k2]])
        tests.append({"comparison": name, "k1": k1, "n1": n1, "k2": k2, "n2": n2,
                      "rate1": k1 / n1, "rate2": k2 / n2, "fisher_p_two_sided": float(p)})
    fA = [r for (lay, sd, t), r in seedtab.items() if lay == "A" and t == "KM1-IMM" and r["class"] == "S3"]
    fA34 = (sum("3/4" in r["fail_taus"] for r in fA), sum("3/4" in r["prem_taus"] for r in fA))
    fAseed = (sum(r["S4"] for r in fA), sum(r["premise"] for r in fA))
    fisher("dev NEW 原报 3/30 vs 正式 A 种子层面 36/106", 3, 30, *fAseed)
    fisher("dev NEW-L1-S3 3/12 vs 正式 A S3 τ=3/4 单位", n_n[2], n_n[1], *fA34)
    fisher("dev 全部 L1-S3（含探针）vs 正式 A S3 τ=3/4 单位", dev_pool[1], dev_pool[0], *fA34)
    fisher("dev 全部 L1-S3（含探针）vs 正式 A 种子层面", dev_pool[1], dev_pool[0], *fAseed)
    return recon, tests


def settings_table(units, seedtab):
    def lay_stats(layer):
        ss = units[layer]
        info = [seed_info(t) for t in ss.values()]
        n = len(info)
        assets = Counter(i["asset"] for i in info)
        cls = Counter(i["class"] for i in info)
        nf = sum(not i["has_full_result"] for i in info)
        nw = Counter(i["n_worlds"] for i in info)
        v1 = Counter(i["V1_prior"] for i in info)
        return (f"{n} 种子 × 2 τ = {2 * n} 单位",
                "；".join(f"{k} {v} ({v / n:.1%})" for k, v in sorted(assets.items())),
                "；".join(f"{k} {v}" for k, v in sorted(cls.items())),
                f"无完整结果反馈 {nf}/{n} ({nf / n:.1%})",
                "；".join(f"{k}: {v}" for k, v in sorted(nw.items())),
                "；".join(f"{k}: {v}" for k, v in sorted(v1.items(), key=lambda x: F(x[0]))))
    A, N = lay_stats("A"), lay_stats("ANF")
    rec = [json.loads(l) for l in RECHECK.open()]
    newl1 = [r for r in rec if r["set"] == "NEW" and r["layer"] == "L1"]
    dev_assets = Counter(r["asset"].split("_")[0] for r in newl1)
    dev_cls = Counter(r["class"] for r in rec if r["set"] == "NEW")
    dev_nw = Counter(r["n_worlds"] for r in newl1)
    rows = [
        ("生成器 / 代码路径", "v25 gen.layer1（NEW-L1 680000–680099）+ gen.layer2 8 个压力模板（NEW-L2 680100–680199）；v26 algos.py 精确有理单纯形；复核 v23 fengine（200/200 逐树一致）",
         "v25 gen.layer1（同一生成器，未改）；v27 algos_fast.py（HiGHS 浮点 LP + 精确复核，SCALE_REPORT VALIDATED）；审计 v25 methods 精确 Fraction",
         "同 A，但请求序列条件于不含完整结果反馈（重抽子流 v27/ANF/seq/{seed}/{i}）", "生成器与审计相同；求解器实现不同但已验证同一最终树（dryrun fast = exact）"),
        ("资产类型", f"NEW-L1：{'；'.join(f'{k} {v}' for k, v in sorted(dev_assets.items()))}；NEW-L2：8 个模板（A1/A2/A3 改写），每模板 12–13 个",
         A[1], N[1], "dev 3/30 的分母含 L2 压力模板，正式 A 没有 L2"),
        ("结构类 S0–S3", f"NEW 全部：{'；'.join(f'{k} {v}' for k, v in sorted(dev_cls.items()))}", A[2], N[2],
         "dev 3/30 的分母不限结构类；正式主分析只取 S3"),
        ("请求结构", "L1：sample_seq（H = 4，交替学生，登记权重）；L2：固定模板序列（3–4 步）", "sample_seq（H = 4，登记权重）",
         "sample_seq 条件于 NF（模板 ∉ {why, stage, stage2, same}）", ""),
        ("反馈类型", "L1 自然混合；L2 按模板", A[3], N[3] + "（构造上 100%）", "前提几乎只在 NF 实例上成立（PREREG §3.3）"),
        ("世界数 n_worlds", "NEW-L1：" + "；".join(f"{k}: {v}" for k, v in sorted(dev_nw.items())) + "；L2：12–48", A[4], N[4], ""),
        ("先验", "题池 / x_T 均匀（同一生成器）；V1_prior ∈ {1/2, 5/8, 3/4, 7/8}", "同 dev：" + A[5], N[5], "相同的先验构造"),
        ("τ", "3/4（生成器默认，单个）", "{1/2, 3/4}（同一实例改 Inst.tau）", "{1/2, 3/4}", "正式每种子 2 个 τ 单位，种子层面取 any"),
        ("κ", "999/1000", "999/1000", "999/1000", "相同"),
        ("η", "β = 1/2", "β = 1/2（η = 1 只作敏感性）", "β = 1/2", "相同"),
        ("S4 计量语义", "KM-v2（σ = v2）；KM-v1 下 S4 = 0", "KM-v2（σ = v2）", "KM-v2", "相同（不是 KM-v1 vs KM-v2 审计的差别）"),
        ("S4 前提", "K-only 在 KM-v2 下无违规 ∧ P-only 无后验越界（同控制器）", "同 dev（同控制器三元组，run_phase1.triad_labels）", "同 A", "定义相同"),
        ("S4 分母", "前提成立的实例（单 τ），不限结构类、含 L2：30 = L1-S0 2 + L1-S2 3 + L1-S3 12 + L2-S0（s0_normal 阴性对照）13",
         "前提成立的 S3 种子（任一 τ）：106（KM1-IMM / MOD）、108（KM1-OPD）", "125（三个 KM1 臂）",
         "**主要口径差**：dev 30 中 15 个是 S0、3 个是 S2，只有 12 个是与正式可比的 L1-S3"),
        ("聚合单位", "实例（= 种子；单 τ）", "种子（2 个 τ 单位取 any）", "种子", "any-τ 使种子层面失败率略高于单 τ 单位率"),
        ("比较的控制器", "KM1-IMM、KM1-OPD（同控制器）；MOD 只在探针（v25 臂）", "KM1-IMM、KM1-OPD、MOD、KM2-IMM、KM2-OPD", "KM1-IMM、KM1-OPD、MOD、KM2-IMM（无 J2|OPD）", ""),
        ("排除条件", "生成器结构排除（0 个）", "生成器结构排除（0 个）；不按前提 / V1 过滤", "同 A", "相同"),
        ("种子段", "680000–680199（NEW）、650000–650019（V25-L1）、680800–680999（探针）", "700000–700999", "701000–701499", "互不重叠"),
    ]
    return [{"item": a, "dev": b, "formal_A": c, "formal_ANF": d, "note": e, "label": LABEL} for a, b, c, d, e in rows]


def tau_relation(units, seedtab):
    out = {}
    for layer in ("A", "ANF"):
        ss = units[layer]
        n = len(ss)
        hi_v1 = sum(F(seed_info(t)["V1_prior"]) >= F(3, 4) for t in ss.values())
        S = [r for (lay, sd, t), r in seedtab.items() if lay == layer and t == "KM1-IMM" and r["class"] == "S3"]
        both = sum(len(r["prem_taus"]) == 2 for r in S)
        one = sum(len(r["prem_taus"]) == 1 for r in S)
        fb = sum(len(r["fail_taus"]) == 2 for r in S)
        f1 = sum(len(r["fail_taus"]) == 1 for r in S)
        out[layer] = {"n_seeds": n, "n_units": 2 * n, "seeds_V1_prior_ge_3/4（PREREG §3.4 称两 τ 行为相同；本分析未逐树核对）": hi_v1,
                      "KM1-IMM S3: 前提两 τ 都成立": both, "前提只一个 τ 成立": one,
                      "失败两 τ 都失败": fb, "失败只一个 τ": f1}
    return out


def main():
    units = load_formal()
    seedtab = build_seed_table(units)
    mech = mechanism(units, seedtab)
    out = {}
    settings = settings_table(units, seedtab)
    write_csv(HERE / "dev_vs_formal_settings.csv", settings)
    recon, tests = dev_tables(seedtab, units)
    write_csv(HERE / "dev_vs_formal_reconcile.csv", recon + [{"step": "TEST", **t, "label": LABEL} for t in tests])
    dec = s4_decomp(seedtab, mech) + p_inherit_table(units, seedtab)
    write_csv(HERE / "s4_decomp.csv", dec)
    mrows, fails = s4_mech_table(seedtab, mech)
    write_csv(HERE / "s4_mechanism.csv", mrows)
    write_csv(HERE / "s4_fail_seeds.csv", fails)
    write_csv(HERE / "s4_concentration.csv", concentration(seedtab) + target_concentration(seedtab, mech))
    fs_rows = full_stats(units, seedtab)
    add_severity(fs_rows, seedtab, mech)
    write_csv(HERE / "s4_s5_full_stats.csv", fs_rows)
    write_csv(HERE / "paired_diffs.csv", paired(seedtab))
    out["tau_relation"] = tau_relation(units, seedtab)
    out["fisher"] = tests
    out["n_mech_units"] = len(mech)
    out["label"] = LABEL
    (HERE / "posthoc_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
