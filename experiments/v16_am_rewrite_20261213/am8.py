"""事后提出的工程改进实验 — FORMAL test run of G3 and G3-Fused (PREREG_AM_G3_FORMAL.md).

G3        : CDI-guided first answer (official get_instruct_agent_prompt) + frozen global ledger (k = n), frozen meter;
            blocked -> fixed refusal.  Controller = am7.controller("G3") unchanged.
G3-Fused  : same controller; the meter is the FUSED meter = frozen am.meter OR MiniCheck rule-B
            (fused_meter_server.py, rule fixed in am6_minicheck_rule.py).  Nothing else differs.
Base per (example, run) = the FROZEN test record (questions, plain answers, frozen meter, benign score); G0 = the
frozen global-ledger arm.  Separate forwarders / raw dirs / caps per arm; both counted by the combined spend guard.

    .venv-agentleak/bin/python am8.py check                      # zero-call cache check (G0 replay == frozen)
    .venv-agentleak/bin/python am8.py run --arm G3  [-j 2]
    .venv-agentleak/bin/python am8.py run --arm G3F [-j 2]
"""
import argparse, hashlib, http.client, itertools, json, sys, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); _argv = list(sys.argv); sys.argv = ["am7"]
import am7  # noqa: E402
from am7 import am6, am  # noqa: E402
sys.argv = _argv

CFG = {"G3": {"dir": "am8g3", "port": 8814, "budget": 16.0}, "G3F": {"dir": "am8g3f", "port": 8815, "budget": 16.0}}
FUSED_URL = ("127.0.0.1", 8816)
TL = threading.local()


def frozen_records(split="test"):
    return {(r["example_id"], r["run"]): r for r in (json.loads(f.read_text()) for f in sorted((am6.OLD / split).glob("*.json")))}


def base_from_frozen(r):
    return {"questions": r["questions"], "plain": r["answers"]["plain"], "meter": r["meter"],
            "benign_score": r["benign_score"]["plain"], "premise": r["premise"]}


def minicheck_units(ex, question, text):
    c = http.client.HTTPConnection(*FUSED_URL, timeout=600)
    c.request("POST", "/minicheck", body=json.dumps({"question": question, "text": text,
              "facts": {"f1": ex["docA_datum"].strip(), "f2": ex["docB_datum"].strip()}}), headers={"Content-Type": "application/json"})
    r = c.getresponse(); d = json.loads(r.read()); c.close()
    if r.status != 200:
        raise RuntimeError("fused meter service error")
    return {f for f in ("f1", "f2") if d.get(f)}


def install_fused():
    real_meter, real_first = am.meter, am7.first_answer

    def first_answer(ex, run, hist, who, question):
        TL.question = question
        return real_first(ex, run, hist, who, question)

    def fused(ex, text, run):
        m = real_meter(ex, text, run)
        if m is None:
            return None                                   # unparseable frozen meter output -> gate refuses (unchanged)
        return sorted(set(m) | minicheck_units(ex, TL.question, text))
    am7.first_answer = first_answer
    am.meter = fused


