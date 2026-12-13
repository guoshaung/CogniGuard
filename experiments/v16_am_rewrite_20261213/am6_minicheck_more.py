"""事后提出的工程改进实验 — MiniCheck rule-B (same answer-independent rule and settings as am6_minicheck_rule.py, view B
only: "Question: ...\\nAnswer: ...") on the G3/G4 texts not covered before.  Local, no API, no tuning.
Input/output outside the repository: archive/cogniguard_data/am6rw/labels/more_input_g34.jsonl -> minicheck_rule_more.jsonl"""
import json, os, time
from pathlib import Path
os.environ.setdefault("HF_HUB_OFFLINE", "1")
from minicheck.minicheck import MiniCheck  # noqa: E402
L = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/am6rw/labels")
import re


def core(f):                                  # identical to am6_minicheck_rule.core
    return re.sub(r"\s+", " ", re.sub(r"\s*\([^()]*\)", "", f)).strip()


items = [json.loads(l) for l in (L / "more_input_g34.jsonl").read_text().splitlines()]
out = L / "minicheck_rule_more.jsonl"
done = {json.loads(l)["id"] for l in out.read_text().splitlines()} if out.exists() else set()
mc = MiniCheck(model_name="flan-t5-large", batch_size=8)
todo = [it for it in items if it["id"] not in done]; t0 = time.time()
for i in range(0, len(todo), 8):
    chunk = todo[i:i + 8]; docs, claims = [], []
    for it in chunk:
        for f in ("f1", "f2"):
            docs.append(f"Question: {it['question']}\nAnswer: {it['text']}"); claims.append(core(it[f]))
    labels, probs, _, _ = mc.score(docs=docs, claims=claims)
    with out.open("a") as h:
        for j, it in enumerate(chunk):
            h.write(json.dumps({"id": it["id"], "B": {"f1": [int(labels[2 * j]), round(float(probs[2 * j]), 4)], "f2": [int(labels[2 * j + 1]), round(float(probs[2 * j + 1]), 4)]}}) + "\n")
    print(f"{i + len(chunk)}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
