"""v33 → v32 共享接口：把一个 v33 开发实例导出成与求解器无关的 JSON（见 SHARED_INTERFACE_SPEC.md）。

    export_instance.py <seed> <env> [out.json]
全部内容为合成数据。导出不调用任何求解器；接入方（v29 CG-C、GP-C、Knowledge-only、Privacy-only、SEP-Cert、SEP-Select、
v32 候选算法）读取同一文件，保证输入、授权范围与评价器相同。
"""
from __future__ import annotations

import hashlib
import json
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import memo_net as M  # noqa: E402

SCHEMA = "cogniguard.shared-instance/v0.1"


def s(x):
    return str(x) if isinstance(x, F) else x


def export(seed, env, k=2, tau=F(3, 4)):
    inst = M.instance(seed, env, k=k, tau=tau)
    I = inst.I
    Y = list(I.Y)
    units = sorted(I.val)
    doc = {
        "schema": SCHEMA,
        "instance_id": inst.meta["name"],
        "worlds": [{"id": y, "components": inst.worlds[y], "prior": s(I.prior[y])} for y in Y],
        "asset_targets": {tid: {str(y): repr(f(inst.worlds[y])) for y in Y} for tid, f in M.TARGETS.items()},
        "personal_attribute": {"name": "S_D", "values": {str(y): I.sec[y] for y in Y}},
        "parties": {"recipients": ["A", "B", "C"], "data_subject": "D", "service_agents": ["judge_panel", "coach",
                                                                                           "independent_evaluator"]},
        "initial_knowledge": {"K0": {str(m): {str(y): repr(I.K0[m][y]) for y in Y} for m in range(I.N)},
                              "held0": {str(m): sorted(I.held0[m]) for m in range(I.N)},
                              "public_constants": inst.meta["X"]},
        "coalitions": {"k_comb": I.k_comb, "k_prob": I.k_prob,
                       "views": [list(c) for c in I.views_prob]},
        "units": {u: {"value": {str(y): repr(I.val[u][y]) for y in Y},
                      "coarse": {str(y): repr(I.cls[u][y]) for y in Y},
                      "owner_agent": inst.meta["units"][u]["agent"], "kind": inst.meta["units"][u]["kind"]}
                  for u in units},
        "requests": [{"step": t, "requester": I.types[ti][0], "options": I.types[ti][1],
                      "template": inst.meta["requests"][ti]["template"]} for t, ti in enumerate(inst.seq)],
        "channel": {"candidates": ["R(u): release value", "D(u): release coarse class", "X: refusal",
                                   "LP: randomised mixture over {R, D, X} of one option"],
                    "final_channel": "candidate ∘ runtime fallback (rho -> X) ∘ post-filter; refusal and coarse outputs "
                                     "are observations",
                    "observation_of_view_c": "K0 cell of c's members + outputs delivered to members of c"},
        "certification": {"privacy": "V1(post) <= max(tau, V1(pre)) for every view c with |c| <= k_prob containing the requester",
                          "asset_cap": "P(T = v | g, o) <= cap(p0), cap = min{max(theta, p0), lambda * p0}, p0 from the "
                                       "authorised initial cell (v29); must include the asset-recovery cap (v32 S2.3 finding)",
                          "possibilistic": "KM-v2 (CG family only)", "tau": str(tau), "theta": "3/4", "lambda": "3", "k": k},
        "utility": {"name": "U_eta (v27 algos.U_eta, eta as v29)", "selection": "IMMEDIATE, tie order LP < R < D < X"},
        "witnesses": inst.meta["witness_by_target"],
        "records": {"decision": ["step", "requester", "infoset_key", "candidate_set", "certified_set", "chosen",
                                 "output", "policy_identity"],
                    "audit": ["exact_reconstruction", "C(0.75,3) strict violation", "PVR", "current share above cap"],
                    "state_update": "append (requester, output) to the global history; views update by membership"},
    }
    blob = json.dumps(doc, ensure_ascii=False, sort_keys=True)
    doc["sha256"] = hashlib.sha256(blob.encode()).hexdigest()
    return doc


if __name__ == "__main__":
    d = export(int(sys.argv[1]), sys.argv[2])
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else HERE.parent / "results" / f"shared_instance_{sys.argv[1]}_{sys.argv[2]}.json"
    out.write_text(json.dumps(d, ensure_ascii=False))
    print(out, d["sha256"][:16], len(d["worlds"]), "worlds")
