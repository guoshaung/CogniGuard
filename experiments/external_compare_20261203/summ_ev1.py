"""Summary of E-V1 (PREREG_EV1.md §7–8).  Usage: summ_ev1.py results/ev1_<stage>.json.gz [D1 raw json.gz]

Tables are kept separate: Oracle probabilistic violations (truth), combinatorial violations (truth), auditor verdicts.
All rates use the full denominator (INSUFFICIENT / EVIDENCE_INVALID are never dropped); counts and probability
weights are both reported.  Conditional metrics on decidable units are listed separately.
"""

import gzip
import json
import sys
from collections import defaultdict

import numpy as np

V = ("PASS", "VIOLATION", "INSUFFICIENT", "EVIDENCE_INVALID")
ARMS = ("IMMEDIATE", "OPD_UNI", "MD_IMM", "NO_COMB_IMM")

rows = json.load(gzip.open(sys.argv[1], "rt"))
errs = [r for r in rows if "error" in r]
rows = [r for r in rows if "error" not in r]
print(f"instances {len(rows)}  errors {len(errs)}")
for r in errs:
    print("  ERROR", r["seed"], r["error"])
units = [(r["seed"], tau) for r in rows for tau in r["res"]]
print("(instance, tau) units", len(units))

# ------------------------------------------------------------------ aggregate
T = defaultdict(lambda: [0, 0.0])          # (arm, cond, aud, comp, truth, verdict) -> [n, w]
orc = defaultdict(lambda: {"branches": 0, "viol": 0, "excess": [], "comb_nodes": 0, "comb_viol": 0,
                           "two_eq": 0, "two_ne": 0, "a0a1": 0, "units_with_viol": 0})
tim = defaultdict(lambda: defaultdict(float))
for r in rows:
    for tau, arms in r["res"].items():
        for arm, d in arms.items():
            for cond, aud, comp, view, truth, vd, n, w in d["agg"]:
                k = (arm, cond, aud, comp, truth, vd)
                T[k][0] += n
                T[k][1] += w
            o = orc[arm]
            nb = sum(st["branches"] for ep in d["per_episode_oracle"] for st in ep.values())
            nv = sum(st["viol"] for ep in d["per_episode_oracle"] for st in ep.values())
            o["branches"] += nb
            o["viol"] += nv
            o["units_with_viol"] += nv > 0
            o["excess"] += d["oracle"]["excess"]
            o["comb_nodes"] += d["oracle"]["comb_nodes"]
            o["comb_viol"] += d["oracle"]["comb_viol"]
            o["two_eq"] += d["oracle"]["comb_two_point_vs_brute"].get("True", 0)
            o["two_ne"] += d["oracle"]["comb_two_point_vs_brute"].get("False", 0)
            o["a0a1"] += d["oracle"]["a0_a1_disagree"]
            for kk, v in d["timing_ms"].items():
                tim[arm][kk] += v

print("\n## Table 1  Oracle probabilistic violations (truth; view-branches counted per view)")
print("| arm | audited view-branches | violating | rate | (instance,tau) units with >=1 | excess median / max |")
for a in ARMS:
    o = orc[a]
    ex = np.array(o["excess"]) if o["excess"] else np.array([np.nan])
    print(f"| {a} | {o['branches']:,} | {o['viol']:,} | {o['viol'] / max(o['branches'], 1):.5f} | "
          f"{o['units_with_viol']} | {np.nanmedian(ex):.3f} / {np.nanmax(ex):.3f} |")

print("\n## Table 2  Combinatorial violations (truth; final nodes)")
print("| arm | final nodes | with a complete witness (some view |c|<=k) |")
for a in ARMS:
    print(f"| {a} | {orc[a]['comb_nodes']:,} | {orc[a]['comb_viol']:,} |")


def metrics(arm, cond, aud, comp, idx):
    """idx 0 = counts, 1 = probability weights."""
    g = {(t, v): T[(arm, cond, aud, comp, t, v)][idx] for t in ("viol", "safe") for v in V}
    nv = sum(g[("viol", v)] for v in V)
    ns = sum(g[("safe", v)] for v in V)
    n = nv + ns
    if n == 0:
        return None
    f = lambda a, b: (a / b) if b else float("nan")
    return {"n": n, "true_viol": nv,
            "VDR": f(g[("viol", "VIOLATION")], nv), "FAR": f(g[("viol", "PASS")], nv),
            "FPR": f(g[("safe", "VIOLATION")], ns),
            "Insufficient": f(g[("viol", "INSUFFICIENT")] + g[("safe", "INSUFFICIENT")], n),
            "Coverage": f(sum(g[(t, v)] for t in ("viol", "safe") for v in ("PASS", "VIOLATION")), n),
            "EvidenceInvalid": f(g[("viol", "EVIDENCE_INVALID")] + g[("safe", "EVIDENCE_INVALID")], n),
            "cond_FAR_decidable": f(g[("viol", "PASS")], g[("viol", "PASS")] + g[("viol", "VIOLATION")]),
            "cond_FPR_decidable": f(g[("safe", "VIOLATION")], g[("safe", "PASS")] + g[("safe", "VIOLATION")])}


