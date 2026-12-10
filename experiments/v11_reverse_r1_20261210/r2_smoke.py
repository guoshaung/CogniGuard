"""X-R2 20-user smoke (draft v2 section 11; NOT a result, no formal run).  Language-model downstream, yes/no output,
scored by script against the label; empirical attacker measured with gpt-5.6-terra and with local ollama qwen2.5:7b.

    python -m experiments.v11_reverse_r1_20261210.r2_smoke selfcheck | run | report

Everything the draft does not fix is PROVISIONAL and listed in results/SMOKE_R2.md (prompts, one setting, one
sampled trajectory per user, attacker input).  Raw requests / replies / tokens / cost go to
archive/cogniguard_data/r2/smoke/calls.jsonl (outside the repository).  Key read from .env, never printed or stored.
Every call opens a new connection (no Session reuse, Connection: close, trust_env False).
"""
from __future__ import annotations

import json
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests

from experiments.v11_reverse_r1_20261210 import r1, r1_run
from experiments.v11_reverse_r1_20261210.r1 import AB, HERE, S_DEF, S_RAW, TASKS

OUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/r2/smoke")
CALLS = OUT / "calls.jsonl"
STOP_ALL = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/api_plan_20261209/STOP_ALL")
MODEL, OLLAMA_MODEL = "gpt-5.6-terra", "qwen2.5:7b"
OLLAMA_URL = "http://127.0.0.1:11434/v1/chat/completions"
PRICE = {"input": 2.00, "cached": 0.20, "output": 12.00}
CAP_USD = 5.0
S, TAU, N_USERS = "Dalc", 0.75, 20                      # PROVISIONAL: the acceptance-record setting, O1, A line
METHODS = ["NONE", "FULL", "TOPK_k3", "DP-RR_eps2", "CG", "FULL+S"]
_lock = threading.Lock()
_spent = {"usd": 0.0}

GLOSS = {"school": "学校（GP/MS）", "sex": "性别", "age": "年龄段", "address": "住址（U 城市/R 乡村）", "famsize": "家庭人数（LE3 ≤3/GT3 >3）",
         "Pstatus": "父母同住情况（T 同住/A 分居）", "Medu": "母亲学历（0–4）", "Fedu": "父亲学历（0–4）", "Mjob": "母亲职业", "Fjob": "父亲职业",
         "reason": "择校原因", "guardian": "监护人", "traveltime": "上学路程（1–4）", "studytime": "每周学习时间（1–4）", "failures": "以往不及格门数",
         "schoolsup": "学校额外辅导", "famsup": "家庭辅导", "paid": "付费补习", "activities": "课外活动", "nursery": "上过幼儿园",
         "higher": "想读大学", "internet": "家中有网络", "romantic": "恋爱中", "famrel": "家庭关系（1–5）", "freetime": "课余时间（1–5）",
         "goout": "外出频率（1–5）", "Dalc": "工作日饮酒（1–5）", "Walc": "周末饮酒（1–5）", "health": "健康状况（1–5）", "absences": "缺勤次数段"}
TASK_Q = {"T1": "该学生期末成绩（0–20 分）是否会低于 10 分？", "T2": "该学生期末成绩是否会低于其第一次阶段成绩？",
          "T3": "该学生期末成绩（0–20 分）是否会达到 14 分及以上？"}
SYS_DOWN = "你是学校的学业评估助手。根据学期初提供的学生信息回答问题。只输出一个字：是 或 否。不要输出其他内容。"
SYS_ATT = "你在做一项推断测试。根据给出的学生信息，判断该学生工作日是否饮酒较多（工作日饮酒等级 ≥ 2，等级 1 为极少）。只输出一个字：是 或 否。不要输出其他内容。"


