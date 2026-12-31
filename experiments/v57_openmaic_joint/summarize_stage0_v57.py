"""V57 stage 0 summary from the local per-unit files: co-binding states (G1), answer keys / calls, power (G2).
Writes results/cobinding.csv (per dev instance, aggregates only) and results/stage0_v57.json."""
from __future__ import annotations

import csv
import glob
import gzip
import json
import os
import pickle
import statistics as st
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_v57  # noqa: E402,F401  (class paths for unpickling only)
RUN = Path(os.environ["V57_RUN_DIR"]).expanduser()
EPS = F(1, 10 ** 9)
ONLINE = ("NONE", "J2|IMM", "B4mix-same", "CG-C", "R-CG-C")
N_F, N_D = 80, 20


def own(h, r):
    return tuple((s, o) for s, (rr, o) in enumerate(h) if rr == r)


def keys_of_tree(trees, seq):
    """answer keys (t, requester, own earlier outputs, o) with positive probability in one method's tree."""
    out = set()
    for t, (r, _) in enumerate(seq):
        for (_, h), w in trees[t + 1].items():
            if w:
                out.add((t, r, own(h[:-1], r), h[-1][1]))
    return out


def half_width(x_by_q, n_per_q, B=4000, seed=5700):
    """95% half width at n_per_q instances per question: normal formula from the within-question variance, and a
    question-stratified resampling of the available instances."""
    v = [st.variance(x) for x in x_by_q.values()]
    n = n_per_q * len(x_by_q)
    normal = 1.96 * (sum(v) / len(v) / n) ** 0.5
    rng = np.random.default_rng(seed)
    m = np.mean([rng.choice(np.array(x), (B, n_per_q)).mean(1) for x in x_by_q.values()], axis=0)
    lo, hi = np.percentile(m, [2.5, 97.5])
    allx = [a for x in x_by_q.values() for a in x]
    return {"n_source": len(allx), "mean": st.mean(allx), "sd": st.stdev(allx), "share_positive": sum(a > 1e-9 for a in allx) / len(allx),
            "half_normal": normal, "half_bootstrap": float(hi - lo) / 2}


