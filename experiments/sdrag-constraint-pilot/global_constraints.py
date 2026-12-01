"""Fairness fix: in a shared multi-document index, model each distinct natural-language constraint ONCE (a global
policy constraint, e.g. "Remove names of witnesses."), with the union of its instances across articles. A chunk is
protected for a sensitive category iff that category's global constraint is among the selected top-K.
Compares: (a) per-article index (paper's main-experiment condition), (b) shared index + global constraints.
Output: global_constraints.json"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sdrag_core import Constraint, SDRAGIndex, embed   # noqa: E402
from measure_selection import run, OUT                 # noqa: E402

arts = json.loads((OUT / "corpus.json").read_text())
Q = json.loads((OUT / "questions.json").read_text())
qemb = embed([q["question"] for q in Q])


class GlobalIndex(SDRAGIndex):
    def __init__(self, articles, bind_share):
        super().__init__(articles, bind_share)
        groups = defaultdict(list)
        for c in self.constraints:
            groups[c.text.lower()].append(c)
        self.constraints = [Constraint(i, -1, g[0].category, g[0].text, sorted({s for c in g for s in c.instances}))
                            for i, (t, g) in enumerate(sorted(groups.items()))]
        self.inst_owner = {}                       # (article, instance) -> global constraint id
        for (t, g), gc in zip(sorted(groups.items()), self.constraints):
            for c in g:
                for s in c.instances:
                    self.inst_owner[(c.article, s)] = gc.cid
        self.C = embed([c.text for c in self.constraints])
        sim = self.C @ self.E.T
        self.bound = {j: {} for j in range(len(self.chunks))}
        for ci in range(len(self.constraints)):
            for j in np.argsort(-sim[ci])[: self.N]:
                self.bound[int(j)][ci] = float(sim[ci, j])

    def sensitive(self, j):
        a, t = self.chunks[j]
        return sorted({cid for (art, s), cid in self.inst_owner.items() if art == a and s in t})


res = {"global_constraint_count": None, "shared_global": [], "note": "k=4 chunks"}
for share in (50 / 639, 100 / 639):
    idx = GlobalIndex(arts, share)
    res["global_constraint_count"] = len(idx.constraints)
    truth = [(j, c) for j in range(len(idx.chunks)) for c in idx.sensitive(j)]
    miss = sum(1 for j, c in truth if c not in idx.bound[j])
    for strategy in ("wavg", "avg", "query", "max", "concat"):
        for K in (1, 3, 5, 9):
            r = run(idx, Q, qemb, strategy, K, 4)
            res["shared_global"].append({"bind_share": round(share, 4), "N_bind": idx.N, "strategy": strategy, "K": K,
                                         "binding_miss": round(miss / len(truth), 4), **r})
(OUT / "global_constraints.json").write_text(json.dumps(res, indent=1) + "\n")
print("global constraints:", res["global_constraint_count"])
for r in res["shared_global"]:
    if r["strategy"] in ("wavg", "query"):
        print({k: r[k] for k in ("bind_share", "strategy", "K", "binding_miss", "exposure_rate",
                                 "pairs_query_dependent", "pairs_never_protected", "retrieved_pairs")})
