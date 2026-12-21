"""Round-2 analysis: results/r2_rows.jsonl, r2_cmp.jsonl, r2_decomp.jsonl -> results/r2_summary.json,
ROUND2_COMPARISON.csv, JOINT_SYNTHESIS_ABLATION.csv.  Seed-level (instance-level) paired bootstrap, 2,000 resamples,
generator seed 20261221; descriptive only."""
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / "results"
rows = [json.loads(l) for l in (R / "r2_rows.jsonl").read_text().splitlines()]
cmp_ = [json.loads(l) for l in (R / "r2_cmp.jsonl").read_text().splitlines()]
dec = [json.loads(l) for l in (R / "r2_decomp.jsonl").read_text().splitlines()]

MET = ["SU_task", "later_service", "refuse", "bgT_post", "bgT_gain", "bgS_post", "bgS_gain", "R_C0.75x3:sat",
       "R_C0.75x3:newge", "R_C0.5x2:newge", "R_abs0.75", "R_abs0.9", "R_exact", "R_C0.75x3:viol", "PVR",
       "SSU_strict_task", "cpu_s"]
ARMS = ["CG-C", "CG-C-Lite", "GP-C", "TT-0.70x2.75", "TT-0.65x2.5", "TT-0.60x2.25", "A1-K", "A1-P", "A1-J",
        "A1-Jmax", "A1-K-Lite", "A1-K-exact", "A1-J-exact", "B1-K", "B1-P", "B2", "B3", "B4", "B4mix"]

by = defaultdict(dict)                       # pos -> arm -> row
for r in rows:
    by[r["pos"]][r["arm"]] = r
positions = sorted(by)
rng = random.Random(20261221)
BOOT = [[rng.choice(positions) for _ in positions] for _ in range(2000)]


def val(r, m):
    v = r.get(m)
    return None if v is None else float(v)


def summary(arm):
    out = {"n_instances": 0, "status": Counter()}
    ok = [p for p in positions if arm in by[p]]
    for p in ok:
        out["status"][by[p][arm]["status"]] += 1
    good = [p for p in ok if by[p][arm]["status"] == "ok"]
    out["n_instances"] = len(good)
    for m in MET:
        xs = [val(by[p][arm], m) for p in good if val(by[p][arm], m) is not None]
        out[m] = sum(xs) / len(xs) if xs else None
        pair = {p: val(by[p][arm], m) - val(by[p]["CG-C"], m) for p in good
                if "CG-C" in by[p] and val(by[p][arm], m) is not None and val(by[p]["CG-C"], m) is not None}
        if pair and arm != "CG-C":
            d = sum(pair.values()) / len(pair)
            bs = []
            for b in BOOT:
                s = [pair[p] for p in b if p in pair]
                if s:
                    bs.append(sum(s) / len(s))
            bs.sort()
            out["d_" + m] = [d, bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs)) - 1]]
    same = [by[p][arm].get("tree") == by[p]["CG-C"].get("tree") for p in good if "CG-C" in by[p]]
    out["tree_identical_to_CGC"] = f"{sum(same)}/{len(same)}"
    st = Counter()
    for p in good:
        for k, v in (by[p][arm].get("stats") or {}).items():
            if isinstance(v, (int, float)):
                st[k] += v
    out["stats_sum"] = dict(st)
    out["status"] = dict(out["status"])
    return out


S = {a: summary(a) for a in ARMS}
# fast vs exact stage 2 (same instances)
fe = {}
for fa, ea in (("A1-K", "A1-K-exact"), ("A1-J", "A1-J-exact")):
    ps = [p for p in positions if ea in by[p] and by[p][ea]["status"] == "ok"]
    fe[fa] = {"instances": len(ps), "tree_identical": sum(by[p][fa]["tree"] == by[p][ea]["tree"] for p in ps),
              "SU_equal": sum(by[p][fa]["SU_task"] == by[p][ea]["SU_task"] for p in ps),
              "guess_equal": sum(by[p][fa]["bgT_post"] == by[p][ea]["bgT_post"] for p in ps),
              "stage2_gain_fast": sum(by[p][fa]["stats"].get("s2_gain", 0) for p in ps),
              "stage2_gain_exact": sum(by[p][ea]["stats"].get("s2_gain", 0) for p in ps),
              "cpu_fast": sum(by[p][fa]["cpu_s"] for p in ps), "cpu_exact": sum(by[p][ea]["cpu_s"] for p in ps),
              "cpu_cgc": sum(by[p]["CG-C"]["cpu_s"] for p in ps)}
# per-decision ablation along CG-C's tree
ab = Counter()
gaps = defaultdict(float)
for c in cmp_:
    for d in c["log"]:
        ab["decisions"] += 1
        for a, b in (("B5", "B4mix"), ("B4mix", "B4"), ("B4", "B3"), ("B5", "B4"), ("B5", "B3")):
            if d[a] > d[b] + 1e-12:
                ab[f"{a}>{b}"] += 1
            elif d[a] < d[b] - 1e-12:
                ab[f"{a}<{b}"] += 1
            gaps[f"{a}-{b}"] += d["mass"] * (d[a] - d[b])
        if d["B2_raw"] > d["B5"] + 1e-12:
            ab["B2_raw>B5 (uncertified)"] += 1
