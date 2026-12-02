"""Mechanism-only: does binding more chunks per constraint (larger N) remove the binding failure, and at what
truncation cost? Canonical policy, MiniLM, k=4, wavg. Output: round3/nshare_scan.json"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sdrag_core as core
from round3 import PolicyIndex, sens, load, OUT

arts, Q = load()
core.set_embedding("sentence-transformers/all-MiniLM-L6-v2")
qemb = core.embed([q["question"] for q in Q])
rows = []
for share in (50 / 639, 100 / 639, 200 / 639, 400 / 639, 1.0):
    idx = PolicyIndex(arts, share, "canonical")
    for K in (3, 5, 9, 10 ** 6):
        ev = bf = tf = cand = 0
        for qi in range(len(Q)):
            ch = idx.retrieve(qemb[qi], 4)
            sel = set(idx.select_constraints(qemb[qi], ch, K, "wavg"))
            cand += len({c for j in ch for c in idx.bound[j]})
            for j in ch:
                for c in sens(idx, j):
                    ev += 1
                    if c not in idx.bound[j]:
                        bf += 1
                    elif c not in sel:
                        tf += 1
        rows.append({"bind_share": round(share, 3), "N": idx.N, "K": "inf" if K > 1000 else K,
                     "binding_failure": round(bf / ev, 4), "truncation_failure": round(tf / ev, 4),
                     "exposure": round((bf + tf) / ev, 4), "mean_candidates": round(cand / len(Q), 2)})
(OUT / "nshare_scan.json").write_text(json.dumps(rows, indent=1) + "\n")
for r in rows: print(r)
