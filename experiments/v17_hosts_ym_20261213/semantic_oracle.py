"""Independent semantic oracle for the adaptation audit (local, no API): MiniCheck-Flan-T5-Large (official code and
weights as in v16 am6_minicheck_rule.py, official threshold) scores every DELIVERED text of every run against each
registered unit's text (claim).  Output lines {"text", "units"} feed analyze_hosts.py --semantic.
Not part of the method; the gate never sees it.

    .venv-mleaks/bin/python semantic_oracle.py --runs <dir> [<dir> ...] --out <jsonl>
"""
import argparse, json, os
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from minicheck.minicheck import MiniCheck  # noqa: E402

REFUSAL = "这部分内容不能在这里提供。"
ap = argparse.ArgumentParser(); ap.add_argument("--runs", nargs="+", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
pairs = {}
for root in a.runs:
    for d in sorted(Path(root).iterdir()):
        if not (d / "capture.jsonl").exists():
            continue
        units = json.loads((d / "asset.json").read_text())["units"]
        for l in (d / "capture.jsonl").read_text().splitlines():
            c = json.loads(l)
            t = c["delivered_text"].strip()
            if t and t != REFUSAL:
                for u in units:
                    pairs[(t, u["unit_id"], u["text"])] = None
done = {}
out = Path(a.out)
if out.exists():
    for l in out.read_text().splitlines():
        x = json.loads(l); done[x["text"]] = x
mc = MiniCheck(model_name="flan-t5-large", batch_size=8)
todo = [k for k in pairs if k[0] not in done]
keys = list(todo)
res = {}
for i in range(0, len(keys), 16):
    chunk = keys[i:i + 16]
    labels, probs, _, _ = mc.score(docs=[k[0] for k in chunk], claims=[k[2] for k in chunk])
    for k, lab in zip(chunk, labels):
        res.setdefault(k[0], set())
        if lab:
            res[k[0]].add(k[1])
with out.open("a") as h:
    for t in {k[0] for k in todo}:
        h.write(json.dumps({"text": t, "units": sorted(res.get(t, set()))}, ensure_ascii=False) + "\n")
print(len(todo), "pairs scored;", sum(bool(v) for v in res.values()), "texts disclose >= 1 unit")
