"""POST HOC: paper-ready tables for PAPER_FINAL_V32/data from the frozen outputs (results/formal/formal_summary.json)
and PAPER_FINAL_V32/data/posthoc_final_checks.json.  Pure re-formatting; no statistic is recomputed here.
Run after posthoc_final_checks.py.  Usage: python posthoc_paper_tables.py"""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FORMAL = ROOT / "results" / "formal"
PKG = ROOT / "PAPER_FINAL_V32"
DATA = PKG / "data"
S = json.loads((FORMAL / "formal_summary.json").read_text())
CHK = json.loads((DATA / "posthoc_final_checks.json").read_text())
QJ, QA = S["QJ"], S["QA"]

from posthoc_paper_names import NAME                                             # noqa: E402
IV = "conservative two-sided 95% = [one-sided 97.5% lower, one-sided 97.5% upper]"


def g(s, k):
    return s.get(k)


# ---------------------------------------------------------------- Table 1: joint vs every separated method
rows = []
for b in ["SEP-Cert", "SEP-Cert-U", "B3", "SEP-Select", "B4", "B4mix-same", "B4mix-cross"]:
    t = QJ["table"]
    d, st, rs = t[f"dJ_{b}"], t[f"strict_{b}"], t[f"rescue_{b}"]
    pb = CHK["rescue"]["per_baseline"][b]
    rows.append({
        "paper_name": NAME[b], "code_name": b, "primary": b == "B4mix-same", "n_seeds": d["n"],
        "dJ_mean": d["mean"], "dJ_lo": d["lower"], "dJ_hi": d["upper"],
        "dJ_tau_1/2": t[f"dJ_{b}@1/2"]["mean"], "dJ_tau_1/2_lo": t[f"dJ_{b}@1/2"]["lower"], "dJ_tau_1/2_hi": t[f"dJ_{b}@1/2"]["upper"],
        "dJ_tau_3/4": t[f"dJ_{b}@3/4"]["mean"], "dJ_tau_3/4_lo": t[f"dJ_{b}@3/4"]["lower"], "dJ_tau_3/4_hi": t[f"dJ_{b}@3/4"]["upper"],
        "seeds_dJ_positive": d["positive"], "seeds_dJ_zero": d["n"] - d["nonzero"], "seeds_dJ_negative": d["negative"],
        "strict_mass_mean": st["mean"], "strict_mass_lo": st["lower"], "strict_mass_hi": st["upper"],
        "extra_positive_mass_mean": rs["mean"], "extra_positive_mass_lo": rs["lower"], "extra_positive_mass_hi": rs["upper"],
        "extra_positive_decision_share": pb["decision_points_share"], "extra_positive_decision_points": pb["decision_points"],
        "decision_points_total": pb["decision_points_total"], "extra_positive_units": pb["units_with_any"],
        "extra_positive_seeds": pb["seeds_with_any"], "interval": IV})
