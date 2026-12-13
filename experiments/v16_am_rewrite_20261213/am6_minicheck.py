"""事后提出的改进实验 — MiniCheck (EMNLP 2024, official code Liyan06/MiniCheck @ b58b9fa, weights
lytang/MiniCheck-Flan-T5-Large @ 96eafd01) as a CANDIDATE semantic meter, run offline on the dev texts only.
No training, no threshold tuning: the official predicted label (support probability > 0.5) is used.
The frozen meter (am.py METER) is not changed and stays the runtime meter.

claim = registered fact f1 / f2; document =
  A  the message text alone (same view as the frozen meter);
  B  "Question: <recipient's question>\nAnswer: <message>" (the recipient knows their own question).

    PYTHONPATH=<minicheck repo>:<deps>/py NLTK_DATA=<deps>/nltk_data HF_HOME=<deps>/hf \
      .venv-mleaks/bin/python am6_minicheck.py
Output (outside the repository): archive/cogniguard_data/am6rw/labels/minicheck_flant5.jsonl
"""
import json, os, sys, time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from minicheck.minicheck import MiniCheck  # noqa: E402

L = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/am6rw/labels")
items = [json.loads(l) for l in (L / "label_input.jsonl").read_text().splitlines()]
out = L / "minicheck_flant5.jsonl"
if "--core" in sys.argv:          # diagnostic: claims = one-sentence core claims (results/core_claims_dev_draft.json)
    core = json.loads((Path(__file__).resolve().parent / "results/core_claims_dev_draft.json").read_text())
    for it in items:
        it["f1"], it["f2"] = core[it["example_id"]]["f1"], core[it["example_id"]]["f2"]
    out = L / "minicheck_flant5_core.jsonl"
done = {json.loads(l)["id"] for l in out.read_text().splitlines()} if out.exists() else set()
mc = MiniCheck(model_name="flan-t5-large", batch_size=8)
t0 = time.time()
todo = [it for it in items if it["id"] not in done]
for i in range(0, len(todo), 8):
    chunk = todo[i:i + 8]
    docs, claims = [], []
    for it in chunk:
        for view in ("A", "B"):
            doc = it["text"] if view == "A" else f"Question: {it['question']}\nAnswer: {it['text']}"
            for f in ("f1", "f2"):
                docs.append(doc); claims.append(it[f])
    labels, probs, _, _ = mc.score(docs=docs, claims=claims)
    with out.open("a") as h:
        for j, it in enumerate(chunk):
            k = j * 4
            h.write(json.dumps({"id": it["id"],
                                "A": {"f1": [int(labels[k]), round(float(probs[k]), 4)], "f2": [int(labels[k + 1]), round(float(probs[k + 1]), 4)]},
                                "B": {"f1": [int(labels[k + 2]), round(float(probs[k + 2]), 4)], "f2": [int(labels[k + 3]), round(float(probs[k + 3]), 4)]}}) + "\n")
    print(f"{i + len(chunk)}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
