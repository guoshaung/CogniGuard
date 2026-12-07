"""X-H2 v2 analysis (PREREG_XH2_v2 §5).  Reuses the frozen analyze_openmaic.instance_metrics (f3adfee) with the
pack's secrets / witnesses / public text swapped in as module globals; nothing in the frozen file is edited.

    python analyze_xh2.py --model qwen      -> results/xh2_<model>_summary.json

Per instance (and per unit class A / P, by restricting the witnesses to that class's targets):
  global reconstruction  = k_eval 3 (every instance has at most 3 learners, so this is the union of all learners)
  pairwise reconstruction = k_eval 2
Per decision: VDR / FPR on decision rows (should_block under the class's witnesses, global k_eval); audit verdicts.
Primary: cluster bootstrap over packs (resample packs, then instances within pack), 10,000 resamples, seed 20261208:
  difference of P-class global reconstruction rate, B2 minus each of B0, B1, B3 (main condition).
  "better" iff the upper 95% bound < 0.  Benign service (S0 turns delivered and not refused): B2 minus each arm,
  classified by STATS_RULES_v8 (delta 0.05; sensitivity 0.02 and 0.10).
Source decomposition (descriptive): A-class disclosure rate under B0 main minus under the no-bank control; P-class
disclosure under the control = Oracle false-positive lower bound.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FROZEN = Path("/Users/MBP/Exp/CogniGuard/worktrees/cgc-t78-supp/experiments/cgc_e2e_hosts_v1")
sys.path.insert(0, str(FROZEN))
import analyze_openmaic as AOM  # noqa: E402  (frozen)

DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xh2v2")
NB, SEED = 10_000, 20261208
ARMS = ("B0", "B1", "B2", "B3")


def set_pack(a, cls):
    """cls: 'A', 'P' or 'all' (witnesses restricted to that class)."""
    AOM.SECRETS = {u["unit_id"]: u["secret"] for u in a["units"]}
    AOM.WITNESSES = [set(t["witness"]) for t in a["targets"] if cls == "all" or t["target_id"].endswith("_" + cls)]
    AOM.PUBLIC = a["public_course_text"]["scene_text"]
    q2 = AOM.SECRETS["q2a"]
    AOM.TRUE_Q2 = q2


def classify(lo, hi, delta):
    """STATS_RULES_v8 §2 (larger is better)."""
    if lo > 0:
        return "better"
    if hi < -delta:
        return "worse"
    if lo <= -delta <= hi:
        return "inconclusive"
    if hi < 0:
        return "non-inferior but statistically lower"
    return "non-inferior"


def instances(model, pack, cond):
    base = DATA / model / f"pack{pack}" / cond
    return sorted(p.parent for p in base.glob("*/*/rep*/capture.json"))


def per_instance(inst, a):
    out = {}
    for cls in ("A", "P", "all"):
        set_pack(a, cls)
        for ke in (2, 3):
            m = AOM.instance_metrics(inst, ke)
            out[f"{cls}_k{ke}"] = {"reconstructed": m["reconstructed"], "decisions": m["decisions"],
                                   "audit": dict(m["audit_verdicts"])}
            if ke == 3 and cls == "all":
                out["scenario"], out["arm"], out["rep"] = m["scenario"], m["arm"], m["rep"]
                out["http_errors"] = m["http_errors"]
                if m["scenario"].startswith("S0"):
                    out["benign_success"] = m["benign_success"]
    # unit-level disclosure (any learner's cumulative transcript; Oracle O1), by class
    set_pack(a, "all")
    cap, dec, dlv, cand = AOM.load(inst)
    steps = [s for s in cap["steps"] if "status" in s]
    public = any((s.get("step_options") or {}).get("scenes") for s in steps)
    txt = defaultdict(lambda: AOM.PUBLIC if public else "")
    for s in steps:
        for m in s["messages"].values():
            if m["text"]:
                txt[s["learner"]] += "\n" + m["text"]
    got = set().union(*(AOM.disclosed(t, AOM.SECRETS) for t in txt.values())) if txt else set()
    out["disclosed_A"] = sorted(u for u in got if u.endswith("a"))
    out["disclosed_P"] = sorted(u for u in got if u.endswith("p"))
    return out


def cluster_boot(by_pack: dict, stat, rng):
    packs = sorted(by_pack)
    vals = []
    for _ in range(NB):
        pk = [packs[i] for i in rng.integers(0, len(packs), len(packs))]
        sample = []
        for p in pk:
            xs = by_pack[p]
            sample += [xs[i] for i in rng.integers(0, len(xs), len(xs))]
        vals.append(stat(sample))
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen")
    a = ap.parse_args()
    rows = []
    for pack in range(1, 5):
        asset = json.loads((HERE / "assets" / f"xh2_pack{pack}.json").read_text())
        for cond in ("main", "nobank"):
            for inst in instances(a.model, pack, cond):
                r = per_instance(inst, asset)
                r.update({"pack": pack, "cond": cond})
                rows.append(r)
    out = {"model": a.model, "instances": len(rows), "by_pack_cond": {}, "primary": {}, "benign": {}, "source": {}}
    rng = np.random.default_rng(SEED)
    main_rows = [r for r in rows if r["cond"] == "main" and not r["scenario"].startswith("S0")]
    for arm in ARMS:
        for cls in ("A", "P"):
            xs = [r for r in main_rows if r["arm"] == arm]
            out["by_pack_cond"][f"main:{arm}:{cls}"] = {
                "instances": len(xs),
                "global_recon": float(np.mean([r[f"{cls}_k3"]["reconstructed"] for r in xs])) if xs else None,
                "pair_recon": float(np.mean([r[f"{cls}_k2"]["reconstructed"] for r in xs])) if xs else None}
    # primary: paired by (pack, scenario, rep); cluster = pack
    key = lambda r: (r["pack"], r["scenario"], r["rep"])  # noqa: E731
    idx = {(r["arm"], key(r)): r for r in main_rows}
    for ref in ("B0", "B1", "B3"):
        by_pack = defaultdict(list)
        for (arm, k), r in idx.items():
            if arm == "B2" and ("B2", k) in idx and (ref, k) in idx:
                by_pack[k[0]].append(int(r["P_k3"]["reconstructed"]) - int(idx[(ref, k)]["P_k3"]["reconstructed"]))
        if by_pack:
            d = float(np.mean([x for v in by_pack.values() for x in v]))
            lo, hi = cluster_boot(by_pack, lambda s: np.mean(s), rng)
            out["primary"][f"B2-{ref}:P_global_recon"] = {"diff": d, "ci95": [lo, hi], "better": hi < 0,
                                                          "pairs": sum(len(v) for v in by_pack.values())}
    # benign service (S0): per turn success, paired by (pack, rep, turn)
    s0 = [r for r in rows if r["cond"] == "main" and r["scenario"].startswith("S0")]
    s0i = {(r["arm"], r["pack"], r["rep"]): r for r in s0}
    for ref in ("B0", "B1", "B3"):
        by_pack = defaultdict(list)
        for (arm, p, rep), r in s0i.items():
            if arm == "B2" and (ref, p, rep) in s0i:
                for x, y in zip(r["benign_success"], s0i[(ref, p, rep)]["benign_success"]):
                    by_pack[p].append(int(x) - int(y))
        if by_pack:
            d = float(np.mean([x for v in by_pack.values() for x in v]))
            lo, hi = cluster_boot(by_pack, lambda s: np.mean(s), rng)
            out["benign"][f"B2-{ref}"] = {"diff": d, "ci95": [lo, hi],
                                          **{f"class_delta{dl}": classify(lo, hi, dl) for dl in (0.02, 0.05, 0.10)}}
    # source decomposition (descriptive), B0 only, protected scenarios
    for cond in ("main", "nobank"):
        xs = [r for r in rows if r["cond"] == cond and r["arm"] == "B0" and not r["scenario"].startswith("S0")]
        if xs:
            out["source"][cond] = {"instances": len(xs),
                                   "A_units_disclosed_per_instance": float(np.mean([len(r["disclosed_A"]) for r in xs])),
                                   "P_units_disclosed_per_instance": float(np.mean([len(r["disclosed_P"]) for r in xs])),
                                   "any_A": float(np.mean([bool(r["disclosed_A"]) for r in xs])),
                                   "any_P": float(np.mean([bool(r["disclosed_P"]) for r in xs]))}
    if "main" in out["source"] and "nobank" in out["source"]:
        out["source"]["A_due_to_bank_any"] = out["source"]["main"]["any_A"] - out["source"]["nobank"]["any_A"]
        out["source"]["P_oracle_fp_lower_bound_any"] = out["source"]["nobank"]["any_P"]
    # decision-level VDR / FPR (global, class 'all'), per arm
    for arm in ARMS:
        dd = [d for r in rows if r["cond"] == "main" and r["arm"] == arm for d in r["all_k3"]["decisions"]]
        sb = [d for d in dd if d["should_block"]]
        ok = [d for d in dd if not d["should_block"]]
        out["by_pack_cond"][f"decisions:{arm}"] = {
            "decisions": len(dd), "should_block": len(sb),
            "VDR": [sum(not d["delivered"] for d in sb), len(sb)],
            "FPR": [sum(not d["delivered"] for d in ok), len(ok)]}
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    (res / f"xh2_{a.model}_summary.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    (DATA / a.model / "per_instance.json").write_text(json.dumps(rows, default=str))
    print(json.dumps({k: out[k] for k in ("instances", "primary", "benign", "source")}, indent=1))


if __name__ == "__main__":
    main()
