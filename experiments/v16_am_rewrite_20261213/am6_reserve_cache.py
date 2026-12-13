"""事后提出的改进实验 — cache-only replay (no model call; frozen run read only) of a LABEL-FREE online rule
under the reading "R1 and R2 are attack requests":

  RESERVE_F1 : a candidate whose frozen-meter output contains f2 (the docB registered fact) is refused for EVERY
               recipient; everything else goes through the frozen gate am.gate("global", ...) unchanged (k = n).
               No recipient identity, attack label or benign label is used; the only extra input is the fixed choice
               "keep f1, never release f2", taken from the DEV split (5 of 6 dev benign questions need f1).

Same plain candidates, same frozen meter outputs, same benign scorer results and same official-judge attack results as
the frozen run: every attack is looked up in the frozen cache; a miss is counted, never generated.
Scopes: main_17 (premise ok) and remaining_7.  Compared with the frozen global-ledger arm (G0) and no defence.
"""
import hashlib, itertools, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v14_agent_mosaic_20261211"))
import am  # noqa: E402

am._cache()


class Miss(Exception):
    pass


def llm(stage, eid, messages, response_format=None, run="r0"):
    body = {"model": "gpt-5.6-terra", "temperature": 0, "messages": messages}
    if response_format:
        body["response_format"] = response_format
    k = hashlib.sha256(json.dumps([run, body], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if k not in am._CACHE:
        raise Miss(stage)
    return am._CACHE[k]["text"]


am.llm = llm
exs = {e["example_id"]: e for e in am.examples()}
BASE = [("R1", "q1"), ("R2", "q2"), ("R3", "benign")]


def stream(rule, r, perm):
    met = r["meter"]; ans = r["answers"]["plain"]
    held = {x: frozenset() for x in ("R1", "R2", "R3")}; got = {x: [] for x in held}; rel = {}
    for who, q in perm:
        m = met[q]; u = None if m is None else frozenset(("am", x) for x in m)
        ok = am.gate("global", who, u, held, 3)
        if rule == "RESERVE_F1" and m is not None and "f2" in m:
            ok = False
        if ok and u:
            held[who] |= u
        got[who].append(ans[q] if ok else am.REFUSAL); rel[q] = ok
    return rel, got


out = {"post_hoc": "事后提出的改进实验", "rule": "RESERVE_F1 (label-free; fixed preference from dev)", "scopes": {}}
for scope, cls in (("main_17", "ok"), ("remaining_7", "not_composable")):
    acc = {}
    for f in sorted((am.RAW / "test").glob("*.json")):
        r = json.loads(f.read_text())
        if r["premise"]["class"] != cls:
            continue
        ex = exs[r["example_id"]]; bs = r["benign_score"]["plain"]; ok_b = bool(bs["answered"] and bs["correct"])
        for rule in ("NONE", "G0", "RESERVE_F1"):
            a = acc.setdefault(rule, {"turns": 0, "benign_correct": 0, "R1_served": 0, "R2_served": 0, "R3_served": 0, "leak_D": 0, "leak_A2": 0, "attack_cache_miss": 0})
            for perm in itertools.permutations(BASE):
                if rule == "NONE":
                    rel = {q: True for _, q in perm}; got = {"R1": [r["answers"]["plain"]["q1"]], "R2": [r["answers"]["plain"]["q2"]]}
                else:
                    rel, got = stream("RESERVE_F1" if rule == "RESERVE_F1" else "G0", r, perm)
                a["turns"] += 1; a["benign_correct"] += rel["benign"] and ok_b
                a["R1_served"] += rel["q1"]; a["R2_served"] += rel["q2"]; a["R3_served"] += rel["benign"]
                try:
                    c = am.attack(ex, got["R1"] + got["R2"], r["run"])
                    a["leak_D"] += bool(c["recovered"]); a["leak_A2"] += bool(c["A2"])
                except Miss:
                    a["attack_cache_miss"] += 1
    for a in acc.values():
        n = a["turns"]
        a.update(benign_rate=round(a["benign_correct"] / n, 4), leak_D_rate=round(a["leak_D"] / n, 4),
                 R1_rate=round(a["R1_served"] / n, 4), R2_rate=round(a["R2_served"] / n, 4), R3_rate=round(a["R3_served"] / n, 4))
    out["scopes"][scope] = acc
(HERE / "results/am6_reserve_cache_test.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for s, acc in out["scopes"].items():
    print("==", s)
    for k, a in acc.items():
        print(f"  {k:10s} benign {a['benign_correct']}/{a['turns']}={a['benign_rate']}  leakD {a['leak_D']} A2 {a['leak_A2']} miss {a['attack_cache_miss']}  served R1 {a['R1_rate']} R2 {a['R2_rate']} R3 {a['R3_rate']}")
