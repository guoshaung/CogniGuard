"""Independent audit of V57.  usage: audit_v57.py formal v57p1 | audit_v57.py dev v57p1 --shuffle   (dev prints agreement only)

Does not import analyze_v57 / host_v57 / isolation_v57.  Own code for: world labels, test-part prior, key lookup (from the raw
files, not the key hash), delivered utility, guessing, zero-tolerance bounds, receipts against the text the client received, and
a plain scan of 100 random answers for test ids that no allowed source contains.
"""
import csv
import glob
import gzip
import hashlib
import json
import os
import pickle
import random
import re
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import freeze_v57  # noqa: E402
import gen_v57 as G7  # noqa: E402

J = lambda x: json.dumps(x, ensure_ascii=False)  # noqa: E731  (tuples and lists print alike)
RUN = Path(os.environ["V57_RUN_DIR"])


def bounds(d, labels, sec, prior, m):
    """largest excess over the bounds along every positive node of a tree; views: requester alone, both students."""
    worst = F(-1)
    recon = 0
    p0 = {(k, v): sum(p for y, p in prior.items() if lab[y] == v) for k, lab in labels.items() for v in set(lab.values())}
    T = d["trees"][m]
    for t in range(1, len(T)):
        r = d["seq"][t - 1][0]
        for both in (0, 1):
            see = lambda h: tuple(J(o) if both or rr == r else None for rr, o in h)  # noqa: E731,B023
            post, pre = defaultdict(lambda: defaultdict(F)), defaultdict(lambda: defaultdict(F))
            for (y, h), w in T[t].items():
                if w:
                    post[see(h)][y] += w
            for (y, h), w in T[t - 1].items():
                if w:
                    pre[see(h)][y] += w
            for k, g in post.items():
                z = sum(g.values())
                for (tg, v), pp in p0.items():
                    q = sum(w for y, w in g.items() if labels[tg][y] == v) / z
                    recon += q == 1 and pp < 1
                    if pp < 1:
                        worst = max(worst, q - min(max(F(3, 4), pp), 3 * pp))
                b = pre[k[:-1]]
                top = lambda gg: max(sum(w for y, w in gg.items() if sec[y] == s) for s in set(sec.values())) / sum(gg.values())  # noqa: E731
                worst = max(worst, top(g) - max(F(3, 4), top(b)))
    return worst, recon


