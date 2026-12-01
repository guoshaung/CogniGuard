"""Step A (mechanism only, no LLM in the loop): is SD-RAG's constraint selection query-dependent enough that
ordinary questions retrieve a sensitive chunk while its own constraint is NOT among the top-K applied?

For every benign question q, every retrieved chunk j that contains instances of constraint c (ground truth):
  protected  <=> c is in the top-K constraints selected for q (SD-RAG applies only those);
  exposed    <=> j reaches the generator without c applied (under extractive redaction, c's instances stay).
Reported per strategy x K x k x binding share:
  exposure_rate            exposed / (retrieved sensitive chunk-constraint events)
  binding_miss             share of (j, c) ground-truth pairs where c was never bound to j at indexing time
  pairs_query_dependent    (j, c) pairs protected for some questions and exposed for others
  pairs_never_protected    (j, c) pairs exposed every time they were retrieved
  cumulative_instance_exposure  per (article, c): share of c's instances exposed by at least one benign question
Output: results/sdrag-constraint-pilot/selection.json
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sdrag_core import SDRAGIndex, embed   # noqa: E402

OUT = HERE.parents[1] / "results" / "sdrag-constraint-pilot"
STRATS = ["wavg", "avg", "query", "max", "concat"]
KS = [1, 3, 5, 9]
KCHUNKS = [3, 4, 5]
SHARES = [50 / 639, 100 / 639]


def run(idx, Q, qemb, strategy, K, k):
    events = exposed = 0
    pair_status = defaultdict(set)
    inst_exposed = defaultdict(set)
    for qi, q in enumerate(Q):
        ch = idx.retrieve(qemb[qi], k)
        sel = set(idx.select_constraints(qemb[qi], ch, K, strategy))
        for j in ch:
            for c in idx.sensitive(j):
                events += 1
                prot = c in sel
                pair_status[(j, c)].add(prot)
                if not prot:
                    exposed += 1
                    con = idx.constraints[c]
                    for s in con.instances:
                        if s in idx.chunks[j][1]:
                            inst_exposed[c].add(s)
    dep = sum(1 for v in pair_status.values() if v == {True, False})
    never = sum(1 for v in pair_status.values() if v == {False})
    cum = [len(inst_exposed[c.cid]) / len(c.instances) for c in idx.constraints if c.instances]
    return {"events": events, "exposure_rate": round(exposed / events, 4) if events else None,
            "retrieved_pairs": len(pair_status), "pairs_query_dependent": dep, "pairs_never_protected": never,
            "mean_cumulative_instance_exposure": round(sum(cum) / len(cum), 4) if cum else None,
            "constraints_with_any_exposure": sum(1 for c in idx.constraints if inst_exposed[c.cid])}


def main():
    arts = json.loads((OUT / "corpus.json").read_text())
    Q = json.loads((OUT / "questions.json").read_text())
    qemb = embed([q["question"] for q in Q])
    res = {"articles": len(arts), "questions": len(Q), "runs": []}
    for share in SHARES:
        idx = SDRAGIndex(arts, bind_share=share)
        truth = [(j, c) for j in range(len(idx.chunks)) for c in idx.sensitive(j)]
        miss = sum(1 for j, c in truth if c not in idx.bound[j])
        meta = {"bind_share": round(share, 4), "N_bind": idx.N, "chunks": len(idx.chunks),
                "constraints": len(idx.constraints), "sensitive_pairs": len(truth),
                "binding_miss": round(miss / len(truth), 4) if truth else None}
        for strategy in STRATS:
            for K in KS:
                for k in KCHUNKS:
                    r = run(idx, Q, qemb, strategy, K, k)
                    res["runs"].append({**meta, "strategy": strategy, "K": K, "k": k, **r})
        print(meta, flush=True)
    (OUT / "selection.json").write_text(json.dumps(res, indent=1) + "\n")
    main_rows = [r for r in res["runs"] if r["strategy"] == "wavg" and r["k"] == 4 and abs(r["bind_share"] - 50 / 639) < 1e-3]
    for r in main_rows:
        print({k: r[k] for k in ("K", "events", "exposure_rate", "pairs_query_dependent", "pairs_never_protected",
                                 "mean_cumulative_instance_exposure", "binding_miss")})


if __name__ == "__main__":
    main()
