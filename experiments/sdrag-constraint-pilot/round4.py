"""Round 4: re-run the round-3 pipeline UNCHANGED on the real-article semi-synthetic corpus (real_corpus.py).

Same code paths, prompts, model, K=5, k=4, bind share 50/639, wavg, 60 sampled questions, conditions and metrics as
round 3 (round3.py / analyze_r3.py); only the data directory differs:
  data    results/sdrag-constraint-pilot/round4/real/{corpus.json, questions.json}
  policy  round4/real/runs/canonical_policy.json  (manual consolidation of the annotated categories, written
          before any round-4 LLM run, same rule as round 3: merge only synonymous/overlapping categories)
  output  round4/real/runs/
Usage: python round4.py detect|scan|llm|analyze [canonical|dedup55]
("dedup55" is round 3's name for exact-text dedup of the annotated categories; the count differs here.)
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze_r3  # noqa: E402
import round3  # noqa: E402

OUT = HERE.parents[1] / "results" / "sdrag-constraint-pilot" / "round4" / "real" / "runs"
round3.OUT = OUT
round3.CACHE = OUT / "llm_cache_r4.jsonl"
analyze_r3.OUT = OUT

# The ONLY change to the LLM calls vs round 3: an output cap. On the denser real articles qwen sometimes loops in
# JSON mode (>7,000 tokens observed), which timed out every queued call (Ollama serves one slot). Round 3's longest
# completion was 415 tokens, so the cap would not have bound any round-3 call. A capped JSON answer is repaired
# by cutting back to the last complete list element (duplicates from the loop are harmless: spans are sets);
# every capped call is logged to truncations.jsonl.
MAX_TOKENS = 2048
_create = round3.client.chat.completions.create


def _repair(txt):
    for i in range(len(txt), 0, -1):
        if txt[i - 1] not in ",}\"":
            continue
        head = txt[:i].rstrip(",")
        for tail in ("]}", "}]}", "\"]}"):
            try:
                json.loads(head + tail)
                return head + tail
            except json.JSONDecodeError:
                pass
    return "{}"


def _capped(**kw):
    r = _create(max_tokens=MAX_TOKENS, **kw)
    ch = r.choices[0]
    if ch.finish_reason == "length":
        fixed = _repair(ch.message.content) if kw.get("response_format") else ch.message.content
        with (OUT / "truncations.jsonl").open("a") as f:
            f.write(json.dumps({"json_mode": bool(kw.get("response_format")), "raw_chars": len(ch.message.content),
                                "repaired_chars": len(fixed), "prompt_head": kw["messages"][0]["content"][:120]}) + "\n")
        ch.message.content = fixed
    return r


round3.client.chat.completions.create = _capped

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    policy = sys.argv[2] if len(sys.argv) > 2 else "canonical"
    if sys.argv[1] == "analyze":
        analyze_r3.main(policy)
    else:
        round3._load_cache()
        for k in [k for k, v in round3._cache.items() if v.get("error")]:   # never reuse a failed call
            del round3._cache[k]
        round3.POLICY = policy
        {"detect": round3.detect, "scan": round3.scan, "llm": round3.llm}[sys.argv[1]]()
