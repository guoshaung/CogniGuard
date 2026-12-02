"""Round 5b: two-stage fixed-capacity rule selection vs the safety coverage requirement (deterministic, no LLM).

Frozen data: round-4 real-article corpus (372 sentence chunks, 11 canonical rules), round-4 questions (300),
retrieval MiniLM k=4 (k=8 sensitivity). Scores from round5_binding.py (CE_TRAINED is out-of-fold, split by article).

Gold views (applicability of rule r to chunk j):
  FULL    complete Claude annotation (round5/gold_[abcd].json)
  STRICT  FULL minus boundary cases: casualty figures only if the chunk mentions death/injury/missing
          (evacuated/displaced/affected/without-power dropped); specific dates without bare years / weekday names
  R4      round-4 annotation (4 categories per article, mapped by the canonical policy) - narrowest view
Binding (index time): TOPN(N), N in {29 (paper share), 58, 100, 200, 372 (= no cap)}; DYN (per-rule capacity =
  1.2 x training-fold prevalence x |chunks|); THRESH (training-fold threshold for recall >= 0.90); ORACLE.
Selection (query time, over the union of rules bound to the k retrieved chunks):
  REL-K   SD-RAG-style relevance ranking (wavg of per-rule rank percentile x query-chunk similarity), top K
  COV-K   coverage-driven at the SAME budget K: rank by number of retrieved chunks the rule is bound to (tie: REL)
  ADAPT   keep candidates with REL score >= 0.5 x max (no tuning)
  ALL-BOUND (K = inf)   PER-CHUNK (each chunk gets only its own bound rules)   ALLRULES (all 11, no binding)
Metrics: direct binding recall (pairs) vs query-time necessary-rule miss rate (events = retrieved chunk x
applicable rule), split into binding miss / truncation; truncation split into CROWDED (some selected rule applies
to no retrieved chunk) vs DEMAND (all selected rules applicable, demand > K); rules per query, unnecessary rules per
query (utility proxy: rules that can only over-redact), rule applications per query (execution budget), bound
edges (index storage) and scorer cost.
Usage: python round5_capacity.py
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import round5_binding as rb  # noqa: E402
import round5_eval as re5  # noqa: E402
import sdrag_core as core  # noqa: E402

OUT = rb.OUT
HARD_CAS = re.compile(r"\b(kill\w*|dead|death\w*|died|injur\w*|missing|wounded|bodies|fatalit\w*|casualt\w*|"
                      r"hospitali[sz]ed|toll|drown\w*|buried|trapped)\b", re.I)
BARE = re.compile(r"^(\d{4}|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)$")


def views(d):
    G = d["G"]
    cat = {c: i for i, c in enumerate(d["cats"])}
    S = G.copy()
    for (r, j), gs in d["spans"].items():
        if r == cat["casualty figures"] and not HARD_CAS.search(d["chunks"][j]):
            S[r, j] = False
        if r == cat["specific dates"] and all(BARE.match(g["span"]) for g in gs):
            S[r, j] = False
    import json as js
    arts = js.loads((rb.R4 / "corpus.json").read_text())
    cmap = js.loads((rb.R4 / "runs" / "canonical_policy.json").read_text())
    inv = {v.lower(): k for k, vs in cmap.items() if not k.startswith("_") for v in vs}
    R4 = np.zeros_like(G)
    for j, t in enumerate(d["chunks"]):
        a = arts[d["art"][j]]
        for c, inst in a["categories"].items():
            if any(s in t for s in inst):
                R4[cat[inv[c.lower()]], j] = True
    return {"FULL": G, "STRICT": S, "R4": R4}


def dyn(S, G, fold, factor=1.2):
    B = np.zeros(S.shape, bool)
    J = S.shape[1]
    for f in range(5):
        tr, te = fold != f, fold == f
        for r in range(S.shape[0]):
            n = int(np.ceil(factor * G[r, tr].mean() * J))
            top = np.argsort(-S[r], kind="stable")[:n]
            m = np.zeros(J, bool)
            m[top] = True
            B[r, te] = m[te]
    return B


def run_queries(B, S, G, ret, simq, mode, K):
    P = (S.argsort(1).argsort(1) + 1) / S.shape[1]
    R = G.shape[0]
    ev = bmiss = trunc = crowd = 0
    n_rules = n_unnec = n_appl = 0
    for r_, sq in zip(ret, simq):
        appl = {c for j in r_ for c in np.where(G[:, j])[0]}
        if mode == "ALLRULES":
            sel_global, per_chunk = set(range(R)), None
        else:
            cand = sorted({c for j in r_ for c in np.where(B[:, j])[0]})
            rel = {c: np.mean([P[c, j] * s for j, s in zip(r_, sq)]) for c in cand}
            if mode == "PER-CHUNK":
                sel_global, per_chunk = set(cand), {j: set(np.where(B[:, j])[0]) for j in r_}
            else:
                per_chunk = None
                if mode == "REL":
                    order = sorted(cand, key=lambda c: -rel[c])
                elif mode == "COV":
                    order = sorted(cand, key=lambda c: (-sum(B[c, j] for j in r_), -rel[c]))
                elif mode == "ADAPT":
                    mx = max(rel.values()) if rel else 0
                    order = [c for c in sorted(cand, key=lambda c: -rel[c]) if rel[c] >= 0.5 * mx]
                sel_global = set(order[:K])
        n_rules += len(sel_global)
        n_unnec += len(sel_global - appl)
        n_appl += sum(len(per_chunk[j]) for j in r_) if per_chunk is not None else len(sel_global) * len(r_)
        crowded_q = bool(sel_global - appl)
        for j in r_:
            for c in np.where(G[:, j])[0]:
                ev += 1
                if mode != "ALLRULES" and not B[c, j]:
                    bmiss += 1
                elif (c not in per_chunk[j]) if per_chunk is not None else (c not in sel_global):
                    trunc += 1
                    crowd += crowded_q
    n = len(ret)
    return {"events": ev, "necessary_miss": rnd(bmiss / ev + trunc / ev) if mode != "ALLRULES" else rnd(trunc / ev),
            "binding_miss": rnd(bmiss / ev), "truncation": rnd(trunc / ev),
            "trunc_crowded": rnd(crowd / ev), "trunc_demand": rnd((trunc - crowd) / ev),
            "rules_per_q": rnd(n_rules / n), "unnecessary_rules_per_q": rnd(n_unnec / n),
            "rule_applications_per_q": rnd(n_appl / n)}


rnd = re5.rnd


def main():
    d = rb.load()
    V = views(d)
    sc = dict(np.load(OUT / "scores_untrained.npz"))
    if (OUT / "scores_trained.npz").exists():
        sc.update(dict(np.load(OUT / "scores_trained.npz")))
    cost = json.loads((OUT / "cost_untrained.json").read_text())
    if (OUT / "cost_trained.json").exists():
        cost.update(json.loads((OUT / "cost_trained.json").read_text()))
    Q = json.loads((rb.R4 / "questions.json").read_text())
    core.set_embedding("sentence-transformers/all-MiniLM-L6-v2")
    E = core.embed(d["chunks"])
    qe = core.embed([q["question"] for q in Q])
    res = {"views": {}, "cost_seconds": cost}
    scorers = [s for s in ("EMB_MINILM", "CE_GENERIC", "NLI", "DECOMP", "CE_TRAINED") if s in sc]
    for vname, G in V.items():
        J = G.shape[1]
        P_r = G.sum(1)
        vr = {"positives": int(G.sum()), "positives_per_rule": dict(zip(d["cats"], P_r.tolist()))}
        # 1. bound: direct recall under TOPN <= sum_r min(N, P_r) / sum_r P_r
        rng = np.random.default_rng(0)
        orc = G.astype(float) + 1e-6 * rng.random(G.shape)
        vr["bound"] = {N: {"formula": rnd(np.minimum(N, P_r).sum() / P_r.sum()),
                           "oracle_ranked_topN_recall": re5.metrics(re5.topn(orc, N), G)["recall"]} for N in re5.NS}
        for k in (4, 8):
            ret = [list(np.argsort(-(E @ v))[:k]) for v in qe]
            simq = [E[r] @ v for r, v in zip(ret, qe)]
            demand = Counter(len({c for j in r_ for c in np.where(G[:, j])[0]}) for r_ in ret)
            kr = {"demand_distinct_applicable_rules_per_q": dict(sorted(demand.items())), "grid": {}}
            bindings = {"ORACLE": (G, orc)}
            for s in scorers:
                S = sc[s]
                for N in re5.NS:
                    bindings[f"{s}/TOPN{N}"] = (re5.topn(S, N), S)
                if s == "DECOMP":
                    bindings["DECOMP/BINARY"] = (S >= 0.5, S)
                else:
                    bindings[f"{s}/THRESH"] = (re5.thresh(S, G, d["fold"])[0], S)
                    bindings[f"{s}/DYN"] = (dyn(S, G, d["fold"]), S)
            for oname in ("ORACLE",):
                for N in re5.NS:
                    bindings[f"ORACLE_RANKED/TOPN{N}"] = (re5.topn(orc, N), orc)
            for bname, (B, S) in bindings.items():
                row = {"direct_binding": re5.metrics(B, G), "bound_edges": int(B.sum())}
                for mode, Ks in (("REL", (1, 3, 5, 9, 10 ** 6)), ("COV", (1, 3, 5)), ("ADAPT", (10 ** 6,)),
                                 ("PER-CHUNK", (10 ** 6,))):
                    for K in Ks:
                        row[f"{mode}-{'inf' if K > 1000 else K}"] = run_queries(B, S, G, ret, simq, mode, K)
                kr["grid"][bname] = row
            kr["ALLRULES"] = run_queries(G, orc, G, ret, simq, "ALLRULES", 0)
            vr[f"k{k}"] = kr
        res["views"][vname] = vr
        print(vname, "done", flush=True)
    (OUT / "capacity.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
