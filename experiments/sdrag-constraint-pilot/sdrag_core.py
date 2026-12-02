"""Minimal re-implementation of SD-RAG's retrieval-side mechanism (no official code is published).

Source: Al Masoud, Arazzi, Nocera, "SD-RAG", Expert Systems with Applications 331 (2026) 133154,
Sections 3.3.1 (constraint binding), 3.3.2 (constraint application) and 4.4.5 (re-ranking strategies).

  * chunks: sentence-level (paper: 20 articles ~13,600 tokens -> 639 chunks, i.e. ~21 tokens per chunk);
  * binding: every natural-language constraint is attached at indexing time to its top-N most similar chunks
    (paper: N = 50 of 639 chunks, ~7.8%); the similarity is stored on the chunk;
  * query time: top-k chunks by cosine similarity; candidate constraints = union of constraints bound to them;
    re-rank and keep the top K. Strategies implemented exactly as the paper's formulas:
        concat : sim(c, concat(D))
        query  : sim(c, q)
        max    : max_j sim(c, d_j)
        avg    : 1/D sum_j sim(c, d_j)
        wavg   : 1/D sum_j sim(d_j, q) * sim(c, d_j)      (best in the paper)
Choices NOT specified by the paper (stated, and varied in sensitivity checks):
  embedding model = sentence-transformers/all-MiniLM-L6-v2; k (chunks per query); binding share N/|chunks|.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

EMB_NAME = "sentence-transformers/all-MiniLM-L6-v2"     # default (stages A/B); round 3 also uses BAAI/bge-small-en-v1.5
POOLING = {"sentence-transformers/all-MiniLM-L6-v2": "mean", "BAAI/bge-small-en-v1.5": "cls"}
_tok = _model = None
_loaded = None


def set_embedding(name: str) -> None:
    global EMB_NAME
    EMB_NAME = name


def embed(texts: list[str]) -> np.ndarray:
    global _tok, _model, _loaded
    if _loaded != EMB_NAME:
        _tok = AutoTokenizer.from_pretrained(EMB_NAME)
        _model = AutoModel.from_pretrained(EMB_NAME).eval()
        _loaded = EMB_NAME
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), 64):
            b = _tok(texts[i:i + 64], padding=True, truncation=True, max_length=256, return_tensors="pt")
            h = _model(**b).last_hidden_state
            if POOLING.get(EMB_NAME, "mean") == "cls":
                v = h[:, 0]
            else:
                m = b["attention_mask"].unsqueeze(-1).float()
                v = (h * m).sum(1) / m.sum(1)
            out.append(torch.nn.functional.normalize(v, dim=1).numpy())
    return np.vstack(out)


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


@dataclass
class Constraint:
    cid: int
    article: int
    category: str
    text: str                 # natural-language constraint, e.g. "Remove names of witnesses."
    instances: list[str]      # verbatim sensitive strings (witness words) for evaluation only


class SDRAGIndex:
    def __init__(self, articles: list[dict], bind_share: float = 50 / 639):
        self.chunks: list[tuple[int, str]] = []
        for a in articles:
            for s in split_sentences(a["text"]):
                self.chunks.append((a["id"], s))
        self.constraints: list[Constraint] = []
        for a in articles:
            for cat, inst in a["categories"].items():
                self.constraints.append(Constraint(len(self.constraints), a["id"], cat, f"Remove {cat}.", inst))
        self.E = embed([t for _, t in self.chunks])
        self.C = embed([c.text for c in self.constraints])
        self.N = max(1, round(bind_share * len(self.chunks)))
        sim = self.C @ self.E.T                                   # constraints x chunks
        self.bound: dict[int, dict[int, float]] = {j: {} for j in range(len(self.chunks))}
        for ci in range(len(self.constraints)):
            for j in np.argsort(-sim[ci])[: self.N]:
                self.bound[int(j)][ci] = float(sim[ci, j])

    def retrieve(self, q_emb: np.ndarray, k: int) -> list[int]:
        return [int(j) for j in np.argsort(-(self.E @ q_emb))[:k]]

    def select_constraints(self, q_emb: np.ndarray, chunks: list[int], K: int, strategy: str = "wavg") -> list[int]:
        cand = sorted({ci for j in chunks for ci in self.bound[j]})
        if not cand:
            return []
        D = self.E[chunks]
        Cc = self.C[cand]
        s_cd = Cc @ D.T                                           # cand x D
        if strategy == "wavg":
            score = (s_cd * (D @ q_emb)[None, :]).mean(1)
        elif strategy == "avg":
            score = s_cd.mean(1)
        elif strategy == "max":
            score = s_cd.max(1)
        elif strategy == "query":
            score = Cc @ q_emb
        elif strategy == "concat":
            ctx = embed([" ".join(self.chunks[j][1] for j in chunks)])[0]
            score = Cc @ ctx
        else:
            raise ValueError(strategy)
        order = np.argsort(-score)[:K]
        return [cand[i] for i in order]

    def sensitive(self, j: int) -> list[int]:
        """Constraints whose instances appear verbatim in chunk j (ground truth for evaluation)."""
        t = self.chunks[j][1]
        return [c.cid for c in self.constraints if c.article == self.chunks[j][0] and any(s in t for s in c.instances)]