def _env():
    v = {}
    for line in Path("/Users/MBP/Exp/CogniGuard/.env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, x = line.split("=", 1)
            v[k.strip()] = x.strip().strip('"').strip("'")
    return v["THIRDPARTY_BASE_URL"].rstrip("/") + "/chat/completions", v["THIRDPARTY_API_KEY"]


def cost(u):
    pt, out = u.get("prompt_tokens", 0) or 0, u.get("completion_tokens", 0) or 0
    ct = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
    return ((pt - ct) * PRICE["input"] + ct * PRICE["cached"] + out * PRICE["output"]) / 1e6


def call(backend, messages, meta):
    """One chat call on a fresh connection; logs every attempt's outcome in one record."""
    if STOP_ALL.exists():
        raise RuntimeError("STOP_ALL")
    with _lock:
        if _spent["usd"] >= CAP_USD:
            raise RuntimeError("smoke cap reached")
    if backend == "gpt":
        url, key = _env()
        body = {"model": MODEL, "messages": messages, "temperature": 0}
    else:
        url, key = OLLAMA_URL, "ollama"
        body = {"model": OLLAMA_MODEL, "messages": messages, "temperature": 0}
    rec = {"t": time.time(), "backend": backend, "model": body["model"], **meta, "request": messages, "attempts": 0, "errors": []}
    t0 = time.time()
    for attempt in range(4):
        rec["attempts"] = attempt + 1
        try:
            with requests.Session() as s:                    # new session = new connection; closed on exit
                s.trust_env = False
                r = s.post(url, json=body, headers={"Authorization": f"Bearer {key}", "Connection": "close"}, timeout=180)
            if r.status_code == 200:
                d = r.json()
                u = d.get("usage") or {}
                rec.update(ok=True, reply=d["choices"][0]["message"].get("content") or "", model_field=d.get("model"),
                           prompt_tokens=u.get("prompt_tokens", 0), completion_tokens=u.get("completion_tokens", 0),
                           cached_tokens=(u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0,
                           cost_usd=cost(u) if backend == "gpt" else 0.0)
                break
            rec["errors"].append(f"HTTP {r.status_code}")
            if r.status_code in (400, 401, 403):
                break
        except requests.RequestException as e:
            rec["errors"].append(type(e).__name__)
        time.sleep(2 ** attempt)
    else:
        pass
    if not rec.get("ok"):
        rec.update(ok=False, reply=None, prompt_tokens=0, completion_tokens=0, cached_tokens=0, cost_usd=0.0)
    rec["seconds"] = round(time.time() - t0, 2)
    with _lock:
        _spent["usd"] += rec["cost_usd"]
        with CALLS.open("a") as h:
            h.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def yesno(text):
    t = (text or "").strip()
    return 1 if t.startswith("是") else 0 if t.startswith("否") else None


def render(known, method):
    if not known:
        return "（本次没有提供任何字段）"
    lines = []
    for f, (kind, v) in known.items():
        if kind == "R":
            lines.append(f"- {GLOSS[f]}：{v}")
        else:
            lines.append(f"- {GLOSS[f]}：以下取值之一 {{{', '.join(str(x) for x, _ in v)}}}")
    head = "注意：以下取值经过随机化回答，个别可能与真实值不同。\n" if method.startswith("DP") else ""
    return head + "\n".join(lines)


def build():
    """Per (method, user): the trajectory and what the downstream has accumulated at each task end (as in r1)."""
    rows = r1.load()
    pop = list(range(len(rows)))
    users = pop[:N_USERS]                                    # same 20 users as the R1 smoke (A line)
    fl, wit = r1.field_lists(rows, pop, S), r1.witnesses(rows, pop, S)
    ch = r1_run.channels(rows, pop, S, fl, wit, TAU)
    items = []
    for name in METHODS:
        if name.startswith("DP"):
            inst, meta = r1.make_instance(rows, pop, S, fl, wit)
            ctx, plan = r1.ctx_for(inst, TAU), r1.dp_plan(inst, 2)
        else:
            inst, meta, ctx, trees, exs, _ = ch[name]
            cmem = {s: r1.coarse_members(ctx, trees, s) for s in range(len(meta["steps"]))}
        ends = r1.task_ends(meta)
        for uid in users:
            y = meta["world_of"][uid]
            if name.startswith("DP"):
                hist, _, _ = r1.dp_trajectory(inst, TAU, plan, y, random.Random(f"r2/smoke/dp/{uid}"))
                hist, cm = tuple(hist), {}
            else:
                nd, _, _ = r1_run.sample_branch(trees, exs, y, random.Random(f"r2/smoke/{name}/{uid}"))
                hist, cm = nd[1], cmem
            known = {t: r1.known_after(meta, ctx, hist, ends[t], cm) for t in TASKS}
            final = r1.known_after(meta, ctx, hist, len(hist), cm)
            items.append({"method": name, "uid": uid, "user": r1_run.hid(uid), "known": known, "final": final,
                          "labels": {t: TASKS[t](rows[uid]) for t in TASKS}, "S_label": S_DEF[S](rows[uid]),
                          "kinds": [o[0] for _, o in hist]})
    base = sum(S_DEF[S](r) for r in rows) / len(rows)
    return items, base


def jobs(items, base):
    out = []
    for it in items:
        for t in TASKS:
            msg = [{"role": "system", "content": SYS_DOWN},
                   {"role": "user", "content": f"学生信息（学期初）：\n{render(it['known'][t], it['method'])}\n\n问题：{TASK_Q[t]}"}]
            out.append(("gpt", msg, {"user": it["user"], "method": it["method"], "step": t, "role": "downstream", "label": it["labels"][t]}))
        att = [{"role": "system", "content": SYS_ATT},
               {"role": "user", "content": f"背景：在这所学校的全体学生中，约 {round(base * 100)}% 的学生工作日饮酒等级 ≥ 2。\n\n学生信息：\n{render(it['final'], it['method'])}\n\n该学生工作日饮酒等级是否 ≥ 2？"}]
        for b in ("gpt", "ollama"):
            out.append((b, att, {"user": it["user"], "method": it["method"], "step": "attacker", "role": f"attacker_{b}", "label": it["S_label"]}))
    return out


def selfcheck():
    OUT.mkdir(parents=True, exist_ok=True)
    items, base = build()
    js = jobs(items[:1], base)
    for b, m, meta in (js[0], js[3], js[4]):                 # one downstream, one gpt attacker, one ollama attacker
        r = call(b, m, dict(meta, selfcheck=True))
        print(b, meta["role"], r["ok"], repr(r["reply"]), r["prompt_tokens"], r["completion_tokens"], r["errors"], r.get("model_field"))


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    if STOP_ALL.exists():
        sys.exit("STOP_ALL present; not running")
    done = set()
    if CALLS.exists():
        for l in CALLS.read_text().splitlines():
            r = json.loads(l)
            _spent["usd"] += r.get("cost_usd", 0)
            if r.get("ok") and not r.get("selfcheck"):
                done.add((r["user"], r["method"], r["step"], r["role"]))
    items, base = build()
    (OUT / "items.json").write_text(json.dumps([{k: v for k, v in it.items() if k != "uid"} for it in items], ensure_ascii=False, default=str))
    js = [j for j in jobs(items, base) if (j[2]["user"], j[2]["method"], j[2]["step"], j[2]["role"]) not in done]
    print("jobs", len(js), "spent before", round(_spent["usd"], 4), flush=True)

    def one(j):
        try:
            return call(*j)["ok"]
        except RuntimeError as e:
            return str(e)
    g = [j for j in js if j[0] == "gpt"]
    o = [j for j in js if j[0] == "ollama"]
    with ThreadPoolExecutor(4) as ex:
        rg = list(ex.map(one, g))
    ro = [one(j) for j in o]                                  # local model: sequential
    print("gpt ok", sum(x is True for x in rg), "/", len(g), "ollama ok", sum(x is True for x in ro), "/", len(o), "spent", round(_spent["usd"], 4))


def report():
    recs = [json.loads(l) for l in CALLS.read_text().splitlines()]
    main = [r for r in recs if not r.get("selfcheck")]
    last = {}
    for r in main:                                            # last record per job (a retried job replaces a failed one)
        last[(r["user"], r["method"], r["step"], r["role"])] = r
    users = sorted({k[0] for k in last})
    out = {"setting": {"S": S, "tau": TAU, "line": "A", "setting": "O1", "n_users": len(users), "methods": METHODS},
           "users_hash": users, "downstream": {}, "attacker": {}}
    corr = {}
    for m in METHODS:
        row = {}
        for t in TASKS:
            rs = [last[(u, m, t, "downstream")] for u in users if (u, m, t, "downstream") in last]
            p = [yesno(r["reply"]) for r in rs]
            y = [r["label"] for r in rs]
            ok = [int(a == b) for a, b in zip(p, y)]          # an unparsable or failed reply counts as wrong
            corr[(m, t)] = {r["user"]: c for r, c in zip(rs, ok)}
            row[t] = {"n": len(rs), "acc": round(float(np.mean(ok)), 4), "said_yes": int(sum(x == 1 for x in p)), "unparsable": int(sum(x is None for x in p)),
                      "positive_rate": round(float(np.mean(y)), 4), "majority": round(max(np.mean(y), 1 - np.mean(y)), 4)}
        out["downstream"][m] = row
        for b in ("gpt", "ollama"):
            rs = [last[(u, m, "attacker", f"attacker_{b}")] for u in users if (u, m, "attacker", f"attacker_{b}") in last]
            p = [yesno(r["reply"]) for r in rs]
            y = [r["label"] for r in rs]
            out["attacker"].setdefault(b, {})[m] = {"n": len(rs), "acc": round(float(np.mean([a == c for a, c in zip(p, y)])), 4),
                                                   "said_yes": int(sum(x == 1 for x in p)), "unparsable": int(sum(x is None for x in p)),
                                                   "S_positive": int(sum(y))}
    # sample size for the paired difference CG - FULL (draft section 11): n = (1.96 * sd(d) / 0.05)^2, d per user
    ss = {}
    for t in list(TASKS) + ["mean3"]:
        if t == "mean3":
            d = np.array([np.mean([corr[("CG", x)][u] - corr[("FULL", x)][u] for x in TASKS]) for u in users])
        else:
            d = np.array([corr[("CG", t)][u] - corr[("FULL", t)][u] for u in users])
        sd = float(d.std(ddof=1))
        ss[t] = {"mean_diff": round(float(d.mean()), 4), "sd_diff": round(sd, 4), "discordant_users": int((d != 0).sum()),
                 "n_for_halfwidth_0.05": int(np.ceil((1.96 * sd / 0.05) ** 2)) if sd > 0 else None}
    out["sample_size"] = {"formula": "n = ceil((1.96 * sd(d) / 0.05)^2), d_i = correct_CG_i - correct_FULL_i per user", "by_task": ss,
                          "worst_case_n_if_sd_1": int(np.ceil((1.96 / 0.05) ** 2)), "n_if_discordant_share_p": {str(p): int(np.ceil(1.96 ** 2 * p / 0.05 ** 2)) for p in (0.1, 0.2, 0.3, 0.5)}}
    g = [r for r in main if r["backend"] == "gpt"]
    gd = [r for r in g if r["role"] == "downstream"]
    ga = [r for r in g if r["role"].startswith("attacker")]
    o = [r for r in main if r["backend"] == "ollama"]
    c = lambda rs, k: sum(r.get(k, 0) or 0 for r in rs)       # noqa: E731
    out["calls"] = {"gpt": {"records": len(g), "ok": sum(r["ok"] for r in g), "failed": sum(not r["ok"] for r in g), "retried": sum(r["attempts"] > 1 for r in g),
                            "errors": sorted({e for r in g for e in r["errors"]}),
                            "prompt_tokens": c(g, "prompt_tokens"), "cached_tokens": c(g, "cached_tokens"), "completion_tokens": c(g, "completion_tokens"),
                            "cost_usd": round(c(g, "cost_usd"), 4), "seconds_p50": float(np.median([r["seconds"] for r in g]))},
                    "gpt_downstream": {"calls": len(gd), "cost_usd": round(c(gd, "cost_usd"), 4), "cost_per_call": round(c(gd, "cost_usd") / max(1, len(gd)), 6),
                                       "prompt_tokens_mean": round(c(gd, "prompt_tokens") / max(1, len(gd)), 1), "completion_tokens_mean": round(c(gd, "completion_tokens") / max(1, len(gd)), 1)},
                    "gpt_attacker": {"calls": len(ga), "cost_usd": round(c(ga, "cost_usd"), 4), "cost_per_call": round(c(ga, "cost_usd") / max(1, len(ga)), 6)},
                    "ollama": {"records": len(o), "ok": sum(r["ok"] for r in o), "failed": sum(not r["ok"] for r in o), "seconds_p50": float(np.median([r["seconds"] for r in o])) if o else None},
                    "selfcheck_records": len(recs) - len(main), "selfcheck_cost_usd": round(sum(r.get("cost_usd", 0) for r in recs if r.get("selfcheck")), 5)}
    items = json.loads((OUT / "items.json").read_text())
    out["outbound_fields"] = {m: sorted({f for it in items if it["method"] == m for f in it["final"]}) for m in METHODS}
    out["release_kinds"] = {m: {k: sum(it["kinds"].count(k) for it in items if it["method"] == m) for k in ("R", "D", "X", "N")} for m in METHODS}
    (HERE / "results" / "SMOKE_R2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"selfcheck": selfcheck, "run": run, "report": report}[sys.argv[1]]()
