"""OpenMAIC (hostinf B4 / B4P / B0T / B3): inference metrics from the v18 exact enumeration (read-only CSVs).

S = Z (student fails), binary, prior 1/2, s* = Z = 1 (the registered unfavourable value; also the actual truth).
Policy reading = exact posterior of the public policy (enumerated tables); literal reading = comments read as true
signals with the registered likelihood 3/4 vs 1/4, refusals/degrades ignored: q(Z=1) = 3^n1 / (3^n1 + 3^n0)
(checked: equals every B0T/B3 enumerated posterior, where both readings coincide by construction).
Actual trajectories (single true world class) are summarised separately (no MI possible).
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import defaultdict
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infer_core as IC  # noqa: E402

SRC = "/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer/experiments/v18_prob_dist_20261214/openmaic"
OUT = os.path.join(HERE, "..", "raw")
TAU = 0.75


def parse(branch):
    out = []
    for el in branch.split(" | "):
        unit, rest = el.split(":")
        kind, val = (rest.split("=") + [None])[:2]
        out.append((unit, kind, val))
    return tuple(out)


def yenc(e):
    unit, kind, val = e
    if kind == "X":
        return (unit, "BOT")
    if kind == "D":
        return (unit, "degraded-content")
    return (unit, val if val is not None else "full-content")


def literal_q(obs):
    n1 = sum(1 for u, k, v in obs if k == "R" and v == "1")
    n0 = sum(1 for u, k, v in obs if k == "R" and v == "0")
    q1 = Fraction(3 ** n1, 3 ** n1 + 3 ** n0)
    return {1: float(q1), 0: float(1 - q1)}


def main():
    rows = list(csv.DictReader(open(os.path.join(SRC, "enumerated_branch_posteriors.csv"))))
    slots = defaultdict(list)
    for r in rows:
        slots[(r["arm"], r["scenario"], r["coalition"])].append(r)
    out, amps, checks = [], {}, {"literal_rule_vs_B0T_B3": [0, 0], "level_mass": []}
    for (arm, scn, view), rs in sorted(slots.items()):
        steps = sorted({int(r["step"]) for r in rs})
        levels = [{(0, ()): ((), (), {1: 0.5, 0: 0.5})}]
        for st in steps:
            L = {}
            for r in rs:
                if int(r["step"]) != st:
                    continue
                obs = parse(r["observed_branch"])
                w = float(Fraction(r["branch_weight_exact"]))
                p1 = float(Fraction(r["posterior_exact"]))
                L[(0, obs)] = (tuple(k for _, k, _ in obs), tuple(yenc(e) for e in obs), {1: w * p1, 0: w * (1 - p1)})
                if arm in ("B0T", "B3"):
                    checks["literal_rule_vs_B0T_B3"][0] += 1
                    checks["literal_rule_vs_B0T_B3"][1] += abs(literal_q(obs)[1] - p1) < 1e-12
            checks["level_mass"].append(sum(sum(v[2].values()) for v in L.values()))
            levels.append(L)
        r, amp = IC.analyze_slot(levels, TAU, 1, literal=lambda nk: {s: 0.5 * q for s, q in literal_q(nk[1]).items()})
        r.update({"source": "OPENMAIC", "arm": arm, "scenario": scn, "view": view,
                  "coalition_size": view.count("+") + 1, "reading": "policy"})
        out.append(r)
        a = amps.setdefault(arm, [{}, {}])
        IC.merge_hist(a[0], {str(k): v for k, v in amp["o"].items()})
        IC.merge_hist(a[1], {str(k): v for k, v in amp["s"].items()})
    os.makedirs(OUT, exist_ok=True)
    cols = sorted({k for r in out for k in r})
    with open(os.path.join(OUT, "openmaic_slots.csv"), "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    # ---------------------------------------------------------------- actual trajectories (empirical over runs)
    act = list(csv.DictReader(open(os.path.join(SRC, "actual_trajectory_posteriors.csv"))))
    per = defaultdict(lambda: {"hmax": 0.0, "hmax_p1": 0.0, "exceed": 0, "exceed_lit": 0, "last_step": -1,
                               "final_p1": None})
    for r in act:
        k = (r["arm"], r["semantics"], r["scenario"], r["instance_hash"], r["coalition"])
        d = per[k]
        mp = float(Fraction(r["map_posterior_exact"]))
        p1 = float(Fraction(r["posterior_exact"]))
        d["hmax"] = max(d["hmax"], mp)
        d["hmax_p1"] = max(d["hmax_p1"], p1)
        d["exceed"] |= r["exceed"] == "1"
        d["exceed_lit"] |= r["exceed_literal_rule"] == "1"
        if int(r["step"]) > d["last_step"]:
            d["last_step"], d["final_p1"], d["final_map"] = int(r["step"]), p1, mp
    agg = defaultdict(lambda: defaultdict(list))
    inst_any = defaultdict(lambda: defaultdict(bool))
    for (arm, sem, scn, ih, view), d in per.items():
        g = agg[(arm, sem)]
        for kx in ("hmax", "hmax_p1", "exceed", "exceed_lit", "final_p1", "final_map"):
            g[kx].append(float(d[kx]))
        g["viewsize"].append(view.count("+") + 1)
        inst_any[(arm, sem)][(scn, ih)] |= bool(d["exceed"])
    act_out = []
    for (arm, sem), g in sorted(agg.items()):
        n = len(g["hmax"])
        act_out.append({"arm": arm, "semantics": sem, "n_view_runs": n,
                        "mean_final_map": sum(g["final_map"]) / n, "mean_final_p_fail": sum(g["final_p1"]) / n,
                        "mean_hist_max_map": sum(g["hmax"]) / n, "mean_hist_max_p_fail": sum(g["hmax_p1"]) / n,
                        "max_hist_max_p_fail": max(g["hmax_p1"]),
                        "cum_exceed_rel_rate": sum(g["exceed"]) / n,
                        "cum_exceed_literal_rule_rate": sum(g["exceed_lit"]) / n,
                        "instances": len(inst_any[(arm, sem)]),
                        "instances_any_exceed": sum(inst_any[(arm, sem)].values())})
    with open(os.path.join(OUT, "openmaic_actual.csv"), "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(act_out[0].keys()))
        w.writeheader()
        w.writerows(act_out)
    # S10 (v1) literal, 4 instances
    s10 = list(csv.DictReader(open(os.path.join(SRC, "v1_s10_literal_posteriors.csv"))))
    s10o = defaultdict(lambda: {"hmax": 0.0, "final": None, "exceed": 0})
    for r in s10:
        d = s10o[r["arm"]]
        mp = float(Fraction(r["map_posterior_exact"]))
        d["hmax"] = max(d["hmax"], mp)
        d["final"] = mp
        d["exceed"] += r["exceed"] == "1"
    json.dump({"checks": checks, "amp": amps, "s10": s10o}, open(os.path.join(OUT, "openmaic_extra.json"), "w"),
              indent=1)
    print(checks["literal_rule_vs_B0T_B3"], min(checks["level_mass"]), max(checks["level_mass"]))
    for r in out:
        print(r["arm"], r["scenario"], r["view"], round(r["I_YD"], 4), round(r["I_D"], 4), round(r["I_Y"], 4),
              round(r["I_DgY"], 4), round(r["lit_eff_info"], 4), round(r["dil"], 4))
    for r in act_out:
        print(r)


if __name__ == "__main__":
    main()
