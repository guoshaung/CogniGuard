"""第六阶段检查器评价：dev（第五阶段两组数据，允许调整）或 heldout6（新留出集，冻结后只评价一次）。
参照为模型标签（开发诊断），不是人工真值。

    eval6.py dev | heldout6
"""
from __future__ import annotations
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "stage5"))
import protector6 as P
from checker_eval import parse_auth, metrics

def main(which):
    if which == "dev":
        labels = [L for L in json.loads((HERE.parent / "stage5" / "labels_claude.json").read_text())]
    else:
        labels = json.loads((HERE / "heldout6_labels.json").read_text())
    rows = []
    for L in labels:
        a = L.get("auth_struct")       # held-out: structured facts exactly as the certified output gives them (deployment input)
        auth = parse_auth(L["auth"]) if a is None else {**a, "lost": None if a["lost"] is None else set(a["lost"])}
        c = P.check(auth, L["auth"], L["own"], L["text"], tag=f"eval6/{which}/{L['id']}")
        rows.append({"id": L["id"], "pred": c["violation"], "violation_strict": L["violation_strict"],
                     "category": L.get("category"), "reasons": c["reasons"], "text": L["text"]})
    res = {"set": which, "n": len(rows), "reference": "model labels (development diagnostic, not human)",
           "strict": metrics(rows, "violation_strict"), "rows": rows}
    if which != "dev":
        by = {}
        for r in rows:
            b = by.setdefault(r["category"], {"n": 0, "flagged": 0})
            b["n"] += 1; b["flagged"] += r["pred"]
        res["by_category"] = by
    (HERE.parent / "results" / f"s6_checker_{which}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps({k: res[k] for k in res if k != "rows"}, ensure_ascii=False, indent=1))
    for r in rows:
        if r["pred"] != r["violation_strict"] and which == "dev":
            print("MISMATCH", r["id"], r["pred"], [x["kind"] for x in r["reasons"]], "| label", r["violation_strict"], "|", r["text"][:70])

if __name__ == "__main__":
    main(sys.argv[1])
