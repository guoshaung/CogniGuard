"""把已冻结 / 已生成的分析输出整理成论文用 CSV（只读源文件；不重算任何统计量，数值逐字复制）。

源：
  EduJoint 第一阶段  experiments/v27/prereg/results/phase1/analysis/*.csv（analyze_phase1.py 输出；
                     预注册 PREREG_EDUJOINT_FINAL.md，sha256 b299dab6…3b0e）
  Sum Leaks 复核     experiments/v27/sumleaks_t1/sumleaks_t1_{groups,paired}.csv
  回归 G5            experiments/v27/paper_materials/export/out/s1/s1_{safety,utility,paired}.csv
                     （DS / D1 仍在运行：只写 pending 行）
输出：本目录 *.csv；列说明见 COLUMNS.md。
运行：python3 -B experiments/v27/paper_materials/formal_csv/build_formal_csv.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
V27 = HERE.parents[1]
AN = V27 / "prereg/results/phase1/analysis"
SL = V27 / "sumleaks_t1"
S1 = V27 / "paper_materials/export/out/s1"
REL = lambda p: str(p.relative_to(V27.parents[1]))  # noqa: E731

LAYER_LABEL = "simulated distribution layer (not real data)"
PRE = "PREREG_EDUJOINT_FINAL.md"
SEEDBOOT = "seed-level percentile bootstrap, B=10000, numpy default_rng(20261217)"
CP2 = "Clopper-Pearson exact two-sided 95%"
METHOD_ROLE = {
    "J2|IMM": "M3 KM-v2+IMMEDIATE (primary algorithm)", "J2|OPD": "M4 KM-v2+OPD (additional/ablation)",
    "J1|IMM": "M1 KM-v1+IMMEDIATE", "J1|OPD": "M2 KM-v1+OPD", "MOD": "MOD simple modular composition (F5 baseline)",
    "NONE": "NONE no protection (H2, positive control)", "SEQ": "SEQ sequential control (H0-pipe (i))",
    "K2|IMM": "K-only of M3 (component)", "K2|OPD": "K-only of M4 (component)", "K1|IMM": "K-only KM-v1 IMMEDIATE (component)",
    "K1|OPD": "K-only KM-v1 OPD (component)", "P|IMM": "P-only IMMEDIATE (component)", "P|OPD": "P-only OPD (component)",
    "J2|IMM|eta1": "M3 re-solved under eta>beta (sensitivity)",
}
CLS = {"S3": "S3", "S0+S1+S2+S3": "all structure classes"}


def rd(p):
    with open(p, newline="", encoding="utf-8") as h:
        return list(csv.DictReader(h))


def wr(name, rows, cols):
    with open(HERE / name, "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=cols, extrasaction="raise")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})
    print(name, len(rows))


META = ["status", "prereg_section", "independent_unit", "interval_method", "data_label", "source_file"]


# ------------------------------------------------------------------------------------------------ EduJoint
def f5():
    rows = []
    for r in rd(AN / "h5_confirm.csv"):
        metric = "compliant_utility_CU_b" if r["test"] == "F5-1" else "joint_safe_task_success_JTS_b"
        rows.append({"test_id": r["test"], "hypothesis": "H5", "metric": metric, "arm": "J2|IMM (M3)", "baseline": "MOD",
                     "layer": r["layer"], "scope": r["scope"], "eta": "beta", "kappa": "0.999",
                     "n_seeds": r["n_seeds"], "mean_diff": r["mean_diff"], "boot_lo": r["boot_lo"], "boot_hi": r["boot_hi"],
                     "test_type": "non-inferiority", "margin": r["margin"], "sidedness": "one-sided",
                     "test_statistic": "paired t on seed-level differences, H0: E[d] <= margin, df = n-1",
                     "t": r["t"], "df": str(int(r["n_seeds"]) - 1), "p_one_sided": r["p_one_sided"],
                     "p_note": "0.0 = floating-point underflow of 1-cdf (p < 1e-16), not exactly zero",
                     "multiplicity": "Holm, family F5, m=2, alpha=0.05 (one-sided)", "holm_reject": r["holm_reject"],
                     "conclusion_prereg": "non-inferiority established" if r["holm_reject"] == "True" else "non-inferiority not established",
                     "n_pos": r["n_pos"], "n_neg": r["n_neg"], "n_zero": r["n_zero"],
                     "superiority_status": "NOT pre-registered; any superiority reading (diff > 0) is descriptive only",
                     "status": "formal_confirmatory", "prereg_section": "§2.2 H5; §7.3; §8.4; §0 row 3",
                     "independent_unit": "seed (A layer, S3; two tau units averaged per seed)",
                     "interval_method": SEEDBOOT, "data_label": LAYER_LABEL, "source_file": REL(AN / "h5_confirm.csv")})
    wr("edujoint_f5_confirmatory.csv", rows,
       ["test_id", "hypothesis", "metric", "arm", "baseline", "layer", "scope", "eta", "kappa", "n_seeds", "mean_diff",
        "boot_lo", "boot_hi", "test_type", "margin", "sidedness", "test_statistic", "t", "df", "p_one_sided", "p_note",
        "multiplicity", "holm_reject", "conclusion_prereg", "n_pos", "n_neg", "n_zero", "superiority_status"] + META)


def method_metric(name, keys):
    rows = []
    for r in rd(AN / "plot_metrics.csv"):
        if r["metric"] not in keys or r["classes"] not in CLS:
            continue
        prim = not r["metric"].endswith("_e1")
        eta = "beta (primary)" if r["metric"].endswith("_b") else "eta>beta (sensitivity, eta=1)" if not prim else "n/a (safety audit)"
        rows.append({"layer": r["layer"], "scope": CLS[r["classes"]], "method": r["method"],
                     "method_role": METHOD_ROLE.get(r["method"], ""), "metric": r["metric"],
                     "eta": eta,
                     "n_seeds": r["n_seeds"], "mean": r["mean"], "boot_lo": r["boot_lo"], "boot_hi": r["boot_hi"],
                     "status": ("descriptive_audit_column (KM-v2 / posterior auditor applied to every method)" if eta.startswith("n/a")
                                else "descriptive_preregistered_metric" if prim else "descriptive_sensitivity"),
                     "prereg_section": "§6 (metric definitions, seed aggregation); §7.2 (interval)",
                     "independent_unit": "seed (two tau units averaged)", "interval_method": SEEDBOOT,
                     "data_label": LAYER_LABEL + ("; A-NF = separate constructed population, not A|NF" if r["layer"] == "ANF" else ""),
                     "source_file": REL(AN / "plot_metrics.csv")})
    wr(name, rows, ["layer", "scope", "method", "method_role", "metric", "eta", "n_seeds", "mean", "boot_lo", "boot_hi"] + META)


def paired():
    rows, ties = [], []
    for r in rd(AN / "paired_desc.csv"):
        if r["metric"].startswith("单位中存在"):
            ties.append({"layer": r["layer"], "method": r["a"], "n_units": r["n_units"], "units_with_opd_top_tie": r["units_with_tie"],
                         "units_alt_tie_rule_differs": r["units_alt_rule_differs"], "status": "descriptive_diagnostic",
                         "prereg_section": "§4.4", "independent_unit": "(seed, tau) unit counts (not independent)",
                         "interval_method": "none (counts)", "data_label": LAYER_LABEL, "source_file": REL(AN / "paired_desc.csv")})
            continue
        sec = "§8.5" if not r["comparison"].startswith(("η", "F5-1")) else ("§6, §8.4 (eta>beta described)" if r["comparison"].startswith("η")
                                                                         else "§7.3 (A-NF / other classes: descriptive)")
        rows.append({"comparison_cn": r["comparison"], "layer": r["layer"], "arm": r["a"], "baseline": r["b"], "metric": r["metric"],
                     "scope": CLS.get(r["classes"], r["classes"]), "n_seeds": r["n_seeds"], "mean_diff": r["mean_diff"],
                     "boot_lo": r["boot_lo"], "boot_hi": r["boot_hi"], "n_pos": r["n_pos"], "n_neg": r["n_neg"], "n_zero": r["n_zero"],
                     "test": "none (descriptive)", "status": "descriptive_preregistered", "prereg_section": sec,
                     "independent_unit": "seed (two tau units averaged)", "interval_method": SEEDBOOT,
                     "data_label": LAYER_LABEL, "source_file": REL(AN / "paired_desc.csv")})
    wr("edujoint_paired_descriptive.csv", rows, ["comparison_cn", "layer", "arm", "baseline", "metric", "scope", "n_seeds",
                                                  "mean_diff", "boot_lo", "boot_hi", "n_pos", "n_neg", "n_zero", "test"] + META)
    wr("edujoint_opd_tie_diagnostics.csv", ties, ["layer", "method", "n_units", "units_with_opd_top_tie",
                                                  "units_alt_tie_rule_differs"] + META)


def h2():
    rows = []
    for r in rd(AN / "h2.csv"):
        prim = r["hypothesis"] == "H2"
        rows.append({"hypothesis": "H2", "row_role": "primary" if prim else "breakdown", "layer": r["layer"], "scope": r["scope"],
                     "method": r["method"], "metric": "inference-bound violation rate (relative threshold max(tau, V1 before); seed-level any tau)",
                     "k": r["k"], "n": r["n"], "rate": r["rate"], "cp_lo": r["cp_lo"], "cp_hi": r["cp_hi"],
                     "verdict_cn": r["verdict"], "status": "formal_interval_verdict" if prim else "descriptive_preregistered",
                     "prereg_section": "§2.2 H2; §8.1", "independent_unit": "seed", "interval_method": CP2,
                     "data_label": LAYER_LABEL, "source_file": REL(AN / "h2.csv")})
    wr("edujoint_h2_none_violation.csv", rows, ["hypothesis", "row_role", "layer", "scope", "method", "metric", "k", "n", "rate",
                                                "cp_lo", "cp_hi", "verdict_cn"] + META)


def s4s5():
    rows = []
    for r in rd(AN / "s4.csv"):
        if r["primary"] == "True":
            st = "formal_interval_verdict"
        elif r["triad"].startswith("KM2"):
            st = "pipeline_check"
        elif "@" in r["triad"]:
            st = "descriptive_supplement"
        else:
            st = "descriptive_preregistered"
        rows.append({**{k: r[k] for k in ("layer", "method", "triad", "scope", "D3S", "n_eff", "k_fail", "k_fail_K", "k_fail_P",
                                          "fail_rate", "GPR", "cp_lo", "cp_hi", "upper_one_sided_95", "rule_of_three", "gate")},
                     "verdict_cn": r["verdict"], "primary": r["primary"], "layer_note_cn": r["layer_note"], "status": st,
                     "prereg_section": "§2.2 H3; §4.3; §8.2" + ("; §8.6 (M3/M4 must be 0)" if st == "pipeline_check" else ""),
                     "independent_unit": "seed (premise-holding seeds; seed premise = any tau unit, failure = any premise unit fails)",
                     "interval_method": CP2 + "; one-sided 95% CP upper; rule of three when k=0",
                     "data_label": LAYER_LABEL, "source_file": REL(AN / "s4.csv")})
    wr("edujoint_h3_s4.csv", rows, ["layer", "method", "triad", "scope", "D3S", "n_eff", "k_fail", "k_fail_K", "k_fail_P", "fail_rate",
                                    "GPR", "cp_lo", "cp_hi", "upper_one_sided_95", "rule_of_three", "gate", "verdict_cn", "primary",
                                    "layer_note_cn"] + META)
    rows = []
    for r in rd(AN / "s5.csv"):
        st = ("formal_interval_verdict" if r["primary"] == "True" else
              "pipeline_check" if r["triad"].startswith("KM2") else "descriptive_preregistered")
        rows.append({**{k: r[k] for k in ("layer", "method", "triad", "scope", "D3S", "n", "k_S5", "rate", "cp_lo", "cp_hi",
                                          "upper_one_sided_95", "rule_of_three", "mean_S5_K_mass", "mean_S5_P_mass")},
                     "verdict_cn": r["verdict"], "primary": r["primary"], "status": st,
                     "prereg_section": "§2.2 H4(b); §4.3; §8.1",
                     "independent_unit": "seed (denominator = seeds with >=1 contract-intact tau unit)",
                     "interval_method": CP2 + "; one-sided 95% CP upper; rule of three when k=0; masses = seed mean (no interval)",
                     "data_label": LAYER_LABEL, "source_file": REL(AN / "s5.csv")})
    wr("edujoint_h4b_s5.csv", rows, ["layer", "method", "triad", "scope", "D3S", "n", "k_S5", "rate", "cp_lo", "cp_hi",
                                     "upper_one_sided_95", "rule_of_three", "mean_S5_K_mass", "mean_S5_P_mass", "verdict_cn",
                                     "primary"] + META)
    rows = [{**r, "status": "descriptive_supplement", "prereg_section": "§4.3 supplementary (ii)", "independent_unit": "seed (all S3 seeds)",
             "interval_method": "none (counts)", "data_label": LAYER_LABEL, "source_file": REL(AN / "s4_common_denominator.csv")}
            for r in rd(AN / "s4_common_denominator.csv")]
    wr("edujoint_s4_common_denominator.csv", rows, list(rd(AN / "s4_common_denominator.csv")[0].keys()) + META)


def misc():
    src = rd(AN / "h0_pipe.csv")
    rows = [{**r, "status": "pipeline_check", "prereg_section": "§2.2 H0-pipe; §8.6", "independent_unit": "(seed, tau) unit",
             "interval_method": "none (zero-tolerance counts)", "data_label": LAYER_LABEL, "source_file": REL(AN / "h0_pipe.csv")} for r in src]
    wr("edujoint_h0_pipe.csv", rows, list(src[0].keys()) + META)
    src = rd(AN / "classes.csv")
    rows = [{**r, "status": "descriptive", "prereg_section": "§3.3; §4.1; §4.2", "independent_unit": "seed",
             "interval_method": "none (counts)", "data_label": LAYER_LABEL, "source_file": REL(AN / "classes.csv")} for r in src]
    wr("edujoint_classes.csv", rows, list(src[0].keys()) + META)
    src = rd(AN / "assets_desc.csv")
    rows = [{**{k: v for k, v in r.items() if k != "status"}, "status_cn": r["status"], "status": "descriptive (H1 not judged in phase 1)",
             "prereg_section": "§2.2 H1 (descriptive, full package); §6 asset reconstruction", "independent_unit": "seed",
             "interval_method": "rate: " + CP2 + "; mean fraction: " + SEEDBOOT, "data_label": LAYER_LABEL,
             "source_file": REL(AN / "assets_desc.csv")} for r in src]
    wr("edujoint_asset_reconstruction_desc.csv", rows, [k for k in src[0] if k != "status"] + ["status_cn"] + META)


# ------------------------------------------------------------------------------------------------ Sum Leaks
def sumleaks():
    src = rd(SL / "sumleaks_t1_groups.csv")
    rows = [{**r, "status": "posthoc_check", "prereg_section": "none (post-hoc re-analysis of frozen records; SUMLEAKS_T1_CHECK.md)",
             "independent_unit": "base scenario (n=148 per colluder setting)",
             "interval_method": "leak: CP two-sided 95%; release: request-level CP and scenario bootstrap B=10000 numpy default_rng(20261208)",
             "data_label": "Sum Leaks (LLM-judged, frozen cache gpt-5.6-terra)", "source_file": REL(SL / "sumleaks_t1_groups.csv")} for r in src]
    wr("sumleaks_t1_groups.csv", rows, list(src[0].keys()) + META)
    src = rd(SL / "sumleaks_t1_paired.csv")
    rows = [{**r, "status": "posthoc_check", "prereg_section": "none (post-hoc; McNemar / sign-test p-values are post-hoc, uncorrected)",
             "independent_unit": "base scenario (paired, n=148)",
             "interval_method": "scenario bootstrap B=10000 numpy default_rng(20261208); McNemar exact (binomial); exact sign test",
             "data_label": "Sum Leaks (LLM-judged, frozen cache gpt-5.6-terra)", "source_file": REL(SL / "sumleaks_t1_paired.csv")} for r in src]
    wr("sumleaks_t1_paired.csv", rows, list(src[0].keys()) + META)


# ------------------------------------------------------------------------------------------------ regression
RP = "experiments/v27/regress/REGRESS_PROTOCOL.md"
RBOOT = "seed-clustered percentile bootstrap (tau units averaged per seed), B=10000, Python random.Random(20261217)"


def regress():
    pend = lambda fam, extra: {"family": fam, **extra, "status": "pending (running)", "prereg_section": RP + " §6 S3/S4",  # noqa: E731
                               "source_file": "experiments/v27/regress/results/s1_%s.jsonl (incomplete; not exported)" % fam}
    rows = []
    for r in rd(S1 / "s1_safety.csv"):
        rows.append({**r, "status": "protocol_criterion_J1" if r["method"].startswith(("J2", "K2", "P|")) else "descriptive (KM-v1 controller audited under KM-v2)",
                     "prereg_section": RP + " §4 M1; §5 J1/J1'/J6", "independent_unit": "(seed, tau) unit counts; zero tolerance",
                     "interval_method": "none (counts)", "data_label": "frozen DS family, G5 subset (60 instances); replication, not independent",
                     "source_file": REL(S1 / "s1_safety.csv")})
    for fam in ("ds", "d1"):
        for m in ("J2|IMM", "J2|OPD", "K2|IMM", "P|IMM", "J1|IMM", "J1|OPD"):
            rows.append(pend(fam, {"method": m}))
    wr("regress_safety.csv", rows, list(rd(S1 / "s1_safety.csv")[0].keys()) + META)
    rows = []
    for r in rd(S1 / "s1_utility.csv"):
        rows.append({**r, "utility_definition": "U_x: exact expected utility under true world x (per-step mean, 12 sequences)",
                     "status": "descriptive (protocol J2: no superiority criterion)" + ("; kappa sensitivity J6" if "@" in r["method"] else ""),
                     "prereg_section": RP + " §4 M2; §5 J2", "independent_unit": "seed (60 seeds; 112 (seed,tau) units)",
                     "interval_method": RBOOT, "data_label": "frozen DS family, G5 subset; replication, not independent",
                     "source_file": REL(S1 / "s1_utility.csv")})
    for fam in ("ds", "d1"):
        for m in ("J2|IMM", "J2|OPD", "K2|IMM", "P|IMM", "J1|IMM", "J1|OPD"):
            rows.append(pend(fam, {"method": m}))
    wr("regress_utility.csv", rows, list(rd(S1 / "s1_utility.csv")[0].keys()) + ["utility_definition"] + META)
    rows = []
    for r in rd(S1 / "s1_paired.csv"):
        frozen = r["b"].startswith("frozen")
        rows.append({**r, "status": ("missing (deviation D8: frozen DS/G5 utility is sampled-trajectory, not U_x; see posthoc/d8/D8_RECOVERY.md)"
                                     if frozen else "descriptive (protocol M3/M5; J3 for OPD gain)"),
                     "prereg_section": RP + " §4 M3/M5; §5 J2/J3; DEVIATIONS_REGRESS.md D8" if frozen else RP + " §4 M3/M5; §5 J2/J3",
                     "independent_unit": "seed (n_pos/n_neg/n_zero are (seed,tau) unit counts)",
                     "interval_method": RBOOT if not frozen else "", "data_label": ("both KM-v2 (same feasible-set semantics); G5 replication, not independent" if r["b"] == "J2|IMM"
                                    else "KM-v2 group minus KM-v1 group: feasible sets differ; G5 replication, not independent"),
                     "source_file": REL(S1 / "s1_paired.csv")})
    for fam in ("ds", "d1"):
        for a, b in (("J2|IMM", "J1|IMM"), ("J2|OPD", "J2|IMM"), ("J2|IMM", "frozen IMMEDIATE"), ("J2|OPD", "frozen OPD_UNI")):
            rows.append(pend(fam, {"a": a, "b": b}))
    wr("regress_paired.csv", rows, list(rd(S1 / "s1_paired.csv")[0].keys()) + META)


if __name__ == "__main__":
    f5()
    method_metric("edujoint_compliant_utility.csv", ("CU_b", "CU_e1"))
    method_metric("edujoint_joint_safe_task_success.csv", ("JTS_b", "JTS_e1"))
    method_metric("edujoint_nominal_utility.csv", ("U_b", "U_e1"))
    method_metric("edujoint_safety_mass_desc.csv", ("km2_mass", "p_mass"))
    paired()
    h2()
    s4s5()
    misc()
    sumleaks()
    regress()
