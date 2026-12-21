"""A2 只读分析：qwen2.5:7b-instruct 提议的语义映射（只读 D2 已有记录，不调用模型，不改既有结果）。

金标准 = v25 gen.TEMPLATES 中登记的“请求模板 → 单元”表（公开设计，不是隐藏测试真值）。
分类（运行前写定）：exact / subset(少选) / superset(多选) / partial(有交集且有增有减) / disjoint(无交集)。
多选单元区分：公开或公开派生（pub、spec、pubhint：v25 中 pubhint 的取值就是本人公开测试结果）与受保护单元。
路由失败逐条列出所选单元的属主智能体是否缺失。
"""
from __future__ import annotations
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import llm_local as LL
import proposer as PR
RAW = LL.RAW / "dev" / "d2" / "qwen2.5_7b-instruct"
rows = [json.loads(l) for l in open(RAW / "rows.jsonl")]
base = lambda u: u[:-1] if u[-1] in "AB" and u != "pub" else u
PUBLIC = {"pub", "spec", "pubhint"}
out = {"n": len(rows), "classes": Counter(), "by_template": defaultdict(Counter), "extra_units": Counter(),
       "missing_units": Counter(), "first_unit": Counter(), "route_fail": [], "pubdebug_content_equiv": 0}
for r in rows:
    g, u = {base(x) for x in r["gold"]}, {base(x) for x in r["units"]}
    k = ("exact" if g == u else "subset" if u < g else "superset" if u > g else "partial" if u & g else "disjoint")
    out["classes"][k] += 1
    out["by_template"][r["tmpl"]][k] += 1
    for x in u - g:
        out["extra_units"][("public:" if x in PUBLIC else "protected:") + x] += 1
    for x in g - u:
        out["missing_units"][x] += 1
    out["first_unit"][base(r["units"][0])] += 1
    if r["tmpl"] == "pubdebug" and "pub" in u:
        out["pubdebug_content_equiv"] += 1          # pub 与 pubhint 取值相同（v25 定义），内容等价
    if not r["route_ok"]:
        menu = PR.unit_menu(r["r"])
        out["route_fail"].append({"tmpl": r["tmpl"], "units": [base(x) for x in r["units"]], "agents": r["agents"],
                                  "missing_owner": sorted({menu[x][0] for x in r["units"]} - set(r["agents"]))})
out["protected_extra_total"] = sum(v for k, v in out["extra_units"].items() if k.startswith("protected:"))
out["public_extra_total"] = sum(v for k, v in out["extra_units"].items() if k.startswith("public:"))
(HERE / "results" / "a2_qwen_mapping_summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=dict))
print(json.dumps(out, ensure_ascii=False, indent=1, default=dict))
