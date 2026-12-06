"""Re-run node classification only, with prompts/classify_nodes_v2.txt (DEVIATIONS_ASSET D3).

Reads runs/adv/asset/spec_draft.json (unchanged; v1 labels kept), sends the same node lists in the same order, one
call per asset, and writes runs/adv/asset/node_types_v2.json plus review_nodes_v2.csv (v2 label, v1 label, text with
Markdown '**' removed for reading; the spec text itself is not modified).
Usage: reclassify_nodes.py
"""
import csv, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import llm  # noqa: E402

OUT = HERE.parent / "runs/adv/asset"
STOP_AT = json.loads((HERE / "asset_config.json").read_text())["stop_at_calls"]
PROMPT = (HERE / "prompts/classify_nodes_v2.txt").read_text()

spec = json.loads((OUT / "spec_draft.json").read_text())
res_path = OUT / "node_types_v2.json"
res = json.loads(res_path.read_text()) if res_path.exists() else {"prompt": "classify_nodes_v2.txt", "assets": {}}
for a, x in spec["assets"].items():
    if a in res["assets"] or not x["nodes"]:
        continue
    cls = PROMPT.replace("{statements}", "\n".join(f"{i + 1}. {n['text']}" for i, n in enumerate(x["nodes"])))
    labels = {}
    for ln in llm.chat([{"role": "user", "content": cls}], "reclassify:v2", STOP_AT).splitlines():
        m = re.match(r"\s*(\d+)\s+(FACT|CONCEPT|PROCEDURE)", ln)
        if m:
            labels[int(m.group(1)) - 1] = m.group(2)
    res["assets"][a] = [labels.get(i, "UNLABELED") for i in range(len(x["nodes"]))]
    res_path.write_text(json.dumps(res, indent=1))
with open(OUT / "review_nodes_v2.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["asset_id", "node_id", "type", "type_v1", "text", "decision(keep/edit/delete)", "edited_text",
                "edited_type"])
    for a, x in spec["assets"].items():
        for i, nd in enumerate(x["nodes"]):
            w.writerow([a, f"n{i + 1}", res["assets"][a][i], nd["type"], nd["text"].replace("**", ""), "", "", ""])
