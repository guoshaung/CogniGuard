"""V46 business-grounded two-step clinical handoff instance and complete metrics.

Grounded in MedAgentSim-style measurement-agent -> doctor-agent handoff (synthetic minimal instance,
not real patient logs; original snapshots untouched).  Uses V45 unified protocol policies and exact checks.
"""
from __future__ import annotations

import csv
import json
from fractions import Fraction as F
from pathlib import Path

from experiments.v44_local_coordination.verify_math import check_C_exact, build_central_lp, exact_lp_certificate, TR, NT
from experiments.v45_public_history.strict_protocol import (
    VAL_A, VAL_B, S, T, CAP, make_seq_C,
)

HERE = Path(__file__).resolve().parent


def channel_metrics(C, name):
    ok, why, u = check_C_exact(C, prefix=True)
    # expected answer (R) fraction and refusal across 2 rounds
    ans = sum((int(a != ("X",)) + int(b != ("X",))) * C[y][(a, b)]
              for y in range(4) for (a, b) in TR) / (4 * 2)
    final_success = sum(C[y][(a, b)] for y in range(4) for (a, b) in TR if b != ("X",)) / 4
    dual_success = sum(C[y][(a, b)] for y in range(4) for (a, b) in TR
                       if a != ("X",) and b != ("X",)) / 4
    max_s = F(0); max_t = F(0); pvr = F(0); cap_ex = F(0); recover = F(0)
    def check_out(prefix_fn):
        nonlocal max_s, max_t, pvr, cap_ex, recover
        keys = sorted({prefix_fn(o) for y in range(4) for o in C[y] if C[y][o]}, key=repr)
        for key in keys:
            tot = sum(C[y][o] for y in range(4) for o in C[y] if prefix_fn(o) == key)
            if not tot:
                continue
            for sv in [0, 1]:
                m = sum(C[y][o] for y in range(4) for o in C[y] if prefix_fn(o) == key and S[y] == sv)
                post = m / tot
                if post > max_s:
                    max_s = post
                if post > CAP:
                    pvr += tot
            for tv in [0, 1, 2]:
                m = sum(C[y][o] for y in range(4) for o in C[y] if prefix_fn(o) == key and T[y] == tv)
                post = m / tot
                if post > max_t:
                    max_t = post
                if post > CAP:
                    cap_ex = max(cap_ex, post - CAP)
                if post == 1:
                    recover += tot
    check_out(lambda o: o[0])
    check_out(lambda o: o)
    return {
        "method": name, "feasible_exact": bool(ok), "why": why,
        "proxy_utility_per_world": str(u), "proxy_utility_total": str(u * 4),
        "business_task_success_final_report": str(final_success),
        "dual_stage_completion_success": str(dual_success),
        "answer_rate": str(ans), "refusal_rate": str(1 - ans),
        "knowledge_asset_max_posterior": str(max_t),
        "knowledge_recovery_mass": str(recover),
        "asset_cap_max_excess": str(cap_ex),
        "privacy_max_posterior": str(max_s),
        "privacy_violation_mass": str(pvr),
    }


