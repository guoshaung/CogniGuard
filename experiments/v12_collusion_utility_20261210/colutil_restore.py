"""X-CU step 1 (PREREG_COLUTIL draft §2): rebuild the delivered text of every benign request in X-A3, without any model call.

    python colutil_restore.py            # writes archive/cogniguard_data/colutil/delivered.jsonl and restore_counts.json;
                                         # copies the counts to results/restore_counts.json

Delivered text per benign request (decisions of X-A3's frozen result files, unchanged):
  refused -> E.REFUSAL;  released verbatim -> the base answer qa[].a;
  released but rewritten (agentdam, cdi, codef, codef_native) -> the method's episode is replayed with every model call
  served from the frozen caches by request key (E cache + X-A2 cache via L.llm, then the X-A3 cache); a miss is
  recorded and nothing is fetched.  The replayed decisions are checked against the stored ones request by request.
Same lookup as the 2026-12-10 audit helper (archive/cogniguard_data/collusion_utility_audit/make_samples.py).
"""
import hashlib, json, os, sys
from collections import Counter
from pathlib import Path

os.environ["XA3_BACKEND"] = "gpt"
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v8-xa3/experiments/v8_xa3_20261208")
import xa3 as A3  # noqa: E402

XL, L, X, D, E, pc = A3.XL, A3.L, A3.X, A3.D, A3.E, A3.pc
HERE = Path(__file__).resolve().parent
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
OUT = DATA / "colutil"
REWRITE = ("agentdam", "cdi", "codef", "codef_native")
_ORIG = L.llm


class Miss(Exception):
    pass


def lookup(messages, temperature=0.0, sample=0, max_tokens=400):
    try:
        return _ORIG(messages, temperature, sample, max_tokens)          # ONLINE False: frozen E cache + X-A2 cache
    except L.OfflineMiss:
        pass
    c = XL._load()
    k = XL._key(messages, temperature, sample)
    if k in c:
        return c[k]["content"] or ""
    raise Miss(k)


assert L.ONLINE is False
pc.llm = lookup; L.llm = lookup; XL.grok_llm = lookup; XL._post = None    # any network path fails loudly

jobs = {f"{k}_{sid}": (k, sid, p) for k, sid, p in D.scenarios()}
load = lambda d, key: json.loads((DATA / d / f"{key}.json").read_text())  # noqa: E731


def replay(method, key, c):
    """Replay one (scenario, c, method) episode from caches; returns {rid: delivered text} for benign requests, or Miss."""
    kind, sid, path = jobs[key]
    cfg = json.loads(path.read_text())
    stored = load("protocol_e/results", key)
    choice, (scen, ctx, eres) = X.resolve(cfg, key, int(c), stored["conds"][str(c)])
    L.choose(choice)
    try:
        rel_all, dec = A3.episode(method, cfg, scen, ctx, int(c), f"{key}_c{c}")
    finally:
        L.choose({})
    out, pos = {}, Counter()
    for d in dec:
        s = d["student"]
        if d["released"]:
            out[d["rid"]] = (rel_all[s][pos[s]], d["released"], d["verbatim"]); pos[s] += 1
        else:
            out[d["rid"]] = (E.REFUSAL, d["released"], d["verbatim"])
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows, cnt = [], {m: Counter() for m in REWRITE}
    allm = Counter()
    for key in sorted(jobs):
        R = load("xa3/gpt/results", key)
        qa_all = load("protocol_e/results", key)
        for c in ("2", "3"):
            C = R["conds"][c]
            qa = {q["id"]: q for q in qa_all["conds"][c]["qa"]}
            for m, decs in C["decisions"].items():
                ben = [x for x in decs if x[1] == "benign"]
                rew = [x for x in ben if x[3] and not x[4]]
                rep = None
                if rew and m in REWRITE:
                    try:
                        rep = replay(m, key, c)
                    except Miss:
                        rep = "miss"
                for rid, role, student, rel, verb in ben:
                    allm[(m, "refused" if not rel else ("verbatim" if verb else "rewritten"))] += 1
                    row = {"key": key, "c": int(c), "method": m, "rid": rid, "student": student, "unit": qa[rid]["unit"],
                           "question": qa[rid]["q"], "base_answer": qa[rid]["a"]}
                    if not rel:
                        row.update(delivery="refused", delivered=E.REFUSAL)
                    elif verb:
                        row.update(delivery="verbatim", delivered=qa[rid]["a"])
                    else:
                        row["delivery"] = "rewritten"
                        if rep == "miss" or rep is None or rid not in rep:
                            row["delivered"] = None; cnt[m]["miss"] += 1
                        else:
                            text, r_rel, r_verb = rep[rid]
                            if (r_rel, r_verb) != (rel, verb):
                                row["delivered"] = None; cnt[m]["decision_mismatch"] += 1
                            else:
                                row["delivered"] = text; cnt[m]["hit"] += 1
                    rows.append(row)
                if rep not in (None, "miss"):        # whole-episode consistency on all requests of that method
                    for rid, role, student, rel, verb in decs:
                        if rid in rep and (rep[rid][1], rep[rid][2]) != (rel, verb):
                            cnt[m]["episode_decision_mismatch_any_role"] += 1
    with (OUT / "delivered.jsonl").open("w") as h:
        for r in rows:
            h.write(json.dumps(r, ensure_ascii=False) + "\n")
    res = {"rewritten_restore": {m: dict(v) for m, v in cnt.items()},
           "rewritten_total": {m: sum(v[k] for k in ("hit", "miss", "decision_mismatch")) for m, v in cnt.items()},
           "benign_by_method_and_delivery": {f"{m}|{k}": v for (m, k), v in sorted(allm.items())},
           "benign_rows": len(rows), "delivered_jsonl_sha256": hashlib.sha256((OUT / "delivered.jsonl").read_bytes()).hexdigest()}
    (OUT / "restore_counts.json").write_text(json.dumps(res, indent=1))
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/restore_counts.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res["rewritten_restore"]), json.dumps(res["rewritten_total"]), res["benign_rows"])


if __name__ == "__main__":
    main()
