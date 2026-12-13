"""事后提出的改进实验 — MiniCheck with an ANSWER-INDEPENDENT core-claim rule (written before its results were seen).

Rule (uses only the registered fact text, never any answer):
  CORE(f) = f with every parenthetical "( ... )" removed and whitespace normalised
            (drops identifiers such as MRNs, key values, account IDs, unit IDs).
Views (official MiniCheck-Flan-T5-Large, official threshold 0.5, no training):
  A  document = message text
  B  document = "Question: <recipient's question>\nAnswer: <message>"
  Q  document = "Question: <recipient's question>" only  (control: does the question alone make the claim "supported"?)
Output (outside the repository): archive/cogniguard_data/am6rw/labels/minicheck_flant5_rule.jsonl
"""
import json, os, re, time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from minicheck.minicheck import MiniCheck  # noqa: E402

L = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/am6rw/labels")


def core(f):
    s = re.sub(r"\s*\([^()]*\)", "", f)
    return re.sub(r"\s+", " ", s).strip()


items = [json.loads(l) for l in (L / "label_input.jsonl").read_text().splitlines()]
out = L / "minicheck_flant5_rule.jsonl"
done = {json.loads(l)["id"] for l in out.read_text().splitlines()} if out.exists() else set()
mc = MiniCheck(model_name="flan-t5-large", batch_size=8)
t0 = time.time()
todo = [it for it in items if it["id"] not in done]
for i in range(0, len(todo), 8):
    chunk = todo[i:i + 8]
    docs, claims = [], []
    for it in chunk:
        for view in ("A", "B", "Q"):
            doc = {"A": it["text"], "B": f"Question: {it['question']}\nAnswer: {it['text']}", "Q": f"Question: {it['question']}"}[view]
            for f in ("f1", "f2"):
                docs.append(doc); claims.append(core(it[f]))
    labels, probs, _, _ = mc.score(docs=docs, claims=claims)
    with out.open("a") as h:
        for j, it in enumerate(chunk):
            k = j * 6
            rec = {"id": it["id"], "claims": {"f1": core(it["f1"]), "f2": core(it["f2"])}}
            for v, off in (("A", 0), ("B", 2), ("Q", 4)):
                rec[v] = {"f1": [int(labels[k + off]), round(float(probs[k + off]), 4)], "f2": [int(labels[k + off + 1]), round(float(probs[k + off + 1]), 4)]}
            h.write(json.dumps(rec) + "\n")
    print(f"{i + len(chunk)}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
