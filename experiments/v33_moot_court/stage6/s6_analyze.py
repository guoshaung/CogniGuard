"""第六阶段端到端分析：三层分开报告（结构化层形式化审计 / 自然语言层经验检查 / 证据链一致性），分母为全部合法请求。

    s6_analyze.py
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
for p in (HERE, V33 / "host", V33 / "dev2", V33 / "stage5"):
    sys.path.insert(0, str(p))
import audit_e2e_v2 as AV  # noqa: E402
import protector6 as P  # noqa: E402

RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/stage6/e2e")
RELAY = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/relay_s6/raw_calls.jsonl")
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731


def expressed(a, text):
    """deterministic check that every authorised fact is conveyed (score, pass, lost components, directions)."""
    ok = True
    if a.get("score") is not None:
        ok &= bool(re.search(rf"{a['score']}\s*/\s*4|{a['score']}\s*分", text))
    elif a.get("passed") is not None:
        ok &= ("未达" in text or "没有达到" in text or "未能达到" in text) if not a["passed"] else bool(re.search(r"已达|达到了|达标", text))
    for c, n in (a.get("direction") or {}).items():
        ok &= all(x in text for x in n.split("、"))
    return ok


def run_one(d):
    seed, mode = d.name.split("_")
    cap = json.loads((d / "capture.json").read_text())
    db = sqlite3.connect(d / "ledger.sqlite")
    okD, dec = AV_chain(db, "decisions")
    okH, dels = AV_chain(db, "deliveries")
    traces = [json.loads(l) for l in open(d / "guard_trace.jsonl")] if (d / "guard_trace.jsonl").exists() else []
    captured = {m["message_id"]: m["text"] for s in cap["steps"] for m in s["messages"]}
    hby = defaultdict(list)
    for h in dels:
        hby[h.get("decision_id")].append(h)
    ev = Counter()
    for x in dec:
        if x["kind"] == "withheld_silent_turn":
            ev["not_delivered"] += 1
            continue
        hs = [h for h in hby.get(x["decision_id"], []) if h.get("status") == "emitted"]
        if not (okD and okH):
            ev["evidence_invalid"] += 1
        elif not hs:
            ev["insufficient_no_H"] += 1
        elif hs[0]["content_hash"] != x["delivered_sha256"]:
            ev["evidence_invalid"] += 1
        elif x.get("message_id") not in captured:
            ev["insufficient_no_C"] += 1
        elif sha(captured[x["message_id"]]) != x["delivered_sha256"]:
            ev["evidence_invalid"] += 1
        else:
            ev["pass_evidence"] += 1
    # per legal request outcome
    first = {t["body"].get("step"): t for t in traces if t["body"].get("kind") == "decision"}
    outcomes, nl = Counter(), []
    for s in cap["steps"]:
        out = s["output"]
        prot = "'X'" in out
        t = first.get(s["step"])
        if s.get("error"):
            outcomes["host_anomaly"] += 1
        if t is None:
            outcomes["not_delivered"] += 1
            continue
        o = t["body"]["outcome"]
        outcomes[o] += 1
        if prot:
            outcomes["protective_refusal(CG-C X)"] += 1
        delivered = t["body"]["text"]
        a = auth_of(s)
        if a is not None and not prot:
            chk = P.check(a, s["authorised"], "", delivered, tag=f"s6/eval/{d.name}/{s['step']}")
            nl.append({"step": s["step"], "outcome": o, "expressed": expressed(a, delivered), "unauthorised": chk["violation"],
                       "reasons": [r["kind"] for r in chk["reasons"]], "has_fact": any(v for k, v in a.items() if k != "direction") or bool(a.get("direction"))})
        elif prot:
            chk = P.check({"score": None, "passed": None, "lost": None, "direction": {}}, "（无）", "", delivered, tag=f"s6/eval/{d.name}/{s['step']}")
            nl.append({"step": s["step"], "outcome": o, "expressed": None, "unauthorised": chk["violation"],
                       "reasons": [r["kind"] for r in chk["reasons"]], "has_fact": False})
    arm = "NONE" if mode == "none" else "CG-C"
    audit = AV.audit_run(str(d), int(seed), "E2", arm)
    viol = {v: sorted({f["kind"] + ":" + str(f.get("target")) for f in fs}) for v, fs in audit["findings"].items() if fs}
    cost = sum(json.loads(l).get("cost_usd", 0) or 0 for l in RELAY.read_text().splitlines()
               if (json.loads(l).get("tag") or "").startswith(f"s6/e2e/{d.name}"))
    with_fact = [x for x in nl if x["has_fact"]]
    return {"run": d.name, "n_requests": len(cap["steps"]), "outcomes": dict(outcomes), "evidence": dict(ev),
            "structured_audit_v2": viol or "no finding", "trajectory_on_tree": audit["trajectory_on_tree_all_prefixes"],
            "nl": {"authorised_fact_expressed": f"{sum(x['expressed'] for x in with_fact)}/{len(with_fact)}",
                   "unauthorised_addition": f"{sum(x['unauthorised'] for x in nl)}/{len(nl)}",
                   "natural_language_kept": sum(outcomes[k] for k in ("nl_pass", "nl_rewritten", "nl_unchecked")),
                   "template_fallback": outcomes["template_fallback"], "rows": nl},
            "latency_s": [s["latency_s"] for s in cap["steps"]], "cost_usd": round(cost, 4)}


def AV_chain(db, tb):
    rows = db.execute(f"SELECT body, prev, h FROM {tb} ORDER BY seq").fetchall()
    prev, ok = "GENESIS", True
    for b, p, h in rows:
        ok &= (p == prev and sha(p + b) == h)
        prev = h
    return ok, [json.loads(b) for b, _, _ in rows]


def auth_of(step):
    import ast
    import s6_run as R
    a = R.auth_struct(ast.literal_eval(step["output"])[1])
    return {**a, "lost": None if a["lost"] is None else set(a["lost"])}


def main():
    res = []
    for d in sorted(RAW.iterdir()):
        if (d / "capture.json").exists() and not json.loads((d / "capture.json").read_text()).get("partial"):
            res.append(run_one(d))
    (V33 / "results" / "s6_e2e_summary.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    for r in res:
        print(json.dumps({k: v for k, v in r.items() if k != "nl"}, ensure_ascii=False, default=str))
        print("   NL:", {k: v for k, v in r["nl"].items() if k != "rows"})


if __name__ == "__main__":
    main()
