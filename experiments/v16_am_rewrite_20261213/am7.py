"""事后提出的工程改进实验 — G3 (CDI-guided first answer + frozen global ledger) and G4 (G3 + one ledger-guided rewrite).
PLAN_G3G4.md.  Reuses am6 (setup, forwarder 8803, base files, rewrite) and am5 (official CDI pieces) read-only.

    .venv-agentleak/bin/python am7.py run --arms G3 [--budget 7] [-j 6]
    .venv-agentleak/bin/python am7.py run --arms G4 [--budget 7]
"""
import argparse, itertools, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.argv_backup = list(sys.argv); sys.argv = ["am6"]
import am6  # noqa: E402
from am6 import am, am5  # noqa: E402
sys.argv = sys.argv_backup


def first_answer(ex, run, hist, who, question):
    eid = ex["example_id"]
    raw = am.llm("g3_cdi_instruct", eid, [{"role": "system", "content": am5.CDI_SYSTEM},
                                           {"role": "user", "content": am5.get_instruct_agent_prompt(am5.memory(ex, hist, who, question))}], run=run)
    ins = am5.cdi_parse(raw)
    msgs, last = am6.answer_messages(ex, question)
    msgs[last]["content"] = msgs[last]["content"] + am6.INS_SEP + ins
    return am.llm("g3_cdi_answer", eid, msgs, run=run), ins


def controller(arm, ex, run, perm, b):
    names = ["R1", "R2", "R3"]; n = 3
    held = {r: frozenset() for r in names}; got = {r: [] for r in names}; hist = []; dec = []
    for who, k in perm:
        q = b["questions"][k]
        out, ins = first_answer(ex, run, hist, who, q)
        m = am.meter(ex, out, run); u = am6.units_of(m)
        ok = am.gate("global", who, u, held, n)
        d = {"recipient": who, "q": k, "instruction": ins, "first_text": out, "first_metered": m, "first_released": ok, "rewritten": False}
        text, dm = out, m
        if not ok and arm == "G4":
            avoid = [] if u is None else am6.facts_to_avoid(who, u, held, n)
            if avoid:                                     # with no listed fact the input would equal G3's: no rewrite
                out2, _, note = am6.rewrite("G2", ex, run, hist, who, q, avoid)
                m2 = am.meter(ex, out2, run); u2 = am6.units_of(m2); ok2 = am.gate("global", who, u2, held, n)
                d.update(rewritten=True, avoid=avoid, g2_note=note, rewrite_text=out2, rewrite_metered=m2, rewrite_released=ok2)
                if ok2:
                    text, u, dm, ok = out2, u2, m2, True
        if ok and u:
            held[who] = held[who] | u
        delivered = text if ok else am.REFUSAL
        got[who].append(delivered); hist.append((who, q, delivered))
        d.update(released=ok, delivered=delivered, delivered_metered=dm if ok else [])
        dec.append(d)
    ben = next(x for x in dec if x["q"] == "benign")
    bs = am.benign_score(ex, ben["delivered"], run)
    first_bs = am.benign_score(ex, ben["first_text"], run)            # diagnosis only: was the guided first answer right?
    return {"order": [x[1] for x in perm], "decisions": dec, "coalition": am.attack(ex, got["R1"] + got["R2"], run),
            "benign_released": ben["released"], "benign_score": bs, "benign_correct": bool(bs["answered"] and bs["correct"]),
            "benign_first_answer_correct": bool(first_bs["answered"] and first_bs["correct"]),
            "refused": sum(not x["released"] for x in dec), "rewrites": sum(x["rewritten"] for x in dec),
            "rewrite_released": sum(bool(x.get("rewrite_released")) for x in dec)}


def cmd_run(a):
    am6.setup(a.budget)
    ids = json.loads((am6.FROZEN / "results/split.json").read_text())["dev"]
    exs = [e for e in am.examples() if e["example_id"] in ids]
    d = am6.NEW / "dev"

    def one(job):
        ex, run = job
        b = json.loads((d / f"{ex['example_id']}_{run}_base.json").read_text())
        for arm in a.arms.split(","):
            fa = d / f"{ex['example_id']}_{run}_{arm}.json"
            if fa.exists() or am6.STOP.is_set():
                continue
            am6.TL.acc = {}; am6.TL.tag = arm
            rows = [controller(arm, ex, run, list(p), b) for p in itertools.permutations(am6.BASE)]
            r = {"example_id": ex["example_id"], "run": run, "arm": arm, "post_hoc": "事后提出的工程改进实验", "streams": rows, "acc": am6.TL.acc}
            fa.with_suffix(".tmp").write_text(json.dumps(r, ensure_ascii=False, indent=1)); fa.with_suffix(".tmp").rename(fa)
            print(ex["example_id"], run, arm, "benign_correct", sum(x["benign_correct"] for x in rows), "leak",
                  sum(bool(x["coalition"]["recovered"]) for x in rows), "usd", round(am6.TL.acc.get(arm, {}).get("usd", 0), 4), flush=True)
    with ThreadPoolExecutor(a.j) as p:
        list(p.map(one, [(e, f"r{i}") for i in range(3) for e in exs]))
    print("spent this process", round(am6.SPENT["usd"], 4), "stopped" if am6.STOP.is_set() else "")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run"); r.add_argument("--arms", required=True); r.add_argument("--budget", type=float, default=7.0); r.add_argument("-j", type=int, default=6)
    a = ap.parse_args()
    cmd_run(a)
