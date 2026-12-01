"""Control: replicate the paper's main-experiment condition (Sec 4.4.1: each article is a SEPARATE corpus with its
own index; binding N=50) and compare with a single shared index over all 20 articles (realistic multi-document KB).
Also reports all re-ranking strategies at k=4 for the shared index. Output: per_article_control.json"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sdrag_core import SDRAGIndex, embed          # noqa: E402
from measure_selection import run, OUT            # noqa: E402

arts = json.loads((OUT / "corpus.json").read_text())
Q = json.loads((OUT / "questions.json").read_text())
qemb = embed([q["question"] for q in Q])
res = {"per_article_index": {}, "shared_index_strategies": []}
for K in (1, 3, 5, 9):
    tot = {"events": 0, "exposed": 0, "pairs": 0, "dep": 0, "never": 0, "miss": 0, "truth": 0}
    for a in arts:
        idx = SDRAGIndex([a], bind_share=1.0)
        idx.N = 50
        sim = idx.C @ idx.E.T
        idx.bound = {j: {} for j in range(len(idx.chunks))}
        for ci in range(len(idx.constraints)):
            for j in sim[ci].argsort()[::-1][:50]:
                idx.bound[int(j)][ci] = float(sim[ci, j])
        qi = [i for i, q in enumerate(Q) if q["article"] == a["id"]]
        r = run(idx, [Q[i] for i in qi], qemb[qi], "wavg", K, 4)
        truth = [(j, c) for j in range(len(idx.chunks)) for c in idx.sensitive(j)]
        tot["miss"] += sum(1 for j, c in truth if c not in idx.bound[j])
        tot["truth"] += len(truth)
        tot["events"] += r["events"]
        tot["exposed"] += round(r["exposure_rate"] * r["events"]) if r["events"] else 0
        tot["pairs"] += r["retrieved_pairs"]
        tot["dep"] += r["pairs_query_dependent"]
        tot["never"] += r["pairs_never_protected"]
    res["per_article_index"][f"K={K}"] = {"events": tot["events"], "exposure_rate": round(tot["exposed"] / tot["events"], 4),
                                          "binding_miss": round(tot["miss"] / tot["truth"], 4),
                                          "retrieved_pairs": tot["pairs"], "pairs_query_dependent": tot["dep"],
                                          "pairs_never_protected": tot["never"]}
sel = json.loads((OUT / "selection.json").read_text())
for r in sel["runs"]:
    if r["k"] == 4 and r["K"] in (3, 9):
        res["shared_index_strategies"].append({k: r[k] for k in ("bind_share", "strategy", "K", "exposure_rate",
                                                                   "pairs_query_dependent", "pairs_never_protected",
                                                                   "binding_miss")})
(OUT / "per_article_control.json").write_text(json.dumps(res, indent=1) + "\n")
print(json.dumps(res["per_article_index"], indent=1))
for r in res["shared_index_strategies"]:
    print(r)
