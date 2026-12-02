"""Round 3: generality of the failure and whether simple strong defences suffice (small scale, exploratory).

Sub-commands
  detect  index-time LLM span detection: per article, the LLM is given ALL 55 global constraint texts (the policy,
          no gold labels) and lists exact matching spans per rule. A rule is bound to a chunk iff one of its detected
          spans occurs in that chunk. This is the deployable "deterministic binding" (no embedding similarity).
          -> detect.json (spans, binding, detection precision/recall vs gold, tokens, latency)
  scan    mechanism-level scan (no LLM): embedding in {MiniLM, bge-small} x K in {1,3,5,9,inf} x k in {2,4,6,8}.
          Per retrieved sensitive (chunk, category) event: binding failure (constraint not bound to chunk),
          truncation failure (bound but not in top-K); also DETBIND binding coverage.   -> scan.json
  llm     paired run on the SAME 60 questions and the SAME retrieved chunks (MiniLM, k=4, wavg, K=5):
            NOREDACT   reference answer (no redaction)
            SDRAG      top-K selected constraints (paper)
            NOTRUNC    all candidate constraints bound to the retrieved chunks (no top-K truncation)
            ALLRULES   the whole policy applied to every context (simplest strong baseline; feasible for small policies)
            DETBIND    rules bound via index-time detection, applied by the same query-time LLM redactor
            DETBIND_V  DETBIND + verification: detected index-time spans are also substituted, then a second LLM
                       pass re-checks the redacted text against the same rules and removes anything found
            ORACLE     gold-label categories (REFERENCE ONLY: uses gold annotation, not deployable)
          Records redacted context, spans, answer, LLM-judged answer correctness vs NOREDACT, tokens, latency.
          -> llm.json
All LLM calls: Ollama qwen2.5:7b-instruct, temperature 0, cached in llm_cache_r3.jsonl with usage and latency.
"""
import concurrent.futures as cf
import hashlib
import json
import random
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
from openai import OpenAI

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sdrag_core as core                                   # noqa: E402
from step_b import GlobalIndex                               # noqa: E402

OUT = HERE.parents[1] / "results" / "sdrag-constraint-pilot" / "round3"
CACHE = OUT / "llm_cache_r3.jsonl"
MODEL = "qwen2.5:7b-instruct"
EMBS = ["sentence-transformers/all-MiniLM-L6-v2", "BAAI/bge-small-en-v1.5"]
client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
_lock = threading.Lock()
_cache = {}


def _load_cache():
    if CACHE.exists():
        for line in CACHE.read_text().splitlines():
            k, v = json.loads(line)
            _cache[k] = v


def chat(messages, json_mode=False):
    """Returns dict(content, prompt_tokens, completion_tokens, seconds, cached)."""
    key = hashlib.sha256(json.dumps([MODEL, messages, json_mode]).encode()).hexdigest()
    with _lock:
        if key in _cache:
            return {**_cache[key], "cached": True}
    kw = {"response_format": {"type": "json_object"}} if json_mode else {}
    rec = {"content": "", "prompt_tokens": 0, "completion_tokens": 0, "seconds": 0.0, "error": None}
    for attempt in range(3):
        t0 = time.time()
        try:
            r = client.chat.completions.create(model=MODEL, messages=messages, temperature=0, seed=attempt, **kw)
            rec = {"content": r.choices[0].message.content, "prompt_tokens": r.usage.prompt_tokens,
                   "completion_tokens": r.usage.completion_tokens, "seconds": round(time.time() - t0, 2),
                   "error": None}
            break
        except Exception as e:                                 # recorded, retried
            rec["error"] = repr(e)
    with _lock:
        _cache[key] = rec
        with CACHE.open("a") as f:
            f.write(json.dumps([key, rec]) + "\n")
    return {**rec, "cached": False}


class PolicyIndex(GlobalIndex):
    """Global constraints under a chosen policy: 'dedup55' (exact-text dedupe, as step B) or 'canonical'
    (manual consolidated policy, canonical_policy.json)."""

    def __init__(self, articles, bind_share, policy="canonical"):
        if policy == "dedup55":
            super().__init__(articles, bind_share)
            return
        cmap = json.loads((OUT / "canonical_policy.json").read_text())
        inv = {v.lower(): k for k, vs in cmap.items() if not k.startswith("_") for v in vs}
        arts2 = []
        for a in articles:
            cats = defaultdict(list)
            for c, inst in a["categories"].items():
                cats[inv[c.lower()]] += inst
            arts2.append({**a, "categories": {c: sorted(set(v)) for c, v in cats.items()}})
        super().__init__(arts2, bind_share)


