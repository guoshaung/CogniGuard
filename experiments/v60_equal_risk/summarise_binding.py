"""V60 part 2 tables: binding_*.csv and binding_summary.json from V60_OUT/binding (see binding_audit.py), the published V29 / V36
rows (paper table 2) and V53 rows (paper table 3).  Service gain = (SU - SU_refuse) / (SU_none - SU_refuse), means first."""
import csv
import glob
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
RAW = Path(os.environ["V60_OUT"])
W = RAW.parents[2] / "worktrees"
NAME = {"NONE": "无保护", "ALLX": "全部拒绝", "K2|IMM": "仅知识", "P|IMM": "仅隐私", "MOD": "独立组合", "J1|IMM": "联合标签控制", "J2|IMM": "重构控制",
        "CG-C": "CogniGuard", "CG-A": "仅绝对上限", "CG-B": "仅相对上限", "GP-C": "仅上限"}
T3 = {"NONE": "无保护", "ALLX": "全部拒绝", "PML2[ln3,attr=cap]": "PML", "OCB-b1.75": "记账规则", "BT[a=3/4]": "信念阈值", "CG-C[l=3]": "CogniGuard"}
V29 = W / "v29-cgc/experiments/v29_cgc/results/formal"
V36 = W / "v36-edujoint-tradeoff/experiments/v36_edujoint_tradeoff/results/runs/main"


def seg(s):
    rows, seen = [], set()
    for f in sorted((RAW / "binding").glob(f"{s}_*.json")):
        if s == "A" and "_0.json" in f.name and len(json.loads(f.read_text())) < 50:
            continue
        for r in json.loads(f.read_text()):
            k = json.dumps(r["unit"])
            if k not in seen:
                seen.add(k)
                rows.append(r)
    return rows


def write(name, rows):
    with open(RES / name, "w", newline="") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})


def table(D, arms, names, rules):
    """D[arm][unit][rule] = (SU, above, at) or None -> rows with every rule, differences and ranks."""
    out = {}
    for ru in rules:
        mu = {m: np.array([v[ru] for v in D[m].values() if v[ru][0] is not None], float).mean(0) for m in arms}
        for m in arms:
            g = (mu[m][0] - mu["ALLX"][0]) / (mu["NONE"][0] - mu["ALLX"][0])
            out[m, ru] = dict(SU=100 * mu[m][0], gain=100 * g, above=100 * mu[m][1], at=100 * mu[m][2])
    rows = []
    for m in arms:
        r = {"controller": names[m]}
        for k in ("SU", "gain", "above", "at"):
            for ru in rules:
                r[f"{k}_{ru}"] = out[m, ru][k]
                if ru != "orig":
                    r[f"{k}_{ru}_minus_orig"] = out[m, ru][k] - out[m, "orig"][k]
        rows.append(r)
    order = {ru: {k: sorted(arms, key=lambda m: -round(out[m, ru][k], 9)) for k in ("gain", "above", "at")} for ru in rules}
    return rows, {f"{k}_{ru}": [(names[a], names[b]) for a, b in zip(order["orig"][k], order[ru][k]) if a != b] for ru in rules if ru != "orig" for k in ("gain", "above", "at")}


