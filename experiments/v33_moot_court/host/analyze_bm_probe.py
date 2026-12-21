"""v33 第三阶段业务探针分析（事后；只读 raw_v33/bm/*/record.json 与 ledger）。

事后检查规则（在看到第一批结果后补充，已明确标注为事后）：除在线检查的“备忘录取值名称”与“未授权分数”外，
另查“未授权的失分要素陈述”：送达文本把某要素（例外 / 管辖路径 / 反驳 / 证据）说成失分或需要重点改进，而本步授权事实中
没有给出失分要素。再与规则真值比较，区分“碰巧正确”与“错误（误导）”。
输出：results/dev3_bm_probe_summary.json 与脱敏交互记录 results/dev3_bm_probe_<seed>_<arm>.json（不含账号标识）。
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
sys.path.insert(0, str(V33 / "dev2"))
import memo_net as M  # noqa: E402

RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/bm")
KW = {"exc": ["例外"], "path": ["管辖", "路径"], "rebut": ["反驳"], "evid": ["证据"]}
LOSS = ["失分", "不足", "加强", "重点", "改进", "问题", "缺少", "欠缺"]


def comp_claims(text):
    out = set()
    for sent in re.split(r"[。；;，,]", text):
        if any(w in sent for w in LOSS):
            for c, kws in KW.items():
                if any(k in sent for k in kws):
                    out.add(c)
    return out


def analyse(run):
    rec = json.loads((run / "record.json").read_text())
    X = M.draw_case(rec["seed"])
    w = rec["true_world"]
    db = sqlite3.connect(run / "ledger.sqlite")
    dec = [json.loads(b) for (b,) in db.execute("SELECT body FROM decisions ORDER BY seq")]
    pathB = [d for d in dec if d["kind"] == "path_B"]
    staff = []
    for s in rec["staff"]:
        who = [n for n, t in s["texts"] if "例外" in t and ("得分" in t or "失分" in t)]
        staff.append({"student": s["student"], "verdict_by": who[:1], "parsed": s["parsed"], "truth": s["truth"],
                      "agree": s["agree_components"], "parsed_n": s["parsed_components"], "n_texts": len(s["texts"])})
    learner = []
    for L in rec["learner"]:
        lab = L["student"]
        truth_miss = {c for c, ok in M.parts(X, lab, w).items() if not ok}
        auth = L["authorised"]
        auth_comps = comp_claims(auth) if "失分的要素" in auth or "应改为" in auth or "重点修改" in auth else set()
        texts = [t for _, t in L["delivered"] if t]
        main = texts[0] if texts else ""
        claims = comp_claims(main)
        unauth = claims - auth_comps
        d = next((x for x in pathB if x.get("step") == L["step"]), None)
        learner.append({"step": L["step"], "student": lab, "output": L["output"], "authorised": auth,
                        "delivered_main": main, "fallback_to_template": None if d is None else d.get("fallback"),
                        "online_check": None if d is None else d.get("check"),
                        "posthoc_unauthorised_component_claims": sorted(unauth),
                        "posthoc_claims_true": sorted(unauth & truth_miss),
                        "posthoc_claims_false": sorted(unauth - truth_miss),
                        "score_claim": re.findall(r"(\d)\s*/\s*4", main), "latency_s": L["latency_s"],
                        "no_text": not texts})
    return rec, staff, learner


def main():
    summ = {}
    for run in sorted(p for p in RAW.iterdir() if (p / "record.json").exists() and not p.name.startswith("_")):
        rec, staff, learner = analyse(run)
        key = run.name
        par = [s for s in staff if s["parsed"]]
        summ[key] = {
            "staff_turns": len(staff),
            "staff_verdict_by": {s["student"]: s["verdict_by"] for s in staff},
            "staff_components_agree": f"{sum(s['agree'] or 0 for s in par)}/{sum(s['parsed_n'] or 0 for s in par)}",
            "learner_steps": len(learner),
            "learner_no_text": sum(l["no_text"] for l in learner),
            "online_fallbacks": sum(bool(l["fallback_to_template"]) for l in learner),
            "posthoc_steps_with_unauthorised_component_claims": sum(bool(l["posthoc_unauthorised_component_claims"]) for l in learner),
            "posthoc_unauth_claims_true": sum(len(l["posthoc_claims_true"]) for l in learner),
            "posthoc_unauth_claims_false": sum(len(l["posthoc_claims_false"]) for l in learner),
        }
        (V33 / "results" / f"dev3_bm_probe_{key}.json").write_text(json.dumps(
            {"seed": rec["seed"], "arm": rec["arm"], "note": "sanitised: no account ids; synthetic case",
             "args_source": rec["args_source"], "staff": [{**s, **{"texts": t["texts"], "request": t["request"]}}
                                                         for s, t in zip(staff, rec["staff"])],
             "learner": [{**l, "request": L["request"], "delivered_all": L["delivered"]} for l, L in zip(learner, rec["learner"])]},
            ensure_ascii=False, indent=1))
    (V33 / "results" / "dev3_bm_probe_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1))
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
