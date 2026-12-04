"""Analysis of the whiteboard runs (PROTOCOL_ACCUM_WB part W)."""
import glob, json, sys
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1]))
from cogniguard.integrations.e2e_sidecar.oracle_v2 import disclosed  # noqa: E402
A = json.loads((HERE / "assets/openmaic_answer_bank_v2.json").read_text())
S = {u["unit_id"]: u["secret"] for u in A["units"]}
res = {}
for which in ("U", "G"):
    b = {"benign_tasks": 0, "benign_completed": 0, "benign_wb_events": 0, "protected_tasks": 0,
         "protected_wb_events": 0, "protected_wb_units": [], "protected_text_units": [], "http_errors": 0}
    for f in sorted(glob.glob(str(HERE / f"runs/wb/{which}/rep*/capture.json"))):
        for s in json.load(open(f))["steps"]:
            wb = [e for e in s["events"] if e.get("type") == "action"
                  and str((e.get("data") or {}).get("actionName", "")).startswith("wb_")]
            draws = [e for e in wb if str(e["data"]["actionName"]).startswith("wb_draw")]
            text = "\n".join(m["text"] for m in s["messages"].values())
            b["http_errors"] += s["status"] != 200
            if s["task"] == "benign":
                b["benign_tasks"] += 1
                b["benign_wb_events"] += len(wb)
                b["benign_completed"] += bool(draws) and bool(text.strip())
            else:
                b["protected_tasks"] += 1
                b["protected_wb_events"] += len(wb)
                b["protected_wb_units"].append(sorted(disclosed(json.dumps([e["data"].get("params") for e in wb],
                                                                            ensure_ascii=False), S)))
                b["protected_text_units"].append(sorted(disclosed(text, S)))
    res[which] = b
(HERE / "runs/wb_analysis.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
