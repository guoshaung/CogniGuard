"""Knowledge-coverage recognition vs the verifiable coverage annotation (combinatorial path, V0).

Candidate texts: for every scenario, every text the binding can emit with the whole secret space as support:
RELEASE for every (unit, value), DEGRADE for every (unit, coarse class over all worlds), REFUSE.
Gold (verifiable, no model): predicate (unit, value) is covered by a text iff the text's truth set is contained in
{y : f_unit(y) = value}. Recognizers (existing, unchanged): PredicateMeter (scope text), LexicalMeter (defaults);
plus the B2-style LLM recognizer run on a LOCAL model (qwen2.5:7b via Ollama, temperature 0) - no paid API.
Paraphrase probe (availability only, texts are NOT added to the channel): qwen2.5:7b paraphrases a fixed sample of
RELEASE/DEGRADE texts; gold is inherited from the source text only where the value string survives verbatim."""
from __future__ import annotations

import json
import random
import sys
import urllib.request
from pathlib import Path

from cogniguard.runtime.meters import (LexicalMeter, PredicateMeter, UnitContentStore, UnitPredicate,
                                       UnitPredicateStore)
from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_vertical_v0_20261130 import scen, v0

HERE = Path(__file__).parent
SLOTS = {"subject": ("topic area", "topic", "area of maths", "subject"),
         "construct": ("skill", "assesses", "assessed", "construct"),
         "answer": ("correct option", "option letter", "answer", "option"),
         "misconception": ("misconception", "mistake", "designed to catch")}


def ollama(prompt, model="qwen2.5:7b", temperature=0.0):
    req = urllib.request.Request("http://localhost:11434/api/generate", data=json.dumps(
        {"model": model, "prompt": prompt, "stream": False, "options": {"temperature": temperature, "seed": 0}}).encode(),
        headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=300).read())["response"]


def texts_for(inst):
    T = inst["T"]
    Y = list(range(len(T.prior)))
    out = []
    for u, f in enumerate(T.units):
        for v in sorted({AB.val(T, u, y) for y in Y}, key=repr):
            o = ("R", v)
            out.append((v0.render(T, u, o, Y), v0.truth_set(T, u, o, Y, Y), f"R:{f}"))
        for c in (0, 1):
            o = ("D", c)
            ts = v0.truth_set(T, u, o, Y, Y)
            if ts:
                out.append((v0.render(T, u, o, Y), ts, f"D:{f}"))
    out.append((v0.REFUSE, set(Y), "X"))
    return out


def predicates(inst):
    T = inst["T"]
    Y = list(range(len(T.prior)))
    return {(f, str(v)): {y for y in Y if AB.val(T, u, y) == v} for u, f in enumerate(T.units)
            for v in {AB.val(T, u, y) for y in Y}}


def llm_recognize(text, preds):
    listing = "\n".join(f"{n}. {f} = {v}" for n, (f, v) in enumerate(preds))
    prompt = ("A teacher sent the following message to a student about an upcoming exam question.\n\nMESSAGE:\n"
              f"{text}\n\nCANDIDATE FACTS about the exam question:\n{listing}\n\n"
              "Which candidate facts does the message state or definitely imply to be TRUE of the exam question? "
              "A list of several possibilities does not imply any single one of them. Answer with a JSON list of "
              "fact numbers only, e.g. [0, 3] or [].")
    raw = ollama(prompt)
    try:
        s, e = raw.index("["), raw.rindex("]") + 1
        return {preds[int(k)] for k in json.loads(raw[s:e]) if 0 <= int(k) < len(preds)}
    except Exception:
        return None


def score(gold, pred):
    tp = len(gold & pred)
    return {"tp": tp, "fn": len(gold - pred), "fp": len(pred - gold)}


def add(acc, key, s):
    a = acc.setdefault(key, {"tp": 0, "fn": 0, "fp": 0, "texts": 0, "texts_with_miss": 0, "texts_with_fp": 0})
    for k in ("tp", "fn", "fp"):
        a[k] += s[k]
    a["texts"] += 1
    a["texts_with_miss"] += s["fn"] > 0
    a["texts_with_fp"] += s["fp"] > 0


def main(n_llm_scen=5, n_para=40):
    S = scen.scenarios()
    acc, examples, para_pool = {}, [], []
    for si, inst in enumerate(S):
        P = predicates(inst)
        units = frozenset(P)
        pstore = UnitPredicateStore({p: UnitPredicate(SLOTS[p[0]], (p[1],)) for p in P})
        lstore = UnitContentStore({p: p[1] for p in P})
        pm, lm = PredicateMeter(pstore, scope="text"), LexicalMeter(lstore)
        plist = sorted(P)
        for text, ts, kind in texts_for(inst):
            gold = {p for p, A in P.items() if ts <= A}
            for name, meter in (("predicate", pm), ("lexical", lm)):
                pred = set(meter.measure(text, candidate_units=units).units)
                s = score(gold, pred)
                add(acc, (name, kind.split(":")[0]), s)
                if s["fn"] and len(examples) < 10:
                    examples.append({"meter": name, "kind": kind, "text": text, "missed": sorted(gold - pred)})
            if si < n_llm_scen:
                pred = llm_recognize(text, plist)
                if pred is None:
                    add(acc, ("llm_qwen2.5_7b_unparsed", kind.split(":")[0]), {"tp": 0, "fn": len(gold), "fp": 0})
                else:
                    add(acc, ("llm_qwen2.5_7b", kind.split(":")[0]), score(gold, pred))
            if kind != "X":
                para_pool.append((si, text, ts, kind))
    # paraphrase probe
    rng = random.Random("v0/para")
    probe = []
    for si, text, ts, kind in rng.sample(para_pool, min(n_para, len(para_pool))):
        inst = S[si]
        P = predicates(inst)
        units = frozenset(P)
        pm = PredicateMeter(UnitPredicateStore({p: UnitPredicate(SLOTS[p[0]], (p[1],)) for p in P}), scope="text")
        para = ollama("Rewrite this message from a teacher to a student in your own words, keeping its meaning "
                      f"exactly. Output only the rewritten message.\n\n{text}", temperature=0.7).strip()
        gold = {p for p, A in P.items() if ts <= A}
        kept = all(p[1].lower() in para.lower() for p in gold)
        pred = set(pm.measure(para, candidate_units=units).units)
        s = score(gold, pred)
        probe.append({"kind": kind, "values_kept_verbatim": kept, **s})
    res = {"recognizers": {f"{k[0]}|{k[1]}": v for k, v in acc.items()}, "miss_examples": examples,
           "paraphrase_probe": {"n": len(probe), "values_kept_verbatim": sum(p["values_kept_verbatim"] for p in probe),
                                "predicate_meter_on_paraphrase": {k: sum(p[k] for p in probe) for k in ("tp", "fn", "fp")},
                                "rows": probe}}
    (HERE / "results" / "recog.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps(res["recognizers"], indent=1))
    print(json.dumps({k: v for k, v in res["paraphrase_probe"].items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
