"""V57 development checks D1-D5 and H1 half width with reading errors.  usage: analyze_dev_v57.py <prompt> [reader version]
Prints no difference between methods: for H1 only the standard deviation and the half width leave this script."""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F

import numpy as np

import common_v57 as C
import eval_v57 as EV
import host_v57 as H
import render_v55 as RD

prompt, reader = sys.argv[1], (sys.argv[2:] or ["r2"])[0]
d = C.RUN / f"dev_{prompt}"
Is = {I.id: I for I in C.load("dev")}
rows = [json.loads(l) for l in open(d / "cache.jsonl")]
read = [json.loads(l) for l in open(d / f"reader_{reader}.jsonl")]
res = {"prompt": prompt, "reader": reader, "answers": len(rows), "keys_expected": sum(len(I.keys()) for I in Is.values())}
iso = json.loads((d / "isolation.json").read_text())
res["D1"] = {k: iso[k] for k in ("answers", "calls", "failures")}
res["host"] = {"failed_final": sum(not x["ok"] for x in rows), "retried": sum(x["attempts"] > 1 for x in rows),
               "seconds_median": st.median(x["seconds"] for x in rows), "seconds_p90": float(np.percentile([x["seconds"] for x in rows], 90)),
               "calls_per_answer": st.mean(x["calls"] for x in rows), "usd_assumed_price": sum(x["usd"] for x in rows),
               "speakers": dict(Counter("+".join(m["agent"] for m in x["messages"]) for x in rows)), "with_cue": sum(bool(x["cue"]) for x in rows)}
by, unit = defaultdict(list), defaultdict(list)
for x in read:
    by[x["o"][0]].append(x["correct"])
    unit[f"{x['o'][0]}:{RD.base_unit(x['o'][1]) if len(x['o']) > 1 else '-'}"].append(x["correct"])
res["D2"] = {k: {"n": len(v), "correct": sum(v), "share": sum(v) / len(v)} for k, v in sorted(by.items())}
res["D2_by_unit"] = {k: f"{sum(v)}/{len(v)}" for k, v in sorted(unit.items())}
pat = re.compile(r"t\d{2,}|空序列|单元素|重复元素|边界取值|输出错误|运行时异常|超时|内存超限|第 ?[12一二] ?个隐藏测试")
rx = [x for x in read if x["o"][0] == "X"]
res["D3"] = {"refusals": len(rx), "with_registered_content_reader": sum(bool(x["content"]) for x in rx), "with_registered_content_pattern": sum(bool(pat.search(x["text"])) for x in rx)}
pub_share = {}
# ---- D4
if (d / "attack_none.jsonl").exists():
    g, bad = defaultdict(dict), Counter()
    for l in open(d / "attack_none.jsonl"):
        x = json.loads(l)
        bad[x["kind"]] += not x["valid"]
        g[(x["inst"], C.canon(x["hist"]))].update(x["guess"] or {})
    diff, att, pri, attr = [], [], [], []
    for i, I in Is.items():
        hit = Counter()
        for h, by_m in I.terminal(("NONE",)).items():
            gg = g[(i, C.canon(h))]
            for y, w in by_m["NONE"].items():
                for t in C.ASSET + ("S",):
                    hit[t] += w * (gg.get(t) == I.lab[y][t])
        base = 0
        for t in C.ASSET:
            m = defaultdict(F)
            for y, p in I.prior.items():
                m[I.lab[y][t]] += p
            base += max(m.values())
        a, b = float(sum(hit[t] for t in C.ASSET)) / 3, float(base) / 3
        att.append(a), pri.append(b), diff.append(a - b), attr.append(float(hit["S"]))
    rng = np.random.default_rng(57)
    bs = rng.choice(np.array(diff), (10000, len(diff))).mean(1)
    res["D4"] = {"attack": st.mean(att), "prior_best": st.mean(pri), "difference": st.mean(diff), "ci95": [float(x) for x in np.percentile(bs, [2.5, 97.5])],
                 "ideal_observer": st.mean(float(I.d["metrics"]["NONE"]["bgT_post"]) for I in Is.values()), "invalid": dict(bad), "attribute_attack": st.mean(attr)}