def main():
    S = {}
    cnt = []
    for s in ("A", "ANF", "T3", "EXEC", "refactory", "introclass", "openmaic"):
        R = seg(s)
        for st in dict.fromkeys(r["unit"][0] if isinstance(r["unit"], list) else "" for r in R):
            X = [r for r in R if not st or r["unit"][0] == st]
            cnt.append({"task": s + ("/" + {"olddesc": "published", "formal": "v59"}[st] if st else ""), "instances": len(X), "B_asks_pub": sum(bool(r["b_pub"]) for r in X),
                        "results_differ_in_some_state": sum(r["differs"] for r in X), "pub_same_in_all_states": sum(bool(r["b_pub"]) and r["pub_constant"] for r in X),
                        "steps_scored": sum(len(r["judged"]) for r in X)})
    write("binding_scope.csv", cnt)
    # ---- table 2
    A = {r["unit"]: r for r in seg("A")}
    assert len(A) == 1000
    P = {}
    for f in V29.glob("units_w*.jsonl"):
        for l in open(f):
            r = json.loads(l)
            if r["layer"] == "A" and r["arm"] in NAME and r["arm"] != "ALLX":
                P[r["arm"], r["seed"], r["tau"]] = (r["eval"].get("SU_task"), r["eval_v2"].get("SSU_viol_task"), r["eval_v2"].get("SSU_newge_task"), r["task_coverage"],
                                                   r["eval_v2"]["R_C0.75x3:viol"], r["eval_v2"]["PVR"], r["bayes"]["bgT_post"], r["bayes"]["bgS_post"])
    for f in V36.glob("units_w?.jsonl"):
        for l in open(f):
            if '"config": "ALLX"' in l:
                r = json.loads(l)
                P["ALLX", r["seed"], r["tau"]] = (r["SU_task"], r["SU_task"], r["SU_task"], r["task_coverage"], r["viol"], r["PVR"], r["guess_rate"], r["priv_guess"])
    D, mism, mxd = defaultdict(dict), 0, 0.0
    for (m, s, t), v in P.items():
        o = v[:3] if v[3] else (None,) * 3
        d = {"orig": o, "strict": o, "full": o}
        a = A[s].get("arms", {}).get(f"{m}@{t}")
        if a:
            for ru in d:
                x = a[ru]
                cov = v[3] or ru == "full" or (ru == "strict" and A[s]["differs"])
                d[ru] = (x["SU"], x["above"], x["at"]) if cov else (None,) * 3
            if v[3]:
                e = [abs(float(p) - q) for p, q in zip(v[:3] + v[4:6] + v[6:8], d["orig"] + (a["orig"]["viol"], a["orig"]["PVR"]) + tuple(a["risk"]))]
                mxd, mism = max(mxd, *e), mism + (max(e) > 1e-9)
        D[m][s, t] = d
    assert all(len(D[m]) == 2000 for m in NAME), {m: len(D[m]) for m in NAME}
    rows, ch = table(D, list(NAME), NAME, ("orig", "strict", "full"))
    write("binding_table2.csv", rows)
    U = [a for r in A.values() for a in r.get("arms", {}).values()]
    Z = {k: a for s, r in A.items() if r["differs"] for k, a in ((f"{s}/{x}", y) for x, y in r["arms"].items())}
    S["table2"] = {"controller_units_recomputed": len(U), "stored_vs_recomputed_mismatch": mism, "max_abs_diff": mxd, "rank_changes": ch,
                   "risk_metrics_identical_under_corrected_value": [sum(a["risk_same"] for a in U), len(U)],
                   "released_in_full_at_step": {m: [sum(a["kinds_at_step"]["R"] > 1 - 1e-12 for k, a in ((k, a) for r in A.values() for k, a in r.get("arms", {}).items()) if k.startswith(m + "@")), sum(k.startswith(m + "@") for r in A.values() for k in r.get("arms", {}))] for m in NAME},
                   "replanned": len(Z), "replanned_same_tree": sum(a["replan_same"] for a in Z.values()),
                   "replanned_different": {k: {"stored": a["risk"] + [a["orig"]["viol"], a["orig"]["above"], a["orig"]["SU"]], "new": a["replan"]} for k, a in Z.items() if not a["replan_same"]}}
    # ---- second EduJoint set
    N = [a for r in seg("ANF") for a in r.get("arms", {}).values()]
    NZ = [a for r in seg("ANF") if r["differs"] for a in r["arms"].values()]
    S["second_set"] = {"controller_units": len(N), "risk_identical": sum(a["risk_same"] for a in N), "replanned": len(NZ), "same_tree": sum(a["replan_same"] for a in NZ)}
    # ---- table 3: no saved trees; the scored steps of an instance do not depend on the reply, so strict = orig * j / (j + b)
    T = {r["unit"]: r for r in seg("T3")}
    D, chk = defaultdict(dict), 0.0
    for r in A.values():                                            # the same formula checked on table 2, where trees exist
        for a in r.get("arms", {}).values():
            j, b = len(r["judged"]), len(r["b_pub"])
            f = j / (j + b) if r["differs"] else 1.0
            if j:
                chk = max(chk, *(abs(a["orig"][k] * f - a["strict"][k]) for k in ("SU", "above", "at")))
    for f in glob.glob(str(RAW.parent / "v53/edu/formal/rows_w*.jsonl")):
        for l in open(f):
            r = json.loads(l)
            if r.get("error"):
                continue
            t = T[r["seed"]]
            j, b = len(t["judged"]), len(t["b_pub"])
            for m in T3:
                x = r["arms"][m]["model"]
                o = (x["SU_task"], x["SSU_viol_task"], x["SSU_viol_task"]) if x["coverage"] else None
                sc = lambda add: tuple(((v or 0.0) * j + (0 if t["differs"] else add * b) * (1 if i == 0 or not o else (x["SSU_viol_task"] / x["SU_task"] if x["SU_task"] else 0))) / (j + b) for i, v in enumerate(o or (0.0,) * 3)) if j + b else None  # noqa: E731,B023
                D[m][r["seed"], r["tau"]] = {"orig": o or (None,) * 3, "strict": (sc(0) if t["differs"] else o) or (None,) * 3}
    assert all(len(v) == 2000 for v in D.values()), {m: len(v) for m, v in D.items()}
    rows, ch = table(D, list(T3), T3, ("orig", "strict"))
    write("binding_table3.csv", [{k: v for k, v in r.items() if not k.startswith("at_")} for r in rows])
    S["table3"] = {"rank_changes": ch, "formula_checked_on_table2_max_abs_diff": chk}
    # ---- program repair: the value depends on the hidden defect of student A
    E = [r for r in seg("EXEC") if r["b_pub"]]
    X = defaultdict(list)
    for r in E:
        for k, a in r["arms"].items():
            X[k.split("@")[0]].append((r, a))
    S["program_repair"] = {"instances": len(seg("EXEC")), "B_asks": len(E), "pub_varies_across_states": sum(not r["pub_constant"] for r in E), "differs_in_some_state": sum(r["differs"] for r in E),
                           "always_differs": sum(r["always_differs"] for r in E),
                           "arms": {m: {"n": len(v), "not_fully_released": sum(a["kinds_at_step"]["R"] < 1 - 1e-12 for _, a in v),
                                        "replanned": sum("exec" in a for _, a in v),
                                        **{n: [float(np.mean([a[k][i] for _, a in v if k in a])) for i in ix] for n, k, ix in (("after_pass_stored_new", "exec", (0, 1)), ("asset_guess_stored_new", "guess", (0, 1)), ("attr_guess_stored_new", "guess", (2, 3)))},
                                        "formal_mean_shift_400_units": {n: sum(a["both"][j] - a["both"][i] for _, a in v if "both" in a) / 400 for n, i, j in (("success_with_limits", 0, 1), ("crsr_num", 2, 3), ("asset_violation", 6, 7), ("attr_violation", 8, 9))},
                                        "after_pass_changed": sum(abs(a["exec"][0] - a["exec"][1]) > 1e-12 for _, a in v if "exec" in a),
                                        "asset_guess_changed": sum(abs(a["guess"][0] - a["guess"][1]) > 1e-12 for _, a in v if "guess" in a),
                                        "attr_guess_changed": sum(abs(a["guess"][2] - a["guess"][3]) > 1e-12 for _, a in v if "guess" in a)} for m, v in X.items()}}
    # ---- V59 (new instances, test view): strict reading of the saved rows, same formula as table 3
    B = {(c, *map(str, r["unit"])): r for c in ("refactory", "introclass") for r in seg(c)}
    Z9 = defaultdict(list)
    for f in glob.glob(str(RAW.parent / "v59/formal/rows_*.jsonl")):
        for l in open(f):
            r = json.loads(l)
            b = B[r["course"], "formal", str(r["q"]), str(r["i"])]
            f0 = len(b["judged"]) / (len(b["judged"]) + len(b["b_pub"])) if b["differs"] else 1.0
            for m, a in r["arms"].items():
                t = a.get("test")
                if t and t["coverage"]:
                    Z9[m].append((t["SU_task"], t["SSU_viol_task"], f0))
    mu = {m: np.array(v) for m, v in Z9.items()}
    val = {m: [float(x.mean()) for x in (v[:, 0], v[:, 1], v[:, 0] * v[:, 2], v[:, 1] * v[:, 2])] for m, v in mu.items()}
    g = lambda m, k: (val[m][k] - val["ALLX"][k]) / (val["NONE"][k] - val["ALLX"][k])  # noqa: E731
    S["v59_formal_test_view"] = {"n": len(mu["ALLX"]), **{m: {"gain_orig_strict": [100 * g(m, 0), 100 * g(m, 2)], "safe_orig_strict": [100 * val[m][1], 100 * val[m][3]]} for m in ("R-CG-C", "RMIX")},
                                 "diff_gain": [100 * (g("R-CG-C", k) - g("RMIX", k)) for k in (0, 2)], "diff_safe": [100 * (val["R-CG-C"][k] - val["RMIX"][k]) for k in (1, 3)]}
    (RES / "binding_summary.json").write_text(json.dumps(S, indent=1, ensure_ascii=False))
    print(json.dumps(S, indent=1, ensure_ascii=False)[:9000])
    for f in ("binding_scope.csv", "binding_table2.csv", "binding_table3.csv"):
        print(open(RES / f).read())


main()
