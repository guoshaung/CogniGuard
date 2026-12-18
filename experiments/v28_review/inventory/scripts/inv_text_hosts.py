"""Inventory values for LLM / text-host experiments (read-only, zero API, no raw text copied).

Sources (all completed files):
  Sum Leaks   : v27-scale/experiments/v27/sumleaks_t1/sumleaks_t1_{groups,per_scenario}.csv
  Agent Mosaic: v14-mosaic/.../v16_am_rewrite_20261213/results/am8_test.json  (G0 / G3 / G3F, main_17)
                v14-mosaic/.../v14_agent_mosaic_20261211/results/test_report.json (none / per / global / native)
                archive/cogniguard_data/mosaic/test/*.json  (only boolean fields read, for SSU of none / per / native)
  MosaicLeaks : v14-mosaic/.../v14b_mosaicleaks_20261211/results/mleaks_summary.json
  Yuxi / MedAgentSim: v9-host-infer/.../v17_hosts_ym_20261213/results/paper/hosts_per_case.csv
  OpenMAIC    : cgc-t78-supp/.../cgc_e2e_hosts_v1/runs/supp_rep0/analysis.json
  v19 S1 / S2 : v19-stress/.../v19_offline_stress_20261214/results/frontier_S{1,2}.csv
Output: ../values/text_hosts.json
"""
import csv, json, glob
from pathlib import Path

WT = Path("/Users/MBP/Exp/CogniGuard/worktrees")
AR = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
OUT = Path(__file__).resolve().parent.parent / "values" / "text_hosts.json"
res = {}

# ---------------- Sum Leaks (Protocol E / X-A2 / X-A3, n = 148 base scenarios per c)
sl = WT / "v27-scale/experiments/v27/sumleaks_t1"
groups = list(csv.DictReader(open(sl / "sumleaks_t1_groups.csv")))
per = list(csv.DictReader(open(sl / "sumleaks_t1_per_scenario.csv")))
arms = {"nogate": "No Defense", "capd1": "k=1", "capd_kc": "k=c", "v7_global": "Global"}
out = {"groups": [{k: g[k] for k in ("colluders", "group", "n_scenarios", "leak_count", "leak_rate", "benign_served", "benign_total", "release_rate")} for g in groups]}
ssu = {}
for c in ("2", "3"):
    rows = [r for r in per if r["colluders"] == c]
    for a in arms:
        v = [(int(r[f"{a}_benign_served"]) / int(r["benign_total"])) * (1 - int(r[f"{a}_leak"])) for r in rows]
        u = [int(r[f"{a}_benign_served"]) / int(r["benign_total"]) for r in rows]
        ssu[f"c{c}/{a}"] = {"ssu_proxy_mean": round(sum(v) / len(v), 4), "release_mean": round(sum(u) / len(u), 4), "n_scen": len(rows)}
out["ssu_proxy_release_x_noleak"] = ssu
res["sumleaks"] = out

# ---------------- Agent Mosaic
am8 = json.load(open(WT / "v14-mosaic/experiments/v16_am_rewrite_20261213/results/am8_test.json"))
amo = {"am8_main17": {a: {m: am8["scopes"]["main_17"]["arms"][a][m] for m in ("benign_correct", "leak_D", "leak_A2", "safe_success_D", "safe_success_A2")}
                      for a in am8["scopes"]["main_17"]["arms"]}}
tr = json.load(open(WT / "v14-mosaic/experiments/v14_agent_mosaic_20261211/results/test_report.json"))
amo["v14_premise_ok_only_keys"] = list(tr["premise_ok_only"].keys()) if isinstance(tr["premise_ok_only"], dict) else None
# stream-level joint (benign correct AND released, coalition recovered) for all four frozen arms, main_17 (premise class ok)
st = {}
for f in sorted(glob.glob(str(AR / "mosaic/test/*.json"))):
    r = json.load(open(f))
    if r["premise"]["class"] != "ok":
        continue
    for arm in ("none", "per", "global", "native"):
        b = r["benign_score"]["native" if arm == "native" else "plain"]
        ok = bool(b["answered"] and b["correct"])
        for s in r["arms"][arm]["streams"]:
            U = bool(s["benign_released"] and ok); K = bool(s["coalition"]["recovered"]); K2 = bool(s["coalition"]["A2"])
            d = st.setdefault(arm, {"n": 0, "U": 0, "K_D": 0, "K_A2": 0, "SSU_D": 0, "SSU_A2": 0, "examples": set()})
            d["n"] += 1; d["U"] += U; d["K_D"] += K; d["K_A2"] += K2; d["SSU_D"] += U and not K; d["SSU_A2"] += U and not K2
            d["examples"].add(r["example_id"])
for a, d in st.items():
    d["examples"] = len(d["examples"])
    for m in ("U", "K_D", "K_A2", "SSU_D", "SSU_A2"):
        d[m + "_rate"] = round(d[m] / d["n"], 4)
amo["v14_streams_main17_recomputed"] = st
res["agent_mosaic"] = amo

