"""Round 5 evaluation of binding scorers (see round5_binding.py). Deterministic, no LLM.

Calibration rule fixed in advance: THRESH = for each test fold, the highest global score threshold reaching
recall >= 0.90 on the 4 TRAINING folds (articles disjoint from the test fold). TOPN uses the shared 372-chunk index.
Usage: python round5_eval.py
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import round5_binding as rb  # noqa: E402
import sdrag_core as core  # noqa: E402

OUT = rb.OUT
NS = [29, 58, 100, 200, 372]
TARGET = 0.90


def auc(s, y):
    y = y.astype(bool)
    if y.all() or (~y).all():
        return None
    r = s.argsort().argsort().astype(float) + 1
    # average ranks for ties
    order = np.argsort(s)
    ss = s[order]
    i = 0
    while i < len(ss):
        k = i
        while k + 1 < len(ss) and ss[k + 1] == ss[i]:
            k += 1
        r[order[i:k + 1]] = (i + k) / 2 + 1
        i = k + 1
    n1, n0 = y.sum(), (~y).sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def metrics(B, G, mask=None):
    m = np.ones_like(G) if mask is None else mask
    tp = int((B & G & m).sum())
    fp = int((B & ~G & m).sum())
    fn = int((~B & G & m).sum())
    neg = int((~G & m).sum())
    rec = tp / (tp + fn) if tp + fn else None
    prec = tp / (tp + fp) if tp + fp else None
    f1 = 2 * rec * prec / (rec + prec) if rec and prec else 0.0
    return {"recall": rnd(rec), "precision": rnd(prec), "f1": rnd(f1), "miss_rate": rnd(1 - rec if rec is not None else None),
            "false_binding_rate": rnd(fp / neg if neg else None), "bound_pairs": int((B & m).sum()), "tp": tp, "fp": fp, "fn": fn}


def rnd(x):
    return None if x is None else round(float(x), 4)


def topn(S, N):
    B = np.zeros(S.shape, bool)
    for r in range(S.shape[0]):
        B[r, np.argsort(-S[r], kind="stable")[:N]] = True
    return B


def thresh(S, G, fold):
    B = np.zeros(S.shape, bool)
    ts = {}
    for f in range(5):
        tr, te = fold != f, fold == f
        pos = np.sort(S[:, tr][G[:, tr]])[::-1]
        t = pos[int(np.ceil(TARGET * len(pos))) - 1]
        ts[f] = float(t)
        B[:, te] = S[:, te] >= t
    return B, ts


def inherit(B, art):
    out = B.copy()
    for a in np.unique(art):
        cols = art == a
        out[:, cols] |= B[:, cols].any(1, keepdims=True)
    return out


def main():
    d = rb.load()
    G, fold, art = d["G"], d["fold"], d["art"]
    sc = dict(np.load(OUT / "scores_untrained.npz"))
    tr_path = OUT / "scores_trained.npz"
    if tr_path.exists():
        sc.update(dict(np.load(tr_path)))
    cost = json.loads((OUT / "cost_untrained.json").read_text())
    if (OUT / "cost_trained.json").exists():
        cost.update(json.loads((OUT / "cost_trained.json").read_text()))
    rng = np.random.default_rng(0)
    sc["ORACLE_RANKED"] = G.astype(float) + 1e-6 * rng.random(G.shape)     # perfect scorer, for capacity analysis
    res = {"gold": {"pairs": int(G.sum()), "chunks": G.shape[1], "rules": d["rules"],
                    "positives_per_rule": G.sum(1).tolist(), "ctx_only_pairs": int(d["ctx_only"].sum()),
                    "paper_N_for_this_index": round(50 / 639 * G.shape[1])},
           "scorers": {}}
    for name, S in sc.items():
        row = {"auc_pooled": rnd(auc(S.ravel(), G.ravel())),
               "auc_macro_rules": rnd(np.mean([a for r in range(G.shape[0]) if (a := auc(S[r], G[r])) is not None])),
               "auc_per_rule": [rnd(auc(S[r], G[r])) for r in range(G.shape[0])],
               "cost_seconds": cost.get(name), "topn": {}}
        for N in NS:
            row["topn"][N] = metrics(topn(S, N), G)
        if name != "ORACLE_RANKED":
            if name == "DECOMP":
                B, ts = S >= 0.5, "binary"
            else:
                B, ts = thresh(S, G, fold)
            row["thresh"] = {**metrics(B, G), "thresholds": ts,
                             "ctx_only": metrics(B, G, d["ctx_only"]), "chunk_local": metrics(B, G, ~d["ctx_only"])}
            row["inherit"] = metrics(inherit(B, art), G)
            row["_B"] = B
        res["scorers"][name] = row
    # capacity: best achievable recall under TOPN with a perfect scorer
    res["capacity"] = {N: {"max_recall_any_scorer": res["scorers"]["ORACLE_RANKED"]["topn"][N]["recall"],
                           "rules_exceeding_N": [d["cats"][r] for r in range(G.shape[0]) if G[r].sum() > N]} for N in NS}
    # query-time Top-K ablation (round-4 questions, MiniLM retrieval k=4)
    Q = json.loads((rb.R4 / "questions.json").read_text())
    core.set_embedding("sentence-transformers/all-MiniLM-L6-v2")
    E = core.embed(d["chunks"])
    qe = core.embed([q["question"] for q in Q])
    ret = [list(np.argsort(-(E @ v))[:4]) for v in qe]
    simq = [E[r] @ v for r, v in zip(ret, qe)]
    topk = {}
    variants = {"EMB_MINILM/TOPN29": ("EMB_MINILM", topn(sc["EMB_MINILM"], 29)),
                "EMB_MINILM/THRESH": ("EMB_MINILM", res["scorers"]["EMB_MINILM"]["_B"]),
                "CE_GENERIC/TOPN29": ("CE_GENERIC", topn(sc["CE_GENERIC"], 29)),
                "CE_GENERIC/THRESH": ("CE_GENERIC", res["scorers"]["CE_GENERIC"]["_B"]),
                "DECOMP": ("DECOMP", res["scorers"]["DECOMP"]["_B"]),
                "ORACLE": ("ORACLE_RANKED", G)}
    if "CE_TRAINED" in sc:
        variants["CE_TRAINED/TOPN29"] = ("CE_TRAINED", topn(sc["CE_TRAINED"], 29))
        variants["CE_TRAINED/THRESH"] = ("CE_TRAINED", res["scorers"]["CE_TRAINED"]["_B"])
    for vname, (sname, B) in variants.items():
        S = sc[sname]
        P = (S.argsort(1).argsort(1) + 1) / S.shape[1]            # per-rule rank percentile, comparable across scorers
        topk[vname] = {}
        for K in (1, 3, 5, 9, 10 ** 6):
            ev = bmiss = trunc = 0
            for r, sq in zip(ret, simq):
                cand = sorted({c for j in r for c in np.where(B[:, j])[0]})
                if cand:
                    w = np.array([np.mean([P[c, j] * s for j, s in zip(r, sq)]) for c in cand])   # wavg analogue
                    sel = {cand[i] for i in np.argsort(-w)[:K]}
                else:
                    sel = set()
                for j in r:
                    for c in np.where(G[:, j])[0]:
                        ev += 1
                        if not B[c, j]:
                            bmiss += 1
                        elif c not in sel:
                            trunc += 1
            topk[vname]["inf" if K > 1000 else K] = {"events": ev, "binding_miss": rnd(bmiss / ev),
                                                      "truncation": rnd(trunc / ev), "exposure": rnd((bmiss + trunc) / ev)}
    res["query_time_topk"] = topk
    # failure samples (hypothesis A) for EMB_MINILM and CE_GENERIC: high-score negatives / low-score positives
    samples = {}
    for name in ("EMB_MINILM", "CE_GENERIC"):
        S = sc[name]
        samples[name] = {}
        for r in range(G.shape[0]):
            if G[r].sum() < 15:
                continue
            o = np.argsort(-S[r])
            negs = [int(j) for j in o if not G[r, j]][:3]
            ranks = {int(j): i for i, j in enumerate(o)}
            poss = sorted([int(j) for j in np.where(G[r])[0]], key=lambda j: -ranks[j])[:3]
            samples[name][d["cats"][r]] = {
                "top_scored_NOT_applicable": [{"rank": ranks[j] + 1, "chunk": d["chunks"][j]} for j in negs],
                "lowest_ranked_applicable": [{"rank": ranks[j] + 1, "chunk": d["chunks"][j],
                                              "spans": [g["span"] for g in d["spans"][(r, j)]]} for j in poss]}
    for name in res["scorers"]:
        res["scorers"][name].pop("_B", None)
    (OUT / "eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    (OUT / "failure_samples.json").write_text(json.dumps(samples, indent=1, ensure_ascii=False) + "\n")
    print("ok")


if __name__ == "__main__":
    main()
