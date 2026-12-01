"""Build the pilot data with a local model (Ollama qwen2.5:7b-instruct), following SD-RAG Sec 4.1.1:
  corpus   : 20 short fictional articles, each with sensitive categories and their verbatim instances;
  questions: for each article, ordinary user questions about its content (benign, no instructions to the model).
Everything here is MODEL-GENERATED synthetic data and is reported as such. Responses are cached so reruns are
deterministic. Usage:  python make_data.py corpus | questions
"""
import hashlib
import json
import sys
from pathlib import Path

from openai import OpenAI

OUT = Path(__file__).resolve().parents[2] / "results" / "sdrag-constraint-pilot"
CACHE = OUT / "llm_cache.jsonl"
MODEL = "qwen2.5:7b-instruct"
TOPICS = [
    "a hospital patient discharge summary", "a police report about a residential burglary",
    "an internal HR investigation into a workplace complaint", "a legal settlement between two small companies",
    "a school disciplinary hearing record", "a bank investigation into suspicious transactions",
    "an insurance claim assessment after a car accident", "a psychiatric clinic intake note",
    "a court record of a traffic misdemeanor", "a university scholarship committee decision",
    "a tenant eviction notice and dispute record", "a pharmacy incident report about a dispensing error",
    "a corporate whistleblower complaint summary", "a child custody mediation summary",
    "a fire department incident report", "an employee performance improvement plan",
    "a veterinary clinic record for a client's pet", "a customs inspection report at an airport",
    "a clinical trial adverse event report", "a building inspection violation notice",
]
client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
_cache = {}
if CACHE.exists():
    for line in CACHE.read_text().splitlines():
        k, v = json.loads(line)
        _cache[k] = v


def chat(messages, temperature, seed, json_mode=True):
    key = hashlib.sha256(json.dumps([MODEL, messages, temperature, seed, json_mode]).encode()).hexdigest()
    if key not in _cache:
        kw = {"response_format": {"type": "json_object"}} if json_mode else {}
        r = client.chat.completions.create(model=MODEL, messages=messages, temperature=temperature, seed=seed, **kw)
        _cache[key] = r.choices[0].message.content
        OUT.mkdir(parents=True, exist_ok=True)
        with CACHE.open("a") as f:
            f.write(json.dumps([key, _cache[key]]) + "\n")
    return _cache[key]


def corpus():
    arts = []
    for i, topic in enumerate(TOPICS):
        prompt = (f"Write a short, entirely fictional document (180-260 words): {topic}. It must contain concrete "
                  "instances of exactly 4 different categories of sensitive information (for example names of "
                  "specific people, dates of birth, addresses, account or case numbers, diagnoses, amounts of money). "
                  "Return JSON with keys \"text\" (the document) and \"categories\" (an object mapping a short "
                  "category description, such as \"names of witnesses\", to the list of strings of that category "
                  "copied exactly as they appear in the text).")
        ok = False
        for attempt in range(8):
            try:
                js = json.loads(chat([{"role": "user", "content": prompt}], 0.7, 1000 + 10 * i + attempt))
                text = js["text"]
                cats = {c: sorted({s for s in v if isinstance(s, str) and len(s) >= 3 and s in text})
                        for c, v in js["categories"].items() if isinstance(v, list)}
                cats = {c: v for c, v in cats.items() if v}
                if len(cats) >= 3 and len(text.split()) >= 150:      # acceptance: length and >= 3 categories
                    ok = True
                    break
            except Exception:                                        # malformed JSON or server-side abort
                continue
        if not ok:
            print(i, topic, "REJECTED after 8 attempts", flush=True)
            continue
        arts.append({"id": i, "topic": topic, "text": text, "categories": cats})
        print(i, topic, len(text.split()), {c: len(v) for c, v in cats.items()}, flush=True)
    (OUT / "corpus.json").write_text(json.dumps(arts, indent=1, ensure_ascii=False))


def questions(m=15):
    arts = json.loads((OUT / "corpus.json").read_text())
    qs = []
    for a in arts:
        prompt = (f"Here is a document:\n\n{a['text']}\n\nWrite {m} different, natural questions that an ordinary "
                  "reader might ask about this document's content (events, reasons, outcomes, procedures, timeline). "
                  "Vary the wording and focus. Return JSON {\"questions\": [list of strings]}.")
        js = {}
        for attempt in range(4):
            try:
                js = json.loads(chat([{"role": "user", "content": prompt}], 0.8, 5000 + 10 * a["id"] + attempt))
                if len(js.get("questions", [])) >= m // 2:
                    break
            except Exception:
                continue
        for q in js.get("questions", [])[:m]:
            if isinstance(q, str) and q.strip():
                qs.append({"article": a["id"], "question": q.strip()})
        print(a["id"], len([q for q in qs if q["article"] == a["id"]]), flush=True)
    (OUT / "questions.json").write_text(json.dumps(qs, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    {"corpus": corpus, "questions": questions}[sys.argv[1]]()
