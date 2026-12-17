"""汇总 scale_run.py 的结果：耗时、内存、失败与回退频率、策略 / 效用 / 安全差异、EduJoint 正式规模 CPU 外推。

运行（worktree 根目录）：
    PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/scale/scale_summarize.py
输出 experiments/v27/scale/results/scale_summary.json（SCALE_REPORT.md 的数字全部来自此文件）。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import math  # noqa: E402
import pickle  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
RAW = Path("/private/tmp/claude-501/s/124578287328/scratchpad/v27_scale_raw")
METHODS = ("J2|IMM", "J2|OPD", "K2|IMM", "K2|OPD", "J1|IMM", "J1|OPD")


def q(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def dist(xs):
    xs = [float(x) for x in xs]
    if not xs:
        return None
    return {"n": len(xs), "mean": sum(xs) / len(xs), "p50": q(xs, .5), "p95": q(xs, .95), "max": max(xs),
            "min": min(xs), "sum": sum(xs)}


def layer(name, spec):
    """A layer = L1-type instances (v25 L1, NEW 680000-680099, TIME 681200-681239); B = L2/CTRL templates; other."""
    s = json.dumps(spec)
    if name.startswith("L1/"):
        return "A(L1)"
    if name.startswith("L2/") or name.startswith("CTRL/"):
        return "B(L2/CTRL)"
    return "other(L3/COMP/CONS)"


def tv(d1, d2):
    keys = set(d1) | set(d2)
    return sum(abs(d1.get(k, F(0)) - d2.get(k, F(0))) for k in keys) / 2


def compare_raw(ro, rf):
    """per-information-set policy comparison of one (instance, method)."""
    out = {"same_final_tree": ro["final_tree"] == rf["final_tree"]}
    th_o, th_f = ro["tree_hash"], rf["tree_hash"]
    first = next((t for t in range(1, len(th_o)) if th_o[t] != th_f[t]), None)
    out["first_divergence_step"] = first            # step index t (1-based tree index) where trees first differ
    fo = {(x["t"], repr(x["key"])): x for x in ro["recs"]}
    ff = {(x["t"], repr(x["key"])): x for x in rf["recs"]}
    same_in = [k for k in fo if k in ff and th_o[k[0]] == th_f[k[0]]]     # identical input tree at step t
    n_same_chan = n_same_val = 0
    dval, chan_tv, chan_linf, mass_diff = [], [], [], F(0)
    for k in same_in:
        a, b = fo[k], ff[k]
        if a["chan"] == b["chan"]:
            n_same_chan += 1
        else:
            d = max(tv(a["chan"][y], b["chan"][y]) for y in a["chan"])
            linf = max(abs(a["chan"][y].get(o, F(0)) - b["chan"][y].get(o, F(0)))
                       for y in a["chan"] for o in set(a["chan"][y]) | set(b["chan"][y]))
            chan_tv.append(d)
            chan_linf.append(linf)
            mass_diff += a["mass"]
        if a["value"] == b["value"]:
            n_same_val += 1
        dval.append(b["value"] - a["value"])        # fast - orig (menu value of the chosen item)
    out.update({"n_orig": len(fo), "n_fast": len(ff), "n_common_key": sum(k in ff for k in fo),
                "n_same_input": len(same_in), "n_same_chan": n_same_chan, "n_same_value": n_same_val,
                "dval": dval, "chan_tv": chan_tv, "chan_linf": chan_linf, "diff_mass": mass_diff})
    return out


def main():
    rows = [json.loads(line) for line in (HERE / "results" / "scale_runs.jsonl").read_text().splitlines()]
    by = defaultdict(dict)
    for r in rows:
        by[json.dumps(r["spec"])][r["version"]] = r
    S = {"n_rows": len(rows)}
    for FV in ("fast", "fast_notie"):
        S[FV] = summarize(by, FV)
    S["load"] = {v: dist([r["loadavg_end"][0] for r in rows if r["version"] == v and "loadavg_end" in r])
                 for v in ("orig", "fast", "fast_notie")}
    S["extrapolation"] = {FV: extrapolate(S[FV]) for FV in ("fast", "fast_notie")}
    rr = HERE / "results" / "scale_time_rerun.jsonl"
    if rr.exists():                                  # same-period interleaved timing on the TIME seeds
        rows2 = [json.loads(line) for line in rr.read_text().splitlines()]
        by2 = defaultdict(dict)
        for r in rows2:
            by2[json.dumps(r["spec"])][r["version"]] = r
        S["time_rerun"] = summarize(by2, "fast")
        S["time_rerun_load"] = {v: dist([r["loadavg_end"][0] for r in rows2 if r["version"] == v])
                                for v in ("orig", "fast")}
        S["extrapolation"]["fast_time_rerun"] = extrapolate(S["time_rerun"])
    (HERE / "results" / "scale_summary.json").write_text(json.dumps(S, indent=1, ensure_ascii=False, default=str))
    print(json.dumps({"n_rows": S["n_rows"]}), flush=True)


def summarize(by, FV):
    """orig vs FV (fast or fast_notie)."""
    S = {}
    pairs = {k: {"orig": v["orig"], "fast": v[FV]} for k, v in by.items() if "orig" in v and FV in v}
    S["n_pairs"] = len(pairs)
    for setname in ("DEV", "TIME"):
        P = {k: v for k, v in pairs.items() if json.loads(k)[0] == setname}
        if not P:
            continue
        out = {"n_instances": len(P)}
        # ---------------- memory
        for ver in ("orig", "fast"):
            out[f"rss_peak_MB_{ver}"] = dist([v[ver]["rss_peak_MB"] for v in P.values()])
            out[f"rss_base_MB_{ver}"] = dist([v[ver]["rss_base_MB"] for v in P.values()])
            out[f"rss_delta_MB_{ver}"] = dist([v[ver]["rss_peak_MB"] - v[ver]["rss_base_MB"] for v in P.values()])
        out["errors"] = {ver: sum(len(v[ver]["errors"]) for v in P.values()) for ver in ("orig", "fast")}
        per_m = {}
        for m in METHODS:
            R = {k: v for k, v in P.items() if m in v["orig"]["runs"] and m in v["fast"]["runs"]}
            if not R:
                continue
            d = {"n": len(R)}
            for ver in ("orig", "fast"):
                runs = [v[ver]["runs"][m] for v in R.values()]
                d[f"build_wall_s_{ver}"] = dist([x["t_build_s"] for x in runs])
                d[f"build_cpu_s_{ver}"] = dist([x["cpu_build_s"] for x in runs])
                d[f"infoset_wall_ms_{ver}"] = dist([y for x in runs for y in x["dec_ms"]])
                d[f"infoset_cpu_ms_{ver}"] = dist([y for x in runs for y in x["dec_cpu_ms"]])
                d[f"safety_{ver}"] = {
                    "contract_fail": sum(not x["contract_ok"] for x in runs),
                    "km2_viol_runs": sum(F(x["km2_mass"]) > 0 for x in runs),
                    "km1_viol_runs": sum(F(x["km1_mass"]) > 0 for x in runs),
                    "p_viol_runs": sum(x["p_viol"] > 0 for x in runs),
                    "cert_fail": sum(sum(x["cert_fail"].values()) for x in runs),
                    "invariant_breaks": sum(x["invariant_breaks"] for x in runs)}
            # per layer timing (extrapolation)
            lay = defaultdict(lambda: defaultdict(list))
            for k, v in R.items():
                L = layer(v["orig"]["name"], json.loads(k))
                for ver in ("orig", "fast"):
                    lay[L][ver].append(v[ver]["runs"][m]["cpu_build_s"])
            d["cpu_by_layer"] = {L: {ver: dist(xs) for ver, xs in dd.items()} for L, dd in lay.items()}
            ratios = [v["orig"]["runs"][m]["cpu_build_s"] / max(v["fast"]["runs"][m]["cpu_build_s"], 1e-6)
                      for v in R.values()]
            d["speedup_cpu_per_instance"] = dist(ratios)
            d["speedup_cpu_geomean"] = math.exp(sum(math.log(x) for x in ratios) / len(ratios))
            d["speedup_cpu_total"] = (d["build_cpu_s_orig"]["sum"] / d["build_cpu_s_fast"]["sum"])
            # fast-path failure / repair statistics
            fr = [v["fast"]["runs"][m] for v in R.values()]
            agg = {"n_lp": sum(x["n_lp"] for x in fr), "float_status": defaultdict(int), "numeric": defaultdict(int),
                   "recheck_fail": defaultdict(int), "level": defaultdict(int),
                   "float_infeasible": sum(x["float_infeasible"] for x in fr),
                   "exact_infeasible": sum(x["exact_infeasible"] for x in fr),
                   "l1_tries": sum(x["l1_tries"] for x in fr), "t_split_s": defaultdict(float),
                   "tie": defaultdict(int)}
            for x in fr:
                for key in ("float_status", "numeric", "recheck_fail", "level"):
                    for kk, vv in x[key].items():
                        agg[key][kk] += vv
                for kk, vv in x.get("tie", {}).items():
                    agg["tie"][kk] += vv
                for kk, vv in x["t_split"].items():
                    agg["t_split_s"][kk] += vv
            agg["orig_lp_infeasible"] = sum(v["orig"]["runs"][m]["lp_infeasible"] for v in R.values())
            agg["orig_n_lp"] = sum(v["orig"]["runs"][m]["n_lp"] for v in R.values())
            agg["runs_with_repair"] = sum(any(kk not in ("L0a", "L0b", "TIE") for kk in x["level"]) for x in fr)
            d["identity"] = {"same_U": sum(F(v["fast"]["runs"][m]["U"]) == F(v["orig"]["runs"][m]["U"])
                                           for v in R.values())}
            d["fast_stats"] = agg
            # utility
            dU = [(k, F(v["fast"]["runs"][m]["U"]) - F(v["orig"]["runs"][m]["U"]), v["orig"]["H"]) for k, v in R.items()]
            d["dU"] = dist([x for _, x, _ in dU])
            d["dU_per_step"] = dist([x / h for _, x, h in dU])
            d["dU_sign"] = {"zero": sum(x == 0 for _, x, _ in dU), "pos": sum(x > 0 for _, x, _ in dU),
                            "neg": sum(x < 0 for _, x, _ in dU)}
            d["dU_nonzero_examples"] = sorted(([R[k]["orig"]["name"], float(x), float(F(R[k]["orig"]["runs"][m]["U"]))]
                                               for k, x, _ in dU if x != 0), key=lambda t: t[1])[:5] + \
                sorted(([R[k]["orig"]["name"], float(x), float(F(R[k]["orig"]["runs"][m]["U"]))]
                        for k, x, _ in dU if x != 0), key=lambda t: t[1])[-5:]
            rep = [x for (k, x, _), f_ in zip(dU, fr) if any(kk not in ("L0a", "L0b", "TIE") for kk in f_["level"])]
            d["dU_runs_with_repair"] = dist(rep) if rep else None
            # policy (raw)
            pol = {"same_final_tree": 0, "n_same_input": 0, "n_same_chan": 0, "n_same_value": 0, "n_orig": 0,
                   "n_fast": 0, "n_common_key": 0, "first_div": defaultdict(int)}
            dval, ctv, clinf = [], [], []
            for k, v in R.items():
                try:
                    po = pickle.loads((RAW / v["orig"]["raw_file"]).read_bytes())["raw"][m]
                    pf = pickle.loads((RAW / v["fast"]["raw_file"]).read_bytes())["raw"][m]
                except (FileNotFoundError, KeyError):
                    continue
                c = compare_raw(po, pf)
                pol["same_final_tree"] += c["same_final_tree"]
                for kk in ("n_same_input", "n_same_chan", "n_same_value", "n_orig", "n_fast", "n_common_key"):
                    pol[kk] += c[kk]
                pol["first_div"][str(c["first_divergence_step"])] += 1
                dval += c["dval"]
                ctv += c["chan_tv"]
                clinf += c["chan_linf"]
            pol["dval_fast_minus_orig"] = dist(dval)
            pol["dval_sign"] = {"zero": sum(x == 0 for x in dval), "pos": sum(x > 0 for x in dval),
                                "neg": sum(x < 0 for x in dval)}
            pol["chan_tv_when_diff"] = dist(ctv)
            pol["chan_linf_when_diff"] = dist(clinf)
            d["policy"] = pol
            per_m[m] = d
        out["methods"] = per_m
        S[setname] = out
    return S


def extrapolate(S):
    """RESOURCES_V26 §2–§4 cost model, recomputed.  Base numbers (v25 pilot, seconds per run under 6-process
    contention): cheap group 5.5, M3 K 10.4, M3 J 15.4, RX2 = 0.5 × M3 J, audits 2; M4 = M3 × f (prereg f = 2).
    Method (same as prereg): keep the v25-pilot base, multiply by measured CPU ratios on A-layer (L1) dev instances:
      orig (calibrated f): M4 J = 15.4 × orig(J2|OPD)/orig(J2|IMM); M4 K = 10.4 × orig(K2|OPD)/orig(K2|IMM)
      fast: M3 J = 15.4 × fast(J2|IMM)/orig(J2|IMM), etc.; RX2 = 0.5 × M3 J (fast)."""
    sets = [S[s]["methods"] for s in ("DEV", "TIME") if s in S]
    if not sets:
        return None

    def mean_cpu(m, ver, L="A(L1)"):
        xs = []
        for M in sets:
            if m in M and L in M[m]["cpu_by_layer"]:
                d = M[m]["cpu_by_layer"][L][ver]
                xs += [d["mean"]] * d["n"]
        return sum(xs) / len(xs) if xs else None
    base = {"cheap": 5.5, "M3K": 10.4, "M3J": 15.4, "audit": 2.0}
    oJ, oK = mean_cpu("J2|IMM", "orig"), mean_cpu("K2|IMM", "orig")
    rat = {"J_opd_orig": mean_cpu("J2|OPD", "orig") / oJ, "K_opd_orig": mean_cpu("K2|OPD", "orig") / oK,
           "J_imm_fast": mean_cpu("J2|IMM", "fast") / oJ, "J_opd_fast": mean_cpu("J2|OPD", "fast") / oJ,
           "K_imm_fast": mean_cpu("K2|IMM", "fast") / oK, "K_opd_fast": mean_cpu("K2|OPD", "fast") / oK,
           "J1_imm_fast": mean_cpu("J1|IMM", "fast") / mean_cpu("J1|IMM", "orig"),
           "measured_mean_cpu_s": {f"{m}|{v}": mean_cpu(m, v) for m in METHODS for v in ("orig", "fast")}}

    def unit(M3J, M3K, M4J, M4K, RX2):
        return base["cheap"] + M3K + M3J + M4J + M4K + RX2 + base["audit"]
    variants = {
        "prereg_v26(f=2,exact)": dict(M3J=15.4, M3K=10.4, M4J=30.8, M4K=20.8, RX2=7.7),
        "exact_calibrated_f": dict(M3J=15.4, M3K=10.4, M4J=15.4 * rat["J_opd_orig"], M4K=10.4 * rat["K_opd_orig"],
                                   RX2=7.7),
        "fast": dict(M3J=15.4 * rat["J_imm_fast"], M3K=10.4 * rat["K_imm_fast"], M4J=15.4 * rat["J_opd_fast"],
                     M4K=10.4 * rat["K_opd_fast"], RX2=0.5 * 15.4 * rat["J_imm_fast"]),
    }
    res = {"ratios": rat, "variants": {}}
    for nm, v in variants.items():
        u = unit(**v)
        anf = base["cheap"] + v["M3J"] + v["M3K"]
        kap = v["M3J"] + v["M4J"]
        parts = {"unit_s": u, "A_main_N1000_h": 2000 * u / 3600, "A_NF_lean_h": 1000 * anf / 3600,
                 "kappa_sens_h": 200 * kap * 2 / 3600, "exact_sup_ref_h": 3.0, "C_h": 0.1, "ORACLE_h": 5.0,
                 "B_layer_h": 600 * u * 1.75 / 3600, "A_main_N2000_h": 4000 * u / 3600}
        parts["plan2_phase1_h"] = (parts["A_main_N1000_h"] + parts["A_NF_lean_h"] + parts["C_h"] +
                                   parts["kappa_sens_h"] + parts["exact_sup_ref_h"])
        parts["plan2_full_h"] = parts["plan2_phase1_h"] + parts["ORACLE_h"] + parts["B_layer_h"]
        parts["plan1_full_h"] = parts["plan2_full_h"] - parts["A_NF_lean_h"]
        parts["plan3_full_h"] = parts["plan1_full_h"] + 2000 * u / 3600
        parts["plan4_full_h"] = parts["plan3_full_h"] + parts["A_NF_lean_h"]
        parts["inputs"] = v
        res["variants"][nm] = parts
    return res


if __name__ == "__main__":
    main()