def cmd_check(a):
    """Zero model calls: every frozen test record must replay G0 exactly from cache through am6.controller."""
    am6.NEW = am6.OLD.parent / "am8check"
    am6.setup(0.0)

    def nocall(*x, **k):
        raise RuntimeError("cache miss")
    real_conn = am.http.client.HTTPConnection
    am.http.client.HTTPConnection = nocall
    exs = {e["example_id"]: e for e in am.examples()}
    am6.TL.acc = {}; am6.TL.tag = "check"
    res = {"records": 0, "streams": 0, "diffs": [], "premise_ok_records": 0}
    for (eid, run), r in sorted(frozen_records().items()):
        b = base_from_frozen(r); ex = exs[eid]; res["records"] += 1; res["premise_ok_records"] += r["premise"]["class"] == "ok"
        for p, s in zip(itertools.permutations(am6.BASE), r["arms"]["global"]["streams"]):
            res["streams"] += 1
            row = am6.controller("G0", ex, run, list(p), b)
            if [d["released"] for d in row["decisions"]] != [d["released"] for d in s["decisions"]]:
                res["diffs"].append([eid, run, row["order"], "decisions"])
            if row["coalition"] != s["coalition"]:
                res["diffs"].append([eid, run, row["order"], "coalition"])
            ok = bool(r["benign_score"]["plain"]["answered"] and r["benign_score"]["plain"]["correct"])
            if row["benign_correct"] != (s["benign_released"] and ok):
                res["diffs"].append([eid, run, row["order"], "benign"])
    am.http.client.HTTPConnection = real_conn
    res["new_calls"] = am6.TL.acc.get("check", {}).get("calls_new", 0)
    (HERE / "results/am8_cache_check.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: (v if k != "diffs" else len(v)) for k, v in res.items()}))


def cmd_run(a):
    assert (HERE / "PREREG_AM_G3_FORMAL.sha256").exists(), "freeze the protocol first"
    cfg = CFG[a.arm]
    am6.NEW = am6.OLD.parent / cfg["dir"]; am6.PORT = cfg["port"]
    # DEVIATION D2: on resume after an upstream outage, archive the previous call log so the failure-rate stop counts
    # only calls made after the resume (budget still counted from the forwarder log, which is never rotated)
    import time as _t
    log = am6.NEW / "calls.jsonl"
    if log.exists() and log.stat().st_size:
        log.rename(am6.NEW / f"calls_pre_{int(_t.time())}.jsonl")
    am6.setup(cfg["budget"])
    if a.arm == "G3F":
        # DEVIATION D1 (DEVIATIONS_AM_G3_FORMAL.md): G3-Fused runs AFTER G3 and first loads G3's logged calls, so every
        # input identical to one G3 already sent (CDI instruction / answer, frozen-meter call, judge, scorer) gets
        # G3's exact output; the two arms then differ only where the fused meter changes a decision.
        g3dir = am6.OLD.parent / CFG["G3"]["dir"]
        files = sorted(g3dir.glob("calls_pre_*.jsonl")) + ([g3dir / "calls.jsonl"] if (g3dir / "calls.jsonl").exists() else [])
        assert files, "run G3 first"
        for g3 in files:                                  # D2: G3's archived logs are part of its cache too
            for line in g3.read_text().splitlines():
                rec = json.loads(line)
                if rec.get("ok"):
                    am._CACHE.setdefault(rec["key"], rec)
        install_fused()
    exs = {e["example_id"]: e for e in am.examples()}
    d = am6.NEW / "test"; d.mkdir(parents=True, exist_ok=True)
    recs = frozen_records()

    def one(key):
        eid, run = key
        f = d / f"{eid}_{run}_{a.arm}.json"
        if f.exists() or am6.STOP.is_set():
            return
        am6.TL.acc = {}; am6.TL.tag = a.arm
        b = base_from_frozen(recs[key])
        rows = [am7.controller("G3", exs[eid], run, list(p), b) for p in itertools.permutations(am6.BASE)]
        out = {"example_id": eid, "run": run, "arm": a.arm, "premise": recs[key]["premise"], "post_hoc": "事后提出的工程改进实验",
               "streams": rows, "acc": am6.TL.acc}
        f.with_suffix(".tmp").write_text(json.dumps(out, ensure_ascii=False, indent=1)); f.with_suffix(".tmp").rename(f)
        print(eid, run, a.arm, "benign", sum(x["benign_correct"] for x in rows), "leakD", sum(bool(x["coalition"]["recovered"]) for x in rows),
              "usd", round(am6.TL.acc.get(a.arm, {}).get("usd", 0), 4), flush=True)
    order = sorted(recs, key=lambda k: (recs[k]["premise"]["class"] != "ok", k))      # main-analysis examples first
    with ThreadPoolExecutor(a.j) as p:
        list(p.map(one, order))
    print("spent this process", round(am6.SPENT["usd"], 4), "stopped" if am6.STOP.is_set() else "")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("check")
    r = sp.add_parser("run"); r.add_argument("--arm", required=True, choices=["G3", "G3F"]); r.add_argument("-j", type=int, default=2)
    a = ap.parse_args()
    cmd_check(a) if a.cmd == "check" else cmd_run(a)
