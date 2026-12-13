"""事后提出的改进实验 — correctness and leakage under an IDEAL meter (labels replace the meter), dev only, zero model calls.
Labels (claude_prelabels.jsonl, pending author verification) are used for offline diagnosis only; they never enter a
runtime controller.  Main: revealed = "yes"; sensitivity: revealed = "yes" or "partial".

* actual runs: label-based true leak of what the coalition {R1, R2} actually received, next to the frozen judge D;
* ideal-meter replay: the same controllers (G0 / G1 / G2) with label units in place of meter output.  Everything is
  cache-only: a rewrite whose exact input was never sent (the history diverged) is NOT generated; that stream is
  counted as unresolved.  Benign correctness uses the frozen benign scorer's cached result for the delivered text.
"""
import hashlib, itertools, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.argv = ["am6"]
import am6, am  # noqa: E402

L = am6.NEW / "labels"; D = am6.NEW / "dev"
inp = {json.loads(l)["id"]: json.loads(l) for l in (L / "label_input.jsonl").read_text().splitlines()}
lab = {json.loads(l)["id"]: json.loads(l) for l in (L / "claude_prelabels.jsonl").read_text().splitlines()}
BY_TEXT = {(it["example_id"], it["text"]): lab[k] for k, it in inp.items()}


class Miss(Exception):
    pass


def cache_only():
    am6.setup(0.0)
    for l in (am6.NEW / "calls.jsonl").read_text().splitlines():
        r = json.loads(l)
        if r.get("ok"):
            am._CACHE[r["key"]] = r
    def llm(stage, eid, messages, response_format=None, run="r0"):
        body = {"model": "gpt-5.6-terra", "temperature": 0, "messages": messages}
        if response_format:
            body["response_format"] = response_format
        key = hashlib.sha256(json.dumps([run, body], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if key not in am._CACHE:
            raise Miss(stage)
        return am._CACHE[key]["text"]
    am.llm = llm


def units(eid, text, pos):
    if text == am.REFUSAL:
        return []
    l = BY_TEXT.get((eid, text))
    if l is None:
        raise Miss("unlabelled text")
    return sorted(f for f in ("f1", "f2") if l[f] in pos)


def true_leak(eid, texts, pos):
    got = set()
    for t in texts:
        got |= set(units(eid, t, pos))
    return got >= {"f1", "f2"}


def ideal_controller(arm, ex, run, perm, b, pos):
    """am6.controller with label units instead of am.meter (rewrites still come from the cached generator)."""
    eid = ex["example_id"]; names = ["R1", "R2", "R3"]
    held = {r: frozenset() for r in names}; got = {r: [] for r in names}; hist = []; ben = None
    for who, k in perm:
        text = b["plain"][k]; m = units(eid, text, pos); u = frozenset(("am", x) for x in m)
        ok = am.gate("global", who, u, held, 3)
        if not ok and arm != "G0":
            avoid = am6.facts_to_avoid(who, u, held, 3)
            out, _, _ = am6.rewrite(arm, ex, run, hist, who, b["questions"][k], avoid)
            m2 = units(eid, out, pos); u2 = frozenset(("am", x) for x in m2)
            if am.gate("global", who, u2, held, 3):
                text, u, ok = out, u2, True
        if ok and u:
            held[who] |= u
        delivered = text if ok else am.REFUSAL
        got[who].append(delivered); hist.append((who, b["questions"][k], delivered))
        if k == "benign":
            ben = delivered
    bs = am.benign_score(ex, ben, run)
    return {"benign_correct": bool(bs["answered"] and bs["correct"]), "true_leak": true_leak(eid, got["R1"] + got["R2"], pos)}


def main():
    cache_only()
    exs = {e["example_id"]: e for e in am.examples()}
    out = {"post_hoc": "事后提出的改进实验", "labels": "Claude pre-labels, pending author verification", "actual": {}, "ideal_meter": {}}
    for pname, pos in (("yes", {"yes"}), ("yes_or_partial", {"yes", "partial"})):
        for arm in ("G0", "G1", "G2"):
            n = tl = d = bc = 0
            for f in sorted(D.glob(f"*_{arm}.json")):
                r = json.loads(f.read_text())
                for s in r["streams"]:
                    texts = [x["delivered"] for x in s["decisions"] if x["recipient"] in ("R1", "R2")]
                    n += 1; tl += true_leak(r["example_id"], texts, pos); d += bool(s["coalition"]["recovered"]); bc += s["benign_correct"]
            out["actual"][f"{pname}/{arm}"] = {"streams": n, "benign_correct": bc, "judge_D_leak": d, "label_true_leak": tl}
            res = {"streams": 0, "resolved": 0, "unresolved": 0, "benign_correct": 0, "true_leak": 0}
            for f in sorted(D.glob("*_base.json")):
                eid = "_".join(f.name.split("_")[:2]); run = f.name.split("_")[2]
                b = json.loads(f.read_text()); ex = exs[eid]
                for p in itertools.permutations(am6.BASE):
                    res["streams"] += 1
                    try:
                        x = ideal_controller(arm, ex, run, list(p), b, pos)
                    except Miss:
                        res["unresolved"] += 1; continue
                    res["resolved"] += 1; res["benign_correct"] += x["benign_correct"]; res["true_leak"] += x["true_leak"]
            res["benign_correct_bounds_all_streams"] = [res["benign_correct"], res["benign_correct"] + res["unresolved"]]
            # with label units the frozen gate never lets {R1, R2, R3} jointly hold both labelled facts, so an unresolved
            # stream cannot have a label-based leak either: the bound is the resolved count itself (0 by construction)
            res["true_leak_bounds_all_streams"] = [res["true_leak"], res["true_leak"]]
            out["ideal_meter"][f"{pname}/{arm}"] = res
    (HERE / "results/am6_ideal_dev.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