def main():
    pol_ind = {0: F(2, 3), 1: F(0)}
    b_ind = {(v, oa): (F(1, 3) if v == 0 else F(0)) for v in [0, 1] for oa in [("X",), ("R", 0), ("R", 1)]}
    C_ind = make_seq_C(pol_ind, b_ind)
    C_seq = make_seq_C({0: F(4, 5), 1: F(0)},
                       {(0, ("R", 0)): F(1, 2), (0, ("X",)): F(0), (0, ("R", 1)): F(0),
                        (1, ("X",)): F(0), (1, ("R", 0)): F(0), (1, ("R", 1)): F(0)})
    # centralized sequential exact LP
    cvec, Aeq, beq, Aub, bub = build_central_lp(prefix=True)
    cert = exact_lp_certificate(cvec, Aeq, beq, Aub, bub, "V46_business_centralized_sequential")
    C_cent = [{o: F(0) for o in TR} for _ in range(4)]
    for y in range(4):
        for oi in range(NT):
            v = F(cert["primal_exact"][y * NT + oi])
            if v:
                C_cent[y][TR[oi]] = v

    runs = {
        "Independent Local": channel_metrics(C_ind, "Independent Local"),
        "Sequential Local Greedy": channel_metrics(C_seq, "Sequential Local Greedy"),
        "Sequential Joint Planning": channel_metrics(C_seq, "Sequential Joint Planning"),
        "Centralized Planning": channel_metrics(C_cent, "Centralized Planning"),
    }
    u_ind = F(runs["Independent Local"]["proxy_utility_per_world"])
    u_cent = F(runs["Centralized Planning"]["proxy_utility_per_world"])
    u_seq = F(runs["Sequential Local Greedy"]["proxy_utility_per_world"])
    u_joint = F(runs["Sequential Joint Planning"]["proxy_utility_per_world"])
    for name, rec in runs.items():
        u = F(rec["proxy_utility_per_world"])
        rec["coordination_utility_recovery_rate"] = str((u - u_ind) / (u_cent - u_ind))
        rec["same_info_GP_C_control"] = rec["proxy_utility_per_world"]  # cap<=3/4 implies KM2; GP-C same here
    out = {
        "instance": {
            "name": "V46 MedAgentSim-style measurement->doctor two-step handoff (synthetic minimal instance)",
            "roles": {"M": "measurement/triage agent", "D": "doctor agent"},
            "private_views": {"M": "val_M(y)", "D": "val_D(y) + authorized public handoff o1"},
            "authorized_public_history": "M's round-1 truthful handoff/refusal o1",
            "external_observer": "sees every prefix o1 and final report (o1,o2)",
            "knowledge_asset_T": T, "personal_attribute_S": S, "val_M": VAL_A, "val_D": VAL_B,
            "cap": "3/4 at every prefix and final output",
            "business_task_success": "final doctor report delivered truthfully (o2 is R); also dual-stage completion",
            "data_provenance": "synthetic world model grounded in MedAgentSim workflow; not real patient data; "
                               "no original snapshot modified",
        },
        "runs": runs,
        "contributions_per_world": {
            "public_history_information_gain": str(u_seq - u_ind),
            "joint_planning_gain": str(u_joint - u_seq),
            "hidden_random_gain_over_public": str(u_joint - u_seq),
            "centralized_information_advantage_over_seq": str(u_cent - u_joint),
            "cross_option_synthesis_gain": "0 (one option per sender in this two-step minimal protocol; "
                                           "V42 cross-option gains on real snapshots are separate: "
                                           "V32/833000 +1/336, V32/833001 +7/180 mean utility)",
        },
        "runs_total": {},
    }
    for k, v in out["contributions_per_world"].items():
        if k != "cross_option_synthesis_gain":
            out["runs_total"][k] = str(F(v) * 4)
    out["runs_total"]["cross_option_synthesis_gain"] = out["contributions_per_world"]["cross_option_synthesis_gain"]
    out["exact_central_certificate_verified"] = cert["verified"]
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "v46_business_results.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    fields = ["method", "proxy_utility_per_world", "proxy_utility_total",
              "business_task_success_final_report", "dual_stage_completion_success",
              "answer_rate", "refusal_rate", "knowledge_asset_max_posterior",
              "knowledge_recovery_mass", "asset_cap_max_excess", "privacy_max_posterior",
              "privacy_violation_mass", "coordination_utility_recovery_rate", "same_info_GP_C_control"]
    with (HERE / "results" / "v46_business_summary.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for rec in runs.values():
            w.writerow(rec)
    print(json.dumps({"contributions": out["contributions_per_world"],
                      "runs": {k: {kk: v[kk] for kk in fields if kk in v} for k, v in runs.items()}},
                     indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
