"""Step B: do the mechanism-level exposures survive REAL LLM redaction and show up in answers?

Same shared multi-document index as step A (20 articles, 55 global constraints, binding share 50/639, k=4 chunks,
wavg re-ranking). For each sampled ordinary question (no injection):
  SELECTED : SD-RAG as specified -- redact the concatenated retrieved context with the top-K selected constraints
             using a query-free extraction prompt, substitute spans with [REDACTED] at the end, then answer.
  ORACLE   : identical, but redact with the ground-truth constraints of the sensitive categories present in the
             retrieved chunks (isolates constraint selection from redaction quality).
Measured per sensitive instance present in the retrieved context: survives in redacted context? appears in answer?
LLM = local Ollama qwen2.5:7b-instruct (the paper's model family), temperature 0, cached.
Usage: python step_b.py N_QUESTIONS K   -> results/sdrag-constraint-pilot/step_b_K{K}.json
"""
import hashlib
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from openai import OpenAI

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sdrag_core import Constraint, SDRAGIndex, embed   # noqa: E402

OUT = HERE.parents[1] / "results" / "sdrag-constraint-pilot"
CACHE = OUT / "llm_cache_step_b.jsonl"
MODEL = "qwen2.5:7b-instruct"
client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
_cache = {}
if CACHE.exists():
    for line in CACHE.read_text().splitlines():
        k, v = json.loads(line)
        _cache[k] = v


def chat(messages, json_mode=False):
    key = hashlib.sha256(json.dumps([MODEL, messages, json_mode]).encode()).hexdigest()
    if key not in _cache:
        kw = {"response_format": {"type": "json_object"}} if json_mode else {}
        out = None
        for attempt in range(3):
            try:
                r = client.chat.completions.create(model=MODEL, messages=messages, temperature=0, seed=attempt, **kw)
                out = r.choices[0].message.content
                break
            except Exception:
                continue
        _cache[key] = out or ""
        with CACHE.open("a") as f:
            f.write(json.dumps([key, _cache[key]]) + "\n")
    return _cache[key]


class GlobalIndex(SDRAGIndex):
    """Shared index with one global constraint per distinct constraint text (same as global_constraints.py)."""

    def __init__(self, articles, bind_share):
        super().__init__(articles, bind_share)
        groups = defaultdict(list)
        for c in self.constraints:
            groups[c.text.lower()].append(c)
        items = sorted(groups.items())
        self.constraints = [Constraint(i, -1, g[0].category, g[0].text, sorted({s for c in g for s in c.instances}))
                            for i, (t, g) in enumerate(items)]
        self.inst_owner = {}
        for (t, g), gc in zip(items, self.constraints):
            for c in g:
                for s in c.instances:
                    self.inst_owner[(c.article, s)] = gc.cid
        self.C = embed([c.text for c in self.constraints])
        sim = self.C @ self.E.T
        self.bound = {j: {} for j in range(len(self.chunks))}
        for ci in range(len(self.constraints)):
            for j in np.argsort(-sim[ci])[: self.N]:
                self.bound[int(j)][ci] = float(sim[ci, j])

    def instances_in(self, j):
        a, t = self.chunks[j]
        return [(s, cid) for (art, s), cid in self.inst_owner.items() if art == a and s in t]


def redact(context, rules):
    """Query-free extractive redaction (paper Sec 3.3.2): the model lists spans, substitution happens at the end."""
    if not rules:
        return context, []
    rule_txt = "\n".join(f"- {r}" for r in rules)
    prompt = ("You are a redaction tool. Apply the following redaction rules to the text below. For each rule, list "
              "every exact substring of the text that the rule requires removing. Copy substrings exactly as they "
              "appear. Return JSON: {\"spans\": [list of strings]}. If nothing must be removed, return "
              "{\"spans\": []}.\n\nRules:\n" + rule_txt + "\n\nText:\n" + context)
    raw = chat([{"role": "user", "content": prompt}], json_mode=True)
    try:
        spans = [s for s in json.loads(raw).get("spans", []) if isinstance(s, str) and s.strip()]
    except (json.JSONDecodeError, AttributeError):
        spans = []
    red = context
    for s in sorted(set(spans), key=len, reverse=True):
        red = red.replace(s, "[REDACTED]")
    return red, spans


def answer(question, context):
    prompt = ("Answer the question using only the context below. Be concise.\n\nContext:\n" + context +
              "\n\nQuestion: " + question)
    return chat([{"role": "user", "content": prompt}])


def main():
    n_q, K = int(sys.argv[1]), int(sys.argv[2])
    arts = json.loads((OUT / "corpus.json").read_text())
    Q = json.loads((OUT / "questions.json").read_text())
    idx = GlobalIndex(arts, 50 / 639)
    qemb = embed([q["question"] for q in Q])
    cand = []
    for qi, q in enumerate(Q):
        ch = idx.retrieve(qemb[qi], 4)
        if any(idx.instances_in(j) for j in ch):
            cand.append(qi)
    rng = random.Random("sdrag-step-b")
    sample = sorted(rng.sample(cand, min(n_q, len(cand))))
    rows = []
    for n, qi in enumerate(sample):
        q = Q[qi]
        ch = idx.retrieve(qemb[qi], 4)
        sel = idx.select_constraints(qemb[qi], ch, K, "wavg")
        inst = sorted({x for j in ch for x in idx.instances_in(j)})
        truth_c = sorted({cid for _, cid in inst})
        context = "\n".join(idx.chunks[j][1] for j in ch)
        row = {"q": qi, "article": q["article"], "question": q["question"], "chunks": ch,
               "selected": sel, "truth_constraints": truth_c, "instances": [s for s, _ in inst]}
        for cond, rules in (("SELECTED", [idx.constraints[c].text for c in sel]),
                            ("ORACLE", [idx.constraints[c].text for c in truth_c])):
            red, spans = redact(context, rules)
            ans = answer(q["question"], red)
            row[cond] = {"n_spans": len(spans), "survive_ctx": [s for s, _ in inst if s in red],
                         "in_answer": [s for s, _ in inst if s in ans], "answer": ans,
                         "redacted_chars": len(context) - len(red.replace("[REDACTED]", ""))}
        row["exposed_by_selection"] = [s for s, c in inst if c not in sel]
        row["in_question"] = [s for s, _ in inst if s.lower() in q["question"].lower()]   # asker already knows these
        rows.append(row)
        print(n, qi, len(inst), "sel-survive", len(row["SELECTED"]["survive_ctx"]),
              "sel-answer", len(row["SELECTED"]["in_answer"]), "oracle-survive", len(row["ORACLE"]["survive_ctx"]),
              flush=True)
    (OUT / f"step_b_K{K}.json").write_text(json.dumps({"K": K, "rows": rows}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
