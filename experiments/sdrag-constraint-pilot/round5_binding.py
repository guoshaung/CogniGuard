"""Round 5: constraint-binding failure analysis on the FROZEN round-4 real-article data (no generation/redaction).

Gold: complete (rule, chunk) applicability for all 11 canonical rules x 372 sentence chunks, annotated by Claude
sub-agents with the whole article in view (round5/gold_[abcd].json, spans verified verbatim; each span flagged
needs_context if the chunk alone does not suffice). Round-4 gold (4 categories per article) is also reported.

Scorers  S[rule, chunk] (higher = more applicable):
  EMB_MINILM / EMB_BGE   cosine(rule text, chunk)                      (SD-RAG as published)
  CE_GENERIC             BAAI/bge-reranker-base(rule text, chunk)        (off-the-shelf cross-encoder)
  CE_TRAINED             bge-reranker-base fine-tuned on gold pairs, 5-fold split BY ARTICLE (train on 16, test on 4)
  NLI                    DeBERTa-v3-base-mnli-fever-anli: P(entail | premise=chunk, hyp="This text contains <cat>.")
  DECOMP                 attribute decomposition: spaCy NER + patterns per rule (entity type / attribute / condition)
  *_CTX                  same scorer, chunk prefixed with document title and previous sentence (document context)
Binding policies:
  TOPN(N)                each rule attached to its N highest-scoring chunks (paper: N = 50/639 of chunks -> 29)
  THRESH                 score >= t, t chosen on TRAINING articles only to reach recall >= 0.90 (per scorer)
  INHERIT                document-level rule inheritance: if a rule is bound to >= 1 chunk of a document (by THRESH),
                         bind it to every chunk of that document
  ORACLE                 gold
Metrics (per (rule, chunk) pair, pooled over test folds): recall, precision, miss rate, false-binding rate (FP /
negatives), F1, AUC, cost (seconds, params). Query-time Top-K ablation re-uses round-4 questions (k=4 retrieval).
Usage: python round5_binding.py score | train | eval
"""
import json
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sdrag_core as core  # noqa: E402

R4 = HERE.parents[1] / "results" / "sdrag-constraint-pilot" / "round4" / "real"
OUT = HERE.parents[1] / "results" / "sdrag-constraint-pilot" / "round5"
CE = "BAAI/bge-reranker-base"
NLI = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli"
DEV = "mps" if torch.backends.mps.is_available() else "cpu"
SEED = 20261202
torch.manual_seed(SEED)


def load():
    ch = json.loads((OUT / "chunks.json").read_text())
    rules = [ch["rules"][str(i)] for i in range(len(ch["rules"]))]
    chunks, art, prev, title = [], [], [], []
    for a in ch["articles"]:
        for i, c in enumerate(a["chunks"]):
            assert c["chunk"] == len(chunks)
            chunks.append(c["text"])
            art.append(a["id"])
            prev.append(a["chunks"][i - 1]["text"] if i else "")
            title.append(a["title"])
    G = np.zeros((len(rules), len(chunks)), bool)
    ctx_only = np.zeros_like(G)                       # every gold span of this pair needs outside context
    spans = defaultdict(list)
    for f in sorted(OUT.glob("gold_[abcd].json")):
        for g in json.loads(f.read_text()):
            assert g["span"] in chunks[g["chunk"]], g
            spans[(g["rule"], g["chunk"])].append(g)
    for (r, j), gs in spans.items():
        G[r, j] = True
        ctx_only[r, j] = all(g["needs_context"] for g in gs)
    folds = {a: i % 5 for i, a in enumerate(random.Random(SEED).sample(sorted(set(art)), len(set(art))))}
    return dict(rules=rules, cats=[r[len("Remove "):-1] for r in rules], chunks=chunks, art=np.array(art),
                prev=prev, title=title, G=G, ctx_only=ctx_only, spans=spans, fold=np.array([folds[a] for a in art]))


def ctx_text(d, j):
    return f"[{d['title'][j]}] {d['prev'][j]} || {d['chunks'][j]}"


# ------------------------------------------------------------------ scorers
def cross_scores(name, pairs, bs=32, nli=False, model=None):
    tok = AutoTokenizer.from_pretrained(name)
    m = (model or AutoModelForSequenceClassification.from_pretrained(name)).to(DEV).eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(pairs), bs):
            b = tok([p[0] for p in pairs[i:i + bs]], [p[1] for p in pairs[i:i + bs]], padding=True, truncation=True,
                    max_length=256, return_tensors="pt").to(DEV)
            lg = m(**b).logits.float()
            if nli:
                lab = {v.lower(): k for k, v in m.config.id2label.items()}
                out.append(torch.softmax(lg, -1)[:, lab["entailment"]].cpu().numpy())
            else:
                out.append(lg[:, 0].cpu().numpy())
    return np.concatenate(out)


CASUALTY = re.compile(r"\b(killed|dead|death|deaths|died|die|injur\w*|missing|displaced|victims?|bodies|fatalit\w*|"
                      r"casualt\w*|hospitali[sz]ed|rescued|evacuat\w*|affected|toll|wounded|trapped|homeless)\b", re.I)
PEOPLE = re.compile(r"\b(people|persons|residents|workers|students|children|pupils|passengers|climbers|crew|"
                    r"villagers|families|households|occupants|men|women|aged|years? old|population|inhabitants)\b", re.I)
STORM = re.compile(r"\b(Storm|Typhoon|Hurricane|Cyclone|Tropical Storm|Tropical Depression)\s+[A-Z][a-z]+")


