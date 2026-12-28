"""V49 independent audit (PREREG_V49 section 9).  Does NOT import the v29/v25/V41 evaluation code.

From the locally saved execution trees, recompute in exact arithmetic, per unit and per saved method, in both
views (model: registered prior; test: test-part prior, trees reweighted):
  R_exact  trajectory mass with some prefix where a coalition view (k <= 2) pins a target value (q = 1, 0 < p0 < 1)
  R_viol   trajectory mass with some prefix where a target value share q > min(max(3/4, p0), 3 p0) (< 1)
  PVR      trajectory mass with some prefix where the attribute's Bayes vulnerability in a view containing the
           requester exceeds max(tau, its value one step earlier)
  bgT_post final guessing rate, worst view by gain (ties: higher post), mean over targets T1, T2, BEH
  bgS_post final attribute guessing rate, worst view by gain
and compare with the runner's records (tolerance 1e-9).  Zero-tolerance safety: CG-C model view must have
R_exact = R_viol = PVR = 0.
Usage: audit_v49.py formal <n_sample>   (sample drawn with random.Random("v49/audit"))
"""
from __future__ import annotations

import gzip
import json
import os
import pickle
import random
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

RUN = Path(os.environ["V49_RUN_DIR"]).expanduser()
HERE = Path(__file__).resolve().parent
VIEWS = [(0,), (1,), (0, 1)]
TG = ("T1", "T2", "BEH")


def cap(p0):
    return min(max(F(3, 4), p0), 3 * p0)


def okey(c, hist, upto=None):
    h = hist if upto is None else hist[:upto]
    return tuple((t, o) for t, (r, o) in enumerate(h) if r in c)


def recompute(trees, labels, prior, tau, recips):
    H = len(trees) - 1
    Y = list(prior)
    p0 = {(tid, v): sum(prior[y] for y in Y if labels[y][tid] == v) for tid in TG for v in {labels[y][tid] for y in Y}}
    flag = {"exact": [set() for _ in range(H + 1)], "viol": [set() for _ in range(H + 1)],
            "pv": [set() for _ in range(H + 1)]}
    for t in range(1, H + 1):
        for c in VIEWS:
            cells = defaultdict(list)
            for nd, w in trees[t].items():
                if w:
                    cells[okey(c, nd[1])].append((nd, w))
            for g in cells.values():
                z = sum(w for _, w in g)
                for tid in TG:
                    share = defaultdict(F)
                    for (y, _), w in g:
                        share[labels[y][tid]] += w
                    for v, m in share.items():
                        pp, q = p0[(tid, v)], m / z
                        if not (0 < pp < 1):
                            continue
                        if q == 1:
                            flag["exact"][t].update(nd for nd, _ in g)
                        if cap(pp) < 1 and q > cap(pp):
                            flag["viol"][t].update(nd for nd, _ in g)
        r = recips[t - 1]
        for c in VIEWS:
            if r not in c:
                continue
            before = defaultdict(lambda: defaultdict(F))
            for (y, h), w in trees[t - 1].items():
                if w:
                    before[okey(c, h)][labels[y]["S"]] += w
            after = defaultdict(list)
            for nd, w in trees[t].items():
                if w:
                    after[okey(c, nd[1])].append((nd, w))
            for k, g in after.items():
                kb = tuple(e for e in k if e[0] < t - 1)
                b = before[kb]
                vb = max(b.values()) / sum(b.values()) if b else F(0)
                s = defaultdict(F)
                for (y, _), w in g:
                    s[labels[y]["S"]] += w
                va = max(s.values()) / sum(s.values())
                if va > max(tau, vb):
                    flag["pv"][t].update(nd for nd, _ in g)
    out = {}
    for name, key in (("R_exact", "exact"), ("R_C0.75x3:viol", "viol"), ("PVR", "pv")):
        m = F(0)
        for (y, h), w in trees[H].items():
            if w and any((y, h[:t]) in flag[key][t] for t in range(1, H + 1)):
                m += w
        out[name] = m

    def guess(part_of, views):
        best = None
        pri = defaultdict(F)
        for y in Y:
            pri[part_of(y)] += prior[y]
        pr = max(pri.values())
        for c in views:
            cells = defaultdict(lambda: defaultdict(F))
            for (y, h), w in trees[H].items():
                if w:
                    cells[okey(c, h)][part_of(y)] += w
            post = sum(max(d.values()) for d in cells.values())
            key = (post - pr, post)
            if best is None or key > best[0]:
                best = (key, post)
        return best[1]
    out["bgT_post"] = sum(guess(lambda y, tid=tid: labels[y][tid], VIEWS) for tid in TG) / len(TG)
    out["bgS_post"] = guess(lambda y: labels[y]["S"], VIEWS)
    return out


def main():
    layer, n = sys.argv[1], int(sys.argv[2])
    rows = {}
    for f in sorted((RUN / layer).glob("rows_w*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if not r.get("error"):
                rows[(r["q"], r["seed"], r["tau"])] = r
    keys = sorted(rows)
    sample = random.Random("v49/audit").sample(keys, min(n, len(keys)))
    report = {"n_sample": len(sample), "mismatch": [], "checked": 0, "cgc_safety_all_units": None}
    # zero-tolerance safety on every unit's records (CG-C model view)
    bad = [k for k, r in rows.items() if any(r["arms"]["CG-C"]["model"][m] for m in ("R_exact", "R_C0.75x3:viol", "PVR"))]
    report["cgc_safety_all_units"] = {"n_units": len(rows), "violating_units": [list(map(str, k)) for k in bad]}
    for q, s, t in sample:
        pk = RUN / layer / "trees" / f"q{q}_{s}_{t.replace('/', '-')}.pkl.gz"
        with gzip.open(pk, "rb") as g:
            d = pickle.load(g)
        for arm, trees in d["trees"].items():
            for view, prior in (("model", d["prior"]), ("test", d["test_prior"])):
                if prior is None or view not in rows[(q, s, t)]["arms"][arm]:
                    continue
                tr = trees if view == "model" else [{(y, h): w * prior[y] / d["prior"][y] for (y, h), w in tt.items()
                                                     if d["prior"][y]} for tt in trees]
                mine = recompute(tr, d["labels"], prior, d["tau"], d["seq_recipients"])
                rec = rows[(q, s, t)]["arms"][arm][view]
                for k, v in mine.items():
                    report["checked"] += 1
                    if rec.get(k) is None or abs(float(v) - rec[k]) > 1e-9:
                        report["mismatch"].append({"unit": [q, s, t], "arm": arm, "view": view, "metric": k,
                                                   "independent": float(v), "record": rec.get(k)})
    (HERE / "results").mkdir(exist_ok=True)
    json.dump(report, open(HERE / "results" / "audit_independent.json", "w"), indent=1)
    print(json.dumps({k: (v if k != "mismatch" else len(v)) for k, v in report.items()}, indent=1))


if __name__ == "__main__":
    main()
