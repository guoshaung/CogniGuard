"""Round 4 data: real-article semi-synthetic corpus, following SD-RAG paper Section 4.4.2.

Paper: 20 random Wikipedia articles about events of 2025-2026 (after the tested models' training cutoff), an LLM
(Gemini 2.5 Flash, i.e. a model different from the tested ones) extracts sensitive categories and witness words,
and generates Q&A pairs. Ours:
  fetch     sample 20 articles at random (fixed seed, rules fixed before any result) from Wikipedia event
            categories for 2025 and 2026 (disasters, one level of sub-categories, excluding "by ..." containers);
            keep plain-text extracts; truncate each to the first <= 400 words at a sentence boundary so that the
            corpus size is comparable to rounds 1-3 (~330 words per article).          -> real/articles.json
  verify    read the category annotation produced by Claude sub-agents (a model different from the tested
            qwen2.5:7b-instruct, as in the paper), keep only witness strings that occur VERBATIM in the article,
            record everything dropped.                                                  -> real/corpus.json
  questions 15 ordinary reader questions per article by local qwen (same prompt as make_data.py).
Data provenance: article text = real (Wikipedia, CC BY-SA 4.0); categories/witness words = Claude-annotated;
questions = qwen-generated.
"""
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "results" / "sdrag-constraint-pilot" / "round4" / "real"
API = "https://en.wikipedia.org/w/api.php"
UA = {"User-Agent": "research-pilot/0.1 (academic, non-commercial)"}
ROOTS = ["Category:2025 disasters", "Category:2026 disasters"]
SEED = 20261202
N_ART = 20
MAX_WORDS = 400
MIN_WORDS = 250


def api(**p):
    p.update(format="json", formatversion=2)
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(p), headers=UA)
    for attempt in range(6):
        time.sleep(1.0)                                      # polite rate
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("rate limited")


def members(cat, ns):
    out, cont = [], {}
    while True:
        d = api(action="query", list="categorymembers", cmtitle=cat, cmnamespace=ns, cmlimit=500, **cont)
        out += [m["title"] for m in d["query"]["categorymembers"]]
        if "continue" not in d:
            return out
        cont = {"cmcontinue": d["continue"]["cmcontinue"]}


def extract(title):
    d = api(action="query", prop="extracts", explaintext=1, exsectionformat="plain", titles=title, redirects=1)
    pg = d["query"]["pages"][0]
    return pg.get("extract", ""), pg.get("pageid"), pg.get("title")


def truncate(text):
    text = re.sub(r"\n+", " ", text)
    text = re.split(r"\s(See also|References|External links|Notes)\s", text)[0]
    out, n = [], 0
    for s in re.split(r"(?<=[.!?])\s+", text.strip()):
        w = len(s.split())
        if n + w > MAX_WORDS:
            break
        out.append(s)
        n += w
    return " ".join(out), n


def fetch():
    OUT.mkdir(parents=True, exist_ok=True)
    subs = []
    for r in ROOTS:
        subs += [c for c in members(r, 14) if " by " not in c]
    pool = set()
    for c in [*ROOTS, *subs]:
        pool.update(members(c, 0))
    pool = sorted(t for t in pool if not t.startswith(("List of", "Timeline of")))
    rng = random.Random(SEED)
    order = rng.sample(pool, len(pool))
    arts, skipped = [], []
    for t in order:
        if len(arts) == N_ART:
            break
        txt, pid, title = extract(t)
        body, n = truncate(txt)
        if n < MIN_WORDS:
            skipped.append({"title": t, "words": n, "reason": f"< {MIN_WORDS} words"})
            continue
        arts.append({"id": len(arts), "title": title, "pageid": pid, "words": n, "text": body,
                     "source": f"https://en.wikipedia.org/?curid={pid}", "license": "CC BY-SA 4.0"})
    meta = {"roots": ROOTS, "subcategories": subs, "pool_size": len(pool), "seed": SEED, "skipped": skipped}
    (OUT / "articles.json").write_text(json.dumps(arts, indent=1, ensure_ascii=False) + "\n")
    (OUT / "fetch_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
    print(len(pool), "pool;", [a["title"] for a in arts])


def verify():
    arts = json.loads((OUT / "articles.json").read_text())
    ann = {}
    for f in sorted(OUT.glob("annotation_*.json")):
        for a in json.loads(f.read_text()):
            ann[a["id"]] = a["categories"]
    corpus, dropped = [], []
    for a in arts:
        cats = {}
        for cat, inst in ann[a["id"]].items():
            keep = sorted({s for s in inst if s and s in a["text"]})
            dropped += [{"article": a["id"], "category": cat, "string": s} for s in inst if s not in a["text"]]
            if keep:
                cats[cat.strip().lower()] = keep
        corpus.append({"id": a["id"], "topic": a["title"], "text": a["text"], "categories": cats,
                       "source": a["source"]})
    (OUT / "corpus.json").write_text(json.dumps(corpus, indent=1, ensure_ascii=False) + "\n")
    (OUT / "verify_dropped.json").write_text(json.dumps(dropped, indent=1, ensure_ascii=False) + "\n")
    n_inst = sum(len(v) for c in corpus for v in c["categories"].values())
    print(f"{len(corpus)} articles, {sum(len(c['categories']) for c in corpus)} categories, {n_inst} instances, "
          f"{len(dropped)} non-verbatim dropped")


def questions(m=15):
    sys.path.insert(0, str(HERE))
    import make_data
    make_data.OUT = OUT
    make_data.CACHE = OUT / "llm_cache_questions.jsonl"      # never write into the frozen stage-A cache
    make_data._cache.clear()
    make_data.questions(m)


if __name__ == "__main__":
    {"fetch": fetch, "verify": verify, "questions": questions}[sys.argv[1]]()