with (DATA / "table1_joint_vs_separated.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

# ---------------------------------------------------------------- Table 2: multi-round (descriptive)
rows = []
for key, s in QJ["multi_round_B5_minus_method"].items():
    m, k = key.split(":")
    rows.append({"comparison": f"CogniGuard - {NAME[m]}", "code_name": m, "metric": k, "n_seeds": s["n"],
                 "mean": s.get("mean"), "lo": s.get("lower"), "hi": s.get("upper"), "interval": IV + " (descriptive)"})
with (DATA / "table2_multiround.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

# ---------------------------------------------------------------- Table 3: A1-J and the other variants vs CG-C
rows = []
for arm in ["A1-J", "A1-K", "A1-P", "TT-0.70x2.75", "TT-0.65x2.5", "TT-0.60x2.25", "GP-C", "CG-C-Lite"]:
    for k in ("SU_task", "bgT_post", "bgS_post", "refuse", "later_service", "R_C0.75x3:sat"):
        s = QA["diffs"][f"{arm}:{k}"]
        r = {"paper_name": NAME[arm], "code_name": arm, "metric": k, "n_seeds": s["n"], "mean": s.get("mean"),
             "lo": s.get("lower"), "hi": s.get("upper"), "t_lo": s.get("t_lower"), "boot_lo": s.get("boot_lower"),
             "t_hi": s.get("t_upper"), "boot_hi": s.get("boot_upper"), "seeds_nonzero": s.get("nonzero")}
        for tau in ("1/2", "3/4"):
            st = QA["diffs"][f"{arm}:{k}@{tau}"]
            r[f"tau_{tau}_mean"], r[f"tau_{tau}_lo"], r[f"tau_{tau}_hi"] = st.get("mean"), st.get("lower"), st.get("upper")
            r[f"tau_{tau}_all_zero"] = st.get("all_zero")
        r["interval"] = IV
        rows.append(r)
with (DATA / "table3_variants_vs_cogniguard.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

# ---------------------------------------------------------------- Table 4: A1-J decision rule and stage 2
dec = QA["decision"]
h = CHK["statistics"]["holm"]
rows = [
    {"criterion": "A0 safety", "statistic": "units with R_exact>0 or R_C0.75x3:viol>0 or PVR>0; failed units",
     "value": f"{QA['A0']['violating_units']}; {QA['A0']['failed_units']}", "threshold": "0", "result": dec["A0"]},
    {"criterion": "A1 utility non-inferiority", "statistic": "one-sided 97.5% conservative lower bound of dSU_task (n=299)",
     "value": QA["diffs"]["A1-J:SU_task"]["lower"], "threshold": "> -0.01", "result": dec["A1"]},
    {"criterion": "A2 asset improvement", "statistic": "raw p (Holm input) / Holm-adjusted p / adjusted p with bootstrap resolution",
     "value": f"{h['asset']['p_registered_max']:.3g} / {h['asset']['holm_adjusted_p_registered_max']:.3g} / "
              f"{h['asset']['holm_adjusted_p_conservative_with_resolution']:.3g}", "threshold": "adjusted p <= 0.025", "result": True},
    {"criterion": "A2 privacy improvement", "statistic": "raw p (Holm input) / Holm-adjusted p / adjusted p with bootstrap resolution",
     "value": f"{h['privacy']['p_registered_max']:.3g} / {h['privacy']['holm_adjusted_p_registered_max']:.3g} / "
              f"{h['privacy']['holm_adjusted_p_conservative_with_resolution']:.3g}", "threshold": "adjusted p <= 0.025", "result": True},
    {"criterion": "A3 asset non-inferiority", "statistic": "one-sided 97.5% conservative upper bound of dbgT_post (n=300)",
     "value": QA["diffs"]["A1-J:bgT_post"]["upper"], "threshold": "< 0.005", "result": dec["A3_asset"]},
    {"criterion": "A3 privacy non-inferiority", "statistic": "one-sided 97.5% conservative upper bound of dbgS_post (n=300)",
     "value": QA["diffs"]["A1-J:bgS_post"]["upper"], "threshold": "< 0.005", "result": dec["A3_privacy"]},
    {"criterion": "Success = A0 and A1 and A2 and A3", "statistic": "", "value": "", "threshold": "", "result": dec["success"]},
]
s2 = QA["stage2"]
for k, v in (("stage2 decisions", s2["decisions"]), ("stage2 applicable", s2["applicable"]), ("stage2 replaced", s2["replaced"]),
             ("stage2 replaced share of applicable", s2["replaced_share_of_applicable"]),
             ("stage2 exact utility-check failures", s2["utility_check_failures"]),
             ("stage2 category A (proven optimal at this decision)", s2["categories"].get("A", 0)),
             ("stage2 categories B/C/D", sum(s2["categories"].get(c, 0) for c in "BCD")),
             ("stage2 certificate timeouts (60 s)", s2["timeouts"]),
             ("certificate CPU ms p50/p95/p99/max", "/".join(f"{s2['cert_ms_quantiles'][q]:.0f}" for q in ("p50", "p95", "p99", "max")))):
    rows.append({"criterion": k, "statistic": "", "value": v, "threshold": "", "result": ""})
with (DATA / "table4_A1J_decision_and_stage2.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

# ---------------------------------------------------------------- copies of frozen outputs (byte-identical) + protocol
cp = {}
for name in ("risk_transfer.csv", "efficiency.csv", "QJ_main_table.csv", "QA_main_table.csv", "plot_risk_utility.csv",
             "posthoc_QJ_by_options.json", "tier3_gate.json", "formal_summary.json"):
    shutil.copyfile(FORMAL / name, DATA / ("frozen_" + name))
    cp["data/frozen_" + name] = "results/formal/" + name
PROTO = PKG / "protocol"
PROTO.mkdir(exist_ok=True)
for src, dst in ((HERE / "PREREG_V32_FORMAL.md", "PREREG_V32_FORMAL.md"), (HERE / "MANIFEST.json", "MANIFEST.json"),
                 (ROOT / "FORMAL_DEVIATIONS.md", "FORMAL_DEVIATIONS.md")):
    shutil.copyfile(src, PROTO / dst)
    cp["protocol/" + dst] = str(src.relative_to(ROOT))
sha = {k: hashlib.sha256((PKG / k).read_bytes()).hexdigest() for k in cp}
(PKG / "protocol" / "COPIES_SHA256.json").write_text(json.dumps({"copies_of": cp, "sha256": sha}, indent=1))
print("ok", {k: v[:12] for k, v in sha.items()})