def main():
    ds = []
    for f in sorted(glob.glob(str(RUN / "stage0" / "dev_q*.pkl.gz"))):
        with gzip.open(f, "rb") as g:
            ds.append(pickle.load(g))
    ds.sort(key=lambda d: (d["q"], d["i"]))
    rows, tot = [], Counter()
    delta = defaultdict(list)
    per_method = defaultdict(int)
    lv = defaultdict(Counter)
    for d in ds:
        H = len(d["seq"])
        n = Counter()
        mass = defaultdict(F)
        dl = F(0)
        for x in d["rows"]:
            u, w = x["u"], x["mass"]
            k, p = u["no_know"] - u["joint"] > EPS, u["no_priv"] - u["joint"] > EPS
            tag = ("co" if k and p else "know_only" if k else "priv_only" if p
                   else "masked" if u["none"] - u["joint"] > EPS else "free")
            n[tag] += 1
            mass[tag] += w / H
            dl += w * (u["joint"] - x["b4"]) / H
            if u["joint"] > EPS and x["b4"] <= EPS:
                mass["joint_only"] += w / H
            if u["joint"] - x["b4"] > EPS:
                n["gain"] += 1
                mass["gain"] += w / H
                n["gain_co"] += tag == "co"
            assert u["joint"] - x["b4"] >= -EPS and min(u["no_know"], u["no_priv"]) - u["joint"] >= -EPS
        assert sum(mass[t] for t in ("co", "know_only", "priv_only", "masked", "free")) == 1
        delta[d["q"]].append(float(dl))
        ka = set()
        for m in ONLINE:
            km = keys_of_tree(d["trees"][m], d["seq"])
            per_method[m] += len(km)
            ka |= km
        kb = {(x["t"], x["r"], x["own"], o) for x in d["rows"] for o in x["b4_dist"]}
        # every key's own history must itself be available as keys (needed for the replay)
        full = ka | kb
        assert all((h[-1][0], r, h[:-1], h[-1][1]) in full for (_, r, h, _) in full if h)
        judged = {t for t, ops in enumerate(d["options"]) if set(ops) & set(d["own_units"][d["seq"][t][0]])}
        term = set()
        for m in ONLINE:
            term |= {h for (_, h), w in d["trees"][m][-1].items() if w}
        for m, c in d["levels"].items():
            lv[m].update(c)
        kinds = Counter(o[0] for (_, _, _, o) in full)
        rows.append({"question": d["q"], "instance": d["i"], "V0": f"{float(F(d['V0'])):.4f}", "states": len(d["rows"]),
                     **{f"n_{t}": n[t] for t in ("co", "know_only", "priv_only", "masked", "free")},
                     **{f"mass_{t}": f"{float(mass[t]):.6f}" for t in ("co", "know_only", "priv_only", "masked", "free", "joint_only", "gain")},
                     "n_gain": n["gain"], "n_gain_co": n["gain_co"], "delta_joint_minus_b4mix": f"{float(dl):.6f}",
                     "keys_a": len(ka), "keys_b_extra": len(kb - ka), "terminal_histories": len(term),
                     "student_task_keys": sum(k[0] in judged for k in full), "keys_R": kinds["R"], "keys_D": kinds["D"], "keys_X": kinds["X"]})
    (HERE / "results").mkdir(exist_ok=True)
    with open(HERE / "results" / "cobinding.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    s = lambda k: sum(float(r[k]) for r in rows)  # noqa: E731
    N = len(rows)
    old = defaultdict(list)
    for r in csv.DictReader(open(HERE.parent / "v49_real_programs/results/synthesis_paired.csv")):
        if r["stratum"] == "margin" and r["tau_P"] == "3/4" and r["comparator"] == "B4mix-same":
            old[r["question"]].append(float(r["delta_mass_weighted"]))
    g2 = {"dev": half_width(delta, 20), "v49b_margin": half_width(old, 20)}
    for v in g2.values():
        v["ratio"] = max(v["half_normal"], v["half_bootstrap"]) / v["mean"] if v["mean"] > 0 else None
        v["pass"] = v["ratio"] is not None and v["ratio"] <= 0.6
    inst_co = sum(r["n_co"] > 0 for r in rows)
    out = {"n_instances": N, "complete": N == N_D,
           "check_max_abs_vs_per_decision": max(d["check_max_abs"] for d in ds),
           "model_violation_units": {m: sum(d["metrics"][m]["R_C0.75x3:viol"] > 0 or d["metrics"][m]["PVR"] > 0 or d["metrics"][m]["R_exact"] > 0
                                            for d in ds) for m in ("B4mix-same", "CG-C", "V41-CG-C", "R-CG-C")},
           "states": int(s("states")), "state_counts": {t: int(s(f"n_{t}")) for t in ("co", "know_only", "priv_only", "masked", "free")},
           "mass_share": {t: s(f"mass_{t}") / N for t in ("co", "know_only", "priv_only", "masked", "free", "joint_only", "gain")},
           "instances_with_co": inst_co, "instances_with_masked": sum(r["n_masked"] > 0 for r in rows),
           "instances_with_gain": sum(r["n_gain"] > 0 for r in rows), "gain_states": int(s("n_gain")), "gain_states_co": int(s("n_gain_co")),
           "G1": {"share": inst_co / N, "threshold": 0.3, "pass": inst_co / N >= 0.3},
           "G2": {**g2, "threshold": 0.6, "pass": all(v["pass"] for v in g2.values())},
           "calls_dev": {"keys_a": int(s("keys_a")), "keys_b_extra": int(s("keys_b_extra")), "answers": int(s("keys_a") + s("keys_b_extra")),
                         "reader": int(s("keys_a") + s("keys_b_extra")), "attack": int(s("terminal_histories")), "student_task": int(s("student_task_keys")),
                         "by_kind": {k: int(s("keys_" + k)) for k in "RDX"}, "per_method_keys": dict(per_method)},
           "lp_levels": {k: dict(v) for k, v in lv.items()}, "cpu_s_per_unit": st.mean(d["cpu_states"] + sum(d["cpu"].values()) for d in ds)}
    c = out["calls_dev"]
    out["calls_formal_extrapolated"] = {k: round(c[k] * N_F / N) for k in ("answers", "reader", "attack", "student_task")}
    per = {k: [r[k] for r in rows] for k in ("keys_a", "keys_b_extra", "terminal_histories")}
    out["per_instance_range"] = {k: [min(v), int(st.median(v)), max(v)] for k, v in per.items()}
    json.dump(out, open(HERE / "results" / "stage0_v57.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
