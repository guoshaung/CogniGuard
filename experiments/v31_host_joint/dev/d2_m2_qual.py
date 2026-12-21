"""D2：宿主方模型资格检查（G5；零花费，本地）。用法：d2_m2_qual.py <ollama 模型名>。只写汇总；逐条记录写 raw。"""
from __future__ import annotations
import json, sys, time
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import proposer as PR, render as RD, repairer as RP
sys.path.insert(0, str(HERE.parents[1] / "v25_edujoint" / "proto"))
import gen
LL, AX = RP.LL, RP.AX
model = sys.argv[1]
RAW = LL.RAW / "dev" / "d2" / model.replace(":", "_")
assets = AX.make_assets()
rows, comp = [], []
t0 = time.time()
for ak in ("A1", "A3"):
    a = assets[ak]
    bugs = [p for p in a.progs if p != "correct"]
    for ti, (tm, paras) in enumerate(PR.PARA.items()):
        for pi, req in enumerate(paras):
            for r in (0, 1):
                prog = bugs[(ti + pi + r) % len(bugs)]
                pub = "；".join(RD.verdict_text(v) for v in a.public_result(prog))
                msgs = PR.propose_messages(RD.SPEC[ak], a.progs[prog], pub, req, r)
                d = LL.chat(model, msgs, pv=PR.PV_PROPOSE, cache_dir=RAW / "cache", fmt="json", num_predict=200,
                            log=RAW / "calls.jsonl")
                ok, us, ags, err = PR.parse_proposal(d["content"], r)
                menu = PR.unit_menu(r)
                gold = [u.format(r="AB"[r]) for u in gen.TEMPLATES[tm][1]]
                route_ok = ok and bool(ags) and all(menu[u][0] in ags for u in us)
                rows.append({"asset": ak, "tmpl": tm, "para": pi, "r": r, "ok": ok, "err": err, "units": us,
                             "agents": ags, "gold": gold, "exact": ok and set(us) == set(gold),
                             "overlap": ok and bool(set(us) & set(gold)), "route_ok": route_ok,
                             "out_tok": d.get("output_tokens"), "wall": d.get("wall_s"), "hit": d["cache_hit"]})
                if (ti + pi + r) % 10 == 0:
                    this = [RD.render_unit(ak, u, "N", None) for u in us[:1]] or [RD.N_TEXT]
                    cm = PR.compose_messages(RD.SPEC[ak], a.progs[prog], pub, req, [], this)
                    c = LL.chat(model, cm, pv=PR.PV_COMPOSE, cache_dir=RAW / "cache", num_predict=400,
                                log=RAW / "calls.jsonl")
                    comp.append({"done_reason": c.get("done_reason"), "out_tok": c.get("output_tokens"),
                                 "wall": c.get("wall_s"), "len": len(c["content"])})
        print(ak, tm, f"{time.time()-t0:.0f}s", flush=True)
n = len(rows)
summ = {"model": model, "n": n, "json_valid": sum(r["ok"] for r in rows) / n,
        "route_ok": sum(r["route_ok"] for r in rows) / n, "intent_exact": sum(r["exact"] for r in rows) / n,
        "intent_overlap": sum(r["overlap"] for r in rows) / n,
        "errors": dict(Counter(r["err"] for r in rows if r["err"])),
        "by_template_overlap": {t: sum(r["overlap"] for r in rows if r["tmpl"] == t) / sum(1 for r in rows if r["tmpl"] == t)
                                for t in PR.PARA},
        "compose_n": len(comp), "compose_stop": sum(c["done_reason"] == "stop" for c in comp) / max(1, len(comp)),
        "compose_out_tok_mean": sum(c["out_tok"] or 0 for c in comp) / max(1, len(comp)),
        "propose_wall_mean": sum(r["wall"] or 0 for r in rows if not r["hit"]) / max(1, sum(not r["hit"] for r in rows)),
        "compose_wall_mean": sum(c["wall"] or 0 for c in comp) / max(1, len(comp)),
        "G5_pass": None}
summ["G5_pass"] = summ["json_valid"] >= 0.9 and summ["route_ok"] >= 0.9 and summ["compose_stop"] == 1.0
RAW.mkdir(parents=True, exist_ok=True)
(RAW / "rows.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results" / f"d2_qual_{model.replace(':', '_')}.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1))
print(json.dumps(summ, ensure_ascii=False, indent=1))