inst_gap = Counter()
for c in cmp_:
    if any(d["B5"] > d["B4mix"] + 1e-12 for d in c["log"]):
        inst_gap["instances_with_B5>B4mix"] += 1
    if any(d["B5"] > d["B3"] + 1e-12 for d in c["log"]):
        inst_gap["instances_with_B5>B3"] += 1
    if any(d["B5"] < d["B4mix"] - 1e-12 for d in c["log"]):
        inst_gap["instances_with_B4mix>B5"] += 1
# saturation decomposition
dc = Counter()
for d in dec:
    for e in d["log"]:
        dc["events"] += 1
        sl = e["same_option_loss"]
        dc["same_option_" + ("none_within_10pct" if sl is None else f"loss_{sl:g}")] += 1
        dc["any_option_zero_loss_" + str(e["any_option_zero_loss"])] += 1
        for k in e["kinds"]:
            dc["kind_" + k] += 1
strata = Counter(by[p]["CG-C"]["stratum"] for p in positions if "CG-C" in by[p])
out = {"instances": len(positions), "strata": dict(strata), "arms": S, "fast_vs_exact": fe,
       "ablation_per_decision": dict(ab), "ablation_mass_weighted_gap_sum": dict(gaps), "ablation_instances": dict(inst_gap),
       "cmp_instances": len(cmp_), "decomp": dict(dc), "decomp_instances": len(dec),
       "cpu_total_s": sum(r["cpu_s"] for r in rows)}
(R / "r2_summary.json").write_text(json.dumps(out, indent=1, default=str))

with (HERE / "ROUND2_COMPARISON.csv").open("w", newline="") as f:
    w = csv.writer(f)
    keys = ["SU_task", "later_service", "refuse", "bgT_post", "bgS_post", "bgS_gain", "R_C0.75x3:sat",
            "R_C0.75x3:newge", "R_C0.5x2:newge", "R_exact", "R_C0.75x3:viol", "PVR", "cpu_s"]
    w.writerow(["arm", "n", "status", "tree_identical_to_CGC"] + keys + ["d_" + k for k in keys[:-1]])
    for a in ARMS:
        s = S[a]
        w.writerow([a, s["n_instances"], json.dumps(s["status"]), s["tree_identical_to_CGC"]] +
                   [None if s.get(k) is None else round(s[k], 4) for k in keys] +
                   [None if s.get("d_" + k) is None else "{:+.4f} [{:+.4f}, {:+.4f}]".format(*s["d_" + k])
                    for k in keys[:-1]])

with (HERE / "JOINT_SYNTHESIS_ABLATION.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["level", "method", "candidate space", "unified final certification", "n", "status",
                "SU_task", "d_SU_task vs B5", "guess_asset", "privacy_gain", "strict_violation", "PVR",
                "per-decision: decisions where B5 > method", "per-decision: method > B5", "cpu_s"])
    spec = {"B1-K": ("knowledge-only LP+R/D/X", "no (K only)"), "B1-P": ("privacy-only LP+R/D/X", "no (P only)"),
            "B2": ("min-combination of independent LP_K, LP_P", "no"),
            "B3": ("min-combination", "yes"), "B4": ("R, D, X, LP_K, LP_P, combination", "yes"),
            "B4mix": ("B4 + best certified mixture of all independent candidates", "yes"),
            "CG-C": ("joint LP over K ∩ P (+R, D, X)", "yes"), "A1-J": ("B5 + stage-2 joint risk", "yes")}
    names = {"CG-C": "B5", "A1-J": "B6"}
    for a in ("B1-K", "B1-P", "B2", "B3", "B4", "B4mix", "CG-C", "A1-J"):
        s = S[a]
        lvl = names.get(a, a)
        gt = ab.get(f"B5>{lvl}", "") if lvl in ("B3", "B4", "B4mix") else ""
        lt = ab.get(f"B5<{lvl}", "") if lvl in ("B3", "B4", "B4mix") else ""
        dsu = s.get("d_SU_task")
        w.writerow([lvl, a, *spec[a], s["n_instances"], json.dumps(s["status"]),
                    None if s.get("SU_task") is None else round(s["SU_task"], 4),
                    None if dsu is None else "{:+.4f} [{:+.4f}, {:+.4f}]".format(*dsu),
                    None if s.get("bgT_post") is None else round(s["bgT_post"], 4),
                    None if s.get("bgS_gain") is None else round(s["bgS_gain"], 4),
                    s.get("R_C0.75x3:viol"), s.get("PVR"), gt, lt, round(s.get("cpu_s") or 0, 2)])
print(json.dumps({k: out[k] for k in ("instances", "strata", "fast_vs_exact", "ablation_per_decision",
                                      "ablation_instances", "decomp", "cpu_total_s")}, indent=1, default=str))