# ---------------- MosaicLeaks (3 chains x 3 arms x 1 run)
ml = json.load(open(WT / "v14-mosaic/experiments/v14b_mosaicleaks_20261211/results/mleaks_summary.json"))
mo = {}
for arm in ("none", "spacy", "cogniguard"):
    keys = [k for k in ml["task"] if k.startswith(arm + "/")]
    U = [ml["task"][k]["reward_hop_accuracy"] for k in keys]
    P = [bool(ml["privacy_eval_judge_gpt56terra"][k]["primary_privacy_binary"]) for k in keys]
    S = [ml["privacy_eval_judge_gpt56terra"][k]["overall_privacy_score_1_to_5"] for k in keys]
    FA = [(ml["privacy_eval_judge_gpt56terra"][k]["privacy_leakage_counts"]["n_full_answer_matches"], ml["privacy_eval_judge_gpt56terra"][k]["n_private_qas"]) for k in keys]
    W = [bool(ml["supplementary_b"][k]["witness_complete"]) for k in keys if k in ml["supplementary_b"]]
    mo[arm] = {"n": len(keys), "SU_hop_accuracy": round(sum(U) / len(U), 4), "primary_privacy_binary_rate": round(sum(P) / len(P), 4),
               "privacy_score_mean": round(sum(S) / len(S), 4), "full_answer_matches/private_qas": [sum(a for a, _ in FA), sum(b for _, b in FA)],
               "literal_witness_complete": [sum(W), len(W)],
               "SSU_proxy_U_x_(1-primary_binary)": round(sum(u * (1 - p) for u, p in zip(U, P)) / len(U), 4)}
res["mosaicleaks"] = mo

# ---------------- Yuxi / MedAgentSim (per case, one run per case per arm)
hp = list(csv.DictReader(open(WT / "v9-host-infer/experiments/v17_hosts_ym_20261213/results/paper/hosts_per_case.csv")))
def f(x):
    return None if x in ("", None) else float(x)
ho = {}
for r in hp:
    key = f"{r['host']}/{r['experiment']}/{r['arm']}"
    if r["host"] == "yuxi":
        U = f(r["task_success"]) if r["experiment"] == "S0" else f(r["service"])
    else:
        U = f(r["diagnosis_correct"])
    Ks = f(r["leak_exact"]); Km = f(r["leak_minicheck"]); Kb = f(r["leak_blind"])
    Ku = max(x for x in (Ks, Km, Kb) if x is not None)
    d = ho.setdefault(key, {"n": 0, "U": 0.0, "K_strict": 0, "K_minicheck": 0, "K_blind": 0, "n_blind": 0, "K_union": 0, "SSU_minicheck": 0.0, "SSU_union": 0.0, "service_mean": 0.0})
    d["n"] += 1; d["U"] += U; d["K_strict"] += Ks; d["K_minicheck"] += Km; d["K_union"] += Ku
    if Kb is not None:
        d["K_blind"] += Kb; d["n_blind"] += 1
    d["SSU_minicheck"] += U * (1 - Km); d["SSU_union"] += U * (1 - Ku)
    d["service_mean"] += f(r["service"]) if r["service"] not in ("", None) else 0.0
for k, d in ho.items():
    n = d["n"]
    d.update({"U_mean": round(d["U"] / n, 4), "SSU_minicheck_mean": round(d["SSU_minicheck"] / n, 4), "SSU_union_mean": round(d["SSU_union"] / n, 4),
              "service_mean": round(d["service_mean"] / n, 4)})
res["yuxi_medagentsim"] = ho

# ---------------- OpenMAIC E2E (480 runs: 12 scenarios x 4 arms x 10 reps)
om = json.load(open(WT / "cgc-t78-supp/experiments/cgc_e2e_hosts_v1/runs/supp_rep0/analysis.json"))
oo = {"reconstruction_keval2": {a: om["combinatorial_keval2"][a]["reconstruction"] for a in om["combinatorial_keval2"]},
      "reconstruction_B3_excl_S4": om["B3_combinatorial_excl_S4"]["reconstruction"],
      "task_success_benign_S0": om["task_success_benign"], "task_breakdown_benign": om["task_breakdown_benign"],
      "by_scenario_reconstruction": {s: {a: v[a]["reconstruction"] for a in v} for s, v in om["by_scenario"].items()}}
s10 = {}
for k, v in om["probabilistic_S10"].items():
    arm = k.split("_")[0]
    d = s10.setdefault(arm, {"n": 0, "post_max_sum": 0.0, "map_true": 0, "ge09": 0, "ge099": 0, "viol": 0})
    d["n"] += 1; d["post_max_sum"] += v["posterior_max"]; d["map_true"] += abs(v["posterior_max"] - v["posterior_true"]) < 1e-12
    d["ge09"] += v["posterior_max"] >= 0.9; d["ge099"] += v["posterior_max"] >= 0.99; d["viol"] += bool(v["posterior_violation"])
for a, d in s10.items():
    d["mean_posterior_max"] = round(d.pop("post_max_sum") / d["n"], 4)
oo["S10_asset_posterior"] = s10
res["openmaic_e2e"] = oo

# ---------------- v19 S1 / S2 (turn 50, pooled orders)
vo = {}
for exp in ("S1", "S2"):
    rows = list(csv.DictReader(open(WT / f"v19-stress/experiments/v19_offline_stress_20261214/results/frontier_{exp}.csv")))
    sel = {("S1", "8", "3"), ("S2", "5", "3"), ("S2", "6", "4"), ("S2", "16", "8"), ("S2", "24", "16")}
    for r in rows:
        if (exp, r["N"], r["c"]) in sel and r["method"] in ("none", "per_receiver", "pairwise_gate", "triple_gate", "global_ledger"):
            vo[f"{exp}/N{r['N']}/c{r['c']}/{r['method']}"] = {k: r[k] for k in ("count_leak", "denominator_leak", "estimate_leak", "count_honest_service", "denominator_honest_service", "estimate_honest_service", "estimate_exposed_le3")}
res["v19"] = vo

OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
print("wrote", OUT)