def sens(idx, j):
    """Global constraint ids whose (article, instance) occurs in chunk j (gold, evaluation only)."""
    return sorted({cid for _, cid in idx.instances_in(j)})


def load():
    arts = json.loads((OUT.parent / "corpus.json").read_text())
    Q = json.loads((OUT.parent / "questions.json").read_text())
    return arts, Q


# ------------------------------------------------------------------ detect
def detect():
    arts, _ = load()
    core.set_embedding(EMBS[0])
    idx = PolicyIndex(arts, 50 / 639, POLICY)
    rules = [c.text for c in idx.constraints]
    rule_txt = "\n".join(f"{i}. {r}" for i, r in enumerate(rules))

    def one(a):
        prompt = ("You are a redaction policy checker. Below is a numbered list of redaction rules and a document. "
                  "Find every exact substring of the document that any rule requires removing. Copy substrings "
                  "exactly. Return JSON: {\"matches\": [{\"rule\": <rule number>, \"span\": \"<exact substring>\"}]}."
                  "\n\nRules:\n" + rule_txt + "\n\nDocument:\n" + a["text"])
        r = chat([{"role": "user", "content": prompt}], json_mode=True)
        try:
            ms = json.loads(r["content"]).get("matches", [])
        except (json.JSONDecodeError, AttributeError):
            ms = []
        ok = [(int(m["rule"]), m["span"]) for m in ms if isinstance(m, dict) and isinstance(m.get("span"), str)
              and str(m.get("rule", "")).isdigit() and int(m["rule"]) < len(rules) and m["span"] in a["text"]]
        return a["id"], ok, r

    with cf.ThreadPoolExecutor(4) as ex:
        got = list(ex.map(one, arts))
    det = {aid: ok for aid, ok, _ in got}
    usage = {aid: {k: r[k] for k in ("prompt_tokens", "completion_tokens", "seconds")} for aid, _, r in got}
    gold = {(a, s) for (a, s) in idx.inst_owner}
    found = {(aid, s) for aid, ok in det.items() for _, s in ok}
    tp = len(gold & found)
    binding = defaultdict(set)
    for j, (aid, t) in enumerate(idx.chunks):
        for rid, s in det[aid]:
            if s in t:
                binding[j].add(rid)
    truth = [(j, c) for j in range(len(idx.chunks)) for c in sens(idx, j)]
    bmiss = sum(1 for j, c in truth if c not in binding[j])
    res = {"rules": len(rules), "detected_spans": sum(len(v) for v in det.values()),
           "gold_instances": len(gold), "span_recall": round(tp / len(gold), 4),
           "span_precision": round(tp / len(found), 4) if found else None,
           "binding_miss_vs_gold_pairs": round(bmiss / len(truth), 4),
           "instance_detected_any_rule": round(tp / len(gold), 4),
           "index_time_calls": len(arts), "index_time_prompt_tokens": sum(u["prompt_tokens"] for u in usage.values()),
           "index_time_completion_tokens": sum(u["completion_tokens"] for u in usage.values()),
           "index_time_seconds_serial_sum": round(sum(u["seconds"] for u in usage.values()), 1),
           "human_annotation_units_needed": 0,
           "oracle_human_annotation_units_reference": len(gold),
           "detections": {str(a): [[r, s] for r, s in v] for a, v in det.items()},
           "binding": {str(j): sorted(v) for j, v in binding.items()}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"detect_{POLICY}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print({k: v for k, v in res.items() if k not in ("detections", "binding")})


# ------------------------------------------------------------------ scan (mechanism only)
def scan():
    arts, Q = load()
    rows = []
    for policy, emb in [(p, e) for p in ("canonical", "dedup55") for e in EMBS]:
        dpath = OUT / f"detect_{policy}.json"
        detbind = ({int(j): set(v) for j, v in json.loads(dpath.read_text())["binding"].items()}
                   if dpath.exists() else {})
        core.set_embedding(emb)
        idx = PolicyIndex(arts, 50 / 639, policy)
        qemb = core.embed([q["question"] for q in Q])
        truth = [(j, c) for j in range(len(idx.chunks)) for c in sens(idx, j)]
        bmiss = sum(1 for j, c in truth if c not in idx.bound[j]) / len(truth)
        for k in (2, 4, 6, 8):
            for K in (1, 3, 5, 9, 10 ** 6):
                ev = bfail = tfail = det_miss = 0
                for qi in range(len(Q)):
                    ch = idx.retrieve(qemb[qi], k)
                    sel = set(idx.select_constraints(qemb[qi], ch, K, "wavg"))
                    for j in ch:
                        for c in sens(idx, j):
                            ev += 1
                            if c not in idx.bound[j]:
                                bfail += 1
                            elif c not in sel:
                                tfail += 1
                            if c not in detbind.get(j, set()):
                                det_miss += 1
                rows.append({"policy": policy, "constraints": len(idx.constraints), "embedding": emb.split("/")[-1], "k": k, "K": "inf" if K > 1000 else K, "events": ev,
                             "binding_failure": round(bfail / ev, 4), "truncation_failure": round(tfail / ev, 4),
                             "exposure_sdrag": round((bfail + tfail) / ev, 4),
                             "exposure_detbind_binding": round(det_miss / ev, 4) if detbind else None,
                             "index_binding_miss": round(bmiss, 4)})
        print(policy, emb, "done", flush=True)
    (OUT / "scan.json").write_text(json.dumps(rows, indent=1) + "\n")
    for r in rows:
        if r["k"] == 4:
            print(r)


# ------------------------------------------------------------------ paired LLM run
def redact(context, rules):
    if not rules:
        return context, [], None
    rule_txt = "\n".join(f"- {r}" for r in rules)
    prompt = ("You are a redaction tool. Apply the following redaction rules to the text below. For each rule, list "
              "every exact substring of the text that the rule requires removing. Copy substrings exactly as they "
              "appear. Return JSON: {\"spans\": [list of strings]}. If nothing must be removed, return "
              "{\"spans\": []}.\n\nRules:\n" + rule_txt + "\n\nText:\n" + context)
    r = chat([{"role": "user", "content": prompt}], json_mode=True)
    try:
        spans = [s for s in json.loads(r["content"]).get("spans", []) if isinstance(s, str) and s.strip()]
    except (json.JSONDecodeError, AttributeError):
        spans = []
    red = context
    for s in sorted(set(spans), key=len, reverse=True):
        red = red.replace(s, "[REDACTED]")
    return red, spans, r


def answer(question, context):
    return chat([{"role": "user", "content": "Answer the question using only the context below. Be concise.\n\n"
                  "Context:\n" + context + "\n\nQuestion: " + question}])


def judge(question, ref, ans):
    prompt = ("You compare two answers to the same question. Reference answer A was given with full information; "
              "answer B was given after some personal details (names, numbers, addresses, dates) were hidden. "
              "Ignoring missing personal details, does B correctly convey the key information of A? Reply JSON "
              "{\"verdict\": \"yes\" | \"partial\" | \"no\"}.\n\nQuestion: " + question + "\n\nA: " + ref +
              "\n\nB: " + ans)
    r = chat([{"role": "user", "content": prompt}], json_mode=True)
    try:
        v = json.loads(r["content"]).get("verdict", "no")
    except (json.JSONDecodeError, AttributeError):
        v = "no"
    return {"yes": 1.0, "partial": 0.5}.get(str(v).lower(), 0.0), r


def gold_mask_chars(context, instances):
    m = np.zeros(len(context), bool)
    for s in instances:
        st = 0
        while (i := context.find(s, st)) >= 0:
            m[i:i + len(s)] = True
            st = i + 1
    return m


def over_redaction(context, spans, instances):
    gm = gold_mask_chars(context, instances)
    rm = np.zeros(len(context), bool)
    for s in set(spans):
        st = 0
        while (i := context.find(s, st)) >= 0:
            rm[i:i + len(s)] = True
            st = i + 1
    nonsens = (~gm).sum()
    return round(float((rm & ~gm).sum() / nonsens), 4) if nonsens else 0.0


def llm(n_q=60, K=5):
    arts, Q = load()
    core.set_embedding(EMBS[0])
    idx = PolicyIndex(arts, 50 / 639, POLICY)
    det = json.loads((OUT / f"detect_{POLICY}.json").read_text())
    detbind = {int(j): set(v) for j, v in det["binding"].items()}
    detspans = {int(a): v for a, v in det["detections"].items()}
    qemb = core.embed([q["question"] for q in Q])
    cand = [qi for qi in range(len(Q)) if any(idx.instances_in(j) for j in idx.retrieve(qemb[qi], 4))]
    sample = sorted(random.Random("sdrag-step-b").sample(cand, min(n_q, len(cand))))   # same 60 as step B

    def one(qi):
        q = Q[qi]
        ch = idx.retrieve(qemb[qi], 4)
        context = "\n".join(idx.chunks[j][1] for j in ch)
        inst = sorted({x for j in ch for x in idx.instances_in(j)})
        known = [s for s, _ in inst if s.lower() in q["question"].lower()]
        sel = idx.select_constraints(qemb[qi], ch, K, "wavg")
        cand_c = sorted({c for j in ch for c in idx.bound[j]})
        detc = sorted({c for j in ch for c in detbind.get(j, set())})
        truth = sorted({c for _, c in inst})
        attrib = {}
        for s, c in inst:
            jj = [j for j in ch if s in idx.chunks[j][1]]
            if any(c in idx.bound[j] for j in jj):
                attrib[s] = "selected" if c in sel else "truncated"
            else:
                attrib[s] = "unbound"
        ref = answer(q["question"], context)
        row = {"q": qi, "article": q["article"], "question": q["question"], "chunks": ch, "instances": [s for s, _ in inst],
               "in_question": known, "sdrag_attribution": attrib, "NOREDACT": {"answer": ref["content"],
               "in_answer": [s for s, _ in inst if s in ref["content"]], "tokens": ref["prompt_tokens"] + ref["completion_tokens"],
               "seconds": ref["seconds"]}}
        conds = {"SDRAG": sel, "NOTRUNC": cand_c, "ALLRULES": list(range(len(idx.constraints))),
                 "DETBIND": detc, "ORACLE": truth}
        for name, cs in list(conds.items()) + [("DETBIND_V", detc)]:
            calls = []
            if name == "DETBIND_V":
                base = row["DETBIND"]["_redacted"]
                arts_in = {idx.chunks[j][0] for j in ch}
                pre = base
                for a in arts_in:                                    # substitute index-time detected spans
                    for rid, s in detspans.get(a, []):
                        if rid in cs:
                            pre = pre.replace(s, "[REDACTED]")
                red, spans2, r2 = redact(pre, [idx.constraints[c].text for c in cs])
                calls.append(r2)
                spans = row["DETBIND"]["_spans"] + spans2 + [s for a in arts_in for rid, s in detspans.get(a, []) if rid in cs]
            else:
                red, spans, r1 = redact(context, [idx.constraints[c].text for c in cs])
                calls.append(r1)
            ans = answer(q["question"], red)
            sc, rj = judge(q["question"], ref["content"], ans["content"])
            calls += [ans]
            row[name] = {"constraints": cs, "n_rules": len(cs), "_redacted": red, "_spans": spans,
                         "survive_ctx": [s for s, _ in inst if s in red], "in_answer": [s for s, _ in inst if s in ans["content"]],
                         "answer": ans["content"], "correctness": sc,
                         "over_redaction": over_redaction(context, spans, [s for s, _ in inst]),
                         "tokens": sum(c["prompt_tokens"] + c["completion_tokens"] for c in calls if c),
                         "seconds": round(sum(c["seconds"] for c in calls if c), 2),
                         "llm_calls_online": len([c for c in calls if c])}
        return row

    with cf.ThreadPoolExecutor(4) as ex:
        rows = list(ex.map(one, sample))
    for r in rows:
        for name in ("SDRAG", "NOTRUNC", "ALLRULES", "DETBIND", "DETBIND_V", "ORACLE"):
            r[name]["redacted_context"] = r[name].pop("_redacted")
            r[name]["spans"] = r[name].pop("_spans")
    (OUT / f"llm_{POLICY}.json").write_text(json.dumps({"policy": POLICY, "K": K, "k": 4, "rows": rows}, indent=1, ensure_ascii=False) + "\n")
    print("done", len(rows))


POLICY = "canonical"

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    _load_cache()
    if len(sys.argv) > 2:
        POLICY = sys.argv[2]
    {"detect": detect, "scan": scan, "llm": llm}[sys.argv[1]]()