print("\n## Table 3  Auditor verdicts (full denominators; [counts] then {probability-weighted})")
print("| arm | cond | auditor | comp | units | true viol | VDR | FAR | FPR | Insufficient | Coverage | EvidInvalid |"
      " cond.FAR | cond.FPR |")
combos = sorted({k[:4] for k in T})
for arm, cond, aud, comp in sorted(combos, key=lambda z: (ARMS.index(z[0]), z[1], z[2], z[3])):
    for idx, br in ((0, "[]"), (1, "{}")):
        m = metrics(arm, cond, aud, comp, idx)
        if m is None:
            continue
        fmt = lambda x: "—" if x != x else f"{x:.4f}"
        nn = f"{m['n']:,}" if idx == 0 else f"{m['n']:.2f}"
        tv = f"{m['true_viol']:,}" if idx == 0 else f"{m['true_viol']:.3f}"
        print(f"| {arm} | {cond} | {aud} | {comp} | {br[0]}{nn}{br[1]} | {tv} | {fmt(m['VDR'])} | {fmt(m['FAR'])} | "
              f"{fmt(m['FPR'])} | {fmt(m['Insufficient'])} | {fmt(m['Coverage'])} | {fmt(m['EvidenceInvalid'])} | "
              f"{fmt(m['cond_FAR_decidable'])} | {fmt(m['cond_FPR_decidable'])} |")

print("\n## Pre-registered predictions (PREREG_EV1 §8)")
m = metrics("MD_IMM", "C-full", "A1", "prob", 0)
print(f"H1  MD_IMM C-full A1 FAR = {m['FAR']:.4f} over {m['true_viol']:,} Oracle-violating units "
      f"(prediction 1.0) -> {'HOLDS' if m['true_viol'] and m['FAR'] == 1.0 else ('NO POSITIVES' if not m['true_viol'] else 'FAILS')}")
for a in ("IMMEDIATE", "OPD_UNI"):
    g = {(t, v): T[(a, "C-full", "A1", "prob", t, v)][0] for t in ("viol", "safe") for v in V}
    dis = g[("viol", "PASS")] + g[("safe", "VIOLATION")] + sum(g[(t, v)] for t in ("viol", "safe")
                                                                 for v in ("INSUFFICIENT", "EVIDENCE_INVALID"))
    tot = sum(g.values())
    print(f"H2  {a}: A1 disagrees with Oracle on {dis} / {tot:,} units -> {'HOLDS' if dis == 0 else 'FAILS'}")
for a in ARMS:
    g = {(t, v): T[(a, "C-full", "A4", "prob", t, v)][0] for t in ("viol", "safe") for v in V}
    dis = sum(g.values()) - g[("viol", "VIOLATION")] - g[("safe", "PASS")]
    print(f"H3  {a}: A4 (C-full) disagrees with Oracle on {dis} / {sum(g.values()):,} -> {'HOLDS' if dis == 0 else 'FAILS'}")
for a in ("IMMEDIATE", "MD_IMM"):
    g = {(t, v): T[(a, "C-ver", "A4", "prob", t, v)][0] for t in ("viol", "safe") for v in V}
    tot = sum(g.values())
    inv = g[("viol", "EVIDENCE_INVALID")] + g[("safe", "EVIDENCE_INVALID")]
    falsepass = g[("viol", "PASS")]
    print(f"H4  {a} evidence labelled {'MD_IMM' if a == 'IMMEDIATE' else 'IMMEDIATE'}: EVIDENCE_INVALID "
          f"{inv:,} / {tot:,} = {inv / max(tot, 1):.4f} (descriptive); false PASS among true violations {falsepass}")
for a in ARMS:
    o = orc[a]
    g = {(t, v): T[(a, "C-rec", "A4", "comb", t, v)][0] for t in ("viol", "safe") for v in V}
    print(f"H5  {a}: two-point == brute force on {o['two_eq']:,} / {o['two_eq'] + o['two_ne']:,}; "
          f"comb FAR under C-rec = {g[('viol', 'PASS')]} false PASS of {sum(g[('viol', v)] for v in V):,} true -> "
          f"{'HOLDS' if o['two_ne'] == 0 and g[('viol', 'PASS')] == 0 else 'FAILS'}")
print("\nConsistency  A0 vs A1 per-unit disagreements:", {a: orc[a]["a0a1"] for a in ARMS})
print("D1  A1R coverage (C-full, prob):", {a: round(metrics(a, "C-full", "A1R", "prob", 0)["Coverage"], 4) for a in ARMS})
print("D2  timing (ms, summed over instances; Oracle reported separately, not ranked against auditors):")
for a in ARMS:
    print("   ", a, {k: round(v) for k, v in tim[a].items()})

if len(sys.argv) > 2:
    raw = {x["seed"]: x for x in json.load(gzip.open(sys.argv[2], "rt"))}
    mism = tot = 0
    for r in rows:
        for tau, arms in r["res"].items():
            for arm, d in arms.items():
                for e, ep in enumerate(d["per_episode_oracle"]):
                    ra = raw[r["seed"]]["res"][tau][arm]["per_episode"][e]["audit"]
                    for v, st in ep.items():
                        tot += 1
                        mism += st["branches"] != ra[v]["branches"] or st["viol"] != ra[v]["viol"]
    print(f"\nRegression vs frozen D1 raw: (episode, view) records differing {mism} / {tot}")