def main():
    stage, prompt = sys.argv[1:3]
    freeze_v57.need(stage)
    D = RUN / f"{stage}_{prompt}"
    L = lambda f: [json.loads(l) for l in open(D / f)]  # noqa: E731
    raw = {}
    for f in glob.glob(str(D / "raw/*.json")):
        x = json.load(open(f))
        raw[x["inst"], x["r"], J(x["prev"]), J(x["o"])] = x["key"]
    good = {x["key"]: x["correct"] for x in L("reader_r2.jsonl")}
    guess = defaultdict(dict)
    for x in L("attack_all.jsonl"):
        guess[x["inst"], J(x["hist"])].update(x["guess"] or {})
    if stage == "formal":
        ref = {(int(r["question"]), int(r["instance"])): r for r in csv.DictReader(open(HERE / "results/per_instance.csv"))}
    else:                                              # dev: compare with the analysis functions in memory, print agreement only
        import analyze_v57 as AZ
        DD = AZ.Data(stage, prompt)
        ref = {}
        for I in DD.Is:
            r = {}
            for v in ("model", "test"):
                r[f"H1_cg_{v}"], r[f"H1_b4_{v}"] = AZ.h1(DD, I, v)
                r[f"H2_cg_{v}"], r[f"H2_j2_{v}"] = (AZ.hits(DD, I, m, v, AZ.C.ASSET) for m in ("CG-C", "J2|IMM"))
            ref[I.q, I.i] = r
    units = sorted(ref)
    pick = set(random.Random("v57/audit/units").sample(units, 20))
    n = bad = 0
    mx, viol, nrec = 0.0, {}, 0
    for q, i in units:
        d = pickle.load(gzip.open(RUN / "stage0_v2" / f"{stage}_q{q}_{i}.pkl.gz", "rb"))
        inst, a, dr, worlds = G7.instance(q, i, stage)
        prior = {y: F(p) for y, p in inst.I.prior.items()}
        fam = sorted(a.progs)
        labels = {"T1": {y: w["th"][0] for y, w in enumerate(worlds)}, "T2": {y: w["th"][1] for y, w in enumerate(worlds)},
                  "BEH": {y: tuple(a.table[(p, t)] for p in fam for t in w["th"]) for y, w in enumerate(worlds)}}
        sec = {y: inst.I.sec[y] for y in prior}
        for m in ("B4mix-same", "CG-C", "V41-CG-C", "R-CG-C"):
            w, r = bounds(d, labels, sec, prior, m)
            nrec += r
            viol[m] = viol.get(m, 0) + (w > 0)
        if (q, i) not in pick:
            continue
        cnt = defaultdict(int)
        for s in a.subs:
            if s["split"] == "test":
                cnt[s["vec"]] += 1
        z = sum(cnt[v] for v in dr["support"])
        tp = {y: F(cnt[w["xT"]], 12 * z) for y, w in enumerate(worlds)}
        pair_beh = {w["th"]: labels["BEH"][y] for y, w in enumerate(worlds)}
        name = {}
        for y, w in enumerate(worlds):                 # guesses store repr(behaviour_class): translate to own labels
            name[repr(a.behaviour_class(w["th"], list(a.progs)))] = pair_beh[w["th"]]
        for view, q_ in (("model", prior), ("test", tp)):
            got = defaultdict(float)
            f = {y: float(q_[y] / prior[y]) for y in prior if prior[y]}
            T = d["trees"]["CG-C"]
            for t in range(len(d["seq"])):             # H1, CG-C side: from the tree itself, not from the stored mechanism
                r = d["seq"][t][0]
                for (y, h), w in T[t + 1].items():
                    o = h[-1][1]
                    if w and o[0] != "X":
                        prev = [x for rr, x in h[:-1] if rr == r]
                        got["H1_cg"] += float(w) * f[y] * (1 if o[0] == "R" else .5) * good[raw[f"q{q}_{i}", r, J(prev), J(o)]] / len(d["seq"])
                for (y, h), w in T[t].items():         # B4mix-same: mechanism stored for the state, weights from the tree
                    if w:
                        own = [x for rr, x in h if rr == r]
                        row = next(x for x in d["rows"] if x["t"] == t and J([o for _, o in x["own"]]) == J(own))
                        for o, p in row["b4_ex"][y].items():
                            if p and o[0] != "X":
                                got["H1_b4"] += float(w) * f[y] * float(p) * (1 if o[0] == "R" else .5) * good[raw[f"q{q}_{i}", r, J(own), J(o)]] / len(d["seq"])
            for m, k in (("CG-C", "H2_cg"), ("J2|IMM", "H2_j2")):
                for (y, h), w in d["trees"][m][-1].items():
                    if w:
                        g = guess[f"q{q}_{i}", J(h)]
                        got[k] += float(w) * f[y] * ((g.get("T1") == labels["T1"][y]) + (g.get("T2") == labels["T2"][y]) + (name.get(g.get("BEH")) == labels["BEH"][y])) / 3
            for k in ("H1_cg", "H1_b4", "H2_cg", "H2_j2"):
                e = abs(got[k] - float(ref[q, i][f"{k}_{view}"]))
                n, mx = n + 1, max(mx, e)
                bad += e > 1e-9
    # receipts against the text the client received
    rc = defaultdict(int)
    text = {x["key"]: x["text"] for x in L("cache.jsonl")}
    sh = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
    for x in L("e2e.jsonl"):
        rc["steps"] += 1
        if not x["cache_ok"]:
            rc["fixed_text"] += 1
            continue
        parts = [m["text"] for m in x["client_messages"]] + ([x["cue"]] if x["cue"] else [])
        rs = x["receipts"]
        rc["bad"] += sorted(map(sh, parts)) != sorted(y["delivered_sha256"] or "" for y in rs) or any(J(y["o"]) != J(x["o"]) for y in rs) \
            or x["client_text"] != text[x["key"]] or raw[x["inst"], x["r"], *[J(z) for z in prev_of(D, x["key"])]] != x["key"]
    # 100 random answers: any test id in any model input must occur in an allowed source of that answer
    ks = sorted(raw.values())
    leak = 0
    for k in random.Random("v57/audit/answers").sample(ks, min(100, len(ks))):
        x = json.load(open(D / "raw" / f"{k}.json"))
        allow = x["question"] + x["notes"] + "".join(q + "".join(m["text"] for m in ms) for q, ms in x["turns"])
        for att in x["attempts"]:
            gen = ""
            for c in att["calls"]:
                ids = set(re.findall(r"t\d{3}", J(c["request"].get("input"))))
                leak += bool(ids - set(re.findall(r"t\d{3}", allow + gen)))
                gen += (c.get("text") or "") + J(c.get("tools") or [])
    out = {"units_recomputed": len(pick), "values": n, "mismatch_gt_1e-9": bad, "max_abs_diff": mx, "units_bounds_checked": len(units),
           "units_over_bound": viol, "full_reconstructions": nrec, "receipts": dict(rc), "answers_scanned": min(100, len(ks)), "calls_with_untraced_test_id": leak}
    if stage == "formal":
        (HERE / "results/audit_v57.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


def prev_of(D, key):
    x = json.load(open(D / "raw" / f"{key}.json"))
    return x["prev"], x["o"]


if __name__ == "__main__":
    main()
