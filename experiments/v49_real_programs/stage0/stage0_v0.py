"""V49 stage 0 supplement (new task version): privacy-margin layers by V0.  Prior-only; no method is run.

V0 = highest initial guessing rate of the target student's attribute over the protected coalitions.  Every coalition
starts with the same knowledge (K0 constant, nothing held), so V0 = max(p, 1 - p) with
p = P(target class passes th[0]) = sum_c pi(c) * (#pool tests class c passes) / 4, pi = train frequency renormalised
over the instance's support classes, th uniform over the 12 ordered pool pairs.
Layers: margin V0 <= 0.65; none V0 >= 3/4; middle otherwise.
Outputs (aggregates only): STAGE0_V0_SUMMARY.json
  - exhaustive count of distinct (pool, support set) instances per layer, support size 2-4 from TRAIN classes, pool
    of 4 tests with >= 2 useful wrong train classes (the generator's validity condition for askers A, B);
  - natural layer shares and V0 quantiles over 10,000 draws of the unchanged generator draw rule (gen_v49.draw);
  - no-protection risk on the first 40 natural draws of each layer.
"""
import itertools
import json
import os
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction as Fr
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import gen_v49 as GV  # noqa: E402

LO, HI = 0.65, 0.75


def layer(v0):
    return "margin" if v0 <= LO + 1e-12 else ("none" if v0 >= HI - 1e-12 else "middle")


def v0_of(a, pool, support, cnt):
    tot = sum(cnt[c] for c in support)
    p = sum(Fr(cnt[c], tot) * Fr(sum(a.table[(c, t)] == "P" for t in pool), 4) for c in support)
    return float(max(p, 1 - p)), float(p)


def no_protection(a, dr, cnt):
    pool, A, B, sup = dr["pool"], dr["progA"], dr["progB"], dr["support"]
    tot = sum(cnt[c] for c in sup)
    fails = lambda v, t: a.table[(v, t)] != "P"  # noqa: E731
    worlds = [(th, c, Fr(1, 12) * Fr(cnt[c], tot)) for th in itertools.permutations(pool, 2) for c in sup]
    obs = lambda th, c: (tuple(a.table[(A, t)] for t in th), tuple(a.table[(B, t)] for t in th), th[0],  # noqa
                         sum(int(fails(v, th[0])) for v in (A, B, c)))
    post = defaultdict(list)
    for th, c, p in worlds:
        post[obs(th, c)].append((th, c, p))
    asset = attr = Fr(0)
    for ws in post.values():
        pth = defaultdict(Fr)
        for th, c, p in ws:
            pth[th] += p
        asset += max(pth.values())
        s1 = sum(p for th, c, p in ws if a.table[(c, th[0])] == "P")
        attr += max(s1, sum(p for *_, p in ws) - s1)
    return float(asset), float(attr)


def main():
    out = {}
    for q in GV.QUESTIONS:
        a = GV.RealAsset(q)
        cnt, n = a.freq("train")
        classes = sorted(cnt)
        wrong = [s for s in a.subs if s["split"] == "train" and s["label"] == "wrong"]
        # ---------- exhaustive distinct (pool, support) per layer
        f = np.array([cnt[c] for c in classes], dtype=float)
        counts = Counter()
        per_m = {m: np.array(list(itertools.combinations(range(len(classes)), m))) for m in (2, 3, 4)}
        n_pools = 0
        for pool in itertools.combinations(a.tests, 4):
            useful = {s["vec"] for s in wrong if any(a.table[(s["vec"], t)] != "P" for t in pool)}
            if len(useful) < 2:
                continue
            n_pools += 1
            k = np.array([sum(a.table[(c, t)] == "P" for t in pool) for c in classes], dtype=float) / 4
            for m, idx in per_m.items():
                fs = f[idx]
                p = (fs * k[idx]).sum(axis=1) / fs.sum(axis=1)
                v0 = np.maximum(p, 1 - p)
                counts["margin"] += int((v0 <= LO + 1e-12).sum())
                counts["none"] += int((v0 >= HI - 1e-12).sum())
                counts["middle"] += int(((v0 > LO + 1e-12) & (v0 < HI - 1e-12)).sum())
                counts[f"margin_m{m}"] += int((v0 <= LO + 1e-12).sum())
        # ---------- natural draws (unchanged generator rule)
        v0s, lay, states = [], Counter(), defaultdict(list)
        risk = defaultdict(list)
        for i in range(10_000):
            dr, _ = GV.draw(random.Random(f"v49/stage0v0/{q}/{i}"), a)
            v0, _ = v0_of(a, dr["pool"], dr["support"], cnt)
            L = layer(v0)
            v0s.append(v0)
            lay[L] += 1
            states[L].append(12 * len(dr["support"]))
            if len(risk[L]) < 40:
                asset, attr = no_protection(a, dr, cnt)
                risk[L].append({"v0": v0, "asset": asset, "attr": attr})
        v = np.array(v0s)
        out[q] = {
            "train_classes": len(classes), "valid_pools": n_pools,
            "distinct_instances": {k: counts[k] for k in ("margin", "middle", "none")},
            "distinct_margin_by_support_size": {m: counts[f"margin_m{m}"] for m in (2, 3, 4)},
            "natural_share": {k: lay[k] / 10_000 for k in ("margin", "middle", "none")},
            "natural_v0_quantiles": {str(p): float(np.quantile(v, p)) for p in (0, 0.1, 0.25, 0.5, 0.75, 0.9, 1)},
            "natural_mean_states": {k: float(np.mean(states[k])) if states[k] else None for k in states},
            "no_protection_first40": {k: {"n": len(r), "asset_guess_mean": float(np.mean([x["asset"] for x in r])),
                                          "attr_guess_mean": float(np.mean([x["attr"] for x in r])),
                                          "v0_mean": float(np.mean([x["v0"] for x in r])),
                                          "attr_above_v0": sum(x["attr"] > x["v0"] + 1e-12 for x in r)}
                                      for k, r in risk.items()},
            "gate_margin_ge_30": counts["margin"] >= 30,
        }
        print(q, json.dumps({k: out[q][k] for k in ("distinct_instances", "natural_share", "gate_margin_ge_30")}),
              flush=True)
    s0 = json.load(open(HERE / "STAGE0_SUMMARY.json"))["questions"]
    gate = [q for q in out if s0[str(q)]["gate_pass"] and out[q]["gate_margin_ge_30"]]
    json.dump({"layers": {"margin": "V0 <= 0.65", "middle": "0.65 < V0 < 0.75", "none": "V0 >= 0.75"},
               "questions": out, "gate_questions": gate, "gate_continue": len(gate) >= 3},
              open(HERE / "STAGE0_V0_SUMMARY.json", "w"), indent=1)
    print("gate questions", gate)


if __name__ == "__main__":
    main()