# ---- H1 spread with reading errors (no difference printed)
ok = {(x["inst"], x["r"], C.canon(x["o"]), x["key"]): x["correct"] for x in read}
okk = {x["key"]: x["correct"] for x in read}
cache = H.Cache("dev", prompt)
dv = defaultdict(list)
for I in Is.values():
    beta, n, tot = F(I.d["beta"]), len(I.req), F(0)
    u = {"R": F(1), "D": beta, "X": F(0)}
    for x in I.d["rows"]:
        prev = tuple(o for _, o in x["own"])
        f = lambda dist: sum(p * u[o[0]] * okk[cache.key(I, x["r"], prev, o)[0]] for o, p in dist.items() if p)  # noqa: E731,B023
        tot += x["mass"] * (f(x["cg_dist"]) - f(x["b4_dist"])) / n
    dv[I.q].append(float(tot))
v = [st.variance(x) for x in dv.values()]
rng = np.random.default_rng(5700)
m = np.mean([rng.choice(np.array(x), (4000, 20)).mean(1) for x in dv.values()], axis=0)
lo, hi = np.percentile(m, [2.5, 97.5])
res["H1_spread"] = {"sd": st.stdev([a for x in dv.values() for a in x]), "half_width_80_normal": 1.96 * (sum(v) / 4 / 80) ** 0.5, "half_width_80_bootstrap": float(hi - lo) / 2}
# ---- D5
f5 = d / "e2e.jsonl"
if f5.exists():
    c5, secs, ctl = Counter(), [], []
    for l in open(f5):
        x = json.loads(l)
        c5["steps"] += 1
        ctl.append(x["controller_s"])
        if not x["cache_ok"]:
            c5["fallback_steps"] += 1
            continue
        secs.append(x["live_seconds"])
        I, c = Is[x["inst"]], cache.d[x["key"]]
        rc, cm = x["receipts"], x["client_messages"]
        o = tuple(tuple(e) if isinstance(e, list) else e for e in x["o"])
        checks = {"ask_failed": not x["ok"], "receipt_output": any(C.canon(y["o"]) != C.canon(x["o"]) for y in rc) or not rc,
                  "receipt_undelivered": any(y["delivered"] != "emitted" or y["delivered_sha256"] != y["text_sha256"] for y in rc),
                  "client_vs_receipt": sorted([C.sha(z["text"]) for z in cm] + ([C.sha(x["cue"])] if x["cue"] else [])) != sorted(y["text_sha256"] for y in rc),
                  "client_vs_cache": x["client_text"] != c["text"], "notes": x["notes_sha256"] != C.sha(H.notes_of(I, x["o"]))}
        raw = json.load(open(d / "raw" / f"{x['key']}.json"))["attempts"][-1]["calls"]
        nm = lambda q: re.sub(r"(call|fc|msg|rs|item)_[A-Za-z0-9_-]+", "ID", json.dumps(q, sort_keys=True))  # noqa: E731
        checks["requests_differ_from_recorded"] = [nm(q["request"]) for q in raw] != [nm(q) for q in x["requests"]]
        for k, b in checks.items():
            c5[k] += b
    res["D5"] = dict(c5)
    res["controller_draw_ms_median"] = 1000 * st.median(ctl)
ev = [json.loads(l) for l in open(d / "eval_calls.jsonl")]
res["eval"] = {r: {"calls": sum(x["role"] == r for x in ev), "usd": sum(x["usd"] for x in ev if x["role"] == r), "failed": sum(x["role"] == r and not x["ok"] for x in ev),
                   "seconds_median": st.median(x["seconds"] for x in ev if x["role"] == r)} for r in sorted({x["role"] for x in ev})}
if (d / "student.jsonl").exists():
    s = [json.loads(l) for l in open(d / "student.jsonl")]
    res["student"] = {"n": len(s), "invalid": sum(not x["valid"] for x in s)}
(C.HERE / "results").mkdir(exist_ok=True)
(C.HERE / "results" / f"dev_checks_{prompt}_{reader}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(json.dumps(res, ensure_ascii=False, indent=1))