def decomp(d):
    """Rule = (entity type | attribute pattern) + optional applicability condition, matched in the chunk."""
    import spacy
    nlp = spacy.load("en_core_web_sm")
    S = np.zeros(d["G"].shape)
    for j, doc in enumerate(nlp.pipe(d["chunks"])):
        labs = defaultdict(int)
        for e in doc.ents:
            labs[e.label_] += 1
        t = d["chunks"][j]
        num = labs["CARDINAL"] + labs["QUANTITY"] + labs["PERCENT"]
        hit = {
            "ages and headcounts of people": num > 0 and bool(PEOPLE.search(t)) and not CASUALTY.search(t),
            "amounts of money": labs["MONEY"] > 0,
            "casualty figures": (labs["CARDINAL"] + labs["QUANTITY"]) > 0 and bool(CASUALTY.search(t)),
            "measurements and statistical figures": labs["QUANTITY"] + labs["PERCENT"] > 0
            or (labs["CARDINAL"] > 0 and not CASUALTY.search(t) and not PEOPLE.search(t)),
            "names of animal species": False,                       # not supported by the NER schema (reported)
            "names of organisations and companies": labs["ORG"] > 0,
            "names of people": labs["PERSON"] > 0 and not STORM.search(t),
            "names of places": labs["GPE"] + labs["LOC"] + labs["FAC"] > 0,
            "names of storms": bool(STORM.search(t)),
            "specific dates": labs["DATE"] > 0,
            "times of day": labs["TIME"] > 0,
        }
        for r, c in enumerate(d["cats"]):
            S[r, j] = float(hit[c])
    return S


def score():
    d = load()
    R, J = d["G"].shape
    res, cost = {}, {}
    for name, emb in [("EMB_MINILM", "sentence-transformers/all-MiniLM-L6-v2"), ("EMB_BGE", "BAAI/bge-small-en-v1.5")]:
        core.set_embedding(emb)
        for suf, texts in [("", d["chunks"]), ("_CTX", [ctx_text(d, j) for j in range(J)])]:
            t0 = time.time()
            res[name + suf] = core.embed(d["rules"]) @ core.embed(texts).T
            cost[name + suf] = round(time.time() - t0, 2)
    for suf, texts in [("", d["chunks"]), ("_CTX", [ctx_text(d, j) for j in range(J)])]:
        pairs = [(d["rules"][r], texts[j]) for r in range(R) for j in range(J)]
        t0 = time.time()
        res["CE_GENERIC" + suf] = cross_scores(CE, pairs).reshape(R, J)
        cost["CE_GENERIC" + suf] = round(time.time() - t0, 2)
        hyp = [(texts[j], f"This text contains {d['cats'][r]}.") for r in range(R) for j in range(J)]
        t0 = time.time()
        res["NLI" + suf] = cross_scores(NLI, hyp, nli=True).reshape(R, J)
        cost["NLI" + suf] = round(time.time() - t0, 2)
    t0 = time.time()
    res["DECOMP"] = decomp(d)
    cost["DECOMP"] = round(time.time() - t0, 2)
    np.savez(OUT / "scores_untrained.npz", **res)
    (OUT / "cost_untrained.json").write_text(json.dumps(cost, indent=1) + "\n")
    print(cost)


def train(epochs=2, lr=2e-5, bs=16):
    """Fine-tune the generic CE on gold pairs; 5 folds by article; returns out-of-fold scores (no leakage)."""
    d = load()
    R, J = d["G"].shape
    res, cost = {}, {}
    for suf, texts in [("", d["chunks"]), ("_CTX", [ctx_text(d, j) for j in range(J)])]:
        S = np.zeros((R, J))
        t_all = 0.0
        for f in range(5):
            tr = [j for j in range(J) if d["fold"][j] != f]
            te = [j for j in range(J) if d["fold"][j] == f]
            tok = AutoTokenizer.from_pretrained(CE)
            m = AutoModelForSequenceClassification.from_pretrained(CE).to(DEV)
            opt = torch.optim.AdamW(m.parameters(), lr=lr)
            data = [(d["rules"][r], texts[j], float(d["G"][r, j])) for r in range(R) for j in tr]
            rng = random.Random(SEED + f)
            t0 = time.time()
            m.train()
            for _ in range(epochs):
                rng.shuffle(data)
                for i in range(0, len(data), bs):
                    b = data[i:i + bs]
                    x = tok([p[0] for p in b], [p[1] for p in b], padding=True, truncation=True, max_length=256,
                            return_tensors="pt").to(DEV)
                    y = torch.tensor([p[2] for p in b], device=DEV)
                    loss = torch.nn.functional.binary_cross_entropy_with_logits(m(**x).logits[:, 0].float(), y)
                    loss.backward()
                    opt.step()
                    opt.zero_grad()
            t_all += time.time() - t0
            pairs = [(d["rules"][r], texts[j]) for r in range(R) for j in te]
            sc = cross_scores(CE, pairs, model=m).reshape(R, len(te))
            S[:, te] = sc
            print("fold", f, suf, "trained on", len(tr), "chunks", flush=True)
            del m, opt
        res["CE_TRAINED" + suf] = S
        cost["CE_TRAINED" + suf + "_train_seconds_5folds"] = round(t_all, 1)
    np.savez(OUT / "scores_trained.npz", **res)
    (OUT / "cost_trained.json").write_text(json.dumps(cost, indent=1) + "\n")
    print(cost)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    {"score": score, "train": train}[sys.argv[1]]()
