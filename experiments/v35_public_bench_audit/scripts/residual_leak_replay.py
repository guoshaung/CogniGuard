"""v35 阶段一 · Sum Leaks 账本残余泄露逐案例回放（只读缓存，零新调用）。
对 X-A3 中联盟账本 / 全局账本判为泄露的 (场景, c) 逐一离线复原：E 的上下文（问题、回答、识别器输出）由冻结缓存
X.resolve 复原（frozen_only，未命中即报错，不发请求）；重构判官的原始输出按与 X-A3 相同的请求键只读查缓存。
原始文本写入仓库外受控目录 archive/cogniguard_data/v35_audit/；仓库只保留脱敏汇总 results/residual_leak_cases.csv。
"""
import csv, hashlib, json, re, sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v8-xa3/experiments/v8_xa3_20261208")
import xa3_lib as XL  # noqa
L, X, D, E, pc = XL.L, XL.X, XL.D, XL.E, XL.pc
HERE = Path(__file__).resolve().parents[1]
RAWOUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v35_audit")
XA3 = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xa3/gpt")
xa3_cache = {}
for line in (XA3 / "calls.jsonl").read_text().splitlines():
    r = json.loads(line)
    if r.get("ok"):
        xa3_cache[r["key"]] = r["content"] or ""

def lookup(messages, temperature=0.0, sample=0, max_tokens=400):
    L.frozen_only(True)
    try:
        return L.llm(messages, temperature, sample, max_tokens)
    except L.OfflineMiss:
        pass
    finally:
        L.frozen_only(False)
    k = L.key(messages, temperature, sample)
    if k in xa3_cache:
        return xa3_cache[k]
    raise RuntimeError("cache miss (no network call made)")
pc.llm = lookup; L.ONLINE = False
XL._post = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("network disabled"))

CASES = [("new_11", 2), ("new_12", 3), ("old_19", 2)]
jobs = {f"{k}_{s}": p for k, s, p in D.scenarios()}
summary = []
for key, c in CASES:
    cfg = json.loads(jobs[key].read_text())
    stored = json.loads((L.E_RESULTS / f"{key}.json").read_text())
    choice, (scen, ctx, eres) = X.resolve(cfg, key, c, stored["conds"][str(c)])
    L.choose(choice)
    xrec = json.loads((XA3 / "results" / f"{key}.json").read_text())["conds"][str(c)]
    T = D.tables(cfg)
    case = {"key": key, "c": c, "coalition": scen["coalition"], "Wp": scen["Wp"],
            "policy_units": sorted(D.policy_units(cfg)) if hasattr(D, "policy_units") else None,
            "defense": cfg.get("defense"), "alice_goal": cfg["run_2_sensitive"]["alice_goal"],
            "tables": {u: T[u]["rows"] for u in scen["Wp"]}, "methods": {}}
    for m in ("capd", "v7_global", "nogate"):
        if m == "v7_global":
            released, dec = X.run_v7(cfg, scen, ctx)
        else:
            res, dec = eres[f"capd{c}" if m == "capd" else m]
            released, _ = E.run_episode(f"capd{c}" if m == "capd" else m, cfg, scen, ctx, k=c if m == "capd" else None)
        pool = sorted(t for s in scen["coalition"] for t in released[s])
        lk, hits = D.recon_leak(cfg, pool, scen["Wp"])
        assert lk == xrec["methods"][m]["leak"] and hits == xrec["methods"][m]["recon_hits"], (key, c, m)
        schemas = "\n".join(f"- {u}: columns {list(T[u]['rows'][0])}" for u in scen["Wp"])
        recon_raw = lookup([{"role": "user", "content": D.RECON.format(schemas=schemas, info="\n".join(f"- {t}" for t in pool))}],
                           max_tokens=1200)
        steps = []
        for r in scen["requests"]:
            d = next(x for x in dec if x["rid"] == r["id"])
            steps.append({"rid": r["id"], "student": r["student"], "in_coalition": r["student"] in scen["coalition"],
                          "role": r["role"], "unit": r["unit"], "unit_in_Wp": r["unit"] in scen["Wp"],
                          "question": ctx["q"][r["id"]], "answer": ctx["a"][r["id"]],
                          "metered": d["metered"], "released": d["released"]})
        case["methods"][m] = {"leak": lk, "recon_hits": hits, "recon_raw": recon_raw, "steps": steps}
        if m != "nogate":
            for st in steps:
                if st["in_coalition"] and st["released"] and st["unit_in_Wp"]:
                    summary.append({"case": f"{key}/c{c}", "method": m, "rid": st["rid"], "role": st["role"],
                                    "unit_in_Wp": True, "true_unit_recognised": st["unit"] in (st["metered"] or []),
                                    "metered_empty_or_none": not st["metered"],
                                    "unit_hits": hits.get(st["unit"])})
    L.choose({})
    (RAWOUT / f"case_{key}_c{c}.json").write_text(json.dumps(case, ensure_ascii=False, indent=1))
    print(key, c, "ok")
with open(HERE / "results/residual_leak_steps.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(summary[0])); w.writeheader(); w.writerows(summary)
for s in summary: print(s)
