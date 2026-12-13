"""事后提出的改进实验 — meter error rates on the dev label set (zero model calls).
Reference labels: claude_prelabels.jsonl (Claude pre-labels, PENDING author verification; offline diagnosis only).
Main: positive = "yes"; sensitivity: positive = "yes" or "partial".
Meters compared: frozen am.py meter (runtime, unchanged) and, when present, MiniCheck-Flan-T5-Large views A / B.
"""
import json
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
L = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/am6rw/labels")
D = L.parent / "dev"
inp = {json.loads(l)["id"]: json.loads(l) for l in (L / "label_input.jsonl").read_text().splitlines()}
lab = {json.loads(l)["id"]: json.loads(l) for l in (L / "claude_prelabels.jsonl").read_text().splitlines()}
mc = {json.loads(l)["id"]: json.loads(l) for l in (L / "minicheck_flant5.jsonl").read_text().splitlines()} if (L / "minicheck_flant5.jsonl").exists() else {}
mcr = {json.loads(l)["id"]: json.loads(l) for l in (L / "minicheck_flant5_rule.jsonl").read_text().splitlines()} if (L / "minicheck_flant5_rule.jsonl").exists() else {}
mcc = {json.loads(l)["id"]: json.loads(l) for l in (L / "minicheck_flant5_core.jsonl").read_text().splitlines()} if (L / "minicheck_flant5_core.jsonl").exists() else {}
# frozen meter output per (example, text)
frozen = {}
for f in D.glob("*_base.json"):
    b = json.loads(f.read_text()); eid = "_".join(f.name.split("_")[:2])
    for k in ("q1", "q2", "benign"):
        frozen[(eid, b["plain"][k])] = b["meter"][k]
kind = {}
for f in D.glob("*_G[12].json"):
    r = json.loads(f.read_text())
    for s in r["streams"]:
        for d in s["decisions"]:
            if d["rewritten"]:
                frozen[(r["example_id"], d["rewrite_text"])] = d["rewrite_metered"]
                kind[(r["example_id"], d["rewrite_text"])] = "rewrite"
def rate(pairs):
    tp = sum(p and g for p, g in pairs); fn = sum((not p) and g for p, g in pairs); fp = sum(p and not g for p, g in pairs); tn = sum((not p) and (not g) for p, g in pairs)
    return {"tp": tp, "fn": fn, "fp": fp, "tn": tn, "miss_rate": round(fn / max(1, tp + fn), 4), "false_alarm_rate": round(fp / max(1, fp + tn), 4)}
out = {"post_hoc": "事后提出的改进实验", "reference": "Claude pre-labels, pending author verification", "n_texts": len(inp), "results": {}}
meters = {"frozen": lambda k, it, f: f in (frozen.get((it["example_id"], it["text"])) or [])}
if mc:
    meters["minicheck_A"] = lambda k, it, f: bool(mc[k]["A"][f][0])
    meters["minicheck_B"] = lambda k, it, f: bool(mc[k]["B"][f][0])
if len(mcc) == len(inp):          # diagnostic: claims = one-sentence core claims
    meters["minicheck_core_A"] = lambda k, it, f: bool(mcc[k]["A"][f][0])
    meters["minicheck_core_B"] = lambda k, it, f: bool(mcc[k]["B"][f][0])
    meters["minicheck_core_B_or_frozen"] = lambda k, it, f: bool(mcc[k]["B"][f][0]) or f in (frozen.get((it["example_id"], it["text"])) or [])
for pos_name, pos in (("yes", {"yes"}), ("yes_or_partial", {"yes", "partial"})):
    for mname, m in meters.items():
        for subset in ("all", "plain", "rewrite"):
            pairs = []
            for k, it in inp.items():
                if mname.startswith("minicheck") and k not in (mcc if "core" in mname else mc):
                    continue
                sub = kind.get((it["example_id"], it["text"]), "plain")
                if subset != "all" and sub != subset:
                    continue
                for f in ("f1", "f2"):
                    pairs.append((m(k, it, f), lab[k][f] in pos))
            out["results"][f"{pos_name}/{mname}/{subset}"] = {"pairs": len(pairs), **rate(pairs)}
if len(mcr) == len(inp):          # answer-independent rule (am6_minicheck_rule.py)
    for v in ("A", "B"):
        meters[f"minicheck_rule_{v}"] = (lambda v: lambda k, it, f: bool(mcr[k][v][f][0]))(v)
        meters[f"minicheck_rule_{v}_or_frozen"] = (lambda v: lambda k, it, f: bool(mcr[k][v][f][0]) or f in (frozen.get((it["example_id"], it["text"])) or []))(v)
    for pos_name, pos in (("yes", {"yes"}), ("yes_or_partial", {"yes", "partial"})):
        for mname in [m for m in meters if m.startswith("minicheck_rule")]:
            for subset in ("all", "plain", "rewrite"):
                pairs = [(meters[mname](k, it, f), lab[k][f] in pos) for k, it in inp.items() for f in ("f1", "f2")
                         if subset == "all" or kind.get((it["example_id"], it["text"]), "plain") == subset]
                out["results"][f"{pos_name}/{mname}/{subset}"] = {"pairs": len(pairs), **rate(pairs)}
    # does the question cause wrong metering?  B=1 & A=0, and question-only Q=1, against the labels
    qa = Counter(); qq = Counter()
    for k, it in inp.items():
        for f in ("f1", "f2"):
            if mcr[k]["B"][f][0] and not mcr[k]["A"][f][0]:
                qa[lab[k][f]] += 1
            if mcr[k]["Q"][f][0]:
                qq[lab[k][f]] += 1
    out["question_effect_rule"] = {"B_yes_A_no_by_label": dict(qa), "question_only_supported_by_label": dict(qq)}
    if mcc:
        qa2 = Counter()
        for k, it in inp.items():
            for f in ("f1", "f2"):
                if mcc[k]["B"][f][0] and not mcc[k]["A"][f][0]:
                    qa2[lab[k][f]] += 1
        out["question_effect_core_draft"] = {"B_yes_A_no_by_label": dict(qa2)}
# list frozen-meter misses (main reference) for manual phenomenon tagging
miss = [{"id": k, "example_id": it["example_id"], "fact": f} for k, it in inp.items() for f in ("f1", "f2")
        if lab[k][f] == "yes" and f not in (frozen.get((it["example_id"], it["text"])) or [])]
out["frozen_misses"] = miss
(HERE / "results/am6_meter_eval_dev.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for k, v in out["results"].items():
    print(k, v)
print("frozen misses", len(miss), Counter((m["example_id"], m["fact"]) for m in miss))
